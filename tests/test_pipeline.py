import json
import math

import pandas as pd
import pytest
import yaml

import synth
from handoff import config as cfgmod
from handoff import evaluate, features, label, leakage, run, scorecard

CUT = pd.Timestamp(synth.CUTOFF)


def test_synthetic_columns_match_complete_journey(raw_dir):
    cols = pd.read_csv(raw_dir / "transactions.csv", nrows=1).columns.tolist()
    assert cols == ["household_id", "store_id", "basket_id", "product_id", "quantity", "sales_value",
                    "retail_disc", "coupon_disc", "coupon_match_disc", "week", "transaction_timestamp"]
    pcols = pd.read_csv(raw_dir / "products.csv", nrows=1).columns.tolist()
    assert pcols == ["product_id", "manufacturer_id", "department", "brand", "product_category",
                     "product_type", "package_size"]


def test_label_counts_and_new_household_report(tx):
    lab, rep = label.build_label(tx, CUT, 28, synth.TARGET, 8, "exclude_and_report")
    assert rep["households_with_history"] == len(lab)
    assert rep["short_history_households"] > 0                      # planted new households
    assert rep["households_set_aside"] == rep["short_history_households"]
    assert rep["households_in_model"] + rep["households_set_aside"] == len(lab)
    assert rep["households_first_seen_after_cutoff"] > 0            # planted late joiners
    assert lab["label"].isin([0, 1]).all()
    assert rep["horizon_start"] == "2017-10-01" and rep["horizon_end_exclusive"] == "2017-10-29"
    # check one label by hand
    hh = lab.loc[lab["label"] == 1, "household_id"].iloc[0]
    sub = tx[(tx.household_id == hh) & (tx.date >= CUT) & (tx.date < CUT + pd.Timedelta(days=28))
             & (tx.product_category == synth.TARGET) & (tx.quantity > 0)]
    assert len(sub) > 0


def test_include_flagged_policy_keeps_everyone(tx):
    lab, rep = label.build_label(tx, CUT, 28, synth.TARGET, 8, "include_flagged")
    assert rep["households_set_aside"] == 0 and lab["in_model"].all()
    assert rep["short_history_households"] > 0                      # still reported


def test_horizon_past_end_of_data_is_refused(tx):
    with pytest.raises(ValueError):
        label.build_label(tx, "2017-12-15", 28, synth.TARGET, 8, "exclude_and_report")


def test_features_use_only_data_before_cutoff(tx):
    X, prov = features.build_features(tx, CUT, synth.TARGET)
    assert set(features.FEATURE_SPEC) <= set(X.columns)
    assert all(pd.Timestamp(d) < CUT for d in prov.values())


def test_leakage_clean_features_pass(tx):
    X, prov = features.build_features(tx, CUT, synth.TARGET)
    res = leakage.check_cut_data_test(tx, CUT, synth.TARGET, X)
    assert res["passed"], res
    assert leakage.check_declared_dates(prov, CUT)["passed"]


def test_leakage_check_catches_planted_leak(tx):
    extra = {"leaky_future_spend": synth.leaky_future_spend}
    X, prov = features.build_features(tx, CUT, synth.TARGET, extra_builders=extra)
    res = leakage.check_cut_data_test(tx, CUT, synth.TARGET, X, extra_builders=extra)
    assert not res["passed"]
    assert "leaky_future_spend" in res["detail"]


def test_leakage_flags_feature_equal_to_label():
    y = pd.Series([0, 1] * 50)
    X = pd.DataFrame({"copy_of_label": y.astype(float), "noise": range(100)})
    res = leakage.check_correlation(X, y, 0.9)
    assert not res["passed"] and "copy_of_label" in res["detail"]


def test_time_split_check():
    ok = leakage.check_time_split("2017-09-03", "2017-10-01", 28, ["1"], ["1", "2"])
    assert ok["passed"]
    bad = leakage.check_time_split("2017-09-20", "2017-10-01", 28, ["1"], ["2"])
    assert not bad["passed"]


def test_metrics_baseline_and_model(tmp_path, raw_dir):
    rc = run.main(["all", "--raw-dir", str(raw_dir), "--reports-dir", str(tmp_path),
                   "--target", synth.TARGET])
    assert rc == 0
    rid = (tmp_path / "latest_run.txt").read_text().strip()
    m = json.loads((tmp_path / "runs" / rid / "metrics.json").read_text())
    for who in ("baseline", "model"):
        for k in ("auc", "pr_auc", "brier", "lift_top", "capture_top"):
            assert m[who][k] is not None and not math.isnan(m[who][k])
    assert m["model"]["auc"] > 0.5
    assert (tmp_path / "runs" / rid / "calibration.csv").exists()
    assert (tmp_path / "runs" / rid / "leakage_report.json").exists()


def test_run_stops_when_leakage_check_fails(tmp_path, raw_dir, monkeypatch):
    def failing(*a, **k):
        return {"passed": False, "checks": [{"name": "x", "passed": False, "detail": "planted"}]}
    monkeypatch.setattr(run.leakage, "run_checks", failing)
    rc = run.main(["all", "--raw-dir", str(raw_dir), "--reports-dir", str(tmp_path), "--target", synth.TARGET])
    assert rc == 1
    rid = (tmp_path / "latest_run.txt").read_text().strip()
    assert not (tmp_path / "runs" / rid / "metrics.json").exists()


def _pending_config(tmp_path):
    text = (cfgmod.ROOT / "config.yaml").read_text(encoding="utf-8")
    cfg = yaml.safe_load(text)
    cfg["decisions"]["target_category"] = {"value": "TO BE DECIDED", "owner": "person", "status": "pending"}
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return path


