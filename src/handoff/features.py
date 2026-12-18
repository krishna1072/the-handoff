"""Features built only from data strictly before the cutoff.

FEATURE_SPEC lists, for every feature, which window of history it uses.
build_features also records the latest source date it actually used.
"""
import numpy as np
import pandas as pd

# name -> (window_days, plain description). window_days None means all history before cutoff.
FEATURE_SPEC = {
    "history_weeks": (None, "weeks from first purchase to cutoff"),
    "days_since_last_trip": (None, "days from last trip to cutoff"),
    "days_since_last_cat": (None, "days from last target-category buy to cutoff (blank if never)"),
    "trips_total": (None, "distinct baskets, all history"),
    "trips_last_4w": (28, "distinct baskets in the last 4 weeks"),
    "trips_last_8w": (56, "distinct baskets in the last 8 weeks"),
    "trips_last_12w": (84, "distinct baskets in the last 12 weeks"),
    "spend_total": (None, "sum of sales_value, all history"),
    "spend_last_12w": (84, "sum of sales_value in the last 12 weeks"),
    "avg_basket_spend": (None, "spend_total / trips_total"),
    "cat_trips_last_4w": (28, "baskets with the target category in the last 4 weeks"),
    "cat_trips_last_12w": (84, "baskets with the target category in the last 12 weeks"),
    "cat_spend_share": (None, "target-category spend / total spend, all history"),
    "discount_share": (None, "discount dollars / (sales + discount dollars), all history"),
    "trip_gap_std": (None, "std dev of days between distinct shopping dates, all history (blank if under 3 shopping dates)"),
    "cat_coupon_disc_12w": (84, "coupon_disc + coupon_match_disc dollars on target-category rows in the last 12 weeks, positive (0 if none)"),
}

DISCOUNT_COLS = ["retail_disc", "coupon_disc", "coupon_match_disc"]
COUPON_COLS = ["coupon_disc", "coupon_match_disc"]  # manufacturer and match coupons; not retail_disc


def _count_trips(df, name):
    return df.groupby("household_id")["basket_id"].nunique().rename(name)


def build_features(tx, cutoff, target, households=None, extra_builders=None):
    """Return (X, provenance).

    X: one row per household with features. provenance: feature -> latest source date used.
    extra_builders: {name: fn(tx_unfiltered, cutoff, target) -> Series}. Used by tests to
    plant a leaky feature. Their source date is unknown, so they are marked undeclared.
    """
    cutoff = pd.Timestamp(cutoff)
    h = tx[tx["date"] < cutoff]
    pos = h[h["quantity"] > 0]
    cat = pos[pos["product_category"] == target]
    hh = pd.Index(sorted(h["household_id"].unique())) if households is None else pd.Index(households)

    def window(df, days):
        return df[df["date"] >= cutoff - pd.Timedelta(days=days)]

    cols = {}
    prov = {}

    first = h.groupby("household_id")["date"].min()
    cols["history_weeks"] = (cutoff - first).dt.days / 7.0
    last = h.groupby("household_id")["date"].max()
    cols["days_since_last_trip"] = (cutoff - last).dt.days
    last_cat = cat.groupby("household_id")["date"].max()
    cols["days_since_last_cat"] = (cutoff - last_cat).dt.days
    cols["trips_total"] = _count_trips(h, "trips_total")
    for days, name in [(28, "trips_last_4w"), (56, "trips_last_8w"), (84, "trips_last_12w")]:
        cols[name] = _count_trips(window(h, days), name)
    spend = pos.groupby("household_id")["sales_value"].sum()
    cols["spend_total"] = spend
    cols["spend_last_12w"] = window(pos, 84).groupby("household_id")["sales_value"].sum()
    cols["cat_trips_last_4w"] = _count_trips(window(cat, 28), "cat_trips_last_4w")
    cols["cat_trips_last_12w"] = _count_trips(window(cat, 84), "cat_trips_last_12w")
    cols["cat_spend_share"] = cat.groupby("household_id")["sales_value"].sum() / spend.replace(0, np.nan)
    disc = pos[DISCOUNT_COLS].abs().sum(axis=1)  # discounts may be stored as negative numbers
    d = disc.groupby(pos["household_id"]).sum()
    cols["discount_share"] = d / (spend + d).replace(0, np.nan)

    trip_days = h.drop_duplicates(["household_id", "date"]).sort_values("date")
    cols["trip_gap_std"] = trip_days.groupby("household_id")["date"].apply(lambda s: s.diff().dt.days.std())

    cat12 = window(cat, 84)
    cols["cat_coupon_disc_12w"] = cat12[COUPON_COLS].abs().sum(axis=1).groupby(cat12["household_id"]).sum()

    X = pd.DataFrame(index=hh)
    for name, s in cols.items():
        X[name] = s.reindex(hh)
    X["avg_basket_spend"] = X["spend_total"] / X["trips_total"].replace(0, np.nan)
    for name in ["trips_last_4w", "trips_last_8w", "trips_last_12w", "spend_last_12w",
                 "cat_trips_last_4w", "cat_trips_last_12w", "cat_coupon_disc_12w"]:
        X[name] = X[name].fillna(0)
    X["cat_spend_share"] = X["cat_spend_share"].fillna(0)
    X["discount_share"] = X["discount_share"].fillna(0)

    for name, (days, _) in FEATURE_SPEC.items():
        src = h if days is None else window(h, days)
        prov[name] = str(src["date"].max().date()) if len(src) else None

    for name, fn in (extra_builders or {}).items():
        X[name] = fn(tx, cutoff, target).reindex(hh)
        prov[name] = "undeclared"

    X.index.name = "household_id"
    return X, prov


def feature_names(X):
    return [c for c in X.columns]
