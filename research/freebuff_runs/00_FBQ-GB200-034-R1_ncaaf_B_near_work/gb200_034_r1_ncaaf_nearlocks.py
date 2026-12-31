#!/usr/bin/env python3
"""GB200-034-R1 — NCAAF B_nearlocks (refill pass 1), research only, read-only inputs.

Question: find NCAAF legs that are truly 97-99%+ (near-locks) by market and situation,
check whether the price already reflects it, report how many exist per slate.

Coverage note: the NCAAF Kalshi extract is capped at ask <= 0.95 and the real distinct
extract at price <= 0.94; live_states and fs_parlay_legs contain zero NCAAF rows.
Therefore the 97-99%+ price region cannot be enumerated from the provided extracts.
This refill tests the top observed rung (ask == 0.95 / >= 0.94) as the near-lock proxy
and reports exact-rung calibration + per-slate counts.

All new variants use conditions not tested in GB200-033 (336 cells) or GB200-033-R1
(804 cells): exact high-ask rungs, key-number lines, main vs alt line, family-level
game leg counts. Earlier KEEP candidates are red-teamed as diagnostics, not variants.
Holdout (>= 2026-12-28): zero NCAAF rows exist in all extracts, so no rule can be
CONFIRMED; discovery passers are reported as INCONCLUSIVE (no holdout rows).
"""
import hashlib
import json
import math
import os
import re
from datetime import datetime

import numpy as np
import pandas as pd
from scipy.stats import binom

BASE = "/workspace/master-betting/research/gb200_zero_miss"
OUT = "/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-034-R1_ncaaf_B_near_work"
PRIOR_033 = "/workspace/master-betting/research/freebuff_runs/gb200_033_work/out/ledger_kalshi85_95_NCAAF.csv"
PRIOR_R1 = "/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-033-R1_work/ledger_new_NCAAF.csv"
HOLDOUT_DATE = "2026-12-28"
MIN_N_MAIN = 100
MIN_N_REAL = 10
MIN_FOLD_N_MAIN = 15
MIN_FOLD_N_REAL = 8
BH_Q = 0.10
ALPHA_BONF = 0.05
os.makedirs(OUT, exist_ok=True)


def norm_two_sided_p(z):
    if not np.isfinite(z):
        return 1.0
    return math.erfc(abs(float(z)) / math.sqrt(2.0))


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1.0 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / d
    return (max(0.0, c - h), min(1.0, c + h))


def cluster_test(diff, clusters):
    n = len(diff)
    if n == 0:
        return (float("nan"), float("nan"), 0)
    s = pd.Series(diff).groupby(clusters).sum()
    g = len(s)
    total = float(np.sum(diff))
    if g < 2:
        return (float("nan"), 1.0, int(g))
    var = float(np.sum(s.to_numpy() ** 2)) * g / (g - 1)
    if var <= 0:
        return (float("nan"), 1.0, int(g))
    z = total / math.sqrt(var)
    return (z, norm_two_sided_p(z), int(g))


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = p[idx] * m / rank
        prev = min(prev, val)
        q[idx] = min(1.0, prev)
    return q


def exact_binom_sf(hits, n, p0):
    if n == 0:
        return float("nan")
    return float(binom.sf(int(hits) - 1, int(n), float(p0)))


def mask_sig(mask):
    idx = np.flatnonzero(np.asarray(mask, dtype=bool)).astype(np.int64)
    return hashlib.md5(idx.tobytes()).hexdigest()


def base_stats(sub, cluster_col="cluster", fold_col="fold", min_fold_n=MIN_FOLD_N_MAIN):
    n = int(len(sub))
    hits = float(sub["hit"].sum())
    hit = hits / n if n else float("nan")
    price = float(sub["ask"].mean()) if n else float("nan")
    edge = hit - price if n else float("nan")
    mid = float(sub["mid"].mean()) if n else float("nan")
    bid = float(sub["bid"].mean()) if n else float("nan")
    wlo, whi = wilson(hits, n)
    diff = sub["hit"].to_numpy(dtype=float) - sub["ask"].to_numpy(dtype=float)
    z, p, ng = cluster_test(diff, sub[cluster_col].to_numpy())
    # exact one-sided binomial p in the direction of the observed edge vs mean ask
    if n:
        if hit >= price:
            p_binom = float(binom.sf(int(hits) - 1, n, price))
        else:
            p_binom = float(binom.cdf(int(hits), n, price))
    else:
        p_binom = float("nan")
    p_cons = max(p, p_binom) if (np.isfinite(p) and np.isfinite(p_binom)) else p
    folds = {}
    for f in sorted(sub[fold_col].dropna().unique()):
        fs = sub[sub[fold_col] == f]
        fn = int(len(fs))
        if fn == 0:
            continue
        fh = float(fs["hit"].mean())
        fp = float(fs["ask"].mean())
        folds[f] = {"n": fn, "hit": fh, "price": fp, "edge": fh - fp}
    tested = [f for f in folds if folds[f]["n"] >= min_fold_n]
    same = int(sum(1 for f in tested if np.sign(folds[f]["edge"]) == np.sign(edge))) if n else 0
    rec = {
        "n": n, "hits": int(hits), "hit": hit, "price": price, "bid": bid, "mid": mid,
        "edge": edge, "edge_mid": hit - mid if n else float("nan"),
        "edge_bid": hit - bid if n else float("nan"),
        "wilson_lo": wlo, "wilson_hi": whi, "edge_wilson_lo": (wlo - price) if n else float("nan"),
        "clusters": ng,
        "games": int(sub["game"].nunique()) if "game" in sub.columns else ng,
        "dates": int(sub["date"].nunique()) if "date" in sub.columns else 0,
        "z_cluster": z, "p_cluster": p,
        "p_binom": p_binom, "p_cons": p_cons,
        "folds": folds,
        "fold_edges": ";".join(f"{f}:{folds[f]['edge']:+.4f}(n={folds[f]['n']})" for f in sorted(folds)),
        "folds_tested": len(tested), "folds_same_sign": same,
        "fold_ok": bool(len(tested) >= 2 and same == len(tested)),
    }
    return rec


def fold_of(d, cuts):
    if d <= cuts[0]:
        return "F1"
    if d <= cuts[1]:
        return "F2"
    return "F3"


