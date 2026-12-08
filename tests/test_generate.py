from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from data_load_monitor.generate import file_path, generate

START = date(2026, 10, 1)


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, str]]:
    out = tmp_path_factory.mktemp("raw")
    return out, generate(out, START, 60, seed=42)


def read_problem_day(out: Path, problems: dict[str, str], name: str) -> pd.DataFrame:
    day = next(d for d, p in problems.items() if p == name)
    return pd.read_csv(file_path(out, date.fromisoformat(day)))


def test_writes_one_file_per_day_except_missing(generated) -> None:
    out, problems = generated
    assert len(problems) == 6
    assert len(list(out.glob("orders_*.csv"))) == 59


def test_problem_days_list_is_saved(generated) -> None:
    out, _ = generated
    assert (out / "_problem_days.json").exists()


def test_is_repeatable(tmp_path: Path, generated) -> None:
    out, _ = generated
    generate(tmp_path, START, 3, seed=42)
    first = file_path(tmp_path, START)
    assert first.read_text() == file_path(out, START).read_text()


def test_weekends_are_quieter(generated) -> None:
    out, _ = generated
    saturday = pd.read_csv(file_path(out, date(2026, 10, 3)))
    monday = pd.read_csv(file_path(out, date(2026, 10, 5)))
    assert len(saturday) < len(monday) * 0.8


def test_normal_day_has_expected_columns(generated) -> None:
    out, _ = generated
    df = pd.read_csv(file_path(out, START))
    assert list(df.columns) == [
        "order_id", "order_date", "customer_id", "region", "product", "quantity", "amount",
    ]


def test_schema_change_renames_customer_id(generated) -> None:
    out, problems = generated
    df = read_problem_day(out, problems, "schema_change")
    assert "cust_id" in df.columns and "customer_id" not in df.columns


def test_partial_load_drops_a_region(generated) -> None:
    out, problems = generated
    assert "West" not in set(read_problem_day(out, problems, "partial_load")["region"])


def test_null_spike(generated) -> None:
    out, problems = generated
    assert read_problem_day(out, problems, "null_spike")["customer_id"].isna().mean() > 0.15


def test_duplicates(generated) -> None:
    out, problems = generated
    assert read_problem_day(out, problems, "duplicates")["order_id"].duplicated().mean() > 0.1


def test_cents(generated) -> None:
    out, problems = generated
    assert read_problem_day(out, problems, "cents")["amount"].median() > 1000
