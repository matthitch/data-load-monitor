"""Freshness: did today's file arrive, and does it hold today's orders?"""

from __future__ import annotations

from data_load_monitor.checks import FAIL, PASS, CheckResult
from data_load_monitor.loader import DayProfile


def check_freshness(profile: DayProfile) -> list[CheckResult]:
    """Fail if the file is missing or its order dates are not the load date."""
    expected = profile.load_date.isoformat()
    if not profile.file_found:
        return [CheckResult("freshness", FAIL, f"No file arrived for {expected}.", "no file", expected)]
    if profile.order_dates == [expected]:
        return [CheckResult("freshness", PASS, "File arrived with the expected order date.", expected, expected)]
    observed = ", ".join(profile.order_dates) or "no order dates"
    return [
        CheckResult(
            "freshness", FAIL, f"File for {expected} holds orders dated {observed}.", observed, expected
        )
    ]
