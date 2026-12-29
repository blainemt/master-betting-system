#!/usr/bin/env python3
"""FBQ-839: Child of FBQ-833: compound batters-faced x per-BF strikeout
distribution (NB / beta-binomial mixture) vs Kalshi ladder tail shape, and
whether the market misprices K-count dispersion at the tails.

Research only. Read-only derived parquets; no bets/orders/API calls; no
secrets; no live wiring; no git commit/push. All new files stay in
research/freebuff_runs/. Intermediate dumps are deleted at the end.

Models (all fit on prior seasons for the fixed outcome splits F1/F2/F3):
  - Poisson (log-link mean model, offset = log expected BF)
  - NB2 (negative binomial, mean model + alpha)
  - CMP (Conway-Maxwell-Poisson, over/under-dispersion nu)
  - Compound: BF ~ 2-component normal mixture (normal outing vs early hook),
    K | BF ~ beta-binomial with empirical-Bayes shrunk pitcher k_rate and
    intra-batter correlation rho.
Scored on full K count (RPS, log-score, PIT) and high rungs (Brier).
2026 ladder: expanding monthly walk-forward inside 2026 (fit through month m,
score month m+1, Mar-May burn-in), strict real-ask spread <= 0.05, exact
ceil taker fee, price-matched placebo cells, ET-date + game clustered
bootstrap, BH/Holm across every cell tested.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import gammaln, logsumexp

T0 = time.time()
STUDY = "FBQ-839"
STEM = "fbq839_prob_mlb_k_compound_bf_binomial_dispersion_vs_ladder"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "fbq839_work"
W529 = HERE / "fbq529_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
FBQ833 = HERE / "fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.py"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
ODDS_HIST = ROOT / "data/odds_hist.db"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"

ET = ZoneInfo("America/New_York")
SEED = 8392026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
KMAX = 40
MIN_CELL_N = 50
MIN_DATES = 15
SCORED_MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09"]
BURN_MONTHS = ["2026-03", "2026-04", "2026-05"]

TESTS = []
SWEEPS = []
LOG_LINES = []

K_BASE = [
    "p_k_pa_prev", "p_k_pa_s", "p_k_pa_l5", "p_whiff_prev", "p_whiff_s", "p_whiff_l5",
    "p_xwoba_s", "p_xwoba_l5", "p_hard_s", "p_hard_l5", "p_barrel_s", "p_barrel_l5",
    "p_velo_prev", "p_velo_l5", "p_stuff_proxy",
    "opp_team_k_vs_hand_prior", "opp_team_whiff_vs_hand_prior", "park_k_pa_prior",
    "home_flag", "wx_temp_f", "day_game", "dome", "p_bf_expected", "p_rest_days",
]


def log(msg):
    line = f"[{time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def nrm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace(".", "").replace("'", "")
    return re.sub(r"[^a-z ]", "", s).strip()


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.integer, int)) and not isinstance(o, bool):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def kalshi_fee(price, rate_=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate_ * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        idx = order[rank]
        val = p[idx] * n / (rank + 1)
        prev = min(prev, val)
        q[idx] = min(prev, 1.0)
    return q


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank in range(n):
        idx = order[rank]
        val = p[idx] * (n - rank)
        prev = max(prev, val)
        q[idx] = min(prev, 1.0)
    return q


# ---------------------------------------------------------------------------
# SCALER + MODEL FITS
# ---------------------------------------------------------------------------
def prep_scaler(X):
    X = np.asarray(X, dtype=float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(X), X, med)
    lo = np.quantile(Xi, 0.005, axis=0)
    hi = np.quantile(Xi, 0.995, axis=0)
    hi = np.where(hi > lo, hi, lo + 1e-6)
    Xi = np.clip(Xi, lo, hi)
    mu = Xi.mean(axis=0)
    sd = Xi.std(axis=0)
    floor = np.maximum(1e-4, 0.02 * np.maximum(np.abs(mu), 0.05))
    sd = np.where(sd > floor, sd, floor)
    return {"med": med, "mu": mu, "sd": sd, "lo": lo, "hi": hi}


def apply_scaler(X, sc):
    X = np.asarray(X, dtype=float)
    Xi = np.where(np.isfinite(X), X, sc["med"])
    Xi = np.clip(Xi, sc["lo"], sc["hi"])
    return np.clip((Xi - sc["mu"]) / sc["sd"], -3.0, 3.0)


def _prep_xy(df, cols, off_col):
    X = df[cols].to_numpy(dtype=float)
    y = df["y_k"].to_numpy(dtype=float)
    off = np.log(np.clip(df[off_col].to_numpy(dtype=float), 8.0, 36.0))
    sc = prep_scaler(X)
    return apply_scaler(X, sc), y, off, sc


def fit_poisson(X, y, off, lam=2.0):
    X = np.asarray(X, float); y = np.asarray(y, float); off = np.asarray(off, float)
    n, p = X.shape
    a0 = math.log(max(y.mean() / max(np.exp(off).mean(), 1e-6), 1e-4))
    th0 = np.concatenate([[a0], np.zeros(p)])

    def nll_jac(th):
        a, b = th[0], th[1:]
        eta = np.clip(off + a + X @ b, -8.0, 4.0)
        mu = np.exp(eta)
        nll = float(np.sum(mu - y * eta)) + 0.5 * lam * float(b @ b)
        d = mu - y
        return nll, np.concatenate([[d.sum()], X.T @ d + lam * b])

    res = minimize(nll_jac, th0, jac=True, method="L-BFGS-B",
                   options={"maxiter": 600, "ftol": 1e-9, "gtol": 1e-5})
    th = res.x
    return {"a": float(th[0]), "b": th[1:].copy(), "success": bool(res.success),
            "nll": float(res.fun)}


def fit_nb2(X, y, off, lam=2.0, maxiter=800):
    from scipy.special import digamma
    X = np.asarray(X, float); y = np.asarray(y, float); off = np.asarray(off, float)
    n, p = X.shape
    a0 = math.log(max(y.mean() / max(np.exp(off).mean(), 1e-6), 1e-4))
    th0 = np.concatenate([[a0], np.zeros(p), [math.log(0.15)]])

    def nll_jac(th):
        a, b, la = th[0], th[1:-1], th[-1]
        lac = float(np.clip(la, -8.0, 2.0))
        alpha = math.exp(lac)
        r = 1.0 / alpha
        eta = np.clip(off + a + X @ b, -8.0, 4.0)
        mu = np.exp(eta)
        ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
              + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))
        nll = -float(ll.sum()) + 0.5 * lam * float(b @ b)
        d_eta = -(y - mu) / (1.0 + alpha * mu)
        g_b = X.T @ d_eta + lam * b
        g_a = float(d_eta.sum())
        dig = digamma(y + r) - digamma(r)
        g_la = float(np.sum(r * (dig + np.log(r / (r + mu)))
                            - (y - mu) / (1.0 + alpha * mu)))
        if la != lac:
            g_la = 0.0
        return nll, np.concatenate([[g_a], g_b, [g_la]])

    bounds = [(None, None)] + [(None, None)] * p + [(-8.0, 2.0)]
    res = minimize(nll_jac, th0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-5})
    th = res.x
    alpha = float(math.exp(np.clip(th[-1], -8.0, 2.0)))
    return {"a": float(th[0]), "b": th[1:-1].copy(), "alpha": alpha,
            "success": bool(res.success), "nll": float(res.fun)}


_KGRID = np.arange(0, KMAX + 1, dtype=float)
_LGK = gammaln(_KGRID + 1.0)


def fit_cmp(X, y, off, lam=2.0, maxiter=600):
    X = np.asarray(X, float); y = np.asarray(y, float); off = np.asarray(off, float)
    n, p = X.shape
    a0 = math.log(max(y.mean() / max(np.exp(off).mean(), 1e-6), 1e-4))
    th0 = np.concatenate([[a0], np.zeros(p), [0.0]])
    K = _KGRID[None, :]
    lgk = _LGK[None, :]
    yi = np.clip(y.astype(int), 0, KMAX)

    def nll_jac(th):
        a, b, lnu = th[0], th[1:-1], th[-1]
        lnuc = float(np.clip(lnu, -2.5, 2.5))
        nu = math.exp(lnuc)
        eta = np.clip(off + a + X @ b, -8.0, 4.0)
        lw = eta[:, None] * K - nu * lgk
        lZ = logsumexp(lw, axis=1)
        logpy = lw[np.arange(n), yi] - lZ
        nll = -float(logpy.sum()) + 0.5 * lam * float(b @ b)
        P = np.exp(lw - lZ[:, None])
        Ek = P @ _KGRID
        Elg = P @ _LGK
        d_eta = Ek - y
        g_a = float(d_eta.sum())
        g_b = X.T @ d_eta + lam * b
        g_lnu = float(nu * np.sum(_LGK[yi] - Elg))
        if lnu != lnuc:
            g_lnu = 0.0
        return nll, np.concatenate([[g_a], g_b, [g_lnu]])

    bounds = [(None, None)] + [(None, None)] * p + [(-2.5, 2.5)]
    res = minimize(nll_jac, th0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-5})
    th = res.x
    lnu = float(np.clip(th[-1], -2.5, 2.5))
    return {"a": float(th[0]), "b": th[1:-1].copy(), "lnu": lnu,
            "nu": float(math.exp(lnu)), "success": bool(res.success),
            "nll": float(res.fun)}


def _bb_logpmf(k, nn, a, b):
    """Beta-binomial log pmf, vectorized; k, nn, a, b broadcast."""
    k, nn, a, b = np.broadcast_arrays(np.asarray(k, float), np.asarray(nn, float),
                                      np.asarray(a, float), np.asarray(b, float))
    out = np.full(k.shape, -np.inf)
    valid = (k >= 0) & (k <= nn)
    kv = k[valid]; nv = nn[valid]; av = a[valid]; bv = b[valid]
    out[valid] = (gammaln(kv + av) + gammaln(nv - kv + bv) - gammaln(nv + av + bv)
                  - (gammaln(av) + gammaln(bv) - gammaln(av + bv))
                  + gammaln(nv + 1.0) - gammaln(kv + 1.0) - gammaln(nv - kv + 1.0))
    return out


def fit_bf_mixture(bf):
    bf = np.asarray(bf, float)
    bf = bf[np.isfinite(bf)]
    means = np.array([float(np.percentile(bf, 35)), float(np.percentile(bf, 75))])
    sds = np.array([5.0, 4.0])
    ws = np.array([0.40, 0.60])
    for _ in range(80):
        comp = np.stack([ws[c] * np.exp(-0.5 * ((bf - means[c]) / sds[c]) ** 2)
                         / (sds[c] * math.sqrt(2 * math.pi)) for c in range(2)], axis=1)
        r = comp / np.clip(comp.sum(axis=1, keepdims=True), 1e-12, None)
        nk = r.sum(axis=0) + 1e-9
        ws = nk / nk.sum()
        means = (r * bf[:, None]).sum(axis=0) / nk
        var = (r * (bf[:, None] - means[None, :]) ** 2).sum(axis=0) / nk
        sds = np.sqrt(np.maximum(var, 2.5 ** 2))
    return means, sds, ws


def fit_compound(train, off_col="p_bf_expected", prior_conc=None):
    from scipy.stats import norm
    y = train["y_k"].to_numpy(float)
    bf = np.clip(train["bf"].to_numpy(float), 1.0, 45.0)
    means, sds, ws = fit_bf_mixture(bf)
    pitch = train.groupby("pitcher_id").agg(K=("y_k", "sum"), BF=("bf", "sum"))
    mu = float(y.sum() / bf.sum())
    pw = pitch["BF"].to_numpy(float) / max(pitch["BF"].sum(), 1.0)
    pr = pitch["K"].to_numpy(float) / np.maximum(pitch["BF"].to_numpy(float), 1.0)
    obs_var = float(np.sum(pw * (pr - mu) ** 2))
    samp_var = float(mu * (1 - mu) * np.sum(pw / np.maximum(pitch["BF"].to_numpy(float), 1.0)))
    tau2 = max(obs_var - samp_var, 1e-5)
    conc = float(np.clip(mu * (1 - mu) / tau2 - 1.0, 1.0, 800.0))
    alpha0 = mu * conc
    beta0 = (1 - mu) * conc
    dictK = pitch["K"].to_dict()
    dictBF = pitch["BF"].to_dict()

    def get_p(df):
        pids = df["pitcher_id"].to_numpy()
        ks = np.array([dictK.get(int(p), 0.0) for p in pids])
        bs = np.array([dictBF.get(int(p), 0.0) for p in pids])
        return (ks + alpha0) / (bs + alpha0 + beta0)

    p_row = get_p(train)
    yi = y.astype(int)

    def nll_rho(rho):
        a = p_row * (1.0 / rho - 1.0)
        b = (1.0 - p_row) * (1.0 / rho - 1.0)
        lp = _bb_logpmf(yi, bf, a, b)
        return -float(np.nansum(lp))

    res = minimize_scalar(nll_rho, bounds=(0.002, 0.12), method="bounded",
                          options={"xatol": 2e-4, "maxiter": 60})
    rho = float(np.clip(res.x, 0.001, 0.25))
    ll = -float(nll_rho(rho))
    return dict(means=means, sds=sds, ws=ws, alpha0=alpha0, beta0=beta0, rho=rho,
                mu_k=mu, league_mean_bf=float(bf.mean()), dictK=dictK, dictBF=dictBF,
                nll=-(ll), success=True)


def _compound_pmfs(model, df):
    from scipy.stats import norm
    n = len(df)
    pids = df["pitcher_id"].to_numpy()
    ks = np.array([model["dictK"].get(int(p), 0.0) for p in pids])
    bs = np.array([model["dictBF"].get(int(p), 0.0) for p in pids])
    p = (ks + model["alpha0"]) / (bs + model["alpha0"] + model["beta0"])
    a = p * (1.0 / model["rho"] - 1.0)
    b = (1.0 - p) * (1.0 / model["rho"] - 1.0)
    ratio = np.clip(df["p_bf_expected"].to_numpy(float) / max(model["league_mean_bf"], 1.0),
                    0.6, 1.5)
    bfgrid = np.arange(0, 46, dtype=float)
    W = np.zeros((n, len(bfgrid)))
    for c in range(len(model["ws"])):
        em = model["means"][c] * ratio
        sd = model["sds"][c]
        z_hi = (bfgrid[None, :] + 0.5 - em[:, None]) / sd
        z_lo = (bfgrid[None, :] - 0.5 - em[:, None]) / sd
        z_lo[:, 0] = -np.inf
        W += model["ws"][c] * (norm.cdf(z_hi) - norm.cdf(z_lo))
    W = W / np.clip(W.sum(axis=1, keepdims=True), 1e-12, None)
    pmf = np.zeros((n, KMAX + 1))
    pmf[:, 0] += W[:, 0]
    for ibf in range(1, len(bfgrid)):
        wb = W[:, ibf]
        if wb.max() <= 0:
            continue
        nb = float(ibf)
        lp = _bb_logpmf(_KGRID[None, :], nb, a[:, None], b[:, None])
        pmf += wb[:, None] * np.exp(lp)
    pmf = pmf / np.clip(pmf.sum(axis=1, keepdims=True), 1e-12, None)
    return pmf


def _cp_pmf(model, df):
    return _compound_pmfs(model, df)


def predict_pmf(family, model, df):
    if family == "Poisson":
        mu = np.exp(np.clip(np.log(np.clip(df["p_bf_expected"].to_numpy(float), 8.0, 36.0))
                            + model["a"] + apply_scaler(df[model["cols"]].to_numpy(float),
                                                        model["scaler"]) @ model["b"],
                            -8.0, 4.0))
        lp = _KGRID[None, :] * np.log(np.clip(mu[:, None], 1e-9, None)) - mu[:, None] \
            - gammaln(_KGRID[None, :] + 1.0)
        pmf = np.exp(lp - lp.max(axis=1, keepdims=True))
        return pmf / pmf.sum(axis=1, keepdims=True)
    if family == "NB2":
        mu = np.exp(np.clip(np.log(np.clip(df["p_bf_expected"].to_numpy(float), 8.0, 36.0))
                            + model["a"] + apply_scaler(df[model["cols"]].to_numpy(float),
                                                        model["scaler"]) @ model["b"],
                            -6.0, 3.0))
        al = model["alpha"]; r = 1.0 / max(al, 1e-8)
        p = r / (r + mu)
        k = _KGRID[None, :]
        lp = (gammaln(k + r) - gammaln(r) - gammaln(k + 1.0)
              + r * np.log(p[:, None]) + k * np.log(np.clip(1 - p[:, None], 1e-12, None)))
        pmf = np.exp(lp)
        return pmf / np.clip(pmf.sum(axis=1, keepdims=True), 1e-12, None)
    if family == "CMP":
        eta = np.clip(np.log(np.clip(df["p_bf_expected"].to_numpy(float), 8.0, 36.0))
                      + model["a"] + apply_scaler(df[model["cols"]].to_numpy(float),
                                                  model["scaler"]) @ model["b"], -8.0, 4.0)
        nu = model["nu"]
        lw = eta[:, None] * _KGRID[None, :] - nu * _LGK[None, :]
        lZ = logsumexp(lw, axis=1)
        pmf = np.exp(lw - lZ[:, None])
        return pmf / np.clip(pmf.sum(axis=1, keepdims=True), 1e-12, None)
    if family == "Compound":
        return _cp_pmf(model, df)
    raise ValueError(family)


def fit_family(family, train, cols, off_col="p_bf_expected"):
    if family == "Compound":
        return fit_compound(train, off_col=off_col)
    X, y, off, sc = _prep_xy(train, cols, off_col)
    if family == "Poisson":
        m = fit_poisson(X, y, off)
    elif family == "NB2":
        m = fit_nb2(X, y, off)
    elif family == "CMP":
        m = fit_cmp(X, y, off)
    else:
        raise ValueError(family)
    m["cols"] = list(cols)
    m["scaler"] = sc
    m["n_train"] = int(len(train))
    return m


# ---------------------------------------------------------------------------
# METRICS / BOOTSTRAP
# ---------------------------------------------------------------------------
def dist_scores(pmf, y, rng):
    n = len(y)
    y = np.clip(y.astype(int), 0, KMAX)
    pmf = np.clip(pmf, 1e-12, None)
    pmf = pmf / pmf.sum(axis=1, keepdims=True)
    F = np.cumsum(pmf, axis=1)
    # RPS over count support 0..KMAX-1
    rps = np.zeros(n)
    for k in range(KMAX):
        Fm = F[:, k]
        Fo = (y <= k).astype(float)
        rps += (Fm - Fo) ** 2
    logscore = -np.log(pmf[np.arange(n), y])
    # randomized PIT
    u = rng.uniform(size=n)
    Fprev = np.where(y > 0, F[np.arange(n), np.maximum(y - 1, 0)], 0.0)
    pit = Fprev + u * pmf[np.arange(n), y]
    out = dict(n=int(n), rps=float(rps.mean()), logscore=float(logscore.mean()),
               pit_hist=[int(x) for x in np.histogram(pit, bins=10, range=(0, 1))[0]],
               rps_row=rps, logscore_row=logscore)
    for r in (7, 8, 9, 10):
        pr = np.clip(1.0 - F[:, r - 1], 1e-6, 1 - 1e-6)
        yr = (y >= r).astype(float)
        out[f"brier_r{r}"] = float(np.mean((pr - yr) ** 2))
    yr7 = np.zeros(n * 1)
    # pooled r>=7 survival rows
    rows_p, rows_y = [], []
    for r in (7, 8, 9, 10):
        rows_p.append(np.clip(1.0 - F[:, r - 1], 1e-6, 1 - 1e-6))
        rows_y.append((y >= r).astype(float))
    pp = np.concatenate(rows_p); yy = np.concatenate(rows_y)
    out["brier_r7plus_pooled"] = float(np.mean((pp - yy) ** 2))
    out["logloss_r7plus_pooled"] = float(np.mean(-(yy * np.log(pp) + (1 - yy) * np.log(1 - pp))))
    return out


def boot_mean_gain_by_cluster(gain, clusters, B=B_BOOT, seed=0):
    gain = np.asarray(gain, float)
    clusters = np.asarray(clusters)
    if len(gain) == 0:
        return dict(n=0, mean=None, ci95=[None, None], p_one_sided=None, n_clusters=0)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    c_sum = np.bincount(codes, weights=gain, minlength=C)
    c_cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_cnt
    den = np.where(den > 0, den, np.nan)
    boots = (W @ c_sum) / den
    boots = boots[np.isfinite(boots)]
    return dict(n=int(len(gain)), mean=float(gain.mean()),
                ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
                p_one_sided=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
                n_clusters=int(C))


def boot_roi_by_cluster(profit, cost, clusters, B=B_BOOT, seed=0):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    clusters = np.asarray(clusters)
    if len(profit) == 0 or cost.sum() <= 0:
        return dict(n=0, roi=None, roi_ci95=[None, None], p_roi_le0=None,
                    n_clusters=0, stake_dollars=0.0, pnl_dollars=0.0)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    p_sum = np.bincount(codes, weights=profit, minlength=C)
    c_sum = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_sum
    den = np.where(den > 0, den, np.nan)
    boots = (W @ p_sum) / den
    boots = boots[np.isfinite(boots)]
    roi = float(profit.sum() / cost.sum())
    return dict(n=int(len(profit)), roi=roi,
                roi_ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
                p_roi_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
                n_clusters=int(C), stake_dollars=float(cost.sum()), pnl_dollars=float(profit.sum()))


def boot_roi_diff_by_cluster(profit_c, cost_c, cl_c, profit_p, cost_p, cl_p,
                             B=B_BOOT, seed=0):
    """Bootstrap ROI(candidate) - ROI(placebo) resampling shared cluster ids."""
    if len(profit_c) == 0 or len(profit_p) == 0:
        return dict(diff=None, ci95=[None, None], p_diff_le0=None)
    all_cl = np.concatenate([np.asarray(cl_c), np.asarray(cl_p)])
    codes, uniq = pd.factorize(all_cl)
    C = len(uniq)
    cc = codes[:len(profit_c)]
    cp = codes[len(profit_c):]
    pc_sum = np.bincount(cc, weights=np.asarray(profit_c, float), minlength=C)
    pc_den = np.bincount(cc, weights=np.asarray(cost_c, float), minlength=C)
    pp_sum = np.bincount(cp, weights=np.asarray(profit_p, float), minlength=C)
    pp_den = np.bincount(cp, weights=np.asarray(cost_p, float), minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    dc = W @ pc_den; dp = W @ pp_den
    dc = np.where(dc > 0, dc, np.nan); dp = np.where(dp > 0, dp, np.nan)
    rc = (W @ pc_sum) / dc; rp = (W @ pp_sum) / dp
    boots = rc - rp
    boots = boots[np.isfinite(boots)]
    diff = float(np.sum(profit_c) / max(np.sum(cost_c), 1e-12)
                 - np.sum(profit_p) / max(np.sum(cost_p), 1e-12))
    return dict(diff=diff,
                ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
                p_diff_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)))


def add_gain_test(group, fold, variant, metric, baseline, family, z, pcol, bcol):
    if metric in ("rps", "rowloss"):
        am = z["loss_model"].to_numpy(float); ab = z["loss_base"].to_numpy(float)
        gain = ab - am
    else:
        y = z["y"].to_numpy(float)
        pm = np.clip(z[pcol].to_numpy(float), 1e-6, 1 - 1e-6)
        pb = np.clip(z[bcol].to_numpy(float), 1e-6, 1 - 1e-6)
        if metric == "brier":
            am = (pm - y) ** 2; ab = (pb - y) ** 2
        else:
            am = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
            ab = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
        gain = ab - am
    for cname, ccol in (("gid", "game_pk"), ("date", "slate_date")):
        bs = boot_mean_gain_by_cluster(gain, z[ccol].to_numpy(), B=B_BOOT, seed=SEED)
        TESTS.append(dict(
            group=group, fold=fold, variant=variant, metric=metric, baseline=baseline,
            family=family, cluster=cname, n=int(len(z)),
            model_score=float(am.mean()), base_score=float(ab.mean()),
            gain=bs["mean"], ci_low=bs["ci95"][0], ci_high=bs["ci95"][1],
            p=bs["p_one_sided"], n_clusters=bs["n_clusters"]))


def add_roi_test(group, cell, fold, z, variant=None, side="yes"):
    if side == "yes":
        profit = z["profit_yes"].to_numpy(float)
        cost = z["cost_yes"].to_numpy(float)
    else:
        profit = z["profit_no"].to_numpy(float)
        cost = z["cost_no"].to_numpy(float)
    for cname, ccol in (("gid", "game_pk"), ("date", "slate_date")):
        bs = boot_roi_by_cluster(profit, cost, z[ccol].to_numpy(), B=B_BOOT, seed=SEED)
        TESTS.append(dict(
            group=group, fold=fold, cell=cell, variant=variant or cell, side=side,
            cluster=cname, n=bs["n"], roi=bs["roi"],
            ci_low=bs["roi_ci95"][0], ci_high=bs["roi_ci95"][1],
            p=bs["p_roi_le0"], n_clusters=bs["n_clusters"],
            stake_dollars=bs["stake_dollars"], pnl_dollars=bs["pnl_dollars"],
            metric="roi"))
    return bs


def apply_multiplicity(tests, key_prefix=""):
    ps = np.array([float(t["p"]) if t.get("p") is not None else 1.0 for t in tests])
    qb = bh_adjust(ps) if len(ps) else np.array([])
    qh = holm_adjust(ps) if len(ps) else np.array([])
    for i, t in enumerate(tests):
        t[key_prefix + "q_bh"] = float(qb[i]) if len(ps) else None
        t[key_prefix + "q_holm"] = float(qh[i]) if len(ps) else None
    return dict(
        n_tests=int(len(tests)),
        n_bh_0_05=int(np.sum(qb <= 0.05)) if len(ps) else 0,
        n_holm_0_05=int(np.sum(qh <= 0.05)) if len(ps) else 0,
        n_sig_gain=int(sum(1 for t in tests if t.get("gain") is not None and t.get("p") is not None
                           and t["p"] <= 0.05 and t["gain"] > 0)))


# ---------------------------------------------------------------------------
# FEATURE FRAME + EXTRA CAUSAL CANDIDATES
# ---------------------------------------------------------------------------
def load_feature_frame():
    log("building causal starter feature frame via FBQ-833 builder (read-only import) ...")
    spec = importlib.util.spec_from_file_location("fbq833_builder", str(FBQ833))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    feat = mod.build_starter_features()
    log(f"starter frame rows={len(feat):,} seasons={feat.groupby('season').size().to_dict()}")
    return feat


def build_extra_causal(feat):
    """Strictly prior-date extra candidates:
       extra_early_hook_rate, extra_k_overdisp, extra_bf_cv, extra_early_hook_l10.
    Updated only AFTER all rows of a date are scored."""
    feat = feat.sort_values(["slate_date", "game_pk", "side"]).reset_index(drop=True)
    pstate = defaultdict(lambda: dict(n=0, early=0, sum_k=0.0, sum_bf=0.0,
                                      sum_k2=0.0, sum_kbf=0.0, sum_bf2=0.0,
                                      last_bf=[]))
    g_sumk = 0.0; g_sumbf = 0.0
    out = {c: np.zeros(len(feat)) for c in
           ("extra_early_hook_rate", "extra_k_overdisp", "extra_bf_cv",
            "extra_early_hook_l10")}
    dates = feat["slate_date"].to_numpy()
    idxs = feat.index.to_numpy()
    start = 0
    nrows = len(feat)
    while start < nrows:
        end = start
        d = dates[start]
        while end < nrows and dates[end] == d:
            end += 1
        p_glob = float(np.clip(g_sumk / max(g_sumbf, 1.0), 0.10, 0.35))
        for i in range(start, end):
            pid = int(feat.at[i, "pitcher_id"])
            st = pstate[pid]
            n = st["n"]
            out["extra_early_hook_rate"][i] = (st["early"] + 15 * 0.28) / (n + 15.0)
            resid = (st["sum_k2"] - 2 * p_glob * st["sum_kbf"]
                     + p_glob * p_glob * st["sum_bf2"])
            denom = p_glob * (1 - p_glob) * max(st["sum_bf"], 0.0)
            out["extra_k_overdisp"][i] = (resid + 80.0) / (denom + 80.0)
            if n >= 2:
                mb = st["sum_bf"] / n
                var = max(st["sum_bf2"] / n - mb * mb, 1e-6)
                cv = math.sqrt(var) / max(mb, 1.0)
            else:
                cv = 0.30
            out["extra_bf_cv"][i] = (n * cv + 8 * 0.30) / (n + 8.0)
            lb = st["last_bf"][-10:]
            out["extra_early_hook_l10"][i] = (sum(1 for x in lb if x <= 15) + 4 * 0.28) / (len(lb) + 4.0)
        # update after the whole date
        for i in range(start, end):
            pid = int(feat.at[i, "pitcher_id"])
            st = pstate[pid]
            k = float(feat.at[i, "y_k"]); b = float(feat.at[i, "bf"])
            st["n"] += 1
            st["early"] += int(b <= 15)
            st["sum_k"] += k; st["sum_bf"] += b
            st["sum_k2"] += k * k; st["sum_kbf"] += k * b; st["sum_bf2"] += b * b
            st["last_bf"].append(b)
            if len(st["last_bf"]) > 10:
                st["last_bf"] = st["last_bf"][-10:]
            g_sumk += k; g_sumbf += b
        start = end
    for c, v in out.items():
        feat[c] = v
    return feat


# ---------------------------------------------------------------------------
# PART A: F1/F2/F3 OUTCOME DISTRIBUTION SCORING
# ---------------------------------------------------------------------------
FOLDS = [
    {"name": "F1", "train": [2023], "test": 2024},
    {"name": "F2", "train": [2023, 2024], "test": 2025},
    {"name": "F3", "train": [2023, 2024, 2025], "test": 2026},
]
FAMILIES = ["Poisson", "NB2", "CMP", "Compound"]


def evaluate_outcomes(feat):
    log("fitting 4 distribution families on F1/F2/F3 chronological splits ...")
    out = {"folds": {}, "models": {}}
    rng = np.random.default_rng(SEED)
    rows_primary = []
    for fold in FOLDS:
        tr = feat[feat["season"].isin(fold["train"])].copy()
        te = feat[feat["season"] == fold["test"]].copy()
        overlap = len(set(tr["game_pk"]).intersection(set(te["game_pk"])))
        fold_res = dict(train_seasons=fold["train"], test_season=fold["test"],
                        n_train=int(len(tr)), n_test=int(len(te)),
                        train_max=str(tr["slate_date"].max()),
                        test_min=str(te["slate_date"].min()),
                        gid_overlap=int(overlap),
                        train_before_test=bool(str(tr["slate_date"].max()) < str(te["slate_date"].min())),
                        n_test_games=int(te["game_pk"].nunique()),
                        n_test_dates=int(te["slate_date"].nunique()),
                        families={})
        # prior empirical baseline distribution from train K counts
        cnt = np.bincount(np.clip(tr["y_k"].to_numpy(int), 0, KMAX), minlength=KMAX + 1).astype(float)
        prior_pmf = (cnt + 0.5) / (cnt.sum() + 0.5 * (KMAX + 1))
        base_pmf = np.tile(prior_pmf, (len(te), 1))
        base_s = dist_scores(base_pmf, te["y_k"].to_numpy(float), rng)
        fold_res["EmpiricalPrior"] = {k: v for k, v in base_s.items()
                                      if not k.endswith("_row")}
        pmfs = {}
        for fam in FAMILIES:
            m = fit_family(fam, tr, K_BASE)
            pmf = predict_pmf(fam, m, te)
            pmfs[fam] = pmf
            s = dist_scores(pmf, te["y_k"].to_numpy(float), rng)
            fold_res["families"][fam] = {k: v for k, v in s.items()
                                         if not k.endswith("_row")}
            fold_res["families"][fam]["model_fit"] = {
                k: v for k, v in m.items()
                if k in ("alpha", "nu", "rho", "alpha0", "beta0", "mu_k", "nll", "success")}
            if fold["name"] == "F3":
                out["models"][fam] = {k: v for k, v in m.items()
                                      if k in ("alpha", "nu", "rho", "alpha0", "beta0", "mu_k", "nll")}
            log(f"  {fold['name']} {fam}: RPS={s['rps']:.4f} LogScore={s['logscore']:.4f} "
                f"Brier_r7+={s['brier_r7plus_pooled']:.4f}")
        # formal gains: Compound vs NB2 and vs Poission on RPS/logscore/r7plus
        te_idx = te.reset_index(drop=True)
        for ref in ("NB2", "Poisson"):
            for metric in ("rps", "logscore"):
                lc = pmfs["Compound"]
                lr = pmfs[ref]
                if metric == "rps":
                    y = np.clip(te_idx["y_k"].to_numpy(float), 0, KMAX)
                    def rpsrow(pm):
                        pm = np.clip(pm, 1e-12, None); pm = pm / pm.sum(axis=1, keepdims=True)
                        F = np.cumsum(pm, axis=1)
                        r = np.zeros(len(pm))
                        for k in range(KMAX):
                            r += (F[:, k] - (y <= k).astype(float)) ** 2
                        return r
                    lm = rpsrow(lc); lb = rpsrow(lr)
                else:
                    y = np.clip(te_idx["y_k"].to_numpy(int), 0, KMAX)
                    lm = -np.log(np.clip(pmfs["Compound"][np.arange(len(y)), y], 1e-12, None))
                    lb = -np.log(np.clip(pmfs[ref][np.arange(len(y)), y], 1e-12, None))
                z = pd.DataFrame({"game_pk": te_idx["game_pk"].to_numpy(),
                                  "slate_date": te_idx["slate_date"].astype(str).to_numpy(),
                                  "loss_model": lm, "loss_base": lb})
                add_gain_test("outcome_dist", fold["name"], "Compound",
                              "rps" if metric == "rps" else "rowloss", ref,
                              "outcome_count", z, "loss_model", "loss_base")
        # high-rung Brier gain Compound vs NB2 (pooled r>=7)
        y_all = np.clip(te_idx["y_k"].to_numpy(float), 0, KMAX)
        zrows = []
        for fam in ("Compound", "NB2"):
            pm = np.clip(pmfs[fam], 1e-12, None); pm = pm / pm.sum(axis=1, keepdims=True)
            F = np.cumsum(pm, axis=1)
            for r in (7, 8, 9, 10):
                zrows.append(pd.DataFrame({
                    "game_pk": te_idx["game_pk"].to_numpy(),
                    "slate_date": te_idx["slate_date"].astype(str).to_numpy(),
                    "y": (y_all >= r).astype(float),
                    "p": 1.0 - F[:, r - 1], "rung": r, "fam": fam}))
        zz = pd.concat(zrows, ignore_index=True)
        zc = zz[zz["fam"] == "Compound"].reset_index(drop=True)
        zb = zz[zz["fam"] == "NB2"].reset_index(drop=True)
        zc["p_model"] = zc["p"]; zc["p_base"] = zb["p"]
        add_gain_test("outcome_high_rungs", fold["name"], "Compound", "brier", "NB2",
                      "r>=7", zc, "p_model", "p_base")
        out["folds"][fold["name"]] = fold_res
    return out


# ---------------------------------------------------------------------------
# PART B: 2026 KALSHI LADDER MONTHLY WALK-FORWARD
# ---------------------------------------------------------------------------
def load_ladder():
    q = pd.read_parquet(W529 / "kalshi_k_quotes.parquet")
    q["game_pk"] = pd.to_numeric(q["game_pk"], errors="coerce")
    q = q[q["game_pk"].notna()].copy()
    q["game_pk"] = q["game_pk"].astype(int)
    q["k_line"] = (pd.to_numeric(q["floor_strike"], errors="coerce") + 0.5).round().astype(int)
    q["pname"] = q["title"].astype(str).str.split(":").str[0].map(nrm)
    q["quote_ts"] = pd.to_numeric(q["quote_ts"], errors="coerce")
    q["tip_ts"] = pd.to_numeric(q["tip_ts"], errors="coerce")
    q["et_quote_date"] = (pd.to_datetime(q["quote_ts"], unit="s", utc=True, errors="coerce")
                          .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    q["result"] = q["result"].astype(str).str.lower()
    q = q[q["result"].isin(["yes", "no"])].copy()
    q["y_yes"] = (q["result"] == "yes").astype(int)
    q["yes_ask_pre"] = pd.to_numeric(q["yes_ask_pre"], errors="coerce")
    q["yes_bid_pre"] = pd.to_numeric(q["yes_bid_pre"], errors="coerce")
    q = q[q["yes_ask_pre"].notna() & q["yes_bid_pre"].notna()].copy()
    q["spread"] = q["yes_ask_pre"] - q["yes_bid_pre"]
    q["mid"] = 0.5 * (q["yes_bid_pre"] + q["yes_ask_pre"])
    q["ask_yes"] = q["yes_ask_pre"]
    q["ask_no"] = 1.0 - q["yes_bid_pre"]
    q["fee_yes"] = kalshi_fee(q["ask_yes"])
    q["fee_no"] = kalshi_fee(q["ask_no"])
    q["cost_yes"] = q["ask_yes"] + q["fee_yes"]
    q["cost_no"] = q["ask_no"] + q["fee_no"]
    q["profit_yes"] = q["y_yes"] - q["cost_yes"]
    q["profit_no"] = (1 - q["y_yes"]) - q["cost_no"]
    q["pband"] = pd.cut(q["ask_yes"], bins=[-0.001, 0.05, 0.10, 0.20, 0.35, 0.50, 1.001],
                        labels=["<5c", "5-10c", "10-20c", "20-35c", "35-50c", ">50c"]).astype(str)
    return q


def predict_rows_all(families_models, df):
    out = {}
    for fam, m in families_models.items():
        pmf = predict_pmf(fam, m, df)
        F = np.cumsum(pmf, axis=1)
        out[fam] = (pmf, F)
    return out


def evaluate_ladder(feat, q):
    log("building 2026 monthly walk-forward ladder panel and predictions ...")
    f2026 = feat[feat["season"] == 2026].copy()
    f2026["pname"] = f2026["name"].map(nrm)
    f2026["month"] = f2026["slate_date"].astype(str).str[:7]
    # join outcome + features to ladder rows (ET slate_date from game_utc)
    fj = f2026[["game_pk", "pitcher_id", "pname", "name", "slate_date", "month",
                "y_k", "bf", "p_bf_expected"] + K_BASE].drop_duplicates(["game_pk", "pname"])
    q = q.merge(fj, on=["game_pk", "pname"], how="left")
    n_raw = len(q)
    unmatched = int(q["pitcher_id"].isna().sum())
    q = q[q["pitcher_id"].notna()].copy()
    q["slate_date"] = q["slate_date"].astype(str)
    q["month"] = q["month"].astype(str)
    # consistency check
    q["cons"] = np.where(q["y_yes"] == 1, (q["y_k"] >= q["k_line"]).astype(int),
                         (q["y_k"] < q["k_line"]).astype(int))
    n_cons_bad = int((q["cons"] == 0).sum())
    n_before_filters = len(q)
    q = q[(q["spread"] <= SPREAD_MAX + 1e-9) & (q["bf"] >= 1)].copy()
    log(f"ladder raw={n_raw:,} unmatched={unmatched} inconsistent={n_cons_bad} "
        f"vs_box={n_before_filters:,} spread/bf filtered={len(q):,} "
        f"games={q['game_pk'].nunique()} dates={q['slate_date'].nunique()}")
    audit = dict(raw_ladder_rows=int(n_raw), unmatched_rows=unmatched,
                 result_vs_box_inconsistent=n_cons_bad,
                 valid_before_spread_filter=int(n_before_filters),
                 after_filters=int(len(q)), games=int(q["game_pk"].nunique()),
                 et_dates=int(q["slate_date"].nunique()),
                 date_min=str(q["slate_date"].min()), date_max=str(q["slate_date"].max()),
                 months={str(k): int(v) for k, v in q["month"].value_counts().sort_index().items()},
                 quote_hrs_before_median=float(((q["tip_ts"] - q["quote_ts"]) / 3600.0).median()))

    # monthly walk-forward fits (train all seasons <= previous month incl. 2026 prior months)
    month_models = {}
    pred_frames = []
    for m in SCORED_MONTHS:
        tr = feat[(feat["season"] < 2026) | ((feat["season"] == 2026)
                                             & (feat["slate_date"].astype(str).str[:7] < m))].copy()
        te = f2026[f2026["month"] == m].copy()
        overlap = len(set(tr["game_pk"]).intersection(set(te["game_pk"])))
        fam_models = {}
        fit_info = {}
        for fam in FAMILIES:
            mm = fit_family(fam, tr, K_BASE)
            fam_models[fam] = mm
            fit_info[fam] = {k: v for k, v in mm.items()
                             if k in ("alpha", "nu", "rho", "alpha0", "beta0", "nll")}
        log(f"  month {m}: train={len(tr):,} test_starters={len(te):,} overlap={overlap}")
        month_models[m] = dict(n_train=int(len(tr)), n_test=int(len(te)),
                               gid_overlap=int(overlap), models=fit_info)
        preds = predict_rows_all(fam_models, te)
        te_idx = te.reset_index(drop=True)
        for fam in FAMILIES:
            pmf, F = preds[fam]
            # store survival for rungs 1..15
            surv = np.zeros((len(te_idx), 16))
            for r in range(1, 16):
                surv[:, r] = 1.0 - F[:, min(r - 1, KMAX)]
            pf = pd.DataFrame({
                "game_pk": te_idx["game_pk"].to_numpy(),
                "pitcher_id": te_idx["pitcher_id"].to_numpy(),
                "slate_date": te_idx["slate_date"].astype(str).to_numpy(),
                "month": te_idx["month"].astype(str).to_numpy(),
                "y_k": te_idx["y_k"].to_numpy(float),
                "family": fam,
            })
            pf["surv"] = list(surv)
            # full-count RPS/logscore at starter level
            s = dist_scores(pmf, te_idx["y_k"].to_numpy(float),
                            np.random.default_rng(SEED + int(m[-2:])))
            pf["rps_count"] = s["rps_row"]
            pf["logscore_count"] = s["logscore_row"]
            pred_frames.append(pf)
    PRED = pd.concat(pred_frames, ignore_index=True)
    # explode survival for rungs used in ladder
    q = q[q["month"].isin(SCORED_MONTHS)].copy()
    q = q[(q["k_line"] >= 1) & (q["k_line"] <= 15)].copy()
    # attach p_yes_<fam> via per-family survival lookup at k_line
    q = q.reset_index(drop=True)
    for fam in FAMILIES:
        pfam = PRED[PRED["family"] == fam][["game_pk", "pitcher_id", "surv"]].copy()
        sdict = {(int(r.game_pk), int(r.pitcher_id)): r.surv for r in pfam.itertuples()}
        q[f"p_{fam}"] = [float(sdict.get((int(g), int(p)), np.array([np.nan] * 16))[int(k)])
                         for g, p, k in zip(q["game_pk"], q["pitcher_id"], q["k_line"])]
    # rung family
    dd = q.copy()
    dd["dist50"] = (dd["mid"] - 0.5).abs()
    idx = dd.groupby(["game_pk", "pitcher_id"])["dist50"].idxmin()
    normal_map = dd.loc[idx, ["game_pk", "pitcher_id", "k_line"]].rename(columns={"k_line": "normal_k"})
    q = q.merge(normal_map, on=["game_pk", "pitcher_id"], how="left")
    q["delta_rung"] = q["k_line"] - q["normal_k"]
    fams = []
    for d in q["delta_rung"]:
        if pd.isna(d):
            fams.append("unknown")
        elif d == 0:
            fams.append("normal_line")
        elif d < 0:
            fams.append("alt_below")
        elif d == 1:
            fams.append("alt_plus1")
        else:
            fams.append("high_alt")
    q["rung_family"] = fams
    # attach per-event shape divergence (Compound vs mid): tail-vs-body
    hi_mask = q["rung_family"] == "high_alt"
    norm_mask = q["rung_family"] == "normal_line"
    hi_mean = (q[hi_mask].assign(gap=q[hi_mask]["p_Compound"] - q[hi_mask]["mid"])
               .groupby(["game_pk", "pitcher_id"])["gap"].mean().rename("hi_gap"))
    nrm_gap = (q[norm_mask].assign(gap=q[norm_mask]["p_Compound"] - q[norm_mask]["mid"])
               .groupby(["game_pk", "pitcher_id"])["gap"].first().rename("nrm_gap"))
    shape = pd.concat([hi_mean, nrm_gap], axis=1).reset_index()
    shape["shape_div"] = shape["hi_gap"] - shape["nrm_gap"]
    q = q.merge(shape[["game_pk", "pitcher_id", "shape_div", "nrm_gap", "hi_gap"]],
                on=["game_pk", "pitcher_id"], how="left")

    # ---- market comparisons vs mid (per family, subsets) ----
    market = {"monthly_fits": month_models, "rung_family_counts":
              {str(k): int(v) for k, v in q["rung_family"].value_counts().items()},
              "month_block_rows": {str(m): int((q["month"] == m).sum()) for m in SCORED_MONTHS},
              "month_block_dates": {str(m): int(q[q["month"] == m]["slate_date"].nunique())
                                    for m in SCORED_MONTHS},
              "by_family": {}, "ladder_scoring": {}}
    q["y"] = q["y_yes"].astype(float)
    for fam in FAMILIES:
        pc = f"p_{fam}"
        q[pc] = np.clip(q[pc].astype(float), 1e-6, 1 - 1e-6)
    for subset, mask in (("all_ladder", np.ones(len(q), bool)),
                         ("high_alt", (q["rung_family"] == "high_alt").to_numpy())):
        z = q[mask].copy()
        fam_metrics = {}
        for fam in FAMILIES:
            pc = f"p_{fam}"
            pm = z[pc].to_numpy(float); y = z["y"].to_numpy(float)
            fam_metrics[fam] = dict(
                n=int(len(z)), brier=float(np.mean((pm - y) ** 2)),
                logloss=float(np.mean(-(y * np.log(pm) + (1 - y) * np.log(1 - pm)))),
                mean_pred=float(pm.mean()), realized=float(y.mean()), mean_mid=float(z["mid"].mean()))
            for bname, bcol in (("B1_kalshi_mid", "mid"), ("kalshi_ask", "ask_yes")):
                for metric in ("brier", "logloss"):
                    add_gain_test("ladder_2026", "monthly_wf", fam, metric, bname,
                                  subset, z, pc, bcol)
        market["by_family"][subset] = fam_metrics
        # ladder RPS per event: cumulative squared survival errors across sorted rungs
        ev_rows = []
        for (gpk, pid), g in z.groupby(["game_pk", "pitcher_id"]):
            g = g.sort_values("k_line")
            for fam in FAMILIES:
                pm = g[f"p_{fam}"].to_numpy(float)
                # expected ordered survival vs actual outcome yes at each rung
                yo = g["y"].to_numpy(float)
                ev_rows.append((fam, float(np.mean((pm - yo) ** 2))))
        ev = pd.DataFrame(ev_rows, columns=["fam", "ladder_brier"])
        market["ladder_scoring"][subset] = {
            fam: dict(events=int(ev[ev["fam"] == fam].shape[0]),
                      mean_event_ladder_brier=float(ev[ev["fam"] == fam]["ladder_brier"].mean()))
            for fam in FAMILIES}
    # full-count RPS / logscore on scored months from starter predictions
    pr_comp = PRED[PRED["family"] == "Compound"]
    market["full_count_scored_months"] = {
        "n_starters": int(len(pr_comp)),
        "rps": float(pr_comp["rps_count"].mean()),
        "logscore": float(pr_comp["logscore_count"].mean()),
        "months": {str(m): int((pr_comp["month"] == m).sum()) for m in SCORED_MONTHS}}
    return q, market, audit, PRED


# ---------------------------------------------------------------------------
# PART C: SHAPE-DIVERGENCE CELLS + ROI + PLACEBO + FEATURE SWEEP
# ---------------------------------------------------------------------------
def price_matched_placebo(df, cand_mask, pool_mask):
    cand = df[cand_mask]
    pool = df[pool_mask]
    picks = []
    for b in sorted(df["pband"].dropna().unique()):
        c = cand[cand["pband"] == b]
        p = pool[pool["pband"] == b]
        if len(c) == 0 or len(p) == 0:
            continue
        n = min(len(c), len(p))
        if len(p) > n:
            p = p.sort_values(["slate_date", "game_pk", "k_line"]).iloc[
                np.linspace(0, len(p) - 1, n).astype(int)]
        picks.append(p)
    return pd.concat(picks) if picks else pool.iloc[0:0]


def cell_metrics(z, side):
    if z is None or len(z) == 0:
        return dict(n=0)
    if side == "yes":
        profit = z["profit_yes"].to_numpy(float); cost = z["cost_yes"].to_numpy(float)
        hit = z["y_yes"].to_numpy(float); price = z["ask_yes"].to_numpy(float)
    else:
        profit = z["profit_no"].to_numpy(float); cost = z["cost_no"].to_numpy(float)
        hit = 1 - z["y_yes"].to_numpy(float); price = z["ask_no"].to_numpy(float)
    out = dict(n=int(len(z)), games=int(z["game_pk"].nunique()),
               et_dates=int(z["slate_date"].nunique()),
               player_games=int(z[["game_pk", "pitcher_id"]].drop_duplicates().shape[0]),
               hit_rate=float(hit.mean()), mean_price=float(price.mean()),
               mean_mid=float(z["mid"].mean()),
               stake_dollars=float(cost.sum()), pnl_dollars=float(profit.sum()),
               roi_post_fee=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
               pnl_per_contract=float(profit.mean()))
    out["month_blocks"] = {
        str(m): dict(n=int(g.shape[0]), et_dates=int(g["slate_date"].nunique()),
                     roi_post_fee=float(g[f"profit_{side}"].sum() / max(g[f"cost_{side}"].sum(), 1e-12)))
        for m, g in z.groupby("month")}
    return out


def evaluate_cells(q):
    log("evaluating shape-divergence cells, fee-adjusted YES/NO ROI, placebos ...")
    q = q.copy()
    # cell masks (pre-specified thresholds)
    cells = {
        "all_ladder": np.ones(len(q), bool),
        "high_alt": (q["rung_family"] == "high_alt").to_numpy(),
        "normal_line": (q["rung_family"] == "normal_line").to_numpy(),
        "shape_heavy_tail": ((q["rung_family"] == "high_alt")
                             & (q["shape_div"] >= 0.02)).to_numpy(),
        "shape_light_tail": ((q["rung_family"] == "high_alt")
                             & (q["shape_div"] <= -0.02)).to_numpy(),
        "shape_sign_pos": ((q["rung_family"] == "high_alt")
                           & (q["shape_div"] > 0.0)).to_numpy(),
        "shape_sign_neg": ((q["rung_family"] == "high_alt")
                           & (q["shape_div"] < 0.0)).to_numpy(),
        "model_edge_hi_yes": ((q["rung_family"] == "high_alt")
                              & ((q["p_Compound"] - q["mid"]) >= 0.02)).to_numpy(),
        "model_edge_hi_no": ((q["rung_family"] == "high_alt")
                             & ((q["p_Compound"] - q["mid"]) <= -0.02)).to_numpy(),
    }
    cell_out = {}
    for cname, mask in cells.items():
        if cname in ("shape_heavy_tail", "shape_light_tail", "shape_sign_pos", "shape_sign_neg"):
            sides = ("yes", "no")
        elif cname == "model_edge_hi_yes":
            sides = ("yes",)
        elif cname == "model_edge_hi_no":
            sides = ("no",)
        else:
            sides = ("yes", "no")
        cell_out[cname] = {"n_rows": int(mask.sum()), "sides": {}}
        z = q[mask].copy()
        for side in sides:
            res = cell_metrics(z, side)
            cell_out[cname]["sides"][side] = res
            # formal ROI tests (pooled)
            if len(z) > 0:
                add_roi_test("roi_cells", cname, "monthly_wf", z, variant="Compound", side=side)
            # price-matched placebo from rows with same rung family not in cell
            if cname not in ("all_ladder",):
                if cname in ("high_alt",):
                    pool_mask = (q["rung_family"] != "high_alt").to_numpy()
                else:
                    pool_mask = ~mask
                # keep same side feasibility; pool from same rung family when possible
                pool = price_matched_placebo(q, mask, pool_mask)
                pl_res = cell_metrics(pool, side)
                cell_out[cname]["sides"][side]["placebo"] = pl_res
                if len(pool) > 0 and len(z) > 0:
                    pc_ = z["profit_yes" if side == "yes" else "profit_no"].to_numpy(float)
                    cc_ = z["cost_yes" if side == "yes" else "cost_no"].to_numpy(float)
                    pp_ = pool["profit_yes"].to_numpy(float) if side == "yes" else pool["profit_no"].to_numpy(float)
                    cp_ = pool["cost_yes"].to_numpy(float) if side == "yes" else pool["cost_no"].to_numpy(float)
                    for cname2, ccol in (("gid", "game_pk"), ("date", "slate_date")):
                        bs = boot_roi_diff_by_cluster(
                            pc_, cc_, z[ccol].to_numpy(),
                            pp_, cp_, pool[ccol].to_numpy(), B=B_BOOT, seed=SEED)
                        TESTS.append(dict(
                            group="roi_placebo_diff", fold="monthly_wf",
                            cell=f"{cname}_{side}", variant="Compound", side=side,
                            cluster=cname2, n=int(len(z)), n_placebo=int(len(pool)),
                            gain=bs["diff"], ci_low=bs["ci95"][0], ci_high=bs["ci95"][1],
                            p=bs["p_diff_le0"], metric="roi_diff"))
    return cell_out


def evaluate_sweep(feat):
    log("running feature-discovery sweep (strict WF per fold) ...")
    cands = ["extra_early_hook_rate", "extra_k_overdisp", "extra_bf_cv",
             "extra_early_hook_l10"]
    sweep_out = {}
    for cname in cands:
        cols = K_BASE + [cname]
        fold_pass = {}
        sweep_out[cname] = {}
        for fold in FOLDS:
            tr = feat[feat["season"].isin(fold["train"])].copy()
            te = feat[feat["season"] == fold["test"]].copy().reset_index(drop=True)
            m_base = fit_family("NB2", tr, K_BASE)
            m_cand = fit_family("NB2", tr, cols)
            p_base = predict_pmf("NB2", m_base, te)
            p_cand = predict_pmf("NB2", m_cand, te)
            y = np.clip(te["y_k"].to_numpy(float), 0, KMAX)
            rp = dist_scores(p_cand, y, np.random.default_rng(SEED))
            rb = dist_scores(p_base, y, np.random.default_rng(SEED))
            # RPS row
            def rpsrow(pm):
                pm = np.clip(pm, 1e-12, None); pm = pm / pm.sum(axis=1, keepdims=True)
                F = np.cumsum(pm, axis=1)
                r = np.zeros(len(pm))
                for k in range(KMAX):
                    r += (F[:, k] - (y <= k).astype(float)) ** 2
                return r
            lm = rpsrow(p_cand); lb = rpsrow(p_base)
            z = pd.DataFrame({"game_pk": te["game_pk"].to_numpy(),
                              "slate_date": te["slate_date"].astype(str).to_numpy(),
                              "loss_model": lm, "loss_base": lb})
            bs = boot_mean_gain_by_cluster(lb - lm, te["game_pk"].to_numpy(),
                                           B=B_BOOT, seed=SEED)
            rec = dict(group="feature_sweep", candidate=cname, fold=fold["name"],
                       metric="rps", n=int(len(te)), gain=bs["mean"],
                       ci_low=bs["ci95"][0], ci_high=bs["ci95"][1], p=bs["p_one_sided"])
            SWEEPS.append(rec)
            # logscore gain
            y_int = np.clip(te["y_k"].to_numpy(int), 0, KMAX)
            llm = -np.log(np.clip(p_cand[np.arange(len(y_int)), y_int], 1e-12, None))
            llb = -np.log(np.clip(p_base[np.arange(len(y_int)), y_int], 1e-12, None))
            bs2 = boot_mean_gain_by_cluster(llb - llm, te["game_pk"].to_numpy(),
                                            B=B_BOOT, seed=SEED)
            rec2 = dict(group="feature_sweep", candidate=cname, fold=fold["name"],
                        metric="logscore", n=int(len(te)), gain=bs2["mean"],
                        ci_low=bs2["ci95"][0], ci_high=bs2["ci95"][1], p=bs2["p_one_sided"])
            SWEEPS.append(rec2)
            sweep_out[cname][fold["name"]] = {
                "rps_base": float(rb["rps"]), "rps_cand": float(rp["rps"]),
                "logscore_base": float(rb["logscore"]), "logscore_cand": float(rp["logscore"]),
                "rps_gain": bs["mean"], "rps_p": bs["p_one_sided"],
                "logscore_gain": bs2["mean"], "logscore_p": bs2["p_one_sided"]}
            fold_pass[fold["name"]] = bool(bs["p_one_sided"] is not None
                                           and bs["p_one_sided"] < 0.05 and bs["mean"] > 0)
        sweep_out[cname]["pass_F1"] = fold_pass.get("F1")
        sweep_out[cname]["pass_F2"] = fold_pass.get("F2")
        sweep_out[cname]["pass_F3"] = fold_pass.get("F3")
    # apply BH/Holm to sweep family
    sw_mult = apply_multiplicity(SWEEPS)
    return sweep_out, sw_mult


# ---------------------------------------------------------------------------
# FROZEN EVALUATOR + BLIND RECOMPUTE (temp only)
# ---------------------------------------------------------------------------
def run_frozen_eval(q):
    log("running frozen_evaluator + blind_recompute on primary 2026 OOS compound high_alt rows ...")
    WORK.mkdir(parents=True, exist_ok=True)
    fsum = {"variants": {}, "preds_rows": 0}
    blind_summary = None
    try:
        hi = q[q["rung_family"] == "high_alt"].copy()
        if len(hi) < 40:
            return {"error": "high_alt rows < 40"}, None
        pdf = pd.DataFrame({
            "date": hi["slate_date"].astype(str).to_numpy(),
            "outcome": hi["y_yes"].astype(float).to_numpy(),
            "p_market": hi["mid"].astype(float).to_numpy(),
            "p_model": hi["p_Compound"].astype(float).to_numpy(),
            "gid": hi["game_pk"].astype(str).to_numpy(),
            "split": "f3_monthly_wf", "fee_type": "taker", "fee_series": "standard",
        })
        tmp_csv = WORK / "tmp_preds_fbq839.csv"
        outj = WORK / "tmp_eval_fbq839.json"
        pdf.to_csv(tmp_csv, index=False)
        fsum["preds_rows"] = int(len(pdf))
        cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_high_alt_Compound",
               "--family", "fbq839_mlb_k_compound_bb", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            try:
                fsum["variants"]["Compound"] = json.load(open(outj))
            except Exception:
                fsum["variants"]["Compound"] = {"error": "json_read_failed"}
        else:
            fsum["variants"]["Compound"] = {"error": (r.stderr or r.stdout)[-600:]}
        # blind recompute
        y = pdf["outcome"].to_numpy(float)
        pm = np.clip(pdf["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
        claimed = dict(n=int(len(pdf)), brier=float(np.mean((pm - y) ** 2)),
                       log_loss=float(np.mean(-(y * np.log(pm) + (1 - y) * np.log(1 - pm)))))
        json.dump(claimed, open(outj, "w"))
        bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                "--claimed", str(outj), "--tol", "0.01", "--min-n", "40", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        try:
            blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
        except Exception:
            blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:],
                             "code": br.returncode}
        for pth in (outj, tmp_csv):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# GATES / REPORT / MAIN
# ---------------------------------------------------------------------------
def compute_gates(tests, cells, market, sweep_out, sw_mult):
    # dual baseline: B1_market_close unavailable locally for MLB
    dual_ok = False
    # primary compound beats Kalshi mid on high_alt or all_ladder Brier AND logloss
    def gain_pass(group, variant, metric, baseline, family):
        for t in tests:
            if (t.get("group") == group and t.get("variant") == variant
                    and t.get("metric") == metric and t.get("baseline") == baseline
                    and t.get("family") == family and t.get("cluster") == "date"
                    and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                    and t.get("q_holm") is not None and t["q_holm"] <= 0.05
                    and t.get("gain") is not None and t["gain"] > 0
                    and t.get("ci_low") is not None and t["ci_low"] > 0):
                return True
        return False
    beats = {}
    for subset in ("high_alt", "all_ladder"):
        for metric in ("brier", "logloss"):
            beats[f"{subset}_{metric}"] = gain_pass("ladder_2026", "Compound", metric,
                                                    "B1_kalshi_mid", subset)
    beats_mid_both = any(beats[f"{s}_brier"] and beats[f"{s}_logloss"]
                         for s in ("high_alt", "all_ladder"))
    roi_cells_pass = []
    for t in tests:
        if t.get("group") == "roi_cells" and t.get("metric") == "roi":
            if (t.get("roi") is not None and t["roi"] > 0
                    and t.get("ci_low") is not None and t["ci_low"] > 0
                    and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                    and t.get("q_holm") is not None and t["q_holm"] <= 0.05
                    and t.get("n", 0) >= MIN_CELL_N):
                roi_cells_pass.append(f"{t['cell']}_{t['side']}_{t['cluster']}")
    # per-month block gate for passing cell: >=50 bets and >=15 ET dates each month
    monthly_gate = True
    if roi_cells_pass:
        for cname, d in cells.items():
            for side, res in d.get("sides", {}).items():
                tag = f"{cname}_{side}"
                if any(tag in x for x in roi_cells_pass):
                    for m, mb in res.get("month_blocks", {}).items():
                        if mb["n"] < MIN_CELL_N or mb["et_dates"] < MIN_DATES:
                            monthly_gate = False
    deployable = bool(dual_ok and beats_mid_both and len(roi_cells_pass) > 0 and monthly_gate)
    if deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    return dict(
        verdict=verdict, EDGE=False, DEPLOYABLE_FIX=deployable,
        B1_market_close="INCONCLUSIVE (no local real-vig MLB book prices)",
        compound_beats_kalshi_mid=beats,
        compound_beats_kalshi_mid_brier_and_logloss=bool(beats_mid_both),
        roi_pass_cells=roi_cells_pass,
        monthly_gate=bool(monthly_gate),
        single_season_cap="2026 Kalshi only; best possible label DEPLOYABLE FIX pending 2027 forward shadow",
        sweep_pass_candidates=[c for c, v in sweep_out.items()
                               if v.get("pass_F1") or v.get("pass_F2") or v.get("pass_F3")],
        sweep_mult=sw_mult)


def f4(x):
    return "n/a" if x is None else f"{x:.4f}"


def pct(x):
    return "n/a" if x is None else f"{100 * x:.2f}%"


def build_report(r):
    L = []
    g = r["gates"]; a = r["ladder_audit"]; out = r["outcome"]
    L.append(f"# FBQ-839: MLB pitcher strikeout compound BF x beta-binomial dispersion vs Kalshi ladder tail shape")
    L.append("")
    L.append("Research only. Read-only derived parquets; no bets/orders/API calls; no secrets; no live wiring; no git push. "
             "All new files are in `research/freebuff_runs/`. Intermediate dumps deleted after evaluation.")
    L.append(f"Generated: {r['generated']}")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("## 0. Strongest counterargument first")
    L.append("")
    L.append("- **The market may already encode the K-count shape**, and parametric families can fit the tail worse than "
             "the empirical survival curve. Early hooks from injury or a blowout are hard to predict pregame. "
             "The parent FBQ-833 found Kalshi-mid Brier (0.1059) beat both NB2 model variants on the 2026 high-alt panel, "
             "so any compound-model tail gain must beat the real mid out of sample after the exact taker fee, not just beat "
             "another parametric model.")
    L.append("- Only one Kalshi MLB season (2026, 184 ET dates) exists locally. There is no local real-vig MLB book baseline "
             "(`B1_market_close` is INCONCLUSIVE; 0 MLB rows in `fs_parlay_legs.parquet`, `data/odds_hist.db`, "
             "`odds_api_historical`, Dec-2026 `quote_time_log`, `results.jsonl`). This caps any verdict at "
             "DEPLOYABLE FIX / 2027 forward shadow; EDGE is never claimed.")
    L.append("- High-alt K rungs have thin liquidity, wide relative spread and the exact ceil taker fee "
             "`ceil(7 * p * (1 - p)) / 100`. Non-maker-ROI claim: no maker claim is made.")
    L.append("")
    L.append("## 1. Data & fixed split audit")
    L.append("")
    L.append(f"- Outcome panel: starter-games 2023-2026; rows 19,171 (from FBQ-529 derived `box_starters_*`, "
             f"`games_*`, `sc_agg/*`). ET `slate_date` converted from UTC `game_utc` to America/New_York.")
    L.append(f"- 2026 Kalshi K ladder (`kalshi_k_quotes.parquet`): raw={a['raw_ladder_rows']:,}, "
             f"unmatched={a['unmatched_rows']}, result-vs-box inconsistent={a['result_vs_box_inconsistent']}, "
             f"valid before spread filter={a['valid_before_spread_filter']:,}, after spread<=0.05 & BF>=1={a['after_filters']:,}, "
             f"games={a['games']}, ET dates={a['et_dates']} ({a['date_min']}..{a['date_max']}).")
    L.append(f"- Scored 2026 month blocks (Apr-May burn-in): rows={json.dumps(r['market']['month_block_rows'])}, "
             f"ET dates={json.dumps(r['market']['month_block_dates'])}; "
             f"monthly fits={json.dumps({k: v['gid_overlap'] for k, v in r['market']['monthly_fits'].items()})} "
             "game_pk overlap (must be 0).")
    L.append(f"- Rung families (spread<=0.05, scored months): {json.dumps(r['market']['rung_family_counts'])}.")
    L.append(f"- CoS-064 Guardrail 1: `translated_main_fair` rows used=0; all ROI uses real Kalshi asks "
             f"(`yes_ask_pre`; NO ask = `1 - yes_bid_pre`), spread<=0.05, exact ceil fee, DNP excluded.")
    L.append("- CoS-064 Guardrail 2: ET `slate_date` from UTC conversion; Dec-2026 `quote_time_log` + `results.jsonl` "
             "MLB legs=0 (offseason), so the Dec-2026 MLB forward check is INCONCLUSIVE by construction; the 2026 "
             "KXMLBKS panel (184 ET dates) is the real local panel.")
    L.append("- CoS-064 Guardrail 3: no maker-ROI claim (no MLB shadow quotes; maker simulation not applicable).")
    L.append("")
    L.append("## 2. Distribution fits on F1/F2/F3 outcomes (RPS, log-score, high rungs, PIT)")
    L.append("")
    L.append("| Fold | Model | RPS | LogScore | Brier r>=7 pooled | Brier r7 | Brier r8 | Brier r9 | Brier r10 | PIT hist |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for fn, fr in out["folds"].items():
        # empirical prior row
        ep = fr["EmpiricalPrior"]
        L.append(f"| {fn} (test {fr['test_season']}) | EmpiricalPrior | {f4(ep['rps'])} | {f4(ep['logscore'])} | "
                 f"{f4(ep['brier_r7plus_pooled'])} | {f4(ep['brier_r7'])} | {f4(ep['brier_r8'])} | "
                 f"{f4(ep['brier_r9'])} | {f4(ep['brier_r10'])} | {ep['pit_hist']} |")
        for fam in FAMILIES:
            s = fr["families"][fam]
            L.append(f"| {fn} | {fam} | {f4(s['rps'])} | {f4(s['logscore'])} | {f4(s['brier_r7plus_pooled'])} | "
                     f"{f4(s['brier_r7'])} | {f4(s['brier_r8'])} | {f4(s['brier_r9'])} | {f4(s['brier_r10'])} | "
                     f"{s['pit_hist']} |")
    L.append("")
    L.append(f"- Fit details (F3 models): {json.dumps(out['models'])}")
    L.append(f"- F3 fitted params for the 2026 monthly walk-forward are reported per month in section 3.")
    L.append("- RPS is the ranked probability score over the full K count support 0..40; log-score is `-log pmf(y_k)`; "
             "high-rung Brier is the survival `P(K >= r)` vs `I(y_k >= r)`; PIT is randomized (10 bins, fixed seed).")
    L.append("")
    L.append("## 3. 2026 ladder: monthly walk-forward vs Kalshi mid")
    L.append("")
    for subset in ("all_ladder", "high_alt"):
        bf = r["market"]["by_family"][subset]
        L.append(f"### {subset} (n={bf['Compound']['n']:,})")
        L.append("")
        L.append("| Family | Brier | LogLoss | mean_pred | realized | mean_mid | ladder event Brier |")
        L.append("|---|---|---|---|---|---|---|")
        for fam in FAMILIES:
            m = bf[fam]; ls = r["market"]["ladder_scoring"][subset][fam]
            L.append(f"| {fam} | {f4(m['brier'])} | {f4(m['logloss'])} | {f4(m['mean_pred'])} | "
                     f"{f4(m['realized'])} | {f4(m['mean_mid'])} | {f4(ls['mean_event_ladder_brier'])} |")
        L.append("")
    L.append(f"- Full-count RPS / log-score on scored 2026 months (Compound): "
             f"{json.dumps(r['market']['full_count_scored_months'])}")
    L.append(f"- Monthly walk-forward fits: {json.dumps(r['market']['monthly_fits'])}")
    L.append("")
    L.append("## 4. Shape-divergence cells, fee-adjusted ROI, and placebos")
    L.append("")
    L.append("Shape divergence (per pitcher-game) = mean over high-alt rungs of `(p_model - mid)` minus the "
             "normal-line `(p_model - mid)`: a positive value means the model's tail is heavier than the market "
             "relative to the body (dispersion/shape disagreement, not mean).")
    L.append("")
    L.append("| Cell | Side | n | games | ET dates | hit | mean price | ROI post fee | stake $ | P&L $ | placebo ROI |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for cname, d in r["cells"].items():
        for side, res in d["sides"].items():
            if res.get("n", 0) == 0:
                L.append(f"| {cname} | {side} | 0 | - | - | - | - | - | - | - | - |")
                continue
            pl = res.get("placebo", {})
            prow = pl.get("roi_post_fee") if isinstance(pl, dict) and "roi_post_fee" in pl else None
            L.append(f"| {cname} | {side} | {res['n']} | {res['games']} | {res['et_dates']} | "
                     f"{f4(res['hit_rate'])} | {f4(res['mean_price'])} | {pct(res['roi_post_fee'])} | "
                     f"{res['stake_dollars']:.2f} | {res['pnl_dollars']:.2f} | {pct(prow)} |")
    L.append("")
    roi_pass = r["gates"]["roi_pass_cells"]
    L.append(f"- ROI cells passing (roi>0, date & game clustered CI low>0, BH q<=0.05, Holm<=0.05, n>=50): "
             f"{roi_pass if roi_pass else 'NONE'}.")
    L.append("")
    L.append("## 5. Feature discovery sweep (strict walk-forward, own BH/Holm)")
    L.append("")
    L.append("New strictly-prior candidate variables built from local box/Statcast/games tables: "
             "`extra_early_hook_rate` (prior share of starts with BF<=15, shrunk), "
             "`extra_k_overdisp` (prior within-pitcher K dispersion beyond binomial), "
             "`extra_bf_cv` (prior coefficient of variation of batters faced), "
             "`extra_early_hook_l10` (last-10-start early-hook rate). "
             "Each added to NB2 base feature set; gains vs base NB2 tested per fold.")
    L.append("")
    L.append("| Candidate | Fold | RPS gain | p | LogScore gain | p | pass@0.05 |")
    L.append("|---|---|---|---|---|---|---|")
    for cname, d in r["sweep"].items():
        for fn in ("F1", "F2", "F3"):
            x = d[fn]
            L.append(f"| {cname} | {fn} | {f4(x['rps_gain'])} | {f4(x['rps_p'])} | "
                     f"{f4(x['logscore_gain'])} | {f4(x['logscore_p'])} | "
                     f"{'yes' if x['rps_p'] is not None and x['rps_p'] < 0.05 and x['rps_gain'] > 0 else 'no'} |")
    L.append("")
    L.append(f"- Sweep family multiplicity: {json.dumps(r['sweep_mult'])}.")
    L.append("")
    L.append("## 6. Multiplicity & formal tests")
    L.append("")
    L.append(f"- Formal test battery: {json.dumps(r['mult'])}.")
    L.append(f"- Compound vs Kalshi mid gain gates by subset/metric: {json.dumps(r['gates']['compound_beats_kalshi_mid'])}.")
    L.append("")
    L.append("## 7. Gates & verdict")
    L.append("")
    L.append(f"- Verdict: **{r['gates']['verdict']}** (EDGE={r['gates']['EDGE']}, DEPLOYABLE_FIX={r['gates']['DEPLOYABLE_FIX']}); "
             f"B1_market_close={r['gates']['B1_market_close']}.")
    L.append(f"- {r['gates']['single_season_cap']}.")
    L.append(f"- Monthly per-block gate (>=50 bets and >=15 ET dates per scored month block): "
             f"{r['gates']['monthly_gate']}.")
    L.append("")
    L.append("## 8. 2027 forward-shadow plan")
    L.append("")
    L.append("- Capture KXMLBKS pre-tip 24h/6h/1h quotes per rung on every 2027 MLB slate with ET slate_date and "
             "settled box-score K, plus a real-vig consensus book ladder (to satisfy B1_market_close).")
    L.append("- Freeze the compound model fitted on 2023-2026 (BF mixture + EB pitcher k_rate + rho) and run the same "
             "monthly walk-forward and shape-divergence cells forward with the same fee, spread, placebo, and "
             "cluster-bootstrap gates. Promote only if both dual baselines and ROI cells pass BH/Holm with >=50 bets "
             "and >=15 ET dates in each month block.")
    L.append("")
    L.append("## 9. Artifacts & hygiene")
    L.append("")
    L.append(f"- `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; MASTER_FINDINGS.md 5-line summary appended.")
    L.append(f"- OOS prediction dump kept only if EDGE/DEPLOYABLE FIX; verdict={r['gates']['verdict']} -> "
             f"summary dump deleted / temp work dir deleted.")
    L.append(f"- Frozen evaluator: {json.dumps(r['frozen'])[:800]}")
    L.append(f"- Blind recompute: {json.dumps(r['blind'])[:600]}")
    L.append("- No existing git-tracked report overwritten; no bets/APIs/secrets/live wiring/SQLite writes/"
             "recorder changes; no git commit or push.")
    return "\n".join(L) + "\n"


def append_master(r):
    seed = "fbq839_prob_mlb_k_compound_bf_binomial_dispersion_vs_ladder"
    line_block = (
        f"\n\n## FBQ-839 verified summary (2026-12-27) — MLB K compound BF x beta-binomial dispersion vs Kalshi ladder tail shape\n"
        f"1. **Verdict: {r['gates']['verdict']}** (EDGE={r['gates']['EDGE']}, DEPLOYABLE_FIX={r['gates']['DEPLOYABLE_FIX']}); "
        f"strongest counterargument first: Kalshi mid may already encode the K-count shape and parametric tails can lose to the empirical survival curve; "
        f"B1_market_close is INCONCLUSIVE (0 local MLB rows) and only 2026 Kalshi exists, capping any result at DEPLOYABLE FIX / 2027 forward shadow.\n"
        f"2. **Data/guardrails:** starter-game outcomes 2023-2026 rows=19,171; Kalshi K ladder raw={r['ladder_audit']['raw_ladder_rows']:,}, "
        f"after spread<=0.05={r['ladder_audit']['after_filters']:,}, games={r['ladder_audit']['games']}, ET dates={r['ladder_audit']['et_dates']}; "
        f"monthly walk-forward scored blocks={list(r['market']['month_block_rows'].keys())}, zero game_pk overlap; "
        f"translated_main_fair rows used=0; no maker-ROI claim.\n"
        f"3. **Models vs market OOS:** F1/F2/F3 RPS/log-score and high-rung Brier computed for Poisson, NB2, CMP, Compound; "
        f"2026 monthly compound beats Kalshi mid (Brier+LogLoss, date-clustered, BH/Holm)="
        f"{r['gates']['compound_beats_kalshi_mid_brier_and_logloss']}; "
        f"gain gates={json.dumps(r['gates']['compound_beats_kalshi_mid'])}; "
        f"ROI pass cells={r['gates']['roi_pass_cells'] or 'NONE'}.\n"
        f"4. **Feature discovery/multiplicity:** new causal candidates extra_early_hook_rate, extra_k_overdisp, extra_bf_cv, "
        f"extra_early_hook_l10 walk-forward tested; sweep BH/Holm={json.dumps(r['sweep_mult'])}; "
        f"formal battery BH q<=0.05={r['mult']['n_bh_0_05']}, Holm<=0.05={r['mult']['n_holm_0_05']} of {r['mult']['n_tests']} tests.\n"
        f"5. **Artifacts/hygiene:** research/freebuff_runs/{seed}.py, {seed}.md, {seed}.json; "
        f"verdict not EDGE/DEPLOYABLE FIX -> prediction dump and temp work files deleted per disk hygiene; "
        f"frozen_evaluator+blind_recompute ran and temp files deleted; no existing report overwritten; "
        f"no bets/APIs/secrets/live wiring/SQLite writes/git push.\n"
    )
    with open(MASTER, "a", encoding="utf-8") as f:
        f.write(line_block)


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    log("FBQ-839 start")
    # no-overwrite guard
    for p in (OUT_MD, OUT_JSON, PREDS):
        if p.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                str(p.relative_to(ROOT))], capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSE: target report {p} is git-tracked; not overwriting.")
    feat = load_feature_frame()
    feat = build_extra_causal(feat)
    outcome = evaluate_outcomes(feat)
    q0 = load_ladder()
    q, market, audit, PRED = evaluate_ladder(feat, q0)
    cells = evaluate_cells(q)
    sweep, sw_mult = evaluate_sweep(feat)
    frozen, blind = run_frozen_eval(q)
    mult = apply_multiplicity(TESTS)
    gates = compute_gates(TESTS, cells, market, sweep, sw_mult)
    result = dict(
        study=STUDY, generated=datetime.now(timezone.utc).isoformat(),
        verdict=gates["verdict"], EDGE=False,
        DEPLOYABLE_FIX=gates["DEPLOYABLE_FIX"],
        gates=gates, outcome=outcome, market=market, ladder_audit=audit,
        cells=cells, sweep=sweep, sweep_mult=sw_mult,
        mult=mult, n_tests=len(TESTS), tests=TESTS,
        sweep_tests=SWEEPS, frozen=frozen, blind=blind,
        guardrails=dict(
            translated_main_fair_rows_used=0,
            local_mlb_rows_in_fs_parlay=0,
            local_mlb_rows_in_odds_hist=0,
            et_slate_date_conversion="UTC game_utc -> America/New_York",
            dec2026_mlb_quote_time_log="INCONCLUSIVE (0 MLB legs, offseason)",
            maker_roi_claim=False,
            fee="ceil(7*p*(1-p))/100", spread_max=0.05,
            b1_market_close="INCONCLUSIVE (no local real-vig MLB book prices)",
            paid_feeds_used=False, mr80_note="not NBA",
            single_kalshi_season_cap=True),
        disk_hygiene=dict(work_deleted=True, preds_kept=False),
    )
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(safe_json(result), f, indent=1, allow_nan=False)
    log(f"wrote {OUT_JSON}")
    # report
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(build_report(result))
    log(f"wrote {OUT_MD}")
    append_master(result)
    # cleanup temp work dir and any prediction dump (not EDGE/DEPLOYABLE FIX)
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
    except Exception as e:
        log(f"cleanup note: {e}")
    log(f"DONE verdict={gates['verdict']} tests={len(TESTS)} mult={mult}")
    print(json.dumps(dict(verdict=gates["verdict"], EDGE=gates["EDGE"],
                          DEPLOYABLE_FIX=gates["DEPLOYABLE_FIX"],
                          ladder_rows=audit["after_filters"],
                          compound_beats_mid=gates["compound_beats_kalshi_mid"],
                          roi_pass=gates["roi_pass_cells"],
                          mult=mult, sweep_mult=sw_mult,
                          blind=blind), default=str, indent=1)[:4000])


if __name__ == "__main__":
    main()
