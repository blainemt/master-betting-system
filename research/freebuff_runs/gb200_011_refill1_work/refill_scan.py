#!/usr/bin/env python3
"""GB200-011 refill red-team: new ticket-shape variants (NHL only, discovery only).

New variant families (none identical to the frozen GB200-011 set):
  A. floor_topk_nodedup : per-leg price floor x k, top-k by price rank, NO max-one-leg-per-game dedup
  B. floor_topk_modelfloor : per-leg model floor (mp >= f) x k, top-k by price rank, dedup by game
  C. band_topk_wide : wide price bands x k (extended k grid)
  D. floor_topk extended k (k in {12,16}) on the original floor grid
  E. kalshi_universe red-team: kalshi floors {0.85,0.90} x k in {12,16}

p-values: one-sided binomial (p0 vs implied) and one-sided t on ticket-level (allhit - prodp);
p_cons = max of the two (n>=2). No Monte Carlo/bootstrap (CoS-108). Folds: F1/F2/F3 tertile
schedule (same as GB200-011) plus an alt early/late split, computed for every variant.
"""
import json, math, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest, t as tdist

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_refill1_work")
WORK.mkdir(parents=True, exist_ok=True)
T0 = time.time()

# ---------------- load discovery (pregame only)
legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
real_disc = legs[(legs.sport == "nhl") & (legs.is_holdout == 0)]
real_pg = real_disc[real_disc.live != True].copy()
real_pg["date"] = real_pg["placed_date"]
real_pg["game"] = real_pg["game_key"].astype(str)
real_pg["mp"] = real_pg["cal_p"].fillna(real_pg["model_p"])
real_pg["mp_rank"] = real_pg["mp"].fillna(real_pg["price"])
real_pg["price_rank"] = real_pg["price"].astype(float)

kal = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kal_disc = kal[kal.sport == "NHL"]
kal_disc = kal_disc[kal_disc["date"] < "2026-12-28"].copy()
kal_disc["date"] = kal_disc["date"]
kal_disc["game"] = kal_disc["game"].astype(str)
kal_disc["price_rank"] = kal_disc["ask"].astype(float)

# ---------------- folds
def fold_of(dt):
    if dt < "2026-11-22":
        return "F1"
    if dt < "2026-12-11":
        return "F2"
    return "F3"

def fold_alt(dt):
    return "early" if dt < "2026-12-01" else "late"

# ---------------- ticket construction (mirrors GB200-011 make_tickets)
def build_tickets(pool, k, date_col, game_col, price_col, hit_col, rank_series, dedup=True):
    rows = []
    for date, g in pool.groupby(date_col):
        g = g.assign(_rank=rank_series.loc[g.index])
        g = g.sort_values("_rank", ascending=False)
        if dedup:
            g = g.drop_duplicates(subset=[game_col], keep="first")
        if len(g) < k:
            continue
        t = g.head(k)
        prodp = float(np.prod(t[price_col].clip(0.01, 0.999)))
        rows.append({"date": date, "k": k, "allhit": int(t[hit_col].min()),
                     "prodp": prodp, "leghit": float(t[hit_col].mean()),
                     "legprice": float(t[price_col].mean())})
    return pd.DataFrame(rows, columns=["date", "k", "allhit", "prodp", "leghit", "legprice"])

# ---------------- stats helpers
def wilson_lo(k, n, z=1.96):
    if n == 0:
        return float("nan")
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d

def fold_stats(t, fn):
    out = {}
    if len(t) == 0:
        return out
    for f in sorted({fn(x) for x in t["date"]}):
        x = t[t["date"].map(fn) == f]
        if len(x) == 0:
            continue
        p0 = float(x["allhit"].mean())
        imp = float(x["prodp"].mean())
        out[f] = {"n": int(len(x)), "p0": round(p0, 4), "implied": round(imp, 4),
                  "edge": round(p0 - imp, 4)}
    return out

