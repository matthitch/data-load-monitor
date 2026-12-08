"""Turn failed checks into a short incident summary for the data team."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from data_load_monitor.checks import CheckResult

# When several checks fail, the first one in this list is treated as the root cause.
PRIORITY = [
    "freshness",
    "schema",
    "completeness.regions",
    "distribution.amount",
    "completeness.duplicates",
    "completeness.nulls",
    "distribution.quantity",
    "volume",
]


@dataclass(frozen=True)
class IncidentSummary:
    load_date: date
    what_broke: str
    likely_cause: str
    confidence: str  # high, medium or low
    next_step: str
    source: str  # "ai" or "rules"
    model: str | None = None

    def as_text(self) -> str:
        return (
            f"Incident {self.load_date} ({self.source}"
            f"{', ' + self.model if self.model else ''})\n"
            f"  What broke:   {self.what_broke}\n"
            f"  Likely cause: {self.likely_cause}\n"
            f"  Confidence:   {self.confidence}\n"
            f"  Next step:    {self.next_step}"
        )


def primary_failure(failed: list[CheckResult]) -> CheckResult:
    """Pick the failure most likely to explain the others."""
    rank = {name: i for i, name in enumerate(PRIORITY)}
    return min(failed, key=lambda r: rank.get(r.check_name, len(PRIORITY)))


def _ratio(result: CheckResult) -> float | None:
    try:
        return float(result.observed) / float(result.expected)
    except (ValueError, ZeroDivisionError):
        return None


def _rule_freshness(r: CheckResult) -> tuple[str, str, str, str]:
    if r.observed == "no file":
        return (r.message, "The upstream extract did not run, or the file was not delivered.", "high",
                "Check the source job and the file drop folder, then rerun this date once the file lands.")
    return (r.message, "The source re-sent an old extract, or its date filter is wrong.", "medium",
            "Ask the source owner which extract was sent, and reload the correct date.")


def _rule_schema(r: CheckResult) -> tuple[str, str, str, str]:
    missing = re.search(r"missing: ([^;]+)", r.observed)
    extra = re.search(r"unexpected: ([^;]+)", r.observed)
    if missing and extra and "," not in missing.group(1) + extra.group(1):
        old, new = missing.group(1), extra.group(1)
        return (f"Column '{old}' looks renamed to '{new}'.", "The source changed its export format.", "high",
                f"Confirm the rename with the source owner, map '{new}' to '{old}', then reload this date.")
    return (r.message, "The source changed its export format.", "medium",
            "Compare the file header to the expected schema with the source owner, then update the mapping.")


def _rule_regions(r: CheckResult) -> tuple[str, str, str, str]:
    return (r.message, "Partial load: that region's extract likely failed or was filtered out upstream.", "high",
            "Check the source feed for the missing region, then reload this date once it is complete.")


def _rule_amount(r: CheckResult) -> tuple[str, str, str, str]:
    ratio = _ratio(r)
    if ratio and ratio > 1:
        confidence = "high" if 50 <= ratio <= 200 else "medium"
        return (r.message, "Amounts were likely sent in cents instead of dollars.", confidence,
                "Confirm the unit with the source owner. Reload once fixed, or divide by 100 if confirmed.")
    return (r.message, "Amounts look scaled down, or a different column was mapped to amount.", "medium",
            "Compare a few order totals with the source system and confirm the amount mapping.")


def _rule_duplicates(r: CheckResult) -> tuple[str, str, str, str]:
    return (r.message, "Part of the file was loaded twice, or the source re-sent an overlapping batch.", "high",
            "Ask the source whether a batch was resent. Dedupe on order_id before loading.")


def _rule_nulls(r: CheckResult) -> tuple[str, str, str, str]:
    return (r.message, "An upstream lookup or join likely failed for part of the orders.", "medium",
            "Check the source's lookup step for the affected column, then reload once fixed.")


def _rule_volume(r: CheckResult) -> tuple[str, str, str, str]:
    return (r.message, "The load is partial, late, or the source volume truly changed.", "medium",
            "Compare the row count with the source system's count for this date.")


RULES = {
    "freshness": _rule_freshness,
    "schema": _rule_schema,
    "completeness.regions": _rule_regions,
    "distribution.amount": _rule_amount,
    "completeness.duplicates": _rule_duplicates,
    "completeness.nulls": _rule_nulls,
    "volume": _rule_volume,
}


def summarize_rules(load_date: date, results: list[CheckResult]) -> IncidentSummary:
    """Build a summary from fixed rules. Used when there is no API key."""
    failed = [r for r in results if r.failed]
    if not failed:
        raise ValueError("No failed checks to summarize.")
    main = primary_failure(failed)
    rule = RULES.get(main.check_name)
    if rule:
        what, cause, confidence, step = rule(main)
    else:
        what, cause, confidence, step = (main.message, "Unknown. No rule matches this check.", "low",
                                         "Review the check history for this date.")
    others = [r.check_name for r in failed if r is not main]
    if others:
        what += f" Also failed: {', '.join(others)}."
    return IncidentSummary(load_date, what, cause, confidence, step, source="rules")
