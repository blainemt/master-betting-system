#!/usr/bin/env python3
"""GB200-027 C_frontier NFL -- discovery frontier scan (research only).

Discovery = real_distinct_legs NFL, is_holdout == 0, pregame (live != True).
Secondary universe = kalshi_legs_85_95 NFL (2026-09-27..2026-12-26, pregame).
Holdout rows (is_holdout == 1, placed >= 2026-12-28) are NEVER read here.

Ticket shape = per-leg floor (or narrow price band) x leg count k.
Per slate date: pool NFL legs at/above floor (or in band), take top-k by rank
(max one leg per game), ticket all-hit = min hit, implied price = prod(price),
gross payout multiple = 1 / implied price.

NFL calendar folds (discovery only, balanced by discovery leg counts):
  F1: <= 2026-11-21
  F2: 2026-11-22 .. 2026-12-17
  F3: >= 2026-12-21
"""
import json, math, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_027_nfl_c_frontier_work")
WORK.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(3027)
B = 2000
T0 = time.time()
HOLDOUT_START = "2026-12-28"

FLOORS = [0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.96, 0.97]
KS = [1, 2, 3, 4, 5, 6, 8, 10]
BAND_EDGES = [0.80, 0.82, 0.85, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98, 1.001]
BAND_KS = [1, 2, 3, 4, 5, 6]
KALSHI_FLOORS = [0.85, 0.88, 0.90, 0.92, 0.94, 0.95]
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
        return np.array([]), np.array([], dtype=bool)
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


def fold_of(dt):
    dt = str(dt)
    if dt <= "2026-11-21":
        return "F1"
    if dt <= "2026-12-17":
        return "F2"
    return "F3"


def make_tickets_multi(pool, ks, date_col, game_col, price_col, hit_col, rank_series):
    """One ticket per slate date for each k: top-k by rank, max one leg/game."""
    out = {k: [] for k in ks}
    g_pool = pool.assign(_rank=rank_series.loc[pool.index])
    for date, g in g_pool.groupby(date_col, sort=False):
        g = g.sort_values("_rank", ascending=False).drop_duplicates(game_col)
        n = len(g)
        if n == 0:
            continue
        prices = g[price_col].astype(float).clip(0.01, 0.999).values
        hits = g[hit_col].astype(float).values
        cp = np.cumprod(prices)
        cm = np.minimum.accumulate(hits)
        for k in ks:
            if n >= k:
                out[k].append((date, int(cm[k - 1]), float(cp[k - 1])))
    frames = {}
    for k in ks:
        frames[k] = pd.DataFrame(out[k], columns=["date", "allhit", "prodp"])
    return frames


def eval_variant(a, meta):
    n = len(a)
    hits = int(a.allhit.sum()) if n else 0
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
    fold_detail = {}
    if n:
        af = a.copy()
        af["fold"] = af.date.map(fold_of)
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
        "p_cons": round(max(p_binom, p_boot), 6) if not (math.isnan(p_binom) or math.isnan(p_boot))
        else (round(p_binom, 6) if not math.isnan(p_binom) else None),
        "folds_tested": folds_tested,
        "folds_edge_pos": folds_edge_pos,
        "min_fold_p0": round(min_fold_p0, 4) if min_fold_p0 is not None else None,
        "fold_detail": fold_detail,
    })
    return row


def run_policy(ledger, pool, ks, source, policy, rank_name, floor, band, date_col,
               game_col, price_col, hit_col, rank_series):
    if len(pool) == 0:
        return
    frames = make_tickets_multi(pool, ks, date_col, game_col, price_col, hit_col, rank_series)
    for k in ks:
        meta = dict(source=source, policy=policy, rank=rank_name, floor=floor, band=band, k=k)
        ledger.append(eval_variant(frames[k], meta))


# ---------------- load discovery data only
legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
real_disc = legs[(legs.sport == "nfl") & (legs.is_holdout == 0)].copy()
assert (real_disc.placed_date < HOLDOUT_START).all(), "discovery contains holdout dates"
real_pg = real_disc[real_disc.live != True].copy()
real_pg["date"] = real_pg["placed_date"]
real_pg["mp"] = real_pg["cal_p"].fillna(real_pg["model_p"])
real_pg["mp_rank"] = real_pg["mp"].fillna(real_pg["price"])
real_pg["price_rank"] = real_pg["price"].astype(float)
real_pg["game"] = real_pg["game_key"].astype(str)