def eval_variant(meta, t):
    n = len(t)
    row = dict(meta)
    row["n_tickets"] = int(n)
    row["n_dates"] = int(t["date"].nunique()) if n else 0
    if n:
        hits = int(t["allhit"].sum())
        p0 = hits / n
        implied = float(t["prodp"].mean())
        med_payout = float(np.median(1.0 / t["prodp"].values))
        edge = p0 - implied
        p_binom = float(binomtest(hits, n, implied, alternative="greater").pvalue)
        d = t["allhit"].values.astype(float) - t["prodp"].values
        if n >= 2:
            mu = float(d.mean())
            sd = float(d.std(ddof=1))
            se = sd / math.sqrt(n)
            if se > 0:
                p_t = float(tdist.sf(mu / se, df=n - 1))
            else:
                p_t = 1.0 if mu <= 0 else 0.0
        else:
            p_t = float("nan")
        p_cons = max(p_binom, p_t) if not math.isnan(p_t) else p_binom
        row.update({"hits": hits, "p_zero_miss": round(p0, 5), "wilson_lo": round(wilson_lo(hits, n), 5),
                     "mean_implied": round(implied, 5), "median_payout": round(med_payout, 4),
                     "ev_per_dollar": round(float((t["allhit"] / t["prodp"]).mean() - 1), 5),
                     "edge": round(edge, 5), "p_binom": round(p_binom, 6),
                     "p_t": round(p_t, 6) if not math.isnan(p_t) else None,
                     "p_cons": round(p_cons, 6)})
    else:
        row.update({"hits": 0, "p_zero_miss": None, "wilson_lo": None, "mean_implied": None,
                     "median_payout": None, "ev_per_dollar": None, "edge": None,
                     "p_binom": None, "p_t": None, "p_cons": 1.0})
    f_std = fold_stats(t, fold_of)
    f_alt = fold_stats(t, fold_alt)
    row["folds_tested"] = len(f_std)
    row["folds_edge_pos"] = sum(1 for v in f_std.values() if v["edge"] > 0)
    row["min_fold_p0"] = min((v["p0"] for v in f_std.values()), default=None)
    row["fold_detail"] = f_std
    row["fold_alt_detail"] = f_alt
    return row

# ---------------- variant families
rows = []
def add(meta, t):
    rows.append(eval_variant(meta, t))

# Family A: floor_topk_nodedup
for fl in [0.80, 0.85, 0.88, 0.90]:
    pool = real_pg[real_pg.price >= fl]
    for k in [2, 3, 4, 5, 6, 8, 12, 16]:
        t = build_tickets(pool, k, "date", "game", "price", "hit", real_pg["price_rank"], dedup=False)
        add(dict(source="real_kalshi_ticket_legs", policy="floor_topk_nodedup", rank="price",
                 floor=fl, band=None, k=k, dedup=False), t)

# Family B: floor_topk_modelfloor
for fl in [0.80, 0.85, 0.88, 0.90]:
    pool = real_pg[real_pg.mp >= fl]
    for k in [2, 3, 4, 5, 6, 8, 12, 16]:
        t = build_tickets(pool, k, "date", "game", "price", "hit", real_pg["price_rank"], dedup=True)
        add(dict(source="real_kalshi_ticket_legs", policy="floor_topk_modelfloor", rank="price",
                 floor=fl, band=None, k=k, dedup=True), t)

# Family C: band_topk_wide
for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95)]:
    pool = real_pg[(real_pg.price >= lo) & (real_pg.price < hi)]
    for k in [2, 3, 4, 5, 6, 8, 12, 16]:
        t = build_tickets(pool, k, "date", "game", "price", "hit", real_pg["price_rank"], dedup=True)
        add(dict(source="real_kalshi_ticket_legs", policy="band_topk_wide", rank="price",
                 floor=None, band="[%0.2f,%0.2f)" % (lo, hi), k=k, dedup=True), t)

# Family D: floor_topk extended k
for fl in [0.80, 0.85, 0.88, 0.90]:
    pool = real_pg[real_pg.price >= fl]
    for k in [12, 16]:
        t = build_tickets(pool, k, "date", "game", "price", "hit", real_pg["price_rank"], dedup=True)
        add(dict(source="real_kalshi_ticket_legs", policy="floor_topk", rank="price",
                 floor=fl, band=None, k=k, dedup=True), t)

# Family E: kalshi_universe red-test (new floor x k combos)
for fl in [0.85, 0.90]:
    pool = kal_disc[kal_disc.ask >= fl]
    for k in [12, 16]:
        t = build_tickets(pool, k, "date", "game", "ask", "outcome_hit", kal_disc["price_rank"], dedup=True)
        add(dict(source="kalshi_85_95_universe", policy="floor_topk", rank="price",
                 floor=fl, band=None, k=k, dedup=True), t)

