"""Read one day's file and reduce it to a profile of aggregate numbers.

The profile never holds row-level data, so it is safe to log, store, or send
to the AI step.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd


@dataclass
class DayProfile:
    """Aggregate facts about one day's load."""

    load_date: date
    file_found: bool
    row_count: int = 0
    columns: dict[str, str] = field(default_factory=dict)  # name -> DuckDB type
    null_rates: dict[str, float] = field(default_factory=dict)
    dup_rate: float | None = None
    region_counts: dict[str, int] = field(default_factory=dict)
    order_dates: list[str] = field(default_factory=list)
    median_amount: float | None = None
    mean_amount: float | None = None
    median_quantity: float | None = None

    @property
    def weekday(self) -> int:
        return self.load_date.weekday()


def read_day(path: Path) -> tuple[pd.DataFrame, dict[str, str]]:
    """Read a CSV with DuckDB type detection. Returns the rows and column types."""
    con = duckdb.connect()
    rel = con.read_csv(str(path))
    types = {name: str(dtype) for name, dtype in zip(rel.columns, rel.types)}
    return rel.df(), types


def _numeric_stat(df: pd.DataFrame, column: str, stat: str) -> float | None:
    """Return the median or mean of a numeric column, or None if not usable."""
    if column not in df.columns or not pd.api.types.is_numeric_dtype(df[column]):
        return None
    value = getattr(df[column], stat)()
    return None if pd.isna(value) else float(value)


def profile_day(load_date: date, df: pd.DataFrame, types: dict[str, str]) -> DayProfile:
    """Summarize one day's rows into a DayProfile."""
    cols = set(df.columns)
    empty = len(df) == 0
    return DayProfile(
        load_date=load_date,
        file_found=True,
        row_count=len(df),
        columns=types,
        null_rates={c: 0.0 if empty else float(df[c].isna().mean()) for c in df.columns},
        dup_rate=None if "order_id" not in cols or empty else float(df["order_id"].duplicated().mean()),
        region_counts=df["region"].value_counts().to_dict() if "region" in cols else {},
        order_dates=sorted({str(d)[:10] for d in df["order_date"].dropna()}) if "order_date" in cols else [],
        median_amount=_numeric_stat(df, "amount", "median"),
        mean_amount=_numeric_stat(df, "amount", "mean"),
        median_quantity=_numeric_stat(df, "quantity", "median"),
    )


def load_profile(load_date: date, path: Path) -> tuple[DayProfile, pd.DataFrame | None]:
    """Profile the file for a date. A missing file gives an empty profile."""
    if not path.exists():
        return DayProfile(load_date=load_date, file_found=False), None
    df, types = read_day(path)
    return profile_day(load_date, df, types), df
