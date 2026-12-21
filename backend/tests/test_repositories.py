"""Repository integration checks using isolated, synthetic observations."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from commercepilot.cleaning import ObservationConflictError
from commercepilot.database import connect_database, initialise_schema
from commercepilot.models import Product, ProductObservation
from commercepilot.repositories import PersistenceResult, ProductRepository


BASE = ProductObservation(
    product=Product(
        platform="simulated",
        market="PH",
        product_id="002",
        name="Tester's lamp",
        category="Fixture",
    ),
    observed_at=datetime.fromisoformat("2026-01-01T01:00:00.123456+08:00"),
    price=Decimal("2.5000000000000000000100"),
    currency="PHP",
    sales_count=None,
    ranking=1,
    data_source="simulated_test",
    is_simulated=True,
)
FIRST = replace(BASE, product=replace(BASE.product, product_id="001"))


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    with closing(connect_database(":memory:")) as connection:
        initialise_schema(connection)
        yield connection


def counts(db: sqlite3.Connection) -> tuple[int, int]:
    return (
        db.execute("SELECT count(*) FROM products").fetchone()[0],
        db.execute("SELECT count(*) FROM product_observations").fetchone()[0],
    )


def test_empty_batch(db: sqlite3.Connection) -> None:
    assert ProductRepository(db).save_observations([]) == PersistenceResult(
        0, 0, 0
    )
    assert not db.in_transaction
    assert counts(db) == (0, 0)


def test_equivalent_replay_preserves_original(db: sqlite3.Connection) -> None:
    repo = ProductRepository(db)
    same = replace(
        BASE,
        price=Decimal("2.50000000000000000001"),
        observed_at=BASE.observed_at.astimezone(UTC),
    )
    assert repo.save_observations([BASE, same]) == PersistenceResult(1, 1, 1)
    assert repo.save_observations([same, same]) == PersistenceResult(0, 0, 2)
    assert not db.in_transaction
    assert counts(db) == (1, 1)
    row = db.execute("SELECT * FROM product_observations").fetchone()
    assert row["price"] == str(BASE.price)
    assert row["observed_at_original"] == BASE.observed_at.isoformat()
    assert row["observed_at_utc"] == "2025-12-31T17:00:00.123456Z"
    assert row["name"] == BASE.product.name
    assert row["category"] == BASE.product.category
    assert row["sales_count"] is None
    assert row["ranking"] == 1
    assert row["is_simulated"] == 1


def test_composite_keys_and_history(db: sqlite3.Connection) -> None:
    repo = ProductRepository(db)
    rows = [
        BASE,
        FIRST,
        replace(BASE, product=replace(BASE.product, market="MY")),
        replace(BASE, product=replace(BASE.product, platform="other")),
        replace(BASE, data_source="simulated_other"),
        replace(
            BASE,
            observed_at=BASE.observed_at + timedelta(microseconds=1),
            product=replace(BASE.product, name="New name"),
            sales_count=0,
            ranking=None,
        ),
    ]
    assert repo.save_observations(iter(rows)) == PersistenceResult(4, 6, 0)
    assert repo.save_observations(rows) == PersistenceResult(0, 0, 6)
    assert counts(db) == (4, 6)
    row = db.execute(
        "SELECT * FROM product_observations WHERE name = ?", ("New name",)
    ).fetchone()
    assert row["sales_count"] == 0
    assert row["ranking"] is None


@pytest.mark.parametrize(
    "field,changed",
    [
        (
            "product.name",
            replace(BASE, product=replace(BASE.product, name="B")),
        ),
        (
            "product.category",
            replace(BASE, product=replace(BASE.product, category="B")),
        ),
        ("price", replace(BASE, price=Decimal("2.5"))),
        ("currency", replace(BASE, currency="USD")),
        ("ranking", replace(BASE, ranking=None)),
        ("sales_count", replace(BASE, sales_count=0)),
        ("is_simulated", replace(BASE, is_simulated=False)),
    ],
)
def test_stored_conflict_rolls_back_earlier_product(
    db: sqlite3.Connection, field: str, changed: ProductObservation
) -> None:
    repo = ProductRepository(db)
    repo.save_observations([BASE])
    with pytest.raises(ObservationConflictError) as error:
        repo.save_observations([FIRST, changed])
    assert list(error.value.differences) == [field]
    assert not db.in_transaction
    assert counts(db) == (1, 1)
    assert repo.save_observations([BASE]) == PersistenceResult(0, 0, 1)


def test_batch_conflict_before_writing(db: sqlite3.Connection) -> None:
    with pytest.raises(ObservationConflictError):
        ProductRepository(db).save_observations(
            [FIRST, BASE, replace(BASE, ranking=2)]
        )
    assert counts(db) == (0, 0)


def test_sql_failure_rolls_back_batch(db: sqlite3.Connection) -> None:
    db.execute("""
        CREATE TEMP TRIGGER fail_second BEFORE INSERT ON product_observations
        WHEN NEW.product_id = '002'
        BEGIN SELECT RAISE(ABORT, 'forced failure'); END
    """)
    with pytest.raises(sqlite3.IntegrityError, match="forced failure"):
        ProductRepository(db).save_observations([FIRST, BASE])
    assert not db.in_transaction
    assert counts(db) == (0, 0)


def test_corrupt_stored_timestamp_aborts_save(db: sqlite3.Connection) -> None:
    repo = ProductRepository(db)
    repo.save_observations([BASE])
    db.execute(
        "UPDATE product_observations SET observed_at_original = ?",
        ("2025-01-01T00:00:00Z",),
    )
    with pytest.raises(ValueError, match="UTC key"):
        repo.save_observations([FIRST, BASE])
    assert counts(db) == (1, 1)


@pytest.mark.parametrize("field", ["sales_count", "ranking"])
def test_integer_overflow(db: sqlite3.Connection, field: str) -> None:
    with pytest.raises(OverflowError, match=field):
        ProductRepository(db).save_observations(
            [FIRST, replace(BASE, **{field: 2**63})]
        )
    assert counts(db) == (0, 0)


def test_active_transaction_stays_with_caller(db: sqlite3.Connection) -> None:
    db.execute("BEGIN")
    db.execute("INSERT INTO products VALUES (?, ?, ?)", FIRST.product.identity)
    with pytest.raises(sqlite3.ProgrammingError, match="active transaction"):
        ProductRepository(db).save_observations([BASE])
    assert db.in_transaction
    assert counts(db) == (1, 0)
    db.execute("ROLLBACK")
    assert counts(db) == (0, 0)
