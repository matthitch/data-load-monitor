from datetime import date

from data_load_monitor.db import TABLES, clear_date, connect


def test_connect_creates_all_tables() -> None:
    con = connect(":memory:")
    names = {row[0] for row in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
    assert set(TABLES) <= names


def test_clear_date_only_removes_that_date() -> None:
    con = connect(":memory:")
    for d in (date(2026, 10, 1), date(2026, 10, 2)):
        con.execute(
            "INSERT INTO check_results (load_date, check_name, status) VALUES (?, 'x', 'pass')", [d]
        )
    clear_date(con, date(2026, 10, 1))
    rows = con.execute("SELECT load_date FROM check_results").fetchall()
    assert rows == [(date(2026, 10, 2),)]
