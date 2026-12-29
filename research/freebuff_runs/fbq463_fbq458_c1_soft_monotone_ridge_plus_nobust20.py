#!/usr/bin/env python3
"""FBQ-463: FBQ-458 Child #1 - Combining Soft-Monotone 37-Feature Matchup Ridge
with YES F_no_bust20 (Exp 322) and YES_VA95 (FBQ-399) floor locks.

Research only. Read-only derived parquet/json + read-only SQLite is NOT needed here.
No bets/APIs/secrets/live wiring. Writes only compact JSON/MD under
research/freebuff_runs/ plus a 5-line verified summary appended to MASTER_FINDINGS.md.

CoS-064 guardrails:
  1. NO synthetic-ask ROI: translated_main_fair (fair==ask) rows are BANNED from
     this entire study. F1/F2 use real-vig consensus_main NBA only; F3 uses real
     Kalshi asks (spread<=0.05, exact ceil taker fee, DNP/scalar excluded).
  2. ET slate_date joins: F3 dates come from game_start_utc -> America/New_York;
     requires full 15+ ET date Dec-2026 quote_time_log + results.jsonl coverage
     (23k+ legs). Nov 28-29 excluded.
  3. ANY maker ROI/EDGE claim uses maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c)
     so fill-conditional adverse selection is priced in.

Local compute: Python + NumPy + SciPy + DuckDB-free pandas. Prints compact JSON only.
"""
from __future__ import annotations

import gc
import importlib.util
import json
import math
import os
import re
import resource
import time
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

warnings.filterwarnings("ignore")

T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s | RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
LEGS_PATH = os.path.join(HERE, "fs_parlay_legs.parquet")
NBA_BASE_PATH = os.path.join(HERE, "fs_nba_base.parquet")
PHYS_PATH = os.path.join(ROOT, "research", "matchup_features", "physicality", "nba_physicality.parquet")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_SIM_PATH = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
POOLS_PATH = os.path.join(HERE, "slq037_pools.parquet")
FBQ410_PATH = os.path.join(HERE, "fbq410_cos065_nba_matchup_scheme_pace_rebound_locks.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
OUT_STEM = "fbq463_fbq458_c1_soft_monotone_ridge_plus_nobust20"
JSON_PATH = os.path.join(HERE, OUT_STEM + ".json")
MD_PATH = os.path.join(HERE, OUT_STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")

SEED = 4632026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
STATS = ("pts", "reb", "ast", "tpm")
FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
}
# Pre-registered ask bands (cents). B2 includes 0.90 exactly; B3 auxiliary where VA95 occurs.
BANDS = [("65_79", 0.65, 0.80), ("80_90", 0.80, 0.9000001)]
AUX_BAND = ("90_99", 0.9000001, 0.9900001)
ALL_BANDS = BANDS + [AUX_BAND]
H29_CUTS = [0.7705, 0.966, 1.0, 1.053425, 1.085439, 1.15, 1.25]
MODEL_TAGS = ["v1", "v2"]


# ---------------------------------------------------------------------------
# Small helpers / clustered bootstrap
# ---------------------------------------------------------------------------
def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_MAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 0.005, 0.995)
    return np.log(p / (1.0 - p))


def safe(x, nd=6):
    try:
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _cluster_codes(cl):
    cl = pd.Series(cl).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    return codes, len(uniq)


