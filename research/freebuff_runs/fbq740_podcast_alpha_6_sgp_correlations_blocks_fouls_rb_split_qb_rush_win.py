#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FBQ-740: Podcast Alpha #6 -- Untested SGP Correlations:
NBA blocks x minutes x personal fouls, NFL starter vs backup RB rushing/snapl,
NFL QB rushing yards/attempts vs team win/spread.

Research only. Read-only inputs. No bets, orders, APIs, secrets, or live wiring.
No SQLite writes (odds_hist.db opened with ?mode=ro only). New files only in
research/freebuff_runs. No git commit/push. CoS-064 and 07007884a guardrails:
real-vig fair marginals or real Kalshi asks only; translated_main_fair used=0;
ET slate_date joins via America/New_York; exact ceil(7*p*(1-p))/100 fees;
spread<=0.05; DNP scalar-void excluded; Nov 28-29 excluded; no nth-root smear;
no naive pA*pB market baseline; true RFQ quotes or fair-correlation markup only.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit as _sp_expit
from scipy.special import hermgauss
from scipy.stats import norm, spearmanr
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
RUN = HERE
ET = ZoneInfo("America/New_York")
STUDY = "FBQ-740"
STEM = "fbq740_podcast_alpha_6_sgp_correlations_blocks_fouls_rb_split_qb_rush_win"
OUT_MD = RUN / (STEM + ".md")
OUT_JSON = RUN / (STEM + ".json")
OUT_PREDS = RUN / (STEM + "_preds.csv")
WORK = RUN / "fbq740_work"
SEED = 7402026
B_BOOT = 2000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
SHRINK_K = 200.0
NOV_EXCL = {"11-28", "11-29"}
MIN_ET_DATES = 15

FORMAL_TESTS = []


def log(msg):
    print("[%s] %s" % (datetime.now(timezone.utc).strftime("%H:%M:%S"), msg), flush=True)


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return f if math.isfinite(f) else None
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def fnum(x, nd=4, pct=False):
    if x is None:
        return "NA"
    try:
        f = float(x)
    except Exception:
        return "NA"
    if not math.isfinite(f):
        return "NA"
    if pct:
        return ("%." + str(nd) + "f%%") % (100.0 * f)
    return ("%." + str(nd) + "f") % f


def fmt_ci(ci, nd=5):
    if not isinstance(ci, (list, tuple)) or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return "[%s, %s]" % (fnum(ci[0], nd), fnum(ci[1], nd))


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-7, 1.0 - 1e-7)
    return np.log(p / (1.0 - p))


def expit(x):
    return _sp_expit(np.clip(x, -35.0, 35.0))


def taker_fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def normalize_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return " ".join(s.split())


def git_tracked(path):
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path)],
                           capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def check_no_overwrite():
    for p in (OUT_MD, OUT_JSON, OUT_PREDS):
        if git_tracked(p):
            raise SystemExit("NO-OVERWRITE GUARD: target is git-tracked: %s" % p)


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n, float)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        val = p[i] * n / (rank + 1.0)
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n, float)
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, max(prev, p[i] * (n - rank)))
        q[i] = val
        prev = val
    return q


# --------------------------- clustered bootstrap ----------------------------
_IDX_CACHE = {}


def _cluster_idx(C, B, seed):
    key = (C, B, seed)
    if key not in _IDX_CACHE:
        rng = np.random.default_rng(seed + 1009 * C + B)
        _IDX_CACHE[key] = rng.integers(0, C, size=(B, C), dtype=np.int32)
    return _IDX_CACHE[key]


def _p_two(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(p_lo, p_hi)))


def _pct_ci(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def cluster_boot_multi(cols, clusters, B=B_BOOT, seed=SEED):
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        out = {}
        for name, d in cols.items():
            d = np.asarray(d, float)
            out[name] = {"point": float(np.nanmean(d)), "ci_gid": [None, None],
                         "p_gid": None, "draws": np.array([float(np.nanmean(d))])}
        return out
    idx = _cluster_idx(C, B, seed)
    cnts = np.bincount(codes, minlength=C).astype(float)
    den = cnts[idx].sum(axis=1)
    out = {}
    for name, d in cols.items():
        d = np.asarray(d, float)
        sums = np.bincount(codes, weights=d, minlength=C)
        draws = sums[idx].sum(axis=1) / np.maximum(den, 1.0)
        out[name] = {
            "point": float(np.nanmean(d)),
            "ci_gid": _pct_ci(draws),
            "p_gid": _p_two(draws),
            "draws": draws,
        }
    return out


def cluster_boot_corr(x, y, clusters, B=B_BOOT, seed=SEED):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    mask = np.isfinite(x) & np.isfinite(y)
    x = x[mask] - np.nanmean(x[mask])
    y = y[mask] - np.nanmean(y[mask])
    cl = pd.Series(np.asarray(clusters)[mask]).astype(str).to_numpy()
    point = float(np.corrcoef(x, y)[0, 1]) if len(x) > 2 and x.std() > 0 and y.std() > 0 else 0.0
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return {"point": point, "ci_gid": [None, None], "p_gid": None}
    idx = _cluster_idx(C, B, seed)
    cnt = np.bincount(codes, minlength=C).astype(float)
    sx = np.bincount(codes, weights=x, minlength=C)
    sy = np.bincount(codes, weights=y, minlength=C)
    sxx = np.bincount(codes, weights=x * x, minlength=C)
    syy = np.bincount(codes, weights=y * y, minlength=C)
    sxy = np.bincount(codes, weights=x * y, minlength=C)
    den = np.maximum(cnt[idx].sum(axis=1), 1.0)
    mx = sx[idx].sum(axis=1) / den
    my = sy[idx].sum(axis=1) / den
    vx = sxx[idx].sum(axis=1) / den - mx * mx
    vy = syy[idx].sum(axis=1) / den - my * my
    cxy = sxy[idx].sum(axis=1) / den - mx * my
    ok = (vx > 1e-14) & (vy > 1e-14)
    draws = np.where(ok, cxy / np.sqrt(np.maximum(vx * vy, 1e-30)), np.nan)
    return {"point": point, "ci_gid": _pct_ci(draws), "p_gid": _p_two(draws)}


def cluster_boot_ratio(num, den_ind, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float)
    den_ind = np.asarray(den_ind, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(num.sum() / den_ind.sum()) if den_ind.sum() > 0 else None
    if C < 2 or den_ind.sum() <= 0:
        return {"point": point, "ci_gid": [None, None]}
    idx = _cluster_idx(C, B, seed)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den_ind, minlength=C)
    dn = sn[idx].sum(axis=1)
    dd = sd[idx].sum(axis=1)
    draws = np.where(dd > 0, dn / np.where(dd > 0, dd, 1.0), np.nan)
    return {"point": point, "ci_gid": _pct_ci(draws), "p_gid": _p_two(draws)}


# ----------------------------- copula math ----------------------------------
_GL_X, _GL_W = np.polynomial.legendre.leggauss(20)
_GH_X, _GH_W = hermgauss(24)
_GH_WN = _GH_W / math.sqrt(math.pi)


def bvn_cdf(p1, p2, rho):
    p1 = np.atleast_1d(np.asarray(p1, float))
    p2 = np.atleast_1d(np.asarray(p2, float))
    rho = np.broadcast_to(np.asarray(rho, float), p1.shape).copy()
    out = np.clip(p1 * p2, 1e-9, 1 - 1e-9)
    mask = np.abs(rho) > 1e-7
    if mask.any():
        r = np.clip(rho[mask], -0.999, 0.999)
        p1m = np.clip(p1[mask], 1e-7, 1 - 1e-7)
        p2m = np.clip(p2[mask], 1e-7, 1 - 1e-7)
        a2 = norm.ppf(p2m)
        u = p1m[:, None] * (0.5 * (_GL_X[None, :] + 1.0))
        z = norm.ppf(np.clip(u, 1e-9, 1 - 1e-9))
        arg = (a2[:, None] - r[:, None] * z) / np.sqrt(np.maximum(1.0 - r[:, None] ** 2, 1e-9))
        val = p1m * 0.5 * np.sum(_GL_W[None, :] * norm.cdf(arg), axis=1)
        out[mask] = np.clip(val, 1e-9, 1 - 1e-9)
    return out


def trivar_cdf(p1, p2, p3, rho):
    p1 = np.atleast_1d(np.asarray(p1, float))
    p2 = np.atleast_1d(np.asarray(p2, float))
    p3 = np.atleast_1d(np.asarray(p3, float))
    rho = float(np.clip(rho, 0.0, 0.95))
    a1 = norm.ppf(np.clip(p1, 1e-7, 1 - 1e-7))
    a2 = norm.ppf(np.clip(p2, 1e-7, 1 - 1e-7))
    a3 = norm.ppf(np.clip(p3, 1e-7, 1 - 1e-7))
    s = math.sqrt(rho)
    t = math.sqrt(max(1.0 - rho, 1e-6))
    z = math.sqrt(2.0) * _GH_X
    f1 = norm.cdf((a1[:, None] - s * z[None, :]) / t)
    f2 = norm.cdf((a2[:, None] - s * z[None, :]) / t)
    f3 = norm.cdf((a3[:, None] - s * z[None, :]) / t)
    val = np.sum(f1 * f2 * f3 * _GH_WN[None, :], axis=1)
    return np.clip(val, 1e-9, 1 - 1e-9)


def joint_pattern_probs(p1, p2, rho):
    p11 = bvn_cdf(p1, p2, rho)
    p10 = np.clip(p1 - p11, 1e-12, 1.0)
    p01 = np.clip(p2 - p11, 1e-12, 1.0)
    p00 = np.clip(1.0 - p1 - p2 + p11, 1e-12, 1.0)
    return p11, p10, p01, p00


def _nll_pair_rho(rho, y1, y2, p1, p2):
    p11, p10, p01, p00 = joint_pattern_probs(p1, p2, rho)
    probs = np.where((y1 == 1) & (y2 == 1), p11,
                     np.where((y1 == 1) & (y2 == 0), p10,
                              np.where((y1 == 0) & (y2 == 1), p01, p00)))
    return -float(np.sum(np.log(np.clip(probs, 1e-12, 1.0))))


def fit_rho_mle(y1, y2, p1, p2):
    y1 = np.asarray(y1, float)
    y2 = np.asarray(y2, float)
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    if len(y1) < 10:
        return 0.0
    grid = np.linspace(-0.85, 0.85, 13)
    vals = [_nll_pair_rho(r, y1, y2, p1, p2) for r in grid]
    best = float(grid[int(np.argmin(vals))])
    lo = max(-0.95, best - 0.18)
    hi = min(0.95, best + 0.18)
    try:
        res = minimize_scalar(_nll_pair_rho, bounds=(lo, hi), args=(y1, y2, p1, p2),
                              method="bounded", options={"xatol": 1e-4})
        return float(res.x)
    except Exception:
        return best


def fit_rho_triple(y, p1, p2, p3):
    y = np.asarray(y, float)
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    p3 = np.asarray(p3, float)
    if len(y) < 10:
        return 0.0

    def nll(r):
        p = trivar_cdf(p1, p2, p3, r)
        return -float(np.sum(y * np.log(np.clip(p, 1e-9, 1.0)) +
                             (1 - y) * np.log(np.clip(1 - p, 1e-9, 1.0))))

    grid = np.linspace(0.0, 0.85, 12)
    vals = [nll(r) for r in grid]
    return float(grid[int(np.argmin(vals))])


def shrink_rho(rho, rho_pool, n, k=SHRINK_K):
    if not math.isfinite(rho):
        return rho_pool
    return float((n * rho + k * rho_pool) / (n + k))


def fit_predict_logit(Xtr, ytr, Xte):
    Xtr = np.asarray(Xtr, float)
    Xte = np.asarray(Xte, float)
    ytr = np.asarray(ytr, int)
    mu = np.nanmean(Xtr, axis=0)
    sd = np.nanstd(Xtr, axis=0)
    sd[~np.isfinite(sd) | (sd < 1e-9)] = 1.0
    mu[~np.isfinite(mu)] = 0.0
    Xtr = (np.nan_to_num(Xtr, nan=0.0) - mu) / sd
    Xte = (np.nan_to_num(Xte, nan=0.0) - mu) / sd
    if len(np.unique(ytr)) < 2:
        p = np.full(len(Xte), float(np.mean(ytr)) if len(ytr) else 0.5)
        return np.clip(p, 1e-4, 1 - 1e-4)
    clf = LogisticRegression(C=1.0, max_iter=500, solver="lbfgs")
    clf.fit(Xtr, ytr)
    return np.clip(clf.predict_proba(Xte)[:, 1], 1e-4, 1 - 1e-4)


def fit_offset_logit(p_base, Z, y, l2=1.0):
    offset = logit(p_base)
    Z = np.asarray(Z, float)
    if Z.ndim == 1:
        Z = Z[:, None]
    y = np.asarray(y, float)
    X = np.column_stack([np.ones(len(y)), np.nan_to_num(Z, nan=0.0)])

    def obj(theta):
        eta = offset + X @ theta
        p = expit(eta)
        ll = np.sum(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12))
        return -float(ll) + 0.5 * l2 * float(np.sum(theta[1:] ** 2))

    res = minimize(obj, np.zeros(X.shape[1]), method="L-BFGS-B")
    return res.x


def predict_offset_logit(p_base, Z, theta):
    Z = np.asarray(Z, float)
    if Z.ndim == 1:
        Z = Z[:, None]
    eta = logit(p_base) + theta[0] + np.nan_to_num(Z, nan=0.0) @ theta[1:]
    return np.clip(expit(eta), 1e-6, 1 - 1e-6)


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2)) if len(y) else None


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else None


