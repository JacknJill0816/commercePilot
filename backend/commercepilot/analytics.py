"""Historical cumulative unit changes for one product and source."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from .cleaning import ObservationChange, clean_observations
from .models import ProductObservation


MICROSECOND = timedelta(microseconds=1)
MICROSECONDS_PER_DAY = timedelta(days=1) // MICROSECOND


class TrendStatus(StrEnum):
    OK = "ok"
    ZERO_BASELINE = "zero_baseline"
    INSUFFICIENT = "insufficient_observations"
    DECREASE = "counter_decrease"


@dataclass(frozen=True)
class ScheduleCoverage:
    """Expected instants matched exactly, counting each UTC instant once."""

    expected_slots: int
    absent_slots: int
    valid_slots: int

    @property
    def fraction(self) -> Decimal | None:
        if not self.expected_slots:
            return None
        return Decimal(self.valid_slots) / self.expected_slots


@dataclass(frozen=True, kw_only=True)
class TrendResult:
    """Window and coverage remain available even when growth is undefined."""

    product_identity: tuple[str, str, str] | None
    data_source: str | None
    is_simulated: bool | None
    start: datetime
    end: datetime
    observed_count: int
    valid_count: int
    first_valid_at: datetime | None
    last_valid_at: datetime | None
    schedule: ScheduleCoverage | None
    status: TrendStatus
    decreases: tuple[ObservationChange, ...]
    product_name: str | None = None
    absolute_growth: int | None = None
    percentage_growth: Decimal | None = None
    average_daily_growth: Decimal | None = None

    @property
    def missing_sales_count(self) -> int:
        return self.observed_count - self.valid_count

    @property
    def elapsed_days(self) -> Decimal | None:
        if self.first_valid_at is None or self.last_valid_at is None:
            return None
        span = self.last_valid_at - self.first_valid_at
        return Decimal(span // MICROSECOND) / MICROSECONDS_PER_DAY


def as_utc(value: datetime) -> datetime:
    """Validate an analysis timestamp and represent its instant in UTC."""
    if not isinstance(value, datetime):
        raise TypeError("Expected a datetime")
    if value.utcoffset() is None:
        raise ValueError("Expected a timezone-aware datetime")
    return value.astimezone(UTC)


def calculate_trend(
    observations: Iterable[ProductObservation],
    start: datetime,
    end: datetime,
    *,
    expected_timestamps: Iterable[datetime] | None = None,
) -> TrendResult:
    """Measure a single history in [start, end), without filling gaps."""
    start, end = as_utc(start), as_utc(end)
    if start >= end:
        raise ValueError("start must be earlier than end")

    history = None
    window = []
    for row in observations:
        if not isinstance(row, ProductObservation):
            raise TypeError("Expected a ProductObservation")
        key = (row.product.identity, row.data_source, row.is_simulated)
        if history is None:
            history = key
        elif history != key:
            raise ValueError("Mixed identities, sources or simulation flags")
        if start <= as_utc(row.observed_at) < end:
            window.append(row)

    rows, report = clean_observations(window)
    known = {
        as_utc(row.observed_at): row.sales_count
        for row in rows
        if row.sales_count is not None
    }
    first = min(known, default=None)
    last = max(known, default=None)
    schedule = None
    if expected_timestamps is not None:
        slots = {t for t in map(as_utc, expected_timestamps) if start <= t < end}
        observed = {as_utc(row.observed_at) for row in rows}
        schedule = ScheduleCoverage(
            len(slots), len(slots - observed), len(slots & known.keys())
        )

    absolute = percentage = daily = None
    if report.sales_decreases:
        status = TrendStatus.DECREASE
    elif first is None or last is None or first == last:
        status = TrendStatus.INSUFFICIENT
    else:
        baseline = known[first]
        absolute = known[last] - baseline
        micros = (last - first) // MICROSECOND
        daily = Decimal(absolute * MICROSECONDS_PER_DAY) / micros
        if baseline == 0:
            status = TrendStatus.ZERO_BASELINE
        else:
            status = TrendStatus.OK
            percentage = Decimal(absolute * 100) / baseline

    identity, source, simulated = history or (None, None, None)
    return TrendResult(
        product_identity=identity,
        product_name=rows[-1].product.name if rows else None,
        data_source=source,
        is_simulated=simulated,
        start=start,
        end=end,
        observed_count=len(rows),
        valid_count=len(known),
        first_valid_at=first,
        last_valid_at=last,
        schedule=schedule,
        status=status,
        decreases=tuple(report.sales_decreases),
        absolute_growth=absolute,
        percentage_growth=percentage,
        average_daily_growth=daily,
    )
