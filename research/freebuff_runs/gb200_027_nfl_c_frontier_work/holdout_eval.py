#!/usr/bin/env python3
"""GB200-027 C_frontier NFL -- single frozen holdout scoring pass.

Reads frozen_manifest.json + real_distinct_legs NFL is_holdout==1 only once.
Reports (a) per-slate top-k tickets, (b) all game-combination tickets on holdout
slates (overlapping, date-clustered), (c) leg-level floor/band check.
"""
import itertools, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm, binomtest

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_027_nfl_c_frontier_work")
FROZEN = json.load(open(WORK / "frozen_manifest.json"))
CANDS = json.load(open(WORK / "candidates_discovery.json"))


def wilson_lo(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round((c - m) / d, 5)


def cluster_p(df, cluster="game_key"):
    """One-sided game-cluster SE z-test of mean(hit-price) <= 0."""
    if len(df) == 0:
        return None
    g = df.groupby(cluster).agg(y=("edge_leg", "sum"), n=("edge_leg", "size")).reset_index()
    y = g.y.values.astype(float)
    n = g.n.values.astype(float)
    if len(g) < 2 or n.sum() == 0:
        return None
    ratio = y.sum() / n.sum()
    resid = y - ratio * n
    var = (resid ** 2).sum() * len(g) / max(len(g) - 1, 1) / (n.sum() ** 2)
    se = math.sqrt(max(var, 1e-18))
    if se == 0:
        return 1.0 if ratio <= 0 else 0.0
    z = ratio / se
    return round(float(1 - norm.cdf(z)), 6)


def pool_for(c, hold):
    if c.get("policy") == "floor_topk":
        return hold[hold.price >= float(c["floor"])]
    lo, hi = [float(x) for x in c["band"].strip("[]()").split(",")]
    return hold[(hold.price >= lo) & (hold.price < hi)]


def score_ticket_set(pool, k, date_col="placed_date", game_col="game_key"):
    """Per-slate top-k ticket (independent slates)."""
    rows = []
    for date, g in pool.groupby(date_col):
        g = g.sort_values("price", ascending=False).drop_duplicates(game_col)
        if len(g) < k:
            continue
        t = g.head(k)
        rows.append({"date": date, "allhit": int(t.hit.min()),
                     "implied": float(np.prod(t.price.clip(0.01, 0.999)))})
    return pd.DataFrame(rows, columns=["date", "allhit", "implied"])


def score_combos(pool, k):
    """All k-game combinations per holdout slate, top-priced leg per game."""
    rows = []
    for date, g in pool.groupby("placed_date"):
        tg = g.sort_values("price", ascending=False).drop_duplicates("game_key")
        games = list(tg.index)
        if len(games) < k:
            continue
        for comb in itertools.combinations(games, k):
            t = tg.loc[list(comb)]
            rows.append({"date": date, "allhit": int(t.hit.min()),
                         "implied": float(np.prod(t.price.clip(0.01, 0.999)))})
    return pd.DataFrame(rows, columns=["date", "allhit", "implied"])


def summarize_tickets(a):
    n = len(a)
    if n == 0:
        return {"n_tickets": 0, "n_dates": 0, "hits": 0, "p_zero_miss": None,
                "mean_implied": None, "median_payout": None, "edge": None, "wilson_lo": None}
    hits = int(a.allhit.sum())
    p0 = hits / n
    implied = float(a.implied.mean())
    return {
        "n_tickets": int(n), "n_dates": int(a.date.nunique()), "hits": hits,
        "p_zero_miss": round(p0, 4), "mean_implied": round(implied, 4),
        "median_payout": round(float((1.0 / a.implied).median()), 3),
        "edge": round(p0 - implied, 4), "wilson_lo": wilson_lo(hits, n),
    }


legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
hold_all = legs[(legs.sport == "nfl") & (legs.is_holdout == 1)].copy()
hold = hold_all[(hold_all.live != True) & (hold_all.placed_date >= "2026-12-28")].copy()
hold["edge_leg"] = hold.hit.astype(float) - hold.price.astype(float)

results = []
for c in CANDS:
    pool = pool_for(c, hold)
    k = int(c["k"])
    slate = score_ticket_set(pool, k)
    combos = score_combos(pool, k)
    leg_hit = int(pool.hit.sum()) if len(pool) else 0
    leg_n = int(len(pool))
    leg_price = float(pool.price.mean()) if leg_n else None
    leg_hitrate = float(pool.hit.mean()) if leg_n else None
    leg_edge = float(pool.edge_leg.mean()) if leg_n else None
    p_leg_binom = None
    if leg_n:
        try:
            p_leg_binom = round(float(binomtest(
                int(pool.hit.sum()), leg_n, min(max(leg_price, 1e-9), 1 - 1e-9),
                alternative="greater").pvalue), 6)
        except Exception:
            p_leg_binom = None
    leg_stats = {
        "n_legs": leg_n, "hits": leg_hit, "hit": round(leg_hitrate, 4) if leg_hitrate is not None else None,
        "price": round(leg_price, 4) if leg_price is not None else None,
        "edge": round(leg_edge, 4) if leg_edge is not None else None,
        "n_games": int(pool.game_key.nunique()) if leg_n else 0,
        "n_dates": int(pool.placed_date.nunique()) if leg_n else 0,
        "p_edge_game": cluster_p(pool, "game_key") if leg_n else None,
        "p_edge_binom_legs_unclustered": p_leg_binom,
    }
    slate_s = summarize_tickets(slate)
    combo_s = summarize_tickets(combos)
    disc_p0 = float(c["p_zero_miss"])
    q = c.get("q_bh_edge")
    folds_ok = (c["folds_edge_pos"] == c["folds_tested"]) and c["folds_tested"] >= 2
    if (q is not None and q <= 0.10 and folds_ok and leg_edge is not None and leg_edge >= 0
            and slate_s["n_tickets"] >= 10 and slate_s["p_zero_miss"] is not None
            and slate_s["p_zero_miss"] >= disc_p0 - 0.05):
        verdict = "CONFIRMED"
        reason = "all pre-set gates passed"
    elif ((leg_n >= 20 and leg_edge is not None and leg_edge < -0.03)
          or (combo_s["n_tickets"] >= 10 and combo_s["p_zero_miss"] is not None and combo_s["p_zero_miss"] < 0.5 * disc_p0)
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
        "candidate_bucket": c["candidate_bucket"], "source": c["source"], "policy": c["policy"],
        "rank": c["rank"], "floor": c.get("floor"), "band": c.get("band"), "k": k,
        "disc": {kk: c.get(kk) for kk in ["n_tickets", "n_dates", "hits", "p_zero_miss", "mean_implied",
                                          "median_payout", "edge", "folds_tested", "folds_edge_pos",
                                          "min_fold_p0", "p_cons", "q_bh_edge", "bh_q10_edge", "bonf_edge"]},
        "hold_slate": slate_s, "hold_combo": combo_s, "hold_leg": leg_stats,
        "verdict": verdict, "verdict_reason": reason,
    })

