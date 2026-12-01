# Aloo Seller

A Windows desktop app for Amazon seller records. The current build imports orders, COGS batches, expenses and stock snapshots; calculates FIFO profit and stock forecasts; tracks purchase orders and listing alerts; saves listing drafts; checks keyword coverage; and searches Amazon's catalog and Tavily web sources after local credential setup. It is an early slice of the [approved suite design](docs/superpowers/specs/2026-11-30-aloo-seller-design.md).

## Run locally

Use Python 3.12 and install `.[dev]`, then run `python -m aloo_seller`. The app creates its SQLite database in the user's application-data folder. The UK and US profiles are separate. Live catalog search requires the approved SP-API credentials and roles described below; the live connection has not been verified against a seller account yet.

## CSV imports

Choose **Import CSV** and select the file type. Amounts are in the selected marketplace currency, with two decimal places. Dates use `YYYY-MM-DD`. Each file is transactional and identical content is imported once per profile and type.

Orders: `order_id,sku,ordered_at,quantity,item_revenue,shipping_revenue,amazon_fees,refunds`

Costs: `sku,received_at,quantity,unit_cost`

Expenses: `expense_id,incurred_at,amount,category,sku` (SKU can be blank)

Stock: `sku,observed_at,fulfillable,inbound,reserved,unfulfillable` (units are whole, nonnegative numbers)

Missing cost batches leave net profit unavailable. Imported data is labelled as local data rather than Amazon-verified data.

## Inventory and alerts

**Inventory** shows stock observations for the selected marketplace. Enter SKU, daily units, lead days and safety days to calculate cover and a reorder quantity. The result is marked stale when its source snapshot is more than seven days old. No forecast appears without a usable sales velocity. Purchase orders support partial receipts; each receipt creates a cost batch for FIFO accounting.

**Alerts** stores listing changes with source and reference. Resolve an alert with a note while preserving its evidence. The backend can identify inventory discrepancy leads from lost/found events with complete references; these are candidates for human review, not reimbursement claims. Automatic SP-API inventory sync, listing monitoring and reimbursement submission are not wired up in this build.

**Export CSV** writes selected marketplace records with currency and source fields. **Ads** can list Advertising profiles and Sponsored Products campaigns after Ads API credentials are saved in Settings. **Proposals** runs local bid, target, and price recommendations from sourced observations you enter; they require review and never write bids or prices to Amazon.

## Connections and research

Open **Settings** and enter the LWA client ID, client secret, refresh token, and Tavily API key for each marketplace profile. Values go to the operating system keyring; on Windows that is Credential Locker. The app does not show the saved values again. An approved SP-API application and the required Catalog Items role are needed for live Amazon search. The Amazon API is queried in the region matching the selected marketplace.

**Research** distinguishes Amazon catalog facts from Tavily web leads. Tavily results include source URLs and are not Amazon sales estimates. **Listings** saves local revisions; it does not publish to Amazon. **Keywords** checks exact normalized phrase coverage against the current listing text.

## Build

The Windows workflow builds `AlooSeller.exe` as one file, runs its smoke mode, and uploads the executable and SHA-256 checksum as the `AlooSeller-windows-x64` artifact. For a local service smoke check: `python -m aloo_seller --smoke /tmp/aloo-smoke`.

Wine (64-bit): `WINEARCH=win64 /usr/lib/wine/wine64 AlooSeller.exe --smoke Z:\\tmp\\aloo-smoke` verifies import, FIFO profit and local DB creation. The Qt desktop UI still needs a real Windows host (or a Wine prefix with matching VC++/ICU support); Wine 9 without those runtimes fails importing QtWidgets.

UI direction uses [unslop](https://github.com/heydamir/unslop), by Damir Sokolovsky, CC BY 4.0.
