from datetime import date
from decimal import Decimal

from aloo_seller.imports import import_csv
from aloo_seller.inventory import forecast_stock
from aloo_seller.models import MarketplaceProfile
from aloo_seller.store import Store


def test_forecast_accounts_for_inbound_lead_and_safety():
    result = forecast_stock(available=40, inbound=10, daily_units=Decimal("5"), lead_days=6, safety_days=8)
    assert result.days_of_cover == Decimal("10")
    assert result.projected_at_replenishment == 20
    assert result.reorder_units == 20
    assert result.status == "ready"


def test_forecast_requires_velocity_and_fresh_observation():
    assert forecast_stock(40, 0, Decimal("0"), 6, 8).status == "unknown"
    assert forecast_stock(40, 0, Decimal("5"), 6, 8,
                          observed_at=date(2026, 11, 1), as_of=date(2026, 11, 30)).status == "stale"


def test_stock_import_is_marketplace_scoped_and_idempotent(tmp_path):
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    store.add_profile(MarketplaceProfile(id="us", marketplace_id="ATVPDKIKX0DER", currency="USD", name="US"))
    path = tmp_path / "stock.csv"
    path.write_text("sku,observed_at,fulfillable,inbound,reserved,unfulfillable\n"
                    "MUG,2026-11-30,40,10,3,1\n", encoding="utf-8")
    assert import_csv(store, "uk", "stock", path).accepted == 1
    assert import_csv(store, "uk", "stock", path).duplicate_file
    assert len(store.list_stock_snapshots("uk")) == 1
    assert store.list_stock_snapshots("uk")[0]["fulfillable"] == 40
    assert store.list_stock_snapshots("us") == []
