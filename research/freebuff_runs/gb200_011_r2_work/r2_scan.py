#!/usr/bin/env python3
"""00_FBQ-GB200-011-R2 (refill pass 2 of GB200-011 C_frontier, NHL only): NEW variants + red-team.

Prior GB200-011 family (904 variants, NOT re-tested):
  GB200-011 (270), refill1 (100), R1 refill-2 (165), R1b refill-3 (160),
  R1c refill-4 (115), R1d refill-5 (94).

NEW main families (97 variants; BH q=0.10 applied over these):
  A lead_rank_topk      24: rank by lead_h (latest-quote-first asc / earliest-quote-first desc)
                            x floor {0.80,0.85,0.88,0.90} x k {3,4,5}
  B price_window_topk   18: new two-sided [floor, ceiling) windows
                            {(0.80,0.91),(0.80,0.94),(0.80,0.95),(0.85,0.95),(0.88,0.94),(0.88,0.95)}
                            x k {3,4,5}
  C payout_window_clean  6: clean_mkt gate (excl spread/team_total/prop_ast/moneyline)
                            x floor {0.80,0.85} x implied window {[0.6,0.8],[0.5,0.6667],[0.4,0.5]}
  D dual_model_floor    27: BOTH model_p >= mf AND cal_p >= mf x floor {0.80,0.85,0.88}
                            x k {3,4,5}  (source model and calibrated model must agree)
  E model_gap_gate      18: mp - price >= gap {0.0, 0.05} x floor {0.80,0.85,0.88} x k {3,4,5}
                            (mp = cal_p.fillna(model_p))
  F band_pool_rich       4: band [0.82,0.90) x slate qualifying-pool richness R {8,10} x k {3,4}

Red-team families (17 variants; separate BH q=0.10):
  R1 band_lowprice       3: band [0.82,0.90) pick LOWEST-price k (opposite of top-price) k 3,4,5
  R2 kalshi_window_new   6: Kalshi 85-95 real-ask NHL universe replication of new windows
                            (0.80,0.91) and (0.85,0.95) x k 3,4,5
  R3 star_game_cluster   8: game-cluster-robust t-test of 8 prior star cells (one p per cell)

Discovery only; holdout (is_holdout==1, 2026-12-28/29) excluded until freeze, scored once
in eval_holdout_r2.py. No bootstrap/Monte-Carlo; closed-form p-values only (CoS-108).
"""
import json, math, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest, t as tdist, norm

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_r2_work")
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


def build_lead_rank(pool, k, ascending):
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


def build_payout_window(pool, lo, hi, min_k=2, max_k=10):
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
            if len(chosen) >= min_k and prodp <= hi:
                break
        if prodp > hi or prodp < lo or len(chosen) < min_k:
            continue
        rows.append({"date": date, "allhit": int(min(int(x["hit"]) for x in chosen)),
                     "prodp": prodp, "legs_used": len(chosen),
                     "primary_game": str(min(chosen, key=lambda r: r["price"])["game"])})
    return _finish(rows)


def build_pool_rich(pool, R, k):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
            subset=["game"], keep="first")
        if len(g2) < R or len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t)),
                     "primary_game": str(t.loc[t["price"].idxmin(), "game"])})
    return _finish(rows)


def build_band_lowprice(pool, k):
    rows = []
    for date, g in pool.groupby("date"):
        g2 = g.sort_values(["price", "tie"], ascending=[True, True]).drop_duplicates(
            subset=["game"], keep="first")
        if len(g2) < k:
            continue
        t = g2.head(k)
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

# A lead_rank_topk
for floor in [0.80, 0.85, 0.88, 0.90]:
    pool = pg[pg["price"] >= floor]
    for k in [3, 4, 5]:
        for direction, asc in [("latest_first", True), ("earliest_first", False)]:
            t = build_lead_rank(pool, k, asc)
            meta = {"family": "A", "policy": "lead_rank_topk", "floor": floor, "k": k,
                    "direction": direction, "rank": "lead_h", "dedup": "game"}
            main_rows.append(eval_variant(meta, t))

