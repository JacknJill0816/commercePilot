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

Handle platform-specific data access and convert
incoming data into a standardised format.

### 3.2 Data Processing

Responsible for data validation, cleaning,
normalisation, and transformation.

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
