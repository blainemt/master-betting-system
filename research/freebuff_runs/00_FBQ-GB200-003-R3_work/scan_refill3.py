#!/usr/bin/env python3
"""GB200-003-R3 C_frontier NBA -- refill pass 3 discovery scan (NEW variants only).

NEVER reads holdout rows. Discovery = real_distinct_legs NBA is_holdout==0,
pregame (live != True); secondary = kalshi_legs_85_95 NBA (pre-2026-12-28).

New families (not tested in pass 0 / R2):
  - tie_avg_frontier : floor x k frontier averaged over 25 seeded tie orders (method fix)
  - new_rank2        : 9 new rank rules (rest, minutes, start rate, dnp, spread, venue, conservative)
  - new_filter2      : 15 new leg filters incl. lane-001 composite-avoid keep and keep cells
  - anchor_fill      : anchor leg >= anchor_floor + fill legs >= fill_floor to k
  - kalshi_transfer  : R2 shape transfer + new rank/filters on Kalshi 85-95 quote universe
"""
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from defs_refill3 import (BASE, WORK, PRIOR_WORK, NEW_FILTER_NAMES, KALSHI_NEW_FILTERS,
                          apply_filter, apply_filter_kalshi, band_str, bh_q,
                          build_anchor_fill, build_tickets, build_tickets_tieavg, cluster_p,
                          eval_tickets, eval_tickets_tieavg, load_kalshi, load_prior_all,
                          load_real, pool_for_kalshi, pool_for_real, select_legs, variant_key)

T0 = time.time()

real = load_real("discovery")
kal = load_kalshi()
print(f"discovery real pregame legs={len(real)} dates={real.date.nunique()} games={real.game.nunique()}")
print(f"discovery kalshi NBA legs={len(kal)} dates={kal.date.nunique()} games={kal.game.nunique()}")

prior_L, prior_keys, pass0_L = load_prior_all()
print("prior variant keys loaded:", len(prior_keys), "prior ledger rows:", len(prior_L))

seen = set()
ledger = []
skipped_prior = 0
skipped_dup = 0

RANK_COLS = {
    "price": "price_rank", "mp": "mp_rank", "model_p": "model_p_rank",
    "cal_p": "cal_p_rank", "edge_model": "edge_model_rank", "edge_cal": "edge_cal_rank",
    "n_tickets": "n_tickets_rank", "lead_early": "lead_early_rank",
    "lead_late": "lead_late_rank",
    "rest_high": "rest_high_rank", "l5_min_high": "l5_min_high_rank",
    "start_rate_high": "start_rate_high_rank", "dnp_low": "dnp_low_rank",
    "spread_small": "spread_small_rank", "spread_large": "spread_large_rank",
    "home_first": "home_first_rank", "opp_b2b_first": "opp_b2b_first_rank",
    "conservative": "conservative_rank",
    "quote_early": "quote_early_rank", "quote_late": "quote_late_rank",
}


def add_variant(meta, pool, use_kalshi=False, build_fn=None):
    global skipped_prior, skipped_dup
    key = variant_key(meta)
    if key in prior_keys:
        skipped_prior += 1
        return None
    if key in seen:
        skipped_dup += 1
        return None
    seen.add(key)
    if build_fn is not None:
        a = build_fn(pool, meta)
        row = (eval_tickets_tieavg(a, meta) if meta.get("policy") == "floor_topk_tieavg"
               else eval_tickets(a, meta))
    else:
        rc = RANK_COLS[meta["rank"]]
        policy = meta["policy"]
        if use_kalshi:
            a = build_tickets(pool, rank_col=rc, k=meta.get("k"), date_col="date", game_col="game",
                              price_col="price", hit_col="hit", tie_col="tie",
                              policy=policy, max_per_game=1,
                              per_player=(meta.get("alt") == "per_player"),
                              per_mtype=False, target=meta.get("target"))
        else:
            a = build_tickets(pool, rank_col=rc, k=meta.get("k"), date_col="date", game_col="game",
                              price_col="price", hit_col="hit", tie_col="tie",
                              policy=policy,
                              max_per_game=(2 if meta.get("alt") == "max2_per_game" else 1),
                              per_player=(meta.get("alt") == "per_player"),
                              per_mtype=(meta.get("alt") == "per_mtype"),
                              target=meta.get("target"))
        row = eval_tickets(a, meta)
    ledger.append(row)
    return row


