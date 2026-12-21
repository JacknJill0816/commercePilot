"""Load and validate a complete source before opening the destination."""

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from .adapters import PlatformAdapter, SimulatedJsonAdapter
from .cleaning import CleaningReport, clean_observations
from .database import connect_database, initialise_schema
from .repositories import PersistenceResult, ProductRepository


DATA = Path(__file__).resolve().parents[2] / "data"
DEFAULT_DATABASE = DATA / "local" / "commercepilot.db"


@dataclass(frozen=True)
class IngestionResult:
    """Source duplicates belong to cleaning, stored matches to persistence."""

    input_count: int
    cleaned_count: int
    cleaning_report: CleaningReport
    persistence_result: PersistenceResult


def ingest_observations(
    adapter: PlatformAdapter, database_path: str | Path = DEFAULT_DATABASE
) -> IngestionResult:
    """Import one batch and close the owned connection on every exit."""
    rows = adapter.load_observations()
    cleaned, report = clean_observations(rows)

    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect_database(path)) as db:
        initialise_schema(db)
        result = ProductRepository(db).save_observations(cleaned)

    return IngestionResult(len(rows), len(cleaned), report, result)


if __name__ == "__main__":
    sample = SimulatedJsonAdapter(DATA / "sample" / "simulated_products.json")
    summary = ingest_observations(sample)
    print(f"Simulated dataset imported into {DEFAULT_DATABASE}")
    print(summary)
