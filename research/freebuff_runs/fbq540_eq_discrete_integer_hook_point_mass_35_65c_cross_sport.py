#!/usr/bin/env python3
"""FBQ-540: Probabilistic Equations: Exact Discrete Integer Boundary P(X=N) &
Half-Point Hook Pricing Across 35-65c Spread/Prop Ladders (NBA/NHL/NFL/NCAAB).

Research only: read-only inputs, zero live wiring, no bets/APIs/secrets, no DB
writes. All new files under research/freebuff_runs/. Maker simulation uses
fbq404_work/shadow_sim.parquet via maker_fill_simulator.py (raw shadow DB not
needed). Local Python + NumPy + SciPy + DuckDB compute; compact JSON/MD output.

Models: Hurdle-NB2, CMP (Conway-Maxwell-Poisson), Skellam-OT PMFs; anchored to
B1_market_close (real-vig consensus_main / book_game_contract or real Kalshi
mid) and benchmarked against real Kalshi asks (35-65c, spread<=0.05, exact ceil
taker fee, DNP out).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import gammaln, logsumexp
from scipy.stats import nbinom, norm, skellam
from sklearn.linear_model import LogisticRegression, Ridge

T0 = time.time()
STUDY = "FBQ-540"
STEM = "fbq540_eq_discrete_integer_hook_point_mass_35_65c_cross_sport"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq540_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_NFL = HERE / "fs_nfl_contracts_features.parquet"
FS_NHL = HERE / "fs_nhl_contracts_features.parquet"
FS_NCAAB = HERE / "fs_ncaab_features.parquet"
FS_MATCHUP = HERE / "fbq206_matchup_panel.parquet"
CBB_GAMES = ROOT / "data/cbb/games.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"

ET = ZoneInfo("America/New_York")
SEED = 5402026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_N = 50
MIN_N_ROI = 30
NOV_EXCL = {"2026-11-28", "2026-11-29"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_SEASONS = ["2023-24", "2024-25", "2025-26"]
BAND = (0.35, 0.65)

sys.path.insert(0, str(HERE))
import fbq491_nba_hidden_lock_blitz_trap_short_roll_assists as F  # noqa: E402

F.WORK = WORK
F.SEED = SEED
F.B_BOOT = B_BOOT
F.MIN_CELL_N = MIN_N
TESTS = []
_SEED_CTR = [0]
LOG = []


def log(msg):
    line = str(msg)
    LOG.append(line)
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {line}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


norm_name = F.norm_name
utc_to_et_date = F.utc_to_et_date
logit = F.logit
taker_fee = F.kalshi_fee
bh_adjust = F.bh_adjust
holm_adjust = F.holm_adjust
boot_roi = F.boot_roi
boot_delta = F.boot_delta
boot_as_diff = F.boot_as_diff
sanitize = F.sanitize


def fmt(x, nd=4):
    try:
        v = float(x)
        return f"{v:.{nd}f}" if math.isfinite(v) else "NA"
    except Exception:
        return "NA"


def fpct(x, nd=2):
    try:
        v = float(x)
        return f"{100.0*v:.{nd}f}%" if math.isfinite(v) else "NA"
    except Exception:
        return "NA"


def loss_vals(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -35.0, 35.0)))


def add_test(rec):
    TESTS.append(rec)


def add_delta_test(part, family, kind, stat, fold, model, metric, band, baseline,
                   delta, gid, date, extra=None):
    delta = np.asarray(delta, float)
    ok = np.isfinite(delta)
    if int(ok.sum()) < MIN_N:
        return
    d = delta[ok]
    for cl_name, cl_vec in [("gid", np.asarray(gid)[ok]), ("date", np.asarray(date)[ok])]:
        bd = boot_delta(d, cl_vec, B=B_BOOT, seed=next_seed())
        rec = dict(id=f"{part}|{stat}|{fold}|{model}|{metric}|{band}|{baseline}|{cl_name}",
                   part=part, family=family, kind=kind, stat=stat, fold=fold, model=model,
                   metric=metric, band=band, baseline=baseline, cluster=cl_name,
                   n=int(len(d)), delta=float(np.mean(d)), ci=bd["ci"],
                   p_value=bd.get("p_improve", bd.get("p_two")),
                   p_two=bd.get("p_two"), n_clusters=bd.get("n_clusters"), status="ok")
        if extra:
            rec.update(extra)
        add_test(rec)


def band_mask(p):
    p = np.asarray(p, float)
    return np.isfinite(p) & (p >= BAND[0] - 1e-9) & (p <= BAND[1] + 1e-9)


# ===========================================================================
# PMF CORE
# ===========================================================================
def nb2_tail(k, mu, r, p0=None):
    """P(X >= k) for Hurdle-NB2 (or plain NB2 if p0 is None). k is integer threshold."""
    k = np.asarray(k, float)
    mu = np.clip(np.asarray(mu, float), 1e-6, 1e6)
    r = np.clip(np.asarray(r, float), 1e-3, 1e6)
    p = r / (r + mu)
    sf = nbinom.sf(k - 1.0, r, p)
    sf = np.where(k <= 0, 1.0, sf)
    if p0 is None:
        return np.clip(sf, 0.0, 1.0)
    p0 = np.clip(np.asarray(p0, float), 0.0, 1.0 - 1e-9)
    pmf0 = nbinom.pmf(0.0, r, p)
    out = np.where(k <= 0, 1.0, (1.0 - p0) * sf / np.maximum(1.0 - pmf0, 1e-12))
    return np.clip(out, 0.0, 1.0)


def nb2_pmf_at(k, mu, r, p0=None):
    k = np.asarray(k, float)
    mu = np.clip(np.asarray(mu, float), 1e-6, 1e6)
    r = np.clip(np.asarray(r, float), 1e-3, 1e6)
    p = r / (r + mu)
    pm = nbinom.pmf(k, r, p)
    if p0 is None:
        return np.clip(pm, 0.0, 1.0)
    p0 = np.clip(np.asarray(p0, float), 0.0, 1.0 - 1e-9)
    pmf0 = nbinom.pmf(0.0, r, p)
    pos = (1.0 - p0) * pm / np.maximum(1.0 - pmf0, 1e-12)
    return np.clip(np.where(k == 0, p0, pos), 0.0, 1.0)


def cmp_tail(k_arr, lam_arr, nu, Kmax):
    """Conway-Maxwell-Poisson tail P(X >= k), vectorized in chunks."""
    k_arr = np.asarray(k_arr, float)
    lam_arr = np.clip(np.asarray(lam_arr, float), 1e-8, 1e6)
    out = np.empty(len(k_arr), float)
    ks = np.arange(Kmax + 1, dtype=float)
    lfac = nu * gammaln(ks + 1.0)
    step = 1200
    for i0 in range(0, len(k_arr), step):
        i1 = min(len(k_arr), i0 + step)
        kk = k_arr[i0:i1]
        ll = np.log(lam_arr[i0:i1])[:, None]
        logw = ks[None, :] * ll - lfac[None, :]
        logZ = logsumexp(logw, axis=1, keepdims=True)
        w = np.exp(logw - logZ)
        tail = np.cumsum(w[:, ::-1], axis=1)[:, ::-1]
        ki = np.clip(np.floor(kk).astype(int), 0, Kmax)
        vals = np.take_along_axis(tail, ki[:, None], axis=1).ravel()
        out[i0:i1] = np.where(kk <= 0, 1.0, np.where(kk > Kmax, 0.0, vals))
    return np.clip(out, 0.0, 1.0)


def cmp_pmf_at(k_arr, lam_arr, nu, Kmax):
    k_arr = np.asarray(k_arr, float)
    lam_arr = np.clip(np.asarray(lam_arr, float), 1e-8, 1e6)
    out = np.zeros(len(k_arr), float)
    ks = np.arange(Kmax + 1, dtype=float)
    lfac = nu * gammaln(ks + 1.0)
    step = 1200
    for i0 in range(0, len(k_arr), step):
        i1 = min(len(k_arr), i0 + step)
        kk = k_arr[i0:i1]
        logw = ks[None, :] * np.log(lam_arr[i0:i1])[:, None] - lfac[None, :]
        logZ = logsumexp(logw, axis=1)
        ki = np.floor(kk).astype(int)
        ok = (ki >= 0) & (ki <= Kmax) & (np.abs(kk - ki) < 1e-9)
        ki_c = np.clip(ki, 0, Kmax)
        lw = logw[np.arange(len(kk)), ki_c] - logZ
        out[i0:i1] = np.where(ok, np.exp(lw), 0.0)
    return np.clip(out, 0.0, 1.0)


def cmp_logpmf_at(k_arr, lam_arr, nu, Kmax):
    k_arr = np.asarray(k_arr, float)
    lam_arr = np.clip(np.asarray(lam_arr, float), 1e-8, 1e6)
    out = np.full(len(k_arr), -50.0, float)
    ks = np.arange(Kmax + 1, dtype=float)
    lfac = nu * gammaln(ks + 1.0)
    step = 1200
    for i0 in range(0, len(k_arr), step):
        i1 = min(len(k_arr), i0 + step)
        kk = k_arr[i0:i1]
        logw = ks[None, :] * np.log(lam_arr[i0:i1])[:, None] - lfac[None, :]
        logZ = logsumexp(logw, axis=1)
        ki = np.clip(np.floor(kk).astype(int), 0, Kmax)
        out[i0:i1] = logw[np.arange(len(kk)), ki] - logZ
    return out


def cmp_mean(lam_arr, nu, Kmax):
    lam_arr = np.clip(np.asarray(lam_arr, float), 1e-8, 1e6)
    ks = np.arange(Kmax + 1, dtype=float)
    lfac = nu * gammaln(ks + 1.0)
    out = np.empty(len(lam_arr), float)
    step = 1200
    for i0 in range(0, len(lam_arr), step):
        i1 = min(len(lam_arr), i0 + step)
        logw = ks[None, :] * np.log(lam_arr[i0:i1])[:, None] - lfac[None, :]
        logZ = logsumexp(logw, axis=1, keepdims=True)
        w = np.exp(logw - logZ)
        out[i0:i1] = (w * ks[None, :]).sum(1)
    return out


def skellam_ot_tail(line, diff, mu_sum, p_ot=0.0, ot_boost=0.0):
    line = np.asarray(line, float)
    diff = np.asarray(diff, float)
    mu_sum = np.clip(np.asarray(mu_sum, float), 0.05, 1e6)
    diff = np.clip(diff, -mu_sum + 0.02, mu_sum - 0.02)
    lh = np.maximum((mu_sum + diff) / 2.0, 0.01)
    la = np.maximum((mu_sum - diff) / 2.0, 0.01)
    k = np.floor(line + 1e-9)
    s0 = skellam.sf(k, lh, la)
    if p_ot and p_ot > 0 and ot_boost and ot_boost > 0:
        s1 = skellam.sf(k, lh + ot_boost, la + ot_boost)
        out = (1.0 - p_ot) * s0 + p_ot * s1
    else:
        out = s0
    return np.clip(out, 0.0, 1.0)


def skellam_ot_pmf_at(kint, diff, mu_sum, p_ot=0.0, ot_boost=0.0):
    kint = np.asarray(kint, float)
    diff = np.asarray(diff, float)
    mu_sum = np.clip(np.asarray(mu_sum, float), 0.05, 1e6)
    diff = np.clip(diff, -mu_sum + 0.02, mu_sum - 0.02)
    lh = np.maximum((mu_sum + diff) / 2.0, 0.01)
    la = np.maximum((mu_sum - diff) / 2.0, 0.01)
    p0 = skellam.pmf(kint, lh, la)
    if p_ot and p_ot > 0 and ot_boost and ot_boost > 0:
        p1 = skellam.pmf(kint, lh + ot_boost, la + ot_boost)
        return np.clip((1.0 - p_ot) * p0 + p_ot * p1, 0.0, 1.0)
    return np.clip(p0, 0.0, 1.0)


def fit_nb2_r(y, mu, lo=0.2, hi=1000.0):
    y = np.asarray(y, float)
    mu = np.clip(np.asarray(mu, float), 0.05, 1e5)
    ok = np.isfinite(y) & np.isfinite(mu)
    y, mu = y[ok], mu[ok]
    if len(y) < 20:
        return 10.0

    def nll(logr):
        r = float(np.exp(logr))
        p = r / (r + mu)
        return -float(np.mean(nbinom.logpmf(y, r, p)))

    res = minimize_scalar(nll, bounds=(math.log(lo), math.log(hi)), method="bounded",
                          options={"xatol": 1e-2, "maxiter": 40})
    return float(np.exp(res.x))


def fit_p0_bins(mu, y, n_bins=10):
    mu = np.asarray(mu, float)
    y = np.asarray(y, float)
    ok = np.isfinite(mu) & np.isfinite(y)
    mu, y = mu[ok], y[ok]
    if len(mu) < 50 or np.mean(y == 0) < 1e-4:
        z = float(np.mean(y == 0)) if len(y) else 0.0
        return (np.array([float(np.median(mu)) if len(mu) else 1.0]), np.array([z]))
    qs = np.quantile(mu, np.linspace(0, 1, n_bins + 1))
    qs = np.unique(qs)
    if len(qs) < 2:
        return (np.array([float(np.median(mu))]), np.array([float(np.mean(y == 0))]))
    centers, rates = [], []
    for a, b in zip(qs[:-1], qs[1:]):
        if b > a:
            m = (mu >= a) & (mu <= b)
        else:
            m = (mu == a)
        if int(m.sum()) >= 20:
            centers.append(float(np.mean(mu[m])))
            rates.append(float(np.mean(y[m] == 0)))
    if not centers:
        return (np.array([float(np.median(mu))]), np.array([float(np.mean(y == 0))]))
    order = np.argsort(centers)
    c = np.array(centers)[order]
    rt = np.maximum.accumulate(np.array(rates)[order])
    return (c, np.clip(rt, 0.0, 0.95))


def pred_p0_bins(bins, mu):
    c, rt = bins
    if len(c) == 1:
        return np.full(len(mu), float(rt[0]))
    return np.clip(np.interp(np.asarray(mu, float), c, rt), 0.0, 0.95)


def fit_cmp_params(y, mu, Kmax, nu_grid=None, sample_n=2500):
    if nu_grid is None:
        nu_grid = [0.5, 0.65, 0.8, 0.95, 1.1]
    y = np.asarray(y, float)
    mu = np.clip(np.asarray(mu, float), 0.05, 1e5)
    ok = np.isfinite(y) & np.isfinite(mu) & (y >= 0) & (y <= Kmax)
    y, mu = y[ok], mu[ok]
    if len(y) < 100:
        return (1.0, 1.0)
    if len(y) > sample_n:
        idx = np.linspace(0, len(y) - 1, sample_n).astype(int)
        y, mu = y[idx], mu[idx]
    best = (1.0, 1.0, 1e18)
    for nu in nu_grid:
        for scale in (0.85, 1.0, 1.15):
            lam = np.clip(mu * scale, 1e-4, 1e5)
            lp = cmp_logpmf_at(y, lam, nu, Kmax)
            nll = -float(np.mean(lp))
            if nll < best[2]:
                best = (float(nu), float(scale), nll)
    return (best[0], best[1])


def solve_nb2_mu(anchor_k, target_p, r_arr, p0_arr, hi_mult=2.5, hi_add=80.0, iters=45):
    anchor_k = np.asarray(anchor_k, float)
    target_p = np.clip(np.asarray(target_p, float), 1e-4, 1.0 - 1e-4)
    r_arr = np.asarray(r_arr, float)
    p0_arr = np.asarray(p0_arr, float)
    lo = np.full(len(anchor_k), 0.01)
    hi = np.maximum(anchor_k * hi_mult + hi_add, 60.0)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        val = nb2_tail(anchor_k, mid, r_arr, p0_arr)
        low = val < target_p
        lo = np.where(low, mid, lo)
        hi = np.where(low, hi, mid)
    return 0.5 * (lo + hi)


def solve_cmp_lam(anchor_k, target_p, nu, Kmax, iters=35):
    anchor_k = np.asarray(anchor_k, float)
    target_p = np.clip(np.asarray(target_p, float), 1e-4, 1.0 - 1e-4)
    lo = np.full(len(anchor_k), 0.01)
    hi = np.maximum(anchor_k * 2.5 + 60.0, 60.0)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        val = cmp_tail(anchor_k, mid, nu, Kmax)
        low = val < target_p
        lo = np.where(low, mid, lo)
        hi = np.where(low, hi, mid)
    return 0.5 * (lo + hi)


def solve_skellam_diff(line_anchor, target_p, mu_sum, p_ot, ot_boost, iters=45):
    line_anchor = np.asarray(line_anchor, float)
    target_p = np.clip(np.asarray(target_p, float), 1e-4, 1.0 - 1e-4)
    mu_sum = np.asarray(mu_sum, float)
    lo = -mu_sum + 0.05
    hi = mu_sum - 0.05
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        val = skellam_ot_tail(line_anchor, mid, mu_sum, p_ot, ot_boost)
        low = val < target_p
        lo = np.where(low, mid, lo)
        hi = np.where(low, hi, mid)
    return 0.5 * (lo + hi)


# ===========================================================================
# HISTORICAL PANEL BUILDERS (F1/F2, real-vig only; zero translated_main_fair)
# ===========================================================================
CREATIVE_COLS = [
    "c_boundary_z", "c_local_density", "c_line_minus_prior", "c_prior_over",
    "c_hook_mass", "c_disp_ratio", "c_rest_x_z", "c_ctx_x_mass",
]
NBA_FEATS = [
    "mean_stat", "med_stat", "sd_stat", "cv", "z_mean", "n_prior", "min_mean",
    "min_sd", "pct_min24", "pct_min20", "p_min_lt20", "prior_over_main", "rest_days",
    "b2b", "three_in_four", "four_in_six", "five_in_eight", "games_last7",
    "travel_miles", "tz_shift", "opp_rest_days", "opp_b2b", "rest_adv",
    "altitude_visitor", "starter_pf", "posg_pf", "arch_pf", "p_pf36", "dvp_stat",
    "t_pace", "ot_pace", "pace_game", "t_net_rtg", "ot_net_rtg", "spread_proxy_home",
    "blowout_proxy", "blowout_rate_prior", "m_3pa_share_w15", "m_ast_per_fgm_w15",
    "m_oreb_pct_allowed_w15", "m_foul_rate_w15", "m_blk_per_2pa_w15", "m_pace_match_w15",
]
NFL_FEATS = [
    "targets_last", "targets_ewm5", "targets_ewm10", "targets_ma3", "carries_last",
    "carries_ewm5", "carries_ewm10", "carries_ma3", "receptions_last", "receptions_ewm5",
    "receptions_ewm10", "receptions_ma3", "receiving_yards_last", "receiving_yards_ewm5",
    "receiving_yards_ewm10", "receiving_yards_ma3", "rushing_yards_last",
    "rushing_yards_ewm5", "rushing_yards_ewm10", "rushing_yards_ma3", "snap_pct_last",
    "snap_pct_ewm5", "snap_pct_ewm10", "snap_pct_ma3", "target_share_ewm5",
    "air_yards_share_ewm5", "wopr_ewm5", "route_proxy_prior", "route_proxy_ewm5",
    "receiving_air_yards_ewm5", "team_spread", "total_line", "team_implied_total",
    "abs_spread", "team_rest", "player_rest_days", "short_week", "long_rest",
    "team_pass_rate_ewm5", "dome", "wind_mph", "temp_f", "home", "weekday_night",
    "is_qb", "is_rb", "is_wr", "is_te",
]
NHL_FEATS = [
    "toi_prior", "pp_toi_prior", "pp_share_prior", "shifts_prior", "ppg_prior",
    "pp_unit_prior", "pp_unit_seconds_prior", "toi_prior3", "pp_toi_prior3",
    "pp_share_prior3", "toi_trend", "pp_share_trend", "goal_rate60_prior",
    "goal_rate60_prior3", "assist_rate60_prior", "assist_rate60_prior3",
    "point_rate60_prior", "point_rate60_prior3", "sog_rate60_prior",
    "sog_rate60_prior3", "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10",
    "opp_team_gf10", "opp_team_ga10", "opp_team_sog_f10", "opp_team_sog_a10",
    "opp_pdo10", "opp_sh10", "opp_ppg_for", "opp_ppg_against", "opp_block_rate",
    "opp_fo_pct", "rest", "b2b", "three_in_four", "travel_km", "tz_shift",
    "homecoming", "backup", "goalie_b2b", "g_workload", "close_p_ml", "close_tot",
    "n_prior", "home", "pos_D",
]
NCAAB_GAME_FEATS = [
    "g_avg_prior_total", "g_home_prior_total", "g_away_prior_total",
    "g_avg_prior_margin", "g_home_prior_margin", "g_away_prior_margin",
    "g_avg_prior_pace", "g_home_prior_pace", "g_away_prior_pace",
    "g_home_rest", "g_away_rest", "g_rest_diff", "g_home_win", "g_away_win",
    "g_pred_tempo", "neutral", "is_conf", "g_home_games", "g_away_games",
]
NCAAB_SIDE_FEATS = NCAAB_GAME_FEATS + [
    "side_prior_total", "opp_prior_total", "side_prior_margin", "opp_prior_margin",
    "side_prior_pace", "opp_prior_pace", "side_rest", "opp_rest",
    "side_win", "opp_win", "home_flag",
]


def _num(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return cols


def add_creative(df, prior_col, sd_col=None, rest_col=None, ctx_col=None):
    if prior_col in df.columns:
        pm = pd.to_numeric(df[prior_col], errors="coerce").to_numpy(float)
    else:
        pm = pd.to_numeric(df.get("prior_mean", np.nan), errors="coerce").to_numpy(float)
    med = float(np.nanmedian(pm)) if np.isfinite(pm).any() else 1.0
    pm = np.where(np.isfinite(pm), pm, med)
    pm = np.maximum(pm, 0.05)
    if sd_col and sd_col in df.columns:
        sd = pd.to_numeric(df[sd_col], errors="coerce").to_numpy(float)
        sd = np.where(np.isfinite(sd) & (sd > 0), sd, np.sqrt(pm + pm * pm / 5.0))
    else:
        sd = np.sqrt(pm + pm * pm / 4.0)
    N = pd.to_numeric(df["N"] if "N" in df.columns else df["N_ladder"], errors="coerce").to_numpy(float)
    z = (N - pm) / np.maximum(sd, 1e-6)
    df["c_boundary_z"] = np.clip(z, -10, 10)
    df["c_local_density"] = np.exp(-0.5 * np.clip(z, -8, 8) ** 2) / (np.maximum(sd, 1e-6) * math.sqrt(2 * math.pi))
    df["c_line_minus_prior"] = np.clip(N - pm, -100, 100)
    df["c_prior_over"] = nb2_tail(np.maximum(np.round(N), 1), pm, 5.0)
    df["c_hook_mass"] = nb2_pmf_at(np.maximum(np.round(N), 1), pm, 5.0)
    df["c_disp_ratio"] = np.clip(sd / np.maximum(pm, 0.1), 0, 20)
    rest = (pd.to_numeric(df[rest_col], errors="coerce").to_numpy(float)
            if rest_col and rest_col in df.columns else np.zeros(len(df)))
    rest = np.where(np.isfinite(rest), rest, np.nanmedian(rest) if np.isfinite(rest).any() else 0.0)
    df["c_rest_x_z"] = rest * df["c_boundary_z"]
    ctx = (pd.to_numeric(df[ctx_col], errors="coerce").to_numpy(float)
           if ctx_col and ctx_col in df.columns else np.ones(len(df)))
    ctx = np.where(np.isfinite(ctx), ctx, np.nanmedian(ctx) if np.isfinite(ctx).any() else 1.0)
    df["c_ctx_x_mass"] = ctx * df["c_hook_mass"]
    return df


def prep_nba(audit):
    l = pd.read_parquet(FS_PARLAY)
    audit["translated_main_fair_rows_total"] = int((l["price_source"] == "translated_main_fair").sum())
    audit["nba_translated_main_fair_banned"] = int(((l["sport"] == "NBA") &
                                                    (l["price_source"] == "translated_main_fair")).sum())
    x = l[(l["sport"] == "NBA") & (l["price_source"] == "consensus_main") &
          (l["market"].isin(["pts", "reb", "ast", "tpm"])) &
          (l["side"].astype(str).str.upper() == "YES")].copy()
    audit["nba_consensus_main_rows"] = int(len(x))
    x["gid"] = x["gid"].astype(str)
    x["date"] = x["date"].astype(str).str[:10]
    x["season_label"] = x["season"].astype(str)
    x["nn"] = x["entity"].map(norm_name)
    x["fair"] = pd.to_numeric(x["fair"], errors="coerce")
    x["ask"] = pd.to_numeric(x["ask"], errors="coerce")
    x = x[(x["fair"] - x["ask"]).abs() > 1e-9].copy()
    x["N"] = np.round(pd.to_numeric(x["line"], errors="coerce") + 0.5)
    x = x[x["N"].notna()].copy()
    x["y"] = pd.to_numeric(x["hit"], errors="coerce")
    x["p_close"] = x["fair"].astype(float)
    b = pd.read_parquet(FS_NBA)
    b["gid"] = b["gid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    bcols = ["gid", "nn", "stat", "pid", "line", "actual"] + [c for c in NBA_FEATS if c in b.columns]
    bb = b.drop_duplicates(["gid", "nn", "stat"])[list(dict.fromkeys(bcols))].copy()
    x = x.merge(bb, left_on=["gid", "nn", "market"], right_on=["gid", "nn", "stat"],
                how="inner", suffixes=("", "_base"))
    if "line_base" in x.columns:
        x["line"] = pd.to_numeric(x["line"], errors="coerce")
        audit["nba_line_match_rate"] = float((x["line"] == pd.to_numeric(x["line_base"], errors="coerce")).mean())
    x["actual"] = pd.to_numeric(x["actual"], errors="coerce")
    audit["nba_hit_agree_rate"] = float((x["y"] == (x["actual"] > x["line"]).astype(float)).mean())
    m = pd.read_parquet(FS_MATCHUP)
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    x["pid"] = x["pid"].astype(str)
    mcols = [c for c in ["t_pace", "ot_pace", "pace_game", "t_net_rtg", "ot_net_rtg",
                          "spread_proxy_home", "blowout_proxy", "m_3pa_share_w15",
                          "m_ast_per_fgm_w15", "m_oreb_pct_allowed_w15", "m_foul_rate_w15",
                          "m_blk_per_2pa_w15", "m_pace_match_w15"] if c in m.columns]
    m = m[["gid", "pid", "market"] + mcols].drop_duplicates(["gid", "pid", "market"])
    x = x.merge(m, on=["gid", "pid", "market"], how="left", suffixes=("", "_m"))
    for c in mcols:
        cm = c + "_m"
        if cm in x.columns:
            x[c] = x[c].combine_first(x[cm])
    feats = [c for c in NBA_FEATS if c in x.columns]
    _num(x, feats)
    x["prior_mean"] = x["mean_stat"] if "mean_stat" in x.columns else np.nan
    x = add_creative(x, "mean_stat", "sd_stat", "rest_days", "pace_game")
    return x, feats


def prep_nfl(audit):
    n = pd.read_parquet(FS_NFL).copy()
    n["date"] = pd.to_datetime(n["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    n["season_label"] = n["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    n = n[n["season_label"].notna()].copy()
    n["gid"] = n["gid"].astype(str)
    n["line"] = pd.to_numeric(n["line"], errors="coerce")
    n["actual"] = pd.to_numeric(n["actual"], errors="coerce")
    n["p_close"] = pd.to_numeric(n["market_p"], errors="coerce")
    n["ask"] = 1.0 / pd.to_numeric(n["over_decimal"], errors="coerce")
    n = n[(n["p_close"] - n["ask"]).abs() > 1e-9].copy()
    n["N"] = np.round(n["line"] + 0.5)
    n["y"] = np.where(n["actual"] > n["line"], 1.0, np.where(n["actual"] < n["line"], 0.0, np.nan))
    pm = np.where(n["market"] == "player_reception_yds", n.get("receiving_yards_ewm5"),
                  np.where(n["market"] == "player_rush_yds", n.get("rushing_yards_ewm5"),
                           n.get("receptions_ewm5")))
    n["prior_mean"] = pd.to_numeric(pd.Series(pm), errors="coerce")
    feats = [c for c in NFL_FEATS if c in n.columns]
    _num(n, feats)
    n = add_creative(n, "prior_mean", None, "player_rest_days", "team_implied_total")
    audit["nfl_rows"] = int(len(n))
    audit["nfl_by_season"] = {str(k): int(v) for k, v in n.groupby("season_label").size().items()}
    return n, feats


def prep_nhl(audit):
    h = pd.read_parquet(FS_NHL).copy()
    h = h[h["season_year"].isin([2023, 2024, 2025])].copy()
    h["season_label"] = h["season_year"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    h["date"] = pd.to_datetime(h["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    h["gid"] = h["gid"].astype(str)
    h["line"] = pd.to_numeric(h["line"], errors="coerce")
    h["actual"] = pd.to_numeric(h["actual"], errors="coerce")
    h["p_close"] = pd.to_numeric(h["market_p"], errors="coerce")
    h["ask"] = 1.0 / pd.to_numeric(h["over_decimal"], errors="coerce")
    h = h[(h["p_close"] - h["ask"]).abs() > 1e-9].copy()
    h["N"] = np.round(h["line"] + 0.5)
    h["y"] = np.where(h["actual"] > h["line"], 1.0, np.where(h["actual"] < h["line"], 0.0, np.nan))
    toi = pd.to_numeric(h.get("toi_prior"), errors="coerce") / 60.0
    pm = np.where(h["market"] == "player_points",
                  pd.to_numeric(h.get("point_rate60_prior"), errors="coerce") * toi,
                  pd.to_numeric(h.get("sog_rate60_prior"), errors="coerce") * toi)
    h["prior_mean"] = pd.to_numeric(pd.Series(pm), errors="coerce")
    feats = [c for c in NHL_FEATS if c in h.columns]
    _num(h, feats)
    h = add_creative(h, "prior_mean", None, "rest", "close_tot")
    audit["nhl_rows"] = int(len(h))
    audit["nhl_by_season"] = {str(k): int(v) for k, v in h.groupby("season_label").size().items()}
    return h, feats

def build_ncaab_tables(audit):
    g = pd.read_parquet(FS_NCAAB).copy()
    g = g[g["home_score"].notna() & g["away_score"].notna()].copy()
    g["gid"] = g["game_id"].astype(str)
    g["date"] = pd.to_datetime(g["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    g = g[g["date"].notna()].copy()
    g["season_label"] = g["season"].map({2023: "2022-23", 2024: "2023-24",
                                         2025: "2024-25", 2026: "2025-26", 2027: "2026-27"})
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    g["total"] = g["home_score"] + g["away_score"]
    g["home_margin"] = g["home_score"] - g["away_score"]
    if "periods" in g.columns and "regulation_periods" in g.columns:
        per = pd.to_numeric(g["periods"], errors="coerce")
        reg = pd.to_numeric(g["regulation_periods"], errors="coerce").fillna(2)
        g["ot"] = (per > reg).astype(float)
    else:
        g["ot"] = 0.0
    h = pd.DataFrame({
        "gid": g["gid"], "date": g["date"], "season_label": g["season_label"],
        "team": g["home_abbr"].astype(str), "opp": g["away_abbr"].astype(str),
        "home_flag": 1.0, "score_for": g["home_score"], "score_against": g["away_score"],
        "total": g["total"], "margin": g["home_margin"],
        "tempo": pd.to_numeric(g.get("tempo"), errors="coerce"),
    })
    a = pd.DataFrame({
        "gid": g["gid"], "date": g["date"], "season_label": g["season_label"],
        "team": g["away_abbr"].astype(str), "opp": g["home_abbr"].astype(str),
        "home_flag": 0.0, "score_for": g["away_score"], "score_against": g["home_score"],
        "total": g["total"], "margin": -g["home_margin"],
        "tempo": pd.to_numeric(g.get("tempo"), errors="coerce"),
    })
    t = pd.concat([h, a], ignore_index=True)
    t["date_dt"] = pd.to_datetime(t["date"], errors="coerce")
    t["win"] = (t["score_for"] > t["score_against"]).astype(float)
    t = t.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    for col in ["score_for", "score_against", "total", "margin", "tempo", "win"]:
        t[f"prior_{col}"] = t.groupby("team")[col].transform(
            lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    t["prior_games"] = t.groupby("team").cumcount().astype(float)
    t["prior_rest"] = t.groupby("team")["date_dt"].diff().dt.days.clip(lower=0, upper=14)
    t = t.rename(columns={"prior_score_for": "prior_pts_for",
                          "prior_score_against": "prior_pts_against",
                          "prior_total": "prior_total", "prior_margin": "prior_margin",
                          "prior_tempo": "prior_pace", "prior_win": "prior_winrate",
                          "prior_rest": "prior_rest_days", "prior_games": "prior_games_n"})
    # game table with home/away prior features
    hf = t[t["home_flag"] == 1.0].copy()
    af = t[t["home_flag"] == 0.0].copy()
    keep = ["gid", "prior_pts_for", "prior_pts_against", "prior_total", "prior_margin",
            "prior_pace", "prior_winrate", "prior_rest_days", "prior_games_n"]
    hf = hf[keep].add_prefix("h_")
    af = af[keep].add_prefix("a_")
    gm = g[["gid", "date", "season_label", "neutral", "is_conf", "predicted_tempo",
            "total", "home_margin", "ot"]].copy()
    gm = gm.merge(hf, left_on="gid", right_on="h_gid", how="left").drop(columns=["h_gid"])
    gm = gm.merge(af, left_on="gid", right_on="a_gid", how="left").drop(columns=["a_gid"])
    gm["neutral"] = pd.to_numeric(gm.get("neutral"), errors="coerce").fillna(0)
    gm["is_conf"] = pd.to_numeric(gm.get("is_conf"), errors="coerce").fillna(0)
    gm["g_pred_tempo"] = pd.to_numeric(gm.get("predicted_tempo"), errors="coerce")
    gm["g_avg_prior_total"] = gm[["h_prior_total", "a_prior_total"]].mean(axis=1)
    gm["g_home_prior_total"] = gm["h_prior_total"]
    gm["g_away_prior_total"] = gm["a_prior_total"]
    gm["g_avg_prior_margin"] = gm[["h_prior_margin", "a_prior_margin"]].mean(axis=1)
    gm["g_home_prior_margin"] = gm["h_prior_margin"]
    gm["g_away_prior_margin"] = gm["a_prior_margin"]
    gm["g_avg_prior_pace"] = gm[["h_prior_pace", "a_prior_pace"]].mean(axis=1)
    gm["g_home_prior_pace"] = gm["h_prior_pace"]
    gm["g_away_prior_pace"] = gm["a_prior_pace"]
    gm["g_home_rest"] = gm["h_prior_rest_days"]
    gm["g_away_rest"] = gm["a_prior_rest_days"]
    gm["g_rest_diff"] = gm["g_home_rest"] - gm["g_away_rest"]
    gm["g_home_win"] = gm["h_prior_winrate"]
    gm["g_away_win"] = gm["a_prior_winrate"]
    gm["g_home_games"] = gm["h_prior_games_n"]
    gm["g_away_games"] = gm["a_prior_games_n"]
    for c in NCAAB_GAME_FEATS:
        if c in gm.columns:
            gm[c] = pd.to_numeric(gm[c], errors="coerce")
            med = float(gm[c].median()) if gm[c].notna().any() else 0.0
            gm[c] = gm[c].fillna(med)
    gm["date"] = gm["date"].astype(str)
    # side table for spread modelling
    hs = t[t["home_flag"] == 1.0].copy()
    as_ = t[t["home_flag"] == 0.0].copy()
    hs = hs.rename(columns={"team": "side_team", "prior_pts_for": "side_prior_total",
                            "prior_pts_against": "opp_prior_total",
                            "prior_margin": "side_prior_margin", "prior_margin": "side_prior_margin",
                            "prior_pace": "side_prior_pace", "prior_rest_days": "side_rest",
                            "prior_winrate": "side_win", "prior_games_n": "side_games"})
    hs["opp_prior_margin"] = hs.get("opp_prior_margin", np.nan)
    # build side rows explicitly from home/away prior values merged on game
    g2 = g[["gid", "date", "season_label", "total", "home_margin", "ot"]].copy()
    g2 = g2.merge(hf, left_on="gid", right_on="h_gid", how="left").drop(columns=["h_gid"])
    g2 = g2.merge(af, left_on="gid", right_on="a_gid", how="left").drop(columns=["a_gid"])
    srows = []
    for hf_flag in (1.0, 0.0):
        if hf_flag == 1.0:
            s = pd.DataFrame({
                "gid": g2["gid"], "date": g2["date"], "season_label": g2["season_label"],
                "home_flag": 1.0, "total": g2["total"], "ot": g2["ot"],
                "side_margin": g2["home_margin"],
                "side_prior_total": g2["h_prior_total"], "opp_prior_total": g2["a_prior_total"],
                "side_prior_margin": g2["h_prior_margin"], "opp_prior_margin": g2["a_prior_margin"],
                "side_prior_pace": g2["h_prior_pace"], "opp_prior_pace": g2["a_prior_pace"],
                "side_rest": g2["h_prior_rest_days"], "opp_rest": g2["a_prior_rest_days"],
                "side_win": g2["h_prior_winrate"], "opp_win": g2["a_prior_winrate"],
                "side_games": g2["h_prior_games_n"],
            })
        else:
            s = pd.DataFrame({
                "gid": g2["gid"], "date": g2["date"], "season_label": g2["season_label"],
                "home_flag": 0.0, "total": g2["total"], "ot": g2["ot"],
                "side_margin": -g2["home_margin"],
                "side_prior_total": g2["a_prior_total"], "opp_prior_total": g2["h_prior_total"],
                "side_prior_margin": g2["a_prior_margin"], "opp_prior_margin": g2["h_prior_margin"],
                "side_prior_pace": g2["a_prior_pace"], "opp_prior_pace": g2["h_prior_pace"],
                "side_rest": g2["a_prior_rest_days"], "opp_rest": g2["h_prior_rest_days"],
                "side_win": g2["a_prior_winrate"], "opp_win": g2["h_prior_winrate"],
                "side_games": g2["a_prior_games_n"],
            })
        srows.append(s)
    sides = pd.concat(srows, ignore_index=True)
    # attach game context features
    gctx = gm[["gid"] + NCAAB_GAME_FEATS].drop_duplicates("gid")
    sides = sides.merge(gctx, on="gid", how="left")
    sides["date"] = sides["date"].astype(str)
    for c in NCAAB_SIDE_FEATS:
        if c in sides.columns:
            sides[c] = pd.to_numeric(sides[c], errors="coerce")
            med = float(sides[c].median()) if sides[c].notna().any() else 0.0
            sides[c] = sides[c].fillna(med)
    audit["ncaab_games"] = int(len(gm))
    audit["ncaab_seasons"] = {str(k): int(v) for k, v in gm.groupby("season_label").size().items()}
    return gm, sides


def prep_ncaab_book(audit, nc_games, nc_sides):
    l = pd.read_parquet(FS_PARLAY)
    x = l[(l["price_source"] == "book_game_contract") &
          (l["market"].isin(["spread", "total"])) &
          (l["side"].astype(str).str.upper() == "YES")].copy()
    x["gid"] = x["gid"].astype(str)
    x["date"] = x["date"].astype(str).str[:10]
    x["season_label"] = x["season"].astype(str)
    for c in ["line", "fair", "ask", "hit"]:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    x = x[(x["fair"] - x["ask"]).abs() > 1e-9].copy()
    ent = x["entity"].astype(str)
    home_side = ent.str.contains("home_or_over")
    out = {}
    sp = x[x["market"] == "spread"].copy()
    sp["home_flag"] = home_side.loc[sp.index].astype(float)
    sp = sp.merge(nc_sides, on=["gid", "home_flag"], how="inner", suffixes=("", "_nc"))
    sp["thr"] = np.where(sp["home_flag"] > 0.5, sp["line"], -sp["line"])
    sp["N"] = np.round(sp["thr"] + 0.5)
    sp["p_close"] = sp["fair"].astype(float)
    sp["y"] = sp["hit"].astype(float)
    sp["actual"] = sp["side_margin"]
    sp["agreement"] = (sp["y"] == (sp["actual"] > sp["thr"]).astype(float))
    audit["ncaab_spread_rows"] = int(len(sp))
    audit["ncaab_spread_hit_agree"] = float(sp["agreement"].mean())
    out["spread"] = sp.reset_index(drop=True)
    tot = x[x["market"] == "total"].copy()
    tot["is_over"] = home_side.loc[tot.index].astype(float)
    tot = tot.merge(nc_games, on=["gid", "season_label"], how="inner", suffixes=("", "_nc"))
    tot["p_close"] = np.where(tot["is_over"] > 0.5, tot["fair"], 1.0 - tot["fair"])
    tot["y"] = np.where(tot["is_over"] > 0.5, tot["hit"], 1.0 - tot["hit"])
    tot["actual"] = tot["total_nc"] if "total_nc" in tot.columns else tot["total"]
    tot["N"] = np.round(tot["line"] + 0.5)
    audit["ncaab_total_rows"] = int(len(tot))
    audit["ncaab_total_hit_agree"] = float((tot["y"] == (tot["actual"] > tot["line"]).astype(float)).mean())
    out["total"] = tot.reset_index(drop=True)
    return out


def build_hist_panels():
    audit = {}
    log("building historical F1/F2 panels (real-vig only, band applied later) ...")
    nba, nba_f = prep_nba(audit)
    nfl, nfl_f = prep_nfl(audit)
    nhl, nhl_f = prep_nhl(audit)
    nc_games, nc_sides = build_ncaab_tables(audit)
    ncb = prep_ncaab_book(audit, nc_games, nc_sides)
    HIST = {}
    META = {}
    for mkt in ["pts", "reb", "ast", "tpm"]:
        z = nba[nba["market"] == mkt].copy()
        z["sport"] = "NBA"; z["market_key"] = mkt; z["family"] = "count"
        HIST[("NBA", mkt)] = z
        META[("NBA", mkt)] = dict(family="count", prior_col="mean_stat",
                                  base_feats=[c for c in nba_f if c in z.columns and z[c].notna().any()],
                                  cmp_eligible=True)
    for mkt in ["player_reception_yds", "player_rush_yds", "player_receptions"]:
        z = nfl[nfl["market"] == mkt].copy()
        z["sport"] = "NFL"; z["market_key"] = mkt; z["family"] = "count"
        HIST[("NFL", mkt)] = z
        META[("NFL", mkt)] = dict(family="count", prior_col="prior_mean",
                                  base_feats=[c for c in nfl_f if c in z.columns and z[c].notna().any()],
                                  cmp_eligible=(mkt == "player_receptions"))
    for mkt in ["player_points", "player_shots_on_goal"]:
        z = nhl[nhl["market"] == mkt].copy()
        z["sport"] = "NHL"; z["market_key"] = mkt; z["family"] = "count"
        HIST[("NHL", mkt)] = z
        META[("NHL", mkt)] = dict(family="count", prior_col="prior_mean",
                                  base_feats=[c for c in nhl_f if c in z.columns and z[c].notna().any()],
                                  cmp_eligible=True)
    for mkt, fam, feats in [("spread", "spread", NCAAB_SIDE_FEATS),
                            ("total", "total", NCAAB_GAME_FEATS)]:
        z = ncb[mkt].copy()
        z["sport"] = "NCAAB"; z["market_key"] = mkt; z["family"] = fam
        HIST[("NCAAB", mkt)] = z
        META[("NCAAB", mkt)] = dict(family=fam, prior_col=None,
                                    base_feats=[c for c in feats if c in z.columns and z[c].notna().any()],
                                    cmp_eligible=False)
    return HIST, META, dict(games=nc_games, sides=nc_sides, audit=audit)

# ===========================================================================
# HISTORICAL F1/F2 EVALUATION VS B1_market_close (real-vig)
# ===========================================================================
HIST_SUM = []


def ridge_fit_pred(tr, te, feats, target, log_target=False, alpha=10.0):
    use = [c for c in feats if c in tr.columns and c in te.columns]
    if not use:
        yt = pd.to_numeric(tr[target], errors="coerce").to_numpy(float)
        base = float(np.nanmean(yt)) if np.isfinite(yt).any() else 0.0
        return np.full(len(tr), base), np.full(len(te), base)
    Xtr = tr[use].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = te[use].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    y = pd.to_numeric(tr[target], errors="coerce").to_numpy(float)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med[None, :])
    Xte = np.where(np.isfinite(Xte), Xte, med[None, :])
    mu = Xtr.mean(0)
    sd = Xtr.std(0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Ztr = (Xtr - mu) / sd
    Zte = (Xte - mu) / sd
    yt = np.log1p(np.clip(y, 0, None)) if log_target else y
    ok = np.isfinite(yt)
    if int(ok.sum()) < 30:
        base = float(np.nanmean(yt)) if np.isfinite(yt).any() else 0.0
        return np.full(len(tr), base), np.full(len(te), base)
    m = Ridge(alpha=alpha)
    m.fit(Ztr[ok], yt[ok])
    ptr = m.predict(Ztr)
    pte = m.predict(Zte)
    if log_target:
        ptr = np.expm1(np.clip(ptr, 0, 20))
        pte = np.expm1(np.clip(pte, 0, 20))
    return ptr, pte


def calibrate_and_test(sp, mkt, fold, tr, te, p_close_tr, p_close_te,
                       p_raw_tr, p_raw_te, mass_tr, mass_te, fam_label,
                       metric_add=True, extra=None):
    ytr = tr["y"].to_numpy(float)
    yte = te["y"].to_numpy(float)
    p_tr_c = np.clip(p_close_tr.astype(float), 1e-4, 1 - 1e-4)
    p_te_c = np.clip(p_close_te.astype(float), 1e-4, 1 - 1e-4)
    raw_tr = np.clip(np.asarray(p_raw_tr, float), 1e-4, 1 - 1e-4)
    raw_te = np.clip(np.asarray(p_raw_te, float), 1e-4, 1 - 1e-4)
    preds = {f"{fam_label}_RAW": raw_te}
    if len(tr) >= 100:
        try:
            Xtr = np.column_stack([logit(p_tr_c), logit(raw_tr)])
            Xte = np.column_stack([logit(p_te_c), logit(raw_te)])
            clf = LogisticRegression(C=1.0, max_iter=500, solver="lbfgs")
            clf.fit(Xtr, ytr)
            preds[f"{fam_label}_RESID"] = clf.predict_proba(Xte)[:, 1]
        except Exception:
            pass
        try:
            mtr = np.asarray(mass_tr, float)
            mte = np.asarray(mass_te, float)
            mm, ms = float(np.nanmean(mtr)), float(np.nanstd(mtr))
            if not np.isfinite(ms) or ms < 1e-9:
                ms = 1.0
            if not np.isfinite(mm):
                mm = 0.0
            ztr = np.clip((mtr - mm) / ms, -6, 6)
            zte = np.clip((mte - mm) / ms, -6, 6)
            Xtr2 = np.column_stack([logit(p_tr_c), ztr])
            Xte2 = np.column_stack([logit(p_te_c), zte])
            clf2 = LogisticRegression(C=1.0, max_iter=500, solver="lbfgs")
            clf2.fit(Xtr2, ytr)
            preds[f"{fam_label}_SHAPE"] = clf2.predict_proba(Xte2)[:, 1]
        except Exception:
            pass
    if metric_add:
        stat = f"{sp}|{mkt}"
        gid = te["gid"].astype(str).to_numpy()
        date = te["date"].astype(str).to_numpy()
        for label, pte in preds.items():
            pte = np.clip(np.asarray(pte, float), 1e-6, 1 - 1e-6)
            for metric in ["brier", "logloss"]:
                delta = loss_vals(pte, yte, metric) - loss_vals(p_te_c, yte, metric)
                add_delta_test("hist", f"hist_{metric}", "score", stat, fold["name"], label,
                               metric, "band35_65", "B1_market_close_real_vig", delta,
                               gid, date, extra=extra)
    return preds


def eval_hist_market(sp, mkt, df, meta, nc_tables):
    fam = meta["family"]
    df = df.copy()
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["p_close"] = pd.to_numeric(df["p_close"], errors="coerce")
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["N"] = pd.to_numeric(df["N"], errors="coerce")
    df["actual"] = pd.to_numeric(df["actual"], errors="coerce")
    df = df[np.isfinite(df["y"]) & np.isfinite(df["p_close"]) & np.isfinite(df["line"])
            & np.isfinite(df["N"]) & np.isfinite(df["actual"])].copy()
    df = df[band_mask(df["p_close"])].copy()
    df["N"] = df["N"].astype(int)
    base_feats = meta["base_feats"]
    for fold in FOLDS:
        te = df[df["season_label"] == fold["test"]].copy()
        tr_mkt = df[df["season_label"].isin(fold["train"])].copy()
        if fam in ("count", "total"):
            if fam == "count":
                tr = tr_mkt
                if len(tr) < 100 or len(te) < 50:
                    continue
                actual_cap = max(60.0, float(np.nanmax(tr["actual"])) * 1.5)
            else:
                tr = nc_tables["games"][nc_tables["games"]["season_label"].isin(fold["train"])].copy()
                if len(tr) < 100 or len(te) < 50:
                    continue
                actual_cap = 400.0
            variants = [("", base_feats)]
            if fam == "count":
                variants.append(("CRE_", base_feats + CREATIVE_COLS))
            for prefix, feats in variants:
                if fam == "total":
                    mu_tr, mu_te = ridge_fit_pred(tr, te, feats, "total", log_target=True)
                    mu_tr = np.clip(mu_tr, 10.0, actual_cap)
                    mu_te = np.clip(mu_te, 10.0, actual_cap)
                    y_tr_act = pd.to_numeric(tr["total"], errors="coerce").to_numpy(float)
                    r = fit_nb2_r(y_tr_act, mu_tr)
                    p_raw_te = nb2_tail(te["N"].to_numpy(float), mu_te, r, None)
                    mass_te = nb2_pmf_at(te["N"].to_numpy(float), mu_te, r, None)
                    p_raw_tr_mkt = p_raw_te  # not used for total cal below
                    # calibration rows on year 2024-25 only (if in train)
                    cal = tr_mkt
                    preds_te = None
                    if len(cal) >= 100:
                        _, mu_cal = ridge_fit_pred(tr, cal, feats, "total", log_target=True)
                        mu_cal = np.clip(mu_cal, 10.0, actual_cap)
                        p_cal = nb2_tail(cal["N"].to_numpy(float), mu_cal, r, None)
                        m_cal = nb2_pmf_at(cal["N"].to_numpy(float), mu_cal, r, None)
                        preds_te = calibrate_and_test(sp, mkt, fold, cal, te,
                                                      cal["p_close"].to_numpy(float),
                                                      te["p_close"].to_numpy(float),
                                                      p_cal, p_raw_te, m_cal, mass_te,
                                                      f"{prefix}NB2", metric_add=False)
                    else:
                        preds_te = {f"{prefix}NB2_RAW": p_raw_te}
                    stat = f"{sp}|{mkt}"
                    gid = te["gid"].astype(str).to_numpy()
                    date = te["date"].astype(str).to_numpy()
                    yte = te["y"].to_numpy(float)
                    pc = np.clip(te["p_close"].to_numpy(float), 1e-4, 1 - 1e-4)
                    for label, pte in preds_te.items():
                        pte = np.clip(np.asarray(pte, float), 1e-6, 1 - 1e-6)
                        for metric in ["brier", "logloss"]:
                            delta = loss_vals(pte, yte, metric) - loss_vals(pc, yte, metric)
                            add_delta_test("hist", f"hist_{metric}", "score", stat, fold["name"],
                                           label, metric, "band35_65", "B1_market_close_real_vig",
                                           delta, gid, date)
                    HIST_SUM.append(dict(sport=sp, market=mkt, family=fam, fold=fold["name"],
                                         n_train=int(len(tr)), n_test=int(len(te)), variant=prefix or "BASE",
                                         brier_mkt=float(np.mean((pc - yte) ** 2))))
                    continue
                mu_tr, mu_te = ridge_fit_pred(tr, te, feats, "actual", log_target=True)
                mu_tr = np.clip(mu_tr, 0.05, actual_cap)
                mu_te = np.clip(mu_te, 0.05, actual_cap)
                y_tr_act = tr["actual"].to_numpy(float)
                r = fit_nb2_r(y_tr_act, mu_tr)
                p0b = fit_p0_bins(mu_tr, y_tr_act)
                raw_tr = nb2_tail(tr["N"].to_numpy(float), mu_tr, r, pred_p0_bins(p0b, mu_tr))
                raw_te = nb2_tail(te["N"].to_numpy(float), mu_te, r, pred_p0_bins(p0b, mu_te))
                mass_tr = nb2_pmf_at(tr["N"].to_numpy(float), mu_tr, r, pred_p0_bins(p0b, mu_tr))
                mass_te = nb2_pmf_at(te["N"].to_numpy(float), mu_te, r, pred_p0_bins(p0b, mu_te))
                calibrate_and_test(sp, mkt, fold, tr, te, tr["p_close"].to_numpy(float),
                                   te["p_close"].to_numpy(float), raw_tr, raw_te,
                                   mass_tr, mass_te, f"{prefix}NB2")
                if meta.get("cmp_eligible"):
                    Kmax = int(max(60, math.ceil(float(max(tr["N"].max(), te["N"].max())) + 25)))
                    nu, scale = fit_cmp_params(y_tr_act, mu_tr, Kmax)
                    lam_tr = np.clip(mu_tr * scale, 1e-4, 1e5)
                    lam_te = np.clip(mu_te * scale, 1e-4, 1e5)
                    ctr = cmp_tail(tr["N"].to_numpy(float), lam_tr, nu, Kmax)
                    cte = cmp_tail(te["N"].to_numpy(float), lam_te, nu, Kmax)
                    cmtr = cmp_pmf_at(tr["N"].to_numpy(float), lam_tr, nu, Kmax)
                    cmte = cmp_pmf_at(te["N"].to_numpy(float), lam_te, nu, Kmax)
                    calibrate_and_test(sp, mkt, fold, tr, te, tr["p_close"].to_numpy(float),
                                       te["p_close"].to_numpy(float), ctr, cte,
                                       cmtr, cmte, f"{prefix}CMP",
                                       extra=dict(cmp_nu=nu, cmp_scale=scale))
                HIST_SUM.append(dict(sport=sp, market=mkt, family=fam, fold=fold["name"],
                                     n_train=int(len(tr)), n_test=int(len(te)), variant=prefix or "BASE",
                                     nb2_r=float(r),
                                     brier_mkt=float(np.mean((np.clip(te["p_close"].to_numpy(float), 1e-4, 1 - 1e-4)
                                                              - te["y"].to_numpy(float)) ** 2))))
            continue
        # NCAAB spread
        sides = nc_tables["sides"]
        tr_s = sides[sides["season_label"].isin(fold["train"])].copy()
        if len(tr_s) < 100 or len(te) < 50:
            continue
        feats = [c for c in base_feats if c in tr_s.columns and c in te.columns]
        M_tr, M_te = ridge_fit_pred(tr_s, te, feats, "side_margin", log_target=False)
        T_tr, T_te = ridge_fit_pred(tr_s, te, feats, "total", log_target=False)
        T_tr = np.clip(T_tr, 80.0, 260.0); T_te = np.clip(T_te, 80.0, 260.0)
        ot_tr = pd.to_numeric(tr_s["ot"], errors="coerce").fillna(0).to_numpy(float)
        p_ot = float(np.clip(np.mean(ot_tr), 0.0, 0.3))
        tot_tr = pd.to_numeric(tr_s["total"], errors="coerce").to_numpy(float)
        m_ot = tot_tr[ot_tr > 0.5]; m_no = tot_tr[ot_tr <= 0.5]
        ot_extra = float(max(0.0, np.mean(m_ot) - np.mean(m_no))) if (len(m_ot) >= 20 and len(m_no) >= 20) else 12.0
        kappa = float(np.clip(np.var(pd.to_numeric(tr_s["side_margin"], errors="coerce")) /
                              max(float(np.mean(tot_tr)), 1.0), 0.25, 6.0))
        mu_sum_te = T_te * kappa
        ot_boost = 0.5 * ot_extra * kappa
        p_raw_te = skellam_ot_tail(te["thr"].to_numpy(float), M_te, mu_sum_te, p_ot, ot_boost)
        n_te = np.round(te["thr"].to_numpy(float) + 0.5)
        mass_te = skellam_ot_pmf_at(n_te, M_te, mu_sum_te, p_ot, ot_boost)
        cal = tr_mkt
        if len(cal) >= 100:
            _, Mc = ridge_fit_pred(tr_s, cal, feats, "side_margin", log_target=False)
            _, Tc = ridge_fit_pred(tr_s, cal, feats, "total", log_target=False)
            Tc = np.clip(Tc, 80.0, 260.0)
            p_cal = skellam_ot_tail(cal["thr"].to_numpy(float), Mc, Tc * kappa, p_ot, ot_boost)
            n_cal = np.round(cal["thr"].to_numpy(float) + 0.5)
            m_cal = skellam_ot_pmf_at(n_cal, Mc, Tc * kappa, p_ot, ot_boost)
            preds_te = calibrate_and_test(sp, mkt, fold, cal, te, cal["p_close"].to_numpy(float),
                                          te["p_close"].to_numpy(float), p_cal, p_raw_te,
                                          m_cal, mass_te, "SKEL", metric_add=False)
        else:
            preds_te = {"SKEL_RAW": p_raw_te}
        stat = f"{sp}|{mkt}"
        gid = te["gid"].astype(str).to_numpy()
        date = te["date"].astype(str).to_numpy()
        yte = te["y"].to_numpy(float)
        pc = np.clip(te["p_close"].to_numpy(float), 1e-4, 1 - 1e-4)
        for label, pte in preds_te.items():
            pte = np.clip(np.asarray(pte, float), 1e-6, 1 - 1e-6)
            for metric in ["brier", "logloss"]:
                delta = loss_vals(pte, yte, metric) - loss_vals(pc, yte, metric)
                add_delta_test("hist", f"hist_{metric}", "score", stat, fold["name"], label,
                               metric, "band35_65", "B1_market_close_real_vig", delta, gid, date)
        HIST_SUM.append(dict(sport=sp, market=mkt, family=fam, fold=fold["name"],
                             n_train=int(len(tr_s)), n_test=int(len(te)), variant="BASE",
                             p_ot=p_ot, kappa=kappa,
                             brier_mkt=float(np.mean((pc - yte) ** 2))))


def run_hist_all(HIST, META, nc_tables):
    log("running historical F1/F2 evaluation vs B1_market_close ...")
    for (sp, mkt), df in HIST.items():
        try:
            eval_hist_market(sp, mkt, df, META[(sp, mkt)], nc_tables)
        except Exception as e:
            log(f"  hist error {sp}|{mkt}: {e}")
    log(f"hist tests={sum(1 for t in TESTS if t.get('part')=='hist')} summaries={len(HIST_SUM)}")

# ===========================================================================
# F3 DEC-2026 QUOTE_TIME_LOG + RESULTS EXTRACTION (ET slate dates)
# ===========================================================================
NBA_CODE = {"ATL":"ATL","BOS":"BOS","BKN":"BKN","CHA":"CHA","CHI":"CHI","CLE":"CLE","DAL":"DAL","DEN":"DEN","DET":"DET","GSW":"GS","HOU":"HOU","IND":"IND","LAC":"LAC","LAL":"LAL","MEM":"MEM","MIA":"MIA","MIL":"MIL","MIN":"MIN","NOP":"NO","NYK":"NY","OKC":"OKC","ORL":"ORL","PHI":"PHI","PHX":"PHX","POR":"POR","SAC":"SAC","SAS":"SA","TOR":"TOR","UTA":"UTA","WAS":"WSH"}
NHL_CODE = {"ANA":"ANA","BOS":"BOS","BUF":"BUF","CGY":"CGY","CAR":"CAR","CHI":"CHI","COL":"COL","CBJ":"CBJ","DAL":"DAL","DET":"DET","EDM":"EDM","FLA":"FLA","LA":"LAK","MIN":"MIN","MTL":"MTL","NSH":"NSH","NJ":"NJD","NYI":"NYI","NYR":"NYR","OTT":"OTT","PHI":"PHI","PIT":"PIT","SJ":"SJS","SEA":"SEA","STL":"STL","TB":"TBL","TOR":"TOR","UTA":"UTA","VAN":"VAN","VGK":"VGK","WSH":"WSH","WPG":"WPG"}
NFL_CODE = {"ARI":"ARI","ATL":"ATL","BAL":"BAL","BUF":"BUF","CAR":"CAR","CHI":"CHI","CIN":"CIN","CLE":"CLE","DAL":"DAL","DEN":"DEN","DET":"DET","GB":"GB","HOU":"HOU","IND":"IND","JAC":"JAX","KC":"KC","LV":"LV","LAC":"LAC","LAR":"LA","MIA":"MIA","MIN":"MIN","NE":"NE","NO":"NO","NYG":"NYG","NYJ":"NYJ","PHI":"PHI","PIT":"PIT","SF":"SF","SEA":"SEA","TB":"TB","TEN":"TEN","WAS":"WSH"}
SPORT_CODE = {"NBA": NBA_CODE, "NHL": NHL_CODE, "NFL": NFL_CODE}
F3_SERIES = ["KXNBASPREAD", "KXNBATOTAL", "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT",
             "KXNHLSPREAD", "KXNHLTOTAL", "KXNHLPTS", "KXNFLSPREAD", "KXNFLTOTAL",
             "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]


def parse_game_key(sport, gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        amap = SPORT_CODE[sport]
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in amap and r in amap:
                return amap[l], amap[r]
        return None
    except Exception:
        return None


def load_results_et():
    res = {}
    n = 0
    dates = set()
    with open(RESULTS, encoding="utf-8") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            n += 1
            tk = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res[tk] = 1.0 if o["result"] == "yes" else 0.0
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    dates.add(d)
    return res, n, sorted(dates)


def build_outcome_maps():
    scores = {}
    for f in glob.glob(str(ROOT / "data/raw/nba_box/*.json")):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        if len(o.get("players", [])) != 2:
            continue
        try:
            ts = pd.Timestamp(o["date"])
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            d = {str(p["team"]["abbreviation"]).upper(): float(p["statistics"][0]["totals"][1])
                 for p in o["players"]}
        except Exception:
            continue
        if len(d) == 2:
            scores[("NBA", ts.strftime("%Y-%m-%d"), frozenset(d))] = d
    for f in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        h, a, st = o.get("homeTeam"), o.get("awayTeam"), o.get("startTimeUTC")
        if not (h and a and st) or h.get("score") is None or a.get("score") is None:
            continue
        try:
            ts = pd.Timestamp(st)
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            d = {str(h["abbrev"]).upper(): float(h["score"]),
                 str(a["abbrev"]).upper(): float(a["score"])}
        except Exception:
            continue
        if len(d) == 2:
            scores[("NHL", ts.strftime("%Y-%m-%d"), frozenset(d))] = d
    try:
        ng = pd.read_csv(NFL_GAMES)
        ng = ng[(ng["season"] == 2026) & ng["home_score"].notna() & ng["away_score"].notna()]
        for r in ng.itertuples(index=False):
            d = {str(r.home_team).upper(): float(r.home_score), str(r.away_team).upper(): float(r.away_score)}
            scores[("NFL", str(r.gameday)[:10], frozenset(d))] = d
    except Exception as e:
        log(f"nfl scores err {e}")
    nba_p = []
    for f in glob.glob(str(ROOT / "data/raw/nba_box/*.json")):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        if len(o.get("players", [])) != 2:
            continue
        gid = str(o.get("id"))
        try:
            ts = pd.Timestamp(o["date"])
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            sd = ts.strftime("%Y-%m-%d")
        except Exception:
            sd = None
        for p in o.get("players", []):
            team = str(p.get("team", {}).get("abbreviation", "")).upper()
            for stt in p.get("statistics", []):
                keys = stt.get("keys", [])
                for ath in stt.get("athletes", []):
                    nm = str(ath.get("athlete", {}).get("displayName", ""))
                    rec = {"gid": gid, "sd": sd, "team": team, "name_norm": norm_name(nm),
                           "dnp": bool(ath.get("didNotPlay"))}
                    for k, v in zip(keys, ath.get("stats", [])):
                        rec[k] = v
                    nba_p.append(rec)
    nhl_p = []
    for f in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        try:
            ts = pd.Timestamp(o["startTimeUTC"])
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            sd = ts.strftime("%Y-%m-%d")
        except Exception:
            sd = None
        for side_key, team_obj in [("awayTeam", o.get("awayTeam")), ("homeTeam", o.get("homeTeam"))]:
            if not team_obj:
                continue
            ab = str(team_obj.get("abbrev", "")).upper()
            pbs = (o.get("playerByGameStats") or {}).get(side_key) or {}
            for grp in ("forwards", "defense", "goalies"):
                for pl in pbs.get(grp, []) or []:
                    nm = str((pl.get("name") or {}).get("default", ""))
                    parts = nm.split()
                    last = norm_name(parts[-1]) if parts else ""
                    fi = norm_name(parts[0])[:1] if parts else ""
                    nhl_p.append({"sd": sd, "team": ab,
                                  "name_norm": norm_name(nm.replace(".", "")),
                                  "last": last, "first_init": fi,
                                  "points": float(pl.get("points", 0) or 0),
                                  "sog": float(pl.get("sog", 0) or 0)})
    return scores, pd.DataFrame(nba_p), pd.DataFrame(nhl_p)


def load_f3_entry():
    con = duckdb.connect()
    series_sql = ",".join("'%s'" % s for s in F3_SERIES)
    q = f"""
    WITH base AS (
      SELECT ticker, event_ticker, series, sport, market_type, line, side,
        CASE WHEN side='yes' THEN bid ELSE no_bid END bid_s,
        CASE WHEN side='yes' THEN ask ELSE no_ask END ask_s,
        yes_bid, yes_ask, no_bid, no_ask,
        snapshot_ts_utc, game_start_utc, game_id, game_key,
        kalshi_title, yes_sub_title, CAST(player AS VARCHAR) player, CAST(team AS VARCHAR) team,
        minutes_to_tip, main_line_rank,
        CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
      FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
      WHERE pregame AND ask_valid AND side IN ('yes','no')
        AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)<=0.05
        AND minutes_to_tip>5 AND line IS NOT NULL AND game_start_utc IS NOT NULL
        AND sport IN ('NBA','NHL','NFL','NCAAB') AND series IN ({series_sql})
    ), ranked AS (
      SELECT *, row_number() OVER (PARTITION BY ticker, side
               ORDER BY abs(minutes_to_tip-30), snapshot_ts_utc) rn FROM base
    )
    SELECT * EXCLUDE(rn) FROM ranked WHERE rn=1 AND ask_s BETWEEN 0.35 AND 0.65
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["sd"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
    df = df[(df["sd"] >= "2026-12-01") & (df["sd"] <= "2026-12-31")
            & (~df["sd"].isin(NOV_EXCL))].copy()
    for c in ["line", "bid_s", "ask_s", "minutes_to_tip", "main_line_rank",
              "yes_bid", "yes_ask", "no_bid", "no_ask"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["side_l"] = df["side"].astype(str).str.lower()
    df["gid"] = df["game_key"].astype(str)
    df["date"] = df["sd"].astype(str)
    yesmid = (df["yes_bid"] + df["yes_ask"]) / 2.0
    nomid = (df["no_bid"] + df["no_ask"]) / 2.0
    df["p_yes_devig"] = np.where((yesmid + nomid) > 0, yesmid / (yesmid + nomid), np.nan)
    df["mid_side"] = (df["bid_s"] + df["ask_s"]) / 2.0
    pv2 = df.pivot_table(index=["ticker"], columns="side_l", values="mid_side", aggfunc="mean").reset_index()
    if "yes" in pv2.columns and "no" in pv2.columns:
        pv2["p2"] = pv2["yes"] / (pv2["yes"] + pv2["no"])
    else:
        pv2["p2"] = np.nan
    df = df.merge(pv2[["ticker", "p2"]], on="ticker", how="left")
    df["p_yes_mkt"] = df["p_yes_devig"].where(df["p_yes_devig"].notna(), df["p2"])
    df["p_mkt"] = np.where(df["side_l"] == "yes", df["p_yes_mkt"], 1.0 - df["p_yes_mkt"])
    df["p_mkt"] = df["p_mkt"].where(df["p_mkt"].notna(), df["mid_side"]).clip(0.01, 0.99)
    return df.reset_index(drop=True)


def build_f3_panel(resmap):
    df = load_f3_entry()
    last = df["ticker"].str.rsplit("-", n=1).str[-1]
    df["ladder"] = np.where(
        df["market_type"].astype(str) == "spread",
        df["series"] + "|" + df["event_ticker"].astype(str) + "|" + last.str.replace(r"[0-9]+$", "", regex=True),
        df["series"] + "|" + df["ticker"].str.rsplit("-", n=1).str[0])
    df["N"] = np.round(df["line"] + 0.5)
    df = df[df["N"].notna()].copy()
    df["N"] = df["N"].astype(int)
    scores, nba_p, nhl_p = build_outcome_maps()
    n = len(df)
    y_yes = np.full(n, np.nan)
    src = np.array([""] * n, dtype=object)
    y_yes[:] = df["ticker"].astype(str).map(resmap).to_numpy(float)
    src[np.isfinite(y_yes)] = "results_jsonl"
    for i, r in enumerate(df.itertuples(index=False)):
        if np.isfinite(y_yes[i]):
            continue
        sp = str(r.sport); mt = str(r.market_type)
        if mt.startswith("prop") or sp not in ("NBA", "NHL", "NFL"):
            continue
        pair = parse_game_key(sp, r.game_key)
        if pair is None:
            continue
        sc = scores.get((sp, str(r.sd), frozenset(pair)))
        if sc is None:
            for off in (-1, 1):
                d2 = (pd.Timestamp(str(r.sd)) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                sc = scores.get((sp, d2, frozenset(pair)))
                if sc is not None:
                    break
        if sc is None:
            continue
        if mt == "total":
            vals = list(sc.values())
            if len(vals) == 2 and np.isfinite(r.line):
                y_yes[i] = 1.0 if (vals[0] + vals[1]) > float(r.line) else 0.0
                src[i] = "box_scores"
        else:
            team_code = re.sub(r"[0-9]+$", "", str(r.ticker).split("-")[-1])
            amap = SPORT_CODE[sp]
            team = amap.get(team_code, team_code)
            if team in sc and len(sc) == 2:
                other = [k for k in sc if k != team]
                if len(other) == 1 and np.isfinite(r.line):
                    y_yes[i] = 1.0 if (sc[team] - sc[other[0]]) > float(r.line) else 0.0
                    src[i] = "box_scores"
    try:
        g = pd.read_parquet(CBB_GAMES)
        g = g[(g["season"] == 2027) & g["home_score"].notna() & g["away_score"].notna()].copy()
        g["game_id"] = g["game_id"].astype(str)
        gmap = {r.game_id: (float(r.home_score), float(r.away_score),
                           str(r.home_abbr), str(r.away_abbr), str(r.home_name),
                           str(r.away_name), str(r.home_display), str(r.away_display))
                for r in g.itertuples(index=False)}
    except Exception:
        gmap = {}
    for i, r in enumerate(df.itertuples(index=False)):
        if np.isfinite(y_yes[i]) or str(r.sport) != "NCAAB" or str(r.market_type).startswith("prop"):
            continue
        gm = gmap.get(str(r.game_id))
        if gm is None:
            continue
        hs, as_, hab, aab, hnm, anm, hd, ad = gm
        mt = str(r.market_type)
        if mt == "total" and np.isfinite(r.line):
            y_yes[i] = 1.0 if (hs + as_) > float(r.line) else (0.0 if (hs + as_) < float(r.line) else np.nan)
            src[i] = "cbb_games"
            continue
        title = str(r.kalshi_title)
        tname = re.sub(r"\s+wins.*$", "", title, flags=re.I)
        tn = norm_name(tname)
        home_set = set(norm_name(x) for x in [hab, hnm, hd])
        away_set = set(norm_name(x) for x in [aab, anm, ad])
        is_home = None
        if tn in home_set:
            is_home = True
        elif tn in away_set:
            is_home = False
        else:
            hm = any(len(tn) >= 4 and len(k) >= 4 and (tn == k or tn in k or k in tn) for k in home_set)
            am = any(len(tn) >= 4 and len(k) >= 4 and (tn == k or tn in k or k in tn) for k in away_set)
            if hm and not am:
                is_home = True
            elif am and not hm:
                is_home = False
        if is_home is None:
            continue
        diff = (hs - as_) if is_home else (as_ - hs)
        if mt == "spread" and np.isfinite(r.line):
            y_yes[i] = 1.0 if diff > float(r.line) else 0.0
            src[i] = "cbb_games"
    if len(nba_p):
        nba_p["name_norm"] = nba_p["name_norm"].astype(str)
        by_gid = {str(k): v for k, v in nba_p.groupby("gid")}
        for i, r in enumerate(df.itertuples(index=False)):
            if np.isfinite(y_yes[i]) or str(r.sport) != "NBA" or not str(r.market_type).startswith("prop"):
                continue
            grp = by_gid.get(str(r.game_id))
            if grp is None:
                continue
            pn = norm_name(str(r.player))
            m = grp[grp["name_norm"] == pn]
            if len(m) == 0 and len(pn) >= 8:
                m = grp[grp["name_norm"].str.endswith(pn[-8:])]
            if len(m) == 0:
                continue
            rowp = m.iloc[0]
            if bool(rowp.get("dnp", False)):
                src[i] = "dnp"
                continue
            stat = {"prop_points": "points", "prop_rebounds": "rebounds",
                    "prop_assists": "assists",
                    "prop_threes": "threePointFieldGoalsMade-threePointFieldGoalsAttempted"}.get(str(r.market_type))
            if stat is None or stat not in rowp.index:
                continue
            val = rowp[stat]
            try:
                if isinstance(val, str) and "-" in val:
                    val = float(val.split("-")[0])
                else:
                    val = float(val)
            except Exception:
                continue
            if np.isfinite(r.line) and np.isfinite(val):
                y_yes[i] = 1.0 if val > float(r.line) else 0.0
                src[i] = "nba_box"
    if len(nhl_p):
        by_sd_team = {(str(k[0]), str(k[1])): v for k, v in nhl_p.groupby(["sd", "team"])}
        for i, r in enumerate(df.itertuples(index=False)):
            if np.isfinite(y_yes[i]) or str(r.sport) != "NHL" or not str(r.market_type).startswith("prop"):
                continue
            tc = re.sub(r"[0-9]+$", "", str(r.ticker).split("-")[-1])
            team = NHL_CODE.get(tc, tc)
            grp = by_sd_team.get((str(r.sd), team))
            if grp is None:
                for off in (-1, 1):
                    d2 = (pd.Timestamp(str(r.sd)) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                    grp = by_sd_team.get((d2, team))
                    if grp is not None:
                        break
            if grp is None:
                continue
            parts = str(r.player).split()
            lastn = norm_name(parts[-1]) if parts else ""
            fi = norm_name(parts[0])[:1] if parts else ""
            m = grp[(grp["last"] == lastn) & (grp["first_init"].astype(str) == fi)]
            if len(m) == 0 and lastn:
                m = grp[grp["name_norm"].str.endswith(lastn)]
            if len(m) == 0:
                continue
            pts = float(m.iloc[0]["points"])
            if str(r.market_type) == "prop_points" and np.isfinite(r.line):
                y_yes[i] = 1.0 if pts > float(r.line) else 0.0
                src[i] = "nhl_box"
    df["y_yes"] = y_yes
    df["outcome_src"] = src
    df["dnp"] = df["outcome_src"] == "dnp"
    return df[np.isfinite(df["y_yes"]) & (~df["dnp"])].reset_index(drop=True)


def f3_coverage(resmap, n_res, res_dates):
    con = duckdb.connect()
    q = f"""
    WITH base AS (
      SELECT ticker, sport,
        CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
      FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
      WHERE game_start_utc IS NOT NULL AND sport IN ('NBA','NHL','NFL','NCAAB')
    )
    SELECT count(*) rows, count(distinct ticker) legs,
           count(distinct sd) et_dates, min(sd) d0, max(sd) d1
    FROM base WHERE sd BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """
    try:
        r = con.execute(q).fetchdf().iloc[0].to_dict()
    except Exception as e:
        log(f"coverage err {e}")
        r = dict(rows=0, legs=0, et_dates=0, d0=None, d1=None)
    try:
        bs = con.execute(f"""
        WITH base AS (
          SELECT sport, CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
          FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
          WHERE game_start_utc IS NOT NULL AND sport IN ('NBA','NHL','NFL','NCAAB')
        ) SELECT sport, count(*) rows, count(distinct sd) et_dates FROM base
        WHERE sd BETWEEN DATE '2026-12-01' AND DATE '2026-12-31' GROUP BY 1 ORDER BY 1
        """).fetchdf().to_dict("records")
    except Exception:
        bs = []
    con.close()
    full = bool(int(r.get("et_dates", 0) or 0) >= 15 and int(r.get("legs", 0) or 0) >= 23000
                and n_res >= 23000 and len(res_dates) >= 15)
    return dict(quote_time_log=dict(rows=int(r.get("rows", 0) or 0),
                                    unique_legs=int(r.get("legs", 0) or 0),
                                    et_dates=int(r.get("et_dates", 0) or 0),
                                    date_min=str(r.get("d0")), date_max=str(r.get("d1"))),
                results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=len(res_dates),
                                   date_min=res_dates[0] if res_dates else None,
                                   date_max=res_dates[-1] if res_dates else None),
                by_sport=bs, full_f3_coverage_gate=full)

# ===========================================================================
# F3 SHAPE FITTING (historical, causal) & PMF ANCHORING
# ===========================================================================
F3_HIST_MAP = {
    ("NBA", "prop_assists"): ("NBA", "ast"),
    ("NBA", "prop_points"): ("NBA", "pts"),
    ("NBA", "prop_rebounds"): ("NBA", "reb"),
    ("NBA", "prop_threes"): ("NBA", "tpm"),
    ("NHL", "prop_points"): ("NHL", "player_points"),
}


def fit_line_shape(df):
    d = df.copy()
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["actual"] = pd.to_numeric(d["actual"], errors="coerce")
    d = d[np.isfinite(d["line"]) & np.isfinite(d["actual"]) & (d["actual"] >= 0)].copy()
    x = d["line"].to_numpy(float)
    y = d["actual"].to_numpy(float)
    if len(d) < 200:
        return None
    # raw linear line -> mean mapping
    b, a = np.polyfit(x, y, 1)
    b = float(np.clip(b, 0.35, 1.8))
    a = float(np.clip(a, -2.0, 20.0))
    if not np.isfinite(b) or b <= 0:
        b, a = 1.0, 0.0
    mu_line = np.clip(a + b * x, 0.05, None)
    # line-binned dispersion (method of moments around mu_line)
    qs = np.quantile(x, np.linspace(0, 1, 6))
    qs = np.unique(qs)
    lc, lr = [], []
    for lo, hi in zip(qs[:-1], qs[1:]):
        m = (x >= lo) & (x <= hi)
        if int(m.sum()) < 100:
            continue
        mm = mu_line[m]
        yy = y[m]
        num = float(np.mean((yy - mm) ** 2 - mm))
        den = float(np.mean(mm ** 2))
        r = den / max(num, 1e-3 * den)
        lc.append(float(np.mean(x[m])))
        lr.append(float(np.log(np.clip(r, 0.3, 500.0))))
    if len(lc) >= 2:
        rb, ra = np.polyfit(np.asarray(lc), np.asarray(lr), 1)
    else:
        rb, ra = 0.0, math.log(10.0)
    # hurdle zero-rate logistic in line
    zero_rate = float(np.mean(y == 0))
    if zero_rate > 0.001:
        try:
            clf = LogisticRegression(C=1.0, max_iter=400, solver="lbfgs")
            clf.fit(x[:, None], (y == 0).astype(int))
            p0_lo, p0_hi = float(clf.coef_[0][0]), float(clf.intercept_[0])
        except Exception:
            p0_lo, p0_hi = 0.0, float(logit(max(min(zero_rate, 0.9), 0.001)))
    else:
        p0_lo, p0_hi = 0.0, -80.0
    return dict(a=a, b=b, r_slope=float(rb), r_inter=float(ra),
                p0_lo=p0_lo, p0_hi=p0_hi, zero_rate=zero_rate,
                n=int(len(d)), line_min=float(x.min()), line_max=float(x.max()))


def line_shape_eval(shape, line):
    line = np.asarray(line, float)
    mu = np.clip(shape["a"] + shape["b"] * line, 0.05, 1e5)
    r = np.exp(np.clip(shape["r_inter"] + shape["r_slope"] * line, math.log(0.3), math.log(500.0)))
    p0 = np.clip(sigmoid(shape["p0_lo"] * line + shape["p0_hi"]), 0.0, 0.9)
    return mu, r, p0


def load_sport_finals(nc_games):
    log("loading causal game-final distributions for F3 spread/total shapes ...")
    out = {}
    # NCAAB
    try:
        z = nc_games.copy()
        z = z[z["date"] < "2026-12-03"]
        out["NCAAB"] = dict(
            n=int(len(z)), totals=pd.to_numeric(z["total"], errors="coerce").to_numpy(float),
            margins=pd.to_numeric(z["home_margin"], errors="coerce").to_numpy(float),
            ot=pd.to_numeric(z.get("ot"), errors="coerce").fillna(0).to_numpy(float))
    except Exception as e:
        log(f"nc finals err {e}")
    # NFL
    try:
        ng = pd.read_csv(NFL_GAMES)
        ng = ng[ng["season"].isin([2023, 2024, 2025]) &
                ng["home_score"].notna() & ng["away_score"].notna()].copy()
        hs = pd.to_numeric(ng["home_score"], errors="coerce").to_numpy(float)
        as_ = pd.to_numeric(ng["away_score"], errors="coerce").to_numpy(float)
        ot = pd.to_numeric(ng["overtime"], errors="coerce").fillna(0).to_numpy(float) if "overtime" in ng.columns else np.zeros(len(ng))
        out["NFL"] = dict(n=int(len(ng)), totals=hs + as_, margins=hs - as_, ot=(ot > 0).astype(float))
    except Exception as e:
        log(f"nfl finals err {e}")
    # NBA (pre-window box scores only, causal)
    try:
        tots, margs = [], []
        for f in glob.glob(str(ROOT / "data/raw/nba_box/*.json")):
            try:
                o = json.load(open(f))
                if len(o.get("players", [])) != 2:
                    continue
                ts = pd.Timestamp(o["date"])
                ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
                if ts.strftime("%Y-%m-%d") >= "2026-12-03":
                    continue
                sc = [float(p["statistics"][0]["totals"][1]) for p in o["players"]]
                if len(sc) == 2:
                    tots.append(sc[0] + sc[1]); margs.append(sc[0] - sc[1])
            except Exception:
                continue
        out["NBA"] = dict(n=len(tots), totals=np.asarray(tots, float),
                          margins=np.asarray(margs, float), ot=np.zeros(len(tots)))
    except Exception as e:
        log(f"nba finals err {e}")
    # NHL (pre-window box scores only, causal)
    try:
        tots, margs = [], []
        for f in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
            try:
                o = json.load(open(f))
                st = o.get("startTimeUTC")
                h, a = o.get("homeTeam"), o.get("awayTeam")
                if not (st and h and a) or h.get("score") is None or a.get("score") is None:
                    continue
                ts = pd.Timestamp(st)
                ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
                if ts.strftime("%Y-%m-%d") >= "2026-12-03":
                    continue
                hs, as_ = float(h["score"]), float(a["score"])
                tots.append(hs + as_); margs.append(hs - as_)
            except Exception:
                continue
        out["NHL"] = dict(n=len(tots), totals=np.asarray(tots, float),
                          margins=np.asarray(margs, float), ot=np.zeros(len(tots)))
    except Exception as e:
        log(f"nhl finals err {e}")
    defaults = {"NBA": (0.06, 10.0), "NFL": (0.06, 8.0), "NHL": (0.23, 1.0), "NCAAB": (0.05, 12.0)}
    finals = {}
    for sp, d in out.items():
        tot = np.asarray(d["totals"], float)
        mar = np.asarray(d["margins"], float)
        tot = tot[np.isfinite(tot) & (tot > 0)]
        mar = mar[np.isfinite(mar)]
        if len(tot) < 10 or len(mar) < 10:
            continue
        mean_tot = float(np.mean(tot))
        var_tot = float(np.var(tot, ddof=1))
        var_mar = float(np.var(mar, ddof=1))
        kappa = float(np.clip(var_mar / max(mean_tot, 0.1), 0.25, 12.0))
        ot = np.asarray(d.get("ot", []), float)
        p_def, extra_def = defaults.get(sp, (0.06, 10.0))
        if len(ot) == len(tot) and 0.001 < float(np.mean(ot)) < 0.5:
            p_ot = float(np.mean(ot))
            m_ot = tot[ot > 0.5]; m_no = tot[ot <= 0.5]
            ot_extra = float(max(0.0, np.mean(m_ot) - np.mean(m_no))) if (len(m_ot) >= 15 and len(m_no) >= 15) else extra_def
        else:
            p_ot, ot_extra = p_def, extra_def
        den_tot = var_tot - mean_tot
        r_tot = (mean_tot ** 2 / den_tot) if den_tot > 1e-6 else 2000.0
        r_tot = float(np.clip(r_tot, 1.5, 2000.0))
        finals[sp] = dict(n_games=int(len(tot)), mean_total=mean_tot,
                          sd_total=math.sqrt(max(var_tot, 1e-6)),
                          sd_margin=math.sqrt(max(var_mar, 1e-6)),
                          kappa=kappa, mu_sum=mean_tot * kappa,
                          p_ot=p_ot, ot_extra=ot_extra,
                          ot_boost=max(0.05, 0.5 * ot_extra * kappa),
                          r_total=r_tot)
    log(f"  finals: " + ", ".join(f"{sp}(n={v['n_games']},T={v['mean_total']:.1f},sdM={v['sd_margin']:.1f},k={v['kappa']:.2f})"
                                for sp, v in finals.items()))
    return finals

def build_f3_models(f3, HIST, finals):
    log("building F3 ladder rungs, anchored Hurdle-NB2/CMP/Skellam-OT models & hook analysis ...")
    rungs = f3.groupby("ticker", as_index=False).agg({
        "sport": "first", "market_type": "first", "series": "first", "ladder": "first",
        "line": "first", "N": "first", "p_yes_mkt": "mean", "gid": "first",
        "date": "first", "game_id": "first", "player": "first",
    })
    rungs = rungs.rename(columns={"p_yes_mkt": "p_yes"})
    rungs = rungs[np.isfinite(rungs["p_yes"]) & (rungs["p_yes"] > 0.005)
                  & (rungs["p_yes"] < 0.995)].reset_index(drop=True)
    rungs["dist"] = (rungs["p_yes"] - 0.5).abs()
    idx = rungs.groupby("ladder")["dist"].idxmin()
    anc = rungs.loc[idx].set_index("ladder")
    rungs["anchor_p"] = rungs["ladder"].map(anc["p_yes"])
    rungs["anchor_line"] = rungs["ladder"].map(anc["line"])
    rungs["anchor_N"] = rungs["ladder"].map(anc["N"]).astype(float)
    for c in ["p_anchor_nb2", "p_raw_nb2", "p_anchor_cmp", "p_raw_cmp",
              "p_anchor_skel", "p_raw_skel", "p_anchor_tot", "p_raw_tot"]:
        rungs[c] = np.nan
    shape_info = {}
    # --- count props ---
    for (sp, mt), hkey in F3_HIST_MAP.items():
        mask = (rungs["sport"] == sp) & (rungs["market_type"] == mt)
        if int(mask.sum()) == 0 or hkey not in HIST:
            continue
        sh = fit_line_shape(HIST[hkey])
        if sh is None:
            continue
        d = HIST[hkey].copy()
        d["actual"] = pd.to_numeric(d["actual"], errors="coerce")
        d["line"] = pd.to_numeric(d["line"], errors="coerce")
        d = d[np.isfinite(d["actual"]) & np.isfinite(d["line"])]
        mu_d, _, _ = line_shape_eval(sh, d["line"].to_numpy(float))
        Kmax = int(max(60, math.ceil(float(rungs.loc[mask, "N"].max()) + 25)))
        nu, cscale = fit_cmp_params(d["actual"].to_numpy(float), mu_d, Kmax)
        shape_info[f"{sp}|{mt}"] = dict(hist_key=f"{hkey[0]}|{hkey[1]}", **sh,
                                        cmp_nu=nu, cmp_scale=cscale, Kmax=Kmax,
                                        n_f3_rungs=int(mask.sum()))
        g = rungs[mask].copy()
        lad = g.groupby("ladder", as_index=False).agg(
            anchor_line=("anchor_line", "first"),
            anchor_N=("anchor_N", "first"), anchor_p=("anchor_p", "first"))
        _, r_a, p0_a = line_shape_eval(sh, lad["anchor_line"].to_numpy(float))
        lad["mu_anchor"] = solve_nb2_mu(lad["anchor_N"].to_numpy(float),
                                        lad["anchor_p"].to_numpy(float), r_a, p0_a)
        lad["lam_anchor"] = solve_cmp_lam(lad["anchor_N"].to_numpy(float),
                                          lad["anchor_p"].to_numpy(float), nu, Kmax)
        g = g.merge(lad[["ladder", "mu_anchor", "lam_anchor"]], on="ladder", how="left")
        mu_raw, r_row, p0_row = line_shape_eval(sh, g["line"].to_numpy(float))
        N_arr = g["N"].to_numpy(float)
        g["p_anchor_nb2"] = nb2_tail(N_arr, g["mu_anchor"].to_numpy(float), r_row, p0_row)
        g["p_raw_nb2"] = nb2_tail(N_arr, mu_raw, r_row, p0_row)
        g["p_anchor_cmp"] = cmp_tail(N_arr, g["lam_anchor"].to_numpy(float), nu, Kmax)
        g["p_raw_cmp"] = cmp_tail(N_arr, np.clip(mu_raw * cscale, 1e-4, 1e5), nu, Kmax)
        gm = g.drop_duplicates("ticker").set_index("ticker")
        for c in ["p_anchor_nb2", "p_raw_nb2", "p_anchor_cmp", "p_raw_cmp"]:
            rungs[c] = rungs[c].combine_first(rungs["ticker"].map(gm[c]))
    # --- spreads (Skellam-OT) ---
    mask = rungs["market_type"] == "spread"
    for sp in sorted(rungs.loc[mask, "sport"].unique()):
        if sp not in finals:
            continue
        ms = mask & (rungs["sport"] == sp)
        if int(ms.sum()) == 0:
            continue
        fs = finals[sp]
        g = rungs[ms].copy()
        lad = g.groupby("ladder", as_index=False).agg(
            anchor_line=("anchor_line", "first"), anchor_N=("anchor_N", "first"),
            anchor_p=("anchor_p", "first"))
        lad["diff_anchor"] = solve_skellam_diff(
            lad["anchor_line"].to_numpy(float), lad["anchor_p"].to_numpy(float),
            np.full(len(lad), fs["mu_sum"]), fs["p_ot"], fs["ot_boost"])
        g = g.merge(lad[["ladder", "diff_anchor"]], on="ladder", how="left")
        line_arr = g["line"].to_numpy(float)
        g["p_anchor_skel"] = skellam_ot_tail(line_arr, g["diff_anchor"].to_numpy(float),
                                               np.full(len(g), fs["mu_sum"]), fs["p_ot"], fs["ot_boost"])
        g["p_raw_skel"] = skellam_ot_tail(line_arr, np.zeros(len(g)),
                                           np.full(len(g), fs["mu_sum"]), fs["p_ot"], fs["ot_boost"])
        gm = g.drop_duplicates("ticker").set_index("ticker")
        for c in ["p_anchor_skel", "p_raw_skel"]:
            rungs[c] = rungs[c].combine_first(rungs["ticker"].map(gm[c]))
    # --- totals (Hurdle-NB2 anchored) ---
    mask = rungs["market_type"] == "total"
    for sp in sorted(rungs.loc[mask, "sport"].unique()):
        if sp not in finals:
            continue
        ms = mask & (rungs["sport"] == sp)
        if int(ms.sum()) == 0:
            continue
        fs = finals[sp]
        g = rungs[ms].copy()
        lad = g.groupby("ladder", as_index=False).agg(
            anchor_line=("anchor_line", "first"), anchor_N=("anchor_N", "first"),
            anchor_p=("anchor_p", "first"))
        lad["mu_anchor"] = solve_nb2_mu(lad["anchor_N"].to_numpy(float),
                                        lad["anchor_p"].to_numpy(float),
                                        np.full(len(lad), fs["r_total"]), np.zeros(len(lad)))
        g = g.merge(lad[["ladder", "mu_anchor"]], on="ladder", how="left")
        N_arr = g["N"].to_numpy(float)
        g["p_anchor_tot"] = nb2_tail(N_arr, g["mu_anchor"].to_numpy(float),
                                      np.full(len(g), fs["r_total"]), None)
        g["p_raw_tot"] = nb2_tail(N_arr, np.full(len(g), fs["mean_total"]),
                                   np.full(len(g), fs["r_total"]), None)
        gm = g.drop_duplicates("ticker").set_index("ticker")
        for c in ["p_anchor_tot", "p_raw_tot"]:
            rungs[c] = rungs[c].combine_first(rungs["ticker"].map(gm[c]))
    # primary anchored prediction by market type
    is_prop = rungs["market_type"].astype(str).str.startswith("prop")
    is_sp = rungs["market_type"] == "spread"
    is_tot = rungs["market_type"] == "total"
    rungs["p_primary"] = np.where(is_prop, rungs["p_anchor_nb2"],
                                   np.where(is_sp, rungs["p_anchor_skel"], rungs["p_anchor_tot"]))
    # hook boundary analysis (adjacent ladder rungs = exact integer mass)
    hook_rows = []
    hook_flag = {}
    for lad_key, g in rungs.sort_values(["ladder", "line"]).groupby("ladder", sort=False):
        if len(g) < 2:
            continue
        lines = g["line"].to_numpy(float)
        py = g["p_yes"].to_numpy(float)
        pm = g["p_primary"].to_numpy(float)
        tick = g["ticker"].to_numpy()
        for i in range(len(g) - 1):
            if not (np.isfinite(pm[i]) and np.isfinite(pm[i + 1])):
                continue
            if not (np.isfinite(py[i]) and np.isfinite(py[i + 1])):
                continue
            mkt_mass = float(py[i] - py[i + 1])
            mdl_mass = float(pm[i] - pm[i + 1])
            if lines[i + 1] <= lines[i]:
                continue
            N_bound = int(round(lines[i] + 0.5))
            diff = mdl_mass - mkt_mass
            hook_rows.append(dict(sport=str(g["sport"].iloc[0]),
                                  market_type=str(g["market_type"].iloc[0]),
                                  series=str(g["series"].iloc[0]), ladder=lad_key,
                                  N_boundary=N_bound, span=float(lines[i + 1] - lines[i]),
                                  market_mass=mkt_mass, model_mass=mdl_mass,
                                  hook_diff=diff, abs_hook_diff=abs(diff),
                                  mispriced_2c=bool(abs(diff) >= 0.02)))
            if abs(diff) >= 0.02:
                hook_flag[tick[i]] = max(hook_flag.get(tick[i], 0.0), abs(diff))
                hook_flag[tick[i + 1]] = max(hook_flag.get(tick[i + 1], 0.0), abs(diff))
    hook_df = pd.DataFrame(hook_rows)
    rungs["hook_abs_max"] = rungs["ticker"].map(hook_flag).fillna(0.0)
    rungs["is_hook_mispriced"] = (rungs["hook_abs_max"] >= 0.02).astype(int)
    rungs["n_rungs_ladder"] = rungs.groupby("ladder")["ticker"].transform("size")
    rungs["is_multi_rung"] = (rungs["n_rungs_ladder"] >= 2).astype(int)
    hook_summary = {}
    if len(hook_df):
        for (sp, mt), g in hook_df.groupby(["sport", "market_type"]):
            hook_summary[f"{sp}|{mt}"] = dict(
                n_boundaries=int(len(g)), frac_ge_2c=float(g["mispriced_2c"].mean()),
                mean_abs_diff=float(g["abs_hook_diff"].mean()),
                median_abs_diff=float(g["abs_hook_diff"].median()),
                mean_market_mass=float(g["market_mass"].mean()),
                mean_model_mass=float(g["model_mass"].mean()))
    # merge back to side rows
    mcols = ["ticker", "p_anchor_nb2", "p_raw_nb2", "p_anchor_cmp", "p_raw_cmp",
             "p_anchor_skel", "p_raw_skel", "p_anchor_tot", "p_raw_tot",
             "p_primary", "hook_abs_max", "is_hook_mispriced", "is_multi_rung", "n_rungs_ladder"]
    f3 = f3.drop(columns=[c for c in mcols if c != "ticker" and c in f3.columns], errors="ignore")
    f3 = f3.merge(rungs[mcols], on="ticker", how="left")
    f3["won"] = np.where(f3["side_l"] == "yes", f3["y_yes"], 1.0 - f3["y_yes"])
    f3["p_mkt_side"] = pd.to_numeric(f3["p_mkt"], errors="coerce")
    arm_yes_cols = {
        "ANCHOR_NB2": "p_anchor_nb2", "RAW_NB2": "p_raw_nb2",
        "ANCHOR_CMP": "p_anchor_cmp", "RAW_CMP": "p_raw_cmp",
        "ANCHOR_SKEL": "p_anchor_skel", "RAW_SKEL": "p_raw_skel",
        "ANCHOR_TOTAL": "p_anchor_tot", "RAW_TOTAL": "p_raw_tot",
        "PRIMARY": "p_primary",
    }
    for arm, ycol in arm_yes_cols.items():
        py = pd.to_numeric(f3[ycol], errors="coerce").to_numpy(float)
        f3[f"p_side_{arm}"] = np.where(f3["side_l"].to_numpy() == "yes", py, 1.0 - py)
    return f3, rungs, hook_df, hook_summary, shape_info

# ===========================================================================
# F3 SCORES, TAKER ROI ARMS, MAKER SIM
# ===========================================================================
F3_SCORE_SUM = []
F3_ROI_SUM = []


def run_f3_scores(f3):
    log("running F3 Brier/log-loss score tests vs real Kalshi devig mid ...")
    arms = ["ANCHOR_NB2", "RAW_NB2", "ANCHOR_CMP", "RAW_CMP",
            "ANCHOR_SKEL", "RAW_SKEL", "ANCHOR_TOTAL", "RAW_TOTAL"]
    y = f3["won"].to_numpy(float)
    pm = np.clip(f3["p_mkt_side"].to_numpy(float), 1e-4, 1 - 1e-4)
    gid = f3["gid"].astype(str).to_numpy()
    sd = f3["sd"].astype(str).to_numpy()
    cells = f3.groupby(["sport", "market_type"]).indices
    for arm in arms:
        col = f"p_side_{arm}"
        if col not in f3.columns:
            continue
        pmod_all = pd.to_numeric(f3[col], errors="coerce").to_numpy(float)
        for (sp, mt), idxs in cells.items():
            idxs = np.asarray(idxs)
            pmod = pmod_all[idxs]
            ok = np.isfinite(pmod) & np.isfinite(pm[idxs]) & np.isfinite(y[idxs])
            if int(ok.sum()) < MIN_N:
                continue
            ii = idxs[ok]
            for metric in ["brier", "logloss"]:
                delta = loss_vals(pmod[ok], y[ii], metric) - loss_vals(pm[ii], y[ii], metric)
                add_delta_test("F3", f"f3_{metric}", "score", f"{sp}|{mt}", "F3", arm,
                               metric, "band35_65", "B1_market_close_real_mid", delta,
                               gid[ii], sd[ii],
                               extra=dict(n_dates=int(len(set(sd[ii]))),
                                          n_games=int(len(set(gid[ii])))))
            F3_SCORE_SUM.append(dict(sport=sp, market_type=mt, arm=arm, n=int(ok.sum()),
                                     brier_mkt=float(np.mean((pm[ii] - y[ii]) ** 2)),
                                     brier_model=float(np.mean((np.clip(pmod[ok], 1e-4, 1 - 1e-4) - y[ii]) ** 2))))
    log(f"F3 score tests={sum(1 for t in TESTS if t.get('part')=='F3' and t.get('kind')=='score')}")


def add_taker_test(tr, label, sp, mt, arm, thresh):
    if tr is None or len(tr) < MIN_N_ROI:
        return None
    price = tr["ask_s"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = taker_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    for cl_name, cl_col in [("gid", "gid"), ("date", "sd")]:
        br = boot_roi(profit, cost, tr[cl_col].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
        p_two = br.get("p_two")
        rec = dict(id=f"ROI|{label}|{cl_name}", part="F3", kind="roi", family="f3_roi",
                   arm=label, model=arm, threshold=thresh, stat=f"{sp}|{mt}", fold="F3",
                   liquidity="taker", cluster=cl_name, side="both", n=int(len(tr)),
                   n_games=int(tr["gid"].nunique()), n_dates=int(tr["sd"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                   ci=br["ci"], p_value=p_two, p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], status="ok")
        add_test(rec)
    return dict(label=label, arm=arm, threshold=thresh, stat=f"{sp}|{mt}",
                n=int(len(tr)), n_games=int(tr["gid"].nunique()),
                n_dates=int(tr["sd"].nunique()), avg_price=float(price.mean()),
                hit_rate=float(won.mean()),
                roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None)


def build_f3_arms(f3):
    log("building F3 real-ask taker arms (35-65c, exact ceil fee, both sides) ...")
    arms = ["ANCHOR_NB2", "RAW_NB2", "ANCHOR_CMP", "RAW_CMP",
            "ANCHOR_SKEL", "RAW_SKEL", "ANCHOR_TOTAL", "RAW_TOTAL", "PRIMARY"]
    fee = taker_fee(f3["ask_s"].to_numpy(float), TAKER)
    f3["_fee"] = fee
    trade_arms = []
    for arm in arms:
        col = f"p_side_{arm}"
        if col not in f3.columns:
            continue
        pmod = pd.to_numeric(f3[col], errors="coerce").to_numpy(float)
        net = pmod - f3["ask_s"].to_numpy(float) - fee
        for thresh in [0.02, 0.01]:
            base_mask = np.isfinite(net) & (net >= thresh)
            variants = [(arm, base_mask)]
            if arm == "PRIMARY":
                variants.append(("PRIMARY_HOOK", base_mask &
                                 (pd.to_numeric(f3.get("is_hook_mispriced"), errors="coerce")
                                  .fillna(0).to_numpy() == 1)))
            for arm_label, mask in variants:
                if int(mask.sum()) < MIN_N_ROI:
                    continue
                sub = f3.loc[mask].copy()
                cells = [("ALL", "ALL", sub)] + [
                    (sp, mt, g) for (sp, mt), g in sub.groupby(["sport", "market_type"])
                    if len(g) >= MIN_N_ROI]
                for sp, mt, g in cells:
                    lab = f"{arm_label}|thr{thresh:.2f}|{sp}|{mt}"
                    s = add_taker_test(g, lab, sp, mt, arm_label, thresh)
                    if s is not None:
                        trade_arms.append(dict(s, trades=g[[
                            "ticker", "side_l", "ask_s", "bid_s", "won", col, "gid", "sd",
                            "series", "sport", "market_type", "N", "line"]].copy()))
    F3_ROI_SUM.extend([{k: v for k, v in a.items() if k != "trades"} for a in trade_arms])
    log(f"  F3 ROI arms={len(trade_arms)} ROI tests={sum(1 for t in TESTS if t.get('kind')=='roi')}")
    return trade_arms


def run_maker_sim(trade_arms):
    log("=== maker fill-conditional sim (maker_fill_simulator + shadow_sim.parquet) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], n_as_tests=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq540", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        return dict(error=str(e), arms=[], n_as_tests=0, shadow_dates=[])
    shadow_dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    arms_out = []
    n_as = 0
    seen = set()
    for a in trade_arms:
        lab = a["label"]
        if lab in seen:
            continue
        seen.add(lab)
        tr = a["trades"].copy()
        pcol = [c for c in tr.columns if c.startswith("p_side_")]
        if not pcol:
            continue
        tr = tr.rename(columns={pcol[0]: "model_p", "side_l": "side"})
        sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
                 "L_1c", "fill_1c", "ask", "hit"]].copy()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                                "ask": "_sh_ask", "hit": "_sh_hit"})
        m = tr.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        row = dict(label=lab, model=a.get("model", a.get("arm")), stat=a["stat"], n_trades=int(len(tr)),
                   n_matched=int(len(m)), n_dates=int(m["_sh_sd"].nunique()) if len(m) else 0)
        if len(m) < MIN_N_ROI:
            arms_out.append(row)
            continue
        m["gid"] = m["_sh_gid"].astype(str)
        m["slate_date"] = m["_sh_sd"].astype(str)
        m["hit"] = pd.to_numeric(m["_sh_hit"], errors="coerce").fillna(0).astype(float)
        m["ask"] = pd.to_numeric(m["_sh_ask"], errors="coerce").astype(float)
        for tag, (Lcol, Fcol) in [("bid", ("L_bid", "fill_bid")),
                                  ("bid1c", ("L_1c", "fill_1c"))]:
            try:
                st = ms.cell_stats(m, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            except Exception as e:
                row[f"err_{tag}"] = str(e)
                continue
            if st is None:
                continue
            pt = st["point"]
            for cl_name, key in [("gid", "ci_gid"), ("date", "ci_date")]:
                bg = st.get(key, {}) or {}
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
                rec = dict(id=f"MAKER|{lab}|{tag}|{cl_name}", part="F3", kind="maker",
                           family="f3_maker", arm=lab, model=a.get("model", a.get("arm")), fold="F3",
                           liquidity="maker", variant=tag, cluster=cl_name,
                           n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                           n_games=int(pt.get("n_games", 0) or 0),
                           n_dates=int(pt.get("n_dates", 0) or 0),
                           fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                           y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                           roi_uncond=pt.get("roi_uncond_ceil"),
                           roi_fill=pt.get("roi_fill_ceil"), ci=bg.get("roi_fill_ceil"),
                           p_value=p_two, p_pos=p_pos, n_clusters=bg.get("n_clusters"),
                           status="ok")
                add_test(rec)
            row[f"fill_{tag}"] = pt.get("n_fill")
            row[f"fill_rate_{tag}"] = pt.get("fill_rate")
            row[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            row[f"y_fill_{tag}"] = pt.get("y_fill")
            row[f"y_all_{tag}"] = pt.get("y_all")
            row[f"as_{tag}"] = pt.get("adverse_vs_all")
            ser = m["series"].astype(str).unique().tolist()
            base = sh[sh["series"].astype(str).isin(ser) &
                      (sh["ask"] >= 0.35 - 1e-9) & (sh["ask"] <= 0.65 + 1e-9)].copy()
            if len(base) >= MIN_N_ROI:
                for cl_name, ccol in [("gid", "gid"), ("date", "slate_date")]:
                    try:
                        bd = boot_as_diff(m, base, Fcol, ccol, B=B_BOOT, seed=next_seed())
                    except Exception:
                        continue
                    if bd.get("point") is None:
                        continue
                    rec = dict(id=f"AS|{lab}|{tag}|{cl_name}", part="F3", kind="as",
                               family="as_reduction", arm=lab, model=a.get("model", a.get("arm")), fold="F3",
                               cluster=cl_name, variant=tag, n=int(len(m)),
                               delta=bd.get("point"), ci=bd.get("ci"),
                               p_value=bd.get("p_two"), arm_as=bd.get("arm_as"),
                               base_as=bd.get("base_as"), n_clusters=bd.get("n_clusters"),
                               status="ok")
                    add_test(rec)
                    n_as += 1
        arms_out.append(row)
    log(f"  maker matched arms={sum(1 for a in arms_out if a['n_matched'] >= MIN_N_ROI)}/"
        f"{len(arms_out)} as_tests={n_as} shadow_dates={len(shadow_dates)}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=int(sum(1 for a in arms_out if a["n_matched"] >= MIN_N_ROI)),
                n_as_tests=int(n_as), shadow_dates=shadow_dates,
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "maker fee 0.0175 ceil; raw shadow_quotes.db not touched."))

# ===========================================================================
# FROZEN EVALUATOR + BLIND RECOMPUTE, MULTIPLICITY, GATES, OUTPUTS
# ===========================================================================
def run_frozen_eval(f3):
    log("=== frozen_evaluator + blind_recompute on primary F3 OOS diagnostics ===")
    fsum = dict(preds_rows=0, variants={})
    blind_summary = None
    sub = f3[np.isfinite(pd.to_numeric(f3["p_side_PRIMARY"], errors="coerce"))].copy()
    if len(sub) >= 50:
        pdf = pd.DataFrame({
            "date": sub["sd"].astype(str).to_numpy(),
            "outcome": sub["won"].to_numpy(float),
            "p_market": pd.to_numeric(sub["ask_s"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(sub["p_side_PRIMARY"], errors="coerce").to_numpy(float),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "f3", "fee_type": "taker", "fee_series": "standard",
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & np.isfinite(pdf["p_model"])
                  & np.isfinite(pdf["outcome"])].copy()
        fsum["preds_rows"] = int(len(pdf))
        try:
            tmp_csv = WORK / "tmp_preds_primary.csv"
            outj = WORK / "tmp_eval_primary.json"
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", "F3_PRIMARY_ANCHOR_PMF_35_65",
                   "--family", "fbq540_hook_pmf", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard",
                   "--no-log", "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                ev = json.load(open(outj))
            else:
                ev = {"error": (r.stderr or r.stdout)[-600:]}
            fsum["variants"]["F3_PRIMARY_ANCHOR_PMF_35_65"] = ev
            mm = ev.get("metrics", ev) if isinstance(ev, dict) else {}
            claimed = dict(n=int(len(pdf)),
                           brier=float((pdf["p_model"] - pdf["outcome"]).pow(2).mean()),
                           log_loss=float(-(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
                                            + (1 - pdf["outcome"]) * np.log(np.clip(1 - pdf["p_model"], 1e-6, 1 - 1e-6))).mean()),
                           roi_post_fee=None)
            for k in ["brier", "log_loss", "roi_post_fee"]:
                if isinstance(mm, dict) and mm.get(k) is not None:
                    claimed[k] = float(mm[k])
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                if br.stdout.strip().startswith("{"):
                    blind_summary = json.loads(br.stdout)
                else:
                    # last JSON object in stdout
                    mo = re.findall(r"\{[\s\S]*\}", br.stdout)
                    blind_summary = json.loads(mo[-1]) if mo else {
                        "stdout": br.stdout[-800:], "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                blind_summary = {"stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                                 "code": br.returncode}
            for pth in (tmp_csv, outj, cpath):
                try:
                    pth.unlink()
                except Exception:
                    pass
        except Exception as e:
            fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def apply_multiplicity():
    p = np.array([float(t["p_value"]) if t.get("p_value") is not None else np.nan for t in TESTS])
    qbh = bh_adjust(p)
    qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fams = sorted(set(t.get("family", "") for t in TESTS))
    for fam in fams:
        idx = [i for i, t in enumerate(TESTS) if t.get("family") == fam]
        if not idx:
            continue
        qq = bh_adjust(p[idx])
        for i, q in zip(idx, qq):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_bh = int(np.nansum(qbh <= 0.05))
    n_holm = int(np.nansum(qholm <= 0.05))
    log(f"multiplicity: tests={len(TESTS)} BH<=0.05={n_bh} Holm<=0.05={n_holm}")
    return dict(n_tests=len(TESTS), n_bh_0_05=n_bh, n_holm_0_05=n_holm,
                n_family_bh_0_05=int(sum(1 for t in TESTS
                                         if t.get("q_bh_family") is not None
                                         and t["q_bh_family"] <= 0.05)),
                method="BH + Holm across all formal tests; family-level BH stored")


def compute_gates(cov, maker_info):
    def sig_score(t):
        if t is None:
            return False
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05 and (t.get("n") or 0) >= MIN_N)

    hist_groups = {}
    for t in TESTS:
        if (t.get("part") == "hist" and t.get("kind") == "score"
                and t.get("metric") in ("brier", "logloss")
                and str(t.get("baseline", "")).startswith("B1_market_close_real_vig")):
            key = (t.get("stat"), t.get("model"), t.get("metric"))
            hist_groups.setdefault(key, {})[(t.get("fold"), t.get("cluster"))] = t
    hist_fold_pass = {}
    for key, d in hist_groups.items():
        for fold_name in ("F1", "F2"):
            if sig_score(d.get((fold_name, "gid"))) and sig_score(d.get((fold_name, "date"))):
                hist_fold_pass.setdefault(key, set()).add(fold_name)
    matched_specs = sorted([list(k) for k, v in hist_fold_pass.items()
                            if "F1" in v and "F2" in v])
    f1_pass = any("F1" in v for v in hist_fold_pass.values())
    f2_pass = any("F2" in v for v in hist_fold_pass.values())
    hist_matched = bool(matched_specs)

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            roi_groups.setdefault(base, {})[t["cluster"]] = t
    roi_pass_both, roi_pass_15d, roi_pass_gid = [], [], []
    for base, d in roi_groups.items():
        def ok(t):
            if t is None:
                return False
            v = t.get("roi")
            ci = t.get("ci") or [None, None]
            q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n") or 0) >= MIN_N_ROI)
        if ok(d.get("gid")) and ok(d.get("date")):
            roi_pass_both.append(base)
            if (d.get("gid") or {}).get("n_dates", 0) >= 15:
                roi_pass_15d.append(base)
        if ok(d.get("gid")):
            roi_pass_gid.append(base)

    mk_groups = {}
    for t in TESTS:
        if t.get("kind") == "maker" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            mk_groups.setdefault(base, {})[t["cluster"]] = t
    maker_pass = []
    for base, d in mk_groups.items():
        def okm(t):
            if t is None:
                return False
            v = t.get("roi_fill")
            ci = t.get("ci") or [None, None]
            q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n_fill") or 0) >= 20)
        if okm(d.get("gid")) and okm(d.get("date")):
            maker_pass.append(base)
    shadow_dates = maker_info.get("shadow_dates", []) if isinstance(maker_info, dict) else []
    maker_15d = bool(maker_pass) and len(shadow_dates) >= 15

    as_groups = {}
    for t in TESTS:
        if t.get("kind") == "as" and t.get("family") == "as_reduction":
            base = t["id"].rsplit("|", 1)[0]
            as_groups.setdefault(base, {})[t["cluster"]] = t
    as_pass = []
    for base, d in as_groups.items():
        def oka(t):
            if t is None:
                return False
            v = t.get("delta")
            ci = t.get("ci") or [None, None]
            q = t.get("q_bh")
            return (v is not None and ci[1] is not None and q is not None
                    and v < 0 and ci[1] < 0 and q <= 0.05)
        if oka(d.get("gid")) and oka(d.get("date")):
            as_pass.append(base)

    f3_gate = bool(cov.get("full_f3_coverage_gate", False))
    EDGE = bool(f3_gate and hist_matched and (bool(roi_pass_15d) or maker_15d))
    DEPLOYABLE_FIX = bool(hist_matched or bool(as_pass))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return dict(EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
                hist_pass_F1=bool(f1_pass), hist_pass_F2=bool(f2_pass),
                hist_pass_matched=hist_matched, matched_hist_specs=matched_specs[:60],
                n_hist_pass_tests=int(sum(1 for t in TESTS if t.get("part") == "hist"
                                          and t.get("kind") == "score" and sig_score(t))),
                f3_roi_pass_both=bool(roi_pass_both), n_f3_roi_pass_both=len(roi_pass_both),
                n_f3_roi_pass_gid_only=len(roi_pass_gid),
                f3_roi_pass_taker_15d=bool(roi_pass_15d), n_f3_roi_pass_taker_15d=len(roi_pass_15d),
                roi_pass_examples=(roi_pass_both + roi_pass_gid)[:12],
                f3_roi_pass_maker=bool(maker_pass), n_f3_roi_pass_maker=len(maker_pass),
                maker_shadow_dates_ge15=bool(len(shadow_dates) >= 15),
                adverse_sel_reduction_pass=bool(as_pass), n_as_pass=len(as_pass),
                as_pass_examples=as_pass[:12], f3_full_coverage_gate=f3_gate,
                gate_note=("EDGE = F1&F2 both-cluster Brier/log-loss improvement vs B1_market_close "
                           "(real-vig) AND positive net-of-fee real-ask taker (15+ ET dates) or "
                           "fill-conditional maker ROI (BH q<=0.05). DEPLOYABLE FIX = hist matched "
                           "or fill-conditional |Delta_AS| reduction (BH q<=0.05)."))


def build_result(verdict_pack, cov, hist_audit, HIST, f3, rungs, hook_df, hook_summary,
                 shape_info, finals, maker_info, frozen, blind, mult, audit_extra):
    g = verdict_pack
    f3_counts = {}
    for (sp, mt), z in f3.groupby(["sport", "market_type"]):
        f3_counts[f"{sp}|{mt}"] = dict(rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                                       games=int(z["gid"].nunique()), dates=int(z["sd"].nunique()))
    top_hist = sorted([t for t in TESTS if t.get("part") == "hist" and t.get("cluster") == "gid"],
                      key=lambda t: (t.get("q_bh") if t.get("q_bh") is not None else 9,
                                     t.get("delta") if t.get("delta") is not None else 9))[:40]
    top_roi = sorted([t for t in TESTS if t.get("kind") == "roi" and t.get("cluster") == "gid"],
                     key=lambda t: -(t.get("roi") if t.get("roi") is not None else -9))[:40]
    top_f3score = sorted([t for t in TESTS if t.get("part") == "F3" and t.get("kind") == "score"
                          and t.get("cluster") == "gid"],
                         key=lambda t: (t.get("q_bh") if t.get("q_bh") is not None else 9,
                                        t.get("delta") if t.get("delta") is not None else 9))[:30]
    hist_panel_summary = {}
    for (sp, mk), df in HIST.items():
        z = df.copy()
        pc = pd.to_numeric(z.get("p_close"), errors="coerce")
        band = band_mask(pc.to_numpy(float))
        hist_panel_summary[f"{sp}|{mk}"] = dict(
            rows=int(len(z)), band_rows=int(np.nansum(band)),
            seasons={str(k): int(v) for k, v in z.groupby("season_label").size().items()},
            date_min=str(z["date"].min()), date_max=str(z["date"].max()),
            line_int_rate=float((np.round(pd.to_numeric(z["line"], errors="coerce").to_numpy(float) * 2) % 2 == 0).mean()))
    res = dict(
        study=STUDY, stem=STEM, timestamp_utc=pd.Timestamp.now("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        verdict=g.get("verdict"), gates=g,
        audit=dict(hist_audit=hist_audit, audit_extra=audit_extra,
                   translated_main_fair_used=0, real_vig_sources=[
                       "fs_parlay_legs consensus_main (NBA props)",
                       "fs_nfl_contracts_features real-vig market_p (NFL props)",
                       "fs_nhl_contracts_features real-vig market_p (NHL props)",
                       "fs_parlay_legs book_game_contract fair (NCAAB spread/total)",
                       "quote_time_log real Kalshi bids/asks (F3)"]),
        f3_coverage=cov, f3_counts=f3_counts,
        f3_ladders=dict(n_rungs=int(len(rungs)), n_ladders=int(rungs["ladder"].nunique()),
                        n_multi_rung_ladders=int(rungs.loc[rungs["is_multi_rung"] == 1, "ladder"].nunique()),
                        n_hook_boundaries=int(len(hook_df)),
                        n_hook_mispriced_2c=int(hook_df["mispriced_2c"].sum()) if len(hook_df) else 0,
                        hook_summary=hook_summary),
        shape_info=shape_info, sport_finals=finals,
        hist_panel_summary=hist_panel_summary, hist_summaries=HIST_SUM,
        f3_score_summary=F3_SCORE_SUM, f3_roi_summary=F3_ROI_SUM,
        top_hist_tests=top_hist, top_f3_roi_tests=top_roi, top_f3_score_tests=top_f3score,
        maker_as=maker_info, multiplicity=mult,
        frozen_evaluator=frozen, blind_recompute=blind,
        next_hypothesis=("Test whether Kalshi ladder step-2 missing half-point interpolation differs "
                         "from exact discrete boundary mass in game totals/spreads, and test "
                         "cross-book consensus hook jumps against real Kalshi ladder quotes."),
    )
    return res


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def build_master_append(res):
    g = res["gates"]; m = res["multiplicity"]; cov = res["f3_coverage"]
    hk = res["f3_ladders"]
    return [
        f"1. **FBQ-540 Discrete Integer Boundary P(X=N) & Half-Point Hook PMFs (Hurdle-NB2/CMP/Skellam-OT; NBA/NHL/NFL/NCAAB 35-65c ladders): verdict={res['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 coverage gate={g['f3_full_coverage_gate']}; tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}).",
        f"2. **Hist OOS F1/F2 vs B1_market_close (real-vig consensus_main/book_contract/book_game_contract; translated_main_fair used=0):** matched pass={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; matched specs={len(g['matched_hist_specs'])}); hist pass tests={g['n_hist_pass_tests']}.",
        f"3. **F3 Dec-2026 real Kalshi asks (ET slate dates, spread<=0.05, exact ceil taker fee, DNP out):** full coverage legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}; F3 35-65c rows={int(sum(v['rows'] for v in res['f3_counts'].values())):,}, rungs={hk['n_rungs']:,}, hook boundaries={hk['n_hook_boundaries']:,}, hook>=2c={hk['n_hook_mispriced_2c']:,}; taker ROI both-cluster pass={g['f3_roi_pass_both']} (15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); maker pass={g['f3_roi_pass_maker']}.",
        f"4. **Maker/AS:** maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (matched arms={res['maker_as'].get('n_maker_arms_matched', 0)}, shadow dates={len(res['maker_as'].get('shadow_dates', []))}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).",
        f"5. **Artifacts/guardrails:** Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this append; zero translated_main_fair/synthetic rows; real-vig consensus_main/book contracts / real Kalshi asks only; ET slate_date joins; full 15+ date/23k+ leg F3; temp preds deleted; no live/API/bets/git push. Next: {res['next_hypothesis'][:190]}",
    ]


def write_report(res):
    g = res["gates"]; m = res["multiplicity"]; cov = res["f3_coverage"]
    L = []
    L.append(f"# FBQ-540 Discrete Integer Boundary P(X=N) & Half-Point Hook Pricing (35-65c Cross-Sport)\n")
    L.append(f"**Verdict: {res['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
             f"tests={m['n_tests']}, BH q<=0.05={m['n_bh_0_05']}, Holm p<=0.05={m['n_holm_0_05']}).\n")
    L.append("## 1. Coverage & Guardrails\n")
    L.append(f"- F3 full coverage gate={cov['full_f3_coverage_gate']} | quote_time_log rows={cov['quote_time_log']['rows']:,}, "
             f"unique_legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']} .. {cov['quote_time_log']['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled ET dates={cov['results_jsonl']['unique_settled_dates']}.")
    L.append(f"- Real-vig audit: translated_main_fair rows banned total={res['audit']['hist_audit'].get('translated_main_fair_rows_total')}, "
             f"NBA banned={res['audit']['hist_audit'].get('nba_translated_main_fair_banned')}, used=0; "
             f"NBA consensus_main rows={res['audit']['hist_audit'].get('nba_consensus_main_rows')}; "
             f"NCAAB spread hit agreement={fmt(res['audit']['hist_audit'].get('ncaab_spread_hit_agree'),4)}, "
             f"total hit agreement={fmt(res['audit']['hist_audit'].get('ncaab_total_hit_agree'),4)}.")
    L.append(f"- ET slate_date joins: game_start_utc -> America/New_York; Nov 28-29 excluded; DNP excluded; "
             f"spread<=0.05, 35-65c, exact ceil taker fee (0.07).")
    L.append("\n## 2. Methods\n")
    L.append("- PMFs: Hurdle-NB2 and CMP for count props/totals; Skellam-OT (empirical margin-variance kappa + OT mixture) for spreads. "
             "Historical F1/F2 folds: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; chronological, zero gid overlap. "
             "Models benchmarked vs B1_market_close (real-vig); residual/shape logistic calibrations anchored to B1_market_close; "
             "F3 ladder models anchored to each ladder's main-line B1_market_close devig mid; hidden-lock hook mass = "
             "model_tail(lower rung) - model_tail(upper rung) vs market implied integer mass.")
    L.append("- Cluster bootstrap B=2000 by game (gid) and ET date; BH and Holm multiplicity across all formal cells; creative "
             "boundary-shape features (z at integer N, local density, prior hook mass, dispersion ratio, rest/context interactions) "
             "WF-tested as CRE_ ablation on props.")
    L.append("\n## 3. Historical OOS F1/F2 vs B1_market_close\n")
    L.append(f"- Matched F1&F2 pass specs={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}); "
             f"pass tests={g['n_hist_pass_tests']}.")
    rows = []
    for t in res["top_hist_tests"][:20]:
        rows.append([t.get("stat"), t.get("fold"), t.get("model"), t.get("metric"), t.get("n"),
                     fmt(t.get("delta"),5), str(t.get("ci")), fmt(t.get("p_value"),4),
                     fmt(t.get("q_bh"),4)])
    L.append(md_table(["stat","fold","model","metric","n","delta_loss","CI_gid","p","q_BH"], rows))
    L.append("\n## 4. F3 Ladder Hook Mass & Taker ROI\n")
    hk = res["f3_ladders"]
    L.append(f"- F3 scored 35-65c rows={int(sum(v['rows'] for v in res['f3_counts'].values())):,}; rungs={hk['n_rungs']:,}; "
             f"multi-rung ladders={hk['n_multi_rung_ladders']:,}; adjacent hook boundaries={hk['n_hook_boundaries']:,}; "
             f"boundaries with |model-market mass|>=2c={hk['n_hook_mispriced_2c']:,}.")
    hrows = []
    for k, v in sorted(hk["hook_summary"].items()):
        hrows.append([k, v["n_boundaries"], fpct(v["frac_ge_2c"]), fmt(v["mean_abs_diff"],4),
                      fmt(v["mean_market_mass"],4), fmt(v["mean_model_mass"],4)])
    L.append(md_table(["cell","boundaries","frac>=2c","mean|diff|","mkt_mass","model_mass"], hrows))
    L.append("\nTop F3 taker ROI arms (real asks, net of exact ceil fee):")
    rrows = []
    for t in res["top_f3_roi_tests"][:25]:
        rrows.append([t.get("arm"), t.get("n"), t.get("n_dates"), fmt(t.get("avg_price"),3),
                      fmt(t.get("hit_rate"),3), fpct(t.get("roi")), str(t.get("ci")),
                      fmt(t.get("q_bh"),4)])
    L.append(md_table(["arm","n","dates","avg_ask","hit","ROI","CI_gid","q_BH"], rrows))
    L.append(f"- Taker ROI both-cluster pass={g['f3_roi_pass_both']} (15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); "
             f"maker pass={g['f3_roi_pass_maker']}.")
    L.append("\nTop F3 Brier/logloss deltas vs real Kalshi devig mid (negative=better):")
    srows = []
    for t in res["top_f3_score_tests"][:15]:
        srows.append([t.get("stat"), t.get("model"), t.get("metric"), t.get("n"),
                      fmt(t.get("delta"),5), str(t.get("ci")), fmt(t.get("q_bh"),4)])
    L.append(md_table(["cell","model","metric","n","delta_loss","CI_gid","q_BH"], srows))
    L.append("\n## 5. Maker / Adverse Selection\n")
    mi = res["maker_as"]
    L.append(f"- shadow_sim rows={mi.get('shadow_cache_rows')}, matched arms={mi.get('n_maker_arms_matched')}, "
             f"shadow dates={len(mi.get('shadow_dates', []))} (<15 => diagnostic only); "
             f"|Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).")
    L.append(f"- {mi.get('note','')}")
    L.append("\n## 6. Verification\n")
    L.append(f"- frozen_evaluator primary F3 rows={res['frozen_evaluator'].get('preds_rows')}; "
             f"blind_recompute={json.dumps(sanitize(res['blind_recompute']))[:700]}")
    L.append("\n## 7. Verdict & Gates\n")
    L.append(f"- **{res['verdict']}** | EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
             f"{g['gate_note']}")
    L.append(f"- Next: {res['next_hypothesis']}")
    return "\n".join(L) + "\n"


def save_outputs(res):
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(pth)],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting")
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(res), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    md = write_report(res)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    log(f"wrote {OUT_MD.name}")
    block = build_master_append(res)
    core = "## FBQ-540 verified summary (2026-12-25)"
    txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if core not in txt:
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + core + "\n" + "\n".join(f"{i+1}. {line.split('. ',1)[1]}" for i, line in enumerate(block)) + "\n")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS already contains FBQ-540 block; skipped append")
    # disk hygiene: remove temp prediction dumps
    for pat in ["tmp_preds*", "tmp_eval*", "tmp_claimed*", "*_preds.csv", "*_preds.parquet"]:
        for p in WORK.glob(pat):
            try:
                p.unlink()
            except Exception:
                pass


def main():
    log(f"start {STUDY}")
    resmap, n_res, res_dates = load_results_et()
    cov = f3_coverage(resmap, n_res, res_dates)
    log(f"coverage gate={cov['full_f3_coverage_gate']} qtl_dates={cov['quote_time_log']['et_dates']} "
        f"legs={cov['quote_time_log']['unique_legs']} res_rows={n_res}")
    HIST, META, nc_pack = build_hist_panels()
    hist_audit = nc_pack["audit"]
    log(f"hist panels=" + ", ".join(f"{k[0]}|{k[1]}:{len(v)}" for k, v in HIST.items()))
    run_hist_all(HIST, META, nc_pack)
    f3_raw = build_f3_panel(resmap)
    log(f"F3 scored 35-65c rows={len(f3_raw):,} dates={f3_raw['sd'].nunique()} games={f3_raw['gid'].nunique()}")
    finals = load_sport_finals(nc_pack["games"])
    f3, rungs, hook_df, hook_summary, shape_info = build_f3_models(f3_raw, HIST, finals)
    log(f"F3 rungs={len(rungs):,} ladders={rungs['ladder'].nunique():,} hook boundaries={len(hook_df):,} "
        f"hook>=2c={int(hook_df['mispriced_2c'].sum()) if len(hook_df) else 0}")
    run_f3_scores(f3)
    trade_arms = build_f3_arms(f3)
    maker_info = run_maker_sim(trade_arms)
    frozen, blind = run_frozen_eval(f3)
    mult = apply_multiplicity()
    gates = compute_gates(cov, maker_info)
    log(f"GATES: verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE={gates['DEPLOYABLE_FIX']} "
        f"hist_matched={gates['hist_pass_matched']} roi15d={gates['f3_roi_pass_taker_15d']} "
        f"as_pass={gates['adverse_sel_reduction_pass']}")
    audit_extra = dict(n_hist_panels=len(HIST),
                       hist_rows_total=int(sum(len(v) for v in HIST.values())),
                       f3_rows_scored=int(len(f3)),
                       f3_rungs=int(len(rungs)))
    res = build_result(gates, cov, hist_audit, HIST, f3, rungs, hook_df, hook_summary,
                       shape_info, finals, maker_info, frozen, blind, mult, audit_extra)
    save_outputs(res)
    log("done")


if __name__ == "__main__":
    main()
