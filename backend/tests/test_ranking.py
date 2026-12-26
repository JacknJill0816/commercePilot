"""Ranking policy and integration checks using simulated histories."""

from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

from commercepilot.adapters import SimulatedJsonAdapter
from commercepilot.analytics import TrendResult, TrendStatus, calculate_trend
from commercepilot.database import connect_database, initialise_schema
from commercepilot.market_analysis import MarketAnalysisResult, analyse_market
from commercepilot.ranking import rank_products
from commercepilot.repositories import ProductRepository


TESTS = Path(__file__).resolve().parent
SAMPLE = TESTS.parents[1] / "data/sample/simulated_products.json"
START = datetime(2026, 1, 1, tzinfo=UTC)
END = START + timedelta(days=5)
SCOPE = MarketAnalysisResult(
    "PH", "simulated", "simulated_sample", True, START, END, ()
)


@pytest.fixture
def trend() -> TrendResult:
    rows = SimulatedJsonAdapter(SAMPLE).load_observations()
    return calculate_trend(rows[:5], START, END)


def test_all_tie_breakers_and_decimal_precision(trend: TrendResult) -> None:
    def item(pid: str, daily: str, growth: int, valid: int) -> TrendResult:
        return replace(
            trend,
            product_identity=("simulated", "PH", pid),
            average_daily_growth=Decimal(daily),
            absolute_growth=growth,
            valid_count=valid,
        )

    rows = (
        item("D", "2.00001", 2, 2),
        item("C", "2", 8, 2),
        item("B", "2", 4, 4),
        item("010", "2", 4, 3),
        item("2", "2", 4, 3),
    )
    with localcontext() as context:
        context.prec = 3
        result = rank_products(replace(SCOPE, trends=rows[::-1]))
    assert tuple(p.trend for p in result.ranked_products) == rows
    assert [p.position for p in result.ranked_products] == [1, 2, 3, 4, 5]


def test_exclusions_preserve_diagnostics() -> None:
    rows = SimulatedJsonAdapter(
        TESTS / "fixtures/counter_reset.json"
    ).load_observations()
    reset = calculate_trend(rows, START, END)
    first = rows[0]
    short = calculate_trend(
        [replace(first, product=replace(first.product, product_id="one"))],
        START, END,
    )
    eligible = calculate_trend(
        [replace(r, product=replace(r.product, product_id="ok"))
         for r in rows[:2]],
        START, END,
    )
    scope = replace(
        SCOPE, data_source="simulated_fixture", trends=(reset, short)
    )
    result = rank_products(scope)
    assert result.ranked_products == ()
    assert result.excluded == (short, reset)
    assert short.status == TrendStatus.INSUFFICIENT
    assert reset.status == TrendStatus.DECREASE
    assert result.excluded[1].decreases[0].current.sales_count == 0
    mixed = rank_products(replace(scope, trends=(reset, eligible, short)))
    assert mixed.excluded == result.excluded
    assert mixed.ranked_products[0].position == 1
    assert mixed.ranked_products[0].trend is eligible


def test_empty_market() -> None:
    result = rank_products(SCOPE)
    assert result.analysis is SCOPE
    assert result.ranked_products == result.excluded == ()


@pytest.mark.parametrize(
    "changes",
    [
        {"product_identity": None},
        {"product_identity": ("other", "PH", "001")},
        {"product_identity": ("simulated", "MY", "001")},
        {"data_source": "other"},
        {"is_simulated": False},
        {"start": START + timedelta(hours=1)},
        {"end": END + timedelta(hours=1)},
    ],
)
def test_invalid_scope(trend: TrendResult, changes: dict) -> None:
    with pytest.raises(ValueError, match="scope"):
        rank_products(replace(SCOPE, trends=(replace(trend, **changes),)))


def test_duplicate_identity(trend: TrendResult) -> None:
    with pytest.raises(ValueError, match="Duplicate"):
        rank_products(replace(SCOPE, trends=(trend, trend)))


def test_missing_metric_on_eligible_history(trend: TrendResult) -> None:
    with pytest.raises(ValueError, match="metrics"):
        invalid = replace(trend, absolute_growth=None)
        rank_products(replace(SCOPE, trends=(invalid,)))


@pytest.mark.parametrize(
    "market,offset,expected",
    [
        ("PH", 8, ("36.5", "1.75", "0.75", "0")),
        ("TH", 7, ("31.75", "1.25", "1", "0")),
        ("MY", 8, ("39", "1.5", "0.75", "0")),
    ],
)
def test_simulated_market(market: str, offset: int, expected: tuple) -> None:
    rows = SimulatedJsonAdapter(SAMPLE).load_observations()
    start = START - timedelta(hours=offset)
    with closing(connect_database(":memory:")) as db:
        initialise_schema(db)
        repo = ProductRepository(db)
        repo.save_observations(rows)
        analysis = analyse_market(
            repo,
            market=market,
            platform="simulated",
            data_source="simulated_sample",
            is_simulated=True,
            start=start,
            end=start + timedelta(days=5),
            expected_timestamps=[
                start + timedelta(days=i, hours=12) for i in range(5)
            ],
        )
    result = rank_products(analysis)
    assert result.analysis is analysis
    assert result.excluded == ()
    ids = ("001", "004", "002", "003")
    for position, (entry, pid, rate) in enumerate(
        zip(result.ranked_products, ids, expected, strict=True), start=1
    ):
        assert entry.position == position
        assert entry.trend.product_identity == ("simulated", market, pid)
        assert entry.trend.average_daily_growth == Decimal(rate)
        assert entry.trend.schedule.expected_slots == 5
    assert result.ranked_products[1].trend.status == TrendStatus.ZERO_BASELINE
    assert result.ranked_products[1].trend.percentage_growth is None
    assert result.ranked_products[3].trend.absolute_growth == 0
    assert next(r for r in rows if r.product.market == market).ranking == 12
