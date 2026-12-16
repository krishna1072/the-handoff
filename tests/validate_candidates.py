"""Compare candidate features on a pre-cutoff validation split. Not a pytest file.

Fit on labels at 2017-07-09 (window to 08-06), validate on labels at 2017-08-06
(window to 09-03). Nothing here touches the test window (from 2017-10-01) or the
train label window (09-03 to 10-01).
Run: python tests/validate_candidates.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import average_precision_score, roc_auc_score  # noqa: E402

from handoff import config as cfgmod, data, features, label, model  # noqa: E402

cfg = cfgmod.load_config(None)
tx = data.load_all(cfg["paths"]["raw_dir"])
T = cfgmod.value(cfg, "target_category")


def cands(tx, cutoff):
    h = tx[tx["date"] < cutoff]
    assert h["date"].max() < cutoff
    pos = h[h.quantity > 0]
    cat = pos[pos.product_category == T]
    w = lambda d, n: d[d.date >= cutoff - pd.Timedelta(days=n)]  # noqa: E731
    out = {}
    cd = cat.drop_duplicates(["household_id", "date"]).sort_values("date")
    gaps = cd.groupby("household_id")["date"].apply(lambda s: s.diff().dt.days.mean())
    last = (cutoff - cd.groupby("household_id")["date"].max()).dt.days
    out["cat_overdue_ratio"] = last / gaps
    out["cat_mean_gap_days"] = gaps
    ct = w(cat, 84).groupby("household_id").basket_id.nunique()
    tt = w(h, 84).groupby("household_id").basket_id.nunique()
    out["cat_trip_share_12w"] = ct / tt
    prev = cat[(cat.date < cutoff - pd.Timedelta(days=84)) & (cat.date >= cutoff - pd.Timedelta(days=168))]
    out["cat_trend_12w"] = ct.sub(prev.groupby("household_id").basket_id.nunique(), fill_value=0)
    fr = pos[pos.product_category.str.contains("FROZEN") & (pos.product_category != T)]
    out["other_frozen_spend_12w"] = w(fr, 84).groupby("household_id").sales_value.sum()
    td = h.drop_duplicates(["household_id", "date"]).sort_values("date")
    out["trip_gap_std"] = td.groupby("household_id")["date"].apply(lambda s: s.diff().dt.days.std())
    out["cat_units_12w"] = w(cat, 84).groupby("household_id").quantity.sum()
    return out


def build(cut):
    cut = pd.Timestamp(cut)
    lab, _ = label.build_label(tx, cut, 28, T, 8, "exclude_and_report")
    lab = lab[lab.in_model]
    X, _ = features.build_features(tx, cut, T, households=lab.household_id)
    for k, s in cands(tx, cut).items():
        X[k] = s.reindex(X.index)
    for k in ["cat_trend_12w", "other_frozen_spend_12w", "cat_units_12w", "cat_trip_share_12w"]:
        X[k] = X[k].fillna(0)
    return X, lab.set_index("household_id").label.reindex(X.index)


V0, V1 = "2017-07-09", "2017-08-06"
Xa, ya = build(V0)
Xb, yb = build(V1)
base = [c for c in features.FEATURE_SPEC if c in Xa.columns and c not in
        ("cat_overdue_ratio", "cat_mean_gap_days", "cat_trip_share_12w", "cat_trend_12w",
         "other_frozen_spend_12w", "trip_gap_std", "cat_units_12w")]


def score(cols):
    r = []
    for seed in (42, 1, 2, 3, 4):
        m = model.fit_model(Xa[cols], ya, seed)
        p = model.model_score(m, Xb[cols])
        r.append((roc_auc_score(yb, p), average_precision_score(yb, p)))
    return np.mean(r, axis=0)


b = score(base)
print(f"fit cutoff {V0} n={len(ya)}, validate cutoff {V1} n={len(yb)} pos={yb.mean():.3f}")
print(f"base ({len(base)} features) AUC, PR-AUC", b.round(4))
groups = {"overdue(ratio+gap)": ["cat_overdue_ratio", "cat_mean_gap_days"],
          "cat_trip_share_12w": ["cat_trip_share_12w"], "cat_trend_12w": ["cat_trend_12w"],
          "other_frozen_spend_12w": ["other_frozen_spend_12w"], "trip_gap_std": ["trip_gap_std"],
          "cat_units_12w": ["cat_units_12w"]}
for g, cs in groups.items():
    s = score(base + cs)
    print(g, s.round(4), "dAUC %+.4f dPR %+.4f" % tuple(s - b))
