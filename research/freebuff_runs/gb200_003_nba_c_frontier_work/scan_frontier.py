#!/usr/bin/env python3
"""GB200-003 C_frontier NBA -- discovery frontier scan (research only).

Discovery = real_distinct_legs NBA, is_holdout == 0, pregame (live != True).
Secondary universe = kalshi_legs_85_95 NBA (2026-10-21..2026-12-26, pregame).
Holdout rows (is_holdout == 1, placed >= 2026-12-28) are NEVER read here.

Ticket shape = per-leg floor (or narrow price band) x leg count k.
Per slate date: pool NBA legs at/above floor (or in band), take top-k by rank
(max one leg per game), ticket all-hit = min hit, implied price = prod(price),
gross payout multiple = 1 / implied price.

Writes compact ledger/summary into the work dir only.
"""
import json, math, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_003_nba_c_frontier_work")
WORK.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(3003)
B = 2000
T0 = time.time()

FLOORS = [0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.96, 0.97, 0.98]
KS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15]
BAND_EDGES = [0.80, 0.82, 0.85, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98, 1.001]
BAND_KS = [1, 2, 3, 4, 5, 6]
KALSHI_BANDS = [0.85, 0.88, 0.90, 0.92, 0.94, 0.96]


def wilson_lo(k, n, z=1.96):
    if n == 0:
        return float("nan")
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d


def bh_q(pvals, q=0.10):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([]), np.array([])
    order = np.argsort(p)
    ranked = p[order]
    qv = np.minimum.accumulate((ranked * n / np.arange(1, n + 1))[::-1])[::-1]
    qv = np.minimum(qv, 1.0)
    qout = np.empty(n)
    qout[order] = qv
    passed = ranked <= q * np.arange(1, n + 1) / n
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    out = np.zeros(n, dtype=bool)
    out[order[:k]] = True
    return qout, out


def fold_of_real(dt):
    if dt <= "2026-12-01":
        return "F1"
    if dt <= "2026-12-18":
        return "F2"
    return "F3"


def fold_of_kalshi(dt):
    return fold_of_real(dt)


def make_tickets(pool, k, date_col, game_col, price_col, hit_col, rank_series):
    """One ticket per slate date: top-k by rank (desc), max one leg per game."""
    rows = []
    for date, g in pool.groupby(date_col):
        g = g.assign(_rank=rank_series.loc[g.index])
        g = g.sort_values("_rank", ascending=False).drop_duplicates(game_col)
        if len(g) < k:
            continue
        t = g.head(k)
        prodp = float(np.prod(t[price_col].clip(0.01, 0.999)))
        rows.append((date, int(t[hit_col].min()), prodp, float(t[hit_col].mean()),
                     float(t[price_col].mean())))
    if not rows:
        return pd.DataFrame(columns=["date", "allhit", "prodp", "leghit", "legprice"])
    return pd.DataFrame(rows, columns=["date", "allhit", "prodp", "leghit", "legprice"])


