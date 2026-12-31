#!/usr/bin/env python3
"""GB200-011-R1 (00_FBQ-GB200-011-R1): NHL C_frontier refill-2 NEW variants only.

Prior families NOT re-tested:
  GB200-011 (270): price floor_topk (rank price/model) k in {1..6,8,10}, narrow bands, kalshi universe.
  GB200-011_refill1 (100): nodedup, modelfloor(mp>=f alone), wide bands, k in {12,16}.

NEW families here (165 variants):
  A edge_rank_topk      36: price floor {0.80,0.85,0.88,0.90} x k {2,3,4,5,6,7,8,9,10}, rank = mp-price desc, dedup game, mp required
  B agreement_topk      45: price>=pf AND mp>=mf, pf {0.80,0.85,0.90} x mf {0.80,0.85,0.90} x k {3,4,5,6,8}, rank price, dedup
  C market_topk         36: market sets {PTS}, {PTS,TOT}, {PTS,TOT,GOAL} x floor {0.80,0.85,0.90} x k {3,4,6,8}, rank price, dedup
  D adaptive_payout     24: target implied {0.80,0.75,0.6667,0.50} x floor {0.80,0.85,0.90} x rank {price,edge}, min2 max10, dedup
  E lowprice_topk       12: floor {0.80,0.85,0.90} x k {3,4,6,8}, rank price ASC (red-team), dedup
  F oddk_topk           12: floor {0.80,0.85,0.88,0.90} x k {7,9,11}, rank price, dedup

p_cons = max(one-sided binomial p0 vs implied, one-sided t on allhit-implied) as in prior passes.
No bootstrap/MonteCarlo. Holdout (>=2026-12-28 / is_holdout==1) excluded until freeze, scored once.
"""
import json, math, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest, t as tdist

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_r1_work")
WORK.mkdir(parents=True, exist_ok=True)
T0 = time.time()

legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
real_disc = legs[(legs.sport == "nhl") & (legs.is_holdout == 0)]
real_pg = real_disc[real_disc.live != True].copy()
real_pg["date"] = real_pg["placed_date"]
real_pg["game"] = real_pg["game_key"].astype(str)
real_pg["mp"] = real_pg["cal_p"].fillna(real_pg["model_p"])
real_pg["edge_rank"] = real_pg["mp"] - real_pg["price"]
real_pg["price_rank"] = real_pg["price"].astype(float)

def fold_of(dt):
    return "F1" if dt < "2026-11-22" else ("F2" if dt < "2026-12-11" else "F3")

def wilson_lo(k, n, z=1.96):
    if n == 0:
        return float("nan")
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d

def build_tickets(pool, k, rank_col, ascending=False, dedup=True):
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "k", "allhit", "prodp", "leghit", "legprice"])
    for date, g in pool.groupby("date"):
        g = g.sort_values(rank_col, ascending=ascending)
        if dedup:
            g = g.drop_duplicates(subset=["game"], keep="first")
        if len(g) < k:
            continue
        t = g.head(k)
        rows.append({"date": date, "k": k, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t))})
    return pd.DataFrame(rows, columns=["date", "k", "allhit", "prodp", "legs_used"])

def build_adaptive(pool, target, rank_col, min_k=2, max_k=10):
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "k", "allhit", "prodp", "legs_used"])
    for date, g in pool.groupby("date"):
        g = g.sort_values(rank_col, ascending=False).drop_duplicates(subset=["game"], keep="first")
        if len(g) < min_k:
            continue
        chosen, prodp = [], 1.0
        for _, r in g.head(max_k).iterrows():
            chosen.append(r)
            prodp *= float(np.clip(r["price"], 0.01, 0.999))
            if len(chosen) >= min_k and prodp <= target:
                break
        if prodp > target:
            continue  # never reached target payout within max_k
        hits = [int(c["hit"]) for c in chosen]
        rows.append({"date": date, "k": len(chosen), "allhit": int(min(hits)), "prodp": prodp, "legs_used": len(chosen)})
    return pd.DataFrame(rows, columns=["date", "k", "allhit", "prodp", "legs_used"])

