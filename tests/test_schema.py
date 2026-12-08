from conftest import TODAY, normal_profile

from data_load_monitor.checks import FAIL, PASS, SKIP
from data_load_monitor.checks.schema import check_schema
from data_load_monitor.config import EXPECTED_SCHEMA
from data_load_monitor.loader import DayProfile


def test_pass_when_schema_matches() -> None:
    [result] = check_schema(normal_profile())
    assert result.status == PASS


def test_fail_when_column_renamed() -> None:
    columns = {("cust_id" if c == "customer_id" else c): t for c, t in EXPECTED_SCHEMA.items()}
    [result] = check_schema(normal_profile(columns=columns))
    assert result.status == FAIL
    assert "missing: customer_id" in result.observed
    assert "unexpected: cust_id" in result.observed


def test_fail_when_type_changes() -> None:
    columns = {**EXPECTED_SCHEMA, "amount": "VARCHAR"}
    [result] = check_schema(normal_profile(columns=columns))
    assert result.status == FAIL
    assert "amount (VARCHAR" in result.observed


def test_skip_when_no_file() -> None:
    [result] = check_schema(DayProfile(load_date=TODAY, file_found=False))
    assert result.status == SKIP
