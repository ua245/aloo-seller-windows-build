from datetime import date

import pytest

from aloo_seller.models import MarketplaceProfile
from aloo_seller.store import Store


def _store(tmp_path):
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    store.add_profile(MarketplaceProfile(id="us", marketplace_id="ATVPDKIKX0DER", currency="USD", name="US"))
    return store


def test_partial_receipts_create_fifo_cost_batches(tmp_path):
    store = _store(tmp_path)
    order_id = store.create_purchase_order("uk", "MUG", 10, 350, date(2026, 11, 1), date(2026, 11, 20))
    batch_id = store.receive_purchase_order(order_id, date(2026, 11, 19), 4)
    assert batch_id > 0
    order = store.list_purchase_orders("uk")[0]
    assert order["received_quantity"] == 4
    assert order["status"] == "partial"
    assert store.list_purchase_orders("us") == []
    batch = store.list_cost_batches("uk")[0]
    assert (batch["sku"], batch["quantity"], batch["unit_cost"]) == ("MUG", 4, 350)
    store.receive_purchase_order(order_id, date(2026, 11, 21), 6)
    assert store.list_purchase_orders("uk")[0]["status"] == "received"


def test_receipt_rejects_overage_and_invalid_inputs(tmp_path):
    store = _store(tmp_path)
    order_id = store.create_purchase_order("uk", "MUG", 10, 350, date(2026, 11, 1), date(2026, 11, 20))
    with pytest.raises(ValueError, match="remaining"):
        store.receive_purchase_order(order_id, date(2026, 11, 19), 11)
    with pytest.raises(ValueError, match="positive"):
        store.receive_purchase_order(order_id, date(2026, 11, 19), 0)
    assert store.list_cost_batches("uk") == []
