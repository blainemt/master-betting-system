#!/usr/bin/env python3
"""Preflight look capacity for round 504 before opening any outcomes."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
SAMPLE_ID = "scout365_nhl_points_backup_dec3_16_2026"


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


SOURCE_HASHES = {
    "research/forward_tracker/log.jsonl": sha256(ROOT / "research/forward_tracker/log.jsonl"),
    "research/forward_tracker/results.jsonl": sha256(ROOT / "research/forward_tracker/results.jsonl"),
    "research/nhl/goalie_features_cache/team_goalie_flags.pkl": sha256(ROOT / "research/nhl/goalie_features_cache/team_goalie_flags.pkl"),
}

sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402

plans = {SAMPLE_ID: 2}
preflight = look_ledger.check_planned_looks(plans)
payload = {
    "sample_id": SAMPLE_ID,
    "plans": plans,
    "preflight": preflight,
    "source_sha256": SOURCE_HASHES,
    "round": "504",
}
(ROUND / "look_preflight.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps(payload, indent=2, sort_keys=True))