# ---------------- multiple testing: BH q=0.10 and Bonferroni over all variants
L = pd.DataFrame(rows)
pvals = L["p_cons"].fillna(1.0).values
N = len(L)
order = np.argsort(pvals)
ranked = pvals[order]
qvals = np.minimum.accumulate((ranked * N / np.arange(1, N + 1))[::-1])[::-1]
qvals = np.minimum(qvals, 1.0)
q_out = np.empty(N)
q_out[order] = qvals
passed = ranked <= 0.10 * np.arange(1, N + 1) / N
kpass = int(np.max(np.where(passed)[0]) + 1) if passed.any() else 0
bh_pass = np.zeros(N, dtype=bool)
bh_pass[order[:kpass]] = True
alpha_bonf = 0.10 / max(N, 1)
bonf = np.zeros(N, dtype=bool)
for i in range(N):
    if not math.isnan(pvals[i]) and pvals[i] <= alpha_bonf:
        bonf[i] = True
for col, arr in (("q_bh_edge", q_out), ("bh_q10_edge", bh_pass), ("bonf_edge", bonf)):
    L[col] = arr

# persist ledger + frontier csv
with open(WORK / "refill_ledger.jsonl", "w") as f:
    for rec in L.to_dict("records"):
        f.write(json.dumps(rec) + "\n")
cols = ["source", "policy", "rank", "floor", "band", "k", "dedup", "n_tickets", "n_dates",
        "hits", "p_zero_miss", "mean_implied", "median_payout", "edge", "p_cons",
        "q_bh_edge", "bh_q10_edge", "bonf_edge", "folds_tested", "folds_edge_pos"]
L[cols].to_csv(WORK / "refill_frontier.csv", index=False)

# ---------------- candidate selection (same rules as GB200-011, applied to new variants)
prim = [r for r in rows if r["source"] == "real_kalshi_ticket_legs"]
sel_prim = [r for r in prim if r["n_tickets"] >= 10 and r["folds_tested"] >= 2]
cands = []
for thr in [1.25, 1.50, 2.00]:
    x = [r for r in sel_prim if r["median_payout"] is not None and r["median_payout"] >= thr]
    if x:
        best = sorted(x, key=lambda r: (-r["p_zero_miss"], -r["n_tickets"]))[0]
        best = dict(best)
        best["bucket"] = "best_p0_payout_ge_%s" % ("%g" % thr)
        cands.append(best)
for fl in [0.80, 0.85, 0.88, 0.90]:
    x = [r for r in sel_prim if r["floor"] == fl and r["median_payout"] is not None
         and r["median_payout"] >= 1.25]
    if x:
        best = sorted(x, key=lambda r: (-r["p_zero_miss"], -r["n_tickets"]))[0]
        best = dict(best)
        best["bucket"] = "best_p0_floor_%s_payout_ge_1.25" % ("%g" % fl)
        cands.append(best)
bands = sorted({r["band"] for r in sel_prim if r["band"] is not None})
for b in bands:
    x = [r for r in sel_prim if r["band"] == b and r["median_payout"] is not None
         and r["median_payout"] >= 1.50]
    if x:
        best = sorted(x, key=lambda r: (-r["p_zero_miss"], -r["n_tickets"]))[0]
        best = dict(best)
        best["bucket"] = "best_p0_band_%s_payout_ge_1.50" % b
        cands.append(best)
seen, uniq = set(), []
Lrecs = []
for r in L.to_dict("records"):
    r = dict(r)
    if r["band"] != r["band"]:
        r["band"] = None
    if r["floor"] != r["floor"]:
        r["floor"] = None
    Lrecs.append(r)
lookup = {(r["source"], r["policy"], r["rank"], r["floor"], r["band"], r["k"]): r for r in Lrecs}
for c in cands:
    key = (c["source"], c["policy"], c["rank"], c["floor"], c["band"], c["k"])
    if key in seen:
        continue
    seen.add(key)
    c = dict(c)
    if key in lookup:
        src = lookup[key]
        c["q_bh_edge"] = src["q_bh_edge"]
        c["bh_q10_edge"] = src["bh_q10_edge"]
        c["bonf_edge"] = src["bonf_edge"]
    uniq.append(c)
