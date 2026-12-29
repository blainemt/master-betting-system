#!/usr/bin/env python3
import json, math, itertools
from pathlib import Path
D = Path("/workspace/master-betting/research/live_snipe/dec28_conv")
pool = json.load(open(D / "conv_pool.json"))
props = [l for l in pool if l["kind"] == "prot_prop"]
team = [l for l in pool if l["kind"] != "prot_prop"]
# drop MIN team legs (Kuminga day-to-day) -> MINDEN and VGKMIN
team = [l for l in team if "MIN" not in l["game_key"][7:] or l["game_key"] == "26DEC28MINDEN" and False]
def edge(l): return (l["best_p"] - l["side_ask"])
def exempt(l):
    mp = l.get("model_p")
    return mp is not None and mp - l["side_ask"] >= 0.05
TIERS = [50, 100, 250, 500, 1000]
TARGET = {50: 80, 100: 160, 250: 400, 500: 800, 1000: 1500}

def conflicts(ls):
    # team totals: max 1 total-or-team-total per game; spread: max 1 spread per game
    tt = {}; sp = {}
    for l in ls:
        if l["leg_type"] in ("team_total_no", "team_total_yes", "tail_total_no"):
            tt[l["game_key"]] = tt.get(l["game_key"], 0) + 1
        if l["leg_type"] == "spread_no":
            sp[l["game_key"]] = sp.get(l["game_key"], 0) + 1
    return any(v > 1 for v in tt.values()) or any(v > 1 for v in sp.values())

usage = {}
rungs = {}
order = sorted(props, key=lambda l: -edge(l)) + sorted(team, key=lambda l: -edge(l))
for t in sorted(TIERS, reverse=True):
    chosen = []
    for l in order:
        k = (l["ticker"], l["side"])
        cap = 5 if exempt(l) else 2
        if usage.get(k, 0) >= cap: continue
        if conflicts(chosen + [l]): continue
        chosen.append(l)
        p = 1.0
        for c in chosen: p /= c["side_ask"]
        if p >= TARGET[t]: break
    for l in chosen:
        k = (l["ticker"], l["side"]); usage[k] = usage.get(k, 0) + 1
    rungs[t] = chosen

for t in sorted(TIERS, reverse=True):
    ls = rungs[t]
    p = 1.0
    for c in ls: p /= c["side_ask"]
    asks = [c["side_ask"] for c in ls]
    bps = [c["best_p"] for c in ls]
    nprop = sum(1 for c in ls if c["kind"] == "prot_prop")
    print(t, "legs", len(ls), "props", nprop, "posted", round(p, 1), "ask avg", round(sum(asks)/len(asks), 3), "range", min(asks), max(asks), "bestp avg", round(sum(bps)/len(bps), 3))
print("usage max", max(usage.values()), "distinct", len(usage))
for t in sorted(TIERS, reverse=True):
    json.dump(rungs[t], open(D / f"r{t}.json", "w"), indent=1)
