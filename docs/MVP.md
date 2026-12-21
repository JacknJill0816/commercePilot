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

Proposed product fields:

- Product ID
- Product name
- Category
- Platform
- Market
- Currency
- Price
- Sales count, when available
- Observation timestamp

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
