#!/usr/bin/env python3
"""Round 577 local merge: copy the Agent37 result into round_577/result.json,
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

SAMPLE_ID = "shadow_fixes_post_dec27_qtl_residual_yes_2026"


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
        "unique_tickers": res["data_meta"]["settled_binary_legs"],
        "games": res["data_meta"]["games"],
        "dates": len(res["data_meta"]["dates"]),
    }
    (OUT / "result.json").write_text(json.dumps(res, indent=2) + "\n")
    for lk in res["registered_looks"]:
        # look_ledger requires effect and CI together; a look whose game-cluster
        # CI is undefined (<5 clusters) is registered with null effect/CI and its n.
        if lk.get("ci") is None:
            row = look_ledger.register_look(SAMPLE_ID, "577", lk["look"], None, None, lk["n"])
        else:
            row = look_ledger.register_look(
                SAMPLE_ID, "577", lk["look"], lk["effect"], lk["ci"], lk["n"]
            )
        print("registered", row["variant"], row["n"], row["effect"], row["ci"])
    print("look_count", look_ledger.look_count(SAMPLE_ID))


if __name__ == "__main__":
    main()