# ============ Family 1: tie-averaged floor x k frontier (real) ============
TIE_FLOORS = [0.80, 0.82, 0.85, 0.88, 0.90, 0.92, 0.94]
TIE_KS = [1, 2, 3, 4, 5, 6, 8]
for fl in TIE_FLOORS:
    pool = pool_for_real(real, floor=fl)
    for k in TIE_KS:
        meta = dict(source="real_kalshi_ticket_legs", policy="floor_topk_tieavg", rank="price",
                    floor=fl, band=None, k=k, filter=None, target=None, alt=None,
                    family="tie_avg_frontier")
        add_variant(meta, pool,
                    build_fn=lambda p, m: build_tickets_tieavg(
                        p, rank_col="price_rank", k=m["k"], date_col="date", game_col="game",
                        price_col="price", hit_col="hit", policy="floor_topk", max_per_game=1))

# ============ Family 2: new rank rules (real) ============
NEW_RANKS = ["rest_high", "l5_min_high", "start_rate_high", "dnp_low", "spread_small",
             "spread_large", "home_first", "opp_b2b_first", "conservative"]
for rk in NEW_RANKS:
    for fl in [0.80, 0.85, 0.88, 0.90, 0.92]:
        pool = pool_for_real(real, floor=fl)
        for k in [1, 2, 3, 4, 5, 6, 8]:
            add_variant(dict(source="real_kalshi_ticket_legs", policy="floor_topk", rank=rk,
                             floor=fl, band=None, k=k, filter=None, target=None, alt=None,
                             family="new_rank2"), pool)

# ============ Family 3: new leg filters (real) ============
for fn in NEW_FILTER_NAMES:
    for fl in [0.80, 0.85, 0.88, 0.90, 0.92]:
        pool = pool_for_real(real, floor=fl, filter_name=fn)
        for k in [1, 2, 3, 4, 5, 6, 8]:
            add_variant(dict(source="real_kalshi_ticket_legs", policy="floor_topk", rank="price",
                             floor=fl, band=None, k=k, filter=fn, target=None, alt=None,
                             family="new_filter2"), pool)

# ============ Family 4: anchor + fill construction (real) ============
for af in [0.92, 0.94, 0.96]:
    for ff in [0.80, 0.85, 0.88]:
        pool = pool_for_real(real, floor=ff)
        for k in [3, 4, 5, 6]:
            meta = dict(source="real_kalshi_ticket_legs", policy=f"anchor_fill_a{af:g}",
                        rank="price", floor=ff, band=None, k=k, filter=None, target=None,
                        alt=None, family="anchor_fill")
            add_variant(meta, pool,
                        build_fn=lambda p, m, af=af: build_anchor_fill(
                            p, anchor_floor=af, k=m["k"], rank_col="price_rank",
                            date_col="date", game_col="game", price_col="price",
                            hit_col="hit", tie_col="tie"))

# ============ Family 5: Kalshi 85-95 universe transfer / new variants ============
# 5a. R2 new-shape transfer shapes on Kalshi universe
for alt, fl, k in [("per_player", 0.85, 4), ("per_player", 0.80, 3)]:
    pool = pool_for_kalshi(kal, floor=fl)
    add_variant(dict(source="kalshi_85_95_universe", policy="floor_topk", rank="price",
                     floor=fl, band=None, k=k, filter=None, target=None, alt=alt,
                     family="kalshi_transfer"), pool, use_kalshi=True)
