#!/usr/bin/env python3
"""GB200-001 refill pass 3 -- discovery scan + red-team diagnostics (NBA 80-95% band).

NEW variants only (no duplicate masks of pass 1 / pass 2 ledgers) + red-team diagnostics
of earlier GB200-001 candidates. HOLD DISCIPLINE: only is_holdout==0 rows are used for
every discovery statistic here; rules are frozen before the holdout is read.
"""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd

import r3_defs as R
from base_defs import (add_folds, cluster_stats_both, fold_info, bh_mask,
                       logo_worst, lodo_worst)

WORK = Path("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-001-R3_work")
pd.set_option("display.width", 260)
UNUSABLE = R.UNUSABLE
KEY_DIMS = ["f_market", "f_band", "f_side", "f_live", "f_prot"]
NONKEY = ["f_lead_h", "f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate",
          "f_dnp5", "f_gap", "f_model", "f_home_away", "f_opp_b2b", "f_period"]

allb = R.load_band_rows(include_holdout=True)
disc = allb[allb.is_holdout == 0].copy()
assert disc.placed_date.max() < "2026-12-28"
assert (disc.is_holdout == 0).all()
disc, fold_map = add_folds(disc, disc.placed_date.unique())
print("REAL discovery:", len(disc), "rows,", disc.game_key.nunique(), "games,",
      disc.placed_date.nunique(), "dates; folds:", fold_map)


def fp(mask):
    return hashlib.md5(np.packbits(np.asarray(mask, dtype=np.uint8)).tobytes()).hexdigest()


# ---------------- prior mask fingerprints (pass 1 + pass 2 formal ledgers) ----------------
prior_fp = {}


def add_prior_fp(mask, name):
    if mask.sum() > 0:
        prior_fp[fp(mask)] = name


try:
    r1 = pd.read_csv("/workspace/master-betting/research/freebuff_runs/gb200_001_nba_band_situations_work/real_scan_ledger.csv")
    for rule in r1["rule"].astype(str).unique():
        if rule.startswith("T3-3:"):
            m = ((disc.price < 0.85) & (disc.base_start_rate_l10 > 0.001) &
                 (disc.base_start_rate_l10 < 0.5)).values
            add_prior_fp(m, rule)
            continue
        ok = True
        m = np.ones(len(disc), dtype=bool)
        for part in rule.split(" AND "):
            if "=" not in part:
                ok = False
                break
            col, val = part.split("=", 1)
            if col not in disc.columns:
                ok = False
                break
            m &= (disc[col].astype(str).values == val)
        if ok:
            add_prior_fp(m, rule)
except Exception as e:
    print("WARN prior R1 fingerprint load:", e)

try:
    r2 = pd.read_csv("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-001-R2_work/real_refill_ledger.csv")
    for rule in r2["rule"].astype(str).unique():
        if rule.startswith("T3-3:"):
            m = ((disc.price < 0.85) & (disc.base_start_rate_l10 > 0.001) &
                 (disc.base_start_rate_l10 < 0.6)).values
            add_prior_fp(m, rule)
            continue
        ok = True
        m = np.ones(len(disc), dtype=bool)
        for part in rule.split(" AND "):
            if "=" not in part:
                ok = False
                break
            col, val = part.split("=", 1)
            if col not in disc.columns:
                ok = False
                break
            m &= (disc[col].astype(str).values == val)
        if ok:
            add_prior_fp(m, rule)
except Exception as e:
    print("WARN prior R2 fingerprint load:", e)
print("prior formal mask fingerprints loaded:", len(prior_fp))

rows_real = []
seen_fp = dict(prior_fp)
skipped = []


