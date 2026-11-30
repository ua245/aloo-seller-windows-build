# Aloo Seller

A Windows desktop app for Amazon seller records. The current build imports orders, COGS batches and expenses, calculates FIFO profit, saves listing drafts, checks keyword coverage, and searches Amazon's catalog and Tavily web sources after local credential setup. It is an early slice of the [approved suite design](docs/superpowers/specs/2026-11-30-aloo-seller-design.md).

## Run locally

Use Python 3.12 and install `.[dev]`, then run `python -m aloo_seller`. The app creates its SQLite database in the user's application-data folder. The UK and US profiles are separate. No live Amazon connection is in this slice.

## CSV imports

Choose **Import CSV** and select the file type. Amounts are in the selected marketplace currency, with two decimal places. Dates use `YYYY-MM-DD`. Each file is transactional and identical content is imported once per profile and type.

Orders: `order_id,sku,ordered_at,quantity,item_revenue,shipping_revenue,amazon_fees,refunds`

Costs: `sku,received_at,quantity,unit_cost`

Expenses: `expense_id,incurred_at,amount,category,sku` (SKU can be blank)

Missing cost batches leave net profit unavailable. Imported data is labelled as local data rather than Amazon-verified data.

## Connections and research

Open **Settings** and enter the LWA client ID, client secret, refresh token, and Tavily API key for each marketplace profile. Values go to the operating system keyring; on Windows that is Credential Locker. The app does not show the saved values again. An approved SP-API application and the required Catalog Items role are needed for live Amazon search. The Amazon API is queried in the region matching the selected marketplace.

**Research** distinguishes Amazon catalog facts from Tavily web leads. Tavily results include source URLs and are not Amazon sales estimates. **Listings** saves local revisions; it does not publish to Amazon. **Keywords** checks exact normalized phrase coverage against the current listing text.

## Build

The Windows workflow builds `AlooSeller.exe` as one file, runs its smoke mode, and uploads the executable and SHA-256 checksum as the `AlooSeller-windows-x64` artifact. For a local service smoke check: `python -m aloo_seller --smoke /tmp/aloo-smoke`.

UI direction uses [unslop](https://github.com/heydamir/unslop), by Damir Sokolovsky, CC BY 4.0.
