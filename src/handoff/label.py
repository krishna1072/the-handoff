"""Build the label: did the household buy the target category in the horizon after the cutoff?

Households with too little history are counted, written to a file and handled by a
policy a person chose. They are never dropped silently.
"""
import pandas as pd

POLICIES = ("exclude_and_report", "include_flagged")


def build_label(tx, cutoff, horizon_days, target, min_history_weeks, policy):
    """Return (labels, report).

    labels columns: household_id, label, history_weeks, short_history, in_model
    Only purchases with quantity > 0 count as a buy (returns do not).
    """
    if policy not in POLICIES:
        raise ValueError(f"new_household_policy must be one of {POLICIES}, got {policy!r}")
    cutoff = pd.Timestamp(cutoff)
    end = cutoff + pd.Timedelta(days=horizon_days)  # horizon is [cutoff, end)
    data_end = tx["date"].max()
    if data_end + pd.Timedelta(days=1) < end:
        raise ValueError(
            f"The horizon ends {end.date()} but the data ends {data_end.date()}. Pick an earlier cutoff."
        )

    before = tx[tx["date"] < cutoff]
    first = before.groupby("household_id")["date"].min()
    labels = first.rename("first_date").reset_index()
    labels["history_weeks"] = (cutoff - labels["first_date"]).dt.days / 7.0
    labels["short_history"] = labels["history_weeks"] < min_history_weeks

    hz = tx[
        (tx["date"] >= cutoff) & (tx["date"] < end)
        & (tx["product_category"] == target) & (tx["quantity"] > 0)
    ]
    buyers = set(hz["household_id"])
    labels["label"] = labels["household_id"].isin(buyers).astype(int)

    if policy == "exclude_and_report":
        labels["in_model"] = ~labels["short_history"]
    else:
        labels["in_model"] = True

    seen_before = set(labels["household_id"])
    only_later = tx.loc[~tx["household_id"].isin(seen_before), "household_id"].nunique()
    used = labels[labels["in_model"]]
    report = {
        "target_category": target,
        "cutoff": str(cutoff.date()),
        "horizon_start": str(cutoff.date()),
        "horizon_end_exclusive": str(end.date()),
        "horizon_days": int(horizon_days),
        "households_with_history": int(len(labels)),
        "households_first_seen_after_cutoff": int(only_later),
        "min_history_weeks": float(min_history_weeks),
        "short_history_households": int(labels["short_history"].sum()),
        "new_household_policy": policy,
        "households_in_model": int(len(used)),
        "households_set_aside": int((~labels["in_model"]).sum()),
        "positives_in_model": int(used["label"].sum()),
        "positive_rate_in_model": float(used["label"].mean()) if len(used) else None,
        "note": "Households with no purchase in the horizon are labelled 0.",
    }
    return labels.drop(columns="first_date"), report
