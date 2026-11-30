# Aloo Seller Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a working, single-file Windows executable with local UK/US profiles, provenance-aware CSV import, FIFO profit calculation, and a restrained desktop dashboard.

**Architecture:** Python modules separate persisted records, calculations, imports, and UI. SQLite persists all user data under the Windows application-data folder. A PySide6 UI calls services on a worker thread; Windows CI packages one `.exe` and runs a smoke test.

**Tech Stack:** Python 3.12, PySide6, SQLite, Pydantic, pytest, PyInstaller, GitHub Actions Windows runner.

**Spec:** `docs/superpowers/specs/2026-11-30-aloo-seller-design.md`

## Global Constraints

- Windows 10/11 x64; one `.exe`, no separately installed service.
- UK `A1F83G8C2ARO7P`/GBP and US `ATVPDKIKX0DER`/USD profiles are separate.
- Data sources and observation times appear with every metric; missing values are unavailable.
- No production API calls in tests and no secrets in the repository or executable.
- UI follows the unslop direction in the spec: calm, exact, workmanlike; quiet chrome; no cyberpunk effects.
- This plan covers slice 1 only. Later plans cover research, listings, ads, inventory, alerts, and automation.

---

## File map

- `pyproject.toml`: package metadata and pinned dependency ranges.
- `src/aloo_seller/__main__.py`: CLI and GUI entry point.
- `src/aloo_seller/models.py`: typed marketplace, product, order, cost, expense and provenance models.
- `src/aloo_seller/store.py`: SQLite schema, transactions, inserts and read queries.
- `src/aloo_seller/imports.py`: deterministic CSV parser, validation and duplicate tracking.
- `src/aloo_seller/finance.py`: Decimal-based FIFO allocation and P&L.
- `src/aloo_seller/ui.py`: native main window, import action and dashboard.
- `tests/test_store.py`, `tests/test_imports.py`, `tests/test_finance.py`, `tests/test_smoke.py`: behavior tests.
- `.github/workflows/windows-build.yml`: Windows package and smoke pipeline.
- `README.md`: use, data contract, build and limitations.

### Task 1: Persistence and provenance

**Files:** Create `pyproject.toml`, `src/aloo_seller/__init__.py`, `src/aloo_seller/models.py`, `src/aloo_seller/store.py`, `tests/test_store.py`.

**Interfaces:** `Store(path: Path)`, `Store.add_profile(profile: MarketplaceProfile)`, `Store.add_product(product: Product)`, `Store.list_profiles()`, `Store.list_products(profile_id: str)`, `Store.record_import(import_id: str, digest: str, kind: str) -> bool`. `MarketplaceProfile` holds `id`, `marketplace_id`, `currency`, `name`; `Provenance` holds `source`, `observed_at`, `reference`.

- [ ] Write `test_store.py`: create a temporary SQLite store, add UK and US profiles, add a UK product, assert only UK query returns it; record one digest twice and assert first `True`, second `False`; reopen the store and assert rows persist.
- [ ] Run `python -m pytest tests/test_store.py -q`; confirm failure from missing modules.
- [ ] Implement models with Pydantic validation for marketplace IDs and currencies, and store with `PRAGMA foreign_keys=ON`, schema version table, unique source IDs, and explicit transactions.
- [ ] Run `python -m pytest tests/test_store.py -q`; confirm pass. Commit task.

### Task 2: Deterministic CSV imports

**Files:** Create `src/aloo_seller/imports.py`, `tests/test_imports.py`; extend `models.py` and `store.py` with `orders`, `cost_batches`, `expenses` tables and typed queries.

**Interfaces:** `import_csv(store: Store, profile_id: str, kind: Literal['orders','costs','expenses'], path: Path) -> ImportResult`; headers for orders are `order_id,sku,ordered_at,quantity,item_revenue,shipping_revenue,amazon_fees,refunds`; costs are `sku,received_at,quantity,unit_cost`; expenses are `expense_id,incurred_at,amount,category,sku` with blank SKU for account-level expense. Money is stored in integer minor units. `ImportResult` returns accepted, rejected row numbers/reasons, and duplicate-file flag.

