"""DuckDB connection and table setup."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import duckdb

from data_load_monitor.config import EXPECTED_SCHEMA

_ORDER_COLUMNS = ",\n    ".join(f"{name} {dtype}" for name, dtype in EXPECTED_SCHEMA.items())

TABLES: dict[str, str] = {
    "orders": f"""
        CREATE TABLE IF NOT EXISTS orders (
            {_ORDER_COLUMNS},
            load_date DATE NOT NULL
        )""",
    "quarantine": """
        CREATE TABLE IF NOT EXISTS quarantine (
            load_date DATE NOT NULL,
            file_path VARCHAR,
            row_count BIGINT,
            reasons VARCHAR,
            quarantined_at TIMESTAMP DEFAULT current_timestamp
        )""",
    "day_profiles": """
        CREATE TABLE IF NOT EXISTS day_profiles (
            load_date DATE PRIMARY KEY,
            weekday INTEGER,
            file_found BOOLEAN,
            row_count BIGINT,
            columns VARCHAR,
            null_rates VARCHAR,
            dup_rate DOUBLE,
            region_counts VARCHAR,
            median_amount DOUBLE,
            mean_amount DOUBLE,
            median_quantity DOUBLE,
            passed BOOLEAN
        )""",
    "check_results": """
        CREATE TABLE IF NOT EXISTS check_results (
            run_id VARCHAR,
            load_date DATE NOT NULL,
            check_name VARCHAR,
            status VARCHAR,
            observed VARCHAR,
            expected VARCHAR,
            threshold VARCHAR,
            message VARCHAR,
            checked_at TIMESTAMP DEFAULT current_timestamp
        )""",
    "incidents": """
        CREATE TABLE IF NOT EXISTS incidents (
            load_date DATE NOT NULL,
            what_broke VARCHAR,
            likely_cause VARCHAR,
            confidence VARCHAR,
            next_step VARCHAR,
            source VARCHAR,
            model VARCHAR,
            created_at TIMESTAMP DEFAULT current_timestamp
        )""",
}


def connect(path: Path | str) -> duckdb.DuckDBPyConnection:
    """Open the database file and make sure every table exists."""
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    for ddl in TABLES.values():
        con.execute(ddl)
    return con


def clear_date(con: duckdb.DuckDBPyConnection, load_date: date) -> None:
    """Delete everything stored for one date, so a rerun starts clean."""
    for table in TABLES:
        con.execute(f"DELETE FROM {table} WHERE load_date = ?", [load_date])
