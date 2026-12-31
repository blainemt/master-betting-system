#!/usr/bin/env python3
"""GB200-003-R2 C_frontier NBA -- single frozen holdout scoring pass (refill pass 2).

Verifies frozen_candidates.json SHA-256 before reading holdout.
Holdout = real_distinct_legs NBA is_holdout==1 pregame (placed >= 2026-12-28).
Kalshi-universe candidates have no holdout rows in the extract; they are scored
ONLY as a labelled real-leg transfer diagnostic and keep verdict INCONCLUSIVE.
"""
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, norm

from defs_refill2 import (BASE, WORK, apply_filter, build_tickets, cluster_p, fold_of,
                          load_real, pool_for_real, wilson_lo)

RANK_COLS = {
    "price": "price_rank", "mp": "mp_rank", "model_p": "model_p_rank",
    "cal_p": "cal_p_rank", "edge_model": "edge_model_rank", "edge_cal": "edge_cal_rank",
    "n_tickets": "n_tickets_rank", "lead_early": "lead_early_rank",
    "lead_late": "lead_late_rank",
}

manifest = json.load(open(WORK / "frozen_manifest_refill2.json"))
cand_bytes = (WORK / "frozen_candidates.json").read_bytes()
sha = hashlib.sha256(cand_bytes).hexdigest()
assert sha == manifest["candidates_sha256"], "frozen candidates SHA mismatch"
cands = json.loads(cand_bytes)
print("frozen candidates verified:", len(cands), "sha", sha[:12])

hold_all = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
hold_all = hold_all[(hold_all.sport == "nba") & (hold_all.is_holdout == 1)].copy()
hold = load_real("holdout")
print("holdout nba rows all=", len(hold_all), "pregame=", len(hold),
      "dates=", sorted(hold.date.unique().tolist()), "games=", hold.game.nunique())


def pool_and_tickets(c, d):
    pool = pool_for_real(d, floor=c.get("floor"), band=None, filter_name=c.get("filter"))
    if c.get("band"):
        lo, hi = [float(x) for x in str(c["band"]).strip("[]()").split(",")]
        pool = pool_for_real(d, band=(lo, hi), filter_name=c.get("filter"))
    rc = RANK_COLS[c.get("rank", "price")]
    a = build_tickets(pool, rank_col=rc, k=c.get("k"), date_col="date", game_col="game",
                      price_col="price", hit_col="hit", tie_col="tie",
                      policy=c.get("policy", "floor_topk"),
                      max_per_game=(2 if c.get("alt") == "max2_per_game" else 1),
                      per_player=(c.get("alt") == "per_player"),
                      per_mtype=(c.get("alt") == "per_mtype"),
                      target=c.get("target"))
    return pool, a


def pool_legs(c, d):
    if c.get("band"):
        lo, hi = [float(x) for x in str(c["band"]).strip("[]()").split(",")]
        return pool_for_real(d, band=(lo, hi), filter_name=c.get("filter"))
    return pool_for_real(d, floor=c.get("floor"), filter_name=c.get("filter"))


def summarize_tickets(a):
    n = len(a)
    if n == 0:
        return {"n_tickets": 0, "n_dates": 0, "hits": 0, "p_zero_miss": None,
                "mean_implied": None, "median_payout": None, "edge": None,
                "wilson_lo": None, "mean_k": None}
    hits = int(a.allhit.sum())
    p0 = hits / n
    implied = float(a.prodp.mean())
    mean_k = round(float(a.k_used.mean()), 3) if "k_used" in a.columns else None
    return {
        "n_tickets": int(n), "n_dates": int(a.date.nunique()), "hits": hits,
        "p_zero_miss": round(p0, 4), "mean_implied": round(implied, 4),
        "median_payout": round(float((1.0 / a.prodp).median()), 3),
        "edge": round(p0 - implied, 4), "wilson_lo": wilson_lo(hits, n),
        "mean_k": mean_k,
    }


def score_combos(pool, k, rank_col):
    rows = []
    for date, g in pool.groupby("date"):
        s = g.assign(_rk=g[rank_col].astype(float)).sort_values(
            ["_rk", "price", "tie"], ascending=[False, False, True], kind="mergesort")
        tg = s.drop_duplicates("game")
        games = list(tg.index)
        if len(games) < int(k):
            continue
        for comb in itertools.combinations(games, int(k)):
            t = tg.loc[list(comb)]
            rows.append({"date": date, "allhit": int(t.hit.min()),
                         "prodp": float(np.prod(t.price.clip(0.01, 0.999)))})
    if not rows:
        return pd.DataFrame(columns=["date", "allhit", "prodp"])
    return pd.DataFrame(rows)


