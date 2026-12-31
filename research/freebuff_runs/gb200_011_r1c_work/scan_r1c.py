#!/usr/bin/env python3
"""00_FBQ-GB200-011-R1 refill-4 (this session): NHL C_frontier NEW variants + red-team.

Prior GB200-011 family NOT re-tested (695 variants total):
  GB200-011 (270) floor_topk/bands/kalshi, refill1 (100) nodedup/modelfloor/wide/extended-k,
  R1 refill-2 (165) edge_rank/agreement/market/adaptive/lowprice/oddk,
  R1b refill-3 (160) feature_floor/feature_adaptive/market_specific/cap2/one_per_market/twosided/agreement_clean.

NEW candidate families (107 variants, BH q=0.10 applied over these):
  A lead_window_topk    27: two-sided quote-timing windows lead_h in (0,2],(2,5],(5,15]
                            x floor {0.80,0.85,0.90} x k {3,4,5}  (prior only had lead>3 one-sided)
  B payout_window_topk   9: two-sided implied window (payout CAP, new vs one-sided adaptive)
                            floors {0.80,0.85,0.90} x implied windows [0.60,0.80],[0.50,0.6667],[0.40,0.50]
  C anchor_fill          24: tier-mix tickets: m legs >= anchor {0.93,0.95} + fill from mid [lo,0.90)
                            lo {0.80,0.82} x m {1,2} x k {3,4,5}  (composition axis, new)
  D pool_rich_topk       10: slate richness gate (>=R dedup legs before building)
                            floors {0.80,0.85} x R {6,8,10} x k {4,6} minus identical (R=6,k=6)
  E proximity_topk        6: rank by |price - target|, target {0.87,0.90} x k {3,4,5}, pool floor 0.80
                            (mid-price red-team vs top-price / lowest-price already tested)
  F rest2_topk            9: rest_days==2 gate x floor {0.80,0.85,0.90} x k {3,4,5} (rest>=3 was tested)
  G useall_cap            9: take all dedup legs up to cap {4,6,8} (min 2) x floor {0.80,0.85,0.90}
                            (fixed-k skipped small slates; adaptive used implied target; this is new)
  H band_feature          9: two-sided band [0.82,0.90] x gates {rest3, lead_gt3, clean_mkt} x k {3,4,5}
                            (interaction of refill-3 window with refill-3 feature gates, new)
  I kalshi_adaptive       4: red-team adaptive_payout on Kalshi 85-95 universe
                            floor(ask) {0.85,0.90} x target {0.80,0.6667}

Red-team family (8 variants, separate BH q=0.10 family):
  J rank_redteam_random   8: hypergeometric random-selection baseline for 8 prior best cells --
                            tests whether the RANKING (top-price / edge-rank) beats drawing a
                            random k-subset from the same game-deduped pool (closed form
                            C(h,k)/C(N,k) per slate; no Monte Carlo). New null vs prior
                            p-vs-implied tests; observed side cross-checks prior reported P0.

Discovery only; holdout (is_holdout==1, 2026-12-28/29) excluded until freeze, scored once
in eval_holdout_r1c.py. No bootstrap/Monte-Carlo; closed-form p-values only (CoS-108).
"""
import json, math, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest, t as tdist, norm

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_r1c_work")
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

kal = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kal_nhl = kal[(kal.sport == "NHL") & (kal.quote_minutes_before_start > 0)].copy()
kal_nhl["date"] = kal_nhl["date"].astype(str)
kal_nhl["game"] = kal_nhl["game"].astype(str)
kal_nhl["hit"] = kal_nhl["outcome_hit"].astype(int)
kal_nhl["price"] = kal_nhl["ask"].astype(float)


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


def dedup_sort(g, rank_col, ascending=False, tie_col=None):
    if tie_col is not None:
        g = g.sort_values([rank_col, tie_col], ascending=[ascending, True])
    else:
        g = g.sort_values(rank_col, ascending=ascending)
    return g.drop_duplicates(subset=["game"], keep="first")


