#!/usr/bin/env python3
"""00_FBQ-GB200-011-R3 (refill pass 3 of GB200-011 C_frontier, NHL only): NEW variants + red-team.

Prior GB200-011 family (1,018 variants, NOT re-tested):
  GB200-011 (270), refill1 (100), R1/refill2 (165), R1b/refill3 (160),
  R1c/refill4 (115), R1d/refill5 (94), R2 main (97) + R2 red-team (17).

NEW main families (63 variants; BH q=0.10 over these):
  A slate_size_gate     12: floor {0.80,0.85} x min slate games G {3,4,5} x k {3,4}
  B side_gate           12: side {no,yes} x floor {0.80,0.85} x k {3,4,5}
  C b2b_combo           12: gate {both(b2b&opp_b2b), either(b2b|opp_b2b)}
                            x floor {0.80,0.85} x k {3,4,5}
  D band_lead_rank      12: window {[0.82,0.90),[0.80,0.91)} x lead_h rank
                            {latest_first,earliest_first} x k {3,4,5}
  E adaptive_band        6: band [0.82,0.90) x gate {all,clean_mkt}
                            x target implied {0.80,0.6667,0.50}
  F slate_quality_gate   6: floor 0.80, require kth-highest leg price >= q
                            {0.85,0.88,0.90} x k {3,4}
  G band_b2b             3: band [0.82,0.90) & either b2b x k {3,4,5}

Red-team families (13 variants; separate BH q=0.10):
  R1 kalshi_band_window  3: Kalshi real-ask band [0.82,0.90) top-price k {3,4,5}
  R2 random_selection_null 4: exact analytic null (uniform random k distinct
                            games, 1 random leg/game) vs top-price on 4 key cells
  R3 latehalf_loso       6: late-half (date>=2026-12-01) + leave-one-date-out
                            re-check of 6 prior/R2 star cells

Discovery only; holdout (is_holdout==1, 2026-12-28/29) excluded until freeze, scored
once in eval_holdout_r3.py. No bootstrap/Monte-Carlo; closed-form p-values only.
"""
import json, math, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest, t as tdist

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_r3_work")
WORK.mkdir(parents=True, exist_ok=True)
T0 = time.time()

legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
real_disc = legs[(legs.sport == "nhl") & (legs.is_holdout == 0)]
pg = real_disc[real_disc.live != True].copy()
pg["date"] = pg["placed_date"].astype(str)
pg["game"] = pg["game_key"].astype(str)
pg["mp"] = pg["cal_p"].fillna(pg["model_p"])
pg["tie"] = pg["market_ticker"].astype(str)
pg["clean_mkt"] = ~pg["mtype"].isin(["spread", "team_total", "prop_ast", "moneyline"])
pg["b2b_f"] = pg["b2b"].fillna(False).astype(bool)
pg["opp_b2b_f"] = pg["opp_b2b"].fillna(False).astype(bool)
pg["b2b_either"] = pg["b2b_f"] | pg["opp_b2b_f"]
pg["b2b_both"] = pg["b2b_f"] & pg["opp_b2b_f"]

kal = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kal_nhl = kal[(kal.sport == "NHL") & (kal.quote_minutes_before_start > 0)].copy()
kal_nhl["date"] = kal_nhl["date"].astype(str)
kal_nhl["game"] = kal_nhl["game"].astype(str)
kal_nhl["hit"] = kal_nhl["outcome_hit"].astype(int)
kal_nhl["price"] = kal_nhl["ask"].astype(float)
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


def _finish(rows):
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "legs_used", "primary_game"])


def build_topk(pool, k, rank_col="price", ascending=False):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = g.sort_values([rank_col, "tie"], ascending=[ascending, True]).drop_duplicates(
            subset=["game"], keep="first")
        if len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t)),
                     "primary_game": str(t.loc[t["price"].idxmin(), "game"])})
    return _finish(rows)


