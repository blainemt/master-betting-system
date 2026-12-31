#!/usr/bin/env python3
"""00_FBQ-GB200-011-R1 refill-5 (this session): NHL C_frontier NEW variants + red-team.

Prior GB200-011 family NOT re-tested (810 variants total):
  GB200-011 (270) floor_topk/band_topk/kalshi, refill1 (100) nodedup/modelfloor/wide/extended-k,
  R1 refill-2 (165) edge_rank/agreement/market/adaptive/lowprice/oddk,
  R1b refill-3 (160) feature_floor/feature_adaptive/market_specific/cap2/one_per_market/twosided/agreement_clean,
  R1c refill-4 (115) lead_window/payout_window/anchor_fill/pool_rich/proximity/rest2/useall_cap/band_feature/kalshi_adaptive/rank_redteam.

NEW main families (67 variants, BH q=0.10 applied over these):
  A lead_proximity       9: pre-registered from refill-4: lead_h window (5,15] x proximity(|price-0.90|, floor 0.80)
                            k 3,4,5,6; window (2,5] k 3,4,5; (5,15] floor 0.85 k 3,4
  B proximity_floor      7: proximity extensions: floor 0.85 target 0.90 k 3,4,5; floor 0.80 target 0.88 k 3,4;
                            floor 0.80 target 0.92 k 3,4
  C adaptive_new        10: NEW constructions: adaptive_closest (pick k in 2..10 minimizing |prod-target|)
                            floor {0.80,0.85} x target {0.80,0.6667,0.50}; adaptive_strict (stop at <=target,
                            skip slate if unreachable within 10) floor {0.80,0.85} x target {0.80,0.6667}
  D dispersion_cap      12: NEW ticket-level price-spread cap (max-min <= w): floor 0.85 x w {0.03,0.05,0.08} x k 3,4,5;
                            floor 0.80 x w 0.05 x k 3,4,5
  E agreement_mag        6: NEW rank |mp-price| ascending (market/model agreement magnitude; mp observed only)
                            floor {0.85,0.90} x k {3,4,5}, dedup game
  F away_gate           18: NEW gate home_away x floor {0.80,0.85,0.90} x k {3,4,5} (away 9 + home 9)
  G band_away            5: band [0.82,0.90] AND away k 3,4,5; band [0.85,0.90] AND away k 3,4

Red-team families (17 variants, separate BH q=0.10 families):
  R1 star_latehalf      10: late-half (date >= 2026-12-01) replication test of 10 prior star cells; each cell
                            gets ONE test (p_cons on late half vs mean implied), plus leave-one-date-out
                            min P0 and early-half P0 as robustness descriptives. Built with the PRIOR
                            scripts' sort convention (sort by price only, no explicit tie-break) so the
                            full-discovery numbers cross-check the prior reports exactly.
  R2 kalshi_new          7: real-ask Kalshi 85-95 NHL replication of new constructions: proximity t0.90 k 3,4,5;
                            adaptive_closest floor 0.85 target 0.80,0.6667; dispersion w 0.05 k 3,4.
  R3 star_tiebreak      10: tie-break robustness re-test of the same 10 prior star cells with a deterministic
                            market_ticker tie-break (ascending) among equal-price legs; each cell gets
                            ONE p_cons test on full discovery, and the stable-original-order P0 is
                            recorded alongside as a third ordering.

Discovery only; holdout (is_holdout==1, 2026-12-28/29) excluded until freeze, scored once in
eval_holdout_r1d.py. No bootstrap/Monte-Carlo; closed-form p-values only (CoS-108).
"""
import json, math, time
from pathlib import Path
from itertools import combinations
import numpy as np
import pandas as pd
from scipy.stats import binomtest, t as tdist

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_r1d_work")
WORK.mkdir(parents=True, exist_ok=True)
T0 = time.time()

legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
real_disc = legs[(legs.sport == "nhl") & (legs.is_holdout == 0)]
pg = real_disc[real_disc.live != True].copy()
pg["date"] = pg["placed_date"].astype(str)
pg["game"] = pg["game_key"].astype(str)
pg["mp"] = pg["cal_p"].fillna(pg["model_p"])
pg["price_rank"] = pg["price"].astype(float)
pg["tie"] = pg["market_ticker"].astype(str)
pg["clean_mkt"] = ~pg["mtype"].isin(["spread", "team_total", "prop_ast", "moneyline"])
pg["rest3"] = pg["rest_days"] >= 3
pg["lead_gt3"] = pg["lead_h"] > 3
pg["is_away"] = pg["home_away"] == "away"
pg["is_home"] = pg["home_away"] == "home"

kal = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kal_nhl = kal[(kal.sport == "NHL") & (kal.quote_minutes_before_start > 0)].copy()
kal_nhl["date"] = kal_nhl["date"].astype(str)
kal_nhl["game"] = kal_nhl["game"].astype(str)
kal_nhl["hit"] = kal_nhl["outcome_hit"].astype(int)
kal_nhl["price"] = kal_nhl["ask"].astype(float)
kal_nhl["price_rank"] = kal_nhl["price"]
kal_nhl["tie"] = kal_nhl["kalshi_ticker"].astype(str)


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


