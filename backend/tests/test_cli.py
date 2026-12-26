"""CLI argument and read-only integration tests using temporary files."""

import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from commercepilot.adapters import SimulatedJsonAdapter
from commercepilot.cli import main
from commercepilot.ingestion import ingest_observations
from commercepilot.repositories import PersistenceResult, ProductRepository


BACKEND = Path(__file__).resolve().parents[1]
SAMPLE = BACKEND.parent / "data/sample/simulated_products.json"
START = "2026-01-01T00:00:00Z"
END = "2026-01-06T00:00:00Z"


def command(path: Path, market="PH", start=START, end=END) -> list[str]:
    return [
        "rank", "--market", market, "--start", start, "--end", end,
        "--database", str(path),
    ]


@pytest.fixture
def database(tmp_path: Path) -> Path:
    path = tmp_path / "sample #1.db"
    ingest_observations(SimulatedJsonAdapter(SAMPLE), path)
    return path


@pytest.mark.parametrize(
    "market,lamp,rate,coverage",
    [
        ("PH", "Lumafern Pebble Lamp", "36.50", "4/4/5"),
        ("TH", "Mosswhirl Cloud Lamp", "31.75", "5/5/5"),
        ("MY", "Pipglow Orbit Lamp", "39.00", "4/5/5"),
    ],
)
def test_module_command(database, market, lamp, rate, coverage,
                        monkeypatch, capsys):
    before = database.read_bytes()
    process = subprocess.run(
        [sys.executable, "-m", "commercepilot.cli", *command(database, market)],
        cwd=BACKEND, capture_output=True, text=True, check=True,
    )
    assert not process.stderr
    output = process.stdout
    assert f"SIMULATED | {market} | simulated_sample" in output
    rows = [
        line.split() for line in output.splitlines() if line.startswith("   ")
    ]
    assert [row[:2] for row in rows] == [
        ["1", "001"], ["2", "004"], ["3", "002"], ["4", "003"]
    ]
    assert lamp in output and rows[0][-2] == rate
    assert rows[1][-3] == "N/A"
    assert output.count("/N/A") == 4 and "Excluded: 0" in output

    # Exercise the known sample schedule without using the real demo file.
    monkeypatch.setattr("commercepilot.cli.DEFAULT_DATABASE", database)
    offset = "+07:00" if market == "TH" else "+08:00"
    args = command(database, market, "2026-01-01T00:00" + offset,
                   "2026-01-06T00:00" + offset)
    assert main(args[:-2]) == 0  # Omit --database and its path.
    known = capsys.readouterr().out
    assert coverage in known and "Excluded: 0" in known
    assert known.count("/5\n") == 4
    assert database.read_bytes() == before


def test_limit_and_latest_name(database, capsys):
    with closing(sqlite3.connect(database, autocommit=True)) as db:
        db.execute("""
            UPDATE product_observations SET name = 'Renamed lamp'
            WHERE market = 'PH' AND product_id = '001'
            AND observed_at_original LIKE '2026-01-05%'
        """)
    assert main(command(database) + ["--top", "1"]) == 0
    output = capsys.readouterr().out
    assert "Renamed lamp" in output and "Cup" not in output
    assert "Showing 1 of 4 eligible | Excluded: 0" in output


def test_exclusions_and_exclusive_end(database, capsys):
    args = command(database, end="2026-01-02T12:00:00+08:00")
    assert main(args) == 0
    output = capsys.readouterr().out
    assert "No eligible products" in output
    assert "Excluded: 4" in output
    assert output.count("fewer than two") == 4
    with closing(sqlite3.connect(database, autocommit=True)) as db:
        db.execute("""
            UPDATE product_observations SET sales_count = 0
            WHERE market = 'PH' AND product_id = '001'
            AND observed_at_original LIKE '2026-01-03%'
        """)
    assert main(command(database) + ["--top", "1"]) == 0
    output = capsys.readouterr().out
    assert "Showing 1 of 3 eligible | Excluded: 1" in output
    assert "counter decreased" in output