def _stats_row(g, family, depth, dims, rule, spec):
    if len(g) < 30 or g.game_key.nunique() < 5:
        return None
    st = cluster_stats_both(g)
    fi = fold_info(g)
    r = {
        "sport": "nba", "family": family, "depth": depth, "dims": dims, "rule": rule,
        "spec": json.dumps(spec, separators=(",", ":")),
        "n": st["n"], "hits": st["hits"], "hit": round(st["hit"], 4),
        "price": round(st["price"], 4), "edge": round(st["edge"], 4),
        "se": round(st["se"], 4) if np.isfinite(st["se"]) else None,
        "p2": round(st["p2"], 4) if np.isfinite(st["p2"]) else None,
        "p2_date": round(st["p2_date"], 4) if np.isfinite(st["p2_date"]) else None,
        "p2_cons": round(st["p2_cons"], 4) if np.isfinite(st["p2_cons"]) else None,
        "games": st["games"], "dates": st["dates"],
        "folds_valid": fi["folds_valid"], "folds_same_sign": fi["folds_same_sign"],
        "fold_stable": fi["fold_stable"],
        "edge_F1": round(fi["edge_F1"], 4) if np.isfinite(fi["edge_F1"]) else None,
        "edge_F2": round(fi["edge_F2"], 4) if np.isfinite(fi["edge_F2"]) else None,
        "edge_F3": round(fi["edge_F3"], 4) if np.isfinite(fi["edge_F3"]) else None,
        "n_F1": fi["n_F1"], "n_F2": fi["n_F2"], "n_F3": fi["n_F3"],
        "direction": "keep" if st["edge"] > 0 else "avoid",
        "usable_feature": True,
    }
    return r


def add_cell(dim_levels, family, depth, dims):
    m = np.ones(len(disc), dtype=bool)
    clauses = []
    for dim, lv in dim_levels:
        if str(lv) in UNUSABLE:
            return
        m &= (disc[dim].astype(str).values == str(lv))
        clauses.append([dim, str(lv)])
    rule = " AND ".join(f"{d}={v}" for d, v in clauses)
    if m.sum() < 30 or disc.loc[m, "game_key"].nunique() < 5:
        return
    f = fp(m)
    if f in seen_fp:
        skipped.append({"rule": rule, "dup_of": seen_fp[f]})
        return
    seen_fp[f] = rule
    spec = {"type": "cell", "clauses": clauses}
    r = _stats_row(disc[m], family, depth, dims, rule, spec)
    if r is not None:
        rows_real.append(r)


def add_pred(key, text, family, depth="pred"):
    m = R.spec_mask(disc, {"type": "pred", "key": key})
    if m.sum() < 30 or disc.loc[m, "game_key"].nunique() < 5:
        skipped.append({"rule": text, "skipped": "n<30 or games<5", "n": int(m.sum())})
        return
    f = fp(m)
    if f in seen_fp:
        skipped.append({"rule": text, "dup_of": seen_fp[f]})
        return
    seen_fp[f] = text
    spec = {"type": "pred", "key": key}
    r = _stats_row(disc[m], family, depth, "pred", text, spec)
    if r is not None:
        r["pred_key"] = key
        rows_real.append(r)


# ---------------- A) one-way NEW dims ----------------
for dim in R.R3_DIMS:
    vc = disc[dim].astype(str).value_counts()
    for lv in sorted(vc.index):
        if lv in UNUSABLE:
            continue
        if dim == "f_leadmid" and lv not in R.LEADMID_NEW_LEVELS:
            continue
        if dim == "f_mktgrp" and lv not in R.MKTGRP_NEW_LEVELS:
            continue
        add_cell([(dim, lv)], "1way_r3", "1way", dim)

# ---------------- B) R3 new dims x other dims ----------------
R3_CROSS = {
    "f_mktgrp": KEY_DIMS[1:] + ["f_lead_h", "f_rest", "f_b2b", "f_spread", "f_l5min",
                                 "f_start_rate", "f_gap", "f_model", "f_home_away", "f_opp_b2b"],
    "f_leadmid": ["f_side", "f_band", "f_prot", "f_rest", "f_b2b", "f_spread", "f_l5min",
                  "f_start_rate", "f_gap", "f_model", "f_home_away", "f_opp_b2b"],
    "f_price_round5": KEY_DIMS + ["f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate",
                                  "f_gap", "f_model", "f_lead_h"],
    "f_gap_rel": KEY_DIMS + ["f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate",
                             "f_model", "f_lead_h"],
    "f_gap_abs": KEY_DIMS + ["f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate",
                             "f_model", "f_lead_h"],
    "f_restfine": KEY_DIMS + ["f_spread", "f_l5min", "f_start_rate", "f_gap", "f_model",
                              "f_home_away", "f_opp_b2b", "f_lead_h"],
    "f_slate_legs": KEY_DIMS + ["f_lead_h", "f_gap", "f_model", "f_rest", "f_b2b"],
    "f_ngame_mkt": KEY_DIMS + ["f_lead_h", "f_gap", "f_model", "f_rest", "f_b2b", "f_spread"],
    "f_dnp2": KEY_DIMS + ["f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate",
                          "f_gap", "f_model"],
    "f_placedelay": KEY_DIMS + ["f_rest", "f_b2b", "f_spread", "f_gap", "f_model"],
}
for d1, others in R3_CROSS.items():
    v1 = [x for x in sorted(disc[d1].astype(str).unique()) if x not in UNUSABLE]
    if d1 == "f_mktgrp":
        v1 = [x for x in v1 if x in R.MKTGRP_NEW_LEVELS]
    for d2 in others:
        if d1 == d2:
            continue
        v2 = [x for x in sorted(disc[d2].astype(str).unique()) if x not in UNUSABLE]
        for l1 in v1:
            for l2 in v2:
                add_cell([(d1, l1), (d2, l2)], "2way_r3", "2way", f"{d1}|{d2}")

