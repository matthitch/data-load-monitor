"""AI summary tests. A fake client stands in for Claude, so no API calls are made."""

import json
from types import SimpleNamespace
from typing import Any

import pytest
from conftest import normal_profile

from data_load_monitor.checks import FAIL, PASS, CheckResult
from data_load_monitor.summarize import build_prompt, summarize

RESULTS = [
    CheckResult("schema", PASS, "ok"),
    CheckResult("distribution.amount", FAIL, "Median amount is 5,000.00 vs 50.00", "5000.00", "50.00"),
]

GOOD_REPLY = {
    "what_broke": "Amounts are 100x normal.",
    "likely_cause": "Sent in cents.",
    "confidence": "high",
    "next_step": "Ask the source owner.",
}


class FakeClient:
    """Records the request and returns a canned reply."""

    def __init__(self, reply: Any, stop_reason: str = "end_turn") -> None:
        self.calls: list[dict[str, Any]] = []
        text = reply if isinstance(reply, str) else json.dumps(reply)
        self._response = SimpleNamespace(
            stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)]
        )
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        return self._response


def test_no_key_uses_rules(monkeypatch, history) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    s = summarize(RESULTS, normal_profile(median_amount=5000.0), history)
    assert s.source == "rules"


def test_ai_summary_with_default_model(monkeypatch, history) -> None:
    monkeypatch.delenv("DLM_MODEL", raising=False)
    client = FakeClient(GOOD_REPLY)
    s = summarize(RESULTS, normal_profile(median_amount=5000.0), history, client=client)
    assert s.source == "ai" and s.model == "claude-haiku-5-5"
    assert s.what_broke == "Amounts are 100x normal."
    assert client.calls[0]["output_config"]["format"]["type"] == "json_schema"


def test_model_comes_from_env(monkeypatch, history) -> None:
    monkeypatch.setenv("DLM_MODEL", "claude-sonnet-5-5")
    client = FakeClient(GOOD_REPLY)
    s = summarize(RESULTS, normal_profile(), history, client=client)
    assert client.calls[0]["model"] == "claude-sonnet-5-5" and s.model == "claude-sonnet-5-5"


@pytest.mark.parametrize(
    "reply, stop_reason",
    [("not json", "end_turn"), ({"what_broke": "x"}, "end_turn"), (GOOD_REPLY, "refusal")],
)
def test_bad_reply_falls_back_to_rules(reply, stop_reason, history) -> None:
    s = summarize(RESULTS, normal_profile(), history, client=FakeClient(reply, stop_reason))
    assert s.source == "rules"


def test_prompt_has_no_customer_ids(history) -> None:
    prompt = build_prompt(RESULTS, normal_profile(), history)
    assert "flagged_checks" in prompt
    assert "C0" not in prompt  # Fake customer IDs look like C000123.
