#!/usr/bin/env python3
"""Preflight look capacity for round 500 before opening any outcomes."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
SAMPLE_ID = "scout243_tip_time_dec16_2026_excl_r498"
SOURCE_HASHES = {
    "research/forward_tracker/log.jsonl": "e38a55ea364c0d238df9bd90634be43f852c8137f5831c58122d9fed0f832571",
    "research/forward_tracker/results.jsonl": "8e5a4fee31a4ec765d85972b348036c4f8b0ff4e94a99841913d46b7f581950b",
    "research/model_continuous/round_498/cbb_shadow_mid_cal_result.json": "1c7a1e72389239efa09c0b6f197bdc8159a5db36bdff6c018d172614855c240e",
    "research/model_continuous/round_494/scout233_result.json": "7377e48fb31919ffd7ad21bce365fd0cc3c63441ee16bc5aeee094d717748096",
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
    "round": "500",
}
(ROUND / "look_preflight.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps(payload, indent=2, sort_keys=True))
