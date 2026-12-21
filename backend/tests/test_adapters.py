"""Exercise the public adapter contract with sample and temporary files."""

import json
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from commercepilot.adapters import PlatformAdapter, SimulatedJsonAdapter
from commercepilot.models import Product, ProductObservation


TESTS = Path(__file__).resolve().parent
SAMPLE = TESTS.parents[1] / "data/sample/simulated_products.json"


def test_contract_requires_loader() -> None:
    with pytest.raises(TypeError, match="load_observations"):
        PlatformAdapter()


def test_full_sample_round_trip() -> None:
    adapter = SimulatedJsonAdapter(str(SAMPLE))
    assert isinstance(adapter, PlatformAdapter)
    observations = adapter.load_observations()
    rows = json.loads(SAMPLE.read_text(encoding="utf-8"))
    assert len(observations) == len(rows) == 59
    for observation, row in zip(observations, rows, strict=True):
        assert isinstance(observation, ProductObservation)
        assert isinstance(observation.product, Product)
        assert isinstance(observation.price, Decimal)
        assert isinstance(observation.observed_at, datetime)
        assert observation.observed_at.utcoffset() is not None
        assert observation.is_simulated is True
        fields = asdict(observation)
        fields["price"] = str(observation.price)
        fields["observed_at"] = observation.observed_at.isoformat()
        assert fields == row


def test_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "missing.json"
    with pytest.raises(FileNotFoundError) as error:
        SimulatedJsonAdapter(path).load_observations()
    assert error.value.filename == str(path)


@pytest.mark.parametrize(
    "content,reason",
    [
        (b"\xff", "UTF-8"),
        (b"[{", "line 1 column"),
        (b"{}", "JSON array"),
        (b"[null]", "record 1: expected a JSON object"),
    ],
)
def test_bad_input(tmp_path: Path, content: bytes, reason: str) -> None:
    path = tmp_path / "bad.json"
    path.write_bytes(content)
    with pytest.raises(ValueError, match=reason) as error:
        SimulatedJsonAdapter(path).load_observations()
    assert str(path) in str(error.value)


@pytest.mark.parametrize(
    "key,value,reason",
    [
        ("product", [], "product"),
        ("product", {}, "product_id"),
        ("price", 1.25, "price"),
        ("price", "oops", "price"),
        ("observed_at", "yesterday", "observed_at"),
        ("is_simulated", False, "is_simulated"),
        ("is_simulated", 1, "is_simulated"),
        ("data_source", "", "data_source"),
        ("unexpected", 3, "unexpected"),
    ],
)
def test_bad_second_record(
    tmp_path: Path, key: str, value: object, reason: str
) -> None:
    rows = json.loads(SAMPLE.read_text(encoding="utf-8"))[:3]
    rows[1][key] = value
    path = tmp_path / "sample.json"
    path.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(ValueError, match=f"record 2: .*{reason}") as error:
        SimulatedJsonAdapter(path).load_observations()
    assert str(path) in str(error.value)


def test_optional_metrics_and_provenance(tmp_path: Path) -> None:
    row = json.loads(SAMPLE.read_text(encoding="utf-8"))[0]
    del row["ranking"], row["sales_count"]
    path = tmp_path / "sample.json"
    adapter = SimulatedJsonAdapter(path)
    path.write_text(json.dumps([row]), encoding="utf-8")
    observation, = adapter.load_observations()
    assert observation.sales_count is None
    assert observation.ranking is None

    row["product"]["platform"] = "other"
    path.write_text(json.dumps([row]), encoding="utf-8")
    with pytest.raises(ValueError, match="product.platform"):
        adapter.load_observations()

    del row["is_simulated"]
    path.write_text(json.dumps([row]), encoding="utf-8")
    with pytest.raises(ValueError, match="is_simulated"):
        adapter.load_observations()
