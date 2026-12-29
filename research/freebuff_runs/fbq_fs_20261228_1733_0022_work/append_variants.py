#!/usr/bin/env python3
"""Robustly append study-0022 variant rows to experiment_log.jsonl (retry + verify)."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import frozen_evaluator as fe  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "experiment_log.jsonl"
STUDY = "FBQ-FS-20261228-1733-0022"
FAMILY = "microstructure_rfq_timing"

ROWS = [
    {"variant_id": "F1_maker_fill_bid_OOS_test", "n": 228, "roi_post_fee": -0.05535535290136288,
     "note": "F1 maker fills at bid, shadow test window 2026-12-18..21, maker fee 0.0175"},
    {"variant_id": "F4_real_ask_bet_all_OOS", "n": 5827, "roi_post_fee": -0.03257111186354415,
     "note": "F4 bet-all at real Kalshi ask, NBA props, walk-forward OOS folds 2026-12-06..16, taker fee"},
    {"variant_id": "F5_near_miss_yes_OOS", "n": 758, "roi_post_fee": -0.012860645740439247,
     "note": "F5 near-miss YES at real Kalshi ask, OOS folds"},
    {"variant_id": "F5_near_miss_no_inverse_OOS", "n": 1167, "roi_post_fee": -0.030218383540911026,
     "note": "F5 near-miss NO/inverse side at real Kalshi ask, OOS folds"},
]


def count_study():
    c = 0
    with open(LOG) as f:
        for line in f:
            if STUDY in line:
                c += 1
    return c


def row_for(spec):
    return {
        "ts_pt": fe.now_pt(),
        "study_id": STUDY,
        "variant_id": spec["variant_id"],
        "family": FAMILY,
        "status": "discard",
        "n": spec["n"],
        "brier": None,
        "log_loss": None,
        "roi_post_fee": spec["roi_post_fee"],
        "p_value": None,
        "preds_sha256": None,
        "preds_path": None,
        "harness_version": fe.HARNESS_VERSION,
        "note": spec["note"],
    }


def main():
    before = count_study()
    for spec in ROWS:
        ok = False
        for tries in range(1, 6):
            fe.append_log(row_for(spec), str(LOG))
            time.sleep(0.2)
            # verify
            found = False
            with open(LOG) as f:
                for line in f:
                    if spec["variant_id"] in line and STUDY in line:
                        found = True
                        break
            if found:
                ok = True
                break
            time.sleep(0.5)
        print(spec["variant_id"], "logged:", ok, "tries:", tries + 1)
    after = count_study()
    print("study rows before:", before, "after:", after, "added:", after - before)


if __name__ == "__main__":
    main()