C = pd.DataFrame(uniq)

# frontier map CSV: one row per non-empty variant (P0 / median payout)
fmap_rows = []
for r in rows:
    if r["n_tickets"] > 0 and r["p_zero_miss"] is not None and r["median_payout"] is not None:
        fmap_rows.append({"source": r["source"], "policy": r["policy"], "floor": r["floor"],
                           "band": r["band"], "k": int(r["k"]),
                           "p_zero_miss": r["p_zero_miss"], "median_payout": r["median_payout"]})
FM = pd.DataFrame(fmap_rows)
FM.to_csv(WORK / "refill_frontier_map.csv", index=False)

# ---------------- holdout (read once, after freeze)
hold_all = legs[(legs.sport == "nhl") & (legs.is_holdout == 1)]
hold_pg = hold_all[hold_all.live != True].copy()
hold_pg["date"] = hold_pg["placed_date"]
hold_pg["game"] = hold_pg["game_key"].astype(str)
hold_pg["mp"] = hold_pg["cal_p"].fillna(hold_pg["model_p"])
hold_pg["price_rank"] = hold_pg["price"].astype(float)

def pool_for(c, hold):
    if c["policy"] in ("floor_topk_nodedup", "floor_topk"):
        return hold[hold.price >= c["floor"]]
    if c["policy"] == "floor_topk_modelfloor":
        return hold[hold.mp >= c["floor"]]
    if c["policy"] == "band_topk_wide":
        lo, hi = [float(x) for x in c["band"].strip("[]()").split(",")]
        return hold[(hold.price >= lo) & (hold.price < hi)]
    return hold.iloc[0:0]

def score_candidate(c):
    pool = pool_for(c, hold_pg)
    k = int(c["k"])
    dedup = bool(c.get("dedup", True))
    t = build_tickets(pool, k, "date", "game", "price", "hit", pool["price_rank"], dedup=dedup)
    n = len(t)
    leg_n = int(len(pool))
    if leg_n:
        leg_hits = int(pool["hit"].sum())
        leg_hit = leg_hits / leg_n
        leg_price = float(pool["price"].mean())
        leg_edge = leg_hit - leg_price
    else:
        leg_hits, leg_hit, leg_price, leg_edge = 0, None, None, None
    if n:
        hits = int(t["allhit"].sum())
        p0 = hits / n
        implied = float(t["prodp"].mean())
    else:
        p0 = None
        implied = None
    return {"n_legs": leg_n, "hits": int(leg_hits), "hit": round(leg_hit, 4) if leg_hit is not None else None,
            "price": round(leg_price, 4) if leg_price is not None else None, "edge": round(leg_edge, 4) if leg_edge is not None else None,
            "n_tickets": n, "p_zero_miss": round(p0, 4) if p0 is not None else None,
            "mean_implied": round(implied, 4) if implied is not None else None,
            "median_payout": round(float(np.median(1.0 / t["prodp"].values)), 3) if n else None}

def verdict_for(c, hs):
    q = c.get("q_bh_edge")
    folds_ok = (c["folds_tested"] >= 2 and c["folds_edge_pos"] == c["folds_tested"])
    disc_p0 = c["p_zero_miss"]
    if (q is not None and q <= 0.10 and folds_ok and hs["edge"] is not None and hs["edge"] >= 0
            and hs["n_tickets"] >= 10 and hs["p_zero_miss"] is not None
            and hs["p_zero_miss"] >= disc_p0 - 0.05):
        return "CONFIRMED", "all pre-set gates passed"
    if ((hs["n_legs"] >= 20 and hs["edge"] is not None and hs["edge"] < -0.03)
            or (hs["n_tickets"] >= 10 and hs["p_zero_miss"] is not None and hs["p_zero_miss"] < 0.5 * disc_p0)
            or (hs["n_tickets"] >= 1 and hs["p_zero_miss"] == 0 and disc_p0 >= 0.5)):
        if hs["n_legs"] >= 20 and hs["edge"] is not None and hs["edge"] < -0.03:
            return "NOT CONFIRMED", "holdout leg-level edge %.3f (< -0.03)" % hs["edge"]
        if hs["n_tickets"] >= 10 and hs["p_zero_miss"] is not None and hs["p_zero_miss"] < 0.5 * disc_p0:
            return "NOT CONFIRMED", "holdout slate P0 %.3f < 0.5*discovery %.3f" % (hs["p_zero_miss"], disc_p0)
        return "NOT CONFIRMED", "holdout independent-slate ticket(s) all missed"
    if hs["edge"] is not None and hs["edge"] >= 0 and hs["n_tickets"] < 10:
        return "INCONCLUSIVE", "holdout has only %d independent ticket(s) (<10)" % hs["n_tickets"]
    if hs["edge"] is not None and hs["edge"] < 0:
        return "INCONCLUSIVE", "holdout leg-level edge %+.3f with n_legs=%d; small sample, not conclusive" % (hs["edge"], hs["n_legs"])
    return "INCONCLUSIVE", "holdout n too small / mixed"

