"""Distribution: are typical values (amount, quantity) in their usual range?"""

from __future__ import annotations

from statistics import median

from data_load_monitor.checks import FAIL, PASS, SKIP, CheckResult
from data_load_monitor.config import THRESHOLDS, Thresholds
from data_load_monitor.loader import DayProfile

# Check name -> DayProfile field holding today's median.
FIELDS = {"distribution.amount": "median_amount", "distribution.quantity": "median_quantity"}


def check_median_ratio(
    name: str, field: str, profile: DayProfile, history: list[DayProfile], t: Thresholds = THRESHOLDS
) -> CheckResult:
    """Fail if today's median is far above or below the recent median."""
    today = getattr(profile, field)
    if today is None:
        return CheckResult(name, SKIP, f"No numeric {field.removeprefix('median_')} column.")
    past = [getattr(h, field) for h in history[-t.trailing_days:] if getattr(h, field) is not None]
    if len(past) < t.min_history_days:
        return CheckResult(name, SKIP, "Warming up: not enough history.")
    expected = median(past)
    ratio = today / expected if expected else float("inf")
    ok = t.median_ratio_low <= ratio <= t.median_ratio_high
    label = field.removeprefix("median_")
    message = f"Median {label} is {today:,.2f} vs {expected:,.2f} normally ({ratio:.1f}x)."
    threshold = f"{t.median_ratio_low}x to {t.median_ratio_high}x"
    return CheckResult(name, PASS if ok else FAIL, message, f"{today:.2f}", f"{expected:.2f}", threshold)


def check_distribution(
    profile: DayProfile, history: list[DayProfile], t: Thresholds = THRESHOLDS
) -> list[CheckResult]:
    """Check the amount and quantity medians."""
    if not profile.file_found:
        return [CheckResult(name, SKIP, "No file to check.") for name in FIELDS]
    return [check_median_ratio(name, field, profile, history, t) for name, field in FIELDS.items()]