def fold_stats(t, fn):
    out = {}
    if len(t) == 0:
        return out
    for f in sorted({fn(x) for x in t["date"]}):
        x = t[t["date"].map(fn) == f]
        if len(x) == 0:
            continue
        p0 = float(x["allhit"].mean()); imp = float(x["prodp"].mean())
        out[f] = {"n": int(len(x)), "p0": round(p0, 4), "implied": round(imp, 4), "edge": round(p0 - imp, 4)}
    return out

def eval_variant(meta, t):
    row = dict(meta); n = len(t)
    row["n_tickets"] = int(n)
    row["n_dates"] = int(t["date"].nunique()) if n else 0
    row["mean_legs"] = round(float(t["legs_used"].mean()), 3) if n else None
    if n:
        hits = int(t["allhit"].sum()); p0 = hits / n; implied = float(t["prodp"].mean())
        med_payout = float(np.median(1.0 / t["prodp"].values))
        p_binom = float(binomtest(hits, n, implied, alternative="greater").pvalue)
        d = t["allhit"].values.astype(float) - t["prodp"].values
        if n >= 2:
            mu = float(d.mean()); sd = float(d.std(ddof=1)); se = sd / math.sqrt(n)
            p_t = float(tdist.sf(mu / se, df=n - 1)) if se > 0 else (1.0 if mu <= 0 else 0.0)
        else:
            p_t = float("nan")
        p_cons = max(p_binom, p_t) if not math.isnan(p_t) else p_binom
        row.update({"hits": hits, "p_zero_miss": round(p0, 5), "wilson_lo": round(wilson_lo(hits, n), 5),
                    "mean_implied": round(implied, 5), "median_payout": round(med_payout, 4),
                    "ev_per_dollar": round(float((t["allhit"] / t["prodp"]).mean() - 1), 5),
                    "edge": round(p0 - implied, 5), "p_binom": round(p_binom, 6),
                    "p_t": round(p_t, 6) if not math.isnan(p_t) else None, "p_cons": round(p_cons, 6)})
    else:
        row.update({"hits": 0, "p_zero_miss": None, "wilson_lo": None, "mean_implied": None,
                    "median_payout": None, "ev_per_dollar": None, "edge": None,
                    "p_binom": None, "p_t": None, "p_cons": 1.0})
    f_std = fold_stats(t, fold_of)
    row["folds_tested"] = len(f_std)
    row["folds_edge_pos"] = sum(1 for v in f_std.values() if v["edge"] > 0)
    row["min_fold_p0"] = min((v["p0"] for v in f_std.values()), default=None)
    row["fold_detail"] = f_std
    return row

rows = []
def add(meta, t):
    rows.append(eval_variant(meta, t))

# A edge_rank
for fl in [0.80, 0.85, 0.88, 0.90]:
    pool = real_pg[(real_pg.price >= fl) & real_pg.mp.notna()]
    for k in [2, 3, 4, 5, 6, 7, 8, 9, 10]:
        add(dict(policy="edge_rank_topk", rank="edge", floor=fl, mf=None, market_set=None, target=None, k=k, dedup=True),
            build_tickets(pool, k, "edge_rank"))
# B agreement
for pf in [0.80, 0.85, 0.90]:
    for mf in [0.80, 0.85, 0.90]:
        pool = real_pg[(real_pg.price >= pf) & (real_pg.mp >= mf)]
        for k in [3, 4, 5, 6, 8]:
            add(dict(policy="agreement_topk", rank="price", floor=pf, mf=mf, market_set=None, target=None, k=k, dedup=True),
                build_tickets(pool, k, "price_rank"))
# C market-restricted
msets = {"PTS": ["prop_pts"], "PTS+TOT": ["prop_pts", "total"], "PTS+TOT+GOAL": ["prop_pts", "total", "prop_goal"]}
for ms_name, ms in msets.items():
    for fl in [0.80, 0.85, 0.90]:
        pool = real_pg[(real_pg.price >= fl) & (real_pg.mtype.isin(ms))]
        for k in [3, 4, 6, 8]:
            add(dict(policy="market_topk", rank="price", floor=fl, mf=None, market_set=ms_name, target=None, k=k, dedup=True),
                build_tickets(pool, k, "price_rank"))
