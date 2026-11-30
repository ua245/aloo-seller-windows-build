from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_CEILING


@dataclass(frozen=True)
class RepriceInput:
    current_price: int
    competitor_price: int | None
    unit_cost: int
    fixed_fees: int
    referral_fee_percent: Decimal
    min_margin_percent: Decimal
    seller_min: int
    seller_max: int
    observed_at: date


@dataclass(frozen=True)
class PriceProposal:
    status: str
    proposed_price: int | None
    floor_price: int | None
    reason: str


def propose_price(inputs: RepriceInput, as_of: date | None = None) -> PriceProposal:
    if min(inputs.current_price, inputs.unit_cost, inputs.fixed_fees, inputs.seller_min, inputs.seller_max) < 0:
        raise ValueError("prices and costs cannot be negative")
    if inputs.seller_max < inputs.seller_min:
        raise ValueError("seller maximum is below minimum")
    if inputs.competitor_price is not None and inputs.competitor_price < 0:
        raise ValueError("competitor price cannot be negative")
    referral = Decimal(str(inputs.referral_fee_percent))
    margin = Decimal(str(inputs.min_margin_percent))
    divisor = Decimal(1) - (referral + margin) / 100
    if not divisor.is_finite() or divisor <= 0:
        raise ValueError("fee and margin percentages leave no valid price")
    floor = max(inputs.seller_min, int((Decimal(inputs.unit_cost + inputs.fixed_fees) / divisor).to_integral_value(rounding=ROUND_CEILING)))
    if floor > inputs.seller_max:
        return PriceProposal("floor_exceeds_max", None, floor, "Cost and margin floor exceeds seller maximum")
    if inputs.competitor_price is None:
        return PriceProposal("missing_input", None, floor, "No competing offer observation")
    if ((as_of or date.today()) - inputs.observed_at).days > 1:
        return PriceProposal("stale", None, floor, "Competing offer is older than one day")
    target = min(inputs.seller_max, max(floor, inputs.competitor_price - 1))
    return PriceProposal("review", target, floor,
                         f"Proposed price uses competitor {inputs.competitor_price}, floor {floor}, and seller maximum {inputs.seller_max}")
