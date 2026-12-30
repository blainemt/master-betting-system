#!/usr/bin/env python3
"""Round 593 local merge: copy the Agent37 result into round_593/result.json,
add exposure/promotion counters, and register the 3 pre-registered looks in
LOOK_LEDGER.jsonl. Light local work (JSON only).
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "research" / "model_continuous"))
import look_ledger  # noqa: E402

SAMPLE_ID = "shadow_fixes_post_dec28_qtl_nfl_yes_2026"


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
    ver_src = OUT / "agent37_verify" / "000" / "output" / "verification.json"
    if ver_src.exists():
        shutil.copyfile(ver_src, OUT / "verification.json")
    rows = []
    for lk in res["registered_looks"]:
        if lk.get("ci") is None:
            row = look_ledger.register_look(SAMPLE_ID, "593", lk["look"], None, None, lk["n"])
        else:
            row = look_ledger.register_look(
                SAMPLE_ID, "593", lk["look"], lk["effect"], lk["ci"], lk["n"]
            )
        rows.append(row)
        print("registered", row["variant"], row["n"], row["effect"], row["ci"])
    (OUT / "ledger_rows_593.json").write_text(json.dumps(rows, indent=2) + "\n")
    print("look_count", look_ledger.look_count(SAMPLE_ID))


if __name__ == "__main__":
    main()
