"""Leakage checks. Each check returns a name, a pass flag and a plain detail line."""
import numpy as np
import pandas as pd

from .features import build_features


def _check(name, passed, detail):
    return {"name": name, "passed": bool(passed), "detail": detail}


def check_declared_dates(provenance, cutoff):
    """Every feature's latest source date must be before the cutoff."""
    cutoff = pd.Timestamp(cutoff)
    bad = [f for f, d in provenance.items()
           if d not in (None, "undeclared") and pd.Timestamp(d) >= cutoff]
    undeclared = [f for f, d in provenance.items() if d == "undeclared"]
    detail = "all declared source dates are before the cutoff"
    if bad:
        detail = "source date on or after cutoff: " + ", ".join(bad)
    if undeclared:
        detail += "; no declared window (checked by the cut-data test only): " + ", ".join(undeclared)
    return _check("feature source dates before cutoff", not bad, detail)


def check_cut_data_test(tx, cutoff, target, X, extra_builders=None):
    """Rebuild features after deleting all data on or after the cutoff.

    A clean feature gives the same value. A feature that peeks past the cutoff changes.
    """
    cutoff = pd.Timestamp(cutoff)
    cut = tx[tx["date"] < cutoff]
    X2, _ = build_features(cut, cutoff, target, households=X.index, extra_builders=extra_builders)
    changed = []
    for col in X.columns:
        a, b = X[col].astype(float), X2[col].astype(float)
        same = np.isclose(a, b, equal_nan=True).all()
        if not same:
            changed.append(col)
    detail = "features do not change when post-cutoff data is removed"
    if changed:
        detail = "these features change when post-cutoff data is removed: " + ", ".join(changed)
    return _check("cut-data test", not changed, detail)


def check_label_window(report, cutoff):
    ok = report["horizon_start"] == str(pd.Timestamp(cutoff).date())
    return _check("label window starts at cutoff", ok,
                  f"label window {report['horizon_start']} to {report['horizon_end_exclusive']} (end excluded)")


def check_time_split(train_cutoff, test_cutoff, horizon_days, train_ids, test_ids):
    """Train labels must finish before the test cutoff. Household overlap is expected."""
    train_end = pd.Timestamp(train_cutoff) + pd.Timedelta(days=horizon_days)
    ok = train_end <= pd.Timestamp(test_cutoff)
    overlap = len(set(train_ids) & set(test_ids))
    detail = (f"train label window ends {train_end.date()}, test cutoff is {pd.Timestamp(test_cutoff).date()}; "
              f"{overlap} households appear in both sets (same people at two dates, expected in a time split)")
    return _check("time split has no label overlap", ok, detail)


def check_correlation(X, y, threshold):
    """Flag features that are almost the same as the label."""
    flagged = []
    for col in X.columns:
        x = X[col].astype(float)
        m = x.notna() & y.notna()
        if m.sum() < 10 or x[m].std() == 0 or y[m].std() == 0:
            continue
        r = np.corrcoef(x[m], y[m].astype(float))[0, 1]
        if abs(r) >= threshold:
            flagged.append(f"{col} (r={r:.2f})")
    detail = f"no feature has |correlation| with the label at or above {threshold}"
    if flagged:
        detail = "too close to the label: " + ", ".join(flagged)
    return _check("feature too close to label", not flagged, detail)


def run_checks(tx, test_cutoff, train_cutoff, horizon_days, target, X_test, y_test,
               label_report_test, train_ids, test_ids, threshold, provenance, extra_builders=None):
    checks = [
        check_declared_dates(provenance, test_cutoff),
        check_cut_data_test(tx, test_cutoff, target, X_test, extra_builders),
        check_label_window(label_report_test, test_cutoff),
        check_time_split(train_cutoff, test_cutoff, horizon_days, train_ids, test_ids),
        check_correlation(X_test, y_test, threshold),
    ]
    return {"passed": all(c["passed"] for c in checks), "checks": checks}
