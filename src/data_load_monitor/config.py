"""Settings: file paths, check thresholds, and the AI model choice."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATA_DIR = Path("data")
RAW_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "monitor.duckdb"
PROBLEM_DAYS_FILE = "_problem_days.json"

DEFAULT_MODEL = "claude-haiku-5-5"

# The columns and DuckDB types we expect in every daily file.
EXPECTED_SCHEMA: dict[str, str] = {
    "order_id": "VARCHAR",
    "order_date": "DATE",
    "customer_id": "VARCHAR",
    "region": "VARCHAR",
    "product": "VARCHAR",
    "quantity": "BIGINT",
    "amount": "DOUBLE",
}


@dataclass(frozen=True)
class Thresholds:
    """Limits for each check. Ratios compare today to the baseline."""

    min_history_days: int = 7  # Passed days needed before baseline checks run.
    trailing_days: int = 14  # Window for null, region and distribution baselines.
    same_weekday_count: int = 4  # Same weekdays used for the volume baseline.
    min_same_weekdays: int = 2  # Fewer than this, volume uses the trailing window.
    volume_warn_pct: float = 0.25
    volume_fail_pct: float = 0.40
    null_rate_multiplier: float = 3.0
    null_rate_floor: float = 0.02
    dup_rate_fail: float = 0.01
    median_ratio_high: float = 3.0
    median_ratio_low: float = 0.33


THRESHOLDS = Thresholds()


def model_name() -> str:
    """Return the Claude model for summaries. Set DLM_MODEL to change it."""
    return os.environ.get("DLM_MODEL") or DEFAULT_MODEL


def has_api_key() -> bool:
    """Return True if an Anthropic API key is set."""
    return bool(os.environ.get("ANTHROPIC_API_KEY"))
