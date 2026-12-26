"""Market service tests using synthetic observations and isolated SQLite."""

from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from commercepilot.adapters import SimulatedJsonAdapter
from commercepilot.analytics import TrendStatus
from commercepilot.database import connect_database, initialise_schema
from commercepilot.market_analysis import MarketAnalysisResult, analyse_market
from commercepilot.repositories import ProductRepository


TESTS = Path(__file__).resolve().parent
SAMPLE = TESTS.parents[1] / "data/sample/simulated_products.json"
START = datetime(2026, 1, 1, tzinfo=UTC)
END = START + timedelta(days=5)
SCOPE = dict(
    market="PH",
    platform="simulated",
    data_source="simulated_sample",
    is_simulated=True,
    start=START,
    end=END,
)


@pytest.fixture
def repository() -> Iterator[ProductRepository]:
    with closing(connect_database(":memory:")) as db:
        initialise_schema(db)
        repo = ProductRepository(db)
        rows = SimulatedJsonAdapter(SAMPLE).load_observations()
        repo.save_observations(rows)
        yield repo


@pytest.mark.parametrize(
    "market,offset,count,rates",
    [
        ("PH", 8, 19, ("36.5", "0.75", "0", "1.75")),
        ("TH", 7, 20, ("31.75", "1", "0", "1.25")),
        ("MY", 8, 20, ("39", "0.75", "0", "1.5")),
    ],
)
def test_markets(repository, market, offset, count, rates):
    start = START - timedelta(hours=offset)
    slots = (start + timedelta(days=i, hours=12) for i in range(5))
    scope = SCOPE | dict(market=market, start=start, end=start + timedelta(days=5))
    result = analyse_market(repository, **scope, expected_timestamps=slots)
    assert result.market == market
    assert [t.product_identity for t in result.trends] == [
        ("simulated", market, pid) for pid in ("001", "002", "003", "004")
    ]
    assert sum(t.observed_count for t in result.trends) == count
    for trend, rate in zip(result.trends, rates, strict=True):
        assert trend.average_daily_growth == Decimal(rate)
        assert trend.schedule.expected_slots == 5
        assert trend.schedule.valid_slots == trend.valid_count
        assert trend.data_source == result.data_source
        assert trend.is_simulated is True
    assert result.trends[1].schedule.absent_slots == int(market == "PH")
    assert result.trends[2].missing_sales_count == int(market == "MY")
    assert result.trends[3].status == TrendStatus.ZERO_BASELINE
    assert result.trends[3].percentage_growth is None


def test_provenance_and_platform_isolation(repository):
    row = repository.get_product_history("simulated", "PH", "001")[0]
    # All inputs are fictional, including the false-flag filter case.
    extra = replace(row, observed_at=row.observed_at + timedelta(minutes=1))
    repository.save_observations([
        replace(extra, product=replace(row.product, platform="second")),
        replace(extra, data_source="other"),
        replace(extra, is_simulated=False),
    ])
    assert analyse_market(repository, **SCOPE).trends[0].observed_count == 5
    for filters in ({"platform": "second"}, {"data_source": "other"},
                    {"is_simulated": False}):
        result = analyse_market(repository, **(SCOPE | filters))
        trend, = result.trends
        assert trend.product_identity == (result.platform, "PH", "001")
        assert trend.data_source == result.data_source
        assert trend.is_simulated == result.is_simulated
        assert trend.status == TrendStatus.INSUFFICIENT
        assert trend.average_daily_growth is None
        assert trend.schedule is None


def test_counter_reset_and_window(repository):
    path = TESTS / "fixtures/counter_reset.json"
    rows = SimulatedJsonAdapter(path).load_observations()
    repository.save_observations(rows)
    scope = SCOPE | {"data_source": "simulated_fixture"}
    trend, = analyse_market(repository, **scope).trends
    assert trend.status == TrendStatus.DECREASE
    assert trend.absolute_growth is None
    change, = trend.decreases
    assert (change.previous, change.current) == (rows[1], rows[2])
    scope.update(start=rows[0].observed_at, end=rows[2].observed_at)
    earlier, = analyse_market(repository, **scope).trends
    assert earlier.absolute_growth == 3
    assert earlier.decreases == ()


def test_empty_scope_and_query_parameters():
    repo = Mock(spec=ProductRepository)
    repo.get_market_observations.return_value = []
    result = analyse_market(repo, **SCOPE)
    assert result == MarketAnalysisResult(**SCOPE, trends=())
    repo.get_market_observations.assert_called_once_with(
        "PH", platform="simulated", data_source="simulated_sample",
        is_simulated=True, start=START, end=END,
    )


def test_repository_order_and_scope_guard():
    repo = Mock(spec=ProductRepository)
    rows = SimulatedJsonAdapter(SAMPLE).load_observations()
    repo.get_market_observations.return_value = [
        row for row in reversed(rows) if row.product.market == "PH"
    ]
    result = analyse_market(repo, **SCOPE)
    assert result.trends[0].product_identity[-1] == "001"
    repo.get_market_observations.return_value = rows
    with pytest.raises(ValueError, match="out-of-scope"):
        analyse_market(repo, **SCOPE)


@pytest.mark.parametrize(
    "changes,error",
    [
        ({"market": "ph"}, ValueError),
        ({"platform": ""}, ValueError),
        ({"data_source": " "}, ValueError),
        ({"data_source": None}, TypeError),
        ({"is_simulated": 1}, TypeError),
        ({"is_simulated": None}, TypeError),
        ({"start": END}, ValueError),
        ({"end": START - timedelta(days=1)}, ValueError),
        ({"start": START.replace(tzinfo=None)}, ValueError),
        ({"end": None}, TypeError),
        ({"expected_timestamps": [datetime(2026, 1, 1)]}, ValueError),
    ],
)
def test_invalid_scope_rejected_before_query(changes, error):
    repo = Mock(spec=ProductRepository)
    with pytest.raises(error):
        analyse_market(repo, **(SCOPE | changes))
    repo.get_market_observations.assert_not_called()
