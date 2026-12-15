"""Small synthetic data with the Complete Journey column names and types.

It is made up. It exists so tests and demos run without the real data.
"""
from pathlib import Path

import numpy as np
import pandas as pd

TARGET = "SOFT DRINKS"
CATEGORIES = [TARGET, "FLUID MILK PRODUCTS", "BAKED BREAD/BUNS/ROLLS", "CHEESE",
              "SNACKS", "FROZEN PIZZA", "COFFEE", "CEREAL"]
CUTOFF = "2017-10-01"


def make_products(seed=0, per_category=10):
    rng = np.random.default_rng(seed)
    rows = []
    pid = 1000
    for cat in CATEGORIES:
        for k in range(per_category):
            pid += 1
            rows.append({
                "product_id": str(pid), "manufacturer_id": str(int(rng.integers(1, 40))),
                "department": "GROCERY", "brand": rng.choice(["National", "Private"]),
                "product_category": cat, "product_type": f"{cat.title()} type {k}",
                "package_size": rng.choice(["12 OZ", "16 OZ", "1 LB", "2 LB"]),
            })
    return pd.DataFrame(rows)


def make_synthetic(n_households=500, seed=0):
    """Return (transactions, products). Dates run 2017-01-01 to 2017-12-31."""
    rng = np.random.default_rng(seed)
    prods = make_products(seed)
    by_cat = {c: prods.loc[prods.product_category == c, "product_id"].to_numpy() for c in CATEGORIES}
    price = {pid: float(rng.uniform(0.8, 7.0)) for pid in prods.product_id}
    year_start, year_end = pd.Timestamp("2017-01-01"), pd.Timestamp("2017-12-31")
    rows = []
    basket = 0
    for h in range(1, n_households + 1):
        u = rng.random()
        if u < 0.08:      # new households, joined shortly before the cutoff
            start = pd.Timestamp("2017-09-05") + pd.Timedelta(days=int(rng.integers(0, 26)))
        elif u < 0.11:    # first seen after the cutoff
            start = pd.Timestamp("2017-10-05") + pd.Timedelta(days=int(rng.integers(0, 40)))
        else:
            start = year_start + pd.Timedelta(days=int(rng.integers(0, 60)))
        trips_per_week = rng.uniform(0.4, 2.2)
        affinity = rng.beta(0.5, 30.0)            # chance an item is the target category
        days = (year_end - start).days + 1
        n_trips = rng.poisson(trips_per_week * days / 7)
        offsets = np.sort(rng.integers(0, days, size=n_trips))
        for off in offsets:
            basket += 1
            when = start + pd.Timedelta(days=int(off), hours=int(rng.integers(8, 21)),
                                        minutes=int(rng.integers(0, 60)))
            for _ in range(int(rng.integers(1, 8))):
                cat = TARGET if rng.random() < affinity else rng.choice(CATEGORIES[1:])
                pid = rng.choice(by_cat[cat])
                qty = int(rng.integers(1, 4))
                sales = round(price[pid] * qty, 2)
                retail = -round(sales * 0.2, 2) if rng.random() < 0.3 else 0.0
                coupon = -round(sales * 0.1, 2) if rng.random() < 0.05 else 0.0
                rows.append((str(h), str(int(rng.integers(1, 30))), str(basket), pid, qty, sales,
                             retail, coupon, 0.0, int((when - year_start).days // 7 + 1), when))
    tx = pd.DataFrame(rows, columns=[
        "household_id", "store_id", "basket_id", "product_id", "quantity", "sales_value",
        "retail_disc", "coupon_disc", "coupon_match_disc", "week", "transaction_timestamp"])
    # a few returns (negative quantity)
    idx = rng.choice(len(tx), size=20, replace=False)
    tx.loc[idx, "quantity"] = -1
    tx.loc[idx, "sales_value"] = -tx.loc[idx, "sales_value"].abs()
    tx["transaction_timestamp"] = tx["transaction_timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    return tx, prods


def write_csvs(folder, n_households=500, seed=0):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    tx, prods = make_synthetic(n_households, seed)
    tx.to_csv(folder / "transactions.csv", index=False)
    prods.to_csv(folder / "products.csv", index=False)
    return tx, prods


def leaky_future_spend(tx, cutoff, target):
    """PLANTED LEAK for tests: target-category spend in the 4 weeks AFTER the cutoff."""
    cutoff = pd.Timestamp(cutoff)
    df = tx[(tx["date"] >= cutoff) & (tx["date"] < cutoff + pd.Timedelta(days=28))
            & (tx["product_category"] == target)]
    return df.groupby("household_id")["sales_value"].sum()