for tgt in [1.10, 1.25, 1.50, 2.00]:
    pool = pool_for_kalshi(kal, floor=0.80)
    add_variant(dict(source="kalshi_85_95_universe", policy="payout_target", rank="price",
                     floor=0.80, band=None, k=None, filter=None, target=tgt, alt=None,
                     family="kalshi_transfer"), pool, use_kalshi=True)
# 5b. new ranks on Kalshi universe (quote timing)
for rk in ["quote_early", "quote_late"]:
    for fl in [0.82, 0.85, 0.88, 0.90]:
        pool = pool_for_kalshi(kal, floor=fl)
        for k in [1, 2, 3, 4, 5, 6, 8]:
            add_variant(dict(source="kalshi_85_95_universe", policy="floor_topk", rank=rk,
                             floor=fl, band=None, k=k, filter=None, target=None, alt=None,
                             family="kalshi_transfer"), pool, use_kalshi=True)
# 5c. new filters on Kalshi universe
for fn in KALSHI_NEW_FILTERS:
    for fl in [0.85, 0.88, 0.90]:
        pool = apply_filter_kalshi(pool_for_kalshi(kal, floor=fl), fn)
        for k in [1, 2, 3, 4, 5, 6]:
            # key must distinguish filter; variant_key includes filter string
            meta = dict(source="kalshi_85_95_universe", policy="floor_topk", rank="price",
                        floor=fl, band=None, k=k, filter=fn, target=None, alt=None,
                        family="kalshi_transfer")
            # pool already filtered; still record filter in key; duplicate guard on meta key
            add_variant(meta, pool, use_kalshi=True)

print(f"new variants logged={len(ledger)} skipped_prior={skipped_prior} dup={skipped_dup} "
      f"seconds={round(time.time()-T0,1)}")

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

prior_p = prior_L["p_cons"].dropna().astype(float).values
cum_q, cum_pass = bh_q(np.concatenate([prior_p, pvals]), q=0.10)
L["q_bh_cumulative"] = None
L["bh_q10_cumulative"] = False
L.loc[valid, "q_bh_cumulative"] = np.round(cum_q[len(prior_p):], 5)
L.loc[valid, "bh_q10_cumulative"] = cum_pass[len(prior_p):]

with open(WORK / "discovery_ledger.jsonl", "w") as f:
    for rec in L.to_dict("records"):
        f.write(json.dumps(rec, default=str) + "\n")

front_cols = ["family", "source", "policy", "rank", "floor", "band", "filter", "target", "alt", "k",
              "n_tickets", "n_dates", "hits", "p_zero_miss", "wilson_lo", "mean_implied",
              "median_payout", "ev_per_dollar", "edge", "mean_k", "folds_tested", "folds_edge_pos",
              "min_fold_p0", "p_cons", "q_bh_edge", "bh_q10_edge", "bonf_edge", "q_bh_cumulative"]
L[front_cols].to_csv(WORK / "frontier_refill3.csv", index=False)

# baseline leg-level reference
real_pregame = real.copy()
real_pregame["edge_leg"] = real_pregame.hit - real_pregame.price
band_cols = [(0.80, 0.82), (0.82, 0.85), (0.85, 0.88), (0.88, 0.90), (0.90, 0.92),
             (0.92, 0.94), (0.94, 0.96), (0.96, 0.98), (0.98, 1.001)]
band_table = []
for lo, hi in band_cols:
    x = real_pregame[(real_pregame.price >= lo) & (real_pregame.price < hi)]
    if len(x) == 0:
        continue
    band_table.append({"source": "real_pregame_discovery", "band": band_str(lo, hi),
                       "n": int(len(x)), "hit": round(float(x.hit.mean()), 4),
                       "price": round(float(x.price.mean()), 4),
                       "edge": round(float(x.edge_leg.mean()), 5),
                       "games": int(x.game.nunique()),
                       "p_edge_game": cluster_p(x, "game", "edge_leg")})