# ---------------- C) R2 new dims x nonkey dims (never scanned in pass 2) ----------------
R2_NONKEY_PAIRS = {
    "f_leadfine": ["f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate", "f_gap",
                   "f_model", "f_home_away", "f_opp_b2b"],
    "f_hour": ["f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate", "f_gap", "f_model"],
    "f_spreadfine": ["f_rest", "f_b2b", "f_l5min", "f_start_rate", "f_gap", "f_model",
                     "f_home_away", "f_opp_b2b"],
    "f_ntix": ["f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate", "f_gap", "f_model"],
    "f_roledelta": ["f_rest", "f_b2b", "f_spread", "f_gap", "f_model", "f_home_away"],
    "f_l10min": ["f_rest", "f_b2b", "f_spread", "f_gap", "f_start_rate", "f_model"],
    "f_seasonmin": ["f_rest", "f_b2b", "f_spread", "f_gap", "f_start_rate", "f_model"],
    "f_startfine": ["f_rest", "f_b2b", "f_spread", "f_l5min", "f_gap", "f_model", "f_home_away"],
    "f_injury": ["f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate", "f_gap"],
    "f_projgap": ["f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate", "f_gap"],
    "f_calmod": ["f_gap", "f_model", "f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate"],
    "f_mpdef": ["f_gap", "f_model", "f_rest", "f_b2b", "f_spread", "f_l5min", "f_start_rate"],
    "f_series": ["f_rest", "f_b2b", "f_spread", "f_gap", "f_l5min", "f_start_rate", "f_lead_h"],
    "f_ngame": ["f_rest", "f_b2b", "f_spread", "f_gap"],
    "f_nprior": ["f_rest", "f_spread", "f_gap"],
    "f_pglevels": ["f_rest", "f_spread", "f_gap"],
    "f_pprior": ["f_rest", "f_spread", "f_gap"],
    "f_weekend": ["f_rest", "f_b2b", "f_l5min", "f_gap"],
    "f_price1c": ["f_gap"],
}
for d1, others in R2_NONKEY_PAIRS.items():
    v1 = [x for x in sorted(disc[d1].astype(str).unique()) if x not in UNUSABLE]
    for d2 in others:
        if d1 == d2:
            continue
        v2 = [x for x in sorted(disc[d2].astype(str).unique()) if x not in UNUSABLE]
        for l1 in v1:
            for l2 in v2:
                add_cell([(d1, l1), (d2, l2)], "2way_r3_oldnew", "2way", f"{d1}|{d2}")

# ---------------- D) pre-specified new triples + composites (predicates) ----------------
for key, text, fam in R.PRED_RULES:
    add_pred(key, text, fam, depth="pred")

L = pd.DataFrame(rows_real)
# assign ids after scan
L.insert(0, "variant_id", [f"R3D{i+1:04d}" for i in range(len(L))])
valid = L["p2_cons"].notna()
m = int(valid.sum())
L["bh_pass"] = False
L.loc[valid, "bh_pass"] = bh_mask(L.loc[valid, "p2_cons"].values, q=0.10)
bonf = 0.05 / max(m, 1)
L["bonf_pass"] = (L["p2_cons"].fillna(1.0) < bonf)
L["date_span_ok"] = L["dates"] >= 4
L["candidate_pass"] = (L["bh_pass"] & L["fold_stable"] & L["usable_feature"] &
                       (L["n"] >= 40) & (L["games"] >= 10) & L["date_span_ok"] &
                       (L["edge"].abs() >= 0.015))
