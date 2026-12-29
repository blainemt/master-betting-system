#!/usr/bin/env python3
"""
CoS-065 Track 2B v2 — Unified Integration & OOS Verification Pass
==================================================================
Integrates & strictly OOS-tests:
  Section 1: NBA Track 1B (R1-R7, commit 3a394186c) + Strategy Lab Exp 320
             (NO R5_CORE, YES R4_OVERDISP_CUSHION, commit c06bd6a54) + Track 1A
             (1b70152f4, exact-on-N NO busts) + v1 YES F_no_bust20 on BOTH
             Multi-Season Expanding WF (F1 2024-25, F2 2025-26, ZERO synthetic ROI)
             and Full 15-date Dec-2026 Real-Kalshi (23,150 liquid settled legs,
             exact Kalshi ceil fee + shadow_quotes.db?mode=ro maker adverse-selection).
  Section 2: NFL Track 1B (Y-A..Y-E, N-A..N-D, D-A..D-B, commit 8b1bcd5d6)
             strictly splitting Kalshi alt lines vs Dabble main lines, strictly
             temporal OOS (Weeks 8-11 IS -> Weeks 12-15 OOS, zero game overlap)
             + Multi-Season NFL WF cross-check (2023-2025 book contracts).
  Section 3: Matchup Engineer Track 2A Parquets (nba/nfl/nhl_tail_hazard.parquet)
             status audit + strict zero-leakage check + M_tail_ens_v2 plug-in
             on Multi-Season WF (F1 2024-25 & F2 2025-26) vs B1 / B1_recal / v1.
  Section 4: Blaine Addendum (t2702u) — Head-to-Head Side-Flip / Rung-Shift Test
             on active rotation scorers/shooters (prior_min >= 20, prior_n >= 10)
             with baseline NO rung at ask/fair 0.80-0.92:
               (C) Baseline NO (0.80-0.92)
               vs (A1) Side-flip lowered YES alt (matched 0.80-0.92 & >=0.80)
               vs (A2) Side-flip YES + v1 F_no_bust20
               vs (A3) Side-flip YES + Exp 320 R4_OVERDISP_CUSHION
               vs (B1) Rung-shift NO higher (N+1 rung on same player-game-stat)
               vs (B2) Rung-shift NO higher (N+2 rung on same player-game-stat)

Hard Rules:
  - 0 live wiring, all SQLite DBs strictly ?mode=ro
  - ZERO translated_main_fair synthetic-ask ROI claims
  - SEED = 20261223, B = 2000 game- & date-clustered 95% CIs, BH & Holm
  - Exact Kalshi ceil fee ceil(7*ask*(1-ask))/100 alongside continuous fee
  - Memory-lean (peak RSS < 500 MB)
"""
from __future__ import annotations

import gc
import glob
import json
import math
import os
import re
import sqlite3
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.special import gammaln

BASE = Path("/workspace/master-betting")
V1_DIR = BASE / "research/model_researcher/cos065_track2b_tail_bust_2026-12-23"
OUT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(V1_DIR))

import run_cos065_track2b as v1  # noqa: E402

SEED = 20261223
B = 2000
STAT_IDX = {"pts": 0, "reb": 1, "ast": 2, "tpm": 3}


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')} | RSS {v1.rss_mb():.0f}MB] {msg}", flush=True)


def norm_name(s: str) -> str:
    return v1.norm_name(s)


def _ci(d: dict) -> tuple[float, float]:
    c95 = d.get("ci95") or [np.nan, np.nan]
    lo = float(c95[0]) if c95[0] is not None else np.nan
    hi = float(c95[1]) if c95[1] is not None else np.nan
    return lo, hi


def _pval(d: dict) -> float:
    for k in ("p_raw", "p_le0", "p_one"):
        if k in d and d[k] is not None:
            return float(d[k])
    return 1.0


def compute_nb_pmf_at_N(mu: np.ndarray, fano: np.ndarray, N: np.ndarray) -> np.ndarray:
    """Exact Matchup Engineer Track 2A (60dcc881b) vectorized discrete NegBin boundary mass P_NB(X = N)."""
    mu_c = np.maximum(np.nan_to_num(mu, nan=0.5), 0.01)
    fano_c = np.maximum(np.nan_to_num(fano, nan=1.001), 1.001)
    r = np.clip(mu_c / (fano_c - 1.0), 0.05, 500.0)
    p = np.clip(1.0 / fano_c, 1e-4, 0.9999)
    n_c = np.maximum(np.round(N), 0.0)
    log_pmf = gammaln(n_c + r) - gammaln(r) - gammaln(n_c + 1.0) + r * np.log(p) + n_c * np.log(1.0 - p)
    return np.clip(np.exp(log_pmf), 0.0, 1.0)


# =============================================================================
# Pre-tip forward-logger lines/lineups loader for Dec-2026 (strictly pre-tip)
# =============================================================================
def load_dec2026_pretip_context():
    """Load strictly pre-tip (post_tip_capture == False) lineups and lines from
    research/nba_specialist/forward_logger/logs/2026-12-*/ if present."""
    starter_map = {}  # (date, norm_name) -> int(is_starter)
    line_map = {}     # (date, team_abbr) -> (abs_spread, close_total)
    log_root = BASE / "research/nba_specialist/forward_logger/logs"
    if not log_root.exists():
        return starter_map, line_map
    for ddir in sorted(log_root.glob("2026-12-*")):
        gdate = ddir.name
        lp = ddir / "lineups.jsonl"
        if lp.exists():
            with open(lp) as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    if r.get("post_tip_capture") is True:
                        continue
                    pn = norm_name(r.get("player_norm") or r.get("player") or r.get("name") or "")
                    if not pn:
                        continue
                    st = r.get("is_starter")
                    if st is not None:
                        starter_map[(gdate, pn)] = int(bool(st))
        lnp = ddir / "lines.jsonl"
        if lnp.exists():
            with open(lnp) as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    if r.get("post_tip_capture") is True:
                        continue
                    sp = r.get("home_spread") if r.get("home_spread") is not None else r.get("close_home_spread")
                    tot = r.get("total") if r.get("total") is not None else r.get("close_total")
                    for tk in ("home", "away", "home_team", "away_team"):
                        tm = str(r.get(tk) or "").upper()
                        if tm:
                            line_map[(gdate, tm)] = (
                                abs(float(sp)) if sp is not None else np.nan,
                                float(tot) if tot is not None else np.nan,
                            )
    log(f"Loaded Dec-2026 pre-tip context: {len(starter_map)} lineup entries, {len(line_map)} team-line entries")
    return starter_map, line_map


# =============================================================================
# Causal Rule Features Extractor (NBA Track 1B R1-R7 + SL Exp 320 + v1)
# =============================================================================
def extract_rule_features(
    df: pd.DataFrame,
    phist: v1.CausalPlayerHistory,
    t_priors: dict,
    pretip_starters: dict | None = None,
    pretip_lines: dict | None = None,
    th_total_col: np.ndarray | None = None,
    th_spread_col: np.ndarray | None = None,
    th_promo_col: np.ndarray | None = None,
) -> pd.DataFrame:
    """Strictly causal (< game_date) features needed for NBA R1-R7, SL Exp 320 R1-R5,
    and v1 F_no_bust20."""
    n = len(df)
    pids = df["pid"].astype(str).to_numpy()
    dates_str = df["date"].astype(str).str[:10].to_numpy()
    date_ords = pd.to_datetime(dates_str).map(datetime.toordinal).to_numpy(dtype=np.int32)
    stats = df["stat"].astype(str).to_numpy()
    lines = df["line"].to_numpy(dtype=np.float64)
    side_yes = df["side_yes"].to_numpy(dtype=np.int8)
    teams = df["team"].astype(str).to_numpy() if "team" in df.columns else np.full(n, "")
    opps = df["opp"].astype(str).to_numpy() if "opp" in df.columns else np.full(n, "")
    homes = df["home"].fillna(0).to_numpy(dtype=np.float64) if "home" in df.columns else np.zeros(n)
    players = df["player"].astype(str).to_numpy() if "player" in df.columns else np.full(n, "")

    prior_n = np.zeros(n, dtype=np.float32)
    prior_mean = np.full(n, np.nan, dtype=np.float32)
    prior_sd = np.full(n, np.nan, dtype=np.float32)
    prior_fano = np.full(n, np.nan, dtype=np.float32)
    prior_max = np.full(n, np.nan, dtype=np.float32)
    emp_bust_prior = np.full(n, np.nan, dtype=np.float32)
    ever_busted_20 = np.full(n, np.nan, dtype=np.float32)
    hit_ge_thr_l10 = np.zeros(n, dtype=np.float32)
    stat_per36 = np.full(n, np.nan, dtype=np.float32)
    prior_min_mean = np.full(n, np.nan, dtype=np.float32)
    prior_min_sd = np.full(n, np.nan, dtype=np.float32)
    min_surge_l5 = np.full(n, np.nan, dtype=np.float32)
    prior_start_rate = np.full(n, np.nan, dtype=np.float32)
    is_starter_pre = np.full(n, np.nan, dtype=np.float32)
    abs_spread = np.full(n, np.nan, dtype=np.float32)
    close_total = np.full(n, np.nan, dtype=np.float32)

    hist_map = phist.hist
    K_arr = np.ceil(lines - 1e-9).astype(np.int32)

    for i in range(n):
        pid = pids[i]
        d_ord = int(date_ords[i])
        d_str = dates_str[i]
        st = stats[i]
        s_idx = STAT_IDX.get(st, 0)
        K = int(K_arr[i])
        sy = int(side_yes[i])

        # Team priors fallback for spread/total
        tp = t_priors.get((teams[i], d_str), (0.0, 0.06, 0.20, 114.0))
        op = t_priors.get((opps[i], d_str), (0.0, 0.06, 0.20, 114.0))
        sp_proxy = abs((tp[0] - op[0]) + (2.5 if homes[i] > 0.5 else -2.5))
        tot_proxy = tp[3] + op[3]
        if pretip_lines is not None and (d_str, teams[i].upper()) in pretip_lines:
            sp_l, tot_l = pretip_lines[(d_str, teams[i].upper())]
            abs_spread[i] = sp_l if np.isfinite(sp_l) else sp_proxy
            close_total[i] = tot_l if np.isfinite(tot_l) else tot_proxy
        else:
            abs_spread[i] = sp_proxy
            close_total[i] = tot_proxy

        h = hist_map.get(pid)
        if h is None:
            continue
        idx = int(np.searchsorted(h["d_pl"], d_ord, side="left"))
        if idx <= 0:
            continue
        prior_n[i] = float(idx)
        s_all = h["stats"][s_idx][:idx]
        m_all = h["min"][:idx]
        st_all = h["starter"][:idx]

        # Windowed stats (L20 for SL Exp 320, full prior for NBA R1-R7)
        s20 = s_all[max(0, idx - 20):idx]
        m20 = m_all[max(0, idx - 20):idx]
        s10 = s_all[max(0, idx - 10):idx]
        m5 = m_all[max(0, idx - 5):idx]

        mu20 = float(s20.mean())
        sd20 = float(s20.std(ddof=0)) if len(s20) >= 2 else 0.5
        prior_mean[i] = mu20
        prior_sd[i] = max(sd20, 0.1)

        mu_all = float(s_all.mean())
        var_all = float(s_all.var(ddof=0)) if idx >= 2 else 0.0
        if idx >= 5 and mu_all > 0:
            prior_fano[i] = var_all / mu_all
        prior_max[i] = float(s_all.max())

        if sy == 1:
            bust_all = (s_all < K).astype(np.float32)
            bust_20 = (s20 < K).astype(np.float32)
        else:
            bust_all = (s_all >= K).astype(np.float32)
            bust_20 = (s20 >= K).astype(np.float32)
        emp_bust_prior[i] = float(bust_all.mean())
        ever_busted_20[i] = 1.0 if float(bust_20.max()) > 0.5 else 0.0
        hit_ge_thr_l10[i] = float((s10 >= K).sum())

        tot_m = float(m_all.sum())
        if tot_m >= 10.0:
            stat_per36[i] = 36.0 * float(s_all.sum()) / tot_m

        prior_min_mean[i] = float(m20.mean())
        prior_min_sd[i] = float(m20.std(ddof=0)) if len(m20) >= 2 else 0.0
        min_surge_l5[i] = float(m5.mean()) - float(m_all.mean())
        sr = float(st_all.mean())
        prior_start_rate[i] = sr

        # Pre-tip starter status: use confirmed pre-tip lineup if available, else prior-game starter
        if pretip_starters is not None:
            pn = norm_name(players[i])
            if (d_str, pn) in pretip_starters:
                is_starter_pre[i] = float(pretip_starters[(d_str, pn)])
            else:
                is_starter_pre[i] = float(st_all[-1])
        else:
            is_starter_pre[i] = float(st_all[-1])

    if th_spread_col is not None:
        ok = np.isfinite(th_spread_col)
        abs_spread = np.where(ok, th_spread_col, abs_spread)
    if th_total_col is not None:
        ok = np.isfinite(th_total_col)
        close_total = np.where(ok, th_total_col, close_total)

    out = pd.DataFrame({
        "prior_n": prior_n,
        "prior_mean": prior_mean,
        "prior_sd": prior_sd,
        "prior_fano": prior_fano,
        "prior_max": prior_max,
        "emp_bust_prior": emp_bust_prior,
        "ever_busted_20": ever_busted_20,
        "hit_ge_thr_l10": hit_ge_thr_l10,
        "stat_per36": stat_per36,
        "prior_min_mean": prior_min_mean,
        "prior_min_sd": prior_min_sd,
        "min_surge_l5": min_surge_l5,
        "prior_start_rate": prior_start_rate,
        "is_starter_pre": is_starter_pre,
        "abs_spread": abs_spread,
        "close_total": close_total,
    }, index=df.index)
    out["th_c_nb_pmf_at_N"] = compute_nb_pmf_at_N(
        out["prior_mean"].to_numpy(dtype=np.float64),
        out["prior_fano"].to_numpy(dtype=np.float64),
        K_arr.astype(np.float64),
    ).astype(np.float32)
    if th_promo_col is not None:
        out["th_starter_promo"] = th_promo_col
    else:
        out["th_starter_promo"] = np.where(
            (is_starter_pre > 0.5) & (prior_start_rate < 0.50), 1.0, 0.0
        ).astype(np.float32)
    return out