def dedup_sort(g, rank_col, ascending=False, tie_col="tie", tie_asc=True):
    if tie_col is not None and tie_col in g.columns:
        return g.sort_values([rank_col, tie_col], ascending=[ascending, tie_asc]).drop_duplicates(
            subset=["game"], keep="first")
    return g.sort_values(rank_col, ascending=ascending).drop_duplicates(subset=["game"], keep="first")


def _finish(rows):
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def build_topk(pool, k, rank_col="price_rank"):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = dedup_sort(g, rank_col, ascending=False)
        if len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t))})
    return _finish(rows)


def build_proximity(pool, target, k):
    rows = []
    if len(pool) == 0:
        return _finish(rows)
    p = pool.copy()
    p["absdiff"] = (p["price"] - target).abs()
    for date, g in p.groupby("date"):
        g = g.sort_values(["absdiff", "price", "tie"], ascending=[True, False, True])
        g = g.drop_duplicates(subset=["game"], keep="first")
        if len(g) < k:
            continue
        t = g.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t))})
    return _finish(rows)


def build_agreement_mag(pool, k):
    rows = []
    if len(pool) == 0:
        return _finish(rows)
    p = pool.copy()
    p["absdiff"] = (p["mp"] - p["price"]).abs()
    for date, g in p.groupby("date"):
        g = g.sort_values(["absdiff", "price", "tie"], ascending=[True, False, True])
        g = g.drop_duplicates(subset=["game"], keep="first")
        if len(g) < k:
            continue
        t = g.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t))})
    return _finish(rows)


def build_adaptive_new(pool, target, mode, min_k=2, max_k=10):
    """mode='closest': pick k in [min_k, min(max_k, len)] minimizing |prodp - target|.
    mode='strict': stop at first prodp <= target; skip slate if not reached within max_k."""
    rows = []
    for date, g in pool.groupby("date"):
        g2 = dedup_sort(g, "price_rank", ascending=False)
        if len(g2) < min_k:
            continue
        g2 = g2.head(max_k)
        prices = g2["price"].clip(0.01, 0.999).values
        hits = g2["hit"].values
        prods = np.cumprod(prices)
        if mode == "closest":
            ks = np.arange(min_k, len(g2) + 1)
            cand = prods[min_k - 1:]
            dist = np.abs(cand - target)
            # tie-break: smaller k
            j = int(np.argmin(dist))
            kstar = int(ks[j])
            prodp = float(cand[j])
            allhit = int(hits[:kstar].min())
            rows.append({"date": date, "allhit": allhit, "prodp": prodp, "legs_used": kstar})
        else:
            chosen_k = None
            for kk in range(min_k, len(g2) + 1):
                if prods[kk - 1] <= target:
                    chosen_k = kk
                    break
            if chosen_k is None:
                continue
            rows.append({"date": date, "allhit": int(hits[:chosen_k].min()),
                         "prodp": float(prods[chosen_k - 1]), "legs_used": int(chosen_k)})
    return _finish(rows)


def build_dispersion(pool, w, k):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = dedup_sort(g, "price_rank", ascending=False)
        if len(g2) < k:
            continue
        anchor = float(g2["price"].iloc[0])
        keep = g2[g2["price"] >= anchor - w]
        if len(keep) < k:
            continue
        t = keep.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t))})
    return _finish(rows)


def build_adaptive_prior(pool, target, min_k=2, max_k=10):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = dedup_sort(g, "price_rank", ascending=False)
        if len(g2) < min_k:
            continue
        chosen, prodp = [], 1.0
        for _, r in g2.head(max_k).iterrows():
            chosen.append(r)
            prodp *= float(np.clip(r["price"], 0.01, 0.999))
            if len(chosen) >= min_k and prodp <= target:
                break
        if prodp > target:
            continue
        rows.append({"date": date, "allhit": int(min(int(x["hit"]) for x in chosen)),
                     "prodp": prodp, "legs_used": len(chosen)})
    return _finish(rows)


def build_payout_window(pool, lo, hi, min_k=2, max_k=10):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = dedup_sort(g, "price_rank", ascending=False)
        if len(g2) < min_k:
            continue
        chosen, prodp = [], 1.0
        for _, r in g2.head(max_k).iterrows():
            chosen.append(r)
            prodp *= float(np.clip(r["price"], 0.01, 0.999))
            if len(chosen) >= min_k and prodp <= hi:
                break
        if prodp > hi or prodp < lo or len(chosen) < min_k:
            continue
        rows.append({"date": date, "allhit": int(min(int(x["hit"]) for x in chosen)),
                     "prodp": prodp, "legs_used": len(chosen)})
    return _finish(rows)


def build_pool_rich(pool, R, k):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = dedup_sort(g, "price_rank", ascending=False)
        if len(g2) < R or len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t))})
    return _finish(rows)


# ---- prior-convention builders (sort by price only; no explicit tie-break) ----
def _dedup_prior(g, sort_cols, ascending):
    return g.sort_values(sort_cols, ascending=ascending).drop_duplicates(subset=["game"], keep="first")


def build_topk_prior(pool, k):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = _dedup_prior(g, ["price"], [False])
        if len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))), "legs_used": int(len(t))})
    return _finish(rows)


def build_topk_stable(pool, k):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = g.sort_values("price", ascending=False, kind="mergesort").drop_duplicates(
            subset=["game"], keep="first")
        if len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))), "legs_used": int(len(t))})
    return _finish(rows)


