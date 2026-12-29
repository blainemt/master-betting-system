#!/usr/bin/env python3
"""Pillar 4 quick descriptive check (single season, NOT a walk-forward gate): stack FBQ-011 under side +
FBQ-023 ZINB agreement + Exp231-style disagreement veto on fbq023_nba_2025_26_tail_predictions.parquet.
Price = p_market (derived market alt prob; proxy, not a real Kalshi ask). Fixed pre-stated rules, no tuning."""
import pandas as pd, numpy as np, json, math, os
d = pd.read_parquet("research/freebuff_runs/fbq023_nba_2025_26_tail_predictions.parquet")
d = d.dropna(subset=["p_market", "p_zinb", "hit"])
d = d[(d.p_market > 0.02) & (d.p_market < 0.98)]
def roi(x, rate):
    p = x.p_market.values; y = x.hit.values.astype(float)
    fee = rate * p * (1 - p)
    return float((y - p - fee).sum() / (p + fee).sum() * 100)
def boot(x, rate, B=1000, seed=20261216):
    g = x.groupby("gid"); keys = list(g.groups.keys()); rng = np.random.default_rng(seed)
    idx = {k: v for k, v in g.indices.items()}
    p = x.p_market.values; y = x.hit.values.astype(float); fee = rate * p * (1 - p)
    num = y - p - fee; den = p + fee
    gn = np.array([num[idx[k]].sum() for k in keys]); gd = np.array([den[idx[k]].sum() for k in keys])
    s = []
    for _ in range(B):
        r = rng.integers(0, len(keys), len(keys)); s.append(gn[r].sum() / gd[r].sum() * 100)
    return [round(float(np.percentile(s, 2.5)), 2), round(float(np.percentile(s, 97.5)), 2)]
d["date"] = pd.to_datetime(d.date)
mid = d.date.sort_values().iloc[len(d) // 2]
cells = {}
rules = {
 "all_rows": d,
 "under_only": d[d.side.str.lower().str.startswith("u") | d.side.str.lower().eq("no")],
}
u = rules["under_only"]
rules["under_zinb_agree"] = u[u.p_zinb > u.p_market]
rules["under_zinb_agree_veto3pp"] = u[(u.p_zinb > u.p_market) & ((u.p_zinb - u.p_market) < 0.03)]
rules["under_zinb_agree_ge3pp_(vetoed)"] = u[(u.p_zinb - u.p_market) >= 0.03]
rules["under_zinb_agree_veto3pp_p_ge_0.80"] = rules["under_zinb_agree_veto3pp"][rules["under_zinb_agree_veto3pp"].p_market >= 0.80]
for k, x in rules.items():
    c = {"n": int(len(x)), "games": int(x.gid.nunique()), "hit": round(float(x.hit.mean()), 4) if len(x) else None,
         "mean_p_market": round(float(x.p_market.mean()), 4) if len(x) else None}
    if len(x) >= 50:
        for nm, rate in [("taker", 0.07), ("maker0", 0.0)]:
            c["roi_" + nm] = round(roi(x, rate), 2); c["ci_" + nm] = boot(x, rate)
        h1, h2 = x[x.date < mid], x[x.date >= mid]
        c["roi_taker_H1"] = round(roi(h1, .07), 2) if len(h1) else None; c["roi_taker_H2"] = round(roi(h2, .07), 2) if len(h2) else None
        c["roi_maker0_H1"] = round(roi(h1, 0), 2) if len(h1) else None; c["roi_maker0_H2"] = round(roi(h2, 0), 2) if len(h2) else None
    cells[k] = c
out = {"source": "research/freebuff_runs/fbq023_nba_2025_26_tail_predictions.parquet", "sides": d.side.value_counts().to_dict(),
       "date_min": str(d.date.min().date()), "date_max": str(d.date.max().date()), "half_split": str(mid.date()), "cells": cells,
       "caveat": "single season 2025-26, price = derived market alt prob (proxy), ZINB predictions produced by FBQ-023; descriptive only"}
json.dump(out, open("research/edge_scout/structural_edges/pillar4_stack_check.json", "w"), indent=1)
print(json.dumps(out, indent=1))
