#!/usr/bin/env python3
"""FBQ-523: NFL High-Total Dome Shootout Copula -- Joint RB1 ATTD +
WR1 Rec-Yds YES + Game-Total Alt-OVER vs Kalshi RFQ Tax.

Research only. Zero live wiring, zero bets/orders/API calls, no credential reads.
Read-only derived parquet/csv only; read-only SQLite URI (?mode=ro) audit only.
All outputs stay inside research/freebuff_runs/.

Design
------
Historical F1/F2 (expanding walk-forward, zero gid overlap):
  F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26
  Panel: research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
         source=book_2023_2025, real-vig book contract rows, main line, dome=1,
         closing total_line>=48.5, spread proxy ask-fair<=0.05, exact status.
  Market closes (B1_market_close): real-vig de-vig consensus_main market_p for
    WR receiving-yards YES and RB rushing-yards YES; game-total alt-OVER (+3.0)
    anchored on nfl_games closing total_line and de-vigged over/under odds with
    train-fold empirical integer residual PMF calibrated to the main over price.
  Stacks: S_WR1_TOTAL, S_RB1_WR1_TOTAL, S_WRALL_TOTAL, S_RBALL_TOTAL, plus
    exploratory ATTD stacks (no historical ATTD market -> no B1-beat claim).
  Copulas: independence, Gaussian, Student-t, Gumbel fitted fold-train only on
    dome high-total stack outcomes; t2735u recalibrated-marginal model with
    creative DuckDB/PBP prior-5 features; formal tests vs B1_market_close with
    B=2000 gid/ET-date cluster bootstrap and BH/Holm multiplicity; H29 RFQ cut
    (1.0854x) diagnostic.

F3 (Dec-2026 real Kalshi asks): full quote_time_log + results.jsonl coverage
  audit (ET slate_date, Nov 28-29 excluded); KXNFLTOTAL real asks mapped to 2026
  nfl_games scores; ALT-OVER lines above closing total; spread<=0.05; exact ceil
  taker fee 0.07. quote_time_log/results have zero NFL player-prop legs and NFL
  scored KXNFLTOTAL ET dates <15, so F3 15-ET-date stack ROI gate is NOT
  testable; derived week-16 Kalshi props are diagnostic only.

Maker (CoS-064 Guardrail 3): maker_fill_simulator.py on
  fbq404_work/shadow_sim.parquet (read-only); 0 NFL rows, 10 ET dates (<15) ->
  diagnostic only; no maker claim.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy import optimize, stats
from scipy.optimize import minimize
from scipy.special import ndtr, ndtri

T0 = time.time()
STUDY = "FBQ-523"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq523_nfl_dome_high_total_attd_rec_rush_copula_stacks"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq523_work"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NFL_WEEK_GLOB = str(ROOT / "data/raw/nfl_week_*.csv")
WEEK_2026 = ROOT / "data/raw/nfl_week_2026.csv"
ODDS_DB = ROOT / "data/odds_hist.db"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5232026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 10
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
H29_CUT = 1.0854
DOME_MIN_TOTAL = 48.5
ALT_TOTAL_OFFSET = 3.0
FOLDS = [
    {"name": "F1", "train": [2023], "test": [2024]},
    {"name": "F2", "train": [2023, 2024], "test": [2025]},
]
NFL_CODE = {
    "ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
    "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
    "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
    "JAX": "JAX", "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA",
    "LA": "LA", "MIA": "MIA", "MIN": "MIN", "NE": "NE", "NO": "NO",
    "NYG": "NYG", "NYJ": "NYJ", "PHI": "PHI", "PIT": "PIT", "SF": "SF",
    "SEA": "SEA", "TB": "TB", "TEN": "TEN", "WAS": "WSH", "WSH": "WSH",
}

TESTS = []
SEED_STATE = [0]


def next_seed():
    SEED_STATE[0] += 1
    return SEED + SEED_STATE[0]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    if isinstance(o, Path):
        return str(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(x, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x))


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
    running = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, (m - i) * pv[idx])
        running = max(running, val)
        adj[idx] = running
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ bootstrap
def _cluster_sums(vals, codes, C):
    return np.bincount(codes, weights=vals, minlength=C).astype(float)


def cluster_boot_loss(y, p_model, p_market, clusters, B=B_BOOT, seed=0):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_market, float), 1e-6, 1 - 1e-6)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(y) < 2:
        return {"brier": None, "logloss": None}
    eps = 1e-9
    br = (pm - y) ** 2 - (pk - y) ** 2
    ll = (-(y * np.log(pm + eps) + (1 - y) * np.log(1 - pm + eps))
          + (y * np.log(pk + eps) + (1 - y) * np.log(1 - pk + eps)))
    cnt = np.bincount(codes, minlength=C).astype(float)
    out = {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    den = np.maximum(cnt[idx].sum(1), 1.0)
    for name, dr in [("brier", br), ("logloss", ll)]:
        sm = _cluster_sums(dr, codes, C)
        draws = sm[idx].sum(1) / den
        point = float(dr.mean())
        lo, hi = np.percentile(draws, [2.5, 97.5])
        p_ge0 = (1.0 + float(np.sum(draws >= 0.0))) / (B + 1.0)
        out[name] = {"point": point, "ci": [float(lo), float(hi)],
                     "p": float(p_ge0), "n_clusters": int(C)}
    return out


def cluster_boot_mean_resid(resid, clusters, B=B_BOOT, seed=0):
    r = np.asarray(resid, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(r) < 2:
        return None
    cnt = np.bincount(codes, minlength=C).astype(float)
    sm = _cluster_sums(r, codes, C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    den = np.maximum(cnt[idx].sum(1), 1.0)
    draws = sm[idx].sum(1) / den
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = (1.0 + float(np.sum(draws <= 0.0))) / (B + 1.0)
    return {"point": float(r.mean()), "ci": [float(lo), float(hi)],
            "p": float(p_le0), "n_clusters": int(C)}


def cluster_boot_roi(y, cost, clusters, B=B_BOOT, seed=0):
    y = np.asarray(y, float)
    cost = np.asarray(cost, float)
    pnl = y - cost
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(y) < 2:
        return None
    pc = _cluster_sums(pnl, codes, C)
    cc = _cluster_sums(cost, codes, C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    den = cc[idx].sum(1)
    ok = den > 1e-12
    if not np.any(ok):
        return None
    draws = pc[idx].sum(1)[ok] / den[ok]
    roi = float(pnl.sum() / max(cost.sum(), 1e-12))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = (1.0 + float(np.sum(draws <= 0.0))) / (len(draws) + 1.0)
    return {"roi": roi, "ci": [float(lo), float(hi)], "p_le0": float(p_le0),
            "n_clusters": int(C), "n": int(len(y))}


def fit_logit_offset(Xtr, ytr, off_tr, Xte, off_te, l2=2.0):
    Xtr = np.asarray(Xtr, dtype=float)
    Xte = np.asarray(Xte, dtype=float)
    ytr = np.asarray(ytr, dtype=float)
    off_tr = np.asarray(off_tr, dtype=float)
    off_te = np.asarray(off_te, dtype=float)
    if Xtr.ndim == 1:
        Xtr = Xtr.reshape(-1, 1)
    if Xte.ndim == 1:
        Xte = Xte.reshape(-1, 1)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr_f = np.where(np.isfinite(Xtr), Xtr, med)
    Xte_f = np.where(np.isfinite(Xte), Xte, med)
    mu = Xtr_f.mean(axis=0)
    sd = Xtr_f.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Ztr = np.clip((Xtr_f - mu) / sd, -6.0, 6.0)
    Zte = np.clip((Xte_f - mu) / sd, -6.0, 6.0)
    d = Ztr.shape[1]
    eps = 1e-9

    def nll(theta):
        b = theta[0]
        w = theta[1:]
        eta = off_tr + b + Ztr @ w
        p = sigmoid(eta)
        ll = -(ytr * np.log(p + eps) + (1.0 - ytr) * np.log(1.0 - p + eps)).sum()
        reg = 0.5 * l2 * float(w @ w)
        g_eta = p - ytr
        gb = float(g_eta.sum())
        gw = Ztr.T @ g_eta + l2 * w
        return ll + reg, np.r_[gb, gw]

    res = minimize(nll, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 300, "ftol": 1e-10})
    theta = res.x if np.all(np.isfinite(res.x)) else np.zeros(d + 1)
    p_te = sigmoid(off_te + theta[0] + Zte @ theta[1:])
    return np.clip(p_te, 0.005, 0.995), int(res.success)


# ------------------------------------------------------------------ copula math
_GL2_X, _GL2_W = np.polynomial.legendre.leggauss(16)
_GL16_X, _GL16_W = np.polynomial.legendre.leggauss(16)
_GL2_X = 0.5 * (_GL2_X + 1.0)
_GL2_W = 0.5 * _GL2_W
_GL16_X = 0.5 * (_GL16_X + 1.0)
_GL16_W = 0.5 * _GL16_W
_CHI_NU = [3, 5, 10]
_CHI_NODES = {nu: stats.chi2.ppf((np.arange(1, 16) - 0.5) / 15.0, nu) for nu in _CHI_NU}


def phi2_fast(a, b, rho):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if abs(rho) < 1e-12:
        return ndtr(a) * ndtr(b)
    r = float(np.clip(rho, -0.999999, 0.999999))
    shape = np.broadcast(a, b).shape
    aa = np.broadcast_to(a, shape).ravel()
    bb = np.broadcast_to(b, shape).ravel()
    out = np.zeros(aa.shape[0], dtype=float)
    inv_s = 1.0 / math.sqrt(max(1.0 - r * r, 1e-18))
    for u, w in zip(_GL2_X, _GL2_W):
        t = np.maximum(ndtr(aa) * u, 1e-15)
        x = ndtri(t)
        out += w * ndtr((bb - r * x) * inv_s)
    out = (out * np.maximum(ndtr(aa), 1e-15)).reshape(shape)
    lo = np.maximum(ndtr(a) + ndtr(b) - 1.0, 0.0)
    hi = np.minimum(ndtr(a), ndtr(b))
    return np.clip(out, lo, hi)


def phi3_u(a, b, c, rho):
    a = np.asarray(a, float).ravel()
    b = np.asarray(b, float).ravel()
    c = np.asarray(c, float).ravel()
    r = float(np.clip(rho, -0.49, 0.999999))
    if abs(r) < 1e-10:
        return ndtr(a) * ndtr(b) * ndtr(c)
    pa = np.maximum(ndtr(a), 1e-12)
    d = math.sqrt(max(1.0 - r * r, 1e-18))
    rc = r / (1.0 + r)
    out = np.zeros_like(a, dtype=float)
    for u, w in zip(_GL16_X, _GL16_W):
        t = np.maximum(pa * u, 1e-14)
        xa = ndtri(t)
        zb = (b - r * xa) / d
        zc = (c - r * xa) / d
        out += w * pa * phi2_fast(zb, zc, rc)
    return np.clip(out, 0.0, 1.0)


def _clayton2(u, v, th):
    th = max(float(th), 1e-6)
    return (u ** (-th) + v ** (-th) - 1.0) ** (-1.0 / th)


def _clayton3(u, v, w, th):
    th = max(float(th), 1e-6)
    return (u ** (-th) + v ** (-th) + w ** (-th) - 2.0) ** (-1.0 / th)


def cop2_cdf(u, v, fam, param):
    u = np.clip(np.asarray(u, dtype=float), 1e-12, 1.0 - 1e-12)
    v = np.clip(np.asarray(v, dtype=float), 1e-12, 1.0 - 1e-12)
    lo = np.maximum(u + v - 1.0, 0.0)
    hi = np.minimum(u, v)
    if fam == "independence":
        return u * v
    if fam == "gaussian":
        return phi2_fast(ndtri(u), ndtri(v), float(param))
    if fam == "student_t":
        rho, nu = param
        a = stats.t.ppf(u, nu)
        b = stats.t.ppf(v, nu)
        res = np.zeros_like(a, dtype=float)
        for s in _CHI_NODES[nu]:
            sk = math.sqrt(s / nu)
            res += phi2_fast(a * sk, b * sk, float(rho))
        return np.clip(res / len(_CHI_NODES[nu]), lo, hi)
    if fam == "clayton":
        return np.clip(_clayton2(u, v, param), lo, hi)
    if fam == "gumbel":
        th = max(float(param), 1.0)
        lu = -np.log(u)
        lv = -np.log(v)
        val = np.exp(-((lu ** th + lv ** th) ** (1.0 / th)))
        return np.clip(val, lo, hi)
    raise ValueError(fam)


def cop3_cdf(q1, q2, q3, fam, param):
    q1 = np.clip(np.asarray(q1, dtype=float), 1e-12, 1.0 - 1e-12)
    q2 = np.clip(np.asarray(q2, dtype=float), 1e-12, 1.0 - 1e-12)
    q3 = np.clip(np.asarray(q3, dtype=float), 1e-12, 1.0 - 1e-12)
    lo = np.maximum(q1 + q2 + q3 - 2.0, 0.0)
    hi = np.minimum(np.minimum(q1, q2), q3)
    if fam == "independence":
        return q1 * q2 * q3
    if fam == "gaussian":
        return phi3_u(ndtri(q1), ndtri(q2), ndtri(q3), float(param))
    if fam == "student_t":
        rho, nu = param
        a = stats.t.ppf(q1, nu)
        b = stats.t.ppf(q2, nu)
        c = stats.t.ppf(q3, nu)
        res = np.zeros_like(a, dtype=float)
        for s in _CHI_NODES[nu]:
            sk = math.sqrt(s / nu)
            res += phi3_u(a * sk, b * sk, c * sk, float(rho))
        return np.clip(res / len(_CHI_NODES[nu]), lo, hi)
    if fam == "clayton":
        return np.clip(_clayton3(q1, q2, q3, param), lo, hi)
    if fam == "gumbel":
        th = max(float(param), 1.0)
        lu, lv, lw = -np.log(q1), -np.log(q2), -np.log(q3)
        val = np.exp(-((lu ** th + lv ** th + lw ** th) ** (1.0 / th)))
        return np.clip(val, lo, hi)
    raise ValueError(fam)


def pair_predict(p1, p2, fam, param):
    p1 = np.clip(np.asarray(p1, float), 1e-9, 1.0 - 1e-9)
    p2 = np.clip(np.asarray(p2, float), 1e-9, 1.0 - 1e-9)
    if fam == "independence":
        return p1 * p2
    q1 = 1.0 - p1
    q2 = 1.0 - p2
    c = cop2_cdf(q1, q2, fam, param)
    p11 = 1.0 - q1 - q2 + c
    lo = np.maximum(0.0, p1 + p2 - 1.0)
    hi = np.minimum(p1, p2)
    return np.clip(p11, lo, hi)


def triple_predict(p1, p2, p3, fam, param):
    p1 = np.clip(np.asarray(p1, float), 1e-9, 1.0 - 1e-9)
    p2 = np.clip(np.asarray(p2, float), 1e-9, 1.0 - 1e-9)
    p3 = np.clip(np.asarray(p3, float), 1e-9, 1.0 - 1e-9)
    if fam == "independence":
        return p1 * p2 * p3
    q1, q2, q3 = 1.0 - p1, 1.0 - p2, 1.0 - p3
    c12 = cop2_cdf(q1, q2, fam, param)
    c13 = cop2_cdf(q1, q3, fam, param)
    c23 = cop2_cdf(q2, q3, fam, param)
    c123 = cop3_cdf(q1, q2, q3, fam, param)
    p111 = 1.0 - (q1 + q2 + q3) + (c12 + c13 + c23) - c123
    lo = np.maximum(0.0, p1 + p2 + p3 - 2.0)
    hi = np.minimum(np.minimum(p1, p2), p3)
    return np.clip(p111, lo, hi)


def pair_loglik(p1, p2, y1, y2, fam, param):
    p11 = pair_predict(p1, p2, fam, param)
    p10 = np.clip(p1 - p11, 0.0, 1.0)
    p01 = np.clip(p2 - p11, 0.0, 1.0)
    p00 = np.clip(1.0 - p1 - p2 + p11, 0.0, 1.0)
    p11 = np.clip(p11, 1e-12, 1.0 - 1e-12)
    p10 = np.clip(p10, 1e-12, 1.0 - 1e-12)
    p01 = np.clip(p01, 1e-12, 1.0 - 1e-12)
    p00 = np.clip(p00, 1e-12, 1.0 - 1e-12)
    ll = np.where((y1 == 1) & (y2 == 1), np.log(p11), 0.0)
    ll += np.where((y1 == 1) & (y2 == 0), np.log(p10), 0.0)
    ll += np.where((y1 == 0) & (y2 == 1), np.log(p01), 0.0)
    ll += np.where((y1 == 0) & (y2 == 0), np.log(p00), 0.0)
    return ll


def fit_bivariate_fast(p1, p2, y1, y2, seed, cap=None, rho_bounds=(-0.95, 0.95)):
    n = len(p1)
    if n == 0:
        return {"n_train_total": 0, "n_train_used": 0, "fits": {}}
    if cap is not None and n > cap:
        rng = np.random.default_rng(seed)
        idx = rng.choice(n, cap, replace=False)
        p1, p2, y1, y2 = p1[idx], p2[idx], y1[idx], y2[idx]
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    y1 = np.asarray(y1, float)
    y2 = np.asarray(y2, float)
    fits = {}
    fits["independence"] = {"param": None,
                            "train_ll": float(pair_loglik(p1, p2, y1, y2, "independence", None).sum())}

    def negll(fam, param):
        return -float(pair_loglik(p1, p2, y1, y2, fam, param).sum())

    res = optimize.minimize_scalar(lambda r: negll("gaussian", r), bounds=rho_bounds,
                                   method="bounded", options={"xatol": 2e-3})
    fits["gaussian"] = {"param": float(np.clip(res.x, *rho_bounds)), "train_ll": -float(res.fun)}
    best = None
    for nu in _CHI_NU:
        res = optimize.minimize_scalar(lambda r, nu=nu: negll("student_t", (r, nu)),
                                       bounds=rho_bounds, method="bounded", options={"xatol": 5e-3})
        val = {"param": [float(np.clip(res.x, *rho_bounds)), nu],
               "train_ll": -float(res.fun), "nu": nu}
        if best is None or val["train_ll"] > best["train_ll"]:
            best = val
    fits["student_t"] = best
    for fam, bound in [("clayton", (0.01, 12.0)), ("gumbel", (1.0001, 12.0))]:
        res = optimize.minimize_scalar(lambda th, fam=fam: negll(fam, th), bounds=bound,
                                       method="bounded", options={"xatol": 2e-3})
        fits[fam] = {"param": float(res.x), "train_ll": -float(res.fun)}
    return {"n_train_total": int(n), "n_train_used": int(len(p1)), "fits": fits}


def fit_triple_composite_fast(p1, p2, p3, y1, y2, y3, seed, cap=None):
    n = len(p1)
    if cap is not None and n > cap:
        rng = np.random.default_rng(seed)
        idx = rng.choice(n, cap, replace=False)
        p1, p2, p3 = p1[idx], p2[idx], p3[idx]
        y1, y2, y3 = y1[idx], y2[idx], y3[idx]
    pa = np.concatenate([p1, p1, p2])
    pb = np.concatenate([p2, p3, p3])
    ya = np.concatenate([y1, y1, y2])
    yb = np.concatenate([y2, y3, y3])
    out = fit_bivariate_fast(pa, pb, ya, yb, seed + 17, cap=None, rho_bounds=(-0.45, 0.95))
    out["n_triples_total"] = int(n)
    out["n_triples_used"] = int(len(p1))
    return out


def get_param(fits, fam):
    f = fits.get(fam, {})
    p = f.get("param")
    if fam == "independence":
        return None
    if fam == "student_t" and isinstance(p, (list, tuple)):
        return (float(p[0]), int(p[1]))
    return None if p is None else float(p)


def parse_game_key(gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in NFL_CODE and r in NFL_CODE:
                return NFL_CODE[l], NFL_CODE[r]
    except Exception:
        pass
    return None


def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{v*100:.2f}%"
    return f"{v:.{nd}f}"


# ------------------------------------------------------------------ audits
def audit_inputs():
    log("auditing read-only SQLite + fs_parlay_legs guardrails ...")
    out = {"sqlite": {}, "fs_parlay_legs": {}}
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        out["sqlite"]["nfl_markets"] = [
            {"market": str(r[0]), "rows": int(r[1])} for r in con.execute(
                "SELECT market, COUNT(*) FROM prop_lines WHERE sport='americanfootball_nfl' "
                "GROUP BY 1 ORDER BY 2 DESC").fetchall()]
        out["sqlite"]["nfl_td_rows"] = int(con.execute(
            "SELECT COUNT(*) FROM prop_lines WHERE sport='americanfootball_nfl' "
            "AND (lower(market) LIKE '%touchdown%' OR lower(market) LIKE '%anytime%' "
            "OR lower(market) LIKE '%_td%' OR lower(market) LIKE '%attd%')").fetchone()[0])
        out["sqlite"]["opened_uri"] = "file:data/odds_hist.db?mode=ro"
        con.close()
    except Exception as e:
        out["sqlite"]["error"] = f"{type(e).__name__}: {e}"
    try:
        import pyarrow.parquet as pq
        t = pq.read_table(LEGS_PATH, columns=["sport", "price_source", "market"])
        d = t.to_pandas()
        n = d[d["sport"].astype(str).eq("NFL")]
        out["fs_parlay_legs"] = {
            "rows": int(len(d)), "nfl_rows": int(len(n)),
            "nfl_price_sources": {str(k): int(v) for k, v in n["price_source"].value_counts().items()},
            "nfl_markets": {str(k): int(v) for k, v in n["market"].value_counts().items()},
            "translated_main_fair_nfl_rows": int((n["price_source"] == "translated_main_fair").sum()),
        }
    except Exception as e:
        out["fs_parlay_legs"]["error"] = f"{type(e).__name__}: {e}"
    out["translated_main_fair_rows_used"] = 0
    log(f"audit: sqlite nfl markets={out['sqlite'].get('nfl_markets')} td_rows={out['sqlite'].get('nfl_td_rows')} "
        f"legs translated={out['fs_parlay_legs'].get('translated_main_fair_nfl_rows')}")
    return out


def am_to_prob(o):
    o = np.asarray(o, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        pos = np.where(o > 0, 100.0 / (o + 100.0), -o / (-o + 100.0))
    return np.where(np.isfinite(pos) & (pos > 0) & (pos < 1), pos, np.nan)


def build_games():
    log("loading nfl_games.csv REG 2023-2026 ...")
    g = pd.read_csv(NFL_GAMES)
    g = g[g["game_type"].astype(str).str.upper() == "REG"].copy()
    g = g[g["season"].isin([2023, 2024, 2025, 2026])].copy()
    g["gid"] = g["game_id"].astype(str)
    g["season"] = pd.to_numeric(g["season"], errors="coerce").astype(int)
    g["gameday"] = pd.to_datetime(g["gameday"], errors="coerce")
    g["date"] = g["gameday"].dt.strftime("%Y-%m-%d")
    for c in ["home_score", "away_score", "total_line", "spread_line", "over_odds", "under_odds"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    roof = g["roof"].astype(str).str.lower()
    g["dome"] = roof.isin(["dome", "closed"]).astype(float)
    g["total_actual"] = g["home_score"] + g["away_score"]
    g["abs_spread"] = g["spread_line"].abs()
    pov = am_to_prob(g["over_odds"].to_numpy(float))
    pun = am_to_prob(g["under_odds"].to_numpy(float))
    with np.errstate(divide="ignore", invalid="ignore"):
        p = pov / (pov + pun)
    g["p_main_over_devig"] = np.where(np.isfinite(p), p, 0.5)
    log(f"games loaded={len(g)} seasons={g['season'].value_counts().sort_index().to_dict()} "
        f"dome high-total 23-25={int(((g['dome']==1)&(g['total_line']>=DOME_MIN_TOTAL)&(g['season']<=2025)).sum())}")
    return g


def fit_total_resid_pmf(games_train):
    d = games_train[games_train["total_actual"].notna() & games_train["total_line"].notna()].copy()
    resid = (d["total_actual"] - d["total_line"]).to_numpy(float)
    grid = np.arange(-45.0, 55.01, 0.5)
    bins = np.concatenate([grid - 0.25, [grid[-1] + 0.25]])
    h, _ = np.histogram(np.clip(resid, grid[0], grid[-1]), bins=bins)
    h = h.astype(float)
    gauss = np.exp(-0.5 * (grid / 10.0) ** 2)
    gauss = gauss / gauss.sum()
    if h.sum() <= 0:
        w = gauss
    else:
        w = 0.97 * (h / h.sum()) + 0.03 * gauss
        w = w / w.sum()
    cdf = np.clip(np.cumsum(w), 0.0, 1.0)
    return {"grid": grid, "w": w, "cdf": cdf, "n": int(len(d)),
            "resid_mean": float(resid.mean()), "resid_sd": float(resid.std())}


def b1_total_prob(pmf, line, alt_line, p_over_main):
    grid = pmf["grid"]
    cdf = pmf["cdf"]
    line = float(line)
    p_over = float(np.clip(p_over_main if math.isfinite(p_over_main) else 0.5, 0.02, 0.98))

    def prob_gt(x):
        return 1.0 - float(np.interp(x, grid, cdf))

    def f(delta):
        return prob_gt(-delta) - p_over

    try:
        delta = optimize.brentq(f, -6.0, 6.0, maxiter=60)
    except Exception:
        delta = 0.0
    return float(np.clip(prob_gt(alt_line - line - delta), 1e-6, 1 - 1e-6)), float(delta)


def build_team_prior_features():
    log("building creative t2735u prior-5 team features via DuckDB ...")
    con = duckdb.connect()
    con.execute("SET threads=4")
    q = f"""
        SELECT season, week, game_id, team, opponent_team, position,
               CAST(attempts AS DOUBLE) AS attempts,
               CAST(carries AS DOUBLE) AS carries,
               CAST(passing_yards AS DOUBLE) AS passing_yards,
               CAST(rushing_yards AS DOUBLE) AS rushing_yards,
               CAST(passing_tds AS DOUBLE) AS passing_tds,
               CAST(rushing_tds AS DOUBLE) AS rushing_tds,
               CAST(receiving_tds AS DOUBLE) AS receiving_tds,
               CAST(passing_2pt_conversions AS DOUBLE) AS passing_2pt,
               CAST(rushing_2pt_conversions AS DOUBLE) AS rushing_2pt
        FROM read_csv_auto('{NFL_WEEK_GLOB}', union_by_name=True)
        WHERE season_type='REG' AND season BETWEEN 2023 AND 2026
    """
    w = con.execute(q).df()
    con.close()
    w["is_qb"] = w["position"].astype(str).str.upper().eq("QB").astype(float)
    w["plays"] = w["attempts"].fillna(0) + w["carries"].fillna(0)
    w["two_pt"] = w["passing_2pt"].fillna(0) + w["rushing_2pt"].fillna(0)
    w["qb_rush_td"] = w["rushing_tds"].fillna(0) * w["is_qb"]
    tg = w.groupby(["game_id", "team"], as_index=False).agg(
        opponent_team=("opponent_team", "first"), plays=("plays", "sum"),
        attempts=("attempts", "sum"), carries=("carries", "sum"),
        passing_yards=("passing_yards", "sum"), rushing_yards=("rushing_yards", "sum"),
        passing_tds=("passing_tds", "sum"), rushing_tds=("rushing_tds", "sum"),
        two_pt=("two_pt", "sum"), qb_rush_td=("qb_rush_td", "sum"))
    tg["off_tds"] = tg["passing_tds"].fillna(0) + tg["rushing_tds"].fillna(0)
    tg["pass_rate"] = np.where(tg["plays"] > 0, tg["attempts"] / tg["plays"], np.nan)
    tg["qb_rush_td_share"] = np.where(tg["rushing_tds"] > 0, tg["qb_rush_td"] / tg["rushing_tds"], 0.0)
    opp = tg[["game_id", "team", "passing_yards", "rushing_yards", "off_tds"]].rename(
        columns={"team": "opp_team", "passing_yards": "opp_pass_yds",
                 "rushing_yards": "opp_rush_yds", "off_tds": "opp_off_tds"})
    tg = tg.merge(opp, left_on=["game_id", "opponent_team"], right_on=["game_id", "opp_team"], how="left")
    g = pd.read_csv(NFL_GAMES, usecols=["game_id", "season", "week", "gameday", "game_type"])
    g = g[g["game_type"].astype(str).str.upper() == "REG"].copy()
    g["game_id"] = g["game_id"].astype(str)
    g["gameday"] = pd.to_datetime(g["gameday"], errors="coerce")
    tg = tg.merge(g[["game_id", "gameday"]].drop_duplicates("game_id"), on="game_id", how="left")
    tg = tg.sort_values(["team", "gameday", "game_id"]).reset_index(drop=True)
    src_cols = ["plays", "pass_rate", "off_tds", "passing_yards", "rushing_yards",
                "two_pt", "qb_rush_td_share", "opp_pass_yds", "opp_rush_yds", "opp_off_tds"]
    out = tg[["game_id", "team", "opponent_team", "gameday"]].copy()
    out["gid"] = out["game_id"].astype(str)
    gb = tg.groupby("team", sort=False)
    rename_map = {
        "plays": "t2735u_team_pace_prior5", "pass_rate": "t2735u_team_pass_rate_prior5",
        "off_tds": "t2735u_team_off_tds_prior5", "passing_yards": "t2735u_team_pass_yds_prior5",
        "rushing_yards": "t2735u_team_rush_yds_prior5", "two_pt": "t2735u_team_two_pt_prior5",
        "qb_rush_td_share": "t2735u_qb_rush_cannibal_prior5",
        "opp_pass_yds": "t2735u_def_pass_yds_allowed_prior5",
        "opp_rush_yds": "t2735u_def_rush_yds_allowed_prior5",
        "opp_off_tds": "t2735u_def_tds_allowed_prior5",
    }
    for c in src_cols:
        vals = gb[c].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
        out[rename_map[c]] = vals.to_numpy(float)
    out = out.drop(columns=["gameday"])
    log(f"team prior-5 features rows={len(out)} "
        f"cols={len([c for c in out.columns if c.startswith('t2735u_')])}")
    return out


def attach_creative(d, team_prior, games):
    d = d.copy()
    tp = team_prior.drop_duplicates(["gid", "team"])
    keep = ["gid", "team"] + [c for c in tp.columns if c.startswith("t2735u_")]
    d = d.merge(tp[keep], on=["gid", "team"], how="left")
    home = games[["gid", "home_team", "away_team"]].drop_duplicates("gid")
    d = d.merge(home, on="gid", how="left")
    th = tp[keep].rename(columns={"team": "home_team",
                                  **{c: c + "_home" for c in keep if c.startswith("t2735u_")}})
    ta = tp[keep].rename(columns={"team": "away_team",
                                  **{c: c + "_away" for c in keep if c.startswith("t2735u_")}})
    d = d.merge(th, on=["gid", "home_team"], how="left")
    d = d.merge(ta, on=["gid", "away_team"], how="left")
    for base in ["t2735u_team_pace_prior5", "t2735u_team_pass_rate_prior5",
                 "t2735u_team_off_tds_prior5", "t2735u_team_two_pt_prior5",
                 "t2735u_def_tds_allowed_prior5"]:
        a = pd.to_numeric(d.get(base + "_home"), errors="coerce").to_numpy(float)
        b = pd.to_numeric(d.get(base + "_away"), errors="coerce").to_numpy(float)
        cnt = np.isfinite(a).astype(float) + np.isfinite(b).astype(float)
        d[base + "_game"] = np.where(cnt > 0, np.nansum(np.vstack([a, b]), axis=0) / np.maximum(cnt, 1.0), np.nan)
    line = pd.to_numeric(d.get("line"), errors="coerce")
    tot = pd.to_numeric(d.get("total_line"), errors="coerce")
    sp = pd.to_numeric(d.get("spread_line"), errors="coerce")
    pace = pd.to_numeric(d.get("t2735u_team_pace_prior5"), errors="coerce")
    d["t2735u_log_line"] = np.log1p(np.maximum(line, 0.0))
    d["t2735u_total_over_line"] = line - tot
    d["t2735u_wr_tgt_share_x_pace"] = pd.to_numeric(d.get("target_share_ewm5"), errors="coerce") * pace
    d["t2735u_wr_wopr_x_total"] = pd.to_numeric(d.get("wopr_ewm5"), errors="coerce") * tot
    d["t2735u_wr_adot_x_pace"] = pd.to_numeric(d.get("adot_ewm5"), errors="coerce") * pace
    d["t2735u_wr_opp_deep_x_total"] = pd.to_numeric(d.get("tb_nfl_opp_deep_allowed_rate"), errors="coerce") * tot
    d["t2735u_rb_inside5_x_rz"] = pd.to_numeric(d.get("inside5_carry_share_ewm5"), errors="coerce") * pd.to_numeric(d.get("rz_carry_share_ewm5"), errors="coerce")
    d["t2735u_rb_goal_x_total"] = pd.to_numeric(d.get("inside5_carries_ewm5"), errors="coerce") * tot
    d["t2735u_game_pace_x_total"] = pd.to_numeric(d.get("t2735u_team_pace_prior5_game"), errors="coerce") * tot
    d["t2735u_game_pass_rate_x_total"] = pd.to_numeric(d.get("t2735u_team_pass_rate_prior5_game"), errors="coerce") * tot
    d["t2735u_abs_spread_x_total"] = sp.abs() * tot
    d["t2735u_dome_x_total"] = pd.to_numeric(d.get("dome"), errors="coerce") * tot
    return d


WR_FEATS = [
    "line", "receiving_yards_ewm5", "receiving_yards_ewm10", "receiving_yards_ma3",
    "targets_ewm5", "targets_ewm10", "target_share_ewm5", "target_share_ewm10",
    "air_yards_share_ewm5", "wopr_ewm5", "route_proxy_ewm5", "snap_pct_ewm5",
    "adot_ewm5", "team_implied_total", "total_line", "team_spread", "home_flag",
    "dome", "div_game", "t2735u_team_pace_prior5", "t2735u_team_pass_rate_prior5",
    "t2735u_team_off_tds_prior5", "t2735u_wr_tgt_share_x_pace",
    "t2735u_wr_wopr_x_total", "t2735u_wr_adot_x_pace",
    "t2735u_wr_opp_deep_x_total", "t2735u_team_two_pt_prior5",
    "t2735u_def_tds_allowed_prior5",
]
RB_FEATS = [
    "line", "rushing_yards_ewm5", "rushing_yards_ewm10", "rushing_yards_ma3",
    "carries_ewm5", "carries_ewm10", "carries_ma3", "snap_pct_ewm5",
    "target_share_ewm5", "rz_carries_ewm5", "inside5_carries_ewm5",
    "inside5_carry_share_ewm5", "team_implied_total", "total_line", "team_spread",
    "home_flag", "dome", "div_game", "t2735u_team_pace_prior5",
    "t2735u_team_pass_rate_prior5", "t2735u_team_off_tds_prior5",
    "t2735u_rb_inside5_x_rz", "t2735u_rb_goal_x_total",
    "t2735u_qb_rush_cannibal_prior5",
]
TOTAL_FEATS = [
    "total_line", "abs_spread", "dome", "t2735u_team_pace_prior5_game",
    "t2735u_team_pass_rate_prior5_game", "t2735u_team_off_tds_prior5_game",
    "t2735u_team_two_pt_prior5_game", "t2735u_def_tds_allowed_prior5_game",
    "t2735u_game_pace_x_total", "t2735u_game_pass_rate_x_total",
    "t2735u_abs_spread_x_total", "t2735u_dome_x_total",
]
ATTD_FEATS = [
    "carries_ewm5", "rushing_yards_ewm5", "receiving_yards_ewm5", "targets_ewm5",
    "inside5_carries_ewm5", "rz_carries_ewm5", "inside5_carry_share_ewm5",
    "rz_carry_share_ewm5", "snap_pct_ewm5", "team_implied_total", "total_line",
    "team_spread", "home_flag", "dome", "t2735u_team_off_tds_prior5",
    "t2735u_qb_rush_cannibal_prior5", "t2735u_team_pace_prior5",
]
WR_CREATIVE = [
    "t2735u_team_pace_prior5", "t2735u_team_pass_rate_prior5",
    "t2735u_team_off_tds_prior5", "t2735u_team_two_pt_prior5",
    "t2735u_wr_tgt_share_x_pace", "t2735u_wr_wopr_x_total",
    "t2735u_wr_adot_x_pace", "t2735u_wr_opp_deep_x_total",
]
RB_CREATIVE = [
    "t2735u_team_pace_prior5", "t2735u_team_pass_rate_prior5",
    "t2735u_rb_inside5_x_rz", "t2735u_rb_goal_x_total",
    "t2735u_qb_rush_cannibal_prior5",
]
TOTAL_CREATIVE = [
    "t2735u_team_pace_prior5_game", "t2735u_team_pass_rate_prior5_game",
    "t2735u_team_two_pt_prior5_game", "t2735u_def_tds_allowed_prior5_game",
    "t2735u_game_pace_x_total", "t2735u_game_pass_rate_x_total",
    "t2735u_abs_spread_x_total", "t2735u_dome_x_total",
]


def num(df, c):
    if c in df.columns:
        return pd.to_numeric(df[c], errors="coerce")
    return pd.Series(np.nan, index=df.index, dtype=float)


def feat_matrix(df, cols):
    return np.vstack([num(df, c).to_numpy(float) for c in cols]).T if len(cols) else np.zeros((len(df), 0))


def load_attd_outcomes():
    con = duckdb.connect()
    q = f"""
        SELECT game_id, player_id, SUM(COALESCE(CAST(rushing_tds AS DOUBLE),0)
               + COALESCE(CAST(receiving_tds AS DOUBLE),0)) AS td
        FROM read_csv_auto('{NFL_WEEK_GLOB}', union_by_name=True)
        WHERE season_type='REG' AND season BETWEEN 2023 AND 2026
        GROUP BY 1,2
    """
    d = con.execute(q).df()
    con.close()
    d["gid"] = d["game_id"].astype(str)
    d["pid"] = d["player_id"].astype(str)
    d["attd"] = (pd.to_numeric(d["td"], errors="coerce").fillna(0) >= 1).astype(float)
    return d[["gid", "pid", "attd"]]


def load_hist_props(games, team_prior):
    log("loading historical real-vig book props (2023-2025) ...")
    df = pd.read_parquet(CLEAN)
    b = df[df["source"] == "book_2023_2025"].copy()
    b = b[b["market"].isin(["player_reception_yds", "player_rush_yds"])].copy()
    b = b[b["alt_dir"] == "main"].copy()
    b["ask"] = 1.0 / pd.to_numeric(b["over_decimal"], errors="coerce")
    b["fair"] = pd.to_numeric(b["market_p"], errors="coerce")
    b["actual"] = pd.to_numeric(b["actual"], errors="coerce")
    b["line"] = pd.to_numeric(b["line"], errors="coerce")
    b["y"] = (b["actual"] > b["line"]).astype(float)
    b["spread_proxy"] = b["ask"] - b["fair"]
    ok = (b["actual"].notna() & b["y"].isin([0.0, 1.0])
          & b["ask"].notna() & (b["ask"] > 0) & (b["ask"] < 1)
          & b["fair"].notna() & (b["fair"] > 0) & (b["fair"] < 1)
          & (b["line"] > 0) & b["spread_proxy"].between(-1e-9, SPREAD_MAX + 1e-9))
    b = b[ok].copy()
    b["date"] = pd.to_datetime(b["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["team"] = b["team"].astype(str)
    b["nfl_season"] = pd.to_numeric(b["nfl_season"], errors="coerce").astype(int)
    b = b.drop(columns=["total_line", "spread_line"], errors="ignore")
    gm = games[["gid", "date", "total_line", "spread_line", "total_actual",
                "p_main_over_devig", "home_team", "away_team", "abs_spread"]].copy()
    gm = gm.drop_duplicates("gid").rename(columns={"date": "game_date"})
    b = b.merge(gm, on="gid", how="left")
    b["date"] = b["game_date"].fillna(b["date"])
    b["total_line"] = pd.to_numeric(b["total_line"], errors="coerce")
    b["spread_line"] = pd.to_numeric(b["spread_line"], errors="coerce")
    attd = load_attd_outcomes()
    b = b.merge(attd, on=["gid", "pid"], how="left")
    b = attach_creative(b, team_prior, games)
    b["dome_high"] = ((pd.to_numeric(b["dome"], errors="coerce") == 1)
                       & (b["total_line"] >= DOME_MIN_TOTAL))
    b["alt_line"] = b["total_line"] + ALT_TOTAL_OFFSET
    b["y_tot_alt"] = (b["total_actual"] > b["alt_line"]).astype(float)
    wr = b[b["market"] == "player_reception_yds"].copy()
    rb = b[b["market"] == "player_rush_yds"].copy()
    log(f"hist props real-vig rows={len(b)} WR={len(wr)} RB={len(rb)} "
        f"dome-high WR={int(wr['dome_high'].sum())} RB={int(rb['dome_high'].sum())} "
        f"seasons={b['nfl_season'].value_counts().sort_index().to_dict()}")
    return wr, rb


def attach_game_creative(games, team_prior):
    g = games.copy()
    tp = team_prior.drop_duplicates(["gid", "team"])
    keep = ["gid", "team"] + [c for c in tp.columns if c.startswith("t2735u_")]
    th = tp[keep].rename(columns={"team": "home_team",
                                  **{c: c + "_home" for c in keep if c.startswith("t2735u_")}})
    ta = tp[keep].rename(columns={"team": "away_team",
                                  **{c: c + "_away" for c in keep if c.startswith("t2735u_")}})
    g = g.merge(th, on=["gid", "home_team"], how="left")
    g = g.merge(ta, on=["gid", "away_team"], how="left")
    for base in ["t2735u_team_pace_prior5", "t2735u_team_pass_rate_prior5",
                 "t2735u_team_off_tds_prior5", "t2735u_team_two_pt_prior5",
                 "t2735u_def_tds_allowed_prior5"]:
        a = num(g, base + "_home").to_numpy(float)
        b = num(g, base + "_away").to_numpy(float)
        cnt = np.isfinite(a).astype(float) + np.isfinite(b).astype(float)
        g[base + "_game"] = np.where(cnt > 0, np.nansum(np.vstack([a, b]), axis=0) / np.maximum(cnt, 1.0), np.nan)
    tot = num(g, "total_line")
    g["abs_spread"] = num(g, "spread_line").abs()
    g["t2735u_game_pace_x_total"] = num(g, "t2735u_team_pace_prior5_game") * tot
    g["t2735u_game_pass_rate_x_total"] = num(g, "t2735u_team_pass_rate_prior5_game") * tot
    g["t2735u_abs_spread_x_total"] = g["abs_spread"] * tot
    g["t2735u_dome_x_total"] = num(g, "dome") * tot
    return g


def prep_total_table(g, pmf):
    d = g.copy()
    d["alt_line"] = num(d, "total_line") + ALT_TOTAL_OFFSET
    d["y_tot_alt"] = (num(d, "total_actual") > d["alt_line"]).astype(float)
    p_list, d_list = [], []
    for r in d.itertuples(index=False):
        if pd.isna(r.total_line) or pd.isna(r.total_actual):
            p_list.append(np.nan)
            d_list.append(np.nan)
            continue
        p, dl = b1_total_prob(pmf, float(r.total_line), float(r.alt_line),
                              float(r.p_main_over_devig))
        p_list.append(p)
        d_list.append(dl)
    d["p_tot_b1"] = p_list
    d["total_shift_delta"] = d_list
    return d


def select_team_top(d, metric):
    x = d.copy()
    x["_m"] = num(x, metric).fillna(-1e9)
    x = x.sort_values(["gid", "team", "_m"], ascending=[True, True, False])
    return x.groupby(["gid", "team"], as_index=False, sort=False).head(1).copy()


def fit_fold_models(fold, wr, rb, total_tbl):
    """Fit leak-free fold-train marginals: WR/RB/total recal + ATTD models."""
    tr_s, te_s = fold["train"], fold["test"]
    wr2 = wr.copy().reset_index(drop=True)
    rb2 = rb.copy().reset_index(drop=True)
    t2 = total_tbl.copy().reset_index(drop=True)
    wr2["p_wr_model"] = np.nan
    wr2["p_attd_model"] = np.nan
    rb2["p_rb_model"] = np.nan
    rb2["p_attd_model"] = np.nan
    t2["p_tot_model"] = np.nan
    info = {"fold": fold["name"], "train_seasons": tr_s, "test_seasons": te_s}

    m_tr = wr2["nfl_season"].isin(tr_s).to_numpy() & wr2["fair"].notna().to_numpy()
    m_te = wr2["nfl_season"].isin(te_s).to_numpy() & wr2["fair"].notna().to_numpy()
    if m_tr.sum() >= 30 and m_te.sum() >= 1:
        Xtr = feat_matrix(wr2[m_tr], WR_FEATS)
        Xte = feat_matrix(wr2[m_te], WR_FEATS)
        pte, ok = fit_logit_offset(Xtr, wr2.loc[m_tr, "y"].to_numpy(float),
                                   logit(wr2.loc[m_tr, "fair"].to_numpy(float)),
                                   Xte, logit(wr2.loc[m_te, "fair"].to_numpy(float)), l2=2.0)
        wr2.loc[m_te, "p_wr_model"] = pte
        info["wr_recal"] = {"n_train": int(m_tr.sum()), "n_test": int(m_te.sum()), "ok": int(ok)}
    else:
        info["wr_recal"] = {"n_train": int(m_tr.sum()), "n_test": int(m_te.sum()), "ok": 0}

    m_tr = rb2["nfl_season"].isin(tr_s).to_numpy() & rb2["fair"].notna().to_numpy()
    m_te = rb2["nfl_season"].isin(te_s).to_numpy() & rb2["fair"].notna().to_numpy()
    if m_tr.sum() >= 20 and m_te.sum() >= 1:
        Xtr = feat_matrix(rb2[m_tr], RB_FEATS)
        Xte = feat_matrix(rb2[m_te], RB_FEATS)
        pte, ok = fit_logit_offset(Xtr, rb2.loc[m_tr, "y"].to_numpy(float),
                                   logit(rb2.loc[m_tr, "fair"].to_numpy(float)),
                                   Xte, logit(rb2.loc[m_te, "fair"].to_numpy(float)), l2=2.0)
        rb2.loc[m_te, "p_rb_model"] = pte
        info["rb_recal"] = {"n_train": int(m_tr.sum()), "n_test": int(m_te.sum()), "ok": int(ok)}
    else:
        info["rb_recal"] = {"n_train": int(m_tr.sum()), "n_test": int(m_te.sum()), "ok": 0}

    t_tr = t2["season"].isin(tr_s).to_numpy() & t2["total_actual"].notna().to_numpy() & t2["total_line"].notna().to_numpy()
    t_te = t2["season"].isin(te_s).to_numpy() & t2["total_line"].notna().to_numpy()
    if t_tr.sum() >= 30 and t_te.sum() >= 1:
        Xtr = feat_matrix(t2[t_tr], TOTAL_FEATS)
        Xte = feat_matrix(t2[t_te], TOTAL_FEATS)
        pte, ok = fit_logit_offset(Xtr, t2.loc[t_tr, "y_tot_alt"].to_numpy(float),
                                   logit(t2.loc[t_tr, "p_tot_b1"].to_numpy(float)),
                                   Xte, logit(t2.loc[t_te, "p_tot_b1"].to_numpy(float)), l2=2.0)
        t2.loc[t_te, "p_tot_model"] = pte
        info["total_recal"] = {"n_train": int(t_tr.sum()), "n_test": int(t_te.sum()), "ok": int(ok)}
    else:
        info["total_recal"] = {"n_train": int(t_tr.sum()), "n_test": int(t_te.sum()), "ok": 0}

    for nm, d, pcol in [("attd_rb", rb2, "p_attd_model"), ("attd_wr", wr2, "p_attd_model")]:
        m_tr = d["nfl_season"].isin(tr_s).to_numpy() & d["attd"].notna().to_numpy()
        m_te = d["nfl_season"].isin(te_s).to_numpy()
        if m_tr.sum() >= 30 and m_te.sum() >= 1:
            base = float(d.loc[m_tr, "attd"].to_numpy(float).mean())
            Xtr = feat_matrix(d[m_tr], ATTD_FEATS)
            Xte = feat_matrix(d[m_te], ATTD_FEATS)
            pte, ok = fit_logit_offset(Xtr, d.loc[m_tr, "attd"].to_numpy(float),
                                       np.full(int(m_tr.sum()), float(logit(base))),
                                       Xte, np.full(int(m_te.sum()), float(logit(base))), l2=2.0)
            d.loc[m_te, pcol] = pte
            info[nm] = {"n_train": int(m_tr.sum()), "n_test": int(m_te.sum()),
                        "base_attd": base, "ok": int(ok)}
        else:
            info[nm] = {"n_train": int(m_tr.sum()), "n_test": int(m_te.sum()), "ok": 0}
    return wr2, rb2, t2, info


def attach_total_to_props(d, t2):
    tt = t2[["gid", "p_tot_b1", "p_tot_model", "y_tot_alt", "alt_line"]].drop_duplicates("gid")
    d = d.drop(columns=["p_tot_b1", "p_tot_model", "y_tot_alt", "alt_line"], errors="ignore")
    return d.merge(tt, on="gid", how="left")


def _base_stack(df, n_legs, b1_ok=True):
    date = df["date"] if "date" in df.columns else (
        df["date_wr"] if "date_wr" in df.columns else df["date_rb"])
    if "nfl_season" in df.columns:
        season = df["nfl_season"]
    elif "nfl_season_wr" in df.columns:
        season = df["nfl_season_wr"]
    else:
        season = df["nfl_season_rb"]
    out = pd.DataFrame({
        "gid": df["gid"].astype(str).to_numpy(),
        "date": date.astype(str).to_numpy(),
        "season": pd.to_numeric(season, errors="coerce").to_numpy(),
        "team": df["team"].astype(str).to_numpy(),
        "n_legs": int(n_legs), "b1_ok": bool(b1_ok),
    })
    return out


def build_stacks(wr_part, rb_part, season_mask, base_attd_rate_rb=0.0,
                 base_attd_rate_wr=0.0):
    """Build all stack families for the selected season mask (dome high-total)."""
    w = wr_part[wr_part["nfl_season"].isin(season_mask) & wr_part["dome_high"]].copy()
    r = rb_part[rb_part["nfl_season"].isin(season_mask) & rb_part["dome_high"]].copy()
    w1 = select_team_top(w, "targets_ewm5")
    r1 = select_team_top(r, "carries_ewm5")
    stam = []
    for df in [w, r, w1, r1]:
        if len(df):
            df["p_wr_model"] = df.get("p_wr_model", np.nan)
            df["p_rb_model"] = df.get("p_rb_model", np.nan)
            df["p_attd_model"] = df.get("p_attd_model", np.nan)
    stacks = {}

    def make_pair(src, model_col):
        if len(src) == 0:
            return pd.DataFrame(columns=["gid", "date", "season", "team", "n_legs", "b1_ok",
                                         "p1_mkt", "p1_mod", "y1", "p2_mkt", "p2_mod", "y2",
                                         "y_stack", "B1", "p_ind_mod"])
        s = _base_stack(src, 2, True)
        s["p1_mkt"] = num(src, "fair").to_numpy(float)
        s["p1_mod"] = num(src, model_col).fillna(num(src, "fair")).to_numpy(float)
        s["y1"] = num(src, "y").to_numpy(float)
        s["p2_mkt"] = num(src, "p_tot_b1").to_numpy(float)
        s["p2_mod"] = num(src, "p_tot_model").fillna(num(src, "p_tot_b1")).to_numpy(float)
        s["y2"] = num(src, "y_tot_alt").to_numpy(float)
        s["y_stack"] = s["y1"] * s["y2"]
        s["B1"] = s["p1_mkt"] * s["p2_mkt"]
        s["p_ind_mod"] = s["p1_mod"] * s["p2_mod"]
        return s

    def make_triple(src_w, src_r, total_src):
        if len(src_w) == 0 or len(src_r) == 0:
            return pd.DataFrame()
        m = src_w.merge(src_r, on=["gid", "team"], how="inner", suffixes=("_wr", "_rb"))
        if len(m) == 0:
            return pd.DataFrame()
        s = _base_stack(m, 3, True)
        s["p1_mkt"] = num(m, "fair_wr").to_numpy(float)
        s["p1_mod"] = num(m, "p_wr_model_wr").fillna(num(m, "fair_wr")).to_numpy(float)
        s["y1"] = num(m, "y_wr").to_numpy(float)
        s["p2_mkt"] = num(m, "fair_rb").to_numpy(float)
        s["p2_mod"] = num(m, "p_rb_model_rb").fillna(num(m, "fair_rb")).to_numpy(float)
        s["y2"] = num(m, "y_rb").to_numpy(float)
        s["p3_mkt"] = num(m, "p_tot_b1_wr").to_numpy(float)
        s["p3_mod"] = num(m, "p_tot_model_wr").fillna(num(m, "p_tot_b1_wr")).to_numpy(float)
        s["y3"] = num(m, "y_tot_alt_wr").to_numpy(float)
        s["y_stack"] = s["y1"] * s["y2"] * s["y3"]
        s["B1"] = s["p1_mkt"] * s["p2_mkt"] * s["p3_mkt"]
        s["p_ind_mod"] = s["p1_mod"] * s["p2_mod"] * s["p3_mod"]
        return s

    def make_attd(src_w, src_r, which):
        if len(src_w) == 0 or len(src_r) == 0:
            return pd.DataFrame()
        m = src_w.merge(src_r, on=["gid", "team"], how="inner", suffixes=("_wr", "_rb"))
        if len(m) == 0:
            return pd.DataFrame()
        s = _base_stack(m, 3, False)
        if which == "rb_attd":
            s["p1_mkt"] = base_attd_rate_rb
            s["p1_mod"] = num(m, "p_attd_model_rb").fillna(base_attd_rate_rb).to_numpy(float)
            s["y1"] = num(m, "attd_rb").to_numpy(float)
            s["p2_mkt"] = num(m, "fair_wr").to_numpy(float)
            s["p2_mod"] = num(m, "p_wr_model_wr").fillna(num(m, "fair_wr")).to_numpy(float)
            s["y2"] = num(m, "y_wr").to_numpy(float)
        else:
            s["p1_mkt"] = base_attd_rate_wr
            s["p1_mod"] = num(m, "p_attd_model_wr").fillna(base_attd_rate_wr).to_numpy(float)
            s["y1"] = num(m, "attd_wr").to_numpy(float)
            s["p2_mkt"] = num(m, "fair_rb").to_numpy(float)
            s["p2_mod"] = num(m, "p_rb_model_rb").fillna(num(m, "fair_rb")).to_numpy(float)
            s["y2"] = num(m, "y_rb").to_numpy(float)
        s["p3_mkt"] = num(m, "p_tot_b1_wr").to_numpy(float)
        s["p3_mod"] = num(m, "p_tot_model_wr").fillna(num(m, "p_tot_b1_wr")).to_numpy(float)
        s["y3"] = num(m, "y_tot_alt_wr").to_numpy(float)
        s["y_stack"] = s["y1"] * s["y2"] * s["y3"]
        s["B1"] = np.nan
        s["p_ind_mod"] = s["p1_mod"] * s["p2_mod"] * s["p3_mod"]
        return s

    stacks["S_WR1_TOTAL"] = make_pair(w1, "p_wr_model")
    stacks["S_WRALL_TOTAL"] = make_pair(w, "p_wr_model")
    stacks["S_RBALL_TOTAL"] = make_pair(r, "p_rb_model")
    stacks["S_RB1_WR1_TOTAL"] = make_triple(w1, r1, None)
    stacks["S_RB1_ATTD_WR1_TOTAL"] = make_attd(w1, r1, "rb_attd")
    stacks["S_WR1_ATTD_RB1_TOTAL"] = make_attd(w1, r1, "wr_attd")
    return stacks


def eval_stack_family(tr_s, te_s, fam_name, seed_base):
    """Fit copulas on train stack rows; predict OOS; formal tests vs B1."""
    out = {"family": fam_name, "models": {}, "tests": []}
    if len(tr_s) == 0 or len(te_s) == 0:
        out["status"] = "empty"
        return out
    n_legs = int(te_s["n_legs"].iloc[0])
    b1_ok = bool(te_s["b1_ok"].iloc[0])
    if n_legs == 2:
        p_tr = [tr_s["p1_mkt"].to_numpy(float), tr_s["p2_mkt"].to_numpy(float)]
        y_tr = [tr_s["y1"].to_numpy(float), tr_s["y2"].to_numpy(float)]
    else:
        p_tr = [tr_s["p1_mkt"].to_numpy(float), tr_s["p2_mkt"].to_numpy(float),
                tr_s["p3_mkt"].to_numpy(float)]
        y_tr = [tr_s["y1"].to_numpy(float), tr_s["y2"].to_numpy(float),
                tr_s["y3"].to_numpy(float)]
    ok_tr = np.all([np.isfinite(x) for x in p_tr + y_tr], axis=0)
    if ok_tr.sum() < 5:
        out["status"] = "insufficient_train"
        return out
    p_tr = [x[ok_tr] for x in p_tr]
    y_tr = [x[ok_tr] for x in y_tr]
    if n_legs == 2:
        fit = fit_bivariate_fast(p_tr[0], p_tr[1], y_tr[0], y_tr[1], seed_base)
    else:
        fit = fit_triple_composite_fast(p_tr[0], p_tr[1], p_tr[2], y_tr[0], y_tr[1], y_tr[2], seed_base)
    fits = fit.get("fits", {})
    out["fit_n"] = int(ok_tr.sum())
    out["fit_params"] = {k: (v.get("param") if isinstance(v, dict) else None) for k, v in fits.items()}
    if n_legs == 2:
        pm = [te_s["p1_mkt"].to_numpy(float), te_s["p2_mkt"].to_numpy(float)]
        pdm = [te_s["p1_mod"].to_numpy(float), te_s["p2_mod"].to_numpy(float)]
    else:
        pm = [te_s["p1_mkt"].to_numpy(float), te_s["p2_mkt"].to_numpy(float),
              te_s["p3_mkt"].to_numpy(float)]
        pdm = [te_s["p1_mod"].to_numpy(float), te_s["p2_mod"].to_numpy(float),
               te_s["p3_mod"].to_numpy(float)]
    y = te_s["y_stack"].to_numpy(float)
    preds = {"T2735U_INDEP": te_s["p_ind_mod"].to_numpy(float)}
    for fam, tag in [("gaussian", "GAUSS"), ("student_t", "STUDENT_T"), ("gumbel", "GUMBEL")]:
        param = get_param(fits, fam)
        if param is None:
            continue
        if n_legs == 2:
            preds[f"MKT_{tag}"] = pair_predict(pm[0], pm[1], fam, param)
            preds[f"T2735U_{tag}"] = pair_predict(pdm[0], pdm[1], fam, param)
        else:
            preds[f"MKT_{tag}"] = triple_predict(pm[0], pm[1], pm[2], fam, param)
            preds[f"T2735U_{tag}"] = triple_predict(pdm[0], pdm[1], pdm[2], fam, param)
    base_p = te_s["B1"].to_numpy(float) if b1_ok else te_s["p_ind_mod"].to_numpy(float)
    baseline_name = "B1_market_close" if b1_ok else "independence_model"
    models_out = {}
    for variant, p_raw in preds.items():
        pmod = np.clip(np.asarray(p_raw, float), 1e-6, 1 - 1e-6)
        ok = np.isfinite(y) & np.isfinite(pmod) & np.isfinite(base_p)
        if ok.sum() < MIN_CELL_N:
            continue
        yy = y[ok]
        pp = pmod[ok]
        bb = base_p[ok]
        gids = te_s["gid"].astype(str).to_numpy()[ok]
        dates = te_s["date"].astype(str).to_numpy()[ok]
        eps = 1e-9
        brier = float(np.mean((pp - yy) ** 2))
        brier_b = float(np.mean((bb - yy) ** 2))
        ll = float(np.mean(-(yy * np.log(pp + eps) + (1 - yy) * np.log(1 - pp + eps))))
        ll_b = float(np.mean(-(yy * np.log(bb + eps) + (1 - yy) * np.log(1 - bb + eps))))
        bg = cluster_boot_loss(yy, pp, bb, gids, B=B_BOOT, seed=next_seed())
        bd = cluster_boot_loss(yy, pp, bb, dates, B=B_BOOT, seed=next_seed())
        mrec = {"variant": variant, "n": int(ok.sum()), "n_games": int(pd.Series(gids).nunique()),
                "n_dates": int(pd.Series(dates).nunique()), "event_rate": float(yy.mean()),
                "mean_p": float(pp.mean()), "mean_baseline": float(bb.mean()),
                "brier": brier, "brier_baseline": brier_b, "delta_brier": brier - brier_b,
                "logloss": ll, "logloss_baseline": ll_b, "delta_logloss": ll - ll_b,
                "baseline": baseline_name}
        models_out[variant] = mrec
        for metric in ["brier", "logloss"]:
            cg = (bg or {}).get(metric)
            cd = (bd or {}).get(metric)
            if cg is None or cd is None:
                continue
            p_cons = max(cg["p"], cd["p"])
            rec = {
                "family": fam_name, "baseline": baseline_name,
                "test_id": f"{fam_name}|{variant}|{metric}",
                "fold": None, "variant": variant, "metric": metric,
                "n": int(ok.sum()), "n_games": mrec["n_games"],
                "n_gid": int(cg["n_clusters"]), "n_date": int(cd["n_clusters"]),
                "delta": float(cg["point"]),
                "ci_gid": cg["ci"], "p_gid": cg["p"],
                "ci_date": cd["ci"], "p_date": cd["p"],
                "p_cons": float(p_cons),
                "pass_ci": bool(cg["ci"][1] < 0 and cd["ci"][1] < 0),
            }
            out["tests"].append(rec)
    out["models"] = models_out
    out["status"] = "ok"
    out["n_test"] = int(len(te_s))
    out["y_stack"] = y.tolist()
    out["B1"] = base_p.tolist()
    for variant, p_raw in preds.items():
        out[variant + "_p"] = np.clip(np.asarray(p_raw, float), 1e-6, 1 - 1e-6).tolist()
    return out


def run_creative_tests(wr2, rb2, t2, fold):
    """Univariate WF residual tests of creative t2735u features vs market closes."""
    out = []
    tr_s, te_s = fold["train"], fold["test"]
    specs = [("WR", wr2, WR_CREATIVE, "y", "fair"),
             ("RB", rb2, RB_CREATIVE, "y", "fair"),
             ("TOTAL", t2, TOTAL_CREATIVE, "y_tot_alt", "p_tot_b1")]
    for name, df, feats, ycol, pcol in specs:
        if name == "TOTAL":
            d = df[(num(df, "dome") == 1) & (num(df, "total_line") >= DOME_MIN_TOTAL)].copy()
            d["season"] = pd.to_numeric(d["season"], errors="coerce")
        else:
            d = df[df["dome_high"]].copy()
            d["season"] = pd.to_numeric(d["nfl_season"], errors="coerce")
        for feat in feats:
            fv = num(d, feat).to_numpy(float)
            yv = num(d, ycol).to_numpy(float)
            pv = num(d, pcol).to_numpy(float)
            sv = d["season"].to_numpy()
            gv = d["gid"].astype(str).to_numpy()
            dv = d["date"].astype(str).to_numpy()
            fin = np.isfinite(fv) & np.isfinite(yv) & np.isfinite(pv)
            tr = fin & np.isin(sv, tr_s)
            te = fin & np.isin(sv, te_s)
            if tr.sum() < 20 or te.sum() < MIN_CELL_N:
                continue
            cut = float(np.median(fv[tr]))
            hi_tr = tr & (fv > cut)
            lo_tr = tr & (fv <= cut)
            if hi_tr.sum() < 5 or lo_tr.sum() < 5:
                continue
            resid_tr = yv - pv
            direction = 1.0 if (resid_tr[hi_tr].mean() - resid_tr[lo_tr].mean()) > 0 else -1.0
            sel = te & ((fv > cut) if direction > 0 else (fv <= cut))
            if sel.sum() < MIN_CELL_N:
                continue
            resid = direction * (yv[sel] - pv[sel])
            bg = cluster_boot_mean_resid(resid, gv[sel], B=B_BOOT, seed=next_seed())
            bd = cluster_boot_mean_resid(resid, dv[sel], B=B_BOOT, seed=next_seed())
            if bg is None or bd is None:
                continue
            rec = {
                "family": "creative_t2735u", "baseline": "B1_market_close",
                "test_id": f"CREATIVE|{fold['name']}|{name}|{feat}",
                "fold": fold["name"], "variant": feat, "target": name,
                "metric": "mean_resid", "n": int(sel.sum()),
                "n_games": int(pd.Series(gv[sel]).nunique()),
                "n_gid": int(bg["n_clusters"]), "n_date": int(bd["n_clusters"]),
                "delta": float(bg["point"]),
                "ci_gid": bg["ci"], "p_gid": bg["p"],
                "ci_date": bd["ci"], "p_date": bd["p"],
                "p_cons": float(max(bg["p"], bd["p"])),
                "pass_ci": bool(bg["ci"][0] > 0 and bd["ci"][0] > 0),
                "direction": float(direction), "cut": cut,
            }
            out.append(rec)
            TESTS.append(rec)
    return out


def h29_diagnostics(te_s, p_model, label):
    if te_s is None or len(te_s) == 0 or "B1" not in te_s.columns:
        return None
    prod = te_s["B1"].to_numpy(float)
    y = te_s["y_stack"].to_numpy(float)
    pm = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    ok = np.isfinite(prod) & np.isfinite(y) & np.isfinite(pm)
    if ok.sum() < MIN_CELL_N:
        return None
    price = np.clip(prod * H29_CUT, 0.01, 0.99)
    fee = kalshi_fee(price)
    cost = price + fee
    sel = ok & (pm > cost + 1e-12) & (cost < 1.0)
    res = {"label": label, "cut": H29_CUT, "n": int(ok.sum()),
           "n_selected": int(sel.sum()),
           "share_selected": float(sel.sum() / ok.sum()),
           "roi_selected": None, "ci_gid": [None, None],
           "ci_date": [None, None], "p_gid": None, "p_date": None}
    if sel.sum() >= 5:
        yv = y[sel]
        cv = cost[sel]
        gv = te_s["gid"].astype(str).to_numpy()[sel]
        dv = te_s["date"].astype(str).to_numpy()[sel]
        profit = yv - cv
        res["roi_selected"] = float(profit.sum() / max(cv.sum(), 1e-12))
        bg = cluster_boot_roi(yv, cv, gv, B=B_BOOT, seed=next_seed())
        bd = cluster_boot_roi(yv, cv, dv, B=B_BOOT, seed=next_seed())
        if bg is not None:
            res["ci_gid"] = bg["ci"]
            res["p_gid"] = bg["p_le0"]
        if bd is not None:
            res["ci_date"] = bd["ci"]
            res["p_date"] = bd["p_le0"]
    return res


def audit_f3_coverage():
    log("auditing full Dec-2026 quote_time_log + results.jsonl coverage ...")
    con = duckdb.connect()
    con.execute("SET threads=4")
    rows = con.execute(f"""
        SELECT COUNT(*) AS rows,
               COUNT(DISTINCT ticker) AS unique_legs,
               COUNT(DISTINCT CASE WHEN sport='NFL' THEN ticker END) AS nfl_legs,
               COUNT(DISTINCT CASE WHEN series IN ('KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS','KXNFLREC') THEN ticker END) AS nfl_prop_legs,
               COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
               MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_min,
               MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_max,
               SUM(CASE WHEN CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
                        IN (DATE '2026-11-28', DATE '2026-11-29') THEN 1 ELSE 0 END) AS nov28_29_rows
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
    """).fetchdf()
    nfl_series = con.execute(f"""
        SELECT series, COUNT(*) AS rows, COUNT(DISTINCT ticker) AS legs
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE sport='NFL' GROUP BY 1 ORDER BY 2 DESC
    """).fetchdf()
    con.close()
    n_rows = 0
    n_settled = 0
    kxnfl_settled = 0
    res_dates = set()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                n_settled += 1
                tk = str(o.get("ticker"))
                if tk.startswith("KXNFL"):
                    kxnfl_settled += 1
                ts = o.get("settled") or o.get("fetched_at")
                if ts:
                    try:
                        res_dates.add(str(pd.Timestamp(ts).tz_convert("UTC").tz_convert("America/New_York").date()))
                    except Exception:
                        pass
    r0 = rows.iloc[0].to_dict() if len(rows) else {}
    et_dates = int(r0.get("et_dates") or 0)
    unique_legs = int(r0.get("unique_legs") or 0)
    gate = bool(et_dates >= 15 and unique_legs >= 23000 and n_settled >= 20000 and len(res_dates) >= 15)
    return {
        "quote_time_log": {
            "rows": int(r0.get("rows") or 0), "unique_legs": unique_legs,
            "et_dates": et_dates, "date_min": str(r0.get("date_min")),
            "date_max": str(r0.get("date_max")),
            "nov28_29_rows": int(r0.get("nov28_29_rows") or 0),
            "nfl_legs": int(r0.get("nfl_legs") or 0),
            "nfl_player_prop_legs": int(r0.get("nfl_prop_legs") or 0),
            "nfl_series_breakdown": nfl_series.to_dict(orient="records"),
        },
        "results_jsonl": {"n_rows": int(n_rows), "n_settled_binary": int(n_settled),
                           "unique_settled_dates": int(len(res_dates)),
                           "kxnfl_settled_rows": int(kxnfl_settled)},
        "full_f3_coverage_gate": gate,
        "et_slate_date_join": "game_start_utc -> America/New_York ET date",
        "nov28_29_excluded": True,
    }


def build_f3_kxnfl_total(games, pmf_all):
    log("building F3 KXNFLTOTAL real-ask alt-over panel ...")
    con = duckdb.connect()
    con.execute("SET threads=4")
    q = f"""
        WITH base AS (
            SELECT ticker, series, game_key, line, snapshot_ts_utc, game_start_utc,
                   minutes_to_tip, side, yes_bid, yes_ask, no_bid, no_ask,
                   ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
            WHERE series='KXNFLTOTAL' AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, max(line) line, max(game_key) gk, max(sd) sd,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na,
               max(minutes_to_tip) mtt, max(snapshot_ts_utc) snapshot_ts
        FROM base WHERE rn=1 GROUP BY ticker
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str).str[:10]
    qdf = qdf[~qdf["sd"].isin(list(NOV_EXCL))].copy()
    for c in ["line", "yb", "ya", "nb", "na", "mtt"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    spy = qdf["ya"] - qdf["yb"]
    spn = qdf["na"] - qdf["nb"]
    qdf = qdf[(spy >= -1e-9) & (spy <= SPREAD_MAX + 1e-9)
              & (spn >= -1e-9) & (spn <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1)
              & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["sp_yes"] = spy[spy.index.intersection(qdf.index)] if False else qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    g26 = games[(games["season"] == 2026) & games["gameday"].notna()].copy()
    g26["gd"] = g26["date"]
    idx_map = {}
    for i, r in enumerate(g26.reset_index(drop=True).itertuples(index=False)):
        idx_map.setdefault((str(r.gd), frozenset({str(r.home_team).upper(), str(r.away_team).upper()})), i)
    g26r = g26.reset_index(drop=True)
    gm = {}
    n_unmapped = 0
    for gk, z in qdf.groupby("gk"):
        sd = str(z["sd"].iloc[0])[:10]
        pair = parse_game_key(gk)
        if pair is None:
            n_unmapped += 1
            continue
        pair = frozenset({p.upper() for p in pair})
        gi = idx_map.get((sd, pair))
        if gi is None:
            for off in (-1, 1):
                d2 = (pd.Timestamp(sd) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                gi = idx_map.get((d2, pair))
                if gi is not None:
                    break
        if gi is None:
            n_unmapped += 1
            continue
        r0 = g26r.iloc[gi]
        gm[gk] = {"gid": str(r0["gid"]), "sd": sd,
                  "home_score": pd.to_numeric(r0["home_score"], errors="coerce"),
                  "away_score": pd.to_numeric(r0["away_score"], errors="coerce"),
                  "closing_total_line": pd.to_numeric(r0["total_line"], errors="coerce"),
                  "p_main_over": float(pd.to_numeric(r0["p_main_over_devig"], errors="coerce")),
                  "dome": float(pd.to_numeric(r0["dome"], errors="coerce"))}
    legs = []
    n_drop = 0
    for r in qdf.itertuples(index=False):
        if r.gk not in gm:
            continue
        gi = gm[r.gk]
        if pd.isna(gi["home_score"]) or pd.isna(gi["away_score"]):
            n_drop += 1
            continue
        line = float(r.line)
        tot = float(gi["home_score"] + gi["away_score"])
        y = float(tot > line)
        cl = float(gi["closing_total_line"]) if pd.notna(gi["closing_total_line"]) else np.nan
        if math.isfinite(cl):
            p_mod, _ = b1_total_prob(pmf_all, cl, line,
                                     gi["p_main_over"] if math.isfinite(gi["p_main_over"]) else 0.5)
            alt = bool(line > cl + 0.25)
        else:
            p_mod = np.nan
            alt = True
        legs.append(dict(ticker=r.ticker, gid=gi["gid"], sd=gi["sd"], line=line,
                         y_yes=y, ya=float(r.ya), na=float(r.na),
                         yb=float(r.yb), nb=float(r.nb),
                         closing_total_line=cl, p_model=p_mod, alt=alt,
                         dome=gi["dome"], mtt=float(r.mtt)))
    legdf = pd.DataFrame(legs)
    if len(legdf):
        legdf["dome_high"] = (legdf["dome"] == 1) & (legdf["closing_total_line"] >= DOME_MIN_TOTAL)
    mapping = {
        "tickers_scanned": int(qdf["ticker"].nunique()),
        "games_scanned": int(qdf["gk"].nunique()),
        "games_unmapped": int(n_unmapped),
        "rows_dropped_unscored": int(n_drop),
        "legs_scored": int(len(legdf)),
        "games_scored": int(legdf["gid"].nunique()) if len(legdf) else 0,
        "et_dates_scored": int(legdf["sd"].nunique()) if len(legdf) else 0,
        "alt_legs": int(legdf["alt"].sum()) if len(legdf) else 0,
        "dome_high_alt_legs": int((legdf["alt"] & legdf["dome_high"]).sum()) if len(legdf) else 0,
        "date_min": str(legdf["sd"].min()) if len(legdf) else None,
        "date_max": str(legdf["sd"].max()) if len(legdf) else None,
    }
    log(f"F3 KXNFLTOTAL legs={len(legdf)} games={mapping['games_scored']} "
        f"ET dates={mapping['et_dates_scored']} alt={mapping['alt_legs']}")
    return legdf, mapping


def f3_week16_props_summary():
    log("auditing derived week-16 Kalshi player-prop real asks ...")
    df = pd.read_parquet(CLEAN)
    k = df[(df["source"] == "kalshi_2026")
           & df["market"].isin(["player_reception_yds", "player_rush_yds"])].copy()
    k["ask"] = pd.to_numeric(k["yes_ask"], errors="coerce")
    k["bid"] = pd.to_numeric(k["yes_bid"], errors="coerce")
    k["spread"] = k["ask"] - k["bid"]
    raw_n = int(len(k))
    k = k[k["ask"].notna() & (k["ask"] > 0) & (k["ask"] < 1)
          & k["bid"].notna() & (k["spread"] >= -1e-9) & (k["spread"] <= SPREAD_MAX + 1e-9)].copy()
    k["date"] = pd.to_datetime(k["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    k["gid"] = k["gid"].astype(str)
    k["pid"] = k["pid"].astype(str)
    k["line"] = pd.to_numeric(k["line"], errors="coerce")
    w = pd.read_csv(WEEK_2026, low_memory=False)
    w = w[(w["season"] == 2026) & (w["week"] == 16)].copy()
    w["pid"] = w["player_id"].astype(str)
    w["gid"] = w["game_id"].astype(str)
    for c in ["receiving_yards", "rushing_yards", "rushing_tds", "receiving_tds"]:
        w[c] = pd.to_numeric(w[c], errors="coerce")
    w["attd"] = ((w["rushing_tds"].fillna(0) + w["receiving_tds"].fillna(0)) >= 1).astype(float)
    wk = w[["gid", "pid", "receiving_yards", "rushing_yards", "attd"]].drop_duplicates(["gid", "pid"])
    k = k.merge(wk, on=["gid", "pid"], how="left")
    actual = np.where(k["market"] == "player_rush_yds", k["rushing_yards"], k["receiving_yards"])
    k["actual_w16"] = actual
    k["y"] = (pd.to_numeric(k["actual_w16"], errors="coerce") > k["line"]).astype(float)
    settled = pd.to_numeric(k["actual_w16"], errors="coerce").notna()
    out = {
        "raw_rows_2026": raw_n, "rows_spread_ok": int(len(k)),
        "games": int(k["gid"].nunique()), "et_dates": int(k["date"].nunique()),
        "date_min": str(k["date"].min()) if len(k) else None,
        "date_max": str(k["date"].max()) if len(k) else None,
        "settled_rows": int(settled.sum()),
        "settled_games": int(k.loc[settled, "gid"].nunique()),
        "settled_et_dates": int(k.loc[settled, "date"].nunique()),
        "settled_games_list": sorted(k.loc[settled, "gid"].unique().tolist()),
        "settled_brier_vs_ask": None, "settled_logloss_vs_ask": None,
        "settled_hit_rate": None,
    }
    if settled.any():
        ks = k[settled]
        ys = ks["y"].to_numpy(float)
        pa = np.clip(ks["ask"].to_numpy(float), 1e-6, 1 - 1e-6)
        eps = 1e-9
        out["settled_brier_vs_ask"] = float(np.mean((pa - ys) ** 2))
        out["settled_logloss_vs_ask"] = float(np.mean(-(ys * np.log(pa + eps) + (1 - ys) * np.log(1 - pa + eps))))
        out["settled_hit_rate"] = float(ys.mean())
    log(f"F3 week16 props rows={out['rows_spread_ok']} games={out['games']} "
        f"dates={out['et_dates']} settled_rows={out['settled_rows']}")
    return out


def eval_f3_roi(legdf):
    out = {"scopes": {}}
    if legdf is None or len(legdf) == 0:
        out["status"] = "empty"
        return out
    for scope, mask in [("all_alt", legdf["alt"].to_numpy(bool)),
                        ("dome_high_alt", (legdf["alt"] & legdf["dome_high"]).to_numpy(bool))]:
        d = legdf[mask].copy()
        d = d[d["p_model"].notna() & d["ya"].notna() & d["y_yes"].notna()].copy()
        if len(d) == 0:
            continue
        d["fee_taker"] = kalshi_fee(d["ya"].to_numpy(float))
        d["cost_yes"] = d["ya"].to_numpy(float) + d["fee_taker"].to_numpy(float)
        d["selected"] = (d["p_model"] > d["cost_yes"] + 1e-12) & (d["cost_yes"] < 1.0)
        rec = {"scope": scope, "n": int(len(d)), "games": int(d["gid"].nunique()),
               "et_dates": int(d["sd"].nunique()),
               "mean_ask": float(d["ya"].mean()),
               "hit_rate": float(d["y_yes"].mean()),
               "roi_all": float((d["y_yes"] - d["cost_yes"]).sum() / max(d["cost_yes"].sum(), 1e-12)),
               "n_selected": int(d["selected"].sum()),
               "roi_selected": None, "ci_gid_selected": [None, None],
               "ci_date_selected": [None, None], "p_gid_selected": None,
               "p_date_selected": None}
        if d["selected"].sum() > 0:
            ds = d[d["selected"]]
            rec["roi_selected"] = float((ds["y_yes"] - ds["cost_yes"]).sum() / max(ds["cost_yes"].sum(), 1e-12))
            rec["hit_rate_selected"] = float(ds["y_yes"].mean())
            rec["mean_cost_selected"] = float(ds["cost_yes"].mean())
        subsets = [("selected", d[d["selected"]].copy()), ("all", d.copy())]
        for sub_name, sub in subsets:
            if len(sub) < MIN_CELL_N:
                continue
            yv = sub["y_yes"].to_numpy(float)
            cv = sub["cost_yes"].to_numpy(float)
            gv = sub["gid"].astype(str).to_numpy()
            dv = sub["sd"].astype(str).to_numpy()
            bg = cluster_boot_roi(yv, cv, gv, B=B_BOOT, seed=next_seed())
            bd = cluster_boot_roi(yv, cv, dv, B=B_BOOT, seed=next_seed())
            if sub_name == "selected":
                if bg is not None:
                    rec["ci_gid_selected"] = bg["ci"]
                    rec["p_gid_selected"] = bg["p_le0"]
                if bd is not None:
                    rec["ci_date_selected"] = bd["ci"]
                    rec["p_date_selected"] = bd["p_le0"]
            for cl_name, b in [("gid", bg), ("date", bd)]:
                if b is None:
                    continue
                trec = {
                    "family": "f3_roi_total_alt", "baseline": "real_kalshi_ask",
                    "test_id": f"F3ROI|{scope}|{sub_name}|{cl_name}",
                    "fold": "F3", "variant": f"{scope}|{sub_name}", "metric": "roi_post_fee",
                    "kind": "roi", "cluster": cl_name, "n": int(len(sub)),
                    "n_games": int(pd.Series(gv).nunique()),
                    "delta": float(b["roi"]), "ci": b["ci"],
                    "ci_gid": b["ci"] if cl_name == "gid" else None,
                    "ci_date": b["ci"] if cl_name == "date" else None,
                    "p_value": float(b["p_le0"]), "p_cons": float(b["p_le0"]),
                    "pass_ci": bool(b["ci"][0] > 0),
                }
                out.setdefault("tests", []).append(trec)
                TESTS.append(trec)
        out["scopes"][scope] = rec
    out["status"] = "ok"
    return out


def run_shadow_maker():
    out = {"ok": False}
    try:
        ms = load_module("fbq523_ms", MAKER_SIM)
        s = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_rows"] = int(len(s))
        out["shadow_dates"] = int(s["slate_date"].nunique())
        out["shadow_sports"] = {str(k): int(v) for k, v in s["sport"].value_counts().items()}
        out["shadow_nfl_rows"] = int((s["sport"].astype(str) == "NFL").sum())
        out["shadow_nfl_series_rows"] = int(s["series"].astype(str).str.startswith("KXNFL").sum())
        cells = {}
        base = s[(s["ask"] >= 0.35) & (s["ask"] <= 0.65)]
        for pol, Lc, Fc in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            st = ms.cell_stats(base, Lc, Fc, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is not None:
                pt = st["point"]
                cells[f"ALL_35_65_{pol}"] = {
                    "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                    "fill_rate": pt.get("fill_rate"),
                    "adverse_vs_all": pt.get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "n_dates": pt.get("n_dates"),
                    "ci_gid_roi": (st.get("ci_gid") or {}).get("roi_fill_ceil"),
                    "ci_date_roi": (st.get("ci_date") or {}).get("roi_fill_ceil"),
                }
        out["cells_diagnostic"] = cells
        out["diagnostic_only"] = bool(out["shadow_dates"] < 15 or out["shadow_nfl_rows"] == 0)
        out["maker_roi_pass"] = False
        out["maker_as_pass"] = False
        out["ok"] = True
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    log(f"shadow maker ok={out.get('ok')} rows={out.get('shadow_rows')} "
        f"dates={out.get('shadow_dates')} nfl_rows={out.get('shadow_nfl_rows')}")
    return out


def run_frozen_eval(pred_df, variant_id):
    out = {"variant_id": variant_id, "metrics": {}, "blind_result": "not_run"}
    if pred_df is None or len(pred_df) == 0:
        out["error"] = "empty predictions"
        return out
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds_F2.csv"
    outj = WORK / "tmp_eval_F2.json"
    cpath = WORK / "tmp_claims_F2.json"
    tmp = pd.DataFrame({
        "date": pred_df["date"].astype(str).to_numpy(),
        "gid": pred_df["gid"].astype(str).to_numpy(),
        "outcome": pred_df["y_stack"].astype(int).to_numpy(),
        "p_market": pd.to_numeric(pred_df["B1"], errors="coerce").to_numpy(float),
        "p_model": pd.to_numeric(pred_df["p_model"], errors="coerce").to_numpy(float),
        "fee_type": "taker", "split": "test", "fold": "F2",
    })
    tmp = tmp[np.isfinite(tmp["p_market"]) & np.isfinite(tmp["p_model"])].reset_index(drop=True)
    if len(tmp) == 0:
        out["error"] = "no finite prediction rows"
        return out
    tmp.to_csv(tmp_csv, index=False)
    try:
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant_id,
               "--family", "fbq523_nfl_dome_copula", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--bootstrap", str(B_BOOT), "--out", str(outj), "--no-log"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
            keep = ["n", "hit_rate", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "log_loss_market",
                    "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0"]
            out["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            out["raw_rc"] = 0
        else:
            out["raw_rc"] = int(r.returncode)
            out["raw_err"] = (r.stderr or r.stdout)[-500:]
        claimed = {k: out["metrics"].get(k) for k in
                   ["n", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "roi_post_fee", "roi_pre_fee", "hit_rate", "ece_10bin"]
                   if out["metrics"].get(k) is not None}
        json.dump({"frozen_eval_claim": claimed}, open(cpath, "w"))
        bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                "--claimed", str(cpath), "--claims-path", "frozen_eval_claim",
                "--tol", "0.01", "--min-n", "40", "--liquidity", "taker", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        out["blind_rc"] = int(br.returncode)
        try:
            bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {}
        except Exception:
            bj = {}
        out["blind_result"] = bj.get("result", (br.stdout or br.stderr)[-300:])
        if isinstance(bj, dict):
            out["blind_n_recomputed"] = bj.get("n_recomputed")
            out["blind_comparisons"] = bj.get("comparisons")
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    finally:
        for p in [tmp_csv, outj, cpath]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    log(f"frozen_eval rc={out.get('raw_rc')} brier={out['metrics'].get('brier_model')} "
        f"blind={out.get('blind_result')}")
    return out


def main_compute():
    log(f"{STUDY} start")
    WORK.mkdir(parents=True, exist_ok=True)
    audit = audit_inputs()
    games = build_games()
    team_prior = build_team_prior_features()
    wr, rb = load_hist_props(games, team_prior)
    games_c = attach_game_creative(games, team_prior)

    hist_overview = {
        "wr_rows": int(len(wr)), "rb_rows": int(len(rb)),
        "wr_dome_high": int(wr["dome_high"].sum()),
        "rb_dome_high": int(rb["dome_high"].sum()),
        "by_season": {str(k): {"WR": int(v["WR"]), "RB": int(v["RB"])}
                      for k, v in wr.groupby("nfl_season").size().to_frame("WR")
                      .join(rb.groupby("nfl_season").size().to_frame("RB"), how="outer")
                      .fillna(0).iterrows()},
        "dome_high_games": int(wr.loc[wr["dome_high"], "gid"].nunique()),
        "attd_join_coverage": float(wr["attd"].notna().mean()),
    }

    fold_model_info = []
    hist_results = []
    hist_tests = []
    creative_results = []
    h29_results = []
    stack_panels = {}
    frozen_store = {}
    fold_te = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_s, te_s = fold["train"], fold["test"]
        pmf = fit_total_resid_pmf(games[games["season"].isin(tr_s)])
        t2 = prep_total_table(games_c, pmf)
        t2["dome_high"] = (num(t2, "dome") == 1) & (num(t2, "total_line") >= DOME_MIN_TOTAL)
        wr2, rb2, t2m, info = fit_fold_models(fold, wr, rb, t2)
        wr2 = attach_total_to_props(wr2, t2m)
        rb2 = attach_total_to_props(rb2, t2m)
        wr2["season"] = pd.to_numeric(wr2["nfl_season"], errors="coerce")
        rb2["season"] = pd.to_numeric(rb2["nfl_season"], errors="coerce")
        info["pmf_n_train_games"] = pmf["n"]
        info["pmf_resid_mean"] = pmf["resid_mean"]
        info["pmf_resid_sd"] = pmf["resid_sd"]
        base_attd_rb = float(info.get("attd_rb", {}).get("base_attd", 0.15) or 0.15)
        base_attd_wr = float(info.get("attd_wr", {}).get("base_attd", 0.15) or 0.15)
        info["fold_train_gid_overlap"] = int(len(
            set(wr2.loc[wr2["season"].isin(tr_s), "gid"])
            & set(wr2.loc[wr2["season"].isin(te_s), "gid"])))
        log(f"{fname}: WR recal {info.get('wr_recal')} RB recal {info.get('rb_recal')} "
            f"TOTAL recal {info.get('total_recal')} ATTD_RB {info.get('attd_rb')}")
        fold_model_info.append(info)

        stacks_tr = build_stacks(wr2, rb2, tr_s, base_attd_rb, base_attd_wr)
        stacks_te = build_stacks(wr2, rb2, te_s, base_attd_rb, base_attd_wr)
        tr_gids = set(wr2.loc[wr2["season"].isin(tr_s), "gid"])
        te_gids = set(wr2.loc[wr2["season"].isin(te_s), "gid"])
        assert tr_gids.isdisjoint(te_gids), f"gid overlap in {fname}"
        assert wr2.loc[wr2["season"].isin(tr_s), "date"].max() < wr2.loc[wr2["season"].isin(te_s), "date"].min(), "date order"
        panel = {"fold": fname, "families": {}}
        for fam_name in stacks_te.keys():
            te_df = stacks_te[fam_name]
            tr_df = stacks_tr[fam_name]
            if len(te_df) == 0 or len(tr_df) == 0:
                hist_results.append({"family": fam_name, "fold": fname, "status": "empty",
                                     "n_test": int(len(te_df)), "n_train": int(len(tr_df))})
                continue
            res = eval_stack_family(tr_df, te_df, fam_name, next_seed())
            for trec in res.get("tests", []):
                trec["fold"] = fname
                trec["test_id"] = f"{fam_name}|{fname}|{trec['variant']}|{trec['metric']}"
            hist_tests.extend(res.get("tests", []))
            TESTS.extend(res.get("tests", []))
            title = f"{fam_name}|{fname}"
            summary = {k: v for k, v in res.items()
                       if k not in ("y_stack", "B1", "tests") and not k.endswith("_p")}
            summary["fold"] = fname
            summary["family"] = fam_name
            summary["b1_ok"] = bool(te_df["b1_ok"].iloc[0])
            summary["event_rate"] = float(te_df["y_stack"].mean())
            summary["mean_b1"] = float(pd.to_numeric(te_df["B1"], errors="coerce").mean())
            summary["mean_p_indep_mod"] = float(te_df["p_ind_mod"].mean())
            summary["n_games"] = int(te_df["gid"].nunique())
            summary["n_dates"] = int(te_df["date"].nunique())
            summary["tests"] = res.get("tests", [])
            hist_results.append(summary)
            panel["families"][fam_name] = {"n_test": int(len(te_df)),
                                           "n_train": int(len(tr_df)),
                                           "event_rate": float(te_df["y_stack"].mean()),
                                           "models": summary.get("models", {}),
                                           "fit_params": summary.get("fit_params", {})}
            fold_te[title] = te_df.copy()
            if res.get("status") == "ok":
                pdict = {}
                for k, v in res.items():
                    if k.endswith("_p") and k != "B1":
                        pdict[k[:-2]] = np.asarray(v, float)
                frozen_store[(fname, fam_name)] = {"te": te_df.copy(), "preds": pdict}
            b1ok = bool(te_df["b1_ok"].iloc[0])
            if b1ok and res.get("status") == "ok":
                for variant in ["MKT_GUMBEL", "MKT_STUDENT_T", "T2735U_INDEP",
                                "T2735U_GAUSS", "T2735U_STUDENT_T", "T2735U_GUMBEL"]:
                    if variant + "_p" in res:
                        hd = h29_diagnostics(te_df, np.asarray(res[variant + "_p"], float),
                                             f"{fam_name}|{fname}|{variant}")
                        if hd is not None:
                            h29_results.append(hd)
            log(f"  {fname} {fam_name}: n_train={len(tr_df)} n_test={len(te_df)} "
                f"event={te_df['y_stack'].mean():.3f} status={res.get('status')}")
        stack_panels[fname] = panel
        creative_results.extend(run_creative_tests(wr2, rb2, t2m, fold))

    # ---------------- multiplicity
    pvals = [t.get("p_cons") for t in TESTS]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for t, q1, q2 in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(q1) else float(q1)
        t["q_holm"] = None if not np.isfinite(q2) else float(q2)
        if t.get("kind") == "roi":
            t["pass_gate"] = bool(
                (t.get("ci") or [None, None])[0] is not None
                and (t.get("ci") or [0, 0])[0] > 0 and np.isfinite(q1) and q1 <= 0.05)
        elif t.get("metric") == "mean_resid":
            t["pass_gate"] = bool(t.get("pass_ci") and float(t.get("delta", -1)) > 0
                                   and np.isfinite(q1) and q1 <= 0.05)
        else:
            t["pass_gate"] = bool(t.get("pass_ci") and float(t.get("delta", 1)) < 0
                                   and np.isfinite(q1) and q1 <= 0.05)

    # matched historical cells (F1 & F2 same family/variant/metric, B1 baseline)
    hist_formal = [t for t in TESTS if t.get("baseline") == "B1_market_close"
                   and t.get("fold") in ("F1", "F2")
                   and t.get("metric") in ("brier", "logloss")
                   and t.get("family") not in ("creative_t2735u", "f3_roi_total_alt")]
    cell_map = {}
    for t in hist_formal:
        key = (t["family"], t["variant"], t["metric"])
        cell_map.setdefault(key, {})[t["fold"]] = t
    matched_cells = []
    for key, folds in cell_map.items():
        if "F1" in folds and "F2" in folds:
            f1, f2 = folds["F1"], folds["F2"]
            ok = (f1.get("pass_gate") and f2.get("pass_gate")
                  and f1["delta"] < 0 and f2["delta"] < 0)
            if ok:
                matched_cells.append({
                    "family": key[0], "variant": key[1], "metric": key[2],
                    "F1_delta": f1["delta"], "F1_ci": f1["ci_gid"],
                    "F1_q_bh": f1["q_bh"],
                    "F2_delta": f2["delta"], "F2_ci": f2["ci_gid"],
                    "F2_q_bh": f2["q_bh"],
                })
    hist_score_pass = bool(len(matched_cells) > 0)
    creative_passing = [t for t in TESTS if t.get("family") == "creative_t2735u"
                        and t.get("pass_gate")]

    # ---------------- F3
    coverage = audit_f3_coverage()
    pmf_all = fit_total_resid_pmf(games[games["season"].isin([2023, 2024, 2025])])
    f3_legs, f3_map = build_f3_kxnfl_total(games, pmf_all)
    f3_roi = eval_f3_roi(f3_legs)
    f3_props = f3_week16_props_summary()
    f3_roi_tests = [t for t in TESTS if t.get("family") == "f3_roi_total_alt"]
    f3_pairs = {}
    for t in f3_roi_tests:
        base_key = t["test_id"].rsplit("|", 1)[0]
        f3_pairs.setdefault(base_key, {})[t.get("cluster")] = t
    f3_passing_cells = []
    for bk, cl in f3_pairs.items():
        g, d = cl.get("gid"), cl.get("date")
        if g and d and g.get("pass_gate") and d.get("pass_gate"):
            f3_passing_cells.append({"cell": bk, "gid": g, "date": d})
    f3_taker_pass = bool(len(f3_passing_cells) > 0 and f3_map.get("et_dates_scored", 0) >= 15)
    f3_reasons = []
    if f3_map.get("et_dates_scored", 0) < 15:
        f3_reasons.append(
            f"NFL KXNFLTOTAL scored panel has {f3_map.get('et_dates_scored', 0)} ET slate dates (<15 required)")
    if coverage["quote_time_log"].get("nfl_player_prop_legs", 0) == 0:
        f3_reasons.append("full quote_time_log Dec-2026 has 0 NFL player-prop legs; results.jsonl has 0 KXNFL rows")
    if f3_props.get("settled_games", 0) < 2:
        f3_reasons.append(
            f"derived week-16 Kalshi player props have {f3_props.get('settled_rows', 0)} settled rows in "
            f"{f3_props.get('settled_games', 0)} game(s) (<15 ET dates)")
    if not f3_reasons:
        f3_reasons.append("F3 real-ask NFL 15-ET-date gate not satisfied")

    shadow_maker = run_shadow_maker()
    maker_roi_pass = False
    maker_as_pass = False

    # ---------------- frozen evaluator on F2 primary OOS
    log("frozen_evaluator + blind_recompute on F2 S_WRALL_TOTAL primary OOS ...")
    frozen = {"variant_id": None, "metrics": {}, "blind_result": "not_run"}
    f2_store = frozen_store.get(("F2", "S_WRALL_TOTAL"))
    if f2_store is not None and len(f2_store["te"]) > 0:
        pref = ["T2735U_STUDENT_T", "T2735U_GUMBEL", "T2735U_GAUSS",
                "T2735U_INDEP", "MKT_STUDENT_T", "MKT_GUMBEL"]
        chosen = None
        for v in pref:
            if v in f2_store["preds"] and np.isfinite(f2_store["preds"][v]).sum() >= 40:
                chosen = v
                break
        if chosen is None:
            for v, arr in f2_store["preds"].items():
                if np.isfinite(arr).sum() >= 40:
                    chosen = v
                    break
        if chosen is not None:
            te = f2_store["te"].copy()
            te["p_model"] = f2_store["preds"][chosen]
            vid = f"F2_S_WRALL_TOTAL_{chosen}"
            frozen = run_frozen_eval(te, vid)
        else:
            frozen["error"] = "no variant with n>=40"
    else:
        frozen["error"] = "F2 S_WRALL_TOTAL panel missing"
    blind_result = frozen.get("blind_result", "not_run")

    edge_gate = bool(hist_score_pass and (f3_taker_pass or maker_roi_pass))
    deployable_gate = bool(hist_score_pass or maker_as_pass)
    verdict = "EDGE" if edge_gate else ("DEPLOYABLE FIX" if deployable_gate else "NO EDGE")

    gates = {
        "historical_score_beat_B1_F1_and_F2": hist_score_pass,
        "historical_matched_cells": matched_cells,
        "historical_matched_cell_count": len(matched_cells),
        "creative_t2735u_passing_tests": len(creative_passing),
        "f3_real_ask_taker_15_et_dates_pass": f3_taker_pass,
        "f3_passing_cells": f3_passing_cells,
        "f3_failure_reasons": f3_reasons,
        "f3_global_coverage_gate": coverage.get("full_f3_coverage_gate"),
        "maker_fill_sim_roi_pass": maker_roi_pass,
        "maker_fill_sim_as_pass": maker_as_pass,
        "maker_shadow_ok": shadow_maker.get("ok"),
        "maker_shadow_diagnostic_only": shadow_maker.get("diagnostic_only"),
        "EDGE": edge_gate, "DEPLOYABLE_FIX": deployable_gate,
        "rule": "EDGE requires F1+F2 B1 beat with clustered CI and BH q<=0.05 AND positive real-ask F3 ROI on 15+ ET dates (or maker sim); DEPLOYABLE_FIX requires F1+F2 B1 beat or AS reduction with BH q<=0.05.",
    }

    result = {
        "study": STUDY,
        "title": "NFL High-Total Dome Shootout Copula: Joint RB1 ATTD + WR1 Rec-Yds YES + Game-Total Alt-OVER vs Kalshi RFQ Tax",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "script": f"{STEM}.py",
        "config": {
            "folds": FOLDS, "bootstrap_B": B_BOOT, "taker_fee": TAKER,
            "maker_fee": MAKER, "spread_max": SPREAD_MAX,
            "dome_min_total": DOME_MIN_TOTAL, "alt_total_offset": ALT_TOTAL_OFFSET,
            "h29_cut": H29_CUT, "et_timezone": "America/New_York",
            "nov28_29_excluded": True, "translated_main_fair_rows_used": 0,
            "historical_panel": "book_2023_2025 real-vig main lines (market_p), dome high-total",
            "historical_atttd_note": "no historical ATTD market; ATTD stacks exploratory, model marginal, no B1 claim",
        },
        "artifacts": {
            "script": f"research/freebuff_runs/{STEM}.py",
            "report": f"research/freebuff_runs/{STEM}.md",
            "metrics": f"research/freebuff_runs/{STEM}.json",
            "master_findings": "research/freebuff_runs/MASTER_FINDINGS.md",
            "inputs": [
                "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet",
                "data/raw/nfl_games.csv",
                "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
                "research/freebuff_runs/fs_parlay_legs.parquet",
                "research/forward_tracker/results.jsonl",
            ],
        },
        "guardrails": {
            "synthetic_ask_roi_claims": False,
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_main_or_real_kalshi_asks": True,
            "exact_ceil_taker_fee": True,
            "spread_max": SPREAD_MAX,
            "dnp_excluded": True,
            "et_slate_date_joins": True,
            "nov28_29_excluded": True,
            "full_f3_coverage_required": True,
            "maker_fill_sim_run": True,
            "live_wiring": False,
        },
        "audits": audit,
        "historical_overview": hist_overview,
        "fold_model_info": fold_model_info,
        "historical_results": hist_results,
        "historical_formal_tests": hist_formal,
        "creative_t2735u_results": creative_results,
        "h29_rfq_tax_diagnostics": h29_results,
        "f3_coverage": coverage,
        "f3_kxnfl_total": {"mapping": f3_map, "roi": f3_roi},
        "f3_week16_props": f3_props,
        "shadow_maker_sim": shadow_maker,
        "frozen_evaluator_blind_recompute": frozen,
        "multiplicity": {
            "n_formal_tests": int(len(TESTS)),
            "n_hist_formal": int(len(hist_formal)),
            "n_creative": int(sum(1 for t in TESTS if t.get("family") == "creative_t2735u")),
            "n_f3_roi": int(len(f3_roi_tests)),
            "min_q_bh": float(np.nanmin(qbh)) if len(qbh) and np.isfinite(qbh).any() else None,
            "min_q_holm": float(np.nanmin(qholm)) if len(qholm) and np.isfinite(qholm).any() else None,
            "controls": "BH + Holm across all formal tests (historical copula, creative t2735u, F3 ROI)",
        },
        "all_tests_with_multiplicity": TESTS,
        "gates": gates,
        "verdict": verdict,
        "limitations": [
            "No historical real-vig ATTD or alt-total quotes exist; ATTD stacks use model marginals and the alt-total B1 baseline uses a train-fold empirical integer residual PMF calibrated to de-vigged closing main total odds.",
            "quote_time_log/results Dec-2026 contain 0 NFL player-prop legs (only game/spread/total), and scored KXNFLTOTAL ET slate dates are below 15, so the F3 15-ET-date real-ask stack ROI gate is not testable.",
            "shadow_sim.parquet has 0 NFL rows and 10 ET dates (<15), so no maker ROI or adverse-selection claim is made.",
        ],
    }
    return result


def _find_hist(result, family, fold):
    for r in result.get("historical_results", []):
        if r.get("family") == family and r.get("fold") == fold:
            return r
    return {}


def build_report(result):
    A = []
    A.append(f"# FBQ-523: NFL High-Total Dome Shootout Copula vs Kalshi RFQ Tax")
    A.append("")
    A.append(f"**Generated:** {result.get('generated_utc')} | **Verdict: {result.get('verdict')}** "
             f"(EDGE={result['gates'].get('EDGE')}, DEPLOYABLE_FIX={result['gates'].get('DEPLOYABLE_FIX')})")
    A.append("")
    A.append("## Data audits and guardrails")
    aud = result.get("audits", {})
    sql = aud.get("sqlite", {})
    legs = aud.get("fs_parlay_legs", {})
    A.append(f"- `odds_hist.db` (read-only URI) NFL prop markets: {sql.get('nfl_markets')}; TD/ATTD rows: {sql.get('nfl_td_rows')}.")
    A.append(f"- `fs_parlay_legs.parquet`: NFL rows={legs.get('nfl_rows')}, price_sources={legs.get('nfl_price_sources')}, markets={legs.get('nfl_markets')}, translated_main_fair NFL rows={legs.get('translated_main_fair_nfl_rows')} (rows used=0).")
    ho = result.get("historical_overview", {})
    A.append(f"- Historical real-vig main-line panel: WR rows={ho.get('wr_rows')} (dome-high={ho.get('wr_dome_high')}), RB rows={ho.get('rb_rows')} (dome-high={ho.get('rb_dome_high')}), dome-high games={ho.get('dome_high_games')}, ATTD join coverage={fmt(ho.get('attd_join_coverage'), 3)}.")
    A.append("- Guardrails: no `translated_main_fair` rows; real-vig `market_p` / real Kalshi asks only; exact ceil taker fee 0.07; spread<=0.05; DNP excluded; ET `America/New_York` slate dates; Nov 28-29 excluded; zero live wiring.")
    A.append("")
    A.append("## Methods")
    A.append("- Expanding walk-forward: F1 train 2023 -> test 2024; F2 train 2023-2024 -> test 2025; zero `gid` overlap and chronological date order asserted.")
    A.append("- B1_market_close: de-vigged closing `market_p` for WR/RB YES legs; game-total alt-OVER (+3.0) baseline from train-fold empirical integer residual PMF anchored to closing `total_line` and calibrated to de-vigged closing main over odds.")
    A.append("- Copulas (independence, Gaussian, Student-t, Gumbel) fit by fold-train composite pairwise likelihood on dome high-total stacks; compared against B1_market_close with B=2000 gid- and ET-date-clustered bootstrap; BH and Holm multiplicity across all formal tests.")
    A.append("- Marginally recalibrated t2735u models use strictly prior-5 DuckDB/PBP team features (pace, pass rate, offensive TDs, two-point rate, QB rush-TD cannibal share, defensive yards/TDs allowed) plus interactions.")
    A.append("")
    A.append("## Historical walk-forward stack results (OOS)")
    for fold in ["F1", "F2"]:
        A.append(f"### {fold}")
        A.append("| Family | n_test | event_rate | baseline | variant | delta_Brier | delta_LogLoss |")
        A.append("|---|---:|---:|---|---|---:|---:|")
        for fam in ["S_WR1_TOTAL", "S_WRALL_TOTAL", "S_RBALL_TOTAL", "S_RB1_WR1_TOTAL",
                    "S_RB1_ATTD_WR1_TOTAL", "S_WR1_ATTD_RB1_TOTAL"]:
            r = _find_hist(result, fam, fold)
            if not r or r.get("status") == "empty":
                continue
            ev = r.get("event_rate")
            for var, mr in (r.get("models") or {}).items():
                A.append(f"| {fam} | {mr.get('n')} | {fmt(ev, 3)} | {mr.get('baseline')} | {var} | {fmt(mr.get('delta_brier'), 4)} | {fmt(mr.get('delta_logloss'), 4)} |")
        A.append("")
    A.append("### Multiplicity and passing cells")
    mult = result.get("multiplicity", {})
    A.append(f"- Formal tests: {mult.get('n_formal_tests')} (historical={mult.get('n_hist_formal')}, creative={mult.get('n_creative')}, F3 ROI={mult.get('n_f3_roi')}); min BH q={fmt(mult.get('min_q_bh'), 4)}, min Holm q={fmt(mult.get('min_q_holm'), 4)}.")
    A.append(f"- Historical matched F1+F2 B1-beating cells (CI + BH q<=0.05): {result['gates'].get('historical_matched_cell_count')}.")
    for mc in result["gates"].get("historical_matched_cells", [])[:10]:
        A.append(f"  - {mc.get('family')} | {mc.get('variant')} | {mc.get('metric')}: F1 delta={fmt(mc.get('F1_delta'), 4)} q={fmt(mc.get('F1_q_bh'), 4)}; F2 delta={fmt(mc.get('F2_delta'), 4)} q={fmt(mc.get('F2_q_bh'), 4)}.")
    A.append(f"- Creative t2735u univariate passing tests: {result['gates'].get('creative_t2735u_passing_tests')}.")
    A.append("")
    A.append("## H29 RFQ tax diagnostics (historical, diagnostic)")
    A.append("| Cell | n | selected | ROI_sel | ci_gid | ci_date |")
    A.append("|---|---:|---:|---:|---|---|")
    for h in sorted(result.get("h29_rfq_tax_diagnostics", []),
                    key=lambda x: (x.get("n_selected") or 0), reverse=True)[:12]:
        A.append(f"| {h.get('label')} | {h.get('n')} | {h.get('n_selected')} | {fmt(h.get('roi_selected'), 4)} | {h.get('ci_gid')} | {h.get('ci_date')} |")
    A.append("")
    A.append("## F3 Dec-2026 real Kalshi audit")
    cov = result.get("f3_coverage", {})
    qtl = cov.get("quote_time_log", {})
    rj = cov.get("results_jsonl", {})
    A.append(f"- Full quote_time_log Dec-2026 coverage: rows={qtl.get('rows')}, unique legs={qtl.get('unique_legs')}, ET dates={qtl.get('et_dates')} ({qtl.get('date_min')}..{qtl.get('date_max')}), Nov 28-29 rows={qtl.get('nov28_29_rows')}, NFL legs={qtl.get('nfl_legs')}, NFL player-prop legs={qtl.get('nfl_player_prop_legs')}.")
    A.append(f"- results.jsonl: rows={rj.get('n_rows')}, settled={rj.get('n_settled_binary')}, unique settled dates={rj.get('unique_settled_dates')}, KXNFL settled={rj.get('kxnfl_settled_rows')}; full multi-date coverage gate={cov.get('full_f3_coverage_gate')}.")
    f3m = (result.get("f3_kxnfl_total") or {}).get("mapping", {})
    A.append(f"- KXNFLTOTAL real-ask scored panel: tickers={f3m.get('tickers_scanned')}, games={f3m.get('games_scored')}, ET dates={f3m.get('et_dates_scored')} ({f3m.get('date_min')}..{f3m.get('date_max')}), scorable lines={f3m.get('legs_scored')}, alt-over lines={f3m.get('alt_legs')}, dome-high alt={f3m.get('dome_high_alt_legs')}.")
    f3roi = (result.get("f3_kxnfl_total") or {}).get("roi", {}).get("scopes", {})
    for sc, rr in f3roi.items():
        A.append(f"- F3 ROI scope {sc}: n={rr.get('n')} games={rr.get('games')} ET dates={rr.get('et_dates')} hit={fmt(rr.get('hit_rate'), 3)}, ROI_all_post_fee={fmt(rr.get('roi_all'), 4)}, selected={rr.get('n_selected')} ROI_sel={fmt(rr.get('roi_selected'), 4)}, ci_gid={rr.get('ci_gid_selected')}, ci_date={rr.get('ci_date_selected')}.")
    A.append(f"- F3 taker 15-ET-date gate pass={result['gates'].get('f3_real_ask_taker_15_et_dates_pass')}; reasons: {result['gates'].get('f3_failure_reasons')}.")
    fp = result.get("f3_week16_props", {})
    A.append(f"- Derived week-16 Kalshi player props: raw={fp.get('raw_rows_2026')}, spread-ok={fp.get('rows_spread_ok')}, games={fp.get('games')}, ET dates={fp.get('et_dates')}, settled rows={fp.get('settled_rows')} in {fp.get('settled_games')} game(s), settled Brier vs ask={fmt(fp.get('settled_brier_vs_ask'), 4)}.")
    A.append("")
    A.append("## Maker fill-conditional simulation")
    sm = result.get("shadow_maker_sim", {})
    A.append(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: ok={sm.get('ok')}, rows={sm.get('shadow_rows')}, dates={sm.get('shadow_dates')}, sports={sm.get('shadow_sports')}, NFL rows={sm.get('shadow_nfl_rows')}, diagnostic_only={sm.get('diagnostic_only')}; maker ROI pass={result['gates'].get('maker_fill_sim_roi_pass')}, AS pass={result['gates'].get('maker_fill_sim_as_pass')}.")
    A.append("")
    A.append("## Frozen evaluator + blind recompute (F2 primary OOS)")
    fr = result.get("frozen_evaluator_blind_recompute", {})
    A.append(f"- Variant `{fr.get('variant_id')}`: metrics={fr.get('metrics')}; blind recompute result={fr.get('blind_result')}, n_recomputed={fr.get('blind_n_recomputed')}.")
    A.append("")
    A.append("## Gates, verdict and limitations")
    g = result.get("gates", {})
    A.append(f"- **Verdict: {result.get('verdict')}** (EDGE={g.get('EDGE')}, DEPLOYABLE_FIX={g.get('DEPLOYABLE_FIX')}).")
    A.append(f"- Historical B1 beat on F1+F2 with CI and BH q<=0.05: {g.get('historical_score_beat_B1_F1_and_F2')}.")
    A.append(f"- F3 real-ask taker gate: {g.get('f3_real_ask_taker_15_et_dates_pass')}; maker gates: ROI={g.get('maker_fill_sim_roi_pass')}, AS={g.get('maker_fill_sim_as_pass')}.")
    for lim in result.get("limitations", []):
        A.append(f"- Limitation: {lim}")
    A.append("")
    A.append("## Artifacts")
    art = result.get("artifacts", {})
    A.append(f"- Script: `{art.get('script')}`; metrics: `{art.get('metrics')}`; report: `{art.get('report')}`; MASTER_FINDINGS 5-line verified summary appended when verify + blind recompute pass.")
    vs = result.get("verify_study_evidence")
    if vs:
        A.append(f"- verify_study_evidence.py: rc={vs.get('rc')}, info={vs.get('info')}.")
    return A


def append_master(result):
    date = "2026-12-25"
    marker = f"## FBQ-523 verified summary ({date})"
    g = result["gates"]
    fr = result.get("frozen_evaluator_blind_recompute", {})
    f3m = (result.get("f3_kxnfl_total") or {}).get("mapping", {})
    fp = result.get("f3_week16_props", {})
    cov = result.get("f3_coverage", {})
    ho = result.get("historical_overview", {})
    lines = [
        "",
        marker,
        f"1. **Verdict: {result.get('verdict')}** (EDGE={g.get('EDGE')}, DEPLOYABLE_FIX={g.get('DEPLOYABLE_FIX')}); "
        f"historical F1+F2 B1-beating cells with clustered CI and BH q<=0.05={g.get('historical_matched_cell_count')}; "
        f"formal tests={result['multiplicity'].get('n_formal_tests')}, min BH q={fmt(result['multiplicity'].get('min_q_bh'), 4)}.",
        f"2. **Coverage:** historical real-vig dome high-total main panel WR={ho.get('wr_dome_high')}/RB={ho.get('rb_dome_high')} rows "
        f"across {ho.get('dome_high_games')} games (F1 2024, F2 2025); no historical ATTD market (exploratory model-marginal ATTD stacks only) "
        f"and no historical alt-total quotes (B1 alt-total from train-fold residual PMF + closing main odds).",
        f"3. **F1/F2 OOS:** copula variants vs B1_market_close with B={B_BOOT} gid/date cluster bootstrap and BH/Holm; "
        f"creative t2735u passing tests={g.get('creative_t2735u_passing_tests')}; frozen_evaluator+blind_recompute on F2 "
        f"`{fr.get('variant_id')}`={fr.get('blind_result')}.",
        f"4. **F3/maker:** quote_time_log ET dates={cov.get('quote_time_log', {}).get('et_dates')} unique legs={cov.get('quote_time_log', {}).get('unique_legs')} "
        f"(NFL player-prop legs=0); scored KXNFLTOTAL ET dates={f3m.get('et_dates_scored')} (<15 gate); derived week-16 props settled rows={fp.get('settled_rows')} "
        f"in {fp.get('settled_games')} game(s); shadow_sim NFL rows={result.get('shadow_maker_sim', {}).get('shadow_nfl_rows')} "
        f"dates={result.get('shadow_maker_sim', {}).get('shadow_dates')} -> maker claim not eligible; F3 taker pass={g.get('f3_real_ask_taker_15_et_dates_pass')}.",
        f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator+blind_recompute={fr.get('blind_result')}; "
        f"zero `translated_main_fair` rows used, exact ceil taker fees, spread<=0.05, ET slate_date joins, Nov 28-29 excluded, zero live wiring.",
    ]
    summary = "\n".join(lines) + "\n"
    pat = re.compile(r"\n?## FBQ-523 verified summary \(2026-12-25\)\n(?:[1-5]\.[^\n]*\n){5}")
    txt = MASTER.read_text() if MASTER.exists() else ""
    cleaned = pat.sub("", txt)
    if marker not in cleaned:
        MASTER.write_text(cleaned.rstrip() + "\n" + summary, encoding="utf-8")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS marker already present; append skipped")


def main():
    result = main_compute()
    write_json(OUT_JSON, result)
    OUT_MD.write_text("\n".join(build_report(result)) + "\n", encoding="utf-8")
    vr = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--json"],
                        capture_output=True, text=True)
    info = {}
    try:
        out_txt = (vr.stdout or "")
        i0 = out_txt.find("{")
        if i0 >= 0:
            info = json.loads(out_txt[i0:])
    except Exception:
        info = {}
    log(f"verify_study_evidence rc={vr.returncode}")
    result["verify_study_evidence"] = {"rc": int(vr.returncode), "info": info,
                                       "stdout_tail": (vr.stdout or "")[-800:]}
    write_json(OUT_JSON, result)
    OUT_MD.write_text("\n".join(build_report(result)) + "\n", encoding="utf-8")
    vr2 = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--json"],
                         capture_output=True, text=True)
    verify_ok = bool(vr2.returncode == 0)
    log(f"verify_study_evidence final rc={vr2.returncode}")
    blind = result.get("frozen_evaluator_blind_recompute", {}).get("blind_result")
    if verify_ok and blind == "PROMOTE_OK":
        append_master(result)
    else:
        log(f"MASTER_FINDINGS append skipped (verify_ok={verify_ok}, blind={blind})")
    # disk hygiene: remove temp work dir and any leftover temp prediction dumps
    shutil.rmtree(WORK, ignore_errors=True)
    for pat in ["_fbq523_tmp*", "*fbq523*_preds.csv", "*fbq523*_predictions.csv"]:
        for p in HERE.glob(pat):
            try:
                p.unlink()
            except Exception:
                pass
    log(f"done verdict={result.get('verdict')}")
    return result


if __name__ == "__main__":
    main()
