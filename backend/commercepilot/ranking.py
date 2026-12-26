"""Deterministic historical product positions within one analysis scope."""

from dataclasses import dataclass
from decimal import Decimal

from .analytics import TrendResult, TrendStatus, as_utc
from .market_analysis import MarketAnalysisResult


@dataclass(frozen=True)
class RankedProduct:
    """Calculated position, independent of any source-reported ranking."""

    position: int
    trend: TrendResult


@dataclass(frozen=True)
class MarketRankingResult:
    """Retain the original analysis, including its scope on empty results."""

    analysis: MarketAnalysisResult
    ranked_products: tuple[RankedProduct, ...]
    excluded: tuple[TrendResult, ...]


def rank_products(analysis: MarketAnalysisResult) -> MarketRankingResult:
    """Order eligible products and retain unrankable histories separately."""
    start, end = as_utc(analysis.start), as_utc(analysis.end)
    if start >= end:
        raise ValueError("Analysis start must be earlier than end")

    seen = set()
    eligible = []
    excluded = []
    for trend in analysis.trends:
        identity = trend.product_identity
        if (
            identity is None
            or identity[:2] != (analysis.platform, analysis.market)
            or trend.data_source != analysis.data_source
            or trend.is_simulated is not analysis.is_simulated
            or as_utc(trend.start) != start
            or as_utc(trend.end) != end
        ):
            raise ValueError("Trend does not match the analysis scope")
        if identity in seen:
            raise ValueError(f"Duplicate product identity: {identity}")
        seen.add(identity)

        if trend.status in (TrendStatus.INSUFFICIENT, TrendStatus.DECREASE):
            excluded.append(trend)
            continue

        daily = trend.average_daily_growth
        if (
            trend.status not in (TrendStatus.OK, TrendStatus.ZERO_BASELINE)
            or trend.decreases
            or trend.valid_count < 2
            or not isinstance(daily, Decimal)
            or not daily.is_finite()
            or trend.absolute_growth is None
        ):
            raise ValueError(f"Inconsistent ranking metrics for {identity}")

        # Unary minus can round a Decimal to the caller's context precision.
        key = (
            daily.copy_negate(),
            -trend.absolute_growth,
            -trend.valid_count,
            identity[2],
        )
        eligible.append((key, trend))

    eligible.sort(key=lambda item: item[0])
    excluded.sort(key=lambda trend: trend.product_identity)
    ranked = tuple(
        RankedProduct(position, trend)
        for position, (_, trend) in enumerate(eligible, start=1)
    )
    return MarketRankingResult(analysis, ranked, tuple(excluded))