holdout_results = []
for c in uniq:
    hs = score_candidate(c)
    v, reason = verdict_for(c, hs)
    holdout_results.append({"bucket": c["bucket"], "source": c["source"], "policy": c["policy"],
                            "rank": c["rank"], "floor": c["floor"], "band": c["band"], "k": c["k"],
                            "dedup": c.get("dedup", True), "disc": {kk: c.get(kk) for kk in
                            ["n_tickets", "n_dates", "hits", "p_zero_miss", "mean_implied",
                             "median_payout", "edge", "folds_tested", "folds_edge_pos", "min_fold_p0",
                             "q_bh_edge", "bh_q10_edge", "bonf_edge"]},
                            "hold_leg": hs, "verdict": v, "verdict_reason": reason})
with open(WORK / "holdout_scores.json", "w") as f:
    json.dump(holdout_results, f, indent=1, default=str)

# candidate json
if len(C):
    keep = ["bucket", "source", "policy", "rank", "floor", "band", "k", "dedup", "n_tickets",
            "n_dates", "hits", "p_zero_miss", "wilson_lo", "mean_implied", "median_payout",
            "ev_per_dollar", "edge", "folds_tested", "folds_edge_pos", "min_fold_p0", "p_cons",
            "q_bh_edge", "bh_q10_edge", "bonf_edge", "fold_detail"]
    C = C[[c for c in keep if c in C.columns]]
    C.to_json(WORK / "refill_candidates.json", orient="records", indent=1)

# summary
fam_counts = {}
for r in rows:
    fam_counts[r["policy"]] = fam_counts.get(r["policy"], 0) + 1
summary = {
    "meta": {
        "sport": "nhl",
        "refill_id": "GB200-011_refill1",
        "discovery_source_primary": "real_distinct_legs (is_holdout==0, pregame live!=True)",
        "discovery_legs_real_pregame": int(len(real_pg)),
        "discovery_dates_real": int(real_pg["date"].nunique()),
        "discovery_games_real": int(real_pg["game"].nunique()),
        "discovery_legs_kalshi_universe": int(len(kal_disc)),
        "discovery_dates_kalshi_universe": int(kal_disc["date"].nunique()),
        "variants_tested": int(len(rows)),
        "valid_p_variants": int(L["p_cons"].notna().sum()),
        "bh_q10_edge_pass": int(L["bh_q10_edge"].sum()),
        "bonferroni_alpha": alpha_bonf,
        "bonferroni_edge_pass": int(L["bonf_edge"].sum()),
        "families": fam_counts,
        "folds": {"F1": "<2026-11-22", "F2": "2026-11-22..2026-12-10", "F3": ">=2026-12-11",
                  "alt": "early <2026-12-01, late >=2026-12-01"},
        "candidate_count": int(len(uniq)),
    },
    "holdout": {
        "rows_nhl_all": int(len(hold_all)),
        "rows_nhl_pregame": int(len(hold_pg)),
        "holdout_dates": sorted(hold_pg["date"].unique().tolist()),
        "holdout_games": int(hold_pg["game"].nunique()),
    },
}
with open(WORK / "refill_summary.json", "w") as f:
    json.dump(summary, f, indent=1, default=str)

print(json.dumps(summary["meta"], indent=1))
print("candidates:", [c["bucket"] for c in uniq])
print("elapsed", round(time.time() - T0, 1))
