import duckdb
import pytest

from src.close import EXAMPLES, allocate, investigate


def test_replay_november():
    report = investigate()
    assert report == investigate()
    closed, corrected, final = report["runs"]
    assert closed["totals_cents"]["Payments"] == 1200000
    assert final["totals_cents"]["Payments"] == 1440000
    assert report["billing_correction_cents"] == 60000
    assert report["rule_change_after_correction_cents"] == 180000
    assert final["company_cents"] - closed["company_cents"] == 60000
    assert final["rows_cents"]["platform-01"]["Payments"] == 780000
    for run in (closed, corrected, final):
        assert sum(run["totals_cents"].values()) == run["company_cents"]


def test_duplicate_source_line_is_rejected(tmp_path):
    export = tmp_path / "duplicate.csv"
    export.write_text("id,owner,billed_cents\na,Shared,101\na,Shared,101\n")
    with duckdb.connect() as connection, pytest.raises(ValueError, match="Invalid billing row a"):
        allocate(connection, export, EXAMPLES / "original.json")


def test_fractional_cent_goes_to_platform(tmp_path):
    export = tmp_path / "rounding.csv"
    export.write_text("id,owner,billed_cents\na,Shared,101\n")
    with duckdb.connect() as connection:
        run = allocate(connection, export, EXAMPLES / "original.json")
    assert run["totals_cents"] == {"Payments": 50, "Platform": 51}