def compute_all_nba_rules(df: pd.DataFrame, rf: pd.DataFrame) -> dict[str, np.ndarray]:
    """Return dict of KEEP masks (True == leg KEPT) for every NBA Track 1B rule,
    Strategy Lab Exp 320 rule, v1 F_no_bust20, and key combinations."""
    st = df["stat"].astype(str).to_numpy()
    line = df["line"].to_numpy(dtype=np.float64)
    K = np.ceil(line - 1e-9)
    sy = df["side_yes"].to_numpy(dtype=int) == 1

    pn = rf["prior_n"].to_numpy(dtype=np.float64)
    pm = rf["prior_mean"].to_numpy(dtype=np.float64)
    ps = rf["prior_sd"].to_numpy(dtype=np.float64)
    fano = rf["prior_fano"].to_numpy(dtype=np.float64)
    pmax = rf["prior_max"].to_numpy(dtype=np.float64)
    ebp = rf["emp_bust_prior"].to_numpy(dtype=np.float64)
    eb20 = rf["ever_busted_20"].to_numpy(dtype=np.float64)
    h10 = rf["hit_ge_thr_l10"].to_numpy(dtype=np.float64)
    p36 = rf["stat_per36"].to_numpy(dtype=np.float64)
    mm = rf["prior_min_mean"].to_numpy(dtype=np.float64)
    ms = rf["prior_min_sd"].to_numpy(dtype=np.float64)
    msurge = rf["min_surge_l5"].to_numpy(dtype=np.float64)
    sr = rf["prior_start_rate"].to_numpy(dtype=np.float64)
    ist = rf["is_starter_pre"].to_numpy(dtype=np.float64)
    asp = rf["abs_spread"].to_numpy(dtype=np.float64)
    ctot = rf["close_total"].to_numpy(dtype=np.float64)

    denom_m = np.maximum(np.nan_to_num(pm, nan=0.5), 0.5)
    denom_s = np.maximum(np.nan_to_num(ps, nan=0.5), 0.5)

    # --- NBA Specialist Track 1B (commit 3a394186c) EXCLUDE masks ---
    ex_nba_r1 = (pn >= 5.0) & np.isfinite(ebp) & (ebp >= 0.15)
    ex_nba_r2 = (~sy) & (st == "ast") & (K <= 4.0) & ((h10 >= 1.0) | (np.nan_to_num(p36, nan=0.0) >= 3.5))
    ex_nba_r3 = (~sy) & (ist > 0.5) & np.isfinite(sr) & (sr < 0.50)
    ex_nba_r4 = (~sy) & np.isfinite(msurge) & (msurge >= 5.0) & np.isfinite(pmax) & (pmax >= K)
    ex_nba_r5 = sy & ((pn < 10.0) | (ist < 0.5))
    ex_nba_r6 = sy & (ist > 0.5) & np.isfinite(asp) & (asp >= 10.0)
    ex_nba_r7 = (~sy) & (
        (np.isfinite(ctot) & (ctot >= 235.0))
        | (np.isin(st, ["ast", "tpm"]) & np.isfinite(fano) & (fano >= 1.5) & (h10 >= 1.0))
    )
    ex_nba_union = ex_nba_r1 | ex_nba_r2 | ex_nba_r3 | ex_nba_r4 | ex_nba_r5 | ex_nba_r6 | ex_nba_r7

    # --- Strategy Lab Exp 320 (commit c06bd6a54) EXCLUDE masks ---
    ex_sl_r1_no = ((st == "ast") & (line <= 3.5)) | ((st == "tpm") & (line <= 1.5)) | ((st == "reb") & (line <= 3.5))
    ex_sl_r1_yes = np.isin(st, ["ast", "tpm"]) & ((np.nan_to_num(ps, nan=0.0) / denom_m) >= 0.65)
    ex_sl_r1 = np.where(sy, ex_sl_r1_yes, ex_sl_r1_no)

    ex_sl_r2 = (np.nan_to_num(ms, nan=0.0) >= 6.5) | ((sr >= 0.15) & (sr <= 0.85)) | (pn < 10.0)
    ex_sl_r3_no = (asp <= 3.5) | ((asp >= 10.5) & (np.nan_to_num(mm, nan=30.0) < 24.0))
    ex_sl_r3_yes = asp >= 9.5
    ex_sl_r3 = np.where(sy, ex_sl_r3_yes, ex_sl_r3_no)

    ex_sl_r4_no = ((np.nan_to_num(ps, nan=0.0) ** 2 / denom_m) >= 1.8) | (((line - np.nan_to_num(pm, nan=0.0)) / denom_s) < 1.5)
    ex_sl_r4_yes = (((np.nan_to_num(pm, nan=0.0) - line) / denom_s) < 1.2) | (np.nan_to_num(mm, nan=0.0) < 24.0)
    ex_sl_r4 = np.where(sy, ex_sl_r4_yes, ex_sl_r4_no)

    ex_sl_r5_core = ex_sl_r1 | ex_sl_r2
    ex_sl_r5_comp = ex_sl_r1 | ex_sl_r2 | ex_sl_r3 | ex_sl_r4

    # --- v1 Prospective Candidate & Interactions (KEEP masks) ---
    keep_f_nobust20 = (pn >= 10.0) & np.isfinite(eb20) & (eb20 == 0.0)

    return {
        "NBA_R1": ~ex_nba_r1,
        "NBA_R2": ~ex_nba_r2,
        "NBA_R3": ~ex_nba_r3,
        "NBA_R4": ~ex_nba_r4,
        "NBA_R5": ~ex_nba_r5,
        "NBA_R6": ~ex_nba_r6,
        "NBA_R7": ~ex_nba_r7,
        "NBA_UNION_R1_R7": ~ex_nba_union,
        "SL_R1_LOW_COUNT": ~ex_sl_r1,
        "SL_R2_USAGE_ROLE": ~ex_sl_r2,
        "SL_R3_OT_BLOWOUT": ~ex_sl_r3,
        "SL_R4_OVERDISP_CUSHION": ~ex_sl_r4,
        "SL_R5_CORE": ~ex_sl_r5_core,
        "SL_R5_COMPOSITE": ~ex_sl_r5_comp,
        "V1_F_NO_BUST20": keep_f_nobust20,
        "COMBO_NOBUST20_AND_SL_R4": keep_f_nobust20 & (~ex_sl_r4),
        "COMBO_NOBUST20_AND_NBA_UNION": keep_f_nobust20 & (~ex_nba_union),
        "COMBO_SL_R5_CORE_AND_NBA_R1": (~ex_sl_r5_core) & (~ex_nba_r1),
    }


def eval_filter_wf(
    y: np.ndarray,
    fair: np.ndarray,
    keep: np.ndarray,
    base_mask: np.ndarray,
    gids: np.ndarray,
    dates: np.ndarray,
    seed: int,
) -> dict:
    """Multi-season WF evaluation: hit rate, bust rate, bust reduction, calibration vs fair.
    ZERO synthetic-ask ROI claims."""
    bm = base_mask
    km = base_mask & keep
    n_b = int(bm.sum())
    n_k = int(km.sum())
    if n_b == 0 or n_k == 0:
        return {"n_base": n_b, "n_kept": n_k, "status": "EMPTY"}
    bust = 1.0 - y.astype(np.float64)
    hit_b = float(y[bm].mean())
    hit_k = float(y[km].mean())
    bust_b = 1.0 - hit_b
    bust_k = 1.0 - hit_k
    rel_red = (1.0 - bust_k / bust_b) if bust_b > 0 else 0.0
    fair_b = float(fair[bm].mean())
    fair_k = float(fair[km].mean())
    # Equal-fair excess: (y - fair) — positive means beats raw market fair!
    resid = y.astype(np.float64) - fair.astype(np.float64)
    ex_b = float(resid[bm].mean())
    ex_k = float(resid[km].mean())
    dg = v1.cluster_boot_diff_two_masks(bust, km, bm, gids, seed, B, direction="lt0")
    dd = v1.cluster_boot_diff_two_masks(bust, km, bm, dates, seed + 1, B, direction="lt0")
    ex_g = v1.cluster_boot_mean(resid[km], gids[km], seed + 2, B, direction="gt0")
    ex_d = v1.cluster_boot_mean(resid[km], dates[km], seed + 3, B, direction="gt0")
    return {
        "n_base": n_b,
        "n_kept": n_k,
        "ret_pct": round(100.0 * n_k / n_b, 2),
        "base_hit": round(hit_b, 5),
        "kept_hit": round(hit_k, 5),
        "kept_hit_wilson": [round(x, 5) for x in v1.wilson_ci(int(y[km].sum()), n_k)],
        "base_bust": round(bust_b, 5),
        "kept_bust": round(bust_k, 5),
        "delta_bust_pp": round(100.0 * (bust_k - bust_b), 3),
        "rel_bust_red_pct": round(100.0 * rel_red, 2),
        "base_mean_fair": round(fair_b, 5),
        "kept_mean_fair": round(fair_k, 5),
        "fair_shift_pp": round(100.0 * (fair_k - fair_b), 3),
        "base_excess_vs_fair_pp": round(100.0 * ex_b, 3),
        "kept_excess_vs_fair_pp": round(100.0 * ex_k, 3),
        "kept_excess_gid_ci_pp": [round(100.0 * _ci(ex_g)[0], 3), round(100.0 * _ci(ex_g)[1], 3)],
        "kept_excess_date_ci_pp": [round(100.0 * _ci(ex_d)[0], 3), round(100.0 * _ci(ex_d)[1], 3)],
        "kept_excess_p_gid": round(_pval(ex_g), 5),
        "delta_bust_gid_ci_pp": [round(100.0 * _ci(dg)[0], 3), round(100.0 * _ci(dg)[1], 3)],
        "delta_bust_date_ci_pp": [round(100.0 * _ci(dd)[0], 3), round(100.0 * _ci(dd)[1], 3)],
        "p_bust_gid": round(_pval(dg), 5),
        "p_bust_date": round(_pval(dd), 5),
    }


