import pytest
from conftest import TODAY

from data_load_monitor.checks import FAIL, PASS, CheckResult
from data_load_monitor.summarize import summarize_rules


def fail(name: str, message: str = "msg", observed: str = "", expected: str = "") -> CheckResult:
    return CheckResult(name, FAIL, message, observed, expected)


def test_missing_file() -> None:
    s = summarize_rules(TODAY, [fail("freshness", "No file arrived.", "no file")])
    assert s.confidence == "high" and "did not run" in s.likely_cause
    assert s.source == "rules"


def test_rename_is_named() -> None:
    s = summarize_rules(TODAY, [fail("schema", observed="missing: customer_id; unexpected: cust_id")])
    assert "'customer_id' looks renamed to 'cust_id'" in s.what_broke


def test_cents() -> None:
    s = summarize_rules(TODAY, [fail("distribution.amount", observed="5000.00", expected="50.00")])
    assert "cents" in s.likely_cause and s.confidence == "high"


def test_region_beats_volume_and_lists_others() -> None:
    results = [fail("volume"), fail("completeness.regions", "No rows for region(s): West.")]
    s = summarize_rules(TODAY, results)
    assert "Partial load" in s.likely_cause
    assert "Also failed: volume" in s.what_broke


def test_unknown_check_gets_low_confidence() -> None:
    assert summarize_rules(TODAY, [fail("something.new")]).confidence == "low"


def test_needs_a_failure() -> None:
    with pytest.raises(ValueError):
        summarize_rules(TODAY, [CheckResult("schema", PASS, "ok")])
