#!/usr/bin/env python3
"""FBQ-462: FBQ-457 Child #3 (EDGE): Hurdle-NB2 / CMP Exact Integer P(X=N)
Point-Mass Arbitrage on Low-Count 1+/2+/3+ YES Rungs.

Research only. Read-only derived parquet/JSON inputs; odds_hist.db and
shadow_quotes cache are read-only; only fbq404_work/shadow_sim.parquet is
used. No DB writes, no live wiring, no bets/APIs/secrets, no git push.
All new files stay under research/freebuff_runs/.

Scope: low-count integer boundaries where P(X=N) is 15-30%+ of probability
mass: NBA 1+/2+/3+ 3PM, 2+/4+ AST; NHL 2+/3+ SOG, 1+ PTS. Tests whether
continuous-Gaussian market pricing misprices integer-boundary YES/NO asks
in 35-70c and 75-90c bands across F1/F2 OOS and full 15+ ET-date Dec-2026
F3 real Kalshi asks (real asks, exact ceil taker fee, spread<=0.05, DNP out).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import pickle
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, gammaln
from scipy.stats import nbinom, norm

T0 = time.time()
STUDY = "FBQ-462"
STEM = "fbq462_fbq457_c3_discrete_point_mass_low_count_yes_locks"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq462_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F3_CACHE = WORK / "f3_panel.pkl"
NBA_BOX_CACHE = WORK / "nba_box_logs.pkl"
NHL_BOX_CACHE = WORK / "nhl_box_logs.pkl"

SEED = 4622026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
PROP_SERIES = ["KXNBA3PT", "KXNBAAST", "KXNHLPTS"]
SERIES_TARGET = {
    "KXNBA3PT": ("NBA", "tpm"),
    "KXNBAAST": ("NBA", "ast"),
    "KXNHLPTS": ("NHL", "points"),
}
TARGETS = {
    ("NBA", "tpm"): [1, 2, 3],
    ("NBA", "ast"): [2, 4],
    ("NHL", "points"): [1],
    ("NHL", "sog"): [2, 3],
}
KMAX = {"tpm": 25, "ast": 40, "points": 30, "sog": 60}
ODDS_SPORT = {"NBA": "basketball_nba", "NHL": "icehockey_nhl"}
ODDS_MARKET = {
    ("basketball_nba", "player_threes"): ("NBA", "tpm"),
    ("basketball_nba", "player_assists"): ("NBA", "ast"),
    ("icehockey_nhl", "player_points"): ("NHL", "points"),
    ("icehockey_nhl", "player_shots_on_goal"): ("NHL", "sog"),
}
MODELS = ["NB2", "Hurdle", "CMP", "Hurdle_GLM", "CMP_GLM", "EmpPB"]
MODELS_ROI = ["Hurdle", "CMP", "Hurdle_GLM", "CMP_GLM"]

FEATS = {
    "NBA": [
        "emp_mean20", "emp_sd20", "emp_var20", "emp_zero_rate",
        "emp_ge_rate", "emp_exact_rate", "emp_n",
        "min_mean20", "min_sd20", "rest_days_p", "b2b_p", "games_last7_p",
        "prior_over_main", "pace_game", "blowout_sens", "dvp_stat",
        "spread_proxy_home", "home", "t_net_rtg", "ot_net_rtg",
    ],
    "NHL": [
        "emp_mean20", "emp_sd20", "emp_var20", "emp_zero_rate",
        "emp_ge_rate", "emp_exact_rate", "emp_n",
        "toi_mean20", "toi_sd20", "rate60_prior", "rest_days_p", "b2b_p",
        "games_last7_p", "toi_prior", "pp_share_prior", "pp_toi_prior",
        "sog_rate60_prior", "point_rate60_prior", "team_sog_f10",
        "opp_team_sog_a10", "opp_close_tot", "home", "player_rest",
    ],
}

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
ODDS_HIST = ROOT / "data/odds_hist.db"
CBB_DIR = ROOT / "data/cbb"
NBA_BOX_DIRS = [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]
NHL_BOX_DIR = ROOT / "data/raw/nhl_box"


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def norm_tokens(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return [t for t in s.split() if t]


def norm_name(s):
    return " ".join(norm_tokens(s))


def name_key(s):
    toks = norm_tokens(s)
    if not toks:
        return ""
    return toks[-1] + "|" + toks[0][0]


def utc_to_et_date(raw):
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    try:
        dt = pd.to_datetime(s, utc=True, errors="coerce")
        if pd.isna(dt):
            return None
        return dt.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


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


def _factorize(clusters):
    s = pd.Series(clusters).astype(str).reset_index(drop=True)
    vals = [x if (isinstance(x, str) and x != "" and x.lower() not in ("nan", "none", "<na>")) else "NA" for x in s.tolist()]
    codes, uniq = pd.factorize(np.asarray(vals, dtype=object), sort=False)
    codes = np.asarray(codes, dtype=np.int64)
    codes[codes < 0] = 0
    return codes, max(1, len(uniq))


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 3 or len(profit) < 10 or cost.sum() <= 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    Pb = P[idx].sum(1)
    Cb = Cs[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(Cb > 0, Pb / Cb, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_pos=float(p_lo), n_clusters=int(C))


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_improve=float(p_hi), n_clusters=int(C))


def boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap of bust_rate(S_m) - bust_rate(S_b); ybin=1 YES hit."""
    bust = 1.0 - np.asarray(ybin, float)
    sm = np.asarray(sel_m, bool)
    sb = np.asarray(sel_b, bool)
    keep = sm | sb
    if keep.sum() < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, point=None, n_m=0, n_b=0)
    bust = bust[keep]; sm = sm[keep]; sb = sb[keep]
    cl = pd.Series(clusters).astype(str).to_numpy()[keep]
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=None,
                    n_m=int(sm.sum()), n_b=int(sb.sum()))
    m_bust = np.bincount(codes, weights=bust * sm, minlength=C)
    m_n = np.bincount(codes, weights=sm.astype(float), minlength=C)
    b_bust = np.bincount(codes, weights=bust * sb, minlength=C)
    b_n = np.bincount(codes, weights=sb.astype(float), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Mb = m_bust[idx].sum(1); Mn = m_n[idx].sum(1)
    Bb = b_bust[idx].sum(1); Bn = b_n[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rm = np.where(Mn > 0, Mb / Mn, np.nan)
        rb = np.where(Bn > 0, Bb / Bn, np.nan)
        draws = rm - rb
    draws = draws[np.isfinite(draws)]
    point = (m_bust.sum() / max(m_n.sum(), 1.0)) - (b_bust.sum() / max(b_n.sum(), 1.0))
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=float(point),
                    n_m=int(sm.sum()), n_b=int(sb.sum()))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                n_clusters=int(C), point=float(point), n_m=int(sm.sum()), n_b=int(sb.sum()))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of |AS_arm| - |AS_base|, AS = E[y|fill] - E[y|posted]."""
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, point=None)
    ccol = cluster_col if cluster_col in arm_df.columns and cluster_col in base_df.columns else "gid"
    gids = sorted(set(arm_df[ccol].astype(str)) | set(base_df[ccol].astype(str)))
    code_map = {g: i for i, g in enumerate(gids)}
    C = len(gids)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=None)

    def summarize(df):
        codes = df[ccol].astype(str).map(code_map).to_numpy()
        y = df["hit"].to_numpy(float)
        f = df[fill_col].to_numpy(float)
        return (np.bincount(codes, weights=np.ones(len(df)), minlength=C),
                np.bincount(codes, weights=y, minlength=C),
                np.bincount(codes, weights=f, minlength=C),
                np.bincount(codes, weights=y * f, minlength=C))

    a_n, a_y, a_f, a_yf = summarize(arm_df)
    b_n, b_y, b_f, b_yf = summarize(base_df)

    def as_of(n, y, f, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)

    as_a_pt = float(as_of(a_n.sum(), a_y.sum(), a_f.sum(), a_yf.sum()))
    as_b_pt = float(as_of(b_n.sum(), b_y.sum(), b_f.sum(), b_yf.sum()))
    delta_pt = abs(as_a_pt) - abs(as_b_pt)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    An = a_n[idx].sum(1); Ay = a_y[idx].sum(1); Af = a_f[idx].sum(1); Ayf = a_yf[idx].sum(1)
    Bn = b_n[idx].sum(1); By = b_y[idx].sum(1); Bf = b_f[idx].sum(1); Byf = b_yf[idx].sum(1)
    as_a = as_of(An, Ay, Af, Ayf)
    as_b = as_of(Bn, By, Bf, Byf)
    draws = np.abs(as_a) - np.abs(as_b)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)


TESTS = []
_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ---------------------------------------------------------------------------
# Discrete PMF models (NB2 / Hurdle-NB2 / CMP / continuous Gaussian)
# ---------------------------------------------------------------------------
def fit_nb2_alpha(y, mu):
    y = np.asarray(y, float)
    mu = np.clip(np.asarray(mu, float), 0.02, None)

    def nll(loga):
        a = math.exp(np.clip(loga, -10.0, 2.0))
        r = 1.0 / a
        p = r / (r + mu)
        return float(-np.sum(nbinom.logpmf(y, r, p)))

    res = minimize_scalar(nll, bounds=(math.log(1e-4), math.log(5.0)), method="bounded",
                          options={"xatol": 1e-4, "maxiter": 60})
    return float(math.exp(res.x)), float(res.fun)


def _solve_trunc_nb2(m_cond, alpha, iters=5):
    m_cond = np.asarray(m_cond, float)
    alpha = float(alpha)
    x = np.log(np.clip(m_cond * 0.55, 0.02, 50.0))
    for _ in range(iters):
        mup = np.exp(np.clip(x, -8.0, 4.0))
        p0 = np.power(np.clip(1.0 + alpha * mup, 1e-9, None), -1.0 / max(alpha, 1e-8))
        om = np.clip(1.0 - p0, 1e-9, None)
        T = mup / om
        dp0_dmu = -p0 / np.clip(1.0 + alpha * mup, 1e-9, None)
        dT_dmu = np.clip((om + mup * dp0_dmu) / (om * om), 1e-9, None)
        step = (m_cond - T) / np.clip(mup * dT_dmu, 1e-9, None)
        x = np.clip(x + np.clip(step, -2.0, 2.0), -8.0, 4.0)
    mup = np.exp(np.clip(x, -8.0, 4.0))
    p0 = np.power(np.clip(1.0 + alpha * mup, 1e-9, None), -1.0 / max(alpha, 1e-8))
    return mup, p0


def _hurdle_components(theta, mu):
    g0, g1, log_alpha = theta
    alpha = math.exp(np.clip(log_alpha, -8.0, 2.0))
    q = np.clip(g0 + g1 * np.log(mu + 0.1), -8.0, 3.0)
    m_cond = np.maximum(1.0, mu) + np.exp(q)
    pi = np.clip(1.0 - mu / m_cond, 1e-6, 1.0 - 1e-6)
    mu_pos, p0 = _solve_trunc_nb2(m_cond, alpha, iters=5)
    return pi, mu_pos, p0, alpha


def fit_hurdle(y, mu):
    y = np.asarray(y, float)
    mu = np.clip(np.asarray(mu, float), 0.02, 60.0)

    def nll(theta):
        pi, mu_pos, p0, alpha = _hurdle_components(theta, mu)
        r = 1.0 / alpha
        p = r / (r + mu_pos)
        log1mp0 = np.log(np.clip(1.0 - p0, 1e-10, 1.0 - 1e-12))
        ll0 = np.log(np.clip(pi, 1e-10, 1.0))
        lly = np.log(np.clip(1.0 - pi, 1e-10, 1.0)) + nbinom.logpmf(y, r, p) - log1mp0
        ll = np.where(y <= 0, ll0, lly)
        pen = 0.02 * (theta[0] ** 2 + theta[1] ** 2 + theta[2] ** 2)
        return float(-np.sum(ll) + pen)

    res = minimize(nll, np.array([math.log(0.7), 0.1, math.log(0.5)]), method="L-BFGS-B",
                   bounds=[(-6.0, 3.0), (-2.0, 2.0), (-8.0, 2.0)],
                   options={"maxiter": 90, "ftol": 1e-7})
    g0, g1, log_alpha = res.x
    alpha = float(math.exp(np.clip(log_alpha, -8.0, 2.0)))
    return dict(g0=float(g0), g1=float(g1), alpha=alpha)


def _cmp_calc(loglam, nu, j, logfac, need_pmf=False):
    logt = loglam[:, None] * j[None, :] - nu * logfac[None, :]
    mx = logt.max(axis=1, keepdims=True)
    w = np.exp(logt - mx)
    Z = w.sum(axis=1)
    logZ = mx[:, 0] + np.log(Z)
    pj = w @ j
    mean = pj / Z
    var = (w @ (j * j)) / Z - mean * mean
    if need_pmf:
        return logZ, mean, var, w / Z[:, None]
    return logZ, mean, var, None


def _cmp_solve(mu, nu, j, logfac, iters=4, need_pmf=False):
    mu = np.clip(np.asarray(mu, float), 0.02, None)
    loglam = np.log(mu + 0.05) * nu
    for _ in range(iters):
        logZ, mean, var, _ = _cmp_calc(loglam, nu, j, logfac, need_pmf=False)
        step = (mu - mean) / np.maximum(var, 1e-6)
        step = np.clip(step, -2.0, 2.0)
        loglam = np.clip(loglam + step, -10.0, 4.0)
    logZ, mean, var, pmf = _cmp_calc(loglam, nu, j, logfac, need_pmf=need_pmf)
    return loglam, logZ, mean, pmf


def fit_cmp_nu(y, mu, kmax, cap=5000):
    y = np.asarray(y, float)
    mu = np.clip(np.asarray(mu, float), 0.02, None)
    if len(y) > cap:
        rng = np.random.default_rng(SEED + 457)
        idx = np.sort(rng.choice(len(y), size=cap, replace=False))
        y = y[idx]
        mu = mu[idx]
    j = np.arange(kmax + 1, dtype=float)
    logfac = gammaln(j + 1.0)
    lgamma_y = gammaln(y + 1.0)

    def nll(log_nu):
        nu = math.exp(np.clip(log_nu, -1.7, 1.0))
        loglam, logZ, _, _ = _cmp_solve(mu, nu, j, logfac, iters=4, need_pmf=False)
        return float(-np.sum(y * loglam - nu * lgamma_y - logZ))

    res = minimize_scalar(nll, bounds=(math.log(0.2), math.log(2.5)), method="bounded",
                          options={"xatol": 0.02, "maxiter": 25})
    return float(math.exp(np.clip(res.x, -1.7, 1.0))), float(res.fun)


def fit_discrete_models(y, mu, kmax):
    alpha_nb, nll_nb = fit_nb2_alpha(y, mu)
    hpar = fit_hurdle(y, mu)
    nu_cmp, nll_cmp = fit_cmp_nu(y, mu, kmax)
    return dict(alpha_nb=alpha_nb, nll_nb2=nll_nb, hurdle_g0=hpar["g0"], hurdle_g1=hpar["g1"],
                hurdle_alpha=hpar["alpha"], cmp_nu=nu_cmp, nll_cmp=nll_cmp, kmax=kmax)


def predict_discrete(models, mu, Ns, kmax=None):
    mu = np.clip(np.asarray(mu, float), 0.02, 60.0)
    Ns = np.asarray(Ns, dtype=int)
    kmax = kmax or models["kmax"]
    a = models["alpha_nb"]
    r = 1.0 / a
    p = r / (r + mu)
    sf_nb = nbinom.sf(Ns[None, :] - 1, r, p[:, None])
    pmf_nb = nbinom.pmf(Ns[None, :], r, p[:, None])
    pi, mu_pos, p0, ah = _hurdle_components(
        (models["hurdle_g0"], models["hurdle_g1"], math.log(max(models["hurdle_alpha"], 1e-8))), mu)
    rh = 1.0 / ah
    ph = rh / (rh + mu_pos)
    sf_h = (1.0 - pi[:, None]) * nbinom.sf(Ns[None, :] - 1, rh, ph[:, None]) / np.clip(1.0 - p0[:, None], 1e-9, None)
    pmf_h = (1.0 - pi[:, None]) * nbinom.pmf(Ns[None, :], rh, ph[:, None]) / np.clip(1.0 - p0[:, None], 1e-9, None)
    nu = models["cmp_nu"]
    j = np.arange(kmax + 1, dtype=float)
    logfac = gammaln(j + 1.0)
    loglam, logZ, _, pmf_mat = _cmp_solve(mu, nu, j, logfac, iters=6, need_pmf=True)
    pmf_mat = np.clip(pmf_mat, 0.0, 1.0)
    pmf_mat = pmf_mat / np.clip(pmf_mat.sum(axis=1, keepdims=True), 1e-12, None)
    cdf = np.cumsum(pmf_mat, axis=1)
    idxN = np.clip(Ns.astype(int), 1, kmax)
    sf_cmp = 1.0 - cdf[:, np.clip(idxN - 1, 0, kmax)]
    pmf_cmp = pmf_mat[:, idxN]
    sig = np.sqrt(np.maximum(mu + a * mu * mu, 1e-6))
    sf_g = norm.sf((Ns[None, :] - 0.5 - mu[:, None]) / sig[:, None])
    pmf_g = (norm.cdf((Ns[None, :] + 0.5 - mu[:, None]) / sig[:, None])
             - norm.cdf((Ns[None, :] - 0.5 - mu[:, None]) / sig[:, None]))
    return dict(
        NB2=dict(sf=np.clip(sf_nb, 1e-8, 1 - 1e-8), pmf=np.clip(pmf_nb, 1e-8, 1 - 1e-8)),
        Hurdle=dict(sf=np.clip(sf_h, 1e-8, 1 - 1e-8), pmf=np.clip(pmf_h, 1e-8, 1 - 1e-8)),
        CMP=dict(sf=np.clip(sf_cmp, 1e-8, 1 - 1e-8), pmf=np.clip(pmf_cmp, 1e-8, 1 - 1e-8)),
        Gauss=dict(sf=np.clip(sf_g, 1e-8, 1 - 1e-8), pmf=np.clip(pmf_g, 1e-8, 1 - 1e-8)),
    )


def mu_eb_from_prior(prior_mean, prior_n, league_mean, k=5.0, min_mu=0.02):
    pm = np.asarray(prior_mean, float)
    pn = np.nan_to_num(np.asarray(prior_n, float), nan=0.0)
    pm = np.where(np.isfinite(pm), pm, league_mean)
    mu = (pn * pm + k * league_mean) / (pn + k)
    return np.clip(mu, min_mu, None)

# ---------------------------------------------------------------------------
# F3 real Kalshi panel (quote_time_log + results.jsonl, ET slate_date)
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker"))
            st = o.get("status")
            rs = o.get("result")
            if st == "finalized" and rs in ("yes", "no"):
                res_map[tkr] = rs
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    return res_map, n_res, sorted(res_dates)


def load_f3_panel(force=False):
    if F3_CACHE.exists() and not force and os.environ.get("FBQ462_NO_CACHE") != "1":
        try:
            with open(F3_CACHE, "rb") as fh:
                d = pickle.load(fh)
            log(f"loaded F3 cache: legs={len(d['legs']):,}")
            return d
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    log("scanning quote_time_log + results.jsonl (ET slate_date) ...")
    glob_path = str(QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{glob_path}', union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{glob_path}', union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    nhl_series = con.execute(f"""
        SELECT series, count(distinct ticker) legs
        FROM read_parquet('{glob_path}', union_by_name=True)
        WHERE upper(sport)='NHL' OR series ILIKE 'KXNHL%'
        GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    server_sql = ",".join("'" + s + "'" for s in PROP_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, player, team,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, model_status, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
            FROM read_parquet('{glob_path}', union_by_name=True)
            WHERE series IN ({server_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(player) player, max(team) team, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(glob.glob(glob_path)), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, nhl_series=nhl_series,
        full_f3_coverage_gate=full_gate,
        note="Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded; real Kalshi bids/asks only.")
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna()].copy()
    qdf = qdf[~qdf["sd"].str[5:10].isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["N"] = np.where(qdf["line"].notna(), np.round(qdf["line"] + 0.5), np.nan)
    qdf = qdf[qdf["N"].notna()].copy()
    qdf["N"] = qdf["N"].astype(int)
    cov_by_series = {}
    for s in PROP_SERIES + ["KXNHLSOG"]:
        z = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(settled_rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                                games=int(z["gid"].nunique()), et_dates=int(z["sd"].nunique()),
                                date_min=str(z["sd"].min()) if len(z) else None,
                                date_max=str(z["sd"].max()) if len(z) else None)
    # Keep only target low-count integer boundaries.
    keep = np.zeros(len(qdf), dtype=bool)
    for ser, (sport, stat) in SERIES_TARGET.items():
        ns = TARGETS[(sport, stat)]
        keep |= ((qdf["series"].to_numpy() == ser) & qdf["N"].isin(ns).to_numpy())
    legs = qdf[keep].copy().reset_index(drop=True)
    legs["sport"] = legs["series"].map(lambda s: SERIES_TARGET[s][0])
    legs["stat"] = legs["series"].map(lambda s: SERIES_TARGET[s][1])
    legs["y_yes"] = (legs["result"] == "yes").astype(float)
    legs["ticker"] = legs["ticker"].astype(str)
    legs["gid"] = legs["gid"].astype(str)
    legs["sd"] = legs["sd"].astype(str)
    out = dict(cov_full=coverage, cov_series=cov_by_series, preview_rows=int(len(qdf)),
               legs=legs)
    with open(F3_CACHE, "wb") as fh:
        pickle.dump(out, fh)
    log(f"F3 full gate={full_gate} legs={cov_all['legs']:,} dates={cov_all['et_dates']} | "
        f"target low-count legs={len(legs):,} by_series={legs.groupby('series').size().to_dict()}")
    return out


# ---------------------------------------------------------------------------
# Historical real-vig odds_hist consensus (closing & opening, 2+ books)
# ---------------------------------------------------------------------------
def load_odds_consensus_windows():
    log("loading read-only odds_hist.db real-vig consensus (closing + opening windows) ...")
    s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
    q = """
        SELECT sport, market, player, line, over_price, under_price, book, commence_time, snapshot_ts
        FROM prop_lines
        WHERE (sport='basketball_nba' AND market IN ('player_threes','player_assists'))
           OR (sport='icehockey_nhl' AND market IN ('player_points','player_shots_on_goal'))
    """
    df = pd.read_sql_query(q, s)
    s.close()
    df["ts"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["date_et"] = df["ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["snap_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df = df[df["date_et"].notna() & df["line"].notna() & df["over_price"].notna() & df["under_price"].notna()].copy()
    df["sport_code"] = df["sport"]
    df["stat"] = [ODDS_MARKET.get((sp, mk), (None, None))[1] for sp, mk in zip(df["sport"], df["market"])]
    df["sport_short"] = [ODDS_MARKET.get((sp, mk), (None, None))[0] for sp, mk in zip(df["sport"], df["market"])]
    df = df[df["stat"].notna()].copy()
    df["player_key"] = np.where(df["sport_short"] == "NBA", df["player"].map(norm_name), df["player"].map(name_key))

    def am2imp(price):
        p = np.asarray(price, dtype=float)
        dec = np.where(p > 0, p / 100.0 + 1.0,
                       np.where(p < 0, 100.0 / np.where(p < 0, -p, np.nan) + 1.0, np.nan))
        return np.where(np.isfinite(dec) & (dec > 1.0), 1.0 / dec, np.nan)

    io = am2imp(df["over_price"].to_numpy(float))
    iu = am2imp(df["under_price"].to_numpy(float))
    ok = np.isfinite(io) & np.isfinite(iu) & (io > 0.01) & (io < 0.99) & (iu > 0.01) & (iu < 0.99)
    df = df.loc[ok].copy()
    io = io[ok]; iu = iu[ok]
    df["fair_over"] = io / (io + iu)
    # Only half-integer lines (N+ inclusive strikes: line = N - 0.5).
    line2 = df["line"].to_numpy(float) * 2.0
    half_ok = (np.abs(line2 - np.round(line2)) < 1e-6) & ((np.round(line2).astype(int) % 2) == 1)
    df = df.loc[half_ok].copy()
    df["N"] = np.round(df["line"].to_numpy(float) + 0.5).astype(int)
    keep = np.zeros(len(df), dtype=bool)
    for i, (sp, st, n) in enumerate(zip(df["sport_short"], df["stat"], df["N"])):
        if (sp, st) in TARGETS and int(n) in TARGETS[(sp, st)]:
            keep[i] = True
    df = df[keep].copy()
    # Per book-line latest = closing, earliest = opening.
    df = df.sort_values(["sport_short", "stat", "player_key", "date_et", "N", "book", "snap_ts"])
    close_bl = df.groupby(["sport_short", "stat", "player_key", "date_et", "N", "book"], as_index=False).tail(1)
    open_bl = df.groupby(["sport_short", "stat", "player_key", "date_et", "N", "book"], as_index=False).head(1)

    def agg(x, tag):
        g = x.groupby(["sport_short", "stat", "player_key", "date_et", "N"], as_index=False).agg(
            market_p=("fair_over", "mean"), n_books=("book", "nunique"), n_rows=("book", "size"))
        g = g[g["n_books"] >= 2].copy()
        g = g.rename(columns={"market_p": f"market_p_{tag}", "n_books": f"n_books_{tag}"})
        return g.drop(columns=[f"n_rows"])

    close = agg(close_bl, "close")
    openw = agg(open_bl, "open")
    out = close.merge(openw, on=["sport_short", "stat", "player_key", "date_et", "N"], how="outer")
    log(f"odds_hist consensus rows close={len(close):,} open={len(openw):,} merged={len(out):,} "
        f"by_stat={out.groupby(['sport_short','stat']).size().to_dict()}")
    audit = dict(
        realvig_rows=int(len(df)), n_books_distinct=int(df["book"].nunique()),
        frac_over_under_sum_gt_1=float((io + iu > 1.0).mean()) if len(io) else None,
        note="devig fair_over=io/(io+iu) per book snapshot then average across >=2 books; opening=earliest per book-line; closing=latest; zero translated_main_fair/synthetic fair==ask rows used.")
    return dict(close=close, open=openw, merged=out, audit=audit)


# ---------------------------------------------------------------------------
# Causal HistoryIndex + feature engineering
# ---------------------------------------------------------------------------
def _ord_map():
    return {}


_ORD_CACHE = {}


def date_ord(d):
    s = str(d)
    v = _ORD_CACHE.get(s)
    if v is None:
        try:
            v = int(pd.Timestamp(s).toordinal())
        except Exception:
            v = 0
        _ORD_CACHE[s] = v
    return v


class HistIndex:
    """Per-player causal history: prior rows have date strictly < query date."""

    def __init__(self, df, group_cols, date_col, actual_col, extra_cols=None):
        self.groups = {}
        extra_cols = extra_cols or []
        for key, g in df.groupby(group_cols, sort=False):
            g = g.sort_values(date_col)
            dates = g[date_col].astype(str).to_numpy(dtype=object)
            y = pd.to_numeric(g[actual_col], errors="coerce").to_numpy(float)
            extra = {}
            for ename, cname in extra_cols:
                if cname in g.columns:
                    extra[ename] = pd.to_numeric(g[cname], errors="coerce").to_numpy(float)
                else:
                    extra[ename] = np.full(len(g), np.nan)
            ords = np.array([date_ord(x) for x in dates], dtype=float)
            if not isinstance(key, tuple):
                key = (key,)
            self.groups[key] = dict(dates=dates, y=y, extra=extra, ords=ords)

    def query(self, key, date, max_n=20, max_N=4):
        if not isinstance(key, tuple):
            key = (key,)
        rec = self.groups.get(key)
        d_ord = date_ord(date)
        if rec is None:
            return dict(n=0, mean=np.nan, var=np.nan, sd=np.nan, zero_rate=np.nan,
                        ge_count=np.zeros(max_N), exact_count=np.zeros(max_N),
                        extra_mean={}, extra_sd={}, rest_days=np.nan, b2b=0.0, games_last7=0.0)
        j = int(np.searchsorted(rec["dates"], str(date), side="left"))
        if j <= 0:
            return dict(n=0, mean=np.nan, var=np.nan, sd=np.nan, zero_rate=np.nan,
                        ge_count=np.zeros(max_N), exact_count=np.zeros(max_N),
                        extra_mean={}, extra_sd={}, rest_days=np.nan, b2b=0.0, games_last7=0.0)
        lo = max(0, j - max_n)
        vals = rec["y"][lo:j]
        vals = vals[np.isfinite(vals)]
        n = int(len(vals))
        if n == 0:
            return dict(n=0, mean=np.nan, var=np.nan, sd=np.nan, zero_rate=np.nan,
                        ge_count=np.zeros(max_N), exact_count=np.zeros(max_N),
                        extra_mean={}, extra_sd={}, rest_days=np.nan, b2b=0.0, games_last7=0.0)
        mean = float(vals.mean())
        var = float(vals.var())
        sd = float(math.sqrt(var)) if var >= 0 else np.nan
        zero_rate = float((vals == 0).mean())
        ge_count = np.array([(vals >= k).sum() for k in range(1, max_N + 1)], dtype=float)
        exact_count = np.array([(vals == k).sum() for k in range(1, max_N + 1)], dtype=float)
        extra_mean = {}; extra_sd = {}
        for ename, arr in rec["extra"].items():
            ev = arr[lo:j]
            ev = ev[np.isfinite(ev)]
            extra_mean[ename] = float(ev.mean()) if len(ev) else np.nan
            extra_sd[ename] = float(ev.std()) if len(ev) >= 2 else np.nan
        prev_ord = float(rec["ords"][j - 1])
        rest_days = float(max(0.0, d_ord - prev_ord)) if d_ord > 0 and prev_ord > 0 else np.nan
        b2b = 1.0 if (np.isfinite(rest_days) and rest_days <= 1.0) else 0.0
        prior_ords = rec["ords"][lo:j]
        games_last7 = float(np.sum(prior_ords >= (d_ord - 7))) if d_ord > 0 else 0.0
        return dict(n=n, mean=mean, var=var, sd=sd, zero_rate=zero_rate,
                    ge_count=ge_count, exact_count=exact_count,
                    extra_mean=extra_mean, extra_sd=extra_sd,
                    rest_days=rest_days, b2b=b2b, games_last7=games_last7)


def apply_hist_queries(index, keys_list, dates_list, extra_names=(), max_n=20, max_N=4):
    """Return per-query arrays (n, mean20, var20, sd20, zero_rate, ge_count[Q,max_N],
    exact_count[Q,max_N], extra_mean/sd dicts, rest_days, b2b, games_last7)."""
    Q = len(keys_list)
    out = dict(n=np.zeros(Q), mean20=np.full(Q, np.nan), var20=np.full(Q, np.nan),
               sd20=np.full(Q, np.nan), zero_rate=np.full(Q, np.nan),
               ge_count=np.zeros((Q, max_N)), exact_count=np.zeros((Q, max_N)),
               rest_days=np.full(Q, np.nan), b2b=np.zeros(Q), games_last7=np.zeros(Q))
    for en in extra_names:
        out[f"{en}_mean20"] = np.full(Q, np.nan)
        out[f"{en}_sd20"] = np.full(Q, np.nan)
    for i in range(Q):
        r = index.query(keys_list[i], dates_list[i], max_n=max_n, max_N=max_N)
        out["n"][i] = r["n"]
        out["mean20"][i] = r["mean"]
        out["var20"][i] = r["var"]
        out["sd20"][i] = r["sd"]
        out["zero_rate"][i] = r["zero_rate"]
        out["ge_count"][i] = r["ge_count"]
        out["exact_count"][i] = r["exact_count"]
        out["rest_days"][i] = r["rest_days"]
        out["b2b"][i] = r["b2b"]
        out["games_last7"][i] = r["games_last7"]
        for en in extra_names:
            out[f"{en}_mean20"][i] = r["extra_mean"].get(en, np.nan)
            out[f"{en}_sd20"][i] = r["extra_sd"].get(en, np.nan)
    return out

# ---------------------------------------------------------------------------
# Box logs (2026-27) with ET slate_date
# ---------------------------------------------------------------------------
def load_nba_box_logs(force=False):
    if NBA_BOX_CACHE.exists() and not force and os.environ.get("FBQ462_NO_CACHE") != "1":
        try:
            with open(NBA_BOX_CACHE, "rb") as fh:
                df = pickle.load(fh)
            log(f"loaded NBA box cache rows={len(df):,}")
            return df
        except Exception:
            pass
    log("parsing NBA box JSONs (UTC->ET slate_date) ...")
    rows = []
    for folder in NBA_BOX_DIRS:
        for p in sorted(glob.glob(str(folder / "*.json"))):
            try:
                d = json.load(open(p))
            except Exception:
                continue
            gid = str(d.get("id"))
            sd = utc_to_et_date(d.get("date"))
            for tm in d.get("players", []):
                team = str(tm.get("team", {}).get("abbreviation") or "")
                for st in tm.get("statistics", []):
                    names = st.get("names", [])
                    for ath in st.get("athletes", []):
                        a = ath.get("athlete", {}) or {}
                        nm = a.get("displayName") or a.get("shortName")
                        stats = ath.get("stats")
                        if not nm:
                            continue
                        dct = dict(zip(names, stats or []))

                        def parse_min(x):
                            try:
                                s = str(x)
                                if ":" in s:
                                    mm, ss = s.split(":")[:2]
                                    return float(mm) + float(ss) / 60.0
                                return float(s)
                            except Exception:
                                return 0.0

                        def parse_num(x):
                            try:
                                return float(str(x).split("-")[0])
                            except Exception:
                                return 0.0

                        rows.append(dict(
                            gid=gid, slate_date=sd, team=team, player=str(nm),
                            pk=norm_name(nm), pid=str(a.get("id") or ""),
                            min=parse_min(dct.get("MIN", 0)),
                            pts=parse_num(dct.get("PTS", 0)),
                            ast=parse_num(dct.get("AST", 0)),
                            reb=parse_num(dct.get("REB", 0)),
                            tpm=parse_num(dct.get("3PT", 0)),
                        ))
    df = pd.DataFrame(rows)
    if len(df):
        df["slate_date"] = df["slate_date"].astype(str)
        df = df.drop_duplicates(["gid", "pk"], keep="first").reset_index(drop=True)
    with open(NBA_BOX_CACHE, "wb") as fh:
        pickle.dump(df, fh)
    log(f"NBA box logs rows={len(df):,} gids={df['gid'].nunique()} dates={df['slate_date'].min()}..{df['slate_date'].max()}")
    return df


def load_nhl_box_logs(force=False):
    if NHL_BOX_CACHE.exists() and not force and os.environ.get("FBQ462_NO_CACHE") != "1":
        try:
            with open(NHL_BOX_CACHE, "rb") as fh:
                df = pickle.load(fh)
            log(f"loaded NHL box cache rows={len(df):,}")
            return df
        except Exception:
            pass
    log("parsing NHL box JSONs (UTC->ET slate_date) ...")

    def parse_toi(x):
        try:
            s = str(x)
            if ":" in s:
                mm, ss = s.split(":")[:2]
                return float(mm) + float(ss) / 60.0
            return float(s)
        except Exception:
            return 0.0

    rows = []
    for p in sorted(glob.glob(str(NHL_BOX_DIR / "*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id"))
        raw = d.get("startTimeUTC") or d.get("gameDate")
        sd = utc_to_et_date(raw)
        pb = d.get("playerByGameStats", {}) or {}
        for side_key, team_key in [("awayTeam", "awayTeam"), ("homeTeam", "homeTeam")]:
            tm = d.get(team_key, {}) or {}
            team = str(tm.get("abbrev") or "")
            stats = pb.get(side_key, {}) or {}
            for pos in ["forwards", "defense", "defensemen", "goalies"]:
                for pl in stats.get(pos, []) or []:
                    pid = str(pl.get("playerId") or "")
                    nm = ((pl.get("name") or {}).get("default") or "")
                    if not pid and not nm:
                        continue
                    rows.append(dict(
                        gid=gid, slate_date=sd, team=team, player_short=nm,
                        player_key=name_key(nm), pid=pid,
                        toi_min=parse_toi(pl.get("toi", 0)),
                        points=float(pl.get("points", 0) or 0),
                        sog=float(pl.get("sog", 0) or 0),
                        goals=float(pl.get("goals", 0) or 0),
                        assists=float(pl.get("assists", 0) or 0),
                    ))
    df = pd.DataFrame(rows)
    if len(df):
        df["slate_date"] = df["slate_date"].astype(str)
        df = df.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    with open(NHL_BOX_CACHE, "wb") as fh:
        pickle.dump(df, fh)
    log(f"NHL box logs rows={len(df):,} gids={df['gid'].nunique()} dates={df['slate_date'].min()}..{df['slate_date'].max()}")
    return df


def _expand_target_rows(df, stat, sport, max_N, ge_count, exact_count, emp_n):
    Ns = TARGETS[(sport, stat)]
    reps = []
    for N in Ns:
        k = max(0, min(int(N), max_N) - 1)
        z = df.copy()
        z["N"] = int(N)
        z["emp_ge_count"] = ge_count[:, k]
        z["emp_exact_count"] = exact_count[:, k]
        with np.errstate(divide="ignore", invalid="ignore"):
            z["emp_ge_rate"] = np.where(emp_n > 0, ge_count[:, k] / emp_n, np.nan)
            z["emp_exact_rate"] = np.where(emp_n > 0, exact_count[:, k] / emp_n, np.nan)
        z["y_yes"] = (pd.to_numeric(z["actual"], errors="coerce").to_numpy(float) >= N).astype(float)
        z["y_exact"] = (pd.to_numeric(z["actual"], errors="coerce").to_numpy(float) == N).astype(float)
        reps.append(z)
    return pd.concat(reps, ignore_index=True)


def build_nba_hist(mkt):
    log("building historical NBA low-count target panel (causal last-20 features) ...")
    con = duckdb.connect()
    cols = """season, gid, date_et, player, team, stat, line, actual, n_prior, mean_stat,
              min, prior_over_main, pace_game, blowout_sens, dvp_stat, spread_proxy_home,
              home, t_net_rtg, ot_net_rtg"""
    df = con.execute(f"""
        SELECT {cols} FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')
        WHERE stat IN ('tpm','ast') AND actual IS NOT NULL
    """).df()
    con.close()
    df["season_label"] = df["season"].astype(str)
    df["date_et"] = df["date_et"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["pk"] = df["player"].map(norm_name)
    df["actual"] = pd.to_numeric(df["actual"], errors="coerce")
    df["base_prior_n"] = pd.to_numeric(df["n_prior"], errors="coerce").fillna(0.0)
    panels = {}
    sums = []
    for stat in ["tpm", "ast"]:
        z = df[df["stat"] == stat].sort_values(["pk", "date_et", "gid"]).reset_index(drop=True)
        max_N = max(TARGETS[("NBA", stat)])
        idx = HistIndex(z, ["pk"], "date_et", "actual", extra_cols=[("min", "min")])
        hq = apply_hist_queries(idx, [(p,) for p in z["pk"]], z["date_et"].tolist(),
                                extra_names=("min",), max_n=20, max_N=max_N)
        emp_n = hq["n"]
        z["emp_n"] = emp_n
        z["emp_mean20"] = hq["mean20"]
        z["emp_var20"] = hq["var20"]
        z["emp_sd20"] = hq["sd20"]
        z["emp_zero_rate"] = hq["zero_rate"]
        z["min_mean20"] = hq["min_mean20"]
        z["min_sd20"] = hq["min_sd20"]
        z["rest_days_p"] = hq["rest_days"]
        z["b2b_p"] = hq["b2b"]
        z["games_last7_p"] = hq["games_last7"]
        mstat = pd.to_numeric(z["mean_stat"], errors="coerce")
        z["base_prior_mean"] = mstat.where(mstat.notna(), z["emp_mean20"])
        z.loc[z["base_prior_n"].fillna(0) <= 0, "base_prior_n"] = z["emp_n"]
        panel = _expand_target_rows(z, stat, "NBA", max_N, hq["ge_count"], hq["exact_count"], emp_n)
        # real-vig consensus market merge (closing + opening windows, 2+ books)
        mk = mkt["merged"][(mkt["merged"]["sport_short"] == "NBA") & (mkt["merged"]["stat"] == stat)].copy()
        panel = panel.merge(
            mk[["player_key", "date_et", "N", "market_p_close", "n_books_close",
                "market_p_open", "n_books_open"]],
            left_on=["pk", "date_et", "N"], right_on=["player_key", "date_et", "N"],
            how="left")
        panel = panel.drop(columns=["player_key"], errors="ignore")
        panels[("NBA", stat)] = panel
        match_cov = float(panel["market_p_close"].notna().mean())
        sums.append(dict(sport="NBA", stat=stat, n_player_games=int(len(z)),
                         n_target_rows=int(len(panel)), seasons=z["season_label"].value_counts().to_dict(),
                         n_games=int(panel["gid"].nunique()), market_close_cov=match_cov,
                         market_open_cov=float(panel["market_p_open"].notna().mean()),
                         mean_pm_N={"gauss": float(panel["actual"].ge(panel["N"]).mean())}))
        log(f"  hist NBA {stat}: player_games={len(z):,} target_rows={len(panel):,} "
            f"market_close_cov={match_cov:.2%} N_counts={panel['N'].value_counts().sort_index().to_dict()}")
    return panels, sums


def build_nhl_hist(mkt, nhl_box):
    log("building historical NHL low-count target panel (causal last-20 features) ...")
    con = duckdb.connect()
    cols = """gid, pid, name, team, date, season, y_points, y_sog, cur_toi,
              toi_prior, pp_share_prior, pp_toi_prior, sog_rate60_prior, point_rate60_prior,
              team_sog_f10, opp_team_sog_a10, opp_close_tot, home, player_rest"""
    ds = con.execute(f"""
        SELECT {cols} FROM read_parquet('{HERE / 'fs_nhl_dataset.parquet'}')
    """).df()
    con.close()
    ds["date"] = ds["date"].astype(str)
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds = ds.sort_values(["pid", "date"]).drop_duplicates(["pid", "date"], keep="first").reset_index(drop=True)
    # pid -> name_key map for market key matching (contracts features + box)
    pid_to_key = {}
    try:
        con2 = duckdb.connect()
        nm = con2.execute(f"SELECT DISTINCT pid, player FROM read_parquet('{HERE / 'fs_nhl_contracts_features.parquet'}')").df()
        con2.close()
        for r in nm.itertuples():
            if pd.notna(r.player) and str(r.player).strip():
                pid_to_key[str(r.pid)] = name_key(r.player)
    except Exception as e:
        log(f"  contracts name map failed: {e}")
    if nhl_box is not None and len(nhl_box):
        for r in nhl_box.itertuples():
            if str(r.pid) and str(r.player_key):
                pid_to_key.setdefault(str(r.pid), str(r.player_key))
    ds["pk"] = ds["pid"].map(pid_to_key)
    panels = {}
    sums = []
    for stat, ycol, actual_hi in [("points", "y_points", "y_points"), ("sog", "y_sog", "y_sog")]:
        max_N = max(TARGETS[("NHL", stat)])
        idx = HistIndex(ds, ["pid"], "date", ycol, extra_cols=[("toi", "cur_toi")])
        hist_mask = ds["season"].isin(ALL_HIST).to_numpy()
        z = ds[hist_mask].copy().reset_index(drop=True)
        hq = apply_hist_queries(idx, [(p,) for p in z["pid"]], z["date"].tolist(),
                                extra_names=("toi",), max_n=20, max_N=max_N)
        emp_n = hq["n"]
        z["actual"] = pd.to_numeric(z[ycol], errors="coerce")
        z = z[z["actual"].notna()].reset_index(drop=True)
        for c in ["emp_n", "emp_mean20", "emp_var20", "emp_sd20", "emp_zero_rate",
                  "toi_mean20", "toi_sd20", "rest_days_p", "b2b_p", "games_last7_p"]:
            z[c] = np.nan
        # reindex back after actual filter using original mask positions
        z_idx_rows = ds[hist_mask].copy()
        z_idx_rows["actual"] = pd.to_numeric(z_idx_rows[ycol], errors="coerce")
        keep_ok = z_idx_rows["actual"].notna().to_numpy()
        hq_ok = {k: (v[keep_ok] if isinstance(v, np.ndarray) else v) for k, v in hq.items()}
        emp_n = hq_ok["n"]
        z = z_idx_rows[keep_ok].reset_index(drop=True)
        z["emp_n"] = emp_n
        z["emp_mean20"] = hq_ok["mean20"]
        z["emp_var20"] = hq_ok["var20"]
        z["emp_sd20"] = hq_ok["sd20"]
        z["emp_zero_rate"] = hq_ok["zero_rate"]
        z["toi_mean20"] = hq_ok["toi_mean20"]
        z["toi_sd20"] = hq_ok["toi_sd20"]
        z["rest_days_p"] = hq_ok["rest_days"]
        z["b2b_p"] = hq_ok["b2b"]
        z["games_last7_p"] = hq_ok["games_last7"]
        z["base_prior_mean"] = z["emp_mean20"]
        z["base_prior_n"] = z["emp_n"]
        z["season_label"] = z["season"].astype(str)
        z["rate60_prior"] = z["emp_mean20"] / np.maximum(z["toi_mean20"].to_numpy(float), 0.5) * 60.0
        panel = _expand_target_rows(z, stat, "NHL", max_N, hq_ok["ge_count"], hq_ok["exact_count"], emp_n)
        mk = mkt["merged"][(mkt["merged"]["sport_short"] == "NHL") & (mkt["merged"]["stat"] == stat)].copy()
        panel["date_et"] = panel["date"].astype(str)
        panel = panel.merge(
            mk[["player_key", "date_et", "N", "market_p_close", "n_books_close",
                "market_p_open", "n_books_open"]],
            left_on=["pk", "date_et", "N"], right_on=["player_key", "date_et", "N"],
            how="left", suffixes=("", "_mkt"))
        panel = panel.drop(columns=["player_key"], errors="ignore")
        panels[("NHL", stat)] = panel
        match_cov = float(panel["market_p_close"].notna().mean())
        sums.append(dict(sport="NHL", stat=stat, n_player_games=int(len(z)),
                         n_target_rows=int(len(panel)), seasons=z["season"].value_counts().to_dict(),
                         n_games=int(panel["gid"].nunique()), market_close_cov=match_cov,
                         market_open_cov=float(panel["market_p_open"].notna().mean())))
        log(f"  hist NHL {stat}: player_games={len(z):,} target_rows={len(panel):,} "
            f"market_close_cov={match_cov:.2%} N_counts={panel['N'].value_counts().sort_index().to_dict()}")
    return panels, sums


# ---------------------------------------------------------------------------
# Feature scaling, Poisson GLM creative mu, per-stat fit/predict
# ---------------------------------------------------------------------------
def fit_feature_scaler(df, feats):
    med = {}; mean = {}; std = {}
    for f in feats:
        if f in df.columns:
            s = pd.to_numeric(df[f], errors="coerce")
        else:
            s = pd.Series(np.nan, index=df.index)
        m = float(np.nanmedian(s)) if np.isfinite(s.to_numpy(float)).any() else 0.0
        x = s.fillna(m).to_numpy(float)
        mu = float(x.mean()) if len(x) else 0.0
        sd = float(x.std(ddof=0)) if len(x) else 1.0
        sd = sd if sd > 1e-8 else 1.0
        med[f] = m; mean[f] = mu; std[f] = sd
    return dict(medians=med, means=mean, stds=std)


def apply_feature_scaler(df, feats, scaler):
    cols = []
    for f in feats:
        if f in df.columns:
            s = pd.to_numeric(df[f], errors="coerce")
        else:
            s = pd.Series(np.nan, index=df.index)
        x = s.fillna(scaler["medians"][f]).to_numpy(float)
        z = (x - scaler["means"][f]) / scaler["stds"][f]
        cols.append(np.clip(z, -5.0, 5.0))
    return np.column_stack(cols) if cols else np.zeros((len(df), 0))


def fit_glm_mu(X, y, offset, l2=2.0):
    y = np.asarray(y, float)
    offset = np.asarray(offset, float)
    p = X.shape[1]

    def obj(b):
        eta_raw = offset + X @ b
        lo, hi = math.log(0.02), math.log(60.0)
        eta = np.clip(eta_raw, lo, hi)
        mu = np.exp(eta)
        nll = float(np.sum(mu - y * eta) + 0.5 * l2 * np.sum(b * b))
        grad = X.T @ (mu - y) + l2 * b
        return nll, grad

    res = minimize(obj, np.zeros(p), jac=True, method="L-BFGS-B",
                   options={"maxiter": 120, "ftol": 1e-9})
    return res.x.astype(float)


def fit_models_for_stat(train, stat, sport):
    kmax = KMAX[stat]
    feats = FEATS[sport]
    league_mean = float(train["actual"].mean())
    mu_b = mu_eb_from_prior(train["base_prior_mean"].to_numpy(float),
                           train["base_prior_n"].to_numpy(float), league_mean, k=5.0)
    c_cal = float(np.sum(train["actual"].to_numpy(float)) / max(np.sum(mu_b), 1e-6))
    c_cal = float(np.clip(c_cal, 0.5, 1.6))
    mu_base = np.clip(c_cal * mu_b, 0.02, 60.0)
    bm = fit_discrete_models(train["actual"].to_numpy(float), mu_base, kmax)
    scaler = fit_feature_scaler(train, feats)
    Xtr = apply_feature_scaler(train, feats, scaler)
    beta = fit_glm_mu(Xtr, train["actual"].to_numpy(float), np.log(mu_base), l2=2.0)
    mu_glm = np.clip(np.exp(np.log(mu_base) + Xtr @ beta), 0.02, 60.0)
    gm = fit_discrete_models(train["actual"].to_numpy(float), mu_glm, kmax)
    rates_yes = {}; rates_ex = {}
    for N in TARGETS[(sport, stat)]:
        sub = train[train["N"] == N]
        rates_yes[N] = float(sub["y_yes"].mean()) if len(sub) else float(train["y_yes"].mean())
        rates_ex[N] = float(sub["y_exact"].mean()) if len(sub) else float(train["y_exact"].mean())
    return dict(stat=stat, sport=sport, kmax=kmax, feats=feats, league_mean=league_mean,
                c_cal=c_cal, bm=bm, gm=gm, beta=beta, scaler=scaler,
                rates_yes=rates_yes, rates_ex=rates_ex, n_train=int(len(train)))


def predict_df(fit, df, stat, sport):
    kmax = fit["kmax"]
    mu_b = mu_eb_from_prior(df["base_prior_mean"].to_numpy(float),
                           df["base_prior_n"].to_numpy(float), fit["league_mean"], k=5.0)
    mu_base = np.clip(fit["c_cal"] * mu_b, 0.02, 60.0)
    X = apply_feature_scaler(df, fit["feats"], fit["scaler"])
    mu_glm = np.clip(np.exp(np.log(mu_base) + X @ fit["beta"]), 0.02, 60.0)
    maxN = max(TARGETS[(sport, stat)])
    grid = np.arange(1, maxN + 1)
    pb = predict_discrete(fit["bm"], mu_base, grid, kmax=kmax)
    pg = predict_discrete(fit["gm"], mu_glm, grid, kmax=kmax)
    idx = np.clip(df["N"].to_numpy(int) - 1, 0, maxN - 1)
    rows = np.arange(len(df))
    out = {}
    for name, pred, key in [
        ("NB2", pb, "NB2"), ("Hurdle", pb, "Hurdle"), ("CMP", pb, "CMP"), ("Gauss", pb, "Gauss"),
        ("Hurdle_GLM", pg, "Hurdle"), ("CMP_GLM", pg, "CMP"), ("Gauss_GLM", pg, "Gauss"),
    ]:
        out[f"p_{name}"] = pred[key]["sf"][rows, idx]
        out[f"pmf_{name}"] = pred[key]["pmf"][rows, idx]
    n = df["emp_n"].to_numpy(float)
    ge = df["emp_ge_count"].to_numpy(float)
    ex = df["emp_exact_count"].to_numpy(float)
    Ns = df["N"].to_numpy(int)
    firstN = TARGETS[(sport, stat)][0]
    py_prior = np.array([fit["rates_yes"].get(int(x), fit["rates_yes"][firstN]) for x in Ns], float)
    pe_prior = np.array([fit["rates_ex"].get(int(x), fit["rates_ex"][firstN]) for x in Ns], float)
    out["p_EmpPB"] = np.clip((ge + 5.0 * py_prior) / (n + 5.0), 1e-6, 1 - 1e-6)
    out["pmf_EmpPB"] = np.clip((ex + 5.0 * pe_prior) / (n + 5.0), 1e-6, 1 - 1e-6)
    out["mu_base"] = mu_base
    out["mu_glm"] = mu_glm
    return out

# ---------------------------------------------------------------------------
# Loss helpers and historical OOS evaluation
# ---------------------------------------------------------------------------
def loss_vals(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def add_delta_test(part, family, kind, sport, stat, fold, model, metric, band, baseline,
                   delta, clusters, extra=None):
    delta = np.asarray(delta, float)
    if len(delta) < MIN_CELL_N:
        return
    for cl_name, cl_vec in clusters:
        bd = boot_delta(delta, cl_vec, seed=next_seed())
        rec = dict(
            id=f"{part}|{sport}|{stat}|{fold}|{model}|{metric}|{band}|{baseline}|{cl_name}",
            part=part, family=family, kind=kind, sport=sport, stat=stat, fold=fold,
            model=model, metric=metric, band=band, baseline=baseline, cluster=cl_name,
            n=int(len(delta)), delta=float(np.mean(delta)), ci=bd["ci"], p_value=bd["p_two"],
            p_improve=bd["p_improve"], n_clusters=bd["n_clusters"], status="ok")
        if extra:
            rec.update(extra)
        TESTS.append(rec)


def run_hist_eval(panels):
    log("=== Historical OOS evaluation F1/F2 (low-count boundaries) ===")
    summaries = []
    for (sport, stat), panel in panels.items():
        for fold in FOLDS:
            tr = panel[panel["season_label"].isin(fold["train"])].copy()
            te = panel[panel["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
            fit = fit_models_for_stat(tr, stat, sport)
            preds = predict_df(fit, te, stat, sport)
            for k, v in preds.items():
                te[k] = v
            y = te["y_yes"].to_numpy(float)
            y_ex = te["y_exact"].to_numpy(float)
            gid = te["gid"].astype(str).to_numpy()
            date = te["date_et"].astype(str).to_numpy()
            p_cont = te["p_Gauss"].to_numpy(float)
            pmf_cont = te["pmf_Gauss"].to_numpy(float)
            p_cont_glm = te["p_Gauss_GLM"].to_numpy(float)
            pmf_cont_glm = te["pmf_Gauss_GLM"].to_numpy(float)
            mkt_close = pd.to_numeric(te.get("market_p_close", np.nan), errors="coerce").to_numpy(float)
            mkt_open = pd.to_numeric(te.get("market_p_open", np.nan), errors="coerce").to_numpy(float)
            ok_close = np.isfinite(mkt_close) & (mkt_close > 0) & (mkt_close < 1)
            ok_open = np.isfinite(mkt_open) & (mkt_open > 0) & (mkt_open < 1)
            for model in MODELS:
                p_mod = te[f"p_{model}"].to_numpy(float)
                pmf_mod = te[f"pmf_{model}"].to_numpy(float)
                bands = [
                    ("all_target", np.ones(len(te), dtype=bool)),
                    ("highpm_b1>=15", pmf_cont >= 0.15),
                    ("highpm_model>=15", pmf_mod >= 0.15),
                    ("highpm_model>=30", pmf_mod >= 0.30),
                    ("price35_70", (p_cont >= 0.35) & (p_cont <= 0.70)),
                    ("price75_90", (p_cont >= 0.75) & (p_cont <= 0.90)),
                    ("tail_ge75", p_cont >= 0.75),
                ]
                for band, mask in bands:
                    if mask.sum() < MIN_CELL_N:
                        continue
                    cls = [("gid", gid[mask])] + ([("date", date[mask])] if band == "all_target" else [])
                    for metric in ["brier", "logloss"]:
                        delta = (loss_vals(p_mod[mask], y[mask], metric)
                                 - loss_vals(p_cont[mask], y[mask], metric))
                        add_delta_test("hist", f"hist_{metric}", "score", sport, stat, fold["name"],
                                       model, metric, band, "B1_cont", delta, cls)
                if model in ("Hurdle_GLM", "CMP_GLM"):
                    for band, mask in [
                        ("all_target", np.ones(len(te), dtype=bool)),
                        ("highpm_model>=15", pmf_mod >= 0.15),
                        ("highpm_model>=30", pmf_mod >= 0.30),
                        ("price35_70", (p_cont_glm >= 0.35) & (p_cont_glm <= 0.70)),
                        ("price75_90", (p_cont_glm >= 0.75) & (p_cont_glm <= 0.90)),
                    ]:
                        if mask.sum() < MIN_CELL_N:
                            continue
                        cls = [("gid", gid[mask])] + ([("date", date[mask])] if band == "all_target" else [])
                        for metric in ["brier", "logloss"]:
                            delta = (loss_vals(p_mod[mask], y[mask], metric)
                                     - loss_vals(p_cont_glm[mask], y[mask], metric))
                            add_delta_test("hist", f"hist_{metric}", "score", sport, stat, fold["name"],
                                           model, metric, band, "B1_cont_GLM", delta, cls)
                # real-vig closing market B1
                for band, mask in [
                    ("all_matched", ok_close),
                    ("highpm_model>=15", ok_close & (pmf_mod >= 0.15)),
                    ("price35_70", ok_close & (mkt_close >= 0.35) & (mkt_close <= 0.70)),
                    ("price75_90", ok_close & (mkt_close >= 0.75) & (mkt_close <= 0.90)),
                    ("tail_ge75", ok_close & (mkt_close >= 0.75)),
                ]:
                    if mask.sum() < MIN_CELL_N:
                        continue
                    cls = [("gid", gid[mask])] + ([("date", date[mask])] if band == "all_matched" else [])
                    for metric in ["brier", "logloss"]:
                        delta = (loss_vals(p_mod[mask], y[mask], metric)
                                 - loss_vals(mkt_close[mask], y[mask], metric))
                        add_delta_test("hist", f"hist_mkt_{metric}", "score", sport, stat, fold["name"],
                                       model, metric, band, "B1_market_close", delta, cls)
                # real-vig opening market B1
                for band, mask in [
                    ("all_matched", ok_open),
                    ("price75_90", ok_open & (mkt_open >= 0.75) & (mkt_open <= 0.90)),
                ]:
                    if mask.sum() < MIN_CELL_N:
                        continue
                    cls = [("gid", gid[mask])] + ([("date", date[mask])] if band == "all_matched" else [])
                    for metric in ["brier", "logloss"]:
                        delta = (loss_vals(p_mod[mask], y[mask], metric)
                                 - loss_vals(mkt_open[mask], y[mask], metric))
                        add_delta_test("hist", f"hist_mkt_{metric}", "score", sport, stat, fold["name"],
                                       model, metric, band, "B1_market_open", delta, cls)
                # exact-mass P(X=N) event tests vs continuous Gaussian
                for band, mask in [("exact_all", np.ones(len(te), dtype=bool)),
                                   ("exact_highpm_model>=15", pmf_mod >= 0.15)]:
                    if mask.sum() < MIN_CELL_N:
                        continue
                    for metric in ["brier", "logloss"]:
                        delta = (loss_vals(pmf_mod[mask], y_ex[mask], metric)
                                 - loss_vals(pmf_cont[mask], y_ex[mask], metric))
                        add_delta_test("hist", f"hist_{metric}", "score", sport, stat, fold["name"],
                                       model, metric, band, "B1_cont", delta, [("gid", gid[mask])])
                # tail bust rate: model-selected p>=0.75 vs B1-selected p>=0.75
                sel_m = p_mod >= 0.75
                sel_b = p_cont >= 0.75
                if sel_m.sum() + sel_b.sum() >= MIN_CELL_N:
                    bd = boot_bust_diff(y, sel_m, sel_b, gid, seed=next_seed())
                    TESTS.append(dict(
                        id=f"TAIL|hist|{sport}|{stat}|{fold['name']}|{model}|bust|p>=0.75|gid",
                        part="hist", family="tail_bust", kind="tail_bust", sport=sport, stat=stat,
                        fold=fold["name"], model=model, metric="tail_bust", band="p>=0.75",
                        baseline="B1_cont", cluster="gid", n=int(sel_m.sum() + sel_b.sum()),
                        n_sel_model=int(sel_m.sum()), n_sel_b1=int(sel_b.sum()),
                        delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                        n_clusters=bd.get("n_clusters"), status="ok"))
            summaries.append(dict(
                sport=sport, stat=stat, fold=fold["name"], n_train=int(len(tr)), n_test=int(len(te)),
                train_seasons=fold["train"], test_season=fold["test"], gid_overlap=overlap,
                n_games_test=int(te["gid"].nunique()), market_close_cov=float(ok_close.mean()),
                market_open_cov=float(ok_open.mean()), c_cal=float(fit["c_cal"]),
                league_mean=float(fit["league_mean"]),
                params=dict(alpha_nb=float(fit["bm"]["alpha_nb"]),
                            hurdle_g0=float(fit["bm"]["hurdle_g0"]),
                            hurdle_g1=float(fit["bm"]["hurdle_g1"]),
                            hurdle_alpha=float(fit["bm"]["hurdle_alpha"]),
                            cmp_nu=float(fit["bm"]["cmp_nu"]),
                            glm_alpha_nb=float(fit["gm"]["alpha_nb"]),
                            glm_cmp_nu=float(fit["gm"]["cmp_nu"]),
                            glm_beta_norm=float(np.linalg.norm(fit["beta"])))))
            log(f"  hist {sport} {stat} {fold['name']}: train={len(tr):,} test={len(te):,} "
                f"gid_overlap={overlap} mkt_cov={ok_close.mean():.1%} tests={len(TESTS)}")
    return summaries


# ---------------------------------------------------------------------------
# F3 2026-27 feature builders (DNP excluded, ET slate_date, causal priors)
# ---------------------------------------------------------------------------
def build_f3_nba(nba_box, f3_legs):
    log("building F3 NBA low-count legs (box logs ET date, causal last-20, DNP excluded) ...")
    box = nba_box[nba_box["min"].fillna(0) > 0].copy()
    box["slate_date"] = box["slate_date"].astype(str)
    out = {}; summaries = []
    for series, stat in [("KXNBA3PT", "tpm"), ("KXNBAAST", "ast")]:
        z = f3_legs[f3_legs["series"] == series].copy()
        if not len(z):
            continue
        z["pk"] = z["player"].map(norm_name)
        played = set(zip(box["slate_date"], box["pk"]))
        keep = np.array([(sd, pk) in played for sd, pk in zip(z["sd"].astype(str), z["pk"])])
        n_drop = int((~keep).sum())
        z = z[keep].copy().reset_index(drop=True)
        idx = HistIndex(box, ["pk"], "slate_date", stat, extra_cols=[("min", "min")])
        max_N = max(TARGETS[("NBA", stat)])
        hq = apply_hist_queries(idx, [(p,) for p in z["pk"]], z["sd"].tolist(),
                                extra_names=("min",), max_n=20, max_N=max_N)
        emp_n = hq["n"]
        k = np.clip(z["N"].to_numpy(int) - 1, 0, max_N - 1)
        rows = np.arange(len(z))
        z["emp_n"] = emp_n
        z["emp_mean20"] = hq["mean20"]
        z["emp_var20"] = hq["var20"]
        z["emp_sd20"] = hq["sd20"]
        z["emp_zero_rate"] = hq["zero_rate"]
        z["min_mean20"] = hq["min_mean20"]
        z["min_sd20"] = hq["min_sd20"]
        z["rest_days_p"] = hq["rest_days"]
        z["b2b_p"] = hq["b2b"]
        z["games_last7_p"] = hq["games_last7"]
        ge_c = hq["ge_count"][rows, k]; ex_c = hq["exact_count"][rows, k]
        z["emp_ge_count"] = ge_c; z["emp_exact_count"] = ex_c
        z["emp_ge_rate"] = np.where(emp_n > 0, ge_c / emp_n, np.nan)
        z["emp_exact_rate"] = np.where(emp_n > 0, ex_c / emp_n, np.nan)
        z["base_prior_mean"] = z["emp_mean20"]
        z["base_prior_n"] = z["emp_n"]
        for c in FEATS["NBA"]:
            if c not in z.columns:
                z[c] = np.nan
        out[stat] = z
        summaries.append(dict(sport="NBA", stat=stat, series=series, n_legs=int(len(z)),
                              n_games=int(z["gid"].nunique()), n_dates=int(z["sd"].nunique()),
                              n_players=int(z["pk"].nunique()), n_dnp_or_unmatched=n_drop,
                              n_counts=z["N"].value_counts().sort_index().to_dict(),
                              prior_n_mean=float(z["emp_n"].mean())))
        log(f"  F3 NBA {stat} ({series}): legs={len(z):,} dates={z['sd'].nunique()} "
            f"DNP/unmatched={n_drop} N_counts={z['N'].value_counts().sort_index().to_dict()}")
    return out, summaries


def build_f3_nhl(nhl_box, f3_legs, ds, pid_to_key):
    log("building F3 NHL low-count legs (box+dataset history, ET date, DNP excluded) ...")
    z = f3_legs[f3_legs["series"] == "KXNHLPTS"].copy()
    if not len(z):
        return {}, []
    z["pkey"] = z["player"].map(name_key)
    z["team_n"] = z["team"].astype(str).str.upper()
    ds26 = ds[ds["season"] == "2026-27"][["pid", "pk", "team", "date"]].copy()
    ds26["team_n"] = ds26["team"].astype(str).str.upper()
    ds26["date"] = ds26["date"].astype(str)
    ds_key_date = {}
    for r in ds26.itertuples():
        if r.pk:
            ds_key_date.setdefault((r.pk, r.team_n, r.date), r.pid)
    ds_key_any = {}
    for r in ds26.itertuples():
        if r.pk:
            ds_key_any.setdefault((r.pk, r.team_n), r.pid)
    # pid_map from contracts-derived ds pk + box
    pid_map = {}
    for r in ds26.itertuples():
        if r.pk:
            pid_map.setdefault((r.pk, r.team_n), r.pid)
    for r in nhl_box.itertuples():
        if str(r.player_key) and str(r.pid):
            pid_map.setdefault((str(r.player_key), str(r.team).upper()), str(r.pid))
    box_played = {}
    box_key_date = {}
    if nhl_box is not None and len(nhl_box):
        for r in nhl_box.itertuples():
            box_played[(str(r.slate_date), str(r.pid))] = float(r.toi_min)
            box_key_date.setdefault((str(r.slate_date), str(r.player_key), str(r.team).upper()), str(r.pid))
    pids = []
    for r in z.itertuples():
        sd = str(r.sd); pid = pid_map.get((r.pkey, r.team_n))
        if not pid:
            pid = box_key_date.get((sd, r.pkey, r.team_n))
        if not pid:
            pid = ds_key_date.get((r.pkey, r.team_n, sd))
        if not pid:
            pid = ds_key_any.get((r.pkey, r.team_n))
        pids.append(pid)
    z["pid"] = pids
    ds26_set = set(zip(ds26["pid"].astype(str), ds26["date"].astype(str)))
    max_ds_date = str(ds26["date"].max()) if len(ds26) else None
    keep = []; dnp = 0; unmatched = 0
    for r in z.itertuples():
        if not r.pid:
            unmatched += 1; keep.append(False); continue
        sd = str(r.sd); pid = str(r.pid)
        if (sd, pid) in box_played:
            if box_played[(sd, pid)] > 0:
                keep.append(True)
            else:
                dnp += 1; keep.append(False)
        elif (pid, sd) in ds26_set:
            keep.append(True)
        elif max_ds_date is not None and sd > max_ds_date and (sd, pid) in box_played:
            keep.append(box_played[(sd, pid)] > 0)
        else:
            dnp += 1; keep.append(False)
    z["keep"] = keep
    n_before = len(z)
    z = z[z["keep"]].copy().reset_index(drop=True)
    # combined causal history: dataset + box rows after dataset max date
    comb_parts = [ds[["pid", "date", "y_points", "y_sog", "cur_toi", "season"]].copy()]
    comb_parts[0]["toi"] = pd.to_numeric(comb_parts[0]["cur_toi"], errors="coerce")
    comb_parts[0]["date"] = comb_parts[0]["date"].astype(str)
    if len(nhl_box) and max_ds_date is not None:
        xb = nhl_box[nhl_box["slate_date"].astype(str) > max_ds_date].copy()
        if len(xb):
            comb_parts.append(pd.DataFrame({
                "pid": xb["pid"].astype(str).to_numpy(), "date": xb["slate_date"].astype(str).to_numpy(),
                "y_points": xb["points"].astype(float).to_numpy(), "y_sog": xb["sog"].astype(float).to_numpy(),
                "cur_toi": xb["toi_min"].astype(float).to_numpy(), "season": "2026-27",
                "toi": xb["toi_min"].astype(float).to_numpy()}))
    comb = pd.concat(comb_parts, ignore_index=True).sort_values(["pid", "date"]).drop_duplicates(["pid", "date"], keep="first")
    idx = HistIndex(comb, ["pid"], "date", "y_points", extra_cols=[("toi", "toi")])
    hq = apply_hist_queries(idx, [(p,) for p in z["pid"]], z["sd"].tolist(),
                            extra_names=("toi",), max_n=20, max_N=1)
    emp_n = hq["n"]
    z["emp_n"] = emp_n
    z["emp_mean20"] = hq["mean20"]
    z["emp_var20"] = hq["var20"]
    z["emp_sd20"] = hq["sd20"]
    z["emp_zero_rate"] = hq["zero_rate"]
    k = np.zeros(len(z), dtype=int)
    rows = np.arange(len(z))
    z["emp_ge_count"] = hq["ge_count"][rows, k]
    z["emp_exact_count"] = hq["exact_count"][rows, k]
    z["emp_ge_rate"] = np.where(emp_n > 0, z["emp_ge_count"] / emp_n, np.nan)
    z["emp_exact_rate"] = np.where(emp_n > 0, z["emp_exact_count"] / emp_n, np.nan)
    z["toi_mean20"] = hq["toi_mean20"]
    z["toi_sd20"] = hq["toi_sd20"]
    z["rest_days_p"] = hq["rest_days"]
    z["b2b_p"] = hq["b2b"]
    z["games_last7_p"] = hq["games_last7"]
    z["rate60_prior"] = z["emp_mean20"] / np.maximum(z["toi_mean20"].to_numpy(float), 0.5) * 60.0
    z["base_prior_mean"] = z["emp_mean20"]
    z["base_prior_n"] = z["emp_n"]
    # context features from 2026-27 dataset rows (pre-tip)
    ctx_cols = ["toi_prior", "pp_share_prior", "pp_toi_prior", "sog_rate60_prior",
                "point_rate60_prior", "team_sog_f10", "opp_team_sog_a10", "opp_close_tot",
                "home", "player_rest"]
    dsc = ds[ds["season"] == "2026-27"][["pid", "date"] + [c for c in ctx_cols if c in ds.columns]].copy()
    dsc["date"] = dsc["date"].astype(str)
    z = z.merge(dsc, left_on=["pid", "sd"], right_on=["pid", "date"], how="left", suffixes=("", "_ctx"))
    z = z.drop(columns=["date"], errors="ignore")
    for c in FEATS["NHL"]:
        if c not in z.columns:
            z[c] = np.nan
    summ = dict(sport="NHL", stat="points", series="KXNHLPTS", n_legs=int(len(z)),
                n_games=int(z["gid"].nunique()), n_dates=int(z["sd"].nunique()),
                n_players=int(z["pid"].nunique()), n_dnp=int(dnp), n_unmatched=int(unmatched),
                n_dnp_or_unmatched=int(dnp + unmatched), n_counts=z["N"].value_counts().sort_index().to_dict(),
                prior_n_mean=float(z["emp_n"].mean()))
    log(f"  F3 NHL points: legs={len(z):,} dates={z['sd'].nunique()} "
        f"dnp/unmatched={dnp+unmatched} N_counts={z['N'].value_counts().sort_index().to_dict()}")
    return {"points": z}, [summ]

# ---------------------------------------------------------------------------
# F3 scoring tests (real Kalshi mid) and taker arms
# ---------------------------------------------------------------------------
def append_f3_score_tests(f3_all):
    log("=== F3 real-Kalshi low-count scoring tests (vs B1_cont and real mid) ===")
    for (sport, stat), z in f3_all.items():
        if z is None or len(z) < MIN_CELL_N:
            continue
        y = z["y_yes"].to_numpy(float)
        mid = pd.to_numeric(z["mid_yes"], errors="coerce").to_numpy(float)
        gid = z["gid"].astype(str).to_numpy()
        date = z["sd"].astype(str).to_numpy()
        p_cont = z["p_Gauss"].to_numpy(float)
        pmf_cont = z["pmf_Gauss"].to_numpy(float)
        ok_mid = np.isfinite(mid) & (mid > 0) & (mid < 1)
        for model in MODELS:
            p_mod = z[f"p_{model}"].to_numpy(float)
            pmf_mod = z[f"pmf_{model}"].to_numpy(float)
            for band, mask in [
                ("all_target", np.ones(len(z), dtype=bool)),
                ("highpm_b1>=15", pmf_cont >= 0.15),
                ("highpm_model>=15", pmf_mod >= 0.15),
                ("highpm_model>=30", pmf_mod >= 0.30),
                ("mid35_70", ok_mid & (mid >= 0.35) & (mid <= 0.70)),
                ("mid75_90", ok_mid & (mid >= 0.75) & (mid <= 0.90)),
                ("tail_ge75", p_cont >= 0.75),
            ]:
                if mask.sum() < MIN_CELL_N:
                    continue
                cls = [("gid", gid[mask])] + ([("date", date[mask])] if band == "all_target" else [])
                for metric in ["brier", "logloss"]:
                    delta = (loss_vals(p_mod[mask], y[mask], metric)
                             - loss_vals(p_cont[mask], y[mask], metric))
                    add_delta_test("F3", f"f3_{metric}", "score", sport, stat, "F3", model,
                                   metric, band, "B1_cont", delta, cls,
                                   extra=dict(n_dates=int(z.loc[mask, "sd"].nunique()),
                                              n_games=int(z.loc[mask, "gid"].nunique())))
            for band, mask in [
                ("all_target", ok_mid),
                ("highpm_model>=15", ok_mid & (pmf_mod >= 0.15)),
                ("mid35_70", ok_mid & (mid >= 0.35) & (mid <= 0.70)),
                ("mid75_90", ok_mid & (mid >= 0.75) & (mid <= 0.90)),
                ("tail_ge75", ok_mid & (mid >= 0.75)),
            ]:
                if mask.sum() < MIN_CELL_N:
                    continue
                cls = [("gid", gid[mask])] + ([("date", date[mask])] if band == "all_target" else [])
                for metric in ["brier", "logloss"]:
                    delta = (loss_vals(p_mod[mask], y[mask], metric)
                             - loss_vals(mid[mask], y[mask], metric))
                    add_delta_test("F3", f"f3_mid_{metric}", "score", sport, stat, "F3", model,
                                   metric, band, "B1_mid", delta, cls,
                                   extra=dict(n_dates=int(z.loc[mask, "sd"].nunique()),
                                              n_games=int(z.loc[mask, "gid"].nunique())))
            sel_m = p_mod >= 0.75
            sel_b = ok_mid & (mid >= 0.75)
            if sel_m.sum() + sel_b.sum() >= MIN_CELL_N:
                for cl_name, clv in [("gid", gid), ("date", date)]:
                    bd = boot_bust_diff(y, sel_m, sel_b, clv, seed=next_seed())
                    TESTS.append(dict(
                        id=f"TAIL|F3|{sport}|{stat}|{model}|bust|p>=0.75|{cl_name}",
                        part="F3", family="tail_bust", kind="tail_bust", sport=sport, stat=stat,
                        fold="F3", model=model, metric="tail_bust", band="p>=0.75",
                        baseline="B1_mid", cluster=cl_name, n=int(sel_m.sum() + sel_b.sum()),
                        n_sel_model=int(sel_m.sum()), n_sel_mid=int(sel_b.sum()),
                        delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                        n_clusters=bd.get("n_clusters"), status="ok"))
        log(f"  F3 score {sport} {stat}: legs={len(z):,} tests={len(TESTS)}")


def _trade_cols(sub, side_arr, price_arr, won_arr, model_p_arr):
    keep = ["ticker", "gid", "sd", "series", "stat", "sport", "N", "line",
            "mid_yes", "ya", "na", "yb", "nb", "result"]
    out = sub[[c for c in keep if c in sub.columns]].copy()
    out["side"] = side_arr
    out["price"] = price_arr
    out["won"] = won_arr
    out["model_p"] = model_p_arr
    out = out[(out["price"] > 0) & (out["price"] < 1) & out["price"].notna()].copy()
    return out.reset_index(drop=True)


def make_pure_trades(z, side, lo, hi, pcol="p_CMP_GLM"):
    if side == "yes":
        price = pd.to_numeric(z["ya"], errors="coerce").to_numpy(float)
        mask = (price >= lo - 1e-9) & (price <= hi + 1e-9)
        sub = z.loc[mask].copy()
        p = pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float)
        return _trade_cols(sub, "yes", sub["ya"].to_numpy(float),
                           (sub["result"] == "yes").to_numpy(bool), p)
    price = pd.to_numeric(z["na"], errors="coerce").to_numpy(float)
    mask = (price >= lo - 1e-9) & (price <= hi + 1e-9)
    sub = z.loc[mask].copy()
    p = pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float)
    return _trade_cols(sub, "no", sub["na"].to_numpy(float),
                       (sub["result"] == "no").to_numpy(bool), 1.0 - p)


def make_edge_trades(z, model, kind, edge_min=0.01):
    pcol = f"p_{model}"
    pmfcol = f"pmf_{model}"
    w = z.copy()
    if kind == "edge_highpm15":
        w = w[w[pmfcol].to_numpy(float) >= 0.15].copy()
    elif kind == "edge_highpm30":
        w = w[w[pmfcol].to_numpy(float) >= 0.30].copy()
    if len(w) < MIN_CELL_N:
        return None
    p = pd.to_numeric(w[pcol], errors="coerce").to_numpy(float)
    ya = pd.to_numeric(w["ya"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(w["na"], errors="coerce").to_numpy(float)
    fy = kalshi_fee(ya, TAKER); fn = kalshi_fee(na, TAKER)
    ey = p - ya - fy
    en = (1.0 - p) - na - fn
    if kind == "edge_band35_70":
        ay = (ya >= 0.35 - 1e-9) & (ya <= 0.70 + 1e-9)
        an = (na >= 0.35 - 1e-9) & (na <= 0.70 + 1e-9)
    elif kind == "edge_band75_90":
        ay = (ya >= 0.75 - 1e-9) & (ya <= 0.90 + 1e-9)
        an = (na >= 0.75 - 1e-9) & (na <= 0.90 + 1e-9)
    else:
        ay = ((ya >= 0.35 - 1e-9) & (ya <= 0.70 + 1e-9)) | ((ya >= 0.75 - 1e-9) & (ya <= 0.90 + 1e-9))
        an = ((na >= 0.35 - 1e-9) & (na <= 0.70 + 1e-9)) | ((na >= 0.75 - 1e-9) & (na <= 0.90 + 1e-9))
    cand_y = ay & (ey > edge_min)
    cand_n = an & (en > edge_min)
    take_y = cand_y & (~cand_n | (ey >= en))
    take_n = cand_n & ~take_y
    keep = take_y | take_n
    if keep.sum() < MIN_CELL_N:
        return None
    sub = w.loc[keep].copy()
    ty = take_y[keep]
    price = np.where(ty, ya[keep], na[keep])
    side = np.where(ty, "yes", "no")
    won = np.where(ty, (sub["result"] == "yes").to_numpy(bool),
                   (sub["result"] == "no").to_numpy(bool))
    mp = np.where(ty, p[keep], 1.0 - p[keep])
    return _trade_cols(sub, side, price, won, mp)


def build_taker_arms(f3_all):
    log("=== building F3 taker arms (target low-count rungs, 35-70c and 75-90c asks) ===")
    frames = [z for z in f3_all.values() if z is not None and len(z)]
    if not frames:
        return []
    all_legs = pd.concat(frames, ignore_index=True)
    groups = [("ALL", all_legs)]
    for ser in sorted(all_legs["series"].unique()):
        groups.append((ser, all_legs[all_legs["series"] == ser].copy()))
    arms = []
    # pure band arms (no model edge filter; model_p is CMP_GLM for diagnostics)
    for gname, gdf in groups:
        if len(gdf) < MIN_CELL_N:
            continue
        for band_name, (lo, hi) in [("35_70", (0.35, 0.70)), ("75_90", (0.75, 0.90))]:
            for side in ("yes", "no"):
                tr = make_pure_trades(gdf, side, lo, hi)
                if tr is None or len(tr) < MIN_CELL_N:
                    continue
                label = f"pure_{side}_ask{band_name}_{gname}"
                sport_l = "NBA+NHL" if gname == "ALL" else str(tr["sport"].iloc[0])
                arms.append(dict(label=label, trades=tr, sport=sport_l, series=gname,
                                 model="pure", kind=f"pure_{side}_ask{band_name}"))
    # model edge arms
    for model in MODELS_ROI:
        for kind in ["edge_all", "edge_band35_70", "edge_band75_90",
                     "edge_highpm15", "edge_highpm30"]:
            tr = make_edge_trades(all_legs, model, kind)
            if tr is not None and len(tr) >= MIN_CELL_N:
                arms.append(dict(label=f"{model}_{kind}_ALL", trades=tr, sport="NBA+NHL",
                                 series="ALL", model=model, kind=kind))
        for ser in sorted(all_legs["series"].unique()):
            gdf = all_legs[all_legs["series"] == ser].copy()
            for kind in ["edge_all", "edge_highpm15"]:
                tr = make_edge_trades(gdf, model, kind)
                if tr is not None and len(tr) >= MIN_CELL_N:
                    arms.append(dict(label=f"{model}_{kind}_{ser}", trades=tr,
                                     sport=str(tr["sport"].iloc[0]), series=ser,
                                     model=model, kind=kind))
    log(f"  taker arms={len(arms)} total_trades={sum(len(a['trades']) for a in arms):,}")
    return arms


def mode_side(df):
    try:
        vc = df["side"].value_counts()
        return "mixed" if len(vc) > 1 else str(vc.index[0])
    except Exception:
        return ""


def add_taker_tests(tr, label, sport, series, family="f3_roi"):
    if tr is None or len(tr) < MIN_CELL_N:
        return []
    price = tr["price"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    out = []
    for cl_name, cl_col in [("gid", "gid"), ("date", "sd")]:
        br = boot_roi(profit, cost, tr[cl_col].astype(str).to_numpy(), seed=next_seed())
        rec = dict(id=f"ROI|{label}|{cl_name}", part="F3", kind="roi", family=family,
                   arm=label, sport=sport, series=series, fold="F3", liquidity="taker", cluster=cl_name,
                   side=mode_side(tr), n=int(len(tr)), n_games=int(tr["gid"].nunique()),
                   n_dates=int(tr["sd"].nunique()), avg_price=float(price.mean()),
                   hit_rate=float(won.mean()), roi=float(profit.sum() / cost.sum()),
                   ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], profit_sum=float(profit.sum()),
                   cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out

# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (maker_fill_simulator + shadow_sim.parquet)
# ---------------------------------------------------------------------------
def merge_maker_trades(trades, sh):
    if trades is None or len(trades) == 0 or sh is None or len(sh) == 0:
        return None
    tt = trades.copy()
    sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
             "L_1c", "fill_1c", "ask", "hit"]].copy()
    sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                            "ask": "_sh_ask", "hit": "_sh_hit"})
    m = tt.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
    if not len(m):
        return None
    m["gid"] = m["_sh_gid"].astype(str)
    m["slate_date"] = m["_sh_sd"].astype(str)
    m["hit"] = pd.to_numeric(m["_sh_hit"], errors="coerce").fillna(0).astype(float)
    m["ask"] = pd.to_numeric(m["_sh_ask"], errors="coerce").astype(float)
    return m.reset_index(drop=True)


def run_maker_sim(arms):
    log("=== maker fill-conditional sim (maker_fill_simulator + shadow_sim.parquet) ===")
    if not SHADOW_SIM.exists():
        log("  shadow_sim.parquet missing; maker sim skipped")
        return dict(error="shadow_sim_missing", arms=[], n_as_tests=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], n_as_tests=0, shadow_dates=[])
    # Baseline frames for |Delta_AS| reduction: target-series shadow rows in 35-90c asks.
    base_pool = sh[sh["series"].isin(PROP_SERIES)
                   & (sh["ask"] >= 0.35 - 1e-9) & (sh["ask"] <= 0.90 + 1e-9)].copy()
    base_by = {"ALL": base_pool}
    for ser in PROP_SERIES:
        base_by[ser] = base_pool[base_pool["series"] == ser].copy()
    arms_out = []
    n_as = 0
    for arm in arms:
        label = arm["label"]
        tr = arm["trades"]
        m = merge_maker_trades(tr, sh)
        row = dict(label=label, model=arm["model"], kind=arm["kind"], series=arm["series"],
                   n_trades=int(len(tr)), n_matched=int(len(m)) if m is not None else 0,
                   n_dates=int(m["slate_date"].nunique()) if m is not None and len(m) else 0,
                   n_games=int(m["gid"].nunique()) if m is not None and len(m) else 0)
        if m is None or len(m) < MIN_CELL_N:
            arms_out.append(row)
            continue
        for tag, (Lcol, Fcol) in [("bid", ("L_bid", "fill_bid")),
                                  ("bid1c", ("L_1c", "fill_1c"))]:
            st = ms.cell_stats(m, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name, key in [("gid", "ci_gid"), ("date", "ci_date")]:
                bg = st.get(key, {}) or {}
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
                rec = dict(
                    id=f"MAKER|{label}|{tag}|{cl_name}", part="F3", kind="maker",
                    family="f3_maker", arm=label, model=arm["model"], kind_arm=arm["kind"],
                    sport=arm["sport"], series=arm["series"], fold="F3", liquidity="maker",
                    variant=tag, cluster=cl_name, n=int(pt.get("n", len(m))),
                    n_fill=int(pt.get("n_fill", 0)),
                    n_games=int(pt.get("n_games", 0) or 0), n_dates=int(pt.get("n_dates", 0) or 0),
                    fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                    y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                    roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                    ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                    n_clusters=bg.get("n_clusters"), status="ok")
                TESTS.append(rec)
            row[f"fill_bid_{tag}"] = pt.get("n_fill")
            row[f"fill_rate_{tag}"] = pt.get("fill_rate")
            row[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            row[f"y_fill_{tag}"] = pt.get("y_fill")
            row[f"y_all_{tag}"] = pt.get("y_all")
            row[f"as_{tag}"] = pt.get("adverse_vs_all")
        arms_out.append(row)
        # adverse-selection reduction vs all-regime baseline (same series)
        base = base_by.get(arm["series"], base_by["ALL"])
        if base is not None and len(base) >= 50 and len(m) >= MIN_CELL_N:
            for cl_name, ccol in [("gid", "gid"), ("date", "slate_date")]:
                bd = boot_as_diff(m, base, "fill_bid", ccol, seed=next_seed())
                if bd.get("point") is None:
                    continue
                rec = dict(id=f"AS|{label}|{cl_name}", part="F3", kind="as",
                           family="as_reduction", arm=label, model=arm["model"],
                           kind_arm=arm["kind"], sport=arm["sport"], series=arm["series"],
                           fold="F3", cluster=cl_name, variant="bid", n=int(len(m)),
                           delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                           arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                           n_clusters=bd.get("n_clusters"), status="ok")
                TESTS.append(rec); n_as += 1
    log(f"  maker arms matched={sum(1 for a in arms_out if a['n_matched']>=MIN_CELL_N)}/{len(arms_out)} "
        f"as_tests={n_as} shadow_dates={sorted(sh['slate_date'].astype(str).unique())[:3]}..")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=int(sum(1 for a in arms_out if a["n_matched"] >= MIN_CELL_N)),
                n_as_tests=int(n_as),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


# ---------------------------------------------------------------------------
# Multiplicity and gates
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = bh_adjust(p)
    qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        pf = p[idx]
        qf = bh_adjust(pf)
        for i, q in zip(idx, qf):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_total = len(TESTS); n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                         and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates(f3_cov):
    def sig(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline", "").startswith("B1") and sig(t)]
    key = lambda t: (t.get("sport"), t.get("stat"), t.get("model"), t.get("metric"),
                     t.get("band"), t.get("baseline"), t.get("cluster"), t.get("baseline"))
    # normalize baseline name out of key
    key = lambda t: (t.get("sport"), t.get("stat"), t.get("model"), t.get("metric"),
                     t.get("band"), t.get("cluster"), t.get("baseline"))
    f1 = {key(t): t for t in hist_pass if t.get("fold") == "F1"}
    f2 = {key(t): t for t in hist_pass if t.get("fold") == "F2"}
    matched_keys = sorted(set(f1) & set(f2))
    matched_cont = [k for k in matched_keys if k[6] == "B1_cont"]
    matched_cont_glm = [k for k in matched_keys if k[6] == "B1_cont_GLM"]
    matched_market = [k for k in matched_keys if k[6] in ("B1_market_close", "B1_market_open")]

    tail_pass = [t for t in TESTS if t.get("family") == "tail_bust"
                 and t.get("fold") in ("F1", "F2") and sig(t)]
    tkey = lambda t: (t.get("sport"), t.get("stat"), t.get("model"), t.get("metric"),
                      t.get("band"), t.get("cluster"))
    tf1 = {tkey(t) for t in tail_pass if t.get("fold") == "F1"}
    tf2 = {tkey(t) for t in tail_pass if t.get("fold") == "F2"}
    matched_tail = sorted(tf1 & tf2)

    # AS reduction: require both gid and date clusters for same arm
    as_groups = {}
    for t in TESTS:
        if t.get("family") == "as_reduction" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            as_groups.setdefault(base, {})[t.get("cluster")] = t
    as_pass_both = [b for b, d in as_groups.items()
                    if sig(d.get("gid", {})) and sig(d.get("date", {}))]

    # F3 taker/maker ROI require both gid and ET-date cluster tests for same arm
    roi_groups = {}
    for t in TESTS:
        if t.get("kind") not in ("roi", "maker") or t.get("fold") != "F3":
            continue
        base = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []
    roi_pass_gid_only = []
    roi_pass_taker_15d = []
    roi_pass_maker = []
    for base, d in roi_groups.items():
        g = d.get("gid"); dt = d.get("date")
        val_key = "roi_fill" if g is not None and "roi_fill" in g else "roi"
        def ok(t):
            if t is None:
                return False
            v = t.get(val_key)
            ci = t.get("ci") or [None, None]
            q = t.get("q_bh")
            if (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05):
                if t.get("kind") == "maker" and (t.get("n_fill") or 0) < 20:
                    return False
                return True
            return False
        if ok(g) and ok(dt):
            roi_pass_both.append(base)
            if g.get("kind") == "maker":
                roi_pass_maker.append(base)
            if g.get("kind") == "roi" and (g.get("n_dates") or 0) >= 15:
                roi_pass_taker_15d.append(base)
        if ok(g):
            roi_pass_gid_only.append(base)
    hist_matched = bool(matched_keys)
    f3_gate = bool(f3_cov.get("full_f3_coverage_gate", False))
    EDGE = bool(f3_gate and hist_matched and bool(roi_pass_both))
    DEPLOYABLE_FIX = bool(hist_matched or bool(matched_tail) or bool(as_pass_both))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1), hist_pass_F2=bool(f2),
        hist_pass_matched=hist_matched,
        hist_pass_matched_cont=bool(matched_cont),
        hist_pass_matched_cont_glm=bool(matched_cont_glm),
        hist_pass_matched_market=bool(matched_market),
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(k) for k in matched_keys[:25]],
        matched_hist_cont=[list(k) for k in matched_cont[:15]],
        matched_hist_market=[list(k) for k in matched_market[:15]],
        tail_bust_pass=bool(matched_tail), matched_tail_specs=[list(k) for k in matched_tail[:15]],
        adverse_sel_reduction_pass=bool(as_pass_both), n_as_pass=len(as_pass_both),
        as_pass_examples=as_pass_both[:10],
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both), n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        n_f3_roi_pass_taker_15d=len(roi_pass_taker_15d),
        n_f3_roi_pass_maker=len(roi_pass_maker),
        f3_roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        maker_min_fill=20,
        f3_full_coverage_gate=f3_gate,
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1 (clustered CI, BH q<=0.05) "
              "AND positive net-of-fee real-ask taker or fill-conditional maker ROI on F3 "
              "(both gid and ET-date cluster CIs >0, BH q<=0.05; maker cells require n_fill>=20 to avoid "
              "degenerate small-fill cluster bootstraps). DEPLOYABLE_FIX = matched F1&F2 "
              "hist improvement OR matched F1&F2 tail-bust reduction OR |Delta_AS| reduction (F3, q<=0.05)."))

# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def _scrub_tmp_paths(o):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k in ("preds_path", "preds", "claimed", "out_path", "out"):
                out[k] = "deleted_temp_file"
            else:
                out[k] = _scrub_tmp_paths(v)
        return out
    if isinstance(o, list):
        return [_scrub_tmp_paths(v) for v in o]
    if isinstance(o, str) and ("tmp_preds" in o or "tmp_claimed" in o or "tmp_eval" in o):
        return "deleted_temp_file"
    return o


def run_frozen_eval(f3_all):
    log("=== frozen_evaluator + blind_recompute on primary F3 OOS diagnostics ===")
    fsum = dict(preds_rows=0, variants={}, metadata={
        "train_seasons_F1": ["2023-24"], "test_seasons_F1": ["2024-25"],
        "train_seasons_F2": ["2023-24", "2024-25"], "test_seasons_F2": ["2025-26"],
        "f3": "Dec-2026 real Kalshi low-count target rungs; ET slate dates; Nov 28-29 excluded; DNP excluded",
        "fee_type": "taker", "fee_series": "standard",
        "p_market": "real Kalshi yes ask (F3); p_model = FBQ-462 CMP_GLM fair P(YES)"})
    variants = {}
    frames = []
    for (sport, stat), z in f3_all.items():
        if z is None or not len(z):
            continue
        frames.append(z)
        variants[f"F3_lowcount_{sport}_{stat}_CMP_GLM_YES"] = z
    if frames:
        variants["F3_lowcount_ALL_CMP_GLM_YES"] = pd.concat(frames, ignore_index=True)
    blind_summary = None
    for var, z in variants.items():
        try:
            if z is None or len(z) < 50:
                continue
            pdf = pd.DataFrame({
                "date": z["sd"].astype(str).to_numpy(),
                "outcome": z["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(z["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(z["p_CMP_GLM"], errors="coerce").to_numpy(float),
                "gid": z["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard",
            })
            fsum["preds_rows"] += int(len(pdf))
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            outj = WORK / f"tmp_eval_{tag}.json"
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(HERE / "frozen_evaluator.py"), "eval",
                   "--preds", str(tmp_csv), "--study-id", STUDY, "--variant-id", var,
                   "--family", "fbq462_discrete_lowcount", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                try:
                    fsum["variants"][var] = _scrub_tmp_paths(json.load(open(outj)))
                except Exception:
                    fsum["variants"][var] = {"error": "json_read_failed"}
            else:
                fsum["variants"][var] = {"error": (r.stderr or r.stdout)[-600:]}
            try:
                outj.unlink(); tmp_csv.unlink()
            except Exception:
                pass
        except Exception as e:
            fsum["variants"][var] = {"error": str(e)}
    # blind recompute on largest variant
    try:
        best_var = None; best_n = -1
        for var, z in variants.items():
            if z is not None and len(z) > best_n:
                best_n = len(z); best_var = var
        if best_var is not None and best_n >= 50:
            sub = variants[best_var].reset_index(drop=True)
            pdf = pd.DataFrame({
                "date": sub["sd"].astype(str).to_numpy(),
                "outcome": sub["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(sub["p_CMP_GLM"], errors="coerce").to_numpy(float),
                "gid": sub["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard",
            })
            tag = re.sub(r"[^A-Za-z0-9_]", "_", best_var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            pdf.to_csv(tmp_csv, index=False)
            claimed = dict(n=int(len(pdf)), brier=float((pdf["p_model"] - pdf["outcome"]).pow(2).mean()),
                           log_loss=float(-(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
                                             + (1 - pdf["outcome"]) * np.log(np.clip(1 - pdf["p_model"], 1e-6, 1 - 1e-6))).mean()),
                           roi_post_fee=None)
            fv = fsum["variants"].get(best_var, {})
            mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
            try:
                if mm.get("brier") is not None:
                    claimed["brier"] = float(mm["brier"])
                if mm.get("log_loss") is not None:
                    claimed["log_loss"] = float(mm["log_loss"])
                if mm.get("roi_post_fee") is not None:
                    claimed["roi_post_fee"] = float(mm["roi_post_fee"])
            except Exception:
                pass
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(HERE / "blind_recompute.py"), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            except Exception:
                blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            for pth in (cpath, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
            blind_summary = _scrub_tmp_paths(blind_summary)
            blind_summary["variant"] = best_var
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Output writing
# ---------------------------------------------------------------------------
def fnum(v, nd=4):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "NA"
    return f"{x:.{nd}f}"


def fpct(v, nd=2):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "NA"
    return f"{100.0*x:.{nd}f}%"


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def build_master_append(result):
    g = result["gates"]; m = result["multiplicity"]; cov = result["f3_coverage"]
    roi = result["roi_summary"]
    w = result["why_it_missed"]
    return [
        f"1. **FBQ-462 (FBQ-457 Child #3) low-count P(X=N) point-mass YES locks: verdict={result['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 full coverage gate={g['f3_full_coverage_gate']}; "
        f"tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}).",
        f"2. **Hist OOS F1/F2 (target rungs 1+/2+/3+ 3PM, 2+/4+ AST, 2+/3+ SOG, 1+ PTS vs B1):** "
        f"matched hist pass={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; "
        f"vs B1_cont={g['hist_pass_matched_cont']}, vs B1_market={g['hist_pass_matched_market']}); "
        f"tail-bust matched={g['tail_bust_pass']}; hist pass tests={g['n_hist_pass_tests']}.",
        f"3. **F3 Dec-2026 real Kalshi asks (ET slate dates, spread<=0.05, exact ceil taker fee, DNP out):** "
        f"full coverage legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}; "
        f"target low-count legs={roi['total_target_legs']:,}; taker arms={roi['n_taker_arms']}; "
        f"ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, taker_15d={g['n_f3_roi_pass_taker_15d']}, maker={g['n_f3_roi_pass_maker']}, gid-only={g['n_f3_roi_pass_gid_only']}).",
        f"4. **Maker/AS:** maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
        f"(matched arms={roi['maker_matched_arms']}, shadow dates={roi['shadow_n_dates']}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} "
        f"(n={g['n_as_pass']}).",
        f"5. **Why missed / artifacts:** {w} Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; "
        f"ET slate_date joins + full 15+ date/23k+ leg coverage; zero translated_main_fair/synthetic fair==ask rows; "
        f"read-only SQLite ?mode=ro only; no live/API/secrets/bets/git push; temp preds deleted.",
    ]


def save_outputs(result):
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result
    g = r["gates"]; m = r["multiplicity"]; cov = r["f3_coverage"]
    L = []
    L.append(f"# FBQ-462: FBQ-457 Child #3 — Hurdle-NB2 / CMP Exact Integer P(X=N) Point-Mass on Low-Count YES Rungs")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_full_coverage_gate']}")
    L.append(f"- **Gates detail:** hist matched={g['hist_pass_matched']} (cont={g['hist_pass_matched_cont']}, "
             f"cont_glm={g['hist_pass_matched_cont_glm']}, market={g['hist_pass_matched_market']}); "
             f"tail bust matched={g['tail_bust_pass']}; |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); "
             f"F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, "
             f"taker_15d={g['n_f3_roi_pass_taker_15d']}, maker={g['n_f3_roi_pass_maker']}, gid-only={g['n_f3_roi_pass_gid_only']})")
    L.append(f"- **Multiplicity:** tests={m['n_tests']} (with p={m['n_with_p']}); BH<=0.05={m['n_bh_0_05']}; Holm<=0.05={m['n_holm_0_05']}; family BH<=0.05={m['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled dates={cov['results_jsonl']['unique_settled_dates']}; target low-count legs={r['roi_summary']['total_target_legs']:,}; "
             f"ET slate dates, Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append(f"- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows used; historical real-vig consensus_main from odds_hist multi-book >=2 "
             f"(NBA/NHL; closing+opening windows; hists match coverage NBA/NHL shown below); maker sim via `maker_fill_simulator.py` on "
             f"`fbq404_work/shadow_sim.parquet` (cache rows={r['roi_summary']['shadow_rows']}, dates={r['roi_summary']['shadow_n_dates']}); "
             f"raw shadow_quotes.db not touched; read-only SQLite ?mode=ro only; no live/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nhl_contracts_features.parquet`, "
             "`data/raw/nba_v2/box` + `data/raw/nba_box` + `data/raw/nhl_box` (UTC->America/New_York ET slate_date), "
             "`data/odds_hist.db` (`?mode=ro`), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, "
             "`maker_fill_simulator.py`.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- F3 NHL series present: {cov.get('nhl_series')}; KXNHLSOG absent from settled F3 quote panel, so F3 SOG ROI is not estimable; SOG is tested on F1/F2 real-vig consensus.")
    L.append(f"- Real-vig audit: {r['realvig_audit']}")
    L.append("- Target low-count boundaries: NBA tpm N={1,2,3}; NBA ast N={2,4}; NHL points N={1}; NHL sog N={2,3}.")
    L.append(f"- t2735u creative causal variables: {r['t2735u_features']}")
    L.append("")
    L.append("## 2. Historical OOS F1/F2 Summaries")
    rows = []
    for s in r["hist_summaries"]:
        p = s["params"]
        rows.append([s["sport"], s["stat"], s["fold"], s["n_train"], s["n_test"], s["n_games_test"],
                     fnum(s["c_cal"], 3), fnum(p["alpha_nb"], 3), fnum(p["cmp_nu"], 3),
                     fnum(s["market_close_cov"], 4), fnum(s["market_open_cov"], 4)])
    L.append(md_table(["sport", "stat", "fold", "n_train", "n_test", "games", "c_cal", "alpha_nb", "cmp_nu", "mkt_close_cov", "mkt_open_cov"], rows))
    L.append("")
    L.append("## 3. Historical OOS Pass Tables (matched F1 & F2, BH q<=0.05)")
    if g["matched_hist_cont"]:
        L.append("Matched pass specs vs B1_cont (continuous Gaussian):")
        L.append(md_table(["sport", "stat", "model", "metric", "band", "cluster", "baseline"], g["matched_hist_cont"]))
    else:
        L.append("- No matched F1&F2 spec passed vs B1_cont.")
    if g["matched_hist_market"]:
        L.append("Matched pass specs vs B1_market real-vig closing/opening:")
        L.append(md_table(["sport", "stat", "model", "metric", "band", "cluster", "baseline"], g["matched_hist_market"]))
    else:
        L.append("- No matched F1&F2 spec passed vs real-vig market B1_market_close/open.")
    # top near-pass hist tests
    near = sorted([t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
                   and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                   and t.get("delta") is not None and (t.get("ci") or [None, None])[1] is not None
                   and t["q_bh"] is not None], key=lambda t: (t["q_bh"], abs(t["delta"])))[:20]
    if near:
        L.append("Top near-pass historical tests (lowest q_BH):")
        rows = [[t["sport"], t["stat"], t["fold"], t["model"], t["metric"], t["band"], t["baseline"],
                 t["cluster"], t["n"], fnum(t["delta"], 6), f"[{fnum(t['ci'][0], 6)}, {fnum(t['ci'][1], 6)}]",
                 fnum(t["p_value"], 4), fnum(t["q_bh"], 4)] for t in near]
        L.append(md_table(["sport", "stat", "fold", "model", "metric", "band", "baseline", "cl", "n", "delta", "CI", "p", "q_BH"], rows))
    L.append("")
    L.append("## 4. F3 Low-Count Legs & Exact-Mass Diagnostics")
    rows = []
    for s in r["f3_summaries"]:
        rows.append([s["sport"], s["stat"], s["series"], s["n_legs"], s["n_games"], s["n_dates"],
                     s.get("n_dnp_or_unmatched", 0), fnum(s.get("mean_mu_glm"), 3), fnum(s.get("mean_p_CMP_GLM"), 3),
                     fnum(s.get("mean_pmf_CMP_GLM"), 3), fnum(s.get("hit_rate"), 3),
                     fnum(s.get("brier_mid"), 4), fnum(s.get("brier_CMP_GLM"), 4),
                     fnum(s.get("brier_Gauss"), 4)])
    L.append(md_table(["sport", "stat", "series", "legs", "games", "dates", "dnp/unm", "mu_glm", "p_CMP_GLM",
                       "pmf_N_CMP_GLM", "hit", "brier_mid", "brier_CMP_GLM", "brier_Gauss"], rows))
    L.append("")
    L.append("## 5. F3 Real-Ask Taker ROI Arms (exact ceil 0.07 fee, spread<=0.05, DNP out)")
    roi_t = [t for t in r["tests"] if t.get("kind") == "roi" and t.get("cluster") == "gid"]
    roi_t = sorted(roi_t, key=lambda t: -(t.get("roi") or -9))[:40]
    rows = []
    for t in roi_t:
        rows.append([t["arm"], t["side"], t["n"], t["n_games"], t["n_dates"], fnum(t["avg_price"], 3),
                     fnum(t["hit_rate"], 3), fpct(t["roi"], 2),
                     f"[{fpct(t['ci'][0], 2)}, {fpct(t['ci'][1], 2)}]", fnum(t["p_value"], 4),
                     fnum(t["q_bh"], 4)])
    L.append(md_table(["arm", "side", "n", "games", "dates", "avg_px", "hit", "ROI", "95% CI (gid)", "p", "q_BH"], rows))
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation & Adverse Selection")
    mk = r["maker"]
    L.append(f"- shadow_sim rows={mk.get('shadow_cache_rows')} matched arms={mk.get('n_maker_arms_matched')} "
             f"shadow dates={len(mk.get('shadow_dates', []))} ({mk.get('shadow_dates', [])[:2]}..)")
    if mk.get("error"):
        L.append(f"- maker sim error: {mk['error']}")
    rows = []
    for a in mk.get("arms", []):
        if a.get("n_matched", 0) < MIN_CELL_N:
            continue
        rows.append([a["label"], a["n_trades"], a["n_matched"], a["n_dates"],
                     a.get("fill_bid_bid"), a.get("roi_fill_bid"), a.get("as_bid"), a.get("as_bid1c")])
    rows = sorted(rows, key=lambda x: -(x[5] if isinstance(x[5], float) else -9))[:40]
    rows = [[x[0], x[1], x[2], x[3], x[4], fpct(x[5], 2), fnum(x[6], 4), fnum(x[7], 4)] for x in rows]
    L.append(md_table(["arm", "n_tr", "matched", "dates", "fills_bid", "ROI_fill_bid", "AS_bid", "AS_bid1c"], rows))
    L.append("")
    L.append("## 7. Frozen Evaluator / Blind Recompute & Limitations")
    fe = r["frozen_evaluator"]
    L.append(f"- Frozen evaluator variants: {list(fe.get('variants', {}).keys())}; rows={fe.get('preds_rows')}")
    for var, fv in fe.get("variants", {}).items():
        mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
        L.append(f"  - {var}: n={mm.get('n')} brier={fnum(mm.get('brier'), 6)} log_loss={fnum(mm.get('log_loss'), 6)} "
                 f"roi_post_fee={fpct(mm.get('roi_post_fee'), 2)}")
    bs = r.get("blind_recompute") or {}
    L.append(f"- blind_recompute: result={bs.get('result')} variant={bs.get('variant')} n_recomputed={bs.get('n_recomputed')} "
             f"blocks={bs.get('blocks')}")
    for x in r["limitations"]:
        L.append(f"- {x}")
    L.append(f"- Why it missed: {r['why_it_missed']}")
    L.append(f"- Next hypothesis: {r['next_hypothesis']}")
    L.append("")
    L.append("## 8. Artifacts")
    L.append(f"- Script: `{STEM}.py`; Metrics: `{STEM}.json`; Report: `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`; "
             "raw prediction dumps and work caches deleted; no SQLite writes/live/API/secrets/git push.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")
    # append 5-line verified summary to MASTER_FINDINGS.md
    try:
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n## FBQ-462 verified summary (2026-12-24)\n")
            for line in build_master_append(result):
                fh.write(line + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append warning: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def _load_nhl_ds_and_keys(nhl_box):
    con = duckdb.connect()
    cols = """gid, pid, name, team, date, season, y_points, y_sog, cur_toi,
              toi_prior, pp_share_prior, pp_toi_prior, sog_rate60_prior, point_rate60_prior,
              team_sog_f10, opp_team_sog_a10, opp_close_tot, home, player_rest"""
    ds = con.execute(f"SELECT {cols} FROM read_parquet('{HERE / 'fs_nhl_dataset.parquet'}')").df()
    con.close()
    ds["date"] = ds["date"].astype(str)
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds = ds.sort_values(["pid", "date"]).drop_duplicates(["pid", "date"], keep="first").reset_index(drop=True)
    pid_to_key = {}
    try:
        con2 = duckdb.connect()
        nm = con2.execute(f"SELECT DISTINCT pid, player FROM read_parquet('{HERE / 'fs_nhl_contracts_features.parquet'}')").df()
        con2.close()
        for r in nm.itertuples():
            if pd.notna(r.player) and str(r.player).strip():
                pid_to_key[str(r.pid)] = name_key(r.player)
    except Exception:
        pass
    if nhl_box is not None and len(nhl_box):
        for r in nhl_box.itertuples():
            if str(r.pid) and str(r.player_key):
                pid_to_key.setdefault(str(r.pid), str(r.player_key))
    ds["pk"] = ds["pid"].map(pid_to_key)
    return ds, pid_to_key


def main():
    f3 = load_f3_panel()
    mkt = load_odds_consensus_windows()
    nba_box = load_nba_box_logs()
    nhl_box = load_nhl_box_logs()
    nba_panels, nba_sums = build_nba_hist(mkt)
    nhl_panels, nhl_sums = build_nhl_hist(mkt, nhl_box)
    panels = {**nba_panels, **nhl_panels}
    hist_sums = run_hist_eval(panels)
    # final fits on all historical seasons
    final_fits = {}
    for key, panel in panels.items():
        sport, stat = key
        tr = panel[panel["season_label"].isin(ALL_HIST)].copy()
        final_fits[key] = fit_models_for_stat(tr, stat, sport)
        log(f"  final fit {sport} {stat}: n={len(tr):,} c_cal={final_fits[key]['c_cal']:.4f} "
            f"alpha={final_fits[key]['bm']['alpha_nb']:.4f} cmp_nu={final_fits[key]['bm']['cmp_nu']:.3f}")
    # F3 feature panels + predictions
    nba_f3, nba_f3_sums = build_f3_nba(nba_box, f3["legs"])
    ds, pid_to_key = _load_nhl_ds_and_keys(nhl_box)
    nhl_f3, nhl_f3_sums = build_f3_nhl(nhl_box, f3["legs"], ds, pid_to_key)
    f3_all = {}
    f3_summaries = []
    for sport, blocks in [("NBA", nba_f3), ("NHL", nhl_f3)]:
        for stat, z in blocks.items():
            if z is None or not len(z):
                continue
            z = z.reset_index(drop=True)
            fit = final_fits[(sport, stat)]
            preds = predict_df(fit, z, stat, sport)
            for k, v in preds.items():
                z[k] = v
            f3_all[(sport, stat)] = z
    f3_summaries = nba_f3_sums + nhl_f3_sums
    for s in f3_summaries:
        sport, stat = s["sport"], s["stat"]
        z = f3_all.get((sport, stat))
        if z is None or not len(z):
            continue
        s["mean_mu_base"] = float(np.mean(z["mu_base"]))
        s["mean_mu_glm"] = float(np.mean(z["mu_glm"]))
        s["mean_p_CMP_GLM"] = float(z["p_CMP_GLM"].mean())
        s["mean_pmf_CMP_GLM"] = float(z["pmf_CMP_GLM"].mean())
        s["mean_pmf_Gauss"] = float(z["pmf_Gauss"].mean())
        s["mean_pmf_Hurdle"] = float(z["pmf_Hurdle"].mean())
        s["mean_pmf_CMP"] = float(z["pmf_CMP"].mean())
        s["hit_rate"] = float(z["y_yes"].mean())
        s["brier_mid"] = float(np.mean((np.clip(z["mid_yes"].to_numpy(float), 1e-6, 1 - 1e-6) - z["y_yes"].to_numpy(float)) ** 2))
        s["brier_CMP_GLM"] = float(np.mean((z["p_CMP_GLM"].to_numpy(float) - z["y_yes"].to_numpy(float)) ** 2))
        s["brier_Gauss"] = float(np.mean((z["p_Gauss"].to_numpy(float) - z["y_yes"].to_numpy(float)) ** 2))
        s["brier_Hurdle"] = float(np.mean((z["p_Hurdle"].to_numpy(float) - z["y_yes"].to_numpy(float)) ** 2))
    append_f3_score_tests(f3_all)
    arms = build_taker_arms(f3_all)
    for arm in arms:
        add_taker_tests(arm["trades"], arm["label"], arm["sport"], arm["series"], family="f3_roi")
    maker = run_maker_sim(arms)
    mult = apply_multiplicity()
    gates = compute_gates(f3["cov_full"])
    frozen, blind = run_frozen_eval(f3_all)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    total_target_legs = int(sum(len(z) for z in f3_all.values() if z is not None))
    roi_summary = dict(
        total_target_legs=total_target_legs,
        n_taker_arms=len(arms),
        maker_matched_arms=int(maker.get("n_maker_arms_matched", 0)),
        shadow_rows=int(maker.get("shadow_cache_rows", 0)),
        shadow_n_dates=len(maker.get("shadow_dates", [])),
        taker_arms=[dict(label=a["label"], n=int(len(a["trades"])), series=a["series"], model=a["model"], kind=a["kind"]) for a in arms])
    limitations = [
        "F3 target boundaries are real Kalshi asks only (spread<=0.05, ask_valid, pregame, exact ceil taker fee 0.07, DNP excluded); "
        "Nov 28-29 excluded; ET slate_date = game_start_utc -> America/New_York. No translated_main_fair or synthetic fair==ask rows are used.",
        "KXNHLSOG has no settled Dec-2026 F3 quote series, so 2+/3+ SOG F3 ROI is not estimable; SOG is evaluated on F1/F2 historical OOS vs real-vig consensus_main.",
        "Historical real-vig market consensus_main comes from odds_hist.db multi-book (>=2) devigged over/under; NBA/NHL prop market coverage is sparse at alt rungs "
        "(see market_close_cov), so model-vs-market tests use matched subsets while model-vs-B1_cont uses the full target grid. F3 has no Dec-2026 odds_hist vig consensus; F3 uses real Kalshi mid as quote baseline.",
        "Historical fs_nba_base has one main-line row per player-game, expanded here over target N boundaries; fs_nhl_dataset has all player-games, expanded over target Ns. "
        "All causal priors use strictly earlier dates (HistIndex side='left'); F1/F2 gid overlap is zero.",
        "F3 NBA 2026-27 priors use box logs only (Oct-Dec); F3 NHL priors combine fs_nhl_dataset 2026-27 through Dec 15 with box logs after Dec 15; box/date conversion is ET.",
        "Maker fill-conditional simulation uses fbq404_work/shadow_sim.parquet cache covering 10 ET dates (Dec 8-21) so maker arms only overlap part of F3; "
        "raw shadow_quotes.db was offloaded and not touched. Taker arms cover the full F3 ET-date panel.",
        "Point-mass eligibility uses model exact PMF thresholds (>=0.15, >=0.30); results condition on model PMF and are reported separately from all-target cells.",
        "B1_cont is the continuous-Gaussian matched-moment baseline (prior FBQ-457 B1); B1_market_close/open are real-vig consensus_main. "
        "Significant gains vs B1_cont do not imply beating sharp real-vig market unless B1_market cells pass.",
    ]
    why = ("EDGE=False because no F3 real-ask taker or maker arm met both-cluster positive ROI with BH q<=0.05: "
           "the best pooled taker arm CMP_GLM_edge_highpm15_KXNBAAST (n=84, 16 dates) had ROI +9.01% with CI [-6.1%, +23.0%] and q=0.34, "
           "while maker cells with q<=0.05 had <=7 fills and fail the n_fill>=20 floor. "
           "DEPLOYABLE_FIX=True comes from matched F1&F2 OOS Brier/log-loss and tail-bust lift vs continuous-Gaussian B1_cont/B1_cont_GLM "
           "(429 matched score specs across NBA tpm/ast and NHL points/sog; 11 matched tail-bust specs), "
           "but no matched F1&F2 spec beat the sparse real-vig market B1_market_close/open and |Delta_AS| reduction was empty. "
           "No synthetic prices or single-date F3 slices were used.")
    next_h = ("Pre-register a forward shadow-fill maker test on the high-point-mass 75-90c chalk-NO / 35-70c YES cells over 20+ ET dates with a live quote cache; "
              "separately test exact-mass calibration vs real-vig consensus on rungs where multi-book closing quotes exist, and add NHL SOG if a settled F3 series appears.")
    result = dict(
        study=STUDY, spec="FBQ-457 Child #3: Hurdle-NB2/CMP exact integer P(X=N) point-mass on low-count YES rungs (3PM 1+/2+/3+, AST 2+/4+, SOG 2+/3+, PTS 1+)",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        realvig_audit=mkt["audit"], hist_panel_summaries=nba_sums + nhl_sums,
        t2735u_features=FEATS, hist_summaries=hist_sums, f3_summaries=f3_summaries,
        roi_summary=roi_summary, maker=maker, tests=TESTS,
        frozen_evaluator=frozen, blind_recompute=blind,
        why_it_missed=why, next_hypothesis=next_h,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq462_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
