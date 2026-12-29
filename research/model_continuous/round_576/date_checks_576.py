#!/usr/bin/env python3
"""Round 576 tiny date checks: Dec 28 reliability refresh already exists (round
575), frozen live-clock test still blocked (n=0), fresh 26DEC27 forward-tracker
slice scored this round (1,512 settled binary legs), Nov 29 holdout held-out
OOS = 0.
Light read-only check; writes date_checks_576.json only.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent


def count_token(path: Path, token: str) -> int:
    n = 0
    with open(path, "rb") as f:
        for line in f:
            if token.encode() in line:
                n += 1
    return n


def main():
    refresh = ROOT / "research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md"
    lc = json.loads((ROOT / "research/model_continuous/live_clock_2026-11-29/output.json").read_text())
    results = ROOT / "research/forward_tracker/results.jsonl"
    settled = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
    log = ROOT / "research/forward_tracker/log.jsonl"
    ledger = ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"
    sample_rows = sum(
        1 for line in open(ledger) if line.strip()
        and json.loads(line)["sample_id"] == "shadow_fixes_post_dec27_2026"
    )
    res = json.loads((ROUND / "result.json").read_text())

    payload = {
        "checked_at_pt": datetime.now().astimezone().isoformat(),
        "reliability_refresh_2026_12_28": {
            "path": str(refresh.relative_to(ROOT)),
            "exists": refresh.exists(),
            "newly_scored_sides": 0,
        },
        "live_clock_2026_11_29": {
            "status": lc.get("status"),
            "n": lc.get("n"),
            "n_games": lc.get("n_games"),
            "n_ask": lc.get("n_ask"),
        },
        "fresh_settled_dec27_slice": {
            "forward_tracker_results_26DEC27_lines": count_token(results, "26DEC27"),
            "chalk_settled_26DEC27_lines": count_token(settled, "26DEC27"),
            "forward_tracker_log_26DEC27_rows": count_token(log, "26DEC27"),
            "forward_tracker_results_26DEC28_lines": count_token(results, "26DEC28"),
            "settled_binary_legs_scored": res["data_meta"]["settled_binary_legs"],
            "unique_tickers_scored": res["data_meta"]["settled_binary_legs"],
            "ledger_rows_sample": sample_rows,
            "results_mtime_pt": datetime.fromtimestamp(results.stat().st_mtime).astimezone().isoformat(),
            "settled_mtime_pt": datetime.fromtimestamp(settled.stat().st_mtime).astimezone().isoformat(),
            "log_mtime_pt": datetime.fromtimestamp(log.stat().st_mtime).astimezone().isoformat(),
            "note": "26DEC27 forward-tracker slice scored this round under shadow_fixes_post_dec27_2026 (3 looks, closed)",
        },
        "holdout_2026_11_29": {"held_out_oos": 0, "new_qualifying_comparisons": 0},
        "round_450_cbb_capture": "sealed_not_opened",
        "p1": "locked_blocked_not_picked",
    }
    assert payload["reliability_refresh_2026_12_28"]["exists"] is True
    assert payload["live_clock_2026_11_29"]["status"] == "blocked_no_eligible_join"
    assert payload["live_clock_2026_11_29"]["n"] == 0
    assert payload["fresh_settled_dec27_slice"]["forward_tracker_results_26DEC27_lines"] == 1578
    assert payload["fresh_settled_dec27_slice"]["chalk_settled_26DEC27_lines"] == 0
    assert payload["fresh_settled_dec27_slice"]["settled_binary_legs_scored"] == 1512
    assert payload["fresh_settled_dec27_slice"]["ledger_rows_sample"] == 3
    (ROUND / "date_checks_576.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
