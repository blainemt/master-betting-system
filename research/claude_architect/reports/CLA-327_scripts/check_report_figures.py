#!/usr/bin/env python3
"""Spot checks of figures quoted in the CLA-327 report against the shadow leg rows."""
import json
import os
from collections import Counter, defaultdict

P = os.path.dirname(os.path.abspath(__file__)) + "/"
L = [json.loads(x) for x in open(P + "shadow_legs_cla327_2026-12-27.jsonl", encoding="utf-8") if x.strip()]

tight = defaultdict(set)
for r in L:
    if "TIGHT_RUNG_YES_THREES" in r["notes"]:
        tight[r["ticker"]].add(r["ticket_tag"])
for k, v in tight.items():
    print("tight rung", k, "tickets", len(v))
print("tickets with any tight rung", len(set().union(*tight.values())))

norow = [r for r in L if r["leg_class"].startswith("threes") and r["zone_status"] != "OK"]
print("unjoined threes ticket-legs", Counter((r["ticker"], r["side"]) for r in norow))

for name in ("ATLLDORT", "DETDJENKINS", "ORLDBANE", "BKNTMURPHY", "HOUFVANVLEET", "SACDACUFF"):
    seen = {}
    for r in L:
        if name in r["ticker"] and r["leg_class"] == "threes_yes_floor":
            seen[(r["ticker"], r["side_ask"], r["side_bid"], r["p_anchor"], r["zone_class"], r["ub_dp_pp"])] = \
                seen.get((r["ticker"], r["side_ask"], r["side_bid"], r["p_anchor"], r["zone_class"], r["ub_dp_pp"]), 0) + 1
    print(name, seen)

t = [r for r in L if r["ticket_tag"] == "D27_NBA_YES90_250X" and r["leg_class"] == "threes_yes_floor"]
print("YES90_250X threes", len(t), Counter(r["zone_class"] for r in t))
d = json.load(open("/workspace/master-betting/data/real_bets/2026-12-27_D27_NBA_YES90_250X.json", encoding="utf-8"))
print({k: d.get(k) for k in ("all_in", "fill_multiple", "filled_mult", "payout", "contracts", "n_legs", "posted_mult")})
with open(P + "leg_rules_cla327.py", encoding="utf-8") as fh:
    print("module lines", sum(1 for _ in fh))