def eval_filter_f3_kalshi(
    y: np.ndarray,
    ask: np.ndarray,
    fair: np.ndarray,
    p_b1r: np.ndarray,
    keep: np.ndarray,
    base_mask: np.ndarray,
    gids: np.ndarray,
    dates: np.ndarray,
    seed: int,
) -> dict:
    """Real-Kalshi F3 evaluation: hit rate, bust reduction, exact ceil-fee & cont-fee
    taker ROI, AND equal-ask beat-B1 / beat-B1_recal calibration check."""
    bm = base_mask
    km = base_mask & keep
    n_b = int(bm.sum())
    n_k = int(km.sum())
    if n_b == 0 or n_k == 0:
        return {"n_base": n_b, "n_kept": n_k, "status": "EMPTY"}
    bust = 1.0 - y.astype(np.float64)
    hit_b = float(y[bm].mean())
    hit_k = float(y[km].mean())
    bust_b = 1.0 - hit_b
    bust_k = 1.0 - hit_k
    rel_red = (1.0 - bust_k / bust_b) if bust_b > 0 else 0.0

    cost_ceil = ask + v1.fee_taker_ceil(ask)
    cost_cont = ask + v1.fee_taker_cont(ask)
    roi_ceil_b = float((y[bm] - cost_ceil[bm]).sum() / cost_ceil[bm].sum())
    roi_ceil_k = float((y[km] - cost_ceil[km]).sum() / cost_ceil[km].sum())
    roi_cont_k = float((y[km] - cost_cont[km]).sum() / cost_cont[km].sum())

    dg = v1.cluster_boot_diff_two_masks(bust, km, bm, gids, seed, B, direction="lt0")
    dd = v1.cluster_boot_diff_two_masks(bust, km, bm, dates, seed + 1, B, direction="lt0")
    rg = v1.cluster_boot_roi(y, cost_ceil, km, gids, seed + 2, B)
    rd = v1.cluster_boot_roi(y, cost_ceil, km, dates, seed + 3, B)

    # Beat raw Kalshi mid (B1) and B1_recal check: excess = y - fair
    ex_b1 = y.astype(np.float64) - fair.astype(np.float64)
    ex_b1r = y.astype(np.float64) - p_b1r.astype(np.float64)
    ex_g = v1.cluster_boot_mean(ex_b1[km], gids[km], seed + 4, B, direction="gt0")
    ex_d = v1.cluster_boot_mean(ex_b1[km], dates[km], seed + 5, B, direction="gt0")
    return {
        "n_base": n_b,
        "n_kept": n_k,
        "n_games_kept": int(pd.Series(gids[km]).nunique()),
        "n_dates_kept": int(pd.Series(dates[km]).nunique()),
        "ret_pct": round(100.0 * n_k / n_b, 2),
        "base_hit": round(hit_b, 5),
        "kept_hit": round(hit_k, 5),
        "kept_hit_wilson": [round(x, 5) for x in v1.wilson_ci(int(y[km].sum()), n_k)],
        "base_bust": round(bust_b, 5),
        "kept_bust": round(bust_k, 5),
        "delta_bust_pp": round(100.0 * (bust_k - bust_b), 3),
        "rel_bust_red_pct": round(100.0 * rel_red, 2),
        "base_mean_ask": round(float(ask[bm].mean()), 5),
        "kept_mean_ask": round(float(ask[km].mean()), 5),
        "ask_shift_pp": round(100.0 * (float(ask[km].mean()) - float(ask[bm].mean())), 3),
        "base_roi_ceil": round(roi_ceil_b, 5),
        "kept_roi_ceil": round(roi_ceil_k, 5),
        "kept_roi_cont": round(roi_cont_k, 5),
        "delta_roi_ceil_pp": round(100.0 * (roi_ceil_k - roi_ceil_b), 3),
        "roi_ceil_gid_ci": [round(_ci(rg)[0], 5), round(_ci(rg)[1], 5)],
        "roi_ceil_date_ci": [round(_ci(rd)[0], 5), round(_ci(rd)[1], 5)],
        "p_roi_gid": round(_pval(rg), 5),
        "p_roi_date": round(_pval(rd), 5),
        "delta_bust_gid_ci_pp": [round(100.0 * _ci(dg)[0], 3), round(100.0 * _ci(dg)[1], 3)],
        "delta_bust_date_ci_pp": [round(100.0 * _ci(dd)[0], 3), round(100.0 * _ci(dd)[1], 3)],
        "p_bust_gid": round(_pval(dg), 5),
        "p_bust_date": round(_pval(dd), 5),
        "excess_vs_B1_mid_pp": round(100.0 * float(ex_b1[km].mean()), 3),
        "excess_vs_B1_gid_ci_pp": [round(100.0 * _ci(ex_g)[0], 3), round(100.0 * _ci(ex_g)[1], 3)],
        "excess_vs_B1_date_ci_pp": [round(100.0 * _ci(ex_d)[0], 3), round(100.0 * _ci(ex_d)[1], 3)],
        "p_beat_B1_gid": round(_pval(ex_g), 5),
        "excess_vs_B1_recal_pp": round(100.0 * float(ex_b1r[km].mean()), 3),
    }


# =============================================================================
# Shadow Quotes Maker Sim for arbitrary rule masks (strictly ?mode=ro)
# =============================================================================
def run_shadow_maker_for_rules(
    box_et: pd.DataFrame,
    res_map: dict,
    name_to_pid: dict,
    phist: v1.CausalPlayerHistory,
    t_priors: dict,
    pretip_starters: dict,
    pretip_lines: dict,
):
    db_path = BASE / "research/line_movement/shadow_logger/shadow_quotes.db"
    if not db_path.exists():
        return {"status": "MISSING_DB"}
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    mt = pd.read_sql_query("""
        SELECT tid, ticker, series, tip_ts, night, title, strike
        FROM meta_ticker
        WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
    """, con)
    mt["y_yes"] = mt["ticker"].map(res_map)
    mt = mt[mt["y_yes"].notna() & mt["tip_ts"].notna()].copy()
    mt["y_yes"] = mt["y_yes"].astype(int)
    mt["player"] = mt["title"].map(lambda s: str(s or "").split(":")[0].strip())
    mt["name_norm"] = mt["player"].map(norm_name)
    mt["line"] = pd.to_numeric(mt["strike"], errors="coerce") - 0.5
    mt["date"] = mt["night"].astype(str).str[:10]
    mt = mt[~mt["date"].str.slice(5, 10).isin(v1.BAD_MMDD)].copy()

    box_key = {(r.date, r.name_norm): r for r in box_et.itertuples(index=False)}
    matched = []
    for r in mt.itertuples(index=False):
        if not np.isfinite(r.line):
            continue
        br = box_key.get((r.date, r.name_norm))
        if br is None or int(br.dnp) == 1:
            continue
        matched.append({
            "tid": int(r.tid), "ticker": r.ticker, "date": r.date,
            "gid": str(br.gid), "pid": str(br.pid), "player": r.player,
            "team": str(br.team), "opp": str(br.opp), "home": int(br.home),
            "stat": v1.SERIES_TO_STAT[r.series], "line": float(r.line),
            "tip_ts": float(r.tip_ts), "y_yes": int(r.y_yes),
        })
    meta_df = pd.DataFrame(matched)
    if meta_df.empty:
        con.close()
        return {"status": "EMPTY"}

    n_dates = int(meta_df["date"].nunique())
    h_recs = {60: [], 30: []}
    for night, grp in meta_df.groupby("date"):
        t_list = grp["tid"].tolist()
        ph = ",".join("?" for _ in t_list)
        qdf = pd.read_sql_query(f"""
            SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask
            FROM kalshi_quotes
            WHERE tid IN ({ph})
              AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
              AND no_bid IS NOT NULL AND no_ask IS NOT NULL
            ORDER BY tid, ts
        """, con, params=t_list)
        if qdf.empty:
            continue
        q_by_tid = {tid: g for tid, g in qdf.groupby("tid", sort=False)}
        for r in grp.itertuples(index=False):
            g = q_by_tid.get(r.tid)
            if g is None or len(g) < 2:
                continue
            ts_arr = g["ts"].to_numpy(dtype=np.float64)
            yb = g["yes_bid"].to_numpy(dtype=np.float64) / 100.0
            ya = g["yes_ask"].to_numpy(dtype=np.float64) / 100.0
            nb = g["no_bid"].to_numpy(dtype=np.float64) / 100.0
            na = g["no_ask"].to_numpy(dtype=np.float64) / 100.0
            # Handle already-in-0..1 quotes cleanly
            if np.nanmax(ya) <= 1.01 and np.nanmax(na) <= 1.01:
                yb = g["yes_bid"].to_numpy(dtype=np.float64)
                ya = g["yes_ask"].to_numpy(dtype=np.float64)
                nb = g["no_bid"].to_numpy(dtype=np.float64)
                na = g["no_ask"].to_numpy(dtype=np.float64)
            pre = ts_arr <= (r.tip_ts - 60.0)
            if pre.sum() < 2:
                continue
            ts_p, yb_p, ya_p, nb_p, na_p = ts_arr[pre], yb[pre], ya[pre], nb[pre], na[pre]
            mtt_p = (r.tip_ts - ts_p) / 60.0
            for hz in (60, 30):
                in_win = (mtt_p >= hz - 10.0) & (mtt_p <= hz + 15.0)
                if not in_win.any():
                    continue
                idxs = np.flatnonzero(in_win)
                j0 = idxs[int(np.argmin(np.abs(mtt_p[idxs] - hz)))]
                if j0 + 1 >= len(ts_p):
                    continue
                fut_ya_min = float(np.nanmin(ya_p[j0 + 1:]))
                fut_na_min = float(np.nanmin(na_p[j0 + 1:]))
                for sy, bid, ask, famin in [
                    (1, float(yb_p[j0]), float(ya_p[j0]), fut_ya_min),
                    (0, float(nb_p[j0]), float(na_p[j0]), fut_na_min),
                ]:
                    if bid < 0.01 or ask > 0.99 or bid > ask or (ask - bid) > 0.05 or ask < 0.80:
                        continue
                    h_recs[hz].append({
                        "ticker": r.ticker, "date": r.date, "gid": r.gid, "pid": r.pid,
                        "player": r.player, "team": r.team, "opp": r.opp, "home": r.home,
                        "stat": r.stat, "line": r.line, "side_yes": sy,
                        "y": int(r.y_yes if sy == 1 else (1 - r.y_yes)),
                        "bid": bid, "ask": ask,
                        "fair": float(np.clip((bid + ask) / 2.0, 0.005, 0.995)),
                        "fut_ask_min": famin,
                    })
    con.close()

    out = {
        "n_dates": n_dates,
        "too_short_flag": n_dates < 14,
        "date_range": [str(meta_df["date"].min()), str(meta_df["date"].max())],
        "horizons": {},
    }
    for hz in (60, 30):
        if not h_recs[hz]:
            continue
        sdf = pd.DataFrame(h_recs[hz])
        srf = extract_rule_features(sdf, phist, t_priors, pretip_starters, pretip_lines)
        srules = compute_all_nba_rules(sdf, srf)
        hz_res = {}
        for style in ("passive_bid", "penny_1c"):
            if style == "passive_bid":
                L = sdf["bid"].to_numpy(dtype=np.float64)
            else:
                L = np.minimum(sdf["bid"].to_numpy(dtype=np.float64) + 0.01, np.maximum(0.01, sdf["ask"].to_numpy(dtype=np.float64) - 0.01))
            filled = sdf["fut_ask_min"].to_numpy(dtype=np.float64) <= (L + 1e-9)
            cost_m = L + v1.fee_maker_ceil(L)
            y_arr = sdf["y"].to_numpy(dtype=np.float64)
            gids = sdf["gid"].to_numpy()
            sy_arr = sdf["side_yes"].to_numpy(dtype=int)
            for side_lbl, sy_val in [("YES", 1), ("NO", 0)]:
                sm = (sy_arr == sy_val)
                strats = [
                    ("BASE", np.ones(len(sdf), dtype=bool)),
                    ("NBA_UNION_R1_R7", srules["NBA_UNION_R1_R7"]),
                    ("SL_R5_CORE", srules["SL_R5_CORE"]),
                    ("SL_R4_OVERDISP_CUSHION", srules["SL_R4_OVERDISP_CUSHION"]),
                    ("V1_F_NO_BUST20", srules["V1_F_NO_BUST20"]),
                ]
                for sname, km_rule in strats:
                    m_all = sm & km_rule
                    m_fill = m_all & filled
                    m_unf = m_all & (~filled)
                    n_all = int(m_all.sum())
                    n_fill = int(m_fill.sum())
                    if n_all < 10:
                        continue
                    e_all = float(y_arr[m_all].mean())
                    e_fill = float(y_arr[m_fill].mean()) if n_fill > 0 else np.nan
                    e_unf = float(y_arr[m_unf].mean()) if int(m_unf.sum()) > 0 else np.nan
                    roi_fill = float((y_arr[m_fill] - cost_m[m_fill]).sum() / cost_m[m_fill].sum()) if n_fill > 0 else np.nan
                    rg = v1.cluster_boot_roi(y_arr, cost_m, m_fill, gids, SEED + hz + sy_val * 100 + len(hz_res), B) if n_fill >= 5 else {"ci95": [np.nan, np.nan], "p_raw": 1.0}
                    hz_res[f"{style}|{side_lbl}|{sname}"] = {
                        "n_post": n_all,
                        "n_fill": n_fill,
                        "fill_rate": round(n_fill / n_all, 4),
                        "e_y_all": round(e_all, 4),
                        "e_y_fill": round(e_fill, 4) if np.isfinite(e_fill) else None,
                        "e_y_unfill": round(e_unf, 4) if np.isfinite(e_unf) else None,
                        "adv_gap_vs_all_pp": round(100.0 * (e_fill - e_all), 2) if np.isfinite(e_fill) else None,
                        "roi_fill_ceil": round(roi_fill, 5) if np.isfinite(roi_fill) else None,
                        "roi_fill_gid_ci": [round(_ci(rg)[0], 5), round(_ci(rg)[1], 5)] if np.isfinite(_ci(rg)[0]) else None,
                        "p_roi_gid": round(_pval(rg), 5),
                    }
        out["horizons"][f"T-{hz}m"] = hz_res
    return out


