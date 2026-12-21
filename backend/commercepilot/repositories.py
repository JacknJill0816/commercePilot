"""Atomic SQLite writes and chronological observation queries."""

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from .cleaning import check_matching_payload, clean_observations
from .models import Product, ProductObservation


@dataclass(frozen=True)
class PersistenceResult:
    """Counts for one successfully committed batch."""

    inserted_products: int
    inserted_observations: int
    skipped_duplicates: int


def _utc_key(timestamp: datetime) -> str:
    if not isinstance(timestamp, datetime):
        raise TypeError("Expected a datetime")
    if timestamp.utcoffset() is None:
        raise ValueError("Expected a timezone-aware datetime")
    utc = timestamp.astimezone(UTC)
    return utc.isoformat(timespec="microseconds").replace("+00:00", "Z")


def _restore(row: sqlite3.Row) -> ProductObservation:
    """Rebuild the stored snapshot and verify both timestamp columns agree."""
    observation = ProductObservation(
        product=Product(
            platform=row["platform"],
            market=row["market"],
            product_id=row["product_id"],
            name=row["name"],
            category=row["category"],
        ),
        observed_at=datetime.fromisoformat(row["observed_at_original"]),
        price=Decimal(row["price"]),
        currency=row["currency"],
        sales_count=row["sales_count"],
        ranking=row["ranking"],
        data_source=row["data_source"],
        is_simulated=bool(row["is_simulated"]),
    )
    if _utc_key(observation.observed_at) != row["observed_at_utc"]:
        raise ValueError("Stored observation timestamp disagrees with UTC key")
    return observation


class ProductRepository:
    """Access an initialised SQLite connection owned by the caller."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def get_product_history(
        self,
        platform: str,
        market: str,
        product_id: str,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        data_source: str | None = None,
        is_simulated: bool | None = None,
    ) -> list[ProductObservation]:
        """Return one listing's snapshots in the interval [start, end)."""
        return self._query(
            {"platform": platform, "market": market, "product_id": product_id},
            start, end, data_source, is_simulated,
        )

    def get_market_observations(
        self,
        market: str,
        *,
        platform: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        data_source: str | None = None,
        is_simulated: bool | None = None,
    ) -> list[ProductObservation]:
        """Return individual market snapshots in the interval [start, end)."""
        filters = {"market": market}
        if platform is not None:
            filters["platform"] = platform
        return self._query(filters, start, end, data_source, is_simulated)

    def _query(
        self,
        filters: dict[str, str],
        start: datetime | None,
        end: datetime | None,
        data_source: str | None,
        is_simulated: bool | None,
    ) -> list[ProductObservation]:
        lower = _utc_key(start) if start is not None else None
        upper = _utc_key(end) if end is not None else None
        if lower is not None and upper is not None and lower >= upper:
            raise ValueError("start must be earlier than end")

        # Column names come only from the two methods above.
        clauses = [f"{column} = ?" for column in filters]
        values: list[str | int] = list(filters.values())
        if lower is not None:
            clauses.append("observed_at_utc >= ?")
            values.append(lower)
        if upper is not None:
            clauses.append("observed_at_utc < ?")
            values.append(upper)
        if data_source is not None:
            clauses.append("data_source = ?")
            values.append(data_source)
        if is_simulated is not None:
            if not isinstance(is_simulated, bool):
                raise TypeError("is_simulated must be a boolean or None")
            clauses.append("is_simulated = ?")
            values.append(int(is_simulated))

        cursor = self._connection.execute(
            "SELECT * FROM product_observations WHERE "
            + " AND ".join(clauses)
            + " ORDER BY observed_at_utc, platform, product_id, data_source",
            values,
        )
        cursor.row_factory = sqlite3.Row
        return [_restore(row) for row in cursor]

    def save_observations(
        self, observations: Iterable[ProductObservation]
    ) -> PersistenceResult:
        """Save atomically and count duplicates within and across calls."""
        db = self._connection
        if db.in_transaction:
            raise sqlite3.ProgrammingError("Cannot save in active transaction")

        batch, report = clean_observations(observations)
        if not batch:
            return PersistenceResult(0, 0, 0)

        products = inserted = 0
        db.execute("BEGIN IMMEDIATE")
        try:
            for observation in batch:
                products += db.execute(
                    """
                    INSERT INTO products (platform, market, product_id)
                    VALUES (?, ?, ?)
                    ON CONFLICT (platform, market, product_id) DO NOTHING
                    """,
                    observation.product.identity,
                ).rowcount
                if self._insert_if_new(observation):
                    inserted += 1
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise

        skipped = report.duplicates_removed + len(batch) - inserted
        return PersistenceResult(products, inserted, skipped)

    def _insert_if_new(self, observation: ProductObservation) -> bool:
        """Return False only for an equivalent stored snapshot."""
        product = observation.product
        key = (
            *product.identity,
            _utc_key(observation.observed_at),
            observation.data_source,
        )
        cursor = self._connection.execute(
            """
            SELECT * FROM product_observations
            WHERE platform = ? AND market = ? AND product_id = ?
              AND observed_at_utc = ? AND data_source = ?
            """,
            key,
        )
        cursor.row_factory = sqlite3.Row
        existing = cursor.fetchone()
        if existing is not None:
            check_matching_payload(_restore(existing), observation)
            return False

        for field in ("sales_count", "ranking"):
            value = getattr(observation, field)
            if value is not None and value > 2**63 - 1:
                raise OverflowError(f"{field} exceeds SQLite INTEGER range")

        self._connection.execute(
            """
            INSERT INTO product_observations (
                platform, market, product_id, observed_at_utc, data_source,
                name, category, observed_at_original, price, currency,
                sales_count, ranking, is_simulated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                *key,
                product.name,
                product.category,
                observation.observed_at.isoformat(),
                str(observation.price),
                observation.currency,
                observation.sales_count,
                observation.ranking,
                int(observation.is_simulated),
            ),
        )
        return True
