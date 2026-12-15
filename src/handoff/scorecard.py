"""Append one row to reports/scorecard.csv and rebuild reports/scorecard.md."""
import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path

COLUMNS = ["part", "step", "what_the_agent_did", "eval_number", "what_a_person_caught",
           "whose_call", "run_id", "timestamp"]


def append_row(reports_dir, part, step, what_the_agent_did, eval_number,
               what_a_person_caught, whose_call, run_id):
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    csv_path = reports_dir / "scorecard.csv"
    row = {
        "part": part, "step": step, "what_the_agent_did": what_the_agent_did,
        "eval_number": eval_number, "what_a_person_caught": what_a_person_caught,
        "whose_call": whose_call, "run_id": run_id,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    new = not csv_path.exists()
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if new:
            w.writeheader()
        w.writerow(row)
    write_markdown(reports_dir)
    return row


def write_markdown(reports_dir):
    reports_dir = Path(reports_dir)
    with open(reports_dir / "scorecard.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for r in rows:
        cells = [str(r[c]).replace("|", "/").replace("\n", " ") for c in COLUMNS]
        lines.append("| " + " | ".join(cells) + " |")
    (reports_dir / "scorecard.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    p = argparse.ArgumentParser(description="Append a row to the scorecard.")
    p.add_argument("--reports-dir", default="reports")
    for c in COLUMNS[:-1]:
        p.add_argument("--" + c.replace("_", "-"), required=True)
    a = p.parse_args(argv)
    row = append_row(a.reports_dir, a.part, a.step, a.what_the_agent_did, a.eval_number,
                     a.what_a_person_caught, a.whose_call, a.run_id)
    print("scorecard row added:", row["step"], row["run_id"])


if __name__ == "__main__":
    main()
