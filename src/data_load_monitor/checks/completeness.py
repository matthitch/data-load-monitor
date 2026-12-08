"""Completeness: nulls, missing regions, and duplicate orders."""

from __future__ import annotations

from statistics import mean

from data_load_monitor.checks import FAIL, PASS, SKIP, CheckResult
from data_load_monitor.config import THRESHOLDS, Thresholds
from data_load_monitor.loader import DayProfile


def check_nulls(profile: DayProfile, history: list[DayProfile], t: Thresholds = THRESHOLDS) -> CheckResult:
    """Fail if any column's null rate jumps well above its recent average."""
    name = "completeness.nulls"
    if len(history) < t.min_history_days:
        return CheckResult(name, SKIP, "Warming up: not enough history for null baselines.")
    recent = history[-t.trailing_days:]
    breaches = []
    for column, rate in profile.null_rates.items():
        baseline = mean(h.null_rates.get(column, 0.0) for h in recent)
        limit = max(baseline * t.null_rate_multiplier, t.null_rate_floor)
        if rate > limit:
            breaches.append((column, rate, baseline, limit))
    if not breaches:
        return CheckResult(name, PASS, "Null rates are in line with recent days.")
    column, rate, baseline, limit = max(breaches, key=lambda b: b[1] - b[3])
    others = f" (also: {', '.join(b[0] for b in breaches if b[0] != column)})" if len(breaches) > 1 else ""
    return CheckResult(
        name, FAIL,
        f"{column} is {rate:.1%} null vs {baseline:.1%} normally{others}.",
        f"{column}={rate:.1%}", f"{baseline:.1%}", f"max({t.null_rate_multiplier:g}x baseline, {t.null_rate_floor:.0%})",
    )


def check_regions(profile: DayProfile, history: list[DayProfile], t: Thresholds = THRESHOLDS) -> CheckResult:
    """Fail if a region seen in recent days has no rows today."""
    name = "completeness.regions"
    if "region" not in profile.columns:
        return CheckResult(name, SKIP, "No region column.")
    if len(history) < t.min_history_days:
        return CheckResult(name, SKIP, "Warming up: not enough history for region baseline.")
    expected = sorted({r for h in history[-t.trailing_days:] for r in h.region_counts})
    missing = [r for r in expected if not profile.region_counts.get(r)]
    if not missing:
        return CheckResult(name, PASS, "All expected regions are present.", str(len(expected)), str(len(expected)))
    return CheckResult(
        name, FAIL, f"No rows for region(s): {', '.join(missing)}.",
        ", ".join(sorted(profile.region_counts)), ", ".join(expected),
    )


def check_duplicates(profile: DayProfile, t: Thresholds = THRESHOLDS) -> CheckResult:
    """Fail if too many order_ids appear more than once."""
    name = "completeness.duplicates"
    if profile.dup_rate is None:
        return CheckResult(name, SKIP, "No order_id column.")
    status = FAIL if profile.dup_rate > t.dup_rate_fail else PASS
    message = f"{profile.dup_rate:.1%} of rows repeat an order_id."
    return CheckResult(name, status, message, f"{profile.dup_rate:.1%}", "0.0%", f"fail above {t.dup_rate_fail:.0%}")


def check_completeness(
    profile: DayProfile, history: list[DayProfile], t: Thresholds = THRESHOLDS
) -> list[CheckResult]:
    """Run the null, region and duplicate checks."""
    if not profile.file_found:
        return [CheckResult(n, SKIP, "No file to check.")
                for n in ("completeness.nulls", "completeness.regions", "completeness.duplicates")]
    return [check_nulls(profile, history, t), check_regions(profile, history, t), check_duplicates(profile, t)]