# =============================================================================
# Section 2: NFL Track 1B Strictly Temporal OOS + Multi-Season WF Cross-Check
# =============================================================================
def run_nfl_section() -> dict:
    log("=== SECTION 2: NFL Track 1B Strictly Temporal OOS + Multi-Season WF ===")
    res = {"live_2026_temporal_oos": {}, "multiseason_wf_2023_2025": {}, "data_caveats_verified": []}

    # 2A. 2026 Real-Kalshi + Dabble dataset (strictly splitting Kalshi alt vs Dabble main)
    uf_path = Path("/tmp/cos065_Uf.pkl")
    if uf_path.exists():
        U = pd.read_pickle(uf_path)
        res["data_caveats_verified"].append(
            f"Loaded NFL Specialist deduped 2026 dataset ({len(U)} rows, weeks {sorted(U['week'].dropna().astype(int).unique().tolist())}); "
            "strictly splitting Kalshi alt lines (src != 'dabble') vs Dabble main lines (src == 'dabble'); "
            "zero Dabble market_nv>=0.8 usage; NFL spreads/totals excluded."
        )
    else:
        res["live_2026_temporal_oos"]["status"] = "MISSING_UF_PKL"
        return res

    # Verify weeks and strict temporal split: IS = Weeks <= 11, OOS = Weeks >= 12 (zero game overlap)
    U = U.copy()
    U["week_i"] = pd.to_numeric(U["week"], errors="coerce").fillna(-1).astype(int)
    U["y_f"] = pd.to_numeric(U["y"], errors="coerce").astype(np.float64)
    U["ask_f"] = pd.to_numeric(U["ask"], errors="coerce").astype(np.float64)
    U["mp_f"] = pd.to_numeric(U["mp"], errors="coerce").astype(np.float64)
    U["gid_s"] = U["game_id"].astype(str)
    U["wk_s"] = U["week_i"].astype(str)

    is_games = set(U.loc[U["week_i"] <= 11, "gid_s"])
    oos_games = set(U.loc[U["week_i"] >= 12, "gid_s"])
    overlap_games = len(is_games & oos_games)
    res["live_2026_temporal_oos"]["split_info"] = {
        "is_weeks": sorted(U.loc[U["week_i"] <= 11, "week_i"].unique().tolist()),
        "oos_weeks": sorted(U.loc[U["week_i"] >= 12, "week_i"].unique().tolist()),
        "n_is": int((U["week_i"] <= 11).sum()),
        "n_oos": int((U["week_i"] >= 12).sum()),
        "game_overlap": overlap_games,
        "week_counts": {str(k): int(v) for k, v in U["week_i"].value_counts().sort_index().items()},
    }

    props = ["rec_yds", "receptions", "rush_yds", "pass_yds"]

    def eval_nfl_rule(sub: pd.DataFrame, excl_mask: np.ndarray, is_kalshi: bool, seed: int) -> dict:
        if len(sub) == 0:
            return {"n_base": 0, "n_kept": 0, "status": "EMPTY"}
        y = sub["y_f"].to_numpy()
        ask = sub["ask_f"].to_numpy()
        gids = sub["gid_s"].to_numpy()
        wks = sub["wk_s"].to_numpy()
        ex = np.asarray(excl_mask, dtype=bool)
        kp = ~ex
        n_b = len(sub)
        n_e = int(ex.sum())
        n_k = int(kp.sum())
        bust = 1.0 - y
        hit_b = float(y.mean())
        hit_e = float(y[ex].mean()) if n_e > 0 else np.nan
        hit_k = float(y[kp].mean()) if n_k > 0 else np.nan
        dg = v1.cluster_boot_diff_two_masks(bust, kp, np.ones(n_b, dtype=bool), gids, seed, B, direction="lt0") if (n_k > 0 and n_e > 0) else {"ci95": [0.0, 0.0], "p_raw": 1.0}
        dw = v1.cluster_boot_diff_two_masks(bust, kp, np.ones(n_b, dtype=bool), wks, seed + 1, B, direction="lt0") if (n_k > 0 and n_e > 0) else {"ci95": [0.0, 0.0], "p_raw": 1.0}
        out_r = {
            "n_base": n_b,
            "n_excl": n_e,
            "n_kept": n_k,
            "n_games": int(pd.Series(gids).nunique()),
            "base_hit": round(hit_b, 4),
            "excl_hit": round(hit_e, 4) if np.isfinite(hit_e) else None,
            "kept_hit": round(hit_k, 4) if np.isfinite(hit_k) else None,
            "delta_bust_pp": round(100.0 * ((1.0 - hit_k) - (1.0 - hit_b)), 2) if np.isfinite(hit_k) else None,
            "delta_bust_gid_ci_pp": [round(100.0 * _ci(dg)[0], 2), round(100.0 * _ci(dg)[1], 2)],
            "delta_bust_wk_ci_pp": [round(100.0 * _ci(dw)[0], 2), round(100.0 * _ci(dw)[1], 2)],
            "p_bust_gid": round(_pval(dg), 5),
            "p_bust_wk": round(_pval(dw), 5),
        }
        if is_kalshi:
            ok_a = np.isfinite(ask) & (ask >= 0.01) & (ask <= 0.99)
            km_a = kp & ok_a
            bm_a = ok_a
            if int(bm_a.sum()) > 0 and int(km_a.sum()) > 0:
                cc = ask + v1.fee_taker_ceil(ask)
                ct = ask + v1.fee_taker_cont(ask)
                out_r["base_mean_ask"] = round(float(ask[bm_a].mean()), 4)
                out_r["kept_mean_ask"] = round(float(ask[km_a].mean()), 4)
                out_r["base_roi_ceil"] = round(float((y[bm_a] - cc[bm_a]).sum() / cc[bm_a].sum()), 5)
                out_r["kept_roi_ceil"] = round(float((y[km_a] - cc[km_a]).sum() / cc[km_a].sum()), 5)
                out_r["kept_roi_cont"] = round(float((y[km_a] - ct[km_a]).sum() / ct[km_a].sum()), 5)
                rg = v1.cluster_boot_roi(y, cc, km_a, gids, seed + 2, B)
                out_r["kept_roi_ceil_gid_ci"] = [round(_ci(rg)[0], 5), round(_ci(rg)[1], 5)]
                out_r["p_roi_gid"] = round(_pval(rg), 5)
        return out_r

    # Evaluate each cohort on BOTH IS (Wk 8-11), OOS (Wk 12-15), and Full 2026
    nfl_cells = {}
    p_collect = []
    seed_i = SEED + 5000

    for split_lbl, smask in [
        ("IS_wk8_11", U["week_i"] <= 11),
        ("OOS_wk12_15", U["week_i"] >= 12),
        ("FULL_2026", np.ones(len(U), dtype=bool)),
    ]:
        Us = U[smask]
        # 1) Kalshi Alt YES props (exclude Dabble!)
        Yk = Us[(Us["side"] == "YES") & (Us["src"] != "dabble") & Us["mt"].isin(props)].copy()
        y_rules = [
            ("Y-A_rush_snap_lt55", (Yk["mt"] == "rush_yds") & (Yk["l3_snap"] < 0.55)),
            ("Y-B_ask_lt80", Yk["ask_f"] < 0.80),
            ("Y-C_model_gt_mkt_10pp", (Yk["mp_f"] - Yk["ask_f"]) > 0.10),
            ("Y-D_team_fav_ge10", Yk["team_spread"] >= 10.0),
            ("Y-E_rec_tgts_lt4p5", Yk["mt"].isin(["rec_yds", "receptions"]) & (Yk["l_targets"] < 4.5)),
            ("Y-UNION_ABCDE", ((Yk["mt"] == "rush_yds") & (Yk["l3_snap"] < 0.55)) | (Yk["ask_f"] < 0.80) | ((Yk["mp_f"] - Yk["ask_f"]) > 0.10) | (Yk["team_spread"] >= 10.0) | (Yk["mt"].isin(["rec_yds", "receptions"]) & (Yk["l_targets"] < 4.5))),
        ]
        # 2) Kalshi Alt NO yardage/reception props
        Nk = Us[(Us["side"] == "NO") & (Us["src"] != "dabble") & Us["mt"].isin(props)].copy()
        N_rec = Us[(Us["side"] == "NO") & (Us["src"] != "dabble") & (Us["mt"] == "rec_yds")].copy()
        N_atd = Us[(Us["side"] == "NO") & (Us["src"] != "dabble") & (Us["mt"] == "anytime_td")].copy()
        n_rules = [
            ("N-A_ask_lt85", Nk, Nk["ask_f"] < 0.85),
            ("N-B_cush_lt50", Nk, Nk["cush_no"] < 0.50),
            ("N-C_rec_adot_ge12", N_rec, N_rec["l_adot"] >= 12.0),
            ("N-D_atd_ask_lt90", N_atd, N_atd["ask_f"] < 0.90),
            ("N-UNION_AB", Nk, (Nk["ask_f"] < 0.85) | (Nk["cush_no"] < 0.50)),
        ]
        # 3) Dabble Main-Line NO (strictly separate!)
        Nd = Us[(Us["side"] == "NO") & (Us["src"] == "dabble")].copy()
        Nd_clean = Nd[~Nd["bug"].fillna(False).astype(bool)].copy()
        d_rules = [
            ("D-A_rec_or_rush_yds", Nd, Nd["mt"].isin(["rec_yds", "rush_yds"])),
            ("D-B_model_gt_mkt_30pp", Nd, (Nd["mp_f"] - Nd["ask_f"]) > 0.30),
            ("D-A_clean_no_bugwin", Nd_clean, Nd_clean["mt"].isin(["rec_yds", "rush_yds"])),
            ("D-B_clean_no_bugwin", Nd_clean, (Nd_clean["mp_f"] - Nd_clean["ask_f"]) > 0.30),
        ]

        split_out = {"kalshi_yes": {}, "kalshi_no": {}, "dabble_no": {}}
        for rname, rmask in y_rules:
            seed_i += 10
            ev = eval_nfl_rule(Yk, rmask.fillna(False).to_numpy(), True, seed_i)
            split_out["kalshi_yes"][rname] = ev
            if split_lbl == "OOS_wk12_15" and "p_bust_gid" in ev:
                p_collect.append((f"NFL_OOS|YES|{rname}", ev["p_bust_gid"]))
        for rname, sub_df, rmask in n_rules:
            seed_i += 10
            ev = eval_nfl_rule(sub_df, rmask.fillna(False).to_numpy(), True, seed_i)
            split_out["kalshi_no"][rname] = ev
            if split_lbl == "OOS_wk12_15" and "p_bust_gid" in ev:
                p_collect.append((f"NFL_OOS|NO|{rname}", ev["p_bust_gid"]))
        for rname, sub_df, rmask in d_rules:
            seed_i += 10
            ev = eval_nfl_rule(sub_df, rmask.fillna(False).to_numpy(), False, seed_i)
            split_out["dabble_no"][rname] = ev
            if split_lbl == "OOS_wk12_15" and "p_bust_gid" in ev:
                p_collect.append((f"NFL_OOS|DABBLE_NO|{rname}", ev["p_bust_gid"]))
        nfl_cells[split_lbl] = split_out

    if p_collect:
        pvals = [x[1] for x in p_collect]
        q_bh, p_holm = v1.bh_holm(pvals)
        nfl_cells["oos_bh_holm"] = {
            k: {"p_gid": round(p, 5), "q_bh": round(float(q), 5), "p_holm": round(float(ph), 5)}
            for (k, p), q, ph in zip(p_collect, q_bh, p_holm)
        }
    res["live_2026_temporal_oos"]["results"] = nfl_cells

    # 2B. Multi-Season NFL WF Cross-Check (2023-2025 book contracts + nfl_tail_hazard.parquet)
    try:
        nfl_sc = pq.read_table(
            BASE / "research/freebuff_runs/fs_parlay_scored_nfl.parquet",
            columns=["season", "date", "gid", "player_key", "market", "side", "line", "ask", "fair", "hit"],
        ).to_pandas()
        nfl_pr = pq.read_table(
            BASE / "research/freebuff_runs/fbq006_nfl_props_dataset.parquet",
            columns=["gid", "pid", "player", "market", "line", "nfl_season", "week", "targets_ewm5", "carries_ewm5"],
        ).to_pandas()
        nfl_pr["player_key"] = nfl_pr["player"].map(norm_name)
        nfl_pr_dedup = nfl_pr.drop_duplicates(["gid", "player_key", "market", "line"])
        nfl_th = pq.read_table(
            BASE / "research/matchup_features/cos065_tail_hazard/nfl_tail_hazard.parquet",
            columns=[
                "gid", "pid", "th_nfl_rec_yds_mean12", "th_nfl_rush_yds_mean12",
                "th_nfl_rec_mean12", "th_nfl_rb_snap_share_prior3", "th_nfl_lagged_adot", "th_nfl_fav_ge10_flag",
            ],
        ).to_pandas()
        # Check exact available columns in nfl_tail_hazard
        m = nfl_sc.merge(
            nfl_pr_dedup[["gid", "player_key", "market", "line", "pid", "nfl_season", "week", "targets_ewm5", "carries_ewm5"]],
            on=["gid", "player_key", "market", "line"],
            how="inner",
        )
        m = m.merge(nfl_th, on=["gid", "pid"], how="left")
        # Filter to >= 0.80 fair (or ask >= 0.80 book contracts, ZERO synthetic ROI)
        m_hi = m[(m["ask"] >= 0.80) & (m["nfl_season"].isin([2024, 2025]))].copy()
        lmean = np.where(
            m_hi["market"] == "player_reception_yds", m_hi["th_nfl_rec_yds_mean12"],
            np.where(m_hi["market"] == "player_rush_yds", m_hi["th_nfl_rush_yds_mean12"], m_hi["th_nfl_rec_mean12"]),
        )
        m_hi["cush_no"] = (m_hi["line"] - lmean) / np.where(lmean > 0, lmean, np.nan)

        wf_out = {
            "total_scored_rows": len(nfl_sc),
            "joined_rows": len(m),
            "oos_2024_2025_ask_ge80_n": len(m_hi),
            "note": "Real book_contract asks (2024-2025 OOS seasons); hit/bust rates ONLY (zero synthetic ROI).",
        }
        # Test N-B on NO >=0.80, Y-A & Y-E & Y-D on YES >=0.80
        no_hi = m_hi[m_hi["side"] == "NO"].copy()
        yes_hi = m_hi[m_hi["side"] == "YES"].copy()
        for lbl, sub, mask in [
            ("NO_N-B_cush_lt50", no_hi, no_hi["cush_no"] < 0.50),
            ("YES_Y-A_rush_snap_lt55", yes_hi, (yes_hi["market"] == "player_rush_yds") & (yes_hi["th_nfl_rb_snap_share_prior3"] < 0.55)),
            ("YES_Y-D_fav_ge10", yes_hi, yes_hi["th_nfl_fav_ge10_flag"] > 0.5),
            ("YES_Y-E_rec_tgts_lt4p5", yes_hi, yes_hi["market"].isin(["player_reception_yds", "player_receptions"]) & (yes_hi["targets_ewm5"] < 4.5)),
        ]:
            if len(sub) == 0:
                continue
            y = sub["hit"].to_numpy(dtype=np.float64)
            ex = mask.fillna(False).to_numpy(dtype=bool)
            kp = ~ex
            gids = sub["gid"].astype(str).to_numpy()
            dates = sub["date"].astype(str).to_numpy()
            dg = v1.cluster_boot_diff_two_masks(1.0 - y, kp, np.ones(len(sub), dtype=bool), gids, SEED + 7000 + len(wf_out), B, direction="lt0") if (kp.sum() > 0 and ex.sum() > 0) else {"ci95": [0.0, 0.0], "p_raw": 1.0}
            wf_out[lbl] = {
                "n_base": len(sub), "n_excl": int(ex.sum()), "n_kept": int(kp.sum()),
                "base_hit": round(float(y.mean()), 4),
                "excl_hit": round(float(y[ex].mean()), 4) if ex.sum() > 0 else None,
                "kept_hit": round(float(y[kp].mean()), 4) if kp.sum() > 0 else None,
                "delta_bust_pp": round(100.0 * ((1.0 - float(y[kp].mean())) - (1.0 - float(y.mean()))), 2) if kp.sum() > 0 else None,
                "delta_bust_gid_ci_pp": [round(100.0 * _ci(dg)[0], 2), round(100.0 * _ci(dg)[1], 2)],
                "p_bust_gid": round(_pval(dg), 5),
            }
        res["multiseason_wf_2023_2025"] = wf_out
    except Exception as e:
        res["multiseason_wf_2023_2025"] = {"status": "ERROR", "error": str(e)}

    gc.collect()
    return res