k2 = kal.copy()
k2["edge_leg"] = k2.hit - k2.price
for lo, hi in band_cols:
    x = k2[(k2.price >= lo) & (k2.price < hi)]
    if len(x) == 0:
        continue
    band_table.append({"source": "kalshi_85_95_discovery", "band": band_str(lo, hi),
                       "n": int(len(x)), "hit": round(float(x.hit.mean()), 4),
                       "price": round(float(x.price.mean()), 4),
                       "edge": round(float(x.edge_leg.mean()), 5),
                       "games": int(x.game.nunique()),
                       "p_edge_game": cluster_p(x, "game", "edge_leg")})

# ---------------- red-team 1: R2 frozen real-leg shapes -> Kalshi universe transfer ----------------
r2_frozen = json.load(open(PRIOR_WORK / "frozen_candidates.json"))
r2_transfer = []
for c in r2_frozen:
    if c.get("source") != "real_kalshi_ticket_legs":
        continue
    rk = c.get("rank", "price")
    flt = c.get("filter")
    row = {"candidate_bucket": c["candidate_bucket"], "policy": c["policy"], "rank": rk,
           "floor": c.get("floor"), "band": c.get("band"), "k": c.get("k"),
           "filter": flt, "target": c.get("target"), "alt": c.get("alt"),
           "disc_p0": c.get("p_zero_miss"), "disc_implied": c.get("mean_implied"),
           "disc_edge": c.get("edge")}
    if rk not in ("price",) or (flt not in (None, "")) or c.get("band") is not None:
        row["kalshi_transfer"] = {"available": False,
                                  "reason": "rank/filter/band not available on Kalshi 85-95 extract"}
        r2_transfer.append(row)
        continue
    pool = pool_for_kalshi(kal, floor=c.get("floor"))
    a = build_tickets(pool, rank_col="price_rank", k=c.get("k"), date_col="date", game_col="game",
                      price_col="price", hit_col="hit", tie_col="tie",
                      policy=c["policy"], max_per_game=1,
                      per_player=(c.get("alt") == "per_player"),
                      per_mtype=False, target=c.get("target"))
    if len(a) == 0:
        row["kalshi_transfer"] = {"available": True, "n_tickets": 0}
    else:
        hits = int(a.allhit.sum())
        p0 = float(a.allhit.mean())
        imp = float(a.prodp.mean())
        row["kalshi_transfer"] = {
            "available": True, "n_tickets": int(len(a)), "n_dates": int(a.date.nunique()),
            "hits": hits, "p_zero_miss": round(p0, 4), "mean_implied": round(imp, 4),
            "median_payout": round(float((1.0 / a.prodp).median()), 3),
            "edge": round(p0 - imp, 4),
        }
    r2_transfer.append(row)

# ---------------- red-team 2: top R3 new signals ----------------
def metrics_for_spec(spec):
    """Recompute discovery eval frame for a spec on real legs (deterministic ticker tie)."""
    if spec.get("family") == "kalshi_transfer":
        return None
    if spec.get("band"):
        lo, hi = [float(x) for x in str(spec["band"]).strip("[]()").split(",")]
        pool = pool_for_real(real, band=(lo, hi), filter_name=spec.get("filter"))
    else:
        pool = pool_for_real(real, floor=spec.get("floor"), filter_name=spec.get("filter"))
    pol = spec["policy"]
    if pol == "floor_topk_tieavg":
        a = build_tickets_tieavg(pool, rank_col="price_rank", k=spec.get("k"), date_col="date",
                                 game_col="game", price_col="price", hit_col="hit",
                                 policy="floor_topk", max_per_game=1)
        return a, pool, None
    if str(pol).startswith("anchor_fill_a"):
        af = float(str(pol).split("_a")[1])
        a = build_anchor_fill(pool, anchor_floor=af, k=spec.get("k"), rank_col="price_rank",
                              date_col="date", game_col="game", price_col="price",
                              hit_col="hit", tie_col="tie")
        return a, pool, None
    rc = RANK_COLS[spec["rank"]]
    a = build_tickets(pool, rank_col=rc, k=spec.get("k"), date_col="date", game_col="game",
                      price_col="price", hit_col="hit", tie_col="tie", policy=pol,
                      max_per_game=(2 if spec.get("alt") == "max2_per_game" else 1),
                      per_player=(spec.get("alt") == "per_player"),
                      per_mtype=(spec.get("alt") == "per_mtype"),
                      target=spec.get("target"))
    return a, pool, rc


