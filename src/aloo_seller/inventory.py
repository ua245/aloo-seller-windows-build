from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_CEILING


@dataclass(frozen=True)
class StockForecast:
    days_of_cover: Decimal | None
    projected_at_replenishment: int | None
    reorder_units: int | None
    status: str


def forecast_stock(available: int, inbound: int, daily_units: Decimal,
                   lead_days: int, safety_days: int,
                   observed_at: date | None = None, as_of: date | None = None) -> StockForecast:
    if min(available, inbound, lead_days, safety_days) < 0:
        raise ValueError("stock and day values cannot be negative")
    velocity = Decimal(daily_units)
    if not velocity.is_finite() or velocity < 0:
        raise ValueError("daily_units must be finite and nonnegative")
    if velocity == 0:
        return StockForecast(None, None, None, "unknown")
    total = available + inbound
    cover = Decimal(total) / velocity
    projected = total - int((velocity * lead_days).to_integral_value(rounding=ROUND_CEILING))
    target = int((velocity * (lead_days + safety_days)).to_integral_value(rounding=ROUND_CEILING))
    stale = observed_at is not None and ((as_of or date.today()) - observed_at).days > 7
    return StockForecast(cover, projected, max(0, target - total), "stale" if stale else "ready")
