#!/usr/bin/env python3
"""CLA-203: is the placed-leg "positive record" result a duplicate-ticket or composition effect?

Re-runs the walk-forward positive-record bin rule on placed Kalshi legs asked 90c+
(excluding *PROT YES floors) three ways: ticket-leg rows, approximately unique legs,
and with the record measured against the leg's own sport-and-side average gap.
Read-only input: CLA-103_scripts/panel_plc.jsonl.
"""
import json
import math

import numpy as np
import pandas as pd

R = "/workspace/master-betting/research/claude_architect/reports/"
A = pd.DataFrame([json.loads(l) for l in open(R + "CLA-103_scripts/panel_plc.jsonl")])
alld = sorted(A["d"].unique())
P = A[(A["a"] >= 0.90) & (A["a"] < 1)].copy()
P["prot"] = P["prot"].fillna(False).astype(bool)
P["ab"] = np.where(P["a"] < 0.925, "a", np.where(P["a"] < 0.95, "b", np.where(P["a"] < 0.975, "c", "d")))
P["bin"] = P["sp"] + "|" + P["fam"] + "|" + P["sd"] + "|" + P["prot"].map({True: "P", False: "S"}) + "|" + P["ab"]
out = {}


def run(P, label, min_n=30, thr=0.01):
    P = P.sort_values("d").reset_index(drop=True)
    cum = {}
    sel = np.zeros(len(P), bool)
    for d_, blk in P.groupby("d", sort=True):
        for i, b in zip(blk.index, blk["bin"]):
            st = cum.get(b)
            if st and st[1] >= min_n and (st[0] - st[2]) / st[1] > thr:
                sel[i] = True
        for b, g in blk.groupby("bin"):
            st = cum.setdefault(b, [0.0, 0, 0.0])
            st[0] += g["y"].sum()
            st[1] += len(g)
            st[2] += g["a"].sum()
    P["sel"] = sel
    X = P[~P["d"].isin(set(alld[:10])) & ~(P["prot"] & (P["sd"] == "yes"))].copy()
    gap = (X["y"] - X["a"]).to_numpy()
    s = X["sel"].to_numpy().astype(float)
    xm = s - s.mean()
    b = (xm * gap).sum() / (xm * xm).sum()
    r = gap - gap.mean() - b * xm
    cs = pd.Series(xm * r).groupby(X["d"].to_numpy()).sum()
    se = math.sqrt((cs ** 2).sum()) / (xm * xm).sum()
    out[label] = {"n": int(len(X)), "selected": int(s.sum()),
                  "selected_gap_pp": round(100 * gap[s == 1].mean(), 2), "rest_gap_pp": round(100 * gap[s == 0].mean(), 2),
                  "diff_pp": round(100 * b, 2), "se_pp": round(100 * se, 2), "z": round(b / se, 2),
                  "dates": int(X["d"].nunique())}
    return X


X = run(P, "ticket_leg_rows")
U = P.drop_duplicates(["d", "g", "sp", "fam", "sd", "prot", "a", "y"])
out["approx_unique_legs"] = [int(len(U)), int(len(P))]
XU = run(U, "approx_unique_legs_result")
run(P, "ticket_leg_rows_min_n_50", min_n=50)
run(P, "ticket_leg_rows_threshold_2pp", thr=0.02)
run(U, "approx_unique_min_n_50", min_n=50)
t = XU[XU["sel"]].groupby("bin").agg(n=("y", "size"), hit=("y", "mean"), ask=("a", "mean"), dates=("d", "nunique"))
t = t.sort_values("n", ascending=False).head(12)
out["selected_bins_unique"] = {k: {"n": int(v["n"]), "hit_pct": round(100 * v["hit"], 1), "ask_pct": round(100 * v["ask"], 1),
                                    "dates": int(v["dates"])} for k, v in t.iterrows()}
side = {}
for (sd, s_), dd in XU.groupby(["sd", "sel"]):
    side["%s_%s" % (sd, "selected" if s_ else "rest")] = {"n": int(len(dd)), "hit_pct": round(100 * dd["y"].mean(), 2),
                                                          "ask_pct": round(100 * dd["a"].mean(), 2)}
out["unique_by_side"] = side
fam = {}
for (sp, sd), dd in XU.groupby(["sp", "sd"]):
    for s_, d3 in dd.groupby("sel"):
        fam["%s_%s_%s" % (sp, sd, "selected" if s_ else "rest")] = {"n": int(len(d3)), "gap_pp": round(100 * (d3["y"] - d3["a"]).mean(), 2)}
out["unique_by_sport_side"] = fam
json.dump(out, open(R + "CLA-203_scripts/out_placed_record_check.json", "w"), indent=1)
print(json.dumps(out, indent=1))
