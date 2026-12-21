# M2.1 — Data source evaluation

Reviewed 21 December 2026 for [V0.0.1](MVP.md).

**Approved strategy.** Use clearly labelled, reproducible simulated observations
for the local pipeline. Prioritise Bestsellers for a future authorised market
data evaluation. Use Search Products only for a consenting shop's catalogue.
Neither API was verified to supply exact historical product sales across all
three markets.

## Evidence and limits

Direct access to the Bestsellers, analytics update and Access Scopes links returned JavaScript
shells. The Search Products page could not be opened directly. Search-indexed
text from the official pages was readable, including only part of the
Search Products reference. The links below identify the original sources.

**Verified** means stated in the accessible official text or project documents.
No live API, account eligibility or regional access was tested. **Unverified**
means the evidence was insufficient, including where a field might exist but
was absent from the available excerpt. Recommendations are project judgements.

## Market coverage

| Candidate | Philippines (PH) | Thailand (TH) | Malaysia (MY) |
| --- | --- | --- | --- |
| Bestsellers | Unverified | Unverified | Unverified |
| Search Products | Unverified | Unverified | Unverified |
| Access Scopes | App-specific, unverified | App-specific, unverified | App-specific, unverified |
| Local simulation | Proposed | Proposed | Proposed |
| Authorised web scraping | Unverified | Unverified | Unverified |
| Permitted CSV imports | File-dependent | File-dependent | File-dependent |

For each country, confirm endpoint availability and the app's permissions
separately. A seller's authorisation in one market does not establish access
to the other two. Simulated coverage makes no claim about real market activity.

## 1. TikTok Shop Bestsellers Analytics OpenAPI