L.to_csv(WORK / "discovery_ledger_real.csv", index=False)
with open(WORK / "multiple_testing_ledger_001r3_real.jsonl", "w") as fh:
    for _, r in L.iterrows():
        fh.write(json.dumps(r.to_dict(), default=str) + "\n")
print("REAL new variants:", len(L), "valid p:", m, "BH pass:", int(L.bh_pass.sum()),
      "Bonf pass:", int(L.bonf_pass.sum()), "fold-stable:", int(L.fold_stable.sum()),
      "candidate_pass:", int(L.candidate_pass.sum()), "skipped:", len(skipped))
print("family counts:", L.family.value_counts().to_dict())
print("\nREAL BH-PASS ALL:")
cols = ["variant_id", "rule", "n", "hit", "price", "edge", "p2_cons", "games", "dates",
        "folds_same_sign", "folds_valid", "fold_stable", "bh_pass"]
if L.bh_pass.any():
    print(L[L.bh_pass][cols].to_string(index=False))
print("\nTOP REAL BY p_cons (fold-stable, n>=40, games>=10):")
Lq = L[(L.fold_stable) & (L.n >= 40) & (L.games >= 10)].sort_values("p2_cons")
print(Lq[cols].head(20).to_string(index=False))

# ---------------- E) Red-team diagnostics (discovery only) ----------------
rt_rows = []
for key, text in R.REDTEAM_RULES:
    mm = R.spec_mask(disc, {"type": "pred", "key": key})
    g = disc[mm]
    if len(g) == 0:
        rt_rows.append({"key": key, "text": text, "n": 0})
        continue
    st = cluster_stats_both(g)
    fi = fold_info(g)
    row = {
        "key": key, "text": text, "n": st["n"], "hits": st["hits"], "hit": round(st["hit"], 4),
        "price": round(st["price"], 4), "edge": round(st["edge"], 4),
        "p2": round(st["p2"], 4) if np.isfinite(st["p2"]) else None,
        "p2_date": round(st["p2_date"], 4) if np.isfinite(st["p2_date"]) else None,
        "p2_cons": round(st["p2_cons"], 4) if np.isfinite(st["p2_cons"]) else None,
        "games": st["games"], "dates": st["dates"],
        "folds_valid": fi["folds_valid"], "folds_same_sign": fi["folds_same_sign"],
        "fold_stable": fi["fold_stable"],
        "edge_F1": round(fi["edge_F1"], 4) if np.isfinite(fi["edge_F1"]) else None,
        "edge_F2": round(fi["edge_F2"], 4) if np.isfinite(fi["edge_F2"]) else None,
        "edge_F3": round(fi["edge_F3"], 4) if np.isfinite(fi["edge_F3"]) else None,
        "logo_worst": round(logo_worst(g), 4) if len(g) else None,
        "lodo_worst": round(lodo_worst(g), 4) if len(g) else None,
        "top_date_share": round(float(g.placed_date.value_counts().iloc[0] / len(g)), 3),
        "top_game_share": round(float(g.game_key.value_counts().iloc[0] / len(g)), 3),
    }
    rt_rows.append(row)
RT = pd.DataFrame(rt_rows)
RT.to_csv(WORK / "redteam_diagnostics.csv", index=False)
with open(WORK / "multiple_testing_ledger_001r3_diagnostics.jsonl", "w") as fh:
    for _, r in RT.iterrows():
        fh.write(json.dumps(r.to_dict(), default=str) + "\n")
print("\nREDTEAM diagnostics rows:", len(RT))

# ---------------- F) Kalshi quote-universe NEW variants ----------------
k = R.load_kalshi_nba_r3()
dates = sorted(k.date.unique())
c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
k["fold"] = np.where(k.date < c1, "F1", np.where(k.date < c2, "F2", "F3"))
print("\nKALSHI NBA:", len(k), "rows,", k.game.nunique(), "games,", k.date.nunique(), "dates")

