# SQLite schema and initialisation

The approved M3.1 design covers the [V0.0.1 storage requirements](MVP.md#43-data-storage).
M3.2 implements connection and schema setup in
[database.py](../backend/commercepilot/database.py). M3.3 adds atomic batch
writes in [repositories.py](../backend/commercepilot/repositories.py).
M3.4 connects the adapter, cleaner and repository in
[ingestion.py](../backend/commercepilot/ingestion.py).

## Setup and ownership

From the repository root in PowerShell, run `.\.venv\Scripts\python.exe -m pytest backend/tests/test_database.py`
to verify setup. For an interactive example, start
`..\.venv\Scripts\python.exe` from the `backend` directory and enter:

```python
from contextlib import closing
from commercepilot.database import connect_database, initialise_schema

with closing(connect_database(":memory:")) as db:
    initialise_schema(db)
    row = db.execute("SELECT count(*) AS total FROM products").fetchone()
    print(row["total"])
```

Pass a string or pathlib.Path instead of `:memory:` to open or create a
file in an existing directory. Relative paths use the working directory.
Each in-memory connection has its own database, discarded on close.
Rows support column names and positional indexes through sqlite3.Row.
The caller owns the returned connection. Use `closing` or call `db.close()`
in a finally block. A bare `with db:` leaves the connection open.

The connection uses `autocommit=True`. Outside explicit transactions,
statements commit individually. For grouped changes use SQL BEGIN, COMMIT
and ROLLBACK. Python's connection commit and rollback methods have no
effect in this mode. Setup rejects an active caller transaction before
making any changes.

Initialisation runs the three definitions below with `IF NOT EXISTS`
inside one `BEGIN IMMEDIATE` transaction. A failure rolls back any active
setup transaction and propagates the exception. A new empty file may
remain. Repeating setup preserves existing data. It does not migrate or
verify the definitions of existing objects with matching names.

SQLite open errors propagate with path context. Unsupported runtimes
and unavailable foreign key enforcement raise RuntimeError. A failure
during connection configuration closes the connection before propagating.

## Relationships

```mermaid
erDiagram
    products ||--o{ product_observations : has
    products {
        TEXT platform PK
        TEXT market PK
        TEXT product_id PK
    }
    product_observations {
        TEXT platform PK,FK
        TEXT market PK,FK
        TEXT product_id PK,FK
        TEXT observed_at_utc PK
        TEXT data_source PK
        TEXT name
        TEXT category
        TEXT observed_at_original
        TEXT price
        TEXT currency
        INTEGER sales_count
        INTEGER ranking
        INTEGER is_simulated
    }
```

Each observation belongs to exactly one listing. The parent stores only
the stable identity. Reusing an ID in a different market or platform creates
a different listing. Names and categories can change over time, so each
snapshot carries its own values. A parent row alone cannot reconstruct a
complete Python Product. For a current description, select the latest
snapshot for the intended source.

## Approved SQLite definitions

Use STRICT tables to constrain stored types. This requires SQLite 3.37.0
or later. The project environment reports SQLite 3.50.4. Enable and verify
`PRAGMA foreign_keys = ON` on every connection before any transaction.

```sql
CREATE TABLE products (
    platform   TEXT NOT NULL CHECK (platform <> '' AND platform = trim(platform)),
    market     TEXT NOT NULL CHECK (market GLOB '[A-Z][A-Z]'),
    product_id TEXT NOT NULL CHECK (product_id <> '' AND product_id = trim(product_id)),
    PRIMARY KEY (platform, market, product_id)
) STRICT;

CREATE TABLE product_observations (
    platform             TEXT NOT NULL,
    market               TEXT NOT NULL,
    product_id           TEXT NOT NULL,
    observed_at_utc      TEXT NOT NULL CHECK (
        length(observed_at_utc) = 27 AND
        observed_at_utc GLOB '????-??-??T??:??:??.??????Z' AND
        observed_at_utc NOT GLOB '*[^0-9T:Z.-]*'
    ),
    data_source          TEXT NOT NULL CHECK (
        data_source <> '' AND data_source = trim(data_source)
    ),
    name                 TEXT NOT NULL CHECK (name <> '' AND name = trim(name)),
    category             TEXT NOT NULL CHECK (category <> '' AND category = trim(category)),
    observed_at_original TEXT NOT NULL CHECK (length(observed_at_original) > 0),
    price                TEXT NOT NULL CHECK (
        price GLOB '*[0-9]*' AND price NOT GLOB '*[^0-9.Ee+-]*'
    ),
    currency             TEXT NOT NULL CHECK (currency GLOB '[A-Z][A-Z][A-Z]'),
    sales_count          INTEGER CHECK (sales_count IS NULL OR sales_count >= 0),
    ranking              INTEGER CHECK (ranking IS NULL OR ranking >= 1),
    is_simulated         INTEGER NOT NULL CHECK (is_simulated IN (0, 1)),
    PRIMARY KEY (platform, market, product_id, observed_at_utc, data_source),
    FOREIGN KEY (platform, market, product_id)
        REFERENCES products (platform, market, product_id)
        ON UPDATE RESTRICT ON DELETE RESTRICT
) STRICT;

CREATE INDEX idx_observations_market_time
    ON product_observations (market, observed_at_utc);
```

The foreign key enforces all three identity fields together and prevents
changing or deleting a referenced parent. Direct observation edits remain
technically possible. The repository is append-only. No triggers or
automatic corrections are proposed.

## Python mapping and integrity rules

Map validated [models](../backend/commercepilot/models.py) after
[cleaning](../backend/commercepilot/cleaning.py). Use explicit parameter
binding for all values. Reconstruct Product from the observation's identity,
name and category, then construct ProductObservation with that Product.

| SQLite fields | Python mapping and meaning |
| --- | --- |
| `platform`, `market`, `product_id` | Copy `product.identity` into both tables as case-sensitive strings. Preserve IDs such as `001`. Markets start with PH, TH and MY. |
| `name`, `category` | Copy the observed `product.name` and `product.category` exactly. |
| `observed_at_utc` | Convert `observed_at` to UTC, use ISO format with six fractional digits and replace the trailing `+00:00` with `Z`. Fixed width supports chronological text ordering. |
| `observed_at_original` | Store `observed_at.isoformat()` with its original offset. Read with `datetime.fromisoformat` and verify its canonical UTC key matches the stored key. |
| `data_source` | Preserve the source label exactly. Two sources can report the same listing at the same instant. |
| `price` | Bind `str(observation.price)` as TEXT. Reconstruct with `Decimal(text)`. Allow a measured zero. Reject negative or non-finite amounts. |
| `currency` | Preserve the three-letter uppercase currency. No conversion or market-based default. |
| `sales_count` | Cumulative units sold, including observed zero. Unknown is Python `None` and SQL NULL. |
| `ranking` | One-based source position or NULL. Never substitute sales, rank or GMV ranges for each other. |
| `is_simulated` | Bind the required boolean as 1 for simulated or 0 for real. Convert back to bool. Preserve the flag separately from the source label. |

For example, the [sample](../data/sample/README.md) timestamp
`2026-01-01T12:00:00+08:00` yields `2026-01-01T04:00:00.000000Z`.
The model retains the instant and offset. Original JSON spelling, such as
`Z` versus `+00:00`, is already lost during parsing.

SQLite checks provide basic format and range guards. The Python models
remain responsible for valid dates, timezone awareness, full whitespace
checks and finite nonnegative decimal values. In particular, the price
character check alone cannot exclude malformed or negative numbers.
Never bind a float or cast price to REAL. Text preserves decimal precision
and trailing zeros, but numeric price comparisons must use Decimal in Python.
Reject counts or ranks outside SQLite's signed 64-bit integer range before
binding. Never round, truncate or replace a missing value with zero.

## Retrieval and indexes

Both ProductRepository methods return a `list[ProductObservation]` in
ascending time order, or `[]` when nothing matches. Filters after `*` are
keyword-only and default to `None` (unrestricted).

```python
get_product_history(platform, market, product_id, *,
                    start=None, end=None, data_source=None, is_simulated=None)
get_market_observations(market, *, platform=None,
                        start=None, end=None, data_source=None, is_simulated=None)
```

All filters must match together. Text comparisons are exact and case-sensitive.
Use timezone-aware datetime bounds. The start is inclusive and the end is
exclusive. Either bound can be omitted. Equal or reversed UTC instants and
naive datetimes raise ValueError. Invalid datetime types and non-boolean
simulation filters raise TypeError. Returned timestamps retain their original
offsets even when the filter uses a different time zone.

For example, run this from `backend` after the local simulated import.
The read-only URI prevents accidental creation or modification of the file.

```python
import sqlite3
from contextlib import closing
from datetime import UTC, datetime

from commercepilot.ingestion import DEFAULT_DATABASE
from commercepilot.repositories import ProductRepository

uri = DEFAULT_DATABASE.as_uri() + "?mode=ro"
with closing(sqlite3.connect(uri, uri=True)) as db:
    repo = ProductRepository(db)
    history = repo.get_product_history(
        "simulated", "PH", "002",
        start=datetime(2026, 1, 1, tzinfo=UTC),
        end=datetime(2026, 1, 6, tzinfo=UTC),
        data_source="simulated_sample", is_simulated=True,
    )
    market = repo.get_market_observations(
        "PH", platform="simulated", is_simulated=True,
    )
    print(len(history), len(market))  # 4 19
```

Both methods only issue SELECT statements and leave transaction and
connection ownership with the caller. They materialise all matches in
memory. No pagination, aggregation or gap filling is performed. Without
provenance filters, results may contain separate records from several
sources or both simulation statuses, even at the same instant.

- **Product history.** The observation primary key already indexes the
  three product columns followed by UTC time and source. Filter by all
  three columns, optionally bound the UTC interval, and explicitly order by
  `observed_at_utc, data_source`. No extra product index is needed.
- **Market history.** The primary key begins with platform. The additional
  market/time index supports filtering across platforms by market and an
  optional UTC window. Use `ORDER BY observed_at_utc, platform, product_id,
  data_source` for deterministic ties within a market.
- **Provenance.** Select the intended source and simulation flag before
  comparing histories. Keep simulated and real series separate. Defer
  source-specific indexes until query patterns justify the extra writes.

## ProductRepository ownership and atomic writes

Construct `ProductRepository(connection)` with an idle connection previously
opened by `connect_database` and prepared by `initialise_schema`. The caller
owns and closes it. The repository rejects an active caller transaction
with `sqlite3.ProgrammingError` before consuming input. It never closes
the connection or commits or rolls back an existing caller transaction.

`save_observations(observations)` accepts an iterable of validated
ProductObservation objects. It does no file loading or public history
queries. A successful call returns an immutable `PersistenceResult`:

- `inserted_products` counts new composite parent identities.
- `inserted_observations` counts new snapshots.
- `skipped_duplicates` counts repeated input copies and matches already
  stored. Each input contributes once to either the inserted observation
  count or the skipped count.

Empty input returns three zeros without starting a transaction. Errors
propagate without partial counts. The repository uses the cleaner internally.
Call the cleaner separately if the caller needs its anomaly warnings.

Conflict detection must compare normalised model values. Parse price text
with Decimal and compare numerically without rounding. Convert aware
timestamps to UTC before comparing instants. Raw stored strings alone
can incorrectly classify equivalent prices or offsets as conflicts.

1. Validate and clean the whole input before writing. Preserve absent dates,
   NULL measurements, counter decreases and currency changes. Keep the M2
   warnings. The existing cleaner checks only the supplied batch.
2. Start one explicit `BEGIN IMMEDIATE` transaction per cleaned batch.
   Acquiring the SQLite writer lock before comparisons prevents another
   writer from changing the checked rows during insertion. Keep parsing
   outside the transaction to limit lock duration.
3. Insert each missing parent. A targeted `ON CONFLICT (platform, market,
   product_id) DO NOTHING` is safe for this identity-only table.
4. Look up each observation by its complete five-column key. Insert new
   keys. For an existing key compare name, category, Decimal price, currency,
   optional sales count, optional ranking and simulation flag explicitly.
   Product equality ignores name and category. Compare optional values in
   Python so two missing values match and a missing value differs from zero.
5. **Exact duplicate.** Count and skip an equal payload. Equivalent offsets
   for one instant and numerically equal prices such as `2.5` and `2.50`
   follow M2 equality. Keep the first stored offset and decimal representation.
   Replaying an unchanged batch adds no rows.
6. **Conflict.** On the first differing field set, raise
   `ObservationConflictError` with the stored and incoming observations.
   Include the key and all differing values. Roll back the entire batch,
   including new parents, and propagate the error without partial success.
   A changed simulation flag or a newly supplied value replacing NULL
   at the same key is a conflict. Never use REPLACE, blanket IGNORE or
   automatic updates for observations.
7. Commit only after every row succeeds. On any write, constraint or
   commit failure, roll back if a transaction is active and report the
   failure. A lock failure before starting the transaction leaves no writes.

## Local simulated ingestion

The [PowerShell command](../README.md#import-the-simulated-history) uses
SimulatedJsonAdapter with the fixed sample. The default destination is
`data/local/commercepilot.db` relative to the project root. The workflow
creates the directory if needed and keeps existing records.

`ingest_observations(adapter, database_path)` loads and cleans the full
batch before opening SQLite. Invalid input or a source conflict stops
before database setup. The workflow owns and closes the connection even
on error. Schema setup commits separately, so a failed save can leave
an empty schema. All data writes share the repository transaction.

IngestionResult includes input and cleaned counts plus both reports.
The cleaning report counts duplicate copies removed within the input.
Only unique observations reach the repository, so its defensive cleaning
pass sees no repeated copies. Persistence skips count matches already in
SQLite. For two identical input rows matching one stored observation,
cleaning removes one and persistence skips one.

| Verified run | Input | Cleaned | Removed in cleaning | Products added | Observations added | Stored matches skipped |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First import | 59 | 59 | 0 | 12 | 59 | 0 |
| Replay | 59 | 59 | 0 | 0 | 0 | 59 |

Read-only reopening after each run confirmed 12 products and 59 simulated
observations (PH 19, TH 20, MY 20). All source fields matched, including
price strings, original offsets, one NULL sales count and 29 NULL rankings.
SQLite integrity and foreign key checks passed. The separate reset fixture
retained all four snapshots and reported one sales decrease in testing.
M3.5 verification used a read-only connection to compare all 12 product
histories and all three market results with the 59 original observations.

## Decisions still open

The proposal rejects same-key corrections pending an explicit revision
policy. Cross-batch reset and currency warnings would require comparing
stored neighbours, especially for late arrivals. Decide whether those
warnings are needed at import time before extending the batch-only checks.
