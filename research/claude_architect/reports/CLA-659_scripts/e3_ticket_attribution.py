#!/usr/bin/env python3
"""CLA-659 E3: ticket-level attribution of the as-of book veto on placed Kalshi tickets
(CLA-177 tl.jsonl, Dec 21-25; Dec 26 has no ticket ids on disk). Research only.
Leg outcome o is the graded leg result; a ticket "wins" when every graded leg hit
(cash-outs are not modelled, so this is settlement-style, not realised P&L)."""
import json, os, collections
R = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(R), "CLA-177_scripts", "tl.jsonl")
veto = {}
for l in open(os.path.join(R, "e1_legs_asof.jsonl")):
    x = json.loads(l)
    if x["cls"] == "prot_yes" and x["a"] >= 0.90 and x["src"] == "plc":
        veto[(x["t"], x["sd"])] = x["pinv"] <= x["a"] - 0.03
tk = collections.defaultdict(list)
for l in open(TL):
    r = json.loads(l)
    if not ("2026-12-21" <= (r.get("d") or "") <= "2026-12-25"):
        continue
    tk[r["tk"]].append(r)
out = {"tickets": 0, "with_veto_leg": 0, "won_with_veto": 0, "won_without": 0, "without": 0,
       "lost_only_by_veto_legs": 0, "lost_with_veto_leg_missing": 0, "stake_with_veto": 0.0,
       "veto_legs_on_tickets": 0, "veto_leg_misses": 0}
for k, legs in tk.items():
    if any(x.get("o") not in ("hit", "miss") for x in legs):
        continue
    out["tickets"] += 1
    v = [x for x in legs if veto.get((x["m"], x["s"])) is True]
    won = all(x["o"] == "hit" for x in legs)
    miss = [x for x in legs if x["o"] == "miss"]
    if v:
        out["with_veto_leg"] += 1; out["won_with_veto"] += won
        out["stake_with_veto"] += legs[0].get("stake") or 0
        out["veto_legs_on_tickets"] += len(v); out["veto_leg_misses"] += sum(x["o"] == "miss" for x in v)
        if miss and all(veto.get((x["m"], x["s"])) is True for x in miss):
            out["lost_only_by_veto_legs"] += 1
        if any(x["o"] == "miss" for x in v):
            out["lost_with_veto_leg_missing"] += 1
    else:
        out["without"] += 1; out["won_without"] += won
out["stake_with_veto"] = round(out["stake_with_veto"], 2)
json.dump(out, open(os.path.join(R, "e3_results.json"), "w"), indent=1)
print(json.dumps(out))
