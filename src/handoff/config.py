"""Read config.yaml. Each decision has a value, an owner and a status."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_config(path=None):
    path = Path(path) if path else ROOT / "config.yaml"
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["_path"] = str(path)
    return cfg


def value(cfg, name):
    return cfg["decisions"][name]["value"]


def pending_person_calls(cfg):
    """Decisions that a person owns (or must approve) and has not approved yet."""
    out = []
    for name, d in cfg["decisions"].items():
        if d["owner"] in ("person", "agent_recommends") and d["status"] != "approved":
            out.append(name)
    return out