krows = []
kseen = set()


def eval_k(mask, family, depth, dims, rule, spec):
    if mask.sum() < 30:
        return
    g = k[mask]
    if g.game_key.nunique() < 5:
        return
    f = fp(mask)
    if f in kseen:
        return
    kseen.add(f)
    st = cluster_stats_both(g)
    fi = fold_info(g)
    # edge vs mid
    em = float(g.y_mid.mean())
    grp = g.groupby("game_key")["y_mid"].agg(["sum", "count"])
    mm = len(grp)
    if mm >= 2:
        resid = grp["sum"].values - grp["count"].values * em
        se_m = math.sqrt((mm / (mm - 1)) * np.sum(resid ** 2) / (len(g) ** 2))
        from scipy import stats as _st
        p_m = float(2 * _st.t.sf(abs(em / se_m), df=mm - 1)) if se_m > 0 else 0.0
    else:
        p_m = np.nan
    r = {
        "sport": "NBA", "family": family, "depth": depth, "dims": dims, "rule": rule,
        "spec": json.dumps(spec, separators=(",", ":")),
        "n": st["n"], "hits": st["hits"], "hit": round(st["hit"], 4),
        "price": round(st["price"], 4), "edge": round(st["edge"], 4),
        "se": round(st["se"], 4) if np.isfinite(st["se"]) else None,
        "p2": round(st["p2"], 4) if np.isfinite(st["p2"]) else None,
        "p2_date": round(st["p2_date"], 4) if np.isfinite(st["p2_date"]) else None,
        "p2_cons": round(st["p2_cons"], 4) if np.isfinite(st["p2_cons"]) else None,
        "games": st["games"], "dates": st["dates"],
        "edge_vs_mid": round(em, 4), "p2_vs_mid": round(p_m, 4) if np.isfinite(p_m) else None,
        "folds_valid": fi["folds_valid"], "folds_same_sign": fi["folds_same_sign"],
        "fold_stable": fi["fold_stable"],
        "edge_F1": round(fi["edge_F1"], 4) if np.isfinite(fi["edge_F1"]) else None,
        "edge_F2": round(fi["edge_F2"], 4) if np.isfinite(fi["edge_F2"]) else None,
        "edge_F3": round(fi["edge_F3"], 4) if np.isfinite(fi["edge_F3"]) else None,
        "direction": "keep" if st["edge"] > 0 else "avoid", "usable_feature": True,
    }
    krows.append(r)


def kcell(levels, family, depth):
    m = np.ones(len(k), dtype=bool)
    clauses = []
    for dim, lv in levels:
        if str(lv) in UNUSABLE:
            return
        m &= (k[dim].astype(str).values == str(lv))
        clauses.append([dim, str(lv)])
    rule = " AND ".join(f"{d}={v}" for d, v in clauses)
    eval_k(m, family, depth, "|".join(d for d, _ in levels), rule,
           {"type": "cell", "clauses": clauses})


KD = ["f_stat", "f_legtype", "f_side", "f_band", "f_time", "f_width", "f_timefine",
      "f_widthfine", "f_depth", "f_slate", "f_month", "f_relw"]
for dim in ["f_ask_round5", "f_bidband"]:
    for lv in sorted(k[dim].astype(str).unique()):
        if lv not in UNUSABLE:
            kcell([(dim, lv)], "1way_k_r3", "1way")
for d2 in ["f_stat", "f_legtype", "f_side", "f_band", "f_time", "f_width", "f_timefine",
           "f_widthfine", "f_depth", "f_sidefam"]:
    for lv in sorted(k["f_ask_round5"].astype(str).unique()):
        for l2 in sorted(k[d2].astype(str).unique()):
            if l2 not in UNUSABLE:
                kcell([("f_ask_round5", lv), (d2, l2)], "2way_k_r3", "2way")
    for lv in sorted(k["f_bidband"].astype(str).unique()):
        for l2 in sorted(k[d2].astype(str).unique()):
            if l2 not in UNUSABLE:
                kcell([("f_bidband", lv), (d2, l2)], "2way_k_r3", "2way")

