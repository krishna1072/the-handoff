"""What changes if the trip times are read in UTC instead of the store's clock?

The data stores trip times in New York time. Reading them as UTC moves late-evening
trips to the next day. This script measures how much that changes:
  - the share of purchases and trips that land on a different day
  - how many households flip between buyer and non-buyer in the label

Run from the repo folder, after download_data.py:  python scripts/compare_clock.py
It reads the settings from config.yaml and writes reports/clock_check.json.
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from handoff import config as cfgmod  # noqa: E402
from handoff import data as datamod  # noqa: E402
from handoff import label  # noqa: E402

DATA_TZ = "America/New_York"


def utc_dates(timestamps):
    """Store-clock timestamps -> the calendar date a UTC reader would see."""
    ts = pd.to_datetime(timestamps)
    utc = ts.dt.tz_localize(DATA_TZ, ambiguous=True, nonexistent="shift_forward").dt.tz_convert("UTC")
    return utc.dt.tz_localize(None).dt.normalize()


def compare(tx, cutoffs, horizon, target, min_weeks, policy):
    local = tx
    utc = tx.copy()
    utc["date"] = utc_dates(tx["transaction_timestamp"])
    moved = local["date"] != utc["date"]
    out = {
        "purchases": int(len(tx)),
        "purchases_moved": int(moved.sum()),
        "share_purchases_moved": round(float(moved.mean()), 4),
        "trips": int(tx["basket_id"].nunique()),
        "trips_moved": int(moved.groupby(tx["basket_id"]).any().sum()),
        "last_trip_store_clock": str(local["date"].max().date()),
        "last_trip_read_as_utc": str(utc["date"].max().date()),
        "labels": {},
    }
    out["share_trips_moved"] = round(out["trips_moved"] / out["trips"], 4)
    for name, cut in cutoffs.items():
        a, _ = label.build_label(local, cut, horizon, target, min_weeks, policy)
        b, _ = label.build_label(utc, cut, horizon, target, min_weeks, policy)
        m = a.merge(b, on="household_id", how="outer", suffixes=("_clock", "_utc"))
        both = m.dropna(subset=["label_clock", "label_utc"])
        flipped = both["label_clock"] != both["label_utc"]
        in_model = both["in_model_clock"].astype(bool)
        out["labels"][name] = {
            "cutoff": str(pd.Timestamp(cut).date()),
            "households_labelled": int(len(both)),
            "flipped": int(flipped.sum()),
            "flipped_in_model": int((flipped & in_model).sum()),
            "buyers_store_clock": int(both["label_clock"].sum()),
            "buyers_read_as_utc": int(both["label_utc"].sum()),
            "only_in_one_version": int(len(m) - len(both)),
        }
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--raw-dir", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    cfg = cfgmod.load_config(args.config)
    v = lambda n: cfgmod.value(cfg, n)  # noqa: E731
    raw = Path(args.raw_dir or ROOT / cfg["paths"]["raw_dir"])
    cutoff = pd.Timestamp(v("cutoff_date"))
    horizon = int(v("horizon_days"))
    cutoffs = {"train": cutoff - pd.Timedelta(days=horizon), "test": cutoff}
    tx = datamod.load_all(raw)
    res = compare(tx, cutoffs, horizon, v("target_category"), float(v("min_history_weeks")),
                  v("new_household_policy"))
    res["target_category"] = v("target_category")
    out = Path(args.out or ROOT / cfg["paths"]["reports_dir"] / "clock_check.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"Purchases on a different day if read as UTC: {res['purchases_moved']:,} of {res['purchases']:,} "
          f"({res['share_purchases_moved']:.1%})")
    print(f"Trips with at least one purchase on a different day: {res['trips_moved']:,} of {res['trips']:,} "
          f"({res['share_trips_moved']:.1%})")
    print(f"Last trip: {res['last_trip_store_clock']} on the store's clock, "
          f"{res['last_trip_read_as_utc']} if read as UTC")
    for name, r in res["labels"].items():
        print(f"{name} labels (cutoff {r['cutoff']}): {r['flipped']} of {r['households_labelled']:,} households "
              f"flipped ({r['flipped_in_model']} of them in the model); buyers {r['buyers_store_clock']} "
              f"on the store's clock vs {r['buyers_read_as_utc']} as UTC")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
