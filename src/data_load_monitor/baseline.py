"""Save day profiles and read recent passed days back as a baseline."""

from __future__ import annotations

import json
from datetime import date

import duckdb

from data_load_monitor.loader import DayProfile

# Enough days to find 4 of each weekday.
HISTORY_DAYS = 28


def save_profile(con: duckdb.DuckDBPyConnection, profile: DayProfile, passed: bool) -> None:
    """Store one day's profile. Only passed days feed later baselines."""
    con.execute(
        """INSERT INTO day_profiles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            profile.load_date, profile.weekday, profile.file_found, profile.row_count,
            json.dumps(profile.columns), json.dumps(profile.null_rates), profile.dup_rate,
            json.dumps(profile.region_counts), profile.median_amount, profile.mean_amount,
            profile.median_quantity, passed,
        ],
    )


def _row_to_profile(row: tuple) -> DayProfile:
    (load_date, _weekday, file_found, row_count, columns, null_rates, dup_rate,
     region_counts, median_amount, mean_amount, median_quantity) = row
    return DayProfile(
        load_date=load_date,
        file_found=file_found,
        row_count=row_count,
        columns=json.loads(columns),
        null_rates=json.loads(null_rates),
        dup_rate=dup_rate,
        region_counts=json.loads(region_counts),
        order_dates=[load_date.isoformat()],
        median_amount=median_amount,
        mean_amount=mean_amount,
        median_quantity=median_quantity,
    )


def load_history(
    con: duckdb.DuckDBPyConnection, load_date: date, days: int = HISTORY_DAYS
) -> list[DayProfile]:
    """Return passed days in the window before load_date, oldest first."""
    rows = con.execute(
        """SELECT load_date, weekday, file_found, row_count, columns, null_rates, dup_rate,
                  region_counts, median_amount, mean_amount, median_quantity
           FROM day_profiles
           WHERE passed AND load_date < ? AND load_date >= ? - INTERVAL (?) DAY
           ORDER BY load_date""",
        [load_date, load_date, days],
    ).fetchall()
    return [_row_to_profile(r) for r in rows]
