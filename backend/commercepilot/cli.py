"""Read-only rankings for the V0.0.1 simulated sample."""

import argparse
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .analytics import TrendStatus, as_utc
from .ingestion import DEFAULT_DATABASE
from .market_analysis import analyse_market
from .ranking import MarketRankingResult, rank_products
from .repositories import ProductRepository


OFFSETS = {"PH": 8, "TH": 7, "MY": 8}
REASONS = {
    TrendStatus.INSUFFICIENT: "fewer than two valid sales observations",
    TrendStatus.DECREASE: "cumulative sales counter decreased",
}


def _timestamp(text: str) -> datetime:
    try:
        return as_utc(datetime.fromisoformat(text))
    except (ValueError, OverflowError) as exc:
        raise argparse.ArgumentTypeError(
            "use an ISO timestamp with a UTC offset, e.g. 2026-01-01T00:00:00Z"
        ) from exc


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="commercepilot")
    commands = parser.add_subparsers(required=True)
    rank = commands.add_parser("rank", help="Rank simulated product histories")
    rank.add_argument("--market", required=True, choices=OFFSETS)
    rank.add_argument(
        "--start", required=True, type=_timestamp, help="Inclusive ISO timestamp"
    )
    rank.add_argument(
        "--end", required=True, type=_timestamp, help="Exclusive ISO timestamp"
    )
    rank.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    rank.add_argument("--top", type=int, help="Show the first N products")
    args = parser.parse_args(argv)
    if args.start >= args.end:
        rank.error("--start must be earlier than --end")
    if args.top is not None and args.top < 1:
        rank.error("--top must be a positive integer")
    return args


def _read_ranking(args: argparse.Namespace) -> MarketRankingResult:
    if not args.database.is_file():
        raise FileNotFoundError(
            f"Database not found: {args.database}. Import the sample first."
        )
    path = args.database.resolve()
    uri = path.as_uri() + "?mode=ro"
    zone = timezone(timedelta(hours=OFFSETS[args.market]))
    # The demo's local-noon schedule is known only for these five dates.
    sample_start = datetime(2026, 1, 1, tzinfo=zone)
    sample_end = sample_start + timedelta(days=5)
    slots = None
    if (path == DEFAULT_DATABASE.resolve()
            and sample_start <= args.start < args.end <= sample_end):
        slots = [sample_start + timedelta(days=i, hours=12) for i in range(5)]
    with closing(sqlite3.connect(uri, uri=True)) as db:
        analysis = analyse_market(
            ProductRepository(db),
            market=args.market,
            platform="simulated",
            data_source="simulated_sample",
            is_simulated=True,
            start=args.start,
            end=args.end,
            expected_timestamps=slots,
        )
    return rank_products(analysis)


def _display(result: MarketRankingResult, top: int | None) -> None:
    scope = result.analysis
    print(f"SIMULATED | {scope.market} | {scope.data_source}")
    print(f"Window [{scope.start.isoformat()}, {scope.end.isoformat()})")
    shown = result.ranked_products[:top]
    if shown:
        print("Coverage: valid sales / observed rows / scheduled slots"
              " (N/A if unknown)")
        print(f"{'Rank':>4}  ID   {'Product':<24} {'Units':>6} "
              f"{'Growth':>10} {'Units/day':>10}  Coverage")
    elif not scope.trends:
        print("No matching observations.")
    else:
        print("No eligible products.")
    for entry in shown:
        trend = entry.trend
        percent = trend.percentage_growth
        growth = "N/A" if percent is None else f"{percent:.2f}%"
        expected = trend.schedule.expected_slots if trend.schedule else "N/A"
        print(
            f"{entry.position:>4}  {trend.product_identity[2]:<3}  "
            f"{trend.product_name or 'N/A':<24} {trend.absolute_growth:>6} "
            f"{growth:>10} {trend.average_daily_growth:>10.2f}  "
            f"{trend.valid_count}/{trend.observed_count}/{expected}"
        )
    print(f"Showing {len(shown)} of {len(result.ranked_products)} eligible"
          f" | Excluded: {len(result.excluded)}")
    for trend in result.excluded:
        print(f"  {trend.product_identity[2]} {trend.product_name}: "
              f"{REASONS[trend.status]} (growth N/A)")


def main(argv: list[str] | None = None) -> int:
    """Return 0 for a completed query or 1 for a database/data error."""
    args = _arguments(argv)
    try:
        result = _read_ranking(args)
    except (OSError, sqlite3.Error, ValueError, TypeError, ArithmeticError,
            IndexError) as exc:
        print(f"Cannot rank simulated data: {exc}", file=sys.stderr)
        return 1
    _display(result, args.top)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
