#!/usr/bin/env python3
"""Holdout eval for 00_FBQ-GB200-011-R3. Run AFTER freeze (r3_scan.py).

Holdout = real_distinct_legs NHL, is_holdout==1, pregame (live != True): 2026-12-28/29.
Scored ONCE on the frozen candidates. Pre-set verdict gates (in frozen_manifest_r3.json):
  CONFIRMED     : bh_pass in own family AND folds_edge_pos >= 2 (folds_tested >= 2)
                  AND holdout n_tickets >= 10 AND holdout P0 >= discovery P0 - 0.05
  NOT CONFIRMED : (holdout leg-pool edge <= -0.03 AND holdout n_legs >= 8) OR
                  (folds_edge_pos <= 1 AND folds_tested >= 2)
  INCONCLUSIVE  : otherwise (incl. all holdout n_tickets < 10)
No tuning on holdout; no re-freeze.
"""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_r3_work")

legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
hold = legs[(legs.sport == "nhl") & (legs.is_holdout == 1) & (legs.live != True)].copy()
hold["date"] = hold["placed_date"].astype(str)
hold["game"] = hold["game_key"].astype(str)
hold["mp"] = hold["cal_p"].fillna(hold["model_p"])
hold["tie"] = hold["market_ticker"].astype(str)
hold["clean_mkt"] = ~hold["mtype"].isin(["spread", "team_total", "prop_ast", "moneyline"])
hold["b2b_f"] = hold["b2b"].fillna(False).astype(bool)
hold["opp_b2b_f"] = hold["opp_b2b"].fillna(False).astype(bool)
hold["b2b_either"] = hold["b2b_f"] | hold["opp_b2b_f"]
hold["b2b_both"] = hold["b2b_f"] & hold["opp_b2b_f"]

manifest = json.load(open(WORK / "frozen_manifest_r3.json"))


def _finish(rows):
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def pool_for(c, df):
    pol = c["policy"]
    if pol == "adaptive_band":
        p = df[(df["price"] >= c["floor"]) & (df["price"] < c["ceiling"])]
        if c.get("gate") == "clean_mkt":
            p = p[p["clean_mkt"]]
        return p
    if pol == "band_lead_rank":
        return df[(df["price"] >= c["floor"]) & (df["price"] < c["ceiling"])
                  & df["lead_h"].notna()]
    if pol == "slate_size_gate":
        return df[df["price"] >= c["floor"]]
    if pol == "side_gate":
        return df[(df["price"] >= c["floor"]) & (df["side"] == c["side"])]
    if pol == "slate_quality_gate":
        return df[df["price"] >= c["floor"]]
    if pol == "b2b_combo":
        col = "b2b_both" if c.get("gate") == "both" else "b2b_either"
        return df[(df["price"] >= c["floor"]) & df[col]]
    if pol == "band_b2b":
        return df[(df["price"] >= 0.82) & (df["price"] < 0.90) & df["b2b_either"]]
    return df[df["price"] >= c.get("floor", 0.0)]


def build_tickets(c, pool):
    pol = c["policy"]
    rows = []
    if pol == "adaptive_band":
        target = c["target"]
        for date, g in pool.groupby("date"):
            g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
                subset=["game"], keep="first")
            if len(g2) < 2:
                continue
            chosen, prodp = [], 1.0
            for _, r in g2.head(10).iterrows():
                chosen.append(r)
                prodp *= float(np.clip(r["price"], 0.01, 0.999))
                if len(chosen) >= 2 and prodp <= target:
                    break
            if prodp > target or len(chosen) < 2:
                continue
            rows.append({"date": date, "allhit": int(min(int(x["hit"]) for x in chosen)),
                         "prodp": prodp, "legs_used": len(chosen)})
    elif pol == "band_lead_rank":
        asc = c["direction"] == "latest_first"
        for date, g in pool.groupby("date"):
            g2 = g.sort_values(["lead_h", "tie"], ascending=[asc, True]).drop_duplicates(
                subset=["game"], keep="first")
            if len(g2) < c["k"]:
                continue
            t = g2.head(c["k"])
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    elif pol == "slate_size_gate":
        G = c["min_games"]
        k = c["k"]
        for date, g in pool.groupby("date"):
            g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
                subset=["game"], keep="first")
            if g2["game"].nunique() < G or len(g2) < k:
                continue
            t = g2.head(k)
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    elif pol == "side_gate":
        k = c["k"]
        for date, g in pool.groupby("date"):
            g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
                subset=["game"], keep="first")
            if len(g2) < k:
                continue
            t = g2.head(k)
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    elif pol == "slate_quality_gate":
        q = c["q"]
        k = c["k"]
        for date, g in pool.groupby("date"):
            g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
                subset=["game"], keep="first")
            if len(g2) < k:
                continue
            t = g2.head(k)
            if float(t["price"].min()) < q:
                continue
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    elif pol in ("b2b_combo", "band_b2b"):
        k = c["k"]
        for date, g in pool.groupby("date"):
            g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
                subset=["game"], keep="first")
            if len(g2) < k:
                continue
            t = g2.head(k)
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    return _finish(rows)


