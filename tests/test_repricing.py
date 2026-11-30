from datetime import date

from aloo_seller.repricing import RepriceInput, propose_price


def test_price_proposal_respects_cost_floor_and_bounds():
    inputs = RepriceInput(current_price=1500, competitor_price=1200, unit_cost=800,
        fixed_fees=200, referral_fee_percent=10, min_margin_percent=5,
        seller_min=1000, seller_max=1800, observed_at=date(2026, 11, 30))
    proposal = propose_price(inputs, as_of=date(2026, 11, 30))
    assert proposal.status == "review"
    assert proposal.floor_price == 1177
    assert proposal.proposed_price == 1199
    assert "competitor" in proposal.reason


def test_stale_or_missing_competitor_and_impossible_floor_stop():
    base = RepriceInput(current_price=1500, competitor_price=1200, unit_cost=800,
        fixed_fees=200, referral_fee_percent=10, min_margin_percent=5,
        seller_min=1000, seller_max=1800, observed_at=date(2026, 11, 1))
    assert propose_price(base, as_of=date(2026, 11, 30)).status == "stale"
    assert propose_price(base.__class__(**{**base.__dict__, "competitor_price": None}),
                         as_of=date(2026, 11, 1)).status == "missing_input"
    impossible = base.__class__(**{**base.__dict__, "seller_max": 1100})
    assert propose_price(impossible, as_of=date(2026, 11, 1)).status == "floor_exceeds_max"