results = []
for c in cands:
    is_kalshi = c.get("source") == "kalshi_85_95_universe"
    d = hold  # transfer diagnostic for kalshi candidates
    pool, a = pool_and_tickets(c, d)
    slate_s = summarize_tickets(a)
    rank_col = RANK_COLS[c.get("rank", "price")]
    if c.get("policy") in ("floor_topk", "band_topk") and c.get("k") is not None:
        combos = score_combos(pool, c["k"], rank_col)
        combo_s = summarize_tickets(combos)
    else:
        combo_s = {"n_tickets": 0, "n_dates": 0, "hits": 0, "p_zero_miss": None,
                   "mean_implied": None, "median_payout": None, "edge": None,
                   "wilson_lo": None, "mean_k": None}
    pl = pool_legs(c, d).copy()
    pl["edge_leg"] = pl.hit.astype(float) - pl.price.astype(float)
    leg_n = int(len(pl))
    if leg_n:
        leg_stats = {
            "n_legs": leg_n, "hits": int(pl.hit.sum()), "hit": round(float(pl.hit.mean()), 4),
            "price": round(float(pl.price.mean()), 4),
            "edge": round(float(pl.edge_leg.mean()), 4),
            "n_games": int(pl.game.nunique()), "n_dates": int(pl.date.nunique()),
            "p_edge_game": cluster_p(pl, "game", "edge_leg"),
        }
    else:
        leg_stats = {"n_legs": 0, "hits": 0, "hit": None, "price": None, "edge": None,
                     "n_games": 0, "n_dates": 0, "p_edge_game": None}

    disc_p0 = float(c["p_zero_miss"])
    q = c.get("q_bh_edge")
    folds_ok = (c.get("folds_edge_pos") == c.get("folds_tested")) and c.get("folds_tested", 0) >= 2
    leg_edge = leg_stats["edge"]
    if is_kalshi:
        verdict = "INCONCLUSIVE"
        reason = "kalshi universe has no holdout rows; real-leg transfer diagnostic only"
        if leg_n >= 20 and leg_edge is not None and leg_edge < -0.03:
            reason += f" (transfer leg edge {leg_edge:+.3f})"
    elif (q is not None and q <= 0.10 and folds_ok and leg_edge is not None and leg_edge >= 0
          and slate_s["n_tickets"] >= 10 and slate_s["p_zero_miss"] is not None
          and slate_s["p_zero_miss"] >= disc_p0 - 0.05):
        verdict = "CONFIRMED"
        reason = "all pre-set gates passed"
    elif ((leg_n >= 20 and leg_edge is not None and leg_edge < -0.03)
          or (combo_s["n_tickets"] >= 10 and combo_s["p_zero_miss"] is not None
              and combo_s["p_zero_miss"] < 0.5 * disc_p0)
          or (slate_s["n_tickets"] >= 1 and slate_s["p_zero_miss"] == 0 and disc_p0 >= 0.5)):
        verdict = "NOT CONFIRMED"
        if leg_n >= 20 and leg_edge is not None and leg_edge < -0.03:
            reason = f"holdout leg-level edge {leg_edge:+.3f} (< -0.03)"
        elif combo_s["n_tickets"] >= 10 and combo_s["p_zero_miss"] is not None and combo_s["p_zero_miss"] < 0.5 * disc_p0:
            reason = f"holdout combo P0 {combo_s['p_zero_miss']:.3f} < 0.5*discovery {disc_p0:.3f}"
        else:
            reason = "holdout independent-slate ticket(s) all missed"
    else:
        verdict = "INCONCLUSIVE"
        if leg_edge is not None and leg_edge >= 0 and slate_s["n_tickets"] < 10:
            reason = f"holdout has only {slate_s['n_dates']} slates ({slate_s['n_tickets']} independent ticket(s)); n<10"
        elif leg_edge is not None and leg_edge < 0:
            reason = f"holdout leg-level edge {leg_edge:+.3f} with n_legs={leg_n}; small sample, not conclusive"
        else:
            reason = "holdout n too small / mixed"

    results.append({
        "candidate_bucket": c["candidate_bucket"], "family": c.get("family"),
        "source": c["source"], "policy": c["policy"], "rank": c["rank"],
        "floor": c.get("floor"), "band": c.get("band"), "k": c.get("k"),
        "filter": c.get("filter"), "target": c.get("target"), "alt": c.get("alt"),
        "transfer_only": bool(is_kalshi),
        "disc": {kk: c.get(kk) for kk in
                 ["n_tickets", "n_dates", "hits", "p_zero_miss", "wilson_lo", "mean_implied",
                  "median_payout", "edge", "folds_tested", "folds_edge_pos", "min_fold_p0",
                  "p_cons", "q_bh_edge", "bh_q10_edge", "bonf_edge", "q_bh_cumulative"]},
        "hold_slate": slate_s, "hold_combo": combo_s, "hold_leg": leg_stats,
        "verdict": verdict, "verdict_reason": reason,
    })

out = {
    "frozen_candidates": len(cands),
    "candidates_sha256": sha,
    "holdout_rows_nba_all": int(len(hold_all)),
    "holdout_rows_nba_pregame": int(len(hold)),
    "holdout_dates": sorted(hold.date.unique().tolist()),
    "holdout_games": int(hold.game.nunique()),
    "results": results,
}
with open(WORK / "holdout_eval_refill2.json", "w") as f:
    json.dump(out, f, indent=1, default=str)

print("holdout dates", out["holdout_dates"], "games", out["holdout_games"])
for r in results:
    print(f"{r['candidate_bucket']} | disc p0={r['disc']['p_zero_miss']} implied={r['disc']['mean_implied']} "
          f"payout={r['disc']['median_payout']} | hold slate n={r['hold_slate']['n_tickets']} "
          f"p0={r['hold_slate']['p_zero_miss']} | combo n={r['hold_combo']['n_tickets']} "
          f"p0={r['hold_combo']['p_zero_miss']} | leg n={r['hold_leg']['n_legs']} "
          f"hit={r['hold_leg']['hit']} price={r['hold_leg']['price']} edge={r['hold_leg']['edge']} | "
          f"{r['verdict']} ({r['verdict_reason']})")
