#!/usr/bin/env python3
"""Red-team: tie-order sensitivity of ticket shapes (discovery only, no holdout read).

Price grids create many equal-rank/equal-price legs; the 'top-k, max 1 per game'
rule must break ties within a game. We repeat each frozen shape with 25 random
tie orders (seeded) and with ticker-ascending tie order.
"""
import json
import numpy as np
import pandas as pd

from defs_refill2 import (WORK, PRIOR_WORK, build_tickets, load_kalshi, load_real,
                          pool_for_kalshi, pool_for_real, apply_filter)

RANK_COLS = {
    "price": "price_rank", "mp": "mp_rank", "model_p": "model_p_rank",
    "cal_p": "cal_p_rank", "edge_model": "edge_model_rank", "edge_cal": "edge_cal_rank",
    "n_tickets": "n_tickets_rank", "lead_early": "lead_early_rank",
    "lead_late": "lead_late_rank",
}
N_DRAWS = 25

real = load_real("discovery")
kal = load_kalshi()
prior_frozen = json.load(open(PRIOR_WORK / "frozen_manifest.json"))
new_frozen = json.load(open(WORK / "frozen_candidates.json"))

specs = []
for c in prior_frozen["candidates"]:
    specs.append({
        "tag": "prior_frozen", "bucket": c["candidate_bucket"], "source": c["source"],
        "policy": c["policy"], "rank": c["rank"], "floor": c.get("floor"),
        "band": c.get("band"), "k": c.get("k"), "filter": None, "target": None, "alt": None,
        "published_p0": c.get("p_zero_miss"),
    })
for c in new_frozen:
    specs.append({
        "tag": "new_frozen", "bucket": c["candidate_bucket"], "source": c["source"],
        "policy": c["policy"], "rank": c["rank"], "floor": c.get("floor"),
        "band": c.get("band"), "k": c.get("k"), "filter": c.get("filter"),
        "target": c.get("target"), "alt": c.get("alt"),
        "published_p0": c.get("p_zero_miss"),
    })


def make_pool_and_build(spec, tie_col, d):
    if spec["source"] == "kalshi_85_95_universe":
        pool = pool_for_kalshi(d, floor=spec.get("floor"))
        if spec.get("band"):
            lo, hi = [float(x) for x in str(spec["band"]).strip("[]()").split(",")]
            pool = pool_for_kalshi(d, band=(lo, hi))
        rc = RANK_COLS[spec["rank"]]
        return build_tickets(pool, rank_col=rc, k=spec.get("k"), date_col="date", game_col="game",
                             price_col="price", hit_col="hit", tie_col=tie_col,
                             policy=spec["policy"], max_per_game=1,
                             per_player=False, per_mtype=False, target=spec.get("target"))
    pool = pool_for_real(d, floor=spec.get("floor"), filter_name=spec.get("filter"))
    if spec.get("band"):
        lo, hi = [float(x) for x in str(spec["band"]).strip("[]()").split(",")]
        pool = pool_for_real(d, band=(lo, hi), filter_name=spec.get("filter"))
    rc = RANK_COLS[spec["rank"]]
    return build_tickets(pool, rank_col=rc, k=spec.get("k"), date_col="date", game_col="game",
                         price_col="price", hit_col="hit", tie_col=tie_col,
                         policy=spec["policy"],
                         max_per_game=(2 if spec.get("alt") == "max2_per_game" else 1),
                         per_player=(spec.get("alt") == "per_player"),
                         per_mtype=(spec.get("alt") == "per_mtype"),
                         target=spec.get("target"))


rows = []
rng = np.random.default_rng(30301)
for spec in specs:
    # deterministic ticker order is the default tie column
    base_d = kal if spec["source"] == "kalshi_85_95_universe" else real
    a0 = make_pool_and_build(spec, "tie", base_d)
    p0_det = float(a0.allhit.mean()) if len(a0) else None
    edge_det = float(a0.allhit.mean() - a0.prodp.mean()) if len(a0) else None
    p0s, edges = [], []
    for _ in range(N_DRAWS):
        d = base_d.copy()
        d["tie_rand"] = [f"{x:.12f}" for x in rng.random(len(d))]
        a = make_pool_and_build(spec, "tie_rand", d)
        if len(a):
            p0s.append(float(a.allhit.mean()))
            edges.append(float(a.allhit.mean() - a.prodp.mean()))
    rows.append({
        "tag": spec["tag"], "bucket": spec["bucket"], "source": spec["source"],
        "policy": spec["policy"], "rank": spec["rank"], "floor": spec["floor"],
        "band": spec["band"], "k": spec["k"], "filter": spec["filter"],
        "target": spec["target"], "alt": spec["alt"],
        "n_tickets": int(len(a0)),
        "published_p0": spec.get("published_p0"),
        "p0_ticker_asc": round(p0_det, 4) if p0_det is not None else None,
        "edge_ticker_asc": round(edge_det, 5) if edge_det is not None else None,
        "p0_rand_min": round(min(p0s), 4) if p0s else None,
        "p0_rand_median": round(float(np.median(p0s)), 4) if p0s else None,
        "p0_rand_max": round(max(p0s), 4) if p0s else None,
        "edge_rand_min": round(min(edges), 5) if edges else None,
        "edge_rand_median": round(float(np.median(edges)), 5) if edges else None,
        "edge_rand_max": round(max(edges), 5) if edges else None,
        "tie_sensitive": bool(p0s and (max(p0s) - min(p0s) > 1e-9)),
    })

df = pd.DataFrame(rows)
df.to_csv(WORK / "tie_sensitivity.csv", index=False)
print(df[["tag", "bucket", "n_tickets", "published_p0", "p0_ticker_asc", "p0_rand_min",
          "p0_rand_median", "p0_rand_max", "edge_rand_min", "edge_rand_median", "tie_sensitive"]]
      .to_string(index=False))
print("tie-sensitive shapes:", int(df.tie_sensitive.sum()), "/", len(df))
