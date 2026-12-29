#!/usr/bin/env python3
"""Independent arithmetic and overlap check for round 500."""
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
RESULT = ROUND / "scout243_tip_time_dec16_result.json"
SAMPLE_ID = "scout243_tip_time_dec16_2026_excl_r498"

payload = json.loads(RESULT.read_text())
rows = payload["rows"]
assert len(rows) == 1265
assert len({(r["ticker"], r["side"]) for r in rows}) == len(rows)
assert len({r["cluster"] for r in rows}) == 30

# Disjointness from prior scored cohorts.
ex498 = {(r["ticker"], r["side"]) for r in json.loads((ROOT / "research/model_continuous/round_498/cbb_shadow_mid_cal_result.json").read_text()).get("rows", [])}
ex494 = {(r["ticker"], r["side"]) for r in json.loads((ROOT / "research/model_continuous/round_494/scout233_result.json").read_text()).get("rows", [])}
keys = {(r["ticker"], r["side"]) for r in rows}
assert not (keys & ex498)
assert not (keys & ex494)

# Recompute every row's losses from raw probabilities.
for r in rows:
    y = r["outcome"]
    assert y in (0, 1)
    assert abs(r["brier_delta"] - ((r["cal_p"] - y) ** 2 - (r["ask"] - y) ** 2)) < 1e-15
    pc = min(max(r["cal_p"], 0.001), 0.999)
    pa = min(max(r["ask"], 0.001), 0.999)
    llc = -(y * np.log(pc) + (1 - y) * np.log(1 - pc))
    lla = -(y * np.log(pa) + (1 - y) * np.log(1 - pa))
    assert abs(r["logloss_delta"] - (llc - lla)) < 1e-15

late = [r for r in rows if r["tip_hour_et"] >= 21.0]
early = [r for r in rows if r["tip_hour_et"] < 21.0]
assert (len(late), len(early)) == (144, 1121)
assert (len({r["cluster"] for r in late}), len({r["cluster"] for r in early})) == (5, 25)

brier_effect = np.mean([r["brier_delta"] for r in late]) - np.mean([r["brier_delta"] for r in early])
ll_effect = np.mean([r["logloss_delta"] for r in late]) - np.mean([r["logloss_delta"] for r in early])
assert abs(brier_effect - payload["primary_brier_late_minus_early"]["effect"]) < 1e-15
assert abs(ll_effect - payload["secondary_logloss_late_minus_early"]["effect"]) < 1e-15

# Check the registered ledger rows match.
ledger = [json.loads(line) for line in (ROOT / "research/model_continuous/LOOK_LEDGER.jsonl").read_text().splitlines() if line.strip()]
ours = [r for r in ledger if r["sample_id"] == SAMPLE_ID]
assert len(ours) == 2
by_variant = {r["variant"]: r for r in ours}
assert abs(by_variant["late_minus_early_brier_cal_p_minus_ask"]["effect"] - brier_effect) < 1e-15
assert abs(by_variant["late_minus_early_logloss_cal_p_minus_ask"]["effect"] - ll_effect) < 1e-15

# Check source hashes recorded in the result.
for rel, expected in payload["source_sha256"].items():
    actual = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
    assert actual == expected, rel

# Check bucket overlaps sum to the full cohort.
bucket_counts = defaultdict(int)
for r in rows:
    bucket_counts[r["bucket"]] += 1
assert dict(bucket_counts) == {
    "before_7pm_ET": 21,
    "7pm_9pm_ET": 1100,
    "9pm_1030pm_ET": 144,
}

verification = {
    "status": "passed",
    "n_rows": len(rows),
    "n_games": 30,
    "early_rows": len(early),
    "late_rows": len(late),
    "early_games": len({r["cluster"] for r in early}),
    "late_games": len({r["cluster"] for r in late}),
    "overlap_round498": 0,
    "overlap_round494": 0,
    "brier_contrast_recomputed": float(brier_effect),
    "logloss_contrast_recomputed": float(ll_effect),
    "ledger_rows_for_sample": len(ours),
    "bucket_counts": dict(bucket_counts),
}
(ROUND / "verification.json").write_text(json.dumps(verification, indent=2, sort_keys=True) + "\n")
print(json.dumps(verification, indent=2, sort_keys=True))