# B price_window_topk
for floor, ceiling in [(0.80, 0.91), (0.80, 0.94), (0.80, 0.95),
                       (0.85, 0.95), (0.88, 0.94), (0.88, 0.95)]:
    pool = pg[(pg["price"] >= floor) & (pg["price"] < ceiling)]
    for k in [3, 4, 5]:
        t = build_topk(pool, k)
        meta = {"family": "B", "policy": "price_window_topk", "floor": floor, "ceiling": ceiling,
                "k": k, "rank": "price", "dedup": "game"}
        main_rows.append(eval_variant(meta, t))

# C payout_window_clean
for floor in [0.80, 0.85]:
    pool = pg[(pg["price"] >= floor) & pg["clean_mkt"]]
    for lo, hi in [(0.60, 0.80), (0.50, 0.6667), (0.40, 0.50)]:
        t = build_payout_window(pool, lo, hi)
        meta = {"family": "C", "policy": "payout_window_clean", "floor": floor,
                "window": f"[{lo},{hi}]", "gate": "clean_mkt", "k": None, "rank": "price",
                "dedup": "game"}
        main_rows.append(eval_variant(meta, t))

# D dual_model_floor
for mf in [0.80, 0.85, 0.88]:
    for floor in [0.80, 0.85, 0.88]:
        pool = pg[(pg["price"] >= floor) & pg["model_p"].notna() & pg["cal_p"].notna()
                  & (pg["model_p"] >= mf) & (pg["cal_p"] >= mf)]
        for k in [3, 4, 5]:
            t = build_topk(pool, k)
            meta = {"family": "D", "policy": "dual_model_floor", "floor": floor, "mf": mf,
                    "k": k, "rank": "price", "dedup": "game"}
            main_rows.append(eval_variant(meta, t))

# E model_gap_gate
for gap in [0.0, 0.05]:
    for floor in [0.80, 0.85, 0.88]:
        pool = pg[(pg["price"] >= floor) & pg["mp"].notna() & ((pg["mp"] - pg["price"]) >= gap)]
        for k in [3, 4, 5]:
            t = build_topk(pool, k)
            meta = {"family": "E", "policy": "model_gap_gate", "floor": floor, "gap": gap,
                    "k": k, "rank": "price", "dedup": "game"}
            main_rows.append(eval_variant(meta, t))

# F band_pool_rich
band_pool = pg[(pg["price"] >= 0.82) & (pg["price"] < 0.90)]
for R in [8, 10]:
    for k in [3, 4]:
        t = build_pool_rich(band_pool, R, k)
        meta = {"family": "F", "policy": "band_pool_rich", "floor": 0.82, "ceiling": 0.90,
                "R": R, "k": k, "rank": "price", "dedup": "game"}
        main_rows.append(eval_variant(meta, t))

main_rows = add_bh(main_rows)

# ---------------- red-team families ----------------
rt_rows = []

# R1 band_lowprice
for k in [3, 4, 5]:
    t = build_band_lowprice(band_pool, k)
    meta = {"family": "R1", "policy": "band_lowprice", "floor": 0.82, "ceiling": 0.90,
            "k": k, "rank": "price_asc", "dedup": "game"}
    rt_rows.append(eval_variant(meta, t))

# R2 kalshi_window_new
for floor, ceiling in [(0.80, 0.91), (0.85, 0.95)]:
    pool = kal_nhl[(kal_nhl["price"] >= floor) & (kal_nhl["price"] < ceiling)]
    for k in [3, 4, 5]:
        rows = []
        for date, g in pool.groupby("date"):
            g2 = g.sort_values(["price", "tie"], ascending=[False, True]).drop_duplicates(
                subset=["game"], keep="first")
            if len(g2) < k:
                continue
            tt = g2.head(k)
            rows.append({"date": date, "allhit": int(tt["hit"].min()),
                         "prodp": float(np.prod(tt["price"].clip(0.01, 0.999))),
                         "legs_used": int(len(tt)),
                         "primary_game": str(tt.loc[tt["price"].idxmin(), "game"])})
        t = _finish(rows)
        meta = {"family": "R2", "policy": "kalshi_window_new", "floor": floor, "ceiling": ceiling,
                "k": k, "rank": "ask", "dedup": "game", "source": "kalshi_legs_85_95"}
        rt_rows.append(eval_variant(meta, t))