def build_proximity_prior(pool, target, k, tie=False, stable=False):
    rows = []
    p = pool.copy()
    p["absdiff"] = (p["price"] - target).abs()
    for date, g in p.groupby("date"):
        if tie:
            g2 = _dedup_prior(g, ["absdiff", "price"], [True, False])
            g2 = _dedup_prior(g, ["absdiff", "price", "tie"], [True, False, True])
        elif stable:
            g2 = g.sort_values(["absdiff", "price"], ascending=[True, False], kind="mergesort").drop_duplicates(
                subset=["game"], keep="first")
        else:
            g2 = _dedup_prior(g, ["absdiff", "price"], [True, False])
        if len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))), "legs_used": int(len(t))})
    return _finish(rows)


def build_adaptive_prior_closest(pool, target, prior_sort=True, stable=False):
    rows = []
    for date, g in pool.groupby("date"):
        if stable:
            g2 = g.sort_values("price", ascending=False, kind="mergesort").drop_duplicates(
                subset=["game"], keep="first")
        elif prior_sort:
            g2 = _dedup_prior(g, ["price"], [False])
        else:
            g2 = dedup_sort(g, "price_rank", ascending=False)
        if len(g2) < 2:
            continue
        g2 = g2.head(10)
        prices = g2["price"].clip(0.01, 0.999).values
        hits = g2["hit"].values
        prods = np.cumprod(prices)
        ks = np.arange(2, len(g2) + 1)
        cand = prods[1:]
        dist = np.abs(cand - target)
        j = int(np.argmin(dist))
        kstar = int(ks[j])
        rows.append({"date": date, "allhit": int(hits[:kstar].min()),
                     "prodp": float(cand[j]), "legs_used": kstar})
    return _finish(rows)


def build_payout_window_prior(pool, lo, hi, tie=False, stable=False):
    rows = []
    for date, g in pool.groupby("date"):
        if tie:
            g2 = dedup_sort(g, "price_rank", ascending=False)
        elif stable:
            g2 = g.sort_values("price", ascending=False, kind="mergesort").drop_duplicates(
                subset=["game"], keep="first")
        else:
            g2 = _dedup_prior(g, ["price"], [False])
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
    return _finish(rows)


def build_pool_rich_prior(pool, R, k, tie=False, stable=False):
    rows = []
    for date, g in pool.groupby("date"):
        if tie:
            g2 = dedup_sort(g, "price_rank", ascending=False)
        elif stable:
            g2 = g.sort_values("price", ascending=False, kind="mergesort").drop_duplicates(
                subset=["game"], keep="first")
        else:
            g2 = _dedup_prior(g, ["price"], [False])
        if len(g2) < R or len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))), "legs_used": int(len(t))})
    return _finish(rows)


def fold_stats(t):
    out = {}
    if len(t) == 0:
        return out
    for f in sorted({fold_of(x) for x in t["date"]}):
        x = t[t["date"].map(fold_of) == f]
        if len(x) == 0:
            continue
        p0 = float(x["allhit"].mean())
        imp = float(x["prodp"].mean())
        out[f] = {"n": int(len(x)), "p0": round(p0, 4), "implied": round(imp, 4),
                  "edge": round(p0 - imp, 4)}
    return out


def eval_variant(meta, t):
    row = dict(meta)
    n = len(t)
    row["n_tickets"] = int(n)
    row["n_dates"] = int(t["date"].nunique()) if n else 0
    row["mean_legs"] = round(float(t["legs_used"].mean()), 3) if n else None
    if n:
        hits = int(t["allhit"].sum())
        p0 = hits / n
        implied = float(t["prodp"].mean())
        med_payout = float(np.median(1.0 / t["prodp"].values))
        p_binom = float(binomtest(hits, n, implied, alternative="greater").pvalue)
        d = t["allhit"].astype(float).values - t["prodp"].astype(float).values
        if n >= 2:
            mu = float(d.mean())
            sd = float(d.std(ddof=1))
            se = sd / math.sqrt(n)
            p_t = float(tdist.sf(mu / se, df=n - 1)) if se > 0 else (1.0 if mu <= 0 else 0.0)
        else:
            p_t = float("nan")
        p_cons = max(p_binom, p_t) if not math.isnan(p_t) else p_binom
        f_std = fold_stats(t)
        row.update({
            "hits": hits, "p_zero_miss": round(p0, 5), "wilson_lo": round(wilson_lo(hits, n), 5),
            "mean_implied": round(implied, 5), "median_payout": round(med_payout, 4),
            "ev_per_dollar": round(p0 / implied - 1.0, 4) if implied > 0 else None,
            "edge": round(p0 - implied, 5),
            "p_binom": round(p_binom, 6),
            "p_t": round(p_t, 6) if not math.isnan(p_t) else None,
            "p_cons": round(p_cons, 6),
            "folds_tested": len(f_std),
            "folds_edge_pos": sum(1 for v in f_std.values() if v["edge"] > 0),
            "min_fold_p0": min((v["p0"] for v in f_std.values()), default=None),
            "fold_detail": f_std,
        })
    else:
        row.update({"hits": 0, "p_zero_miss": None, "wilson_lo": None, "mean_implied": None,
                    "median_payout": None, "ev_per_dollar": None, "edge": None,
                    "p_binom": None, "p_t": None, "p_cons": 1.0,
                    "folds_tested": 0, "folds_edge_pos": 0, "min_fold_p0": None, "fold_detail": {}})
    return row


