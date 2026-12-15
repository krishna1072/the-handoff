"""Change one label call at a time and see what moves: buyers, households and the score.

This is evidence for the person who owns the label. It never changes config.yaml or
decisions/decision_log.md. Each variant is a full draft run with one value swapped,
written under reports/sweep/<run_id>/, and the summary goes to reports/sweep.csv.

Run from the repo folder, after download_data.py:
    python scripts/sweep.py
    python scripts/sweep.py --only horizon_days   (writes reports/sweep_horizon_days.csv)
"""
import argparse
import copy
import csv
import json
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from handoff import config as cfgmod  # noqa: E402
from handoff import run  # noqa: E402

# The label calls (D2 to D5) and the values to try. The signed value is always run first.
DEFAULT_GRID = {
    "horizon_days": [14, 42],
    "cutoff_date": ["2017-09-03", "2017-11-05", "2017-12-01"],
    "new_household_policy": ["include_flagged"],
    "min_history_weeks": [4, 12],
}
FIELDS = ["change", "value", "households_in_model", "set_aside", "buyers", "buyer_rate",
          "auc_model", "auc_rule", "capture_top_model", "capture_top_rule", "run_id"]


def one_run(cfg, tag, raw_dir, out_dir):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "config.yaml"
        path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
        argv = ["all", "--config", str(path), "--reports-dir", str(out_dir), "--run-id", tag]
        if raw_dir:
            argv += ["--raw-dir", str(raw_dir)]
        run.main(argv)
    rd = Path(out_dir) / "runs" / tag
    m = json.loads((rd / "metrics.json").read_text(encoding="utf-8"))
    rep = json.loads((rd / "label_report.json").read_text(encoding="utf-8"))
    rep = rep.get("test", rep)
    mo, ru = m["model"], m["baseline"]
    return {
        "households_in_model": mo["n"],
        "set_aside": rep.get("households_set_aside"),
        "buyers": mo["positives"],
        "buyer_rate": round(mo["positives"] / mo["n"], 6),
        "auc_model": round(mo["auc"], 6),
        "auc_rule": round(ru["auc"], 6),
        "capture_top_model": round(mo["capture_top"], 6),
        "capture_top_rule": round(ru["capture_top"], 6),
        "run_id": tag,
    }


def sweep(grid, config_path=None, raw_dir=None, out_dir=None, csv_name="sweep.csv"):
    base = cfgmod.load_config(config_path)
    out_dir = Path(out_dir or ROOT / base["paths"]["reports_dir"])
    sweep_dir = out_dir / "sweep"
    rows = [dict(change="signed values", value="", **one_run(base, "signed", raw_dir, sweep_dir))]
    for name, values in grid.items():
        for val in values:
            cfg = copy.deepcopy(base)
            cfg["decisions"][name]["value"] = val
            tag = f"{name}-{val}".replace("/", "-")
            rows.append(dict(change=name, value=val, **one_run(cfg, tag, raw_dir, sweep_dir)))
    with open(out_dir / csv_name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--raw-dir")
    ap.add_argument("--reports-dir")
    ap.add_argument("--only", help="sweep just this call, e.g. horizon_days")
    args = ap.parse_args(argv)
    grid = {args.only: DEFAULT_GRID[args.only]} if args.only else DEFAULT_GRID
    # A partial sweep gets its own file, so it never overwrites the full table.
    csv_name = f"sweep_{args.only}.csv" if args.only else "sweep.csv"
    rows = sweep(grid, args.config, args.raw_dir, args.reports_dir, csv_name)
    print()
    print(f"{'change':22s} {'value':16s} {'buyers':>8s} {'aside':>6s} {'AUC model':>10s} {'AUC rule':>9s}")
    for r in rows:
        print(f"{r['change']:22s} {str(r['value']):16s} {r['buyer_rate']:>8.1%} {r['set_aside']!s:>6s} "
              f"{r['auc_model']:>10.3f} {r['auc_rule']:>9.3f}")
    print(f"\nwrote reports/{csv_name}. Nothing in config.yaml or the decision log was changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