out = {
    "frozen_candidates": len(CANDS),
    "candidates_sha256": FROZEN["candidates_sha256"],
    "holdout_rows_nfl_all": int(len(hold_all)),
    "holdout_rows_nfl_pregame": int(len(hold)),
    "holdout_dates": sorted(hold.placed_date.unique().tolist()),
    "holdout_games": int(hold.game_key.nunique()),
    "results": results,
}
with open(WORK / "holdout_eval.json", "w") as f:
    json.dump(out, f, indent=1, default=str)

print("holdout rows nfl", len(hold_all), "pregame", len(hold), "dates", out["holdout_dates"], "games", out["holdout_games"])
for r in results:
    print(f"{r['candidate_bucket']} | {r['source']} {r['policy']} floor={r['floor']} band={r['band']} k={r['k']} | "
          f"disc p0={r['disc']['p_zero_miss']:.3f} | "
          f"hold slate n={r['hold_slate']['n_tickets']} p0={r['hold_slate']['p_zero_miss']} | "
          f"combo n={r['hold_combo']['n_tickets']} p0={r['hold_combo']['p_zero_miss']} | "
          f"leg n={r['hold_leg']['n_legs']} hit={r['hold_leg']['hit']} price={r['hold_leg']['price']} edge={r['hold_leg']['edge']} | "
          f"{r['verdict']} ({r['verdict_reason']})")
