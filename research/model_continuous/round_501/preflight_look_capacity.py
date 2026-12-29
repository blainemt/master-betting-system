#!/usr/bin/env python3
"""Preflight look capacity for round 501 before opening any outcomes."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
SAMPLE_ID = "scout255_ask_cent_chalk_dec2_17_2026"
DATA = ROOT / "research/strategy_lab/chalk_capture/data"


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402

plans = {SAMPLE_ID: 2}
preflight = look_ledger.check_planned_looks(plans)
payload = {
    "sample_id": SAMPLE_ID,
    "plans": plans,
    "preflight": preflight,
    "source_sha256": {
        "settled.jsonl": sha256(DATA / "settled.jsonl"),
        "snap_files": len(sorted(DATA.glob("snap_*.jsonl.gz"))),
    },
    "round": "501",
}
(ROUND / "look_preflight.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps(payload, indent=2, sort_keys=True))
