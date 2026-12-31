#!/usr/bin/env python3
"""GB200-003-R2 C_frontier NBA -- refill pass 2 discovery scan (NEW variants only).

NEVER reads holdout rows. Discovery = real_distinct_legs NBA is_holdout==0,
pregame (live != True); secondary = kalshi_legs_85_95 NBA (pre-2026-12-28).
"""
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from defs_refill2 import (BASE, WORK, PRIOR_WORK, FILTER_NAMES, GAME_LINE_MTYPES,
                          apply_filter, band_str, build_tickets, cluster_p, eval_tickets,
                          load_kalshi, load_prior, load_real, pool_for_kalshi,
                          pool_for_real, variant_key, fold_of)

T0 = time.time()

real = load_real("discovery")
kal = load_kalshi()
print(f"discovery real pregame legs={len(real)} dates={real.date.nunique()} games={real.game.nunique()}")
print(f"discovery kalshi NBA legs={len(kal)} dates={kal.date.nunique()} games={kal.game.nunique()}")

prior_L, prior_frozen = load_prior()
prior_keys = set()
for r in prior_L.to_dict("records"):
    prior_keys.add(variant_key({
        "source": r.get("source"), "policy": r.get("policy"), "rank": r.get("rank"),
        "floor": r.get("floor") if pd.notna(r.get("floor")) else None,
        "band": r.get("band") if pd.notna(r.get("band")) else None,
        "k": r.get("k") if pd.notna(r.get("k")) else None,
        "filter": None, "target": None, "alt": None,
    }))
print("prior variant keys loaded:", len(prior_keys))

seen = set()
ledger = []
skipped_prior = 0
skipped_dup = 0

RANK_COLS = {
    "price": "price_rank", "mp": "mp_rank", "model_p": "model_p_rank",
    "cal_p": "cal_p_rank", "edge_model": "edge_model_rank", "edge_cal": "edge_cal_rank",
    "n_tickets": "n_tickets_rank", "lead_early": "lead_early_rank",
    "lead_late": "lead_late_rank",
}


def add_variant(meta, pool, source="real", use_kalshi=False):
    global skipped_prior, skipped_dup
    key = variant_key(meta)
    if key in prior_keys:
        skipped_prior += 1
        return None
    if key in seen:
        skipped_dup += 1
        return None
    seen.add(key)
    rc = RANK_COLS[meta["rank"]]
    policy = meta["policy"]
    dfp = pool
    if use_kalshi:
        a = build_tickets(dfp, rank_col=rc, k=meta.get("k"), date_col="date", game_col="game",
                          price_col="price", hit_col="hit", tie_col="tie",
                          policy=policy, max_per_game=1,
                          per_player=(meta.get("alt") == "per_player"),
                          per_mtype=(meta.get("alt") == "per_mtype"),
                          target=meta.get("target"))
    else:
        a = build_tickets(dfp, rank_col=rc, k=meta.get("k"), date_col="date", game_col="game",
                          price_col="price", hit_col="hit", tie_col="tie",
                          policy=policy, max_per_game=(2 if meta.get("alt") == "max2_per_game" else 1),
                          per_player=(meta.get("alt") == "per_player"),
                          per_mtype=(meta.get("alt") == "per_mtype"),
                          target=meta.get("target"))
    row = eval_tickets(a, meta)
    ledger.append(row)
    return row


# ============ Family 1: new finer floors, price rank (real) ============
NEW_FLOORS = [0.82, 0.84, 0.86, 0.87, 0.89, 0.91, 0.93, 0.945]
KS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15]
for fl in NEW_FLOORS:
    pool = pool_for_real(real, floor=fl)
    for k in KS:
        add_variant(dict(source="real_kalshi_ticket_legs", policy="floor_topk", rank="price",
                         floor=fl, band=None, k=k, filter=None, target=None, alt=None,
                         family="new_floor_price"), pool)