# D adaptive
for target in [0.80, 0.75, 0.6667, 0.50]:
    for fl in [0.80, 0.85, 0.90]:
        for rank_name, rank_col in [("price", "price_rank"), ("edge", "edge_rank")]:
            if rank_col == "edge_rank":
                pool = real_pg[(real_pg.price >= fl) & real_pg.mp.notna()]
            else:
                pool = real_pg[real_pg.price >= fl]
            add(dict(policy="adaptive_payout", rank=rank_name, floor=fl, mf=None, market_set=None, target=target, k=None, dedup=True),
                build_adaptive(pool, target, rank_col))
# E lowprice red-team
for fl in [0.80, 0.85, 0.90]:
    pool = real_pg[real_pg.price >= fl]
    for k in [3, 4, 6, 8]:
        add(dict(policy="lowprice_topk", rank="price_asc", floor=fl, mf=None, market_set=None, target=None, k=k, dedup=True),
            build_tickets(pool, k, "price_rank", ascending=True))
# F odd k
for fl in [0.80, 0.85, 0.88, 0.90]:
    pool = real_pg[real_pg.price >= fl]
    for k in [7, 9, 11]:
        add(dict(policy="oddk_topk", rank="price", floor=fl, mf=None, market_set=None, target=None, k=k, dedup=True),
            build_tickets(pool, k, "price_rank"))

L = pd.DataFrame(rows)
pvals = L["p_cons"].fillna(1.0).values; N = len(L)
order = np.argsort(pvals); ranked = pvals[order]
qvals = np.minimum.accumulate((ranked * N / np.arange(1, N + 1))[::-1])[::-1]
qvals = np.minimum(qvals, 1.0)
q_out = np.empty(N); q_out[order] = qvals
passed = ranked <= 0.10 * np.arange(1, N + 1) / N
kpass = int(np.max(np.where(passed)[0]) + 1) if passed.any() else 0
bh_pass = np.zeros(N, dtype=bool); bh_pass[order[:kpass]] = True
alpha_bonf = 0.10 / max(N, 1)
bonf = pvals <= alpha_bonf
# cumulative family (270+100+165=535) for reference
alpha_cum = 0.10 / 535.0
for col, arr in (("q_bh_edge", q_out), ("bh_q10_edge", bh_pass), ("bonf_edge", bonf)):
    L[col] = arr
for i, r in enumerate(rows):
    r["q_bh_edge"] = float(q_out[i]); r["bh_q10_edge"] = bool(bh_pass[i]); r["bonf_edge"] = bool(bonf[i])

with open(WORK / "r1_ledger.jsonl", "w") as f:
    for rec in L.to_dict("records"):
        f.write(json.dumps(rec) + "\n")
cols = ["policy", "rank", "floor", "mf", "market_set", "target", "k", "n_tickets", "n_dates", "mean_legs",
        "hits", "p_zero_miss", "mean_implied", "median_payout", "edge", "p_cons", "q_bh_edge", "bh_q10_edge", "bonf_edge", "folds_tested", "folds_edge_pos", "min_fold_p0"]
L[cols].to_csv(WORK / "r1_frontier.csv", index=False)

# ---- freeze candidates (discovery only)
prim = [r for r in rows]
sel = [r for r in prim if r["n_tickets"] >= 10 and r["folds_tested"] >= 2]
def best_pick(pool, bucket, cands):
    x = [r for r in pool if r["median_payout"] is not None]
    if x:
        b = dict(sorted(x, key=lambda r: (-r["p_zero_miss"], -r["n_tickets"]))[0]); b["bucket"] = bucket; cands.append(b)

cands = []
for thr in [1.25, 1.50, 2.00]:
    best_pick([r for r in sel if r["median_payout"] is not None and r["median_payout"] >= thr], "best_p0_payout_ge_%s" % ("%g" % thr), cands)
best_pick([r for r in sel if r["floor"] == 0.80 and r["median_payout"] is not None and r["median_payout"] >= 1.25], "best_p0_floor_0.80_payout_ge_1.25", cands)
for pol, lab in [("edge_rank_topk", "edge_rank"), ("agreement_topk", "agreement"), ("market_topk", "market_restricted"), ("adaptive_payout", "adaptive")]:
    best_pick([r for r in sel if r["policy"] == pol and r["median_payout"] is not None and r["median_payout"] >= 1.25], "best_p0_%s_payout_ge_1.25" % lab, cands)

