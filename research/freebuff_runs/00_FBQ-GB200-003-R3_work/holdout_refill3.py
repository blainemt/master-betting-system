#!/usr/bin/env python3
"""GB200-003-R3 C_frontier NBA -- single frozen holdout scoring pass (refill pass 3).

Verifies frozen_candidates.json SHA-256 before reading holdout.
Holdout = real_distinct_legs NBA is_holdout==1 pregame (placed >= 2026-12-28).
Kalshi-universe candidates have no holdout rows in the extract; they are scored
ONLY as a labelled real-leg transfer diagnostic and keep verdict INCONCLUSIVE.
"""
import hashlib
import itertools
import json
import math

import numpy as np
import pandas as pd

from defs_refill3 import (BASE, WORK, apply_filter, build_anchor_fill, build_tickets,
                          build_tickets_tieavg, cluster_p, load_real, pool_for_real,
                          wilson_lo)

RANK_COLS = {
    "price": "price_rank", "mp": "mp_rank", "model_p": "model_p_rank",
    "cal_p": "cal_p_rank", "edge_model": "edge_model_rank", "edge_cal": "edge_cal_rank",
    "n_tickets": "n_tickets_rank", "lead_early": "lead_early_rank",
    "lead_late": "lead_late_rank",
    "rest_high": "rest_high_rank", "l5_min_high": "l5_min_high_rank",
    "start_rate_high": "start_rate_high_rank", "dnp_low": "dnp_low_rank",
    "spread_small": "spread_small_rank", "spread_large": "spread_large_rank",
    "home_first": "home_first_rank", "opp_b2b_first": "opp_b2b_first_rank",
    "conservative": "conservative_rank",
    "quote_early": "quote_early_rank", "quote_late": "quote_late_rank",
}

manifest = json.load(open(WORK / "frozen_manifest_refill3.json"))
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


def _real_transfer_filter(flt):
    """Map Kalshi-only filter names to None or real-leg equivalents for transfer diagnostics."""
    if flt in (None, "none", "props_only", "side_yes", "side_no"):
        return flt
    if flt == "game_only":
        return "game_lines_only"
    return None  # fresh_le30 / fresh_gt60 not defined on real legs


def _real_transfer_rank(rk):
    if rk in ("quote_early", "quote_late"):
        return "price"
    return rk


def pool_and_tickets(c, d):
    is_kalshi = c.get("source") == "kalshi_85_95_universe"
    flt = c.get("filter")
    if is_kalshi:
        flt = _real_transfer_filter(flt)
    if c.get("band"):
        lo, hi = [float(x) for x in str(c["band"]).strip("[]()").split(",")]
        pool = pool_for_real(d, band=(lo, hi), filter_name=flt)
    else:
        pool = pool_for_real(d, floor=c.get("floor"), filter_name=flt)
    pol = c.get("policy", "floor_topk")
    if pol == "floor_topk_tieavg":
        a = build_tickets_tieavg(pool, rank_col="price_rank", k=c.get("k"), date_col="date",
                                 game_col="game", price_col="price", hit_col="hit",
                                 policy="floor_topk", max_per_game=1)
        return pool, a
    if str(pol).startswith("anchor_fill_a"):
        af = float(str(pol).split("_a")[1])
        a = build_anchor_fill(pool, anchor_floor=af, k=c.get("k"), rank_col="price_rank",
                              date_col="date", game_col="game", price_col="price",
                              hit_col="hit", tie_col="tie")
        return pool, a
    rk = _real_transfer_rank(c.get("rank", "price")) if is_kalshi else c.get("rank", "price")
    rc = RANK_COLS[rk]
    a = build_tickets(pool, rank_col=rc, k=c.get("k"), date_col="date", game_col="game",
                      price_col="price", hit_col="hit", tie_col="tie",
                      policy=pol,
                      max_per_game=(2 if c.get("alt") == "max2_per_game" else 1),
                      per_player=(c.get("alt") == "per_player"),
                      per_mtype=(c.get("alt") == "per_mtype"),
                      target=c.get("target"))
    return pool, a


REAL_FILTERS = None


def pool_legs(c, d):
    flt = c.get("filter")
    if c.get("source") == "kalshi_85_95_universe":
        flt = _real_transfer_filter(flt)
    if c.get("band"):
        lo, hi = [float(x) for x in str(c["band"]).strip("[]()").split(",")]
        return pool_for_real(d, band=(lo, hi), filter_name=flt)
    return pool_for_real(d, floor=c.get("floor"), filter_name=flt)


