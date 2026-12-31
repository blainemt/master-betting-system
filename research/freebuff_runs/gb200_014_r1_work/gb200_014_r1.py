#!/usr/bin/env python3
"""GB200-014 refill pass 1 — NHL sub-markets (real_ticket legs only, NHL never pooled).

Red-team: recompute published GB200-014 discovery cells from source parquet and
verify the holdout cut. New variants: cells NOT in the GB200-014 413-variant
ledger (prop_goal side=no/yes flagged by agent37 T5 but never scored on the
Dec 28-29 holdout; moneyline and alt_spread never tested as real-leg rules;
cal_p-gap edge; late pregame; rested teams; opponent-b2b fade).
All output small summaries only. Read-only.
"""
import json
import math
import os
import sys
from datetime import date

import numpy as np
import pandas as pd
from scipy.stats import norm

SRC = "/workspace/master-betting/research/gb200_zero_miss/inputs/real_distinct_legs.parquet"
OUT = "/workspace/master-betting/research/freebuff_runs/gb200_014_r1_work/results.json"
HOLDOUT_CUT = "2026-12-28"
FOLD1_END = "2026-11-21"
FOLD2_END = "2026-12-08"
PRICE_LO, PRICE_HI = 0.80, 0.95


def cr(x, g):
    """Cluster-robust score test of mean(hit-price)==0, clustered by game."""
    u = x.groupby(g).sum()
    denom = math.sqrt(float((u ** 2).sum()))
    if denom <= 0:
        return 0.0, 1.0
    z = float(u.sum()) / denom
    return z, float(2 * norm.sf(abs(z)))


def cell(df, mask, name):
    sub = df[mask]
    n = len(sub)
    if n == 0:
        return {"rule": name, "n": 0, "hits": 0, "hit": None, "price": None,
                "edge": None, "z": None, "p": None, "games": 0, "dates": []}
    x = sub["hit"].astype(float) - sub["price"].astype(float)
    z, p = cr(x, sub["game_key"])
    return {
        "rule": name,
        "n": int(n),
        "hits": int(sub["hit"].sum()),
        "hit": round(float(sub["hit"].mean()), 4),
        "price": round(float(sub["price"].mean()), 4),
        "edge": round(float(x.mean()), 4),
        "z": round(z, 3),
        "p": round(p, 4),
        "games": int(sub["game_key"].nunique()),
        "dates": sorted(sub["placed_date"].unique().tolist()),
    }


def folds(df, mask):
    sub = df[mask]
    if len(sub) == 0:
        return {"folds_tested": 0, "folds_same_sign": 0, "fold_stable": False,
                "fold_edges": [], "fold_n": []}
    out = {"fold_n": [], "fold_edges": [], "folds_tested": 0, "folds_same_sign": 0}
    out2 = []
    signs = []
    for lo, hi in [(None, FOLD1_END), (FOLD1_END, FOLD2_END), (FOLD2_END, None)]:
        mm = pd.Series(True, index=sub.index)
        if lo is not None:
            mm &= sub["placed_date"] > lo
        if hi is not None:
            mm &= sub["placed_date"] <= hi
        sg = sub[mm]
        if len(sg) < 8 or sg["game_key"].nunique() < 3:
            out2.append((len(sg), None, sg["game_key"].nunique()))
            continue
        x = sg["hit"].astype(float) - sg["price"].astype(float)
        out2.append((len(sg), round(float(x.mean()), 4), int(sg["game_key"].nunique())))
        signs.append(float(x.mean()) > 0)
    out["fold_rows"] = out2
    valid = [s for s in signs]
    out["folds_tested"] = len(valid)
    out["folds_same_sign"] = int(len(valid) >= 2 and len(set(signs)) <= 1) if valid else 0
    out["fold_stable"] = out["folds_same_sign"] == 1
    return out


def holdout_score(df, mask):
    sub = df[mask & (df["is_holdout"] == 1)]
    if len(sub) == 0:
        return {"n": 0, "hits": 0, "hit": None, "price": None, "edge": None,
                "z": None, "p": None, "games": 0}
    x = sub["hit"].astype(float) - sub["price"].astype(float)
    z, p = cr(x, sub["game_key"])
    return {"n": int(len(sub)), "hits": int(sub["hit"].sum()),
            "hit": round(float(sub["hit"].mean()), 4),
            "price": round(float(sub["price"].mean()), 4),
            "edge": round(float(x.mean()), 4), "z": round(z, 3), "p": round(p, 4),
            "games": int(sub["game_key"].nunique())}


