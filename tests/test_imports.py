from aloo_seller.imports import import_csv
from aloo_seller.models import MarketplaceProfile
from aloo_seller.store import Store


def test_import_is_idempotent_and_keeps_provenance(tmp_path):
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    path = tmp_path / "orders.csv"
    path.write_text("order_id,sku,ordered_at,quantity,item_revenue,shipping_revenue,amazon_fees,refunds\n"
                    "A-1,MUG,2026-11-20,2,30.00,0.00,4.50,0.00\n", encoding="utf-8")

    first = import_csv(store, "uk", "orders", path)
    second = import_csv(store, "uk", "orders", path)

    assert first.accepted == 1
    assert first.rejected == []
    assert second.duplicate_file is True
    assert len(store.list_orders("uk")) == 1
    assert store.list_orders("uk")[0]["item_revenue"] == 3000
    assert store.list_orders("uk")[0]["source"] == "csv"


def test_malformed_row_prevents_partial_file_import(tmp_path):
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    path = tmp_path / "costs.csv"
    path.write_text("sku,received_at,quantity,unit_cost\nMUG,2026-11-01,3,7.00\n"
                    "MUG,2026-11-10,wrong,8.00\n", encoding="utf-8")

    result = import_csv(store, "uk", "costs", path)

    assert result.accepted == 0
    assert result.rejected[0][0] == 3
    assert store.list_cost_batches("uk") == []