def vkey(r):
    k = r.get("k"); return (r["policy"], r["rank"], r.get("floor"), r.get("mf"), r.get("market_set"), r.get("target"), k)
lookup = {vkey(r): r for r in L.to_dict("records")}
seen, uniq = set(), []
for c in cands:
    key = vkey(c)
    if key in seen:
        continue
    seen.add(key); c = dict(c)
    src = lookup.get(key)
    if src:
        c["q_bh_edge"] = src["q_bh_edge"]; c["bh_q10_edge"] = src["bh_q10_edge"]; c["bonf_edge"] = src["bonf_edge"]
    uniq.append(c)
uniq = uniq[:8]
with open(WORK / "r1_candidates.json", "w") as f:
    json.dump(uniq, f, indent=1, default=str)
( WORK / "frozen_manifest_r1.json").write_text(json.dumps({"variant_count": N, "candidates": [c["bucket"] for c in uniq]}, indent=1))

# ---- holdout scored once
hold_all = legs[(legs.sport == "nhl") & (legs.is_holdout == 1)]
hold_pg = hold_all[hold_all.live != True].copy()
hold_pg["date"] = hold_pg["placed_date"]; hold_pg["game"] = hold_pg["game_key"].astype(str)
hold_pg["mp"] = hold_pg["cal_p"].fillna(hold_pg["model_p"])
hold_pg["edge_rank"] = hold_pg["mp"] - hold_pg["price"]; hold_pg["price_rank"] = hold_pg["price"].astype(float)

def pool_for(c, hold):
    pol = c["policy"]
    if pol == "edge_rank_topk":
        return hold[(hold.price >= c["floor"]) & hold.mp.notna()]
    if pol == "agreement_topk":
        return hold[(hold.price >= c["floor"]) & (hold.mp >= c["mf"])]
    if pol == "market_topk":
        return hold[(hold.price >= c["floor"]) & (hold.mtype.isin(msets[c["market_set"]]))]
    if pol == "adaptive_payout":
        if c["rank"] == "edge":
            return hold[(hold.price >= c["floor"]) & hold.mp.notna()]
        return hold[hold.price >= c["floor"]]
    if pol in ("lowprice_topk", "oddk_topk"):
        return hold[hold.price >= c["floor"]]
    return hold.iloc[0:0]

def score_candidate(c):
    pool = pool_for(c, hold_pg)
    if c["policy"] == "adaptive_payout":
        rank_col = "edge_rank" if c["rank"] == "edge" else "price_rank"
        t = build_adaptive(pool, float(c["target"]), rank_col)
    elif c["policy"] == "lowprice_topk":
        t = build_tickets(pool, int(c["k"]), "price_rank", ascending=True)
    elif c["policy"] == "edge_rank_topk":
        t = build_tickets(pool, int(c["k"]), "edge_rank")
    else:
        t = build_tickets(pool, int(c["k"]), "price_rank")
    n = len(t); leg_n = int(len(pool))
    if leg_n:
        leg_hit = float(pool["hit"].mean()); leg_price = float(pool["price"].mean()); leg_edge = leg_hit - leg_price
    else:
        leg_hit = leg_price = leg_edge = None
    return {"n_legs": leg_n, "hit": round(leg_hit, 4) if leg_hit is not None else None,
            "price": round(leg_price, 4) if leg_price is not None else None,
            "edge": round(leg_edge, 4) if leg_edge is not None else None,
            "n_tickets": n,
            "p_zero_miss": round(float(t["allhit"].mean()), 4) if n else None,
            "mean_implied": round(float(t["prodp"].mean()), 4) if n else None,
            "median_payout": round(float(np.median(1.0 / t["prodp"].values)), 3) if n else None,
            "mean_legs": round(float(t["legs_used"].mean()), 2) if n else None}

