"""The download script keeps the store's clock time, not UTC."""
import importlib.util
from pathlib import Path

import pandas as pd

spec = importlib.util.spec_from_file_location(
    "download_data", Path(__file__).resolve().parents[1] / "scripts" / "download_data.py")
dl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dl)


def test_utc_evening_trip_stays_on_its_local_day():
    # 2017-12-31 23:01 in New York is 2018-01-01 04:01 UTC, the last trip in the data.
    utc = pd.Series(pd.to_datetime(["2018-01-01 04:01:20", "2017-07-01 16:00:00"]))
    out = dl.to_local_clock(utc)
    assert list(out) == ["2017-12-31 23:01:20", "2017-07-01 12:00:00"]


def test_zone_aware_input_is_converted_once():
    aware = pd.Series(pd.to_datetime(["2017-03-12 12:00:00"]).tz_localize("UTC"))
    assert list(dl.to_local_clock(aware)) == ["2017-03-12 08:00:00"]
