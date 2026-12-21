# System Architecture

## 1. Architectural Approach

commercePilot adopts a Modular Monolith architecture.

The backend operates as a single application while
maintaining clear internal boundaries between modules.

This approach reduces operational complexity while
supporting incremental development and future expansion.

## 2. Technology Stack

| Layer | Technology |
|---|---|
| Backend language | Python |
| API framework | FastAPI |
| Frontend | React and TypeScript |
| Initial database | SQLite |
| Future database | PostgreSQL |
| AI Agent | LangGraph (under evaluation) |
| Testing | pytest |
| Version control | Git and GitHub |
| Containerisation | Docker (planned) |

## 3. Core Modules

### 3.1 Platform Adapters

[PlatformAdapter](../backend/commercepilot/adapters.py) defines the abstract
method `load_observations() -> list[ProductObservation]`. Each implementation
handles its own input format and delegates field validation to the
[models](../backend/commercepilot/models.py).

With the repository's `backend` directory on the Python import path and the
repository root as the working directory, load the [sample](../data/sample/README.md)
as follows.

```python
from commercepilot.adapters import SimulatedJsonAdapter

adapter = SimulatedJsonAdapter("data/sample/simulated_products.json")
observations = adapter.load_observations()
```

The adapter accepts a local string or Path and reads the UTF-8 JSON array
on each call. It preserves input order, the source label and product identity.
Each row must explicitly set `is_simulated` to true and `product.platform`
to `simulated`. Prices convert directly from strings to Decimal. ISO timestamps
retain their offsets. Omitted or null sales counts and rankings become None.
An empty array returns an empty list. Missing days and counter resets pass
through without correction.

File errors propagate as OSError subclasses such as FileNotFoundError.
Invalid encoding, malformed JSON or an invalid structure raises ValueError
with the path. JSON syntax errors include line and column. The first invalid
record stops loading with its one-based record number and underlying reason.
No partial list is returned.

### 3.2 Data Processing

After adapter and model validation, call
[`clean_observations`](../backend/commercepilot/cleaning.py) on an iterable
of ProductObservation objects. On success it returns `(cleaned, report)`. The input
objects stay unchanged. Inspect the CleaningReport before using the results.

1. Identify records by platform, market, product ID, timestamp and data source. Together
   these form the observation key. Compare timestamps as UTC instants while
   preserving the original offset on retained records.
2. Within a key, compare name, category, numeric price, currency, cumulative
   sales, ranking and simulation flag. Count each repeated copy in
   `duplicates_removed`, keeping the first identical copy.
3. On the first disagreement, stop reading and raise `ObservationConflictError`
   (a ValueError). No partial list or report is returned. The exception's
   `identity` contains the product identity, UTC timestamp and data source.
   Its `differences` maps each changed field to the original and conflicting
   values, in that order. If the batch passes, sort by the observation key.
4. Within each product and source, compare each known cumulative count with
   the last known count. A drop adds a previous/current pair to
   `sales_decreases`. This may indicate a reset or a data anomaly.
   Each currency switch between consecutive retained snapshots adds a pair
   to `currency_changes`. Both checks preserve the observations as received.

The cleaner leaves missing measurements and calendar gaps untouched.
It performs no currency conversion or counter correction. Use separate
source labels for simulated and real histories. Checks apply within the
supplied batch only.

### 3.3 Data Storage

Responsible for database operations and historical
product observations.

### 3.4 Trend Analytics

Calculate product growth metrics, identify trends,
and generate market-specific rankings.

### 3.5 Profit Calculator

Estimate product costs, revenue, fees, and profit.

Planned for a later milestone.

### 3.6 AI Agent

Use analytical results to generate explanations
and coordinate supported business analysis tools.

Planned for a later milestone.

### 3.7 Monitoring

Support scheduled data collection, trend monitoring,
reports, and notifications.

Planned for a later milestone.

### 3.8 API Layer

Expose backend functionality through FastAPI.

### 3.9 Frontend

Provide an interactive dashboard for product
research and market analysis.

## 4. Initial Data Flow

~~~text
Data Source
    -> Platform Adapter
    -> Data Processing
    -> Data Storage
    -> Trend Analytics
    -> Product Ranking
~~~

## 5. Design Principles

- Separation of Concerns
- Single Responsibility Principle
- Dependency Inversion
- Loose Coupling
- High Cohesion
- Incremental Development

## 6. Architecture Constraints

- Avoid microservices during initial development.
- Avoid unnecessary infrastructure and dependencies.
- Keep platform-specific logic separate from analytics.
- Keep core business logic independent of the UI.
- Support local development and testing.
- Introduce additional components only when required.

## 7. Future Extensibility

The architecture should support:

- Additional e-commerce platforms.
- Additional countries and markets.
- Migration from SQLite to PostgreSQL.
- Scheduled background processing.
- AI-assisted workflows.
- Future SaaS deployment.
