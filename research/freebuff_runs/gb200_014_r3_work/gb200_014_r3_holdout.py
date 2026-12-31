#!/usr/bin/env python3
"""GB200-014 refill pass 3 (r3) - score FROZEN rules once on the holdout.

Holdout = real_distinct_legs NHL, price band .80-.95, is_holdout==1 (placed >= 2026-12-28).
The Kalshi universe source ends 2026-12-26, so its holdout n is 0 by coverage.
Outputs: holdout_results.json.
"""
import json
import sys

sys.path.insert(0, "/workspace/master-betting/research/freebuff_runs/gb200_014_r3_work")
import gb200_014_r3_rules as m

df = m.load_disc()
ho = df[df.is_holdout == 1].copy()
frozen = json.load(open(m.BASE / "frozen_rules.json"))
dres = json.load(open(m.BASE / "discovery_results.json"))
dmap = {v["id"]: v for v in dres["variants"]}
vmap = {vid: (vid, rule, pred) for vid, rule, pred in m.VARIANTS}


def verdict(disc, ho_cell, stable, bh_pass):
    if disc["n"] < 10:
        return "INCONCLUSIVE"
    ho_ok = ho_cell["n"] >= 10 and ho_cell["games"] >= 5
    if not ho_ok:
        return "INCONCLUSIVE"
    same = (disc["edge"] is not None and ho_cell["edge"] is not None
            and disc["edge"] != 0 and ho_cell["edge"] != 0
            and ((disc["edge"] > 0) == (ho_cell["edge"] > 0)))
    if stable and bh_pass and same and ho_cell["p"] is not None and ho_cell["p"] <= 0.10:
        return "CONFIRMED"
    if (not (stable and bh_pass)) or (not same):
        return "NOT CONFIRMED"
    return "INCONCLUSIVE"


out = []
for fv in frozen["variants"]:
    vid = fv["id"]
    d = dmap[vid]
    bh_pass = bool(d["bh_q10_new_family"] or d["bonferroni_new_family"])
    if fv["source"] == "kalshi_universe":
        h = {"n": 0, "hits": 0, "hit": None, "price": None, "edge": None,
             "z": None, "p": None, "games": 0,
             "note": "kalshi universe source ends 2026-12-26 (pre-holdout); 0 holdout rows by coverage"}
    else:
        _, _, pred = vmap[vid]
        sub = ho[pred(ho)]
        h = m.cell_stats(sub, 'hit', 'price', 'game_key')
    v = verdict(d["discovery"], h, d["folds"]["stable"], bh_pass)
    out.append({"id": vid, "rule": fv["rule"], "source": fv["source"],
                 "discovery": d["discovery"], "folds": d["folds"],
                 "bh_q10_new_family": d["bh_q10_new_family"],
                 "bonferroni_new_family": d["bonferroni_new_family"],
                 "holdout": h, "verdict": v})

res = {"holdout_n_total": int(len(ho)),
       "holdout_games": int(ho['game_key'].nunique()),
       "holdout_dates": sorted(ho['placed_date'].astype(str).unique().tolist()),
       "results": out}
with open(m.BASE / "holdout_results.json", "w") as fh:
    json.dump(res, fh, indent=1)

print(json.dumps({"holdout_n": res["holdout_n_total"], "holdout_games": res["holdout_games"],
                  "rows": [{"id": r["id"], "rule": r["rule"], "dn": r["discovery"]["n"],
                            "dhit": r["discovery"]["hit"], "dprice": r["discovery"]["price"],
                            "folds": r["folds"]["valid"], "folds_stable": r["folds"]["stable"],
                            "hn": r["holdout"]["n"], "hhit": r["holdout"]["hit"],
                            "hprice": r["holdout"]["price"], "verdict": r["verdict"]} for r in out]}, indent=1))