# ============ Family 2: new narrow bands, price rank (real) ============
NEW_BANDS = [(0.84, 0.86), (0.86, 0.88), (0.89, 0.91), (0.91, 0.93),
             (0.93, 0.95), (0.95, 0.97), (0.97, 0.99), (0.99, 1.001)]
for lo, hi in NEW_BANDS:
    pool = pool_for_real(real, band=(lo, hi))
    for k in [1, 2, 3, 4, 5, 6, 8]:
        add_variant(dict(source="real_kalshi_ticket_legs", policy="band_topk", rank="price",
                         floor=None, band=band_str(lo, hi), k=k, filter=None, target=None, alt=None,
                         family="new_band_price"), pool)

# ============ Family 3: new rank rules (real) ============
NEW_RANKS = ["model_p", "cal_p", "edge_model", "edge_cal", "n_tickets", "lead_early", "lead_late"]
for rk in NEW_RANKS:
    for fl in [0.80, 0.85, 0.88, 0.90, 0.92]:
        pool = pool_for_real(real, floor=fl)
        for k in [1, 2, 3, 4, 5, 6, 8]:
            add_variant(dict(source="real_kalshi_ticket_legs", policy="floor_topk", rank=rk,
                             floor=fl, band=None, k=k, filter=None, target=None, alt=None,
                             family="new_rank"), pool)

# ============ Family 4: leg-filter-conditioned floor_topk (real) ============
for fn in FILTER_NAMES:
    for fl in [0.80, 0.85, 0.88, 0.90, 0.92]:
        pool = pool_for_real(real, floor=fl, filter_name=fn)
        for k in [1, 2, 3, 4, 5, 6, 8]:
            add_variant(dict(source="real_kalshi_ticket_legs", policy="floor_topk", rank="price",
                             floor=fl, band=None, k=k, filter=fn, target=None, alt=None,
                             family="filter_conditioned"), pool)

# ============ Family 5: alternative diversification policies (real) ============
for alt in ["per_player", "per_mtype", "max2_per_game"]:
    for fl in [0.80, 0.85, 0.88, 0.90, 0.92]:
        pool = pool_for_real(real, floor=fl)
        for k in [2, 3, 4, 5, 6, 8]:
            add_variant(dict(source="real_kalshi_ticket_legs", policy="floor_topk", rank="price",
                             floor=fl, band=None, k=k, filter=None, target=None, alt=alt,
                             family="alt_construction"), pool)

# ============ Family 6: payout-target greedy construction (real) ============
for fl in [0.80, 0.85, 0.88, 0.90]:
    pool = pool_for_real(real, floor=fl)
    for tgt in [1.10, 1.25, 1.50, 2.00]:
        add_variant(dict(source="real_kalshi_ticket_legs", policy="payout_target", rank="price",
                         floor=fl, band=None, k=None, filter=None, target=tgt, alt=None,
                         family="payout_target"), pool)

# ============ Family 7: all eligible legs at floor (real) ============
for fl in [0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.95]:
    pool = pool_for_real(real, floor=fl)
    add_variant(dict(source="real_kalshi_ticket_legs", policy="all_eligible", rank="price",
                     floor=fl, band=None, k=None, filter=None, target=None, alt=None,
                     family="all_eligible"), pool)

# ============ Kalshi 85-95 universe: new floors / bands / payout-target ============
KAL_NEW_FLOORS = [0.82, 0.84, 0.86, 0.87, 0.89, 0.91, 0.93]
for fl in KAL_NEW_FLOORS:
    pool = pool_for_kalshi(kal, floor=fl)
    for k in [1, 2, 3, 4, 5, 6, 8, 10]:
        add_variant(dict(source="kalshi_85_95_universe", policy="floor_topk", rank="price",
                         floor=fl, band=None, k=k, filter=None, target=None, alt=None,
                         family="kalshi_new_floor"), pool, use_kalshi=True)

for lo, hi in NEW_BANDS:
    pool = pool_for_kalshi(kal, band=(lo, hi))
    for k in [1, 2, 3, 4, 5, 6]:
        add_variant(dict(source="kalshi_85_95_universe", policy="band_topk", rank="price",
                         floor=None, band=band_str(lo, hi), k=k, filter=None, target=None, alt=None,
                         family="kalshi_new_band"), pool, use_kalshi=True)