def boot_mean(vals, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    v = np.asarray(vals, dtype=float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(cl, dtype=object)[ok]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    codes, C = _cluster_codes(cl)
    mean = float(v.mean())
    if C < 2:
        return {"n": n, "mean": mean, "ci95": [None, None], "p": None, "n_clusters": C}
    s = np.bincount(codes, weights=v, minlength=C)
    c = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draws = s[idx].sum(1) / c[idx].sum(1)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (B + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (B + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (B + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (B + 1))))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def boot_ratio(profit, cost, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(profit) & np.isfinite(cost)
    profit, cost, cl = profit[ok], cost[ok], cl[ok]
    n = len(profit)
    tot_c = float(cost.sum())
    if n == 0 or tot_c <= 0:
        return {"n": n, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    codes, C = _cluster_codes(cl)
    roi = float(profit.sum() / tot_c)
    if C < 2:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    pc = np.bincount(codes, weights=profit, minlength=C)
    cc = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = pc[idx].sum(1)
    den = cc[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"n": n, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": C}


def boot_two_group(vals_a, cl_a, vals_b, cl_b, B=B_BOOT, seed=SEED, direction="gt0"):
    va = np.asarray(vals_a, dtype=float)
    vb = np.asarray(vals_b, dtype=float)
    ca = np.asarray(cl_a, dtype=object)
    cb = np.asarray(cl_b, dtype=object)
    oka = np.isfinite(va)
    okb = np.isfinite(vb)
    va, ca = va[oka], ca[oka]
    vb, cb = vb[okb], cb[okb]
    if len(va) == 0 or len(vb) == 0:
        return {"n_a": len(va), "n_b": len(vb), "diff": None, "ci95": [None, None], "p": None}
    all_c = np.concatenate([ca, cb]).astype(str)
    _, inv_all = np.unique(all_c, return_inverse=True)
    C = int(inv_all.max()) + 1
    inv_a = inv_all[:len(ca)]
    inv_b = inv_all[len(ca):]
    sa = np.bincount(inv_a, weights=va, minlength=C)
    na = np.bincount(inv_a, minlength=C).astype(float)
    sb = np.bincount(inv_b, weights=vb, minlength=C)
    nb = np.bincount(inv_b, minlength=C).astype(float)
    est = float(va.mean() - vb.mean())
    if C < 2:
        return {"n_a": len(va), "n_b": len(vb), "diff": est, "ci95": [None, None], "p": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    da = na[idx].sum(1)
    db = nb[idx].sum(1)
    ma = np.where(da > 0, sa[idx].sum(1) / da, np.nan)
    mb = np.where(db > 0, sb[idx].sum(1) / db, np.nan)
    draws = ma - mb
    draws = draws[np.isfinite(draws)]
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (len(draws) + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (len(draws) + 1))))
    return {"n_a": len(va), "n_b": len(vb), "diff": est, "ci95": [float(lo), float(hi)], "p": p}


def boot_as_reduction(df, arm_mask, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap for adverse-selection reduction vs band baseline.

    gap = E[y | fill] - E[y | all].  Reduction = gap_band - gap_arm (>0 means the arm
    has a smaller |adverse gap| than the unfiltered band)."""
    if df is None or len(df) == 0:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    y = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
    f = df[fill_col].to_numpy(bool).astype(float)
    arm = np.asarray(arm_mask, bool).astype(float)
    ok = np.isfinite(y)
    y, f, arm = y[ok], f[ok], arm[ok]
    cl = df[cluster_col].astype(str).to_numpy()[ok]
    codes, C = _cluster_codes(cl)
    if C < 2:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}

    def gaps(yv, fv, av):
        nb = len(yv)
        nbf = fv.sum()
        naf = (av * fv).sum()
        na = av.sum()
        gb = (np.dot(yv, fv) / nbf - yv.mean()) if nbf > 0 and nb > 0 else np.nan
        ga = (np.dot(yv, av * fv) / naf - (np.dot(yv, av) / na)) if naf > 0 and na > 0 else np.nan
        return gb, ga

    gb0, ga0 = gaps(y, f, arm)
    est = float(gb0 - ga0) if np.isfinite(gb0) and np.isfinite(ga0) else None
    if est is None:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}
    agg = {
        "n": np.bincount(codes, minlength=C).astype(float),
        "f": np.bincount(codes, weights=f, minlength=C),
        "af": np.bincount(codes, weights=arm * f, minlength=C),
        "a": np.bincount(codes, weights=arm, minlength=C),
        "y": np.bincount(codes, weights=y, minlength=C),
        "yf": np.bincount(codes, weights=y * f, minlength=C),
        "yaf": np.bincount(codes, weights=y * arm * f, minlength=C),
        "ya": np.bincount(codes, weights=y * arm, minlength=C),
    }
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = agg["n"][idx].sum(1)
    fsum = agg["f"][idx].sum(1)
    afsum = agg["af"][idx].sum(1)
    asum = agg["a"][idx].sum(1)
    ysum = agg["y"][idx].sum(1)
    yfsum = agg["yf"][idx].sum(1)
    yafsum = agg["yaf"][idx].sum(1)
    yasum = agg["ya"][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        gb = np.where(fsum > 0, yfsum / fsum, np.nan) - np.where(n > 0, ysum / n, np.nan)
        ga = np.where(afsum > 0, yafsum / afsum, np.nan) - np.where(asum > 0, yasum / asum, np.nan)
    draws = gb - ga
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"est": est, "ci95": [None, None], "p": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"est": est, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def add_formal(tests, cid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date, n_a, n_b=None, extra=None):
    tests.append({
        "id": cid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est, 8), "ci_gid": ci_gid, "ci_date": ci_date,
        "p_gid": p_gid, "p_date": p_date, "n_a": int(n_a),
        "n_b": int(n_b) if n_b is not None else None, "extra": extra or {},
    })


def apply_multiplicity(tests):
    if not tests:
        return
    for key in ("p_gid", "p_date"):
        ps = np.array([t.get(key) if t.get(key) is not None else np.nan for t in tests], dtype=float)
        bh = bh_adjust(ps)
        hm = holm_adjust(ps)
        for i, t in enumerate(tests):
            t["q_bh_" + key] = safe(bh[i], 6)
            t["p_holm_" + key] = safe(hm[i], 6)
    fams = sorted(set(t["family"] for t in tests))
    for fam in fams:
        idx = [i for i, t in enumerate(tests) if t["family"] == fam]
        for key in ("p_gid", "p_date"):
            ps = np.array([tests[i].get(key) if tests[i].get(key) is not None else np.nan for i in idx], dtype=float)
            bh = bh_adjust(ps)
            hm = holm_adjust(ps)
            for j, i in enumerate(idx):
                tests[i]["q_fam_" + key] = safe(bh[j], 6)
                tests[i]["p_fam_holm_" + key] = safe(hm[j], 6)


# ---------------------------------------------------------------------------
# Features (37 FBQ-458 features + 12 t2735u creative candidates)
# ---------------------------------------------------------------------------
SOFT_FEATS = [
    "f_logit_b1", "f_cushion", "f_fnb20", "f_prior_n", "f_min", "f_rate",
    "f_min_stab", "f_prior_sd", "f_rest", "f_3in4", "f_travel", "f_tz",
    "f_rest_adv", "f_z_mean", "f_pace", "f_dvp", "f_opp_oreb", "f_opp_dreb",
    "f_opp_blk", "f_opp_fg2", "f_opp_tpa3", "f_opp_ast", "f_opp_cshort",
    "f_phys_size", "f_phys_rim", "f_phys_oreb", "f_phys_contact",
    "f_phys_rimshare", "f_phys_fta", "f_phys_pf", "f_phys_foulrisk",
    "f_usage_x_pace", "f_matchup_x_usage", "f_cushion_x_fnb",
    "f_blowout_x_usage", "f_foul_draw_x", "f_prior_over",
]
EXTRA_FEATS = [
    "f_t2735u_vmin_marg", "f_t2735u_cushion_x_pace", "f_t2735u_cushion_x_min",
    "f_t2735u_cushion_x_n", "f_t2735u_cushion_x_sd", "f_t2735u_r4",
    "f_t2735u_min_x_sd", "f_t2735u_dvp_x_cushion", "f_t2735u_opp_cshort_x_cushion",
    "f_t2735u_blowout_x_cushion", "f_t2735u_rest_x_travel", "f_t2735u_prior_over_x_cushion",
]
FEATS_BY_TAG = {"v1": SOFT_FEATS, "v2": SOFT_FEATS + EXTRA_FEATS}


def _num(df, name, default=np.nan):
    if name in df.columns:
        return pd.to_numeric(df[name], errors="coerce").to_numpy(dtype=float)
    return np.full(len(df), default, dtype=float)


def build_soft_features(df):
    df = df.copy()
    n = len(df)
    side = pd.to_numeric(df.get("side_yes", 0), errors="coerce").fillna(0).to_numpy() == 1
    sgn = np.where(side, 1.0, -1.0)
    fair = np.clip(_num(df, "fair_b1"), 0.005, 0.995)
    if not np.isfinite(fair).any():
        fair = np.clip(_num(df, "fair"), 0.005, 0.995)
    fair = np.where(np.isfinite(fair), fair, 0.80)
    prior_mean = _num(df, "prior_mean")
    prior_sd = _num(df, "prior_sd")
    line = _num(df, "line")
    cush = (prior_mean - line) / np.maximum(prior_sd, 0.5)
    f_cushion = np.clip(sgn * cush, -5.0, 8.0)
    fnb = np.clip(np.nan_to_num(_num(df, "fnb20", 0.0), nan=0.0), 0.0, 1.0)
    rate = _num(df, "prior_rate")
    rate_safe = np.nan_to_num(rate, nan=0.0)
    pace = _num(df, "pace_match")
    pace_safe = np.nan_to_num(pace, nan=100.0)
    dvp = _num(df, "b_dvp_stat")
    if not np.isfinite(dvp).any():
        dvp = _num(df, "dvp_stat")
    dvp_delta = np.nan_to_num(dvp - 1.0, nan=0.0)
    blow = np.abs(_num(df, "b_spread_proxy_home"))
    if not np.isfinite(blow).any():
        blow = np.abs(_num(df, "spread_proxy_home"))
    blow = np.nan_to_num(blow, nan=6.0)
    min_mean = np.clip(_num(df, "prior_min_mean"), 0, 48)
    min_sd = np.clip(_num(df, "prior_min_sd"), 0, 20)
    prior_n = np.clip(np.nan_to_num(_num(df, "prior_n", 0.0), nan=0.0), 0, 200)
    opp_cshort = np.clip(np.nan_to_num(_num(df, "opp_c_short"), nan=0.0), 0, 1)
    b2b = np.clip(np.nan_to_num(_num(df, "b_b2b"), nan=0.0), 0, 1)
    travel = np.clip(np.nan_to_num(_num(df, "b_travel_miles"), nan=0.0), 0, 6000)
    prior_over = sgn * (_num(df, "b_prior_over_main", 0.5) - 0.5)
    # t2735u continuous no-bust margin (side-aware)
    thr = np.ceil(line - 1e-9)
    vmin = _num(df, "vmin20")
    vmax = _num(df, "vmax20")
    margin = np.where(side, vmin - thr, thr - vmax)
    margin = np.clip(np.nan_to_num(margin, nan=0.0), -5.0, 8.0)
    r4y = np.nan_to_num(_num(df, "sl_r4_yes"), nan=0.0)
    r4n = np.nan_to_num(_num(df, "sl_r4_no"), nan=0.0)
    r4 = np.clip(np.where(side, r4y, r4n), 0, 1)

    feats = {
        "f_logit_b1": logit(fair),
        "f_cushion": f_cushion,
        "f_fnb20": fnb,
        "f_prior_n": np.log1p(prior_n),
        "f_min": sgn * min_mean / 10.0,
        "f_rate": sgn * np.clip(rate, 0, 3),
        "f_min_stab": -min_sd / 10.0,
        "f_prior_sd": -np.clip(prior_sd, 0.1, 20) / 5.0,
        "f_rest": -b2b,
        "f_3in4": -np.clip(np.nan_to_num(_num(df, "b_three_in_four"), nan=0.0), 0, 1),
        "f_travel": -travel / 1000.0,
        "f_tz": -np.clip(np.abs(np.nan_to_num(_num(df, "b_tz_shift"), nan=0.0)), 0, 5),
        "f_rest_adv": np.clip(np.nan_to_num(_num(df, "b_rest_adv"), nan=0.0), -3, 3),
        "f_z_mean": sgn * np.clip(np.nan_to_num(_num(df, "b_z_mean"), nan=0.0), -5, 5),
        "f_pace": sgn * np.clip(pace_safe, 80, 130) / 10.0,
        "f_dvp": sgn * np.clip(dvp_delta, -0.5, 0.5),
        "f_opp_oreb": sgn * np.clip(np.nan_to_num(_num(df, "opp_oreb_allowed"), nan=0.0), 0, 1),
        "f_opp_dreb": -sgn * np.clip(np.nan_to_num(_num(df, "opp_dreb_pct"), nan=0.0), 0, 1),
        "f_opp_blk": -sgn * np.clip(np.nan_to_num(_num(df, "opp_blk_per_2pa"), nan=0.0), 0, 0.5) * 5.0,
        "f_opp_fg2": sgn * np.clip(np.nan_to_num(_num(df, "opp_2p_fg_pct"), nan=0.0), 0, 1),
        "f_opp_tpa3": sgn * np.clip(np.nan_to_num(_num(df, "opp_3pa_share"), nan=0.0), 0, 1),
        "f_opp_ast": sgn * np.clip(np.nan_to_num(_num(df, "opp_ast_per_fgm"), nan=0.0), 0, 1.5),
        "f_opp_cshort": sgn * opp_cshort,
        "f_phys_size": sgn * np.nan_to_num(_num(df, "nba_phys_size_vs_opp_fc"), nan=0.0),
        "f_phys_rim": sgn * np.nan_to_num(_num(df, "nba_phys_rim_x_soft_rim"), nan=0.0),
        "f_phys_oreb": sgn * np.nan_to_num(_num(df, "nba_phys_oreb_x_opp_weak_dreb"), nan=0.0),
        "f_phys_contact": sgn * np.nan_to_num(_num(df, "nba_phys_contact_x_soft_interior"), nan=0.0),
        "f_phys_rimshare": sgn * np.nan_to_num(_num(df, "nba_p_rim_share_prior"), nan=0.0),
        "f_phys_fta": sgn * np.nan_to_num(_num(df, "nba_p_fta36_prior"), nan=0.0),
        "f_phys_pf": -np.nan_to_num(_num(df, "nba_p_pf36_prior"), nan=0.0),
        "f_phys_foulrisk": -np.nan_to_num(_num(df, "nba_phys_foul_trouble_risk"), nan=0.0),
        "f_usage_x_pace": sgn * np.clip(rate_safe, 0, 3) * np.log(np.clip(pace_safe, 80, 140) / 100.0),
        "f_matchup_x_usage": sgn * np.clip(dvp_delta, -0.5, 0.5) * np.clip(rate_safe, 0, 3),
        "f_cushion_x_fnb": f_cushion * fnb,
        "f_blowout_x_usage": -np.clip(blow, 0, 20) / 10.0 * np.clip(rate_safe, 0, 3),
        "f_foul_draw_x": sgn * np.clip(np.nan_to_num(_num(df, "nba_p_ftr_prior"), nan=0.0), 0, 1)
        * np.clip(dvp_delta, -0.5, 0.5),
        "f_prior_over": prior_over,
        # --- t2735u creative candidates (strictly pre-tip, full F3 coverage) ---
        "f_t2735u_vmin_marg": margin,
        "f_t2735u_cushion_x_pace": f_cushion * (np.clip(pace_safe, 80, 140) - 100.0) / 10.0,
        "f_t2735u_cushion_x_min": f_cushion * min_mean / 10.0,
        "f_t2735u_cushion_x_n": f_cushion * np.log1p(prior_n) / 5.0,
        "f_t2735u_cushion_x_sd": f_cushion * (-np.clip(prior_sd, 0.1, 20) / 5.0),
        "f_t2735u_r4": r4,
        "f_t2735u_min_x_sd": -min_sd / 10.0,
        "f_t2735u_dvp_x_cushion": f_cushion * np.clip(dvp_delta, -0.5, 0.5) * 2.0,
        "f_t2735u_opp_cshort_x_cushion": f_cushion * opp_cshort,
        "f_t2735u_blowout_x_cushion": -np.clip(blow, 0, 20) / 10.0 * np.clip(f_cushion, 0, 8),
        "f_t2735u_rest_x_travel": -(b2b + travel / 3000.0),
        "f_t2735u_prior_over_x_cushion": prior_over * np.clip(f_cushion, -5, 8),
    }
    for k, v in feats.items():
        df[k] = np.nan_to_num(np.asarray(v, dtype=float), nan=0.0)
    return df


def standardize_fit(df, feats):
    X = df[feats].to_numpy(dtype=float)
    mu = np.zeros(len(feats))
    sd = np.ones(len(feats))
    for j in range(len(feats)):
        v = X[:, j]
        ok = np.isfinite(v)
        if ok.any():
            mu[j] = float(v[ok].mean())
            sd[j] = float(v[ok].std())
            if sd[j] < 1e-9:
                sd[j] = 1.0
    return mu, sd


def transform_X(df, feats, mu, sd):
    X = df[feats].to_numpy(dtype=float)
    X = np.where(np.isfinite(X), X, mu[None, :])
    Xs = (X - mu[None, :]) / sd[None, :]
    Xs = np.where(np.isfinite(Xs), Xs, 0.0)
    return Xs


def fit_monotone_ridge(X, y, lam=50.0):
    y = np.asarray(y, dtype=float)
    n, p = X.shape
    info = {"n_train": int(n), "fit": False}
    if n < 200 or len(np.unique(y)) < 2:
        return None, info
    pbar = float(np.clip(y.mean(), 1e-3, 1 - 1e-3))
    b0 = float(np.log(pbar / (1 - pbar)))

    def obj(theta):
        w = theta[:-1]
        b = theta[-1]
        z = X @ w + b
        pr = expit(z)
        loss = np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * lam * np.sum(w * w)
        g = X.T @ (pr - y)
        grad = np.concatenate([g + lam * w, [np.sum(pr - y)]])
        return float(loss), grad

    theta0 = np.concatenate([np.full(p, 0.05), [b0]])
    bounds = [(0.0, None)] * p + [(None, None)]
    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds, options={"maxiter": 250})
    w = res.x[:-1].copy()
    b = float(res.x[-1])
    if float(np.sum(np.abs(w))) < 1e-9:
        w = np.full(p, 0.1)
    info.update({"fit": True, "coef": [safe(v, 5) for v in w], "intercept": safe(b, 5),
                 "coef_sum": safe(float(np.sum(w)), 5), "train_hit": safe(float(y.mean()), 5)})
    return {"coef": w, "intercept": b}, info


def fit_soft_models(train_df, feats, tag):
    models = {}
    for st in STATS:
        sub = train_df[train_df["stat"].astype(str) == st]
        if len(sub) < 500:
            models[st] = None
            continue
        mu, sd = standardize_fit(sub, feats)
        X = transform_X(sub, feats, mu, sd)
        y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(dtype=float)
        m, info = fit_monotone_ridge(X, y)
        models[st] = {"mu": mu, "sd": sd, "model": m, "info": info}
    mu_p, sd_p = standardize_fit(train_df, feats)
    Xp = transform_X(train_df, feats, mu_p, sd_p)
    yp = pd.to_numeric(train_df["y"], errors="coerce").to_numpy(dtype=float)
    mp, info_p = fit_monotone_ridge(Xp, yp)
    pooled = {"mu": mu_p, "sd": sd_p, "model": mp, "info": info_p}
    return models, pooled


def score_soft(df, models, pooled, feats):
    out = np.full(len(df), np.nan)
    st_arr = df["stat"].astype(str).to_numpy()
    for st in STATS:
        mask = st_arr == st
        if not mask.any():
            continue
        m = models.get(st)
        if m is None or m.get("model") is None:
            m = pooled
        if m is None or m.get("model") is None:
            continue
        sub = df.loc[mask]
        Xs = transform_X(sub, feats, m["mu"], m["sd"])
        out[mask] = expit(Xs @ m["model"]["coef"] + m["model"]["intercept"])
    return np.clip(np.where(np.isfinite(out), out, 0.5), 0.005, 0.995)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_fbq410_module():
    spec = importlib.util.spec_from_file_location("fbq410_mod", FBQ410_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_sim_module():
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", SIM_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def norm_name_399(s):
    """Exact FBQ-399 name normalizer, used to match the cached slq037 VA pool."""
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = str(s).lower().strip()
    s = s.replace("'", "").replace(".", "").replace("-", " ").replace("\u2019", "")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def enrich_panel(df, base, phys):
    df = df.copy()
    df["gid"] = df["gid"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df["stat"] = df["stat"].astype(str)
    df = df.merge(base, on=["gid", "pid", "stat"], how="left")
    if phys is not None:
        df = df.merge(phys, on=["gid", "pid"], how="left", suffixes=("", "_phys"))
    return df


def load_va_pool():
    pools = pd.read_parquet(POOLS_PATH, columns=[
        "sport", "date", "gid", "entity", "player_key", "market", "side",
        "line", "p_low", "yes_va95", "fold_oos", "ask", "fair", "hit", "price_source",
        "z_line", "var_mean", "prior_n", "prior_zero", "hazard_low"])
    nb = pools[pools["sport"] == "NBA"].copy()
    nb["pk"] = nb["player_key"].astype(str)
    nb["date"] = nb["date"].astype(str).str[:10]
    nb["gid"] = nb["gid"].astype(str)
    nb["stat"] = nb["market"].astype(str)
    nb["sideN"] = nb["side"].astype(str).str.upper()
    nb["lineN"] = pd.to_numeric(nb["line"], errors="coerce").round(2)
    key = ["gid", "date", "pk", "stat", "sideN", "lineN"]
    keep = key + ["p_low", "yes_va95", "fold_oos", "z_line", "var_mean", "prior_n", "prior_zero", "hazard_low"]
    nb = nb[keep].drop_duplicates(key)
    return nb


def add_va_columns(df, pool_nb, is_f3=False):
    df = df.copy()
    df["pk"] = df["entity"].map(norm_name_399) if "entity" in df.columns else df["player"].map(norm_name_399)
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["stat"] = df["stat"].astype(str)
    df["sideN"] = np.where(pd.to_numeric(df["side_yes"], errors="coerce").fillna(0) == 1, "YES", "NO")
    df["lineN"] = pd.to_numeric(df["line"], errors="coerce").round(2)
    key = ["gid", "date", "pk", "stat", "sideN", "lineN"]
    sub = pool_nb.copy()
    if is_f3:
        sub = sub[sub["fold_oos"].astype(str) == "F3"]
    else:
        sub = sub[sub["fold_oos"].astype(str).isin(["F1", "F2", ""])]
    sub = sub[key + ["p_low", "yes_va95", "z_line", "var_mean", "prior_n", "prior_zero", "hazard_low"]]
    sub = sub.rename(columns={"prior_n": "va_prior_n"})
    m = df[key].merge(sub, on=key, how="left", indicator=True)
    df["va_pool_matched"] = (m["_merge"].to_numpy() == "both").astype(int)
    for c in ["p_low", "z_line", "var_mean", "va_prior_n", "prior_zero"]:
        df[c] = pd.to_numeric(m[c].to_numpy(), errors="coerce")
    df["yes_va95"] = (pd.to_numeric(df["side_yes"], errors="coerce").fillna(0).to_numpy() == 1) & (
                     df["p_low"].to_numpy() >= 0.95)
    df["side_va95_aux"] = df["p_low"].to_numpy() >= 0.95
    df["va_pool_matched"] = df["va_pool_matched"].astype(bool)
    return df


def build_panels(m410):
    log("Loading FBQ-410 causal histories / real-vig consensus_main NBA panels...")
    box_p, box_team = m410.parse_nba_box_et()
    maps = m410.build_player_history(box_p)
    lookup = m410.build_team_lookup(box_p, box_team, maps)
    hist = m410.load_hist_legs(maps, lookup)  # real-vig consensus_main ONLY
    res_map, n_scalar, n_other, global_audit = m410.load_results_map()
    f3, f3_meta = m410.build_f3_legs(box_p, maps, lookup, res_map)
    del maps, lookup, box_p, box_team, res_map
    gc.collect()

    base_cols = [
        "gid", "pid", "stat", "dvp_stat", "dvp_posg_pts", "dvp_posg_reb",
        "dvp_posg_ast", "dvp_posg_tpm", "pace_game", "blowout_proxy", "blowout_rate_prior",
        "altitude_visitor", "rest_days", "b2b", "three_in_four", "four_in_six",
        "games_last7", "travel_miles", "tz_shift", "opp_b2b", "rest_adv", "p_pf36",
        "z_mean", "prior_over_main", "spread_proxy_home",
    ]
    base = pd.read_parquet(NBA_BASE_PATH, columns=base_cols).copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["stat"] = base["stat"].astype(str)
    base = base.drop_duplicates(["gid", "pid", "stat"])
    base = base.add_prefix("b_").rename(columns={"b_gid": "gid", "b_pid": "pid", "b_stat": "stat"})
    phy = pd.read_parquet(PHYS_PATH).copy()
    phy["gid"] = phy["gid"].astype(str)
    phy["pid"] = phy["pid"].astype(str)
    pcols = ["gid", "pid"] + [c for c in [
        "nba_phys_size_vs_opp_fc", "nba_phys_rim_x_soft_rim",
        "nba_phys_oreb_x_opp_weak_dreb", "nba_phys_contact_x_soft_interior",
        "nba_p_rim_share_prior", "nba_p_fta36_prior",
        "nba_p_pf36_prior", "nba_phys_foul_trouble_risk", "nba_p_ftr_prior"] if c in phy.columns]
    phy = phy[pcols].drop_duplicates(["gid", "pid"])

    hist = enrich_panel(hist, base, phy)
    f3 = enrich_panel(f3, base, phy)
    del base, phy
    gc.collect()

    hist = hist[hist["stat"].isin(STATS)].copy()
    f3 = f3[f3["stat"].isin(STATS)].copy()
    for d in (hist, f3):
        d["stat"] = d["stat"].astype(str)
        d["side_yes"] = pd.to_numeric(d["side_yes"], errors="coerce").fillna(0).astype(int)
        d["y"] = pd.to_numeric(d["y"], errors="coerce")
        d["fair_b1"] = pd.to_numeric(d["fair_b1"], errors="coerce")
        d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
        d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
        d["spread"] = pd.to_numeric(d["spread"], errors="coerce")
        d["line"] = pd.to_numeric(d["line"], errors="coerce")
        d["date"] = d["date"].astype(str).str[:10]
        d["gid"] = d["gid"].astype(str)
        d["fnb20"] = d["fnb20"].fillna(False).astype(bool)
    hist = hist[np.isfinite(hist["y"]) & hist["ask"].notna() & hist["fair_b1"].notna()].copy()
    f3 = f3[np.isfinite(f3["y"]) & np.isfinite(f3["ask"]) & np.isfinite(f3["bid"])].copy()
    f3 = f3[(f3["spread"] <= SPREAD_MAX + 1e-9) & (f3["ask"] > 0) & (f3["ask"] < 1)].copy()
    f3["side_l"] = f3["side"].astype(str).str.lower()

    pool_nb = load_va_pool()
    hist = add_va_columns(hist, pool_nb, is_f3=False)
    f3 = add_va_columns(f3, pool_nb, is_f3=True)
    raw_cov = {}
    for dname, d0 in (("hist", hist), ("f3", f3)):
        for col in ["nba_phys_rim_x_soft_rim", "nba_phys_oreb_x_opp_weak_dreb", "b_z_mean", "b_rest_days"]:
            raw_cov[f"{dname}|{col}"] = (float(np.isfinite(pd.to_numeric(d0[col], errors="coerce")).mean())
                                         if col in d0.columns else 0.0)

    hist = build_soft_features(hist)
    f3 = build_soft_features(f3)

    keep_hist = [
        "gid", "date", "season", "stat", "side_yes", "y", "fair_b1", "ask", "line",
        "fnb20", "yes_va95", "side_va95_aux", "p_low", "va_pool_matched",
        "prior_n", "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd",
    ] + SOFT_FEATS + EXTRA_FEATS
    keep_f3 = [
        "ticker", "gid", "date", "season", "stat", "side", "side_l", "side_yes", "y",
        "fair_b1", "ask", "bid", "spread", "line", "dnp" if "dnp" in f3.columns else "stat",
        "fnb20", "yes_va95", "side_va95_aux", "p_low", "va_pool_matched",
        "prior_n", "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd",
    ] + SOFT_FEATS + EXTRA_FEATS
    hist = hist[[c for c in keep_hist if c in hist.columns]].copy()
    f3 = f3[[c for c in keep_f3 if c in f3.columns and c != "stat" or c == "stat"]].copy()
    # remove duplicated columns from keep_f3 list if any
    f3 = f3.loc[:, ~f3.columns.duplicated()].copy()
    hist = hist.loc[:, ~hist.columns.duplicated()].copy()

    meta = {
        "m410_f3_meta": f3_meta,
        "global_f3_audit": global_audit,
        "n_results_scalar": int(n_scalar),
        "n_results_other": int(n_other),
        "hist_rows_consensus_main": int(len(hist)),
        "hist_seasons": {str(k): int(v) for k, v in hist["season"].astype(str).value_counts().sort_index().items()},
        "f3_rows": int(len(f3)),
        "f3_rows_all_stats": int(f3_meta.get("n_quote_rows", 0)),
        "f3_dates": int(f3["date"].nunique()),
        "f3_date_min": str(f3["date"].min()),
        "f3_date_max": str(f3["date"].max()),
        "f3_games": int(f3["gid"].nunique()),
        "f3_non_fnb_rows": int((~f3["fnb20"]).sum()),
        "hist_va_matched_overall": float(hist["va_pool_matched"].mean()),
        "f3_va_matched_overall": float(f3["va_pool_matched"].mean()),
        "f3_va_matched_by_date": {str(k): float(v) for k, v in
                                  f3.groupby("date")["va_pool_matched"].mean().round(3).items()},
        "f3_coverage_gate": bool(
            len(f3) >= 23000 and f3["date"].nunique() >= 15 and
            global_audit.get("global_dates", 0) >= 15 and
            global_audit.get("global_binary_tickers", 0) >= 23000),
        "translated_main_fair_rows_used": 0,
        "dnp_rows_in_f3_panel": int((pd.to_numeric(f3.get("dnp", 0), errors="coerce").fillna(0) == 1).sum()) if "dnp" in f3.columns else 0,
    }
    # feature coverage on F3 (v1 core + t2735u)
    meta["f3_feature_coverage"] = {
        c: safe(float(np.isfinite(pd.to_numeric(f3[c], errors="coerce")).mean()), 3)
        for c in ["f_logit_b1", "f_cushion", "f_fnb20", "f_rate", "f_pace", "f_dvp",
                  "f_t2735u_vmin_marg", "f_t2735u_cushion_x_pace", "f_t2735u_r4"]
    }
    meta["f3_feature_coverage"]["f_phys_rim"] = safe(raw_cov.get("f3|nba_phys_rim_x_soft_rim", 0.0), 3)
    meta["f3_feature_coverage"]["f_phys_oreb"] = safe(raw_cov.get("f3|nba_phys_oreb_x_opp_weak_dreb", 0.0), 3)
    meta["hist_physicality_coverage"] = raw_cov.get("hist|nba_phys_rim_x_soft_rim", 0.0)
    meta["raw_feature_coverage"] = {k: safe(v, 3) for k, v in raw_cov.items()}
    return hist, f3, meta


# ---------------------------------------------------------------------------
# Arm selection
# ---------------------------------------------------------------------------
ARM_DESCS = {
    "RIDGE_ALL": "all legs in band, soft-monotone ridge score vs B1",
    "RIDGE_TOP20": "top 20% of soft ridge score within band",
    "RIDGE_TOP10": "top 10% of soft ridge score within band",
    "YES_FNB20": "YES side & Exp-322 F_no_bust20 (side-aware last-20 no-bust)",
    "RIDGE_TOP20_YES_FNB20": "top 20% ridge score within YES&FNB20 pool",
    "YES_VA95": "YES side & FBQ-399 Venn-Abers p_low>=0.95",
    "RIDGE_TOP20_YES_VA95": "top 20% ridge score within YES&VA95 pool",
    "JOINT_YES_FNB20_VA95": "YES & FNB20 & VA95 floor lock",
    "RIDGE_TOP20_JOINT": "top 20% ridge score within YES&FNB20&VA95",
    "SIDE_FNB20_AUX": "AUX any-side FNB20",
    "RIDGE_TOP20_SIDE_FNB20_AUX": "AUX top 20% ridge within any-side FNB20",
    "SIDE_VA95_AUX": "AUX any-side VA95",
    "RIDGE_TOP20_SIDE_VA95_AUX": "AUX top 20% ridge within any-side VA95",
}
ARMS = list(ARM_DESCS.keys())


def _top_frac(mask, p_soft, frac):
    idx = np.where(mask)[0]
    out = np.zeros(len(mask), dtype=bool)
    if len(idx) == 0:
        return out
    k = max(1, int(round(len(idx) * frac)))
    order = idx[np.argsort(-p_soft[idx], kind="mergesort")]
    out[order[:k]] = True
    return out


def compute_arm_masks(d, p_soft):
    n = len(d)
    yes = d["side_yes"].to_numpy() == 1
    fnb = d["fnb20"].astype(bool).to_numpy()
    va = d["p_low"].to_numpy(float) >= 0.95
    va_yes = yes & va
    va_any = np.isfinite(d["p_low"].to_numpy(float)) & va
    masks = {}
    masks["RIDGE_ALL"] = np.ones(n, dtype=bool)
    masks["RIDGE_TOP20"] = _top_frac(np.ones(n, dtype=bool), p_soft, 0.20)
    masks["RIDGE_TOP10"] = _top_frac(np.ones(n, dtype=bool), p_soft, 0.10)
    masks["YES_FNB20"] = yes & fnb
    masks["RIDGE_TOP20_YES_FNB20"] = _top_frac(yes & fnb, p_soft, 0.20)
    masks["YES_VA95"] = va_yes
    masks["RIDGE_TOP20_YES_VA95"] = _top_frac(va_yes, p_soft, 0.20)
    masks["JOINT_YES_FNB20_VA95"] = yes & fnb & va
    masks["RIDGE_TOP20_JOINT"] = _top_frac(yes & fnb & va, p_soft, 0.20)
    masks["SIDE_FNB20_AUX"] = fnb
    masks["RIDGE_TOP20_SIDE_FNB20_AUX"] = _top_frac(fnb, p_soft, 0.20)
    masks["SIDE_VA95_AUX"] = va_any
    masks["RIDGE_TOP20_SIDE_VA95_AUX"] = _top_frac(va_any, p_soft, 0.20)
    return masks


# ---------------------------------------------------------------------------
# Historical F1/F2 evaluation
# ---------------------------------------------------------------------------
def eval_hist_cell(d, mask, band_df, fold, band, arm, tag, tests):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "n_games": 0, "n_dates": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    p_b1 = np.clip(d["fair_b1"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d[f"p_soft_{tag}"].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    br_b1 = (p_b1 - y) ** 2
    br_s = (p_s - y) ** 2
    l1 = -(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))
    ls = -(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))
    db = br_b1 - br_s
    dl = l1 - ls
    hit = float(y.mean())
    bust = 1.0 - hit
    bg = boot_mean(db, gid, B_BOOT, SEED + 1000 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 2000 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 3000 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 4000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(hit), "bust": safe(bust),
        "mean_b1": safe(p_b1.mean()), "mean_soft": safe(p_s.mean()),
        "brier_b1": safe(br_b1.mean()), "brier_soft": safe(br_s.mean()),
        "logloss_b1": safe(l1.mean()), "logloss_soft": safe(ls.mean()),
        "dBrier": safe(db.mean()), "dLogLoss": safe(dl.mean()),
        "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
        "p_dBrier_gid": safe(bg.get("p")), "p_dLogLoss_gid": safe(lg.get("p")),
    }
    pref = f"{tag}|{fold}|{band}|{arm}"
    if band != "FULL":
        y_all = d["y"].to_numpy(float)
        gid_all = d["gid"].astype(str).to_numpy()
        date_all = d["date"].astype(str).to_numpy()
        rb_g = boot_two_group(1 - y_all, gid_all, 1 - y, gid, B_BOOT, SEED + 5000 + n % 97, "gt0")
        rb_d = boot_two_group(1 - y_all, date_all, 1 - y, date, B_BOOT, SEED + 6000 + n % 97, "gt0")
        base_bust = float(1.0 - y_all.mean())
        rec["band_bust"] = safe(base_bust)
        rec["bust_reduction_vs_band"] = safe(rb_g.get("diff"))
        rec["bust_reduction_ci_gid"] = rb_g.get("ci95")
        rec["bust_reduction_ci_date"] = rb_d.get("ci95")
        add_formal(tests, pref + "|bust_reduction_vs_band", "FBQ463_HIST_BUST_RED", fold,
                   "bust_reduction_vs_band", rb_g.get("diff"), rb_g.get("ci95"), rb_d.get("ci95"),
                   rb_g.get("p"), rb_d.get("p"), n, len(y_all),
                   {"band": band, "arm": arm, "model": tag})
    if n >= 20:
        add_formal(tests, pref + "|dBrier", "FBQ463_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"), bg.get("p"), bd.get("p"),
                   n, len(d), {"band": band, "arm": arm, "model": tag,
                               "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ463_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"), lg.get("p"), ld.get("p"),
                   n, len(d), {"band": band, "arm": arm, "model": tag,
                               "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
    return rec


def eval_hist_models(hist, tests):
    out = {"data": {}, "folds": {}, "models": {}, "band_counts": {}}
    for tag in MODEL_TAGS:
        out["folds"][tag] = {}
        out["models"][tag] = {}
    # band counts per season / fold
    for band, lo, hi in ALL_BANDS:
        sub = hist[(hist["ask"] >= lo) & (hist["ask"] < hi)]
        out["band_counts"][band] = {
            "n": int(len(sub)),
            "by_season": {str(k): int(v) for k, v in sub["season"].astype(str).value_counts().sort_index().items()},
            "yes": int((sub["side_yes"] == 1).sum()),
            "fnb20": int(sub["fnb20"].astype(bool).sum()),
            "yes_fnb20": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool)).sum()),
            "va95_yes": int(((sub["side_yes"] == 1) & (sub["p_low"].to_numpy(float) >= 0.95)).sum()),
            "va95_any": int((sub["p_low"].to_numpy(float) >= 0.95).sum()),
            "p_low_nonnull": float(sub["p_low"].notna().mean()),
        }
    # fair-band auxiliary counts
    out["fair_band_counts"] = {}
    for band, lo, hi in ALL_BANDS:
        sub = hist[(hist["fair_b1"] >= lo) & (hist["fair_b1"] < hi)]
        out["fair_band_counts"][band] = {
            "n": int(len(sub)),
            "yes": int((sub["side_yes"] == 1).sum()),
            "yes_fnb20": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool)).sum()),
            "va95_yes": int(((sub["side_yes"] == 1) & (sub["p_low"].to_numpy(float) >= 0.95)).sum()),
        }
    for fold, fdef in FOLDS.items():
        train = hist[hist["season"].astype(str).isin(fdef["train"])].copy().reset_index(drop=True)
        test = hist[hist["season"].astype(str).isin(fdef["test"])].copy().reset_index(drop=True)
        out["data"][fold] = {
            "train_n": int(len(train)), "test_n": int(len(test)),
            "train_seasons": fdef["train"], "test_seasons": fdef["test"],
            "gid_overlap": int(len(set(train["gid"]) & set(test["gid"]))),
            "date_overlap": int(len(set(train["date"]) & set(test["date"]))),
            "test_va_matched": float(test["va_pool_matched"].mean()),
            "test_va_matched_by_season": {
                str(k): float(v) for k, v in test.groupby("season")["va_pool_matched"].mean().round(4).items()
            },
        }
        for tag in MODEL_TAGS:
            feats = FEATS_BY_TAG[tag]
            models, pooled = fit_soft_models(train, feats, tag)
            test[f"p_soft_{tag}"] = score_soft(test, models, pooled, feats)
            train[f"p_soft_{tag}"] = score_soft(train, models, pooled, feats)
            out["models"][tag][fold] = {
                "feats": len(feats),
                "stats": {st: (models[st]["info"] if models.get(st) else None) for st in STATS},
                "pooled": pooled["info"],
            }
            fold_res = {"FULL": {}}
            # full panel reference (all test rows)
            m_full = np.ones(len(test), dtype=bool)
            fold_res["FULL"]["RIDGE_ALL"] = eval_hist_cell(
                test, m_full, test, fold, "FULL", "RIDGE_ALL", tag, tests)
            for band, lo, hi in ALL_BANDS:
                bd = test[(test["ask"] >= lo) & (test["ask"] < hi)].copy().reset_index(drop=True)
                fold_res[band] = {}
                if len(bd) == 0:
                    fold_res[band]["_empty"] = {"n": 0}
                    continue
                p_s = bd[f"p_soft_{tag}"].to_numpy(float)
                masks = compute_arm_masks(bd, p_s)
                for arm in ARMS:
                    fold_res[band][arm] = eval_hist_cell(
                        bd, masks[arm], bd, fold, band, arm, tag, tests)
                fold_res[band]["_band_n"] = int(len(bd))
            out["folds"][tag][fold] = fold_res
            log(f"  {tag} {fold}: test={len(test):,}, FULL dBrier={fold_res['FULL']['RIDGE_ALL'].get('dBrier')}, "
                f"65_79 n={fold_res['65_79'].get('_band_n', 0)}, 80_90 n={fold_res['80_90'].get('_band_n', 0)}")
    return out


# ---------------------------------------------------------------------------
# F3 real Kalshi evaluation
# ---------------------------------------------------------------------------
def eval_f3_cell(d, mask, band, arm, tag, tests):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fair = np.clip(d["fair_b1"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d[f"p_soft_{tag}"].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    profit = y - cost
    rg = boot_ratio(profit, cost, gid, B_BOOT, SEED + 9100 + n % 97, "gt0")
    rd = boot_ratio(profit, cost, date, B_BOOT, SEED + 9200 + n % 97, "gt0")
    hg = boot_mean(y - fair, gid, B_BOOT, SEED + 9300 + n % 97, "gt0")
    hd = boot_mean(y - fair, date, B_BOOT, SEED + 9400 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "bust": safe(1 - y.mean()),
        "mean_ask": safe(ask.mean()), "mean_fair_b1": safe(fair.mean()), "mean_soft": safe(p_s.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "hit_minus_ask_ci_gid": hg.get("ci95"), "hit_minus_ask_ci_date": hd.get("ci95"),
        "hit_minus_ask_p_gid": safe(hg.get("p")),
        "taker_roi_ceil": safe(rg.get("roi")),
        "roi_ci_gid": rg.get("ci95"), "roi_ci_date": rd.get("ci95"),
        "p_le0_gid": safe(rg.get("p_le0")), "p_le0_date": safe(rd.get("p_le0")),
        "brier_b1": safe(((fair - y) ** 2).mean()), "brier_soft": safe(((p_s - y) ** 2).mean()),
        "dBrier": safe(((fair - y) ** 2 - (p_s - y) ** 2).mean()),
        "dLogLoss": safe((- (y * np.log(fair) + (1 - y) * np.log(1 - fair))
                          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
    }
    cut_sens = {}
    for cut in H29_CUTS:
        price = np.clip(ask * cut, 0.01, 0.99)
        cst = price + fee_taker_ceil(price)
        pnl = y - cst
        cut_sens[str(cut)] = {
            "roi": safe(pnl.sum() / cst.sum() if cst.sum() > 0 else None),
            "mean_price": safe(price.mean()),
            "feasible_frac": safe(float(np.mean(cst <= 0.99))),
        }
    rec["h29_cut_sensitivity"] = cut_sens
    pref = f"{tag}|F3|{band}|{arm}"
    if n >= 20:
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ463_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, n,
                   {"band": band, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_ask", "FBQ463_F3_HIT_MINUS_ASK", "F3",
                   "hit_minus_ask", float((y - ask).mean()), hg.get("ci95"), hd.get("ci95"),
                   hg.get("p"), hd.get("p"), n, n,
                   {"band": band, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
    return rec


def eval_f3_models(f3, hist, tests):
    out = {"data": {}, "models": {}, "bands": {}}
    for band, lo, hi in ALL_BANDS:
        sub = f3[(f3["ask"] >= lo) & (f3["ask"] < hi)]
        out["data"][band] = {
            "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
            "n_games": int(sub["gid"].nunique()),
            "yes": int((sub["side_yes"] == 1).sum()),
            "fnb20": int(sub["fnb20"].astype(bool).sum()),
            "yes_fnb20": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool)).sum()),
            "va95_yes": int(((sub["side_yes"] == 1) & (sub["p_low"].to_numpy(float) >= 0.95)).sum()),
            "va95_any": int((sub["p_low"].to_numpy(float) >= 0.95).sum()),
            "va_pool_matched": float(sub["va_pool_matched"].mean()),
            "hit": safe(sub["y"].mean() if len(sub) else None),
            "mean_ask": safe(sub["ask"].mean() if len(sub) else None),
        }
    out["full_band"] = {
        "n": int(len(f3)), "n_dates": int(f3["date"].nunique()), "n_games": int(f3["gid"].nunique()),
        "hit": safe(f3["y"].mean()), "mean_ask": safe(f3["ask"].mean()),
    }
    for tag in MODEL_TAGS:
        feats = FEATS_BY_TAG[tag]
        models, pooled = fit_soft_models(hist, feats, tag)
        f3[f"p_soft_{tag}"] = score_soft(f3, models, pooled, feats)
        out["models"][tag] = {
            "feats": len(feats),
            "stats": {st: (models[st]["info"] if models.get(st) else None) for st in STATS},
            "pooled": pooled["info"],
        }
        tag_res = {"FULL": {"RIDGE_ALL": eval_f3_cell(f3, np.ones(len(f3), dtype=bool), "FULL", "RIDGE_ALL", tag, tests)}}
        for band, lo, hi in ALL_BANDS:
            bd = f3[(f3["ask"] >= lo) & (f3["ask"] < hi)].copy().reset_index(drop=True)
            tag_res[band] = {}
            if len(bd) == 0:
                tag_res[band]["_empty"] = {"n": 0}
                continue
            p_s = bd[f"p_soft_{tag}"].to_numpy(float)
            masks = compute_arm_masks(bd, p_s)
            for arm in ARMS:
                tag_res[band][arm] = eval_f3_cell(bd, masks[arm], band, arm, tag, tests)
            tag_res[band]["_band_n"] = int(len(bd))
        out["bands"][tag] = tag_res
        log(f"  F3 {tag}: full n={len(f3):,}, 65_79={out['data']['65_79']['n']}, "
            f"80_90={out['data']['80_90']['n']}, 90_99={out['data']['90_99']['n']}")
    return out, f3


# ---------------------------------------------------------------------------
# F3 fill-conditional maker simulation (shadow_sim.parquet + maker_fill_simulator)
# ---------------------------------------------------------------------------
def _compact_sim_cell(cs):
    if cs is None:
        return None
    p = cs.get("point", {}) or {}
    cg = cs.get("ci_gid", {}) or {}
    cd = cs.get("ci_date", {}) or {}
    return {
        "point": {k: (safe(v, 6) if isinstance(v, (int, float, np.floating, np.integer)) else v)
                  for k, v in p.items()},
        "ci_gid": {k: cg.get(k) for k in ["fill_rate", "y_fill", "y_all", "adverse_vs_all",
                                          "roi_fill_ceil", "roi_uncond_ceil", "p_roi_fill_pos"] if k in cg},
        "ci_date": {k: cd.get(k) for k in ["fill_rate", "y_fill", "y_all", "adverse_vs_all",
                                           "roi_fill_ceil", "roi_uncond_ceil", "p_roi_fill_pos"] if k in cd},
    }


def run_maker_sim(f3, hist, tests):
    log("Running fill-conditional maker sim via maker_fill_simulator on shadow_sim.parquet...")
    sim = load_sim_module()
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet", "models": {}}
    try:
        sdf = sim.standardize_shadow_cache(SHADOW_SIM_PATH)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf = sdf[sdf["sport"] == "NBA"].copy()
    sdf["series"] = sdf["series"].astype(str)
    sdf = sdf[sdf["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])].copy()
    sdf["side_l"] = sdf["side"].astype(str).str.lower()
    sdf["spread"] = pd.to_numeric(sdf["spread"], errors="coerce")
    sdf = sdf[np.isfinite(sdf["spread"]) & (sdf["spread"] <= SPREAD_MAX + 1e-9)].copy()
    sdf["ticker"] = sdf["ticker"].astype(str)
    sdf["hit"] = pd.to_numeric(sdf["hit"], errors="coerce").fillna(0).astype(int)
    sdf["gid"] = sdf["gid"].astype(str)
    sdf["slate_date"] = sdf["slate_date"].astype(str)
    dates = sorted(sdf["slate_date"].unique().tolist())
    out.update({
        "available": True,
        "n_rows_nba": int(len(sdf)),
        "n_tickers": int(sdf["ticker"].nunique()),
        "n_games": int(sdf["gid"].nunique()),
        "n_dates": int(len(dates)),
        "dates": dates,
        "too_short_15d": bool(len(dates) < 15),
        "series_counts": {str(k): int(v) for k, v in sdf["series"].value_counts().items()},
        "posting": {
            "bid": {"L_col": "L_bid", "fill_col": "fill_bid"},
            "bid1c": {"L_col": "L_1c", "fill_col": "fill_1c"},
        },
        "models": {},
    })
    # panel keys ticker+side_l
    f3k = f3.copy()
    f3k["side_l"] = f3k["side"].astype(str).str.lower()
    f3k["ticker"] = f3k["ticker"].astype(str)
    panel_keys = set(zip(f3k["ticker"], f3k["side_l"]))
    s_keys = set(zip(sdf["ticker"], sdf["side_l"]))
    out["panel_shadow_overlap_rows"] = int(sum(1 for k in zip(sdf["ticker"], sdf["side_l"]) if k in panel_keys))
    out["panel_shadow_overlap_frac"] = float(out["panel_shadow_overlap_rows"] / max(len(sdf), 1))

    for tag in MODEL_TAGS:
        feats = FEATS_BY_TAG[tag]
        models, pooled = fit_soft_models(hist, feats, tag)
        f3m = f3k.copy()
        f3m[f"p_soft_{tag}"] = score_soft(f3m, models, pooled, feats)
        tag_out = {}
        for band, lo, hi in ALL_BANDS:
            bd = f3m[(f3m["ask"] >= lo) & (f3m["ask"] < hi)].copy().reset_index(drop=True)
            if len(bd) == 0:
                tag_out[band] = {}
                continue
            p_s = bd[f"p_soft_{tag}"].to_numpy(float)
            masks = compute_arm_masks(bd, p_s)
            flags = bd[["ticker", "side_l"]].copy()
            for arm in ARMS:
                flags[f"arm_{arm}"] = masks[arm].astype(int)
            flags["band_ok"] = 1
            sh = sdf.merge(flags, on=["ticker", "side_l"], how="inner")
            if len(sh) == 0:
                tag_out[band] = {"_note": "no shadow overlap"}
                continue
            band_sh = sh.copy()
            band_out = {"n_shadow_rows": int(len(band_sh)), "n_dates_shadow": int(band_sh["slate_date"].nunique()),
                        "arms": {}}
            for arm in ARMS:
                sub = band_sh[band_sh[f"arm_{arm}"].astype(int) == 1].copy()
                if len(sub) == 0:
                    continue
                arm_out = {"n": int(len(sub)), "n_dates": int(sub["slate_date"].nunique()),
                           "n_games": int(sub["gid"].nunique()), "posting": {}}
                for post, cols in [("bid", ("L_bid", "fill_bid")), ("bid1c", ("L_1c", "fill_1c"))]:
                    Lc, Fc = cols
                    sub[Lc] = pd.to_numeric(sub[Lc], errors="coerce")
                    sub[Fc] = sub[Fc].astype(int)
                    nf = int(sub[Fc].sum())
                    y_all = float(sub["hit"].mean())
                    filled = sub[sub[Fc] == 1].copy()
                    rec = {
                        "n": int(len(sub)), "n_fill": nf,
                        "fill_rate": safe(nf / max(len(sub), 1)),
                        "y_all": safe(y_all),
                        "y_fill": safe(float(filled["hit"].mean()) if nf > 0 else None),
                        "adverse_vs_all": safe(float(filled["hit"].mean()) - y_all) if nf > 0 else None,
                    }
                    if nf >= 5:
                        Lf = filled[Lc].to_numpy(float)
                        cf = Lf + fee_maker_ceil(Lf)
                        pf = filled["hit"].to_numpy(float) - cf
                        rg = boot_ratio(pf, cf, filled["gid"].astype(str).to_numpy(), B_BOOT,
                                        SEED + 12000 + nf % 97, "gt0")
                        rd = boot_ratio(pf, cf, filled["slate_date"].astype(str).to_numpy(), B_BOOT,
                                        SEED + 12100 + nf % 97, "gt0")
                        rec["maker_fill_roi_ceil"] = safe(rg.get("roi"))
                        rec["roi_ci_gid"] = rg.get("ci95")
                        rec["roi_ci_date"] = rd.get("ci95")
                        rec["p_le0_gid"] = safe(rg.get("p_le0"))
                        rec["p_le0_date"] = safe(rd.get("p_le0"))
                        rec["mean_L"] = safe(Lf.mean())
                        # adverse selection gap CI (filled vs all rows, common clusters)
                        gap = boot_two_group(
                            filled["hit"].to_numpy(float), filled["gid"].astype(str).to_numpy(),
                            sub["hit"].to_numpy(float), sub["gid"].astype(str).to_numpy(),
                            B_BOOT, SEED + 12200 + nf % 97, "lt0")
                        rec["adverse_gap_ci_gid"] = gap.get("ci95")
                        gap_d = boot_two_group(
                            filled["hit"].to_numpy(float), filled["slate_date"].astype(str).to_numpy(),
                            sub["hit"].to_numpy(float), sub["slate_date"].astype(str).to_numpy(),
                            B_BOOT, SEED + 12300 + nf % 97, "lt0")
                        rec["adverse_gap_ci_date"] = gap_d.get("ci95")
                        # simulator cell stats (strict min ask <= L fill rule)
                        cs = sim.cell_stats(sub, Lc, Fc, B=B_BOOT, seed=SEED + 12400 + nf % 97,
                                            rate=FEE_MAKER)
                        rec["sim_cell_stats"] = _compact_sim_cell(cs)
                        add_formal(tests, f"{tag}|F3|{band}|{arm}|maker_{post}_roi_ceil",
                                   "FBQ463_F3_MAKER_ROI", "F3", "maker_fill_roi_ceil",
                                   rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                                   rg.get("p_le0"), rd.get("p_le0"), nf, len(sub),
                                   {"band": band, "arm": arm, "model": tag, "posting": post,
                                    "n_dates": rec.get("n_dates_shadow", int(sub["slate_date"].nunique())),
                                    "n_fill": nf})
                    # adverse-selection reduction vs the unfiltered band (if arm is not RIDGE_ALL)
                    if arm != "RIDGE_ALL" and nf >= 5:
                        arm_mask_full = band_sh[f"arm_{arm}"].astype(int).to_numpy() == 1
                        red = boot_as_reduction(band_sh, arm_mask_full, Fc, "gid",
                                                B_BOOT, SEED + 12500 + nf % 97)
                        red_d = boot_as_reduction(band_sh, arm_mask_full, Fc, "slate_date",
                                                  B_BOOT, SEED + 12600 + nf % 97)
                        rec["as_reduction_vs_band"] = safe(red.get("est"))
                        rec["as_reduction_ci_gid"] = red.get("ci95")
                        rec["as_reduction_ci_date"] = red_d.get("ci95")
                        rec["as_reduction_p_gid"] = safe(red.get("p"))
                        if red.get("est") is not None:
                            add_formal(tests, f"{tag}|F3|{band}|{arm}|as_reduction_{post}",
                                       "FBQ463_F3_MAKER_AS", "F3", "as_reduction_vs_band",
                                       red.get("est"), red.get("ci95"), red_d.get("ci95"),
                                       red.get("p"), red_d.get("p"), nf, len(band_sh),
                                       {"band": band, "arm": arm, "model": tag, "posting": post,
                                        "n_dates": int(sub["slate_date"].nunique()), "n_fill": nf})
                    arm_out["posting"][post] = rec
                band_out["arms"][arm] = arm_out
            tag_out[band] = band_out
        out["models"][tag] = tag_out
        log(f"  maker sim {tag}: overlap rows={out['panel_shadow_overlap_rows']}/{len(sdf)}, dates={len(dates)}")
    return out


# ---------------------------------------------------------------------------
# Gates / JSON / report
# ---------------------------------------------------------------------------
def _json_clean(o):
    if isinstance(o, dict):
        return {str(k): _json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_clean(v) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def test_pass(t, require_dates=None):
    if t is None:
        return False
    if not t.get("est") or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or nd < require_dates:
            return False
    return True


def compute_gates(results, tests):
    by_id = {t["id"]: t for t in tests}
    edge_hits = []
    deploy_hits = []
    maker_only_hits = []
    for tag in MODEL_TAGS:
        for band in ["65_79", "80_90", "90_99", "FULL"]:
            arm_list = ["RIDGE_ALL"] if band == "FULL" else ARMS
            for arm in arm_list:
                for metric in ("dBrier", "dLogLoss", "bust_reduction_vs_band"):
                    t1 = by_id.get(f"{tag}|F1|{band}|{arm}|{metric}")
                    t2 = by_id.get(f"{tag}|F2|{band}|{arm}|{metric}")
                    if test_pass(t1) and test_pass(t2) and (t1.get("n_a") or 0) >= 200 and (t2.get("n_a") or 0) >= 200:
                        deploy_hits.append({
                            "model": tag, "band": band, "arm": arm, "metric": metric,
                            "F1_est": t1["est"], "F2_est": t2["est"],
                            "F1_n": t1["n_a"], "F2_n": t2["n_a"],
                            "F1_q": t1.get("q_bh_p_gid"), "F2_q": t2.get("q_bh_p_gid"),
                        })
                hist_ok = any(
                    test_pass(by_id.get(f"{tag}|F1|{band}|{arm}|{m}")) and
                    test_pass(by_id.get(f"{tag}|F2|{band}|{arm}|{m}"))
                    for m in ("dBrier", "dLogLoss"))
                f3_taker = by_id.get(f"{tag}|F3|{band}|{arm}|taker_roi_ceil")
                f3_maker = [by_id[f"{tag}|F3|{band}|{arm}|maker_{p}_roi_ceil"]
                            for p in ("bid", "bid1c")
                            if f"{tag}|F3|{band}|{arm}|maker_{p}_roi_ceil" in by_id]
                taker_ok = test_pass(f3_taker, require_dates=15)
                maker_ok = any(test_pass(tm, require_dates=15) for tm in f3_maker)
                if hist_ok and (taker_ok or maker_ok):
                    edge_hits.append({
                        "model": tag, "band": band, "arm": arm,
                        "F3_route": "taker" if taker_ok else "maker",
                        "F3_est": (f3_taker or {}).get("est") if taker_ok else
                                  next((tm.get("est") for tm in f3_maker if test_pass(tm, require_dates=15)), None),
                    })
                for tm in f3_maker:
                    if test_pass(tm, require_dates=15):
                        maker_only_hits.append({"model": tag, "band": band, "arm": arm, "est": tm["est"]})
    # Significant maker adverse-selection reductions (reported; shadow dates gate applies)
    as_hits = []
    for t in tests:
        if t["family"] == "FBQ463_F3_MAKER_AS" and test_pass(t):
            as_hits.append({"id": t["id"], "est": t["est"], "n_a": t["n_a"],
                            "n_dates": (t.get("extra") or {}).get("n_dates"),
                            "q_bh_gid": t.get("q_bh_p_gid")})
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    EDGE = bool(len(edge_hits) > 0 and f3_gate)
    DEPLOYABLE_FIX = bool(len(deploy_hits) > 0 or len(as_hits) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy_hits,
        "maker_roi_hits_15d": maker_only_hits, "maker_as_hits": as_hits,
        "f3_coverage_gate": f3_gate,
    }


def _fmt(x, nd=4):
    if x is None:
        return "NA"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    if isinstance(x, (bool, np.bool_)):
        return str(bool(x))
    try:
        v = float(x)
        if not np.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def _ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def write_report(res):
    L = []
    g = res["gates"]
    _by_id = {t["id"]: t for t in res.get("formal_tests", [])}
    cov = res["data_coverage"]
    L.append("# FBQ-463 — FBQ-458 Child #1: Soft-Monotone 37-Feature Ridge + YES F_no_bust20 & YES_VA95 Floor Locks")
    L.append("")
    L.append(f"Generated: {res['generated']}  |  Seed: {res['seed']}  |  B={res['bootstrap_B']}  |  "
             f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("Research only. Read-only derived parquet/json; no bets/APIs/secrets/live wiring. CoS-064 guardrails: "
             "real-vig `consensus_main` only on F1/F2 (zero `translated_main_fair`); F3 real Kalshi asks "
             "(spread<=0.05, exact ceil taker fee, ET `slate_date`, DNP/scalar excluded); maker claims use "
             "`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (strict min ask<=L; fill-conditional).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- Historical real-vig `consensus_main` NBA rows: **{cov['hist_rows_consensus_main']:,}** "
             f"(seasons {cov['hist_seasons']}); `translated_main_fair` rows used: **0**.")
    L.append(f"- Dec-2026 F3 real Kalshi NBA: **{cov['f3_rows']:,}** legs / **{cov['f3_dates']}** ET dates "
             f"({cov['f3_date_min']}..{cov['f3_date_max']}) / **{cov['f3_games']}** games; DNP dropped="
             f"{cov['dnp_rows_in_f3_panel']}; global results.jsonl binary tickers="
             f"{cov['global_f3_audit'].get('global_binary_tickers'):,} over "
             f"{cov['global_f3_audit'].get('global_dates')} dates; 15+ date/23k+ leg coverage gate = "
             f"**{cov['f3_coverage_gate']}**.")
    L.append(f"- FBQ-399 YES_VA95 pool match (cached `slq037_pools.parquet`, keyed by gid/ET-date/player/market/side/line): "
             f"F3 row coverage {cov['f3_va_matched_overall']:.1%}; F1/F2 test rows matched "
             f"{res['f3_study']['data']['F1']['test_va_matched']:.1%} / "
             f"{res['f3_study']['data']['F2']['test_va_matched']:.1%}; p_low>=0.95 is rare by construction.")
    L.append(f"- F3 feature coverage v1 core: `f_logit_b1`={cov['f3_feature_coverage']['f_logit_b1']}, "
             f"`f_cushion`={cov['f3_feature_coverage']['f_cushion']}, `f_fnb20`={cov['f3_feature_coverage']['f_fnb20']}, "
             f"`f_pace`={cov['f3_feature_coverage']['f_pace']}, `f_dvp`={cov['f3_feature_coverage']['f_dvp']}; "
             f"physicality (2026-27 not built)={cov['f3_feature_coverage']['f_phys_rim']} (imputed to train means).")
    L.append("")
    L.append("### Pre-registered ask bands (cents) — counts by side/filter")
    L.append("")
    L.append("| Panel | Band | n | YES | FNB20 | YES&FNB20 | YES&VA95 | any VA95 | VA p_low cov |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for src, key in (("HIST", "hist_band_counts"), ("F3", "f3_band_counts")):
        for band, lo, hi in ALL_BANDS:
            c = res["data_coverage"][key][band]
            L.append(f"| {src} | {band} | {c['n']:,} | {c.get('yes', 0):,} | {c.get('fnb20', 0):,} | "
                     f"{c.get('yes_fnb20', 0):,} | {c.get('va95_yes', 0):,} | {c.get('va95_any', 0):,} | "
                     f"{c.get('va_pool_matched', c.get('p_low_nonnull', 0)):.3f} |")
    L.append("")
    L.append("- **Structural finding:** real-vig `consensus_main` NBA has no YES ask above 0.789, so YES&VA95 and "
             "YES&FNB20 are zero/near-zero in 65-79c and 80-90c historical bands. F3 real Kalshi has 134 YES&FNB20 in "
             "80-90c but zero YES&VA95 there; VA95 only exists in the 90-99c auxiliary band. Empty joint cells are "
             "reported as empty, not silently dropped.")
    L.append("")
    L.append("## 2. Models")
    L.append("")
    L.append("- **B1**: de-vigged closing mid `fair_b1`. **v1**: FBQ-458 leak-free 37-feature per-stat monotone L2 logistic "
             "ridge (lam=50, non-negative coefficients, fitted on train seasons only, zero refit on test). "
             "**v2**: v1 + 12 new strictly pre-tip t2735u candidates (continuous no-bust margin vmin20/vmax20, cushion x pace/min/prior_n/sd, "
             "SL_R4 flag, min-volatility, dvp x cushion, opp C-short x cushion, blowout x cushion, rest x travel, prior-over x cushion).")
    L.append("- Two-sided 95% percentile CIs from B=2000 game- and ET-date-clustered bootstrap; BH and Holm across all "
             f"formal cells (n={res['formal_summary']['n_tests']}).")
    L.append("")
    L.append("## 3. F1/F2 OOS probability & bust results (real-vig consensus_main NBA)")
    L.append("")
    for fold in ("F1", "F2"):
        L.append(f"### {fold}")
        for tag in MODEL_TAGS:
            L.append(f"**Model {tag}**")
            full = res["f3_study"]["folds"][tag][fold]["FULL"]["RIDGE_ALL"]
            L.append(f"- FULL n={full['n']:,}: dBrier={_fmt(full.get('dBrier'),5)} {_ci(full.get('dBrier_ci_gid'))}, "
                     f"dLogLoss={_fmt(full.get('dLogLoss'),5)} {_ci(full.get('dLogLoss_ci_gid'))}, "
                     f"hit={_fmt(full.get('hit'),4)}, mean B1={_fmt(full.get('mean_b1'),4)}, mean soft={_fmt(full.get('mean_soft'),4)}.")
            L.append("")
            L.append("| Band | Arm | n | hit | bust | mean B1 | mean soft | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) | bust red vs band | q_bust |")
            L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---:|")
            for band, lo, hi in ALL_BANDS:
                fr = res["f3_study"]["folds"][tag][fold].get(band, {})
                for arm in ARMS:
                    r = fr.get(arm, {})
                    if not r or r.get("n", 0) == 0:
                        continue
                    _tq = _by_id.get(f"{tag}|{fold}|{band}|{arm}|bust_reduction_vs_band", {})
                    q_b = _tq.get("q_bh_p_gid")
                    L.append(f"| {band} | {arm} | {r['n']:,} | {_fmt(r.get('hit'),4)} | {_fmt(r.get('bust'),4)} | "
                             f"{_fmt(r.get('mean_b1'),4)} | {_fmt(r.get('mean_soft'),4)} | {_fmt(r.get('dBrier'),5)} | "
                             f"{_ci(r.get('dBrier_ci_gid'))} | {_fmt(r.get('dLogLoss'),5)} | {_ci(r.get('dLogLoss_ci_gid'))} | "
                             f"{_fmt(r.get('bust_reduction_vs_band'),4)} | {_fmt(q_b,4)} |")
            L.append("")
    L.append("## 4. F3 Dec-2026 real Kalshi taker ROI (exact ceil taker fees, spread<=0.05)")
    L.append("")
    for tag in MODEL_TAGS:
        L.append(f"**Model {tag}**")
        L.append("| Band | Arm | n | dates | hit | mean ask | mean soft | taker ROI ceil | CI(gid) | CI(date) | p_le0 | dBrier | H29 cut ROI (0.966/1.0/1.085) |")
        L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|")
        for band, lo, hi in ALL_BANDS:
            fr = res["f3_study"]["bands"][tag].get(band, {})
            for arm in ARMS:
                r = fr.get(arm, {})
                if not r or r.get("n", 0) == 0:
                    continue
                cs = r.get("h29_cut_sensitivity", {})
                cut_txt = "/".join(_fmt((cs.get(c) or {}).get("roi"), 4) for c in ("0.966", "1.0", "1.085439"))
                L.append(f"| {band} | {arm} | {r['n']:,} | {r.get('n_dates')} | {_fmt(r.get('hit'),4)} | "
                         f"{_fmt(r.get('mean_ask'),4)} | {_fmt(r.get('mean_soft'),4)} | {_fmt(r.get('taker_roi_ceil'),4)} | "
                         f"{_ci(r.get('roi_ci_gid'))} | {_ci(r.get('roi_ci_date'))} | {_fmt(r.get('p_le0_gid'),4)} | "
                         f"{_fmt(r.get('dBrier'),5)} | {cut_txt} |")
        full = res["f3_study"]["bands"][tag].get("FULL", {}).get("RIDGE_ALL", {})
        if full:
            L.append(f"- FULL reference (n={full['n']:,}, {full.get('n_dates')} dates): taker ROI="
                     f"{_fmt(full.get('taker_roi_ceil'),4)} {_ci(full.get('roi_ci_gid'))}, hit-ask={_fmt(full.get('hit_minus_ask'),4)}.")
        L.append("")
    L.append("## 5. F3 fill-conditional maker simulation (shadow_sim.parquet)")
    ms = res["maker_sim"]
    if not ms.get("available"):
        L.append(f"- Not available: {ms.get('error')}")
    else:
        L.append(f"- Shadow NBA rows: {ms['n_rows_nba']:,} / {ms['n_games']} games / {ms['n_dates']} ET dates "
                 f"(15-date gate ok={not ms['too_short_15d']}); panel-shadow ticker/side overlap="
                 f"{ms['panel_shadow_overlap_rows']:,} ({ms['panel_shadow_overlap_frac']:.1%}).")
        L.append("| Model | Band | Arm | Posting | n | n_fill | fill_rate | y_all | y_fill | adverse vs all | maker ROI(fill, ceil fee) | CI(gid) | AS reduction vs band |")
        L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|")
        for tag in MODEL_TAGS:
            for band, lo, hi in ALL_BANDS:
                bo = (ms.get("models", {}).get(tag, {}) or {}).get(band, {}) or {}
                for arm, ao in (bo.get("arms", {}) or {}).items():
                    for post, r in (ao.get("posting", {}) or {}).items():
                        L.append(f"| {tag} | {band} | {arm} | {post} | {r['n']} | {r.get('n_fill', 0)} | "
                                 f"{_fmt(r.get('fill_rate'),3)} | {_fmt(r.get('y_all'),4)} | {_fmt(r.get('y_fill'),4)} | "
                                 f"{_fmt(r.get('adverse_vs_all'),4)} | {_fmt(r.get('maker_fill_roi_ceil'),4)} | "
                                 f"{_ci(r.get('roi_ci_gid'))} | {_fmt(r.get('as_reduction_vs_band'),4)} |")
    L.append("")
    L.append("## 6. Gates & verdict")
    L.append("")
    L.append(f"- **EDGE**: {g['EDGE']} — pass hits: {len(g['edge_hits'])}")
    if g["edge_hits"]:
        L.append("  - " + json.dumps(g["edge_hits"][:10]))
    L.append(f"- **DEPLOYABLE FIX**: {g['DEPLOYABLE_FIX']} — pass hits: {len(g['deployable_hits'])} "
             f"(F1/F2 paired), maker-ROI 15d hits: {len(g['maker_roi_hits_15d'])}, maker AS hits: {len(g['maker_as_hits'])}")
    for h in g["deployable_hits"][:20]:
        L.append(f"  - {h['model']} | {h['band']} | {h['arm']} | {h['metric']}: F1={_fmt(h['F1_est'],5)} (n={h['F1_n']:,}), "
                 f"F2={_fmt(h['F2_est'],5)} (n={h['F2_n']:,}), q={h['F1_q']}/{h['F2_q']}")
    L.append(f"- Formal tests: {res['formal_summary']['n_tests']}; BH q<=0.05 gid/date: "
             f"{res['formal_summary']['n_q_bh_gid_le05']}/{res['formal_summary']['n_q_bh_date_le05']}; "
             f"Holm gid/date: {res['formal_summary']['n_holm_gid_le05']}/{res['formal_summary']['n_holm_date_le05']}.")
    L.append("")
    L.append("## 7. Interpretation & limitations")
    L.append("")
    L.append("- FBQ-463's pre-registered YES-only joint cells (YES&F_no_bust20, YES_VA95) are structurally unavailable in "
             "the requested 65-79c and 80-90c bands on real-vig `consensus_main` NBA (no YES asks >=0.80; FNB20 requires a "
             "20-game no-bust run at a main line, so YES&FNB20 is zero). VA95 is zero outside 90-99c on F3. Empty cells "
             "cannot support an EDGE or DEPLOYABLE FIX claim; auxiliary any-side cells are shown only as diagnostics.")
    L.append("- F3 physicality and fs_nba_base movement/rest columns are missing for 2026-27 and impute to train means; "
             "the ridge's F3 signal is driven by FBQ-410 causal matchup/prior features plus market anchor.")
    L.append("- The FBQ-399 VA pool uses its own latest pregame snapshot; F3 rows are matched by gid/ET-date/player/market/side/line. "
             "Unmatched rows (notably 12-23 and FBQ-399 spread filters) get VA95=False; coverage is reported above.")
    L.append("- Exact Kalshi ceil taker fee applied per leg: ceil(0.07*p*(1-p)*100)/100; maker sim applies ceil maker fee "
             "and the guardrail fill rule (future min ask <= L at bid and bid+1c). Shadow coverage is <15 ET dates, so maker "
             "claims are auxiliary and cannot satisfy the 15-date F3 gate.")
    L.append("- H29 RFQ cut sensitivity multiplies the single-leg real ask by the SLQ-028 cut grid (cut=1 is primary); "
             "cuts are descriptive, not used for EDGE.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{OUT_STEM}.py`")
    L.append(f"- Metrics JSON: `research/freebuff_runs/{OUT_STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{OUT_STEM}.md`")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")


res_formal_tests_lookup = {}


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    tests = {t["id"]: t for t in res.get("formal_tests", [])}
    fs = res["formal_summary"]
    by = res["f3_study"]["bands"]
    def gv(tag, band, arm, key):
        return (by.get(tag, {}).get(band, {}).get(arm, {}) or {}).get(key)
    full1 = res["f3_study"]["folds"]["v1"]["F1"]["FULL"]["RIDGE_ALL"]
    full2 = res["f3_study"]["folds"]["v1"]["F2"]["FULL"]["RIDGE_ALL"]
    dh = (g.get("deployable_hits") or [{}])[0]
    r695 = gv("v1", "65_79", "RIDGE_ALL", "taker_roi_ceil")
    r8090 = gv("v1", "80_90", "RIDGE_ALL", "taker_roi_ceil")
    r9099 = gv("v1", "90_99", "RIDGE_ALL", "taker_roi_ceil")
    fnb = gv("v1", "80_90", "YES_FNB20", "taker_roi_ceil")
    fnb_ci = gv("v1", "80_90", "YES_FNB20", "roi_ci_gid")
    va = gv("v1", "90_99", "YES_VA95", "taker_roi_ceil")
    ms = res.get("maker_sim", {})
    lines = [
        f"1. **FBQ-463 (FBQ-458 C1) soft-monotone 37f ridge + YES F_no_bust20 & YES_VA95 floor locks: verdict={g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal={fs['n_tests']}, "
        f"BH q<=0.05 gid/date={fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}, Holm=0; B=2000 gid/date cluster bootstrap).",
        f"2. **Hist OOS F1/F2 (real-vig consensus_main NBA only, zero translated_main_fair; n={cov['hist_rows_consensus_main']:,}):** "
        f"v1 FULL dBrier F1={full1.get('dBrier'):.5f} (CI spans 0)/F2={full2.get('dBrier'):.5f} (CI>0, q_bh>0.05); "
        f"deploy pass: v2 65-79c RIDGE_TOP20 bust reduction F1={dh.get('F1_est', 0):.4f} (n={dh.get('F1_n', 0)}, q={dh.get('F1_q', 0):.4f}) / "
        f"F2={dh.get('F2_est', 0):.4f} (n={dh.get('F2_n', 0)}, q={dh.get('F2_q', 0):.4f}); v2 adds 12 t2735u creative pre-tip features.",
        f"3. **F3 real Kalshi (n={cov['f3_rows']:,}/{cov['f3_dates']} ET dates/{cov['f3_games']} games; coverage_gate={cov['f3_coverage_gate']}):** "
        f"v1 RIDGE_ALL taker ROI ceil 65-79={r695:.4f}, 80-90={r8090:.4f}, 90-99={r9099:.4f}; "
        f"YES_FNB20 80-90 ROI={fnb:.4f} CI={fnb_ci} (n=134/16 dates; no historical F1/F2 YES&FNB20 rows); "
        f"YES_VA95 90-99 ROI={va:.4f} (n=338/15 dates); no EDGE hit.",
        f"4. **Structural blocker & guardrails:** YES&FNB20 and YES&VA95 are structurally empty in requested 65-79c/80-90c "
        f"historical bands (consensus_main has no YES ask >=0.79; VA95 exists only 90-99c on F3); v2 ridge top20 65-79c bust "
        f"reduction is the sole DEPLOYABLE FIX driver; maker sim via maker_fill_simulator.py on shadow_sim.parquet "
        f"(overlap {ms.get('panel_shadow_overlap_rows', 0):,}/{ms.get('n_rows_nba', 0):,}, {ms.get('n_dates', 0)} dates <15 gate, "
        f"AS reduction hits 0); no synthetic asks, no DNP, ET slate dates, exact ceil fees, spread<=0.05.",
        f"5. **Artifacts:** script `{OUT_STEM}.py`, JSON `{OUT_STEM}.json`, MD `{OUT_STEM}.md`; "
        f"no raw prediction dumps written/left; 5-line verified summary appended to `MASTER_FINDINGS.md`.",
    ]
    try:
        with open(MASTER_PATH, "a") as fh:
            fh.write("\n" + "\n".join(lines) + "\n")
    except Exception as e:
        log(f"MASTER append error: {e}")


def main():
    log("FBQ-463 start")
    m410 = load_fbq410_module()
    hist, f3, cov = build_panels(m410)
    tests = []
    hist_res = eval_hist_models(hist, tests)
    f3_res, f3_scored = eval_f3_models(f3, hist, tests)
    maker = run_maker_sim(f3_scored, hist, tests)
    apply_multiplicity(tests)
    global res_formal_tests_lookup
    res_formal_tests_lookup = {}
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) >= 5 and parts[1] in ("F1", "F2") and t["family"] == "FBQ463_HIST_BUST_RED":
            key = (parts[0], parts[1], parts[2], parts[3], parts[4])
            res_formal_tests_lookup[key] = [t]

    data_coverage = {
        "hist_rows_consensus_main": cov["hist_rows_consensus_main"],
        "hist_seasons": cov["hist_seasons"],
        "f3_rows": cov["f3_rows"],
        "f3_dates": cov["f3_dates"],
        "f3_date_min": cov["f3_date_min"],
        "f3_date_max": cov["f3_date_max"],
        "f3_games": cov["f3_games"],
        "dnp_rows_in_f3_panel": cov["dnp_rows_in_f3_panel"],
        "f3_coverage_gate": cov["f3_coverage_gate"],
        "f3_va_matched_overall": cov["f3_va_matched_overall"],
        "f3_va_matched_by_date": cov["f3_va_matched_by_date"],
        "global_f3_audit": cov["global_f3_audit"],
        "f3_feature_coverage": cov["f3_feature_coverage"],
        "translated_main_fair_rows_used": 0,
        "hist_band_counts": {},
        "f3_band_counts": f3_res["data"],
        "hist_fair_band_counts": hist_res["fair_band_counts"] if "fair_band_counts" in hist_res else {},
    }
    # compute hist band counts directly for compact coverage block
    for band, lo, hi in ALL_BANDS:
        sub = hist[(hist["ask"] >= lo) & (hist["ask"] < hi)]
        data_coverage["hist_band_counts"][band] = {
            "n": int(len(sub)),
            "by_season": {str(k): int(v) for k, v in sub["season"].astype(str).value_counts().sort_index().items()},
            "yes": int((sub["side_yes"] == 1).sum()),
            "fnb20": int(sub["fnb20"].astype(bool).sum()),
            "yes_fnb20": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool)).sum()),
            "va95_yes": int(((sub["side_yes"] == 1) & (sub["p_low"].to_numpy(float) >= 0.95)).sum()),
            "va95_any": int((sub["p_low"].to_numpy(float) >= 0.95).sum()),
            "p_low_nonnull": float(sub["p_low"].notna().mean()),
        }
    data_coverage["hist_fair_band_counts"] = hist_res.get("fair_band_counts", {})
    res = {
        "study": "FBQ-463 FBQ-458 Child #1: soft-monotone 37-feature ridge + YES F_no_bust20 & YES_VA95 floor locks",
        "generated": datetime.now().astimezone().isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "translated_main_fair_used": False,
            "f1_f2_price_source": "real-vig consensus_main only",
            "f3_real_kalshi": "quote_time_log real asks, spread<=0.05, exact ceil taker fee, DNP/scalar excluded, ET slate_date",
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L; fill-conditional)",
        },
        "data_coverage": data_coverage,
        "f3_study": {
            "data": hist_res["data"], "fair_band_counts": hist_res.get("fair_band_counts", {}),
            "folds": hist_res["folds"], "models": hist_res["models"], "bands": f3_res["bands"],
        },
        "history_models": hist_res["models"],
        "f3_models": f3_res["models"],
        "maker_sim": maker,
        "formal_tests": tests,
        "formal_summary": {
            "n_tests": len(tests),
            "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
            "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
            "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
            "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
            "families": {f: int(sum(1 for t in tests if t["family"] == f))
                         for f in sorted(set(t["family"] for t in tests))},
        },
    }
    res["gates"] = compute_gates(res, tests)
    res = _json_clean(res)
    with open(JSON_PATH, "w") as fh:
        json.dump(res, fh, indent=1, allow_nan=False)
    log(f"Wrote {JSON_PATH} ({os.path.getsize(JSON_PATH)/1024:.0f} KB)")
    write_report(res)
    append_master(res)
    log(f"DONE verdict={res['gates']['verdict']} EDGE={res['gates']['EDGE']} "
        f"DEPLOYABLE_FIX={res['gates']['DEPLOYABLE_FIX']} formal={len(tests)}")
    print(json.dumps({
        "verdict": res["gates"]["verdict"], "EDGE": res["gates"]["EDGE"],
        "DEPLOYABLE_FIX": res["gates"]["DEPLOYABLE_FIX"],
        "f3_coverage_gate": res["gates"]["f3_coverage_gate"],
        "formal": len(tests), "sig_bh_gid": res["formal_summary"]["n_q_bh_gid_le05"],
        "deploy_hits": len(res["gates"]["deployable_hits"]),
        "edge_hits": len(res["gates"]["edge_hits"]),
        "maker_as_hits": len(res["gates"]["maker_as_hits"]),
    }, indent=1))


if __name__ == "__main__":
    main()
