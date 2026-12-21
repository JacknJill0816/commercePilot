"""SQLite connection and schema setup for commercePilot."""

import sqlite3
from pathlib import Path


_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS products (
        platform   TEXT NOT NULL CHECK (platform <> '' AND platform = trim(platform)),
        market     TEXT NOT NULL CHECK (market GLOB '[A-Z][A-Z]'),
        product_id TEXT NOT NULL CHECK (product_id <> '' AND product_id = trim(product_id)),
        PRIMARY KEY (platform, market, product_id)
    ) STRICT;
    """,
    """
    CREATE TABLE IF NOT EXISTS product_observations (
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
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_observations_market_time
        ON product_observations (market, observed_at_utc);
    """,
)


def connect_database(path: str | Path) -> sqlite3.Connection:
    """Open a file or ':memory:' database. The caller must close it."""
    if sqlite3.sqlite_version_info < (3, 37, 0):
        raise RuntimeError(
            "SQLite 3.37.0+ required for STRICT tables, "
            f"found {sqlite3.sqlite_version}"
        )

    try:
        connection = sqlite3.connect(path, autocommit=True)
    except sqlite3.Error as exc:
        exc.add_note(f"Could not open database {path!s}")
        raise

    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        enabled = connection.execute("PRAGMA foreign_keys").fetchone()
        if not enabled or enabled[0] != 1:
            raise RuntimeError("SQLite foreign key enforcement unavailable")
    except BaseException:
        connection.close()
        raise
    return connection


def initialise_schema(connection: sqlite3.Connection) -> None:
    """Create missing schema objects atomically on an idle connection."""
    if connection.in_transaction:
        raise sqlite3.ProgrammingError(
            "Cannot initialise schema inside an active transaction"
        )

    try:
        connection.execute("BEGIN IMMEDIATE")
        for statement in _SCHEMA:
            connection.execute(statement)
        connection.execute("COMMIT")
    except BaseException as exc:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        exc.add_note("SQLite schema initialisation failed")
        raise
