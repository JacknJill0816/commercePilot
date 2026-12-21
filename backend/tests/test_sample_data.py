"""Check the fixed JSON examples and their expected scenarios."""

import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pytest

from commercepilot.adapters import SimulatedJsonAdapter


TESTS = Path(__file__).resolve().parent
SAMPLE = TESTS.parents[1] / "data/sample/simulated_products.json"
INVALID = TESTS / "fixtures/invalid_records.json"
RESET = TESTS / "fixtures/counter_reset.json"
MARKETS = {"PH": ("PHP", 8), "TH": ("THB", 7), "MY": ("MYR", 8)}


@pytest.mark.parametrize("path", [SAMPLE, INVALID, RESET])
def test_json_and_simulation_labels(path: Path) -> None:
    records = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(records, list) and records
    for row in records:
        assert row["is_simulated"] is True
        assert row["product"]["platform"] == "simulated"
        assert row["data_source"].startswith("simulated_")


def test_sample_history() -> None:
    histories = defaultdict(dict)
    for observation in SimulatedJsonAdapter(SAMPLE).load_observations():
        product = observation.product
        timestamp = observation.observed_at
        currency, offset = MARKETS[product.market]
        assert observation.currency == currency
        assert timestamp.utcoffset() == timedelta(hours=offset)
        days = histories[product.identity]
        assert timestamp.date() not in days
        days[timestamp.date()] = observation.sales_count

    assert set(histories) == {
        ("simulated", market, product_id)
        for market in MARKETS
        for product_id in ("001", "002", "003", "004")
    }
    for (_, market, product_id), days in histories.items():
        expected = {date(2026, 1, day) for day in range(1, 6)}
        if (market, product_id) == ("PH", "002"):
            expected.remove(date(2026, 1, 3))
        assert set(days) == expected
        counts = [days[day] for day in sorted(days)]
        known = [value for value in counts if value is not None]
        assert known == sorted(known)
        if product_id == "004":
            assert counts[0] == 0
    assert histories["simulated", "MY", "003"][date(2026, 1, 3)] is None


def test_invalid_fixture_rejected_by_field(tmp_path: Path) -> None:
    rows = json.loads(INVALID.read_text(encoding="utf-8"))
    fields = ["price", "sales_count", "ranking", "observed_at"]
    path = tmp_path / "invalid.json"
    for row, field in zip(rows, fields, strict=True):
        path.write_text(json.dumps([row]), encoding="utf-8")
        with pytest.raises(ValueError, match=f"record 1: .*{field}"):
            SimulatedJsonAdapter(path).load_observations()


def test_reset_fixture_preserves_one_identity() -> None:
    rows = SimulatedJsonAdapter(RESET).load_observations()
    assert len({row.product for row in rows}) == 1
    assert [row.sales_count for row in rows] == [48, 51, 0, 2]
