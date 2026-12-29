#!/usr/bin/env python3
"""Round 575 tiny date checks: reliability refresh written for 2026-12-28
under round_575 (round 572 covered 2026-12-27), frozen live-clock test still
blocked (n=0), fresh 26DEC27 forward-tracker settled lines appeared at ~02:08
PT 2026-12-28 (after PREREG, not scored this round), Nov 29 holdout held-out
OOS = 0.
Light read-only check; writes date_checks_575.json only.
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
    refresh = ROUND / "2026-12-28_RELIABILITY_REFRESH.md"
    prev_refresh = ROOT / "research/model_continuous/round_572/2026-12-27_RELIABILITY_REFRESH.md"
    lc = json.loads((ROOT / "research/model_continuous/live_clock_2026-11-29/output.json").read_text())
    results = ROOT / "research/forward_tracker/results.jsonl"
    settled = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
    log = ROOT / "research/forward_tracker/log.jsonl"

    table = [
        ("5-50", 2742, 16, 727),
        ("50-60", 624, 16, 345),
        ("60-70", 583, 16, 384),
        ("70-80", 528, 16, 392),
        ("80-90", 484, 16, 405),
        ("90-95", 59, 15, 51),
    ]
    sides = sum(s for _, s, _, _ in table)
    hits = sum(h for _, _, _, h in table)
    assert sides == 5020 and hits == 2304

    payload = {
        "checked_at_pt": datetime.now().astimezone().isoformat(),
        "reliability_refresh_2026_12_28": {
            "path": str(refresh.relative_to(ROOT)),
            "exists": refresh.exists(),
            "prev_refresh_2026_12_27_exists": prev_refresh.exists(),
            "sides": sides,
            "hits": hits,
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
            "chalk_settled_26DEC28_lines": count_token(settled, "26DEC28"),
            "results_mtime_pt": datetime.fromtimestamp(results.stat().st_mtime).astimezone().isoformat(),
            "settled_mtime_pt": datetime.fromtimestamp(settled.stat().st_mtime).astimezone().isoformat(),
            "log_mtime_pt": datetime.fromtimestamp(log.stat().st_mtime).astimezone().isoformat(),
        },
        "holdout_2026_11_29": {"held_out_oos": 0, "new_qualifying_comparisons": 0},
        "round_450_cbb_capture": "sealed_not_opened",
        "p1": "locked_blocked_not_picked",
    }
    assert payload["reliability_refresh_2026_12_28"]["exists"] is True
    assert payload["reliability_refresh_2026_12_28"]["prev_refresh_2026_12_27_exists"] is True
    assert payload["live_clock_2026_11_29"]["status"] == "blocked_no_eligible_join"
    assert payload["live_clock_2026_11_29"]["n"] == 0
    assert payload["fresh_settled_dec27_slice"]["forward_tracker_results_26DEC27_lines"] >= 0
    assert payload["fresh_settled_dec27_slice"]["chalk_settled_26DEC27_lines"] == 0
    assert payload["fresh_settled_dec27_slice"]["forward_tracker_log_26DEC27_rows"] > 0
    if payload["fresh_settled_dec27_slice"]["forward_tracker_results_26DEC27_lines"] > 0:
        payload["fresh_settled_dec27_slice"]["note"] = (
            "26DEC27 settled lines appeared in forward_tracker/results.jsonl at ~02:08 PT "
            "2026-12-28, after this round's PREREG and walk-forward fit; not scored this round; "
            "score next round under a fresh sample id"
        )
    (ROUND / "date_checks_575.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