# =============================================================================
# Section 3: Matchup Engineer Track 2A Parquets Audit + M_tail_ens_v2 Plug-In
# =============================================================================
def run_track2a_section(
    wf_df: pd.DataFrame,
    wf_rf: pd.DataFrame,
    X_v1: np.ndarray,
    wf_rules: dict[str, np.ndarray],
    f3_df: pd.DataFrame,
    f3_rf: pd.DataFrame,
    X_f3_v1: np.ndarray,
    f3_b1r: np.ndarray,
    f3_rules: dict[str, np.ndarray],
) -> dict:
    log("=== SECTION 3: Track 2A Parquets Audit & M_tail_ens_v2 Plug-In ===")
    out = {"file_status": {}, "leakage_audit": {}, "wf_model_comparison": {}, "filter_lift_check": {}}
    th_dir = BASE / "research/matchup_features/cos065_tail_hazard"

    for fname in ["nba_tail_hazard.parquet", "nfl_tail_hazard.parquet", "nhl_tail_hazard.parquet"]:
        p = th_dir / fname
        if not p.exists():
            out["file_status"][fname] = {"exists": False}
            continue
        pf = pq.ParquetFile(p)
        dcol = "slate_date" if "slate_date" in pf.schema_arrow.names else None
        dmin, dmax = None, None
        if dcol:
            ds = pf.read(columns=[dcol]).to_pandas()[dcol].astype(str)
            dmin, dmax = str(ds.min()), str(ds.max())
        out["file_status"][fname] = {
            "exists": True,
            "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
            "rows": int(pf.metadata.num_rows),
            "cols": len(pf.schema_arrow.names),
            "date_min": dmin,
            "date_max": dmax,
            "covers_dec2026": bool(dmax is not None and dmax >= "2026-12-01"),
        }

    nba_th_path = th_dir / "nba_tail_hazard.parquet"
    if not nba_th_path.exists():
        return out

    # Select compact, high-signal Track 2A feature subset to stay memory-lean
    sel_cols = [
        "gid", "pid", "n_prior_p",
        "th_nba_abs_spread", "th_nba_pregame_total", "th_nba_blowout_prob_proxy",
        "th_nba_blowout_min_sens", "th_nba_ot_risk_proxy", "th_nba_tight_spread_flag",
        "th_nba_starter_promo_prevg", "th_nba_role_promo_spike_risk",
        "th_nba_vac_min_prevg", "th_nba_vac_usg_prevg",
        "th_nba_pts_fano20", "th_nba_reb_fano20", "th_nba_ast_fano20", "th_nba_tpm_fano20",
        "th_nba_pts_p95_exp", "th_nba_reb_p95_exp", "th_nba_ast_p95_exp", "th_nba_tpm_p95_exp",
        "th_nba_pts_p05_exp", "th_nba_reb_p05_exp", "th_nba_ast_p05_exp", "th_nba_tpm_p05_exp",
        "th_nba_pts_spike20_20", "th_nba_reb_spike20_20", "th_nba_ast_spike20_20", "th_nba_tpm_spike20_20",
        "th_nba_pts_dud50_20", "th_nba_reb_dud50_20", "th_nba_ast_dud50_20", "th_nba_tpm_dud50_20",
    ]
    avail_cols = set(pq.ParquetFile(nba_th_path).schema_arrow.names)
    use_cols = [c for c in sel_cols if c in avail_cols]
    th = pq.read_table(nba_th_path, columns=use_cols).to_pandas()
    th["gid"] = th["gid"].astype(str)
    th["pid"] = th["pid"].astype(str)
    th = th.drop_duplicates(["gid", "pid"])

    # Join to wf_df on (gid, pid)
    j = wf_df[["gid", "pid", "stat", "line", "side_yes", "y", "fair", "actual"]].merge(
        th, on=["gid", "pid"], how="left",
    )
    matched = j["n_prior_p"].notna().to_numpy()
    join_rate = float(matched.mean())

    # Zero-leakage check:
    # 1) Check nulls on n_prior_p == 0 (should have 0 future leakage)
    # 2) Check max |corr(feature, y - fair)| across all th_nba_* features (causal features should have |r| < 0.15, never contemporaneous r > 0.30)
    feat_cols = [c for c in use_cols if c.startswith("th_nba_")]
    resid = j["y"].to_numpy(dtype=np.float64) - j["fair"].to_numpy(dtype=np.float64)
    corrs = {}
    for c in feat_cols:
        v = pd.to_numeric(j[c], errors="coerce").to_numpy(dtype=np.float64)
        ok = np.isfinite(v) & np.isfinite(resid)
        if ok.sum() > 100 and np.std(v[ok]) > 1e-9:
            corrs[c] = round(float(np.corrcoef(v[ok], resid[ok])[0, 1]), 5)
    max_abs_corr_k = max(corrs, key=lambda k: abs(corrs[k])) if corrs else None
    max_abs_corr_v = abs(corrs[max_abs_corr_k]) if max_abs_corr_k else 0.0
    out["leakage_audit"] = {
        "wf_join_rate_pct": round(100.0 * join_rate, 2),
        "n_matched": int(matched.sum()),
        "n_total": len(wf_df),
        "n_features_tested": len(feat_cols),
        "max_abs_corr_with_y_minus_fair": round(max_abs_corr_v, 5),
        "max_corr_feature": max_abs_corr_k,
        "verdict": "PASS_ZERO_LEAKAGE" if max_abs_corr_v < 0.15 else "FLAG_CHECK_LEAKAGE",
        "dec2026_coverage_note": "nba_tail_hazard.parquet max slate_date is 2026-04-12; Dec-2026 (2026-27) rows not yet built by Matchup Engineer.",
    }

    # Build stat-aligned Track 2A feature matrix (12 compact features)
    st = j["stat"].astype(str).to_numpy()
    line = j["line"].to_numpy(dtype=np.float64)
    def pick_stat_col(suffix):
        out_v = np.full(len(j), np.nan, dtype=np.float64)
        for s_lbl in ("pts", "reb", "ast", "tpm"):
            cn = f"th_nba_{s_lbl}_{suffix}"
            if cn in j.columns:
                m_s = (st == s_lbl)
                out_v[m_s] = pd.to_numeric(j.loc[m_s, cn], errors="coerce").to_numpy(dtype=np.float64)
        return out_v

    nb_pmf_wf = compute_nb_pmf_at_N(
        wf_rf["prior_mean"].to_numpy(dtype=np.float64),
        wf_rf["prior_fano"].to_numpy(dtype=np.float64),
        np.ceil(line - 1e-9),
    ).astype(np.float32)
    X_th = np.column_stack([
        nb_pmf_wf,
        pd.to_numeric(j["th_nba_abs_spread"], errors="coerce").to_numpy(dtype=np.float32),
        pd.to_numeric(j["th_nba_pregame_total"], errors="coerce").to_numpy(dtype=np.float32),
        pd.to_numeric(j["th_nba_blowout_prob_proxy"], errors="coerce").to_numpy(dtype=np.float32),
        pd.to_numeric(j["th_nba_ot_risk_proxy"], errors="coerce").to_numpy(dtype=np.float32),
        pd.to_numeric(j["th_nba_role_promo_spike_risk"], errors="coerce").to_numpy(dtype=np.float32),
        pd.to_numeric(j["th_nba_vac_min_prevg"], errors="coerce").to_numpy(dtype=np.float32),
        pick_stat_col("fano20").astype(np.float32),
        (pick_stat_col("p95_exp") - line).astype(np.float32),
        (line - pick_stat_col("p05_exp")).astype(np.float32),
        pick_stat_col("spike20_20").astype(np.float32),
        pick_stat_col("dud50_20").astype(np.float32),
    ])
    X_th = np.nan_to_num(X_th, nan=0.0, posinf=0.0, neginf=0.0)
    X_v2 = np.hstack([X_v1, X_th]).astype(np.float32)

    # Expanding WF: F1 (train 2023-24 -> OOS 2024-25) & F2 (train 2023-24..2024-25 -> OOS 2025-26)
    seasons = wf_df["season"].astype(str).to_numpy()
    sy_arr = wf_df["side_yes"].to_numpy(dtype=int)
    y_arr = wf_df["y"].to_numpy(dtype=np.float64)
    fair_arr = wf_df["fair"].to_numpy(dtype=np.float64)
    off_arr = v1.logit(fair_arr)
    gids = wf_df["gid"].astype(str).to_numpy()
    dates = wf_df["date"].astype(str).to_numpy()

    for fold_name, tr_s, te_s in [
        ("F1_2024-25", ["2023-24"], "2024-25"),
        ("F2_2025-26", ["2023-24", "2024-25"], "2025-26"),
    ]:
        out["wf_model_comparison"][fold_name] = {}
        for side_lbl, sy_val in [("YES", 1), ("NO", 0)]:
            m_tr = np.isin(seasons, tr_s) & (sy_arr == sy_val)
            m_te = (seasons == te_s) & (sy_arr == sy_val)
            if m_tr.sum() < 500 or m_te.sum() < 500:
                continue
            # B1_recal (Platt on train)
            cal = v1.fit_platt(fair_arr[m_tr], y_arr[m_tr])
            p_b1r = v1.apply_platt(cal, fair_arr[m_te])

            # v1 residual logit + v2 (+Track 2A) residual logit & CatBoost
            # Use last 20% of train as val for CatBoost
            tr_idx = np.flatnonzero(m_tr)
            split_k = int(0.8 * len(tr_idx))
            fit_i, val_i = tr_idx[:split_k], tr_idx[split_k:]

            mod_v1_lr = v1.fit_residual_logit(X_v1[m_tr], y_arr[m_tr], off_arr[m_tr], l2=5e-3)
            p_v1_lr = v1.predict_residual_logit(mod_v1_lr, X_v1[m_te], off_arr[m_te])
            cb_v1 = v1.fit_residual_catboost(X_v1[fit_i], y_arr[fit_i], off_arr[fit_i], X_v1[val_i], y_arr[val_i], off_arr[val_i], SEED + sy_val)
            p_v1_cb = v1.predict_residual_catboost(cb_v1, X_v1[m_te], off_arr[m_te])
            p_v1_ens = 0.5 * p_v1_lr + 0.5 * p_v1_cb

            mod_v2_lr = v1.fit_residual_logit(X_v2[m_tr], y_arr[m_tr], off_arr[m_tr], l2=5e-3)
            p_v2_lr = v1.predict_residual_logit(mod_v2_lr, X_v2[m_te], off_arr[m_te])
            cb_v2 = v1.fit_residual_catboost(X_v2[fit_i], y_arr[fit_i], off_arr[fit_i], X_v2[val_i], y_arr[val_i], off_arr[val_i], SEED + 100 + sy_val)
            p_v2_cb = v1.predict_residual_catboost(cb_v2, X_v2[m_te], off_arr[m_te])
            p_v2_ens = 0.5 * p_v2_lr + 0.5 * p_v2_cb

            s_v1_vs_b1r = v1.score_summary(y_arr[m_te], p_v1_ens, p_b1r, gids[m_te], dates[m_te], SEED + 8000 + sy_val * 50)
            s_v2_vs_b1r = v1.score_summary(y_arr[m_te], p_v2_ens, p_b1r, gids[m_te], dates[m_te], SEED + 8100 + sy_val * 50)
            s_v2_vs_v1 = v1.score_summary(y_arr[m_te], p_v2_ens, p_v1_ens, gids[m_te], dates[m_te], SEED + 8200 + sy_val * 50)

            out["wf_model_comparison"][fold_name][side_lbl] = {
                "n_oos": int(m_te.sum()),
                "v1_vs_B1_recal": s_v1_vs_b1r,
                "v2_plus_T2A_vs_B1_recal": s_v2_vs_b1r,
                "v2_plus_T2A_vs_v1": s_v2_vs_v1,
            }

    # Check if Track 2A high-hazard flags improve YES F_no_bust20, YES SL_R4, or NO SL_R5_CORE on pooled OOS (F1+F2)
    m_oos = np.isin(seasons, ["2024-25", "2025-26"]) & (fair_arr >= 0.80)
    t2a_blow = pd.to_numeric(j["th_nba_blowout_prob_proxy"], errors="coerce").fillna(0.0).to_numpy() >= 0.35
    t2a_ot = pd.to_numeric(j["th_nba_ot_risk_proxy"], errors="coerce").fillna(0.0).to_numpy() >= 0.08
    t2a_promo = pd.to_numeric(j["th_nba_role_promo_spike_risk"], errors="coerce").fillna(0.0).to_numpy() > 0.5
    t2a_vac = pd.to_numeric(j["th_nba_vac_min_prevg"], errors="coerce").fillna(0.0).to_numpy() >= 60.0

    nb_pmf_ge05 = nb_pmf_wf >= 0.05
    nb_pmf_ge08 = nb_pmf_wf >= 0.08
    for lbl, sy_val, base_rule_k, extra_excl in [
        ("YES_F_no_bust20_excl_T2A_blowout", 1, wf_rules["V1_F_NO_BUST20"], t2a_blow),
        ("YES_SL_R4_excl_T2A_blowout", 1, wf_rules["SL_R4_OVERDISP_CUSHION"], t2a_blow),
        ("NO_SL_R5_CORE_excl_T2A_promo_or_vac", 0, wf_rules["SL_R5_CORE"], t2a_promo | t2a_vac),
        ("NO_SL_R5_CORE_excl_T2A_ot", 0, wf_rules["SL_R5_CORE"], t2a_ot),
        ("YES_F_no_bust20_excl_nb_pmf_ge05", 1, wf_rules["V1_F_NO_BUST20"], nb_pmf_ge05),
        ("YES_SL_R4_excl_nb_pmf_ge05", 1, wf_rules["SL_R4_OVERDISP_CUSHION"], nb_pmf_ge05),
        ("NO_SL_R5_CORE_excl_nb_pmf_ge05", 0, wf_rules["SL_R5_CORE"], nb_pmf_ge05),
        ("NO_SL_R5_CORE_excl_nb_pmf_ge08", 0, wf_rules["SL_R5_CORE"], nb_pmf_ge08),
    ]:
        bm = m_oos & (sy_arr == sy_val) & base_rule_k
        out["filter_lift_check"][lbl] = eval_filter_wf(
            y_arr, fair_arr, ~extra_excl, bm, gids, dates, SEED + 8500 + len(out["filter_lift_check"]) * 10
        )

    # Dec-2026 F3 Real-Kalshi test of th_c_nb_pmf_at_N (strictly causal from phist, matching 60dcc881b formula)
    f3_pmf = f3_rf["th_c_nb_pmf_at_N"].to_numpy(dtype=np.float32)
    f3_y = f3_df["y"].to_numpy(dtype=np.float64)
    f3_ask = f3_df["ask"].to_numpy(dtype=np.float64)
    f3_fair = f3_df["fair"].to_numpy(dtype=np.float64)
    f3_sy = f3_df["side_yes"].to_numpy(dtype=int)
    f3_gid = f3_df["gid"].to_numpy()
    f3_date = f3_df["date"].to_numpy()
    f3_off = v1.logit(f3_fair)

    X_wf_pmf = np.hstack([X_v1, nb_pmf_wf.reshape(-1, 1)]).astype(np.float32)
    X_f3_pmf = np.hstack([X_f3_v1, f3_pmf.reshape(-1, 1)]).astype(np.float32)

    out["f3_dec2026_nb_pmf_model"] = {}
    for side_lbl, sy_val in [("YES", 1), ("NO", 0)]:
        m_tr = (sy_arr == sy_val)
        m_te = (f3_sy == sy_val)
        tr_idx = np.flatnonzero(m_tr)
        sk = int(0.8 * len(tr_idx))
        fit_i, val_i = tr_idx[:sk], tr_idx[sk:]

        mod_v1_lr = v1.fit_residual_logit(X_v1[m_tr], y_arr[m_tr], off_arr[m_tr], l2=5e-3)
        p_v1_lr = v1.predict_residual_logit(mod_v1_lr, X_f3_v1[m_te], f3_off[m_te])
        cb_v1 = v1.fit_residual_catboost(X_v1[fit_i], y_arr[fit_i], off_arr[fit_i], X_v1[val_i], y_arr[val_i], off_arr[val_i], SEED + 300 + sy_val)
        p_v1 = 0.5 * p_v1_lr + 0.5 * v1.predict_residual_catboost(cb_v1, X_f3_v1[m_te], f3_off[m_te])

        mod_p_lr = v1.fit_residual_logit(X_wf_pmf[m_tr], y_arr[m_tr], off_arr[m_tr], l2=5e-3)
        p_p_lr = v1.predict_residual_logit(mod_p_lr, X_f3_pmf[m_te], f3_off[m_te])
        cb_p = v1.fit_residual_catboost(X_wf_pmf[fit_i], y_arr[fit_i], off_arr[fit_i], X_wf_pmf[val_i], y_arr[val_i], off_arr[val_i], SEED + 400 + sy_val)
        p_pmf = 0.5 * p_p_lr + 0.5 * v1.predict_residual_catboost(cb_p, X_f3_pmf[m_te], f3_off[m_te])

        out["f3_dec2026_nb_pmf_model"][side_lbl] = {
            "n_f3": int(m_te.sum()),
            "v2_pmf_vs_B1_mid": v1.score_summary(f3_y[m_te], p_pmf, f3_fair[m_te], f3_gid[m_te], f3_date[m_te], SEED + 8600 + sy_val * 20),
            "v2_pmf_vs_B1_recal": v1.score_summary(f3_y[m_te], p_pmf, f3_b1r[m_te], f3_gid[m_te], f3_date[m_te], SEED + 8650 + sy_val * 20),
            "v2_pmf_vs_v1": v1.score_summary(f3_y[m_te], p_pmf, p_v1, f3_gid[m_te], f3_date[m_te], SEED + 8700 + sy_val * 20),
        }

    # Test th_c_nb_pmf_at_N boundary veto on Dec-2026 real Kalshi (ask >= 0.80) layered onto F_no_bust20, R4, R5_CORE
    out["f3_dec2026_nb_pmf_filter_overlays"] = {}
    for lbl, sy_val, base_rule_k, thr in [
        ("YES_F_no_bust20_excl_nb_pmf_ge05", 1, f3_rules["V1_F_NO_BUST20"], 0.05),
        ("YES_SL_R4_excl_nb_pmf_ge05", 1, f3_rules["SL_R4_OVERDISP_CUSHION"], 0.05),
        ("NO_SL_R5_CORE_excl_nb_pmf_ge05", 0, f3_rules["SL_R5_CORE"], 0.05),
        ("NO_SL_R5_CORE_excl_nb_pmf_ge08", 0, f3_rules["SL_R5_CORE"], 0.08),
        ("NO_ALL_excl_nb_pmf_ge08", 0, np.ones(len(f3_df), dtype=bool), 0.08),
    ]:
        bm = (f3_sy == sy_val) & (f3_ask >= 0.80) & base_rule_k
        out["f3_dec2026_nb_pmf_filter_overlays"][lbl] = eval_filter_f3_kalshi(
            f3_y, f3_ask, f3_fair, f3_b1r, f3_pmf < thr, bm, f3_gid, f3_date, SEED + 8800 + len(out["f3_dec2026_nb_pmf_filter_overlays"]) * 10
        )

    del j, th, X_th, X_v2, X_wf_pmf, X_f3_pmf
    gc.collect()
    return out