def verdict_for(c, hs):
    q = c.get("q_bh_edge"); disc_p0 = c["p_zero_miss"]
    folds_ok = (c["folds_tested"] >= 2 and c["folds_edge_pos"] == c["folds_tested"])
    if (q is not None and q <= 0.10 and folds_ok and hs["edge"] is not None and hs["edge"] >= 0
            and hs["n_tickets"] >= 10 and hs["p_zero_miss"] is not None and hs["p_zero_miss"] >= disc_p0 - 0.05):
        return "CONFIRMED", "all pre-set gates passed"
    if hs["n_legs"] >= 20 and hs["edge"] is not None and hs["edge"] < -0.03:
        return "NOT CONFIRMED", "holdout leg-level edge %.3f (< -0.03), n=%d" % (hs["edge"], hs["n_legs"])
    if hs["n_tickets"] >= 10 and hs["p_zero_miss"] is not None and hs["p_zero_miss"] < 0.5 * disc_p0:
        return "NOT CONFIRMED", "holdout slate P0 %.3f < 0.5*discovery %.3f" % (hs["p_zero_miss"], disc_p0)
    if hs["n_tickets"] >= 1 and hs["p_zero_miss"] == 0 and hs["n_tickets"] >= 1 and disc_p0 >= 0.5:
        return "NOT CONFIRMED", "holdout independent-slate ticket(s) all missed"
    if hs["edge"] is not None and hs["edge"] >= 0 and hs["n_tickets"] < 10:
        return "INCONCLUSIVE", "holdout has only %d independent ticket(s) (<10)" % hs["n_tickets"]
    if hs["edge"] is not None and hs["edge"] < 0:
        return "INCONCLUSIVE", "holdout leg edge %+.3f n_legs=%d; small sample" % (hs["edge"], hs["n_legs"])
    return "INCONCLUSIVE", "holdout n too small / mixed"

holdout_results = []
for c in uniq:
    hs = score_candidate(c); v, reason = verdict_for(c, hs)
    holdout_results.append({"bucket": c["bucket"], "policy": c["policy"], "rank": c["rank"], "floor": c.get("floor"),
                            "mf": c.get("mf"), "market_set": c.get("market_set"), "target": c.get("target"), "k": c.get("k"),
                            "disc": {kk: c.get(kk) for kk in ["n_tickets", "n_dates", "hits", "p_zero_miss", "mean_implied", "median_payout", "mean_legs", "edge", "folds_tested", "folds_edge_pos", "min_fold_p0", "p_cons", "q_bh_edge", "bh_q10_edge", "bonf_edge"]},
                            "hold_leg": hs, "verdict": v, "verdict_reason": reason})
with open(WORK / "r1_holdout_scores.json", "w") as f:
    json.dump(holdout_results, f, indent=1, default=str)

fam = {}
for r in rows:
    fam[r["policy"]] = fam.get(r["policy"], 0) + 1
summary = {"meta": {"sport": "nhl", "refill_id": "00_FBQ-GB200-011-R1",
    "discovery_legs_real_pregame": int(len(real_pg)), "discovery_dates_real": int(real_pg["date"].nunique()),
    "discovery_games_real": int(real_pg["game"].nunique()),
    "mp_notna_disc": int(real_pg["mp"].notna().sum()),
    "variants_tested": int(len(rows)), "valid_p_variants": int(L["p_cons"].notna().sum()),
    "bh_q10_edge_pass": int(L["bh_q10_edge"].sum()), "bonferroni_alpha": alpha_bonf, "bonferroni_cum535_alpha": alpha_cum,
    "bonferroni_edge_pass_new165": int(L["bonf_edge"].sum()), "families": fam,
    "folds": {"F1": "<2026-11-22", "F2": "2026-11-22..2026-12-10", "F3": ">=2026-12-11"},
    "candidate_count": int(len(uniq)), "candidates": [c["bucket"] for c in uniq]},
  "holdout": {"rows_nhl_all": int(len(hold_all)), "rows_nhl_pregame": int(len(hold_pg)),
              "holdout_dates": sorted(hold_pg["date"].unique().tolist()), "holdout_games": int(hold_pg["game"].nunique())}}
with open(WORK / "r1_summary.json", "w") as f:
    json.dump(summary, f, indent=1, default=str)
print(json.dumps(summary["meta"], indent=1))
print("candidates:", [(c["bucket"], c["policy"], c.get("floor"), c.get("k"), c.get("target")) for c in uniq])
print("elapsed", round(time.time() - T0, 1))
