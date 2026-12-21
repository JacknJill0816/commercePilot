"""Read-only repository checks against isolated, fictional histories."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from commercepilot.adapters import SimulatedJsonAdapter
from commercepilot.database import connect_database, initialise_schema
from commercepilot.ingestion import ingest_observations
from commercepilot.models import Product, ProductObservation
from commercepilot.repositories import ProductRepository


ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "data/sample/simulated_products.json"
START = datetime.fromisoformat("2026-01-02T01:00:00.123456+08:00")
END = START + timedelta(microseconds=1)
KEY = ("alpha", "PH", "001")
BASE = ProductObservation(
    product=Product(
        platform="alpha",
        market="PH",
        product_id="001",
        name="Fixture",
        category="Test",
    ),
    observed_at=START,
    price=Decimal("2.5000000000000000000100"),
    currency="PHP",
    data_source="a",
    is_simulated=True,
)


@pytest.fixture
def repo(tmp_path: Path) -> Iterator[ProductRepository]:
    path = tmp_path / "queries.db"
    # All fixtures are fictional, including the false-flag filter case.
    with closing(connect_database(path)) as db:
        initialise_schema(db)
        ProductRepository(db).save_observations([
            replace(BASE, observed_at=END, sales_count=0, ranking=2),
            replace(BASE, product=replace(BASE.product, platform="beta")),
            replace(BASE, product=replace(BASE.product, product_id="002")),
            replace(BASE, product=replace(BASE.product, market="MY")),
            replace(BASE, data_source="b", is_simulated=False),
            BASE,
        ])
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        yield ProductRepository(db)
        assert db.in_transaction
        assert db.total_changes == 0


def test_history_preserves_values_and_order(repo: ProductRepository) -> None:
    first, second, last = repo.get_product_history(*KEY)
    assert [r.product.identity for r in (first, second, last)] == [KEY] * 3
    assert first.data_source == "a" and first.is_simulated is True
    assert second.data_source == "b" and second.is_simulated is False
    assert first.observed_at.isoformat() == START.isoformat()
    assert first.price.as_tuple() == BASE.price.as_tuple()
    assert first.sales_count is None and first.ranking is None
    assert last.observed_at == END
    assert last.sales_count == 0 and last.ranking == 2


def test_market_ties_and_platform(repo: ProductRepository) -> None:
    rows = repo.get_market_observations("PH")
    assert [
        (r.observed_at, r.product.platform, r.product.product_id,
         r.data_source)
        for r in rows
    ] == [
        (START, "alpha", "001", "a"),
        (START, "alpha", "001", "b"),
        (START, "alpha", "002", "a"),
        (START, "beta", "001", "a"),
        (END, "alpha", "001", "a"),
    ]
    assert repo.get_market_observations("PH", platform="beta") == [rows[3]]


def test_boundaries_and_provenance(repo: ProductRepository) -> None:
    history = repo.get_product_history(*KEY)
    assert repo.get_product_history(
        *KEY, start=START.astimezone(UTC), end=END, data_source="a",
        is_simulated=True,
    ) == [history[0]]
    assert repo.get_product_history(*KEY, is_simulated=False) == [history[1]]
    assert repo.get_product_history(*KEY, start=END) == [history[2]]
    assert repo.get_market_observations("PH", end=START) == []
    assert repo.get_market_observations(
        "PH", platform="alpha", start=START, end=END.astimezone(UTC),
        data_source="b", is_simulated=False,
    ) == [history[1]]
    assert repo.get_market_observations(
        "PH", data_source="b", is_simulated=True
    ) == []


@pytest.mark.parametrize(
    "filters,error",
    [
        ({"start": START, "end": START.astimezone(UTC)}, ValueError),
        ({"start": END, "end": START}, ValueError),
        ({"start": datetime(2026, 1, 1)}, ValueError),
        ({"end": datetime(2026, 1, 2)}, ValueError),
        ({"start": "2026-01-01"}, TypeError),
        ({"is_simulated": 1}, TypeError),
    ],
)
def test_invalid_filters(
    repo: ProductRepository, filters: dict, error: type[Exception]
) -> None:
    with pytest.raises(error):
        repo.get_product_history(*KEY, **filters)
    with pytest.raises(error):
        repo.get_market_observations("PH", **filters)


def test_missing_and_literal_values(repo: ProductRepository) -> None:
    assert repo.get_product_history("alpha", "PH", "missing") == []
    assert repo.get_market_observations("TH") == []
    assert repo.get_product_history(*KEY, data_source="' OR 1=1 --") == []
    assert repo.get_market_observations("PH' OR 1=1 --") == []


def test_sample_queries(tmp_path: Path) -> None:
    path = tmp_path / "sample.db"
    adapter = SimulatedJsonAdapter(SAMPLE)
    ingest_observations(adapter, path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        repository = ProductRepository(db)
        for market, count in {"PH": 19, "TH": 20, "MY": 20}.items():
            rows = repository.get_market_observations(market)
            assert len(rows) == count
            assert all(r.product.market == market for r in rows)
            key = ("simulated", market, "002")
            history = repository.get_product_history(*key)
            assert len(history) == (4 if market == "PH" else 5)
            assert all(r.product.identity == key for r in history)
        missing = repository.get_product_history("simulated", "MY", "003")[2]
        assert missing.sales_count is None and missing.ranking == 18
        assert not db.in_transaction and db.total_changes == 0