# Kalshi pre-specified triples
K_TRIPLES = [
    [("f_widthfine", "1c"), ("f_band", "93-95"), ("f_side", "no")],
    [("f_widthfine", "1c"), ("f_stat", "3PM"), ("f_side", "yes")],
    [("f_widthfine", "1c"), ("f_stat", "Spread"), ("f_side", "no")],
    [("f_widthfine", "3c+"), ("f_band", "85-88"), ("f_side", "yes")],
    [("f_timefine", "<10m"), ("f_stat", "PTS"), ("f_side", "no")],
    [("f_timefine", "1-2h"), ("f_stat", "3PM"), ("f_side", "yes")],
    [("f_timefine", "4-12h"), ("f_band", "93-95"), ("f_side", "no")],
    [("f_depth", "50+"), ("f_timefine", "12h+"), ("f_side", "no")],
    [("f_depth", "50+"), ("f_band", "93-95"), ("f_side", "no")],
    [("f_depth", "10-17"), ("f_stat", "Spread"), ("f_side", "no")],
    [("f_slate", "10+"), ("f_timefine", "1-2h"), ("f_band", "93-95")],
    [("f_slate", "1-3"), ("f_stat", "PTS"), ("f_side", "no")],
    [("f_askexact", "0.93"), ("f_stat", "3PM"), ("f_side", "yes")],
    [("f_askexact", "0.95"), ("f_stat", "Spread"), ("f_side", "no")],
    [("f_month", "2026-12"), ("f_widthfine", "1c"), ("f_side", "no")],
    [("f_month", "2026-11"), ("f_widthfine", "1c"), ("f_side", "no")],
    [("f_legtype", "player_yes"), ("f_widthfine", "1c"), ("f_band", "93-95")],
    [("f_legtype", "game_team"), ("f_widthfine", "1c"), ("f_band", "93-95")],
    [("f_stat", "3PM"), ("f_askexact", "0.93"), ("f_timefine", "1-2h")],
    [("f_stat", "REB"), ("f_width", "1c"), ("f_band", "85-88")],
    [("f_stat", "AST"), ("f_timefine", "<10m"), ("f_side", "no")],
    [("f_stat", "Total"), ("f_band", "93-95"), ("f_side", "no")],
    [("f_stat", "Spread"), ("f_band", "85-88"), ("f_side", "yes")],
    [("f_stat", "PTS"), ("f_band", "91-93"), ("f_side", "no")],
    [("f_stat", "REB"), ("f_timefine", "20-30m"), ("f_side", "no")],
    [("f_legtype", "player_no"), ("f_widthfine", "1c"), ("f_band", "93-95")],
    [("f_legtype", "player_no"), ("f_timefine", "1-2h"), ("f_side", "no")],
    [("f_legtype", "game_total"), ("f_widthfine", "1c"), ("f_band", "93-95")],
    [("f_slate", "7-9"), ("f_widthfine", "1c"), ("f_side", "no")],
    [("f_slate", "4-6"), ("f_stat", "3PM"), ("f_side", "yes")],
    [("f_width", "1c"), ("f_stat", "3PM"), ("f_band", "93-95")],
    [("f_width", "1c"), ("f_stat", "REB"), ("f_band", "93-95")],
    [("f_time", "1-3h"), ("f_stat", "PTS"), ("f_side", "yes")],
    [("f_time", "3-12h"), ("f_stat", "Spread"), ("f_side", "no")],
    [("f_depth", "18-29"), ("f_band", "93-95"), ("f_side", "no")],
    [("f_depth", "50+"), ("f_stat", "3PM"), ("f_side", "yes")],
]
for lvls in K_TRIPLES:
    kcell(lvls, "3way_k_r3", "3way")
K = pd.DataFrame(krows)
K.insert(0, "variant_id", [f"R3K{i+1:04d}" for i in range(len(K))])
kv = K["p2_cons"].notna()
mk = int(kv.sum())
K["bh_pass"] = False
K.loc[kv, "bh_pass"] = bh_mask(K.loc[kv, "p2_cons"].values, q=0.10)
kbonf = 0.05 / max(mk, 1)
K["bonf_pass"] = K["p2_cons"].fillna(1.0) < kbonf
K["candidate_pass"] = (K["bh_pass"] & K["fold_stable"] & (K["n"] >= 50) &
                       (K["games"] >= 10) & (K["edge"].abs() >= 0.015))
