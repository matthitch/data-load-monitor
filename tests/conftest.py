"""Builders for fake day profiles, so check tests need no files."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest

from data_load_monitor.config import EXPECTED_SCHEMA
from data_load_monitor.loader import DayProfile

# A Monday, with 28 days of history before it.
TODAY = date(2026, 11, 2)


def normal_profile(day: date = TODAY, **overrides: Any) -> DayProfile:
    """A healthy day. Weekdays have 1000 rows, weekends 600."""
    rows = 600 if day.weekday() >= 5 else 1000
    values: dict[str, Any] = dict(
        load_date=day,
        file_found=True,
        row_count=rows,
        columns=dict(EXPECTED_SCHEMA),
        null_rates={c: 0.005 if c == "customer_id" else 0.0 for c in EXPECTED_SCHEMA},
        dup_rate=0.0,
        region_counts={"North": int(rows * 0.3), "South": int(rows * 0.25),
                       "East": int(rows * 0.25), "West": int(rows * 0.2)},
        order_dates=[day.isoformat()],
        median_amount=50.0,
        mean_amount=60.0,
        median_quantity=3.0,
    )
    values.update(overrides)
    return DayProfile(**values)


def make_history(days: int, end: date = TODAY) -> list[DayProfile]:
    """Healthy profiles for the `days` days before `end`, oldest first."""
    return [normal_profile(end - timedelta(days=i)) for i in range(days, 0, -1)]


@pytest.fixture
def history() -> list[DayProfile]:
    return make_history(28)