rows = []
def add(meta, t):
    rows.append(eval_variant(meta, t))

# ---------- A lead_proximity (pre-registered) ----------
for (lo, hi), fl, ks in [((5, 15), 0.80, [3, 4, 5, 6]), ((2, 5), 0.80, [3, 4, 5]),
                        ((5, 15), 0.85, [3, 4])]:
    wmask = pg["lead_h"].notna() & (pg["lead_h"] > lo) & (pg["lead_h"] <= hi)
    pool = pg[wmask & (pg.price >= fl)]
    for k in ks:
        add(dict(family="A", policy="lead_proximity", window=f"({lo},{hi}]", floor=fl,
                 target=0.90, k=k, rank="proximity"), build_proximity(pool, 0.90, k))

# ---------- B proximity_floor ----------
for fl, tg, ks in [(0.85, 0.90, [3, 4, 5]), (0.80, 0.88, [3, 4]), (0.80, 0.92, [3, 4])]:
    pool = pg[pg.price >= fl]
    for k in ks:
        add(dict(family="B", policy="proximity_floor", floor=fl, target=tg, k=k,
                 rank="proximity"), build_proximity(pool, tg, k))

# ---------- C adaptive_new ----------
for fl in [0.80, 0.85]:
    pool = pg[pg.price >= fl]
    for tg in [0.80, 0.6667, 0.50]:
        add(dict(family="C", policy="adaptive_new", floor=fl, target=tg, k=None,
                 mode="closest", rank="price"), build_adaptive_new(pool, tg, "closest"))
    for tg in [0.80, 0.6667]:
        add(dict(family="C", policy="adaptive_new", floor=fl, target=tg, k=None,
                 mode="strict", rank="price"), build_adaptive_new(pool, tg, "strict"))

# ---------- D dispersion_cap ----------
for fl, w, ks in [(0.85, 0.03, [3, 4, 5]), (0.85, 0.05, [3, 4, 5]),
                  (0.85, 0.08, [3, 4, 5]), (0.80, 0.05, [3, 4, 5])]:
    pool = pg[pg.price >= fl]
    for k in ks:
        add(dict(family="D", policy="dispersion_cap", floor=fl, w=w, k=k,
                 rank="price"), build_dispersion(pool, w, k))

# ---------- E agreement_mag ----------
for fl in [0.85, 0.90]:
    pool = pg[(pg.price >= fl) & pg["mp"].notna()]
    for k in [3, 4, 5]:
        add(dict(family="E", policy="agreement_mag", floor=fl, k=k,
                 rank="abs_mp_minus_price"), build_agreement_mag(pool, k))

# ---------- F away_gate ----------
for gname, gmask in [("away", pg["is_away"]), ("home", pg["is_home"])]:
    for fl in [0.80, 0.85, 0.90]:
        pool = pg[gmask & (pg.price >= fl)]
        for k in [3, 4, 5]:
            add(dict(family="F", policy="away_gate", gate=gname, floor=fl, k=k,
                     rank="price"), build_topk(pool, k))

# ---------- G band_away ----------
for (blo, bhi), ks in [((0.82, 0.90), [3, 4, 5]), ((0.85, 0.90), [3, 4])]:
    pool = pg[(pg.price >= blo) & (pg.price <= bhi) & pg["is_away"]]
    for k in ks:
        add(dict(family="G", policy="band_away", floor=blo, ceiling=bhi, k=k,
                 rank="price"), build_topk(pool, k))

