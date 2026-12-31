#!/usr/bin/env python3
"""Round 611 merge: copy the off-box result into round_611/result.json, add
exposure/promotion counters, and (with --register) register the 3 pre-registered
looks in research/model_continuous/LOOK_LEDGER.jsonl. Light local work (JSON
only). `--prepare` builds result.json + ledger_rows_611.json WITHOUT
registering, so the off-box verifier can check them before the ledger is
written; `--register` then registers the identical rows and re-writes files.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "agent37_run/000/output/result.json"
SAMPLE_ID = "shadow_fixes_post_dec27_qtl_residual_late_games_yes_2026"
sys.path.insert(0, str(ROOT.parent))
import look_ledger  # noqa: E402

LOOK_NAMES = (
    "fbq188_pooled_p080_099_dBrier_vs_model",
    "fbq029_nhl_all_dBrier_vs_model",
    "fbq029_nfl_all_dBrier_vs_model",
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare", action="store_true")
    ap.add_argument("--register", action="store_true")
    args = ap.parse_args()
    if args.register and args.prepare:
        raise SystemExit("choose one of --prepare / --register")
    if not (args.prepare or args.register):
        raise SystemExit("choose --prepare or --register")

    res = json.loads(SRC.read_text())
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
        "tracker_legs": int(res["data_meta"].get("in_tracker", 0)),
        "residual_legs": int(res["data_meta"].get("not_tracker", 0)),
        "prospective_legs": 0,
        "held_out_oos": 0,
        "clock_snapshots": 0,
        "promotions": 0,
    }
    (ROOT / "result.json").write_text(json.dumps(res, indent=2) + "\n")

    rows = []
    for lk in res["registered_looks"]:
        if lk.get("ci") is None:
            row = {"sample_id": SAMPLE_ID, "round": "611", "variant": lk["look"],
                   "effect": None, "ci": None, "n": int(lk["n"])}
        else:
            row = {"sample_id": SAMPLE_ID, "round": "611", "variant": lk["look"],
                   "effect": float(lk["effect"]), "ci": [float(lk["ci"][0]), float(lk["ci"][1])],
                   "n": int(lk["n"])}
        rows.append(row)
    rows_path = ROOT / "ledger_rows_611.json"
    if args.register:
        written = []
        for lk in res["registered_looks"]:
            if lk.get("ci") is None:
                # effect registered even when CI undefined; look_ledger accepts (sample, round, variant, effect, ci, n)
                w = look_ledger.register_look(SAMPLE_ID, "611", lk["look"], None, None, int(lk["n"]))
            else:
                w = look_ledger.register_look(SAMPLE_ID, "611", lk["look"], float(lk["effect"]),
                                              tuple(float(x) for x in lk["ci"]), int(lk["n"]))
            written.append(w)
            print("registered", w["variant"], w["n"], w["effect"], w["ci"])
        rows = written
        rows_path.write_text(json.dumps(rows, indent=2) + "\n")
        print("look_count", look_ledger.look_count(SAMPLE_ID))
    else:
        rows_path.write_text(json.dumps(rows, indent=2) + "\n")
        print("prepared (not registered)", len(rows), "ledger rows for", SAMPLE_ID)
    for lk in res["registered_looks"]:
        print(lk["look"], "n", lk["n"], "effect", lk["effect"], "ci", lk["ci"],
              "raw_p", lk.get("raw_p"), "holm_p", lk.get("holm_p"),
              "winner", lk.get("confirmed_shadow_fix_winner"))


if __name__ == "__main__":
    main()