def rt_signal(row_dict):
    spec = {kk: (None if pd.isna(row_dict.get(kk)) else row_dict.get(kk))
            for kk in ["source", "policy", "rank", "floor", "band", "k", "filter", "target",
                       "alt", "family"]}
    if spec["floor"] is not None:
        spec["floor"] = float(spec["floor"])
    if spec["k"] is not None:
        spec["k"] = int(spec["k"])
    a, pool, rc = metrics_for_spec(spec)
    out = {"family": spec["family"], "spec": spec,
           "disc": {kk: (None if pd.isna(row_dict.get(kk)) else row_dict.get(kk))
                    for kk in ["n_tickets", "n_dates", "p_zero_miss", "mean_implied",
                               "median_payout", "edge", "folds_tested", "folds_edge_pos",
                               "min_fold_p0", "p_cons", "q_bh_edge"]},
           "n_tickets_def": int(len(a)) if a is not None else 0}
    if a is not None and len(a) >= 2:
        p0 = float(a.allhit.mean())
        imp = float(a.prodp.mean())
        oks = []
        for i in range(len(a)):
            sub = a.drop(a.index[i])
            oks.append(float(sub.allhit.mean() - sub.prodp.mean()))
        out["loo_worst_edge"] = round(min(oks), 5)
        out["loo_worst_p0"] = round(min(float(a.drop(a.index[i]).allhit.mean()) for i in range(len(a))), 4)
        out["p0_det"] = round(p0, 4)
        out["edge_det"] = round(p0 - imp, 5)
    # tie range for deterministic policies
    if spec["policy"] not in ("floor_topk_tieavg",) and not str(spec["policy"]).startswith("anchor_fill"):
        rng = np.random.default_rng(30311)
        p0s, eds = [], []
        for _ in range(25):
            d2 = real.copy()
            d2["tie_rand"] = [f"{x:.12f}" for x in rng.random(len(d2))]
            if spec.get("band"):
                lo, hi = [float(x) for x in str(spec["band"]).strip("[]()").split(",")]
                pl = pool_for_real(d2, band=(lo, hi), filter_name=spec.get("filter"))
            else:
                pl = pool_for_real(d2, floor=spec.get("floor"), filter_name=spec.get("filter"))
            aa = build_tickets(pl, rank_col=rc, k=spec.get("k"), date_col="date", game_col="game",
                               price_col="price", hit_col="hit", tie_col="tie_rand",
                               policy=spec["policy"],
                               max_per_game=(2 if spec.get("alt") == "max2_per_game" else 1),
                               per_player=(spec.get("alt") == "per_player"),
                               per_mtype=(spec.get("alt") == "per_mtype"),
                               target=spec.get("target"))
            if len(aa):
                p0s.append(float(aa.allhit.mean()))
                eds.append(float(aa.allhit.mean() - aa.prodp.mean()))
        if p0s:
            out["tie_rand_p0_range"] = [round(min(p0s), 4), round(max(p0s), 4)]
            out["tie_rand_edge_range"] = [round(min(eds), 5), round(max(eds), 5)]
    # selected-leg composition (deterministic selection where selectable)
    if spec["policy"] not in ("floor_topk_tieavg",) and not str(spec["policy"]).startswith("anchor_fill"):
        sel = []
        for date, g in pool.groupby("date", sort=False):
            t = select_legs(g, k=spec.get("k"), rank_col=rc, game_col="game", price_col="price",
                            hit_col="hit", tie_col="tie", policy=spec["policy"],
                            max_per_game=(2 if spec.get("alt") == "max2_per_game" else 1),
                            per_player=(spec.get("alt") == "per_player"),
                            per_mtype=(spec.get("alt") == "per_mtype"),
                            target=spec.get("target"))
            if len(t):
                sel.append(t)
        if sel:
            S = pd.concat(sel)
            out["selected_legs"] = {
                "n": int(len(S)), "hit": round(float(S.hit.mean()), 4),
                "price": round(float(S.price.mean()), 4),
                "edge": round(float((S.hit - S.price).mean()), 4),
                "top_date_share": round(float(S.date.value_counts(normalize=True).max()), 3),
                "top_game_share": round(float(S.game.value_counts(normalize=True).max()), 3),
            }
    # Kalshi transfer for simple price-rank shapes
    if spec["family"] != "kalshi_transfer" and spec["source"] == "real_kalshi_ticket_legs" \
            and spec["rank"] == "price" and not spec.get("filter") and not spec.get("band") \
            and spec["policy"] in ("floor_topk", "payout_target"):
        pk = pool_for_kalshi(kal, floor=spec.get("floor"))
        ak = build_tickets(pk, rank_col="price_rank", k=spec.get("k"), date_col="date",
                           game_col="game", price_col="price", hit_col="hit", tie_col="tie",
                           policy=spec["policy"], max_per_game=1,
                           per_player=(spec.get("alt") == "per_player"),
                           per_mtype=False, target=spec.get("target"))
        if len(ak):
            out["kalshi_transfer"] = {
                "n_tickets": int(len(ak)), "p_zero_miss": round(float(ak.allhit.mean()), 4),
                "mean_implied": round(float(ak.prodp.mean()), 4),
                "edge": round(float(ak.allhit.mean() - ak.prodp.mean()), 4)}
    return out


