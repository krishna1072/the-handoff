"""Command line: python -m handoff.run label|features|leakage|train|score|evaluate|all|categories

Outputs go to reports/runs/<run_id>/. The latest run id is kept in reports/latest_run.txt.
score: python -m handoff.run score --model reports/runs/<run_id>/model.joblib --run-id <new run>
scores a saved model on the test features of the run (cutoff from --cutoff). It is not part of all.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
import sklearn
import yaml

from . import config as cfgmod
from . import data as datamod
from . import evaluate, features, label, leakage, model, scorecard

STAGES = ["label", "features", "leakage", "train", "evaluate"]

# Who owns the call behind each stage (see CLAUDE.md for the three levels).
WHOSE_CALL = {
    "label": "person (target, horizon, cutoff, new households)",
    "features": "agent recommends, person approves (features allowed)",
    "leakage": "agent decides the check, person reads the result",
    "train": "agent decides (model settings), person approves model type",
    "score": "agent decides (scoring mechanics); the scoring cutoff came from the person on the command line",
    "evaluate": "person (who gets the offer: cut-off share)",
}


class Ctx:
    """Everything a stage needs, read once from config and command line."""

    def __init__(self, args):
        self.cfg = cfgmod.load_config(args.config)
        skip = {"target_category"} if args.target else set()
        if args.cutoff:
            skip.add("cutoff_date")
        self.entered = ask_person(self.cfg, skip) if args.ask else {}
        v = lambda n: cfgmod.value(self.cfg, n)  # noqa: E731
        self.raw_dir = Path(args.raw_dir or self.cfg["paths"]["raw_dir"])
        self.reports_dir = Path(args.reports_dir or self.cfg["paths"]["reports_dir"])
        self.target = args.target or v("target_category")
        self.horizon = int(v("horizon_days"))
        self.cutoff = pd.Timestamp(args.cutoff or v("cutoff_date"))
        self.train_cutoff = self.cutoff - pd.Timedelta(days=self.horizon)
        self.policy = v("new_household_policy")
        self.min_weeks = float(v("min_history_weeks"))
        self.top_share = float(v("offer_top_share"))
        self.allowed = v("features_allowed")
        self.threshold = float(v("leak_corr_threshold"))
        self.seed = int(v("random_seed"))
        self.overrides = {k: val for k, val in
                          [("target", args.target), ("cutoff", args.cutoff)] if val}
        if self.entered:
            self.overrides["entered_by_person"] = self.entered
        self.pending = cfgmod.pending_person_calls(self.cfg)
        self.run_id = args.run_id or self._latest_or_new(args.stage)
        self.out = self.reports_dir / "runs" / self.run_id
        self.out.mkdir(parents=True, exist_ok=True)

    def _latest_or_new(self, stage):
        latest = self.reports_dir / "latest_run.txt"
        if stage not in ("label", "all") and latest.exists():
            return latest.read_text().strip()
        return new_run_id(self.cfg)

    def check_target(self, tx):
        if self.target in ("TO BE DECIDED", "", None):
            raise SystemExit("target_category is still pending. A person owns this call. "
                             "Run: python -m handoff.run categories")
        if self.target not in set(tx["product_category"]):
            raise SystemExit(f"target category {self.target!r} is not in the data. "
                             "Run: python -m handoff.run categories")


def ask_person(cfg, skip=(), ask=None):
    """Prompt for each person-owned call. Enter keeps the config value.
    Answers apply to this run only and count as approved; config.yaml is not changed.
    Only a person at a keyboard can answer: with no terminal (an agent's shell) it stops,
    and no answer never counts as approval."""
    if ask is None:
        if not sys.stdin.isatty():
            raise SystemExit("--ask needs a person at the keyboard. Run this command yourself in a terminal. "
                             "Nothing was approved.")
        ask = input
    print("Enter a value for each call, or press Enter to keep the one shown.")
    entered = {}
    for name, d in cfg["decisions"].items():
        if d["owner"] not in ("person", "agent_recommends") or name in skip:
            continue
        try:
            raw = ask(f"  {name} [{d['value']}]: ").strip()
        except EOFError:
            raise SystemExit("No answer was given, so nothing was approved.")
        if raw:
            d["value"] = raw if name in ("target_category", "cutoff_date") else yaml.safe_load(raw)
        d["status"] = "approved"
        entered[name] = d["value"]
    return entered


def new_run_id(cfg):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    h = hashlib.sha1(json.dumps(cfg["decisions"], sort_keys=True, default=str).encode()).hexdigest()[:6]
    return f"{stamp}-{h}"


def _save_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")


def _read_ids(path):
    return pd.read_csv(path, dtype={"household_id": "string"})


# ---- stages -------------------------------------------------------------------

def stage_label(ctx, tx):
    ctx.check_target(tx)
    reports = {}
    for name, cut in [("train", ctx.train_cutoff), ("test", ctx.cutoff)]:
        lab, rep = label.build_label(tx, cut, ctx.horizon, ctx.target, ctx.min_weeks, ctx.policy)
        lab.to_csv(ctx.out / f"labels_{name}.csv", index=False)
        lab[~lab["in_model"]].to_csv(ctx.out / f"set_aside_{name}.csv", index=False)
        reports[name] = rep
    _save_json(ctx.out / "label_report.json", reports)
    t = reports["test"]
    did = (f"built labels for target '{ctx.target}' at cutoffs {ctx.train_cutoff.date()} (train) and "
           f"{ctx.cutoff.date()} (test); {t['short_history_households']} short-history households "
           f"({t['new_household_policy']}), {t['households_set_aside']} set aside")
    num = (f"{t['households_in_model']} households in test, "
           f"{t['positive_rate_in_model']:.1%} positive" if t["positive_rate_in_model"] is not None else "no households")
    return did, num


def stage_features(ctx, tx):
    spec = {}
    for name, cut in [("train", ctx.train_cutoff), ("test", ctx.cutoff)]:
        lab = _read_ids(ctx.out / f"labels_{name}.csv")
        X, prov = features.build_features(tx, cut, ctx.target, households=lab["household_id"])
        X.to_csv(ctx.out / f"features_{name}.csv")
        spec[name] = prov
    _save_json(ctx.out / "feature_spec.json", {
        "windows": {k: {"window_days": v[0], "what": v[1]} for k, v in features.FEATURE_SPEC.items()},
        "latest_source_date": spec,
    })
    n = len(features.FEATURE_SPEC)
    return (f"built {n} features from data before each cutoff, windows listed in feature_spec.json",
            f"{n} features, latest source date {spec['test']['trips_total']}")


def _load_xy(ctx, name):
    lab = _read_ids(ctx.out / f"labels_{name}.csv")
    X = pd.read_csv(ctx.out / f"features_{name}.csv", dtype={"household_id": "string"}).set_index("household_id")
    lab = lab.set_index("household_id")
    keep = lab.index[lab["in_model"]]
    return X.loc[keep], lab.loc[keep, "label"]


def stage_leakage(ctx, tx):
    X_test, y_test = _load_xy(ctx, "test")
    X_train, _ = _load_xy(ctx, "train")
    rep = json.loads((ctx.out / "label_report.json").read_text())
    prov = json.loads((ctx.out / "feature_spec.json").read_text())["latest_source_date"]["test"]
    res = leakage.run_checks(tx, ctx.cutoff, ctx.train_cutoff, ctx.horizon, ctx.target, X_test, y_test,
                             rep["test"], X_train.index, X_test.index, ctx.threshold, prov)
    _save_json(ctx.out / "leakage_report.json", res)
    ok = sum(c["passed"] for c in res["checks"])
    for c in res["checks"]:
        print(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['name']}: {c['detail']}")
    ctx.leak_failed = not res["passed"]
    return (f"ran {len(res['checks'])} leakage checks", f"{ok}/{len(res['checks'])} checks passed")


def stage_train(ctx, tx):
    X_train, y_train = _load_xy(ctx, "train")
    X_test, y_test = _load_xy(ctx, "test")
    cols = model.pick_features(X_train, ctx.allowed)
    m = model.fit_model(X_train[cols], y_train, ctx.seed)
    scores = pd.DataFrame({
        "household_id": X_test.index, "label": y_test.to_numpy(),
        "baseline": model.baseline_score(X_test),
        "model": model.model_score(m, X_test[cols]),
    })
    scores.to_csv(ctx.out / "scores_test.csv", index=False)
    _save_json(ctx.out / "train_info.json", {"features_used": cols, "train_rows": int(len(X_train)),
                                              "test_rows": int(len(X_test)), "seed": ctx.seed})
    joblib.dump({"model": m, "features_used": cols, "seed": ctx.seed,
                 "train_cutoff": str(ctx.train_cutoff.date()), "cutoff": str(ctx.cutoff.date()),
                 "target": ctx.target, "horizon_days": ctx.horizon,
                 "sklearn_version": sklearn.__version__, "run_id": ctx.run_id}, ctx.out / "model.joblib")
    return (f"trained HistGradientBoostingClassifier on {len(X_train)} train rows, {len(cols)} features",
            f"train {len(X_train)} rows / test {len(X_test)} rows")


def stage_score(ctx, tx):
    """Score a saved model on this run's test features. No training."""
    if not ctx.model_path or not Path(ctx.model_path).exists():
        raise SystemExit(f"score needs --model pointing to a saved model.joblib (got {ctx.model_path!r})")
    # joblib runs code on load: only load model files that train wrote in reports/runs/.
    b = joblib.load(ctx.model_path)
    if b["target"] != ctx.target or int(b["horizon_days"]) != ctx.horizon:
        raise SystemExit(f"saved model is for target {b['target']!r}, horizon {b['horizon_days']}; "
                         f"this run is {ctx.target!r}, horizon {ctx.horizon}")
    if b["sklearn_version"] != sklearn.__version__:
        print(f"  WARNING model saved with sklearn {b['sklearn_version']}, running {sklearn.__version__}")
    X_test, y_test = _load_xy(ctx, "test")
    cols = b["features_used"]
    scores = pd.DataFrame({
        "household_id": X_test.index, "label": y_test.to_numpy(),
        "baseline": model.baseline_score(X_test),
        "model": model.model_score(b["model"], X_test[cols]),
    })
    scores.to_csv(ctx.out / "scores_test.csv", index=False)
    _save_json(ctx.out / "scoring_info.json", {
        "model_path": str(ctx.model_path), "source_run_id": b["run_id"], "source_train_cutoff": b["train_cutoff"],
        "source_cutoff": b["cutoff"], "seed": b["seed"], "sklearn_version": b["sklearn_version"],
        "scoring_cutoff": str(ctx.cutoff.date()), "test_rows": int(len(X_test))})
    return (f"scored saved model from run {b['run_id']} at cutoff {ctx.cutoff.date()}, no retraining",
            f"test {len(X_test)} rows")


def stage_evaluate(ctx, tx):
    s = pd.read_csv(ctx.out / "scores_test.csv")
    res = evaluate.compare(s["label"], s["baseline"], s["model"], ctx.top_share, ctx.seed)
    cal = evaluate.calibration_table(s["label"], s["model"])
    cal.to_csv(ctx.out / "calibration.csv", index=False)
    _save_json(ctx.out / "metrics.json", res)
    b, m = res["baseline"], res["model"]
    pct = int(round(ctx.top_share * 100))
    f = lambda x: "n/a" if x is None else f"{x:.3f}"  # noqa: E731
    md = [f"# Metrics for run {ctx.run_id}", "",
          f"Test rows: {m['n']}, positives: {m['positives']}, base rate {res['base_rate']:.3f}", "",
          "| metric | baseline rule | model |", "|---|---|---|"]
    for key, nm in [("auc", "AUC"), ("pr_auc", "PR-AUC"), ("brier", "Brier"),
                    ("lift_top", f"lift in top {pct}%"), ("capture_top", f"capture in top {pct}%")]:
        md.append(f"| {nm} | {f(b[key])} | {f(m[key])} |")
    md += ["", "Calibration (model, 10 equal-size bins):", "", cal.to_string(index=False)]
    (ctx.out / "metrics.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    _plot_calibration(cal, ctx.out / "calibration.png")
    num = f"AUC model {f(m['auc'])} vs rule {f(b['auc'])}; capture top {pct}% {f(m['capture_top'])} vs {f(b['capture_top'])}"
    return "scored the test weeks with the rule and the model and computed metrics", num


def _plot_calibration(cal, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(4, 4))
    ax.plot([0, 1], [0, 1], "--", color="grey")
    ax.plot(cal["mean_predicted"], cal["observed_rate"], "o-")
    ax.set_xlabel("mean predicted")
    ax.set_ylabel("observed rate")
    ax.set_title("Calibration")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


STAGE_FUNCS = {"label": stage_label, "features": stage_features, "leakage": stage_leakage,
               "train": stage_train, "score": stage_score, "evaluate": stage_evaluate}


# ---- main ---------------------------------------------------------------------

def run_stage(ctx, name, tx, args):
    print(f"== {name} (run {ctx.run_id})")
    did, num = STAGE_FUNCS[name](ctx, tx)
    print(f"   {did}\n   eval: {num}")
    line = {"run_id": ctx.run_id, "stage": name, "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "what_the_agent_did": did, "eval_number": num, "overrides": ctx.overrides,
            "draft_pending_person_calls": ctx.pending}
    with open(ctx.reports_dir / "run_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    if args.scorecard_part:
        scorecard.append_row(ctx.reports_dir, args.scorecard_part, name, did, num,
                             args.caught or "not reviewed yet", WHOSE_CALL[name], ctx.run_id)


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m handoff.run")
    p.add_argument("stage", choices=STAGES + ["score", "all", "categories"])
    p.add_argument("--model", help="saved model.joblib for the score stage")
    p.add_argument("--config")
    p.add_argument("--raw-dir")
    p.add_argument("--reports-dir")
    p.add_argument("--target", help="override target_category (recorded in the run log)")
    p.add_argument("--cutoff", help="override cutoff_date (recorded in the run log)")
    p.add_argument("--run-id")
    p.add_argument("--scorecard-part", help="append a scorecard row for each stage, tagged with this part")
    p.add_argument("--caught", help="text for 'what_a_person_caught' in the scorecard row")
    p.add_argument("--strict", action="store_true", help="stop if a person-owned call is still pending")
    p.add_argument("--ask", action="store_true",
                   help="prompt a person for each person-owned call (Enter keeps the config value)")
    args = p.parse_args(argv)

    ctx = Ctx(args)
    ctx.model_path = args.model
    if ctx.pending:
        print("NOTE draft run: these calls are not approved yet: " + ", ".join(ctx.pending))
        if args.strict:
            raise SystemExit("--strict: stopping until a person approves them in config.yaml")
    tx = datamod.load_all(ctx.raw_dir)

    if args.stage == "categories":
        print(datamod.top_categories(tx, 25).to_string(index=False))
        return 0

    stages = STAGES if args.stage == "all" else [args.stage]
    ctx.leak_failed = False
    (ctx.reports_dir / "latest_run.txt").write_text(ctx.run_id)
    for st in stages:
        run_stage(ctx, st, tx, args)
        if st == "leakage" and ctx.leak_failed:
            print("STOP: a leakage check failed. Fix it before training. A person should read leakage_report.json.")
            return 1
    print(f"run_id: {ctx.run_id}  outputs: {ctx.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