for fl in [0.85, 0.88, 0.90]:
    pool = pool_for_kalshi(kal, floor=fl)
    for tgt in [1.10, 1.25, 1.50]:
        add_variant(dict(source="kalshi_85_95_universe", policy="payout_target", rank="price",
                         floor=fl, band=None, k=None, filter=None, target=tgt, alt=None,
                         family="kalshi_payout_target"), pool, use_kalshi=True)

print(f"new variants logged={len(ledger)} skipped_prior_dupes={skipped_prior} skipped_internal_dupes={skipped_dup}")

L = pd.DataFrame(ledger)
valid = L["p_cons"].notna()
pvals = L.loc[valid, "p_cons"].astype(float).values


def bh_q_apply(pvals, q=0.10):
    from defs_refill2 import bh_q
    return bh_q(pvals, q=q)


qvals, bh_pass = bh_q_apply(pvals, q=0.10)
bonf_alpha = 0.10 / max(len(pvals), 1)
L["q_bh_edge"] = None
L["bh_q10_edge"] = False
L["bonf_edge"] = False
L.loc[valid, "q_bh_edge"] = np.round(qvals, 5)
L.loc[valid, "bh_q10_edge"] = bh_pass
L.loc[valid, "bonf_edge"] = L.loc[valid, "p_cons"].astype(float) <= bonf_alpha

# cumulative BH with prior 354
prior_p = prior_L["p_cons"].dropna().astype(float).values
cum_q, cum_pass = bh_q_apply(np.concatenate([prior_p, pvals]), q=0.10)
L["q_bh_cumulative"] = None
L["bh_q10_cumulative"] = False
L.loc[valid, "q_bh_cumulative"] = np.round(cum_q[len(prior_p):], 5)
L.loc[valid, "bh_q10_cumulative"] = cum_pass[len(prior_p):]

with open(WORK / "discovery_ledger.jsonl", "w") as f:
    for rec in L.to_dict("records"):
        f.write(json.dumps(rec, default=str) + "\n")

# compact frontier table
front_cols = ["family", "source", "policy", "rank", "floor", "band", "filter", "target", "alt", "k",
              "n_tickets", "n_dates", "hits", "p_zero_miss", "wilson_lo", "mean_implied",
              "median_payout", "ev_per_dollar", "edge", "mean_k", "folds_tested", "folds_edge_pos",
              "min_fold_p0", "p_cons", "q_bh_edge", "bh_q10_edge", "bonf_edge", "q_bh_cumulative"]
L[front_cols].to_csv(WORK / "frontier_refill2.csv", index=False)


# baseline leg-level for reference
real_base = {"n": int(len(real)), "hit": round(float(real.hit.mean()), 4),
             "price": round(float(real.price.mean()), 4),
             "edge": round(float(real.hit.mean() - real.price.mean()), 5)}
kal_base = {"n": int(len(kal)), "hit": round(float(kal.hit.mean()), 4),
            "price": round(float(kal.price.mean()), 4),
            "edge": round(float(kal.hit.mean() - kal.price.mean()), 5)}

# ---------------- red-team prior frozen candidates (discovery only) ----------------
def rank_col_for(r):
    return RANK_COLS[r]


def build_tickets_for_spec(d, spec, source):
    if source == "kalshi_85_95_universe":
        pool = pool_for_kalshi(d, floor=spec.get("floor"), band=None)
    else:
        pool = pool_for_real(d, floor=spec.get("floor"), band=None)
    if spec.get("band"):
        lo, hi = [float(x) for x in str(spec["band"]).strip("[]()").split(",")]
        if source == "kalshi_85_95_universe":
            pool = pool_for_kalshi(d, band=(lo, hi))
        else:
            pool = pool_for_real(d, band=(lo, hi))
    if spec.get("filter"):
        pool = apply_filter(pool, spec["filter"])
    rc = rank_col_for(spec.get("rank", "price"))
    a = build_tickets(pool, rank_col=rc, k=spec.get("k"), date_col="date", game_col="game",
                      price_col="price", hit_col="hit", tie_col="tie",
                      policy=spec.get("policy", "floor_topk"),
                      max_per_game=(2 if spec.get("alt") == "max2_per_game" else 1),
                      per_player=(spec.get("alt") == "per_player"),
                      per_mtype=(spec.get("alt") == "per_mtype"),
                      target=spec.get("target"))
    return pool, a


