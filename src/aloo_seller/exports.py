import csv
import os
import tempfile
from pathlib import Path

from .store import Store


_TABLES = {
    "orders": "list_orders", "costs": "list_cost_batches", "expenses": "list_expenses",
    "stock": "list_stock_snapshots", "purchase_orders": "list_purchase_orders",
    "alerts": "list_alerts", "research": "list_research_leads",
}


def export_table(store: Store, profile_id: str, kind: str, destination: Path) -> int:
    if kind not in _TABLES:
        raise ValueError("unsupported export type")
    profile = next((item for item in store.list_profiles() if item.id == profile_id), None)
    if profile is None:
        raise ValueError("unknown marketplace profile")
    rows = getattr(store, _TABLES[kind])(profile_id)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    columns = list(rows[0]) if rows else ["profile_id"]
    if "currency" not in columns:
        columns.append("currency")
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig", newline="", dir=destination.parent,
                                         prefix=f".{destination.name}.", suffix=".tmp", delete=False) as file:
            temp_path = Path(file.name)
            writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow({**row, "currency": profile.currency})
        os.replace(temp_path, destination)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return len(rows)