def summarize_tickets(a):
    n = len(a)
    if n == 0:
        return {"n_tickets": 0, "n_dates": 0, "hits": 0, "p_zero_miss": None,
                "mean_implied": None, "median_payout": None, "edge": None,
                "wilson_lo": None, "mean_k": None}
    hits = int(a.allhit.sum()) if float(a.allhit.max()) <= 1.0 and \
        float(a.allhit.min()) in (0.0, 1.0) else int(round(float(a.allhit.sum())))
    p0 = float(a.allhit.mean())
    implied = float(a.prodp.mean())
    mean_k = round(float(a.k_used.mean()), 3) if "k_used" in a.columns else None
    return {
        "n_tickets": int(n), "n_dates": int(a.date.nunique()), "hits": hits,
        "p_zero_miss": round(p0, 4), "mean_implied": round(implied, 4),
        "median_payout": round(float((1.0 / a.prodp).median()), 3),
        "edge": round(p0 - implied, 4), "wilson_lo": wilson_lo(int(round(p0 * n)), n),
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
    d = hold
    try:
        pool, a = pool_and_tickets(c, d)
        build_err = None
    except Exception as e:  # noqa
        pool, a = None, None
        build_err = str(e)
    if build_err is not None:
        results.append({"candidate_bucket": c["candidate_bucket"],
                        "family": c.get("family"), "source": c["source"],
                        "verdict": "INCONCLUSIVE",
                        "verdict_reason": f"build error on holdout: {build_err}"})
        continue
    slate_s = summarize_tickets(a)
    pol = c.get("policy", "floor_topk")
    if pol in ("floor_topk", "band_topk") and c.get("k") is not None:
        _rk = c.get("rank", "price")
        if is_kalshi:
            _rk = _real_transfer_rank(_rk)
        combos = score_combos(pool, c["k"], RANK_COLS[_rk])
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
        elif combo_s["n_tickets"] >= 10 and combo_s["p_zero_miss"] is not None \
                and combo_s["p_zero_miss"] < 0.5 * disc_p0:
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

# Holdout leg-level price-band calibration (reference, single scoring pass)
band_cols = [(0.80, 0.82), (0.82, 0.85), (0.85, 0.88), (0.88, 0.90), (0.90, 0.92),
             (0.92, 0.94), (0.94, 0.96), (0.96, 0.98), (0.98, 1.001)]
hold_band_table = []
h2 = hold.copy()
h2["edge_leg"] = h2.hit - h2.price
for lo, hi in band_cols:
    x = h2[(h2.price >= lo) & (h2.price < hi)]
    if len(x):
        hold_band_table.append({
            "source": "real_pregame_holdout", "band": f"[{lo:.2f},{hi:.2f})",
            "n": int(len(x)), "hit": round(float(x.hit.mean()), 4),
            "price": round(float(x.price.mean()), 4),
            "edge": round(float(x.edge_leg.mean()), 5),
            "games": int(x.game.nunique())})

out = {
    "frozen_candidates": len(cands),
    "candidates_sha256": sha,
    "holdout_rows_nba_all": int(len(hold_all)),
    "holdout_rows_nba_pregame": int(len(hold)),
    "holdout_dates": sorted(hold.date.unique().tolist()),
    "holdout_games": int(hold.game.nunique()),
    "holdout_band_table": hold_band_table,
    "results": results,
}
with open(WORK / "holdout_eval_refill3.json", "w") as f:
    json.dump(out, f, indent=1, default=str)

print("holdout dates", out["holdout_dates"], "games", out["holdout_games"])
for r in results:
    if "hold_slate" not in r:
        print(r["candidate_bucket"], "|", r["verdict"], "|", r.get("verdict_reason"))
        continue
    print(f"{r['candidate_bucket']} | disc p0={r['disc']['p_zero_miss']} implied={r['disc']['mean_implied']} "
          f"payout={r['disc']['median_payout']} | hold slate n={r['hold_slate']['n_tickets']} "
          f"p0={r['hold_slate']['p_zero_miss']} | combo n={r['hold_combo']['n_tickets']} "
          f"p0={r['hold_combo']['p_zero_miss']} | leg n={r['hold_leg']['n_legs']} "
          f"hit={r['hold_leg']['hit']} price={r['hold_leg']['price']} edge={r['hold_leg']['edge']} | "
          f"{r['verdict']} ({r['verdict_reason']})")
print("--- holdout band table ---")
for b in hold_band_table:
    print(b)
