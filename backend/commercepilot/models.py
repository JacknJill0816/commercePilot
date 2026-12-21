"""Platform-independent product records and point-in-time observations."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal


def _require_text(name: str, value: str) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value or value != value.strip():
        raise ValueError(f"{name} must be nonempty without outer whitespace")


@dataclass(frozen=True, kw_only=True)
class Product:
    """Identify a listing independently of changes to its name or category."""

    platform: str
    market: str
    product_id: str
    name: str = field(compare=False)
    category: str = field(compare=False)

    def __post_init__(self) -> None:
        for key in ("platform", "market", "product_id", "name", "category"):
            _require_text(key, getattr(self, key))
        if not re.fullmatch(r"[A-Z]{2}", self.market):
            raise ValueError("market must be two uppercase ASCII letters")

    @property
    def identity(self) -> tuple[str, str, str]:
        return self.platform, self.market, self.product_id


@dataclass(frozen=True, kw_only=True)
class ProductObservation:
    """A snapshot with optional cumulative units sold and one-based rank."""

    product: Product
    observed_at: datetime
    price: Decimal
    currency: str
    data_source: str
    is_simulated: bool
    sales_count: int | None = None
    ranking: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.product, Product):
            raise TypeError("product must be a Product")
        if not isinstance(self.observed_at, datetime):
            raise TypeError("observed_at must be a datetime")
        if self.observed_at.utcoffset() is None:
            raise ValueError("observed_at must be timezone-aware")
        if not isinstance(self.price, Decimal):
            raise TypeError("price must be a Decimal")
        if not self.price.is_finite() or self.price < 0:
            raise ValueError("price must be finite and nonnegative")
        _require_text("currency", self.currency)
        if not re.fullmatch(r"[A-Z]{3}", self.currency):
            raise ValueError("currency must be three uppercase ASCII letters")
        _require_text("data_source", self.data_source)
        if not isinstance(self.is_simulated, bool):
            raise TypeError("is_simulated must be a boolean")

        for key, minimum in (("sales_count", 0), ("ranking", 1)):
            value = getattr(self, key)
            if value is None:
                continue
            if type(value) is not int:
                raise TypeError(f"{key} must be an integer or None")
            if value < minimum:
                raise ValueError(f"{key} must be at least {minimum}")
