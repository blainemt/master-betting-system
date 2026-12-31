#!/usr/bin/env python3
"""CLA-943 stage 5: per-ticket pricing listing for the one-leg-per-game contrast (pricing only)."""
import json, math, collections, os, statistics
import numpy as np
D = os.path.dirname(os.path.abspath(__file__))
T = [json.loads(l) for l in open(os.path.join(D, "tk943.jsonl"))]
LG = collections.defaultdict(list)
for l in open(os.path.join(D, "lg943.jsonl")):
    l = json.loads(l)
    LG[(l["tag"], l["tse"])].append(l)
rows = []
for t in T:
    if not (t["A"] and t["P"] and t["core"] and t["day"]) or (t["live"] or 0) > 0:
        continue
    legs = LG[(t["tag"], t["tse"])]
    mids = [((l["a"] + l["b"]) / 2 if l["b"] is not None else l["a"]) for l in legs]
    u = -math.log(t["A"]); um = -sum(math.log(max(m, 1e-4)) for m in mids)
    cc = collections.Counter(l["cls"] for l in legs); sc = collections.Counter(l["sp"] for l in legs)
    team = sum(v for k, v in cc.items() if k in ("spread", "game_total", "team_total", "moneyline"))
    rows.append({"day": t["day"], "tag": str(t["tag"])[:26], "n": t["n"], "ng": t["ng"], "lpg": round(t["n"] / t["ng"], 2), "postx": round(math.exp(u)), "u": u,
                 "y": round(math.log(t["P"] / t["A"]), 3), "ym": round(math.log(t["P"]) + um, 3), "hs_c": round(float(np.mean([l["a"] - m for l, m in zip(legs, mids)])) * 100, 2),
                 "prot": round(cc.get("prot_yes", 0) / len(legs), 2), "team": round(team / len(legs), 2), "ncaab": round(sc.get("NCAAB", 0) / len(legs), 2),
                 "pp": t["pp"], "wide_legs": sum(1 for l, m in zip(legs, mids) if l["a"] - m > 0.03)})
S = sorted([r for r in rows if r["day"] == "2026-12-29"], key=lambda r: (r["lpg"], r["postx"]))
for r in S:
    print(r["tag"], "n", r["n"], "ng", r["ng"], "lpg", r["lpg"], "postx", r["postx"], "y", r["y"], "ym", r["ym"], "hs", r["hs_c"], "prot", r["prot"], "team", r["team"], "ncaab", r["ncaab"], "pp", r["pp"], "wide", r["wide_legs"])
# cells: team-leg-only tickets (team share >= 0.95) by sport mix and lpg, all pregame days, posted 20x-3000x
print("CELLS team-only tickets, 20x-3000x")
cells = collections.defaultdict(list)
for r in rows:
    if r["team"] >= 0.95 and math.log(20) <= r["u"] < math.log(3000):
        key = ("ncaab>=.5" if r["ncaab"] >= 0.5 else "no_ncaab" if r["ncaab"] == 0 else "some_ncaab", "lpg<=1.5" if r["lpg"] <= 1.5 else "lpg>1.5")
        cells[key].append(r)
for k, v in sorted(cells.items()):
    print(k, "n", len(v), "days", sorted({r["day"][5:] for r in v}), "med_postx", statistics.median(r["postx"] for r in v), "mean_y", round(float(np.mean([r["y"] for r in v])), 3),
          "mean_ym", round(float(np.mean([r["ym"] for r in v])), 3), "hs", round(float(np.mean([r["hs_c"] for r in v])), 2))
print("CELLS prot-heavy (prot >= .5) tickets, 20x-3000x, by lpg")
cells = collections.defaultdict(list)
for r in rows:
    if r["prot"] >= 0.5 and math.log(20) <= r["u"] < math.log(3000):
        cells[("fwd" if r["day"] >= "2026-12-27" else "train", "lpg<=3" if r["lpg"] <= 3 else "lpg 3-6" if r["lpg"] <= 6 else "lpg 6+")].append(r)
for k, v in sorted(cells.items()):
    print(k, "n", len(v), "days", sorted({r["day"][5:] for r in v}), "med_postx", statistics.median(r["postx"] for r in v), "mean_y", round(float(np.mean([r["y"] for r in v])), 3),
          "mean_ym", round(float(np.mean([r["ym"] for r in v])), 3), "hs", round(float(np.mean([r["hs_c"] for r in v])), 2))
# excluding wide legs: recompute ask-basis y using min(ask, mid + 0.02) as a capped ask, by lpg bucket forward
print("CAPPED-ASK basis (ask capped at mid+2c), forward pregame 20x-3000x by lpg")
cells = collections.defaultdict(list)
for t in T:
    if not (t["A"] and t["P"] and t["core"] and t["day"]) or (t["live"] or 0) > 0 or t["day"] < "2026-12-27":
        continue
    legs = LG[(t["tag"], t["tse"])]
    uc = 0.0
    for l in legs:
        m = (l["a"] + l["b"]) / 2 if l["b"] is not None else l["a"]
        uc -= math.log(min(l["a"], m + 0.02))
    if math.log(20) <= uc < math.log(3000):
        lpg = t["n"] / t["ng"]
        cells["lpg<=1.5" if lpg <= 1.5 else "lpg 1.5-3" if lpg <= 3 else "lpg 3-6" if lpg <= 6 else "lpg 6+"].append((math.log(t["P"]) + uc, uc, t["day"]))
for k, v in sorted(cells.items()):
    print(k, "n", len(v), "days", sorted({x[2][5:] for x in v}), "med_postx_capped", round(math.exp(statistics.median(x[1] for x in v))), "mean_y_capped", round(float(np.mean([x[0] for x in v])), 3),
          "eff", round(float(np.exp(-np.mean([x[0] for x in v]))), 3))
