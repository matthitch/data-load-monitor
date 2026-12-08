from conftest import TODAY, normal_profile

from data_load_monitor.checks import FAIL, PASS
from data_load_monitor.checks.freshness import check_freshness
from data_load_monitor.loader import DayProfile


def test_pass_when_file_has_todays_orders() -> None:
    [result] = check_freshness(normal_profile())
    assert result.status == PASS


def test_fail_when_file_missing() -> None:
    [result] = check_freshness(DayProfile(load_date=TODAY, file_found=False))
    assert result.status == FAIL
    assert "No file" in result.message


def test_fail_when_file_holds_old_orders() -> None:
    [result] = check_freshness(normal_profile(order_dates=["2026-11-01"]))
    assert result.status == FAIL
    assert "2026-11-01" in result.observed
