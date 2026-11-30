import csv

from aloo_seller.exports import export_table
from aloo_seller.models import MarketplaceProfile
from aloo_seller.store import Store


def test_orders_export_is_marketplace_scoped_with_provenance(tmp_path):
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    store.add_profile(MarketplaceProfile(id="us", marketplace_id="ATVPDKIKX0DER", currency="USD", name="US"))
    columns = ("order_id", "sku", "ordered_at", "quantity", "item_revenue", "shipping_revenue", "amazon_fees", "refunds")
    row = dict(zip(columns, ("UK-1", "MUG", "2026-11-30", 1, 1000, 0, 150, 0)))
    store.import_rows("uk", "orders", "a", [row], "orders.csv", "2026-11-30T00:00:00Z")
    store.import_rows("us", "orders", "b", [{**row, "order_id": "US-1"}], "us.csv", "2026-11-30T00:00:00Z")
    destination = tmp_path / "export.csv"
    count = export_table(store, "uk", "orders", destination)
    assert count == 1
    with destination.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    assert rows[0]["order_id"] == "UK-1" and rows[0]["currency"] == "GBP"
    assert rows[0]["source"] == "csv" and rows[0]["reference"] == "orders.csv"
    assert "client_secret" not in rows[0]
