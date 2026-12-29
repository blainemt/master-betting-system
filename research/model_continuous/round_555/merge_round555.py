#!/usr/bin/env python3
"""Round 555 local merge: copy the Agent37 result into round_555/result.json,
add the exposure/promotion counters, and register the 3 pre-registered looks in
LOOK_LEDGER.jsonl. Light local work (JSON only)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "research" / "model_continuous"))
import look_ledger  # noqa: E402

SAMPLE_ID = "shadow_fixes_post_dec18_qtl_ncaab_nfl_residual_yes_2026"


def main():
    src = OUT / "agent37_run" / "000" / "output" / "result.json"
    res = json.load(open(src))
    res["exposed_n"] = res["data_meta"]["settled_binary_legs"]
    res["prospective_n"] = 0
    res["held_out_oos"] = 0
    res["clock_snapshots"] = 0
    res["promotions"] = 0
    res["counts"] = {
        "exposed_real_kalshi_legs": res["data_meta"]["settled_binary_legs"],
        "games": res["data_meta"]["games"],
        "dates": len(res["data_meta"]["dates"]),
    }
    (OUT / "result.json").write_text(json.dumps(res, indent=2) + "\n")
    for lk in res["registered_looks"]:
        # look_ledger.register_look requires effect and ci both present or both
        # missing; looks with <5 game clusters have an undefined CI (look 3
        # n=10 across only 3 games), so register null effect/CI with actual n
        # (same convention as round 551 look 1/3).
        eff = lk["effect"] if lk["ci"] is not None else None
        ci = lk["ci"] if lk["ci"] is not None else None
        row = look_ledger.register_look(SAMPLE_ID, "555", lk["look"], eff, ci, lk["n"])
        print("registered", row["variant"], row["n"], row["effect"], row["ci"])
    print("look_count", look_ledger.look_count(SAMPLE_ID))


if __name__ == "__main__":
    main()