kal = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kal_disc = kal[kal.sport == "NFL"].copy()
kal_disc = kal_disc[kal_disc.date < HOLDOUT_START].copy()
kal_disc["price_rank"] = kal_disc["ask"].astype(float)
kal_disc["game"] = kal_disc["game"].astype(str)

ledger = []

# ---------------- Policy 1: floor + top-k by price (and model rank for real)
for fl in FLOORS:
    pool = real_pg[real_pg.price >= fl]
    for rank_col in ["price_rank", "mp_rank"]:
        run_policy(ledger, pool, KS, "real_kalshi_ticket_legs", "floor_topk",
                   rank_col.split("_")[0], fl, None, "date", "game", "price", "hit", pool[rank_col])

for fl in KALSHI_FLOORS:
    pool = kal_disc[kal_disc.ask >= fl]
    run_policy(ledger, pool, KS, "kalshi_85_95_universe", "floor_topk",
               "price", fl, None, "date", "game", "ask", "outcome_hit", pool["price_rank"])

# ---------------- Policy 2: narrow price band + top-k
for lo, hi in zip(BAND_EDGES[:-1], BAND_EDGES[1:]):
    pool = real_pg[(real_pg.price >= lo) & (real_pg.price < hi)]
    run_policy(ledger, pool, BAND_KS, "real_kalshi_ticket_legs", "band_topk",
               "price", None, f"[{lo:.2f},{hi:.2f})", "date", "game", "price", "hit", pool["price_rank"])

for lo, hi in zip(KALSHI_BANDS[:-1], KALSHI_BANDS[1:]):
    pool = kal_disc[(kal_disc.ask >= lo) & (kal_disc.ask < hi)]
    run_policy(ledger, pool, BAND_KS, "kalshi_85_95_universe", "band_topk",
               "price", None, f"[{lo:.2f},{hi:.2f})", "date", "game", "ask", "outcome_hit", pool["price_rank"])

# ---------------- multiplicity across ALL variants tested (empty-ticket cells get p=1)
L = pd.DataFrame(ledger)
valid = L["p_cons"].notna()
pvals_all = L["p_cons"].fillna(1.0).astype(float).values
qvals, bh_pass = bh_q(pvals_all, q=0.10)
bonf_alpha = 0.10 / max(len(L), 1)
L["q_bh_edge"] = np.round(qvals, 5)
L["bh_q10_edge"] = bh_pass
L["bonf_edge"] = L["p_cons"].fillna(1.0).astype(float) <= bonf_alpha
L.loc[~valid, ["q_bh_edge", "bh_q10_edge", "bonf_edge"]] = [None, False, False]

with open(WORK / "discovery_ledger.jsonl", "w") as f:
    for rec in L.to_dict("records"):
        f.write(json.dumps(rec) + "\n")

front = L[["source", "policy", "rank", "floor", "band", "k", "n_tickets", "n_dates", "hits",
           "p_zero_miss", "mean_implied", "median_payout", "ev_per_dollar", "edge",
           "folds_tested", "folds_edge_pos", "min_fold_p0", "p_cons", "q_bh_edge",
           "bh_q10_edge", "bonf_edge"]].copy()
front.to_csv(WORK / "frontier_table.csv", index=False)


def select_candidates(L):
    cands = []
    prim = L[(L.source == "real_kalshi_ticket_legs") & (L.policy == "floor_topk") &
             (L["rank"] == "price") & (L.n_tickets >= 8) & (L.folds_tested >= 2)].copy()
    for thr in [1.25, 1.50, 2.00]:
        x = prim[prim.median_payout >= thr].sort_values(
            ["p_zero_miss", "n_tickets"], ascending=[False, False])
        if len(x):
            r = x.iloc[0].to_dict()
            r["candidate_bucket"] = f"best_p0_payout_ge_{thr:.2f}"
            cands.append(r)
    for fl in [0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.95]:
        x = prim[(prim.floor == fl) & (prim.median_payout >= 1.25)].sort_values(
            ["p_zero_miss", "n_tickets"], ascending=[False, False])
        if len(x):
            r = x.iloc[0].to_dict()
            r["candidate_bucket"] = f"best_p0_floor_{fl:.2f}_payout_ge_1.25"
            cands.append(r)
    bands = L[(L.source == "real_kalshi_ticket_legs") & (L.policy == "band_topk") &
              (L.n_tickets >= 8) & (L.folds_tested >= 2) & (L.median_payout >= 1.50)].copy()
    for b in sorted(bands.band.dropna().unique()):
        x = bands[bands.band == b].sort_values(["p_zero_miss", "n_tickets"], ascending=[False, False])
        if len(x):
            r = x.iloc[0].to_dict()
            r["candidate_bucket"] = f"best_p0_band_{b}_payout_ge_1.50"
            cands.append(r)
    kp = L[(L.source == "kalshi_85_95_universe") & (L.policy == "floor_topk") &
           (L.n_tickets >= 8) & (L.folds_tested >= 2)].copy()
    for thr in [1.25, 1.50]:
        x = kp[kp.median_payout >= thr].sort_values(
            ["p_zero_miss", "n_tickets"], ascending=[False, False])
        if len(x):
            r = x.iloc[0].to_dict()
            r["candidate_bucket"] = f"kalshi_best_p0_payout_ge_{thr:.2f}"
            cands.append(r)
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

