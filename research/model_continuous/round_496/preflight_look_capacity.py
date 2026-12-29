#!/usr/bin/env python3
"""Preflight look-ledger capacity for the round 496 Scout #243 post-Dec. 9 increment."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402

SAMPLE_ID = "scout243_tip_buckets_post_2026_12_09_excl_r494"
PLANNED = {SAMPLE_ID: 2}

result = look_ledger.check_planned_looks(PLANNED)
out = Path(__file__).resolve().parent / "look_preflight.json"
out.write_text(json.dumps({"sample_id": SAMPLE_ID, "planned": PLANNED, "result": result}, indent=2, sort_keys=True) + "\n")
print(json.dumps({"sample_id": SAMPLE_ID, "planned": PLANNED, "result": result}, indent=2, sort_keys=True))
