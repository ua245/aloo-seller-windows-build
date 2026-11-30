# Aloo Seller Commercial Rules Plan

**Goal:** Add auditable local ad recommendations, bounded repricing proposals, and exports to the approved single-file app.

**Architecture:** Pure decision functions consume sourced observations and explicit seller constraints. They return a proposal with inputs and a reason; they never call a write API. The desktop app can render and export proposals. Live application requires a separate, confirmed Amazon Ads or SP-API adapter.

**Spec:** `docs/superpowers/specs/2026-11-30-aloo-seller-design.md`

## Task 1: Ad metrics and rules

- [x] Test ACoS/ROAS/TACoS when denominators exist, and unavailable states otherwise.
- [x] Test minimum sample, caps, bid reduction/increase, negative target and harvest recommendations.
- [x] Implement `ads.py` using integer minor units and Decimal ratios; run full tests.

## Task 2: Repricing proposals

- [x] Test cost and fee floor, min/max bounds, stale competing price and missing inputs.
- [x] Implement `repricing.py` proposal logic with explicit rationale and no live mutation; run full tests.

## Task 3: Exports and packaging

- [x] Test marketplace-scoped CSV export with provenance columns and no credential fields.
- [x] Add `exports.py`, desktop actions where appropriate, README details.
- [ ] Run full pytest, Windows package smoke and checksum verification.