def build_tickets(pool, k, rank_col="price", tie_col=None):
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "legs_used"])
    for date, g in pool.groupby("date"):
        g = dedup_sort(g, rank_col, tie_col=tie_col)
        if len(g) < k:
            continue
        t = g.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t))})
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def build_adaptive(pool, target, rank_col="price", min_k=2, max_k=10, tie_col=None):
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "legs_used"])
    for date, g in pool.groupby("date"):
        g = dedup_sort(g, rank_col, tie_col=tie_col)
        if len(g) < min_k:
            continue
        chosen, prodp = [], 1.0
        for _, r in g.head(max_k).iterrows():
            chosen.append(r)
            prodp *= float(np.clip(r["price"], 0.01, 0.999))
            if len(chosen) >= min_k and prodp <= target:
                break
        if prodp > target:
            continue
        rows.append({"date": date, "allhit": int(min(int(c["hit"]) for c in chosen)),
                     "prodp": prodp, "legs_used": len(chosen)})
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def build_payout_window(pool, lo, hi, min_k=2, max_k=10):
    """Add price-rank dedup legs until implied <= hi (payout >= 1/hi); require implied >= lo."""
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "legs_used"])
    for date, g in pool.groupby("date"):
        g = dedup_sort(g, "price")
        if len(g) < min_k:
            continue
        chosen, prodp = [], 1.0
        for _, r in g.head(max_k).iterrows():
            chosen.append(r)
            prodp *= float(np.clip(r["price"], 0.01, 0.999))
            if len(chosen) >= min_k and prodp <= hi:
                break
        if prodp > hi or prodp < lo or len(chosen) < min_k:
            continue
        rows.append({"date": date, "allhit": int(min(int(c["hit"]) for c in chosen)),
                     "prodp": prodp, "legs_used": len(chosen)})
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def build_anchor_fill(pool, anchor, lo, hi, m, k):
    """Tier mix: m legs >= anchor (top price, dedup game) + (k-m) legs from [lo, hi)."""
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "legs_used"])
    for date, g in pool.groupby("date"):
        anc = dedup_sort(g[g["price"] >= anchor], "price")
        if len(anc) < m:
            continue
        a = anc.head(m)
        mid = dedup_sort(g[(g["price"] >= lo) & (g["price"] < hi)], "price")
        mid = mid[~mid["game"].isin(set(a["game"]))]
        if len(mid) < k - m:
            continue
        t = pd.concat([a, mid.head(k - m)])
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t))})
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def build_proximity(pool, target, k):
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "legs_used"])
    pool = pool.copy()
    pool["absdiff"] = (pool["price"] - target).abs()
    for date, g in pool.groupby("date"):
        g = g.sort_values(["absdiff", "price"], ascending=[True, False])
        g = g.drop_duplicates(subset=["game"], keep="first")
        if len(g) < k:
            continue
        t = g.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t))})
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


def build_useall(pool, cap, min_k=2):
    rows = []
    if len(pool) == 0:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "legs_used"])
    for date, g in pool.groupby("date"):
        g = dedup_sort(g, "price")
        n = min(cap, len(g))
        if n < min_k:
            continue
        t = g.head(n)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t))})
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used"])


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
        d = t["allhit"].values.astype(float) - t["prodp"].values
        if n >= 2:
            mu = float(d.mean())
            sd = float(d.std(ddof=1))
            se = sd / math.sqrt(n)
            p_t = float(tdist.sf(mu / se, df=n - 1)) if se > 0 else (1.0 if mu <= 0 else 0.0)
        else:
            p_t = float("nan")
        p_cons = max(p_binom, p_t) if not math.isnan(p_t) else p_binom
        row.update({
            "hits": hits, "p_zero_miss": round(p0, 5),
            "wilson_lo": round(wilson_lo(hits, n), 5),
            "mean_implied": round(implied, 5),
            "median_payout": round(med_payout, 4),
            "ev_per_dollar": round(float((t["allhit"] / t["prodp"]).mean() - 1), 5),
            "edge": round(p0 - implied, 5),
            "p_binom": round(p_binom, 6),
            "p_t": round(p_t, 6) if not math.isnan(p_t) else None,
            "p_cons": round(p_cons, 6),
        })
    else:
        row.update({
            "hits": 0, "p_zero_miss": None, "wilson_lo": None, "mean_implied": None,
            "median_payout": None, "ev_per_dollar": None, "edge": None,
            "p_binom": None, "p_t": None, "p_cons": 1.0,
        })
    f_std = fold_stats(t)
    row["folds_tested"] = len(f_std)
    row["folds_edge_pos"] = sum(1 for v in f_std.values() if v["edge"] > 0)
    row["min_fold_p0"] = min((v["p0"] for v in f_std.values()), default=None)
    row["fold_detail"] = f_std
    return row


