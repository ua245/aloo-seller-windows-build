from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from .store import Store


@dataclass(frozen=True)
class Allocation:
    order_id: str
    sku: str
    batch_id: int
    units: int
    unit_cost: int


@dataclass
class ProfitReport:
    currency: str
    revenue: int = 0
    fees: int = 0
    refunds: int = 0
    cogs: int | None = 0
    expenses: int = 0
    net_profit: int | None = 0
    margin_percent: Decimal | None = None
    unpriced_units: int = 0
    allocations: list[Allocation] = field(default_factory=list)
    by_sku: dict[str, dict[str, int | None]] = field(default_factory=dict)


def calculate_profit(store: Store, profile_id: str, start: date, end: date) -> ProfitReport:
    if end < start:
        raise ValueError("end date precedes start date")
    profile = next((p for p in store.list_profiles() if p.id == profile_id), None)
    if profile is None:
        raise ValueError("unknown marketplace profile")
    report = ProfitReport(currency=profile.currency)
    batches = {}
    for row in sorted(store.list_cost_batches(profile_id), key=lambda r: (r["received_at"], r["id"])):
        batches.setdefault(row["sku"], []).append({**row, "remaining": row["quantity"]})
    orders = sorted(store.list_orders(profile_id), key=lambda r: (r["ordered_at"], r["order_id"]))
    for row in orders:
        ordered_at = date.fromisoformat(row["ordered_at"])
        if ordered_at > end:
            continue
        sku = row["sku"]
        remaining = row["quantity"]
        order_cogs = 0
        for batch in batches.get(sku, []):
            if remaining == 0:
                break
            if date.fromisoformat(batch["received_at"]) > ordered_at:
                break
            count = min(remaining, batch["remaining"])
            if count == 0:
                continue
            batch["remaining"] -= count
            remaining -= count
            order_cogs += count * batch["unit_cost"]
            if ordered_at >= start:
                report.allocations.append(Allocation(row["order_id"], sku, batch["id"], count, batch["unit_cost"]))
        if ordered_at < start:
            continue
        report.unpriced_units += remaining
        revenue = row["item_revenue"] + row["shipping_revenue"]
        report.revenue += revenue
        report.fees += row["amazon_fees"]
        report.refunds += row["refunds"]
        report.cogs = (report.cogs or 0) + order_cogs
        item = report.by_sku.setdefault(sku, {"revenue": 0, "fees": 0, "refunds": 0, "cogs": 0, "units": 0})
        item["revenue"] += revenue
        item["fees"] += row["amazon_fees"]
        item["refunds"] += row["refunds"]
        item["cogs"] += order_cogs
        item["units"] += row["quantity"]
    report.expenses = sum(row["amount"] for row in store.list_expenses(profile_id)
                          if start <= date.fromisoformat(row["incurred_at"]) <= end)
    if report.unpriced_units:
        report.cogs = None
        report.net_profit = None
    else:
        report.net_profit = report.revenue - report.fees - report.refunds - report.cogs - report.expenses
        if report.revenue:
            report.margin_percent = (Decimal(report.net_profit) * 100 / Decimal(report.revenue)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP)
    return report
