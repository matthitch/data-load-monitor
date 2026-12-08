"""Turn failed checks into a short incident summary for the data team."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

import anthropic

from data_load_monitor import config
from data_load_monitor.checks import FAIL, WARN, CheckResult
from data_load_monitor.loader import DayProfile

log = logging.getLogger(__name__)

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


# ---------------------------------------------------------------------------
# AI summary
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are on call for a data team that runs a daily e-commerce orders load.
You get the results of automated quality checks for one day, plus aggregate metrics
for recent days. Write a short incident summary for the data team.

- Say what broke in one or two plain-English sentences, with the key numbers.
- Give the most likely cause. Use the recent history to tell a one-off from a trend.
- Rate your confidence high, medium or low, based on how clearly the evidence points
  to that cause.
- Suggest one concrete next step an analyst can take today.
When several checks fail, explain how they connect rather than listing each one.
Avoid jargon. Keep each field under 50 words."""

OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "what_broke": {"type": "string"},
        "likely_cause": {"type": "string"},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "next_step": {"type": "string"},
    },
    "required": ["what_broke", "likely_cause", "confidence", "next_step"],
    "additionalProperties": False,
}


def profile_metrics(p: DayProfile) -> dict[str, Any]:
    """Aggregate metrics for one day. No row-level or customer data."""
    return {
        "date": p.load_date.isoformat(),
        "weekday": p.load_date.strftime("%A"),
        "file_found": p.file_found,
        "row_count": p.row_count,
        "columns": list(p.columns),
        "null_rates": {k: round(v, 4) for k, v in p.null_rates.items() if v},
        "duplicate_rate": p.dup_rate,
        "region_counts": p.region_counts,
        "median_amount": p.median_amount,
        "median_quantity": p.median_quantity,
    }


def build_prompt(
    results: list[CheckResult], profile: DayProfile, history: list[DayProfile]
) -> str:
    """Describe today's checks and recent history as JSON for the model."""
    flagged = [asdict(r) for r in results if r.status in (FAIL, WARN)]
    payload = {
        "load_date": profile.load_date.isoformat(),
        "flagged_checks": flagged,
        "today": profile_metrics(profile),
        "recent_passed_days": [profile_metrics(h) for h in history[-config.THRESHOLDS.trailing_days:]],
    }
    return "Checks and metrics for today's load:\n\n" + json.dumps(payload, indent=1, default=str)


def summarize_ai(
    results: list[CheckResult],
    profile: DayProfile,
    history: list[DayProfile],
    client: anthropic.Anthropic,
) -> IncidentSummary:
    """Ask Claude for a summary. Raises on API errors or bad output."""
    model = config.model_name()
    response = client.messages.create(
        model=model,
        max_tokens=4000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": build_prompt(results, profile, history)}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
    )
    if response.stop_reason != "end_turn":
        raise ValueError(f"Model stopped early: {response.stop_reason}")
    text = next(b.text for b in response.content if b.type == "text")
    data = json.loads(text)
    return IncidentSummary(
        profile.load_date, data["what_broke"], data["likely_cause"], data["confidence"],
        data["next_step"], source="ai", model=model,
    )


def summarize(
    results: list[CheckResult],
    profile: DayProfile,
    history: list[DayProfile],
    client: anthropic.Anthropic | None = None,
) -> IncidentSummary:
    """Use Claude when a key is set, otherwise (or on any error) use the rules."""
    if client is None and not config.has_api_key():
        return summarize_rules(profile.load_date, results)
    try:
        return summarize_ai(results, profile, history, client or anthropic.Anthropic())
    except (anthropic.APIError, ValueError, KeyError, StopIteration) as err:
        log.warning("AI summary failed (%s: %s). Using rule-based summary.", type(err).__name__, err)
        return summarize_rules(profile.load_date, results)
