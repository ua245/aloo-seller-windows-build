import csv
import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Literal

from .store import Store


Kind = Literal["orders", "costs", "expenses", "stock"]
HEADERS = {
    "orders": ("order_id", "sku", "ordered_at", "quantity", "item_revenue", "shipping_revenue", "amazon_fees", "refunds"),
    "costs": ("sku", "received_at", "quantity", "unit_cost"),
    "expenses": ("expense_id", "incurred_at", "amount", "category", "sku"),
    "stock": ("sku", "observed_at", "fulfillable", "inbound", "reserved", "unfulfillable"),
}
MONEY = {"item_revenue", "shipping_revenue", "amazon_fees", "refunds", "unit_cost", "amount"}
DATES = {"ordered_at", "received_at", "incurred_at", "observed_at"}
POSITIVE = {"quantity"}
NONNEGATIVE = {"fulfillable", "inbound", "reserved", "unfulfillable"}


@dataclass
class ImportResult:
    accepted: int = 0
    rejected: list[tuple[int, str]] = field(default_factory=list)
    duplicate_file: bool = False


def _parse_row(row: dict[str, str], headers: tuple[str, ...]) -> dict:
    parsed = {}
    for name in headers:
        value = (row.get(name) or "").strip()
        if not value and name != "sku" or (name == "sku" and not value and headers[0] != "expense_id"):
            raise ValueError(f"{name} is required")
        if name in MONEY:
            try:
                amount = Decimal(value)
                if not amount.is_finite():
                    raise ValueError(f"{name} must be finite")
                parsed[name] = int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            except InvalidOperation as exc:
                raise ValueError(f"{name} must be money") from exc
        elif name in DATES:
            try:
                parsed[name] = date.fromisoformat(value).isoformat()
            except ValueError as exc:
                raise ValueError(f"{name} must be an ISO date") from exc
        elif name in POSITIVE:
            try:
                parsed[name] = int(value)
            except ValueError as exc:
                raise ValueError(f"{name} must be a positive integer") from exc
            if parsed[name] <= 0:
                raise ValueError(f"{name} must be a positive integer")
        elif name in NONNEGATIVE:
            try:
                parsed[name] = int(value)
            except ValueError as exc:
                raise ValueError(f"{name} must be a nonnegative integer") from exc
            if parsed[name] < 0:
                raise ValueError(f"{name} must be a nonnegative integer")
        else:
            parsed[name] = value or None
    return parsed


def import_csv(store: Store, profile_id: str, kind: Kind, path: Path) -> ImportResult:
    path = Path(path)
    if kind not in HEADERS:
        raise ValueError(f"unsupported import kind: {kind}")
    if profile_id not in {profile.id for profile in store.list_profiles()}:
        raise ValueError("unknown marketplace profile")
    content = path.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    decoded = content.decode("utf-8-sig")
    reader = csv.DictReader(decoded.splitlines())
    expected = HEADERS[kind]
    missing = [name for name in expected if name not in (reader.fieldnames or [])]
    if missing:
        raise ValueError("missing columns: " + ", ".join(missing))
    result = ImportResult()
    rows = []
    for line, row in enumerate(reader, start=2):
        try:
            if None in row:
                raise ValueError("too many columns")
            rows.append(_parse_row(row, expected))
        except ValueError as exc:
            result.rejected.append((line, str(exc)))
    if result.rejected:
        return result
    observed_at = datetime.now(timezone.utc).isoformat()
    if store.import_rows(profile_id, kind, digest, rows, path.name, observed_at):
        result.accepted = len(rows)
    else:
        result.duplicate_file = True
    return result
