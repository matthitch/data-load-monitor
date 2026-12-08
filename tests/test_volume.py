from datetime import date

from conftest import TODAY, make_history, normal_profile

from data_load_monitor.checks import FAIL, PASS, SKIP, WARN
from data_load_monitor.checks.volume import check_volume, volume_baseline
from data_load_monitor.loader import DayProfile


def test_pass_on_normal_monday(history) -> None:
    [result] = check_volume(normal_profile(), history)
    assert result.status == PASS


def test_weekend_compared_to_weekends(history) -> None:
    saturday = date(2026, 11, 7)
    [result] = check_volume(normal_profile(saturday), make_history(28, end=saturday))
    assert result.status == PASS
    assert "same weekdays" in result.message


def test_warn_on_moderate_drop(history) -> None:
    [result] = check_volume(normal_profile(row_count=700), history)
    assert result.status == WARN


def test_fail_on_big_drop(history) -> None:
    [result] = check_volume(normal_profile(row_count=500), history)
    assert result.status == FAIL
    assert "-50%" in result.message


def test_fail_on_big_spike(history) -> None:
    [result] = check_volume(normal_profile(row_count=1500), history)
    assert result.status == FAIL


def test_early_weekend_uses_same_day_type() -> None:
    # Only 8 days of history: one earlier Saturday, so same-weekday is too thin.
    saturday = date(2026, 11, 7)
    expected, basis = volume_baseline(normal_profile(saturday), make_history(8, end=saturday))
    assert expected == 600
    assert "weekends" in basis


def test_skip_during_warm_up() -> None:
    [result] = check_volume(normal_profile(), make_history(3))
    assert result.status == SKIP


def test_skip_when_no_file(history) -> None:
    [result] = check_volume(DayProfile(load_date=TODAY, file_found=False), history)
    assert result.status == SKIP
