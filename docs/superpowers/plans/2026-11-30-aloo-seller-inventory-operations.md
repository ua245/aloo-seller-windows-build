# Aloo Seller Inventory and Operations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add stock forecasting, purchase orders, listing-change alerts, and reimbursement candidate review to the single executable using local data and explicit provenance.

**Architecture:** Inventory and alert rules are pure calculations over normalized snapshots; SQLite stores snapshots, purchase orders, alerts, and case evidence. CSV adapters and later SP-API adapters feed the same records. The UI exposes decisions and evidence without claiming Amazon owes a reimbursement.

**Tech Stack:** Existing Python 3.12, PySide6, SQLite, pytest, PyInstaller.

**Spec:** `docs/superpowers/specs/2026-11-30-aloo-seller-design.md`

## Global Constraints

- Marketplace and currency are explicit in each record; no cross-market aggregation without conversion.
- Forecasts display input velocity, lead time, safety stock and observation date.
- Alerts and reimbursement candidates are reviewable leads, not automatic Amazon changes or guaranteed claims.
- This plan uses local imports and calculations; live SP-API sync depends on granted roles and credentials.

---

### Task 1: Inventory snapshots and forecast

**Files:** Create `src/aloo_seller/inventory.py`, `tests/test_inventory.py`; extend `store.py` and `imports.py` with stock CSV (`sku,observed_at,fulfillable,inbound,reserved,unfulfillable`) and a store query.

**Interfaces:** `forecast_stock(available: int, inbound: int, daily_units: Decimal, lead_days: int, safety_days: int) -> StockForecast`. Return days of cover, projected stock at replenishment, reorder units, and an explicit `unknown` status when velocity is absent or stale.

- [x] Write tests for positive stock, zero velocity, inbound units, lead time and safety stock; import idempotence and UK/US separation. Run and see failures.
- [x] Implement integer/Decimal calculation, validation, snapshot storage and import. Run focused/full tests. Commit.

### Task 2: Purchase orders and COGS receipts

**Files:** Extend `store.py`; create `tests/test_purchase_orders.py`.

**Interfaces:** `Store.create_purchase_order(profile_id, sku, quantity, unit_cost, ordered_at, expected_at) -> id`; `Store.receive_purchase_order(id, received_at, quantity) -> batch_id`; receipts create FIFO COGS batches. Reject over-receipt and cross-profile references.

- [x] Write tests for partial receipt, over-receipt rejection and resulting FIFO cost. Run and see failures.
- [x] Implement transactional purchase-order lifecycle and allocation trace. Run focused/full tests. Commit.

### Task 3: Alerts and reimbursement leads

**Files:** Create `src/aloo_seller/operations.py`, `tests/test_operations.py`; extend `store.py` with snapshot-diff alerts, resolution notes, and reimbursement candidate records.

**Interfaces:** `detect_listing_changes(before: ListingSnapshot, after: ListingSnapshot) -> list[AlertEvent]` compares title, price, status and Buy Box fields. `identify_inventory_discrepancy(events: list[InventoryEvent]) -> list[ReimbursementCandidate]` emits only unresolved quantity differences with source evidence. `Store.resolve_alert(id, note)` retains the event and marks it resolved.

- [x] Write tests for price/status changes, unchanged snapshots, duplicate alert suppression, resolution, and incomplete reimbursement evidence. Run and see failures.
- [x] Implement pure rules and persisted events. Run focused/full tests. Commit.

### Task 4: Native inventory and alert views

**Files:** Modify `ui.py`; create `tests/test_operations_ui.py`; update `README.md`.

**Interfaces:** Navigation adds Inventory and Alerts. Inventory lists stock snapshot, forecast inputs/results and purchase orders. Alerts lists source, event, time and resolution. Missing data is visible; no zero-valued fabricated forecast.

- [x] Write offscreen Qt tests for no-data state, forecast result from imported stock and a resolved alert. Run and see failures.
- [x] Implement views, inspect one screenshot under the unslop checklist, run full tests, and commit.

### Task 5: Windows verification

- [x] Run actionlint and full pytest, push to the authorized public Windows build repo, verify executable smoke, download artifact and check SHA-256.