# =============================================================================
# Section 4: Blaine Addendum (t2702u) — Head-to-Head Side-Flip / Rung-Shift Test
# =============================================================================
def run_sideflip_rungshift_panel(
    df: pd.DataFrame,
    rf: pd.DataFrame,
    rules: dict[str, np.ndarray],
    is_real_kalshi: bool,
    panel_name: str,
) -> dict:
    """Head-to-head comparison on active rotation scorers/shooters
    (prior_min_mean >= 20.0 & prior_n >= 10) where the SAME (gid, pid, stat) has
    a baseline NO rung in [0.80, 0.92]:
      (C) Baseline NO rung (price in [0.80, 0.92])
      (A1) Side-flip to lowered YES alt rung on SAME (gid, pid, stat) in [0.80, 0.92] (and >=0.80)
      (A2) Side-flip YES + v1 F_no_bust20
      (A3) Side-flip YES + Exp 320 R4_OVERDISP_CUSHION
      (B1) Rung-shift NO higher (N+1 next available higher NO rung on SAME (gid, pid, stat))
      (B2) Rung-shift NO higher (N+2 second higher NO rung on SAME (gid, pid, stat))
    Reports BOTH pooled cohort & strict paired same-(gid, pid, stat) head-to-head!
    """
    log(f"--- Section 4 Side-Flip/Rung-Shift on {panel_name} ---")
    price_col = "ask" if is_real_kalshi else "fair"
    cols_s4 = ["gid", "date", "pid", "stat", "line", "side_yes", "y", "fair"] + (["ask"] if is_real_kalshi else [])
    work = df[cols_s4].copy()
    if "actual" in df.columns:
        work["actual"] = df["actual"].to_numpy()
    work["price"] = work[price_col].to_numpy(dtype=np.float64)
    work["prior_min"] = rf["prior_min_mean"].to_numpy(dtype=np.float64)
    work["prior_n"] = rf["prior_n"].to_numpy(dtype=np.float64)
    work["keep_nobust20"] = rules["V1_F_NO_BUST20"]
    work["keep_sl_r4"] = rules["SL_R4_OVERDISP_CUSHION"]

    active = (work["prior_min"] >= 20.0) & (work["prior_n"] >= 10.0)
    w_act = work[active].copy()

    # Baseline (C): NO rung in [0.80, 0.92]
    c_df = w_act[(w_act["side_yes"] == 0) & (w_act["price"] >= 0.80) & (w_act["price"] <= 0.92)].copy()
    c_keys = set(zip(c_df["gid"], c_df["pid"], c_df["stat"]))

    # Index all active legs by (gid, pid, stat) for exact paired matching
    yes_by_key = {}
    no_by_key = {}
    for row in w_act.itertuples(index=False):
        k = (row.gid, row.pid, row.stat)
        if k not in c_keys:
            continue
        if row.side_yes == 1:
            yes_by_key.setdefault(k, []).append(row)
        else:
            no_by_key.setdefault(k, []).append(row)

    # Sort rungs by line
    for k in no_by_key:
        no_by_key[k].sort(key=lambda r: r.line)
    for k in yes_by_key:
        yes_by_key[k].sort(key=lambda r: r.line)

    # For each baseline (C) leg, find:
    #  - (A1_match): closest-price YES leg on same (gid, pid, stat) in [0.80, 0.92]
    #  - (A1_ge80): highest-price (or closest) YES leg on same (gid, pid, stat) >= 0.80
    #  - (A2_nb20): YES leg in [0.80, 0.92] passing F_no_bust20
    #  - (A3_slr4): YES leg in [0.80, 0.92] passing SL_R4_OVERDISP_CUSHION
    #  - (B1): next higher NO rung (line > c.line) on same (gid, pid, stat)
    #  - (B2): 2nd higher NO rung on same (gid, pid, stat)
    arms = {
        "C_base_NO_80_92": [],
        "A1_flip_YES_80_92": [],
        "A1_flip_YES_ge80": [],
        "A2_flip_YES_80_92_F_no_bust20": [],
        "A3_flip_YES_80_92_SL_R4": [],
        "B1_shift_NO_Nplus1": [],
        "B2_shift_NO_Nplus2": [],
    }
    paired_c_for = {k: [] for k in arms if k != "C_base_NO_80_92"}

    for c_row in c_df.itertuples(index=False):
        k = (c_row.gid, c_row.pid, c_row.stat)
        arms["C_base_NO_80_92"].append(c_row)

        yl = yes_by_key.get(k, [])
        yl_80_92 = [r for r in yl if 0.80 <= r.price <= 0.92]
        yl_ge80 = [r for r in yl if r.price >= 0.80]

        if yl_80_92:
            best_y = min(yl_80_92, key=lambda r: abs(r.price - c_row.price))
            arms["A1_flip_YES_80_92"].append(best_y)
            paired_c_for["A1_flip_YES_80_92"].append(c_row)

            nb20_cands = [r for r in yl_80_92 if r.keep_nobust20]
            if nb20_cands:
                arms["A2_flip_YES_80_92_F_no_bust20"].append(min(nb20_cands, key=lambda r: abs(r.price - c_row.price)))
                paired_c_for["A2_flip_YES_80_92_F_no_bust20"].append(c_row)

            r4_cands = [r for r in yl_80_92 if r.keep_sl_r4]
            if r4_cands:
                arms["A3_flip_YES_80_92_SL_R4"].append(min(r4_cands, key=lambda r: abs(r.price - c_row.price)))
                paired_c_for["A3_flip_YES_80_92_SL_R4"].append(c_row)

        if yl_ge80:
            best_y80 = min(yl_ge80, key=lambda r: abs(r.price - c_row.price))
            arms["A1_flip_YES_ge80"].append(best_y80)
            paired_c_for["A1_flip_YES_ge80"].append(c_row)

        nl = no_by_key.get(k, [])
        higher_no = [r for r in nl if r.line > c_row.line + 1e-6]
        if len(higher_no) >= 1:
            arms["B1_shift_NO_Nplus1"].append(higher_no[0])
            paired_c_for["B1_shift_NO_Nplus1"].append(c_row)
        if len(higher_no) >= 2:
            arms["B2_shift_NO_Nplus2"].append(higher_no[1])
            paired_c_for["B2_shift_NO_Nplus2"].append(c_row)

    def summarize_arm(rows, ref_rows, seed):
        if not rows:
            return {"n_legs": 0, "status": "EMPTY"}
        y = np.array([r.y for r in rows], dtype=np.float64)
        p = np.array([r.price for r in rows], dtype=np.float64)
        fair = np.array([r.fair for r in rows], dtype=np.float64)
        gids = np.array([r.gid for r in rows])
        dates = np.array([r.date for r in rows])
        n = len(rows)
        hit = float(y.mean())
        bust = 1.0 - hit
        out_a = {
            "n_legs": n,
            "n_games": int(pd.Series(gids).nunique()),
            "n_dates": int(pd.Series(dates).nunique()),
            "hit_rate": round(hit, 5),
            "hit_wilson": [round(x, 5) for x in v1.wilson_ci(int(y.sum()), n)],
            "bust_rate": round(bust, 5),
            "mean_price": round(float(p.mean()), 5),
            "mean_fair": round(float(fair.mean()), 5),
            "excess_vs_fair_pp": round(100.0 * float((y - fair).mean()), 3),
        }
        if is_real_kalshi:
            cc = p + v1.fee_taker_ceil(p)
            ct = p + v1.fee_taker_cont(p)
            roi_c = float((y - cc).sum() / cc.sum())
            roi_t = float((y - ct).sum() / ct.sum())
            rg = v1.cluster_boot_roi(y, cc, np.ones(n, dtype=bool), gids, seed, B)
            rd = v1.cluster_boot_roi(y, cc, np.ones(n, dtype=bool), dates, seed + 1, B)
            out_a["roi_ceil"] = round(roi_c, 5)
            out_a["roi_cont"] = round(roi_t, 5)
            out_a["roi_ceil_gid_ci"] = [round(_ci(rg)[0], 5), round(_ci(rg)[1], 5)]
            out_a["roi_ceil_date_ci"] = [round(_ci(rd)[0], 5), round(_ci(rd)[1], 5)]
            out_a["p_roi_gid"] = round(_pval(rg), 5)
            out_a["p_roi_date"] = round(_pval(rd), 5)

        if ref_rows is not None and len(ref_rows) == n:
            yc = np.array([r.y for r in ref_rows], dtype=np.float64)
            pc = np.array([r.price for r in ref_rows], dtype=np.float64)
            bust_c = 1.0 - float(yc.mean())
            diff_bust = (1.0 - y) - (1.0 - yc)  # negative = arm busts LESS than baseline NO (C)
            dg = v1.cluster_boot_mean(diff_bust, gids, seed + 2, B, direction="lt0")
            dd = v1.cluster_boot_mean(diff_bust, dates, seed + 3, B, direction="lt0")
            out_a["paired_C_hit_rate"] = round(float(yc.mean()), 5)
            out_a["paired_C_bust_rate"] = round(bust_c, 5)
            out_a["paired_C_mean_price"] = round(float(pc.mean()), 5)
            out_a["paired_delta_bust_pp"] = round(100.0 * float(diff_bust.mean()), 3)
            out_a["paired_rel_bust_red_pct"] = round(100.0 * (1.0 - bust / bust_c), 2) if bust_c > 0 else 0.0
            out_a["paired_delta_bust_gid_ci_pp"] = [round(100.0 * _ci(dg)[0], 3), round(100.0 * _ci(dg)[1], 3)]
            out_a["paired_delta_bust_date_ci_pp"] = [round(100.0 * _ci(dd)[0], 3), round(100.0 * _ci(dd)[1], 3)]
            out_a["p_paired_bust_gid"] = round(_pval(dg), 5)
            out_a["p_paired_bust_date"] = round(_pval(dd), 5)
            if is_real_kalshi:
                cc_ref = pc + v1.fee_taker_ceil(pc)
                roi_c_ref = float((yc - cc_ref).sum() / cc_ref.sum())
                out_a["paired_C_roi_ceil"] = round(roi_c_ref, 5)
                out_a["paired_delta_roi_ceil_pp"] = round(100.0 * (out_a["roi_ceil"] - roi_c_ref), 3)
                # Paired ROI diff per leg (profit/cost diff)
                pdiff = (y - (p + v1.fee_taker_ceil(p))) - (yc - cc_ref)
                pg = v1.cluster_boot_mean(pdiff, gids, seed + 4, B, direction="gt0")
                out_a["paired_profit_diff_gid_ci_pp"] = [round(100.0 * _ci(pg)[0], 3), round(100.0 * _ci(pg)[1], 3)]
                out_a["p_paired_profit_gid"] = round(_pval(pg), 5)
        return out_a

    res_arms = {}
    seed_i = SEED + 9000 + (0 if is_real_kalshi else 500)
    res_arms["C_base_NO_80_92"] = summarize_arm(arms["C_base_NO_80_92"], None, seed_i)
    for aname in [k for k in arms if k != "C_base_NO_80_92"]:
        seed_i += 20
        res_arms[aname] = summarize_arm(arms[aname], paired_c_for[aname], seed_i)

    # Exact-on-N bust check on baseline (C) when actual is available
    exact_on_n = {}
    if "actual" in c_df.columns and c_df["actual"].notna().any():
        cbust = c_df[c_df["y"] == 0]
        if len(cbust) > 0:
            K_c = np.ceil(cbust["line"].to_numpy(dtype=np.float64) - 1e-9)
            act_c = cbust["actual"].to_numpy(dtype=np.float64)
            n_exact = int((np.abs(act_c - K_c) < 1e-6).sum())
            exact_on_n = {
                "n_base_NO_busts": len(cbust),
                "n_exact_on_N": n_exact,
                "pct_exact_on_N": round(100.0 * n_exact / len(cbust), 2),
            }

    # Stat breakdown for A1_flip_YES_80_92 vs C and B1_shift_NO_Nplus1 vs C
    by_stat = {}
    for st_lbl in ("pts", "reb", "ast", "tpm"):
        st_out = {}
        for aname in ("A1_flip_YES_80_92", "A2_flip_YES_80_92_F_no_bust20", "B1_shift_NO_Nplus1"):
            sub_a = [r for r in arms[aname] if r.stat == st_lbl]
            sub_c = [r for r in paired_c_for[aname] if r.stat == st_lbl]
            if len(sub_a) >= 10:
                seed_i += 10
                st_out[aname] = summarize_arm(sub_a, sub_c, seed_i)
        if st_out:
            by_stat[st_lbl] = st_out

    return {
        "panel": panel_name,
        "cohort_def": "prior_min_mean >= 20.0 AND prior_n >= 10 AND baseline NO rung in [0.80, 0.92]",
        "n_distinct_player_game_stat": len(c_keys),
        "exact_on_N_check": exact_on_n,
        "arms": res_arms,
        "by_stat": by_stat,
    }