- [ ] Write `test_imports.py`: import valid orders/costs/expenses into UK profile; assert exact rows, CSV source and timestamp; re-import same bytes and assert duplicate with unchanged row count; supply malformed quantity and assert row rejection without partial writes.
- [ ] Run the test and confirm failure.
- [ ] Implement UTF-8-SIG CSV reading, required-header validation, SHA-256 content digest scoped to profile and kind, Decimal-to-minor-unit conversion, ISO date parsing, and one transaction per file.
- [ ] Run the test and confirm pass. Commit task.

### Task 3: FIFO P&L with trace

**Files:** Create `src/aloo_seller/finance.py`, `tests/test_finance.py`.

**Interfaces:** `calculate_profit(store: Store, profile_id: str, start: date, end: date) -> ProfitReport`; `ProfitReport` contains revenue, fees, refunds, COGS, expenses, net_profit, margin_percent or `None`, and per-SKU rows. `allocate_fifo(cost_batches, sales) -> allocations` reports batch source and units, and marks missing-cost units unpriced rather than assigning zero.

- [ ] Write `test_finance.py`: two cost batches at different prices and three sold units spanning both batches; assert FIFO cost and allocation trace. Add a refund and account expense; assert `net = revenue - fees - refunds - COGS - expenses`. Assert margin is unavailable at zero revenue and profit is unavailable when sold units lack cost coverage.
- [ ] Run the test and confirm failure.
- [ ] Implement in integer minor units with sorted `(received_at, id)` batches and `(ordered_at, order_id)` sales. Reject cross-profile and currency mixing. Keep unresolved cost visible in report status.
- [ ] Run the test and confirm pass. Commit task.

### Task 4: Single-process GUI and local smoke

**Files:** Create `src/aloo_seller/__main__.py`, `src/aloo_seller/ui.py`, `tests/test_smoke.py`, `README.md`.

**Interfaces:** `python -m aloo_seller` launches the UI; `python -m aloo_seller --smoke <temp-dir>` creates a UK profile, imports bundled fixture rows via service calls, computes a known profit and exits 0 without showing a window. GUI paths use `QStandardPaths.AppDataLocation` when no override is passed.

- [ ] Write `test_smoke.py` to invoke `--smoke` in a subprocess and assert zero exit and a created SQLite file.
- [ ] Run the test and confirm failure.
- [ ] Implement a fixed 4px spacing scale, neutral palette, one accent, readable source/freshness labels, sidebar profile switcher, import dialog, summary figures and order table. Keep operations in a worker and surface validation errors as row-specific messages. Create a short README with the CSV contract and build instructions.
- [ ] Run `QT_QPA_PLATFORM=offscreen python -m pytest tests/test_smoke.py -q` and the full suite; confirm pass. Commit task.

### Task 5: Windows one-file packaging

**Files:** Create `.github/workflows/windows-build.yml`; modify `README.md` with artifact retrieval.

**Interfaces:** CI installs package, runs pytest, builds `dist/AlooSeller.exe` with `pyinstaller --onefile --windowed --name AlooSeller --paths src src/aloo_seller/__main__.py`, runs `dist/AlooSeller.exe --smoke $env:RUNNER_TEMP\aloo-smoke`, computes SHA-256, and uploads exe plus checksum.

- [ ] Add workflow triggered by push and manual dispatch on `windows-2022`, Python 3.12. Pin checkout/setup-python/upload-artifact major versions and install exact build/test extras.
- [ ] Verify workflow YAML parses locally and run the Linux smoke/test suite. Commit task.
- [ ] Push to a user-selected private GitHub repository only when the build destination is known; trigger the Windows job, inspect its logs and downloaded artifact, and record the checksum. A local Linux run alone does not satisfy the `.exe` acceptance criterion.

## Self-review

- Each task produces a testable artifact and defines the next task's interfaces.
- The first executable is useful offline through CSV import and accurate local profit calculations.
- Live Amazon/Tavily connectors and the remaining feature families are reserved for later plans from the approved master spec.