results = []
for c in manifest["candidates"]:
    pool = pool_for(c, hold)
    n_legs = len(pool)
    leg_hit = float(pool["hit"].mean()) if n_legs else None
    leg_price = float(pool["price"].mean()) if n_legs else None
    leg_edge = (leg_hit - leg_price) if n_legs else None
    t = build_tickets(c, pool)
    n_t = len(t)
    h_t = int(t["allhit"].sum()) if n_t else 0
    p0_t = (h_t / n_t) if n_t else None
    imp_t = float(t["prodp"].mean()) if n_t else None
    d = c["discovery"]
    hout = {
        "n_legs": int(n_legs), "leg_hit": round(leg_hit, 4) if leg_hit is not None else None,
        "leg_mean_price": round(leg_price, 4) if leg_price is not None else None,
        "leg_edge": round(leg_edge, 4) if leg_edge is not None else None,
        "n_tickets": int(n_t), "hits": int(h_t),
        "p_zero_miss": round(p0_t, 4) if p0_t is not None else None,
        "mean_implied": round(imp_t, 4) if imp_t is not None else None,
        "median_payout": round(float(np.median(1.0 / t["prodp"].values)), 4) if n_t else None,
        "dates_with_tickets": sorted(t["date"].unique().tolist()) if n_t else [],
    }
    confirmed = (bool(d.get("bh_pass")) and int(d.get("folds_edge_pos") or 0) >= 2
                 and n_t >= 10 and p0_t is not None and p0_t >= d["p_zero_miss"] - 0.05)
    not_conf = ((n_legs >= 8 and leg_edge is not None and leg_edge <= -0.03)
                or (int(d.get("folds_tested") or 0) >= 2 and int(d.get("folds_edge_pos") or 0) <= 1))
    verdict = "CONFIRMED" if confirmed else ("NOT CONFIRMED" if not_conf else "INCONCLUSIVE")
    results.append({"candidate_id": c["candidate_id"], "policy": c["policy"],
                    "params": {k: v for k, v in c.items() if k not in (
                        "candidate_id", "policy", "discovery")},
                    "discovery": d, "holdout": hout, "verdict": verdict})

out = {"lane": "00_FBQ-GB200-011-R3", "n_candidates": len(results),
       "verdict_counts": {v: sum(1 for r in results if r["verdict"] == v)
                          for v in ["CONFIRMED", "NOT CONFIRMED", "INCONCLUSIVE"]},
       "results": results}
json.dump(out, open(WORK / "holdout_r3_scores.json", "w"), indent=1, default=str)
print(json.dumps({"verdict_counts": out["verdict_counts"]}, indent=1))
for r in results:
    h = r["holdout"]
    d = r["discovery"]
    p = r["params"]
    print(r["candidate_id"], "|", r["policy"], p.get("floor"), p.get("ceiling"), p.get("k"),
          p.get("direction"), p.get("target"), p.get("gate"), p.get("q"), p.get("min_games"),
          p.get("side"),
          "| disc n=", d["n_tickets"], "p0=", d["p_zero_miss"], "payout=", d["median_payout"],
          "| hold legs=", h["n_legs"], "edge=", h["leg_edge"], "tickets=", h["n_tickets"],
          "p0=", h["p_zero_miss"], "|", r["verdict"])
