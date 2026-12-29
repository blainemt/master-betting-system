#!/usr/bin/env python3
"""CLA-713 Dabble 16 replay with the v2 module on pre-holdout tracker legs (NBA + NHL).

Dabble legs are not Kalshi tickets, so the Kalshi placer standing rules (G7) are not
applied (apply_standing=False); sport scope is enforced by dabble16(allowed_sports).
The tracker has no bid, so bid = 2*mid - ask. Graded y is attached for replay only.
Usage: python3 -I cla713_replay_dabble.py
"""
import json, os, sys

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = os.path.join(R, "CLA-713_scripts")
sys.path.insert(0, OUT)
from cla713_live_gate_v2 import leg_gate, dabble16  # noqa: E402

legs = [json.loads(l) for l in open(os.path.join(R, "CLA-667_scripts/legs667.jsonl"))]
legs = [r for r in legs if r["d"] < "2026-12-27" and r["sp"] in ("nba", "nhl") and r.get("mP") is not None]
out = []
for d in sorted({r["d"] for r in legs}):
    rows, y = [], {}
    for r in (x for x in legs if x["d"] == d):
        tk, sd = r["l"].rsplit(":", 1)
        g = leg_gate(dict(ticker=tk, side=sd, ask=r["aP"], bid=round(2 * r["mP"] - r["aP"], 4),
                          mid_screen=r["mD"], inj_screen=r.get("injD"), inj_submit=r.get("injP"), sport=r["sp"]),
                     floor=0.80, now_minus_tip_min=-r["ldP"], quote_age_min=None, apply_standing=False)
        rows.append(g)
        y[g["leg"]] = r["y"]
    for cap in (1, 2):
        slip = dabble16(rows, max_per_game=cap, min_p=0.80)
        slip["d"] = d
        if slip["status"] == "BUILT":
            slip["replay_hits"] = sum(y[l] for l in slip["legs"])
        out.append(slip)
with open(os.path.join(OUT, "shadow_cla713_dabble16_replay.jsonl"), "w") as f:
    for s in out:
        f.write(json.dumps(s) + "\n")
built = [s for s in out if s["status"] == "BUILT"]
print(json.dumps({"attempts": len(out), "built": len(built),
                  "by_cap": {c: {"built": sum(1 for s in built if s["max_per_game"] == c),
                                 "hits": [s["replay_hits"] for s in built if s["max_per_game"] == c],
                                 "exp": [s["expected_hits"] for s in built if s["max_per_game"] == c]} for c in (1, 2)},
                  "leg_counts": sorted({s["n_legs"] for s in out})}))