# ===========================================================================
# Universe A: NCAAF Kalshi 85-95c pregame quotes (near-lock proxy at 0.95)
# ===========================================================================
k = pd.read_csv(f"{BASE}/inputs/kalshi_legs_85_95.csv.gz")
assert "sport" in k.columns
cf = k[k["sport"] == "NCAAF"].copy()
assert len(cf) > 0
cf["date"] = cf["date"].astype(str)
cf["dt"] = pd.to_datetime(cf["date"])
cf["ask"] = pd.to_numeric(cf["ask"], errors="coerce").round(2)
cf["bid"] = pd.to_numeric(cf["bid"], errors="coerce").round(2)
cf["hit"] = pd.to_numeric(cf["outcome_hit"], errors="coerce")
cf = cf[cf["ask"].notna() & cf["hit"].notna()].copy()
cf["mid"] = ((cf["ask"] + cf["bid"]) / 2.0).round(4)
cf["width"] = (cf["ask"] - cf["bid"]).round(3)
cf["ask_int"] = (cf["ask"] * 100).round().astype(int)
cf["cluster"] = cf["date"] + "|" + cf["game"].astype(str)
cf["fold"] = cf["date"].map(lambda x: fold_of(x, ("2026-10-17", "2026-11-07")))

# ticker parsing
cf["series"] = cf["kalshi_ticker"].str.split("-").str[0]
cf["suffix"] = cf["kalshi_ticker"].str.rsplit("-", n=1).str[1]
cf["gamecode"] = cf["kalshi_ticker"].str.split("-").str[1].str.replace(
    r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
cf["legcode"] = cf["kalshi_ticker"].str.split("-").str[2]
cf["line"] = pd.to_numeric(cf["suffix"].str.extract(r"(\d+)$")[0], errors="coerce")

# holdout split (assert zero NCAAF holdout rows)
hold_a = cf[cf["date"] >= HOLDOUT_DATE].copy()
cf_all_pre = cf[cf["date"] < HOLDOUT_DATE].copy()
cf = cf_all_pre.copy()
assert len(hold_a) == 0, "Unexpected NCAAF holdout rows in Kalshi extract"

# NEW 034 features ----------------------------------------------------------
# exact high-ask rung (near-lock proxy); prior passes used band [0.93,0.95]
cf["ask_exact_hi"] = np.select(
    [cf["ask_int"] == 95, cf["ask_int"] == 94, cf["ask_int"] == 93],
    ["eq95", "eq94", "eq93"], default="le92")
# width coarse (only crossed with new features; no repeated single test)
cf["width_narrow"] = np.select(
    [cf["width"] <= 0.0101, cf["width"] <= 0.0201, cf["width"] <= 0.0501],
    ["<=1c", "2c", "3-5c"], default=">5c")
t = cf["quote_minutes_before_start"]
cf["quote_bin"] = np.select(
    [t <= 20, t <= 45, t <= 60], ["<=20m", "21-45m", "46-60m"], default=">60m")
# modal line per (date, gamecode, stat_family) -> main vs alt line
mod = cf.groupby(["date", "gamecode", "stat_family"])["line"].agg(
    lambda x: x.dropna().value_counts().idxmax() if x.notna().any() else np.nan
).rename("modal_line").reset_index()
cf = cf.merge(mod, on=["date", "gamecode", "stat_family"], how="left")
cf["main_line_flag"] = np.select(
    [cf["line"].isna(), np.isclose(cf["line"], cf["modal_line"])],
    ["na", "main"], default="alt")
# key-number lines
sp = cf["stat_family"] == "Spread"
tt = cf["stat_family"] == "Total"
sp_key = sp & cf["line"].isin([3, 7, 10, 14, 17, 21])
tt_key = tt & cf["line"].isin([45, 50, 55, 60, 65, 70])
cf["line_key"] = "na"
cf.loc[sp & sp_key, "line_key"] = "spread_key"
cf.loc[sp & ~sp_key, "line_key"] = "spread_nonkey"
cf.loc[tt & tt_key, "line_key"] = "total_key"
cf.loc[tt & ~tt_key, "line_key"] = "total_nonkey"
# family-level quoted-leg count inside a game
fam_legs = cf.groupby(["date", "gamecode", "stat_family"])["kalshi_ticker"].transform("size")
cf["game_family_legs_bin"] = pd.cut(
    fam_legs, bins=[0, 3, 6, 9, 1000], right=True,
    labels=["<=3", "4-6", "7-9", ">=10"]).astype(str)

print("KALSHI NCAAF rows:", len(cf), "holdout rows:", len(hold_a),
      "dates:", cf["date"].nunique(), "games:", cf["gamecode"].nunique(),
      "ask range:", cf["ask"].min(), cf["ask"].max())

# Exact-mask signatures of first-pass GB200-034 (436 atom+pair cells) from
# research/freebuff_runs/gb200_034_work/gb200_034_ncaaf_nearlocks.py, so no
# identical test is counted again in this refill family.
_fp_atoms = [
    ("ask>=0.90", cf["ask"] >= 0.90), ("ask>=0.92", cf["ask"] >= 0.92),
    ("ask>=0.93", cf["ask"] >= 0.93), ("ask>=0.94", cf["ask"] >= 0.94),
    ("ask==0.95", cf["ask"] == 0.95),
    ("ask_band[0.92,0.93)", (cf["ask"] >= 0.92) & (cf["ask"] < 0.93)),
    ("ask_band[0.93,0.94)", (cf["ask"] >= 0.93) & (cf["ask"] < 0.94)),
    ("ask_band[0.94,0.95]", (cf["ask"] >= 0.94) & (cf["ask"] <= 0.95)),
    ("bid>=0.85", cf["bid"] >= 0.85), ("bid>=0.90", cf["bid"] >= 0.90),
    ("bid>=0.92", cf["bid"] >= 0.92), ("bid>=0.93", cf["bid"] >= 0.93),
    ("bid>=0.94", cf["bid"] >= 0.94),
    ("width<=0.01", cf["width"] <= 0.01), ("width<=0.02", cf["width"] <= 0.02),
    ("width<=0.05", cf["width"] <= 0.05), ("width<=0.10", cf["width"] <= 0.10),
    ("width>0.10", cf["width"] > 0.10),
    ("mid>=0.92", cf["mid"] >= 0.92), ("mid>=0.94", cf["mid"] >= 0.94),
    ("mid>=0.95", cf["mid"] >= 0.95),
    ("stat_family=ML", cf["stat_family"] == "ML"),
    ("stat_family=Spread", cf["stat_family"] == "Spread"),
    ("stat_family=Total", cf["stat_family"] == "Total"),
    ("side=yes", cf["side"] == "yes"), ("side=no", cf["side"] == "no"),
    ("spread_line>=7", (cf["stat_family"] == "Spread") & (cf["line"] >= 7)),
    ("spread_line>=14", (cf["stat_family"] == "Spread") & (cf["line"] >= 14)),
    ("spread_line>=21", (cf["stat_family"] == "Spread") & (cf["line"] >= 21)),
    ("total_line<=45", (cf["stat_family"] == "Total") & (cf["line"] <= 45)),
    ("total_line>=65", (cf["stat_family"] == "Total") & (cf["line"] >= 65)),
    ("total_line>=70", (cf["stat_family"] == "Total") & (cf["line"] >= 70)),
    ("quote_eq_60", cf["quote_minutes_before_start"] == 60),
    ("quote_eq_30", cf["quote_minutes_before_start"] == 30),
    ("quote<=60", cf["quote_minutes_before_start"] <= 60),
    ("quote<=120", cf["quote_minutes_before_start"] <= 120),
    ("quote>120", cf["quote_minutes_before_start"] > 120),
]
prior_fp_sigs = set()
_fp_arr = [(nm, m.fillna(False).to_numpy(dtype=bool)) for nm, m in _fp_atoms]
for nm, m in _fp_arr:
    if m.any():
        prior_fp_sigs.add(mask_sig(m))
for i in range(len(_fp_arr)):
    for j in range(i + 1, len(_fp_arr)):
        mm = _fp_arr[i][1] & _fp_arr[j][1]
        if mm.any():
            prior_fp_sigs.add(mask_sig(mm))
print("first-pass 034 exact masks excluded:", len(prior_fp_sigs))
print("exact ask rungs:", cf["ask_int"].value_counts().sort_index().to_dict())
print("main_line_flag:", cf["main_line_flag"].value_counts().to_dict())
print("line_key:", cf["line_key"].value_counts().to_dict())

combos = [
    ["ask_exact_hi"], ["line_key"], ["main_line_flag"], ["game_family_legs_bin"],
    ["ask_exact_hi", "stat_family"], ["ask_exact_hi", "side"],
    ["ask_exact_hi", "width_narrow"], ["ask_exact_hi", "quote_bin"],
    ["ask_exact_hi", "line_key"], ["ask_exact_hi", "main_line_flag"],
    ["ask_exact_hi", "game_family_legs_bin"],
    ["line_key", "side"], ["line_key", "width_narrow"], ["line_key", "quote_bin"],
    ["main_line_flag", "stat_family"], ["main_line_flag", "width_narrow"],
    ["main_line_flag", "quote_bin"], ["main_line_flag", "side"],
    ["game_family_legs_bin", "stat_family"], ["game_family_legs_bin", "side"],
    ["ask_exact_hi", "stat_family", "side"],
    ["ask_exact_hi", "stat_family", "width_narrow"],
    ["ask_exact_hi", "stat_family", "main_line_flag"],
    ["ask_exact_hi", "stat_family", "quote_bin"],
    ["ask_exact_hi", "side", "width_narrow"],
    ["ask_exact_hi", "main_line_flag", "width_narrow"],
    ["ask_exact_hi", "line_key", "side"],
    ["ask_exact_hi", "stat_family", "game_family_legs_bin"],
    ["main_line_flag", "stat_family", "width_narrow"],
    ["ask_exact_hi", "side", "quote_bin"],
    ["ask_exact_hi", "line_key", "width_narrow"],
    ["ask_exact_hi", "main_line_flag", "quote_bin"],
]

rows = []
seen_sig = set()
skipped_small = 0
skipped_dup = 0
skipped_prior = 0
for combo in combos:
    grouped = cf.groupby(combo, observed=True, dropna=True)
    for key, sub in grouped:
        if not isinstance(key, tuple):
            key = (key,)
        if any(str(v) == "na" for v in key):
            continue
        cell = "|".join(f"{c}={v}" for c, v in zip(combo, key))
        sig = mask_sig(cf.index.isin(sub.index))
        if sig in seen_sig or sig in prior_fp_sigs:
            if sig in prior_fp_sigs:
                skipped_prior += 1
            else:
                skipped_dup += 1
            continue
        seen_sig.add(sig)
        if len(sub) < MIN_N_MAIN:
            skipped_small += 1
            continue
        rec = {"universe": "kalshi85_95_NCAAF", "cell": cell, "depth": len(combo),
               "rule_features": ",".join(combo)}
        rec.update(base_stats(sub))
        rec["tier"] = "KEEP" if rec["edge"] > 0 else "AVOID"
        rows.append(rec)

led = pd.DataFrame(rows)
# prior p-values for combined BH sensitivity
prior_p = []
for pth in (PRIOR_033, PRIOR_R1):
    if os.path.exists(pth):
        pr = pd.read_csv(pth)
        prior_p.extend(pr["p_cluster"].dropna().astype(float).tolist())
prior_p = np.asarray(prior_p, dtype=float)
new_p = led["p_cluster"].to_numpy(dtype=float)
new_pcons = led["p_cons"].to_numpy(dtype=float)
m_new = len(led)
m_prior = len(prior_p)
led["q_bh_new"] = bh_q(new_p)
led["p_bonf_new"] = np.minimum(1.0, new_p * max(m_new, 1))
led["q_bh_cons"] = bh_q(new_pcons)
led["p_bonf_cons"] = np.minimum(1.0, new_pcons * max(m_new, 1))
comb_p = np.concatenate([prior_p, new_p])
q_comb = bh_q(comb_p)
led["q_bh_combined"] = q_comb[m_prior:] if m_new else []
led["p_bonf_global"] = np.minimum(1.0, new_p * max(m_prior + m_new, 1))
comb_pcons = np.concatenate([prior_p, new_pcons])
q_comb_cons = bh_q(comb_pcons)
led["q_bh_combined_cons"] = q_comb_cons[m_prior:] if m_new else []
led["bh_pass_new"] = led["q_bh_new"] <= BH_Q
led["bh_pass_cons"] = led["q_bh_cons"] <= BH_Q
led["bh_pass_combined"] = led["q_bh_combined"] <= BH_Q
led["bonf_pass"] = led["p_bonf_new"] <= ALPHA_BONF
led["bonf_pass_cons"] = led["p_bonf_cons"] <= ALPHA_BONF
led["bonf_pass_global"] = led["p_bonf_global"] <= ALPHA_BONF
led["discovery_pass_cluster"] = led["bh_pass_new"] & led["bonf_pass"] & led["fold_ok"]
# conservative primary discovery gate: max(cluster p, exact binomial p)
led["discovery_pass"] = led["bh_pass_cons"] & led["bonf_pass_cons"] & led["fold_ok"]
led["holdout_n"] = 0
led["holdout_hit"] = np.nan
led["holdout_price"] = np.nan
led["verdict"] = np.where(led["discovery_pass"], "INCONCLUSIVE", "NOT_CONFIRMED")
led = led.sort_values(["p_cons", "n"], ascending=[True, False]).reset_index(drop=True)
led.to_csv(f"{OUT}/ledger_kalshi_new_034.csv", index=False)

# calibration by exact ask rung (reference, not variants)
cal_rows = []
for rung in sorted(cf["ask_int"].unique()):
    sub = cf[cf["ask_int"] == rung]
    rec = {"ask_rung": rung / 100.0, "n": int(len(sub)),
           "hits": int(sub["hit"].sum()), "hit": float(sub["hit"].mean()),
           "price": float(sub["ask"].mean()), "bid": float(sub["bid"].mean()),
           "mid": float(sub["mid"].mean()),
           "edge": float(sub["hit"].mean() - sub["ask"].mean()),
           "edge_mid": float(sub["hit"].mean() - sub["mid"].mean()),
           "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
           "binom_p_hit_gt_ask": exact_binom_sf(sub["hit"].sum(), len(sub), sub["ask"].mean())}
    diff = sub["hit"].to_numpy() - sub["ask"].to_numpy()
    _, p, ng = cluster_test(diff, sub["cluster"].to_numpy())
    rec["p_cluster"] = p
    rec["clusters"] = ng
    cal_rows.append(rec)
cal = pd.DataFrame(cal_rows)
cal.to_csv(f"{OUT}/reference_calibration_by_rung.csv", index=False)

# near-lock proxy reference slices (descriptive; can have n < 100)
ref_rows = []
def add_ref(name, sub):
    if len(sub) == 0:
        return
    rec = {"slice": name, "n": int(len(sub)),
           "hits": int(sub["hit"].sum()),
           "hit": float(sub["hit"].mean()),
           "price": float(sub["ask"].mean()), "bid": float(sub["bid"].mean()),
           "mid": float(sub["mid"].mean()),
           "edge": float(sub["hit"].mean() - sub["ask"].mean()),
           "edge_mid": float(sub["hit"].mean() - sub["mid"].mean()),
           "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
           "binom_p_hit_gt_ask": exact_binom_sf(sub["hit"].sum(), len(sub), sub["ask"].mean())}
    diff = sub["hit"].to_numpy() - sub["ask"].to_numpy()
    _, p, ng = cluster_test(diff, sub["cluster"].to_numpy())
    rec["p_cluster"] = p
    rec["clusters"] = ng
    ref_rows.append(rec)

a95 = cf["ask_int"] == 95
add_ref("all_NCAAF_85_95", cf)
add_ref("ask_eq_0.95", cf[a95])
add_ref("ask_ge_0.94", cf[cf["ask_int"] >= 94])
add_ref("ask_eq_0.95_width<=1c", cf[a95 & (cf["width"] <= 0.0101)])
add_ref("ask_eq_0.95_width<=2c", cf[a95 & (cf["width"] <= 0.0201)])
add_ref("ask_eq_0.95_width<=5c", cf[a95 & (cf["width"] <= 0.0501)])
add_ref("ask_eq_0.95_width>5c", cf[a95 & (cf["width"] > 0.0501)])
add_ref("ask_eq_0.95_Spread", cf[a95 & (cf["stat_family"] == "Spread")])
add_ref("ask_eq_0.95_Total", cf[a95 & (cf["stat_family"] == "Total")])
add_ref("ask_eq_0.95_ML", cf[a95 & (cf["stat_family"] == "ML")])
add_ref("ask_eq_0.95_Spread_side_no", cf[a95 & (cf["stat_family"] == "Spread") & (cf["side"] == "no")])
add_ref("ask_eq_0.95_Total_side_no", cf[a95 & (cf["stat_family"] == "Total") & (cf["side"] == "no")])
add_ref("ask_eq_0.95_mainline", cf[a95 & (cf["main_line_flag"] == "main")])
add_ref("ask_eq_0.95_altline", cf[a95 & (cf["main_line_flag"] == "alt")])
add_ref("ask_eq_0.95_quote60", cf[a95 & (cf["quote_minutes_before_start"] == 60)])
add_ref("ask_eq_0.95_quote30", cf[a95 & (cf["quote_minutes_before_start"] == 30)])
add_ref("ask_ge_0.94_width<=1c", cf[(cf["ask_int"] >= 94) & (cf["width"] <= 0.0101)])
add_ref("ask_ge_0.94_width<=2c", cf[(cf["ask_int"] >= 94) & (cf["width"] <= 0.0201)])
refdf = pd.DataFrame(ref_rows)
refdf.to_csv(f"{OUT}/reference_slices_kalshi_034.csv", index=False)

# per-slate near-lock proxy counts (Kalshi)
ps = []
for dt_, sub in cf.groupby("date"):
    a = sub["ask_int"] == 95
    ps.append({
        "slate_date": dt_, "legs": int(len(sub)),
        "games": int(sub["game"].nunique()),
        "ask_ge_0.94": int((sub["ask_int"] >= 94).sum()),
        "ask_eq_0.95": int(a.sum()),
        "ask_eq_0.95_w<=1c": int((a & (sub["width"] <= 0.0101)).sum()),
        "ask_eq_0.95_w<=2c": int((a & (sub["width"] <= 0.0201)).sum()),
        "ask_eq_0.95_hits": int(sub.loc[a, "hit"].sum()),
        "ask_eq_0.95_hit_rate": float(sub.loc[a, "hit"].mean()) if a.any() else np.nan,
        "legs_ge_0.97_observed": 0,
        "holdout": int(dt_ >= HOLDOUT_DATE),
    })
psdf = pd.DataFrame(ps).sort_values("slate_date").reset_index(drop=True)
psdf.to_csv(f"{OUT}/per_slate_kalshi_NCAAF.csv", index=False)

# ===========================================================================
# Universe B: real distinct NCAAF ticket legs (68 rows, price<=0.94)
# ===========================================================================
r = pd.read_parquet(f"{BASE}/inputs/real_distinct_legs.parquet")
rc = r[r["sport"].astype(str).str.lower() == "cfb"].copy()
assert len(rc) > 0
rc["date"] = rc["placed_date"].astype(str)
rc["ask"] = pd.to_numeric(rc["price"], errors="coerce")
rc["hit"] = pd.to_numeric(rc["hit"], errors="coerce")
rc["bid"] = np.nan
rc["mid"] = rc["ask"]
rc["cluster"] = rc["date"] + "|" + rc["game_key"].astype(str)
rc["fold"] = rc["date"].map(lambda x: fold_of(x, ("2026-11-05", "2026-12-20")))
hold_b = rc[rc["date"] >= HOLDOUT_DATE].copy()
rc_all = rc.copy()
rc = rc[rc["date"] < HOLDOUT_DATE].copy()
assert len(hold_b) == 0, "Unexpected NCAAF holdout rows in real_distinct extract"
assert int(rc["is_holdout"].max()) == 0

rc["mtype2"] = rc["mtype2"].astype(str)
rc["period"] = rc["period"].astype(str)
rc["n_tickets_bin"] = np.where(rc["n_tickets"] == 1, "1", ">1")
lead = rc["lead_h"]
rc["lead_bin"] = np.select(
    [lead <= 1, lead <= 3, lead <= 8], ["<=1h", "1-3h", "3-8h"], default=">8h")
rc.loc[lead.isna(), "lead_bin"] = "missing"
rc["price_hi"] = np.select(
    [rc["price"] >= 0.92 - 1e-9, rc["price"] >= 0.90 - 1e-9],
    [">=0.92", "0.90-0.919"], default="<0.90")
rc["live_flag"] = np.where(rc["live"].isna(), "missing", "known_false")

print("\nREAL NCAAF rows:", len(rc), "holdout rows:", len(hold_b),
      "dates:", rc["date"].nunique(), "games:", rc["game_key"].nunique(),
      "price range:", rc["ask"].min(), rc["ask"].max())
print("real mtype2:", rc["mtype2"].value_counts().to_dict())
print("real price>=0.95:", int((rc["ask"] >= 0.95).sum()),
      ">=0.97:", int((rc["ask"] >= 0.97).sum()))

# prior GB200-033 real cell masks (to guarantee no identical re-test)
prior_real_masks = [
    rc["mtype"] == "spread",
    rc["live"].isna(),
    (rc["mtype"] == "spread") & (rc["side"] == "no"),
    (rc["price"] >= 0.90) & (rc["price"] < 0.95),
    rc["side"] == "no",
    (rc["side"] == "yes") & (rc["price"] >= 0.90) & (rc["price"] < 0.95),
    (rc["price"] >= 0.85) & (rc["price"] < 0.90),
    rc["mtype"] == "team_total",
    (rc["mtype"] == "team_total") & (rc["side"] == "yes"),
    rc["mtype"] == "total",
    (rc["mtype"] == "total") & (rc["side"] == "yes"),
    (rc["lead_h"] > 3) & (rc["lead_h"] <= 6),
    (rc["mtype"] == "team_total") & (rc["price"] >= 0.90) & (rc["price"] < 0.95),
    rc["live"].eq(False),
    rc["side"] == "yes",
    (rc["mtype"] == "total") & (rc["price"] >= 0.90) & (rc["price"] < 0.95),
]
prior_real_sigs = {mask_sig(m) for m in prior_real_masks}

rcombos = [
    ["mtype2"], ["period"], ["n_tickets_bin"], ["lead_bin"], ["price_hi"],
    ["mtype2", "period"], ["mtype2", "n_tickets_bin"], ["mtype2", "lead_bin"],
    ["mtype2", "price_hi"], ["period", "side"], ["period", "price_hi"],
    ["n_tickets_bin", "side"], ["lead_bin", "side"], ["price_hi", "side"],
    ["live_flag", "mtype2"], ["live_flag", "price_hi"],
    ["mtype2", "price_hi", "side"], ["mtype2", "period", "side"],
    ["period", "price_hi", "side"], ["mtype2", "lead_bin", "side"],
]
rrows = []
rseen = set()
rskip_small = 0
rskip_dup = 0
for combo in rcombos:
    grouped = rc.groupby(combo, observed=True, dropna=True)
    for key, sub in grouped:
        if not isinstance(key, tuple):
            key = (key,)
        if any(str(v) == "na" for v in key):
            continue
        cell = "|".join(f"{c}={v}" for c, v in zip(combo, key))
        sig = mask_sig(rc.index.isin(sub.index))
        if sig in rseen or sig in prior_real_sigs:
            rskip_dup += 1
            continue
        rseen.add(sig)
        if len(sub) < MIN_N_REAL:
            rskip_small += 1
            continue
        rec = {"universe": "real_distinct_NCAAF_all", "cell": cell, "depth": len(combo),
               "rule_features": ",".join(combo)}
        rec.update(base_stats(sub, min_fold_n=MIN_FOLD_N_REAL))
        rec["tier"] = "KEEP" if rec["edge"] > 0 else "AVOID"
        rrows.append(rec)
rled = pd.DataFrame(rrows)
if len(rled):
    rm = len(rled)
    rpc = rled["p_cons"].to_numpy(dtype=float)
    rled["q_bh_new"] = bh_q(rled["p_cluster"].to_numpy(dtype=float))
    rled["q_bh_cons"] = bh_q(rpc)
    rled["p_bonf_new"] = np.minimum(1.0, rled["p_cluster"].to_numpy(dtype=float) * rm)
    rled["p_bonf_cons"] = np.minimum(1.0, rpc * rm)
    rled["bh_pass_new"] = rled["q_bh_new"] <= BH_Q
    rled["bh_pass_cons"] = rled["q_bh_cons"] <= BH_Q
    rled["bonf_pass"] = rled["p_bonf_new"] <= ALPHA_BONF
    rled["bonf_pass_cons"] = rled["p_bonf_cons"] <= ALPHA_BONF
    rled["discovery_pass_cluster"] = rled["bh_pass_new"] & rled["bonf_pass"] & rled["fold_ok"]
    rled["discovery_pass"] = rled["bh_pass_cons"] & rled["bonf_pass_cons"] & rled["fold_ok"]
    rled["holdout_n"] = 0
    rled["holdout_hit"] = np.nan
    rled["holdout_price"] = np.nan
    rled["verdict"] = np.where(rled["discovery_pass"], "INCONCLUSIVE", "NOT_CONFIRMED")
    rled = rled.sort_values(["p_cons", "n"], ascending=[True, False]).reset_index(drop=True)
rled.to_csv(f"{OUT}/ledger_real_new_034.csv", index=False)

# per-slate real counts
rps = []
for dt_, sub in rc_all.groupby("date"):
    rps.append({
        "slate_date": dt_, "legs": int(len(sub)),
        "games": int(sub["game_key"].nunique()),
        "price_ge_0.90": int((sub["ask"] >= 0.90).sum()),
        "price_ge_0.94": int((sub["ask"] >= 0.94).sum()),
        "price_ge_0.95": int((sub["ask"] >= 0.95).sum()),
        "price_ge_0.97": int((sub["ask"] >= 0.97).sum()),
        "hits_ge_0.90": int(sub.loc[sub["ask"] >= 0.90, "hit"].sum()),
        "holdout": int(dt_ >= HOLDOUT_DATE),
    })
rpsdf = pd.DataFrame(rps).sort_values("slate_date").reset_index(drop=True)
rpsdf.to_csv(f"{OUT}/per_slate_real_NCAAF.csv", index=False)

# real reference slices (not variants)
rref = []
for nm, mask in [
    ("real_all", np.ones(len(rc), dtype=bool)),
    ("real_price>=0.90", rc["ask"] >= 0.90),
    ("real_price>=0.92", rc["ask"] >= 0.92),
    ("real_price>=0.94", rc["ask"] >= 0.94),
    ("real_mtype2=team_total", rc["mtype2"] == "team_total"),
    ("real_mtype2=total", rc["mtype2"] == "total"),
    ("real_mtype2=alt_spread", rc["mtype2"] == "alt_spread"),
]:
    sub = rc[mask]
    if len(sub) == 0:
        continue
    _, p, ng = cluster_test(sub["hit"].to_numpy() - sub["ask"].to_numpy(), sub["cluster"].to_numpy())
    rref.append({"slice": nm, "n": int(len(sub)), "hit": float(sub["hit"].mean()),
                 "price": float(sub["ask"].mean()),
                 "edge": float(sub["hit"].mean() - sub["ask"].mean()),
                 "puts": float(sub["ask"].mean()),
                 "games": int(sub["game_key"].nunique()), "dates": int(sub["date"].nunique()),
                 "p_cluster": p, "clusters": ng,
                 "binom_p_hit_gt_ask": exact_binom_sf(sub["hit"].sum(), len(sub), sub["ask"].mean())})
pd.DataFrame(rref).to_csv(f"{OUT}/reference_slices_real_034.csv", index=False)

# ===========================================================================
# Red-team of prior KEEP candidates (diagnostics, not new variants)
# ===========================================================================
d = cf.copy()
d["ask_band_033"] = pd.cut(d["ask"], bins=[0.85, 0.87, 0.89, 0.91, 0.93, 0.9500001],
                           right=False, labels=["[0.85,0.87)", "[0.87,0.89)", "[0.89,0.91)",
                                                "[0.91,0.93)", "[0.93,0.95]"]).astype(str)
t = d["quote_minutes_before_start"]
d["time_bin_033"] = np.select(
    [t <= 15, t <= 45, t <= 75, t > 75], ["<=15m", "16-45m", "46-75m", ">75m"], default="na")
d["time_exact_r1"] = np.select(
    [t <= 15, t == 30, t == 45, t == 60, t >= 90],
    ["15m", "30m", "45m", "60m", "90m+"], default="other")
d["width_fine_r1"] = np.select(
    [d["width"] <= 0.0101, d["width"] <= 0.0201, d["width"] <= 0.0501,
     d["width"] <= 0.1001, d["width"] <= 0.2501, d["width"] > 0.2501],
    ["<=1c", "2c", "3-5c", "6-10c", "11-25c", ">25c"], default="na")
sp_leg = d["line"].where(d["stat_family"] == "Spread")
tt_leg = d["line"].where(d["stat_family"] == "Total")
gsp = sp_leg.groupby([d["date"], d["gamecode"]]).transform("max")
gtot = tt_leg.groupby([d["date"], d["gamecode"]]).transform("max")
gsp = gsp.fillna(sp_leg)
gtot = gtot.fillna(tt_leg)
d["game_spread_r1"] = gsp
d["game_total_r1"] = gtot
d["game_spread_bin_r1"] = pd.Series("na", index=d.index)
gsm = gsp.notna()
d.loc[gsm, "game_spread_bin_r1"] = pd.cut(
    gsp[gsm], bins=[0, 3, 7, 14, 21, 1000], right=True,
    labels=["<=3", "4-7", "8-14", "15-21", ">21"]).astype(str)

rt_defs = [
    ("033_KEEP_ML|side=yes|46-75m",
     (d["stat_family"] == "ML") & (d["side"] == "yes") & (d["time_bin_033"] == "46-75m")),
    ("033_KEEP_Total|ask0.93-0.95|16-45m",
     (d["stat_family"] == "Total") & (d["ask_band_033"] == "[0.93,0.95]") & (d["time_bin_033"] == "16-45m")),
    ("033_KEEP_ML|46-75m",
     (d["stat_family"] == "ML") & (d["time_bin_033"] == "46-75m")),
    ("033-AVOID_width>5c (top avoid check)",
     d["width"] > 0.0501),
    ("R1_KEEP_game_spread8-14|side=no",
     (d["game_spread_bin_r1"] == "8-14") & (d["side"] == "no")),
    ("R1_KEEP_Spread|60m|width<=1c|ask0.93-0.95",
     (d["stat_family"] == "Spread") & (d["time_exact_r1"] == "60m") &
     (d["width_fine_r1"] == "<=1c") & (d["ask_band_033"] == "[0.93,0.95]")),
    ("R1_KEEP_Spread|60m|width=2c|ask0.93-0.95",
     (d["stat_family"] == "Spread") & (d["time_exact_r1"] == "60m") &
     (d["width_fine_r1"] == "2c") & (d["ask_band_033"] == "[0.93,0.95]")),
    ("R1_KEEP_game_spread8-14|Spread|side=no|width<=1c",
     (d["game_spread_bin_r1"] == "8-14") & (d["stat_family"] == "Spread") &
     (d["side"] == "no") & (d["width_fine_r1"] == "<=1c")),
    ("R1_KEEP_Spread|60m|side=yes|width<=1c",
     (d["stat_family"] == "Spread") & (d["time_exact_r1"] == "60m") &
     (d["side"] == "yes") & (d["width_fine_r1"] == "<=1c")),
    ("R1_KEEP_narrow<=1c|60m|nonTotal",
     (d["width_fine_r1"] == "<=1c") & (d["time_exact_r1"] == "60m") &
     (d["stat_family"] != "Total")),
    ("R1_KEEP_Spread|60m|width<=1c",
     (d["stat_family"] == "Spread") & (d["time_exact_r1"] == "60m") &
     (d["width_fine_r1"] == "<=1c")),
]

rt_rows = []
for name, mask in rt_defs:
    sub = d[mask]
    n = int(len(sub))
    if n == 0:
        continue
    hit = float(sub["hit"].mean())
    ask = float(sub["ask"].mean())
    mid = float(sub["mid"].mean())
    bid = float(sub["bid"].mean())
    edge = hit - ask
    _, p, ng = cluster_test(sub["hit"].to_numpy() - sub["ask"].to_numpy(), sub["cluster"].to_numpy())
    # top date concentration & leave-one-date-out
    date_stats = sub.groupby("date").agg(n=("hit", "size"), hit=("hit", "mean"), ask=("ask", "mean"))
    top_date = date_stats["n"].idxmax()
    top_share = float(date_stats.loc[top_date, "n"] / n)
    rest = sub[sub["date"] != top_date]
    drop_edge = float(rest["hit"].mean() - rest["ask"].mean()) if len(rest) else float("nan")
    lodo = []
    for dt_ in date_stats.index:
        s2 = sub[sub["date"] != dt_]
        if len(s2) >= 20:
            lodo.append((dt_, float(s2["hit"].mean() - s2["ask"].mean()), len(s2)))
    lodo_edges = [x[1] for x in lodo]
    # leave-one-game-out (only where remaining n>=50)
    game_stats = sub.groupby("game").agg(n=("hit", "size"), hit=("hit", "mean"), ask=("ask", "mean"))
    logo = []
    for g_ in game_stats.index:
        s2 = sub[sub["game"] != g_]
        if len(s2) >= 50:
            logo.append(float(s2["hit"].mean() - s2["ask"].mean()))
    # folds
    fold_edges = {}
    for f in ("F1", "F2", "F3"):
        fs = sub[sub["fold"] == f]
        if len(fs):
            fold_edges[f] = (int(len(fs)), float(fs["hit"].mean() - fs["ask"].mean()))
    tested = [f for f in fold_edges if fold_edges[f][0] >= MIN_FOLD_N_MAIN]
    same = sum(1 for f in tested if np.sign(fold_edges[f][1]) == np.sign(edge))
    # exact rung decomposition
    rung_parts = {}
    for r in (95, 94, 93, 92):
        if r == 92:
            sr = sub[sub["ask_int"] <= 92]
            lab = "le92"
        else:
            sr = sub[sub["ask_int"] == r]
            lab = f"eq{r}"
        if len(sr):
            rung_parts[f"{lab}_n"] = int(len(sr))
            rung_parts[f"{lab}_hit"] = float(sr["hit"].mean())
            rung_parts[f"{lab}_edge"] = float(sr["hit"].mean() - sr["ask"].mean())
        else:
            rung_parts[f"{lab}_n"] = 0
            rung_parts[f"{lab}_hit"] = np.nan
            rung_parts[f"{lab}_edge"] = np.nan
    rec = {
        "redteam": name, "n": n, "hit": hit, "ask": ask, "bid": bid, "mid": mid,
        "edge_ask": edge, "edge_mid": hit - mid, "edge_bid": hit - bid,
        "dates": int(sub["date"].nunique()), "games": int(sub["game"].nunique()),
        "top_date": str(top_date), "top_date_share": top_share,
        "drop_top_date_edge_ask": drop_edge,
        "lodo_dates_tested": len(lodo),
        "lodo_min_edge_ask": min(lodo_edges) if lodo_edges else float("nan"),
        "lodo_max_edge_ask": max(lodo_edges) if lodo_edges else float("nan"),
        "lodo_pos_dates": int(sum(1 for x in lodo_edges if x > 0)),
        "logo_games_tested": len(logo),
        "logo_min_edge_ask": min(logo) if logo else float("nan"),
        "logo_max_edge_ask": max(logo) if logo else float("nan"),
        "folds_tested": len(tested), "folds_same_sign": same,
        "fold_edges": ";".join(f"{f}:{fold_edges[f][1]:+.4f}(n={fold_edges[f][0]})"
                               for f in sorted(fold_edges)),
        "p_cluster": p, "clusters": ng,
    }
    rec.update(rung_parts)
    rt_rows.append(rec)
rt = pd.DataFrame(rt_rows)
rt.to_csv(f"{OUT}/redteam_priors_034.csv", index=False)

# ===========================================================================
# Summary
# ===========================================================================
new_keep = led[led["tier"] == "KEEP"]
new_avoid = led[led["tier"] == "AVOID"]
summary = {
    "study": "GB200-034-R1 NCAAF B_nearlocks refill pass 1",
    "research_only": True,
    "created_pt": datetime.now().strftime("%Y-%m-%d %H:%M"),
    "kalshi_universe": {
        "n": int(len(cf)), "dates": int(cf["date"].nunique()),
        "games": int(cf["gamecode"].nunique()),
        "date_min": cf["date"].min(), "date_max": cf["date"].max(),
        "ask_min": float(cf["ask"].min()), "ask_max": float(cf["ask"].max()),
        "rows_ask_ge_0_96": int((cf["ask"] >= 0.96).sum()),
        "rows_ask_eq_0_95": int((cf["ask_int"] == 95).sum()),
        "rows_ask_ge_0_94": int((cf["ask_int"] >= 94).sum()),
        "rows_ask_ge_0_97_observed": 0,
        "holdout_rows_ge_2026_12_28": int(len(hold_a)),
        "overall_hit": float(cf["hit"].mean()), "overall_ask": float(cf["ask"].mean()),
        "overall_edge": float(cf["hit"].mean() - cf["ask"].mean()),
    },
    "real_universe": {
        "n": int(len(rc)), "dates": int(rc["date"].nunique()),
        "games": int(rc["game_key"].nunique()),
        "price_min": float(rc["ask"].min()), "price_max": float(rc["ask"].max()),
        "rows_price_ge_0_95": int((rc["ask"] >= 0.95).sum()),
        "rows_price_ge_0_97": int((rc["ask"] >= 0.97).sum()),
        "holdout_rows_ge_2026_12_28": int(len(hold_b)),
    },
    "live_states_ncaaf_rows": 0,
    "fs_parlay_legs_ncaaf_rows": 0,
    "prior_variants": {"gb200_033": 336, "gb200_033_r1": 804, "prior_p_values": int(m_prior)},
    "new_variants_evaluated": {
        "kalshi": int(m_new), "real": int(len(rled)),
        "total": int(m_new + len(rled)),
        "kalshi_skipped_small_n": int(skipped_small),
        "kalshi_skipped_duplicate_mask": int(skipped_dup),
        "kalshi_skipped_prior_firstpass_mask": int(skipped_prior),
        "real_skipped_small_n": int(rskip_small),
        "real_skipped_duplicate_or_prior": int(rskip_dup),
    },
    "multiplicity": {
        "bh_q": BH_Q, "bonferroni_alpha": ALPHA_BONF,
        "kalshi_bh_pass_new": int(led["bh_pass_new"].sum()),
        "kalshi_bh_pass_cons": int(led["bh_pass_cons"].sum()),
        "kalshi_bh_pass_combined": int(led["bh_pass_combined"].sum()),
        "kalshi_bonf_pass": int(led["bonf_pass"].sum()),
        "kalshi_bonf_pass_cons": int(led["bonf_pass_cons"].sum()),
        "kalshi_bonf_pass_global": int(led["bonf_pass_global"].sum()),
        "kalshi_discovery_pass_cluster": int(led["discovery_pass_cluster"].sum()),
        "kalshi_fold_ok": int(led["fold_ok"].sum()),
        "kalshi_discovery_pass": int(led["discovery_pass"].sum()),
        "kalshi_discovery_pass_keep": int((led["discovery_pass"] & (led["tier"] == "KEEP")).sum()),
        "kalshi_discovery_pass_avoid": int((led["discovery_pass"] & (led["tier"] == "AVOID")).sum()),
        "real_bh_pass": int(rled["bh_pass_new"].sum()) if len(rled) else 0,
        "real_bonf_pass": int(rled["bonf_pass"].sum()) if len(rled) else 0,
        "real_discovery_pass": int(rled["discovery_pass"].sum()) if len(rled) else 0,
    },
    "verdicts": {
        "kalshi": led["verdict"].value_counts().to_dict(),
        "real": rled["verdict"].value_counts().to_dict() if len(rled) else {},
    },
    "near_lock_reference": refdf.to_dict(orient="records"),
    "calibration_by_rung": cal.to_dict(orient="records"),
    "top_new_keep": new_keep.head(20).to_dict(orient="records"),
    "top_new_avoid": new_avoid.head(10).to_dict(orient="records"),
    "redteam": rt.to_dict(orient="records"),
    "per_slate_kalshi_rows": int(len(psdf)),
    "per_slate_real_rows": int(len(rpsdf)),
    "holdout_note": ("Zero NCAAF rows on/after 2026-12-28 exist in kalshi_legs_85_95 "
                     "(max 2026-11-28) or real_distinct_legs (max 2026-12-26); no live-state "
                     "or fs_parlay_legs NCAAF rows exist. No rule can be CONFIRMED; "
                     "discovery passers are INCONCLUSIVE (no holdout rows)."),
}
with open(f"{OUT}/summary_034.json", "w") as fh:
    json.dump(summary, fh, indent=1, default=str)

print("\nNEW KALSHI variants:", m_new, "| NEW REAL variants:", len(rled),
      "| skipped small kalshi:", skipped_small, "| skipped dup:", skipped_dup,
      "| skipped prior-firstpass kalshi:", skipped_prior,
      "| real skipped small/dup:", rskip_small, rskip_dup)
print("KALSHI BH new(cluster):", int(led['bh_pass_new'].sum()),
      "BH new(cons):", int(led['bh_pass_cons'].sum()),
      "BH combined:", int(led['bh_pass_combined'].sum()),
      "Bonf(cluster):", int(led['bonf_pass'].sum()),
      "Bonf(cons):", int(led['bonf_pass_cons'].sum()),
      "fold_ok:", int(led['fold_ok'].sum()),
      "discovery(cluster):", int(led['discovery_pass_cluster'].sum()),
      "discovery(cons):", int(led['discovery_pass'].sum()),
      "keep disc(cluster):", int((led['discovery_pass_cluster'] & (led['tier'] == 'KEEP')).sum()),
      "keep disc(cons):", int((led['discovery_pass'] & (led['tier'] == 'KEEP')).sum()),
      "avoid disc(cons):", int((led['discovery_pass'] & (led['tier'] == 'AVOID')).sum()))
if len(rled):
    print("REAL BH:", int(rled['bh_pass_new'].sum()), "Bonf:", int(rled['bonf_pass'].sum()),
          "disc:", int(rled['discovery_pass'].sum()))
print("\nCalibration by rung:")
print(cal[["ask_rung", "n", "hit", "price", "edge", "edge_mid", "p_cluster", "binom_p_hit_gt_ask"]].to_string(index=False))
print("\nNear-lock reference slices:")
print(refdf[["slice", "n", "hit", "price", "edge", "edge_mid", "p_cluster", "binom_p_hit_gt_ask"]].to_string(index=False))
print("\nTop 12 new KEEP by p_cluster:")
cols = ["cell", "n", "hit", "price", "edge", "edge_mid", "folds_tested", "folds_same_sign",
        "p_cluster", "p_binom", "p_cons", "q_bh_new", "q_bh_cons", "q_bh_combined",
        "bonf_pass", "bonf_pass_cons", "verdict"]
if len(new_keep):
    print(new_keep.head(12)[cols].to_string(index=False))
else:
    print("none")
print("\nTop 8 new AVOID by p_cluster:")
if len(new_avoid):
    print(new_avoid.head(8)[cols].to_string(index=False))
print("\nRed-team summary:")
rtcols = ["redteam", "n", "hit", "ask", "mid", "edge_ask", "edge_mid", "top_date_share",
          "drop_top_date_edge_ask", "lodo_min_edge_ask", "lodo_max_edge_ask",
          "p_cluster", "eq95_n", "eq95_edge", "eq94_edge"]
print(rt[rtcols].to_string(index=False))
