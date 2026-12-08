from conftest import TODAY, make_history, normal_profile

from data_load_monitor.checks import FAIL, PASS, SKIP
from data_load_monitor.checks.completeness import (
    check_completeness,
    check_duplicates,
    check_nulls,
    check_regions,
)
from data_load_monitor.loader import DayProfile


def test_all_pass_on_normal_day(history) -> None:
    results = check_completeness(normal_profile(), history)
    assert [r.status for r in results] == [PASS, PASS, PASS]


def test_null_spike_fails(history) -> None:
    profile = normal_profile()
    profile.null_rates["customer_id"] = 0.25
    result = check_nulls(profile, history)
    assert result.status == FAIL
    assert "customer_id is 25.0% null" in result.message


def test_small_null_wobble_passes(history) -> None:
    profile = normal_profile()
    profile.null_rates["customer_id"] = 0.012  # Below the 2% floor.
    assert check_nulls(profile, history).status == PASS


def test_missing_region_fails(history) -> None:
    profile = normal_profile(region_counts={"North": 300, "South": 250, "East": 250})
    result = check_regions(profile, history)
    assert result.status == FAIL
    assert "West" in result.message


def test_duplicates_fail() -> None:
    result = check_duplicates(normal_profile(dup_rate=0.13))
    assert result.status == FAIL


def test_baseline_checks_skip_during_warm_up() -> None:
    results = check_completeness(normal_profile(), make_history(2))
    assert [r.status for r in results] == [SKIP, SKIP, PASS]


def test_all_skip_when_no_file(history) -> None:
    results = check_completeness(DayProfile(load_date=TODAY, file_found=False), history)
    assert all(r.status == SKIP for r in results)