def pool_legs_for_spec(d, spec, source):
    if source == "kalshi_85_95_universe":
        pool = pool_for_kalshi(d, floor=spec.get("floor"), band=None)
    else:
        pool = pool_for_real(d, floor=spec.get("floor"), band=None)
    if spec.get("band"):
        lo, hi = [float(x) for x in str(spec["band"]).strip("[]()").split(",")]
        pool = (pool_for_kalshi if source == "kalshi_85_95_universe" else pool_for_real)(d, band=(lo, hi))
    if spec.get("filter"):
        if source == "real_kalshi_ticket_legs":
            pool = apply_filter(pool, spec["filter"])
    return pool


def redteam_real_tickets(spec, source="real_kalshi_ticket_legs", d=real):
    pool, a = build_tickets_for_spec(d, spec, source)
    if len(a) == 0:
        return {"n_tickets": 0}
    p0 = float(a.allhit.mean())
    implied = float(a.prodp.mean())
    edge = p0 - implied
    # leave-one-ticket-out (equals leave-one-date-out: one ticket/slate)
    if len(a) >= 2:
        oks = []
        for i in range(len(a)):
            sub = a.drop(a.index[i])
            oks.append(float(sub.allhit.mean() - sub.prodp.mean()))
        loo_worst_edge = min(oks)
        loo_worst_p0 = min(float(a.drop(a.index[i]).allhit.mean()) for i in range(len(a)))
    else:
        loo_worst_edge = loo_worst_p0 = None
    # leg composition: recreate selected legs per slate
    sel_legs = []
    for date, g in pool.groupby("date"):
        t = select_legs_imported(g, spec)
        if len(t):
            sel_legs.append(t)
    comp = {}
    if sel_legs:
        S = pd.concat(sel_legs)
        comp = {
            "n_selected_leg_instances": int(len(S)),
            "share_props": round(float(S.mtype.astype(str).str.startswith("prop").mean()), 3),
            "share_prot": round(float((S.prot == True).mean()), 3),
            "model_cov": round(float(S.model_p.notna().mean()), 3),
            "median_lead_h": round(float(S.lead_h.median()), 3) if S.lead_h.notna().any() else None,
            "leg_hit": round(float(S.hit.mean()), 4),
            "leg_price": round(float(S.price.mean()), 4),
            "leg_edge": round(float(S.hit.mean() - S.price.mean()), 4),
            "top_date_share_selected_legs": round(float(S.date.value_counts(normalize=True).max()), 3),
            "top_game_share_selected_legs": round(float(S.game.value_counts(normalize=True).max()), 3),
        }
        # leave-one-game-out leg-level edge over selected legs
        if S.game.nunique() >= 2:
            worst = None
            for gmv in S.game.unique():
                sub = S[S.game != gmv]
                e = float(sub.hit.mean() - sub.price.mean())
                worst = e if worst is None else min(worst, e)
            comp["leg_logo_worst_edge"] = round(worst, 4)
        # mtype hits
        comp["mtype_breakdown"] = {str(k): [int(v), round(float(S[S.mtype == k].hit.mean()), 3), int(S[S.mtype == k].price.size)]
                                   for k, v in S.mtype.value_counts().head(6).items()}
    return {
        "n_tickets": int(len(a)), "n_dates": int(a.date.nunique()), "hits": int(a.allhit.sum()),
        "p_zero_miss": round(p0, 5), "mean_implied": round(implied, 5),
        "median_payout": round(float((1.0 / a.prodp).median()), 3),
        "edge": round(edge, 5), "loo_worst_edge": round(loo_worst_edge, 5) if loo_worst_edge is not None else None,
        "loo_worst_p0": round(loo_worst_p0, 4) if loo_worst_p0 is not None else None,
        "composition": comp,
    }