def build_slate_size(pool, G, k):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
            subset=["game"], keep="first")
        if g2["game"].nunique() < G or len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t)),
                     "primary_game": str(t.loc[t["price"].idxmin(), "game"])})
    return _finish(rows)


def build_band_lead(pool, k, ascending):
    p = pool[pool["lead_h"].notna()]
    rows = []
    for date, g in p.groupby("date"):
        g2 = g.sort_values(["lead_h", "tie"], ascending=[ascending, True]).drop_duplicates(
            subset=["game"], keep="first")
        if len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t)),
                     "primary_game": str(t.loc[t["price"].idxmin(), "game"])})
    return _finish(rows)


def build_adaptive(pool, target, min_k=2, max_k=10):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
            subset=["game"], keep="first")
        if len(g2) < min_k:
            continue
        chosen, prodp = [], 1.0
        for _, r in g2.head(max_k).iterrows():
            chosen.append(r)
            prodp *= float(np.clip(r["price"], 0.01, 0.999))
            if len(chosen) >= min_k and prodp <= target:
                break
        if prodp > target or len(chosen) < min_k:
            continue
        rows.append({"date": date, "allhit": int(min(int(x["hit"]) for x in chosen)),
                     "prodp": prodp, "legs_used": len(chosen),
                     "primary_game": str(min(chosen, key=lambda r: r["price"])["game"])})
    return _finish(rows)


def build_slate_quality(pool, q, k):
    rows = []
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
                     "legs_used": int(len(t)),
                     "primary_game": str(t.loc[t["price"].idxmin(), "game"])})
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
            "min_fold_p0": round(min(v["p0"] for v in f_std.values()), 4) if f_std else None,
            "fold_detail": f_std,
        })
    else:
        row.update({"hits": 0, "p_zero_miss": None, "wilson_lo": None, "mean_implied": None,
                    "median_payout": None, "ev_per_dollar": None, "edge": None,
                    "p_binom": 1.0, "p_t": None, "p_cons": 1.0, "folds_tested": 0,
                    "folds_edge_pos": 0, "min_fold_p0": None, "fold_detail": {}})
    return row


