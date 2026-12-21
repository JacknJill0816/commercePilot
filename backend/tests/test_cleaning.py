"""Cross-record policy tests using fictional observations only."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from commercepilot.adapters import SimulatedJsonAdapter
from commercepilot.cleaning import (
    CleaningReport,
    ObservationChange,
    ObservationConflictError,
    clean_observations,
)
from commercepilot.models import Product, ProductObservation


TESTS = Path(__file__).resolve().parent
BASE = ProductObservation(
    product=Product(
        platform="example",
        market="PH",
        product_id="01",
        name="Test item",
        category="Test category",
    ),
    observed_at=datetime(2026, 1, 1, tzinfo=UTC),
    price=Decimal("2.50"),
    currency="PHP",
    sales_count=10,
    ranking=2,
    is_simulated=True,
    data_source="fixture",
)
DAY = timedelta(days=1)


def test_empty_and_invalid_input() -> None:
    assert clean_observations([]) == ([], CleaningReport())
    with pytest.raises(TypeError, match="ProductObservation"):
        clean_observations([None])


def test_duplicates_include_equivalent_instants() -> None:
    same_time = datetime.fromisoformat("2026-01-01T08:00:00+08:00")
    rows = [BASE, replace(BASE), replace(BASE, observed_at=same_time)]
    cleaned, report = clean_observations(rows)
    assert cleaned == [BASE]
    assert report == CleaningReport(duplicates_removed=2)


@pytest.mark.parametrize(
    "other",
    [
        replace(BASE, product=replace(BASE.product, name="Other")),
        replace(BASE, product=replace(BASE.product, category="Other")),
        replace(BASE, price=Decimal("2.51")),
        replace(BASE, currency="USD"),
        replace(BASE, sales_count=None),
        replace(BASE, ranking=None),
        replace(BASE, is_simulated=False),
    ],
)
def test_conflict_rejects_entire_batch(
    other: ProductObservation,
) -> None:
    later = replace(BASE, observed_at=BASE.observed_at + DAY)
    with pytest.raises(ObservationConflictError) as error:
        clean_observations([BASE, later, replace(BASE), other])
    assert error.value.identity == (
        BASE.product.identity, BASE.observed_at, BASE.data_source
    )
    assert len(error.value.differences) == 1


def test_conflict_stops_reading_and_reports_every_difference() -> None:
    def records():
        yield BASE
        yield replace(
            BASE,
            product=replace(BASE.product, name="Other"),
            sales_count=None,
            observed_at=datetime.fromisoformat("2026-01-01T08:00:00+08:00"),
        )
        pytest.fail("Cleaner consumed input after the first conflict")

    with pytest.raises(ObservationConflictError) as error:
        clean_observations(records())
    assert error.value.differences == {
        "product.name": ("Test item", "Other"),
        "sales_count": (10, None),
    }
    message = str(error.value)
    assert repr(BASE.product.identity) in message
    assert BASE.observed_at.isoformat() in message
    assert BASE.data_source in message
    assert "product.name" in message and "sales_count" in message


def test_order_and_independent_sources_and_products() -> None:
    source = replace(BASE, data_source="second", currency="USD", sales_count=1)
    market = replace(
        BASE,
        product=replace(BASE.product, market="TH"),
        currency="THB",
        sales_count=0,
    )
    later = replace(BASE, observed_at=BASE.observed_at + DAY)
    expected = [BASE, source, later, market]
    rows = expected[::-1]
    assert clean_observations(rows) == (expected, CleaningReport())
    assert rows == expected[::-1]


def test_missing_count_does_not_hide_decrease_or_currency_change() -> None:
    missing = replace(
        BASE,
        observed_at=BASE.observed_at + DAY,
        currency="USD",
        sales_count=None,
        ranking=None,
    )
    later = replace(
        missing, observed_at=BASE.observed_at + 4 * DAY, sales_count=0
    )
    cleaned, report = clean_observations([later, missing, BASE])
    assert cleaned == [BASE, missing, later]
    assert report.currency_changes == [ObservationChange(BASE, missing)]
    assert report.sales_decreases == [ObservationChange(BASE, later)]


def test_reset_fixture_preserves_all_snapshots() -> None:
    path = TESTS / "fixtures/counter_reset.json"
    rows = SimulatedJsonAdapter(path).load_observations()
    cleaned, report = clean_observations(reversed(rows))
    assert cleaned == rows
    assert report == CleaningReport(
        sales_decreases=[ObservationChange(rows[1], rows[2])]
    )


def test_full_sample_preserves_every_original_object() -> None:
    path = TESTS.parents[1] / "data/sample/simulated_products.json"
    rows = SimulatedJsonAdapter(path).load_observations()
    cleaned, report = clean_observations(rows)
    assert len(cleaned) == len(rows) == 59
    assert {id(row) for row in cleaned} == {id(row) for row in rows}
    assert report == CleaningReport()
    assert clean_observations(reversed(rows)) == (cleaned, report)