def test_pending_target_is_refused(tmp_path, raw_dir):
    with pytest.raises(SystemExit):
        run.main(["label", "--config", str(_pending_config(tmp_path)), "--raw-dir", str(raw_dir),
                  "--reports-dir", str(tmp_path)])


def test_ask_lets_a_person_enter_calls(tmp_path, raw_dir, monkeypatch):
    answers = {"target_category": synth.TARGET, "new_household_policy": "include_flagged"}
    monkeypatch.setattr("builtins.input", lambda prompt="": answers.get(prompt.split("[")[0].strip(), ""))
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    cfg_path = _pending_config(tmp_path)
    run.main(["label", "--ask", "--config", str(cfg_path), "--raw-dir", str(raw_dir),
              "--reports-dir", str(tmp_path)])
    log = json.loads((tmp_path / "run_log.jsonl").read_text().strip().splitlines()[-1])
    entered = log["overrides"]["entered_by_person"]
    assert entered["target_category"] == synth.TARGET
    assert entered["new_household_policy"] == "include_flagged"
    assert entered["horizon_days"] == 28
    assert log["draft_pending_person_calls"] == []
    assert yaml.safe_load(cfg_path.read_text())["decisions"]["target_category"]["value"] == "TO BE DECIDED"


def test_ask_with_no_input_approves_nothing(tmp_path):
    cfg = yaml.safe_load((cfgmod.ROOT / "config.yaml").read_text(encoding="utf-8"))
    before = {k: d["status"] for k, d in cfg["decisions"].items()}
    def no_input(prompt=""):
        raise EOFError
    with pytest.raises(SystemExit):
        run.ask_person(_pending_cfg_dict(), ask=no_input)
    assert {k: d["status"] for k, d in cfg["decisions"].items()} == before


def test_ask_refuses_without_a_terminal(tmp_path, raw_dir, monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    cfg_path = _pending_config(tmp_path)
    with pytest.raises(SystemExit):
        run.main(["label", "--ask", "--config", str(cfg_path), "--raw-dir", str(raw_dir),
                  "--reports-dir", str(tmp_path)])
    assert not (tmp_path / "run_log.jsonl").exists()


def _pending_cfg_dict():
    cfg = yaml.safe_load((cfgmod.ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg["decisions"]["target_category"] = {"value": "TO BE DECIDED", "owner": "person", "status": "pending"}
    return cfg


def test_metric_functions_on_known_values():
    y = [1, 0, 0, 0, 1, 0, 0, 0, 0, 0]
    s = [0.9, 0.1, 0.2, 0.3, 0.8, 0.1, 0.2, 0.1, 0.3, 0.2]
    m = evaluate.metrics_for(y, s, 0.2)
    assert m["auc"] == 1.0 and m["capture_top"] == 1.0 and m["lift_top"] == 5.0


def test_scorecard_appends(tmp_path):
    scorecard.append_row(tmp_path, "2", "label", "built label", "AUC n/a", "28 days has no reason", "person", "r1")
    scorecard.append_row(tmp_path, "2", "features", "built features", "14 features", "-", "agent", "r1")
    rows = (tmp_path / "scorecard.csv").read_text().strip().splitlines()
    assert len(rows) == 3
    assert rows[0] == ",".join(scorecard.COLUMNS)
    md = (tmp_path / "scorecard.md").read_text()
    assert md.count("\n") == 4 and "built features" in md


def test_run_appends_scorecard_rows(tmp_path, raw_dir):
    run.main(["all", "--raw-dir", str(raw_dir), "--reports-dir", str(tmp_path), "--target", synth.TARGET,
              "--scorecard-part", "2"])
    lines = (tmp_path / "scorecard.csv").read_text().strip().splitlines()
    assert len(lines) == 1 + 5


def test_trip_gap_std_ignores_data_on_or_after_cutoff(tx):
    full, prov = features.build_features(tx, CUT, synth.TARGET)
    cut_tx = tx[tx["date"] < CUT]
    part, _ = features.build_features(cut_tx, CUT, synth.TARGET)
    assert "trip_gap_std" in features.FEATURE_SPEC
    assert features.FEATURE_SPEC["trip_gap_std"][0] is None
    assert pd.Timestamp(prov["trip_gap_std"]) < CUT
    pd.testing.assert_series_equal(full["trip_gap_std"], part["trip_gap_std"])


def test_cat_coupon_disc_12w_ignores_data_on_or_after_cutoff(tx):
    full, prov = features.build_features(tx, CUT, synth.TARGET)
    part, _ = features.build_features(tx[tx["date"] < CUT], CUT, synth.TARGET)
    assert features.FEATURE_SPEC["cat_coupon_disc_12w"][0] == 84
    assert pd.Timestamp(prov["cat_coupon_disc_12w"]) < CUT
    pd.testing.assert_series_equal(full["cat_coupon_disc_12w"], part["cat_coupon_disc_12w"])
    # planted coupon rows on and after the cutoff must not change the value
    planted = tx[(tx["product_category"] == synth.TARGET) & (tx["date"] < CUT)].copy().head(50)
    planted["date"] = CUT
    planted["coupon_disc"] = 99.0
    planted["quantity"] = 1
    both, _ = features.build_features(pd.concat([tx, planted]), CUT, synth.TARGET, households=full.index)
    pd.testing.assert_series_equal(full["cat_coupon_disc_12w"], both["cat_coupon_disc_12w"])