def test_empty_window(database, capsys):
    assert main(command(database, start=END, end="2026-02-01T00:00Z")) == 0
    assert "No matching observations" in capsys.readouterr().out


def test_reset_replay_history_and_cli(tmp_path, capsys):
    path = tmp_path / "replay.db"
    fixture = BACKEND / "tests/fixtures/counter_reset.json"
    rows = json.loads(fixture.read_text(encoding="utf-8"))
    # Route a copy through the CLI's selected source, preserving the fixture.
    selected = [dict(row, data_source="simulated_sample") for row in rows]
    source = tmp_path / "input.json"
    source.write_text(
        json.dumps([*rows, *selected, selected[0]]), encoding="utf-8"
    )
    adapter = SimulatedJsonAdapter(source)
    for expected in (PersistenceResult(1, 8, 0), PersistenceResult(0, 0, 8)):
        result = ingest_observations(adapter, path)
        assert result.cleaning_report.duplicates_removed == 1
        assert len(result.cleaning_report.sales_decreases) == 2
        assert result.persistence_result == expected

    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        history = ProductRepository(db).get_product_history(
            "simulated", "PH", "reset",
            data_source="simulated_sample", is_simulated=True,
        )
        assert [r.sales_count for r in history] == [48, 51, 0, 2]

    assert main(command(path)) == 0
    output = capsys.readouterr().out
    assert "Showing 0 of 0 eligible | Excluded: 1" in output
    assert "counter decreased (growth N/A)" in output

    # The reset is outside this window. The post-reset zero is valid.
    assert main(command(path, start="2026-01-03T12:00+08:00")) == 0
    output = capsys.readouterr().out
    assert "Showing 1 of 1 eligible | Excluded: 0" in output
    line = next(line for line in output.splitlines() if "Test Lamp" in line)
    assert line.split()[-4:] == ["2", "N/A", "2.00", "2/2/N/A"]


def test_custom_database_has_no_assumed_schedule(database, capsys):
    args = command(database, start="2026-01-03T00:00:00+08:00",
                   end="2026-01-06T00:00:00+08:00")
    assert main(args) == 0
    output = capsys.readouterr().out
    pouch = next(line for line in output.splitlines() if "Pouch" in line)
    assert pouch.split()[-4:] == ["1", "2.33%", "1.00", "2/2/N/A"]
    assert output.count("/N/A") == 4


def test_sample_schedule_stays_inside_known_period(database, monkeypatch, capsys):
    monkeypatch.setattr("commercepilot.cli.DEFAULT_DATABASE", database)
    args = command(database, start="2026-01-03T00:00:00+08:00",
                   end="2026-01-06T00:00:00+08:00")
    assert main(args) == 0
    assert "2/2/3" in capsys.readouterr().out
    assert main(command(database, end="2026-02-01T00:00Z")) == 0
    assert capsys.readouterr().out.count("/N/A") == 4


@pytest.mark.parametrize(
    "options",
    [
        ["--market", "US"], ["--top", "0"], ["--top", "-1"],
        ["--top", "1.5"], ["--start", "2026-01-01T00:00"],
        ["--end", "invalid"], ["--end", START],
        ["--end", "2025-12-31T00:00Z"],
    ],
)
def test_invalid_arguments(tmp_path, options, capsys):
    with pytest.raises(SystemExit) as error:
        main(command(tmp_path / "absent.db") + options)
    assert error.value.code == 2
    assert "error:" in capsys.readouterr().err


def test_missing_and_invalid_database(tmp_path, capsys):
    path = tmp_path / "missing.db"
    assert main(command(path)) == 1
    assert "not found" in capsys.readouterr().err
    assert not path.exists()
    for content in (b"", b"not a database"):
        path.write_bytes(content)
        assert main(command(path)) == 1
        assert "Cannot rank" in capsys.readouterr().err
        assert path.read_bytes() == content
