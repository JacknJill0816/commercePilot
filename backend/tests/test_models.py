"""All examples are synthetic test inputs."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from commercepilot.models import Product, ProductObservation


PRODUCT = Product(
    platform="fixture",
    market="PH",
    product_id="001",
    name="Test item",
    category="Test category",
)
SNAPSHOT = ProductObservation(
    product=PRODUCT,
    observed_at=datetime(2026, 1, 1, tzinfo=UTC),
    price=Decimal("1.20"),
    currency="PHP",
    data_source="unit-test",
    is_simulated=True,
)


def test_identity_ignores_descriptive_changes() -> None:
    renamed = replace(PRODUCT, name="Renamed", category="Updated")
    assert SNAPSHOT.product.identity == ("fixture", "PH", "001")
    assert len({PRODUCT, renamed}) == 1


@pytest.mark.parametrize(
    "changes", [{"market": "TH"}, {"platform": "other"}, {"product_id": "1"}]
)
def test_each_identity_component_matters(changes: dict[str, str]) -> None:
    other = replace(PRODUCT, **changes)
    assert other != PRODUCT
    assert other.identity != PRODUCT.identity


@pytest.mark.parametrize(
    "market,currency", [("PH", "PHP"), ("TH", "THB"), ("MY", "MYR")]
)
def test_market_and_local_time(market: str, currency: str) -> None:
    local = SNAPSHOT.observed_at.astimezone(timezone(timedelta(hours=7)))
    observation = replace(
        SNAPSHOT,
        product=replace(PRODUCT, market=market),
        currency=currency,
        observed_at=local,
        sales_count=3,
    )
    assert observation.product.market == market
    assert observation.sales_count == 3
    assert observation.observed_at == SNAPSHOT.observed_at


def test_missing_measurements_are_independent_of_zero() -> None:
    assert SNAPSHOT.sales_count is None
    assert SNAPSHOT.ranking is None
    ranked = replace(SNAPSHOT, ranking=1)
    assert ranked.sales_count is None
    assert ranked.ranking == 1
    zero = replace(SNAPSHOT, sales_count=0, price=Decimal("0"))
    assert zero.sales_count == 0
    assert zero.ranking is None
    assert zero.price == Decimal("0")


@pytest.mark.parametrize(
    "key,value",
    [
        ("platform", ""),
        ("market", "ph"),
        ("market", "PHL"),
        ("product_id", " 001"),
        ("name", " "),
        ("category", ""),
    ],
)
def test_invalid_product(key: str, value: str) -> None:
    with pytest.raises(ValueError, match=key):
        replace(PRODUCT, **{key: value})


@pytest.mark.parametrize(
    "key,value,error",
    [
        ("product", "001", TypeError),
        ("observed_at", datetime(2026, 1, 1), ValueError),
        ("observed_at", "2026-01-01", TypeError),
        ("price", Decimal("-0.01"), ValueError),
        ("price", Decimal("NaN"), ValueError),
        ("price", Decimal("Infinity"), ValueError),
        ("price", 1.2, TypeError),
        ("price", None, TypeError),
        ("currency", "php", ValueError),
        ("currency", "PH", ValueError),
        ("data_source", " ", ValueError),
        ("is_simulated", 1, TypeError),
        ("sales_count", -1, ValueError),
        ("sales_count", True, TypeError),
        ("sales_count", 1.5, TypeError),
        ("ranking", 0, ValueError),
        ("ranking", -1, ValueError),
        ("ranking", False, TypeError),
    ],
)
def test_invalid_observation(
    key: str, value: object, error: type[Exception]
) -> None:
    with pytest.raises(error, match=key):
        replace(SNAPSHOT, **{key: value})
