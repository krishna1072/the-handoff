"""Load the Complete Journey CSVs and join products."""
from pathlib import Path

import pandas as pd

ID_COLS = ["household_id", "store_id", "basket_id", "product_id"]


def load_transactions(raw_dir):
    path = Path(raw_dir) / "transactions.csv"
    tx = pd.read_csv(path, dtype={c: "string" for c in ID_COLS})
    ts = pd.to_datetime(tx["transaction_timestamp"], errors="coerce", utc=True)
    bad = int(ts.isna().sum())
    if bad:
        # Never drop rows silently.
        raise ValueError(f"{bad} rows have an unreadable transaction_timestamp in {path}")
    tx["date"] = ts.dt.tz_localize(None).dt.normalize()
    return tx


def load_products(raw_dir):
    path = Path(raw_dir) / "products.csv"
    return pd.read_csv(path, dtype={"product_id": "string", "manufacturer_id": "string"})


def load_all(raw_dir):
    """Transactions with product_category and department added."""
    tx = load_transactions(raw_dir)
    prod = load_products(raw_dir)[["product_id", "department", "product_category"]]
    prod = prod.drop_duplicates("product_id")
    tx = tx.merge(prod, on="product_id", how="left")
    tx["product_category"] = tx["product_category"].fillna("UNKNOWN")
    return tx


def date_range(tx):
    return tx["date"].min(), tx["date"].max()


def top_categories(tx, n=20):
    """Help a person pick the target category: reach (households) per category."""
    g = tx[tx["quantity"] > 0].groupby("product_category")["household_id"].nunique()
    return g.sort_values(ascending=False).head(n).rename("households").reset_index()
