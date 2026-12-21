"""End-to-end ingestion checks on temporary SQLite files."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from commercepilot.adapters import SimulatedJsonAdapter
from commercepilot.cleaning import CleaningReport, ObservationConflictError
from commercepilot.ingestion import IngestionResult, ingest_observations
from commercepilot.repositories import PersistenceResult


TESTS = Path(__file__).resolve().parent
SAMPLE = TESTS.parents[1] / "data/sample/simulated_products.json"


def test_reopen_and_replay(tmp_path: Path) -> None:
    path = tmp_path / "local" / "test.db"
    adapter = SimulatedJsonAdapter(SAMPLE)
    source = json.loads(SAMPLE.read_text(encoding="utf-8"))
    for expected in (PersistenceResult(12, 59, 0), PersistenceResult(0, 0, 59)):
        assert ingest_observations(adapter, path) == IngestionResult(
            59, 59, CleaningReport(), expected
        )
        with closing(sqlite3.connect(path)) as db:
            db.row_factory = sqlite3.Row
            products = db.execute("SELECT count(*) FROM products").fetchone()
            assert products[0] == 12
            rows = db.execute("SELECT * FROM product_observations").fetchall()
            assert len(rows) == 59
            actual = {
                (r["market"], r["product_id"], r["observed_at_original"]): r
                for r in rows
            }
            assert len(actual) == 59
            for item in source:
                product = item["product"]
                key = (
                    product["market"], product["product_id"], item["observed_at"]
                )
                stored = actual[key]
                assert stored["is_simulated"] == 1
                for field in (
                    "price", "currency", "sales_count", "ranking", "data_source"
                ):
                    assert stored[field] == item[field]


def test_distinct_duplicate_counts(tmp_path: Path) -> None:
    source = tmp_path / "rows.json"
    path = tmp_path / "test.db"
    row = json.loads(SAMPLE.read_text(encoding="utf-8"))[0]
    row["price"] = "1.0000000000000000000010"
    source.write_text(json.dumps([row, row]), encoding="utf-8")
    for expected in (PersistenceResult(1, 1, 0), PersistenceResult(0, 0, 1)):
        result = ingest_observations(SimulatedJsonAdapter(source), path)
        assert result == IngestionResult(
            2, 1, CleaningReport(duplicates_removed=1), expected
        )
    with closing(sqlite3.connect(path)) as db:
        price = db.execute("SELECT price FROM product_observations").fetchone()
        assert price == (row["price"],)


def test_source_failure_before_database_creation(tmp_path: Path) -> None:
    source = tmp_path / "invalid.json"
    path = tmp_path / "test.db"
    rows = json.loads(SAMPLE.read_text(encoding="utf-8"))[:2]
    rows[1]["sales_count"] = -1
    source.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(ValueError, match="record 2: sales_count"):
        ingest_observations(SimulatedJsonAdapter(source), path)
    assert not path.exists()


def test_late_conflict_rolls_back_new_rows(tmp_path: Path) -> None:
    path = tmp_path / "test.db"
    source = tmp_path / "rows.json"
    adapter = SimulatedJsonAdapter(source)
    row = json.loads(SAMPLE.read_text(encoding="utf-8"))[0]
    source.write_text(json.dumps([row]), encoding="utf-8")
    ingest_observations(adapter, path)

    earlier = dict(row, product=dict(row["product"], product_id="000"))
    conflict = dict(row, price="0.01")
    source.write_text(json.dumps([earlier, conflict]), encoding="utf-8")
    with pytest.raises(ObservationConflictError, match="price"):
        ingest_observations(adapter, path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT product_id FROM products").fetchall() == [
            (row["product"]["product_id"],)
        ]
        prices = db.execute("SELECT price FROM product_observations").fetchall()
        assert prices == [(row["price"],)]


def test_reset_warning_survives_ingestion(tmp_path: Path) -> None:
    adapter = SimulatedJsonAdapter(TESTS / "fixtures/counter_reset.json")
    result = ingest_observations(adapter, tmp_path / "reset.db")
    assert len(result.cleaning_report.sales_decreases) == 1
    assert result.persistence_result == PersistenceResult(1, 4, 0)
