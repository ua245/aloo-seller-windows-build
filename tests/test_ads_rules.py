from decimal import Decimal

from aloo_seller.ads import AdObservation, AdRule, calculate_ad_metrics, recommend_bid


def test_ratios_keep_unknown_denominators_unavailable():
    metrics = calculate_ad_metrics(spend=1000, attributed_sales=5000, total_sales=10000)
    assert metrics.acos_percent == Decimal("20.00")
    assert metrics.roas == Decimal("5.00")
    assert metrics.tacos_percent == Decimal("10.00")
    missing = calculate_ad_metrics(1000, 0, 0)
    assert missing.acos_percent is None and missing.roas == Decimal("0.00")
    assert missing.tacos_percent is None


def test_bid_reduction_respects_sample_and_limits():
    rule = AdRule(target_acos_percent=Decimal("25"), min_clicks=20,
                  step_percent=Decimal("10"), min_bid=50, max_bid=200)
    weak = AdObservation(clicks=5, spend=200, sales=0, orders=0, bid=100)
    assert recommend_bid(weak, rule).status == "insufficient_sample"
    poor = AdObservation(clicks=30, spend=1500, sales=3000, orders=3, bid=100)
    proposal = recommend_bid(poor, rule)
    assert proposal.proposed_bid == 90 and proposal.action == "decrease"
    assert proposal.status == "review"
    high = AdObservation(clicks=30, spend=100, sales=3000, orders=3, bid=200)
    assert recommend_bid(high, rule).proposed_bid == 200


def test_negative_and_harvest_recommendations_are_review_only():
    from aloo_seller.ads import recommend_target
    rule = AdRule(target_acos_percent=Decimal("25"), min_clicks=20,
                  step_percent=Decimal("10"), min_bid=50, max_bid=200)
    assert recommend_target(AdObservation(25, 1000, 0, 0, 100), rule).action == "negative_review"
    assert recommend_target(AdObservation(25, 100, 3000, 5, 100), rule).action == "harvest_review"
    assert recommend_target(AdObservation(5, 100, 3000, 5, 100), rule).action == "none"
