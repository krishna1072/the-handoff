"""Download the Complete Journey 2.0 files and save them as CSV in data/raw/.

Data: The Complete Journey 2.0 from 84.51 degrees, via the completejourney R package (CC0).
Source repo: https://github.com/bradleyboehmke/completejourney

Run from the repo folder:  python scripts/download_data.py
If it fails, the fallback at the bottom of this file shows the R route.
"""
import argparse
import sys
import tempfile
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/bradleyboehmke/completejourney/master/data/{file}"
# name -> file in the package repo. Transactions is a .rds file, the others are .rda files.
FILES = {
    "transactions": "transactions.rds",
    "products": "products.rda",
}
NEEDED = {
    "transactions": ["household_id", "store_id", "basket_id", "product_id", "quantity", "sales_value",
                     "retail_disc", "coupon_disc", "coupon_match_disc", "week", "transaction_timestamp"],
    "products": ["product_id", "manufacturer_id", "department", "brand", "product_category",
                 "product_type", "package_size"],
}

# The package stores transaction_timestamp in this time zone (the R column's tzone attribute).
# pyreadr drops the time zone and returns UTC clock times, which moves evening trips to the next day.
DATA_TZ = "America/New_York"

FALLBACK = """
Fallback: use R (install R from https://cran.r-project.org/ first), then run this in R:

  install.packages("completejourney")
  library(completejourney); dir.create("data/raw", recursive = TRUE, showWarnings = FALSE); write.csv(get_transactions(), "data/raw/transactions.csv", row.names = FALSE); write.csv(products, "data/raw/products.csv", row.names = FALSE)

Run it from the repo folder so the files land in data/raw/.
"""


def fetch(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "the-handoff-download/0.1"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)


def read_r_file(path):
    import pyreadr  # imported here so the rest of the repo does not need it

    result = pyreadr.read_r(str(path))
    if not result:
        raise ValueError(f"no table found in {path}")
    return next(iter(result.values()))  # one table per file


def convert(name, df):
    missing = [c for c in NEEDED[name] if c not in df.columns]
    if missing:
        raise ValueError(f"{name}: expected columns missing: {missing}")
    df = df[NEEDED[name]].copy()
    for c in ("household_id", "store_id", "basket_id", "product_id", "manufacturer_id"):
        if c in df.columns:
            df[c] = df[c].astype(str)
    if name == "transactions":
        df["transaction_timestamp"] = to_local_clock(df["transaction_timestamp"])
    return df


def to_local_clock(col):
    """UTC times from pyreadr -> the store's local clock time, as text without a zone."""
    import pandas as pd

    ts = pd.to_datetime(col)
    if ts.dt.tz is None:
        ts = ts.dt.tz_localize("UTC")
    return ts.dt.tz_convert(DATA_TZ).dt.tz_localize(None).dt.strftime("%Y-%m-%d %H:%M:%S")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/raw")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for name, fname in FILES.items():
                url = BASE.format(file=fname)
                print(f"downloading {url}")
                dest = Path(tmp) / fname
                fetch(url, dest)
                df = convert(name, read_r_file(dest))
                df.to_csv(out / f"{name}.csv", index=False)
                print(f"  wrote {out / (name + '.csv')}: {len(df):,} rows")
                if name == "transactions":
                    ts = df["transaction_timestamp"]
                    print(f"  first and last trip ({DATA_TZ} clock): {ts.min()} to {ts.max()}")
    except Exception as e:  # keep it plain: say what failed, then show the fallback
        print(f"\nDownload failed: {type(e).__name__}: {e}")
        print(FALLBACK)
        return 1
    print("\nDone. Data: The Complete Journey 2.0 from 84.51 degrees, via the completejourney R package (CC0).")
    print("Next: python -m handoff.run categories")
    return 0


if __name__ == "__main__":
    sys.exit(main())
