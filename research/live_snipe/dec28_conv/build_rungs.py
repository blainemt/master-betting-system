#!/usr/bin/env python3
"""Build D28_CONV conviction rungs (offline selection; no orders)."""
import json, math, glob, collections
from pathlib import Path
D = Path("/workspace/master-betting/research/live_snipe/dec28_conv")
legs = json.load(open(D / "all_rungs.json"))["legs"]
LO, HI = 0.65, 0.885

props = [l for l in legs if l["kind"] == "prot_prop" and l["sport"] in ("NBA", "NFL")
         and LO <= l["side_ask"] <= HI and l.get("best_p") is not None
         and l["best_p"] - l["side_ask"] >= -0.02 and l.get("protected") is True]
best = {}
for l in props:
    k = l.get("player")
    if k not in best or (l["best_p"] - l["side_ask"]) > (best[k]["best_p"] - best[k]["side_ask"]):
        best[k] = l
P = sorted(best.values(), key=lambda l: -(l["best_p"] - l["side_ask"]))

# Team-level boosters: blowout-fade spread NO / team totals in band with non-negative sharp edge.
# Excluded: NFL game lines (Amon-Ra St. Brown & Pacheco questionable), NHL DET@BUF (Luukkonen GTD),
# moneylines (hinge on availability), NCAAF.
team = [l for l in legs if l["kind"] != "prot_prop" and l["sport"] in ("NBA", "NHL")
        and l["leg_type"] in ("spread_no", "team_total_no", "team_total_yes")
        and LO <= l["side_ask"] <= HI and l.get("best_p") is not None and l["best_p"] - l["side_ask"] >= 0.015
        and l["game_key"] != "26DEC28DETBUF"]
# one team leg per game+type+team, best edge; at most one spread NO per game
tb = {}
for l in team:
    k = (l["game_key"], l["leg_type"], l.get("team"))
    if k not in tb or (l["best_p"] - l["side_ask"]) > (tb[k]["best_p"] - tb[k]["side_ask"]):
        tb[k] = l
T = sorted(tb.values(), key=lambda l: -(l["best_p"] - l["side_ask"]))
spread_games = set(); T2 = []
for l in T:
    if l["leg_type"] == "spread_no":
        if l["game_key"] in spread_games: continue
        spread_games.add(l["game_key"])
    T2.append(l)
T = T2

def posted(ls):
    p = 1.0
    for l in ls: p /= l["side_ask"]
    return p

pool = P + T
json.dump(pool, open(D / "conv_pool.json", "w"), indent=1)
print("props", len(P), "posted all props", round(posted(P), 1), "team", len(T), "posted all", round(posted(pool), 1))
for l in T:
    print("  T", l["sport"], l["leg_type"], l["ticker"], l["title"][:40], l["side_ask"], round(l["best_p"] - l["side_ask"], 3))
