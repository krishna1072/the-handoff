"""sweep.py runs one variant per value and never touches the config."""
import importlib.util
from pathlib import Path

import yaml

import synth
from handoff import config as cfgmod

spec = importlib.util.spec_from_file_location("sweep", Path(__file__).resolve().parents[1] / "scripts" / "sweep.py")
sw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sw)


def test_sweep_one_call(tmp_path, raw_dir):
    cfg = yaml.safe_load((cfgmod.ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg["decisions"]["target_category"]["value"] = synth.TARGET
    cfg["decisions"]["cutoff_date"]["value"] = synth.CUTOFF
    cpath = tmp_path / "config.yaml"
    cpath.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    before = cpath.read_text(encoding="utf-8")
    rows = sw.sweep({"horizon_days": [14]}, cpath, raw_dir, tmp_path / "rep")
    assert [r["change"] for r in rows] == ["signed values", "horizon_days"]
    assert rows[1]["buyer_rate"] <= rows[0]["buyer_rate"]  # a shorter window catches fewer buyers
    assert (tmp_path / "rep" / "sweep.csv").exists()
    assert cpath.read_text(encoding="utf-8") == before
