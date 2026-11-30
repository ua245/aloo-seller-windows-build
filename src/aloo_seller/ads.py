from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


def _ratio(numerator: int, denominator: int) -> Decimal | None:
    return (Decimal(numerator) / Decimal(denominator)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if denominator else None


@dataclass(frozen=True)
class AdMetrics:
    acos_percent: Decimal | None
    roas: Decimal | None
    tacos_percent: Decimal | None


def calculate_ad_metrics(spend: int, attributed_sales: int, total_sales: int) -> AdMetrics:
    if min(spend, attributed_sales, total_sales) < 0:
        raise ValueError("ad metrics cannot be negative")
    return AdMetrics(_ratio(spend * 100, attributed_sales), _ratio(attributed_sales, spend),
                     _ratio(spend * 100, total_sales))


@dataclass(frozen=True)
class AdObservation:
    clicks: int
    spend: int
    sales: int
    orders: int
    bid: int


@dataclass(frozen=True)
class AdRule:
    target_acos_percent: Decimal
    min_clicks: int
    step_percent: Decimal
    min_bid: int
    max_bid: int


@dataclass(frozen=True)
class AdProposal:
    status: str
    action: str
    proposed_bid: int | None
    reason: str


def _validate(observation: AdObservation, rule: AdRule):
    if min(observation.clicks, observation.spend, observation.sales, observation.orders, observation.bid) < 0:
        raise ValueError("observation cannot contain negative values")
    if (rule.min_clicks < 1 or rule.min_bid < 0 or rule.max_bid < rule.min_bid
            or not 0 < rule.step_percent <= 100 or not 0 < rule.target_acos_percent <= 100):
        raise ValueError("invalid ad rule bounds")


def recommend_bid(observation: AdObservation, rule: AdRule) -> AdProposal:
    _validate(observation, rule)
    if observation.clicks < rule.min_clicks:
        return AdProposal("insufficient_sample", "none", None, "Minimum click sample not met")
    acos = calculate_ad_metrics(observation.spend, observation.sales, observation.sales).acos_percent
    if acos is None:
        direction = "decrease"
    elif acos > rule.target_acos_percent:
        direction = "decrease"
    elif acos < rule.target_acos_percent / 2:
        direction = "increase"
    else:
        return AdProposal("no_change", "none", observation.bid, "ACoS is within the target band")
    change = max(1, int((Decimal(observation.bid) * rule.step_percent / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)))
    raw = observation.bid - change if direction == "decrease" else observation.bid + change
    bounded = min(rule.max_bid, max(rule.min_bid, raw))
    return AdProposal("review" if bounded != observation.bid else "at_bound",
                      direction if bounded != observation.bid else "none", bounded,
                      f"{direction.capitalize()} after {observation.clicks} clicks; observed ACoS {acos if acos is not None else 'unavailable'}")


def recommend_target(observation: AdObservation, rule: AdRule) -> AdProposal:
    _validate(observation, rule)
    if observation.clicks < rule.min_clicks:
        return AdProposal("insufficient_sample", "none", None, "Minimum click sample not met")
    if observation.orders == 0 and observation.spend > 0:
        return AdProposal("review", "negative_review", None, "Clicks and spend without attributed orders")
    acos = calculate_ad_metrics(observation.spend, observation.sales, observation.sales).acos_percent
    if observation.orders >= 3 and acos is not None and acos <= rule.target_acos_percent:
        return AdProposal("review", "harvest_review", None, "Attributed orders meet target ACoS")
    return AdProposal("no_change", "none", None, "No target action meets this rule")
