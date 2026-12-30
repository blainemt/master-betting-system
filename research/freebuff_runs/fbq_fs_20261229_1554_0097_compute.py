#!/usr/bin/env python3
"""FBQ-FS-20261229-1554-0097: Same-player NBA points + threes joint overs (refill v2).

Agent37 compute. Reads AGENT37_INPUT_DIR (hist_pairs.parquet, f3_pairs.parquet,
meta.json) and writes compact results.json, multiple_testing_ledger.csv,
calibration_summary.csv, calibration_bins_oo.csv and calibration_bins_2x2.csv
to AGENT37_OUTPUT_DIR. No raw prediction dumps are written.

Tests (all new tests counted in one multiple-testing ledger):
 1) Core lift replication + new directional near-miss subsets and inverse side.
 2) Calibration: train-fitted constant log-lift dependence model vs independence.
 3) Coherent full 2x2 joint-distribution models (odds-ratio lift, Gaussian
    copula) trained on train fold, evaluated OOS on multiclass Brier/logloss.
 4) Strictly-prior player co-hit history features (OOS logistic recalibration).
 5) F3-internal temporal split with pregame timing/spread features.
 6) Stratified descriptive lift: books/minutes/rest (F1/F2) and F3 timing/spread.
 7) Player split-half persistence of co-hit residual + within-date placebo
    permutation test of the dependence.
"""
from __future__ import annotations

import json
import math
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
STUDY = "FBQ-FS-20261229-1554-0097"
MAX_DATE = "2026-12-26"
B = 2000
SEED = 202612291554
T0 = time.time()

MARKET_FEATURES = {
    "mkt_line_tpm": "threes line level (pregame)",
    "mkt_line_pts": "points line level (pregame)",
    "mkt_logit_gap": "abs(logit p_pts - logit p_tpm) (pregame marginal balance)",
    "mkt_min_marg": "min(p_pts, p_tpm) (pregame weaker-leg probability)",
    "mkt_prod_level": "p_pts * p_tpm (pregame marginal product level)",
}
CONTEXT_FEATURES = {
    "ctx_prior_m10_pts": "player prior-10-game mean points (strictly prior box)",
    "ctx_prior_m10_tpm": "player prior-10-game mean threes made (strictly prior box)",
    "ctx_prior_m10_min": "player prior-10-game mean minutes (strictly prior box)",
    "ctx_rest_days": "days since player's previous played game (strictly prior box)",
    "ctx_prior_starter_rate10": "player prior-10-game starter fraction (strictly prior box)",
    "ctx_books_min": "minimum book count across the two prop lines (pregame)",
}
PLAYER_HISTORY_FEATURES = {
    "ctx_prior10_cohit_resid": "player prior-10-game mean of (joint OO hit - p_pts*p_tpm), strictly prior paired games",
    "ctx_prior_all_cohit_resid": "player expanding prior mean of joint OO residual, min 5 prior paired games",
    "ctx_prior10_oo_rate": "player prior-10-game observed joint OO hit rate",
    "ctx_prior_all_lift": "player expanding prior observed joint OO rate / mean p_pts*p_tpm",
    "ctx_prior10_y_corr": "player prior-10-game correlation of y_pts and y_tpm",
    "ctx_n_prior_pairs": "number of strictly-prior paired games for the player",
}
F3_TIMING_FEATURES = {
    "f3_min_to_tip": "min minutes_to_tip across the two legs (pregame snapshot)",
    "f3_spr_max": "max yes ask-bid spread across the two legs (pregame)",
    "f3_rung_dist_sum": "sum of abs(mid_yes - 0.5) across the two legs (pregame)",
}


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    return o


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -40, 40)
    return 1.0 / (1.0 + np.exp(-z))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece(y, p, n_bins=10):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    bins = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(p, bins[1:-1], right=False), 0, n_bins - 1)
    out = 0.0
    for k in range(n_bins):
        m = idx == k
        if not np.any(m):
            continue
        out += abs(y[m].mean() - p[m].mean()) * m.mean()
    return float(out)


def calib_slope_intercept(y, p):
    y = np.asarray(y, float)
    x = logit(p)
    X = np.column_stack([np.ones(len(x)), x])
    beta = np.zeros(2)
    for _ in range(60):
        pr = sigmoid(X @ beta)
        w = np.clip(pr * (1 - pr), 1e-8, None)
        H = X.T @ (w[:, None] * X) + 1e-6 * np.eye(2)
        g = X.T @ (y - pr)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            break
        beta += step
        if np.max(np.abs(step)) < 1e-7:
            break
    return float(beta[0]), float(beta[1])


def cluster_lift_boot(df, y, a, b, qprod, cluster_col, seed, B=B):
    codes, uniq = pd.factorize(df[cluster_col].astype(str), sort=True)
    K = len(uniq)
    if K < 2:
        return None
    y = np.asarray(y, float)
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    qprod = np.asarray(qprod, float)
    ones = np.ones(len(y))
    sums = np.column_stack([
        np.bincount(codes, weights=y, minlength=K),
        np.bincount(codes, weights=a, minlength=K),
        np.bincount(codes, weights=b, minlength=K),
        np.bincount(codes, weights=ones, minlength=K),
        np.bincount(codes, weights=qprod, minlength=K),
    ])
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)
    agg = counts @ sums
    n_b = agg[:, 3]
    den = agg[:, 1] * agg[:, 2]
    ok = (n_b > 0) & (den > 0)
    lift_obs_b = np.full(B, np.nan)
    lift_obs_b[ok] = agg[ok, 0] * n_b[ok] / den[ok]
    qden = agg[:, 4]
    ok2 = (n_b > 0) & (qden > 0)
    lift_mkt_b = np.full(B, np.nan)
    lift_mkt_b[ok2] = agg[ok2, 0] / qden[ok2]
    return {
        "K": int(K),
        "lift_obs_b": lift_obs_b,
        "lift_mkt_b": lift_mkt_b,
        "n_boot_ok": int(np.isfinite(lift_obs_b).sum()),
    }


def lift_stats(df, y, a, b, q1, q2, direction, seed):
    y = np.asarray(y, float)
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    q1 = np.asarray(q1, float)
    q2 = np.asarray(q2, float)
    qprod = q1 * q2
    n = len(y)
    out = {"n": int(n)}
    if "date" in df.columns:
        out["n_dates"] = int(df["date"].astype(str).nunique())
    if "gid" in df.columns:
        out["n_gids"] = int(df["gid"].astype(str).nunique())
    if n == 0:
        out.update({"insufficient_n_lt30": True})
        return out
    ma, mb = float(a.mean()), float(b.mean())
    mj = float(y.mean())
    mq = float(qprod.mean())
    prod_marg = ma * mb
    out.update({
        "joint_rate": mj,
        "marg_a_rate": ma,
        "marg_b_rate": mb,
        "product_marginals": prod_marg,
        "market_product_mean": mq,
        "lift_obs": float(mj / prod_marg) if prod_marg > 0 else None,
        "lift_vs_market": float(mj / mq) if mq > 0 else None,
    })
    if n < 30:
        out.update({
            "insufficient_n_lt30": True, "p_dir": None, "p_two": None,
            "p_dir_date": None, "p_dir_gid": None, "p_two_date": None, "p_two_gid": None,
        })
        return out

    p_date = p_gid = p_two_date = p_two_gid = None
    ci_obs = {"date": [None, None], "gid": [None, None]}
    ci_mkt = {"date": [None, None], "gid": [None, None]}
    for scheme, col in [("date", "date"), ("gid", "gid")]:
        if col not in df.columns:
            continue
        res = cluster_lift_boot(df, y, a, b, qprod, col, seed + (1 if scheme == "date" else 2))
        if res is None:
            continue
        lo = res["lift_obs_b"][np.isfinite(res["lift_obs_b"])]
        lm = res["lift_mkt_b"][np.isfinite(res["lift_mkt_b"])]
        if len(lo) >= 10:
            ci_obs[scheme] = [float(np.percentile(lo, 2.5)), float(np.percentile(lo, 97.5))]
            p_pos = (1 + np.sum(lo <= 1.0)) / (len(lo) + 1)
            p_neg = (1 + np.sum(lo >= 1.0)) / (len(lo) + 1)
            p_two = min(1.0, 2.0 * min(p_pos, p_neg))
            p_dir = p_pos if direction == "positive" else p_neg
            if scheme == "date":
                p_date, p_two_date = float(p_dir), float(p_two)
            else:
                p_gid, p_two_gid = float(p_dir), float(p_two)
        if len(lm) >= 10:
            ci_mkt[scheme] = [float(np.percentile(lm, 2.5)), float(np.percentile(lm, 97.5))]

    out.update({
        "lift_ci_low_date": ci_obs["date"][0], "lift_ci_high_date": ci_obs["date"][1],
        "lift_ci_low_gid": ci_obs["gid"][0], "lift_ci_high_gid": ci_obs["gid"][1],
        "lift_mkt_ci_low_date": ci_mkt["date"][0], "lift_mkt_ci_high_date": ci_mkt["date"][1],
        "lift_mkt_ci_low_gid": ci_mkt["gid"][0], "lift_mkt_ci_high_gid": ci_mkt["gid"][1],
        "p_dir_date": p_date, "p_dir_gid": p_gid,
        "p_dir": max(p_date, p_gid) if (p_date is not None and p_gid is not None) else None,
        "p_two_date": p_two_date, "p_two_gid": p_two_gid,
        "p_two": max(p_two_date, p_two_gid) if (p_two_date is not None and p_two_gid is not None) else None,
        "insufficient_n_lt30": False,
    })
    return out


def fit_log_lift(p_ind, y):
    x = logit(p_ind)
    y = np.asarray(y, float)
    c = 0.0
    for _ in range(80):
        pr = sigmoid(x + c)
        g = np.sum(y - pr)
        h = np.sum(pr * (1 - pr))
        if h <= 1e-9:
            break
        step = g / h
        c += step
        if abs(step) < 1e-8:
            break
    return float(c)


