"""Run every check for one day."""

from __future__ import annotations

from data_load_monitor.checks import CheckResult
from data_load_monitor.checks.completeness import check_completeness
from data_load_monitor.checks.distribution import check_distribution
from data_load_monitor.checks.freshness import check_freshness
from data_load_monitor.checks.schema import check_schema
from data_load_monitor.checks.volume import check_volume
from data_load_monitor.config import THRESHOLDS, Thresholds
from data_load_monitor.loader import DayProfile


def run_all_checks(
    profile: DayProfile, history: list[DayProfile], t: Thresholds = THRESHOLDS
) -> list[CheckResult]:
    """Run freshness, schema, volume, completeness and distribution checks."""
    return [
        *check_freshness(profile),
        *check_schema(profile),
        *check_volume(profile, history, t),
        *check_completeness(profile, history, t),
        *check_distribution(profile, history, t),
    ]