rows = []
def add(meta, t):
    rows.append(eval_variant(meta, t))

# ---------- A lead_window_topk ----------
for lo, hi in [(0.0, 2.0), (2.0, 5.0), (5.0, 15.0)]:
    lw = pg["lead_h"].notna() & (pg["lead_h"] > lo) & (pg["lead_h"] <= hi)
    for fl in [0.80, 0.85, 0.90]:
        pool = pg[lw & (pg.price >= fl)]
        for k in [3, 4, 5]:
            add(dict(family="A", policy="lead_window_topk", window=f"({lo},{hi}]",
                     floor=fl, k=k), build_tickets(pool, k, tie_col="tie"))

# ---------- B payout_window_topk ----------
for fl in [0.80, 0.85, 0.90]:
    pool = pg[pg.price >= fl]
    for wlo, whi in [(0.60, 0.80), (0.50, 0.6667), (0.40, 0.50)]:
        add(dict(family="B", policy="payout_window_topk", window=f"[{wlo},{whi}]",
                 floor=fl, k=None), build_payout_window(pool, wlo, whi))

# ---------- C anchor_fill ----------
for anchor in [0.93, 0.95]:
    for lo in [0.80, 0.82]:
        pool = pg[((pg.price >= lo) & (pg.price < 0.90)) | (pg.price >= anchor)]
        for m in [1, 2]:
            for k in [3, 4, 5]:
                add(dict(family="C", policy="anchor_fill", anchor=anchor, floor=lo,
                         ceiling=0.90, m=m, k=k), build_anchor_fill(pool, anchor, lo, 0.90, m, k))

