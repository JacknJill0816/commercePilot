"""Source-specific readers for standardised product observations."""

import json
from abc import ABC, abstractmethod
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .models import Product, ProductObservation


class PlatformAdapter(ABC):
    """Common entry point for loading product observations."""

    @abstractmethod
    def load_observations(self) -> list[ProductObservation]:
        """Return all observations or raise an error without partial results."""


class SimulatedJsonAdapter(PlatformAdapter):
    """Read a local UTF-8 file in the project's simulated sample format."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load_observations(self) -> list[ProductObservation]:
        """Preserve file order and report the first invalid record by number."""
        try:
            rows = json.loads(self.path.read_text(encoding="utf-8"))
        except UnicodeDecodeError as exc:
            raise ValueError(f"{self.path}: expected UTF-8 text") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f"{self.path}: invalid JSON: {exc}") from exc

        if not isinstance(rows, list):
            raise ValueError(f"{self.path}: expected a JSON array")

        observations = []
        for number, row in enumerate(rows, start=1):
            try:
                observations.append(self._parse_record(row))
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"{self.path}: record {number}: {exc}"
                ) from exc
        return observations

    @staticmethod
    def _parse_record(row: object) -> ProductObservation:
        if not isinstance(row, dict):
            raise ValueError("expected a JSON object")
        if row.get("is_simulated") is not True:
            raise ValueError("is_simulated must be true")
        if not isinstance(row.get("product"), dict):
            raise ValueError("product must be a JSON object")

        product = Product(**row["product"])
        if product.platform != "simulated":
            raise ValueError("product.platform must be simulated")
        if not isinstance(row.get("price"), str):
            raise ValueError("price must be a decimal string")
        try:
            price = Decimal(row["price"])
        except InvalidOperation as exc:
            raise ValueError("invalid price") from exc
        try:
            observed_at = datetime.fromisoformat(row["observed_at"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("expected ISO timestamp for observed_at") from exc

        fields = row.copy()
        fields.update(product=product, price=price, observed_at=observed_at)
        return ProductObservation(**fields)
