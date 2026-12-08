from datetime import date
from pathlib import Path

from data_load_monitor.loader import load_profile

DAY = date(2026, 10, 5)

CSV = """order_id,order_date,customer_id,region,product,quantity,amount
O1,2026-10-05,C000001,North,Widget,2,20.00
O2,2026-10-05,,South,Gadget,1,30.00
O2,2026-10-05,C000003,South,Gadget,1,30.00
O4,2026-10-05,C000004,North,Widget,3,40.00
"""


def test_profile_of_small_file(tmp_path: Path) -> None:
    path = tmp_path / "orders.csv"
    path.write_text(CSV)
    profile, df = load_profile(DAY, path)
    assert profile.file_found and profile.row_count == 4
    assert profile.columns["order_date"] == "DATE"
    assert profile.columns["amount"] == "DOUBLE"
    assert profile.null_rates["customer_id"] == 0.25
    assert profile.dup_rate == 0.25
    assert profile.region_counts == {"North": 2, "South": 2}
    assert profile.order_dates == ["2026-10-05"]
    assert profile.median_amount == 30.0
    assert df is not None and len(df) == 4


def test_missing_file_gives_empty_profile(tmp_path: Path) -> None:
    profile, df = load_profile(DAY, tmp_path / "nope.csv")
    assert not profile.file_found and profile.row_count == 0 and df is None
