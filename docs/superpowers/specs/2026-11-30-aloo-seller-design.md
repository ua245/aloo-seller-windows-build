# Aloo Seller: Windows seller operations suite

## Goal and evidence boundary

Build one Windows `.exe` that combines the documented Amazon seller workflows of Helium 10, Jungle Scout, and sellerboard for UK and US marketplaces. The product is an original implementation. It does not claim access to the vendors' private code, algorithms, licensed datasets, or authenticated screens.

REA browser evidence: Helium 10 tools page `ev_a63da235c5a7c28dffe320a6d10395dafe986a340ed10b3b26e4d8811fba1e13`; Jungle Scout home `ev_86aa0d1dab7e95834756882fd12da14ef6b759da0960545abc1c44841a98c7c1`; sellerboard home `ev_3d0dca0a5f28adc50a4ef67bf36edb5bd92195d1de0f141c8e289f91c2bb017b`. The sellerboard public demo returned a robot check (`ev_4d103effa04cef329e0566b3d990d1a3629576bdf2d63da9605810d88cacba6b`). Internal backend behavior remains unknown.

Primary references:

- [Helium 10 tools](https://www.helium10.com/tools/) and [market coverage](https://kb.helium10.com/hc/en-us/articles/360036359334-Which-Tools-Are-Supported-in-Which-Markets)
- [Jungle Scout Catalyst and Cobalt capabilities](https://support.junglescout.com/hc/en-us/articles/37123724151319-Choosing-the-Right-Jungle-Scout-Platform-Catalyst-Cobalt-MCP)
- [sellerboard feature inventory](https://sellerboard.com/) and [repricer behavior](https://help.sellerboard.com/set-up-and-manage-the-sellerboard-repricer/)
- [Amazon SP-API onboarding](https://developer-docs.amazon.com/sp-api/docs/onboarding-overview), [listing APIs](https://developer-docs.amazon.com/sp-api/lang-en_EN/docs/manage-product-listings-guide), and [Amazon Ads API](https://advertising.amazon.com/about-api)
- [Unslop UI skill](https://github.com/heydamir/unslop), CC BY 4.0, by Damir Sokolovsky

## Delivery and operating constraints

- One executable, no separately installed service. Local sync and rule evaluation run only while the app is open.
- Windows 10/11 x64. Build on a Windows runner with PyInstaller one-file mode. The executable creates its SQLite store under the user's application-data folder.
- Account secrets are entered locally, stored through Windows Credential Manager, never printed, embedded in the executable, committed, or sent to Tavily.
- UK and US account/marketplace profiles are separate. Currency, marketplace ID, region endpoint, and time zone are explicit per profile.
- Every metric states its source and observation time: Amazon API, Ads API, imported file, Tavily web source, or calculated. Missing data is shown as unavailable, never fabricated.
- Live Amazon mutations (listing publication, bids, budgets, negative targets, prices) require a user review and confirmation in the app; each result is logged. No test calls to production accounts.
- The app must start and deliver useful local workflows without credentials through manual import and local calculations. It must not present imported or public web data as verified account data.

## Architecture

Python 3.12 with PySide6 for the native UI, SQLite for local state, Pydantic models for normalized data, `httpx` for API requests, and PyInstaller for packaging. A single process hosts a UI thread and bounded worker pool. Sync jobs use an in-process scheduler. Adapters isolate Amazon SP-API, Amazon Ads API, Tavily, and CSV imports from domain logic. Database migrations are versioned and transactional.

The executable has modules for `research`, `keywords`, `listings`, `finance`, `ads`, `inventory`, `operations`, `exports`, and `settings`. Each module exposes a service interface and persists normalized records with marketplace, currency, source, retrieved-at timestamp, and external IDs. Domain computations run on normalized local data. Adapter failures do not erase cached records and are visible in a sync log.

## Feature inventory and acceptance behavior

### Research and market intelligence

- Search Amazon catalog items and filter by category, price, rating, reviews, BSR where returned, seller, fulfillment, and availability. Save products and compare snapshots.
- Import a licensed research dataset when available; use those fields for estimated revenue, unit sales, search volume, keyword rank, and market share only when the import identifies provenance and units. Amazon's own seller and brand analytics can fill supported fields when the account has the required roles. Tavily can discover publicly documented products, suppliers, and trends, with clickable source URLs.
- Opportunity scoring uses disclosed formulas over available fields and exposes the inputs. Missing input leaves the score unavailable rather than assuming zero.
- Competitor watchlists, category/ASIN comparisons, price history from repeated observations, and supplier research notes.

### Keywords and listings

- Keyword lists, deduplication, phrase normalization, coverage against title/bullets/description/backend terms, reverse-ASIN data where a licensed input supplies it, rank snapshots, and gap analysis.
- Listing editor, validation against available Amazon product-type requirements, content audit, version history, and comparison. Publication through Listings Items API only after a review screen; poll/report submission status.
- Profit and fee calculator with explicit price, VAT/tax, landed cost, shipping, referral/FBA/other fees. No unsupported fee claims.

### Finance and profitability

- Import and reconcile orders, settlement/financial events, refunds, advertising spend, COGS batches, and indirect expenses. Produce account, SKU, order, and period P&L, gross/net profit, margin, ROI, TACoS/ACoS when relevant inputs exist.
- FIFO COGS ledger plus fixed and dated cost options; currency-aware calculations and a trace of allocations per order. Reconciliation identifies missing, duplicate, and unmatched transactions.
- Returns and reimbursement candidate review. A candidate is a lead requiring evidence and human action, never a guaranteed claim. Exports include CSV and XLSX.

### Ads

- Import/sync Sponsored Products, Brands, and Display reporting where Ads API permissions permit. Show campaign, ad group, target, keyword, search-term, placement, spend, attributed sales, ACoS, ROAS, and profit impact.
- Rule builder for bid, budget, keyword harvest, and negative-target recommendations. Each rule has a date window, thresholds, minimum sample, caps, preview, and audit log. Automatic application can be enabled per rule only after explicit confirmation, and only while the app is open.

### Inventory and operations

- FBA/FBM stock, inbound, reserved and unavailable quantities; sales velocity and stockout/reorder forecast with editable lead time and safety stock. Purchase orders and COGS batch receipt.
- Alert rules for stockout, listing status/content changes, Buy Box/price, fees, reviews/feedback where available; prioritize, resolve, annotate, and export alerts. Polling cadence respects API rate limits.
- Review-request workflow only through Amazon-supported mechanisms and account permissions; avoid arbitrary buyer email automation.
- Repricer profiles for profit, sales, and liquidation goals, bounded by minimum/maximum price and cost/fee calculations. Show a proposed price and rationale before enabling live updates; keep a price-change log and stop when data is stale.

## UI direction and usability

Unslop direction: product—seller research and operations for Amazon merchants; character—calm, exact, workmanlike; world—ledger and stockroom; moments—profit waterfall and replenishment timeline; signature—small provenance and freshness labels beside metrics. Use quiet neutral surfaces, one restrained accent, 4px spacing rhythm, aligned figures, one icon family, readable tables, no glow/gradients/emoji/cyberpunk styling. Keyboard focus, loading/error/empty states, and source labels must be visible. The UI is secondary to accurate backend behavior.

## Testing and packaging

- Unit tests for currency, FIFO, profit, forecast, opportunity score, keyword coverage, ads rule decisions, and repricer bounds.
- Contract tests with recorded/synthetic API responses and Amazon sandbox endpoints; never production seller data in tests. Test import idempotence and reconciliation.
- Smoke test the packaged Windows `.exe` on a Windows runner: launch, create local DB, import sample file, compute P&L, and close cleanly. Publish the executable as a build artifact with SHA-256 checksum.
- Manual live-account verification needs configured Amazon SP-API/Ads roles and credentials from the owner. Until supplied, live integration status is unverified.

## Implementation slices

1. One-file Windows shell, local database, profile setup, imports, provenance, and sample-data smoke path.
2. Research, keywords, listing audit/editor, and Amazon catalog/listing adapters.
3. Finance, FIFO COGS, inventory forecast, purchase orders, refunds, and alerts.
4. Ads reporting/rules, repricer, review requests, exports, and live-action audit.

Each slice must work end to end before the next. The final release target is all documented feature groups above, with provider-limited fields clearly marked. Exact proprietary estimates and vendor internal algorithms are outside what the supplied sources can establish.