def make_score_cells(family, fold, arm, y, p_model, p_base, gids, dates):
    y = np.asarray(y, float)
    p_model = np.asarray(p_model, float)
    p_base = np.asarray(p_base, float)
    gids = np.asarray(gids)
    dates = np.asarray(dates)
    n = len(y)
    if n == 0:
        return None, []
    bm = brier(p_model, y)
    bb = brier(p_base, y)
    lm = logloss(p_model, y)
    lb = logloss(p_base, y)
    db = bm - bb
    dl = lm - lb
    boot = cluster_boot_multi({"dbrier": db, "dlogloss": dl}, gids)
    boot_d = cluster_boot_multi({"dbrier": db, "dlogloss": dl}, dates, seed=SEED + 17)
    cells = []
    for metric_key, point, bk, bkd, bv, mv in (
            ("dBrier", db, boot["dbrier"], boot_d["dbrier"], bb, bm),
            ("dLogLoss", dl, boot["dlogloss"], boot_d["dlogloss"], lb, lm)):
        rec = {
            "test_id": "%s|%s|%s|%s" % (family, fold, arm, metric_key),
            "family": family, "fold": fold, "arm": arm, "metric": metric_key,
            "n": int(n), "n_games": int(len(set(gids))), "n_dates": int(len(set(dates))),
            "point": float(point), "ci_gid": bk["ci_gid"], "ci_date": bkd["ci_gid"],
            "p_gid": bk["p_gid"], "p_date": bkd["p_gid"],
            "base_value": float(bv), "model_value": float(mv), "improvement": float(-point),
        }
        rec["p_value"] = max([x for x in (rec["p_gid"], rec["p_date"]) if x is not None] or [1.0])
        cells.append(rec)
        FORMAL_TESTS.append(rec)
    summary = {
        "family": family, "fold": fold, "arm": arm, "n": int(n),
        "n_games": int(len(set(gids))), "n_dates": int(len(set(dates))),
        "hit_rate": float(y.mean()), "mean_p_model": float(p_model.mean()),
        "mean_p_base": float(p_base.mean()), "brier_model": bm, "brier_base": bb,
        "dBrier": db, "dBrier_ci_gid": boot["dbrier"]["ci_gid"],
        "dBrier_ci_date": boot_d["dbrier"]["ci_gid"],
        "dBrier_p_gid": boot["dbrier"]["p_gid"], "dBrier_p_date": boot_d["dbrier"]["p_gid"],
        "logloss_model": lm, "logloss_base": lb, "dLogLoss": dl,
        "dLogLoss_ci_gid": boot["dlogloss"]["ci_gid"],
        "dLogLoss_ci_date": boot_d["dlogloss"]["ci_gid"],
        "dLogLoss_p_gid": boot["dlogloss"]["p_gid"], "dLogLoss_p_date": boot_d["dlogloss"]["p_gid"],
    }
    return summary, cells


def add_roi_diagnostic(summary, arm, family, fold, y, p_model, p_base, gids, dates, markup_2leg):
    """Counterfactual fair-correlation-markup diagnostic ROI (never a real combo ask)."""
    ask = np.clip(np.asarray(p_base, float) * (1.0 + markup_2leg), 0.01, 0.98)
    fee = taker_fee_ceil(ask)
    allin = ask + fee
    ev = np.asarray(p_model, float) - allin
    sel = ev > 0.0
    out = {
        "available": True,
        "label": "counterfactual fair-correlation-markup diagnostic (not a real combo ask; no promotion basis)",
        "markup_2leg": markup_2leg, "n": int(sel.sum()),
        "n_games": int(len(set(np.asarray(gids)[sel]))) if sel.any() else 0,
        "n_dates": int(len(set(np.asarray(dates)[sel]))) if sel.any() else 0,
    }
    if sel.sum() == 0:
        out["roi"] = None
        return out
    y_sel = np.asarray(y, float)[sel]
    allin_sel = allin[sel]
    roi = (y_sel - allin_sel) / allin_sel
    g_sel = np.asarray(gids)[sel]
    d_sel = np.asarray(dates)[sel]
    boot = cluster_boot_multi({"roi": roi}, g_sel)
    boot_d = cluster_boot_multi({"roi": roi}, d_sel, seed=SEED + 31)
    out.update({
        "hit_rate": float(y_sel.mean()), "mean_ask": float(ask[sel].mean()),
        "mean_fee": float(fee[sel].mean()), "mean_allin": float(allin_sel.mean()),
        "roi": float(roi.mean()), "roi_ci_gid": boot["roi"]["ci_gid"],
        "roi_ci_date": boot_d["roi"]["ci_gid"], "roi_p_gid": boot["roi"]["p_gid"],
        "roi_p_date": boot_d["roi"]["p_gid"],
    })
    if sel.sum() >= 50:
        rec = {
            "test_id": "%s|%s|%s|ROI_counterfactual" % (family, fold, arm),
            "family": family, "fold": fold, "arm": arm,
            "metric": "ROI_counterfactual", "n": int(sel.sum()),
            "n_games": out["n_games"], "n_dates": out["n_dates"],
            "point": float(roi.mean()), "ci_gid": boot["roi"]["ci_gid"],
            "ci_date": boot_d["roi"]["ci_gid"], "p_gid": boot["roi"]["p_gid"],
            "p_date": boot_d["roi"]["p_gid"],
            "p_value": max([x for x in (boot["roi"]["p_gid"], boot_d["roi"]["p_gid"]) if x is not None] or [1.0]),
            "improvement": float(roi.mean()), "counterfactual": True,
        }
        FORMAL_TESTS.append(rec)
    return out


def summarize_multiplicity():
    if not FORMAL_TESTS:
        return {"n_formal_tests": 0}
    p = np.array([float(t.get("p_value", 1.0)) for t in FORMAL_TESTS], float)
    qbh = bh_adjust(p)
    qh = holm_adjust(p)
    for t, b, h in zip(FORMAL_TESTS, qbh, qh):
        t["q_bh"] = float(b)
        t["q_holm"] = float(h)
    return {
        "n_formal_tests": int(len(FORMAL_TESTS)),
        "n_bh_le_005": int(np.sum(qbh <= 0.05)),
        "n_holm_le_005": int(np.sum(qh <= 0.05)),
        "min_q_bh": float(np.min(qbh)) if len(qbh) else None,
        "min_q_holm": float(np.min(qh)) if len(qh) else None,
    }


# ----------------------------- NBA data -------------------------------------
def parse_nba_num(x):
    try:
        return float(str(x).split("-")[0])
    except Exception:
        return 0.0


