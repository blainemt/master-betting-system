#!/usr/bin/env python3
"""CLA-203 quick checks on the clean NFL run (read-only inputs).

Q1  Is the 2017-2024 accuracy an "always under" era effect rather than model skill?
Q2  Is the booster top-fifth lift explained by the closing-total level (a table banded by total)?
"""
import json
import math
import sys

import numpy as np
import pandas as pd

R = "/workspace/master-betting/research/claude_architect/reports/"
MODE = sys.argv[1] if len(sys.argv) > 1 else "clean"
G = pd.read_json(R + "CLA-203_scripts/games_%s.jsonl" % MODE, lines=True)
out = {"mode": MODE}
E = G[~G["push"]].copy()
q1 = {}
for nm, (a0, a1) in {"2010_2016": (2010, 2016), "2017_2024": (2017, 2024), "2025_2026": (2025, 2026), "2010_2026": (2010, 2026)}.items():
    W = E[(E["s"] >= a0) & (E["s"] <= a1)]
    C = W[W["cons"] == True]
    po = C["pick_over"].astype(bool)
    cu = C[~po]
    co = C[po]
    q1[nm] = {"games": int(len(W)), "under_rate_pct": round(100 * (1 - W["over"].mean()), 2),
              "consensus_picks": int(len(C)), "consensus_share_under_pct": round(100 * (1 - po.mean()), 2),
              "consensus_under_picks_acc_pct": round(100 * (1 - cu["over"].mean()), 2) if len(cu) else None,
              "consensus_over_picks_acc_pct": round(100 * co["over"].mean(), 2) if len(co) else None,
              "n_under_picks": int(len(cu)), "n_over_picks": int(len(co)),
              "always_under_on_consensus_games_acc_pct": round(100 * (1 - C["over"].mean()), 2)}
out["Q1_under_era"] = q1


def clus(vals, keys):
    vals = np.asarray(vals, float)
    mu = vals.mean()
    s = pd.Series(vals - mu).groupby(np.asarray(keys)).sum()
    k = len(s)
    return float(mu), float(math.sqrt((s ** 2).sum()) / len(vals) * math.sqrt(k / max(k - 1, 1)))


legs = pd.DataFrame([json.loads(l) for l in open(R + "CLA-086_scripts/nfl_wf_legs.jsonl")])
legs = legs[legs["c"].str.startswith(("TC", "TF"))].copy()
legs = legs.join(G.set_index("g")[["w", "pbar", "tl"]], on="g", how="inner")
legs["fam"] = legs["c"].str[:2]
legs["sig"] = np.where(legs["fam"] == "TC", 0.5 - legs["pbar"], legs["pbar"] - 0.5)
legs["tb"] = np.where(legs["tl"] < 41, "a", np.where(legs["tl"] < 45, "b", np.where(legs["tl"] < 49, "c", "d")))
legs["ck"] = legs["s"].astype(str) + "_" + legs["w"].astype(str)
legs = legs.sort_values("s").reset_index(drop=True)
cum = {}
pb = np.full(len(legs), np.nan)
for s_, blk in legs.groupby("s", sort=True):
    for i, key, p0 in zip(blk.index, blk["c"] + "|" + blk["tb"], blk["p0"]):
        st = cum.get(key, (0.0, 0))
        pb[i] = (st[0] + 200 * p0) / (st[1] + 200)
    for key, g in blk.groupby(blk["c"] + "|" + blk["tb"]):
        st = cum.get(key, (0.0, 0))
        cum[key] = (st[0] + g["y"].sum(), st[1] + len(g))
legs["pb"] = pb
H = legs[(legs["p0"] >= 0.90) & (legs["s"] >= 2013)].copy()
H["q"] = H.groupby(["s", "c"])["sig"].rank(pct=True)
H["qa"] = H.groupby(["s", "c"])["sig"].transform(lambda x: (x - x.median()).abs().rank(pct=True))
q2 = {"legs": int(len(H))}
for nm, d in (("top_fifth_signal", H[H["q"] > 0.8]), ("middle", H[(H["q"] > 0.2) & (H["q"] <= 0.8)]),
              ("bottom_fifth_signal", H[H["q"] <= 0.2]), ("extreme_fifth_either_way", H[H["qa"] > 0.8]),
              ("all", H)):
    m0, s0 = clus(d["y"] - d["p0"], d["ck"])
    m1, s1 = clus(d["y"] - d["pb"], d["ck"])
    b0, _ = clus((d["p0"] - d["y"]) ** 2, d["ck"])
    b1, _ = clus((d["pb"] - d["y"]) ** 2, d["ck"])
    q2[nm] = {"n": int(len(d)), "hit_pct": round(100 * d["y"].mean(), 2), "mean_total_line": round(float(d["tl"].mean()), 1),
              "gap_vs_pooled_pp": round(100 * m0, 2), "se_pp": round(100 * s0, 2),
              "gap_vs_total_banded_pp": round(100 * m1, 2), "se_banded_pp": round(100 * s1, 2),
              "brier_pooled": round(b0, 5), "brier_banded": round(b1, 5)}
for fam in ("TC", "TF"):
    d = H[H["fam"] == fam]
    for nm, dd in (("top_fifth", d[d["q"] > 0.8]), ("rest", d[d["q"] <= 0.8])):
        m1, s1 = clus(dd["y"] - dd["pb"], dd["ck"])
        q2["%s_%s" % (fam, nm)] = {"n": int(len(dd)), "hit_pct": round(100 * dd["y"].mean(), 2),
                                   "gap_vs_total_banded_pp": round(100 * m1, 2), "se_pp": round(100 * s1, 2)}
half = {}
for nm, d in (("2013_2019", H[H["s"] <= 2019]), ("2020_2026", H[H["s"] >= 2020])):
    t = d[d["q"] > 0.8]
    r = d[d["q"] <= 0.8]
    m1, s1 = clus(t["y"] - t["pb"], t["ck"])
    m2, s2 = clus(r["y"] - r["pb"], r["ck"])
    half[nm] = {"top_fifth_gap_pp": round(100 * m1, 2), "se": round(100 * s1, 2), "rest_gap_pp": round(100 * m2, 2), "se_rest": round(100 * s2, 2),
                "n_top": int(len(t))}
q2["by_half_vs_total_banded"] = half
out["Q2_booster_gate_vs_total_banded"] = q2
json.dump(out, open(R + "CLA-203_scripts/out_quick_checks_%s.json" % MODE, "w"), indent=1)
print(json.dumps(out, indent=1))