def eval_variant(a, fold_fn, meta):
    n = len(a)
    hits = int(a.allhit.sum())
    p0 = hits / n if n else float("nan")
    implied = float(a.prodp.mean()) if n else float("nan")
    payout = 1.0 / a.prodp if n else pd.Series(dtype=float)
    edge = p0 - implied if n else float("nan")
    if n:
        p_binom = float(binomtest(hits, n, min(max(implied, 1e-9), 1 - 1e-9),
                                  alternative="greater").pvalue)
        diff = (a.allhit.values - a.prodp.values)
        if n >= 3:
            idx = RNG.integers(0, n, size=(B, n))
            bs = diff[idx].mean(1)
            p_boot = float((bs <= 0).mean())
        else:
            p_boot = float("nan")
    else:
        p_binom = p_boot = float("nan")
    # folds
    af = a.copy()
    af["fold"] = af.date.map(fold_fn)
    fold_detail = {}
    for f in ["F1", "F2", "F3"]:
        x = af[af.fold == f]
        if len(x) == 0:
            continue
        fold_detail[f] = {
            "n": int(len(x)),
            "p0": round(float(x.allhit.mean()), 4),
            "implied": round(float(x.prodp.mean()), 4),
            "edge": round(float(x.allhit.mean() - x.prodp.mean()), 4),
        }
    folds_tested = len(fold_detail)
    folds_edge_pos = sum(1 for v in fold_detail.values() if v["edge"] > 0)
    min_fold_p0 = min((v["p0"] for v in fold_detail.values()), default=None)
    row = dict(meta)
    row.update({
        "n_tickets": int(n),
        "n_dates": int(a.date.nunique()) if n else 0,
        "hits": int(hits),
        "p_zero_miss": round(p0, 5) if n else None,
        "wilson_lo": round(wilson_lo(hits, n), 5) if n else None,
        "mean_implied": round(implied, 5) if n else None,
        "median_payout": round(float(payout.median()), 4) if n else None,
        "ev_per_dollar": round(float((a.allhit / a.prodp).mean() - 1), 5) if n else None,
        "edge": round(edge, 5) if n else None,
        "p_binom": round(p_binom, 6) if not math.isnan(p_binom) else None,
        "p_boot_date": round(p_boot, 6) if not math.isnan(p_boot) else None,
        "p_cons": round(max(p_binom, p_boot), 6) if not (math.isnan(p_binom) or math.isnan(p_boot)) else (round(p_binom, 6) if not math.isnan(p_binom) else None),
        "folds_tested": folds_tested,
        "folds_edge_pos": folds_edge_pos,
        "min_fold_p0": round(min_fold_p0, 4) if min_fold_p0 is not None else None,
        "fold_detail": fold_detail,
    })
    return row


# ---------------- load discovery data only
legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
real_disc = legs[(legs.sport == "nba") & (legs.is_holdout == 0)].copy()
real_pg = real_disc[real_disc.live != True].copy()
real_pg["date"] = real_pg["placed_date"]
real_pg["mp"] = real_pg["cal_p"].fillna(real_pg["model_p"])
real_pg["mp_rank"] = real_pg["mp"].fillna(real_pg["price"])
real_pg["price_rank"] = real_pg["price"].astype(float)
real_pg["game"] = real_pg["game_key"].astype(str)

kal = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kal_disc = kal[kal.sport == "NBA"].copy()
kal_disc = kal_disc[kal_disc.date < "2026-12-28"].copy()
kal_disc["price_rank"] = kal_disc["ask"].astype(float)
kal_disc["game"] = kal_disc["game"].astype(str)

ledger = []

# ---------------- Policy 1: floor + top-k by price (and model for real)
for fl in FLOORS:
    pool = real_pg[real_pg.price >= fl]
    if len(pool) == 0:
        continue
    for rank_col in ["price_rank", "mp_rank"]:
        for k in KS:
            a = make_tickets(pool, k, "date", "game", "price", "hit", pool[rank_col])
            if a.empty:
                meta = dict(source="real_kalshi_ticket_legs", policy="floor_topk", rank=rank_col.split("_")[0],
                            floor=fl, band=None, k=k)
                ledger.append(eval_variant(a, fold_of_real, meta))
                continue
            meta = dict(source="real_kalshi_ticket_legs", policy="floor_topk", rank=rank_col.split("_")[0],
                        floor=fl, band=None, k=k)
            ledger.append(eval_variant(a, fold_of_real, meta))

for fl in FLOORS:
    pool = kal_disc[kal_disc.ask >= fl]
    if len(pool) == 0:
        continue
    for k in KS:
        a = make_tickets(pool, k, "date", "game", "ask", "outcome_hit", pool["price_rank"])
        meta = dict(source="kalshi_85_95_universe", policy="floor_topk", rank="price",
                    floor=fl, band=None, k=k)
        ledger.append(eval_variant(a, fold_of_kalshi, meta))