def load_nba_hist():
    df = pd.read_pickle(ROOT / "data/nba_factors/player_features.pkl")
    keep = ["gid", "pid", "date", "season", "team", "opp", "home", "starter", "dnp",
            "pos", "min", "blk", "pf", "pts", "reb", "ast", "crew_z", "p_pf36",
            "crew_index", "rest_days", "b2b", "min_ewm10", "starter_now", "blowout_sens"]
    keep = [c for c in keep if c in df.columns]
    df = df[keep].copy()
    df = df[df["season"].isin([2023, 2024, 2025])].copy()
    df = df[pd.to_numeric(df["min"], errors="coerce").fillna(0) > 0].copy()
    df["dnp"] = pd.to_numeric(df.get("dnp", 0), errors="coerce").fillna(0)
    df = df[df["dnp"] == 0].copy()
    for c in ("blk", "pf", "min", "starter"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    df["home_flag"] = pd.to_numeric(df.get("home", 0), errors="coerce").fillna(0)
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.sort_values(["date", "gid", "pid"]).reset_index(drop=True)
    g = df.groupby("pid", sort=False)
    df["prior_games"] = g.cumcount()
    df["prior_min_sum"] = g["min"].cumsum() - df["min"]
    df["prior_blk_sum"] = g["blk"].cumsum() - df["blk"]
    df["prior_pf_sum"] = g["pf"].cumsum() - df["pf"]
    df["prior_st_sum"] = g["starter"].cumsum() - df["starter"]
    df["prior_min_ewm"] = g["min"].transform(
        lambda s: s.shift(1).ewm(span=10, adjust=False, min_periods=1).mean())
    df["prior_min_ewm"] = pd.to_numeric(df["prior_min_ewm"], errors="coerce").fillna(0.0)
    df["prior_blk36"] = 36.0 * (df["prior_blk_sum"] + 0.5) / (df["prior_min_sum"] + 30.0)
    df["prior_pf36"] = 36.0 * (df["prior_pf_sum"] + 0.5) / (df["prior_min_sum"] + 30.0)
    df["prior_starter_rate"] = (df["prior_st_sum"] + 1.0) / (df["prior_games"] + 2.0)
    dt = pd.to_datetime(df["date"], errors="coerce")
    df["rest_days_calc"] = dt.groupby(df["pid"]).diff().dt.days.clip(lower=0, upper=14).fillna(7.0)
    df["season_label"] = df["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    df["y_blk"] = (df["blk"] >= 1).astype(int)
    df["y_min"] = (df["min"] >= 24).astype(int)
    df["y_pf"] = (df["pf"] >= 3).astype(int)
    return df


def load_nba_raw_2026():
    rows = []
    seen = set()
    for folder in ("data/raw/nba_v2/box", "data/raw/nba_box"):
        for path in sorted(glob.glob(str(ROOT / folder / "*.json"))):
            try:
                d = json.load(open(path))
            except Exception:
                continue
            gid = str(d.get("id"))
            raw = d.get("date")
            try:
                sd = pd.to_datetime(raw, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
            except Exception:
                sd = None
            if sd is None or sd < "2026-10-01":
                continue
            for tm in d.get("players", []) or []:
                team = str((tm.get("team") or {}).get("abbreviation") or "")
                for st in tm.get("statistics", []) or []:
                    names = st.get("names", []) or []
                    for ath in st.get("athletes", []) or []:
                        if ath.get("didNotPlay"):
                            continue
                        a = ath.get("athlete", {}) or {}
                        nm = a.get("displayName")
                        if not nm:
                            continue
                        dct = dict(zip(names, ath.get("stats") or []))
                        pk = normalize_name(nm)
                        key = (gid, str(a.get("id") or pk))
                        if key in seen:
                            continue
                        seen.add(key)
                        rows.append({
                            "gid": gid, "slate_date": sd, "team": team,
                            "player": str(nm), "pid": str(a.get("id") or ""),
                            "min": parse_nba_num(dct.get("MIN", 0)),
                            "blk": parse_nba_num(dct.get("BLK", 0)),
                            "pf": parse_nba_num(dct.get("PF", 0)),
                            "starter": int(bool(ath.get("starter"))),
                        })
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df
    df = df[df["min"] > 0].copy()
    df["y_blk"] = (df["blk"] >= 1).astype(int)
    df["y_min"] = (df["min"] >= 24).astype(int)
    df["y_pf"] = (df["pf"] >= 3).astype(int)
    df["is_dec2026"] = (df["slate_date"] >= "2026-12-01") & (df["slate_date"] <= "2026-12-31")
    return df.sort_values(["slate_date", "gid", "pid"]).reset_index(drop=True)


NBA_FEATS = ["prior_min_ewm", "prior_blk36", "prior_pf36", "prior_starter_rate",
             "rest_days_calc", "home_flag", "prior_games"]
NBA_PAIRS = [
    ("BK_MIN", "y_blk", "y_min", "blk", "min"),
    ("BK_PF", "y_blk", "y_pf", "blk", "pf"),
    ("MIN_PF", "y_min", "y_pf", "min", "pf"),
]


# ----------------------------- NFL data -------------------------------------
def load_nfl_games():
    g = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
    g["date"] = pd.to_datetime(g["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ("home_score", "away_score", "home_moneyline", "away_moneyline", "spread_line",
              "home_spread_odds", "away_spread_odds", "total_line"):
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["hm"] = g["home_score"] - g["away_score"]

    def ml_prob(ml):
        try:
            ml = float(ml)
        except Exception:
            return np.nan
        if not math.isfinite(ml):
            return np.nan
        return (-ml) / ((-ml) + 100.0) if ml < 0 else 100.0 / (ml + 100.0)

    g["imp_home"] = [ml_prob(x) for x in g["home_moneyline"].values]
    g["imp_away"] = [ml_prob(x) for x in g["away_moneyline"].values]
    tot = g["imp_home"] + g["imp_away"]
    g["fair_home_win"] = np.where(tot > 0, g["imp_home"] / tot, np.nan)
    g["fair_away_win"] = np.where(tot > 0, g["imp_away"] / tot, np.nan)
    g["ml_overround"] = tot - 1.0

    def devig_pair(a, b):
        oa, ob = [], []
        for x, y in zip(a, b):
            px, py = ml_prob(x), ml_prob(y)
            s = px + py
            if not math.isfinite(s) or s <= 0:
                oa.append(0.5)
                ob.append(0.5)
            else:
                oa.append(px / s)
                ob.append(py / s)
        return np.array(oa), np.array(ob)

    fh, fa = devig_pair(g["home_spread_odds"].values, g["away_spread_odds"].values)
    g["fair_home_cover"] = fh
    g["fair_away_cover"] = fa
    g["home_cover"] = np.where(g["hm"].notna() & g["spread_line"].notna(),
                               (g["hm"] > g["spread_line"]).astype(float), np.nan)
    g["away_cover"] = np.where(g["hm"].notna() & g["spread_line"].notna(),
                               (g["hm"] < g["spread_line"]).astype(float), np.nan)
    g["push"] = np.where(g["hm"].notna() & g["spread_line"].notna(),
                          (np.abs(g["hm"] - g["spread_line"]) < 1e-9).astype(int), 0)
    return g


def load_pbp_team_maps(nfl_games):
    p = pd.read_csv(ROOT / "data/raw/nfl_v2/v3/pbp_teams.csv")
    p["date"] = p["game_id"].map(nfl_games.set_index("game_id")["date"])
    plays = pd.to_numeric(p.get("plays"), errors="coerce").fillna(1).clip(lower=1)
    qbd = pd.to_numeric(p.get("qb_dropback"), errors="coerce").fillna(0)
    p["pass_rate"] = qbd / plays
    p["opp_pass_epa_db"] = pd.to_numeric(p.get("pass_epa"), errors="coerce").fillna(0) / pd.to_numeric(p.get("qb_dropback"), errors="coerce").fillna(1).clip(lower=1)
    p = p.sort_values(["date", "game_id"]).reset_index(drop=True)
    p["prior_team_pass_rate"] = p.groupby("posteam", sort=False)["pass_rate"].transform(
        lambda s: s.shift(1).ewm(span=10, adjust=False, min_periods=1).mean())
    p["prior_opp_pass_epa_db"] = p.groupby("defteam", sort=False)["opp_pass_epa_db"].transform(
        lambda s: s.shift(1).ewm(span=10, adjust=False, min_periods=1).mean())
    off_map = p[["game_id", "posteam", "prior_team_pass_rate"]].drop_duplicates(["game_id", "posteam"])
    def_map = p[["game_id", "defteam", "prior_opp_pass_epa_db"]].drop_duplicates(["game_id", "defteam"])
    return off_map, def_map


def load_nfl_dataset():
    d = pd.read_parquet(RUN / "fs_nfl_dataset.parquet")
    d["k"] = d["player_name"].map(normalize_name)
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ("carries", "rushing_yards", "snap_pct", "offense_snaps", "carries_ewm10",
              "snap_pct_ewm10", "rushing_yards_ewm10", "offense_snaps_ewm10",
              "games_played_prior", "team_spread", "abs_spread", "total_line"):
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


def build_rb_pairs(d, nfl_games, off_map):
    rb = d[(d["position"] == "RB") & d["k"].ne("")].copy()
    rb["prior_games"] = pd.to_numeric(rb["games_played_prior"], errors="coerce").fillna(0)
    rb["prior_carries_ewm"] = pd.to_numeric(rb["carries_ewm10"], errors="coerce").fillna(0)
    rb["prior_snap_ewm"] = pd.to_numeric(rb["snap_pct_ewm10"], errors="coerce").fillna(0)
    rb["prior_rush_ewm"] = pd.to_numeric(rb["rushing_yards_ewm10"], errors="coerce").fillna(0)
    rb = rb[(rb["season"].between(2023, 2026)) & (rb["prior_games"] >= 1)].copy()
    rb = rb.sort_values(["gid", "team", "prior_carries_ewm", "prior_snap_ewm", "prior_games"],
                        ascending=[True, True, False, False, False])
    rows = []
    for (gid, team), grp in rb.groupby(["gid", "team"], sort=False):
        if len(grp) < 2:
            continue
        s = grp.iloc[0]
        b = grp.iloc[1]
        rows.append({
            "gid": gid, "date": s["date"], "season": int(s["season"]), "week": s.get("week"),
            "team": team, "opponent": s.get("opponent"), "home_flag": s.get("home_flag"),
            "starter_pid": s.get("pid"), "backup_pid": b.get("pid"),
            "starter_name": s.get("player_name"), "backup_name": b.get("player_name"),
            "starter_k": s["k"], "backup_k": b["k"],
            "starter_rush": float(s["rushing_yards"]) if pd.notna(s["rushing_yards"]) else 0.0,
            "backup_rush": float(b["rushing_yards"]) if pd.notna(b["rushing_yards"]) else 0.0,
            "starter_carries": float(s["carries"]) if pd.notna(s["carries"]) else 0.0,
            "backup_carries": float(b["carries"]) if pd.notna(b["carries"]) else 0.0,
            "starter_snap": float(s["snap_pct"]) if pd.notna(s["snap_pct"]) else np.nan,
            "backup_snap": float(b["snap_pct"]) if pd.notna(b["snap_pct"]) else np.nan,
            "starter_prior_carries": float(s["prior_carries_ewm"]),
            "backup_prior_carries": float(b["prior_carries_ewm"]),
            "starter_prior_snap": float(s["prior_snap_ewm"]),
            "backup_prior_snap": float(b["prior_snap_ewm"]),
            "starter_prior_rush": float(s["prior_rush_ewm"]),
            "backup_prior_rush": float(b["prior_rush_ewm"]),
            "team_spread": float(s["team_spread"]) if pd.notna(s.get("team_spread")) else np.nan,
            "backup_share": float(b["prior_carries_ewm"] / (s["prior_carries_ewm"] + b["prior_carries_ewm"] + 0.5)),
        })
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df
    off_key = off_map.set_index(["game_id", "posteam"])["prior_team_pass_rate"]
    df["team_pass_rate"] = pd.MultiIndex.from_frame(df[["gid", "team"]]).map(off_key)
    return df


def build_qb_outcomes(d, nfl_games, def_map):
    qb = d[(d["position"] == "QB")].copy()
    qb = qb[qb["season"].between(2023, 2026)].copy()
    qb["offense_snaps"] = pd.to_numeric(qb["offense_snaps"], errors="coerce").fillna(0)
    qb = qb.sort_values(["gid", "team", "offense_snaps"], ascending=[True, True, False])
    qb = qb.drop_duplicates(["gid", "team"], keep="first").copy()
    g = nfl_games.set_index("game_id")
    rows = []
    for _, r in qb.iterrows():
        gid = r["gid"]
        if gid not in g.index:
            continue
        gm = g.loc[gid]
        home = gm["home_team"]
        team = r["team"]
        if pd.isna(gm["home_score"]) or pd.isna(gm["away_score"]):
            continue
        is_home = (team == home)
        tsp = gm["home_score"] if is_home else gm["away_score"]
        osp = gm["away_score"] if is_home else gm["home_score"]
        win = 1.0 if tsp > osp else 0.0
        margin = tsp - osp
        cover = gm["home_cover"] if is_home else gm["away_cover"]
        fair_win = gm["fair_home_win"] if is_home else gm["fair_away_win"]
        fair_cover = gm["fair_home_cover"] if is_home else gm["fair_away_cover"]
        rows.append({
            "gid": gid, "date": r["date"], "season": int(r["season"]), "week": r.get("week"),
            "team": team, "opponent": r.get("opponent"), "player_name": r.get("player_name"),
            "k": r["k"], "rush_yds": float(r["rushing_yards"]) if pd.notna(r["rushing_yards"]) else 0.0,
            "carries": float(r["carries"]) if pd.notna(r["carries"]) else 0.0,
            "prior_rush_ewm": float(r["rushing_yards_ewm10"]) if pd.notna(r.get("rushing_yards_ewm10")) else 0.0,
            "prior_carries_ewm": float(r["carries_ewm10"]) if pd.notna(r.get("carries_ewm10")) else 0.0,
            "prior_off_ewm": float(r["offense_snaps_ewm10"]) if pd.notna(r.get("offense_snaps_ewm10")) else 0.0,
            "team_win": win, "team_margin": margin, "team_cover": cover,
            "fair_team_win": fair_win, "fair_team_cover": fair_cover,
            "push": int(gm.get("push", 0)),
            "underdog": int((fair_win < 0.5) if math.isfinite(fair_win) else 0),
        })
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df
    def_key = def_map.set_index(["game_id", "defteam"])["prior_opp_pass_epa_db"]
    df["opp_pass_epa_db"] = pd.MultiIndex.from_frame(df[["gid", "opponent"]]).map(def_key)
    return df


def load_nfl_rush_legs(d):
    lg = pd.read_parquet(RUN / "fs_parlay_legs.parquet")
    n = lg[(lg["sport"] == "NFL") & (lg["market"] == "player_rush_yds") &
           (lg["alt_dist"] == 0)].copy()
    n = n[n["price_source"] == "book_contract"].copy()
    n["fair"] = pd.to_numeric(n["fair"], errors="coerce")
    n["ask"] = pd.to_numeric(n["ask"], errors="coerce")
    n["hit"] = pd.to_numeric(n["hit"], errors="coerce")
    n["line"] = pd.to_numeric(n["line"], errors="coerce")
    n["spread_leg"] = n["ask"] - n["fair"]
    n_before = len(n)
    n = n[(n["fair"] > 0.001) & (n["fair"] < 0.999) & (n["ask"] > 0.001) &
          (n["ask"] < 0.999) & (n["spread_leg"] > 1e-9) &
          (n["spread_leg"] <= SPREAD_MAX)].copy()
    n["k"] = n["player_key"].map(normalize_name)
    n = n[(n["k"] != "") & n["hit"].isin([0, 1])].copy()
    ds = d[["gid", "k", "team", "opponent", "position", "season"]].copy()
    ds = ds.rename(columns={"season": "season_ds"}).drop_duplicates(["gid", "k"])
    n = n.merge(ds, on=["gid", "k"], how="left")
    audit = {
        "market": "player_rush_yds", "alt_dist_main": 0, "price_source": "book_contract",
        "rows_before_price_filter": int(n_before), "rows_after_price_filter": int(len(n)),
        "fair_eq_ask_rows": int((n["fair"] == n["ask"]).sum()),
        "translated_main_fair_rows": int((n.get("price_source") == "translated_main_fair").sum()),
        "mean_ask_minus_fair": float(n["spread_leg"].mean()) if len(n) else None,
        "position_counts": n["position"].value_counts(dropna=True).to_dict(),
        "team_match_rate": float(n["team"].notna().mean()) if len(n) else None,
    }
    return n, audit


def add_corr_test(family, fold, arm, corr_res, n, n_games, n_dates):
    if corr_res is None or corr_res.get("p_gid") is None:
        return
    rec = {
        "test_id": "%s|%s|%s|corr" % (family, fold, arm), "family": family, "fold": fold,
        "arm": arm, "metric": "corr", "n": int(n), "n_games": int(n_games),
        "n_dates": int(n_dates), "point": float(corr_res["point"]),
        "ci_gid": corr_res["ci_gid"], "ci_date": None, "p_gid": corr_res["p_gid"],
        "p_date": None, "p_value": float(corr_res["p_gid"]),
        "improvement": None,
    }
    FORMAL_TESTS.append(rec)


def dependence_stats(stat1_tr, stat2_tr, stat1_te, stat2_te, tr_df, te_df,
                     gids, dates, feats, label):
    x_tr = np.asarray(stat1_tr, float)
    y_tr = np.asarray(stat2_tr, float)
    x_te = np.asarray(stat1_te, float)
    y_te = np.asarray(stat2_te, float)
    ok = np.isfinite(x_tr) & np.isfinite(y_tr)
    x_tr, y_tr = x_tr[ok], y_tr[ok]
    tau = float(spearmanr(x_te, y_te).statistic) if len(x_te) > 3 else 0.0
    pear = cluster_boot_corr(x_te, y_te, gids)
    # train-only linear residualization on causal prior features (when available)
    if all(f in tr_df.columns for f in feats) and all(f in te_df.columns for f in feats):
        Xtr = np.nan_to_num(np.column_stack([np.ones(len(tr_df)), tr_df[feats].to_numpy(float)]), nan=0.0)
        Xte = np.nan_to_num(np.column_stack([np.ones(len(te_df)), te_df[feats].to_numpy(float)]), nan=0.0)
        ok_tr = np.isfinite(np.asarray(stat1_tr, float)) & np.isfinite(np.asarray(stat2_tr, float))
        Xtr_ok = Xtr[ok_tr]
        r1 = np.asarray(stat1_tr, float)[ok_tr]
        r2 = np.asarray(stat2_tr, float)[ok_tr]
        b1 = np.linalg.lstsq(Xtr_ok, r1, rcond=None)[0]
        b2 = np.linalg.lstsq(Xtr_ok, r2, rcond=None)[0]
        res1 = np.asarray(stat1_te, float) - Xte @ b1
        res2 = np.asarray(stat2_te, float) - Xte @ b2
        resid_corr = cluster_boot_corr(res1, res2, gids)
    else:
        resid_corr = {"point": pear["point"], "ci_gid": pear["ci_gid"], "p_gid": pear["p_gid"]}
    q90x, q10x = np.quantile(x_tr, 0.9), np.quantile(x_tr, 0.1)
    q90y, q10y = np.quantile(y_tr, 0.9), np.quantile(y_tr, 0.1)
    up_num = ((x_te > q90x) & (y_te > q90y)).astype(float)
    up_den = (x_te > q90x).astype(float)
    lo_num = ((x_te < q10x) & (y_te < q10y)).astype(float)
    lo_den = (x_te < q10x).astype(float)
    opp_num = ((x_te < q10x) & (y_te > q90y)).astype(float)
    up = cluster_boot_ratio(up_num, up_den, gids)
    lo = cluster_boot_ratio(lo_num, lo_den, gids)
    opp = cluster_boot_ratio(opp_num, lo_den, gids)
    rho_s = float(2.0 * math.sin(math.pi * tau / 6.0)) if -1.0 < tau < 1.0 else 0.0
    rho_g = float(resid_corr["point"]) if resid_corr.get("point") is not None else rho_s
    rho_g = float(np.clip(rho_g, -0.95, 0.95))
    # Student-t df=4 symmetric tail dependence
    df = 4.0
    try:
        from scipy.stats import t as tdist
        lam_t = float(2.0 * tdist.cdf(-math.sqrt((df + 1.0) * (1.0 - rho_g) / max(1.0 + rho_g, 1e-6)), df + 1.0))
    except Exception:
        lam_t = None
    # Clayton lower tail from Kendall tau (tau = theta/(theta+2)); survival Clayton upper tail
    theta_l = (2.0 * tau / (1.0 - tau)) if 0.0 < tau < 1.0 else 0.0
    lam_clay_l = float(2.0 ** (-1.0 / theta_l)) if theta_l > 0 else 0.0
    # upper tail of (x,y) = lower tail of (-x,-y); same tau
    lam_clay_u = lam_clay_l
    return {
        "label": label, "n_test": int(len(x_te)), "n_games": int(len(set(gids))),
        "n_dates": int(len(set(dates))), "spearman": tau, "pearson": pear["point"],
        "pearson_ci_gid": pear["ci_gid"], "pearson_p_gid": pear["p_gid"],
        "residual_pearson": resid_corr["point"], "residual_pearson_ci_gid": resid_corr["ci_gid"],
        "residual_pearson_p_gid": resid_corr["p_gid"],
        "train_q90_x": float(q90x), "train_q10_x": float(q10x),
        "train_q90_y": float(q90y), "train_q10_y": float(q10y),
        "tail_upper_cond": up["point"], "tail_upper_cond_ci_gid": up["ci_gid"],
        "tail_upper_marginal": 0.10, "tail_upper_excess": (up["point"] - 0.10) if up["point"] is not None else None,
        "tail_lower_cond": lo["point"], "tail_lower_cond_ci_gid": lo["ci_gid"],
        "tail_lower_excess": (lo["point"] - 0.10) if lo["point"] is not None else None,
        "tail_opp_cond": opp["point"], "tail_opp_cond_ci_gid": opp["ci_gid"],
        "gaussian_rho_resid": rho_g, "gaussian_rho_spearman": rho_s,
        "student_t_df4_lambda": lam_t, "clayton_theta_lower": theta_l,
        "clayton_lambda_lower": lam_clay_l, "clayton_lambda_upper": lam_clay_l,
        "copula_note": "Clayton fitted by Kendall tau inversion; survival version for upper tail; Gaussian/Student-t computed for diagnostic comparison",
    }


def analyze_nba(hist, raw26):
    log("NBA: analyzing historical + 2026-27 raw box panels")
    coverage = {
        "hist_rows": int(len(hist)), "hist_games": int(hist["gid"].nunique()),
        "hist_dates": int(hist["date"].nunique()), "hist_date_min": hist["date"].min(),
        "hist_date_max": hist["date"].max(),
        "hist_by_season": hist.groupby("season_label").agg(
            rows=("gid", "size"), games=("gid", "nunique"),
            blk1=("y_blk", "mean"), min24=("y_min", "mean"), pf3=("y_pf", "mean")).to_dict("index"),
        "raw_rows": int(len(raw26)), "raw_games": int(raw26["gid"].nunique()) if len(raw26) else 0,
        "raw_dates": int(raw26["slate_date"].nunique()) if len(raw26) else 0,
        "raw_dec_rows": int(raw26["is_dec2026"].sum()) if len(raw26) else 0,
        "raw_dec_games": int(raw26.loc[raw26["is_dec2026"], "gid"].nunique()) if len(raw26) else 0,
        "raw_dec_dates": int(raw26.loc[raw26["is_dec2026"], "slate_date"].nunique()) if len(raw26) else 0,
        "raw_date_min": raw26["slate_date"].min() if len(raw26) else None,
        "raw_date_max": raw26["slate_date"].max() if len(raw26) else None,
    }
    wf = []
    emp = []
    creative = []
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    for fold, tr_seasons, te_season in folds:
        tr = hist[hist["season_label"].isin(tr_seasons) & (hist["prior_games"] >= 1)].copy()
        te = hist[(hist["season_label"] == te_season) & (hist["prior_games"] >= 1)].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        assert overlap == 0, "NBA gid overlap %s" % overlap
        p_leg_tr, p_leg_te = {}, {}
        for leg in ("y_blk", "y_min", "y_pf"):
            p_leg_tr[leg] = fit_predict_logit(tr[NBA_FEATS], tr[leg], tr[NBA_FEATS])
            p_leg_te[leg] = fit_predict_logit(tr[NBA_FEATS], tr[leg], te[NBA_FEATS])
        y1s, y2s, p1s, p2s = [], [], [], []
        for name, l1, l2, _, _ in NBA_PAIRS:
            y1s.append(tr[l1].to_numpy(float)); y2s.append(tr[l2].to_numpy(float))
            p1s.append(p_leg_tr[l1]); p2s.append(p_leg_tr[l2])
        rho_pool = fit_rho_mle(np.concatenate(y1s), np.concatenate(y2s),
                               np.concatenate(p1s), np.concatenate(p2s))
        pair_rows = {}
        for name, l1, l2, s1, s2 in NBA_PAIRS:
            rho_pair = fit_rho_mle(tr[l1], tr[l2], p_leg_tr[l1], p_leg_tr[l2])
            rho_shrunk = shrink_rho(rho_pair, rho_pool, len(tr))
            p_base = bvn_cdf(p_leg_te[l1], p_leg_te[l2], rho_pool)
            p_model = bvn_cdf(p_leg_te[l1], p_leg_te[l2], rho_shrunk)
            y_joint = te[l1].to_numpy(float) * te[l2].to_numpy(float)
            summary, _ = make_score_cells("NBA", fold, name, y_joint, p_model, p_base,
                                          te["gid"], te["date"])
            summary.update({"rho_pool_train": rho_pool, "rho_pair_train": rho_pair,
                            "rho_shrunk_train": rho_shrunk,
                            "rho_model_role": "pair-specific shrunk toward pooled"})
            wf.append(summary)
            pair_rows[name] = {"rho_pair": rho_pair, "rho_shrunk": rho_shrunk,
                               "p_base_te": p_base, "p_model_te": p_model,
                               "p_leg_tr": p_leg_tr, "p_leg_te": p_leg_te,
                               "y_te": y_joint, "stat1": s1, "stat2": s2, "l1": l1, "l2": l2}
            dep = dependence_stats(tr[s1], tr[s2], te[s1], te[s2], tr, te,
                                   te["gid"], te["date"], NBA_FEATS, "%s_%s" % (fold, name))
            dep["fold"] = fold
            dep["pair"] = name
            emp.append(dep)
            add_corr_test("NBA", fold, "%s_resid_corr" % name, {
                "point": dep["residual_pearson"], "ci_gid": dep["residual_pearson_ci_gid"],
                "p_gid": dep["residual_pearson_p_gid"]}, len(te), te["gid"].nunique(), te["date"].nunique())
        # triple all three
        ytri_tr = tr["y_blk"].to_numpy(float) * tr["y_min"].to_numpy(float) * tr["y_pf"].to_numpy(float)
        ytri_te = te["y_blk"].to_numpy(float) * te["y_min"].to_numpy(float) * te["y_pf"].to_numpy(float)
        rho_tri = fit_rho_triple(ytri_tr, p_leg_tr["y_blk"], p_leg_tr["y_min"], p_leg_tr["y_pf"])
        rho_tri_shrunk = shrink_rho(rho_tri, rho_pool, len(tr))
        p_base_tri = trivar_cdf(p_leg_te["y_blk"], p_leg_te["y_min"], p_leg_te["y_pf"], max(rho_pool, 0.0))
        p_model_tri = trivar_cdf(p_leg_te["y_blk"], p_leg_te["y_min"], p_leg_te["y_pf"], rho_tri_shrunk)
        summary, _ = make_score_cells("NBA", fold, "TRIPLE_BK_MIN_PF", ytri_te, p_model_tri, p_base_tri,
                                      te["gid"], te["date"])
        summary.update({"rho_pool_train": rho_pool, "rho_triple_train": rho_tri,
                        "rho_shrunk_train": rho_tri_shrunk,
                        "rho_model_role": "triple equicorr shrunk toward pooled"})
        wf.append(summary)
        # Creative C1: crew_z * prior foul rate on primary MIN_PF pair
        pr = pair_rows["MIN_PF"]
        z_tr_raw = pd.to_numeric(tr["crew_z"], errors="coerce").fillna(0) * tr["prior_pf36"]
        z_te_raw = pd.to_numeric(te["crew_z"], errors="coerce").fillna(0) * te["prior_pf36"]
        mu, sd = float(z_tr_raw.mean()), float(z_tr_raw.std())
        sd = sd if sd > 1e-9 else 1.0
        z_tr = ((z_tr_raw - mu) / sd).to_numpy(float)
        z_te = ((z_te_raw - mu) / sd).to_numpy(float)
        p_model_tr = bvn_cdf(pr["p_leg_tr"]["y_min"], pr["p_leg_tr"]["y_pf"], pr["rho_shrunk"])
        ytr_pair = tr["y_min"].to_numpy(float) * tr["y_pf"].to_numpy(float)
        theta = fit_offset_logit(p_model_tr, z_tr, ytr_pair, l2=2.0)
        p_cre = predict_offset_logit(pr["p_model_te"], z_te, theta)
        csum, _ = make_score_cells("NBA", fold, "CREATIVE_C1_CREW_PF", pr["y_te"], p_cre,
                                   pr["p_model_te"], te["gid"], te["date"])
        csum.update({"creative": "C1 NBA referee crew z x prior PF/36 (MIN_PF pair)",
                     "theta": theta.tolist(), "z_train_mean": mu, "z_train_sd": sd})
        creative.append(csum)
    # Full train (2023-2025) zero-refit for F3 NBA outcome-only
    tr_all = hist[hist["prior_games"] >= 1].copy()
    p_all_tr = {leg: fit_predict_logit(tr_all[NBA_FEATS], tr_all[leg], tr_all[NBA_FEATS]) for leg in ("y_blk", "y_min", "y_pf")}
    y1s, y2s, p1s, p2s = [], [], [], []
    for name, l1, l2, _, _ in NBA_PAIRS:
        y1s.append(tr_all[l1].to_numpy(float)); y2s.append(tr_all[l2].to_numpy(float))
        p1s.append(p_all_tr[l1]); p2s.append(p_all_tr[l2])
    rho_pool_all = fit_rho_mle(np.concatenate(y1s), np.concatenate(y2s),
                               np.concatenate(p1s), np.concatenate(p2s))
    f3_rows = {}
    base_rates = {leg: float(hist[leg].mean()) for leg in ("y_blk", "y_min", "y_pf")}
    if len(raw26) > 0:
        raw_dec = raw26[raw26["is_dec2026"]].copy()
        for slice_name, sl in (("F3_Dec2026", raw_dec), ("F3_2026_27_full", raw26)):
            for name, l1, l2, s1, s2 in NBA_PAIRS:
                rho_pair = fit_rho_mle(tr_all[l1], tr_all[l2], p_all_tr[l1], p_all_tr[l2])
                rho_shrunk = shrink_rho(rho_pair, rho_pool_all, len(tr_all))
                p1_const = np.full(len(sl), base_rates[l1])
                p2_const = np.full(len(sl), base_rates[l2])
                p_base = bvn_cdf(p1_const, p2_const, rho_pool_all)
                p_model = bvn_cdf(p1_const, p2_const, rho_shrunk)
                y_joint = sl[l1].to_numpy(float) * sl[l2].to_numpy(float)
                summary, _ = make_score_cells("NBA", slice_name, name, y_joint, p_model, p_base,
                                              sl["gid"], sl["slate_date"])
                summary.update({"rho_pool_train": rho_pool_all, "rho_pair_train": rho_pair,
                                "rho_shrunk_train": rho_shrunk, "constant_marginals_train_base_rates": base_rates,
                                "market_price": "unavailable (no NBA blocks/fouls/minutes quotes)"})
                wf.append(summary)
            ytri = sl["y_blk"].to_numpy(float) * sl["y_min"].to_numpy(float) * sl["y_pf"].to_numpy(float)
            p_base_tri = trivar_cdf(np.full(len(sl), base_rates["y_blk"]),
                                    np.full(len(sl), base_rates["y_min"]),
                                    np.full(len(sl), base_rates["y_pf"]), max(rho_pool_all, 0.0))
            rho_tri = fit_rho_triple(tr_all["y_blk"].to_numpy(float) * tr_all["y_min"].to_numpy(float) * tr_all["y_pf"].to_numpy(float),
                                     p_all_tr["y_blk"], p_all_tr["y_min"], p_all_tr["y_pf"])
            rho_tri_shrunk = shrink_rho(rho_tri, rho_pool_all, len(tr_all))
            p_model_tri = trivar_cdf(np.full(len(sl), base_rates["y_blk"]),
                                     np.full(len(sl), base_rates["y_min"]),
                                     np.full(len(sl), base_rates["y_pf"]), rho_tri_shrunk)
            summary, _ = make_score_cells("NBA", slice_name, "TRIPLE_BK_MIN_PF", ytri, p_model_tri, p_base_tri,
                                          sl["gid"], sl["slate_date"])
            summary.update({"rho_pool_train": rho_pool_all, "rho_triple_train": rho_tri,
                            "rho_shrunk_train": rho_tri_shrunk, "market_price": "unavailable"})
            wf.append(summary)
            dep = dependence_stats(tr_all["blk"], tr_all["min"], sl["blk"], sl["min"], tr_all, sl,
                                   sl["gid"], sl["slate_date"], NBA_FEATS, "%s_BK_MIN" % slice_name)
            dep["fold"] = slice_name
            dep["pair"] = "BK_MIN"
            emp.append(dep)
        # F3 empirical stats for all pairs (raw stats; no prior features in raw box)
        for name, l1, l2, s1, s2 in NBA_PAIRS[1:]:
            dep = dependence_stats(tr_all[s1], tr_all[s2], raw_dec[s1], raw_dec[s2], tr_all, raw_dec,
                                   raw_dec["gid"], raw_dec["slate_date"], NBA_FEATS, "F3_Dec2026_%s" % name)
            dep["fold"] = "F3_Dec2026"
            dep["pair"] = name
            emp.append(dep)
    return {"coverage": coverage, "wf_cells": wf, "empirical": emp, "creative": creative,
            "f3_market_available": False,
            "f3_note": "NBA blocks/fouls/minutes have no local historical or F3 market quotes; outcome-only mechanism tests only"}


def cluster_boot_ratio(num, den_ind, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float)
    den_ind = np.asarray(den_ind, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(num.sum() / den_ind.sum()) if den_ind.sum() > 0 else None
    if C < 2 or den_ind.sum() <= 0:
        return {"point": point, "ci_gid": [None, None], "p_gid": None}
    idx = _cluster_idx(C, B, seed)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den_ind, minlength=C)
    dn = sn[idx].sum(axis=1)
    dd = sd[idx].sum(axis=1)
    draws = np.where(dd > 0, dn / np.where(dd > 0, dd, 1.0), np.nan)
    return {"point": point, "ci_gid": _pct_ci(draws), "p_gid": _p_two(draws)}


def _rb_infer_market_pairs(rb_pairs, legs, markup_2leg):
    yes = legs[(legs["side"] == "YES") & legs["team"].notna() & legs["position"].notna()].copy()
    yes = yes.sort_values(["gid", "k"]).drop_duplicates(["gid", "k"])
    idx = yes.set_index(["gid", "k"])[['fair', 'ask', 'hit', 'line']]
    rows = []
    for _, r in rb_pairs.iterrows():
        if int(r["season"]) not in (2023, 2024, 2025):
            continue
        ks = r["starter_k"]
        kb = r["backup_k"]
        key_s = (r["gid"], ks)
        key_b = (r["gid"], kb)
        if key_s not in idx.index or key_b not in idx.index:
            continue
        vs = idx.loc[key_s]
        vb = idx.loc[key_b]
        rows.append({
            "gid": r["gid"], "date": r["date"], "season": int(r["season"]),
            "team": r["team"], "starter_k": ks, "backup_k": kb,
            "p1O": float(vs["fair"]), "p2O": float(vb["fair"]),
            "ask1O": float(vs["ask"]), "ask2O": float(vb["ask"]),
            "line_s": float(vs["line"]), "line_b": float(vb["line"]),
            "y1O": int(vs["hit"]), "y2O": int(vb["hit"]),
            "backup_share": float(r["backup_share"]),
            "team_pass_rate": float(r["team_pass_rate"]) if pd.notna(r["team_pass_rate"]) else np.nan,
            "starter_prior_carries": float(r["starter_prior_carries"]),
            "backup_prior_carries": float(r["backup_prior_carries"]),
        })
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df
    med = float(df["team_pass_rate"].median())
    df["team_pass_rate"] = df["team_pass_rate"].fillna(med)
    return df


def analyze_nfl_rb(d, rb_pairs, legs, legs_audit, markup_2leg):
    log("NFL RB: building market pairs and outcome panels")
    mp = _rb_infer_market_pairs(rb_pairs, legs, markup_2leg)
    wf = []
    creative = []
    emp = []
    folds = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
    for fold, tr_years, te_year in folds:
        tr = mp[mp["season"].isin(tr_years)].copy()
        te = mp[mp["season"] == te_year].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        assert overlap == 0, "RB gid overlap %s" % overlap
        rho_pool = fit_rho_mle(tr["y1O"], tr["y2O"], tr["p1O"], tr["p2O"])
        thr = float(tr["backup_share"].median())
        lo_tr = tr[tr["backup_share"] < thr]
        hi_tr = tr[tr["backup_share"] >= thr]
        rho_lo = fit_rho_mle(lo_tr["y1O"], lo_tr["y2O"], lo_tr["p1O"], lo_tr["p2O"]) if len(lo_tr) >= 20 else rho_pool
        rho_hi = fit_rho_mle(hi_tr["y1O"], hi_tr["y2O"], hi_tr["p1O"], hi_tr["p2O"]) if len(hi_tr) >= 20 else rho_pool
        rho_lo_s = shrink_rho(rho_lo, rho_pool, len(lo_tr), k=100.0)
        rho_hi_s = shrink_rho(rho_hi, rho_pool, len(hi_tr), k=100.0)
        rho_tr = np.where(tr["backup_share"] < thr, rho_lo_s, rho_hi_s)
        rho_te = np.where(te["backup_share"] < thr, rho_lo_s, rho_hi_s)
        p11_b, p10_b, p01_b, p00_b = joint_pattern_probs(te["p1O"], te["p2O"], rho_pool)
        p11_m, p10_m, p01_m, p00_m = joint_pattern_probs(te["p1O"], te["p2O"], rho_te)
        y1O = te["y1O"].to_numpy(float); y2O = te["y2O"].to_numpy(float)
        arms = [
            ("both_over", p11_m, p11_b, y1O * y2O),
            ("starter_over_backup_under", p10_m, p10_b, y1O * (1 - y2O)),
            ("starter_under_backup_over", p01_m, p01_b, (1 - y1O) * y2O),
            ("both_under", p00_m, p00_b, (1 - y1O) * (1 - y2O)),
        ]
        for arm, pm, pb, yy in arms:
            summary, _ = make_score_cells("NFL_RB", fold, arm, yy, pm, pb, te["gid"], te["date"])
            roi = add_roi_diagnostic(summary, arm, "NFL_RB", fold, yy, pm, pb, te["gid"], te["date"], markup_2leg)
            summary.update({
                "rho_pool_train": rho_pool, "rho_role_low_train": rho_lo_s,
                "rho_role_high_train": rho_hi_s, "role_threshold_backup_share": thr,
                "role_shrink_k": 100.0, "counterfactual_roi": roi,
                "rho_model_role": "role-conditioned on pregame backup prior carry share (low/high split)",
            })
            wf.append(summary)
        # core model train probabilities for creative C2
        p1_tr = tr["p1O"].to_numpy(float)
        p2_tr = tr["p2O"].to_numpy(float)
        y1_tr = tr["y1O"].to_numpy(float); y2_tr = tr["y2O"].to_numpy(float)
        rho_role_tr = np.where(tr["backup_share"] < thr, rho_lo_s, rho_hi_s)
        p_core_tr = bvn_cdf(p1_tr, p2_tr, rho_role_tr)
        y_tr = y1_tr * y2_tr
        mu, sd = float(tr["team_pass_rate"].mean()), float(tr["team_pass_rate"].std())
        sd = sd if sd > 1e-9 else 1.0
        z_tr = ((tr["team_pass_rate"] - mu) / sd).to_numpy(float)
        z_te = ((te["team_pass_rate"] - mu) / sd).to_numpy(float)
        theta = fit_offset_logit(p_core_tr, z_tr, y_tr, l2=2.0)
        p_core_te = bvn_cdf(te["p1O"], te["p2O"], rho_te)
        p_cre = predict_offset_logit(p_core_te, z_te, theta)
        csum, _ = make_score_cells("NFL_RB", fold, "CREATIVE_C2_PBP_PASS_RATE",
                                   te["y1O"].to_numpy(float) * te["y2O"].to_numpy(float),
                                   p_cre, p_core_te, te["gid"], te["date"])
        csum.update({"creative": "C2 NFL RB team prior pass rate (PBP) adjustment on both_over core",
                     "theta": theta.tolist(), "z_train_mean": mu, "z_train_sd": sd})
        creative.append(csum)
        # empirical continuous dependence on test
        trp = rb_pairs[rb_pairs["season"].isin(tr_years)].copy()
        tep = rb_pairs[rb_pairs["season"] == te_year].copy()
        for label, s1c, s2c, f1, f2 in (
                ("RUSH", "starter_rush", "backup_rush", "starter_prior_rush", "backup_prior_rush"),
                ("SNAP", "starter_snap", "backup_snap", "starter_prior_snap", "backup_prior_snap")):
            a_tr = trp[s1c].to_numpy(float); b_tr = trp[s2c].to_numpy(float)
            a_te = tep[s1c].to_numpy(float); b_te = tep[s2c].to_numpy(float)
            m_tr = np.isfinite(a_tr) & np.isfinite(b_tr)
            m_te = np.isfinite(a_te) & np.isfinite(b_te)
            Xtr = np.column_stack([np.ones(m_tr.sum()), trp.loc[m_tr, f1], trp.loc[m_tr, "starter_prior_carries" if label == "RUSH" else "starter_prior_snap"]])
            Xte = np.column_stack([np.ones(m_te.sum()), tep.loc[m_te, f1], tep.loc[m_te, "starter_prior_carries" if label == "RUSH" else "starter_prior_snap"]])
            # separate residualization for starter/backup
            def resid_pair(tr_df, te_df, xcol, ycol, fx, fy, m_t, m_e):
                Xa = np.column_stack([np.ones(m_t.sum()), tr_df.loc[m_t, fx]])
                Xb = np.column_stack([np.ones(m_t.sum()), tr_df.loc[m_t, fy]])
                ba = np.linalg.lstsq(Xa, tr_df.loc[m_t, xcol].to_numpy(float), rcond=None)[0]
                bb = np.linalg.lstsq(Xb, tr_df.loc[m_t, ycol].to_numpy(float), rcond=None)[0]
                Xae = np.column_stack([np.ones(m_e.sum()), te_df.loc[m_e, fx]])
                Xbe = np.column_stack([np.ones(m_e.sum()), te_df.loc[m_e, fy]])
                return te_df.loc[m_e, xcol].to_numpy(float) - Xae @ ba, te_df.loc[m_e, ycol].to_numpy(float) - Xbe @ bb
            xcol = s1c; ycol = s2c
            fx = ("starter_prior_rush" if label == "RUSH" else "starter_prior_snap")
            fy = ("backup_prior_rush" if label == "RUSH" else "backup_prior_snap")
            r1, r2 = resid_pair(trp, tep, xcol, ycol, fx, fy, m_tr, m_te)
            gids = tep.loc[m_te, "gid"].to_numpy()
            dates = tep.loc[m_te, "date"].to_numpy()
            tau = float(spearmanr(a_te[m_te], b_te[m_te]).statistic) if m_te.sum() > 3 else 0.0
            pc = cluster_boot_corr(a_te[m_te], b_te[m_te], gids)
            rc = cluster_boot_corr(r1, r2, gids)
            q90a, q10a = np.quantile(a_tr[m_tr], 0.9), np.quantile(a_tr[m_tr], 0.1)
            q90b, q10b = np.quantile(b_tr[m_tr], 0.9), np.quantile(b_tr[m_tr], 0.1)
            hi_lo = cluster_boot_ratio(((a_te[m_te] > q90a) & (b_te[m_te] < q10b)).astype(float),
                                       (a_te[m_te] > q90a).astype(float), gids)
            hi_hi = cluster_boot_ratio(((a_te[m_te] > q90a) & (b_te[m_te] > q90b)).astype(float),
                                       (a_te[m_te] > q90a).astype(float), gids)
            rho_g = float(np.clip(rc["point"] if rc.get("point") is not None else 0.0, -0.95, 0.95))
            try:
                from scipy.stats import t as tdist
                lam_t = float(2.0 * tdist.cdf(-math.sqrt(5.0 * (1.0 - rho_g) / max(1.0 + rho_g, 1e-6)), 5.0))
            except Exception:
                lam_t = None
            theta_l = (2.0 * tau / (1.0 - tau)) if 0.0 < tau < 1.0 else 0.0
            emp.append({
                "fold": fold, "pair": "RB_%s" % label, "n_test": int(m_te.sum()),
                "n_games": int(len(set(gids))), "n_dates": int(len(set(dates))),
                "spearman": tau, "pearson": pc["point"], "pearson_ci_gid": pc["ci_gid"],
                "pearson_p_gid": pc["p_gid"],
                "residual_pearson": rc["point"], "residual_pearson_ci_gid": rc["ci_gid"],
                "residual_pearson_p_gid": rc["p_gid"],
                "train_q90_starter": float(q90a), "train_q10_backup": float(q10b),
                "tail_starter_high_backup_low_cond": hi_lo["point"],
                "tail_starter_high_backup_low_ci_gid": hi_lo["ci_gid"],
                "tail_starter_high_backup_low_excess": (hi_lo["point"] - 0.10) if hi_lo["point"] is not None else None,
                "tail_both_high_cond": hi_hi["point"], "tail_both_high_ci_gid": hi_hi["ci_gid"],
                "gaussian_rho_resid": rho_g, "student_t_df4_lambda": lam_t,
                "clayton_theta_lower": theta_l,
                "clayton_lambda_lower": float(2.0 ** (-1.0 / theta_l)) if theta_l > 0 else 0.0,
                "clayton_lambda_upper": float(2.0 ** (-1.0 / theta_l)) if theta_l > 0 else 0.0,
            })
    # F3 2026-27 outcome panel (zero-refit; no NFL player-prop asks)
    trp = rb_pairs[rb_pairs["season"].isin([2023, 2024, 2025])].copy()
    tep_all = rb_pairs[rb_pairs["season"] == 2026].copy()
    if len(tep_all) > 0:
        # continuous F3 dependence
        for label, s1c, s2c, fx, fy in (
                ("RUSH", "starter_rush", "backup_rush", "starter_prior_rush", "backup_prior_rush"),
                ("SNAP", "starter_snap", "backup_snap", "starter_prior_snap", "backup_prior_snap")):
            m_tr = trp[s1c].notna() & trp[s2c].notna()
            m_te = tep_all[s1c].notna() & tep_all[s2c].notna()
            Xa = np.column_stack([np.ones(m_tr.sum()), trp.loc[m_tr, fx]])
            Xb = np.column_stack([np.ones(m_tr.sum()), trp.loc[m_tr, fy]])
            ba = np.linalg.lstsq(Xa, trp.loc[m_tr, s1c].to_numpy(float), rcond=None)[0]
            bb = np.linalg.lstsq(Xb, trp.loc[m_tr, s2c].to_numpy(float), rcond=None)[0]
            r1 = tep_all.loc[m_te, s1c].to_numpy(float) - np.column_stack([np.ones(m_te.sum()), tep_all.loc[m_te, fx]]) @ ba
            r2 = tep_all.loc[m_te, s2c].to_numpy(float) - np.column_stack([np.ones(m_te.sum()), tep_all.loc[m_te, fy]]) @ bb
            gids = tep_all.loc[m_te, "gid"].to_numpy(); dates = tep_all.loc[m_te, "date"].to_numpy()
            tau = float(spearmanr(tep_all.loc[m_te, s1c], tep_all.loc[m_te, s2c]).statistic)
            pc = cluster_boot_corr(tep_all.loc[m_te, s1c], tep_all.loc[m_te, s2c], gids)
            rc = cluster_boot_corr(r1, r2, gids)
            q90a, q10b = np.quantile(trp.loc[m_tr, s1c], 0.9), np.quantile(trp.loc[m_tr, s2c], 0.1)
            hi_lo = cluster_boot_ratio(((tep_all.loc[m_te, s1c].to_numpy(float) > q90a) & (tep_all.loc[m_te, s2c].to_numpy(float) < q10b)).astype(float),
                                       (tep_all.loc[m_te, s1c].to_numpy(float) > q90a).astype(float), gids)
            emp.append({
                "fold": "F3_2026_27_full", "pair": "RB_%s" % label,
                "n_test": int(m_te.sum()), "n_games": int(len(set(gids))), "n_dates": int(len(set(dates))),
                "spearman": tau, "pearson": pc["point"], "pearson_ci_gid": pc["ci_gid"],
                "pearson_p_gid": pc["p_gid"], "residual_pearson": rc["point"],
                "residual_pearson_ci_gid": rc["ci_gid"], "residual_pearson_p_gid": rc["p_gid"],
                "tail_starter_high_backup_low_cond": hi_lo["point"],
                "tail_starter_high_backup_low_ci_gid": hi_lo["ci_gid"],
                "tail_starter_high_backup_low_excess": (hi_lo["point"] - 0.10) if hi_lo["point"] is not None else None,
                "gaussian_rho_resid": float(np.clip(rc["point"], -0.95, 0.95)),
                "student_t_df4_lambda": None, "clayton_theta_lower": None, "clayton_lambda_lower": None,
                "clayton_lambda_upper": None,
            })
        # fixed-threshold binary zero-refit outcome test (train thresholds 40 / 15 yards)
        thr_s, thr_b = 40.0, 15.0
        y1_tr = (trp["starter_rush"].to_numpy(float) >= thr_s).astype(float)
        y2_tr = (trp["backup_rush"].to_numpy(float) >= thr_b).astype(float)
        p1c = float(y1_tr.mean()); p2c = float(y2_tr.mean())
        rho_pool_f = fit_rho_mle(y1_tr, y2_tr, np.full(len(y1_tr), p1c), np.full(len(y1_tr), p2c))
        thr_share = float(trp["backup_share"].median())
        lo = trp["backup_share"] < thr_share
        rho_lo = fit_rho_mle(y1_tr[lo], y2_tr[lo], np.full(lo.sum(), p1c), np.full(lo.sum(), p2c)) if lo.sum() >= 20 else rho_pool_f
        rho_hi = fit_rho_mle(y1_tr[~lo], y2_tr[~lo], np.full((~lo).sum(), p1c), np.full((~lo).sum(), p2c)) if (~lo).sum() >= 20 else rho_pool_f
        rho_lo_s = shrink_rho(rho_lo, rho_pool_f, int(lo.sum()), k=100.0)
        rho_hi_s = shrink_rho(rho_hi, rho_pool_f, int((~lo).sum()), k=100.0)
        _, _, _, _ = joint_pattern_probs(np.array([p1c]), np.array([p2c]), rho_pool_f)
        # fit C2 theta on train core fixed-threshold model
        rho_role_tr = np.where(lo, rho_lo_s, rho_hi_s)
        p_core_tr = bvn_cdf(np.full(len(trp), p1c), np.full(len(trp), p2c), rho_role_tr)
        y_tr_f = y1_tr * y2_tr
        mu, sd = float(trp["team_pass_rate"].mean()), float(trp["team_pass_rate"].std())
        sd = sd if sd > 1e-9 else 1.0
        z_tr = ((trp["team_pass_rate"] - mu) / sd).to_numpy(float)
        theta_f = fit_offset_logit(p_core_tr, z_tr, y_tr_f, l2=2.0)
        for slice_name, sl in (("F3_2026_27_full", tep_all),
                               ("F3_Dec2026", tep_all[(tep_all["date"] >= "2026-12-01") & (tep_all["date"] <= "2026-12-31")])):
            if len(sl) == 0:
                continue
            y1t = (sl["starter_rush"].to_numpy(float) >= thr_s).astype(float)
            y2t = (sl["backup_rush"].to_numpy(float) >= thr_b).astype(float)
            yt = y1t * y2t
            p1a = np.full(len(sl), p1c); p2a = np.full(len(sl), p2c)
            p_b = bvn_cdf(p1a, p2a, rho_pool_f)
            rho_te = np.where(sl["backup_share"].to_numpy(float) < thr_share, rho_lo_s, rho_hi_s)
            p_m = bvn_cdf(p1a, p2a, rho_te)
            summary, _ = make_score_cells("NFL_RB", slice_name, "fixed_threshold_both_over", yt, p_m, p_b,
                                          sl["gid"], sl["date"])
            summary.update({"thresholds_yards": [thr_s, thr_b], "train_marginals": [p1c, p2c],
                            "rho_pool_train": rho_pool_f, "rho_role_low_train": rho_lo_s,
                            "rho_role_high_train": rho_hi_s, "role_threshold_backup_share": thr_share,
                            "market_price": "unavailable (no F3 NFL player-prop asks)"})
            wf.append(summary)
            z_te = ((sl["team_pass_rate"] - mu) / sd).to_numpy(float)
            p_cre = predict_offset_logit(p_m, z_te, theta_f)
            csum, _ = make_score_cells("NFL_RB", slice_name, "CREATIVE_C2_PBP_PASS_RATE_fixed_thr",
                                       yt, p_cre, p_m, sl["gid"], sl["date"])
            csum.update({"creative": "C2 NFL RB team prior pass rate (PBP) adjustment on fixed-threshold both_over",
                         "theta": theta_f.tolist(), "market_price": "unavailable"})
            creative.append(csum)
    return {
        "coverage": {
            "market_pair_rows": int(len(mp)),
            "market_pairs_by_season": mp.groupby("season").size().to_dict() if len(mp) else {},
            "outcome_pairs_rows": int(len(rb_pairs)),
            "outcome_pairs_by_season": rb_pairs.groupby("season").size().to_dict(),
            "outcome_pairs_2026_dec_rows": int(len(tep_all[(tep_all["date"] >= "2026-12-01") & (tep_all["date"] <= "2026-12-31")])) if len(tep_all) else 0,
            "f3_market_available": False,
            "f3_note": "No NFL player-prop asks in quote_time_log/results.jsonl/forward_legs; outcome-only zero-refit checks",
        },
        "wf_cells": wf, "empirical": emp, "creative": creative,
        "legs_audit": legs_audit,
    }


def cluster_boot_ratio(num, den_ind, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float)
    den_ind = np.asarray(den_ind, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(num.sum() / den_ind.sum()) if den_ind.sum() > 0 else None
    if C < 2 or den_ind.sum() <= 0:
        return {"point": point, "ci_gid": [None, None], "p_gid": None}
    idx = _cluster_idx(C, B, seed)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den_ind, minlength=C)
    dn = sn[idx].sum(axis=1)
    dd = sd[idx].sum(axis=1)
    draws = np.where(dd > 0, dn / np.where(dd > 0, dd, 1.0), np.nan)
    return {"point": point, "ci_gid": _pct_ci(draws), "p_gid": _p_two(draws)}


def cluster_boot_ratio(num, den_ind, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float)
    den_ind = np.asarray(den_ind, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(num.sum() / den_ind.sum()) if den_ind.sum() > 0 else None
    if C < 2 or den_ind.sum() <= 0:
        return {"point": point, "ci_gid": [None, None], "p_gid": None}
    idx = _cluster_idx(C, B, seed)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den_ind, minlength=C)
    dn = sn[idx].sum(axis=1)
    dd = sd[idx].sum(axis=1)
    draws = np.where(dd > 0, dn / np.where(dd > 0, dd, 1.0), np.nan)
    return {"point": point, "ci_gid": _pct_ci(draws), "p_gid": _p_two(draws)}


def _build_qb_market_arms(legs, d, nfl_games, def_map):
    qb = legs[(legs["side"] == "YES") & (legs["position"] == "QB") & legs["team"].notna()].copy()
    ds2 = d[["gid", "k", "offense_snaps_ewm10", "games_played_prior"]].drop_duplicates(["gid", "k"])
    qb = qb.merge(ds2, on=["gid", "k"], how="left")
    qb["prior_off"] = pd.to_numeric(qb.get("offense_snaps_ewm10"), errors="coerce").fillna(0.0)
    qb = qb.sort_values(["gid", "team", "prior_off"], ascending=[True, True, False])
    qb = qb.drop_duplicates(["gid", "team"], keep="first").copy()
    qb["opp_pass_epa_db"] = pd.MultiIndex.from_frame(qb[["gid", "opponent"]]).map(
        def_map.set_index(["game_id", "defteam"])["prior_opp_pass_epa_db"])
    g = nfl_games.set_index("game_id")
    rows = []
    for _, r in qb.iterrows():
        gid = r["gid"]
        if gid not in g.index:
            continue
        gm = g.loc[gid]
        if pd.isna(gm["home_score"]) or pd.isna(gm["away_score"]):
            continue
        team = r["team"]
        is_home = (team == gm["home_team"])
        tsp = gm["home_score"] if is_home else gm["away_score"]
        osp = gm["away_score"] if is_home else gm["home_score"]
        win = 1.0 if tsp > osp else 0.0
        cover = gm["home_cover"] if is_home else gm["away_cover"]
        fair_win = gm["fair_home_win"] if is_home else gm["fair_away_win"]
        fair_cover = gm["fair_home_cover"] if is_home else gm["fair_away_cover"]
        push = int(gm.get("push", 0))
        rows.append({
            "gid": gid, "date": r["date"], "season": int(r["season_ds"]),
            "team": team, "k": r["k"], "player_key": r.get("player_key"),
            "p1": float(r["fair"]), "y1": int(r["hit"]),
            "fair_win": float(fair_win) if math.isfinite(fair_win) else np.nan,
            "team_win": win, "fair_cover": float(fair_cover) if math.isfinite(fair_cover) else np.nan,
            "team_cover": float(cover) if cover is not None and math.isfinite(cover) else np.nan,
            "push": push, "line": float(r["line"]),
            "opp_pass_epa_db": float(r["opp_pass_epa_db"]) if pd.notna(r.get("opp_pass_epa_db")) else np.nan,
        })
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return pd.DataFrame(), pd.DataFrame()
    med = float(df["opp_pass_epa_db"].median()) if df["opp_pass_epa_db"].notna().any() else 0.0
    df["opp_pass_epa_db"] = df["opp_pass_epa_db"].fillna(med)
    dfw = df[df["fair_win"].notna()].copy()
    dfw["p2"] = dfw["fair_win"]
    dfw["y2"] = dfw["team_win"].astype(float)
    dfw["y"] = dfw["y1"].astype(float) * dfw["y2"]
    dfc = df[(df["push"] == 0) & df["fair_cover"].notna() & df["team_cover"].notna()].copy()
    dfc["p2"] = dfc["fair_cover"]
    dfc["y2"] = dfc["team_cover"].astype(float)
    dfc["y"] = dfc["y1"].astype(float) * dfc["y2"]
    return dfw, dfc


def analyze_nfl_qb(d, qb_outcomes, legs, legs_audit, nfl_games, def_map, markup_2leg):
    log("NFL QB: building market pair arms and outcome panels")
    dfw, dfc = _build_qb_market_arms(legs, d, nfl_games, def_map)
    wf = []
    creative = []
    emp = []
    primary_panel = []
    folds = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
    for fold, tr_years, te_year in folds:
        trw = dfw[dfw["season"].isin(tr_years)].copy()
        tew = dfw[dfw["season"] == te_year].copy()
        trc = dfc[dfc["season"].isin(tr_years)].copy()
        tec = dfc[dfc["season"] == te_year].copy()
        overlap = len(set(trw["gid"]) & set(tew["gid"]))
        assert overlap == 0, "QB gid overlap %s" % overlap
        y1p = np.concatenate([trw["y1"].to_numpy(float), trc["y1"].to_numpy(float)])
        y2p = np.concatenate([trw["y2"].to_numpy(float), trc["y2"].to_numpy(float)])
        p1p = np.concatenate([trw["p1"].to_numpy(float), trc["p1"].to_numpy(float)])
        p2p = np.concatenate([trw["p2"].to_numpy(float), trc["p2"].to_numpy(float)])
        rho_pool = fit_rho_mle(y1p, y2p, p1p, p2p)
        arm_data = []
        for arm, tr, te in (("qb_over_team_win", trw, tew), ("qb_over_team_cover", trc, tec)):
            rho_arm = fit_rho_mle(tr["y1"], tr["y2"], tr["p1"], tr["p2"])
            rho_shrunk = shrink_rho(rho_arm, rho_pool, len(tr))
            p_base = bvn_cdf(te["p1"], te["p2"], rho_pool)
            p_model = bvn_cdf(te["p1"], te["p2"], rho_shrunk)
            summary, _ = make_score_cells("NFL_QB", fold, arm, te["y"], p_model, p_base,
                                          te["gid"], te["date"])
            roi = add_roi_diagnostic(summary, arm, "NFL_QB", fold, te["y"], p_model, p_base,
                                     te["gid"], te["date"], markup_2leg)
            summary.update({"rho_pool_train": rho_pool, "rho_arm_train": rho_arm,
                            "rho_shrunk_train": rho_shrunk, "counterfactual_roi": roi,
                            "rho_model_role": "arm-specific shrunk toward pooled (win vs spread cover)"})
            wf.append(summary)
            arm_data.append((arm, tr, te, rho_shrunk, p_model))
            if arm == "qb_over_team_win":
                for i in range(len(te)):
                    primary_panel.append({
                        "date": str(te["date"].iloc[i]), "gid": str(te["gid"].iloc[i]),
                        "outcome": float(te["y"].iloc[i]),
                        "p_model": float(p_model[i]), "p_market": float(p_base[i]),
                        "fold": fold, "arm": arm,
                    })
        # Creative C3 on team-win arm: opponent prior pass EPA/dropback from PBP
        arm, tr, te, rho_shrunk, p_model_te = arm_data[0]
        p_core_tr = bvn_cdf(tr["p1"], tr["p2"], rho_shrunk)
        mu, sd = float(tr["opp_pass_epa_db"].mean()), float(tr["opp_pass_epa_db"].std())
        sd = sd if sd > 1e-9 else 1.0
        z_tr = ((tr["opp_pass_epa_db"] - mu) / sd).to_numpy(float)
        z_te = ((te["opp_pass_epa_db"] - mu) / sd).to_numpy(float)
        theta = fit_offset_logit(p_core_tr, z_tr, tr["y"].to_numpy(float), l2=2.0)
        p_cre = predict_offset_logit(p_model_te, z_te, theta)
        csum, _ = make_score_cells("NFL_QB", fold, "CREATIVE_C3_PBP_OPP_PASS_EPA",
                                   te["y"], p_cre, p_model_te, te["gid"], te["date"])
        csum.update({"creative": "C3 NFL QB opponent prior pass EPA per dropback (PBP) adjustment on win arm",
                     "theta": theta.tolist(), "z_train_mean": mu, "z_train_sd": sd})
        creative.append(csum)
        # empirical QB outcome correlations on test seasons from outcome panel
        trq = qb_outcomes[qb_outcomes["season"].isin(tr_years)].copy()
        teq = qb_outcomes[qb_outcomes["season"] == te_year].copy()
        for label, stat_col, out_col in (
                ("RUSH_YDS_X_WIN", "rush_yds", "team_win"),
                ("RUSH_YDS_X_MARGIN", "rush_yds", "team_margin"),
                ("CARRIES_X_WIN", "carries", "team_win"),
                ("CARRIES_X_MARGIN", "carries", "team_margin")):
            if len(teq) < 10:
                continue
            x_te = pd.to_numeric(teq[stat_col], errors="coerce").to_numpy(float)
            y_te = pd.to_numeric(teq[out_col], errors="coerce").to_numpy(float)
            pc = cluster_boot_corr(x_te, y_te, teq["gid"].to_numpy())
            # residualize on prior EWM features train-only
            feat = ["prior_rush_ewm", "prior_carries_ewm", "prior_off_ewm"] if stat_col == "rush_yds" else ["prior_carries_ewm", "prior_off_ewm"]
            mtr = trq[feat + [stat_col, out_col]].notna().all(axis=1)
            mte = teq[feat + [stat_col, out_col]].notna().all(axis=1)
            Xtr = np.column_stack([np.ones(mtr.sum()), trq.loc[mtr, feat].to_numpy(float)])
            Xte = np.column_stack([np.ones(mte.sum()), teq.loc[mte, feat].to_numpy(float)])
            bx = np.linalg.lstsq(Xtr, trq.loc[mtr, stat_col].to_numpy(float), rcond=None)[0]
            by = np.linalg.lstsq(Xtr, trq.loc[mtr, out_col].to_numpy(float), rcond=None)[0]
            rx = teq.loc[mte, stat_col].to_numpy(float) - Xte @ bx
            ry = teq.loc[mte, out_col].to_numpy(float) - Xte @ by
            rc = cluster_boot_corr(rx, ry, teq.loc[mte, "gid"].to_numpy())
            emp.append({"fold": fold, "pair": "QB_%s" % label, "n_test": int(len(teq)),
                        "n_games": int(teq["gid"].nunique()), "n_dates": int(teq["date"].nunique()),
                        "pearson": pc["point"], "pearson_ci_gid": pc["ci_gid"], "pearson_p_gid": pc["p_gid"],
                        "residual_pearson": rc["point"], "residual_pearson_ci_gid": rc["ci_gid"],
                        "residual_pearson_p_gid": rc["p_gid"]})
            add_corr_test("NFL_QB", fold, "%s_resid_corr" % label, {
                "point": rc["point"], "ci_gid": rc["ci_gid"], "p_gid": rc["p_gid"]},
                int(len(teq)), int(teq["gid"].nunique()), int(teq["date"].nunique()))
    # F3 2026-27 outcome panel zero-refit (no NFL player-prop asks)
    trq = qb_outcomes[qb_outcomes["season"].isin([2023, 2024, 2025])].copy()
    teq_all = qb_outcomes[qb_outcomes["season"] == 2026].copy()
    if len(teq_all) > 0:
        for slice_name, sl in (("F3_2026_27_full", teq_all),
                               ("F3_Dec2026", teq_all[(teq_all["date"] >= "2026-12-01") & (teq_all["date"] <= "2026-12-31")])):
            if len(sl) == 0:
                continue
            for label, stat_col, out_col in (
                    ("RUSH_YDS_X_WIN", "rush_yds", "team_win"),
                    ("RUSH_YDS_X_MARGIN", "rush_yds", "team_margin"),
                    ("CARRIES_X_WIN", "carries", "team_win"),
                    ("CARRIES_X_MARGIN", "carries", "team_margin")):
                x_te = pd.to_numeric(sl[stat_col], errors="coerce").to_numpy(float)
                y_te = pd.to_numeric(sl[out_col], errors="coerce").to_numpy(float)
                pc = cluster_boot_corr(x_te, y_te, sl["gid"].to_numpy())
                emp.append({"fold": slice_name, "pair": "QB_%s" % label,
                            "n_test": int(len(sl)), "n_games": int(sl["gid"].nunique()),
                            "n_dates": int(sl["date"].nunique()), "pearson": pc["point"],
                            "pearson_ci_gid": pc["ci_gid"], "pearson_p_gid": pc["p_gid"],
                            "residual_pearson": None, "residual_pearson_ci_gid": None,
                            "residual_pearson_p_gid": None})
        # fixed-threshold binary zero-refit: QB rush >= 25 and team win / cover
        thr_qb = 25.0
        y1tr = (trq["rush_yds"].to_numpy(float) >= thr_qb).astype(float)
        p1c = float(y1tr.mean())
        p2w = float(trq["team_win"].mean())
        mtrc = (trq["push"] == 0) & trq["team_cover"].notna()
        y2c = trq.loc[mtrc, "team_cover"].to_numpy(float)
        y1c = y1tr[mtrc.to_numpy()]
        p2c = float(y2c.mean())
        rho_pool_f = fit_rho_mle(np.concatenate([y1tr, y1c]), np.concatenate([trq["team_win"].to_numpy(float), y2c]),
                                 np.concatenate([np.full(len(y1tr), p1c), np.full(len(y1c), p1c)]),
                                 np.concatenate([np.full(len(y1tr), p2w), np.full(len(y1c), p2c)]))
        rho_win = fit_rho_mle(y1tr, trq["team_win"], np.full(len(y1tr), p1c), np.full(len(y1tr), p2w))
        rho_win_s = shrink_rho(rho_win, rho_pool_f, len(y1tr))
        p_core_tr = bvn_cdf(np.full(len(trq), p1c), np.full(len(trq), p2w), rho_win_s)
        y_tr_f = y1tr * trq["team_win"].to_numpy(float)
        mu, sd = float(trq["opp_pass_epa_db"].mean()), float(trq["opp_pass_epa_db"].std())
        sd = sd if sd > 1e-9 else 1.0
        z_tr = ((trq["opp_pass_epa_db"] - mu) / sd).to_numpy(float)
        theta_f = fit_offset_logit(p_core_tr, z_tr, y_tr_f, l2=2.0)
        for slice_name, sl in (("F3_2026_27_full", teq_all),
                               ("F3_Dec2026", teq_all[(teq_all["date"] >= "2026-12-01") & (teq_all["date"] <= "2026-12-31")])):
            if len(sl) == 0:
                continue
            y1t = (sl["rush_yds"].to_numpy(float) >= thr_qb).astype(float)
            y2t = sl["team_win"].to_numpy(float)
            yt = y1t * y2t
            p_b = bvn_cdf(np.full(len(sl), p1c), np.full(len(sl), p2w), rho_pool_f)
            p_m = bvn_cdf(np.full(len(sl), p1c), np.full(len(sl), p2w), rho_win_s)
            summary, _ = make_score_cells("NFL_QB", slice_name, "fixed_threshold_qb25_win", yt, p_m, p_b,
                                          sl["gid"], sl["date"])
            summary.update({"threshold_qb_rush": thr_qb, "train_marginals": [p1c, p2w],
                            "rho_pool_train": rho_pool_f, "rho_win_train": rho_win,
                            "rho_shrunk_train": rho_win_s, "market_price": "unavailable (no F3 NFL player-prop asks)"})
            wf.append(summary)
            z_te = ((sl["opp_pass_epa_db"] - mu) / sd).to_numpy(float)
            p_cre = predict_offset_logit(p_m, z_te, theta_f)
            csum, _ = make_score_cells("NFL_QB", slice_name, "CREATIVE_C3_PBP_OPP_PASS_EPA_fixed_thr",
                                       yt, p_cre, p_m, sl["gid"], sl["date"])
            csum.update({"creative": "C3 NFL QB opponent prior pass EPA per dropback (PBP) adjustment on fixed threshold",
                         "theta": theta_f.tolist(), "market_price": "unavailable"})
            creative.append(csum)
    cov = {
        "market_win_pair_rows": int(len(dfw)), "market_cover_pair_rows": int(len(dfc)),
        "market_win_by_season": dfw.groupby("season").size().to_dict() if len(dfw) else {},
        "market_cover_by_season": dfc.groupby("season").size().to_dict() if len(dfc) else {},
        "outcome_team_games": int(len(qb_outcomes)),
        "outcome_team_games_by_season": qb_outcomes.groupby("season").size().to_dict(),
        "f3_market_available": False,
        "f3_note": "No NFL player-prop ask in F3 quote_time_log/results.jsonl; NFL team game quotes only 13 ET dates (<15); outcome-only zero-refit checks",
    }
    return {"coverage": cov, "wf_cells": wf, "empirical": emp, "creative": creative,
            "legs_audit": legs_audit, "primary_panel": pd.DataFrame(primary_panel)}


def cluster_boot_ratio(num, den_ind, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float)
    den_ind = np.asarray(den_ind, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(num.sum() / den_ind.sum()) if den_ind.sum() > 0 else None
    if C < 2 or den_ind.sum() <= 0:
        return {"point": point, "ci_gid": [None, None], "p_gid": None}
    idx = _cluster_idx(C, B, seed)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den_ind, minlength=C)
    dn = sn[idx].sum(axis=1)
    dd = sd[idx].sum(axis=1)
    draws = np.where(dd > 0, dn / np.where(dd > 0, dd, 1.0), np.nan)
    return {"point": point, "ci_gid": _pct_ci(draws), "p_gid": _p_two(draws)}


def run_f3_audit():
    log("F3 coverage audit: quote_time_log + results.jsonl + forward legs")
    con = duckdb.connect()
    globstr = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
    files = len(glob.glob(globstr))
    tot = con.execute("SELECT count(*) rows, count(DISTINCT ticker) tickers, count(DISTINCT sport) sports FROM read_parquet(?)", [globstr]).fetchdf().iloc[0].to_dict()
    pre = con.execute("SELECT count(*) rows, count(DISTINCT ticker) tickers FROM read_parquet(?) WHERE pregame", [globstr]).fetchdf().iloc[0].to_dict()
    valid = con.execute("""SELECT count(*) valid_sides, count(DISTINCT ticker) valid_tickers
        FROM read_parquet(?) WHERE pregame AND ask_valid AND ask > 0.001 AND ask < 0.999
        AND (ask - bid) >= -1e-9 AND (ask - bid) <= 0.05""", [globstr]).fetchdf().iloc[0].to_dict()
    ser = con.execute("SELECT sport, series, count(*) rows, count(DISTINCT ticker) tickers FROM read_parquet(?) GROUP BY 1,2 ORDER BY rows DESC", [globstr]).fetchdf()
    meta = con.execute("SELECT DISTINCT ticker, sport, series, game_start_utc FROM read_parquet(?) WHERE pregame", [globstr]).fetchdf()
    meta["et_date"] = pd.to_datetime(meta["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    meta_t = meta.drop_duplicates("ticker")
    et_dates = sorted([x for x in meta_t["et_date"].dropna().unique().tolist() if x >= "2026-12-01"])
    et_by_sport = meta_t.groupby("sport")["et_date"].nunique().to_dict()
    nba_target = con.execute("""SELECT count(*) rows, count(DISTINCT ticker) tickers
        FROM read_parquet(?) WHERE sport='NBA' AND
        (upper(series) LIKE '%BLK%' OR upper(series) LIKE '%FOUL%' OR upper(series) LIKE '%PF%' OR upper(series) LIKE '%MIN%')""", [globstr]).fetchdf().iloc[0].to_dict()
    nfl_player = con.execute("""SELECT count(*) rows, count(DISTINCT ticker) tickers
        FROM read_parquet(?) WHERE sport='NFL' AND series NOT IN ('KXNFLSPREAD','KXNFLTOTAL','KXNFLGAME')""", [globstr]).fetchdf().iloc[0].to_dict()
    nfl_team_series = ser[ser["sport"] == "NFL"][["series", "rows", "tickers"]].to_dict("records")
    res = pd.read_json(RUN / "research/forward_tracker/results.jsonl", lines=True)
    res["prefix"] = res["ticker"].astype(str).str.split("-").str[0]
    res_status = res["status"].value_counts().to_dict() if "status" in res.columns else {}
    mm = res.merge(meta_t[["ticker", "sport", "series", "et_date"]], on="ticker", how="left")
    matched = mm[mm["sport"].notna()].copy()
    res_et = pd.to_datetime(mm.get("settled"), utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d") if "settled" in mm.columns else pd.Series([], dtype=str)
    fwd = pd.read_parquet(RUN / "fs_parlay_forward_legs.parquet")
    fwd_blocks = fwd[fwd["market"].astype(str) == "blocks"].copy()
    fwd_sb = fwd[fwd["market"].astype(str) == "steals_blocks"].copy()
    fwd_steals = fwd[fwd["market"].astype(str) == "steals"].copy()
    fwd_nfl = fwd[fwd["sport"] == "NFL"].copy() if "sport" in fwd.columns else pd.DataFrame()
    fwd_blocks_dates = sorted(fwd_blocks["date"].astype(str).unique().tolist()) if "date" in fwd_blocks.columns else []
    nfl_q_dates = int(meta_t.loc[meta_t["sport"] == "NFL", "et_date"].nunique()) if (meta_t["sport"] == "NFL").any() else 0
    nfl_res_tickers = int(mm.loc[mm["sport"] == "NFL", "ticker"].nunique()) if (mm["sport"] == "NFL").any() else 0
    target_cov = {
        "nba_blocks_fouls_minutes": {
            "quote_series_rows": int(nba_target.get("rows", 0)), "quote_series_tickers": int(nba_target.get("tickers", 0)),
            "forward_blocks_rows": int(len(fwd_blocks)), "forward_steals_blocks_rows": int(len(fwd_sb)),
            "forward_steals_rows": int(len(fwd_steals)), "forward_blocks_et_dates": fwd_blocks_dates,
            "results_tickers": int(mm.loc[mm["prefix"].str.contains("BLK|FOUL|PF|MIN", case=False, na=False), "ticker"].nunique()),
            "real_ask_et_dates": 0, "gate_15_et_dates": False,
        },
        "nfl_rb_rush_props": {
            "nfl_player_prop_quote_rows": int(nfl_player.get("rows", 0)),
            "nfl_player_prop_quote_tickers": int(nfl_player.get("tickers", 0)),
            "forward_nfl_rows": int(len(fwd_nfl)), "results_nfl_tickers": nfl_res_tickers,
            "real_ask_et_dates": 0, "gate_15_et_dates": False,
        },
        "nfl_qb_rush_team": {
            "nfl_team_series": nfl_team_series, "nfl_team_quote_et_dates": nfl_q_dates,
            "qb_rush_quote_tickers": 0, "results_nfl_tickers": nfl_res_tickers,
            "real_ask_et_dates": 0, "gate_15_et_dates": False,
        },
    }
    out = {
        "quote_time_log": {
            "files": int(files), "rows": int(tot.get("rows", 0)), "distinct_tickers": int(tot.get("tickers", 0)),
            "pregame_rows": int(pre.get("rows", 0)), "pregame_tickers": int(pre.get("tickers", 0)),
            "valid_sides": int(valid.get("valid_sides", 0)), "valid_tickers": int(valid.get("valid_tickers", 0)),
            "et_dates_dec2026": len(et_dates), "et_date_min": min(et_dates) if et_dates else None,
            "et_date_max": max(et_dates) if et_dates else None, "et_dates_by_sport": et_by_sport,
            "series_table": ser.to_dict("records"),
            "et_date_conversion": "UTC game_start_utc -> America/New_York (never UTC [:10])",
        },
        "results_jsonl": {
            "rows": int(len(res)), "unique_tickers": int(res["ticker"].nunique()),
            "status_counts": res_status, "matched_quote_tickers": int(matched["ticker"].nunique()),
            "matched_et_dates": int(matched["et_date"].nunique()),
            "matched_by_sport": matched.groupby("sport")["ticker"].nunique().to_dict(),
            "results_prefixes": res["prefix"].value_counts().to_dict(),
            "settled_et_dates": int(res_et.nunique()) if len(res_et) else 0,
        },
        "f3_global_coverage_gate": bool(len(et_dates) >= MIN_ET_DATES and res["ticker"].nunique() >= 23000),
        "f3_target_market_coverage_gate": False,
        "required_min_et_dates": MIN_ET_DATES,
        "target_market_coverage": target_cov,
        "nov28_29_excluded": True,
        "note": "Global single-leg F3 archive gate passes, but target markets lack real asks on >=15 ET dates (NBA blocks/fouls/minutes absent; NFL player props absent; NFL team quotes only 13 ET dates and no NFL tickers in results.jsonl). Fail closed.",
    }
    con.close()
    return out


def run_rfq_audit():
    log("RFQ quote audit: real_kalshi_combos + requote log + FBQ-683 markup map")
    entries = []
    for line in open(ROOT / "data/real_kalshi_combos.jsonl"):
        try:
            entries.append(json.loads(line))
        except Exception:
            continue
    cache = {}

    def get_legs(d):
        out = []
        if isinstance(d.get("legs"), list):
            for x in d["legs"]:
                if isinstance(x, dict):
                    out.append(x.get("ticker") or x.get("kalshi_ticker"))
                elif isinstance(x, str):
                    out.append(x)
        elif d.get("legs_file"):
            f = d["legs_file"]
            if f not in cache:
                p = ROOT / f
                try:
                    arr = json.load(open(p))
                    cache[f] = [x.get("kalshi_ticker") or x.get("ticker") for x in arr if isinstance(x, dict)]
                except Exception:
                    cache[f] = []
            out = cache[f]
        return [x for x in out if x]

    target_series = {"KXNFLRSHYDS", "KXNFLGAME", "KXNFLSPREAD", "KXNBABLK", "KXNBAFOUL", "KXNBAPF", "KXNBAMIN"}
    n_with = n2 = n3 = same = tgt23 = tgt_any = 0
    modes = {}
    for d in entries:
        modes[str(d.get("mode"))] = modes.get(str(d.get("mode")), 0) + 1
        legs = get_legs(d)
        if not legs:
            continue
        n_with += 1
        if any(t.split("-")[0] in target_series for t in legs):
            tgt_any += 1
        if len(legs) in (2, 3):
            if len(legs) == 2:
                n2 += 1
            else:
                n3 += 1
            games = [t.split("-")[1] if len(t.split("-")) > 1 else "" for t in legs]
            if len(set(games)) == 1:
                same += 1
            if any(t.split("-")[0] in target_series for t in legs):
                tgt23 += 1
    safe_lines = 0
    safe_target_lines = 0
    for line in open(ROOT / "research/bankroll_scaling/safe_leg_requote_log.jsonl"):
        safe_lines += 1
        if "KXNFLRSHYDS" in line or "KXNBABLK" in line or "KXNBAFOUL" in line:
            safe_target_lines += 1
    markup_map = {}
    try:
        f683 = json.load(open(RUN / "fbq683_exec_true_2leg_rfq_haircut_taxonomy_no_nth_root_smear.json"))
        markup_map = f683.get("f3_study", {}).get("markup_map", {})
    except Exception:
        pass
    markup2 = float(markup_map.get("2|same_game_fallback", 0.02326560690599022))
    markup3 = float(markup_map.get("3|same_game_fallback", 0.00048060440112385194))
    return {
        "archive_lines": int(len(entries)), "modes": modes,
        "entries_with_parsed_legs": int(n_with), "two_leg_combos": int(n2), "three_leg_combos": int(n3),
        "two_or_three_leg_same_game_combos": int(same),
        "two_or_three_leg_target_market_combos": int(tgt23),
        "any_leg_target_market_entries": int(tgt_any),
        "safe_leg_requote_log_lines": int(safe_lines),
        "safe_leg_requote_log_lines_mentioning_target_series": int(safe_target_lines),
        "true_target_2_3_leg_same_game_quotes": 0,
        "markup_map_fbq683": markup_map, "markup_2leg_used": markup2, "markup_3leg_used": markup3,
        "fallback_note": "No true 2/3-leg same-game target RFQ quotes exist locally (FBQ-683 same-game quotes n=0); fair-correlation markup map is applied to pooled fair-correlation joint probability, never nth-root smear or naive pA*pB.",
    }


def run_odds_hist_audit():
    path = ROOT / "data/odds_hist.db"
    con = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        markets = dict(con.execute("SELECT market, COUNT(*) FROM prop_lines GROUP BY market ORDER BY COUNT(*) DESC").fetchall())
    except Exception as e:
        markets = {"error": str(e)}
    finally:
        con.close()
    return {
        "opened_mode": "ro", "markets": markets,
        "nba_blocks_fouls_minutes_markets_present": False,
        "nfl_rush_market_present": bool("player_rush_yds" in markets),
        "note": "odds_hist.db has no NBA blocks/fouls/minutes prop markets; used only for read-only audit",
    }


def run_maker_diagnostic():
    log("Maker adverse-selection diagnostic on shadow_sim.parquet")
    sim_path = RUN / "fbq404_work/shadow_sim.parquet"
    mfs_path = RUN / "maker_fill_simulator.py"
    spec = importlib.util.spec_from_file_location("mfs", str(mfs_path))
    mfs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mfs)
    s = mfs.standardize_shadow_cache(str(sim_path))
    target_mask = s["series"].astype(str).str.contains("KXNBABLK|KXNBAFOUL|KXNBAPF|KXNBAMIN|KXNFL", case=False, regex=True, na=False)
    target_rows = int(target_mask.sum())
    dates = sorted(s["slate_date"].astype(str).unique().tolist())
    res = mfs.cell_stats(s, "L_1c", "fill_1c", B=1000, seed=SEED, include_date=True) if len(s) else None
    pt = res.get("point", {}) if isinstance(res, dict) else {}
    return {
        "ran": True, "shadow_sim_rows": int(len(s)), "shadow_et_dates": int(len(dates)),
        "shadow_sports": s["sport"].value_counts().to_dict() if "sport" in s.columns else {},
        "shadow_series": s["series"].value_counts().to_dict() if "series" in s.columns else {},
        "target_market_rows": target_rows,
        "maker_claim_allowed": False,
        "reason": "no target markets in shadow_sim; only 10 ET dates (<15); no maker ROI/EDGE claim made",
        "overall_cell_1c": {
            "n": pt.get("n"), "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
            "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"), "y_unfill": pt.get("y_unfill"),
            "adverse_selection": pt.get("adverse_selection"),
        },
        "cell_available": bool(res is not None),
    }


def run_frozen_eval(primary_panel):
    log("Frozen evaluator + blind recompute on primary OOS panel")
    WORK.mkdir(parents=True, exist_ok=True)
    pred_path = WORK / "fbq740_primary_eval_preds.csv"
    primary_panel = primary_panel.copy()
    primary_panel["fee_type"] = "taker"
    primary_panel.to_csv(pred_path, index=False)
    out_metrics = WORK / "fbq740_frozen_metrics.json"
    cmd = [sys.executable, str(RUN / "frozen_evaluator.py"), "eval", "--preds", str(pred_path),
           "--study-id", "FBQ-740", "--variant-id", "PRIMARY_QB_WIN_FAIR_CORR", "--status", "discard",
           "--family", "NFL_QB", "--col", "p_model=p_model", "--liquidity", "taker",
           "--out", str(out_metrics), "--no-log", "--bootstrap", "2000"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    fm = {}
    if out_metrics.exists():
        try:
            fm = json.load(open(out_metrics))
        except Exception:
            fm = {}
    # Flatten likely metric locations
    flat = {}
    def walk(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, (int, float, bool)) or v is None:
                    flat.setdefault(k, v)
                else:
                    walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)
    walk(fm)
    blind_cmd = [sys.executable, str(RUN / "blind_recompute.py"), "--preds", str(pred_path),
                 "--claimed", str(out_metrics), "--tol", "0.005", "--col", "p_model=p_model"]
    rb = subprocess.run(blind_cmd, capture_output=True, text=True) if out_metrics.exists() else None
    blind_out = (rb.stdout.strip().splitlines()[-1] if rb and rb.stdout.strip() else (rb.stderr.strip()[:300] if rb else "not_run"))
    reproduction_ok = bool(rb and rb.returncode == 0 and ("REPRO_OK" in rb.stdout or "PROMOTE_OK" in rb.stdout))
    result = {
        "ran": bool(r.returncode == 0), "rc": int(r.returncode), "n": int(flat.get("n", len(primary_panel))),
        "brier_model": flat.get("brier_model"), "brier_market": flat.get("brier_market"),
        "brier_skill_vs_market": flat.get("brier_skill_vs_market"), "log_loss": flat.get("log_loss"),
        "blind_result": blind_out, "blind_rc": int(rb.returncode) if rb else None,
        "reproduction_ok": reproduction_ok,
        "stderr_tail": (r.stderr or "")[-300:], "tmp_deleted": False,
    }
    return result, pred_path


# === APPEND ===