# =================== Red-team R1: late-half replication of prior star cells ===================
def rd_star_cell(name, t, extra):
    full_hits = int(t["allhit"].sum()) if len(t) else 0
    full_n = len(t)
    # leave-one-date-out min P0
    loo_min_p0, loo_drop_date = None, None
    if full_n >= 2:
        p0s = []
        for dt in t["date"].unique():
            sub = t[t["date"] != dt]
            p0s.append((float(sub["allhit"].mean()), dt))
        loo_min_p0, loo_drop_date = min(p0s)
    late = t[t["date"] >= "2026-12-01"]
    early = t[t["date"] < "2026-12-01"]
    n = len(late)
    row = dict(family="R1", policy="star_latehalf", cell=name, **extra)
    row.update({"n_tickets": int(n), "n_dates": int(n),
                "full_n": int(full_n), "full_hits": int(full_hits),
                "full_p0": round(full_hits / full_n, 5) if full_n else None,
                "mean_legs": 0,
                "loo_min_p0": round(loo_min_p0, 5) if loo_min_p0 is not None else None,
                "loo_drop_date": loo_drop_date,
                "early_n": int(len(early)),
                "early_p0": round(float(early["allhit"].mean()), 5) if len(early) else None,
                "early_implied": round(float(early["prodp"].mean()), 5) if len(early) else None})
    if n:
        hits = int(late["allhit"].sum())
        p0 = hits / n
        implied = float(late["prodp"].mean())
        med_payout = float(np.median(1.0 / late["prodp"].values))
        p_binom = float(binomtest(hits, n, implied, alternative="greater").pvalue)
        d = late["allhit"].astype(float).values - late["prodp"].astype(float).values
        if n >= 2:
            mu = float(d.mean()); sd = float(d.std(ddof=1)); se = sd / math.sqrt(n)
            p_t = float(tdist.sf(mu / se, df=n - 1)) if se > 0 else (1.0 if mu <= 0 else 0.0)
        else:
            p_t = float("nan")
        p_cons = max(p_binom, p_t) if not math.isnan(p_t) else p_binom
        row.update({"hits": hits, "p_zero_miss": round(p0, 5),
                    "wilson_lo": round(wilson_lo(hits, n), 5),
                    "mean_implied": round(implied, 5), "median_payout": round(med_payout, 4),
                    "ev_per_dollar": round(p0 / implied - 1.0, 4),
                    "edge": round(p0 - implied, 5),
                    "p_binom": round(p_binom, 6),
                    "p_t": round(p_t, 6) if not math.isnan(p_t) else None,
                    "p_cons": round(p_cons, 6),
                    "folds_tested": 1, "folds_edge_pos": int(p0 > implied),
                    "min_fold_p0": round(p0, 5), "fold_detail": {"late": {"n": n, "p0": round(p0, 4),
                                                      "implied": round(implied, 4),
                                                      "edge": round(p0 - implied, 4)}}})
    else:
        row.update({"hits": 0, "p_zero_miss": None, "wilson_lo": None, "mean_implied": None,
                    "median_payout": None, "ev_per_dollar": None, "edge": None,
                    "p_binom": None, "p_t": None, "p_cons": 1.0,
                    "folds_tested": 0, "folds_edge_pos": 0, "min_fold_p0": None, "fold_detail": {}})
    return row


rt = []
# prior star cells (prior sort convention; expected cross-check values match prior reports)
t_band = pg[(pg.price >= 0.82) & (pg.price <= 0.90)]
rt.append(rd_star_cell("band_082_090_k3", build_topk_prior(t_band, 3), dict(floor=0.82, ceiling=0.90, k=3)))
rt.append(rd_star_cell("band_082_090_k5", build_topk_prior(t_band, 5), dict(floor=0.82, ceiling=0.90, k=5)))
t_clean = t_band[t_band["clean_mkt"]]
rt.append(rd_star_cell("band_clean_k3", build_topk_prior(t_clean, 3), dict(floor=0.82, ceiling=0.90, k=3, gate="clean_mkt")))
rt.append(rd_star_cell("band_clean_k5", build_topk_prior(t_clean, 5), dict(floor=0.82, ceiling=0.90, k=5, gate="clean_mkt")))
rt.append(rd_star_cell("payout_window_f085_060_080",
                       build_payout_window_prior(pg[pg.price >= 0.85], 0.60, 0.80),
                       dict(floor=0.85, window="[0.60,0.80]")))
rt.append(rd_star_cell("pool_rich_f080_R6_k4",
                       build_pool_rich_prior(pg[pg.price >= 0.80], 6, 4),
                       dict(floor=0.80, R=6, k=4)))
rt.append(rd_star_cell("proximity_t090_k3", build_proximity_prior(pg[pg.price >= 0.80], 0.90, 3),
                       dict(floor=0.80, target=0.90, k=3)))
rt.append(rd_star_cell("proximity_t090_k5", build_proximity_prior(pg[pg.price >= 0.80], 0.90, 5),
                       dict(floor=0.80, target=0.90, k=5)))
rt.append(rd_star_cell("orig_f090_k4", build_topk_prior(pg[pg.price >= 0.90], 4),
                       dict(floor=0.90, k=4)))
rt.append(rd_star_cell("modelfloor_mp080_k3", build_topk_prior(pg[pg["mp"] >= 0.80], 3),
                       dict(mp_floor=0.80, k=3)))

# =================== Red-team R3: tie-break robustness re-test of the same 10 stars ===================
rt3 = []
def tie_row(name, t_prior, t_ticker, t_stable):
    def stats(t):
        n = len(t)
        if n == 0:
            return None
        hits = int(t["allhit"].sum())
        return n, hits, hits / n, float(t["prodp"].mean())
    s_tick = stats(t_ticker)
    s_stab = stats(t_stable)
    s_pri = stats(t_prior)
    row = dict(family="R3", policy="star_tiebreak", cell=name,
               n_tickets=s_tick[0], hits=s_tick[1], p_zero_miss=round(s_tick[2], 5),
               mean_implied=round(s_tick[3], 5),
               prior_code_p0=round(s_pri[2], 5), stable_order_p0=round(s_stab[2], 5),
               ticker_p0=round(s_tick[2], 5),
               spread_pp=round(100 * (max(s_pri[2], s_tick[2], s_stab[2]) - min(s_pri[2], s_tick[2], s_stab[2])), 2),
               median_payout=round(float(np.median(1.0 / t_ticker["prodp"].values)), 4))
    n = s_tick[0]
    if n:
        p_binom = float(binomtest(s_tick[1], n, s_tick[3], alternative="greater").pvalue)
        d = t_ticker["allhit"].astype(float).values - t_ticker["prodp"].astype(float).values
        if n >= 2:
            mu = float(d.mean()); sd = float(d.std(ddof=1)); se = sd / math.sqrt(n)
            p_t = float(tdist.sf(mu / se, df=n - 1)) if se > 0 else (1.0 if mu <= 0 else 0.0)
        else:
            p_t = float("nan")
        p_cons = max(p_binom, p_t) if not math.isnan(p_t) else p_binom
        row.update({"edge": round(s_tick[2] - s_tick[3], 5),
                    "p_binom": round(p_binom, 6),
                    "p_t": round(p_t, 6) if not math.isnan(p_t) else None,
                    "p_cons": round(p_cons, 6)})
    else:
        row.update({"edge": None, "p_binom": None, "p_t": None, "p_cons": 1.0})
    return row