# ---------------- Policy 2: narrow price band + top-k (maps floor level directly)
for lo, hi in zip(BAND_EDGES[:-1], BAND_EDGES[1:]):
    pool = real_pg[(real_pg.price >= lo) & (real_pg.price < hi)]
    if len(pool) == 0:
        continue
    for k in BAND_KS:
        a = make_tickets(pool, k, "date", "game", "price", "hit", pool["price_rank"])
        meta = dict(source="real_kalshi_ticket_legs", policy="band_topk", rank="price",
                    floor=None, band=f"[{lo:.2f},{hi:.2f})", k=k)
        ledger.append(eval_variant(a, fold_of_real, meta))

for lo, hi in zip(KALSHI_BANDS[:-1], KALSHI_BANDS[1:]):
    pool = kal_disc[(kal_disc.ask >= lo) & (kal_disc.ask < hi)]
    if len(pool) == 0:
        continue
    for k in BAND_KS:
        a = make_tickets(pool, k, "date", "game", "ask", "outcome_hit", pool["price_rank"])
        meta = dict(source="kalshi_85_95_universe", policy="band_topk", rank="price",
                    floor=None, band=f"[{lo:.2f},{hi:.2f})", k=k)
        ledger.append(eval_variant(a, fold_of_kalshi, meta))

# ---------------- multiplicity across ALL variants tested
L = pd.DataFrame(ledger)
valid = L["p_cons"].notna()
pvals = L.loc[valid, "p_cons"].astype(float).values
qvals, bh_pass = bh_q(pvals, q=0.10)
bonf_alpha = 0.10 / max(len(pvals), 1)
L["q_bh_edge"] = None
L["bh_q10_edge"] = False
L["bonf_edge"] = False
L.loc[valid, "q_bh_edge"] = np.round(qvals, 5)
L.loc[valid, "bh_q10_edge"] = bh_pass
L.loc[valid, "bonf_edge"] = L.loc[valid, "p_cons"].astype(float) <= bonf_alpha

# serialise compact jsonl with fold_detail
with open(WORK / "discovery_ledger.jsonl", "w") as f:
    for rec in L.to_dict("records"):
        f.write(json.dumps(rec) + "\n")

# frontier table (compact, for report)
front = L[["source", "policy", "rank", "floor", "band", "k", "n_tickets", "n_dates", "hits",
           "p_zero_miss", "mean_implied", "median_payout", "ev_per_dollar", "edge",
           "folds_tested", "folds_edge_pos", "min_fold_p0", "p_cons", "q_bh_edge",
           "bh_q10_edge", "bonf_edge"]].copy()
front.to_csv(WORK / "frontier_table.csv", index=False)

# ---------------- candidate selection (pre-holdout, discovery only)
# Rule (fixed before holdout):
#  Primary frontier shape = real_kalshi_ticket_legs, policy=floor_topk, rank=price.
#  n_tickets >= 10, folds_tested >= 2.
#  "Meaningful payout" buckets: median_payout >= 1.50 (primary), >=1.25, >=2.00.
#  Pick highest discovery p_zero_miss per bucket and per floor.
def select_candidates(L):
    cands = []
    prim = L[(L.source == "real_kalshi_ticket_legs") & (L.policy == "floor_topk") &
             (L["rank"] == "price") & (L.n_tickets >= 10) & (L.folds_tested >= 2)].copy()
    for thr in [1.25, 1.50, 2.00]:
        x = prim[prim.median_payout >= thr].sort_values(
            ["p_zero_miss", "n_tickets"], ascending=[False, False])
        if len(x):
            r = x.iloc[0].to_dict()
            r["candidate_bucket"] = f"best_p0_payout_ge_{thr:.2f}"
            cands.append(r)
    # best P0 per floor with payout >= 1.25
    for fl in [0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.95]:
        x = prim[(prim.floor == fl) & (prim.median_payout >= 1.25)].sort_values(
            ["p_zero_miss", "n_tickets"], ascending=[False, False])
        if len(x):
            r = x.iloc[0].to_dict()
            r["candidate_bucket"] = f"best_p0_floor_{fl:.2f}_payout_ge_1.25"
            cands.append(r)
    # best band shape per band with payout >= 1.50
    bands = L[(L.source == "real_kalshi_ticket_legs") & (L.policy == "band_topk") &
              (L.n_tickets >= 10) & (L.folds_tested >= 2) & (L.median_payout >= 1.50)].copy()
    for b in bands.band.unique():
        x = bands[bands.band == b].sort_values(["p_zero_miss", "n_tickets"], ascending=[False, False])
        if len(x):
            r = x.iloc[0].to_dict()
            r["candidate_bucket"] = f"best_p0_band_{b}_payout_ge_1.50"
            cands.append(r)
    # dedupe by (policy, floor, band, k, rank, source)
    seen, out = set(), []
    for r in cands:
        key = (r["source"], r["policy"], r["rank"], r.get("floor"), r.get("band"), int(r["k"]))
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out