K.to_csv(WORK / "kalshi_ledger_r3.csv", index=False)
with open(WORK / "multiple_testing_ledger_001r3_kalshi.jsonl", "w") as fh:
    for _, r in K.iterrows():
        fh.write(json.dumps(r.to_dict(), default=str) + "\n")
print("KALSHI new variants:", len(K), "valid p:", mk, "BH pass:", int(K.bh_pass.sum()),
      "fold-stable:", int(K.fold_stable.sum()), "candidate_pass:", int(K.candidate_pass.sum()))
if K.bh_pass.any():
    kcols = ["variant_id", "rule", "n", "hit", "price", "edge", "edge_vs_mid", "p2_cons",
             "games", "folds_same_sign", "folds_valid", "fold_stable"]
    print(K[K.bh_pass][kcols].to_string(index=False))

# Kalshi red-team of prior R2 candidate
kk = k[(k.f_depth == "50+") & (k.f_timefine == "12h+")]
stt = cluster_stats_both(kk)
vmid = float(kk.y_mid.mean())
krt = {
    "key": "RT-K-depth50-quote12h", "text": "prior R2 Kalshi BH cell depth>=50 & quote>=12h",
    "n": stt["n"], "hit": round(stt["hit"], 4), "price": round(stt["price"], 4),
    "edge": round(stt["edge"], 4), "edge_vs_mid": round(vmid, 4),
    "p2": round(stt["p2"], 4) if np.isfinite(stt["p2"]) else None,
    "p2_cons": round(stt["p2_cons"], 4) if np.isfinite(stt["p2_cons"]) else None,
    "games": stt["games"], "dates": stt["dates"],
    "logo_worst": round(logo_worst(kk), 4), "lodo_worst": round(lodo_worst(kk), 4),
    "top_date_share": round(float(kk.date.value_counts().iloc[0] / len(kk)), 3),
    "ask0.95_share": round(float((kk.ask >= 0.95).mean()), 3),
    "top_stat": kk.f_stat.value_counts().index[0],
    "top_stat_share": round(float(kk.f_stat.value_counts().iloc[0] / len(kk)), 3),
}
pd.DataFrame([krt]).to_csv(WORK / "kalshi_redteam_r3.csv", index=False)

# ---------------- G) summary + freeze placeholder ----------------
meta = {
    "real_discovery_rows": int(len(disc)), "real_discovery_games": int(disc.game_key.nunique()),
    "real_discovery_dates": int(disc.placed_date.nunique()),
    "real_new_variants": int(len(L)), "real_valid_p": m,
    "real_bh_pass": int(L.bh_pass.sum()), "real_bonf_alpha": bonf,
    "real_bonf_pass": int(L.bonf_pass.sum()), "real_candidate_pass": int(L.candidate_pass.sum()),
    "real_fold_stable": int(L.fold_stable.sum()),
    "skipped_duplicates": len([s for s in skipped if "dup_of" in s]),
    "skipped_small": len([s for s in skipped if "skipped" in s]),
    "redteam_rows": int(len(RT)),
    "kalshi_rows": int(len(k)), "kalshi_games": int(k.game.nunique()),
    "kalshi_new_variants": int(len(K)), "kalshi_valid_p": mk,
    "kalshi_bh_pass": int(K.bh_pass.sum()), "kalshi_candidate_pass": int(K.candidate_pass.sum()),
    "baseline_real": cluster_stats_both(disc), "baseline_kalshi": cluster_stats_both(k),
    "fold_map": fold_map,
    "prior_formal_fps": len(prior_fp),
    "top_real_by_p": Lq.head(15)[["variant_id", "rule", "n", "edge", "p2_cons", "fold_stable"]].to_dict("records") if len(Lq) else [],
    "kalshi_redteam": krt,
}
(WORK / "discovery_summary.json").write_text(json.dumps(meta, indent=1, default=str))
print("\nBASELINE REAL:", {k_: (round(v, 4) if isinstance(v, float) else v)
                           for k_, v in meta["baseline_real"].items()})
print("BASELINE KALSHI:", {k_: (round(v, 4) if isinstance(v, float) else v)
                            for k_, v in meta["baseline_kalshi"].items()})
print("KALSHI REDTEAM:", krt)
print("WROTE discovery ledgers + summary")