def fit_logit_model(X, y, lam=1.0):
    """Ridge-stabilized logistic regression; penalize non-intercept columns."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, k = X.shape
    w = np.zeros(k)
    pen = np.ones(k)
    pen[0] = 0.0
    for _ in range(60):
        z = np.clip(X @ w, -40, 40)
        p = sigmoid(z)
        W = np.clip(p * (1 - p), 1e-8, None)
        g = X.T @ (y - p) - (lam / n) * (pen * w)
        H = X.T @ (W[:, None] * X) + (lam / n) * np.diag(pen) + 1e-8 * np.eye(k)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            break
        w += step
        if np.max(np.abs(step)) < 1e-7:
            break
    return w


_erf_vec = np.frompyfunc(math.erf, 1, 1)


def norm_cdf(x):
    x = np.asarray(x, float)
    return 0.5 * (1.0 + _erf_vec(x / math.sqrt(2.0)).astype(float))


def norm_ppf(p):
    """Acklam's inverse standard normal CDF approximation."""
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow, phigh = 0.02425, 1 - 0.02425
    out = np.empty_like(p)
    m = p < plow
    q = np.sqrt(-2 * np.log(p[m]))
    out[m] = (((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / \
             ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1)
    m2 = p > phigh
    q = np.sqrt(-2 * np.log(1 - p[m2]))
    out[m2] = -(((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / \
              ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1)
    m3 = ~(m | m2)
    q = p[m3] - 0.5
    r = q * q
    out[m3] = (((((a[0]*r + a[1])*r + a[2])*r + a[3])*r + a[4])*r + a[5]) * q / \
              (((((b[0]*r + b[1])*r + b[2])*r + b[3])*r + b[4])*r + 1)
    return out


_GL_X, _GL_W = np.polynomial.legendre.leggauss(24)


def bvn_cdf(a, b, rho):
    """Standard bivariate normal CDF via Plackett's identity + Gauss-Legendre."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    base = norm_cdf(a) * norm_cdf(b)
    if abs(rho) < 1e-12:
        return base
    t = 0.5 * rho * (_GL_X + 1.0)
    w = 0.5 * rho * _GL_W
    tt = t[None, :]
    a2 = a[:, None] ** 2
    b2 = b[:, None] ** 2
    ab = a[:, None] * b[:, None]
    om = 1.0 - tt * tt
    expo = -(a2 - 2.0 * tt * ab + b2) / (2.0 * om)
    dens = np.exp(expo) / (2.0 * math.pi * np.sqrt(om))
    return np.clip(base + dens @ w, 0.0, 1.0)


def solve_p11(p1, p2, or_):
    """Joint P(1,1) with fixed marginals p1,p2 and odds ratio or_."""
    p1 = np.clip(np.asarray(p1, float), 1e-6, 1 - 1e-6)
    p2 = np.clip(np.asarray(p2, float), 1e-6, 1 - 1e-6)
    if abs(or_ - 1.0) < 1e-9:
        return p1 * p2
    a = 1.0 - or_
    b = (1.0 - p1 - p2) + or_ * (p1 + p2)
    c = -or_ * p1 * p2
    disc = np.clip(b * b - 4.0 * a * c, 0.0, None)
    sq = np.sqrt(disc)
    r1 = (-b + sq) / (2.0 * a)
    r2 = (-b - sq) / (2.0 * a)
    lo = np.maximum(0.0, p1 + p2 - 1.0)
    hi = np.minimum(p1, p2)
    ok1 = (r1 >= lo - 1e-9) & (r1 <= hi + 1e-9)
    p11 = np.where(ok1, r1, r2)
    return np.clip(p11, lo, hi)


def cells_from_p11(p1, p2, p11):
    """Coherent 2x2 cell probability matrix, order [00, 01, 10, 11]."""
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    p11 = np.asarray(p11, float)
    p11 = np.clip(p11, np.maximum(0.0, p1 + p2 - 1.0), np.minimum(p1, p2))
    p00 = 1.0 - p1 - p2 + p11
    p01 = p2 - p11
    p10 = p1 - p11
    P = np.column_stack([p00, p01, p10, p11])
    P = np.clip(P, 1e-7, None)
    return P / P.sum(axis=1, keepdims=True)


def class_index(a, b):
    return (2 * np.asarray(a, int) + np.asarray(b, int))


def row_brier_multiclass(y_cls, P):
    n = len(y_cls)
    oh = np.zeros((n, 4))
    oh[np.arange(n), y_cls] = 1.0
    return np.sum((oh - P) ** 2, axis=1)


def multiclass_metrics(y_cls, P):
    rb = row_brier_multiclass(y_cls, P)
    probs = P[np.arange(len(y_cls)), y_cls]
    return float(np.mean(rb)), float(-np.mean(np.log(np.clip(probs, 1e-6, 1.0))))


def fit_or(p1, p2, y_cls):
    def nll(log_or):
        or_ = math.exp(log_or)
        P = cells_from_p11(p1, p2, solve_p11(p1, p2, or_))
        return -float(np.mean(np.log(np.clip(P[np.arange(len(y_cls)), y_cls], 1e-9, 1.0))))
    gr = (math.sqrt(5) - 1) / 2
    a, b = -4.0, 4.0
    c = b - gr * (b - a); d = a + gr * (b - a)
    fc, fd = nll(c), nll(d)
    for _ in range(50):
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a); fc = nll(c)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a); fd = nll(d)
    return float(math.exp(0.5 * (a + b)))


def fit_copula_rho(p1, p2, y_cls):
    a_t = norm_ppf(p1)
    b_t = norm_ppf(p2)
    def nll(rho):
        p11 = bvn_cdf(a_t, b_t, rho)
        P = cells_from_p11(p1, p2, p11)
        return -float(np.mean(np.log(np.clip(P[np.arange(len(y_cls)), y_cls], 1e-9, 1.0))))
    gr = (math.sqrt(5) - 1) / 2
    a, b = -0.95, 0.95
    c = b - gr * (b - a); d = a + gr * (b - a)
    fc, fd = nll(c), nll(d)
    for _ in range(30):
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a); fc = nll(c)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a); fd = nll(d)
    return float(0.5 * (a + b))


def cluster_delta_boot(df, diff, cluster_col, seed, B=B):
    codes, uniq = pd.factorize(df[cluster_col].astype(str), sort=True)
    K = len(uniq)
    if K < 2:
        return None
    diff = np.asarray(diff, float)
    ones = np.ones(len(diff))
    sums = np.column_stack([
        np.bincount(codes, weights=diff, minlength=K),
        np.bincount(codes, weights=ones, minlength=K),
    ])
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)
    agg = counts @ sums
    n_b = agg[:, 1]
    ok = n_b > 0
    out = np.full(B, np.nan)
    out[ok] = agg[ok, 0] / n_b[ok]
    return out


def delta_boot_stats(df, diff, seed):
    p_date = p_gid = p_two_date = p_two_gid = None
    ci_date = [None, None]
    ci_gid = [None, None]
    for scheme, col in [("date", "date"), ("gid", "gid")]:
        if col not in df.columns:
            continue
        arr = cluster_delta_boot(df, diff, col, seed + (1 if scheme == "date" else 2))
        if arr is None:
            continue
        arr = arr[np.isfinite(arr)]
        if len(arr) < 10:
            continue
        ci = [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]
        p_pos = (1 + np.sum(arr <= 0.0)) / (len(arr) + 1)   # evidence delta > 0
        p_neg = (1 + np.sum(arr >= 0.0)) / (len(arr) + 1)   # evidence delta < 0
        p_two = min(1.0, 2.0 * min(p_pos, p_neg))
        if scheme == "date":
            p_date, p_two_date, ci_date = float(p_pos), float(p_two), ci
        else:
            p_gid, p_two_gid, ci_gid = float(p_pos), float(p_two), ci
    return {
        "p_dir_date": p_date, "p_dir_gid": p_gid,
        "p_dir": max(p_date, p_gid) if (p_date is not None and p_gid is not None) else None,
        "p_two_date": p_two_date, "p_two_gid": p_two_gid,
        "p_two": max(p_two_date, p_two_gid) if (p_two_date is not None and p_two_gid is not None) else None,
        "ci_low_date": ci_date[0], "ci_high_date": ci_date[1],
        "ci_low_gid": ci_gid[0], "ci_high_gid": ci_gid[1],
    }


def add_side_columns(df, side):
    d = df.copy()
    if side == "OO":
        a = d["y_pts"].to_numpy(float)
        b = d["y_tpm"].to_numpy(float)
        q1 = d["p_pts"].to_numpy(float)
        q2 = d["p_tpm"].to_numpy(float)
    elif side == "UU":
        a = 1.0 - d["y_pts"].to_numpy(float)
        b = 1.0 - d["y_tpm"].to_numpy(float)
        q1 = 1.0 - d["p_pts"].to_numpy(float)
        q2 = 1.0 - d["p_tpm"].to_numpy(float)
    elif side == "OU":
        a = d["y_pts"].to_numpy(float)
        b = 1.0 - d["y_tpm"].to_numpy(float)
        q1 = d["p_pts"].to_numpy(float)
        q2 = 1.0 - d["p_tpm"].to_numpy(float)
    elif side == "UO":
        a = 1.0 - d["y_pts"].to_numpy(float)
        b = d["y_tpm"].to_numpy(float)
        q1 = 1.0 - d["p_pts"].to_numpy(float)
        q2 = d["p_tpm"].to_numpy(float)
    else:
        raise ValueError(side)
    d["_a"] = a
    d["_b"] = b
    d["_y"] = a * b
    d["_q1"] = q1
    d["_q2"] = q2
    return d


def make_adj_frame(df, mode):
    if mode == "main":
        return df.copy()
    d = df.copy()
    pp = "prev_p_pts" if "prev_p_pts" in d.columns else "prev_p_over_pts"
    pt = "prev_p_tpm" if "prev_p_tpm" in d.columns else "prev_p_over_tpm"
    np_ = "next_p_pts" if "next_p_pts" in d.columns else "next_p_over_pts"
    nt = "next_p_tpm" if "next_p_tpm" in d.columns else "next_p_over_tpm"
    if mode == "adj_lower":
        d = d[d["has_adj_lower_both"]].copy()
        d["line_pts"] = d["prev_line_pts"]
        d["line_tpm"] = d["prev_line_tpm"]
        d["p_pts"] = d[pp]
        d["p_tpm"] = d[pt]
    elif mode == "adj_upper":
        d = d[d["has_adj_upper_both"]].copy()
        d["line_pts"] = d["next_line_pts"]
        d["line_tpm"] = d["next_line_tpm"]
        d["p_pts"] = d[np_]
        d["p_tpm"] = d[nt]
    else:
        raise ValueError(mode)
    d["y_pts"] = (d["actual_pts"] > d["line_pts"]).astype(int)
    d["y_tpm"] = (d["actual_tpm"] > d["line_tpm"]).astype(int)
    return d


def compute_feature_columns(df):
    d = df.copy()
    p1 = np.clip(d["p_pts"].to_numpy(float), 1e-6, 1 - 1e-6)
    p2 = np.clip(d["p_tpm"].to_numpy(float), 1e-6, 1 - 1e-6)
    d["mkt_line_tpm"] = d["line_tpm"].to_numpy(float)
    d["mkt_line_pts"] = d["line_pts"].to_numpy(float)
    d["mkt_logit_gap"] = np.abs(logit(p1) - logit(p2))
    d["mkt_min_marg"] = np.minimum(p1, p2)
    d["mkt_prod_level"] = p1 * p2
    aliases = {
        "ctx_prior_m10_pts": "prior_m10_pts",
        "ctx_prior_m10_tpm": "prior_m10_tpm",
        "ctx_prior_m10_min": "prior_m10_min",
        "ctx_rest_days": "rest_days",
        "ctx_prior_starter_rate10": "prior_starter_rate10",
        "ctx_books_min": "books_min",
        "ctx_prior10_cohit_resid": "prior10_cohit_resid",
        "ctx_prior_all_cohit_resid": "prior_all_cohit_resid",
        "ctx_prior10_oo_rate": "prior10_oo_rate",
        "ctx_prior_all_lift": "prior_all_lift",
        "ctx_prior10_y_corr": "prior10_y_corr",
        "ctx_n_prior_pairs": "n_prior_pairs",
        "f3_min_to_tip": "min_to_tip",
        "f3_spr_max": "spr_max",
        "f3_rung_dist_sum": "rung_dist_sum",
    }
    for c, src in aliases.items():
        if src in d.columns:
            d[c] = pd.to_numeric(d[src], errors="coerce").to_numpy(float)
        else:
            d[c] = np.nan
    return d


def bh_holm(p):
    m = len(p)
    q_bh = np.full(m, np.nan)
    q_holm = np.full(m, np.nan)
    valid = np.isfinite(p)
    if valid.any():
        pv = p[valid]
        order = np.argsort(pv)
        ps = pv[order]
        k = len(ps)
        qs = ps * k / np.arange(1, k + 1)
        qs = np.minimum.accumulate(qs[::-1])[::-1]
        qs = np.minimum(qs, 1.0)
        adj = np.empty(k)
        adj[order] = qs
        q_bh[np.where(valid)[0]] = adj
        hold = ps * (k - np.arange(k))
        hold = np.maximum.accumulate(hold)
        hold = np.minimum(hold, 1.0)
        adjh = np.empty(k)
        adjh[order] = hold
        q_holm[np.where(valid)[0]] = adjh
    return np.clip(q_bh, 0, 1), np.clip(q_holm, 0, 1)


def main():
    candidates = [IN_DIR] + [p for p in IN_DIR.iterdir() if p.is_dir()]
    base = next((p for p in candidates if (p / "meta.json").exists()), IN_DIR)
    log(f"input base: {base}")
    with open(base / "meta.json") as fh:
        meta = json.load(fh)
    hist = pd.read_parquet(base / "hist_pairs.parquet")
    f3 = pd.read_parquet(base / "f3_pairs.parquet")
    log(f"loaded inputs: hist={len(hist):,} f3={len(f3):,}")
    hist = compute_feature_columns(hist)
    f3 = compute_feature_columns(f3)

    season = hist["season"].astype(str)

    def fold_masks(fold):
        if fold == "F1":
            tr = season == "2023-24"
            te = season == "2024-25"
        elif fold == "F2":
            tr = season.isin(["2023-24", "2024-25"])
            te = season == "2025-26"
        else:
            raise ValueError(fold)
        return tr.to_numpy(), te.to_numpy()

    def fold_frames(fold):
        if fold == "F3":
            return hist.copy(), f3.copy()
        tr, te = fold_masks(fold)
        return hist[tr].copy(), hist[te].copy()

    # ------------------------------------------------------------------
    # 1) Core lift variants
    # ------------------------------------------------------------------
    variants = []
    for fold in ["F1", "F2"]:
        tr, te = fold_masks(fold)
        base_te = hist[te].copy()
        for lm, fn in [("main", lambda d: d.copy()),
                       ("adj_lower", lambda d: make_adj_frame(d, "adj_lower")),
                       ("adj_upper", lambda d: make_adj_frame(d, "adj_upper"))]:
            sub = fn(base_te)
            for side in ["OO", "UU", "OU", "UO"]:
                variants.append((fold, lm, "all", side, sub.copy()))
        nm_any = base_te[base_te["near_miss_any"]].copy()
        nm_miss = base_te[base_te["near_miss_missed_over"]].copy()
        for side in ["OO", "UU", "OU", "UO"]:
            variants.append((fold, "near_miss_any", "near_miss_any", side, nm_any.copy()))
        variants.append((fold, "near_miss_missed_over", "near_miss_missed_over", "UU", nm_miss.copy()))
        # NEW directional near-miss and inverse-side subsets
        nm_ho = base_te[base_te["near_miss_hit_over"]].copy()
        variants.append((fold, "near_miss_hit_over", "near_miss_hit_over", "OO", nm_ho.copy()))
        nm_mo1 = base_te[base_te["near_miss_missed_over_exact1"]].copy()
        variants.append((fold, "near_miss_missed_over_exact1", "near_miss_missed_over_exact1", "UU", nm_mo1.copy()))
        nm_both = base_te[base_te["near_miss_both_legs"]].copy()
        for side in ["OO", "UU", "OU", "UO"]:
            variants.append((fold, "near_miss_both_legs", "near_miss_both_legs", side, nm_both.copy()))
        nm_15 = base_te[base_te["near_miss_15_any"]].copy()
        for side in ["OO", "UU", "OU", "UO"]:
            variants.append((fold, "near_miss_15_any", "near_miss_15_any", side, nm_15.copy()))

    for lm, fn in [("main", lambda d: d.copy()),
                   ("adj_lower", lambda d: make_adj_frame(d, "adj_lower")),
                   ("adj_upper", lambda d: make_adj_frame(d, "adj_upper"))]:
        sub = fn(f3)
        for side in ["OO", "UU", "OU", "UO"]:
            variants.append(("F3", lm, "all", side, sub.copy()))
    nm_any = f3[f3["near_miss_any"]].copy()
    nm_miss = f3[f3["near_miss_missed_over"]].copy()
    for side in ["OO", "UU", "OU", "UO"]:
        variants.append(("F3", "near_miss_any", "near_miss_any", side, nm_any.copy()))
    variants.append(("F3", "near_miss_missed_over", "near_miss_missed_over", "UU", nm_miss.copy()))
    nm_ho = f3[f3["near_miss_hit_over"]].copy()
    variants.append(("F3", "near_miss_hit_over", "near_miss_hit_over", "OO", nm_ho.copy()))
    nm_mo1 = f3[f3["near_miss_missed_over_exact1"]].copy()
    variants.append(("F3", "near_miss_missed_over_exact1", "near_miss_missed_over_exact1", "UU", nm_mo1.copy()))
    nm_both = f3[f3["near_miss_both_legs"]].copy()
    for side in ["OO", "UU", "OU", "UO"]:
        variants.append(("F3", "near_miss_both_legs", "near_miss_both_legs", side, nm_both.copy()))
    nm_15 = f3[f3["near_miss_15_any"]].copy()
    for side in ["OO", "UU", "OU", "UO"]:
        variants.append(("F3", "near_miss_15_any", "near_miss_15_any", side, nm_15.copy()))

    log(f"running {len(variants)} core lift variants")
    ledger = []
    for idx, (fold, lm, subset, side, sub) in enumerate(variants):
        d = add_side_columns(sub, side)
        st = lift_stats(d, d["_y"], d["_a"], d["_b"], d["_q1"], d["_q2"],
                        "positive" if side in ("OO", "UU") else "negative",
                        SEED + idx * 10)
        row = {
            "test_id": f"LIFT_{fold}_{lm}_{subset}_{side}",
            "test_type": "lift", "family": "core_lift",
            "fold": fold, "line_mode": lm, "subset": subset, "side": side,
            "direction": "positive" if side in ("OO", "UU") else "negative",
            "stratum": "", "feature": "", "note": "observed joint vs product of observed marginals",
        }
        row.update(st)
        ledger.append(row)

    # ------------------------------------------------------------------
    # 2) Calibration: constant log-lift dependence vs independence
    # ------------------------------------------------------------------
    cal_rows = []
    const_model_cache = {}
    for fold in ["F1", "F2", "F3"]:
        train_frame, test_frame = fold_frames(fold)
        log(f"calibration const-lift {fold}: train={len(train_frame):,} test={len(test_frame):,}")
        for side in ["OO", "UU"]:
            tr_d = add_side_columns(train_frame, side)
            te_d = add_side_columns(test_frame, side)
            y_tr = tr_d["_y"].to_numpy(float)
            p_ind_tr = np.clip(tr_d["_q1"].to_numpy(float) * tr_d["_q2"].to_numpy(float), 1e-5, 1 - 1e-5)
            c = fit_log_lift(p_ind_tr, y_tr)
            p_ind_te = np.clip(te_d["_q1"].to_numpy(float) * te_d["_q2"].to_numpy(float), 1e-5, 1 - 1e-5)
            y_te = te_d["_y"].to_numpy(float)
            p_dep_te = np.clip(sigmoid(logit(p_ind_te) + c), 1e-5, 1 - 1e-5)
            diff = (y_te - p_ind_te) ** 2 - (y_te - p_dep_te) ** 2
            bs = delta_boot_stats(te_d, diff, SEED + 90000 + len(ledger) * 10)
            i_ind, s_ind = calib_slope_intercept(y_te, p_ind_te)
            i_dep, s_dep = calib_slope_intercept(y_te, p_dep_te)
            st = {
                "fold": fold, "side": side,
                "n_train": int(len(te_d)) if False else int(len(tr_d)),
                "n_test": int(len(te_d)),
                "n_dates": int(te_d["date"].astype(str).nunique()),
                "n_gids": int(te_d["gid"].astype(str).nunique()),
                "log_lift_c": c,
                "obs_joint": float(y_te.mean()),
                "mean_p_ind": float(p_ind_te.mean()),
                "mean_p_dep": float(p_dep_te.mean()),
                "brier_ind": brier(y_te, p_ind_te),
                "brier_dep": brier(y_te, p_dep_te),
                "logloss_ind": logloss(y_te, p_ind_te),
                "logloss_dep": logloss(y_te, p_dep_te),
                "ece_ind": ece(y_te, p_ind_te),
                "ece_dep": ece(y_te, p_dep_te),
                "calib_intercept_ind": i_ind, "calib_slope_ind": s_ind,
                "calib_intercept_dep": i_dep, "calib_slope_dep": s_dep,
                "delta_brier": float(brier(y_te, p_ind_te) - brier(y_te, p_dep_te)),
                "delta_logloss": float(logloss(y_te, p_ind_te) - logloss(y_te, p_dep_te)),
            }
            st.update(bs)
            cal_rows.append(st)
            const_model_cache[(fold, side)] = (c, st)
            ledger.append({
                "test_id": f"CAL_{fold}_main_{side}",
                "test_type": "calibration_const_lift", "family": "calibration_const_lift",
                "fold": fold, "line_mode": "main", "subset": "all", "side": side,
                "direction": "positive", "stratum": "", "feature": "",
                "note": "constant log-lift dependence vs independence (delta Brier > 0 = dependence better)",
                "n": st["n_test"], "n_train": st["n_train"],
                "n_dates": st["n_dates"], "n_gids": st["n_gids"],
                "statistic": "delta_brier_ind_minus_const_dep",
                "estimate": st["delta_brier"], "delta_brier": st["delta_brier"],
                "delta_logloss": st["delta_logloss"],
                "brier_ind": st["brier_ind"], "brier_base": st["brier_ind"], "brier_model": st["brier_dep"],
                "ece_base": st["ece_ind"], "ece_model": st["ece_dep"],
                "log_lift_c": c,
                "p_dir": bs["p_dir"], "p_two": bs["p_two"],
                "p_dir_date": bs["p_dir_date"], "p_dir_gid": bs["p_dir_gid"],
                "p_two_date": bs["p_two_date"], "p_two_gid": bs["p_two_gid"],
                "ci_low_date": bs["ci_low_date"], "ci_high_date": bs["ci_high_date"],
                "ci_low_gid": bs["ci_low_gid"], "ci_high_gid": bs["ci_high_gid"],
            })

    # ------------------------------------------------------------------
    # 3) OOS logistic recalibration (generic) + NEW player-history features
    # ------------------------------------------------------------------
    recal_rows = []

    def run_recal_frames(tr_frame, te_frame, fold, side, feature_names, model_label, family):
        tr_d = add_side_columns(tr_frame, side)
        te_d = add_side_columns(te_frame, side)
        use_cols = [f for f in feature_names if f in tr_d.columns]
        tr_ok = np.ones(len(tr_d), dtype=bool)
        te_ok = np.ones(len(te_d), dtype=bool)
        for f in use_cols:
            tr_ok &= tr_d[f].notna().to_numpy()
            te_ok &= te_d[f].notna().to_numpy()
        tr_d = tr_d[tr_ok].copy()
        te_d = te_d[te_ok].copy()
        n_train, n_test = len(tr_d), len(te_d)
        if n_train < 100 or n_test < 30:
            return None
        y_tr = tr_d["_y"].to_numpy(float)
        y_te = te_d["_y"].to_numpy(float)
        p_ind_tr = np.clip(tr_d["_q1"].to_numpy(float) * tr_d["_q2"].to_numpy(float), 1e-5, 1 - 1e-5)
        p_ind_te = np.clip(te_d["_q1"].to_numpy(float) * te_d["_q2"].to_numpy(float), 1e-5, 1 - 1e-5)
        c = fit_log_lift(p_ind_tr, y_tr)
        p_base = np.clip(sigmoid(logit(p_ind_te) + c), 1e-5, 1 - 1e-5)
        l_tr = logit(p_ind_tr)
        l_te = logit(p_ind_te)
        Z_tr, Z_te = [], []
        for f in use_cols:
            mu = float(tr_d[f].mean())
            sd = float(tr_d[f].std(ddof=0))
            sd = sd if sd > 1e-9 else 1.0
            Z_tr.append((tr_d[f].to_numpy(float) - mu) / sd)
            Z_te.append((te_d[f].to_numpy(float) - mu) / sd)
        X_tr = np.column_stack([np.ones(n_train), l_tr] + Z_tr)
        X_te = np.column_stack([np.ones(n_test), l_te] + Z_te)
        w = fit_logit_model(X_tr, y_tr)
        p_model = np.clip(sigmoid(X_te @ w), 1e-5, 1 - 1e-5)
        b_base = brier(y_te, p_base)
        b_model = brier(y_te, p_model)
        ll_base = logloss(y_te, p_base)
        ll_model = logloss(y_te, p_model)
        e_base = ece(y_te, p_base)
        e_model = ece(y_te, p_model)
        diff = (y_te - p_base) ** 2 - (y_te - p_model) ** 2
        bs = delta_boot_stats(te_d, diff, SEED + 700000 + len(ledger) * 10)
        delta_b = b_base - b_model
        delta_ll = ll_base - ll_model
        row_info = {
            "fold": fold, "side": side, "model": model_label, "family": family,
            "features": "|".join(use_cols),
            "n_train": int(n_train), "n_test": int(n_test),
            "n_dates": int(te_d["date"].astype(str).nunique()),
            "n_gids": int(te_d["gid"].astype(str).nunique()),
            "log_lift_c": c,
            "coef_intercept": float(w[0]), "coef_logit_p_ind": float(w[1]),
            "coef_feature": float(w[2]) if len(w) > 2 and len(use_cols) == 1 else None,
            "coefs": {use_cols[i]: float(w[2 + i]) for i in range(len(use_cols))},
            "brier_base": b_base, "brier_model": b_model,
            "logloss_base": ll_base, "logloss_model": ll_model,
            "ece_base": e_base, "ece_model": e_model,
            "delta_brier": delta_b, "delta_logloss": delta_ll,
            "obs_joint": float(y_te.mean()),
        }
        row_info.update(bs)
        recal_rows.append(row_info)
        ledger.append({
            "test_id": f"RECAL_{fold}_{side}_{model_label}",
            "test_type": "model_recal", "family": family,
            "fold": fold, "line_mode": "main", "subset": "all", "side": side,
            "direction": "positive", "stratum": "",
            "feature": "|".join(use_cols),
            "note": "OOS logistic recalibration vs constant log-lift baseline (delta Brier > 0 = model better)",
            "n": int(n_test), "n_train": int(n_train),
            "n_dates": row_info["n_dates"], "n_gids": row_info["n_gids"],
            "statistic": "delta_brier_const_base_minus_model",
            "estimate": delta_b,
            "delta_brier": delta_b, "delta_logloss": delta_ll,
            "brier_base": b_base, "brier_model": b_model,
            "ece_base": e_base, "ece_model": e_model,
            "log_lift_c": c,
            "coef_intercept": float(w[0]), "coef_logit_p_ind": float(w[1]),
            "coef_feature": row_info["coef_feature"],
            "p_dir": bs["p_dir"], "p_two": bs["p_two"],
            "p_dir_date": bs["p_dir_date"], "p_dir_gid": bs["p_dir_gid"],
            "p_two_date": bs["p_two_date"], "p_two_gid": bs["p_two_gid"],
            "ci_low_date": bs["ci_low_date"], "ci_high_date": bs["ci_high_date"],
            "ci_low_gid": bs["ci_low_gid"], "ci_high_gid": bs["ci_high_gid"],
        })
        return row_info

    for fold in ["F1", "F2", "F3"]:
        tr_f, te_f = fold_frames(fold)
        for side in ["OO", "UU"]:
            for feat in PLAYER_HISTORY_FEATURES:
                run_recal_frames(tr_f, te_f, fold, side, [feat], feat,
                                 "feature_recal_player_history")
            run_recal_frames(tr_f, te_f, fold, side, list(PLAYER_HISTORY_FEATURES.keys()),
                             "comb_player_history", "feature_recal_player_combined")

    # ------------------------------------------------------------------
    # 4) NEW F3-internal temporal split (train first 9 dates, test last 9)
    # ------------------------------------------------------------------
    f3_dates_sorted = sorted(f3["date"].astype(str).unique().tolist())
    split_date = f3_dates_sorted[len(f3_dates_sorted) // 2 - 1]
    f3_tr = f3[f3["date"].astype(str) <= split_date].copy()
    f3_te = f3[f3["date"].astype(str) > split_date].copy()
    log(f"F3 internal split: train_dates<= {split_date} rows={len(f3_tr):,}, test rows={len(f3_te):,}")
    F3_COMBINED = list(F3_TIMING_FEATURES.keys()) + ["mkt_line_pts", "mkt_line_tpm", "mkt_min_marg"]
    for side in ["OO", "UU"]:
        run_recal_frames(f3_tr, f3_te, "F3t", side, [], "free_slope", "f3_internal_recal")
        for feat in F3_TIMING_FEATURES:
            run_recal_frames(f3_tr, f3_te, "F3t", side, [feat], feat, "f3_internal_recal")
        run_recal_frames(f3_tr, f3_te, "F3t", side, F3_COMBINED,
                         "comb_f3_timing_market", "f3_internal_recal")

    # ------------------------------------------------------------------
    # 5) NEW coherent full 2x2 joint-distribution models (OOS)
    # ------------------------------------------------------------------
    joint2x2_rows = []
    for fold in ["F1", "F2", "F3"]:
        tr_frame, te_frame = fold_frames(fold)
        p1_tr = np.clip(tr_frame["p_pts"].to_numpy(float), 1e-6, 1 - 1e-6)
        p2_tr = np.clip(tr_frame["p_tpm"].to_numpy(float), 1e-6, 1 - 1e-6)
        cls_tr = class_index(tr_frame["y_pts"].to_numpy(int), tr_frame["y_tpm"].to_numpy(int))
        or_hat = fit_or(p1_tr, p2_tr, cls_tr)
        rho_hat = fit_copula_rho(p1_tr, p2_tr, cls_tr)
        p1_te = np.clip(te_frame["p_pts"].to_numpy(float), 1e-6, 1 - 1e-6)
        p2_te = np.clip(te_frame["p_tpm"].to_numpy(float), 1e-6, 1 - 1e-6)
        cls_te = class_index(te_frame["y_pts"].to_numpy(int), te_frame["y_tpm"].to_numpy(int))
        P_ind = cells_from_p11(p1_te, p2_te, p1_te * p2_te)
        P_or = cells_from_p11(p1_te, p2_te, solve_p11(p1_te, p2_te, or_hat))
        a_te = norm_ppf(p1_te)
        b_te = norm_ppf(p2_te)
        P_cop = cells_from_p11(p1_te, p2_te, bvn_cdf(a_te, b_te, rho_hat))
        b_ind, ll_ind = multiclass_metrics(cls_te, P_ind)
        b_or, ll_or = multiclass_metrics(cls_te, P_or)
        b_cop, ll_cop = multiclass_metrics(cls_te, P_cop)
        rb_ind = row_brier_multiclass(cls_te, P_ind)
        rb_or = row_brier_multiclass(cls_te, P_or)
        rb_cop = row_brier_multiclass(cls_te, P_cop)
        def cell_rate(cls, c):
            return float(np.mean(np.asarray(cls == c, float)))
        cell_stats = {}
        for c, name in [(0, "UU"), (1, "UO"), (2, "OU"), (3, "OO")]:
            cell_stats[name] = {
                "observed": cell_rate(cls_te, c),
                "ind_mean": float(P_ind[:, c].mean()),
                "or_mean": float(P_or[:, c].mean()),
                "copula_mean": float(P_cop[:, c].mean()),
                "brier_ind": float(np.mean((np.asarray(cls_te == c, float) - P_ind[:, c]) ** 2)),
                "brier_or": float(np.mean((np.asarray(cls_te == c, float) - P_or[:, c]) ** 2)),
                "brier_copula": float(np.mean((np.asarray(cls_te == c, float) - P_cop[:, c]) ** 2)),
            }
        marg_dist = float(max(
            np.max(np.abs((P_or[:, 2] + P_or[:, 3]) - p1_te)),
            np.max(np.abs((P_or[:, 1] + P_or[:, 3]) - p2_te)),
            np.max(np.abs((P_cop[:, 2] + P_cop[:, 3]) - p1_te)),
            np.max(np.abs((P_cop[:, 1] + P_cop[:, 3]) - p2_te)),
        ))
        jrow = {
            "fold": fold,
            "n_train": int(len(tr_frame)), "n_test": int(len(te_frame)),
            "n_dates": int(te_frame["date"].astype(str).nunique()),
            "n_gids": int(te_frame["gid"].astype(str).nunique()),
            "or_hat": or_hat, "log_or_hat": float(math.log(max(1e-9, or_hat))),
            "rho_hat": rho_hat,
            "brier_ind": b_ind, "brier_or": b_or, "brier_copula": b_cop,
            "logloss_ind": ll_ind, "logloss_or": ll_or, "logloss_copula": ll_cop,
            "delta_brier_or_vs_ind": b_ind - b_or,
            "delta_logloss_or_vs_ind": ll_ind - ll_or,
            "delta_brier_copula_vs_ind": b_ind - b_cop,
            "delta_logloss_copula_vs_ind": ll_ind - ll_cop,
            "delta_brier_or_vs_copula": b_cop - b_or,
            "max_marginal_distortion": marg_dist,
            "cell_stats": cell_stats,
        }
        joint2x2_rows.append(jrow)
        for label, diff, model_b, model_ll in [
            ("OR_vs_ind", rb_ind - rb_or, b_or, ll_or),
            ("COPULA_vs_ind", rb_ind - rb_cop, b_cop, ll_cop),
            ("OR_vs_COPULA", rb_cop - rb_or, b_or, ll_or),
        ]:
            bs = delta_boot_stats(te_frame, diff, SEED + 850000 + len(ledger) * 10)
            ledger.append({
                "test_id": f"J2X2_{fold}_{label}",
                "test_type": "joint_2x2_calibration", "family": "joint_2x2_calibration",
                "fold": fold, "line_mode": "main", "subset": "all", "side": "ALL",
                "direction": "positive", "stratum": "", "feature": "",
                "note": "multiclass 2x2 OOS Brier comparison (delta > 0 = first model better)",
                "n": int(len(te_frame)), "n_train": int(len(tr_frame)),
                "n_dates": jrow["n_dates"], "n_gids": jrow["n_gids"],
                "statistic": "delta_multiclass_brier",
                "estimate": float(np.mean(diff)), "delta_brier": float(np.mean(diff)),
                "brier_model": model_b, "logloss_model": model_ll,
                "log_lift_c": float(math.log(max(1e-9, or_hat))),
                "p_dir": bs["p_dir"], "p_two": bs["p_two"],
                "p_dir_date": bs["p_dir_date"], "p_dir_gid": bs["p_dir_gid"],
                "p_two_date": bs["p_two_date"], "p_two_gid": bs["p_two_gid"],
                "ci_low_date": bs["ci_low_date"], "ci_high_date": bs["ci_high_date"],
                "ci_low_gid": bs["ci_low_gid"], "ci_high_gid": bs["ci_high_gid"],
            })
        log(f"2x2 {fold}: OR={or_hat:.3f} rho={rho_hat:.3f} "
            f"Brier ind/or/cop={b_ind:.5f}/{b_or:.5f}/{b_cop:.5f}")

    # ------------------------------------------------------------------
    # 6) NEW stratified descriptive lift: books/minutes/rest + F3 timing
    # ------------------------------------------------------------------
    def context_mask(df, strat, val):
        if strat == "books_min_bin":
            x = pd.to_numeric(df["books_min"], errors="coerce").to_numpy(float)
            return (x <= 1) if val == "1" else (x >= 2)
        if strat == "prior_m10_min_bin":
            x = pd.to_numeric(df["prior_m10_min"], errors="coerce").to_numpy(float)
            return (x <= 30) if val == "<=30" else (x > 30)
        if strat == "rest_bin":
            x = pd.to_numeric(df["rest_days"], errors="coerce").to_numpy(float)
            return (x <= 1) if val == "<=1" else (x >= 2)
        raise ValueError(strat)

    def f3_timing_mask(df, strat, val):
        if strat == "min_to_tip_bin":
            x = pd.to_numeric(df["min_to_tip"], errors="coerce").to_numpy(float)
            return (x <= 30) if val == "<=30" else (x > 30)
        if strat == "spr_max_bin":
            x = pd.to_numeric(df["spr_max"], errors="coerce").to_numpy(float)
            return (x <= 0.02 + 1e-9) if val == "<=0.02" else (x > 0.02 + 1e-9)
        raise ValueError(strat)

    strat_frame_map = {
        "F1": hist[fold_masks("F1")[1]].copy(),
        "F2": hist[fold_masks("F2")[1]].copy(),
        "F3": f3.copy(),
    }
    context_strata = [
        ("books_min_bin", ["1", ">=2"]),
        ("prior_m10_min_bin", ["<=30", ">30"]),
        ("rest_bin", ["<=1", ">=2"]),
    ]
    for fold in ["F1", "F2"]:
        base_df = strat_frame_map[fold]
        for side in ["OO", "UU"]:
            for strat, vals in context_strata:
                for val in vals:
                    m = context_mask(base_df, strat, val)
                    sub = base_df[m].copy()
                    d = add_side_columns(sub, side)
                    if len(d) >= 30:
                        st = lift_stats(d, d["_y"], d["_a"], d["_b"], d["_q1"], d["_q2"],
                                        "positive", SEED + 510000 + len(ledger) * 10)
                    else:
                        st = {"n": int(len(d)), "insufficient_n_lt30": True}
                    row = {
                        "test_id": f"STRATCTX_{fold}_{side}_{strat}_{val}",
                        "test_type": "stratified_lift", "family": "stratified_context",
                        "fold": fold, "line_mode": "main", "subset": "all", "side": side,
                        "direction": "positive", "stratum": f"{strat}={val}", "feature": "",
                        "note": "descriptive lift vs product of observed marginals within pregame context stratum",
                    }
                    if "joint_rate" in st:
                        row["estimate"] = st.get("lift_obs")
                        row["statistic"] = "lift_obs_joint_over_marginal_product"
                    row.update(st)
                    ledger.append(row)

    f3_timing_strata = [
        ("min_to_tip_bin", ["<=30", ">30"]),
        ("spr_max_bin", ["<=0.02", ">0.02"]),
    ]
    for side in ["OO", "UU"]:
        for strat, vals in f3_timing_strata:
            for val in vals:
                m = f3_timing_mask(f3, strat, val)
                sub = f3[m].copy()
                d = add_side_columns(sub, side)
                if len(d) >= 30:
                    st = lift_stats(d, d["_y"], d["_a"], d["_b"], d["_q1"], d["_q2"],
                                    "positive", SEED + 520000 + len(ledger) * 10)
                else:
                    st = {"n": int(len(d)), "insufficient_n_lt30": True}
                row = {
                    "test_id": f"STRATF3T_{side}_{strat}_{val}",
                    "test_type": "stratified_lift", "family": "stratified_f3_timing",
                    "fold": "F3", "line_mode": "main", "subset": "all", "side": side,
                    "direction": "positive", "stratum": f"{strat}={val}", "feature": "",
                    "note": "descriptive lift vs product of observed marginals within F3 timing/spread stratum",
                }
                if "joint_rate" in st:
                    row["estimate"] = st.get("lift_obs")
                    row["statistic"] = "lift_obs_joint_over_marginal_product"
                row.update(st)
                ledger.append(row)

    # ------------------------------------------------------------------
    # 7) NEW player split-half persistence + within-date placebo permutation
    # ------------------------------------------------------------------
    persistence_rows = []
    h = hist.sort_values(["pid", "date", "gid"]).copy()
    h["y_js"] = h["y_pts"] * h["y_tpm"]
    h["p_prod"] = h["p_pts"] * h["p_tpm"]
    h["resid_oo"] = h["y_js"] - h["p_prod"]
    h["y_uu"] = (1.0 - h["y_pts"]) * (1.0 - h["y_tpm"])
    h["p_uu_prod"] = (1.0 - h["p_pts"]) * (1.0 - h["p_tpm"])
    h["resid_uu"] = h["y_uu"] - h["p_uu_prod"]
    h["rn"] = h.groupby("pid").cumcount()
    n_g = h.groupby("pid")["rn"].transform("size")
    h = h[n_g >= 10].copy()
    n_g2 = h.groupby("pid")["rn"].transform("size")
    h["half"] = (h["rn"] >= (n_g2 / 2.0)).astype(int)
    agg = h.groupby(["pid", "half"])[["resid_oo", "resid_uu"]].mean().unstack()
    n_players_pers = int(len(agg))
    rng_p = np.random.default_rng(SEED + 9100)
    B_PERM = 2000
    B_BOOT = 1000
    for col, label_name, stat_name in [
        ("resid_oo", "PERSIST_oo_resid_pearson", "pearson"),
        ("resid_oo", "PERSIST_oo_resid_spearman", "spearman"),
        ("resid_uu", "PERSIST_uu_resid_pearson", "pearson"),
    ]:
        x = agg[(col, 0)].to_numpy(float)
        yv = agg[(col, 1)].to_numpy(float)
        ok = np.isfinite(x) & np.isfinite(yv)
        x, yv = x[ok], yv[ok]
        if stat_name == "spearman":
            xr = pd.Series(x).rank().to_numpy(float)
            yr = pd.Series(yv).rank().to_numpy(float)
        else:
            xr, yr = x, yv
        est = float(np.corrcoef(xr, yr)[0, 1])
        null = np.empty(B_PERM)
        for b in range(B_PERM):
            yp = rng_p.permutation(yr)
            null[b] = np.corrcoef(xr, yp)[0, 1]
        p_two = float((1 + np.sum(np.abs(null) >= abs(est))) / (1 + B_PERM))
        p_dir = float((1 + np.sum(null >= est)) / (1 + B_PERM))
        boots = np.empty(B_BOOT)
        for b in range(B_BOOT):
            ii = rng_p.integers(0, len(xr), len(xr))
            boots[b] = np.corrcoef(xr[ii], yr[ii])[0, 1]
        ci = [float(np.nanpercentile(boots, 2.5)), float(np.nanpercentile(boots, 97.5))]
        persistence_rows.append({
            "test_id": label_name, "metric": stat_name, "col": col,
            "n_players": int(len(x)), "estimate": est,
            "ci_low": ci[0], "ci_high": ci[1],
            "p_dir": p_dir, "p_two": p_two,
        })
        ledger.append({
            "test_id": label_name, "test_type": "player_persistence",
            "family": "player_persistence", "fold": "ALL", "line_mode": "main",
            "subset": "players_ge10_games", "side": "OO" if col == "resid_oo" else "UU",
            "direction": "positive", "stratum": "", "feature": "",
            "note": "split-half player persistence of co-hit residual across players (permutation p)",
            "n": int(len(x)), "n_players": int(len(x)),
            "estimate": est, "statistic": f"split_half_{stat_name}_correlation",
            "p_dir": max(p_dir, 0.0005), "p_two": max(p_two, 0.0005),
            "ci_low_date": ci[0], "ci_high_date": ci[1],
        })
    log(f"persistence players={n_players_pers}: " +
        "; ".join(f"{r['test_id']} r={r['estimate']:+.3f} p_two={r['p_two']:.4f}" for r in persistence_rows))

    placebo_rows = []
    B_PLACEBO = 500
    rng_pl = np.random.default_rng(SEED + 4242)
    for fold in ["F1", "F2", "F3"]:
        _, te_df = fold_frames(fold)
        te_df = te_df.copy()
        yp = te_df["y_pts"].to_numpy(float)
        yt = te_df["y_tpm"].to_numpy(float)
        obs_lift = float(np.mean(yp * yt) / (np.mean(yp) * np.mean(yt)))
        dates_arr = te_df["date"].astype(str).to_numpy()
        uniq_d = np.unique(dates_arr)
        idx_by_d = [np.where(dates_arr == d)[0] for d in uniq_d]
        null = np.empty(B_PLACEBO)
        for b in range(B_PLACEBO):
            ytp = yt.copy()
            for ii in idx_by_d:
                ytp[ii] = yt[rng_pl.permutation(ii)]
            null[b] = float(np.mean(yp * ytp) / (np.mean(yp) * np.mean(ytp)))
        p_placebo = float((1 + np.sum(null >= obs_lift)) / (1 + B_PLACEBO))
        p_placebo = max(p_placebo, 0.0005)
        prow = {
            "fold": fold, "n": int(len(te_df)),
            "obs_lift": obs_lift,
            "null_mean": float(null.mean()),
            "null_p95": float(np.percentile(null, 95)),
            "p_placebo_one_sided": p_placebo,
        }
        placebo_rows.append(prow)
        ledger.append({
            "test_id": f"PLACEBO_{fold}_within_date_shuffle_tpm",
            "test_type": "placebo_permutation", "family": "placebo_permutation",
            "fold": fold, "line_mode": "main", "subset": "all", "side": "OO",
            "direction": "positive", "stratum": "", "feature": "",
            "note": "observed OO lift vs within-ET-date permutation of y_tpm (500 perms)",
            "n": int(len(te_df)), "estimate": obs_lift,
            "statistic": "lift_obs_joint_over_marginal_product",
            "p_dir": p_placebo, "p_two": p_placebo,
        })
        log(f"placebo {fold}: obs_lift={obs_lift:.3f} null_mean={null.mean():.3f} p={p_placebo:.4f}")

    # ------------------------------------------------------------------
    # Ledger multiplicity
    # ------------------------------------------------------------------
    led = pd.DataFrame(ledger)
    for c in ["p_dir", "p_two", "p_dir_date", "p_dir_gid", "p_two_date", "p_two_gid",
              "estimate", "lift_obs", "lift_vs_market", "joint_rate", "marg_a_rate", "marg_b_rate",
              "product_marginals", "market_product_mean"]:
        if c not in led.columns:
            led[c] = np.nan
    p = pd.to_numeric(led["p_dir"], errors="coerce").to_numpy(float)
    led["q_bh"], led["q_holm"] = bh_holm(p)
    p2 = pd.to_numeric(led["p_two"], errors="coerce").to_numpy(float)
    led["q_bh_two"], led["q_holm_two"] = bh_holm(p2)
    for fam in led["family"].dropna().unique():
        m = led["family"] == fam
        qb, qh = bh_holm(pd.to_numeric(led.loc[m, "p_dir"], errors="coerce").to_numpy(float))
        qb2, qh2 = bh_holm(pd.to_numeric(led.loc[m, "p_two"], errors="coerce").to_numpy(float))
        led.loc[m, "q_bh_family"] = qb
        led.loc[m, "q_holm_family"] = qh
        led.loc[m, "q_bh_two_family"] = qb2
        led.loc[m, "q_holm_two_family"] = qh2
    led.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)
    log(f"wrote multiple_testing_ledger.csv rows={len(led)}")

    # ------------------------------------------------------------------
    # Calibration summary + reliability bins
    # ------------------------------------------------------------------
    cal_summary = []
    test_frames = {"F1": hist[fold_masks("F1")[1]].copy(),
                   "F2": hist[fold_masks("F2")[1]].copy(),
                   "F3": f3.copy()}
    for fold, tf in test_frames.items():
        for stat in ["pts", "tpm"]:
            y = tf[f"y_{stat}"].to_numpy(float)
            pp = tf[f"p_{stat}"].to_numpy(float)
            b_int, s_int = calib_slope_intercept(y, pp)
            cal_summary.append({
                "fold": fold, "model": f"marginal_{stat}", "side": "over",
                "n": int(len(y)), "obs_rate": float(y.mean()), "mean_pred": float(pp.mean()),
                "brier": brier(y, pp), "logloss": logloss(y, pp), "ece": ece(y, pp),
                "calib_intercept": b_int, "calib_slope": s_int,
            })
    for row in cal_rows:
        cal_summary.append({
            "fold": row["fold"], "model": f"joint_{row['side']}_const_dep", "side": row["side"],
            "n": row["n_test"], "obs_rate": row["obs_joint"], "mean_pred": row["mean_p_dep"],
            "brier": row["brier_dep"], "logloss": row["logloss_dep"], "ece": row["ece_dep"],
            "calib_intercept": row["calib_intercept_dep"], "calib_slope": row["calib_slope_dep"],
            "log_lift_c": row["log_lift_c"], "brier_ind": row["brier_ind"],
            "logloss_ind": row["logloss_ind"], "ece_ind": row["ece_ind"],
            "calib_intercept_ind": row["calib_intercept_ind"],
            "calib_slope_ind": row["calib_slope_ind"],
            "delta_brier": row["delta_brier"], "delta_logloss": row["delta_logloss"],
            "p_dir": row["p_dir"],
        })
    for row in joint2x2_rows:
        for model_name, b, ll in [("odds_ratio", row["brier_or"], row["logloss_or"]),
                                  ("gauss_copula", row["brier_copula"], row["logloss_copula"])]:
            cal_summary.append({
                "fold": row["fold"], "model": f"joint_2x2_{model_name}", "side": "2x2",
                "n": row["n_test"], "obs_rate": row["cell_stats"]["OO"]["observed"],
                "mean_pred": (row["cell_stats"]["OO"]["or_mean"] if model_name == "odds_ratio"
                              else row["cell_stats"]["OO"]["copula_mean"]),
                "brier": b, "logloss": ll, "ece": None,
                "brier_ind": row["brier_ind"], "logloss_ind": row["logloss_ind"],
                "delta_brier": (row["delta_brier_or_vs_ind"] if model_name == "odds_ratio"
                                else row["delta_brier_copula_vs_ind"]),
                "delta_logloss": (row["delta_logloss_or_vs_ind"] if model_name == "odds_ratio"
                                  else row["delta_logloss_copula_vs_ind"]),
            })
    for row in recal_rows:
        cal_summary.append({
            "fold": row["fold"], "model": f"joint_{row['side']}_{row['model']}",
            "side": row["side"], "n": row["n_test"], "obs_rate": row["obs_joint"],
            "mean_pred": None, "brier": row["brier_model"], "logloss": row["logloss_model"],
            "ece": row["ece_model"], "calib_intercept": None, "calib_slope": None,
            "log_lift_c": row["log_lift_c"], "brier_ind": row["brier_base"],
            "logloss_ind": row["logloss_base"], "ece_ind": row["ece_base"],
            "delta_brier": row["delta_brier"], "delta_logloss": row["delta_logloss"],
            "p_dir": row["p_dir"], "features": row["features"],
        })
    pd.DataFrame(cal_summary).to_csv(OUT_DIR / "calibration_summary.csv", index=False)

    bins_rows = []
    for fold, tf in test_frames.items():
        for side in ["OO", "UU"]:
            d = add_side_columns(tf, side)
            y = d["_y"].to_numpy(float)
            p_ind = np.clip(d["_q1"].to_numpy(float) * d["_q2"].to_numpy(float), 1e-5, 1 - 1e-5)
            c = const_model_cache[(fold, side)][0]
            p_dep = np.clip(sigmoid(logit(p_ind) + c), 1e-5, 1 - 1e-5)
            edges = [0, 0.10, 0.20, 0.30, 0.40, 0.50, 1.0]
            for model_name, pp in [("independence", p_ind), ("const_lift", p_dep)]:
                for i in range(len(edges) - 1):
                    m = (pp >= edges[i]) & (pp < edges[i + 1] if i < len(edges) - 2 else pp <= edges[i + 1])
                    if m.sum() == 0:
                        continue
                    bins_rows.append({
                        "fold": fold, "side": side, "model": model_name,
                        "bin": f"[{edges[i]:.2f},{edges[i+1]:.2f})",
                        "n": int(m.sum()), "mean_pred": float(pp[m].mean()),
                        "observed": float(y[m].mean()),
                        "gap": float(y[m].mean() - pp[m].mean()),
                    })
    pd.DataFrame(bins_rows).to_csv(OUT_DIR / "calibration_bins_oo.csv", index=False)

    bins2_rows = []
    for fold, tf in test_frames.items():
        p1 = np.clip(tf["p_pts"].to_numpy(float), 1e-6, 1 - 1e-6)
        p2 = np.clip(tf["p_tpm"].to_numpy(float), 1e-6, 1 - 1e-6)
        cls = class_index(tf["y_pts"].to_numpy(int), tf["y_tpm"].to_numpy(int))
        jrow = next(r for r in joint2x2_rows if r["fold"] == fold)
        P_ind = cells_from_p11(p1, p2, p1 * p2)
        P_or = cells_from_p11(p1, p2, solve_p11(p1, p2, jrow["or_hat"]))
        P_cop = cells_from_p11(p1, p2, bvn_cdf(norm_ppf(p1), norm_ppf(p2), jrow["rho_hat"]))
        edges = [0, 0.10, 0.20, 0.30, 0.40, 0.50, 1.0]
        for cell_idx, side_name in [(3, "OO"), (0, "UU")]:
            y_cell = (cls == cell_idx).astype(float)
            for mname, P in [("independence", P_ind), ("or_model", P_or), ("copula_model", P_cop)]:
                pp = P[:, cell_idx]
                for i in range(len(edges) - 1):
                    m = (pp >= edges[i]) & (pp < edges[i + 1] if i < len(edges) - 2 else pp <= edges[i + 1])
                    if m.sum() == 0:
                        continue
                    bins2_rows.append({
                        "fold": fold, "side": side_name, "model": mname,
                        "bin": f"[{edges[i]:.2f},{edges[i+1]:.2f})",
                        "n": int(m.sum()), "mean_pred": float(pp[m].mean()),
                        "observed": float(y_cell[m].mean()),
                        "gap": float(y_cell[m].mean() - pp[m].mean()),
                    })
    pd.DataFrame(bins2_rows).to_csv(OUT_DIR / "calibration_bins_2x2.csv", index=False)

    # ------------------------------------------------------------------
    # Fold audit / leakage checks / results JSON
    # ------------------------------------------------------------------
    fold_audit = {}
    for fold in ["F1", "F2"]:
        tr, te = fold_masks(fold)
        tr_g = set(hist.loc[tr, "gid"].astype(str))
        te_g = set(hist.loc[te, "gid"].astype(str))
        fold_audit[fold] = {
            "train_rows": int(tr.sum()), "test_rows": int(te.sum()),
            "train_gids": len(tr_g), "test_gids": len(te_g), "gid_overlap": len(tr_g & te_g),
            "train_dates": [hist.loc[tr, "date"].min(), hist.loc[tr, "date"].max()],
            "test_dates": [hist.loc[te, "date"].min(), hist.loc[te, "date"].max()],
            "train_seasons": sorted(hist.loc[tr, "season"].unique().tolist()),
            "test_seasons": sorted(hist.loc[te, "season"].unique().tolist()),
        }
    f3_g = set(f3["gid"].astype(str))
    fold_audit["F3"] = {
        "train_rows": int(len(hist)), "test_rows": int(len(f3)),
        "train_gids": int(hist["gid"].nunique()), "test_gids": int(f3["gid"].nunique()),
        "gid_overlap": len(set(hist["gid"].astype(str)) & f3_g),
        "train_dates": [hist["date"].min(), hist["date"].max()],
        "test_dates": [f3["date"].min(), f3["date"].max()],
        "train_seasons": sorted(hist["season"].unique().tolist()),
        "test_seasons": sorted(f3["season"].unique().tolist()),
        "note": "F3 train = all historical real-vig consensus main pairs; test = Dec-2026 real Kalshi mid",
    }
    fold_audit["F3t"] = {
        "train_rows": int(len(f3_tr)), "test_rows": int(len(f3_te)),
        "train_gids": int(f3_tr["gid"].nunique()), "test_gids": int(f3_te["gid"].nunique()),
        "gid_overlap": len(set(f3_tr["gid"].astype(str)) & set(f3_te["gid"].astype(str))),
        "train_dates": [str(f3_tr["date"].min()), str(f3_tr["date"].max())],
        "test_dates": [str(f3_te["date"].min()), str(f3_te["date"].max())],
        "note": f"F3-internal temporal split at {split_date} (first/last 9 ET dates)",
    }

    hist_sorted = hist.sort_values(["pid", "date", "gid"])
    first5 = hist_sorted.groupby("pid").head(5)
    leakage_checks = {
        "max_date_allowed": MAX_DATE,
        "hist_max_date": str(hist["date"].max()),
        "f3_max_date": str(f3["date"].max()),
        "hist_rows_after_max_date": int((hist["date"] > MAX_DATE).sum()),
        "f3_rows_after_max_date": int((f3["date"] > MAX_DATE).sum()),
        "f3_minutes_to_tip_min": float(f3["minutes_pts"].min()),
        "f3_minutes_to_tip_max": float(f3["minutes_pts"].max()),
        "f3_pregame_minutes_gt0": bool((f3["minutes_pts"] > 0).all() and (f3["minutes_tpm"] > 0).all()),
        "nov_28_29_rows_hist": int(hist["date"].str.slice(5, 10).isin(["11-28", "11-29"]).sum()),
        "nov_28_29_rows_f3": int(f3["date"].str.slice(5, 10).isin(["11-28", "11-29"]).sum()),
        "et_slate_date_definition": "F3 game_start_utc -> America/New_York before date grouping",
        "prior_features_strictly_prior": "box history shift(1) rolling prior-10 played games; rest_days = diff of prior played date",
        "player_history_features_strictly_prior": "hist: groupby(pid) shift(1) rolling-10/expanding before current game; F3: aggregates over hist pairs only (hist max 2026-04-12 < F3 min 2026-12-03)",
        "hist_same_player_same_date_max_rows": int(hist.groupby(["pid", "date"]).size().max()),
        "hist_first5_rows_prior10_nonnull": int(first5["prior10_cohit_resid"].notna().sum()),
        "hist_first5_rows_n_prior_pairs_max": int(first5["n_prior_pairs"].max()),
        "hist_max_date_strictly_before_f3_min_date": bool(hist["date"].max() < f3["date"].min()),
        "f3_timing_features_pregame_only": "min_to_tip/spr_max/rung_dist_sum from pregame quote rows with minutes_to_tip > 0; spread <= 0.05",
        "f3_min_to_tip_within_game_unique_mean": float(f3.groupby("gid")["min_to_tip"].nunique().mean()),
        "f3_min_to_tip_within_game_std_mean": float(f3.groupby("gid")["min_to_tip"].std().mean()),
        "f3_outcome_match_vs_kalshi_results": meta["f3_build_stats"].get("f3_box_settlement_match"),
        "f3_outcome_match_pts": meta["f3_build_stats"].get("f3_outcome_match_pts"),
        "f3_outcome_match_tpm": meta["f3_build_stats"].get("f3_outcome_match_tpm"),
        "guardrails": meta["guardrails"],
        "gid_overlap_F1_F2_F3": {k: v["gid_overlap"] for k, v in fold_audit.items()},
    }

    lift_led = led[led["test_type"] == "lift"].copy()

    def led_pick(fold, lm, subset, side):
        z = lift_led[(lift_led["fold"] == fold) & (lift_led["line_mode"] == lm) &
                     (lift_led["subset"] == subset) & (lift_led["side"] == side)]
        if len(z) == 0:
            return None
        r = z.iloc[0].to_dict()
        keys = ["test_id", "n", "n_dates", "n_gids", "joint_rate", "marg_a_rate", "marg_b_rate",
                "product_marginals", "market_product_mean", "lift_obs", "lift_vs_market",
                "lift_ci_low_date", "lift_ci_high_date", "lift_ci_low_gid", "lift_ci_high_gid",
                "p_dir", "p_dir_date", "p_dir_gid", "p_two", "q_bh", "q_holm",
                "q_bh_family", "q_holm_family", "insufficient_n_lt30"]
        return sanitize({k: r.get(k) for k in keys})

    main_cells = {fold: {side: led_pick(fold, "main", "all", side) for side in ["OO", "UU", "OU", "UO"]}
                  for fold in ["F1", "F2", "F3"]}
    nm_subsets = ["near_miss_any", "near_miss_missed_over", "near_miss_hit_over",
                  "near_miss_missed_over_exact1", "near_miss_both_legs", "near_miss_15_any"]
    near_miss_cells = {}
    for fold in ["F1", "F2", "F3"]:
        near_miss_cells[fold] = {}
        for lm in nm_subsets:
            for side in ["OO", "UU", "OU", "UO"]:
                r = led_pick(fold, lm, lm, side)
                if r is not None:
                    near_miss_cells[fold][f"{lm}_{side}"] = r
    adj_cells = {}
    for fold in ["F1", "F2", "F3"]:
        adj_cells[fold] = {}
        for lm in ["adj_lower", "adj_upper"]:
            for side in ["OO", "UU", "OU", "UO"]:
                adj_cells[fold][f"{lm}_{side}"] = led_pick(fold, lm, "all", side)

    # stratified summary (context + F3 timing)
    strat_rows = led[led["test_type"] == "stratified_lift"].copy()
    strat_summary = {}
    for _, r in strat_rows.iterrows():
        key = f"{r['family']}|{r['fold']}|{r['side']}|{r['stratum']}"
        strat_summary[key] = sanitize({k: r.get(k) for k in [
            "n", "n_dates", "n_gids", "joint_rate", "product_marginals", "lift_obs",
            "lift_ci_low_date", "lift_ci_high_date", "lift_ci_low_gid", "lift_ci_high_gid",
            "p_dir", "p_two", "q_bh", "q_holm", "q_bh_family", "q_holm_family",
            "insufficient_n_lt30"]})

    # per-family multiplicity counts
    families = {}
    for fam in led["family"].dropna().unique():
        z = led[led["family"] == fam]
        families[fam] = {
            "n_tests": int(len(z)),
            "n_p_dir_finite": int(pd.to_numeric(z["p_dir"], errors="coerce").notna().sum()),
            "bh_sig_dir": int((pd.to_numeric(z["q_bh"], errors="coerce") <= 0.05).sum()),
            "holm_sig_dir": int((pd.to_numeric(z["q_holm"], errors="coerce") <= 0.05).sum()),
            "bh_sig_two": int((pd.to_numeric(z["q_bh_two"], errors="coerce") <= 0.05).sum()),
            "holm_sig_two": int((pd.to_numeric(z["q_holm_two"], errors="coerce") <= 0.05).sum()),
            "bh_sig_dir_family": int((pd.to_numeric(z["q_bh_family"], errors="coerce") <= 0.05).sum()),
            "holm_sig_dir_family": int((pd.to_numeric(z["q_holm_family"], errors="coerce") <= 0.05).sum()),
        }
    mt = {
        "n_tests": int(len(led)),
        "n_bh_sig_dir": int((pd.to_numeric(led["q_bh"], errors="coerce") <= 0.05).sum()),
        "n_holm_sig_dir": int((pd.to_numeric(led["q_holm"], errors="coerce") <= 0.05).sum()),
        "n_bh_sig_two": int((pd.to_numeric(led["q_bh_two"], errors="coerce") <= 0.05).sum()),
        "n_holm_sig_two": int((pd.to_numeric(led["q_holm_two"], errors="coerce") <= 0.05).sum()),
        "families": families,
        "method": "BH and Holm across all ledger rows on one-sided p_dir and two-sided p_two; family-wise BH/Holm also reported",
    }

    recal_led = led[led["test_type"] == "model_recal"].copy()
    recal_summary = []
    for _, r in recal_led.iterrows():
        recal_summary.append(sanitize({k: r.get(k) for k in [
            "test_id", "family", "fold", "side", "feature", "n", "n_train",
            "delta_brier", "delta_logloss", "brier_base", "brier_model",
            "ece_base", "ece_model", "log_lift_c", "coef_intercept",
            "coef_logit_p_ind", "coef_feature", "p_dir", "p_two",
            "ci_low_date", "ci_high_date", "ci_low_gid", "ci_high_gid",
            "q_bh", "q_holm", "q_bh_family", "q_holm_family"]}))

    main_oo = [main_cells[f]["OO"] for f in ["F1", "F2", "F3"]]
    oo_lift_min = min([r["lift_obs"] for r in main_oo if r and r.get("lift_obs") is not None])
    def nm_lifts(subset, sides=("OO", "UU")):
        out = []
        for fold in ["F1", "F2", "F3"]:
            for side in sides:
                r = led_pick(fold, subset, subset, side)
                if r and r.get("lift_obs") is not None:
                    out.append(r["lift_obs"])
        return out
    nm15 = nm_lifts("near_miss_15_any")
    nmboth = nm_lifts("near_miss_both_legs")
    nm_ho_oo = nm_lifts("near_miss_hit_over", ("OO",))
    nm_mo1_uu = nm_lifts("near_miss_missed_over_exact1", ("UU",))
    player_hist_led = led[led["family"].isin(["feature_recal_player_history",
                                              "feature_recal_player_combined"])]
    f3_ires_led = led[led["family"] == "f3_internal_recal"]
    f3_timing_strat_led = led[led["family"] == "stratified_f3_timing"]
    results = {
        "study": STUDY,
        "title": "Same-player NBA points + threes joint overs (refill v2): directional near-miss/inverse, coherent 2x2 models, player-history, timing and placebo tests",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "max_date_used": MAX_DATE,
        "runtime_sec": time.time() - T0,
        "data_coverage": {
            "hist_rows": int(len(hist)), "hist_dates": int(hist["date"].nunique()),
            "hist_gids": int(hist["gid"].nunique()),
            "hist_seasons": {k: int(v) for k, v in hist.groupby("season").size().items()},
            "f3_rows": int(len(f3)), "f3_dates": int(f3["date"].nunique()),
            "f3_gids": int(f3["gid"].nunique()),
            "f3_tickers": int(meta["f3_tickers"]),
            "f3_global_coverage": meta["f3_coverage"],
            "reproduction_check_vs_old_panel": meta.get("reproduction_check_vs_old_panel"),
            "hist_prior_feature_coverage": meta["hist_prior_feature_coverage"],
            "f3_prior_feature_coverage": meta.get("f3_prior_feature_coverage"),
            "new_near_miss_counts": meta.get("new_near_miss_counts"),
            "f3_timing_coverage": meta.get("f3_timing_coverage"),
            "source_paths": meta["source_paths"],
        },
        "fold_audit": fold_audit,
        "leakage_checks": leakage_checks,
        "main_cells": main_cells,
        "near_miss_cells": near_miss_cells,
        "adjacent_rung_cells": adj_cells,
        "stratified_lift_summary": strat_summary,
        "calibration_const_lift": sanitize(cal_rows),
        "joint_2x2_calibration": sanitize(joint2x2_rows),
        "feature_recal_summary": recal_summary,
        "player_persistence": sanitize(persistence_rows),
        "placebo_permutation": sanitize(placebo_rows),
        "calibration_summary_csv": "calibration_summary.csv",
        "calibration_bins_csv": "calibration_bins_oo.csv",
        "calibration_bins_2x2_csv": "calibration_bins_2x2.csv",
        "multiple_testing_ledger_csv": "multiple_testing_ledger.csv",
        "multiple_testing": mt,
        "feature_definitions": {"market": MARKET_FEATURES, "context": CONTEXT_FEATURES,
                                "player_history": PLAYER_HISTORY_FEATURES,
                                "f3_timing": F3_TIMING_FEATURES},
        "grading": {
            "core_positive_dependence": bool(oo_lift_min > 1.0),
            "min_main_oo_lift": oo_lift_min,
            "const_lift_beats_independence_brier_all_folds": bool(
                all(r["delta_brier"] > 0 for r in cal_rows if r["side"] == "OO")),
            "near_miss_15_oo_uu_min_lift": float(min(nm15)) if nm15 else None,
            "near_miss_15_oo_uu_all_above_1": bool(all(x > 1.0 for x in nm15)),
            "near_miss_both_legs_oo_uu_min_lift": float(min(nmboth)) if nmboth else None,
            "near_miss_both_legs_oo_uu_all_above_1": bool(all(x > 1.0 for x in nmboth)),
            "near_miss_hit_over_oo_lifts": nm_ho_oo,
            "near_miss_missed_over_exact1_uu_lifts": nm_mo1_uu,
            "joint2x2_or_beats_ind_all_folds": bool(all(r["delta_brier_or_vs_ind"] > 0 for r in joint2x2_rows)),
            "joint2x2_copula_beats_ind_all_folds": bool(all(r["delta_brier_copula_vs_ind"] > 0 for r in joint2x2_rows)),
            "player_history_holm_family_sig": int((pd.to_numeric(player_hist_led["q_holm_family"], errors="coerce") <= 0.05).sum()),
            "player_history_bh_family_sig": int((pd.to_numeric(player_hist_led["q_bh_family"], errors="coerce") <= 0.05).sum()),
            "f3_internal_recal_holm_family_sig": int((pd.to_numeric(f3_ires_led["q_holm_family"], errors="coerce") <= 0.05).sum()),
            "f3_internal_recal_bh_family_sig": int((pd.to_numeric(f3_ires_led["q_bh_family"], errors="coerce") <= 0.05).sum()),
            "f3_timing_stratified_bh_family_sig": int((pd.to_numeric(f3_timing_strat_led["q_bh_family"], errors="coerce") <= 0.05).sum()),
            "placebo_all_p_le_0p05": bool(all(r["p_placebo_one_sided"] <= 0.05 for r in placebo_rows)),
            "tradeable_edge_claim": False,
            "reason_no_edge": "No real same-player 2-leg combo quotes on disk; product of single-leg prices is not a valid combo price; ROI/EDGE not claimed.",
        },
    }

    with open(OUT_DIR / "results.json", "w") as fh:
        json.dump(sanitize(results), fh, indent=2)

    print("\n=== MAIN LINE LIFTS ===")
    for fold in ["F1", "F2", "F3"]:
        for side in ["OO", "UU", "OU", "UO"]:
            r = main_cells[fold].get(side)
            if r and r.get("n"):
                print(f"{fold} {side}: n={r['n']} joint={r['joint_rate']:.4f} "
                      f"prod={r['product_marginals']:.4f} lift={r['lift_obs']:.4f} "
                      f"CI_date=[{r['lift_ci_low_date']:.3f},{r['lift_ci_high_date']:.3f}] "
                      f"p_dir={r['p_dir']} q_bh={r['q_bh']}")
    print("\n=== NEAR-MISS NEW SUBSETS ===")
    for fold in ["F1", "F2", "F3"]:
        for k, r in near_miss_cells[fold].items():
            if k.startswith("near_miss_hit_over") or k.startswith("near_miss_missed_over_exact1") or \
               k.startswith("near_miss_both_legs") or k.startswith("near_miss_15_any"):
                if r and r.get("n"):
                    print(f"{fold} {k}: n={r['n']} joint={r.get('joint_rate')} prod={r.get('product_marginals')} lift={r.get('lift_obs')} p_dir={r.get('p_dir')} q_fam={r.get('q_bh_family')}")
    print("\n=== JOINT 2x2 MODELS ===")
    for r in joint2x2_rows:
        print(f"{r['fold']}: OR={r['or_hat']:.3f} rho={r['rho_hat']:.3f} Brier ind/or/cop="
              f"{r['brier_ind']:.5f}/{r['brier_or']:.5f}/{r['brier_copula']:.5f} "
              f"dBr_or={r['delta_brier_or_vs_ind']:+.5f} dBr_cop={r['delta_brier_copula_vs_ind']:+.5f}")
    print("\n=== PLAYER HISTORY RECAL (top 10) ===")
    rs = sorted(recal_rows, key=lambda x: -x["delta_brier"])
    for r in rs[:10]:
        print(f"{r['fold']} {r['side']} {r['model']}: n={r['n_test']} dBr={r['delta_brier']:+.5f} "
              f"dLL={r['delta_logloss']:+.5f} p_dir={r['p_dir']} coef={r['coef_feature']}")
    print("\n=== PERSISTENCE / PLACEBO ===")
    print(json.dumps(sanitize({"persistence": persistence_rows, "placebo": placebo_rows}), indent=1))
    print("\n=== MULTIPLE TESTING ===")
    print(json.dumps(mt, indent=2))
    log("done")

if __name__ == "__main__":
    main()
