#!/usr/bin/env python3
"""Round 509: metadata-only preflight for Scout #393 NBA total chalk legs."""
import glob
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
D = ROOT / "research/strategy_lab/chalk_capture/data"
SAMPLE_ID = "scout393_nba_kalshi_total_shape_dec2_17_2026"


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
files = sorted(glob.glob(str(D / "snap_*.jsonl.gz")))
payload = {
    "round": "509",
    "sample_id": SAMPLE_ID,
    "plans": plans,
    "preflight": preflight,
    "snap_files": [Path(f).name for f in files],
    "source_sha256": {
        "research/strategy_lab/chalk_capture/data/settled.jsonl": sha256(D / "settled.jsonl"),
        **{f"research/strategy_lab/chalk_capture/data/{Path(f).name}": sha256(Path(f)) for f in files},
    },
}
(ROUND / "look_preflight.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps({"preflight": preflight, "snap_files": len(files)}, indent=2))
