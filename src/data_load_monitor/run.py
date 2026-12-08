"""Check each day's load, save the results, and load or quarantine the data.

Run all days:  python -m data_load_monitor.run --all
Run one day:   python -m data_load_monitor.run --date 2026-10-15
"""

from __future__ import annotations

import argparse
import logging
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pandas as pd

from data_load_monitor import config
from data_load_monitor.baseline import load_history, save_profile
from data_load_monitor.checks import FAIL, WARN, CheckResult
from data_load_monitor.checks.suite import run_all_checks
from data_load_monitor.db import clear_date, connect
from data_load_monitor.generate import file_path
from data_load_monitor.loader import load_profile
from data_load_monitor.summarize import IncidentSummary, summarize


@dataclass
class DayOutcome:
    load_date: date
    results: list[CheckResult]
    incident: IncidentSummary | None

    @property
    def status(self) -> str:
        statuses = {r.status for r in self.results}
        return "FAIL" if FAIL in statuses else "WARN" if WARN in statuses else "PASS"

    def line(self) -> str:
        flagged = [f"{r.check_name}({r.status})" for r in self.results if r.status in (FAIL, WARN)]
        return f"{self.load_date}  {self.status:<4}  {', '.join(flagged)}".rstrip()


def save_results(con: duckdb.DuckDBPyConnection, load_date: date, results: list[CheckResult]) -> None:
    run_id = uuid.uuid4().hex[:12]
    con.executemany(
        """INSERT INTO check_results
           (run_id, load_date, check_name, status, observed, expected, threshold, message)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        [[run_id, load_date, r.check_name, r.status, r.observed, r.expected, r.threshold, r.message]
         for r in results],
    )


def load_orders(con: duckdb.DuckDBPyConnection, load_date: date, df: pd.DataFrame) -> None:
    """Append a clean day to the orders table."""
    cols = ", ".join(config.EXPECTED_SCHEMA)
    con.register("day_rows", df)
    con.execute(f"INSERT INTO orders ({cols}, load_date) SELECT {cols}, ? FROM day_rows", [load_date])
    con.unregister("day_rows")


def quarantine(con: duckdb.DuckDBPyConnection, load_date: date, path: Path, rows: int,
               results: list[CheckResult]) -> None:
    """Record a blocked day. The file stays on disk for review."""
    reasons = "; ".join(r.message for r in results if r.failed)
    con.execute(
        "INSERT INTO quarantine (load_date, file_path, row_count, reasons) VALUES (?, ?, ?, ?)",
        [load_date, str(path), rows, reasons],
    )


def save_incident(con: duckdb.DuckDBPyConnection, s: IncidentSummary) -> None:
    con.execute(
        """INSERT INTO incidents (load_date, what_broke, likely_cause, confidence, next_step, source, model)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [s.load_date, s.what_broke, s.likely_cause, s.confidence, s.next_step, s.source, s.model],
    )


def run_day(con: duckdb.DuckDBPyConnection, raw_dir: Path, load_date: date, client=None) -> DayOutcome:
    """Check one day, store everything, and load or quarantine the file."""
    path = file_path(raw_dir, load_date)
    profile, df = load_profile(load_date, path)
    history = load_history(con, load_date)
    results = run_all_checks(profile, history)
    failed = any(r.failed for r in results)

    clear_date(con, load_date)
    save_results(con, load_date, results)
    save_profile(con, profile, passed=profile.file_found and not failed)

    incident = None
    if df is not None and not failed:
        load_orders(con, load_date, df)
    elif df is not None:
        quarantine(con, load_date, path, profile.row_count, results)
    if failed:
        incident = summarize(results, profile, history, client)
        save_incident(con, incident)
    return DayOutcome(load_date, results, incident)


def dates_in(raw_dir: Path) -> list[date]:
    """Every date from the first to the last file, including gaps."""
    found = sorted(date.fromisoformat(p.stem.removeprefix("orders_")) for p in raw_dir.glob("orders_*.csv"))
    if not found:
        return []
    return [found[0] + timedelta(days=i) for i in range((found[-1] - found[0]).days + 1)]


def run_all(con: duckdb.DuckDBPyConnection, raw_dir: Path, client=None) -> list[DayOutcome]:
    return [run_day(con, raw_dir, d, client) for d in dates_in(raw_dir)]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check daily order loads.")
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--all", action="store_true", help="Replay every day in order.")
    which.add_argument("--date", type=date.fromisoformat, help="Check one day (YYYY-MM-DD).")
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR)
    parser.add_argument("--db", type=Path, default=config.DB_PATH)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    con = connect(args.db)
    print("AI summaries:", f"on ({config.model_name()})" if config.has_api_key() else "off (rule-based)")
    outcomes = run_all(con, args.raw) if args.all else [run_day(con, args.raw, args.date)]
    for outcome in outcomes:
        print(outcome.line())
    incidents = [o.incident for o in outcomes if o.incident]
    for incident in incidents:
        print()
        print(incident.as_text())
    print(f"\n{len(outcomes)} day(s) checked, {len(incidents)} incident(s). Results saved to {args.db}.")
    con.close()


if __name__ == "__main__":
    main()
