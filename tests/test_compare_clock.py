"""compare_clock.py: UTC reading moves late trips to the next day, and flips can be counted."""
import importlib.util
from pathlib import Path

import pandas as pd

spec = importlib.util.spec_from_file_location(
    "compare_clock", Path(__file__).resolve().parents[1] / "scripts" / "compare_clock.py")
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)


def test_late_trip_moves_a_day_when_read_as_utc():
    ts = pd.Series(["2017-12-31 23:01:20", "2017-07-01 19:30:00", "2017-07-01 20:30:00", "2017-01-10 18:59:00"])
    got = [d.strftime("%Y-%m-%d") for d in cc.utc_dates(ts)]
    assert got == ["2018-01-01", "2017-07-01", "2017-07-02", "2017-01-10"]


def test_compare_counts_a_flip():
    rows = [
        # household A buys the target at 21:00 the evening before the cutoff: a buyer only if read as UTC
        ("A", "b1", "2017-08-01 10:00:00", "X"), ("A", "b2", "2017-09-30 21:00:00", "PIZZA"),
        ("B", "b3", "2017-08-01 10:00:00", "X"), ("B", "b4", "2017-10-02 10:00:00", "PIZZA"),
        ("B", "b5", "2017-11-15 10:00:00", "X"),  # keeps the data past the end of the horizon
    ]
    tx = pd.DataFrame(rows, columns=["household_id", "basket_id", "transaction_timestamp", "product_category"])
    tx["quantity"] = 1.0
    tx["date"] = pd.to_datetime(tx["transaction_timestamp"]).dt.normalize()
    res = cc.compare(tx, {"test": pd.Timestamp("2017-10-01")}, 28, "PIZZA", 4, "exclude_and_report")
    assert res["purchases_moved"] == 1
    assert res["labels"]["test"]["flipped"] == 1
