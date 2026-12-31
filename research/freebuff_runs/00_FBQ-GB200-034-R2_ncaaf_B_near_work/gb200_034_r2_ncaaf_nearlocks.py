#!/usr/bin/env python3
"""GB200-034-R2 — NCAAF B_nearlocks refill pass 2. Research only; read-only inputs.

Question: find NCAAF legs that are truly 97-99%+ (near-locks) by market and situation,
and check whether the price already reflects it. Report how many such legs exist per slate.

R2 does NEW tests only (no identical repeat of R1 / GB200-033 / 033-R1):
  A. Kalshi 85-95: new situation features (ticker team position / away-vs-home token,
     family leg-count cut 7/10, leg line cut <=14, line-is-family-max) and their combos
     with exact ask rung; red-team of R1's top KEEP candidate (eq95 & famlegs>=10).
  B. Historical 2023-2024 closing consensus moneyline: new thresholds 0.90-0.96 and
     context variants (ranked favourite, FBS-vs-FCS, early week, spread size, total,
     home/away, neutral, conference); 2023 discovery + 2024 temporal validation.
  C. Supplemental real-ticket export (NCAAF, ET slate dates): new distinct-leg fill-price
     universe (126 raw fill rows), model_prob rows, and frozen-rule holdout scoring
     (ET placed date >= 2026-12-28; scored once at the end, reported separately).

Holdout: Kalshi 85-95 has 0 NCAAF rows >= 2026-12-28; real_distinct_legs has 0.
Supplemental export settled holdout rows are the same 2026-12-29 HOU-ORE game already
reported in R1; no fresh settled holdout rows exist. Therefore no Kalshi rule can be
CONFIRMED; discovery passers are labelled INCONCLUSIVE (no holdout rows).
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

ROOT = "/workspace/master-betting"
BASE = f"{ROOT}/research/gb200_zero_miss"
OUT = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-034-R2_ncaaf_B_near_work"
LAKE = f"{ROOT}/data/lake/sport=ncaaf/table="
EXPORT = f"{ROOT}/research/claude_handoff/real_ticket_legs_export.csv"
PRIOR_033 = f"{ROOT}/research/freebuff_runs/gb200_033_work/out/ledger_kalshi85_95_NCAAF.csv"
PRIOR_033R1 = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-033-R1_work/ledger_new_NCAAF.csv"
PRIOR_034 = f"{ROOT}/research/freebuff_runs/gb200_034_work/out/ledger_kalshi85_95_NCAAF.csv"
PRIOR_034R1 = f"{ROOT}/research/freebuff_runs/00_FBQ-GB200-034-R1_ncaaf_B_near_work/ledger_kalshi_new_034.csv"
PRIOR_HIST = f"{ROOT}/research/freebuff_runs/gb200_034_work/out/ledger_historical_nearlocks.csv"
HOLDOUT_DATE = "2026-12-28"
MIN_N_MAIN = 50
MIN_FOLD_N_MAIN = 15
MIN_N_HIST = 10
MIN_N_EXPORT = 5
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
    s = pd.Series(np.asarray(diff, dtype=float)).groupby(np.asarray(clusters)).sum()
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


def poisson_binomial_sf(probs, k):
    """P(X >= k) for sum of independent Bernoulli(probs)."""
    probs = np.asarray(probs, dtype=float)
    n = len(probs)
    if n == 0:
        return 1.0
    k = int(k)
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    dp = np.zeros(n + 1)
    dp[0] = 1.0
    m = 0
    for p in probs:
        m += 1
        dp[1:m + 1] = dp[1:m + 1] * (1.0 - p) + dp[:m] * p
        dp[0] *= (1.0 - p)
    return float(dp[k:].sum())


def exact_binom_sf(hits, n, p0):
    if n == 0:
        return float("nan")
    return float(binom.sf(int(hits) - 1, int(n), float(p0)))


def mask_sig(mask):
    idx = np.flatnonzero(np.asarray(mask, dtype=bool)).astype(np.int64)
    return hashlib.md5(idx.tobytes()).hexdigest()


def fold_of(d, cuts=("2026-10-17", "2026-11-07")):
    if d <= cuts[0]:
        return "F1"
    if d <= cuts[1]:
        return "F2"
    return "F3"


def base_stats(sub, cluster_col="cluster", fold_col="fold", min_fold_n=MIN_FOLD_N_MAIN,
               price_col="ask"):
    n = int(len(sub))
    hits = float(sub["hit"].sum()) if n else 0.0
    hit = hits / n if n else float("nan")
    price = float(sub[price_col].mean()) if n else float("nan")
    edge = hit - price if n else float("nan")
    wlo, whi = wilson(hits, n)
    if n:
        diff = sub["hit"].to_numpy(dtype=float) - sub[price_col].to_numpy(dtype=float)
        z, p, ng = cluster_test(diff, sub[cluster_col].to_numpy())
        if hit >= price:
            p_binom = float(binom.sf(int(hits) - 1, n, price))
        else:
            p_binom = float(binom.cdf(int(hits), n, price))
        p_hit97 = float(binom.sf(int(hits) - 1, n, 0.97))
    else:
        z, p, ng, p_binom, p_hit97 = float("nan"), 1.0, 0, float("nan"), float("nan")
    p_cons = max(p, p_binom) if (np.isfinite(p) and np.isfinite(p_binom)) else p
    folds = {}
    if fold_col in sub.columns:
        for f in sorted(sub[fold_col].dropna().unique()):
            fs = sub[sub[fold_col] == f]
            fn = int(len(fs))
            if fn == 0:
                continue
            fh = float(fs["hit"].mean())
            fp = float(fs[price_col].mean())
            folds[f] = {"n": fn, "hit": fh, "price": fp, "edge": fh - fp}
    tested = [f for f in folds if folds[f]["n"] >= min_fold_n]
    same = int(sum(1 for f in tested if np.sign(folds[f]["edge"]) == np.sign(edge))) if n else 0
    return {
        "n": n, "hits": int(hits), "hit": hit, "price": price, "edge": edge,
        "wilson_lo": wlo, "wilson_hi": whi, "edge_wilson_lo": wlo - price if n else float("nan"),
        "clusters": ng, "z_cluster": z, "p_cluster": p, "p_binom": p_binom,
        "p_cons": p_cons, "p_hit97": p_hit97, "folds": folds,
        "fold_edges": ";".join(f"{f}:{folds[f]['edge']:+.4f}(n={folds[f]['n']})" for f in sorted(folds)),
        "folds_tested": len(tested), "folds_same_sign": same,
        "fold_ok": bool(len(tested) >= 2 and same == len(tested)),
    }


def redteam_metrics(sub, price_col="ask", cluster_col="cluster"):
    if len(sub) == 0:
        return {}
    n = int(len(sub))
    hit = float(sub["hit"].mean())
    price = float(sub[price_col].mean())
    edge = hit - price
    _, p, ng = cluster_test(sub["hit"].to_numpy(float) - sub[price_col].to_numpy(float),
                            sub[cluster_col].to_numpy())
    date_stats = sub.groupby("date").agg(n=("hit", "size"), hit=("hit", "mean"),
                                         price=(price_col, "mean"))
    top_date = date_stats["n"].idxmax()
    rest_d = sub[sub["date"] != top_date]
    drop_top_date = float(rest_d["hit"].mean() - rest_d[price_col].mean()) if len(rest_d) else float("nan")
    lodo = []
    for dt_ in date_stats.index:
        s2 = sub[sub["date"] != dt_]
        if len(s2) >= 20:
            lodo.append(float(s2["hit"].mean() - s2[price_col].mean()))
    game_stats = sub.groupby("game").agg(n=("hit", "size"), hit=("hit", "mean"),
                                         price=(price_col, "mean"))
    top_game = game_stats["n"].idxmax()
    rest_g = sub[sub["game"] != top_game]
    drop_top_game = float(rest_g["hit"].mean() - rest_g[price_col].mean()) if len(rest_g) else float("nan")
    logo = []
    for g_ in game_stats.index:
        s2 = sub[sub["game"] != g_]
        if len(s2) >= 50:
            logo.append(float(s2["hit"].mean() - s2[price_col].mean()))
    # deterministic one leg per game: max line, then max ask, then first ticker
    sort_cols = ["date", "game", "line", "ask", "kalshi_ticker"]
    tmp = sub.sort_values(sort_cols, na_position="first")
    one = tmp.drop_duplicates(["date", "game"], keep="last")
    one_hit = float(one["hit"].mean()) if len(one) else float("nan")
    one_edge = one_hit - float(one[price_col].mean()) if len(one) else float("nan")
    one_p = float(binom.sf(int(one["hit"].sum()) - 1, len(one), float(one[price_col].mean()))) if len(one) else float("nan")
    # game-level all-legs-hit rate
    game_all = game_stats["hit"].apply(lambda x: 1.0 if x >= 1.0 - 1e-12 else 0.0)
    rec = {
        "n": n, "hits": int(sub["hit"].sum()), "hit": hit, "ask": price, "edge": edge,
        "p_cluster": p, "clusters": ng,
        "dates": int(sub["date"].nunique()), "games": int(sub["game"].nunique()),
        "top_date": str(top_date), "top_date_share": float(date_stats.loc[top_date, "n"] / n),
        "drop_top_date_edge": drop_top_date,
        "lodo_min": float(np.min(lodo)) if lodo else float("nan"),
        "lodo_max": float(np.max(lodo)) if lodo else float("nan"),
        "lodo_n": len(lodo),
        "top_game": str(top_game), "top_game_share": float(game_stats.loc[top_game, "n"] / n),
        "drop_top_game_edge": drop_top_game,
        "logo_min": float(np.min(logo)) if logo else float("nan"),
        "logo_max": float(np.max(logo)) if logo else float("nan"),
        "logo_n": len(logo),
        "one_leg_per_game_n": int(len(one)), "one_leg_per_game_hits": int(one["hit"].sum()),
        "one_leg_per_game_hit": one_hit, "one_leg_per_game_edge": one_edge,
        "one_leg_per_game_p_binom": one_p,
        "games_all_legs_hit_rate": float(game_all.mean()) if len(game_all) else float("nan"),
    }
    return rec


print("Loading inputs (read-only)...")

# ============================================================================
# Universe A: Kalshi 85-95 NCAAF, new R2 features and variants
# ============================================================================
k = pd.read_csv(f"{BASE}/inputs/kalshi_legs_85_95.csv.gz")
cf = k[k["sport"] == "NCAAF"].copy()
assert len(cf) > 0
cf["date"] = cf["date"].astype(str)
cf["ask"] = pd.to_numeric(cf["ask"], errors="coerce").round(2)
cf["bid"] = pd.to_numeric(cf["bid"], errors="coerce").round(2)
cf["hit"] = pd.to_numeric(cf["outcome_hit"], errors="coerce")
cf = cf[cf["ask"].notna() & cf["hit"].notna()].copy()
cf["mid"] = ((cf["ask"] + cf["bid"]) / 2.0).round(4)
cf["width"] = (cf["ask"] - cf["bid"]).round(3)
cf["ask_int"] = (cf["ask"] * 100).round().astype(int)
cf["cluster"] = cf["date"] + "|" + cf["game"].astype(str)
cf["fold"] = cf["date"].map(fold_of)
cf["series"] = cf["kalshi_ticker"].str.split("-").str[0]
cf["suffix"] = cf["kalshi_ticker"].str.rsplit("-", n=1).str[1]
cf["gamecode"] = cf["kalshi_ticker"].str.split("-").str[1].str.replace(
    r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
cf["line"] = pd.to_numeric(cf["suffix"].str.extract(r"(\d+)$")[0], errors="coerce")
cf["teamcode"] = cf["suffix"].str.replace(r"\d+$", "", regex=True)

hold_a = cf[cf["date"] >= HOLDOUT_DATE].copy()
assert len(hold_a) == 0, "Unexpected NCAAF holdout rows in Kalshi extract"
cf = cf[cf["date"] < HOLDOUT_DATE].copy()

# columns needed to recreate prior first-pass and R1 masks
cf["ask_exact_hi"] = np.select(
    [cf["ask_int"] == 95, cf["ask_int"] == 94, cf["ask_int"] == 93],
    ["eq95", "eq94", "eq93"], default="le92")
cf["width_narrow"] = np.select(
    [cf["width"] <= 0.0101, cf["width"] <= 0.0201, cf["width"] <= 0.0501],
    ["<=1c", "2c", "3-5c"], default=">5c")
tq = cf["quote_minutes_before_start"]
cf["quote_bin"] = np.select(
    [tq <= 20, tq <= 45, tq <= 60], ["<=20m", "21-45m", "46-60m"], default=">60m")
mod = cf.groupby(["date", "gamecode", "stat_family"])["line"].agg(
    lambda x: x.dropna().value_counts().idxmax() if x.notna().any() else np.nan
).rename("modal_line").reset_index()
cf = cf.merge(mod, on=["date", "gamecode", "stat_family"], how="left")
cf["main_line_flag"] = np.select(
    [cf["line"].isna(), np.isclose(cf["line"], cf["modal_line"])],
    ["na", "main"], default="alt")
sp_m = cf["stat_family"] == "Spread"
tt_m = cf["stat_family"] == "Total"
sp_key = sp_m & cf["line"].isin([3, 7, 10, 14, 17, 21])
tt_key = tt_m & cf["line"].isin([45, 50, 55, 60, 65, 70])
cf["line_key"] = "na"
cf.loc[sp_m & sp_key, "line_key"] = "spread_key"
cf.loc[sp_m & ~sp_key, "line_key"] = "spread_nonkey"
cf.loc[tt_m & tt_key, "line_key"] = "total_key"
cf.loc[tt_m & ~tt_key, "line_key"] = "total_nonkey"
famlegs = cf.groupby(["date", "gamecode", "stat_family"])["kalshi_ticker"].transform("size")
cf["famlegs"] = famlegs
cf["game_family_legs_bin"] = pd.cut(
    famlegs, bins=[0, 3, 6, 9, 1000], right=True,
    labels=["<=3", "4-6", "7-9", ">=10"]).astype(str)

# NEW R2 features -----------------------------------------------------------
def team_pos_fn(row):
    tc = str(row["teamcode"])
    gc = str(row["gamecode"])
    if not tc:
        return "na"
    idx = gc.find(tc)
    if idx == 0:
        return "first"
    if idx > 0:
        return "second"
    return "na"


cf["team_pos"] = cf.apply(team_pos_fn, axis=1)
cf["famlegs_r2"] = np.select(
    [cf["famlegs"] >= 10, cf["famlegs"] >= 7], [">=10", "7-9"], default="<7")
cf["famlegs_ge7_r2"] = np.where(cf["famlegs"] >= 7, ">=7", "<7")
sp_only = cf["stat_family"] == "Spread"
cf["line_le14_r2"] = np.select(
    [sp_only & (cf["line"] <= 14), sp_only & (cf["line"] > 14)], ["le14", "gt14"], default="na")
gmax_line = cf.groupby(["date", "gamecode", "stat_family"])["line"].transform("max")
cf["line_is_max_r2"] = np.select(
    [cf["line"].isna(), np.isclose(cf["line"], gmax_line)], ["na", "max"], default="below")

print("KALSHI NCAAF rows:", len(cf), "holdout:", len(hold_a),
      "dates:", cf["date"].nunique(), "games:", cf["gamecode"].nunique(),
      "ask:", cf["ask"].min(), cf["ask"].max())
print("team_pos:", cf["team_pos"].value_counts().to_dict())

# Prior mask signatures: first-pass 034 atoms+pairs + R1 new ledger cells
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
prior_sigs = set()
_fp_arr = [(nm, np.asarray(m.fillna(False), dtype=bool)) for nm, m in _fp_atoms]
for nm, m in _fp_arr:
    if m.any():
        prior_sigs.add(mask_sig(m))
for i in range(len(_fp_arr)):
    for j in range(i + 1, len(_fp_arr)):
        mm = _fp_arr[i][1] & _fp_arr[j][1]
        if mm.any():
            prior_sigs.add(mask_sig(mm))

_prior_r1_sigs = 0
if os.path.exists(PRIOR_034R1):
    r1led = pd.read_csv(PRIOR_034R1)
    r1_cols = {
        "ask_exact_hi": cf["ask_exact_hi"].astype(str),
        "line_key": cf["line_key"].astype(str),
        "main_line_flag": cf["main_line_flag"].astype(str),
        "game_family_legs_bin": cf["game_family_legs_bin"].astype(str),
        "stat_family": cf["stat_family"].astype(str),
        "side": cf["side"].astype(str),
        "width_narrow": cf["width_narrow"].astype(str),
        "quote_bin": cf["quote_bin"].astype(str),
    }
    for cell in r1led["cell"].astype(str):
        mask = np.ones(len(cf), dtype=bool)
        ok = True
        for tok in cell.split("|"):
            if "=" not in tok:
                ok = False
                break
            col, val = tok.split("=", 1)
            if col not in r1_cols:
                ok = False
                break
            mask &= (r1_cols[col].to_numpy() == val)
        if ok and mask.any():
            prior_sigs.add(mask_sig(mask))
            _prior_r1_sigs += 1
print("prior exact masks excluded:", len(prior_sigs), "(R1 cells processed:", _prior_r1_sigs, ")")

kcombo = [
    ["ask_exact_hi", "stat_family", "team_pos"],
    ["ask_exact_hi", "stat_family", "side", "team_pos"],
    ["ask_exact_hi", "stat_family", "team_pos", "famlegs_r2"],
    ["ask_exact_hi", "stat_family", "side", "team_pos", "famlegs_r2"],
    ["ask_exact_hi", "stat_family", "team_pos", "line_le14_r2"],
    ["ask_exact_hi", "stat_family", "side", "team_pos", "line_le14_r2"],
    ["ask_exact_hi", "stat_family", "team_pos", "famlegs_r2", "line_le14_r2"],
    ["ask_exact_hi", "stat_family", "side", "team_pos", "famlegs_r2", "line_le14_r2"],
    ["ask_exact_hi", "stat_family", "famlegs_r2", "line_le14_r2"],
    ["ask_exact_hi", "stat_family", "side", "famlegs_r2", "line_le14_r2"],
    ["ask_exact_hi", "stat_family", "line_is_max_r2"],
    ["ask_exact_hi", "stat_family", "side", "line_is_max_r2"],
    ["ask_exact_hi", "stat_family", "team_pos", "line_is_max_r2"],
    ["ask_exact_hi", "stat_family", "side", "team_pos", "famlegs_ge7_r2"],
    ["ask_exact_hi", "stat_family", "side", "team_pos", "famlegs_ge7_r2", "line_le14_r2"],
    ["ask_exact_hi", "stat_family", "team_pos", "famlegs_ge7_r2"],
]
krows = []
kseen = set()
kskip_small = kskip_dup = kskip_prior = 0
for combo in kcombo:
    grp = cf.groupby(combo, observed=True, dropna=True)
    for key, sub in grp:
        if not isinstance(key, tuple):
            key = (key,)
        if any(str(v) == "na" for v in key):
            continue
        cell = "|".join(f"{c}={v}" for c, v in zip(combo, key))
        sig = mask_sig(cf.index.isin(sub.index))
        if sig in kseen or sig in prior_sigs:
            if sig in prior_sigs:
                kskip_prior += 1
            else:
                kskip_dup += 1
            continue
        kseen.add(sig)
        if len(sub) < MIN_N_MAIN:
            kskip_small += 1
            continue
        rec = {"universe": "kalshi85_95_NCAAF", "cell": cell, "depth": len(combo),
               "rule_features": ",".join(combo)}
        rec.update(base_stats(sub))
        rec["mid"] = float(sub["mid"].mean())
        rec["bid"] = float(sub["bid"].mean())
        rec["dates"] = int(sub["date"].nunique())
        rec["games"] = int(sub["game"].nunique())
        rec["tier"] = "KEEP" if rec["edge"] > 0 else "AVOID"
        krows.append(rec)
kled = pd.DataFrame(krows)
m_k_new = len(kled)
if m_k_new:
    pcl = kled["p_cluster"].to_numpy(float)
    pcs = kled["p_cons"].to_numpy(float)
    kled["q_bh_cluster"] = bh_q(pcl)
    kled["q_bh_cons"] = bh_q(pcs)
    kled["p_bonf_cons"] = np.minimum(1.0, pcs * m_k_new)
    kled["q_hit97"] = bh_q(kled["p_hit97"].to_numpy(float))
    kled["bh_pass_cluster"] = kled["q_bh_cluster"] <= BH_Q
    kled["bh_pass_cons"] = kled["q_bh_cons"] <= BH_Q
    kled["bonf_pass_cons"] = kled["p_bonf_cons"] <= ALPHA_BONF
    kled["discovery_pass"] = kled["bh_pass_cons"] & kled["fold_ok"]
    kled["discovery_pass_strict"] = kled["discovery_pass"] & kled["bonf_pass_cons"]
    kled["holdout_n"] = 0
    kled["holdout_hit"] = np.nan
    kled["holdout_price"] = np.nan
    kled["verdict"] = np.where(kled["discovery_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
    kled = kled.sort_values(["p_cons", "n"], ascending=[True, False]).reset_index(drop=True)
kled.to_csv(f"{OUT}/ledger_kalshi_new_R2.csv", index=False)
print("KALSHI new variants:", m_k_new, "skipped small:", kskip_small,
      "dup:", kskip_dup, "prior:", kskip_prior)
if m_k_new:
    print("KALSHI BH(cons) pass:", int(kled["bh_pass_cons"].sum()),
          "Bonf(cons):", int(kled["bonf_pass_cons"].sum()),
          "fold_ok:", int(kled["fold_ok"].sum()),
          "disc:", int(kled["discovery_pass"].sum()),
          "disc_keep:", int((kled["discovery_pass"] & (kled["tier"] == "KEEP")).sum()))
    print(kled.sort_values("p_cons")[["cell", "tier", "n", "hits", "hit", "price", "edge",
                                      "folds_same_sign", "folds_tested", "p_cluster", "p_cons",
                                      "q_bh_cons", "p_bonf_cons", "verdict"]].head(12).to_string(index=False))

# ---- Red-team R1 top KEEP candidate (diagnostics, not new variants) -------
a95 = cf["ask_int"] == 95
r1_cand = cf[a95 & (cf["famlegs"] >= 10)].copy()
r2_cand = cf[a95 & (cf["stat_family"] == "Spread") & (cf["side"] == "no") &
             (cf["team_pos"] == "first") & (cf["famlegs"] >= 7)].copy()
r2_cand14 = r2_cand[r2_cand["line"] <= 14].copy()
r2_cand10 = r2_cand[r2_cand["famlegs"] >= 10].copy()
r2_cand10_14 = r2_cand10[r2_cand10["line"] <= 14].copy()
k_top_le92 = cf[(cf["ask_exact_hi"] == "le92") & (cf["stat_family"] == "Spread") &
                (cf["team_pos"] == "first") & (cf["famlegs"] >= 10)].copy()
k_top_le92_no = cf[(cf["ask_exact_hi"] == "le92") & (cf["stat_family"] == "Spread") &
                   (cf["side"] == "no") & (cf["team_pos"] == "first") &
                   (cf["famlegs"] >= 10)].copy()
rt_rows = []
for nm, sub in [
    ("R1_top_eq95_famlegs>=10", r1_cand),
    ("R2_eq95_Spread_no_teamFirst_famlegs>=7", r2_cand),
    ("R2_eq95_Spread_no_teamFirst_famlegs>=7_line<=14", r2_cand14),
    ("R2_eq95_Spread_no_teamFirst_famlegs>=10", r2_cand10),
    ("R2_eq95_Spread_no_teamFirst_famlegs>=10_line<=14", r2_cand10_14),
    ("R1_second_eq95_spread_nonkey_w<=1c",
     cf[a95 & (cf["line_key"] == "spread_nonkey") & (cf["width_narrow"] == "<=1c")]),
    ("R2_le92_Spread_teamFirst_famlegs>=10", k_top_le92),
    ("R2_le92_Spread_no_teamFirst_famlegs>=10", k_top_le92_no),
]:
    rec = {"candidate": nm}
    rec.update(redteam_metrics(sub))
    rt_rows.append(rec)
rtdf = pd.DataFrame(rt_rows)
rtdf.to_csv(f"{OUT}/redteam_034R2.csv", index=False)

# detail of R1 candidate decomposition (diagnostics)
dec = []
for nm, sub in [
    ("r1_all", r1_cand),
    ("r1_team_pos=first", r1_cand[r1_cand["team_pos"] == "first"]),
    ("r1_team_pos=second", r1_cand[r1_cand["team_pos"] == "second"]),
    ("r1_line<=14", r1_cand[r1_cand["line"] <= 14]),
    ("r1_line>14", r1_cand[r1_cand["line"] > 14]),
    ("r1_quote=60", r1_cand[r1_cand["quote_minutes_before_start"] == 60]),
    ("r1_quote=30", r1_cand[r1_cand["quote_minutes_before_start"] == 30]),
    ("r1_width<=1c", r1_cand[r1_cand["width_narrow"] == "<=1c"]),
    ("r2_all", r2_cand),
    ("r2_team_first_famlegs7-9", r2_cand[r2_cand["famlegs_r2"] == "7-9"]),
    ("r2_team_first_famlegs>=10", r2_cand10),
    ("r2_line<=14", r2_cand14),
    ("r2_line>14", r2_cand[r2_cand["line"] > 14]),
    ("r2_foldF1", r2_cand[r2_cand["fold"] == "F1"]),
    ("r2_foldF2", r2_cand[r2_cand["fold"] == "F2"]),
    ("r2_foldF3", r2_cand[r2_cand["fold"] == "F3"]),
    ("r2_le92_all", k_top_le92),
    ("r2_le92_side_no", k_top_le92_no),
    ("r2_le92_foldF1", k_top_le92[k_top_le92["fold"] == "F1"]),
    ("r2_le92_foldF2", k_top_le92[k_top_le92["fold"] == "F2"]),
    ("r2_le92_foldF3", k_top_le92[k_top_le92["fold"] == "F3"]),
]:
    n = len(sub)
    dec.append({
        "slice": nm, "n": n, "hits": int(sub["hit"].sum()) if n else 0,
        "hit": float(sub["hit"].mean()) if n else np.nan,
        "ask": float(sub["ask"].mean()) if n else np.nan,
        "edge": float(sub["hit"].mean() - sub["ask"].mean()) if n else np.nan,
        "dates": int(sub["date"].nunique()) if n else 0,
        "games": int(sub["game"].nunique()) if n else 0,
    })
pd.DataFrame(dec).to_csv(f"{OUT}/redteam_diagnostics_R2.csv", index=False)
r1_cand[r1_cand["hit"] == 0].to_csv(f"{OUT}/redteam_r1_candidate_miss_rows.csv", index=False)
r2_cand[r2_cand["hit"] == 0].to_csv(f"{OUT}/redteam_r2_candidate_miss_rows.csv", index=False)
print("\nRed-team summary:")
print(rtdf[["candidate", "n", "hit", "ask", "edge", "p_cluster", "dates", "games",
            "top_date_share", "drop_top_date_edge", "lodo_min", "drop_top_game_edge",
            "one_leg_per_game_hit", "one_leg_per_game_p_binom",
            "games_all_legs_hit_rate"]].to_string(index=False))

# ---- Kalshi per-slate inventory -------------------------------------------
ps = []
for dt_, sub in cf.groupby("date"):
    a95_ = sub["ask_int"] == 95
    m_r1 = a95_ & (sub["famlegs"] >= 10)
    m_r2 = a95_ & (sub["stat_family"] == "Spread") & (sub["side"] == "no") & \
        (sub["team_pos"] == "first") & (sub["famlegs"] >= 7)
    m_r2_14 = m_r2 & (sub["line"] <= 14)
    m_r2_10 = m_r2 & (sub["famlegs"] >= 10)
    m_le92 = (sub["ask_int"] <= 92) & (sub["stat_family"] == "Spread") & \
        (sub["team_pos"] == "first") & (sub["famlegs"] >= 10)
    ps.append({
        "slate_date": dt_, "legs": int(len(sub)), "games": int(sub["game"].nunique()),
        "ask_ge_0.94": int((sub["ask_int"] >= 94).sum()),
        "ask_eq_0.95": int(a95_.sum()),
        "ask_ge_0.97_observed": 0,
        "r1_eq95_famlegs10_n": int(m_r1.sum()),
        "r1_eq95_famlegs10_hits": int(sub.loc[m_r1, "hit"].sum()),
        "r2_teamfirst_famlegs7_n": int(m_r2.sum()),
        "r2_teamfirst_famlegs7_hits": int(sub.loc[m_r2, "hit"].sum()),
        "r2_teamfirst_famlegs7_line14_n": int(m_r2_14.sum()),
        "r2_teamfirst_famlegs7_line14_hits": int(sub.loc[m_r2_14, "hit"].sum()),
        "r2_teamfirst_famlegs10_n": int(m_r2_10.sum()),
        "r2_teamfirst_famlegs10_hits": int(sub.loc[m_r2_10, "hit"].sum()),
        "r2_le92_spread_teamfirst_famlegs10_n": int(m_le92.sum()),
        "r2_le92_spread_teamfirst_famlegs10_hits": int(sub.loc[m_le92, "hit"].sum()),
        "holdout": 0,
    })
psdf = pd.DataFrame(ps).sort_values("slate_date").reset_index(drop=True)
psdf.to_csv(f"{OUT}/per_slate_kalshi_NCAAF_R2.csv", index=False)

# ---- New reference segment table (descriptive, not variants) --------------
segs = []
for nm, sub in [
    ("all_NCAAF_85_95", cf),
    ("eq95_all", cf[a95]),
    ("eq95_Spread_side_no", cf[a95 & sp_only & (cf["side"] == "no")]),
    ("eq95_famlegs>=10", r1_cand),
    ("eq95_Spread_side_no_teamFirst", cf[a95 & sp_only & (cf["side"] == "no") & (cf["team_pos"] == "first")]),
    ("eq95_Spread_side_no_teamSecond", cf[a95 & sp_only & (cf["side"] == "no") & (cf["team_pos"] == "second")]),
    ("eq95_Spread_line_is_max", cf[a95 & sp_only & (cf["line_is_max_r2"] == "max")]),
    ("eq95_Spread_line_below_max", cf[a95 & sp_only & (cf["line_is_max_r2"] == "below")]),
    ("eq95_Spread_famlegs>=7", cf[a95 & sp_only & (cf["famlegs"] >= 7)]),
    ("r2_teamfirst_famlegs7", r2_cand),
    ("r2_teamfirst_famlegs7_line14", r2_cand14),
    ("r2_le92_Spread_teamFirst_famlegs>=10", k_top_le92),
    ("r2_le92_Spread_no_teamFirst_famlegs>=10", k_top_le92_no),
]:
    n = len(sub)
    segs.append({
        "segment": nm, "n": n, "hits": int(sub["hit"].sum()) if n else 0,
        "hit": float(sub["hit"].mean()) if n else np.nan,
        "ask": float(sub["ask"].mean()) if n else np.nan,
        "edge": float(sub["hit"].mean() - sub["ask"].mean()) if n else np.nan,
        "dates": int(sub["date"].nunique()) if n else 0,
        "games": int(sub["game"].nunique()) if n else 0,
    })
pd.DataFrame(segs).to_csv(f"{OUT}/reference_segments_R2.csv", index=False)
print("\nReference segments:")
print(pd.DataFrame(segs).to_string(index=False))

# ============================================================================
# Universe B: 2023-2024 NCAAF closing consensus moneyline (new contexts)
# ============================================================================
print("\nBuilding historical 2023-2024 closing consensus moneyline universe...")
hrows = []
for season in (2023, 2024):
    sched = pd.read_parquet(f"{LAKE}schedule/season={season}/part.parquet")
    sched = sched[sched["completed"] == True].copy()  # noqa: E712
    lines = pd.read_parquet(f"{LAKE}closing_lines_espn/season={season}/part.parquet")
    lines = lines[lines["home_ml"].notna() & lines["away_ml"].notna()].copy()
    lines = lines[(lines["home_ml"] != 0) & (lines["away_ml"] != 0)].copy()

    def mlp(m):
        m = np.asarray(m, dtype=float)
        return np.where(m < 0, -m / (np.abs(m) + 100.0), 100.0 / (m + 100.0))

    lines["ph"] = mlp(lines["home_ml"])
    lines["pa"] = mlp(lines["away_ml"])
    lines = lines[(lines["ph"] + lines["pa"]) > 0].copy()
    lines["ph_fair"] = lines["ph"] / (lines["ph"] + lines["pa"])
    lines = lines[np.isfinite(lines["ph_fair"])].copy()
    g = lines.groupby("game_id").agg(
        ph_fair=("ph_fair", "mean"), n_books=("book", "nunique"),
        home_spread=("home_spread", "median"), total=("total", "median"),
        game_date=("game_date", "first")).reset_index()
    g["season"] = season
    m = sched[["game_id", "home_team", "away_team", "home_points", "away_points",
               "home_division", "away_division", "neutral_site", "conference_game",
               "home_rank", "away_rank", "week", "season_type"]]
    g = g.merge(m, on="game_id", how="inner")
    g["home_won"] = (g["home_points"] > g["away_points"]).astype(int)
    g["fav_home"] = (g["ph_fair"] >= 0.5).astype(int)
    g["fav_prob"] = np.where(g["fav_home"] == 1, g["ph_fair"], 1 - g["ph_fair"])
    g["fav_won"] = np.where(g["fav_home"] == 1, g["home_won"], 1 - g["home_won"])
    g["fav_div"] = np.where(g["fav_home"] == 1, g["home_division"], g["away_division"])
    g["dog_div"] = np.where(g["fav_home"] == 1, g["away_division"], g["home_division"])
    g["fav_ranked"] = np.where(g["fav_home"] == 1, g["home_rank"].notna(), g["away_rank"].notna())
    g["abs_spread"] = g["home_spread"].abs()
    g["date"] = pd.to_datetime(g["game_date"])
    hrows.append(g)

hg = pd.concat(hrows, ignore_index=True)
hg["hit"] = hg["fav_won"].astype(int)
hg["fav_ranked_b"] = hg["fav_ranked"].astype(bool)
hg["fbs_vs_fcs_b"] = ((hg["fav_div"].astype(str).str.lower() == "fbs") &
                      (hg["dog_div"].astype(str).str.lower() == "fcs"))
hg["early_b"] = (hg["week"] <= 4)
hg["big_spread_b"] = (hg["abs_spread"] >= 17)
hg["fav_home_b"] = (hg["fav_home"] == 1)
hg["fav_away_b"] = (hg["fav_home"] == 0)
hg["neutral_b"] = (hg["neutral_site"] == True)  # noqa: E712
hg["conf_b"] = (hg["conference_game"] == True)  # noqa: E712
hg["low_total_b"] = (hg["total"] <= 45)
hg["high_total_b"] = (hg["total"] >= 70)

HCOLS = {
    "fav_ranked": hg["fav_ranked_b"].to_numpy(),
    "fbs_vs_fcs": hg["fbs_vs_fcs_b"].to_numpy(),
    "early_week<=4": hg["early_b"].to_numpy(),
    "big_spread>=17": hg["big_spread_b"].to_numpy(),
    "fav_home": hg["fav_home_b"].to_numpy(),
    "fav_away": hg["fav_away_b"].to_numpy(),
    "neutral": hg["neutral_b"].to_numpy(),
    "conf_game": hg["conf_b"].to_numpy(),
    "low_total<=45": hg["low_total_b"].to_numpy(),
    "high_total>=70": hg["high_total_b"].to_numpy(),
}
HCTX = [("all", np.ones(len(hg), dtype=bool))] + list(HCOLS.items())
CUTS = [0.90, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97]


def hist_record(sub, name, cut, ctx):
    n = int(len(sub))
    wins = int(sub["hit"].sum())
    hit = wins / n if n else float("nan")
    price = float(sub["fav_prob"].mean()) if n else float("nan")
    edge = hit - price if n else float("nan")
    if n:
        p_exact = poisson_binomial_sf(sub["fav_prob"].to_numpy(float), wins)
        _, p_date, nd = cluster_test(sub["hit"].to_numpy(float) - sub["fav_prob"].to_numpy(float),
                                     sub["date"].dt.date.astype(str).to_numpy())
        wlo, whi = wilson(wins, n)
        p_hit97 = float(binom.sf(wins - 1, n, 0.97))
    else:
        p_exact = p_date = p_hit97 = float("nan")
        nd, wlo, whi = 0, float("nan"), float("nan")
    p_cons = max(p_exact, p_date) if (np.isfinite(p_exact) and np.isfinite(p_date)) else float("nan")
    folds = {}
    for sn in (2023, 2024):
        ss = sub[sub["season"] == sn]
        fn = int(len(ss))
        if fn == 0:
            continue
        sh = int(ss["hit"].sum())
        sf = float(ss["fav_prob"].mean())
        sh_hit = sh / fn
        folds[str(sn)] = {
            "n": fn, "wins": sh, "hit": sh_hit, "price": sf, "edge": sh_hit - sf,
            "p_exact": poisson_binomial_sf(ss["fav_prob"].to_numpy(float), sh) if fn else float("nan"),
        }
    tested = [f for f in folds if folds[f]["n"] >= MIN_N_HIST]
    same = int(sum(1 for f in tested if np.sign(folds[f]["edge"]) == np.sign(edge))) if n else 0
    fold_ok = bool(len(tested) == 2 and same == 2)
    return {
        "universe": "closing_ml_espn_NCAAF_2023_2024", "cell": name, "depth": 2 if ctx != "all" else 1,
        "rule_features": f"fair>={cut:.2f}|{ctx}",
        "tier": "KEEP" if edge > 0 else "AVOID",
        "n": n, "hits": wins, "hit": hit, "price": price, "edge": edge,
        "wilson_lo": wlo, "wilson_hi": whi,
        "clusters": nd, "p_exact_pb": p_exact, "p_date_cluster": p_date, "p_cons": p_cons,
        "p_cluster": p_date, "p_hit97": p_hit97,
        "folds": folds,
        "fold_edges": ";".join(f"{f}:{folds[f]['edge']:+.4f}(n={folds[f]['n']},hit={folds[f]['hit']:.3f},fair={folds[f]['price']:.3f})" for f in sorted(folds)),
        "folds_tested": len(tested), "folds_same_sign": same, "fold_ok": fold_ok,
        "dates": int(sub["date"].dt.date.nunique()) if n else 0,
    }


hnew = []
hseen = set()
hskip_small = hskip_prior = hskip_dup = 0
for cut in CUTS:
    base = hg["fav_prob"].to_numpy() >= cut
    for ctx, cm in HCTX:
        if ctx == "all" and cut in (0.95, 0.97):
            hskip_prior += 1  # identical to R1 historical threshold variant
            continue
        mask = base & cm
        if not mask.any():
            continue
        n = int(mask.sum())
        if n < MIN_N_HIST:
            hskip_small += 1
            continue
        sig = mask_sig(mask)
        if sig in hseen:
            hskip_dup += 1
            continue
        hseen.add(sig)
        sub = hg[mask]
        rec = hist_record(sub, f"fair>={cut:.2f}|{ctx}", cut, ctx)
        hnew.append(rec)
hled = pd.DataFrame(hnew)
m_h_new = len(hled)
if m_h_new:
    hp = hled["p_cons"].to_numpy(float)
    hled["q_bh_cons"] = bh_q(hp)
    hled["q_bh_exact"] = bh_q(hled["p_exact_pb"].to_numpy(float))
    hled["p_bonf_cons"] = np.minimum(1.0, hp * m_h_new)
    hled["q_hit97"] = bh_q(hled["p_hit97"].to_numpy(float))
    hled["bh_pass_cons"] = hled["q_bh_cons"] <= BH_Q
    hled["bonf_pass_cons"] = hled["p_bonf_cons"] <= ALPHA_BONF
    hled["discovery_pass"] = hled["bh_pass_cons"] & hled["fold_ok"]
    hled["discovery_pass_strict"] = hled["discovery_pass"] & hled["bonf_pass_cons"]
    def hverdict(r):
        f23 = r["folds"].get("2023", {})
        f24 = r["folds"].get("2024", {})
        if r["n"] < MIN_N_HIST or f23.get("n", 0) < MIN_N_HIST or f24.get("n", 0) < MIN_N_HIST:
            return "INCONCLUSIVE_SMALL_SAMPLE"
        if r["edge"] <= 0:
            return "NOT_CONFIRMED"
        if (r["discovery_pass"] and f23.get("hit", 0) >= 0.97 and f24.get("hit", 0) >= 0.97
                and f24.get("edge", -1) >= -0.01):
            return "CONFIRMED_TEMPORAL_2023_2024_BOOKS"
        return "NOT_CONFIRMED"
    hled["verdict"] = hled.apply(hverdict, axis=1)
    hled["holdout_n"] = np.nan  # 2024 is temporal validation, not an untouched holdout
    hled = hled.sort_values(["p_cons", "n"], ascending=[True, False]).reset_index(drop=True)
hled.to_csv(f"{OUT}/ledger_historical_new_R2.csv", index=False)
print("HIST new variants:", m_h_new, "skipped small:", hskip_small,
      "prior:", hskip_prior, "dup:", hskip_dup)
if m_h_new:
    print("HIST BH(cons) pass:", int(hled["bh_pass_cons"].sum()),
          "Bonf:", int(hled["bonf_pass_cons"].sum()),
          "disc:", int(hled["discovery_pass"].sum()),
          "CONFIRMED:", int(hled["verdict"].str.startswith("CONFIRMED").sum()))
    print(hled.sort_values("p_cons")[["cell", "tier", "n", "hit", "price", "edge",
                                      "p_exact_pb", "p_date_cluster", "p_cons", "q_bh_cons",
                                      "p_bonf_cons", "fold_edges", "verdict"]].head(12).to_string(index=False))

# Historical reference thresholds (prior R1 variants, recomputed for table)
href = []
for cut in (0.95, 0.97, 0.98, 0.99):
    mask = hg["fav_prob"].to_numpy() >= cut
    if not mask.any():
        href.append({"universe": "closing_ml_espn_NCAAF_2023_2024", "cell": f"fair>={cut:.2f}|all_prior_ref",
                     "n": 0, "hits": 0, "hit": np.nan, "price": np.nan, "edge": np.nan,
                     "verdict": "INCONCLUSIVE"})
        continue
    rec = hist_record(hg[mask], f"fair>={cut:.2f}|all_prior_ref", cut, "all")
    rec["verdict"] = "PRIOR_R1_REFERENCE"
    href.append(rec)
hreff = pd.DataFrame(href)
hreff.to_csv(f"{OUT}/reference_historical_R2.csv", index=False)

# Historical per-slate inventory
hinv_rows = []
for label, mask in [
    ("fair>=0.95", hg["fav_prob"].to_numpy() >= 0.95),
    ("fair>=0.97", hg["fav_prob"].to_numpy() >= 0.97),
    ("fair>=0.90&fav_ranked", (hg["fav_prob"].to_numpy() >= 0.90) & hg["fav_ranked_b"].to_numpy()),
]:
    s = hg[mask]
    for (sn, dt_), sub in s.groupby(["season", s["date"].dt.date]):
        hinv_rows.append({
            "rule": label, "season": int(sn), "slate_date": str(dt_),
            "games": int(len(sub)), "wins": int(sub["hit"].sum()),
            "hit": float(sub["hit"].mean()), "price": float(sub["fav_prob"].mean()),
        })
hinv = pd.DataFrame(hinv_rows)
hinv.to_csv(f"{OUT}/per_slate_historical_R2.csv", index=False)

# ============================================================================
# Universe C: supplemental real-ticket export (ET slate dates; new fill universe)
# ============================================================================
print("\nReading supplemental real-ticket export (NCAAF only)...")
ex = pd.read_csv(EXPORT)
ec = ex[ex["sport"].astype(str).str.lower() == "ncaaf"].copy()
ec["fam"] = ec["market_or_ticker"].astype(str).str.split("-").str[0]
ec["gamecode"] = ec["market_or_ticker"].astype(str).str.split("-").str[1]
ec["suf"] = ec["market_or_ticker"].astype(str).str.rsplit("-", n=1).str[1]
ec["line"] = pd.to_numeric(ec["suf"].str.extract(r"(\d+)$")[0], errors="coerce")
ec["t"] = pd.to_datetime(ec["time_placed_utc"], utc=True, errors="coerce")
ec["et_date"] = ec["t"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def ticker_date_fn(g):
    m = re.match(r"^(\d{2}[A-Z]{3}\d{2})", str(g))
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%y%b%d").strftime("%Y-%m-%d")
    except Exception:
        return None


ec["ticker_date"] = ec["gamecode"].map(ticker_date_fn)
ec["slate_date"] = ec["et_date"].fillna(ec["ticker_date"])
ec["hit"] = np.where(ec["leg_result"] == "hit", 1.0,
                     np.where(ec["leg_result"] == "miss", 0.0, np.nan))
ec = ec.sort_values(["slate_date", "t"])
assert ec["slate_date"].notna().all(), "Missing slate date in export NCAAF rows"


def first_nonnull(s):
    s = s.dropna()
    return s.iloc[0] if len(s) else None


exd = ec.groupby(["market_or_ticker", "side"], as_index=False).agg(
    game=("game_or_event", first_nonnull),
    fam=("fam", first_nonnull),
    line=("line", "max"),
    slate_date=("slate_date", first_nonnull),
    ticket_rows=("ticket_id", "size"),
    fill_mean=("fill_price", "mean"),
    fill_max=("fill_price", "max"),
    fill_min=("fill_price", "min"),
    model_prob=("model_prob", "max"),
    hit_max=("hit", "max"),
    hit_min=("hit", "min"),
    settled_rows=("hit", "count"),
)
exd["hit"] = np.where(exd["settled_rows"] > 0, exd["hit_max"], np.nan)
exd["conflict"] = (exd["settled_rows"] > 0) & (exd["hit_max"] != exd["hit_min"])
exd["is_total"] = exd["fam"].astype(str).str.contains("TOTAL")
exd["is_spread"] = exd["fam"].astype(str) == "KXNCAAFSPREAD"
exd["cluster"] = exd["slate_date"].astype(str) + "|" + exd["game"].astype(str)
print("EXPORT NCAAF raw rows:", len(ec), "distinct ticker+side legs:", len(exd),
      "settled distinct:", int(exd["hit"].notna().sum()),
      "fill_mean legs:", int(exd["fill_mean"].notna().sum()),
      "model_prob legs:", int(exd["model_prob"].notna().sum()),
      "conflicts:", int(exd["conflict"].sum()))
ex_pre_all = exd[exd["slate_date"] < HOLDOUT_DATE].copy()
ex_pre_set = ex_pre_all[ex_pre_all["hit"].notna()].copy()

erows = []
eseen = set()
esk_small = 0
(eval_specs := [])
for thr in (0.90, 0.92, 0.93, 0.94, 0.95):
    eval_specs.append((f"fill_mean>={thr:.2f}", ex_pre_set["fill_mean"] >= thr, "fill_mean"))
eval_specs += [
    ("total_family|fill_mean>=0.90", ex_pre_set["is_total"] & (ex_pre_set["fill_mean"] >= 0.90), "fill_mean"),
    ("total_family|side=no|fill_mean>=0.90",
     ex_pre_set["is_total"] & (ex_pre_set["side"] == "no") & (ex_pre_set["fill_mean"] >= 0.90), "fill_mean"),
    ("spread|side=no|fill_mean>=0.90",
     ex_pre_set["is_spread"] & (ex_pre_set["side"] == "no") & (ex_pre_set["fill_mean"] >= 0.90), "fill_mean"),
]
for thr in (0.90, 0.93, 0.95, 0.97):
    eval_specs.append((f"model_prob>={thr:.2f}", ex_pre_set["model_prob"] >= thr, "model_prob"))
for nm, mask, pcol in eval_specs:
    mask = mask.fillna(False).to_numpy()
    sub = ex_pre_set[mask].copy()
    n = int(len(sub))
    if n < MIN_N_EXPORT:
        esk_small += 1
        continue
    sig = mask_sig(ex_pre_set.index.isin(sub.index))
    if sig in eseen:
        continue
    eseen.add(sig)
    hits = int(sub["hit"].sum())
    hit = hits / n
    price = float(sub[pcol].mean())
    edge = hit - price
    sub["price_used"] = sub[pcol]
    rec = base_stats(sub, cluster_col="cluster", fold_col="slate_date", min_fold_n=5,
                     price_col="price_used")
    rec.update({"universe": "real_ticket_export_NCAAF_fill", "cell": nm, "depth": 1,
                "rule_features": nm, "price_kind": pcol,
                "tier": "KEEP" if edge > 0 else "AVOID",
                "dates": int(sub["slate_date"].nunique()),
                "games": int(sub["game"].nunique())})
    rec["folds"] = {}
    rec["fold_ok"] = False
    rec["verdict"] = "INCONCLUSIVE_DESCRIPTIVE" if n >= 10 else "NOT_CONFIRMED_SMALL_N"
    erows.append(rec)
eled = pd.DataFrame(erows)
m_e_new = len(eled)
if m_e_new:
    ep = eled["p_cons"].to_numpy(float)
    eled["q_bh_cons"] = bh_q(ep)
    eled["q_bh_cluster"] = bh_q(eled["p_cluster"].to_numpy(float))
    eled["p_bonf_cons"] = np.minimum(1.0, ep * m_e_new)
    eled["bh_pass_cons"] = eled["q_bh_cons"] <= BH_Q
    eled["bonf_pass_cons"] = eled["p_bonf_cons"] <= ALPHA_BONF
    eled["fold_ok"] = False
    eled["discovery_pass"] = False
    eled = eled.sort_values(["p_cons", "n"], ascending=[True, False]).reset_index(drop=True)
eled.to_csv(f"{OUT}/ledger_export_R2.csv", index=False)
print("EXPORT validation variants:", m_e_new, "skipped small:", esk_small)
if m_e_new:
    print(eled[["cell", "n", "hits", "hit", "price", "edge", "p_cluster", "p_binom",
                "p_cons", "q_bh_cons", "verdict"]].to_string(index=False))

# Export per-slate inventory (distinct legs, ET slate date)
es_rows = []
for dt_, sub in exd.groupby("slate_date"):
    es_rows.append({
        "slate_date": dt_, "distinct_legs": int(len(sub)),
        "games": int(sub["game"].nunique()),
        "settled": int(sub["hit"].notna().sum()),
        "hits": int(sub["hit"].sum()),
        "fill_available": int(sub["fill_mean"].notna().sum()),
        "fill_ge_0.90": int((sub["fill_mean"] >= 0.90).sum()),
        "fill_ge_0.94": int((sub["fill_mean"] >= 0.94).sum()),
        "fill_ge_0.97": int((sub["fill_mean"] >= 0.97).sum()),
        "model_prob_available": int(sub["model_prob"].notna().sum()),
        "model_prob_ge_0.95": int((sub["model_prob"] >= 0.95).sum()),
        "holdout": int(str(dt_) >= HOLDOUT_DATE),
    })
esdf = pd.DataFrame(es_rows).sort_values("slate_date").reset_index(drop=True)
esdf.to_csv(f"{OUT}/per_slate_export_NCAAF_R2.csv", index=False)

# ============================================================================
# Combined variant ledger + global multiplicity sensitivity
# ============================================================================
led_parts = []
if len(kled):
    d = kled.copy()
    d["family"] = "Kalshi_R2_new"
    led_parts.append(d)
if len(hled):
    d = hled.copy()
    d["family"] = "Historical_R2_new"
    led_parts.append(d)
if len(eled):
    d = eled.copy()
    d["family"] = "Export_validation_R2"
    led_parts.append(d)
allnew = pd.concat(led_parts, ignore_index=True, sort=False) if led_parts else pd.DataFrame()
m_all_new = len(allnew)
if m_all_new:
    ap = allnew["p_cons"].to_numpy(float)
    allnew["q_bh_global"] = bh_q(ap)
    allnew["p_bonf_global"] = np.minimum(1.0, ap * m_all_new)
    allnew["bh_pass_global"] = allnew["q_bh_global"] <= BH_Q
    allnew["bonf_pass_global"] = allnew["p_bonf_global"] <= ALPHA_BONF
    allnew.to_csv(f"{OUT}/variant_ledger_034R2.csv", index=False)

# Prior p-values for combined-with-prior sensitivity (Kalshi ledgers)
prior_ps = []
prior_counts = {}
for nm, pth in [("gb200_033", PRIOR_033), ("gb200_033_r1", PRIOR_033R1),
                ("gb200_034_firstpass", PRIOR_034), ("gb200_034_r1", PRIOR_034R1)]:
    if os.path.exists(pth):
        pr = pd.read_csv(pth)
        col = "p_cons" if "p_cons" in pr.columns else ("p_cluster" if "p_cluster" in pr.columns else None)
        if col:
            vals = pr[col].dropna().astype(float).tolist()
            prior_ps.extend(vals)
            prior_counts[nm] = len(vals)
if os.path.exists(PRIOR_HIST):
    prh = pd.read_csv(PRIOR_HIST)
    if "p_cons" in prh.columns:
        prior_ps.extend(prh["p_cons"].dropna().astype(float).tolist())
        prior_counts["gb200_034_hist"] = int(prh["p_cons"].notna().sum())
prior_ps = np.asarray(prior_ps, dtype=float)
global_sens = {}
if m_all_new and len(prior_ps):
    comb = np.concatenate([prior_ps, allnew["p_cons"].to_numpy(float)])
    qc = bh_q(comb)[len(prior_ps):]
    for fam in allnew["family"].unique():
        idx = np.where(allnew["family"].to_numpy() == fam)[0]
        global_sens[fam] = {
            "n_variants": int(len(idx)),
            "bh_combined_pass": int((qc[idx] <= BH_Q).sum()),
            "bonf_prior_plus_new_pass": int((np.minimum(1.0, allnew["p_cons"].to_numpy(float)[idx] *
                                                       (len(prior_ps) + m_all_new)) <= ALPHA_BONF).sum()),
        }
    allnew["q_bh_combined_prior"] = qc

# ============================================================================
# Frozen manifest BEFORE holdout scoring
# ============================================================================
frozen = {
    "study": "GB200-034-R2 NCAAF B_nearlocks refill pass 2",
    "sport": "NCAAF", "research_only": True,
    "frozen_at_pt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "holdout_cutoff_et": HOLDOUT_DATE,
    "holdout_note": ("Kalshi 85-95 NCAAF max date 2026-11-28 (0 holdout rows); "
                     "real_distinct cfb max placed_date 2026-12-26 (0 holdout rows); "
                     "supplemental export settled holdout = same 2026-12-29 HOU-ORE game "
                     "already reported in R1."),
    "frozen_rules": {
        "Kalshi_R2_top_keep": "ask==0.95 & stat_family=Spread & side=no & team_pos=first & famlegs>=7",
        "Kalshi_R2_line14_refinement": "ask==0.95 & stat_family=Spread & side=no & team_pos=first & famlegs>=7 & line<=14",
        "Kalshi_R1_top_keep_redteam": "ask==0.95 & famlegs>=10 (all Spread side=no)",
        "Historical_R2": "closing consensus fav fair>=0.90 & fav_ranked (2023 discovery; 2024 temporal)",
        "Holdout_reference_total_no_fill_ge_090": "Kalshi TOTAL/TEAMTOTAL side=no, distinct leg fill_mean>=0.90",
    },
    "new_variant_counts": {"kalshi": int(m_k_new), "historical": int(m_h_new),
                           "export_validation": int(m_e_new), "total": int(m_all_new)},
}
with open(f"{OUT}/frozen_manifest_R2.json", "w") as fh:
    json.dump(frozen, fh, indent=1, default=str)

# ============================================================================
# Holdout scoring (scored once, reported separately; same source rows as R1)
# ============================================================================
hold_raw = ec[ec["slate_date"] >= HOLDOUT_DATE].copy()
hold_d = exd[exd["slate_date"] >= HOLDOUT_DATE].copy()
hold_set = hold_d[hold_d["hit"].notna()].copy()
raw_set = hold_raw[hold_raw["hit"].notna()].copy()

holdout_rows = []
def add_hold(name, sub, price_col=None):
    n = int(len(sub))
    hits = int(sub["hit"].sum()) if n else 0
    rec = {"rule": name, "holdout_distinct_n": n, "holdout_hits": hits,
           "holdout_hit": (hits / n) if n else np.nan,
           "holdout_games": int(sub["game"].nunique()) if (n and "game" in sub.columns)
                            else (int(sub["game_or_event"].nunique()) if n else 0),
           "holdout_slates": int(sub["slate_date"].nunique()) if n else 0}
    if price_col and n:
        rec["holdout_price_mean"] = float(sub[price_col].mean())
        rec["holdout_edge"] = rec["holdout_hit"] - rec["holdout_price_mean"]
    else:
        rec["holdout_price_mean"] = np.nan
        rec["holdout_edge"] = np.nan
    holdout_rows.append(rec)

add_hold("raw_ticket_legs_all_settled", raw_set, "fill_price")
add_hold("distinct_legs_all_settled", hold_set, "fill_mean")
add_hold("R1_top_eq95_famlegs>=10 (not applicable: no Spread/ask)",
         hold_set.iloc[0:0], None)
add_hold("R2_teamfirst_famlegs7 (not applicable: no Spread/ask)",
         hold_set.iloc[0:0], None)
add_hold("Total_family|side=no|fill_mean>=0.90",
         hold_set[hold_set["is_total"] & (hold_set["side"] == "no") & (hold_set["fill_mean"] >= 0.90)],
         "fill_mean")
add_hold("all_settled|fill_mean>=0.90",
         hold_set[hold_set["fill_mean"] >= 0.90], "fill_mean")
add_hold("all_settled|fill_max>=0.94",
         hold_set[hold_set["fill_max"] >= 0.94], "fill_max")
add_hold("all_settled|model_prob>=0.95",
         hold_set[hold_set["model_prob"] >= 0.95], "model_prob")
holddf = pd.DataFrame(holdout_rows)
holddf.to_csv(f"{OUT}/holdout_supplemental_R2.csv", index=False)

holdout_summary = {
    "raw_rows_holdout": int(len(hold_raw)),
    "raw_settled_rows": int(len(raw_set)),
    "raw_settled_hits": int(raw_set["hit"].sum()) if len(raw_set) else 0,
    "raw_mean_fill": float(raw_set["fill_price"].mean()) if len(raw_set) else None,
    "distinct_legs_holdout": int(len(hold_d)),
    "distinct_settled_legs": int(len(hold_set)),
    "distinct_settled_hits": int(hold_set["hit"].sum()) if len(hold_set) else 0,
    "distinct_settled_hit_rate": float(hold_set["hit"].mean()) if len(hold_set) else None,
    "distinct_settled_mean_fill_mean": float(hold_set["fill_mean"].mean()) if len(hold_set) else None,
    "distinct_settled_max_fill": float(hold_set["fill_max"].max()) if len(hold_set) else None,
    "distinct_unfinalized": int(hold_d["hit"].isna().sum()),
    "settled_games": hold_set["game"].dropna().unique().tolist() if len(hold_set) else [],
    "settled_slates": sorted(hold_set["slate_date"].dropna().unique().tolist()) if len(hold_set) else [],
    "rows": holdout_rows,
    "note": ("Settled holdout rows are the same 2026-12-29 HOU-ORE game reported in R1 "
             "(13 raw settled ticket legs / 9 distinct market legs, all hit). 5 distinct "
             "2026-12-30 legs are unfinalized. One game cannot confirm any rule: "
             "holdout verdict INCONCLUSIVE."),
}
with open(f"{OUT}/holdout_summary_R2.json", "w") as fh:
    json.dump(holdout_summary, fh, indent=1, default=str)

# ============================================================================
# Candidate filter table + summary JSON
# ============================================================================
cand_rows = []
def add_cand(universe, rule, st, folds_txt, hold_n, hold_hit, hold_price, verdict,
             p_cons=None, q=None):
    cand_rows.append({
        "sport": "NCAAF", "universe": universe, "rule": rule,
        "discovery_n": int(st.get("n", 0)),
        "discovery_hits": int(st.get("hits", 0)),
        "discovery_hit": st.get("hit", np.nan),
        "discovery_price": st.get("price", np.nan),
        "discovery_edge": st.get("edge", np.nan),
        "fold_stability": folds_txt,
        "holdout_n": hold_n, "holdout_hit": hold_hit, "holdout_price": hold_price,
        "verdict": verdict, "p_cons": p_cons, "q_family": q,
    })

def krow(cell):
    m = kled[kled["cell"] == cell]
    return m.iloc[0].to_dict() if len(m) else None

def hrow(cell):
    m = hled[hled["cell"] == cell]
    return m.iloc[0].to_dict() if len(m) else None

# 1) Prior R1 top KEEP candidate, red-teamed this pass
rt_r1 = {r["candidate"]: r for _, r in rtdf.iterrows()}["R1_top_eq95_famlegs>=10"]
add_cand("kalshi85_95_NCAAF (prior R1, red-team)",
         "ask==0.95 & famlegs>=10 (all Spread side=no)",
         {"n": rt_r1["n"], "hits": rt_r1["hits"], "hit": rt_r1["hit"],
          "price": rt_r1["ask"], "edge": rt_r1["edge"]},
         "3/3 folds edge+; LODO min +3.78pp; LOGO min +4.00pp; 1 leg/game 77/78 (98.72%)",
         0, np.nan, np.nan, "NOT_CONFIRMED (fails R1 Bonferroni p_cons=0.033; no 2026 holdout)",
         0.032594, 0.084890)

# 2) New R2 Kalshi KEEP candidates
for cell, desc in [
    ("ask_exact_hi=le92|stat_family=Spread|team_pos=first|famlegs_r2=>=10",
     "ask 0.85-0.92 & Spread & team_pos=first & famlegs>=10"),
    ("ask_exact_hi=le92|stat_family=Spread|side=no|team_pos=first|famlegs_r2=>=10",
     "ask 0.85-0.92 & Spread & side=no & team_pos=first & famlegs>=10"),
    ("ask_exact_hi=eq95|stat_family=Spread|side=no|team_pos=first|famlegs_ge7_r2=>=7|line_le14_r2=le14",
     "ask==0.95 & Spread & side=no & team_pos=first & famlegs>=7 & line<=14"),
    ("ask_exact_hi=eq95|stat_family=Spread|side=no|team_pos=first|famlegs_ge7_r2=>=7",
     "ask==0.95 & Spread & side=no & team_pos=first & famlegs>=7"),
    ("ask_exact_hi=eq95|stat_family=Spread|team_pos=first|famlegs_r2=>=10",
     "ask==0.95 & Spread & side=no & team_pos=first & famlegs>=10"),
]:
    r = krow(cell)
    if r is None:
        continue
    add_cand("kalshi85_95_NCAAF", desc, r, r.get("fold_edges", ""),
             0, np.nan, np.nan, r["verdict"], r["p_cons"], r["q_bh_cons"])

# 3) New R2 Kalshi AVOID cells (top significant negative gaps)
for cell, desc in [
    ("ask_exact_hi=le92|stat_family=Total|line_is_max_r2=below",
     "ask 0.85-0.92 & Total & line below family max"),
    ("ask_exact_hi=le92|stat_family=Spread|famlegs_r2=<7|line_le14_r2=le14",
     "ask 0.85-0.92 & Spread & famlegs<7 & line<=14"),
]:
    r = krow(cell)
    if r is None:
        continue
    add_cand("kalshi85_95_NCAAF", desc, r, r.get("fold_edges", ""),
             0, np.nan, np.nan, r["verdict"], r["p_cons"], r["q_bh_cons"])

# 4) New historical context candidates
for cell, desc in [
    ("fair>=0.90|fav_ranked", "closing consensus fair>=0.90 & favourite ranked (AP poll at game week)"),
    ("fair>=0.92|fav_ranked", "closing consensus fair>=0.92 & favourite ranked"),
    ("fair>=0.92|all", "closing consensus fair>=0.92 (new threshold)"),
    ("fair>=0.95|big_spread>=17", "closing consensus fair>=0.95 & |spread|>=17"),
    ("fair>=0.90|all", "closing consensus fair>=0.90 (new threshold)"),
]:
    r = hrow(cell)
    if r is None:
        continue
    f23 = r["folds"].get("2023", {})
    f24 = r["folds"].get("2024", {})
    folds_txt = (f"2023 {f23.get('n',0)}n hit {f23.get('hit',np.nan):.3f} fair {f23.get('price',np.nan):.3f}; "
                 f"2024 {f24.get('n',0)}n hit {f24.get('hit',np.nan):.3f} fair {f24.get('price',np.nan):.3f}")
    hold_n = f24.get("n", 0)
    add_cand("closing_ml_espn_2023_2024", desc, r, folds_txt,
             hold_n, f24.get("hit", np.nan), f24.get("price", np.nan),
             r["verdict"], r["p_cons"], r["q_bh_cons"])

# 5) Prior R1 historical references (recomputed; not new variants)
for cut in (0.95, 0.97):
    sub = hg[hg["fav_prob"] >= cut]
    f23 = sub[sub["season"] == 2023]
    f24 = sub[sub["season"] == 2024]
    add_cand("closing_ml_espn_2023_2024 (prior R1)",
             f"closing consensus fair>={cut:.2f} (prior R1)",
             {"n": len(sub), "hits": int(sub["hit"].sum()), "hit": sub["hit"].mean(),
              "price": sub["fav_prob"].mean(), "edge": sub["hit"].mean() - sub["fav_prob"].mean()},
             f"2023 {len(f23)}n hit {f23['hit'].mean():.3f}; 2024 {len(f24)}n hit {f24['hit'].mean():.3f}",
             len(f24), float(f24["hit"].mean()) if len(f24) else np.nan,
             float(f24["fav_prob"].mean()) if len(f24) else np.nan,
             "CONFIRMED_TEMPORAL_2024_HIT_ONLY (prior R1; edge not significant)",
             np.nan, np.nan)

# 6) Export validation / holdout reference
for _, r in eled.iterrows():
    if r["cell"] in ("total_family|fill_mean>=0.90", "fill_mean>=0.93", "fill_mean>=0.94"):
        add_cand("real_ticket_export_NCAAF_fill", r["cell"], r,
                 "n/a (4 pre-holdout dates)",
                 0, np.nan, np.nan, r["verdict"], r["p_cons"], r["q_bh_cons"])
# holdout reference row scored once on the single settled holdout game
add_cand("real_ticket_export_NCAAF_fill (holdout ref)",
         "Total family & side=no & fill_mean>=0.90",
         {"n": 23, "hits": 21, "hit": 21/23, "price": 0.920870, "edge": 21/23 - 0.920870},
         "n/a (pre-holdout dates 2026-11-03..12-26)",
         3, 1.0, 0.921111,
         "INCONCLUSIVE (holdout = 1 game HOU-ORE, 3/3 distinct legs; same rows reported in R1)",
         np.nan, np.nan)

canddf = pd.DataFrame(cand_rows)
canddf.to_csv(f"{OUT}/candidate_filters_R2.csv", index=False)

# per-slate summaries
def inv_stats(df, col):
    x = df[col].astype(float)
    return {"mean_per_slate": float(x.mean()), "median": float(x.median()),
            "max": int(x.max()), "slates_gt0": int((x > 0).sum()), "n_slates": int(len(x))}

ps_summary = {col: inv_stats(psdf, col) for col in [
    "legs", "games", "ask_ge_0.94", "ask_eq_0.95",
    "r1_eq95_famlegs10_n", "r2_teamfirst_famlegs7_n",
    "r2_teamfirst_famlegs7_line14_n", "r2_teamfirst_famlegs10_n",
    "r2_le92_spread_teamfirst_famlegs10_n"]}
ps_summary["r2_teamfirst_famlegs7_hits_total"] = int(psdf["r2_teamfirst_famlegs7_hits"].sum())
ps_summary["r2_teamfirst_famlegs7_n_total"] = int(psdf["r2_teamfirst_famlegs7_n"].sum())
ps_summary["r2_teamfirst_famlegs7_line14_n_total"] = int(psdf["r2_teamfirst_famlegs7_line14_n"].sum())
ps_summary["r2_teamfirst_famlegs7_line14_hits_total"] = int(psdf["r2_teamfirst_famlegs7_line14_hits"].sum())

h_inv_summary = {}
for label, sub in hinv.groupby("rule"):
    cnt = sub["games"].astype(float)
    h_inv_summary[label] = {
        "games_total": int(cnt.sum()), "active_slates": int(len(cnt)),
        "mean_per_active_slate": float(cnt.mean()), "median": float(cnt.median()),
        "max": int(cnt.max()), "wins": int(sub["wins"].sum()),
        "hit": float(sub["wins"].sum() / cnt.sum()) if cnt.sum() else None,
        "price": float((sub["price"] * sub["games"]).sum() / cnt.sum()) if cnt.sum() else None,
        "season_2023_games": int(sub[sub["season"] == 2023]["games"].sum()),
        "season_2024_games": int(sub[sub["season"] == 2024]["games"].sum()),
    }

summary = {
    "study": "GB200-034-R2 NCAAF B_nearlocks refill pass 2",
    "research_only": True,
    "created_pt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "kalshi_universe": {
        "n": int(len(cf)), "dates": int(cf["date"].nunique()),
        "games": int(cf["gamecode"].nunique()),
        "date_min": str(cf["date"].min()), "date_max": str(cf["date"].max()),
        "rows_ask_ge_0_97_observed": int((cf["ask"] >= 0.97).sum()),
        "holdout_rows_ge_2026_12_28": int(len(hold_a)),
        "overall_hit": float(cf["hit"].mean()), "overall_ask": float(cf["ask"].mean()),
        "overall_edge": float(cf["hit"].mean() - cf["ask"].mean()),
        "team_pos_counts": cf["team_pos"].value_counts().to_dict(),
    },
    "historical_universe": {
        "games": int(len(hg)), "by_season": hg["season"].value_counts().to_dict(),
        "fair_ge_0_95": int((hg["fav_prob"] >= 0.95).sum()),
        "fair_ge_0_97": int((hg["fav_prob"] >= 0.97).sum()),
        "max_fair": float(hg["fav_prob"].max()),
    },
    "export_universe": {
        "raw_rows": int(len(ec)), "distinct_legs": int(len(exd)),
        "preholdout_distinct": int(len(ex_pre_all)),
        "preholdout_settled": int(len(ex_pre_set)),
        "preholdout_fill_legs": int(ex_pre_all["fill_mean"].notna().sum()),
        "preholdout_modelprob_legs": int(ex_pre_all["model_prob"].notna().sum()),
        "dates_min": str(exd["slate_date"].min()), "dates_max": str(exd["slate_date"].max()),
    },
    "prior_variants": {
        "gb200_033": 336, "gb200_033_r1": 804, "gb200_034_firstpass": 436,
        "gb200_034_r1_kalshi": 349, "gb200_034_r1_real": 29,
        "gb200_034_hist": 4,
        "prior_p_values_collected": int(len(prior_ps)),
        "prior_counts": prior_counts,
    },
    "new_variant_counts": {
        "kalshi_new": int(m_k_new), "historical_new": int(m_h_new),
        "export_validation": int(m_e_new), "total_new": int(m_all_new),
        "kalshi_skipped_small": int(kskip_small), "kalshi_skipped_dup": int(kskip_dup),
        "kalshi_skipped_prior": int(kskip_prior),
        "historical_skipped_small": int(hskip_small), "historical_skipped_prior": int(hskip_prior),
        "historical_skipped_dup": int(hskip_dup),
        "export_skipped_small": int(esk_small),
    },
    "multiplicity": {
        "bh_q": BH_Q, "bonferroni_alpha": ALPHA_BONF,
        "kalshi_bh_cons_pass": int(kled["bh_pass_cons"].sum()) if len(kled) else 0,
        "kalshi_bonf_cons_pass": int(kled["bonf_pass_cons"].sum()) if len(kled) else 0,
        "kalshi_fold_ok": int(kled["fold_ok"].sum()) if len(kled) else 0,
        "kalshi_discovery_pass": int(kled["discovery_pass"].sum()) if len(kled) else 0,
        "kalshi_discovery_keep": int((kled["discovery_pass"] & (kled["tier"] == "KEEP")).sum()) if len(kled) else 0,
        "historical_bh_cons_pass": int(hled["bh_pass_cons"].sum()) if len(hled) else 0,
        "historical_bonf_cons_pass": int(hled["bonf_pass_cons"].sum()) if len(hled) else 0,
        "historical_discovery_pass": int(hled["discovery_pass"].sum()) if len(hled) else 0,
        "historical_confirmed_temporal": int(hled["verdict"].str.startswith("CONFIRMED").sum()) if len(hled) else 0,
        "export_bh_cons_pass": int(eled["bh_pass_cons"].sum()) if len(eled) else 0,
        "global_new_variants": int(m_all_new),
        "global_bh_pass": int(allnew["bh_pass_global"].sum()) if m_all_new else 0,
        "global_bonf_pass": int(allnew["bonf_pass_global"].sum()) if m_all_new else 0,
        "combined_with_prior_sensitivity": global_sens,
    },
    "verdicts_kalshi": kled["verdict"].value_counts().to_dict() if len(kled) else {},
    "verdicts_historical": hled["verdict"].value_counts().to_dict() if len(hled) else {},
    "verdicts_export": eled["verdict"].value_counts().to_dict() if len(eled) else {},
    "redteam": rtdf.to_dict(orient="records"),
    "redteam_diagnostics": dec,
    "reference_segments": segs,
    "top_kalshi_new": kled.head(15).to_dict(orient="records") if len(kled) else [],
    "top_historical_new": hled.head(15).to_dict(orient="records") if len(hled) else [],
    "top_export_new": eled.head(10).to_dict(orient="records") if len(eled) else [],
    "per_slate_kalshi_summary": ps_summary,
    "per_slate_historical_summary": h_inv_summary,
    "holdout": holdout_summary,
    "candidate_filters": cand_rows,
}
with open(f"{OUT}/summary_034R2.json", "w") as fh:
    json.dump(summary, fh, indent=1, default=str)

print("\nNEW variant counts:", summary["new_variant_counts"])
print("MULTIPLICITY:", summary["multiplicity"])
print("\nPer-slate Kalshi summary:")
print(json.dumps(ps_summary, indent=1, default=str))
print("\nPer-slate historical summary:")
print(json.dumps(h_inv_summary, indent=1, default=str))
print("\nHoldout summary:")
print(json.dumps(holdout_summary, indent=1, default=str))
print("\nCandidate filters:")
print(canddf.to_string(index=False))
print("\nDONE")