def verdict(disc, ho, fstable, bh_pass):
    if disc["n"] < 10:
        return "INCONCLUSIVE (discovery n<10)"
    ho_ok = ho["n"] >= 10 and ho["games"] >= 5
    same_sign = (disc["edge"] is not None and ho["edge"] is not None and
                 ((disc["edge"] > 0) == (ho["edge"] > 0)))
    if ho_ok and fstable and bh_pass and same_sign and ho["p"] is not None and ho["p"] <= 0.10:
        return "CONFIRMED"
    if ho_ok:
        if not (fstable and bh_pass) or not same_sign:
            return "NOT CONFIRMED"
        return "INCONCLUSIVE (holdout p>0.10)"
    return "INCONCLUSIVE (holdout n<10 or <5 games)"


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    df = pd.read_parquet(SRC)
    df = df[df["sport"] == "nhl"].copy()
    df["placed_date"] = df["placed_date"].astype(str)
    df["price"] = df["price"].astype(float)
    band = (df["price"] >= PRICE_LO) & (df["price"] <= PRICE_HI)
    nhl = df[band].copy()
    print("NHL band rows:", len(nhl), "games:", nhl["game_key"].nunique(),
          "dates:", nhl["placed_date"].min(), "->", nhl["placed_date"].max())

    # --- holdout cut verification ---
    ho = nhl[nhl["is_holdout"] == 1]
    disc = nhl[nhl["is_holdout"] == 0]
    cut_ok = ((ho["placed_date"] >= HOLDOUT_CUT).all() and
              (disc["placed_date"] < HOLDOUT_CUT).all())
    print("holdout cut is_holdout==1 <=> placed_date>=2026-12-28:", cut_ok,
          "| discovery n=", len(disc), "holdout n=", len(ho),
          "| disc dates:", disc["placed_date"].min(), "->", disc["placed_date"].max(),
          "| ho dates:", sorted(ho["placed_date"].unique()))

    # --- red team: recompute published GB200-014 cells ---
    published = [
        ("mtype=prop_pts", "mtype == 'prop_pts'"),
        ("mtype=prop_goal", "mtype == 'prop_goal'"),
        ("mtype=prop_ast", "mtype == 'prop_ast'"),
        ("mtype=spread", "mtype == 'spread'"),
        ("mtype=total", "mtype == 'total'"),
        ("obscure=obscure", "mtype.isin(['prop_ast','prop_goal','team_total','spread','moneyline'])"),
        ("obscure=main", "mtype == 'prop_pts'"),
        ("price_b=0.92-0.95", "price > 0.92"),
        ("price_b=0.80-0.83", "price < 0.83"),
        ("lead_b=8h+", "lead_h >= 8"),
        ("lead_b=live", "lead_h < 0"),
        ("gap_b=0.05+", "(cal_p - price) >= 0.05"),
        ("price_b=0.89-0.92 & opp_b2b_s=opp_rested", "(price > 0.89) & (price <= 0.92) & (opp_b2b == True)"),
        ("price_b=0.89-0.92 & side=no", "(price > 0.89) & (price <= 0.92) & (side == 'no')"),
    ]
    redteam = []
    for name, expr in published:
        try:
            mask = nhl.eval(expr)
        except Exception as e:
            redteam.append({"rule": name, "error": str(e)})
            continue
        r = cell(nhl, mask, name)
        redteam.append(r)

    # --- new variants (not in the 413-variant ledger) ---
    new = [
        ("prop_goal & side=no", "(mtype == 'prop_goal') & (side == 'no')"),
        ("prop_goal & side=yes", "(mtype == 'prop_goal') & (side == 'yes')"),
        ("moneyline & band .80-.95", "(mtype == 'moneyline')"),
        ("mtype2=alt_spread & band .80-.95", "(mtype2 == 'alt_spread')"),
        ("price .89-.92 & cal_p - price >= .03", "(price > 0.89) & (price <= 0.92) & cal_p.notna() & ((cal_p - price) >= 0.03)"),
        ("lead_h 0-1h & price .90-.95", "(lead_h >= 0) & (lead_h <= 1) & (price > 0.90) & (price <= 0.95)"),
        ("rest_days >= 3 & price .90-.95", "(rest_days >= 3) & (price > 0.90) & (price <= 0.95)"),
        ("opp_b2b & side=no & price .89-.95", "(opp_b2b == True) & (side == 'no') & (price > 0.89) & (price <= 0.95)"),
    ]
    new_results = []
    for name, expr in new:
        mask = nhl.eval(expr)
        d = cell(nhl, mask & (nhl["is_holdout"] == 0), name)
        d["folds"] = folds(nhl, mask & (nhl["is_holdout"] == 0))
        h = holdout_score(nhl, mask)
        new_results.append({"rule": name, "discovery": d, "holdout": h,
                            "verdict": verdict(d, h, d["folds"]["fold_stable"], False)})

    # BH q=0.10 across the 8 new variants (discovery p-values)
    pv = sorted([(r["discovery"]["p"], i) for i, r in enumerate(new_results)
                 if r["discovery"]["p"] is not None])
    bh = [False] * len(new_results)
    m = len(pv)
    for rank, (p, i) in enumerate(pv, start=1):
        if p <= (rank / m) * 0.10:
            bh[i] = True
    for i, r in enumerate(new_results):
        r["discovery"]["bh_q10_new_family"] = bh[i]
        r["discovery"]["bonferroni_new_family"] = (r["discovery"]["p"] is not None and
                                                   r["discovery"]["p"] <= 0.05 / m)
        r["verdict"] = verdict(r["discovery"], r["holdout"],
                               r["discovery"]["folds"]["fold_stable"],
                               bh[i] or r["discovery"]["bonferroni_new_family"])

    summary = {
        "lane": "GB200-014-R1", "sport": "nhl", "universe": "real_distinct_legs NHL price .80-.95",
        "discovery_n": len(disc), "holdout_n": len(ho),
        "holdout_cut_verified": bool(cut_ok),
        "redteam": redteam,
        "new_variants": new_results,
        "new_variant_count": len(new_results),
        "confirmed_count": sum(1 for r in new_results if r["verdict"].startswith("CONFIRMED")),
    }
    with open(OUT, "w") as f:
        json.dump(summary, f, indent=1, default=str)
    print(json.dumps({"redteam": [(r.get("rule"), r.get("n"), r.get("hit"), r.get("price"),
                                    round(r.get("edge", 0) or 0, 4), r.get("p")) for r in redteam],
                      "new": [(r["rule"], r["discovery"]["n"], r["discovery"]["hit"],
                               r["discovery"]["price"], r["discovery"]["edge"], r["discovery"]["p"],
                               r["holdout"]["n"], r["holdout"]["hit"], r["verdict"])
                              for r in new_results]}, indent=1))


if __name__ == "__main__":
    main()