# ---------- D pool_rich_topk ----------
for fl in [0.80, 0.85]:
    base_pool = pg[pg.price >= fl]
    for R in [6, 8, 10]:
        for k in [4, 6]:
            if R == 6 and k == 6:
                continue  # identical to prior floor_topk (R=6,k=6)
            trows = []
            for date, g in base_pool.groupby("date"):
                gd = dedup_sort(g, "price")
                if len(gd) >= R and len(gd) >= k:
                    t = gd.head(k)
                    trows.append({"date": date, "allhit": int(t["hit"].min()),
                                  "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                                  "legs_used": int(len(t))})
            t = pd.DataFrame(trows, columns=["date", "allhit", "prodp", "legs_used"])
            add(dict(family="D", policy="pool_rich_topk", floor=fl, minpool=R, k=k), t)

# ---------- E proximity_topk ----------
for target in [0.87, 0.90]:
    pool = pg[pg.price >= 0.80]
    for k in [3, 4, 5]:
        add(dict(family="E", policy="proximity_topk", target=target, floor=0.80, k=k),
            build_proximity(pool, target, k))

# ---------- F rest2_topk ----------
rest2 = pg["rest_days"] == 2
for fl in [0.80, 0.85, 0.90]:
    pool = pg[rest2 & (pg.price >= fl)]
    for k in [3, 4, 5]:
        add(dict(family="F", policy="rest2_topk", gate="rest==2", floor=fl, k=k),
            build_tickets(pool, k, tie_col="tie"))

# ---------- G useall_cap ----------
for fl in [0.80, 0.85, 0.90]:
    pool = pg[pg.price >= fl]
    for cap in [4, 6, 8]:
        add(dict(family="G", policy="useall_cap", floor=fl, cap=cap, k=None),
            build_useall(pool, cap))

# ---------- H band_feature ----------
band = pg[(pg.price >= 0.82) & (pg.price <= 0.90)]
gates = {"rest3": band["rest3"], "lead_gt3": band["lead_gt3"], "clean_mkt": band["clean_mkt"]}
for gname, mask in gates.items():
    pool = band[mask]
    for k in [3, 4, 5]:
        add(dict(family="H", policy="band_feature", gate=gname, floor=0.82, ceiling=0.90, k=k),
            build_tickets(pool, k, tie_col="tie"))

# ---------- I kalshi_adaptive (red-team on wider real-ask universe) ----------
for fl in [0.85, 0.90]:
    pool = kal_nhl[kal_nhl.ask >= fl]
    for target in [0.80, 0.6667]:
        add(dict(family="I", policy="kalshi_adaptive", source="kalshi_85_95",
                 floor=fl, target=target, k=None), build_adaptive(pool, target))

# ---------- J rank_redteam_random (separate BH family) ----------
from math import comb
pg["mp_minus_price"] = pg["mp"] - pg["price"]

def rank_redteam(meta, pool, k, rank_col, ascending=False, tie_col=None):
    obs, prand, per_slate = [], [], []
    for date, g in pool.groupby("date"):
        g2 = dedup_sort(g, rank_col, ascending=ascending, tie_col=tie_col)
        if len(g2) < k:
            continue
        t = g2.head(k)
        o = int(t["hit"].min())
        N = len(g2)
        h = int(g2["hit"].sum())
        pr = (comb(h, k) / comb(N, k)) if h >= k else 0.0
        obs.append(o)
        prand.append(pr)
        per_slate.append({"date": date, "obs": o, "p_rand": round(pr, 4),
                          "pool_N": N, "pool_hits": h, "k": k})
    n = len(obs)
    row = dict(meta)
    row["n_tickets"] = n
    row["n_dates"] = n
    row["mean_legs"] = k
    if n:
        hits = int(sum(obs))
        p0 = hits / n
        mean_pr = float(np.mean(prand))
        # implied for reference: mean product of chosen leg prices (same as prior cell)
        imps = []
        for date, g in pool.groupby("date"):
            g2 = dedup_sort(g, rank_col, ascending=ascending, tie_col=tie_col)
            if len(g2) >= k:
                imps.append(float(np.prod(g2.head(k)["price"].clip(0.01, 0.999))))
        implied = float(np.mean(imps))
        med_payout = float(np.median(1.0 / np.array(imps)))
        p_binom = float(binomtest(hits, n, mean_pr, alternative="greater").pvalue)
        d = np.array(obs, dtype=float) - np.array(prand)
        if n >= 2:
            mu = float(d.mean())
            sd = float(d.std(ddof=1))
            se = sd / math.sqrt(n)
            p_t = float(tdist.sf(mu / se, df=n - 1)) if se > 0 else (1.0 if mu <= 0 else 0.0)
        else:
            p_t = float("nan")
        p_cons = max(p_binom, p_t) if not math.isnan(p_t) else p_binom
        f_std = {}
        for f in sorted({fold_of(x) for x in [s["date"] for s in per_slate]}):
            xs = [s for s in per_slate if fold_of(s["date"]) == f]
            f_std[f] = {"n": len(xs),
                        "p0": round(float(np.mean([s["obs"] for s in xs])), 4),
                        "p_rand": round(float(np.mean([s["p_rand"] for s in xs])), 4),
                        "delta": round(float(np.mean([s["obs"] - s["p_rand"] for s in xs])), 4)}
        row.update({
            "hits": hits, "p_zero_miss": round(p0, 5), "mean_implied": round(implied, 5),
            "median_payout": round(med_payout, 4),
            "p_rand_mean": round(mean_pr, 5),
            "delta_vs_random": round(p0 - mean_pr, 5),
            "p_binom_vs_random": round(p_binom, 6),
            "p_t_vs_random": round(p_t, 6) if not math.isnan(p_t) else None,
            "p_cons": round(p_cons, 6),
            "folds_tested": len(f_std),
            "folds_edge_pos": sum(1 for v in f_std.values() if v["delta"] > 0),
            "fold_detail": f_std,
            "per_slate": per_slate,
        })
    else:
        row.update({"hits": 0, "p_zero_miss": None, "mean_implied": None,
                    "median_payout": None, "p_rand_mean": None, "delta_vs_random": None,
                    "p_binom_vs_random": None, "p_t_vs_random": None, "p_cons": 1.0,
                    "folds_tested": 0, "folds_edge_pos": 0, "fold_detail": {}})
    return row

def mp_col():
    return pg["mp"]

redteam = []
# a-d: prior price-floor cells
for fl, k, tag in [(0.90, 4, "orig_f090_k4"), (0.80, 4, "orig_f080_k4"),
                   (0.85, 3, "orig_f085_k3"), (0.80, 8, "orig_f080_k8")]:
    pool = pg[pg.price >= fl]
    redteam.append(rank_redteam(dict(family="J", policy="rank_redteam_random", cell=tag,
                                     floor=fl, k=k, rank="price"), pool, k, "price"))
# e: modelfloor (refill1 best)
pool = pg[pg.mp >= 0.80]
redteam.append(rank_redteam(dict(family="J", policy="rank_redteam_random", cell="modelfloor_f080_k3",
                                 floor=0.80, k=3, rank="price", mp_floor=0.80), pool, 3, "price"))
# f-g: two-sided band (refill-3 best)
pool = pg[(pg.price >= 0.82) & (pg.price <= 0.90)]
for k, tag in [(3, "band_082_090_k3"), (5, "band_082_090_k5")]:
    redteam.append(rank_redteam(dict(family="J", policy="rank_redteam_random", cell=tag,
                                     floor=0.82, ceiling=0.90, k=k, rank="price"),
                                pool, k, "price", tie_col="tie"))
# h: edge_rank (refill-2 best n>=10)
redteam.append(rank_redteam(dict(family="J", policy="rank_redteam_random", cell="edge_rank_f085_k2",
                                 floor=0.85, k=2, rank="mp-price"),
                            pg[(pg.price >= 0.85) & pg["mp"].notna()], 2, "mp_minus_price"))

# ---------- BH over main family (A-I) and red-team family (J) separately ----------
N_main = len(rows)
p_main = np.array([r["p_cons"] if r["p_cons"] is not None else 1.0 for r in rows], dtype=float)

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

q_main, bh_main, bonf_main = bh_flags(p_main)
cum_family = 695 + N_main + len(redteam)
alpha_cum = 0.10 / cum_family
for i, r in enumerate(rows):
    r["q_bh"] = float(q_main[i])
    r["bh_q10"] = bool(bh_main[i])
    r["bonf"] = bool(bonf_main[i])
    r["alpha_bonf"] = 0.10 / N_main
    r["cum_family"] = cum_family
    r["alpha_cum_bonf"] = round(alpha_cum, 8)

N_rt = len(redteam)
p_rt = np.array([r["p_cons"] for r in redteam], dtype=float)
q_rt, bh_rt, bonf_rt = bh_flags(p_rt)
for i, r in enumerate(redteam):
    r["q_bh"] = float(q_rt[i])
    r["bh_q10"] = bool(bh_rt[i])
    r["bonf"] = bool(bonf_rt[i])
    r["alpha_bonf"] = 0.10 / N_rt

all_rows = rows + redteam
with open(WORK / "r1c_ledger.jsonl", "w") as f:
    for rec in all_rows:
        f.write(json.dumps(rec, default=str) + "\n")
pd.DataFrame([{k: v for k, v in r.items() if k not in ("fold_detail", "per_slate")}
              for r in all_rows]).to_csv(WORK / "r1c_frontier.csv", index=False)

# ---------- freeze candidates (discovery only; real-universe families A-H) ----------
real_rows = [r for r in rows if r["family"] in list("ABCDEFGH")]
valid = [r for r in real_rows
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
for fam in list("ABCDEFGH"):
    c = pick([r for r in valid if r["family"] == fam and r["median_payout"] >= 1.25],
             f"best_{fam}_ge_1.25")
    if c:
        frozen.append(c)

seen, uniq = set(), []
for c in frozen:
    key = (c["policy"], c.get("window"), c.get("floor"), c.get("ceiling"), c.get("anchor"),
           c.get("m"), c.get("minpool"), c.get("cap"), c.get("target"), c.get("gate"),
           c.get("k"), c.get("family"))
    if key not in seen:
        seen.add(key)
        uniq.append(c)
with open(WORK / "frozen_manifest_r1c.json", "w") as f:
    json.dump(uniq, f, indent=2, default=str)

# ---------- descriptive leg-level (not ledger variants) ----------
desc = {}
d8095 = pg[(pg.price >= 0.80) & (pg.price < 0.95)]
desc["disc_80_95"] = {"n": int(len(d8095)), "hit": round(float(d8095.hit.mean()), 4),
                      "price": round(float(d8095.price.mean()), 4),
                      "edge": round(float(d8095.hit.mean() - d8095.price.mean()), 4)}
for gname, mask in [("rest2", pg["rest_days"] == 2), ("rest3", pg["rest3"]),
                    ("lead_(0,2]", pg["lead_h"].notna() & (pg["lead_h"] <= 2)),
                    ("lead_(2,5]", pg["lead_h"].notna() & (pg["lead_h"] > 2) & (pg["lead_h"] <= 5)),
                    ("lead_(5,15]", pg["lead_h"].notna() & (pg["lead_h"] > 5)),
                    ("band_082_090", (pg.price >= 0.82) & (pg.price <= 0.90)),
                    ("anchor_ge_093", pg.price >= 0.93), ("anchor_ge_095", pg.price >= 0.95)]:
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
    "n_variants_redteam": N_rt,
    "n_variants_total": N_main + N_rt,
    "n_nonempty": int(sum(1 for r in rows if r["n_tickets"] > 0)),
    "discovery_legs": int(len(pg)),
    "discovery_dates": int(pg.date.nunique()),
    "discovery_games": int(pg.game.nunique()),
    "kalshi_nhl_legs": int(len(kal_nhl)),
    "kalshi_nhl_dates": int(kal_nhl.date.nunique()),
    "bh_pass_main": int(bh_main.sum()),
    "bonf_pass_main": int(bonf_main.sum()),
    "bh_pass_redteam": int(bh_rt.sum()),
    "min_p_main": float(p_main.min()),
    "min_q_main": float(q_main.min()),
    "cum_family": cum_family,
    "frozen_count": len(uniq),
    "best_ge_1_25": None,
    "best_ge_1_50": None,
    "best_ge_2_00": None,
    "runtime_s": round(time.time() - T0, 2),
}
for name, thr in [("best_ge_1_25", 1.25), ("best_ge_1_50", 1.50), ("best_ge_2_00", 2.00)]:
    cand = [r for r in valid if r["median_payout"] >= thr]
    if cand:
        b = sorted(cand, key=lambda r: (-r["p_zero_miss"], -r["median_payout"]))[0]
        summary[name] = {"policy": b["policy"], "family": b["family"],
                         "floor": b.get("floor"), "k": b.get("k"), "window": b.get("window"),
                         "gate": b.get("gate"), "n": b["n_tickets"], "p0": b["p_zero_miss"],
                         "payout": b["median_payout"], "p_cons": b["p_cons"], "q": b["q_bh"],
                         "folds_edge_pos": b["folds_edge_pos"]}
summary["redteam"] = [
    {"cell": r["cell"], "n": r["n_tickets"], "obs_p0": r["p_zero_miss"],
     "p_rand_mean": r.get("p_rand_mean"), "delta": r.get("delta_vs_random"),
     "p_cons": r["p_cons"], "q": r["q_bh"], "bh": r["bh_q10"],
     "prior_implied_ref": r.get("mean_implied")}
    for r in redteam]
with open(WORK / "r1c_summary.json", "w") as f:
    json.dump(summary, f, indent=2, default=str)
with open(WORK / "r1c_leg_descriptive.json", "w") as f:
    json.dump(desc, f, indent=2, default=str)

print(json.dumps({k: v for k, v in summary.items() if k != "redteam"}, indent=2, default=str))
print("REDTEAM:")
for r in summary["redteam"]:
    print(" ", r)
print("TOP MAIN (n>=10, payout>=1.25):")
top = sorted([r for r in valid if r["median_payout"] >= 1.25],
             key=lambda r: (-r["p_zero_miss"], -r["median_payout"]))[:12]
for b in top:
    print(f"  {b['policy']:20s} fam={b['family']} floor={b.get('floor')} k={b.get('k')} "
          f"gate={b.get('gate')} window={b.get('window')} n={b['n_tickets']} p0={b['p_zero_miss']} "
          f"pay={b['median_payout']} p={b['p_cons']} q={b['q_bh']} folds+={b['folds_edge_pos']}/{b['folds_tested']}")