def select_legs_imported(g, spec):
    from defs_refill2 import select_legs
    return select_legs(g, k=spec.get("k"), rank_col=RANK_COLS[spec.get("rank", "price")],
                       game_col="game", price_col="price", hit_col="hit", tie_col="tie",
                       policy=spec.get("policy", "floor_topk"),
                       max_per_game=(2 if spec.get("alt") == "max2_per_game" else 1),
                       per_player=(spec.get("alt") == "per_player"),
                       per_mtype=(spec.get("alt") == "per_mtype"),
                       target=spec.get("target"))


prior_rt = []
for c in prior_frozen.get("candidates", []):
    spec = {k: c.get(k) for k in ["policy", "rank", "floor", "band", "k"]}
    spec["source"] = c.get("source")
    spec["filter"] = None
    spec["target"] = None
    spec["alt"] = None
    rt = redteam_real_tickets(spec, source=spec["source"], d=real)
    prior_rt.append({
        "candidate_bucket": c.get("candidate_bucket"), "policy": spec["policy"], "rank": spec["rank"],
        "floor": spec["floor"], "band": spec["band"], "k": spec["k"],
        "prior_disc_p0": c.get("p_zero_miss"), "prior_disc_implied": c.get("mean_implied"),
        "prior_disc_payout": c.get("median_payout"), "prior_disc_edge": c.get("edge"),
        "prior_disc_folds": f"{c.get('folds_edge_pos')}/{c.get('folds_tested')}",
        "prior_disc_p_cons": c.get("p_cons"), "prior_disc_q_bh": c.get("q_bh_edge"),
        "redteam": rt,
    })

# prior discovery sensitivity rows NOT frozen: best p_cons and best p0 at payout>=1.25
frozen_keys_prior = {variant_key({"source": c.get("source"), "policy": c.get("policy"),
                                  "rank": c.get("rank"), "floor": c.get("floor"),
                                  "band": c.get("band"), "k": c.get("k"),
                                  "filter": None, "target": None, "alt": None})
                     for c in prior_frozen.get("candidates", [])}
PR = prior_L.copy()
PR["_key"] = [variant_key({"source": r.get("source"), "policy": r.get("policy"),
                           "rank": r.get("rank"), "floor": r.get("floor") if pd.notna(r.get("floor")) else None,
                           "band": r.get("band") if pd.notna(r.get("band")) else None,
                           "k": r.get("k") if pd.notna(r.get("k")) else None,
                           "filter": None, "target": None, "alt": None})
              for r in PR.to_dict("records")]
elig_prior = PR[(~PR._key.isin(frozen_keys_prior)) & (PR.n_tickets >= 10) & (PR.folds_tested >= 2) &
                PR.p_cons.notna()].copy()
prior_sens = []
if len(elig_prior):
    top_minp = elig_prior.sort_values(["p_cons", "n_tickets"], ascending=[True, False]).head(3)
    top_p0 = elig_prior[elig_prior.median_payout >= 1.25].sort_values(
        ["p_zero_miss", "p_cons"], ascending=[False, True]).head(3)
    seen_sens = set()
    for _, r in pd.concat([top_minp, top_p0]).iterrows():
        kk = (r["source"], r["policy"], r["rank"], r["floor"], r["band"], r["k"])
        if kk in seen_sens:
            continue
        seen_sens.add(kk)
        spec = {k: (None if pd.isna(r.get(k)) else r.get(k)) for k in ["policy", "rank", "floor", "band", "k"]}
        spec["source"] = r["source"]
        spec["filter"] = None
        spec["target"] = None
        spec["alt"] = None
        rt = redteam_real_tickets(spec, source=spec["source"], d=real)
        prior_sens.append({
            "prior_row": {k: (None if pd.isna(r.get(k)) else (float(r.get(k)) if isinstance(r.get(k), (np.floating, float, int, np.integer)) else r.get(k)))
                          for k in ["source", "policy", "rank", "floor", "band", "k", "n_tickets", "n_dates",
                                    "hits", "p_zero_miss", "wilson_lo", "mean_implied", "median_payout",
                                    "ev_per_dollar", "edge", "folds_tested", "folds_edge_pos", "min_fold_p0",
                                    "p_cons", "q_bh_edge"]},
            "redteam": rt,
        })