[Official launch notice, 14 April 2026](https://partner.tiktokshop.com/docv2/page/3dk9557y)

**Verified**

- Get Bestselling Products (version 202511) ranks up to 100 products by
  gross merchandise value (GMV) in the seller's registered market. GMV is
  reported in ranges with a random offset. Currency options are USD and local.
- The notice lists 1-day, 7-day and 30-day aggregation windows. The later
  update below addresses publication timing separately.
- Software vendors and sellers can request the public Bestsellers scope.
  Access requires a seller OAuth token.

**Unverified.** Product identifiers, titles, category, price, unit sales,
timestamp fields, exact publication hour, historical retention, quotas, fees and
eligibility for this personal project require confirmation.

**V0.0.1 fit.** Best candidate for market rankings, subject to access.
Compare rank movement only if stable product IDs and comparable periods are
confirmed. A product leaving the top 100 has unknown performance. Recording
zero sales would distort growth. Avoid computing exact growth from GMV range
midpoints or inferring unit sales from GMV.

### Follow-up analytics update

**Verified in the [official analytics update](https://partner.tiktokshop.com/docv2/page/kpkfccsa).**
The update covers Shop Product Performance and Shop Video Performance
(202605), plus Bestselling Products (202511), which gains product images.
All require seller OAuth. The first two use the TikTok Shop Analytics scope,
while Bestselling Products uses TikTok Shop Bestsellers.

- **T-1 availability** means Monday's data is reported as available on
  Tuesday. Query dates follow the shop's registered time zone. This applies
  to the three named analytics APIs, with no equivalent claim for Search
  Products, CSV files or web pages.
- The update reports maximum query spans of 180–365 days depending on the
  API. This does not guarantee historical retention or establish the exact
  limit for Bestselling Products.
- The privacy rule applies specifically to Bestselling Products in this
  update. Its GMV ranges include a random offset. A change in the reported
  band alone cannot establish the direction or size of a sales change.

**Implications.** Compare complete periods of equal length in the same
market and local time zone. Keep the period observed separate from the time
of retrieval. Exclude an unpublished day from growth calculations and
label results with the last available date. Avoid intraday trend claims.

**Coverage uncertainty.** The launch notice describes a seller's market,
while the update describes shop-scoped access across all three APIs.
Confirm the actual ranking population before calling it market-wide.

## 2. TikTok Shop Search Products

[Official Search Products reference](https://partner.tiktokshop.com/docv2/page/6503081a56e2bb0289dd6d7d)
and [Product API Solution Guide](https://partner.tiktokshop.com/docv2/page/solution-guidance-product-api)

**Verified**

- Search Products (version 202309) locates existing shop products and returns
  basic properties including a product ID. Seller SKU codes can filter a
  search. The reference directs developers to Get Product for more detail.
- The reference requires an app key, a seller access token and Product Basic
  permission (`seller.product.basic`). The app needs seller authorisation.

**Unverified.** The partial response documentation did not establish title,
category, price, currency, sales counts, GMV or historical observations.
Refresh delay, past catalogue versions, full signing requirements, developer
approval criteria, quotas and charges remain unconfirmed.

**V0.0.1 fit.** Potential source of catalogue identifiers for a participating
shop. A seller's listings cannot establish market-wide demand. Repeated
permitted snapshots could build local history from collection onward, but
catalogue changes alone cannot establish sales growth.

## 3. TikTok Shop API Access Scopes

[Official access scope guide](https://partner.tiktokshop.com/docv2/page/64f19916cb677b0286e76d9d)

**Verified.** This guide explains permissions. It supplies no product fields,
metrics or observations, so freshness and historical coverage do not apply.
Public scope availability depends on app market, type and category. Sellers
must authorise access to shop data. Sensitive custom scopes require an
application. The guide directs developers to Partner Console → App & Service
→ Manage → Manage API to check an app's available scopes.

**Unverified.** No app-specific entitlements, approval timelines, developer
onboarding costs or scope fees were confirmed.

**V0.0.1 fit.** Use this guide to check eligibility before integration.
Confirm the minimum required permissions for each endpoint and market.
Public scope classification alone does not grant anonymous access.

## 4. Simulated product datasets

**Verified project basis.** [AGENTS.md](../AGENTS.md) and the [MVP](MVP.md)
permit clearly identified simulation. The repository contains no product
dataset at this review. The following is a proposal for later development.

- Use fixed, fictional product IDs, names, categories, platform, market,
  currency, prices and observation times. Include synthetic sales counts
  where needed to test calculations. Keep simulated provenance visible in
  storage and CLI output. Never present these values as observed performance.
- Cover PH, TH and MY independently with repeat observations at known times.
  Include missing counts, zero baselines and invalid records. Fixed history
  supports repeatable tests and has no live freshness.
- Locally authored fixtures need no developer account, credentials or API
  quota. Expected additional service cost is $0 using the existing environment.

**V0.0.1 fit.** Suitable for validating ingestion, SQLite history, growth
calculations and ranking by market. **Simulated data validates the software
pipeline. It cannot establish actual market demand.** It also cannot verify
platform access, response formats or publication latency.

## 5. Authorised web scraping

**Conditional assessment.** No permission to scrape TikTok Shop was
verified in PH, TH or MY. Public visibility alone does not establish
permission. Consider only sources that explicitly allow automated collection
and the intended reuse. Check permitted pages, authentication, request
limits and retention before collection. Never bypass access controls.

- Possible observations include visible product names, displayed prices
  and list positions. No specific fields, exact sales counts or update
  schedule are confirmed. Page position may reflect personalisation or ads.
- A capture documents what was visible at that time. Earlier observations
  require a permitted archive or prior captures. Layout changes can break
  extraction and create gaps that resemble demand changes.
- **V0.0.1 fit.** Defer. Permissions, infrastructure costs and maintenance
  effort remain uncertain. No pages were scraped.

## 6. Permitted CSV imports

**Conditional assessment.** No actual export, licence or sample file was
verified. A CSV is a delivery format. Its source determines coverage,
permitted use and accuracy. For each market, verify the provider's authority
to share the data and permission to store and analyse it locally.

- Accept only documented columns. Potential inputs include product IDs,
  names, market, price, currency, observation dates and explicitly defined
  metrics. Check units, date conventions, duplicate rows and missing values.
  Exclude credentials and unnecessary personal information.
- Local file reading needs no platform token. Obtaining an export may
  require seller access or a licence. No additional service is expected
  for an existing permitted file. Acquisition costs remain unknown.
- Freshness follows the source's reporting cutoff and export schedule.
  A single undated snapshot cannot support historical growth. Require
  dated periods or comparable successive exports for trend analysis.
- **V0.0.1 fit.** Prefer this as the first real-data trial if a suitable
  file becomes available. A single seller's export represents that seller.
  Keep the approved simulation workflow independent of file availability.

## Metric interpretation

These rules apply across sources. Never substitute one metric for another.

| Observation | Interpretation and permitted comparison |
| --- | --- |
| Exact sales count | Use only explicitly defined units sold. Check period totals versus cumulative counters and returns treatment. Orders may contain multiple units. Compare like-for-like counts only. |
| GMV range | Preserve the reported interval, currency and privacy qualification. Do not use its midpoint as exact revenue or divide by price to estimate units. |
| Product ranking | An ordinal position within a defined list. Moving from 10th to 5th improves rank by five places. It says nothing conclusive about sales volume. |
| Missing metric | Keep unavailable values distinct from observed zero. Record the reason when known, such as pending publication or absence from the top 100. Skip unsupported comparisons. |

For a verified zero baseline, percentage growth is undefined. Report the
absolute change where possible. Keep rankings based on different measures
separate and label the measure and population used.

## Recommended adapter strategy

Follow the [modular monolith](ARCHITECTURE.md) with a small common input
boundary inside the backend. This is design guidance only.

1. Start with a deterministic simulation adapter. Preserve a simulated
   label through storage, analysis and CLI output. Never pool simulated
   observations with real observations in a ranking.
2. Add separate readers for permitted CSV files and authorised APIs when
   approved. Keep source-specific access, parsing and field mapping in
   each adapter. Consider a web reader only after explicit permission.
3. Pass observations to shared validation with source, market, population,
   time window, retrieval time, metric meaning and availability intact.
   Preserve source identifiers to avoid merging unrelated products.
4. Keep persistence and calculations outside adapters. Select analyses
   according to the available metrics. A rank-only source can support
   rank movement without supplying sales growth.

## Conditions for using live data

Before adopting either API, confirm the current response contract, metric
definitions, update delay and retention window for each intended market.
Check that authorisation and terms permit local historical storage, analysis
and display. Keep seller data and credentials out of the public repository.
Verify quotas and total monthly operating costs against the
[$20 project limit](REQUIREMENTS.md). Unknown fees cannot be budgeted as zero.
Seek approval before introducing any paid service. Until those checks pass,
keep the MVP reproducible offline.