# R3 star_game_cluster: prior star cells, deterministic tie-break, cluster-robust by primary game
def cluster_test(t):
    n = len(t)
    if n < 3:
        return None
    d = t["allhit"].astype(float).values - t["prodp"].astype(float).values
    mu = float(d.mean())
    cl = t["primary_game"].values
    gs = {}
    for c, di in zip(cl, d):
        gs.setdefault(c, []).append(di - mu)
    G = len(gs)
    if G < 2:
        return None
    sums = np.array([sum(v) for v in gs.values()])
    var = (G / (G - 1)) * float(np.sum(sums ** 2)) / (n * n)
    se = math.sqrt(var)
    p = float(tdist.sf(mu / se, df=G - 1)) if se > 0 else (1.0 if mu <= 0 else 0.0)
    return {"n_clusters": int(G), "se": round(se, 5), "p_cluster": round(p, 6)}


star_specs = [
    ("orig_f090_k4", lambda: build_topk(pg[pg["price"] >= 0.90], 4)),
    ("orig_f080_k4", lambda: build_topk(pg[pg["price"] >= 0.80], 4)),
    ("band_082_090_k3", lambda: build_topk(pg[(pg["price"] >= 0.82) & (pg["price"] < 0.90)], 3)),
    ("band_082_090_k5", lambda: build_topk(pg[(pg["price"] >= 0.82) & (pg["price"] < 0.90)], 5)),
    ("band_clean_k3", lambda: build_topk(pg[(pg["price"] >= 0.82) & (pg["price"] < 0.90)
                                            & pg["clean_mkt"]], 3)),
    ("payout_window_f085_060_080",
     lambda: build_payout_window(pg[pg["price"] >= 0.85], 0.60, 0.80)),
    ("proximity_t090_k3",
     lambda: build_topk(
         pg[(pg["price"] >= 0.80) & ((pg["price"] - 0.90).abs() <= (pg["price"] - 0.90).abs().median())],
         3) if False else _prox_build(pg[pg["price"] >= 0.80], 0.90, 3)),
    ("modelfloor_mp080_k3",
     lambda: build_topk(pg[(pg["price"] >= 0.80) & pg["mp"].notna() & (pg["mp"] >= 0.80)], 3)),
]


def _prox_build(pool, target, k):
    p = pool.copy()
    p["absdiff"] = (p["price"] - target).abs()
    rows = []
    for date, g in p.groupby("date"):
        g2 = g.sort_values(["absdiff", "price", "tie"], ascending=[True, False, True]).drop_duplicates(
            subset=["game"], keep="first")
        if len(g2) < k:
            continue
        t = g2.head(k)
        rows.append({"date": date, "allhit": int(t["hit"].min()),
                     "prodp": float(np.prod(t["price"].clip(0.01, 0.999))),
                     "legs_used": int(len(t)),
                     "primary_game": str(t.loc[t["price"].idxmin(), "game"])})
    return _finish(rows)


for name, fn in star_specs:
    t = fn()
    row = eval_variant({"family": "R3", "policy": "star_game_cluster", "cell": name,
                        "rank": "price", "dedup": "game"}, t)
    ct = cluster_test(t)
    if ct:
        row.update(ct)
    row["p_cons"] = row.get("p_cluster", row["p_cons"])
    rt_rows.append(row)

rt_rows = add_bh(rt_rows)

with open(WORK / "r2_main_ledger.jsonl", "w") as f:
    for r in main_rows:
        f.write(json.dumps(r, default=str) + "\n")
with open(WORK / "r2_redteam_ledger.jsonl", "w") as f:
    for r in rt_rows:
        f.write(json.dumps(r, default=str) + "\n")

# frontier CSV of all main rows
pd.DataFrame(main_rows).to_csv(WORK / "r2_frontier.csv", index=False)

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


def add_cand(tag, r, source_rows=None):
    if r is None:
        return
    key = (r.get("family"), r.get("policy"), r.get("floor"), r.get("ceiling"), r.get("k"),
           r.get("direction"), r.get("window"), r.get("mf"), r.get("gap"), r.get("gate"),
           r.get("R"), r.get("cell"))
    if key in used:
        return
    used.add(key)
    c = {k: r.get(k) for k in ("family", "policy", "floor", "ceiling", "k", "direction",
                               "window", "mf", "gap", "gate", "R", "cell", "rank", "dedup",
                               "source") if r.get(k) is not None}
    c["candidate_id"] = tag
    c["discovery"] = {k: r.get(k) for k in ("n_tickets", "hits", "p_zero_miss", "mean_implied",
                                            "median_payout", "p_cons", "q_bh", "bh_pass",
                                            "folds_edge_pos", "folds_tested", "min_fold_p0")}
    cands.append(c)