elig_new = L[(L.n_tickets >= 10) & (L.n_dates >= 5) & (L.folds_tested >= 2) &
             L.p_cons.notna() & (L.family != "kalshi_transfer")].copy()
top_minp = elig_new.sort_values(["p_cons", "n_tickets"], ascending=[True, False]).head(6)
top_p0 = elig_new[elig_new.median_payout >= 1.25].sort_values(
    ["p_zero_miss", "p_cons"], ascending=[False, True]).head(6)
rt_new = []
rt_seen = set()
for label, sub in [("min_p_cons", top_minp), ("max_p0_payout_ge_1.25", top_p0)]:
    for _, r in sub.iterrows():
        key = (r["source"], r["policy"], r["rank"], r["floor"], r["band"], r["k"],
               r["filter"], r["target"], r["alt"])
        if key in rt_seen:
            continue
        rt_seen.add(key)
        rd = r.to_dict()
        rd["_selection"] = label
        try:
            res = rt_signal(rd)
            res["selection"] = label
            rt_new.append(res)
        except Exception as e:  # noqa
            rt_new.append({"selection": label, "family": r["family"],
                           "spec": {kk: str(rd.get(kk)) for kk in
                                    ["policy", "rank", "floor", "k", "filter", "alt"]},
                           "error": str(e)})

# ---------------- freeze candidate selection (fixed pre-holdout rule) ----------------
NEW_FAMILIES = ["tie_avg_frontier", "new_rank2", "new_filter2", "anchor_fill", "kalshi_transfer"]
frozen_cands = []
frozen_specs = set()


def cand_spec_from_row(r):
    return {
        "source": r["source"], "policy": r["policy"], "rank": r["rank"],
        "floor": float(r["floor"]) if pd.notna(r["floor"]) else None,
        "band": r["band"] if pd.notna(r["band"]) else None,
        "k": int(r["k"]) if pd.notna(r["k"]) else None,
        "filter": r["filter"] if pd.notna(r["filter"]) else None,
        "target": float(r["target"]) if pd.notna(r["target"]) else None,
        "alt": r["alt"] if pd.notna(r["alt"]) else None,
        "family": r["family"],
    }