redteam = {
    "prior_frozen_candidates": prior_rt,
    "prior_sensitivity_candidates": prior_sens,
}
with open(WORK / "redteam_discovery.json", "w") as f:
    json.dump(redteam, f, indent=1, default=str)

# ---------------- top new signals red-team ----------------
elig_new = L[(L.n_tickets >= 10) & (L.n_dates >= 5) & (L.folds_tested >= 2) & L.p_cons.notna()].copy()
top_minp_new = elig_new.sort_values(["p_cons", "n_tickets"], ascending=[True, False]).head(8)
top_p0_new = elig_new[elig_new.median_payout >= 1.25].sort_values(
    ["p_zero_miss", "p_cons"], ascending=[False, True]).head(8)
new_rt_rows = []
for label, dfsub in [("min_p_cons", top_minp_new), ("max_p0_payout_ge_1.25", top_p0_new)]:
    for _, r in dfsub.iterrows():
        spec = {"source": r["source"], "policy": r["policy"], "rank": r["rank"],
                "floor": r["floor"] if pd.notna(r["floor"]) else None,
                "band": r["band"] if pd.notna(r["band"]) else None,
                "k": r["k"] if pd.notna(r["k"]) else None,
                "filter": r["filter"] if pd.notna(r["filter"]) else None,
                "target": r["target"] if pd.notna(r["target"]) else None,
                "alt": r["alt"] if pd.notna(r["alt"]) else None}
        rt = redteam_real_tickets(spec, source=spec["source"], d=real)
        new_rt_rows.append({
            "selection": label, "family": r["family"], "spec": spec,
            "disc": {kk: (None if pd.isna(r.get(kk)) else r.get(kk)) for kk in
                     ["n_tickets", "p_zero_miss", "mean_implied", "median_payout", "edge",
                      "folds_tested", "folds_edge_pos", "min_fold_p0", "p_cons", "q_bh_edge"]},
            "redteam": rt,
        })
with open(WORK / "redteam_new_signals.json", "w") as f:
    json.dump(new_rt_rows, f, indent=1, default=str)

# ---------------- freeze candidate selection (fixed pre-holdout rule) ----------------
FAMILIES = sorted(L.family.dropna().unique().tolist())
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
               "median_payout", "ev_per_dollar", "edge", "mean_k", "folds_tested", "folds_edge_pos",
               "min_fold_p0", "p_cons", "q_bh_edge", "bh_q10_edge", "bonf_edge",
               "q_bh_cumulative", "bh_q10_cumulative", "p_binom", "p_boot_date"]:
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


for fam in FAMILIES:
    sub = L[(L.family == fam) & (L.n_tickets >= 10) & (L.n_dates >= 5) &
            (L.folds_tested >= 2) & L.p_cons.notna()].copy()
    if len(sub) == 0:
        continue
    # bucket 1: highest P0 at meaningful payout >=1.25
    b1 = sub[sub.median_payout >= 1.25].sort_values(
        ["p_zero_miss", "p_cons", "n_tickets"], ascending=[False, True, False])
    if len(b1):
        add_frozen(cand_record(b1.iloc[0], f"{fam}__p0_payout_ge_1.25"))
    # bucket 2: highest P0 at payout >=1.50
    b2 = sub[sub.median_payout >= 1.50].sort_values(
        ["p_zero_miss", "p_cons", "n_tickets"], ascending=[False, True, False])
    if len(b2):
        add_frozen(cand_record(b2.iloc[0], f"{fam}__p0_payout_ge_1.50"))
    # bucket 3: strongest multiplicity-relevant p (min p_cons)
    b3 = sub.sort_values(["p_cons", "n_tickets"], ascending=[True, False])
    if len(b3):
        add_frozen(cand_record(b3.iloc[0], f"{fam}__min_p_cons"))

