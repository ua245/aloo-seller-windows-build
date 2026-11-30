from datetime import date

from aloo_seller.finance import calculate_profit
from aloo_seller.imports import import_csv
from aloo_seller.models import MarketplaceProfile
from aloo_seller.store import Store


def _store(tmp_path):
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    return store


def _import(tmp_path, store, kind, content):
    path = tmp_path / f"{kind}.csv"
    path.write_text(content, encoding="utf-8")
    assert import_csv(store, "uk", kind, path).accepted > 0


def test_fifo_profit_includes_fees_refunds_and_expenses(tmp_path):
    store = _store(tmp_path)
    _import(tmp_path, store, "costs", "sku,received_at,quantity,unit_cost\nMUG,2026-11-01,2,5.00\nMUG,2026-11-10,2,7.00\n")
    _import(tmp_path, store, "orders", "order_id,sku,ordered_at,quantity,item_revenue,shipping_revenue,amazon_fees,refunds\nA-1,MUG,2026-11-20,3,30.00,0.00,3.00,1.00\n")
    _import(tmp_path, store, "expenses", "expense_id,incurred_at,amount,category,sku\nE-1,2026-11-21,2.00,photos,\n")

    report = calculate_profit(store, "uk", date(2026, 11, 1), date(2026, 11, 30))

    assert report.revenue == 3000
    assert report.fees == 300
    assert report.refunds == 100
    assert report.cogs == 1700
    assert report.expenses == 200
    assert report.net_profit == 700
    assert [allocation.units for allocation in report.allocations] == [2, 1]
    assert [allocation.unit_cost for allocation in report.allocations] == [500, 700]


def test_missing_cost_keeps_profit_unavailable(tmp_path):
    store = _store(tmp_path)
    _import(tmp_path, store, "orders", "order_id,sku,ordered_at,quantity,item_revenue,shipping_revenue,amazon_fees,refunds\nA-2,MUG,2026-11-20,1,10.00,0.00,1.00,0.00\n")
    report = calculate_profit(store, "uk", date(2026, 11, 1), date(2026, 11, 30))
    assert report.net_profit is None
    assert report.unpriced_units == 1


def test_zero_revenue_has_no_margin(tmp_path):
    store = _store(tmp_path)
    report = calculate_profit(store, "uk", date(2026, 11, 1), date(2026, 11, 30))
    assert report.margin_percent is None