def cand_record(r, bucket):
    spec = cand_spec_from_row(r)
    rec = dict(spec)
    rec["candidate_bucket"] = bucket
    for kk in ["n_tickets", "n_dates", "hits", "p_zero_miss", "wilson_lo", "mean_implied",
               "median_payout", "ev_per_dollar", "edge", "mean_k", "folds_tested",
               "folds_edge_pos", "min_fold_p0", "p_cons", "q_bh_edge", "bh_q10_edge",
               "bonf_edge", "q_bh_cumulative", "bh_q10_cumulative", "p_binom",
               "p_boot_date"]:
        v = r.get(kk)
        if isinstance(v, (np.floating, float)) and pd.isna(v):
            v = None
        if isinstance(v, (np.integer,)):
            v = int(v)
        rec[kk] = v
    rec["fold_detail"] = r.get("fold_detail")
    return rec


def add_frozen(rec):
    kk = variant_key(rec)
    if kk in frozen_specs:
        return
    frozen_specs.add(kk)
    frozen_cands.append(rec)


for fam in NEW_FAMILIES:
    sub = L[(L.family == fam) & (L.n_tickets >= 10) & (L.n_dates >= 5) &
            (L.folds_tested >= 2) & L.p_cons.notna()].copy()
    if len(sub) == 0:
        continue
    b1 = sub[sub.median_payout >= 1.25].sort_values(
        ["p_zero_miss", "p_cons", "n_tickets"], ascending=[False, True, False])
    if len(b1):
        add_frozen(cand_record(b1.iloc[0], f"{fam}__p0_payout_ge_1.25"))
    b2 = sub[sub.median_payout >= 1.50].sort_values(
        ["p_zero_miss", "p_cons", "n_tickets"], ascending=[False, True, False])
    if len(b2):
        add_frozen(cand_record(b2.iloc[0], f"{fam}__p0_payout_ge_1.50"))
    b3 = sub.sort_values(["p_cons", "n_tickets"], ascending=[True, False])
    if len(b3):
        add_frozen(cand_record(b3.iloc[0], f"{fam}__min_p_cons"))

# R2 carry-over candidate: lead_early floor 0.80 k=8 was tested in R2 but never frozen/scored.
carry = prior_L[(prior_L.source == "real_kalshi_ticket_legs") & (prior_L.policy == "floor_topk") &
                (prior_L["rank"] == "lead_early") & (prior_L.floor == 0.80) & (prior_L.k == 8)]
if len(carry):
    cr = carry.iloc[0].to_dict()
    crec = cand_record(cr, "r2_carryover__lead_early_f0.80_k8")
    crec["family"] = "r2_carryover"
    crec["rank"] = "lead_early"
    crec["floor"] = 0.80
    crec["k"] = 8
    crec["filter"] = None
    crec["target"] = None
    crec["alt"] = None
    # ensure numeric cleanliness
    for kk in ["p_zero_miss", "mean_implied", "median_payout", "edge", "p_cons", "q_bh_edge"]:
        if isinstance(crec.get(kk), (np.floating, float)) and pd.isna(crec.get(kk)):
            crec[kk] = None
    add_frozen(crec)

with open(WORK / "frozen_candidates.json", "w") as f:
    json.dump(frozen_cands, f, indent=1, default=str, sort_keys=True)
cand_sha = hashlib.sha256((WORK / "frozen_candidates.json").read_bytes()).hexdigest()