# add prior discovery sensitivity rows (not frozen/scored in pass 0), frozen now for one holdout pass
for ps in prior_sens:
    pr = ps["prior_row"]
    rec = {
        "source": pr["source"], "policy": pr["policy"], "rank": pr["rank"],
        "floor": pr["floor"], "band": pr["band"], "k": pr["k"],
        "filter": None, "target": None, "alt": None, "family": "prior_redteam",
        "candidate_bucket": "prior_redteam__" + str(pr["policy"]) + "_r" + str(pr["rank"]) +
                            "_f" + str(pr["floor"]) + "_b" + str(pr["band"]) + "_k" + str(pr["k"]),
    }
    for kk in ["n_tickets", "n_dates", "hits", "p_zero_miss", "wilson_lo", "mean_implied",
               "median_payout", "ev_per_dollar", "edge", "folds_tested", "folds_edge_pos",
               "min_fold_p0", "p_cons", "q_bh_edge", "bh_q10_edge", "bonf_edge"]:
        v = pr.get(kk)
        rec[kk] = v
    add_frozen(rec)

with open(WORK / "frozen_candidates.json", "w") as f:
    json.dump(frozen_cands, f, indent=1, default=str, sort_keys=True)
cand_sha = hashlib.sha256((WORK / "frozen_candidates.json").read_bytes()).hexdigest()

manifest = {
    "study": "GB200-003-R2 C_frontier NBA (refill pass 2)",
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
    "cumulative_variant_count": int(len(prior_L) + len(L)),
    "skipped_prior_dupes": int(skipped_prior),
    "skipped_internal_dupes": int(skipped_dup),
}
with open(WORK / "frozen_manifest_refill2.json", "w") as f:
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
        "cumulative_variants": int(len(prior_L) + len(L)),
        "bh_q10_edge_pass_new": int(L.bh_q10_edge.sum()),
        "bonferroni_alpha_new": bonf_alpha,
        "bonferroni_edge_pass_new": int(L.bonf_edge.sum()),
        "bh_q10_edge_pass_cumulative": int(L.bh_q10_cumulative.sum()),
        "families": {str(k): int(v) for k, v in L.family.value_counts().items()},
        "frozen_candidate_count": int(len(frozen_cands)),
        "frozen_candidate_sha256": cand_sha,
        "seconds": round(time.time() - T0, 1),
    },
    "baseline_leg_level": {"real_pregame_discovery": real_base,
                           "kalshi_85_95_discovery": kal_base},
    "prior_redteam": prior_rt,
    "prior_sensitivity_redteam": prior_sens,
    "frozen_candidate_buckets": [c["candidate_bucket"] for c in frozen_cands],
}
with open(WORK / "discovery_summary.json", "w") as f:
    json.dump(summary, f, indent=1, default=str)

print(json.dumps(summary["meta"], indent=1))
print("--- prior frozen redteam ---")
for r in prior_rt:
    rt = r["redteam"]
    print(f"{r['candidate_bucket']} | n={rt.get('n_tickets')} p0={rt.get('p_zero_miss')} "
          f"edge={rt.get('edge')} loo_worst={rt.get('loo_worst_edge')}")
print("--- frozen new candidates ---")
for c in frozen_cands:
    print(f"{c['candidate_bucket']} | {c['source']} {c['policy']} r={c['rank']} fl={c['floor']} "
          f"band={c['band']} k={c['k']} filt={c['filter']} tgt={c['target']} alt={c['alt']} | "
          f"n={c['n_tickets']} p0={c['p_zero_miss']} implied={c['mean_implied']} "
          f"payout={c['median_payout']} edge={c['edge']} folds={c['folds_edge_pos']}/{c['folds_tested']} "
          f"p={c['p_cons']} q={c['q_bh_edge']}")
