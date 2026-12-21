"""Cross-record checks for validated observations from any platform."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from .models import ProductObservation


@dataclass(frozen=True)
class ObservationChange:
    """Two snapshots that triggered a warning, in chronological order."""

    previous: ProductObservation
    current: ProductObservation


@dataclass
class CleaningReport:
    """Duplicate count and warnings for a successfully cleaned batch."""

    duplicates_removed: int = 0
    sales_decreases: list[ObservationChange] = field(default_factory=list)
    currency_changes: list[ObservationChange] = field(default_factory=list)


def _identity(
    row: ProductObservation,
) -> tuple[tuple[str, str, str], datetime, str]:
    if not isinstance(row, ProductObservation):
        raise TypeError("Expected a ProductObservation")
    return (
        row.product.identity,
        row.observed_at.astimezone(UTC),
        row.data_source,
    )


def _payload(row: ProductObservation) -> dict[str, object]:
    # Product equality intentionally ignores both descriptive fields.
    return {
        "product.name": row.product.name,
        "product.category": row.product.category,
        "price": row.price,
        "currency": row.currency,
        "sales_count": row.sales_count,
        "ranking": row.ranking,
        "is_simulated": row.is_simulated,
    }


class ObservationConflictError(ValueError):
    """Two records share an observation identity but disagree on values."""

    def __init__(
        self, first: ProductObservation, conflicting: ProductObservation
    ) -> None:
        self.identity = _identity(first)
        product, timestamp, source = self.identity
        left, right = _payload(first), _payload(conflicting)
        self.differences = {
            key: (value, right[key])
            for key, value in left.items()
            if value != right[key]
        }
        super().__init__(
            f"Conflicting observations for product={product!r}, "
            f"observed_at={timestamp.isoformat()}, data_source={source!r}. "
            f"Differing fields: {', '.join(self.differences)}"
        )


def check_matching_payload(
    first: ProductObservation, incoming: ProductObservation
) -> None:
    """Reject differing payloads after the caller has matched identities."""
    if _payload(first) != _payload(incoming):
        raise ObservationConflictError(first, incoming)


def clean_observations(
    observations: Iterable[ProductObservation],
) -> tuple[list[ProductObservation], CleaningReport]:
    """Return ordered snapshots and a report or raise ObservationConflictError."""
    report = CleaningReport()
    unique = {}
    for row in observations:
        key = _identity(row)
        if key not in unique:
            unique[key] = row
        else:
            check_matching_payload(unique[key], row)
            report.duplicates_removed += 1

    cleaned = [unique[key] for key in sorted(unique)]
    previous = {}
    last_known_sales = {}

    for current in cleaned:
        stream = (current.product.identity, current.data_source)
        prior = previous.get(stream)
        if prior is not None and prior.currency != current.currency:
            report.currency_changes.append(ObservationChange(prior, current))
        previous[stream] = current

        if current.sales_count is None:
            continue
        prior = last_known_sales.get(stream)
        if prior is not None and current.sales_count < prior.sales_count:
            report.sales_decreases.append(ObservationChange(prior, current))
        last_known_sales[stream] = current

    return cleaned, report
