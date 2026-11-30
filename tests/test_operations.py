from datetime import date

import pytest

from aloo_seller.models import MarketplaceProfile
from aloo_seller.operations import ListingSnapshot, detect_listing_changes, identify_inventory_discrepancy
from aloo_seller.store import Store


def test_listing_changes_report_precise_fields():
    old = ListingSnapshot("uk", "MUG", "A mug", 1299, "active", True)
    new = ListingSnapshot("uk", "MUG", "A mug", 1399, "suppressed", False)
    changes = detect_listing_changes(old, new)
    assert {change.field for change in changes} == {"price", "status", "buy_box"}
    assert detect_listing_changes(old, old) == []
    with pytest.raises(ValueError, match="same listing"):
        detect_listing_changes(old, ListingSnapshot("us", "MUG", "A mug", 1299, "active", True))


def test_reimbursement_lead_requires_complete_event_evidence():
    events = [
        {"event_id": "lost-1", "sku": "MUG", "quantity": -2, "kind": "lost", "occurred_at": "2026-11-28", "reference": "FBA-1"},
        {"event_id": "found-1", "sku": "MUG", "quantity": 1, "kind": "found", "occurred_at": "2026-11-29", "reference": "FBA-2"},
        {"event_id": "lost-2", "sku": "PEN", "quantity": -1, "kind": "lost", "occurred_at": "", "reference": ""},
    ]
    leads = identify_inventory_discrepancy(events)
    assert len(leads) == 1
    assert leads[0].sku == "MUG" and leads[0].unresolved_units == 1
    assert leads[0].evidence_refs == ("FBA-1", "FBA-2")


def test_alert_deduplication_and_resolution_preserve_evidence(tmp_path):
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    event_id = store.record_alert("uk", "MUG", "status", "active", "suppressed", "2026-11-30", "SP-API", "listing-1")
    assert store.record_alert("uk", "MUG", "status", "active", "suppressed", "2026-11-30", "SP-API", "listing-1") == event_id
    store.resolve_alert(event_id, "Checked in Seller Central")
    alert = store.list_alerts("uk")[0]
    assert alert["resolution_note"] == "Checked in Seller Central"
    assert alert["status"] == "resolved" and alert["old_value"] == "active"
