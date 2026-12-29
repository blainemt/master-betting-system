#!/usr/bin/env python3
"""Independent F3 Real-Kalshi Shadow Audit of CoS-071 / FBQ-458 (NBA Physicality Backfill 1cf9b7b80).

Paper-only, zero live wiring, read-only inputs, memory-lean.
Follows CoS-064 & CoS-065 guardrails:
  - Zero ROI claims from translated_main_fair (probability/training only).
  - Exact Matchup Engineer join spec: F1/F2 on (gid, pid), F3 on (slate_date, pid).
  - Exact Kalshi taker ceil fee ceil(7*ask*(1-ask))/100 (cont alongside) and maker ceil fee ceil(1.75*L*(1-L))/100.
  - B=2000 game- and date-clustered bootstrap 95% CIs, BH & Holm multiplicity.
"""
from __future__ import annotations

import gc
import importlib.util
import json
import math
import os
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT_DIR = ROOT / "research/model_researcher/cos071_fbq458_f3_audit_2026-12-25"
OUT_DIR.mkdir(parents=True, exist_ok=True)

FBQ458_PATH = ROOT / "research/freebuff_runs/fbq458_soft_rescue_fbq402_audit.py"
PHYS_PATH = ROOT / "research/matchup_features/physicality/nba_physicality.parquet"
PHYS_2627_PATH = ROOT / "research/matchup_features/physicality/nba_physicality_2026_27.parquet"
NBA_BASE_PATH = None  # resolved from m458.NBA_BASE_PATH
SHADOW_SIM_PATH = ROOT / "research/freebuff_runs/fbq404_work/shadow_sim.parquet"

SEED = 20261225
B_BOOT = 2000

FBQ458_PHYS_COLS = [
    "nba_phys_size_vs_opp_fc",
    "nba_phys_rim_x_soft_rim",
    "nba_phys_oreb_x_opp_weak_dreb",
    "nba_phys_contact_x_soft_interior",
    "nba_p_rim_share_prior",
    "nba_p_fta36_prior",
    "nba_p_pf36_prior",
    "nba_phys_foul_trouble_risk",
    "nba_p_ftr_prior",
]

ASK_BANDS = [
    ("all_80_99", 0.80, 0.9901),
    ("80_85", 0.80, 0.85),
    ("85_90", 0.85, 0.90),
    ("90_95", 0.90, 0.95),
    ("ge_95", 0.95, 0.9901),
    ("80_90", 0.80, 0.90),
]


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')} | RSS {rss_mb():.0f}MB] {msg}", flush=True)