manifest = {
    "study": "GB200-003-R3 C_frontier NBA (refill pass 3)",
    "frozen_utc": "2026-12-30",
    "holdout_start": "2026-12-28",
    "discovery_source": "real_distinct_legs NBA is_holdout==0 pregame live!=True; kalshi_legs_85_95 NBA date<2026-12-28",
    "candidate_count": len(frozen_cands),
    "candidates_sha256": cand_sha,
    "verdict_rule": {
        "CONFIRMED": "discovery BH q<=0.10 AND 3/3 folds edge+ (folds_tested>=2) AND holdout leg-level floor/band edge>=0 AND holdout independent-slate tickets n>=10 AND holdout P0 >= discovery-0.05",
        "NOT CONFIRMED": "holdout leg-level edge<-0.03 with n_legs>=20, OR holdout combo P0 < 0.5*discovery P0 with combo n>=10, OR holdout independent-slate tickets all miss (n>=1, discovery P0>=0.5)",
        "INCONCLUSIVE": "otherwise (in particular, holdout has only 2 slates so independent-slate n<=2)",
    },
    "new_variant_count": int(len(L)),
    "prior_variant_count": int(len(prior_L)),
    "prior_key_count": int(len(prior_keys)),
    "cumulative_variant_count": int(len(prior_L) + len(L)),
    "skipped_prior_dupes": int(skipped_prior),
    "skipped_internal_dupes": int(skipped_dup),
    "families": {str(k): int(v) for k, v in L.family.value_counts().items()},
}
with open(WORK / "frozen_manifest_refill3.json", "w") as f:
    json.dump(manifest, f, indent=1, default=str)
(WORK / "frozen_candidates.sha256").write_text(cand_sha + "\n")

summary = {
    "meta": {
        "sport": "nba",
        "discovery_real_legs": int(len(real)),
        "discovery_real_dates": int(real.date.nunique()),
        "discovery_real_games": int(real.game.nunique()),
        "discovery_kalshi_legs": int(len(kal)),
        "discovery_kalshi_dates": int(kal.date.nunique()),
        "discovery_kalshi_games": int(kal.game.nunique()),
        "new_variants_tested": int(len(L)),
        "valid_p_variants": int(valid.sum()),
        "skipped_prior_dupes": int(skipped_prior),
        "skipped_internal_dupes": int(skipped_dup),
        "prior_variants": int(len(prior_L)),
        "prior_keys": int(len(prior_keys)),
        "cumulative_variants": int(len(prior_L) + len(L)),
        "bh_q10_edge_pass_new": int(L.bh_q10_edge.sum()),
        "bh_q10_edge_pass_note": "cumulative BH recomputed on concatenated prior+new p-values",
        "bonferroni_alpha_new": bonf_alpha,
        "bonferroni_edge_pass_new": int(L.bonf_edge.sum()),
        "bh_q10_edge_pass_cumulative": int(L.bh_q10_cumulative.sum()),
        "families": {str(k): int(v) for k, v in L.family.value_counts().items()},
        "frozen_candidate_count": int(len(frozen_cands)),
        "frozen_candidate_sha256": cand_sha,
        "seconds": round(time.time() - T0, 1),
    },
    "band_table": band_table,
    "r2_frozen_kalshi_transfer": r2_transfer,
    "r3_top_signal_redteam": rt_new,
    "frozen_candidate_buckets": [c["candidate_bucket"] for c in frozen_cands],
}
with open(WORK / "discovery_summary.json", "w") as f:
    json.dump(summary, f, indent=1, default=str)

print(json.dumps(summary["meta"], indent=1))
print("--- prior family top rows ---")
if len(prior_L):
    pass
print("--- frozen new candidates ---")
for c in frozen_cands:
    print(f"{c['candidate_bucket']} | {c['source']} {c['policy']} r={c['rank']} fl={c['floor']} "
          f"band={c['band']} k={c['k']} filt={c['filter']} tgt={c['target']} alt={c['alt']} | "
          f"n={c['n_tickets']} p0={c['p_zero_miss']} implied={c['mean_implied']} "
          f"payout={c['median_payout']} edge={c['edge']} folds={c['folds_edge_pos']}/{c['folds_tested']} "
          f"p={c['p_cons']} q={c['q_bh_edge']}")
