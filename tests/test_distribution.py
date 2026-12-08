from conftest import TODAY, make_history, normal_profile

from data_load_monitor.checks import FAIL, PASS, SKIP
from data_load_monitor.checks.distribution import check_distribution
from data_load_monitor.checks.suite import run_all_checks
from data_load_monitor.loader import DayProfile


def test_pass_on_normal_day(history) -> None:
    results = check_distribution(normal_profile(), history)
    assert [r.status for r in results] == [PASS, PASS]


def test_amount_in_cents_fails(history) -> None:
    amount, _ = check_distribution(normal_profile(median_amount=5000.0), history)
    assert amount.status == FAIL
    assert "100.0x" in amount.message


def test_amount_collapse_fails(history) -> None:
    amount, _ = check_distribution(normal_profile(median_amount=5.0), history)
    assert amount.status == FAIL


def test_skip_when_amount_not_numeric(history) -> None:
    amount, quantity = check_distribution(normal_profile(median_amount=None), history)
    assert amount.status == SKIP and quantity.status == PASS


def test_skip_during_warm_up() -> None:
    results = check_distribution(normal_profile(), make_history(3))
    assert all(r.status == SKIP for r in results)


def test_suite_runs_every_check(history) -> None:
    names = [r.check_name for r in run_all_checks(normal_profile(), history)]
    assert names == [
        "freshness", "schema", "volume", "completeness.nulls", "completeness.regions",
        "completeness.duplicates", "distribution.amount", "distribution.quantity",
    ]


def test_suite_on_missing_day_fails_only_freshness(history) -> None:
    results = run_all_checks(DayProfile(load_date=TODAY, file_found=False), history)
    assert [r.check_name for r in results if r.failed] == ["freshness"]