def bh_adjust(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    q = np.empty(m)
    prev = 1.0
    for rank_rev, idx in enumerate(order[::-1]):
        rank = m - rank_rev
        val = min(prev, pvals[idx] * m / rank)
        q[idx] = val
        prev = val
    return q


def add_bh(rows, prefix="q_bh", alpha=0.10):
    p = np.array([1.0 if r["p_cons"] is None else float(r["p_cons"]) for r in rows])
    q = bh_adjust(p)
    for r, pv, qv in zip(rows, p, q):
        r[prefix] = round(float(qv), 6)
        r["bh_pass"] = bool(qv <= alpha)
        r["bonferroni_pass"] = bool(pv <= alpha / len(rows))
    return rows


# ---------------- build discovery variants ----------------
main_rows = []

# A slate_size_gate
for floor in [0.80, 0.85]:
    pool = pg[pg["price"] >= floor]
    for G in [3, 4, 5]:
        for k in [3, 4]:
            t = build_slate_size(pool, G, k)
            meta = {"family": "A", "policy": "slate_size_gate", "floor": floor, "min_games": G,
                    "k": k, "rank": "price", "dedup": "game"}
            main_rows.append(eval_variant(meta, t))

# B side_gate
for side in ["no", "yes"]:
    for floor in [0.80, 0.85]:
        pool = pg[(pg["price"] >= floor) & (pg["side"] == side)]
        for k in [3, 4, 5]:
            t = build_topk(pool, k)
            meta = {"family": "B", "policy": "side_gate", "side": side, "floor": floor,
                    "k": k, "rank": "price", "dedup": "game"}
            main_rows.append(eval_variant(meta, t))

# C b2b_combo
for gate_col, gate_name in [("b2b_both", "both"), ("b2b_either", "either")]:
    for floor in [0.80, 0.85]:
        pool = pg[(pg["price"] >= floor) & pg[gate_col]]
        for k in [3, 4, 5]:
            t = build_topk(pool, k)
            meta = {"family": "C", "policy": "b2b_combo", "gate": gate_name, "floor": floor,
                    "k": k, "rank": "price", "dedup": "game"}
            main_rows.append(eval_variant(meta, t))

# D band_lead_rank
for floor, ceiling in [(0.82, 0.90), (0.80, 0.91)]:
    pool = pg[(pg["price"] >= floor) & (pg["price"] < ceiling)]
    for direction, asc in [("latest_first", True), ("earliest_first", False)]:
        for k in [3, 4, 5]:
            t = build_band_lead(pool, k, asc)
            meta = {"family": "D", "policy": "band_lead_rank", "floor": floor,
                    "ceiling": ceiling, "direction": direction, "k": k,
                    "rank": "lead_h", "dedup": "game"}
            main_rows.append(eval_variant(meta, t))

# E adaptive_band
band_pool = pg[(pg["price"] >= 0.82) & (pg["price"] < 0.90)]
for gate_name, pool in [("all", band_pool), ("clean_mkt", band_pool[band_pool["clean_mkt"]])]:
    for target in [0.80, 0.6667, 0.50]:
        t = build_adaptive(pool, target)
        meta = {"family": "E", "policy": "adaptive_band", "floor": 0.82, "ceiling": 0.90,
                "gate": gate_name, "target": target, "rank": "price", "dedup": "game"}
        main_rows.append(eval_variant(meta, t))

# F slate_quality_gate
pool80 = pg[pg["price"] >= 0.80]
for q in [0.85, 0.88, 0.90]:
    for k in [3, 4]:
        t = build_slate_quality(pool80, q, k)
        meta = {"family": "F", "policy": "slate_quality_gate", "floor": 0.80, "q": q,
                "k": k, "rank": "price", "dedup": "game"}
        main_rows.append(eval_variant(meta, t))

# G band_b2b
band_either = band_pool[band_pool["b2b_either"]]
for k in [3, 4, 5]:
    t = build_topk(band_either, k)
    meta = {"family": "G", "policy": "band_b2b", "floor": 0.82, "ceiling": 0.90,
            "gate": "either", "k": k, "rank": "price", "dedup": "game"}
    main_rows.append(eval_variant(meta, t))

n_main = len(main_rows)
main_rows = add_bh(main_rows)

# ---------------- red-team families ----------------
rt_rows = []

# R1 kalshi_band_window
kal_band = kal_nhl[(kal_nhl["price"] >= 0.82) & (kal_nhl["price"] < 0.90)]
for k in [3, 4, 5]:
    t = build_topk(kal_band, k)
    meta = {"family": "R1", "policy": "kalshi_band_window", "floor": 0.82, "ceiling": 0.90,
            "k": k, "rank": "ask", "dedup": "game", "source": "kalshi_legs_85_95"}
    rt_rows.append(eval_variant(meta, t))


# R2 exact random-selection null vs top-price
def ek_mean(a_arr, k):
    """Exact mean over k-subsets of product(a_i) = e_k(a)/C(len(a),k)."""
    G = len(a_arr)
    if G < k:
        return None
    dp = np.zeros(k + 1)
    dp[0] = 1.0
    for a in a_arr:
        for j in range(k, 0, -1):
            dp[j] += dp[j - 1] * a
    c = math.comb(G, k) if hasattr(math, "comb") else math.factorial(G) / (
        math.factorial(k) * math.factorial(G - k))
    return float(dp[k] / c)


def poisson_binomial_sf(ps, obs):
    """Exact P(sum Bernoulli(ps) >= obs) by DP convolution (closed form)."""
    dp = np.array([1.0])
    for p in ps:
        dp = np.concatenate([dp * (1 - p), [0.0]]) + np.concatenate([[0.0], dp * p])
    return float(dp[obs:].sum()) if obs < len(dp) else 0.0


def random_null(pool, k, label):
    rows = build_topk(pool, k)
    # per-slate null expectation
    ps = []
    for date, g in pool.groupby("date"):
        games = g.groupby("game").agg(n=("hit", "size"), h=("hit", "sum"))
        if len(games) < k:
            continue
        a = (games["h"] / games["n"]).values
        p_s = ek_mean(a, k)
        if p_s is not None:
            ps.append(p_s)
    # align with observed slates (same set)
    obs = int(rows["allhit"].sum()) if len(rows) else 0
    n = len(rows)
    if n == 0:
        return {"family": "R2", "policy": "random_selection_null", "cell": label, "k": k,
                "n_tickets": 0, "hits": 0, "p_zero_miss": None, "mean_implied": None,
                "median_payout": None, "p_cons": 1.0, "null_expected_p0": None,
                "p_null_ge_obs": 1.0, "folds_tested": 0, "folds_edge_pos": 0}
    p_null_total = poisson_binomial_sf(ps, obs)
    return {"family": "R2", "policy": "random_selection_null", "cell": label, "k": k,
            "n_tickets": int(n), "hits": int(obs),
            "p_zero_miss": round(obs / n, 5),
            "mean_implied": round(float(rows["prodp"].mean()), 5),
            "median_payout": round(float(np.median(1.0 / rows["prodp"].values)), 4),
            "null_expected_p0": round(float(np.mean(ps)), 5),
            "p_null_ge_obs": round(p_null_total, 6),
            "p_cons": round(p_null_total, 6),
            "folds_tested": 0, "folds_edge_pos": 0}


null_specs = [
    ("band_082_090_k3", lambda: (pg[(pg["price"] >= 0.82) & (pg["price"] < 0.90)], 3)),
    ("band_082_090_k5", lambda: (pg[(pg["price"] >= 0.82) & (pg["price"] < 0.90)], 5)),
    ("floor080_k3", lambda: (pg[pg["price"] >= 0.80], 3)),
    ("floor085_k3", lambda: (pg[pg["price"] >= 0.85], 3)),
]
for label, fn in null_specs:
    pool, k = fn()
    rt_rows.append(random_null(pool, k, label))

# R3 late-half + leave-one-date-out re-check of 6 prior/R2 star cells
def latehalf_loso(t, label):
    if len(t) == 0:
        return {"family": "R3", "policy": "latehalf_loso", "cell": label, "n_tickets": 0,
                "hits": 0, "p_zero_miss": None, "mean_implied": None, "median_payout": None,
                "p_cons": 1.0}
    full_p0 = float(t["allhit"].mean())
    late = t[t["date"] >= "2026-12-01"]
    ll_n = int(len(late))
    ll_p0 = float(late["allhit"].mean()) if ll_n else None
    ll_imp = float(late["prodp"].mean()) if ll_n else None
    # leave-one-date-out min P0
    loso = []
    for d in sorted(t["date"].unique()):
        sub = t[t["date"] != d]
        if len(sub):
            loso.append(float(sub["allhit"].mean()))
    loso_min = min(loso) if loso else None
    # full p_cons via same eval
    base = eval_variant({"family": "R3", "policy": "latehalf_loso", "cell": label}, t)
    base.update({"late_n": ll_n, "late_p0": round(ll_p0, 4) if ll_p0 is not None else None,
                 "late_implied": round(ll_imp, 4) if ll_imp is not None else None,
                 "loso_min_p0": round(loso_min, 4) if loso_min is not None else None,
                 "loso_max_p0": round(max(loso), 4) if loso else None})
    return base


star_cells = [
    ("band_082_090_k3",
     lambda: build_topk(pg[(pg["price"] >= 0.82) & (pg["price"] < 0.90)], 3)),
    ("band_082_090_k5",
     lambda: build_topk(pg[(pg["price"] >= 0.82) & (pg["price"] < 0.90)], 5)),
    ("band_clean_k3",
     lambda: build_topk(pg[(pg["price"] >= 0.82) & (pg["price"] < 0.90) & pg["clean_mkt"]], 3)),
    ("price_window_080_091_k3",
     lambda: build_topk(pg[(pg["price"] >= 0.80) & (pg["price"] < 0.91)], 3)),
    ("lead_rank_f090_k3_latest",
     lambda: build_band_lead(pg[pg["price"] >= 0.90], 3, True)),
    ("payout_window_clean_f085_060_080",
     lambda: build_adaptive(pg[(pg["price"] >= 0.85) & pg["clean_mkt"]], 0.80)),
]
for label, fn in star_cells:
    rt_rows.append(latehalf_loso(fn(), label))

# BH over R3 family p_cons (only R3 rows have meaningful p_cons for BH; R2 uses p_null too)
r3_rows = [r for r in rt_rows if r.get("family") == "R3"]
# ensure p_cons numeric
for r in r3_rows:
    if r.get("p_cons") is None:
        r["p_cons"] = 1.0
n_r3 = len(r3_rows)
p = np.array([float(r["p_cons"]) for r in r3_rows])
q = bh_adjust(p)
for r, pv, qv in zip(r3_rows, p, q):
    r["q_bh"] = round(float(qv), 6)
    r["bh_pass"] = bool(qv <= 0.10)
    r["bonferroni_pass"] = bool(pv <= 0.10 / n_r3)

with open(WORK / "r3_main_ledger.jsonl", "w") as f:
    for r in main_rows:
        f.write(json.dumps(r, default=str) + "\n")
with open(WORK / "r3_redteam_ledger.jsonl", "w") as f:
    for r in rt_rows:
        f.write(json.dumps(r, default=str) + "\n")
pd.DataFrame(main_rows).to_csv(WORK / "r3_frontier.csv", index=False)

# ---------------- freeze candidates (pre-holdout) ----------------


def nonempty_ge(rows, min_n=10):
    return [r for r in rows if r["n_tickets"] >= min_n and r["median_payout"] is not None]


def pick_best(rows, payout_min=None, min_n=10):
    cand = nonempty_ge(rows, min_n)
    if payout_min is not None:
        cand = [r for r in cand if r["median_payout"] >= payout_min]
    if not cand:
        return None
    return sorted(cand, key=lambda r: (-r["p_zero_miss"], -r["n_tickets"], r["p_cons"]))[0]


cands = []
used = set()


def add_cand(tag, r):
    if r is None:
        return
    key = (r.get("family"), r.get("policy"), r.get("floor"), r.get("ceiling"), r.get("k"),
           r.get("direction"), r.get("window"), r.get("target"), r.get("gate"), r.get("q"),
           r.get("min_games"), r.get("cell"), r.get("side"))
    if key in used:
        return
    used.add(key)
    c = {k: r.get(k) for k in ("family", "policy", "floor", "ceiling", "k", "direction",
                               "window", "target", "gate", "q", "min_games", "cell", "side",
                               "rank", "dedup", "source") if r.get(k) is not None}
    c["candidate_id"] = tag
    c["discovery"] = {k: r.get(k) for k in ("n_tickets", "hits", "p_zero_miss", "mean_implied",
                                            "median_payout", "p_cons", "q_bh", "bh_pass",
                                            "folds_edge_pos", "folds_tested", "min_fold_p0")}
    cands.append(c)


add_cand("best_new_ge125", pick_best(main_rows, payout_min=1.25))
add_cand("best_new_ge150", pick_best(main_rows, payout_min=1.50))
add_cand("best_new_ge200", pick_best(main_rows, payout_min=2.00))
add_cand("best_new_any_payout", pick_best(main_rows))
for fam in ["A", "B", "C", "D", "E", "F", "G"]:
    fr = [r for r in main_rows if r["family"] == fam]
    add_cand(f"best_family_{fam}", pick_best(fr))

manifest = {"created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "lane": "00_FBQ-GB200-011-R3",
            "candidates": cands,
            "verdict_gates": {
                "CONFIRMED": "bh_pass in own family AND folds_edge_pos>=2 (folds_tested>=2) AND "
                             "holdout n_tickets>=10 AND holdout P0 >= discovery P0 - 0.05",
                "NOT_CONFIRMED": "(holdout leg-pool edge <= -0.03 AND holdout n_legs >= 8) OR "
                                 "(folds_edge_pos <= 1 with folds_tested >= 2)",
                "INCONCLUSIVE": "otherwise (incl. holdout n_tickets < 10)"}}
json.dump(manifest, open(WORK / "frozen_manifest_r3.json", "w"), indent=1, default=str)

summary = {
    "n_main_variants": n_main,
    "n_redteam_variants": len(rt_rows),
    "n_total_new": n_main + len(rt_rows),
    "cumulative_family": 1018 + n_main + len(rt_rows),
    "discovery_legs": int(len(pg)),
    "discovery_dates": int(pg["date"].nunique()),
    "discovery_games": int(pg["game"].nunique()),
    "main_bh_pass": int(sum(r["bh_pass"] for r in main_rows)),
    "main_bonf_pass": int(sum(r["bonferroni_pass"] for r in main_rows)),
    "r3_bh_pass": int(sum(r.get("bh_pass", False) for r in r3_rows)),
    "r3_bonf_pass": int(sum(r.get("bonferroni_pass", False) for r in r3_rows)),
    "min_p_main": min(r["p_cons"] for r in main_rows),
    "min_q_main": min(r["q_bh"] for r in main_rows),
    "frozen_candidates": [c["candidate_id"] for c in cands],
    "runtime_s": round(time.time() - T0, 1),
}
json.dump(summary, open(WORK / "r3_summary.json", "w"), indent=1)

print(json.dumps(summary, indent=1))
print("\nTop main cells by payout bucket:")
for tag, pmin in [("ge1.25", 1.25), ("ge1.50", 1.50), ("ge2.00", 2.00)]:
    c = pick_best(main_rows, payout_min=pmin)
    if c:
        print(tag, {k: c.get(k) for k in ("family", "policy", "floor", "ceiling", "k",
                                          "direction", "target", "gate", "q", "min_games",
                                          "side")},
              {k: c.get(k) for k in ("n_tickets", "p_zero_miss", "median_payout", "p_cons",
                                     "q_bh", "folds_edge_pos", "min_fold_p0")})
print("\nPer-family best (n>=10):")
for fam in ["A", "B", "C", "D", "E", "F", "G"]:
    c = pick_best([r for r in main_rows if r["family"] == fam])
    if c:
        print(fam, c["policy"], {k: c.get(k) for k in ("floor", "ceiling", "k", "direction",
              "target", "gate", "q", "min_games", "side")},
              "n=", c["n_tickets"], "p0=", c["p_zero_miss"], "payout=", c["median_payout"],
              "p_cons=", c["p_cons"], "q=", c["q_bh"], "folds=", c["folds_edge_pos"])
print("\nAll frozen:")
for c in cands:
    d = c["discovery"]
    print(c["candidate_id"], c["policy"], {k: c.get(k) for k in ("floor", "ceiling", "k",
          "direction", "target", "gate", "q", "min_games", "side")},
          "n=", d["n_tickets"], "p0=", d["p_zero_miss"], "payout=", d["median_payout"],
          "p_cons=", d["p_cons"], "q=", d["q_bh"])
print("\nRed-team R1/R2:")
for r in rt_rows:
    if r["family"] in ("R1", "R2"):
        print(r["family"], r["policy"], r.get("cell"), "k=", r.get("k"), "n=", r["n_tickets"],
              "p0=", r.get("p_zero_miss"), "imp=", r.get("mean_implied"),
              "null_exp=", r.get("null_expected_p0"), "p_null=", r.get("p_null_ge_obs"))
print("\nRed-team R3 late-half/LOSO:")
for r in r3_rows:
    print(r.get("cell"), "n=", r["n_tickets"], "p0=", r["p_zero_miss"],
          "late n=", r.get("late_n"), "late_p0=", r.get("late_p0"),
          "loso_min=", r.get("loso_min_p0"), "p_cons=", r["p_cons"], "q=", r.get("q_bh"))
