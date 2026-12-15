"""Replay the November USD billed-cost example with versioned inputs."""
import json
from pathlib import Path

import duckdb

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def allocate(connection, export, rule):
    shares = json.loads(rule.read_text())
    if set(shares) != {"Payments", "Platform"} or any(
        type(value) is not int or value < 0 for value in shares.values()
    ) or sum(shares.values()) != 100:
        raise ValueError("Expected two nonnegative whole percentages totaling 100")
    rows = connection.execute(
        "select id, owner, billed_cents from read_csv(?, "
        "columns={'id':'VARCHAR','owner':'VARCHAR','billed_cents':'BIGINT'}) order by id",
        [str(export)],
    ).fetchall()
    totals = {"Payments": 0, "Platform": 0}
    trace = {}
    for line, owner, cents in rows:
        if not line or line in trace or owner not in (*totals, "Shared") or cents is None:
            raise ValueError(f"Invalid billing row {line}")
        # Platform receives the residual cent on a shared line.
        payments = cents * shares["Payments"] // 100 if owner == "Shared" else (
            cents if owner == "Payments" else 0
        )
        trace[line] = {"Payments": payments, "Platform": cents - payments}
        for team in totals:
            totals[team] += trace[line][team]
    return {"source": export.name, "rule": rule.name, "totals_cents": totals,
            "company_cents": sum(row[2] for row in rows), "rows_cents": trace}


def investigate():
    with duckdb.connect() as connection:
        runs = [allocate(connection, EXAMPLES / f"{export}.csv", EXAMPLES / f"{rule}.json")
                for export, rule in [("closed", "original"), ("revised", "original"),
                                     ("revised", "updated")]]
    old, corrected, final = [run["totals_cents"]["Payments"] for run in runs]
    return {"period": "November 2026", "currency": "USD", "basis": "billed",
            "payments_change_cents": final - old, "billing_correction_cents": corrected - old,
            "rule_change_after_correction_cents": final - corrected, "runs": runs}


if __name__ == "__main__":
    print(json.dumps(investigate(), indent=2))
