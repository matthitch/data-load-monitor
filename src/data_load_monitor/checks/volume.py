"""Volume: is today's row count in line with comparable recent days?"""

from __future__ import annotations

from statistics import median

from data_load_monitor.checks import FAIL, PASS, SKIP, WARN, CheckResult
from data_load_monitor.config import THRESHOLDS, Thresholds
from data_load_monitor.loader import DayProfile


def _is_weekend(profile: DayProfile) -> bool:
    return profile.weekday >= 5


def volume_baseline(
    profile: DayProfile, history: list[DayProfile], t: Thresholds = THRESHOLDS
) -> tuple[float | None, str]:
    """Return (expected row count, how it was picked).

    Prefer the last few same weekdays. Early on, fall back to recent days of the
    same type (weekday or weekend) so weekends are not compared to weekdays.
    """
    same_weekday = [h for h in history if h.weekday == profile.weekday][-t.same_weekday_count:]
    if len(same_weekday) >= t.min_same_weekdays:
        return median(h.row_count for h in same_weekday), f"median of last {len(same_weekday)} same weekdays"
    same_type = [h for h in history[-t.trailing_days:] if _is_weekend(h) == _is_weekend(profile)]
    if same_type:
        kind = "weekend" if _is_weekend(profile) else "weekday"
        return median(h.row_count for h in same_type), f"median of last {len(same_type)} {kind}s"
    return None, "no comparable days"


def check_volume(
    profile: DayProfile, history: list[DayProfile], t: Thresholds = THRESHOLDS
) -> list[CheckResult]:
    """Warn or fail when the row count moves too far from the baseline."""
    if not profile.file_found:
        return [CheckResult("volume", SKIP, "No file to check.")]
    if len(history) < t.min_history_days:
        return [CheckResult("volume", SKIP, f"Warming up: {len(history)} of {t.min_history_days} days of history.")]
    expected, basis = volume_baseline(profile, history, t)
    if not expected:
        return [CheckResult("volume", SKIP, "No comparable days in history.")]
    change = (profile.row_count - expected) / expected
    status = FAIL if abs(change) >= t.volume_fail_pct else WARN if abs(change) >= t.volume_warn_pct else PASS
    message = f"{profile.row_count} rows vs {expected:.0f} expected ({change:+.0%}, {basis})."
    threshold = f"warn ±{t.volume_warn_pct:.0%}, fail ±{t.volume_fail_pct:.0%}"
    return [CheckResult("volume", status, message, str(profile.row_count), f"{expected:.0f}", threshold)]