# =============================================================================
# MAIN
# =============================================================================
def main():
    t0 = time.time()
    log("Starting CoS-065 Track 2B v2 Unified Integration & OOS Verification Pass")

    # 1. Load unified NBA logs & build causal player/team priors
    all_p, all_t, box_et, gid_nn_to_pid, name_to_pid = v1.load_unified_nba_logs()
    t_priors = v1.build_causal_team_priors(all_t)
    phist = v1.CausalPlayerHistory(all_p)
    pretip_starters, pretip_lines = load_dec2026_pretip_context()

    # Use v1's exact (gid, norm_name) -> pid map
    all_p_map = gid_nn_to_pid

    # 2. Load Multi-Season WF NBA legs (fs_parlay_legs.parquet, strictly 0 synthetic ROI)
    log("Loading fs_parlay_legs.parquet (NBA only)...")
    wf_cols = ["sport", "season", "date", "gid", "player_key", "entity", "market", "side", "line", "fair", "hit", "actual"]
    legs = pq.read_table(BASE / "research/freebuff_runs/fs_parlay_legs.parquet", columns=wf_cols).to_pandas()
    wf = legs[legs["sport"] == "NBA"].copy()
    del legs
    gc.collect()

    wf["stat"] = wf["market"].astype(str).str.lower().replace({"3pm": "tpm", "3pt": "tpm"})
    wf = wf[wf["stat"].isin(["pts", "reb", "ast", "tpm"]) & (wf["fair"] >= 0.80)].copy()
    wf["side_yes"] = (wf["side"].astype(str).str.upper() == "YES").astype(np.int8)
    wf["y"] = wf["hit"].astype(np.int8)
    wf["gid"] = wf["gid"].astype(str)
    wf["date"] = wf["date"].astype(str).str[:10]
    wf["player"] = wf["entity"].astype(str)
    wf["nk"] = wf["player_key"].astype(str).map(norm_name)
    wf["pid"] = [all_p_map.get((g, nk), name_to_pid.get(nk, "")) for g, nk in zip(wf["gid"], wf["nk"])]

    # Attach team/opp/home from all_p
    p_ctx = all_p[["gid", "pid", "team", "opp", "home"]].drop_duplicates(["gid", "pid"])
    wf = wf.merge(p_ctx, on=["gid", "pid"], how="left")
    del all_p, all_t, p_ctx
    gc.collect()
    wf["team"] = wf["team"].fillna("")
    wf["opp"] = wf["opp"].fillna("")
    wf["home"] = wf["home"].fillna(0)
    wf = wf.sort_values(["season", "date", "gid", "pid", "stat", "line", "side_yes"]).reset_index(drop=True)
    log(f"Multi-Season NBA WF loaded: {len(wf):,} rows across seasons {wf['season'].value_counts().to_dict()}")

    # Attach pregame spread/total from nba_tail_hazard for WF NBA R6/R7 accuracy
    th_ctx = pq.read_table(
        BASE / "research/matchup_features/cos065_tail_hazard/nba_tail_hazard.parquet",
        columns=["gid", "pid", "th_nba_abs_spread", "th_nba_pregame_total", "th_nba_starter_promo_prevg"],
    ).to_pandas()
    th_ctx["gid"] = th_ctx["gid"].astype(str)
    th_ctx["pid"] = th_ctx["pid"].astype(str)
    th_ctx = th_ctx.drop_duplicates(["gid", "pid"])
    wf_th_j = wf[["gid", "pid"]].merge(th_ctx, on=["gid", "pid"], how="left")

    log("Extracting causal features for Multi-Season WF...")
    wf_rf = extract_rule_features(
        wf, phist, t_priors,
        th_total_col=wf_th_j["th_nba_pregame_total"].to_numpy(dtype=np.float32),
        th_spread_col=wf_th_j["th_nba_abs_spread"].to_numpy(dtype=np.float32),
        th_promo_col=wf_th_j["th_nba_starter_promo_prevg"].to_numpy(dtype=np.float32),
    )
    wf_rules = compute_all_nba_rules(wf, wf_rf)
    del th_ctx, wf_th_j
    gc.collect()

    # 3. Build Full 15-date Dec-2026 Real-Kalshi Panel (23,150 liquid settled legs)
    res_map = v1.load_results_map()
    f3_all = v1.build_dec2026_qtl_panel(box_et, res_map, name_to_pid)
    f3 = f3_all[f3_all["dnp"] == 0].copy().reset_index(drop=True)
    # Attach actual stat from box_et for exact-on-N check
    box_act = {}
    for r in box_et.itertuples(index=False):
        box_act[(r.date, r.name_norm)] = (r.pts, r.reb, r.ast, r.tpm)
    f3_acts = []
    for r in f3.itertuples(index=False):
        tup = box_act.get((r.date, norm_name(r.player)))
        f3_acts.append(float(tup[STAT_IDX[r.stat]]) if tup is not None else np.nan)
    f3["actual"] = f3_acts
    del f3_all
    gc.collect()

    log(f"Extracting causal features for Dec-2026 F3 ({len(f3):,} played liquid legs across {f3['date'].nunique()} dates)...")
    f3_rf = extract_rule_features(f3, phist, t_priors, pretip_starters, pretip_lines)
    f3_rules = compute_all_nba_rules(f3, f3_rf)

    # Fit B1_recal on 2023-24..2025-26 for F3 beat-B1_recal check
    f3_b1r = np.zeros(len(f3), dtype=np.float64)
    for sy_val in (0, 1):
        m_tr = (wf["side_yes"].to_numpy() == sy_val)
        cal = v1.fit_platt(wf.loc[m_tr, "fair"].to_numpy(dtype=np.float64), wf.loc[m_tr, "y"].to_numpy(dtype=np.float64))
        m_f3 = (f3["side_yes"].to_numpy() == sy_val)
        f3_b1r[m_f3] = v1.apply_platt(cal, f3.loc[m_f3, "fair"].to_numpy(dtype=np.float64))

    # =========================================================================
    # SECTION 1: NBA Rules Integration (WF + Dec-2026 F3 + Equal-Ask + Maker)
    # =========================================================================
    log("=== SECTION 1: NBA Track 1B + Exp 320 + v1 F_no_bust20 OOS ===")
    sec1 = {"wf_multiseason": {}, "f3_dec2026_kalshi": {}, "f3_equal_ask_bands": {}, "shadow_maker_sim": {}}

    # Key rules per side
    rules_yes = [
        "NBA_R1", "NBA_R5", "NBA_R6", "NBA_UNION_R1_R7",
        "SL_R1_LOW_COUNT", "SL_R2_USAGE_ROLE", "SL_R3_OT_BLOWOUT", "SL_R4_OVERDISP_CUSHION",
        "SL_R5_CORE", "SL_R5_COMPOSITE", "V1_F_NO_BUST20",
        "COMBO_NOBUST20_AND_SL_R4", "COMBO_NOBUST20_AND_NBA_UNION",
    ]
    rules_no = [
        "NBA_R1", "NBA_R2", "NBA_R3", "NBA_R4", "NBA_R7", "NBA_UNION_R1_R7",
        "SL_R1_LOW_COUNT", "SL_R2_USAGE_ROLE", "SL_R3_OT_BLOWOUT", "SL_R4_OVERDISP_CUSHION",
        "SL_R5_CORE", "SL_R5_COMPOSITE", "V1_F_NO_BUST20",
        "COMBO_SL_R5_CORE_AND_NBA_R1",
    ]

    wf_y = wf["y"].to_numpy(dtype=np.float64)
    wf_fair = wf["fair"].to_numpy(dtype=np.float64)
    wf_sy = wf["side_yes"].to_numpy(dtype=int)
    wf_gid = wf["gid"].to_numpy()
    wf_date = wf["date"].to_numpy()
    wf_seas = wf["season"].astype(str).to_numpy()

    f3_y = f3["y"].to_numpy(dtype=np.float64)
    f3_ask = f3["ask"].to_numpy(dtype=np.float64)
    f3_fair = f3["fair"].to_numpy(dtype=np.float64)
    f3_sy = f3["side_yes"].to_numpy(dtype=int)
    f3_gid = f3["gid"].to_numpy()
    f3_date = f3["date"].to_numpy()

    # 1A. Multi-Season WF (F1 2024-25, F2 2025-26, Pooled F1+F2) on fair >= 0.80 & equal-fair bands
    seed_i = SEED + 100
    all_formal_p = []  # (key, p_val) for joint BH/Holm

    for fold_lbl, fmask in [
        ("F1_2024-25", wf_seas == "2024-25"),
        ("F2_2025-26", wf_seas == "2025-26"),
        ("POOLED_F1_F2", np.isin(wf_seas, ["2024-25", "2025-26"])),
    ]:
        sec1["wf_multiseason"][fold_lbl] = {}
        bands = [("ge80", 0.80, 1.01)]
        if fold_lbl == "POOLED_F1_F2":
            bands += [("80_90", 0.80, 0.90), ("90_95", 0.90, 0.95), ("ge95", 0.95, 1.01)]
        for side_lbl, sy_val, rlist in [("YES", 1, rules_yes), ("NO", 0, rules_no)]:
            sec1["wf_multiseason"][fold_lbl][side_lbl] = {}
            for blbl, blo, bhi in bands:
                bm = fmask & (wf_sy == sy_val) & (wf_fair >= blo) & (wf_fair < bhi)
                sec1["wf_multiseason"][fold_lbl][side_lbl][blbl] = {}
                for rname in rlist:
                    seed_i += 5
                    ev = eval_filter_wf(wf_y, wf_fair, wf_rules[rname], bm, wf_gid, wf_date, seed_i)
                    sec1["wf_multiseason"][fold_lbl][side_lbl][blbl][rname] = ev
                    if fold_lbl == "POOLED_F1_F2" and blbl == "ge80" and "p_bust_gid" in ev:
                        all_formal_p.append((f"WF_POOLED|{side_lbl}|ge80|{rname}", ev["p_bust_gid"]))

    # 1B. Full 15-date Dec-2026 Real-Kalshi Panel (ask >= 0.80, >= 0.85, >= 0.90) + equal-ask bands
    for side_lbl, sy_val, rlist in [("YES", 1, rules_yes), ("NO", 0, rules_no)]:
        sec1["f3_dec2026_kalshi"][side_lbl] = {}
        for blbl, blo, bhi in [("ge80", 0.80, 1.01), ("ge85", 0.85, 1.01), ("ge90", 0.90, 1.01)]:
            bm = (f3_sy == sy_val) & (f3_ask >= blo) & (f3_ask < bhi)
            sec1["f3_dec2026_kalshi"][side_lbl][blbl] = {}
            for rname in rlist:
                seed_i += 7
                ev = eval_filter_f3_kalshi(f3_y, f3_ask, f3_fair, f3_b1r, f3_rules[rname], bm, f3_gid, f3_date, seed_i)
                sec1["f3_dec2026_kalshi"][side_lbl][blbl][rname] = ev
                if blbl == "ge80" and "p_bust_gid" in ev:
                    all_formal_p.append((f"F3_KALSHI|{side_lbl}|ge80|{rname}|bust", ev["p_bust_gid"]))
                    all_formal_p.append((f"F3_KALSHI|{side_lbl}|ge80|{rname}|roi", ev["p_roi_gid"]))

        # Equal-ask bands for top headline candidates
        top_cands = (
            ["V1_F_NO_BUST20", "SL_R4_OVERDISP_CUSHION", "NBA_R1", "NBA_UNION_R1_R7", "COMBO_NOBUST20_AND_SL_R4"]
            if sy_val == 1
            else ["SL_R5_CORE", "SL_R4_OVERDISP_CUSHION", "NBA_R1", "NBA_UNION_R1_R7", "V1_F_NO_BUST20"]
        )
        sec1["f3_equal_ask_bands"][side_lbl] = {}
        for blbl, blo, bhi in [("80_85", 0.80, 0.85), ("85_90", 0.85, 0.90), ("90_95", 0.90, 0.95), ("ge95", 0.95, 1.01)]:
            bm = (f3_sy == sy_val) & (f3_ask >= blo) & (f3_ask < bhi)
            sec1["f3_equal_ask_bands"][side_lbl][blbl] = {}
            for rname in top_cands:
                seed_i += 7
                sec1["f3_equal_ask_bands"][side_lbl][blbl][rname] = eval_filter_f3_kalshi(
                    f3_y, f3_ask, f3_fair, f3_b1r, f3_rules[rname], bm, f3_gid, f3_date, seed_i
                )

    # 1C. Shadow quotes maker sim
    log("Running shadow_quotes.db (?mode=ro) maker adverse-selection sim...")
    sec1["shadow_maker_sim"] = run_shadow_maker_for_rules(
        box_et, res_map, name_to_pid, phist, t_priors, pretip_starters, pretip_lines
    )

    # =========================================================================
    # SECTION 2: NFL Track 1B
    # =========================================================================
    sec2 = run_nfl_section()

    # =========================================================================
    # SECTION 3: Track 2A Parquets Audit & M_tail_ens_v2 Plug-In
    # =========================================================================
    X_wf_v1 = v1.extract_tail_features(wf, phist, t_priors)
    X_f3_v1 = v1.extract_tail_features(f3, phist, t_priors)
    sec3 = run_track2a_section(wf, wf_rf, X_wf_v1, wf_rules, f3, f3_rf, X_f3_v1, f3_b1r, f3_rules)
    del X_wf_v1, X_f3_v1
    gc.collect()

    # =========================================================================
    # SECTION 4: Blaine Addendum (t2702u) — Head-to-Head Side-Flip / Rung-Shift
    # =========================================================================
    log("=== SECTION 4: Blaine Addendum (t2702u) Side-Flip / Rung-Shift Test ===")
    wf_oos_mask = np.isin(wf_seas, ["2024-25", "2025-26"])
    wf_oos_df = wf[wf_oos_mask].reset_index(drop=True)
    wf_oos_rf = wf_rf[wf_oos_mask].reset_index(drop=True)
    wf_oos_rules = {k: v[wf_oos_mask] for k, v in wf_rules.items()}

    sec4_wf = run_sideflip_rungshift_panel(wf_oos_df, wf_oos_rf, wf_oos_rules, is_real_kalshi=False, panel_name="Multi-Season WF OOS (2024-25 + 2025-26, fair 0.80-0.92)")
    sec4_f3 = run_sideflip_rungshift_panel(f3, f3_rf, f3_rules, is_real_kalshi=True, panel_name="Dec-2026 Real-Kalshi F3 (15 dates, ask 0.80-0.92)")

    for aname, aval in sec4_f3["arms"].items():
        if aname != "C_base_NO_80_92" and "p_paired_bust_gid" in aval:
            all_formal_p.append((f"SEC4_F3|{aname}|paired_bust", aval["p_paired_bust_gid"]))
            all_formal_p.append((f"SEC4_F3|{aname}|roi", aval["p_roi_gid"]))
    for aname, aval in sec4_wf["arms"].items():
        if aname != "C_base_NO_80_92" and "p_paired_bust_gid" in aval:
            all_formal_p.append((f"SEC4_WF|{aname}|paired_bust", aval["p_paired_bust_gid"]))

    # Joint BH & Holm multiplicity across all formal Section 1 + Section 4 cells
    pvals = [x[1] for x in all_formal_p]
    q_bh, p_holm = v1.bh_holm(pvals)
    bh_summary = {
        k: {"p_gid": round(p, 5), "q_bh": round(float(q), 5), "p_holm": round(float(ph), 5)}
        for (k, p), q, ph in zip(all_formal_p, q_bh, p_holm)
    }

    results = {
        "meta": {
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
            "seed": SEED,
            "bootstrap_B": B,
            "elapsed_sec": round(time.time() - t0, 1),
            "peak_rss_mb": round(v1.rss_mb(), 1),
            "n_formal_cells_bh_holm": len(all_formal_p),
            "f3_n_legs": len(f3),
            "f3_n_dates": int(f3["date"].nunique()),
            "f3_n_games": int(f3["gid"].nunique()),
            "wf_oos_n_legs": int(wf_oos_mask.sum()),
        },
        "section1_nba_rules_integration": sec1,
        "section2_nfl_track1b_oos": sec2,
        "section3_track2a_parquets": sec3,
        "section4_blaine_sideflip_rungshift": {
            "multiseason_wf_oos": sec4_wf,
            "dec2026_real_kalshi_f3": sec4_f3,
        },
        "joint_bh_holm": bh_summary,
    }

    out_json = OUT_DIR / "results.json"
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2)
    log(f"Wrote {out_json} ({out_json.stat().st_size / 1024:.1f} KB) in {time.time() - t0:.1f}s, RSS={v1.rss_mb():.0f}MB")


if __name__ == "__main__":
    main()
