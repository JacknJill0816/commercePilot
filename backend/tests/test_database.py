"""Exercise SQLite setup with isolated databases and synthetic rows."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest

from commercepilot.database import connect_database, initialise_schema


PRODUCT = ("simulated", "PH", "001")
SNAPSHOT = {
    "platform": "simulated",
    "market": "PH",
    "product_id": "001",
    "observed_at_utc": "2026-01-01T04:00:00.000000Z",
    "data_source": "simulated_test",
    "name": "Test item",
    "category": "Test category",
    "observed_at_original": "2026-01-01T12:00:00+08:00",
    "price": "1.23456789012345678900",
    "currency": "PHP",
    "sales_count": None,
    "ranking": None,
    "is_simulated": 1,
}
INSERT = """
    INSERT INTO product_observations VALUES (
        :platform, :market, :product_id, :observed_at_utc, :data_source,
        :name, :category, :observed_at_original, :price, :currency,
        :sales_count, :ranking, :is_simulated
    )
"""


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    with closing(connect_database(":memory:")) as connection:
        initialise_schema(connection)
        connection.execute("INSERT INTO products VALUES (?, ?, ?)", PRODUCT)
        yield connection


def test_schema_and_keys(db: sqlite3.Connection) -> None:
    assert sqlite3.sqlite_version_info >= (3, 37, 0)
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    tables = db.execute("PRAGMA table_list")
    assert {
        row["name"]: row["strict"]
        for row in tables
        if row["type"] == "table" and not row["name"].startswith("sqlite_")
    } == {"products": 1, "product_observations": 1}

    identity = ["platform", "market", "product_id"]
    for table, key in (
        ("products", identity),
        ("product_observations", identity + ["observed_at_utc", "data_source"]),
    ):
        columns = db.execute(f"PRAGMA table_info({table})").fetchall()
        pk = sorted((r["pk"], r["name"]) for r in columns if r["pk"])
        assert [name for _, name in pk] == key
        for column in columns:
            required = column["name"] not in ("sales_count", "ranking")
            assert column["notnull"] == required

    fk = db.execute("PRAGMA foreign_key_list(product_observations)").fetchall()
    assert [(r["id"], r["table"], r["from"], r["to"]) for r in fk] == [
        (0, "products", key, key) for key in identity
    ]
    assert all(r["on_delete"] == r["on_update"] == "RESTRICT" for r in fk)
    index = db.execute("PRAGMA index_info(idx_observations_market_time)")
    assert [r["name"] for r in index] == ["market", "observed_at_utc"]


def test_foreign_key_and_uniqueness(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        db.execute(INSERT, SNAPSHOT | {"market": "MY"})
    db.execute(INSERT, SNAPSHOT)
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        db.execute(INSERT, SNAPSHOT)
    db.execute(INSERT, SNAPSHOT | {"data_source": "simulated_other"})
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM products")


@pytest.mark.parametrize(
    "field,value",
    [
        ("data_source", ""),
        ("observed_at_utc", "2026-01-01"),
        ("observed_at_original", ""),
        ("name", None),
        ("category", " padded "),
        ("price", "free"),
        ("currency", "php"),
        ("sales_count", -1),
        ("sales_count", 1.5),
        ("ranking", 0),
        ("is_simulated", 2),
    ],
)
def test_observation_constraints(
    db: sqlite3.Connection, field: str, value: object
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(INSERT, SNAPSHOT | {field: value})


def test_product_constraints(db: sqlite3.Connection) -> None:
    for row in [PRODUCT, ("", "PH", "1"), ("a", "ph", "1"), ("a", "PH", "")]:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO products VALUES (?, ?, ?)", row)


def test_reopen_and_repeat_setup(tmp_path: Path) -> None:
    path = tmp_path / "test.sqlite"
    with closing(connect_database(path)) as connection:
        initialise_schema(connection)
        connection.execute("INSERT INTO products VALUES (?, ?, ?)", PRODUCT)
        connection.execute(INSERT, SNAPSHOT)
        initialise_schema(connection)
        assert not connection.in_transaction

    with closing(connect_database(str(path))) as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        initialise_schema(connection)
        rows = connection.execute("SELECT * FROM product_observations")
        assert [dict(row) for row in rows] == [SNAPSHOT]
        assert not connection.execute("PRAGMA foreign_key_check").fetchall()


def test_failed_index_creation_rolls_back_both_tables() -> None:
    with closing(connect_database(":memory:")) as connection:
        connection.execute("CREATE TABLE idx_observations_market_time (x)")
        with pytest.raises(sqlite3.OperationalError, match="already"):
            initialise_schema(connection)
        assert not connection.in_transaction
        names = connection.execute("SELECT name FROM sqlite_schema")
        assert [row[0] for row in names] == ["idx_observations_market_time"]


def test_caller_transaction_is_untouched(db: sqlite3.Connection) -> None:
    db.execute("BEGIN")
    db.execute(INSERT, SNAPSHOT)
    with pytest.raises(sqlite3.ProgrammingError, match="active transaction"):
        initialise_schema(db)
    assert db.in_transaction
    db.execute("ROLLBACK")
    assert db.execute("SELECT * FROM product_observations").fetchone() is None


def test_connection_failure(tmp_path: Path) -> None:
    with pytest.raises(sqlite3.OperationalError):
        connect_database(tmp_path / "missing" / "file.db")


def test_unsupported_sqlite(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sqlite3, "sqlite_version_info", (3, 36, 0))
    with pytest.raises(RuntimeError, match="STRICT"):
        connect_database(":memory:")
