"""Schema: are the columns and their types what we expect?"""

from __future__ import annotations

from data_load_monitor.checks import FAIL, PASS, SKIP, CheckResult
from data_load_monitor.config import EXPECTED_SCHEMA
from data_load_monitor.loader import DayProfile


def schema_differences(
    actual: dict[str, str], expected: dict[str, str]
) -> tuple[list[str], list[str], list[str]]:
    """Return (missing columns, extra columns, columns with the wrong type)."""
    missing = [c for c in expected if c not in actual]
    extra = [c for c in actual if c not in expected]
    wrong_type = [f"{c} ({actual[c]}, expected {expected[c]})"
                  for c in expected if c in actual and actual[c] != expected[c]]
    return missing, extra, wrong_type


def check_schema(
    profile: DayProfile, expected: dict[str, str] = EXPECTED_SCHEMA
) -> list[CheckResult]:
    """Fail on any missing, extra, or wrongly typed column."""
    if not profile.file_found:
        return [CheckResult("schema", SKIP, "No file to check.")]
    missing, extra, wrong_type = schema_differences(profile.columns, expected)
    if not (missing or extra or wrong_type):
        return [CheckResult("schema", PASS, "Columns and types match.")]
    parts = []
    if missing:
        parts.append(f"missing: {', '.join(missing)}")
    if extra:
        parts.append(f"unexpected: {', '.join(extra)}")
    if wrong_type:
        parts.append(f"wrong type: {', '.join(wrong_type)}")
    observed = "; ".join(parts)
    return [
        CheckResult(
            "schema", FAIL, f"Schema changed ({observed}).", observed, ", ".join(expected)
        )
    ]