summary = {
    "meta": {
        "sport": "nfl",
        "discovery_source_primary": "real_distinct_legs NFL (is_holdout==0, pregame live!=True)",
        "discovery_legs_real_pregame": int(len(real_pg)),
        "discovery_legs_real_all": int(len(real_disc)),
        "discovery_dates_real_pregame": int(real_pg.placed_date.nunique()),
        "discovery_games_real_pregame": int(real_pg.game_key.nunique()),
        "discovery_dates_real_all": int(real_disc.placed_date.nunique()),
        "discovery_games_real_all": int(real_disc.game_key.nunique()),
        "discovery_legs_kalshi_universe": int(len(kal_disc)),
        "discovery_dates_kalshi_universe": int(kal_disc.date.nunique()),
        "discovery_games_kalshi_universe": int(kal_disc.game.nunique()),
        "kalshi_date_min": str(kal_disc.date.min()),
        "kalshi_date_max": str(kal_disc.date.max()),
        "holdout_rows_not_read": int(legs[(legs.sport == "nfl") & (legs.is_holdout == 1)].shape[0]),
        "floors": FLOORS, "ks": KS, "band_edges": BAND_EDGES, "band_ks": BAND_KS,
        "kalshi_floors": KALSHI_FLOORS, "kalshi_bands": KALSHI_BANDS,
        "folds": {"F1": "<=2026-11-21", "F2": "2026-11-22..2026-12-17", "F3": ">=2026-12-21"},
        "folds_note": "NFL calendar tertile schedule balanced on discovery pregame leg counts",
        "candidate_min_n": 8,
        "variants_tested": int(len(L)),
        "valid_p_variants": int(valid.sum()),
        "bh_q10_edge_pass": int(L.bh_q10_edge.sum()),
        "bonferroni_alpha": bonf_alpha,
        "bonferroni_edge_pass": int(L.bonf_edge.sum()),
        "candidate_count": int(len(C)),
        "seconds": round(time.time() - T0, 1),
    },
    "baseline_leg_level": {
        "real_pregame_discovery": {
            "n": int(len(real_pg)), "hit": round(float(real_pg.hit.mean()), 4),
            "price": round(float(real_pg.price.mean()), 4),
            "edge": round(float(real_pg.hit.mean() - real_pg.price.mean()), 5)},
        "kalshi_85_95_universe": {
            "n": int(len(kal_disc)), "hit": round(float(kal_disc.outcome_hit.mean()), 4),
            "price": round(float(kal_disc.ask.mean()), 4),
            "edge": round(float(kal_disc.outcome_hit.mean() - kal_disc.ask.mean()), 5)},
    },
    "candidates": cands,
}
with open(WORK / "discovery_summary.json", "w") as f:
    json.dump(summary, f, indent=1, default=str)

print(json.dumps({k: v for k, v in summary["meta"].items()
                  if k not in ("floors", "ks", "band_edges", "band_ks", "kalshi_floors", "kalshi_bands")}, indent=1))
print("--- candidates ---")
for r in cands:
    print(f"{r['candidate_bucket']} | {r['source']} {r['policy']} {r['rank']} floor={r.get('floor')} "
          f"band={r.get('band')} k={r['k']} n={r['n_tickets']} p0={r['p_zero_miss']:.3f} "
          f"implied={r['mean_implied']:.3f} payout={r['median_payout']:.2f} edge={r['edge']:+.3f} "
          f"folds={r['folds_edge_pos']}/{r['folds_tested']} p={r['p_cons']} q={r['q_bh_edge']}")
