#!/usr/bin/env python3
"""Holdout eval for 00_FBQ-GB200-011-R2. Run AFTER freeze (r2_scan.py).

Holdout = real_distinct_legs NHL, is_holdout==1, pregame (live != True): 2026-12-28/29.
Scored ONCE on the frozen candidates. Pre-set verdict gates (in frozen_manifest_r2.json):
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
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_r2_work")

legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
hold = legs[(legs.sport == "nhl") & (legs.is_holdout == 1) & (legs.live != True)].copy()
hold["date"] = hold["placed_date"].astype(str)
hold["game"] = hold["game_key"].astype(str)
hold["mp"] = hold["cal_p"].fillna(hold["model_p"])
hold["tie"] = hold["market_ticker"].astype(str)
hold["clean_mkt"] = ~hold["mtype"].isin(["spread", "team_total", "prop_ast", "moneyline"])

manifest = json.load(open(WORK / "frozen_manifest_r2.json"))


def _finish(rows):
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def pool_for(c, df):
    pol = c["policy"]
    if pol == "lead_rank_topk":
        return df[(df["price"] >= c["floor"]) & df["lead_h"].notna()]
    if pol == "price_window_topk":
        return df[(df["price"] >= c["floor"]) & (df["price"] < c["ceiling"])]
    if pol == "model_gap_gate":
        return df[(df["price"] >= c["floor"]) & df["mp"].notna()
                  & ((df["mp"] - df["price"]) >= c["gap"])]
    if pol == "dual_model_floor":
        return df[(df["price"] >= c["floor"]) & df["model_p"].notna() & df["cal_p"].notna()
                  & (df["model_p"] >= c["mf"]) & (df["cal_p"] >= c["mf"])]
    if pol == "payout_window_clean":
        return df[(df["price"] >= c["floor"]) & df["clean_mkt"]]
    if pol == "band_pool_rich":
        return df[(df["price"] >= 0.82) & (df["price"] < 0.90)]
    if pol == "band_lowprice":
        return df[(df["price"] >= 0.82) & (df["price"] < 0.90)]
    if pol == "star_game_cluster":
        cell = c["cell"]
        if cell.startswith("orig_f0"):
            floor = 0.90 if cell == "orig_f090_k4" else 0.80
            return df[df["price"] >= floor]
        if cell.startswith("band_082_090"):
            return df[(df["price"] >= 0.82) & (df["price"] < 0.90)]
        if cell.startswith("payout_window_f085"):
            return df[df["price"] >= 0.85]
        if cell.startswith("proximity_t090"):
            return df[df["price"] >= 0.80]
    return df[df["price"] >= c.get("floor", 0.0)]


def build_tickets(c, pool):
    pol = c["policy"]
    rows = []
    if pol == "lead_rank_topk":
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
    elif pol in ("price_window_topk", "band_pool_rich"):
        k = c["k"]
        R = c.get("R")
        for date, g in pool.groupby("date"):
            g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
                subset=["game"], keep="first")
            if R and len(g2) < R:
                continue
            if len(g2) < k:
                continue
            t = g2.head(k)
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    elif pol == "payout_window_clean":
        lo, hi = [float(x) for x in c["window"].strip("[]").split(",")]
        for date, g in pool.groupby("date"):
            g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
                subset=["game"], keep="first")
            if len(g2) < 2:
                continue
            chosen, prodp = [], 1.0
            for _, r in g2.head(10).iterrows():
                chosen.append(r)
                prodp *= float(np.clip(r["price"], 0.01, 0.999))
                if len(chosen) >= 2 and prodp <= hi:
                    break
            if prodp > hi or prodp < lo or len(chosen) < 2:
                continue
            rows.append({"date": date, "allhit": int(min(int(x["hit"]) for x in chosen)),
                         "prodp": prodp, "legs_used": len(chosen)})
    elif pol == "band_lowprice":
        k = c["k"]
        for date, g in pool.groupby("date"):
            g2 = g.sort_values(["price", "tie"], ascending=[True, True]).drop_duplicates(
                subset=["game"], keep="first")
            if len(g2) < k:
                continue
            t = g2.head(k)
            rows.append({"date": date, "allhit": int(t["hit"].min()),
                         "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(t))})
    elif pol == "star_game_cluster":
        cell = c["cell"]
        if cell.startswith("orig_f0"):
            k = 4
        elif cell.startswith("band_082_090"):
            k = 3 if cell.endswith("k3") else 5
        elif cell.startswith("proximity_t090"):
            k = 3
        else:
            k = None
        if cell.startswith("payout_window_f085"):
            for date, g in pool.groupby("date"):
                g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
                    subset=["game"], keep="first")
                if len(g2) < 2:
                    continue
                chosen, prodp = [], 1.0
                for _, r in g2.head(10).iterrows():
                    chosen.append(r)
                    prodp *= float(np.clip(r["price"], 0.01, 0.999))
                    if len(chosen) >= 2 and prodp <= 0.80:
                        break
                if prodp > 0.80 or prodp < 0.60 or len(chosen) < 2:
                    continue
                rows.append({"date": date, "allhit": int(min(int(x["hit"]) for x in chosen)),
                             "prodp": prodp, "legs_used": len(chosen)})
        elif cell.startswith("proximity_t090"):
            p = pool.copy()
            p["absdiff"] = (p["price"] - 0.90).abs()
            for date, g in p.groupby("date"):
                g2 = g.sort_values(["absdiff", "price", "tie"],
                                   ascending=[True, False, True]).drop_duplicates(
                    subset=["game"], keep="first")
                if len(g2) < k:
                    continue
                t = g2.head(k)
                rows.append({"date": date, "allhit": int(t["hit"].min()),
                             "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                             "legs_used": int(len(t))})
        else:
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
    # verdict gates
    confirmed = (bool(d.get("bh_pass")) and int(d.get("folds_edge_pos") or 0) >= 2
                 and n_t >= 10 and p0_t is not None and p0_t >= d["p_zero_miss"] - 0.05)
    not_conf = ((n_legs >= 8 and leg_edge is not None and leg_edge <= -0.03)
                or (int(d.get("folds_tested") or 0) >= 2 and int(d.get("folds_edge_pos") or 0) <= 1))
    verdict = "CONFIRMED" if confirmed else ("NOT CONFIRMED" if not_conf else "INCONCLUSIVE")
    results.append({"candidate_id": c["candidate_id"], "policy": c["policy"],
                    "params": {k: v for k, v in c.items() if k not in (
                        "candidate_id", "policy", "discovery")},
                    "discovery": d, "holdout": hout, "verdict": verdict})

out = {"lane": "00_FBQ-GB200-011-R2", "n_candidates": len(results),
       "verdict_counts": {v: sum(1 for r in results if r["verdict"] == v)
                          for v in ["CONFIRMED", "NOT CONFIRMED", "INCONCLUSIVE"]},
       "results": results}
json.dump(out, open(WORK / "holdout_r2_scores.json", "w"), indent=1, default=str)
print(json.dumps({"verdict_counts": out["verdict_counts"]}, indent=1))
for r in results:
    h = r["holdout"]
    d = r["discovery"]
    print(r["candidate_id"], "|", r["policy"], r["params"].get("floor"), r["params"].get("ceiling"),
          r["params"].get("k"), r["params"].get("direction"), r["params"].get("window"),
          r["params"].get("cell"),
          "| disc n=", d["n_tickets"], "p0=", d["p_zero_miss"], "payout=", d["median_payout"],
          "| hold legs=", h["n_legs"], "edge=", h["leg_edge"], "tickets=", h["n_tickets"],
          "p0=", h["p_zero_miss"], "|", r["verdict"])