rt3.append(tie_row("band_082_090_k3", build_topk_prior(t_band, 3), build_topk(t_band, 3), build_topk_stable(t_band, 3)))
rt3.append(tie_row("band_082_090_k5", build_topk_prior(t_band, 5), build_topk(t_band, 5), build_topk_stable(t_band, 5)))
rt3.append(tie_row("band_clean_k3", build_topk_prior(t_clean, 3), build_topk(t_clean, 3), build_topk_stable(t_clean, 3)))
rt3.append(tie_row("band_clean_k5", build_topk_prior(t_clean, 5), build_topk(t_clean, 5), build_topk_stable(t_clean, 5)))
rt3.append(tie_row("payout_window_f085_060_080",
                   build_payout_window_prior(pg[pg.price >= 0.85], 0.60, 0.80),
                   build_payout_window_prior(pg[pg.price >= 0.85], 0.60, 0.80, tie=True),
                   build_payout_window_prior(pg[pg.price >= 0.85], 0.60, 0.80, stable=True)))
rt3.append(tie_row("pool_rich_f080_R6_k4",
                   build_pool_rich_prior(pg[pg.price >= 0.80], 6, 4),
                   build_pool_rich_prior(pg[pg.price >= 0.80], 6, 4, tie=True),
                   build_pool_rich_prior(pg[pg.price >= 0.80], 6, 4, stable=True)))
rt3.append(tie_row("proximity_t090_k3",
                   build_proximity_prior(pg[pg.price >= 0.80], 0.90, 3),
                   build_proximity_prior(pg[pg.price >= 0.80], 0.90, 3, tie=True),
                   build_proximity_prior(pg[pg.price >= 0.80], 0.90, 3, stable=True)))
rt3.append(tie_row("proximity_t090_k5",
                   build_proximity_prior(pg[pg.price >= 0.80], 0.90, 5),
                   build_proximity_prior(pg[pg.price >= 0.80], 0.90, 5, tie=True),
                   build_proximity_prior(pg[pg.price >= 0.80], 0.90, 5, stable=True)))
rt3.append(tie_row("orig_f090_k4", build_topk_prior(pg[pg.price >= 0.90], 4),
                   build_topk(pg[pg.price >= 0.90], 4), build_topk_stable(pg[pg.price >= 0.90], 4)))
rt3.append(tie_row("modelfloor_mp080_k3", build_topk_prior(pg[pg["mp"] >= 0.80], 3),
                   build_topk(pg[pg["mp"] >= 0.80], 3), build_topk_stable(pg[pg["mp"] >= 0.80], 3)))

# =================== Red-team R2: Kalshi 85-95 real-ask replication ===================
rt2 = []
def add_rt2(meta, t):
    r = eval_variant(meta, t)
    # eval_variant uses columns date/allhit/prodp/legs_used already
    rt2.append(r)

for k in [3, 4, 5]:
    add_rt2(dict(family="R2", policy="kalshi_new", kind="proximity", floor=0.85, target=0.90, k=k),
            build_proximity(kal_nhl, 0.90, k))
for tg in [0.80, 0.6667]:
    add_rt2(dict(family="R2", policy="kalshi_new", kind="adaptive_closest", floor=0.85, target=tg, k=None),
            build_adaptive_new(kal_nhl, tg, "closest"))
for k in [3, 4]:
    add_rt2(dict(family="R2", policy="kalshi_new", kind="dispersion", floor=0.85, w=0.05, k=k),
            build_dispersion(kal_nhl, 0.05, k))

# ---------- BH over main family (A-G) and red-team families separately ----------
def bh_flags(pvals):
    N = len(pvals)
    order = np.argsort(pvals)
    ranked = pvals[order]
    qvals = np.minimum.accumulate((ranked * N / np.arange(1, N + 1))[::-1])[::-1]
    qvals = np.minimum(qvals, 1.0)
    q_out = np.empty(N)
    q_out[order] = qvals
    passed = ranked <= 0.10 * np.arange(1, N + 1) / N
    kpass = int(np.max(np.where(passed)[0]) + 1) if passed.any() else 0
    bh = np.zeros(N, dtype=bool)
    if kpass:
        bh[order[:kpass]] = True
    bonf = pvals <= (0.10 / max(N, 1))
    return q_out, bh, bonf


N_main = len(rows)
p_main = np.array([r["p_cons"] if r["p_cons"] is not None else 1.0 for r in rows], dtype=float)
q_main, bh_main, bonf_main = bh_flags(p_main)
cum_main = 810 + N_main
cum_total = 810 + N_main + len(rt) + len(rt2) + len(rt3)
for i, r in enumerate(rows):
    r["q_bh"] = float(q_main[i])
    r["bh_q10"] = bool(bh_main[i])
    r["bonf"] = bool(bonf_main[i])
    r["alpha_bonf"] = 0.10 / N_main
    r["cum_family"] = cum_main
    r["alpha_cum_bonf"] = round(0.10 / cum_main, 8)

