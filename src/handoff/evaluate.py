"""Metrics: AUC, PR-AUC, Brier, lift and capture in the top share, calibration."""
import math

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


def _top_k_order(score, seed):
    """Highest score first. Ties are broken at random with a fixed seed."""
    rng = np.random.default_rng(seed)
    tie = rng.random(len(score))
    return np.lexsort((tie, -np.asarray(score)))


def lift_and_capture(y, score, top_share, seed=0):
    y = np.asarray(y)
    k = max(1, math.ceil(top_share * len(y)))
    top = _top_k_order(score, seed)[:k]
    pos_total = y.sum()
    pos_top = y[top].sum()
    base = pos_total / len(y) if len(y) else float("nan")
    capture = pos_top / pos_total if pos_total else float("nan")
    lift = (pos_top / k) / base if base else float("nan")
    return float(lift), float(capture)


def metrics_for(y, score, top_share, seed=0):
    y = np.asarray(y)
    out = {"n": int(len(y)), "positives": int(y.sum())}
    if len(set(y)) < 2:
        out.update(auc=None, pr_auc=None, brier=None, lift_top=None, capture_top=None)
        return out
    lift, capture = lift_and_capture(y, score, top_share, seed)
    out.update(
        auc=float(roc_auc_score(y, score)),
        pr_auc=float(average_precision_score(y, score)),
        brier=float(brier_score_loss(y, score)),
        lift_top=lift,
        capture_top=capture,
    )
    return out


def calibration_table(y, prob, bins=10):
    df = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(prob)})
    df["bin"] = pd.qcut(df["p"].rank(method="first"), q=min(bins, len(df)), labels=False)
    t = df.groupby("bin").agg(n=("y", "size"), mean_predicted=("p", "mean"), observed_rate=("y", "mean"))
    return t.reset_index().round(4)


def compare(y, base_score, model_prob, top_share, seed=0):
    """Baseline vs model on the same test rows."""
    return {
        "top_share": top_share,
        "baseline": metrics_for(y, base_score, top_share, seed),
        "model": metrics_for(y, model_prob, top_share, seed),
        "base_rate": float(np.mean(y)),
    }
