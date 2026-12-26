# commercePilot

commercePilot V0.0.1 is a local Python CLI for exploring historical
product trends in the Philippines, Thailand and Malaysia. It uses
fictional observations stored in SQLite. The rankings demonstrate
the software workflow and provide no evidence of real market demand.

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

## Technology Stack and Future Plans

- Backend: Python (FastAPI planned)
- Frontend: React and TypeScript (planned)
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

## Rank simulated products

Import the sample once using the preceding instructions. From the
repository root, run these PowerShell examples for 1–5 January 2026.
The last example limits the display to two products and supplies the
database path explicitly.

```powershell
Push-Location backend
try {
    ..\.venv\Scripts\python.exe -m commercepilot.cli rank --market PH --start 2026-01-01T00:00:00+08:00 --end 2026-01-06T00:00:00+08:00
    ..\.venv\Scripts\python.exe -m commercepilot.cli rank --market TH --start 2026-01-01T00:00:00+07:00 --end 2026-01-06T00:00:00+07:00
    ..\.venv\Scripts\python.exe -m commercepilot.cli rank --market MY --start 2026-01-01T00:00:00+08:00 --end 2026-01-06T00:00:00+08:00 --top 2 --database ..\data\local\commercepilot.db
} finally {
    Pop-Location
}
```

The command opens an existing database read-only. It selects only
`simulated_sample` observations on the `simulated` platform with the
simulation flag set. Both timestamps require an offset or Z. The start
is inclusive and the end is exclusive. Output shows the UTC window.

Positions follow the [historical ranking policy](docs/TREND_METRICS.md).
Names come from the latest observation in the window. Units shows the
absolute increase in cumulative units sold. Growth is the percentage
increase, shown as N/A for a zero baseline. Coverage shows valid sales
counts / recorded rows / scheduled slots. Only the default demonstration
database has a documented schedule, at local noon on 1–5 January 2026.
For another database or a window extending beyond those local dates,
the third value is N/A. The first two counts still reflect actual rows.

Omit `--top` to see all eligible products. A positive limit affects only
the displayed ranking. Excluded products and reasons remain visible.
Exit codes are 0 for a successful query (including empty results), 1 for
database or data errors, and 2 for invalid arguments.

## Project Status

V0.0.1 is the local simulated MVP. See the [acceptance record](docs/TESTING.md)
for verified behaviour and limitations. No live TikTok Shop access is required.

## Long-term Vision

Develop commercePilot into an intelligent cross-platform
e-commerce analytics solution with automated monitoring,
AI-assisted analysis, and commercial decision support.
