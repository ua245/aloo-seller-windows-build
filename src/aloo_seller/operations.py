from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class ListingSnapshot:
    profile_id: str
    sku: str
    title: str
    price_minor: int | None
    status: str
    buy_box: bool | None


@dataclass(frozen=True)
class ListingChange:
    field: str
    old_value: str
    new_value: str


@dataclass(frozen=True)
class ReimbursementCandidate:
    sku: str
    unresolved_units: int
    evidence_refs: tuple[str, ...]


def detect_listing_changes(before: ListingSnapshot, after: ListingSnapshot) -> list[ListingChange]:
    if (before.profile_id, before.sku) != (after.profile_id, after.sku):
        raise ValueError("snapshots must describe the same listing")
    fields = ("title", "price_minor", "status", "buy_box")
    changes = []
    for field in fields:
        old, new = getattr(before, field), getattr(after, field)
        if old != new:
            changes.append(ListingChange("price" if field == "price_minor" else field,
                                         str(old), str(new)))
    return changes


def identify_inventory_discrepancy(events: list[dict]) -> list[ReimbursementCandidate]:
    grouped = defaultdict(list)
    for event in events:
        if (event.get("kind") in {"lost", "found"} and event.get("sku")
                and event.get("event_id") and event.get("occurred_at") and event.get("reference")
                and isinstance(event.get("quantity"), int)):
            grouped[event["sku"]].append(event)
    candidates = []
    for sku, items in sorted(grouped.items()):
        deficit = -sum(item["quantity"] for item in items)
        if deficit > 0 and any(item["kind"] == "lost" for item in items):
            candidates.append(ReimbursementCandidate(sku, deficit,
                tuple(dict.fromkeys(item["reference"] for item in items))))
    return candidates