for fam_rows in (rt, rt2, rt3):
    N_f = len(fam_rows)
    p_f = np.array([r["p_cons"] if r["p_cons"] is not None else 1.0 for r in fam_rows], dtype=float)
    q_f, bh_f, bonf_f = bh_flags(p_f)
    for i, r in enumerate(fam_rows):
        r["q_bh"] = float(q_f[i])
        r["bh_q10"] = bool(bh_f[i])
        r["bonf"] = bool(bonf_f[i])
        r["alpha_bonf"] = 0.10 / N_f
        r["cum_family"] = cum_total
        r["alpha_cum_bonf"] = round(0.10 / cum_total, 8)

all_rows = rows + rt + rt2 + rt3
with open(WORK / "r1d_ledger.jsonl", "w") as f:
    for rec in all_rows:
        f.write(json.dumps(rec, default=str) + "\n")
pd.DataFrame([{k: v for k, v in r.items() if k not in ("fold_detail",)}
              for r in all_rows]).to_csv(WORK / "r1d_frontier.csv", index=False)

# ---------- freeze candidates (discovery only; main real-universe families A-G) ----------
valid = [r for r in rows
         if r["n_tickets"] >= 10 and r.get("folds_tested", 0) >= 2 and r.get("median_payout")]


def pick(cands, title):
    if not cands:
        return None
    c = sorted(cands, key=lambda r: (-r["p_zero_miss"], -r["median_payout"], -r["n_tickets"]))[0]
    d = dict(c)
    d["candidate_name"] = title
    return d


frozen = []
for title, cond in [
    ("best_p0_payout_ge_1.25", lambda r: r["median_payout"] >= 1.25),
    ("best_p0_payout_ge_1.50", lambda r: r["median_payout"] >= 1.50),
    ("best_p0_payout_ge_2.00", lambda r: r["median_payout"] >= 2.00),
]:
    c = pick([r for r in valid if cond(r)], title)
    if c:
        frozen.append(c)
for fam in list("ABCDEFG"):
    c = pick([r for r in valid if r["family"] == fam and r["median_payout"] >= 1.25],
             f"best_{fam}_ge_1.25")
    if c:
        frozen.append(c)

seen, uniq = set(), []
for c in frozen:
    key = (c["family"], c["policy"], c.get("window"), c.get("floor"), c.get("ceiling"),
           c.get("gate"), c.get("target"), c.get("w"), c.get("mode"), c.get("k"))
    if key not in seen:
        seen.add(key)
        uniq.append(c)
with open(WORK / "frozen_manifest_r1d.json", "w") as f:
    json.dump(uniq, f, indent=2, default=str)

# ---------- descriptive leg-level (discovery only; not ledger variants) ----------
desc = {}
b8095 = pg[(pg.price >= 0.80) & (pg.price < 0.95)]
desc["disc_80_95"] = {"n": int(len(b8095)), "hit": round(float(b8095.hit.mean()), 4),
                      "price": round(float(b8095.price.mean()), 4),
                      "edge": round(float(b8095.hit.mean() - b8095.price.mean()), 4)}
for gname, mask in [
    ("away", pg["is_away"]), ("home", pg["is_home"]),
    ("lead_(5,15]", pg["lead_h"].notna() & (pg["lead_h"] > 5) & (pg["lead_h"] <= 15)),
    ("band_082_090", (pg.price >= 0.82) & (pg.price <= 0.90)),
    ("band_clean", ((pg.price >= 0.82) & (pg.price <= 0.90)) & pg["clean_mkt"]),
]:
    sub = pg[mask & (pg.price >= 0.80) & (pg.price < 0.95)]
    if len(sub) == 0:
        continue
    folds = {}
    for f in ["F1", "F2", "F3"]:
        s = sub[sub.date.map(fold_of) == f]
        if len(s):
            folds[f] = {"n": int(len(s)), "edge": round(float(s.hit.mean() - s.price.mean()), 4)}
    desc[gname] = {"n": int(len(sub)), "hit": round(float(sub.hit.mean()), 4),
                   "price": round(float(sub.price.mean()), 4),
                   "edge": round(float(sub.hit.mean() - sub.price.mean()), 4),
                   "games": int(sub.game.nunique()), "folds": folds}

