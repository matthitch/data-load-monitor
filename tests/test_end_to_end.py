"""Generate 60 days, run the monitor over all of them, and check what it caught."""

from datetime import date
from pathlib import Path

import pytest

from data_load_monitor.db import connect
from data_load_monitor.generate import generate
from data_load_monitor.run import run_all, run_day

# Problem type -> the check that should catch it.
EXPECTED_CHECK = {
    "missing_day": "freshness",
    "partial_load": "completeness.regions",
    "schema_change": "schema",
    "null_spike": "completeness.nulls",
    "duplicates": "completeness.duplicates",
    "cents": "distribution.amount",
}


@pytest.fixture(scope="module")
def monitored(tmp_path_factory: pytest.TempPathFactory):
    mp = pytest.MonkeyPatch()
    mp.delenv("ANTHROPIC_API_KEY", raising=False)
    root = tmp_path_factory.mktemp("e2e")
    problems = generate(root / "raw", date(2026, 10, 1), 60, seed=42)
    con = connect(root / "monitor.duckdb")
    outcomes = run_all(con, root / "raw")
    yield con, problems, outcomes, root
    con.close()
    mp.undo()


def failed_checks(con, day: str) -> set[str]:
    rows = con.execute(
        "SELECT check_name FROM check_results WHERE load_date = ? AND status = 'fail'", [day]
    ).fetchall()
    return {r[0] for r in rows}


def test_every_day_has_results(monitored) -> None:
    con, _, outcomes, _ = monitored
    assert len(outcomes) == 60
    assert con.execute("SELECT count(DISTINCT load_date) FROM check_results").fetchone()[0] == 60


@pytest.mark.parametrize("problem", list(EXPECTED_CHECK))
def test_each_problem_day_is_caught(monitored, problem: str) -> None:
    con, problems, _, _ = monitored
    day = next(d for d, p in problems.items() if p == problem)
    assert EXPECTED_CHECK[problem] in failed_checks(con, day)
    incident = con.execute("SELECT source FROM incidents WHERE load_date = ?", [day]).fetchall()
    assert incident == [("rules",)]


def test_no_false_alarms_on_normal_days(monitored) -> None:
    con, problems, _, _ = monitored
    rows = con.execute("SELECT DISTINCT load_date FROM check_results WHERE status = 'fail'").fetchall()
    assert {r[0].isoformat() for r in rows} == set(problems)


def test_bad_days_are_not_in_orders(monitored) -> None:
    con, problems, _, _ = monitored
    loaded = {r[0].isoformat() for r in con.execute("SELECT DISTINCT load_date FROM orders").fetchall()}
    assert loaded.isdisjoint(problems)
    assert len(loaded) == 60 - len(problems)
    quarantined = con.execute("SELECT count(*) FROM quarantine").fetchone()[0]
    assert quarantined == len(problems) - 1  # The missing day has no file to quarantine.


def test_rerun_does_not_duplicate(monitored) -> None:
    con, problems, _, root = monitored
    day = date.fromisoformat(next(iter(problems)))
    before = con.execute("SELECT count(*) FROM check_results").fetchone()[0]
    run_day(con, Path(root / "raw"), day)
    assert con.execute("SELECT count(*) FROM check_results").fetchone()[0] == before
