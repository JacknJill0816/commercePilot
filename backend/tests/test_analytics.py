"""Single-history calculations on fictional observations."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from commercepilot.adapters import SimulatedJsonAdapter
from commercepilot.analytics import (
    ScheduleCoverage,
    TrendStatus,
    calculate_trend,
)
from commercepilot.cleaning import ObservationConflictError
from commercepilot.models import ProductObservation


TESTS = Path(__file__).resolve().parent
SAMPLE = TESTS.parents[1] / "data/sample/simulated_products.json"
DAY = timedelta(days=1)
START = datetime(2026, 1, 1, tzinfo=UTC)
END = START + 5 * DAY


@pytest.fixture(scope="module")
def sample() -> list[ProductObservation]:
    return SimulatedJsonAdapter(SAMPLE).load_observations()


@pytest.mark.parametrize(
    "market,pid,absolute,percentage,daily,valid,absent",
    [
        ("PH", "001", 146, Decimal(1460), "36.5", 5, 0),
        ("PH", "002", 3, Decimal(300) / 41, "0.75", 4, 1),
        ("PH", "003", 0, Decimal(0), "0", 5, 0),
        ("PH", "004", 7, None, "1.75", 5, 0),
        ("TH", "001", 127, Decimal(2540), "31.75", 5, 0),
        ("MY", "003", 0, Decimal(0), "0", 4, 0),
    ],
)
def test_documented_examples(
    sample, market, pid, absolute, percentage, daily, valid, absent
):
    identity = ("simulated", market, pid)
    rows = [r for r in sample if r.product.identity == identity]
    start = rows[0].observed_at.replace(hour=0)
    slots = [rows[0].observed_at + i * DAY for i in range(5)]
    result = calculate_trend(
        reversed(rows), start, start + 5 * DAY, expected_timestamps=slots
    )
    assert result.product_identity == identity
    assert result.data_source == "simulated_sample"
    assert result.is_simulated is True
    assert result.elapsed_days == 4
    assert result.absolute_growth == absolute
    assert result.percentage_growth == percentage
    assert result.average_daily_growth == Decimal(daily)
    assert result.status == (
        TrendStatus.ZERO_BASELINE if percentage is None else TrendStatus.OK
    )
    assert result.observed_count == 5 - absent
    assert result.valid_count == valid
    assert result.missing_sales_count == 5 - absent - valid
    assert result.schedule == ScheduleCoverage(5, absent, valid)
    assert result.schedule.fraction == Decimal(valid) / 5


def test_short_windows(sample):
    def history(market, pid):
        key = ("simulated", market, pid)
        return [r for r in sample if r.product.identity == key]

    start = datetime.fromisoformat("2026-01-01T00:00:00+08:00")
    slots = [start + timedelta(hours=12) + i * DAY for i in range(5)]
    result = calculate_trend(
        history("PH", "002"), start + 2 * DAY, start + 5 * DAY,
        expected_timestamps=slots + slots,
    )
    assert result.schedule == ScheduleCoverage(3, 1, 2)
    assert result.elapsed_days == result.average_daily_growth == 1
    assert result.percentage_growth == Decimal(100) / 43
    zero = calculate_trend(history("PH", "004"), start, start + 2 * DAY)
    assert zero.status == TrendStatus.ZERO_BASELINE
    assert zero.absolute_growth == zero.average_daily_growth == 0
    assert zero.percentage_growth is None
    short = calculate_trend(
        history("MY", "003"), start + 2 * DAY, start + 4 * DAY
    )
    assert short.status == TrendStatus.INSUFFICIENT
    assert short.valid_count == short.missing_sales_count == 1


def test_half_open_fractional_span_and_duplicate(sample):
    a = replace(sample[0], observed_at=START, sales_count=3, ranking=None)
    b = replace(a, observed_at=START + timedelta(hours=7), sales_count=4)
    local = START.astimezone(sample[0].observed_at.tzinfo)
    duplicate = replace(a, observed_at=local)
    rows = [
        replace(a, observed_at=START - DAY, sales_count=50),
        duplicate, b, a, replace(a, observed_at=END, sales_count=0),
    ]
    result = calculate_trend(rows, START, END)
    assert result.observed_count == result.valid_count == 2
    assert result.schedule is None
    assert result.elapsed_days == Decimal(7) / 24
    assert result.average_daily_growth == Decimal(24) / 7
    assert result.percentage_growth == Decimal(100) / 3


def test_missing_endpoints_and_subsecond_precision(sample):
    missing = replace(sample[0], observed_at=START, sales_count=None)
    first = replace(missing, observed_at=START + DAY, sales_count=1)
    last = replace(
        first, observed_at=first.observed_at + timedelta(microseconds=1),
        sales_count=2,
    )
    rows = [missing, first, last, replace(missing, observed_at=END - DAY)]
    result = calculate_trend(rows, START, END)
    assert result.first_valid_at == first.observed_at
    assert result.last_valid_at == last.observed_at
    assert result.average_daily_growth == 86_400_000_000
    assert result.missing_sales_count == 2


def test_insufficient_histories(sample):
    row = sample[0]
    for rows in ([], [row, row], [replace(row, sales_count=None)]):
        result = calculate_trend(rows, START, END)
        assert result.status == TrendStatus.INSUFFICIENT
        assert result.absolute_growth is None
        assert result.percentage_growth is None
        assert result.average_daily_growth is None
    assert calculate_trend([], START, END).product_identity is None


def test_reset_and_recovery():
    path = TESTS / "fixtures/counter_reset.json"
    rows = SimulatedJsonAdapter(path).load_observations()
    later = calculate_trend(rows, START + 2 * DAY, END)
    assert later.absolute_growth == 2
    gap = replace(rows[1], observed_at=rows[1].observed_at + DAY / 2,
                  sales_count=None)
    recovery = replace(rows[-1], observed_at=rows[-1].observed_at + DAY,
                       sales_count=100)
    for history in (rows, [*rows, gap, recovery]):
        result = calculate_trend(history, START, END)
        assert result.status == TrendStatus.DECREASE
        change, = result.decreases
        assert change.previous.sales_count == 51
        assert change.current.sales_count == 0
        assert result.absolute_growth is None
        assert result.percentage_growth is None
        assert result.average_daily_growth is None


def test_reject_mixed_and_conflicting_histories(sample):
    row = sample[0]
    other = sample[1]
    for field, value in (("platform", "other"), ("market", "MY"),
                         ("product_id", "other")):
        product = replace(other.product, **{field: value})
        with pytest.raises(ValueError, match="Mixed"):
            calculate_trend([row, replace(other, product=product)], START, END)
    for mixed in (replace(other, data_source="other"),
                  replace(other, is_simulated=False)):
        with pytest.raises(ValueError, match="Mixed"):
            calculate_trend([row, mixed], START, END)
    with pytest.raises(ObservationConflictError):
        calculate_trend([row, replace(row, ranking=100)], START, END)


def test_invalid_windows_and_schedule():
    naive = START.replace(tzinfo=None)
    for bounds in ((END, START), (START, START), (naive, END), (START, naive)):
        with pytest.raises(ValueError):
            calculate_trend([], *bounds)
    with pytest.raises(ValueError):
        calculate_trend([], START, END, expected_timestamps=[naive])
    with pytest.raises(TypeError):
        calculate_trend([], "2026-01-01", END)
