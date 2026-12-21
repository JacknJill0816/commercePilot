# commercePilot

An AI-powered e-commerce intelligence platform designed
to help businesses track product trends, analyse market
data, and make informed commercial decisions across
multiple e-commerce platforms.

## Project Objectives

- Identify emerging and trending products.
- Monitor historical product performance.
- Analyse product trends across different markets.
- Provide AI-powered commercial insights.
- Support data-driven product selection.

## Initial Scope

- Platform: TikTok Shop
- Markets: Philippines, Thailand, and Malaysia
- Future support for additional e-commerce platforms.

## Technology Stack

- Backend: Python, FastAPI
- Frontend: React, TypeScript
- Database: SQLite, PostgreSQL (planned)
- AI Agent Framework: LangGraph (under evaluation)
- Architecture: Modular Monolith

## MVP — V0.0.1

- Product data collection or simulated data ingestion.
- Data standardisation.
- Historical data storage.
- Product trend analysis.
- Product ranking by market.

## Windows development setup

The Windows development environment has been verified with Python 3.14.2.
Python 3.12 is the declared minimum, but its compatibility remains untested.

From the repository root in PowerShell, create the environment once.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Run these checks after setup or whenever you want to verify the environment.

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest
```

Calling the environment's interpreter directly avoids activation and
PowerShell execution policy changes. Pytest uses `pyproject.toml` to find
tests in `backend/tests` and import the local package from `backend`.

## Import the simulated history

After setup, run this from the repository root in PowerShell.

```powershell
Push-Location backend
try {
    ..\.venv\Scripts\python.exe -m commercepilot.ingestion
} finally {
    Pop-Location
}
```

The command loads the [fictional sample](data/sample/README.md) into
`data/local/commercepilot.db`. Git ignores this local file. An empty database
receives 12 products and 59 observations. Running the command again skips
all 59 stored matches. See the [ingestion checks](docs/DATABASE_SCHEMA.md#local-simulated-ingestion)
for the verified results and duplicate counts.

## Project Status

Currently in the initial planning and development stage.

## Long-term Vision

Develop commercePilot into an intelligent cross-platform
e-commerce analytics solution with automated monitoring,
AI-assisted analysis, and commercial decision support.