cands = select_candidates(L)
C = pd.DataFrame(cands)
keep_cols = ["candidate_bucket", "source", "policy", "rank", "floor", "band", "k", "n_tickets",
             "n_dates", "hits", "p_zero_miss", "wilson_lo", "mean_implied", "median_payout",
             "ev_per_dollar", "edge", "folds_tested", "folds_edge_pos", "min_fold_p0",
             "p_binom", "p_boot_date", "p_cons", "q_bh_edge", "bh_q10_edge", "bonf_edge", "fold_detail"]
if len(C):
    C = C[[c for c in keep_cols if c in C.columns]]
    C.to_json(WORK / "candidates_discovery.json", orient="records", indent=1)

# summary
summary = {
    "meta": {
        "sport": "nba",
        "discovery_source_primary": "real_distinct_legs (is_holdout==0, pregame live!=True)",
        "discovery_legs_real_pregame": int(len(real_pg)),
        "discovery_legs_real_all": int(len(real_disc)),
        "discovery_dates_real": int(real_disc.placed_date.nunique()),
        "discovery_games_real": int(real_disc.game_key.nunique()),
        "discovery_legs_kalshi_universe": int(len(kal_disc)),
        "discovery_dates_kalshi_universe": int(kal_disc.date.nunique()),
        "holdout_rows_not_read": int(legs[(legs.sport == "nba") & (legs.is_holdout == 1)].shape[0]),
        "floors": FLOORS, "ks": KS, "band_edges": BAND_EDGES, "band_ks": BAND_KS,
        "folds": {"F1": "<=2026-12-01", "F2": "2026-12-02..2026-12-18", "F3": ">=2026-12-21"},
        "variants_tested": int(len(L)),
        "valid_p_variants": int(valid.sum()),
        "bh_q10_edge_pass": int(L.bh_q10_edge.sum()),
        "bonferroni_alpha": bonf_alpha,
        "bonferroni_edge_pass": int(L.bonf_edge.sum()),
        "candidate_count": int(len(C)),
        "seconds": round(time.time() - T0, 1),
    },
    "baseline_leg_level": {
        "real_pregame": {
            "n": int(len(real_pg)), "hit": round(float(real_pg.hit.mean()), 4),
            "price": round(float(real_pg.price.mean()), 4),
            "edge": round(float(real_pg.hit.mean() - real_pg.price.mean()), 5)},
        "kalshi_universe": {
            "n": int(len(kal_disc)), "hit": round(float(kal_disc.outcome_hit.mean()), 4),
            "price": round(float(kal_disc.ask.mean()), 4),
            "edge": round(float(kal_disc.outcome_hit.mean() - kal_disc.ask.mean()), 5)},
    },
    "candidates": cands,
}
with open(WORK / "discovery_summary.json", "w") as f:
    json.dump(summary, f, indent=1, default=str)

print(json.dumps({k: v for k, v in summary["meta"].items() if k not in ("floors", "ks", "band_edges", "band_ks")}, indent=1))
print("--- candidates ---")
for r in cands:
    print(f"{r['candidate_bucket']} | {r['source']} {r['policy']} {r['rank']} floor={r.get('floor')} band={r.get('band')} k={r['k']} n={r['n_tickets']} p0={r['p_zero_miss']:.3f} implied={r['mean_implied']:.3f} payout={r['median_payout']:.2f} edge={r['edge']:+.3f} folds={r['folds_edge_pos']}/{r['folds_tested']} p={r['p_cons']} q={r['q_bh_edge']}")