def safe(x, nd=6):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    if not math.isfinite(v):
        return None
    return round(v, nd)


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def fee_taker_cont(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return 0.07 * p * (1.0 - p)


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(1.75 * p * (1.0 - p) - 1e-12) / 100.0


def _cluster_codes(cl):
    _, codes = np.unique(np.asarray(cl, dtype=str), return_inverse=True)
    return codes, int(codes.max() + 1) if len(codes) else 0


def boot_mean(vals, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    vals = np.asarray(vals, dtype=float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    cl = np.asarray(cl)[ok]
    n = len(vals)
    if n == 0:
        return {"mean": None, "ci95": None, "p": None, "n": 0, "n_cl": 0}
    est = float(vals.mean())
    codes, k = _cluster_codes(cl)
    if k < 2:
        return {"mean": safe(est), "ci95": [safe(est), safe(est)], "p": None, "n": n, "n_cl": k}
    sums = np.bincount(codes, weights=vals, minlength=k)
    cnts = np.bincount(codes, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    b_vals = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    lo, hi = np.percentile(b_vals, [2.5, 97.5])
    if direction == "gt0":
        p = float((np.sum(b_vals <= 0.0) + 1.0) / (B + 1.0))
    else:
        p = float((np.sum(b_vals >= 0.0) + 1.0) / (B + 1.0))
    return {"mean": safe(est), "ci95": [safe(lo), safe(hi)], "p": safe(p), "n": n, "n_cl": k}


def boot_ratio(profit, cost, cl, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    ok = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    profit, cost, cl = profit[ok], cost[ok], np.asarray(cl)[ok]
    n = len(profit)
    if n == 0:
        return {"roi": None, "ci95": None, "p_le0": None, "n": 0, "n_cl": 0}
    est = float(profit.sum() / cost.sum())
    codes, k = _cluster_codes(cl)
    if k < 2:
        return {"roi": safe(est), "ci95": [safe(est), safe(est)], "p_le0": None, "n": n, "n_cl": k}
    sp = np.bincount(codes, weights=profit, minlength=k)
    sc = np.bincount(codes, weights=cost, minlength=k)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    b_roi = sp[idx].sum(axis=1) / np.maximum(sc[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(b_roi, [2.5, 97.5])
    p_le0 = float((np.sum(b_roi <= 0.0) + 1.0) / (B + 1.0))
    return {"roi": safe(est), "ci95": [safe(lo), safe(hi)], "p_le0": safe(p_le0), "n": n, "n_cl": k}


def boot_diff_means(vals_a, cl_a, vals_b, cl_b, B=B_BOOT, seed=SEED, direction="lt0"):
    """Cluster-aligned difference mean(A) - mean(B) over union of clusters."""
    va = np.asarray(vals_a, dtype=float); ca = np.asarray(cl_a, dtype=str)
    vb = np.asarray(vals_b, dtype=float); cb = np.asarray(cl_b, dtype=str)
    oka = np.isfinite(va); okb = np.isfinite(vb)
    va, ca = va[oka], ca[oka]
    vb, cb = vb[okb], cb[okb]
    if len(va) == 0 or len(vb) == 0:
        return {"diff": None, "ci95": None, "p": None}
    est = float(va.mean() - vb.mean())
    all_cl = np.unique(np.concatenate([ca, cb]))
    k = len(all_cl)
    if k < 2:
        return {"diff": safe(est), "ci95": [safe(est), safe(est)], "p": None}
    cmap = {c: i for i, c in enumerate(all_cl)}
    ia = np.array([cmap[c] for c in ca], dtype=int)
    ib = np.array([cmap[c] for c in cb], dtype=int)
    sa = np.bincount(ia, weights=va, minlength=k); na = np.bincount(ia, minlength=k).astype(float)
    sb = np.bincount(ib, weights=vb, minlength=k); nb = np.bincount(ib, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    na_b = na[idx].sum(axis=1); nb_b = nb[idx].sum(axis=1)
    ok = (na_b > 0) & (nb_b > 0)
    if ok.sum() < 50:
        return {"diff": safe(est), "ci95": None, "p": None}
    diffs = (sa[idx][ok].sum(axis=1) / na_b[ok]) - (sb[idx][ok].sum(axis=1) / nb_b[ok])
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    if direction == "lt0":
        p = float((np.sum(diffs >= 0.0) + 1.0) / (len(diffs) + 1.0))
    else:
        p = float((np.sum(diffs <= 0.0) + 1.0) / (len(diffs) + 1.0))
    return {"diff": safe(est), "ci95": [safe(lo), safe(hi)], "p": safe(p)}


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    res = np.empty(m)
    res[order] = q
    out[ok] = res
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    adj = ranked * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    adj = np.clip(adj, 0.0, 1.0)
    res = np.empty(m)
    res[order] = adj
    out[ok] = res
    return out


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def eval_subset(df_sub: pd.DataFrame, df_base: pd.DataFrame | None, seed_off: int, formal_tests: list | None = None, label: str = ""):
    n = len(df_sub)
    if n == 0:
        return {"n": 0}
    y = df_sub["y"].to_numpy(dtype=float)
    ask = np.clip(df_sub["ask"].to_numpy(dtype=float), 0.01, 0.99)
    b1 = np.clip(df_sub["fair_b1"].to_numpy(dtype=float), 0.005, 0.995)
    ps = np.clip(df_sub["p_soft"].to_numpy(dtype=float), 0.005, 0.995)
    gid = df_sub["gid"].astype(str).to_numpy()
    date = df_sub["date"].astype(str).str[:10].to_numpy()

    f_ceil = fee_taker_ceil(ask)
    f_cont = fee_taker_cont(ask)
    cost_ceil = ask + f_ceil
    prof_ceil = y - cost_ceil
    cost_cont = ask + f_cont
    prof_cont = y - cost_cont

    brier_b1_vec = (b1 - y) ** 2
    brier_s_vec = (ps - y) ** 2
    dbrier_vec = brier_b1_vec - brier_s_vec  # >0 means soft beats B1

    ll_b1_vec = -(y * np.log(b1) + (1.0 - y) * np.log(1.0 - b1))
    ll_s_vec = -(y * np.log(ps) + (1.0 - y) * np.log(1.0 - ps))
    dll_vec = ll_b1_vec - ll_s_vec  # >0 means soft beats B1

    roi_g = boot_ratio(prof_ceil, cost_ceil, gid, B_BOOT, SEED + seed_off)
    roi_d = boot_ratio(prof_ceil, cost_ceil, date, B_BOOT, SEED + seed_off + 1)
    roi_cont_g = boot_ratio(prof_cont, cost_cont, gid, B_BOOT, SEED + seed_off + 2)
    ex_b1_g = boot_mean(y - b1, gid, B_BOOT, SEED + seed_off + 3, "gt0")
    ex_b1_d = boot_mean(y - b1, date, B_BOOT, SEED + seed_off + 4, "gt0")
    db_g = boot_mean(dbrier_vec, gid, B_BOOT, SEED + seed_off + 5, "gt0")
    db_d = boot_mean(dbrier_vec, date, B_BOOT, SEED + seed_off + 6, "gt0")
    dll_g = boot_mean(dll_vec, gid, B_BOOT, SEED + seed_off + 7, "gt0")
    dll_d = boot_mean(dll_vec, date, B_BOOT, SEED + seed_off + 8, "gt0")

    rec = {
        "n": int(n),
        "n_games": int(df_sub["gid"].nunique()),
        "n_dates": int(df_sub["date"].nunique()),
        "n_yes": int((df_sub["side_yes"] == 1).sum()),
        "n_no": int((df_sub["side_yes"] == 0).sum()),
        "hit": safe(y.mean()),
        "bust": safe(1.0 - y.mean()),
        "mean_ask": safe(ask.mean()),
        "mean_b1_mid": safe(b1.mean()),
        "mean_soft": safe(ps.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "excess_vs_b1": ex_b1_g["mean"],
        "excess_vs_b1_ci_gid": ex_b1_g["ci95"],
        "excess_vs_b1_ci_date": ex_b1_d["ci95"],
        "excess_vs_b1_p_gid": ex_b1_g["p"],
        "excess_vs_b1_p_date": ex_b1_d["p"],
        "brier_b1": safe(brier_b1_vec.mean()),
        "brier_soft": safe(brier_s_vec.mean()),
        "dBrier": db_g["mean"],
        "dBrier_ci_gid": db_g["ci95"],
        "dBrier_ci_date": db_d["ci95"],
        "dBrier_p_gid": db_g["p"],
        "dBrier_p_date": db_d["p"],
        "ll_b1": safe(ll_b1_vec.mean()),
        "ll_soft": safe(ll_s_vec.mean()),
        "dLogLoss": dll_g["mean"],
        "dLogLoss_ci_gid": dll_g["ci95"],
        "dLogLoss_ci_date": dll_d["ci95"],
        "dLogLoss_p_gid": dll_g["p"],
        "dLogLoss_p_date": dll_d["p"],
        "roi_ceil": roi_g["roi"],
        "roi_ceil_ci_gid": roi_g["ci95"],
        "roi_ceil_ci_date": roi_d["ci95"],
        "roi_ceil_p_gid": roi_g["p_le0"],
        "roi_ceil_p_date": roi_d["p_le0"],
        "roi_cont": roi_cont_g["roi"],
        "roi_cont_ci_gid": roi_cont_g["ci95"],
    }

    if df_base is not None and len(df_base) > 0:
        yb = df_base["y"].to_numpy(dtype=float)
        askb = np.clip(df_base["ask"].to_numpy(dtype=float), 0.01, 0.99)
        gb = df_base["gid"].astype(str).to_numpy()
        db = df_base["date"].astype(str).str[:10].to_numpy()
        dbust_g = boot_diff_means(1.0 - y, gid, 1.0 - yb, gb, B_BOOT, SEED + seed_off + 9, "lt0")
        dbust_d = boot_diff_means(1.0 - y, date, 1.0 - yb, db, B_BOOT, SEED + seed_off + 10, "lt0")
        rec["ask_shift_vs_base"] = safe(ask.mean() - askb.mean())
        rec["base_bust"] = safe(1.0 - yb.mean())
        rec["dBust_vs_base"] = dbust_g["diff"]
        rec["dBust_ci_gid"] = dbust_g["ci95"]
        rec["dBust_ci_date"] = dbust_d["ci95"]
        rec["dBust_p_gid"] = dbust_g["p"]
        rec["dBust_p_date"] = dbust_d["p"]

    if formal_tests is not None and label:
        formal_tests.append({
            "id": f"{label}|roi_ceil", "metric": "roi_ceil", "est": rec["roi_ceil"],
            "p_gid": rec["roi_ceil_p_gid"], "p_date": rec["roi_ceil_p_date"], "n": n
        })
        formal_tests.append({
            "id": f"{label}|excess_vs_b1", "metric": "excess_vs_b1", "est": rec["excess_vs_b1"],
            "p_gid": rec["excess_vs_b1_p_gid"], "p_date": rec["excess_vs_b1_p_date"], "n": n
        })
        formal_tests.append({
            "id": f"{label}|dBrier", "metric": "dBrier", "est": rec["dBrier"],
            "p_gid": rec["dBrier_p_gid"], "p_date": rec["dBrier_p_date"], "n": n
        })
        if "dBust_vs_base" in rec:
            formal_tests.append({
                "id": f"{label}|dBust_vs_base", "metric": "dBust_vs_base", "est": rec["dBust_vs_base"],
                "p_gid": rec["dBust_p_gid"], "p_date": rec["dBust_p_date"], "n": n
            })
    return rec


def select_top_pct(df: pd.DataFrame, col: str, pct: float) -> pd.DataFrame:
    if len(df) == 0:
        return df.iloc[0:0]
    k = max(1, int(round(len(df) * pct / 100.0)))
    vals = df[col].to_numpy(dtype=float)
    ordr = np.argsort(-vals, kind="mergesort")
    return df.iloc[ordr[:k]]


def main():
    t0 = time.time()
    log("Starting CoS-071 / FBQ-458 Independent F3 Real-Kalshi Shadow Audit...")

    # ------------------------------------------------------------------
    # STEP 1: Independent Physicality Parquet & Causality Verification
    # ------------------------------------------------------------------
    phys_full = pd.read_parquet(PHYS_PATH)
    phys_2627 = pd.read_parquet(PHYS_2627_PATH)
    phys_feature_cols = [c for c in phys_full.columns if c.startswith("nba_")]

    # Check uniqueness, monotonicity, nulls
    unique_gid_pid = bool(not phys_full.duplicated(["gid", "pid"]).any())
    unique_sd_pid = bool(not phys_full.duplicated(["slate_date", "pid"]).any())
    nulls_all = int(phys_full[phys_feature_cols].isna().sum().sum())
    nulls_2627 = int(phys_2627[phys_feature_cols].isna().sum().sum())
    nulls_458 = int(phys_full[FBQ458_PHYS_COLS].isna().sum().sum())

    # Independent causality check on 2026-27:
    # 1) For n_prior_p == 0 rows, prior rates should be constant (domain priors, std == 0)
    first_g = phys_2627[phys_2627["n_prior_p"] == 0]
    prior_rate_cols = ["nba_p_rim_share_prior", "nba_p_ftr_prior", "nba_p_fta36_prior", "nba_p_oreb36_prior", "nba_p_pf36_prior"]
    first_game_stds = {c: safe(float(first_g[c].std()), 8) for c in prior_rate_cols}
    first_game_exact = all((v is not None and v == 0.0) for v in first_game_stds.values())

    # 2) Check n_prior_p monotonicity per player in 2026-27
    p26_sorted = phys_2627.sort_values(["pid", "slate_date"])
    diffs = p26_sorted.groupby("pid")["n_prior_p"].diff().dropna()
    n_prior_strictly_inc = bool((diffs == 1).all())

    phys_audit = {
        "full_shape": list(phys_full.shape),
        "slice_2627_shape": list(phys_2627.shape),
        "date_min": str(phys_full["slate_date"].min()),
        "date_max": str(phys_full["slate_date"].max()),
        "slice_2627_dates": [str(phys_2627["slate_date"].min()), str(phys_2627["slate_date"].max())],
        "n_phys_cols": len(phys_feature_cols),
        "unique_gid_pid": unique_gid_pid,
        "unique_slate_date_pid": unique_sd_pid,
        "nulls_all_phys": nulls_all,
        "nulls_2627_phys": nulls_2627,
        "nulls_fbq458_9_cols": nulls_458,
        "first_game_n": int(len(first_g)),
        "first_game_prior_stds": first_game_stds,
        "first_game_prior_exact": first_game_exact,
        "n_prior_strictly_inc_by_1": n_prior_strictly_inc,
        "dec25_pretip_rows": int((phys_2627["is_pretip"] == 1).sum()),
    }
    log(f"Physicality parquet verified: {phys_full.shape}, nulls={nulls_all}, first_game_exact={first_game_exact}, inc_by_1={n_prior_strictly_inc}")

    # ------------------------------------------------------------------
    # STEP 2: Load FBQ-458 & FBQ-410 modules, build panels & verify F3 join
    # ------------------------------------------------------------------
    m458 = load_module("fbq458_mod", FBQ458_PATH)
    m410 = m458.load_fbq410_module()

    log("Building FBQ-410 causal player/team histories & panels...")
    box_p, box_team = m410.parse_nba_box_et()
    maps = m410.build_player_history(box_p)
    lookup = m410.build_team_lookup(box_p, box_team, maps)

    # Historical training panel (2023-24..2025-26 translated_main_fair [0.80, 0.99], PROBABILITY/FIT ONLY - NO ROI)
    hist_alt = m410.load_hist_alt_legs(maps, lookup)
    hist_alt = hist_alt[(hist_alt["fair_b1"] >= 0.80) & (hist_alt["fair_b1"] <= 0.99) & hist_alt["y"].isin([0, 1])].copy()
    raw_keep = [
        "gid", "pid", "date", "season", "stat", "side_yes", "y", "fair_b1", "line",
        "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd", "prior_n", "prior_rate",
        "fnb20", "pace_match", "opp_oreb_allowed", "opp_dreb_pct", "opp_blk_per_2pa",
        "opp_2p_fg_pct", "opp_3pa_share", "opp_ast_per_fgm", "opp_c_short"
    ]
    hist_alt = hist_alt[[c for c in raw_keep if c in hist_alt.columns]].copy()
    gc.collect()

    # F3 real-Kalshi NBA panel
    res_map, n_scalar, n_other, global_audit_410 = m410.load_results_map()
    f3_nba, f3_meta = m410.build_f3_legs(box_p, maps, lookup, res_map)
    log(f"Loaded hist_alt={len(hist_alt)}, f3_nba={len(f3_nba)} ({f3_nba['date'].nunique()} dates, {f3_nba['gid'].nunique()} games)")

    # Verify 0 DNP leakage in F3 by checking box_p (played games only)
    box_played_keys = set(zip(box_p["date"].astype(str).str[:10], box_p["pid"].astype(str)))
    f3_keys = list(zip(f3_nba["date"].astype(str).str[:10], f3_nba["pid"].astype(str)))
    f3_in_box_played = sum(1 for k in f3_keys if k in box_played_keys)
    # Check ET slate_date integrity against Kalshi ticker date token (e.g. 26DEC15 -> 2026-12-15)
    et_mismatch = 0
    if "ticker" in f3_nba.columns:
        import re
        months = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
                  "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}
        for tk, dt in zip(f3_nba["ticker"].astype(str), f3_nba["date"].astype(str).str[:10]):
            m = re.search(r"-(d{2})([A-Z]{3})(d{2})", tk)
            if m:
                t_dt = f"20{m.group(1)}-{months.get(m.group(2), '00')}-{m.group(3)}"
                if t_dt != dt:
                    et_mismatch += 1

    # Also check box_p game-t correlation with nba_p_fta36_prior on 2026-27 to double-check causality
    box_2627 = box_p[box_p["date"].astype(str).str[:10] >= "2026-10-20"].copy()
    box_2627["slate_date"] = box_2627["date"].astype(str).str[:10]
    box_2627["pid"] = box_2627["pid"].astype(str)
    del maps, lookup, box_p, box_team, res_map
    gc.collect()

    # Load fs_nba_base for historical enrichment
    base_cols = [
        "gid", "pid", "stat", "dvp_stat", "dvp_posg_pts", "dvp_posg_reb",
        "dvp_posg_ast", "dvp_posg_tpm", "pace_game", "blowout_proxy", "blowout_rate_prior",
        "altitude_visitor", "rest_days", "b2b", "three_in_four", "four_in_six",
        "games_last7", "travel_miles", "tz_shift", "opp_b2b", "rest_adv", "p_pf36",
        "z_mean", "prior_over_main", "spread_proxy_home"
    ]
    base = pd.read_parquet(m458.NBA_BASE_PATH, columns=base_cols).copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["stat"] = base["stat"].astype(str)
    base = base.drop_duplicates(["gid", "pid", "stat"])
    base = base.add_prefix("b_").rename(columns={"b_gid": "gid", "b_pid": "pid", "b_stat": "stat"})

    # Prepare physicality slices:
    # Hist joins on (gid, pid)
    phys_hist = phys_full[["gid", "pid"] + FBQ458_PHYS_COLS].copy()
    phys_hist["gid"] = phys_hist["gid"].astype(str)
    phys_hist["pid"] = phys_hist["pid"].astype(str)
    phys_hist = phys_hist.drop_duplicates(["gid", "pid"])

    # F3 joins on (slate_date -> date, pid) per HANDOFF_COS071_F3.md
    phys_f3 = phys_full[["slate_date", "pid"] + FBQ458_PHYS_COLS].copy()
    phys_f3["date"] = phys_f3["slate_date"].astype(str).str[:10]
    phys_f3["pid"] = phys_f3["pid"].astype(str)
    phys_f3 = phys_f3.drop(columns=["slate_date"]).drop_duplicates(["date", "pid"])
    del phys_full, phys_2627
    gc.collect()

    # Enrich hist_alt on (gid, pid)
    hist_e = m458.enrich_panel(hist_alt, base_cols, base, phys_hist)
    del hist_alt, phys_hist
    gc.collect()
    hist_e = m458.build_soft_features(hist_e)

    # Enrich F3 WITHOUT physicality (original FBQ-458 baseline where 2026-27 was 0% matched)
    f3_base = f3_nba.copy()
    f3_base["gid"] = f3_base["gid"].astype(str)
    f3_base["pid"] = f3_base["pid"].astype(str)
    f3_base["stat"] = f3_base["stat"].astype(str)
    f3_base["date"] = f3_base["date"].astype(str).str[:10]
    f3_base = f3_base.merge(base, on=["gid", "pid", "stat"], how="left")
    del base
    gc.collect()

    f3_no_phys = m458.build_soft_features(f3_base.copy())

    # Enrich F3 WITH physicality on (date, pid)
    f3_with_phys = f3_base.merge(phys_f3, on=["date", "pid"], how="left", suffixes=("", "_phys"))
    del phys_f3, f3_base
    gc.collect()

    # Check exact F3 physicality join coverage BEFORE build_soft_features
    f3_band_mask = (f3_with_phys["ask"] >= 0.80) & (f3_with_phys["ask"] <= 0.99)
    cov_all = {c: int(f3_with_phys[c].notna().sum()) for c in FBQ458_PHYS_COLS}
    cov_band = {c: int(f3_with_phys.loc[f3_band_mask, c].notna().sum()) for c in FBQ458_PHYS_COLS}
    n_f3_all = int(len(f3_with_phys))
    n_f3_band = int(f3_band_mask.sum())

    f3_join_audit = {
        "f3_all_rows": n_f3_all,
        "f3_band_80_99_rows": n_f3_band,
        "f3_dates": int(f3_with_phys["date"].nunique()),
        "f3_date_range": [str(f3_with_phys["date"].min()), str(f3_with_phys["date"].max())],
        "f3_games": int(f3_with_phys["gid"].nunique()),
        "matched_all_min": min(cov_all.values()),
        "matched_all_pct": safe(100.0 * min(cov_all.values()) / max(n_f3_all, 1), 4),
        "matched_band_min": min(cov_band.values()),
        "matched_band_pct": safe(100.0 * min(cov_band.values()) / max(n_f3_band, 1), 4),
        "zero_nulls_on_band": bool(min(cov_band.values()) == n_f3_band),
        "f3_in_box_played": int(f3_in_box_played),
        "f3_dnp_leakage_rows": int(n_f3_all - f3_in_box_played),
        "et_slate_date_ticker_mismatches": int(et_mismatch),
    }
    log(f"F3 join verified: all={f3_join_audit['matched_all_min']}/{n_f3_all} ({f3_join_audit['matched_all_pct']}%), "
        f"[0.80,0.99]={f3_join_audit['matched_band_min']}/{n_f3_band} ({f3_join_audit['matched_band_pct']}%), "
        f"DNP_leak={f3_join_audit['f3_dnp_leakage_rows']}, ET_mismatch={et_mismatch}")

    f3_with_phys = m458.build_soft_features(f3_with_phys)

    # ------------------------------------------------------------------
    # STEP 3: Fit exact FBQ-458 F3 model (2023-24..2025-26) + ablations
    # ------------------------------------------------------------------
    log("Fitting exact FBQ-458 per-stat L2 monotone ridge on 2023-24..2025-26...")
    train_all = hist_e[hist_e["season"].astype(str).isin(["2023-24", "2024-25", "2025-26"])]
    models_all, pooled_all = m458.fit_soft_models(train_all, m458.SOFT_FEATS)
    p_tr_all = m458.score_soft(train_all, models_all, pooled_all)
    thr_train = {f"q{100 - d}": float(np.nanquantile(p_tr_all, 1.0 - d / 100.0)) for d in [5, 10, 20]}

    # Inspect fitted coefficients for physicality features vs f_logit_b1
    feat_names = m458.SOFT_FEATS
    coef_summary = {}
    for st, m in list(models_all.items()) + [("pooled", pooled_all)]:
        if m is None or m.get("model") is None:
            continue
        w = m["model"]["coef"]
        tot = float(np.sum(w)) if np.sum(w) > 0 else 1.0
        phys_idx = [i for i, f in enumerate(feat_names) if f.startswith("f_phys_") or f == "f_foul_draw_x"]
        coef_summary[st] = {
            "coef_sum": safe(tot, 5),
            "f_logit_b1": safe(float(w[0]), 5),
            "f_logit_b1_share": safe(float(w[0]) / tot, 4),
            "phys_sum": safe(float(sum(w[i] for i in phys_idx)), 5),
            "phys_share": safe(float(sum(w[i] for i in phys_idx)) / tot, 4),
            "top5_feats": sorted([(feat_names[i], safe(float(w[i]), 5)) for i in range(len(feat_names))],
                                 key=lambda x: -x[1])[:8],
            "phys_coefs": {feat_names[i]: safe(float(w[i]), 5) for i in phys_idx},
        }
    log(f"Pooled model f_logit_b1 share = {coef_summary['pooled']['f_logit_b1_share']}, phys share = {coef_summary['pooled']['phys_share']}")

    # Score F3 WITH physicality and WITHOUT physicality
    f3_with_phys["p_soft"] = m458.score_soft(f3_with_phys, models_all, pooled_all)
    f3_with_phys["p_soft_nophys"] = m458.score_soft(f3_no_phys, models_all, pooled_all)
    f3_with_phys["p_soft_resid"] = f3_with_phys["p_soft"] - f3_with_phys["fair_b1"]
    f3_with_phys["p_soft_diff_phys"] = f3_with_phys["p_soft"] - f3_with_phys["p_soft_nophys"]

    # Also fit a 36-feature NON-MARKET monotone ridge (excluding f_logit_b1) to test pure physicality/matchup/history signal
    non_mkt_feats = [f for f in m458.SOFT_FEATS if f != "f_logit_b1"]
    models_nm, pooled_nm = m458.fit_soft_models(train_all, non_mkt_feats)
    # score non-market
    out_nm = np.full(len(f3_with_phys), np.nan)
    st_arr = f3_with_phys["stat"].astype(str).to_numpy()
    for st in m458.STATS:
        mk = st_arr == st
        if not mk.any():
            continue
        m = models_nm.get(st) or pooled_nm
        Xs = m458.transform_X(f3_with_phys.loc[mk], non_mkt_feats, m["mu"], m["sd"])
        from scipy.special import expit
        out_nm[mk] = expit(Xs @ m["model"]["coef"] + m["model"]["intercept"])
    f3_with_phys["p_nonmkt"] = np.clip(out_nm, 0.005, 0.995)

    del hist_e, train_all, f3_no_phys
    gc.collect()

    # Restrict to F3 [0.80, 0.99] high-band
    band = f3_with_phys[(f3_with_phys["ask"] >= 0.80) & (f3_with_phys["ask"] <= 0.99)].copy()
    log(f"F3 [0.80, 0.99] band: n={len(band)} (YES={(band['side_yes']==1).sum()}, NO={(band['side_yes']==0).sum()})")

    # Compute CoS-065 arms on band (exact PREREG definitions):
    # F_no_bust20 = prior_n >= 10 & ever_busted_20 == 0  (in FBQ-410, fnb20 is exactly this!)
    # Let's verify fnb20 vs prior_n>=10
    band["arm_fnb20"] = (band["fnb20"].fillna(0) == 1) & (band["prior_n"].fillna(0) >= 10)
    cush = (band["prior_mean"] - band["line"]) / np.maximum(band["prior_sd"], 0.5)
    band["arm_sl_r4_yes"] = (band["side_yes"] == 1) & (cush >= 1.2) & (band["prior_min_mean"] >= 24.0)
    band["arm1_yes_fnb20"] = (band["side_yes"] == 1) & band["arm_fnb20"]

    formal_tests = []

    # ------------------------------------------------------------------
    # STEP 4: Full F3 Evaluation — Overall, Global Deciles, Equal-Ask Bands,
    #         YES vs NO, With vs Without Physicality, Residualized Score
    # ------------------------------------------------------------------
    log("Evaluating F3 overall, deciles, equal-ask bands, YES/NO, and tautology checks...")
    f3_eval = {
        "train_thresholds": {k: safe(v, 5) for k, v in thr_train.items()},
        "phys_vs_nophys_delta_summary": {
            "mean_abs_diff_p_soft": safe(float(np.abs(band["p_soft_diff_phys"]).mean()), 6),
            "p95_abs_diff_p_soft": safe(float(np.quantile(np.abs(band["p_soft_diff_phys"]), 0.95)), 6),
            "max_abs_diff_p_soft": safe(float(np.abs(band["p_soft_diff_phys"]).max()), 6),
            "corr_with_vs_nophys": safe(float(np.corrcoef(band["p_soft"], band["p_soft_nophys"])[0, 1]), 6),
            "brier_with_phys": safe(float(((band["p_soft"] - band["y"]) ** 2).mean()), 6),
            "brier_no_phys": safe(float(((band["p_soft_nophys"] - band["y"]) ** 2).mean()), 6),
            "brier_b1": safe(float(((band["fair_b1"] - band["y"]) ** 2).mean()), 6),
        },
        "global_selection": {},
        "equal_ask_bands": {},
        "residual_and_nonmkt_selection": {},
    }

    # Global selection on [0.80, 0.99] (ALL, YES, NO)
    for side_lbl, side_df in [("ALL", band), ("YES", band[band["side_yes"] == 1]), ("NO", band[band["side_yes"] == 0])]:
        g_out = {"base": eval_subset(side_df, None, 100 + hash(side_lbl) % 50, formal_tests, f"GLOBAL|{side_lbl}|BASE")}
        for pct in [5, 10, 20]:
            sub = select_top_pct(side_df, "p_soft", pct)
            g_out[f"rank_top{pct}"] = eval_subset(sub, side_df, 200 + pct * 10 + (1 if side_lbl == "YES" else 2 if side_lbl == "NO" else 0),
                                                  formal_tests, f"GLOBAL|{side_lbl}|RANK_TOP{pct}")
            # Also evaluate exact train_threshold (FBQ-458 rank_select=False)
            thr = thr_train[f"q{100 - pct}"]
            sub_t = side_df[side_df["p_soft"] >= thr]
            g_out[f"train_thr_top{pct}"] = eval_subset(sub_t, side_df, 300 + pct * 10, None, "")
        # Compare rank_top20 WITHOUT physicality
        sub_np = select_top_pct(side_df, "p_soft_nophys", 20)
        g_out["rank_top20_nophys"] = eval_subset(sub_np, side_df, 400, None, "")
        f3_eval["global_selection"][side_lbl] = g_out

    # Equal-ask bands: ALL, YES, NO — evaluate base, within-band top20%, within-band top10%, within-band resid top20%
    seed_i = 1000
    for bname, lo, hi in ASK_BANDS:
        bdf = band[(band["ask"] >= lo) & (band["ask"] < hi)]
        f3_eval["equal_ask_bands"][bname] = {}
        for side_lbl, sdf in [("ALL", bdf), ("YES", bdf[bdf["side_yes"] == 1]), ("NO", bdf[bdf["side_yes"] == 0])]:
            seed_i += 30
            b_rec = {
                "base": eval_subset(sdf, None, seed_i, None, ""),
                "within_top20_psoft": eval_subset(select_top_pct(sdf, "p_soft", 20), sdf, seed_i + 10,
                                                  formal_tests if bname != "all_80_99" else None,
                                                  f"BAND_{bname}|{side_lbl}|TOP20_PSOFT"),
                "within_top10_psoft": eval_subset(select_top_pct(sdf, "p_soft", 10), sdf, seed_i + 20, None, ""),
                "within_top20_resid": eval_subset(select_top_pct(sdf, "p_soft_resid", 20), sdf, seed_i + 25,
                                                  formal_tests if bname != "all_80_99" else None,
                                                  f"BAND_{bname}|{side_lbl}|TOP20_RESID"),
            }
            f3_eval["equal_ask_bands"][bname][side_lbl] = b_rec

    # Residualized (p_soft - B1) and pure non-market (36f without f_logit_b1) selection across [0.80, 0.99]
    for side_lbl, sdf in [("ALL", band), ("YES", band[band["side_yes"] == 1]), ("NO", band[band["side_yes"] == 0])]:
        seed_i += 50
        f3_eval["residual_and_nonmkt_selection"][side_lbl] = {
            "resid_top20": eval_subset(select_top_pct(sdf, "p_soft_resid", 20), sdf, seed_i, formal_tests, f"RESID|{side_lbl}|TOP20"),
            "resid_top10": eval_subset(select_top_pct(sdf, "p_soft_resid", 10), sdf, seed_i + 15, None, ""),
            "nonmkt_36f_top20": eval_subset(select_top_pct(sdf, "p_nonmkt", 20), sdf, seed_i + 30, formal_tests, f"NONMKT36|{side_lbl}|TOP20"),
        }

    # ------------------------------------------------------------------
    # STEP 5: Incremental Check vs Live CoS-065 Shadow Logger (55d5eadee)
    # ------------------------------------------------------------------
    log("Running incremental overlap & lift check vs CoS-065 (55d5eadee)...")
    yes_band = band[band["side_yes"] == 1].copy()
    yes_fnb = yes_band[yes_band["arm1_yes_fnb20"]]
    yes_r4 = yes_band[yes_band["arm_sl_r4_yes"]]
    yes_top20_ps = select_top_pct(yes_band, "p_soft", 20)
    yes_top20_res = select_top_pct(yes_band, "p_soft_resid", 20)

    idx_fnb = set(yes_fnb.index)
    idx_r4 = set(yes_r4.index)
    idx_ps20 = set(yes_top20_ps.index)
    idx_res20 = set(yes_top20_res.index)

    def overlap_stats(a: set, b: set):
        inter = len(a & b)
        union = len(a | b)
        return {
            "n_a": len(a), "n_b": len(b), "intersection": inter,
            "jaccard": safe(inter / max(union, 1), 4),
            "pct_of_a_in_b": safe(100.0 * inter / max(len(a), 1), 2),
            "pct_of_b_in_a": safe(100.0 * inter / max(len(b), 1), 2),
        }

    cos065_comp = {
        "overlap_yes_top20_psoft_vs_fnb20": overlap_stats(idx_ps20, idx_fnb),
        "overlap_yes_top20_psoft_vs_sl_r4": overlap_stats(idx_ps20, idx_r4),
        "overlap_yes_top20_resid_vs_fnb20": overlap_stats(idx_res20, idx_fnb),
        "overlap_yes_top20_resid_vs_sl_r4": overlap_stats(idx_res20, idx_r4),
        "ARM1_YES_F_NO_BUST20": eval_subset(yes_fnb, yes_band, 5000, formal_tests, "COS065|YES_FNB20"),
        "YES_SL_R4_OVERDISP_CUSHION": eval_subset(yes_r4, yes_band, 5020, formal_tests, "COS065|YES_SL_R4"),
        "YES_FNB20_AND_PSOFT_TOP50": eval_subset(select_top_pct(yes_fnb, "p_soft", 50), yes_fnb, 5040, None, ""),
        "YES_FNB20_AND_RESID_TOP50": eval_subset(select_top_pct(yes_fnb, "p_soft_resid", 50), yes_fnb, 5060, None, ""),
        "YES_SL_R4_AND_RESID_TOP50": eval_subset(select_top_pct(yes_r4, "p_soft_resid", 50), yes_r4, 5080, None, ""),
        "YES_PSOFT_TOP20_EXCL_FNB20": eval_subset(yes_top20_ps[~yes_top20_ps.index.isin(idx_fnb)], yes_band, 5100, None, ""),
        "YES_RESID_TOP20_EXCL_FNB20": eval_subset(yes_top20_res[~yes_top20_res.index.isin(idx_fnb)], yes_band, 5120, None, ""),
    }

    # ------------------------------------------------------------------
    # STEP 6: Maker Adverse-Selection Check (shadow_sim.parquet from shadow_quotes.db)
    # ------------------------------------------------------------------
    log("Running fill-conditional maker & adverse-selection check on shadow_sim.parquet...")
    sh = pd.read_parquet(SHADOW_SIM_PATH)
    sh_nba = sh[sh["sport"] == "NBA"].copy()
    sh_nba["side_yes"] = (sh_nba["side"].astype(str).str.lower() == "yes").astype(int)
    sh_nba["ticker"] = sh_nba["ticker"].astype(str)

    # Join F3 band to shadow_sim on (ticker, side_yes)
    band_j = band[["ticker", "side_yes", "gid", "date", "ask", "fair_b1", "y", "p_soft", "p_soft_resid", "arm1_yes_fnb20", "arm_sl_r4_yes"]].copy()
    band_j["ticker"] = band_j["ticker"].astype(str)
    # Mark global top20/top10 on band
    ps_q80 = float(np.quantile(band["p_soft"], 0.80))
    ps_q90 = float(np.quantile(band["p_soft"], 0.90))
    res_q80 = float(np.quantile(band["p_soft_resid"], 0.80))
    band_j["is_top20_psoft"] = band_j["p_soft"] >= ps_q80
    band_j["is_top10_psoft"] = band_j["p_soft"] >= ps_q90
    band_j["is_top20_resid"] = band_j["p_soft_resid"] >= res_q80

    m_df = sh_nba.merge(band_j, on=["ticker", "side_yes"], how="inner", suffixes=("_sh", ""))
    log(f"Maker shadow_sim NBA overlap with F3 [0.80,0.99]: {len(m_df)} rows across {m_df['slate_date'].nunique()} dates")

    def eval_maker(sub: pd.DataFrame, seed_off: int):
        n = len(sub)
        if n == 0:
            return {"n_posted": 0}
        res = {
            "n_posted": int(n),
            "n_games": int(sub["gid_sh"].nunique()),
            "n_dates": int(sub["slate_date"].nunique()),
            "mean_ask": safe(float(sub["ask_sh"].mean())),
            "mean_bid": safe(float(sub["bid"].mean())),
        }
        for mode, fill_col, lim_expr in [
            ("passive_bid", "fill_at_L", sub["L"].to_numpy(dtype=float)),
            ("penny_plus1c", "fill_at_L_plus_1c", np.minimum(sub["bid"].to_numpy(dtype=float) + 0.01, sub["ask_sh"].to_numpy(dtype=float) - 0.01)),
        ]:
            filled = sub[fill_col].to_numpy(dtype=bool)
            n_f = int(filled.sum())
            n_u = int((~filled).sum())
            hit_all = sub["hit"].to_numpy(dtype=float)
            mid_all = np.clip((sub["bid"].to_numpy(dtype=float) + sub["ask_sh"].to_numpy(dtype=float)) / 2.0, 0.005, 0.995)
            gid_s = sub["gid_sh"].astype(str).to_numpy()
            dt_s = sub["slate_date"].astype(str).to_numpy()
            if n_f == 0:
                res[mode] = {"n_filled": 0, "fill_rate": 0.0}
                continue
            L_f = lim_expr[filled]
            y_f = hit_all[filled]
            mfee = fee_maker_ceil(L_f)
            cost_f = L_f + mfee
            prof_f = y_f - cost_f
            rg = boot_ratio(prof_f, cost_f, gid_s[filled], B_BOOT, SEED + seed_off)
            rd = boot_ratio(prof_f, cost_f, dt_s[filled], B_BOOT, SEED + seed_off + 1)
            hit_f = float(y_f.mean())
            hit_u = float(hit_all[~filled].mean()) if n_u > 0 else None
            delta_as = safe(hit_f - hit_u) if hit_u is not None else None
            ex_mid_f = safe(float((y_f - mid_all[filled]).mean()))
            res[mode] = {
                "n_filled": n_f,
                "fill_rate": safe(n_f / n, 4),
                "mean_limit": safe(float(L_f.mean()), 4),
                "hit_filled": safe(hit_f, 4),
                "hit_unfilled": safe(hit_u, 4) if hit_u is not None else None,
                "delta_AS_filled_minus_unfilled": delta_as,
                "excess_vs_mid_filled": ex_mid_f,
                "maker_roi_ceil": rg["roi"],
                "maker_roi_ci_gid": rg["ci95"],
                "maker_roi_ci_date": rd["ci95"],
                "p_le0_gid": rg["p_le0"],
            }
        return res

    maker_eval = {
        "note": "shadow_quotes.db offloaded 2026-12-23 (offload_20261223T2205_shadow_quotes_manifest.json); using extracted fbq404_work/shadow_sim.parquet (9 NBA dates < 15-night gate).",
        "shadow_sim_nba_rows": int(len(sh_nba)),
        "matched_f3_band_rows": int(len(m_df)),
        "matched_dates": sorted(m_df["slate_date"].astype(str).unique().tolist()),
        "ALL_80_99": eval_maker(m_df, 6000),
        "YES_80_99": eval_maker(m_df[m_df["side_yes"] == 1], 6010),
        "NO_80_99": eval_maker(m_df[m_df["side_yes"] == 0], 6020),
        "FBQ458_TOP20_PSOFT_ALL": eval_maker(m_df[m_df["is_top20_psoft"]], 6030),
        "FBQ458_TOP10_PSOFT_ALL": eval_maker(m_df[m_df["is_top10_psoft"]], 6040),
        "FBQ458_TOP20_RESID_ALL": eval_maker(m_df[m_df["is_top20_resid"]], 6050),
        "FBQ458_TOP20_RESID_YES": eval_maker(m_df[m_df["is_top20_resid"] & (m_df["side_yes"] == 1)], 6060),
        "COS065_ARM1_YES_FNB20": eval_maker(m_df[m_df["arm1_yes_fnb20"]], 6070),
    }

    # ------------------------------------------------------------------
    # STEP 7: Multiplicity (BH + Holm) across all formal tests
    # ------------------------------------------------------------------
    for key in ("p_gid", "p_date"):
        ps = [t[key] if t[key] is not None else np.nan for t in formal_tests]
        bh = bh_adjust(ps)
        hm = holm_adjust(ps)
        for i, t in enumerate(formal_tests):
            t["q_bh_" + key] = safe(bh[i], 6)
            t["p_holm_" + key] = safe(hm[i], 6)

    sig_bh_gid = [t for t in formal_tests if t["q_bh_p_gid"] is not None and t["q_bh_p_gid"] <= 0.05]
    sig_holm_gid = [t for t in formal_tests if t["p_holm_p_gid"] is not None and t["p_holm_p_gid"] <= 0.05]

    out = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "B_boot": B_BOOT,
        "elapsed_sec": safe(time.time() - t0, 2),
        "peak_rss_mb": safe(rss_mb(), 1),
        "physicality_parquet_audit": phys_audit,
        "f3_join_audit": f3_join_audit,
        "fitted_model_coefficients": coef_summary,
        "f3_evaluation": f3_eval,
        "cos065_incremental": cos065_comp,
        "maker_adverse_selection": maker_eval,
        "multiplicity_summary": {
            "n_formal_tests": len(formal_tests),
            "n_bh_q_le_005_gid": len(sig_bh_gid),
            "n_holm_p_le_005_gid": len(sig_holm_gid),
            "bh_significant_tests_gid": sig_bh_gid,
        },
        "formal_tests": formal_tests,
    }

    res_path = OUT_DIR / "results.json"
    with open(res_path, "w") as fh:
        json.dump(out, fh, indent=2)
    log(f"Wrote {res_path} in {out['elapsed_sec']}s (peak RSS {out['peak_rss_mb']} MB)")


if __name__ == "__main__":
    main()
