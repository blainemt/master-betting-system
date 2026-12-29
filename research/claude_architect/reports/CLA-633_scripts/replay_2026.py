#!/usr/bin/env python3
"""Replay the CLA-633 shadow gate on 2026 Kalshi strikeout legs at 85-99c (both sides).
IL precursor, news, book and live inputs are not on disk for 2026 and are left empty;
quote_ts/first_pitch come from the CLA-629 decode. Writes replay_2026_summary.json."""
import json, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis as A  # noqa: E402
import cla633_velo_live_gate as G  # noqa: E402

path = {}
for r in A.rj(os.path.join(A.R, "CLA-629_scripts/k_path_2026.jsonl")):
    path[(r["date"], r["game_pk"], r["pitcher"], r["rung"])] = r

agg = defaultdict(list)
for r in A.rj(os.path.join(A.R, "CLA-259_scripts/legs259.jsonl")):
    q = path.get((r["d"], r["g"], r["p"], r["rung"]))
    if q is None:
        continue
    m6 = None
    if q.get("yes_ask_6h") is not None and q.get("yes_bid_6h") is not None and q["yes_ask_6h"] - q["yes_bid_6h"] <= 0.10:
        m6 = (q["yes_ask_6h"] + q["yes_bid_6h"]) / 2
    for side, mkt in (("yes", "K_FLOOR_YES"), ("no", "K_CEIL_NO")):
        ask = r["ask"] if side == "yes" else 1 - r["bid"]
        if not (0.85 <= ask <= 0.99):
            continue
        leg = {"sport": "MLB", "venue": "kalshi", "market": mkt, "side": side, "rung": r["rung"],
               "bid": r["bid"], "ask": r["ask"], "mid_6h": m6, "quote_ts": q["quote_ts"],
               "first_pitch_ts": q["tip_ts"], "prot": True}
        velo = {"d_l3": r["d3"], "missing_reason": None if r["d3"] is not None else r["flag"]}
        out = G.evaluate(leg, velo)
        yy = r["y"] if side == "yes" else 1 - r["y"]
        row = {"yy": yy, "pa": ask, "pm": out["p_mid"], "pg": f'{r["g"]}_{r["p"]}'}
        agg[f"{side}|{out['verdict']}"].append(row)
        for t in out["tags"]:
            agg[f"{side}|tag:{t.split(':')[0]}"].append(row)

res = {k: A.cell(v, "pa") for k, v in sorted(agg.items())}
with open(os.path.join(A.OUT, "replay_2026_summary.json"), "w") as fh:
    json.dump(res, fh, indent=1)
for k, v in res.items():
    print(k, v["n"], v["hit"], v["price"], v["gap_pp"], v["se_pp"])
