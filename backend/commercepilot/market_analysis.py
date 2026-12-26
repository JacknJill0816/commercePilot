"""Coordinate one explicitly scoped market query and its product histories."""

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from .analytics import TrendResult, as_utc, calculate_trend
from .repositories import ProductRepository


@dataclass(frozen=True)
class MarketAnalysisResult:
    """Selected scope and individual trends in product identity order."""

    market: str
    platform: str
    data_source: str
    is_simulated: bool
    start: datetime
    end: datetime
    trends: tuple[TrendResult, ...]


def analyse_market(
    repository: ProductRepository,
    *,
    market: str,
    platform: str,
    data_source: str,
    is_simulated: bool,
    start: datetime,
    end: datetime,
    expected_timestamps: Iterable[datetime] | None = None,
) -> MarketAnalysisResult:
    """Analyse each matching history independently within [start, end)."""
    for name, value in (
        ("market", market),
        ("platform", platform),
        ("data_source", data_source),
    ):
        if not isinstance(value, str):
            raise TypeError(f"{name} must be a string")
        if not value or value != value.strip():
            raise ValueError(f"{name} must be nonempty and trimmed")
    if not re.fullmatch("[A-Z]{2}", market):
        raise ValueError("market must be two uppercase ASCII letters")
    if not isinstance(is_simulated, bool):
        raise TypeError("is_simulated must be a boolean")
    start, end = as_utc(start), as_utc(end)
    if start >= end:
        raise ValueError("start must be earlier than end")

    # A generator must supply the same slots to every history.
    schedule = None
    if expected_timestamps is not None:
        schedule = tuple(map(as_utc, expected_timestamps))

    rows = repository.get_market_observations(
        market, platform=platform, data_source=data_source,
        is_simulated=is_simulated, start=start, end=end,
    )
    histories = defaultdict(list)
    for row in rows:
        product = row.product
        if (
            product.market != market
            or product.platform != platform
            or row.data_source != data_source
            or row.is_simulated != is_simulated
            or not start <= as_utc(row.observed_at) < end
        ):
            raise ValueError("Repository returned an out-of-scope observation")
        key = (product.identity, row.data_source, row.is_simulated)
        histories[key].append(row)

    trends = tuple(
        calculate_trend(
            histories[key], start, end, expected_timestamps=schedule
        )
        for key in sorted(histories)
    )
    return MarketAnalysisResult(
        market, platform, data_source, is_simulated, start, end, trends
    )
