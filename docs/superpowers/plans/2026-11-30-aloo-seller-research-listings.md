# Aloo Seller Research and Listings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add usable keyword/listing analysis and sourced product research to the Windows executable, with Amazon Catalog and Tavily adapters that can run after local credential setup.

**Architecture:** Domain functions operate on local data and never infer proprietary estimates. Adapters use injected HTTP clients so their request and response contracts can be tested without production calls. Credential fields are stored through Windows Credential Locker via `keyring` and never in SQLite; the GUI shows connection state, not secret values.

**Tech Stack:** Existing Python/PySide6/SQLite app, `httpx`, `keyring`, pytest, PyInstaller Windows workflow.

**Spec:** `docs/superpowers/specs/2026-11-30-aloo-seller-design.md`

## Global Constraints

- UK and US marketplace separation remains strict.
- Tavily results are sourced web leads, not sales or search-volume estimates.
- Amazon API calls use the correct EU/NA endpoint, LWA access token, and approved roles. No production calls in tests.
- Secrets stay in Windows Credential Locker and are omitted from logs, SQLite and the packaged executable.
- A publication action needs a user review step; this plan covers listing drafts and analysis only.

---

### Task 1: Keyword sets and listing coverage

**Files:** Create `src/aloo_seller/keywords.py`, `tests/test_keywords.py`; extend `store.py` with keyword lists and listing drafts.

**Interfaces:** `normalize_phrase(text: str) -> str`; `analyze_coverage(title: str, bullets: list[str], description: str, backend_terms: str, keywords: list[str]) -> CoverageReport`. Report exact normalized phrase hits by section, missing phrases, and repeated phrases. Store drafts per profile/SKU with revision number and source.

- [ ] Write tests for Unicode/space normalization, whole-phrase matching, section attribution, and a draft revision round trip. Run them and see missing-feature failures.
- [ ] Implement pure keyword functions and transactional draft persistence. Run focused and full tests. Commit.

### Task 2: Tavily sourced research

**Files:** Create `src/aloo_seller/tavily.py`, `tests/test_tavily.py`; extend `store.py` with research leads.

**Interfaces:** `TavilyResearch(client: httpx.Client, api_key: str).search(query: str, max_results: int = 10) -> list[ResearchLead]`. POST `https://api.tavily.com/search` with bearer token, `search_depth=basic`, no answer/raw content/images. Store title, URL, snippet, source=`tavily`, observed time, and query.

- [ ] Write tests with `httpx.MockTransport` proving request shape, source URL preservation, empty results, and non-200 error without leaking a bearer token. Run to see failure.
- [ ] Implement adapter and persistence. Run focused and full tests. Commit.

### Task 3: Amazon Catalog adapter and local vault

**Files:** Create `src/aloo_seller/amazon.py`, `src/aloo_seller/vault.py`, `tests/test_amazon.py`, `tests/test_vault.py`; extend `pyproject.toml` with `keyring`.

**Interfaces:** `AmazonClient(client: httpx.Client, client_id: str, client_secret: str, refresh_token: str)` obtains LWA access tokens at `https://api.amazon.com/auth/o2/token`, then calls `/catalog/2022-04-01/items` with `marketplaceIds`, `keywords` or ASIN, and `includedData=summaries,salesRanks,images`. `CredentialVault` writes/reads named credentials for a profile through keyring. No credentials are passed to Tavily.

- [ ] Write `httpx.MockTransport` tests for LWA exchange, EU/NA routing, headers, token reuse, error redaction, and a fake keyring adapter. Run to see failures.
- [ ] Implement adapter and vault. Use bounded retries only for 429/5xx and preserve request IDs in errors. Run focused and full tests. Commit.

### Task 4: Native research and listing workspace

**Files:** Modify `src/aloo_seller/ui.py`; create `tests/test_research_ui.py`; update `README.md`.

**Interfaces:** Sidebar navigation opens Overview, Research, Keywords, Listings, and Settings. Research search shows source URLs and observation time; missing credentials show setup instructions. Keywords page accepts a list and listing fields, then displays coverage. Listing drafts save locally. Settings saves secrets through vault using masked fields. All network work stays off the UI thread.

- [ ] Write offscreen Qt tests for navigation, no-credentials state, keyword coverage display, and saved draft. Run to see failures.
- [ ] Implement the screens using the existing neutral palette and unslop direction. Capture and inspect one screenshot, then run the full suite. Commit.

### Task 5: Rebuild Windows executable

**Files:** Modify `.github/workflows/windows-build.yml` only if packaging needs keyring hidden imports; update `README.md` with build link and verified status.

- [x] Run actionlint, full pytest, Linux one-file smoke, then push to the authorized `ua245/aloo-seller-windows-build` repository.
- [x] Wait for Windows tests, build and executable smoke. Download the artifact and verify SHA-256 before reporting the new `.exe`.

## Source contracts

- [Amazon SP-API Catalog Items](https://developer-docs.amazon.com/sp-api/lang-en_EN/docs/manage-product-listings-guide)
- [Amazon SP-API regions](https://developer-docs.amazon.com/sp-api/lang-es_ES/docs/sp-api-endpoints)
- [Tavily Search API](https://docs.tavily.com/documentation/api-reference/endpoint/search)
- [Python keyring Windows backend](https://keyring.readthedocs.io/en/stable/)