add_cand("best_new_ge125", pick_best(main_rows, payout_min=1.25))
add_cand("best_new_ge150", pick_best(main_rows, payout_min=1.50))
add_cand("best_new_ge200", pick_best(main_rows, payout_min=2.00))
add_cand("best_new_any_payout", pick_best(main_rows))
for fam in ["A", "B", "C", "D", "E", "F"]:
    fr = [r for r in main_rows if r["family"] == fam]
    add_cand(f"best_family_{fam}", pick_best(fr))
add_cand("best_redteam_R1", pick_best([r for r in rt_rows if r["family"] == "R1"]))
# prior-star references for holdout comparison (frozen regardless of new families)
for name in ["orig_f090_k4", "orig_f080_k4", "band_082_090_k3", "payout_window_f085_060_080",
             "proximity_t090_k3"]:
    rr = [r for r in rt_rows if r.get("cell") == name]
    if rr:
        add_cand(f"ref_{name}", rr[0])

# frozen manifest
manifest = {"created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "lane": "00_FBQ-GB200-011-R2",
            "candidates": cands,
            "verdict_gates": {
                "CONFIRMED": "bh_pass in own family AND folds_edge_pos>=2 (folds_tested>=2) AND "
                             "holdout n_tickets>=10 AND holdout P0 >= discovery P0 - 0.05",
                "NOT_CONFIRMED": "(holdout leg-pool edge <= -0.03 AND holdout n_legs >= 8) OR "
                                 "(folds_edge_pos <= 1 with folds_tested >= 2)",
                "INCONCLUSIVE": "otherwise (incl. holdout n_tickets < 10)"}}
json.dump(manifest, open(WORK / "frozen_manifest_r2.json", "w"), indent=1, default=str)

summary = {
    "n_main_variants": len(main_rows),
    "n_redteam_variants": len(rt_rows),
    "n_total_new": len(main_rows) + len(rt_rows),
    "cumulative_family": 904 + len(main_rows) + len(rt_rows),
    "discovery_legs": int(len(pg)),
    "discovery_dates": int(pg["date"].nunique()),
    "discovery_games": int(pg["game"].nunique()),
    "main_bh_pass": int(sum(r["bh_pass"] for r in main_rows)),
    "main_bonf_pass": int(sum(r["bonferroni_pass"] for r in main_rows)),
    "redteam_bh_pass": int(sum(r["bh_pass"] for r in rt_rows)),
    "redteam_bonf_pass": int(sum(r["bonferroni_pass"] for r in rt_rows)),
    "min_p_main": min(r["p_cons"] for r in main_rows),
    "min_q_main": min(r["q_bh"] for r in main_rows),
    "frozen_candidates": [c["candidate_id"] for c in cands],
    "runtime_s": round(time.time() - T0, 1),
}
json.dump(summary, open(WORK / "r2_summary.json", "w"), indent=1)

print(json.dumps(summary, indent=1))
print("\nTop main cells (n>=10, sorted by payout bucket):")
for r in sorted(main_rows, key=lambda r: (-(r["median_payout"] or 0), -r["n_tickets"]))[:0]:
    pass
for tag, pmin in [("ge1.25", 1.25), ("ge1.50", 1.50), ("ge2.00", 2.00)]:
    c = pick_best(main_rows, payout_min=pmin)
    if c:
        print(tag, {k: c.get(k) for k in ("family", "policy", "floor", "ceiling", "k",
                                          "direction", "window", "mf", "gap", "gate", "R")},
              {k: c.get(k) for k in ("n_tickets", "p_zero_miss", "median_payout", "p_cons",
                                     "q_bh", "folds_edge_pos", "min_fold_p0")})
print("\nAll frozen:")
for c in cands:
    d = c["discovery"]
    print(c["candidate_id"], c["policy"], {k: c.get(k) for k in ("floor", "ceiling", "k", "direction",
          "window", "mf", "gap", "gate", "R", "cell")},
          "n=", d["n_tickets"], "p0=", d["p_zero_miss"], "payout=", d["median_payout"],
          "p_cons=", d["p_cons"], "q=", d["q_bh"])