summary = {
    "n_variants_main": N_main,
    "n_variants_redteam": len(rt) + len(rt2) + len(rt3),
    "n_variants_redteam_r1": len(rt),
    "n_variants_redteam_r2": len(rt2),
    "n_variants_redteam_r3": len(rt3),
    "n_variants_total": N_main + len(rt) + len(rt2) + len(rt3),
    "n_nonempty": int(sum(1 for r in rows if r["n_tickets"] > 0)),
    "discovery_legs": int(len(pg)),
    "discovery_dates": int(pg.date.nunique()),
    "discovery_games": int(pg.game.nunique()),
    "kalshi_nhl_legs": int(len(kal_nhl)),
    "kalshi_nhl_dates": int(kal_nhl.date.nunique()),
    "bh_pass_main": int(bh_main.sum()),
    "bonf_pass_main": int(bonf_main.sum()),
    "bh_pass_r1": int(sum(bool(r["bh_q10"]) for r in rt)),
    "bh_pass_r2": int(sum(bool(r["bh_q10"]) for r in rt2)),
    "bh_pass_r3": int(sum(bool(r["bh_q10"]) for r in rt3)),
    "min_p_main": float(p_main.min()),
    "min_q_main": float(q_main.min()),
    "cum_family_main": cum_main,
    "cum_family_total": cum_total + len(rt3),
    "frozen_count": len(uniq),
    "runtime_s": round(time.time() - T0, 2),
}
for name, thr in [("best_ge_1_25", 1.25), ("best_ge_1_50", 1.50), ("best_ge_2_00", 2.00)]:
    cand = [r for r in valid if r["median_payout"] >= thr]
    if cand:
        b = sorted(cand, key=lambda r: (-r["p_zero_miss"], -r["median_payout"]))[0]
        summary[name] = {"family": b["family"], "policy": b["policy"], "floor": b.get("floor"),
                         "k": b.get("k"), "gate": b.get("gate"), "target": b.get("target"),
                         "w": b.get("w"), "mode": b.get("mode"), "window": b.get("window"),
                         "n": b["n_tickets"], "p0": b["p_zero_miss"], "payout": b["median_payout"],
                         "p_cons": b["p_cons"], "q": b["q_bh"], "folds_edge_pos": b["folds_edge_pos"]}
summary["r1_cells"] = [{k: r.get(k) for k in ("cell", "full_n", "full_hits", "full_p0",
                       "n_tickets", "hits", "p_zero_miss", "mean_implied", "p_cons", "q_bh",
                       "loo_min_p0", "loo_drop_date", "early_p0", "early_n")} for r in rt]
summary["r2_cells"] = [{k: r.get(k) for k in ("kind", "target", "w", "k", "n_tickets", "hits",
                       "p_zero_miss", "mean_implied", "median_payout", "p_cons", "q_bh",
                       "folds_edge_pos")} for r in rt2]
summary["r3_cells"] = [{k: r.get(k) for k in ("cell", "n_tickets", "hits", "p_zero_miss",
                       "prior_code_p0", "stable_order_p0", "ticker_p0", "spread_pp",
                       "mean_implied", "p_cons", "q_bh")} for r in rt3]
with open(WORK / "r1d_summary.json", "w") as f:
    json.dump(summary, f, indent=2, default=str)
with open(WORK / "r1d_leg_descriptive.json", "w") as f:
    json.dump(desc, f, indent=2, default=str)

print(json.dumps({k: v for k, v in summary.items() if k not in ("r1_cells", "r2_cells", "r3_cells")},
                 indent=2, default=str))
print("R3 (tie-break robustness; prior_code_p0 must equal r1 full_p0):")
for r in rt3:
    print(f"  {r['cell']:26s} n={r['n_tickets']} prior={r['prior_code_p0']} "
          f"stable={r['stable_order_p0']} ticker={r['ticker_p0']} spread={r['spread_pp']}pp "
          f"pp={r['p_cons']} q={r['q_bh']}")
print("R1 (late-half replication; full_p0 should match prior reports):")
for r in rt:
    print(f"  {r['cell']:26s} full={r['full_hits']}/{r['full_n']}={r['full_p0']} "
          f"late={r['hits']}/{r['n_tickets']}={r['p_zero_miss']} imp={r['mean_implied']} "
          f"p_cons={r['p_cons']} q={r['q_bh']} loo_min={r['loo_min_p0']} early={r['early_p0']}")
print("R2 (Kalshi asks replication):")
for r in rt2:
    print(f"  {r['kind']:16s} target={r.get('target')} w={r.get('w')} k={r.get('k')} "
          f"n={r['n_tickets']} p0={r['p_zero_miss']} imp={r['mean_implied']} "
          f"pay={r['median_payout']} p_cons={r['p_cons']} q={r['q_bh']} folds+={r['folds_edge_pos']}")
print("TOP MAIN (n>=10, payout>=1.25):")
top = sorted([r for r in valid if r["median_payout"] >= 1.25],
             key=lambda r: (-r["p_zero_miss"], -r["median_payout"]))[:16]
for b in top:
    print(f"  {b['policy']:16s} fam={b['family']} floor={b.get('floor')} k={b.get('k')} "
          f"gate={b.get('gate')} tg={b.get('target')} w={b.get('w')} mode={b.get('mode')} "
          f"win={b.get('window')} n={b['n_tickets']} p0={b['p_zero_miss']} "
          f"pay={b['median_payout']} p={b['p_cons']} q={b['q_bh']} "
          f"folds+={b['folds_edge_pos']}/{b['folds_tested']}")
print("FROZEN:")
for c in uniq:
    print(f"  {c['candidate_name']}: {c['policy']} fam={c['family']} floor={c.get('floor')} "
          f"k={c.get('k')} gate={c.get('gate')} tg={c.get('target')} w={c.get('w')} "
          f"mode={c.get('mode')} win={c.get('window')} n={c['n_tickets']} p0={c['p_zero_miss']} "
          f"pay={c['median_payout']}")
