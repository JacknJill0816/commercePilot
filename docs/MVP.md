# Minimum Viable Product

## 1. Version

V0.0.1

## 2. Objective

Validate the feasibility of collecting, standardising,
storing, and analysing e-commerce product data to
identify emerging product trends.

## 3. Scope

### Supported Platform

- TikTok Shop

### Supported Markets

- Philippines (PH)
- Thailand (TH)
- Malaysia (MY)

## 4. Core Features

### 4.1 Data Ingestion

- Import product data from an authorised data source
  or a simulated dataset.
- Validate incoming product records.
- Handle missing or invalid values.

### 4.2 Data Standardisation

Transform incoming records into a consistent schema.

The [standardised models](../backend/commercepilot/models.py) are immutable
dataclasses constructed with named arguments. Required text fields must
be nonempty and free of leading or trailing whitespace.

**Product** represents a listing. Its identity, equality and hash use
`(platform, market, product_id)`. Platform and ID are case-sensitive strings.
IDs preserve leading zeros. Changes to `name` or `category` preserve identity.
Market codes use two uppercase ASCII letters (initially PH, TH and MY).

**ProductObservation** references a `Product` through `product`. Read
`observation.product.identity` to group snapshots. Each snapshot requires:

- `observed_at`, a timezone-aware datetime for the measurement time.
- `price`, a finite, nonnegative Decimal. Zero requires an observed zero
  price. A missing price cannot form a complete V0.0.1 snapshot.
- `currency`, three uppercase ASCII letters. Code checks validate format
  only, allowing other platforms and currencies without model changes.
- `data_source`, a source label, and `is_simulated`, an explicit boolean.
  Keep simulated and real observations separate even for matching identities.

Two independent measurements default to `None` when unavailable:

- `sales_count` means **cumulative units sold** as of `observed_at` in
  V0.0.1. It accepts whole numbers starting at zero. Leave it unavailable
  for order counts, interval totals or unclear counter definitions.
- `ranking` is the source's position in a list, starting at 1. It is
  independent of the trend ranking the pipeline will later calculate.

Neither measurement accepts a GMV range. Follow the
[metric interpretation rules](DATA_SOURCES.md#metric-interpretation).
Models validate individual records. [Observation cleaning](ARCHITECTURE.md#32-data-processing)
removes exact duplicates and rejects the entire batch on the first
conflicting observation. Possible counter resets and currency changes
produce warnings without removing observations.

### 4.3 Data Storage

- Store product information in SQLite.
- Maintain historical product observations.
- Support retrieval by product and market.

### 4.4 Trend Analysis

- Compare historical product observations.
- Calculate growth using available performance metrics.
- Handle missing data and zero-value baselines.
- Identify products showing positive growth.

### 4.5 Product Ranking

- Rank products by a defined trend metric.
- Allow filtering by market.
- Display the ranking through a command-line interface.

## 5. Out of Scope

The following features are excluded from V0.0.1:

- Web-based user interface
- AI agents
- Additional e-commerce platforms
- Profit estimation
- Automated notifications
- User authentication
- Payment and subscription systems
- Cloud deployment

## 6. Acceptance Criteria

V0.0.1 is considered complete when:

- Product data can be imported successfully.
- Invalid records are handled appropriately.
- Standardised records are stored in SQLite.
- Historical observations can be retrieved.
- Product growth can be calculated correctly.
- Products can be ranked and filtered by market.
- Core analytical functions pass unit tests.
- Simulated data is clearly identified.
- The complete workflow can run locally.

## 7. Expected Deliverable

A functional Python-based data pipeline capable of
generating market-specific product trend rankings
using reproducible input data.
