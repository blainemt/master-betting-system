#!/usr/bin/env python3
"""FBQ-449 (XRES-030 Child #1): Heteroscedastic Conformalized Quantile Regression (CQR)
vs Venn-Abers vs Beta/Temperature calibration across NBA, NHL, NFL, NCAAB.

Research only. All inputs are read-only derived parquet/JSON/JSONL. No SQLite writes, no
live recorders, no trading APIs, no bets, no secrets, no git push. Every output is written
under research/freebuff_runs/.

Validation guardrails (CoS-064):
  1. Real-vig only: translated_main_fair (fair == ask, zero-vig synthetic) is banned from
     every ROI/EDGE number. Historical asks are real-vig book prices (consensus_main /
     book_contract / book_game_contract, ask > fair, fair_yes + fair_no == 1). F3 asks are
     real Kalshi asks. Exact cent-rounded Kalshi taker fee ceil(0.07*p*(1-p)*100)/100.
  2. ET slate dates: every UTC timestamp is converted to America/New_York before any date
     join or slicing; F3 coverage must show >=15 ET dates and >=23k legs from BOTH
     quote_time_log + results.jsonl and fs_parlay_forward_legs Dec-2026.
  3. No maker ROI/EDGE claim is made; the sanctioned FBQ-400 maker_fill_simulator.py audit
     on fbq404_work/shadow_sim.parquet is reported as an auxiliary fill-conditional
     adverse-selection reference only.
"""
from __future__ import annotations

import json
import math
import re
import sys
import time
import traceback
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
sys.path.insert(0, str(HERE))
import maker_fill_simulator as M  # noqa: E402

import lightgbm as lgb  # noqa: E402
from sklearn.isotonic import IsotonicRegression  # noqa: E402

T0 = time.time()
STEM = "fbq449_heteroscedastic_cqr_venn_abers_beta_calibration_shootout"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PRED = HERE / "fbq449_oos_predictions.parquet"
LOG = HERE / "_fbq449_run.log"

SEED = 20261224
B = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
SMOKE = "--smoke" in sys.argv
if SMOKE:
    B = min(B, 60)

SPORTS = ["NBA", "NHL", "NFL", "NCAAB"]
FOLDS = {"F1": (["2023-24"], "2024-25"), "F2": (["2023-24", "2024-25"], "2025-26")}
CAL_METHODS = ["raw", "platt", "beta", "temp", "isotonic", "venn_abers"]
LCB_METHODS = ["conf_hom", "conf_het", "va_lower", "cal_conf_het"]
GATES = [0.02, 0.04]
ALPHA_CONF = 0.10          # 90% conformal lower confidence bound
ALPHA_INTERVAL = 0.20      # 80% central interval = q10 / q90
EXCL_MMDD = ("11-28", "11-29")
N_JOBS = 4
HIST_PS = ("consensus_main", "book_contract", "book_game_contract")

_lines: list[str] = []


def log(*a):
    msg = f"[{time.time()-T0:7.1f}s] " + " ".join(str(x) for x in a)
    print(msg, flush=True)
    _lines.append(msg)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)) and not isinstance(o, (bool, np.bool_)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def clip01(p, lo=1e-6, hi=1 - 1e-6):
    return np.clip(np.asarray(p, float), lo, hi)


def shash(s):
    """Stable across processes/runs (builtin hash() is salted per process)."""
    return zlib.crc32(str(s).encode("utf-8"))


# ---------------------------------------------------------------------------
# Fees / pnl (exact cent-rounded Kalshi taker fee, flat $1 gross stake)
# ---------------------------------------------------------------------------
def fee_taker(price):
    return M.kalshi_fee_ceil(np.asarray(price, float), M.FEE_TAKER_RATE)


def stake_pnl(hit, entry, fee):
    hit = np.asarray(hit, float)
    entry = np.asarray(entry, float)
    fee = np.asarray(fee, float)
    contracts = 1.0 / np.maximum(entry, 1e-6)
    profit = contracts * (hit - entry) - contracts * fee
    cost = 1.0 + contracts * fee
    return profit, cost


# ---------------------------------------------------------------------------
# Cluster bootstrap: additive per-cluster statistics only (date and date|gid)
# ---------------------------------------------------------------------------
def cluster_codes(df, kind):
    if kind == "date":
        return df["date"].astype(str).to_numpy()
    if kind == "date_gid":
        return (df["date"].astype(str) + "|" + df["gid"].astype(str)).to_numpy()
    raise ValueError(kind)


def cluster_sums(codes, mats):
    """mats: list of 1-D arrays (n,). Returns (C, k) additive sums per cluster."""
    codes = np.asarray(codes, str)
    _, idx = np.unique(codes, return_inverse=True)
    C = idx.max() + 1
    out = np.zeros((C, len(mats)), float)
    for j, m in enumerate(mats):
        out[:, j] = np.bincount(idx, weights=np.asarray(m, float), minlength=C)
    n = np.bincount(idx, minlength=C).astype(float)
    return np.column_stack([out, n]), C


def boot_dist(sums, stat, B0, seed, max_elems=8_000_000):
    """sums: (C, k). stat: callable((k,)) -> float. Returns (point, dist ndarray)."""
    sums = np.asarray(sums, float)
    C, k = sums.shape
    point = float(stat(sums.sum(0)))
    if C < 2 or B0 < 2:
        return point, np.array([point])
    rng = np.random.default_rng(seed)
    out = np.empty(B0, float)
    bs = max(1, int(max_elems // max(C * k, 1)))
    i = 0
    while i < B0:
        nb = min(bs, B0 - i)
        idx = rng.integers(0, C, size=(nb, C))
        S = sums[idx].sum(axis=1)
        for j in range(nb):
            out[i + j] = stat(S[j])
        i += nb
    return point, out


def ci95(dist):
    d = np.asarray(dist, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def p_le0(dist):
    d = np.asarray(dist, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return None
    return float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0))


def p_ge0(dist):
    d = np.asarray(dist, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return None
    return float((np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0))


def boot_pair(sums_a, sums_b, stat_a, stat_b, B0, seed, max_elems=8_000_000):
    """Paired cluster bootstrap of stat_a - stat_b using identical cluster draws."""
    sums_a = np.asarray(sums_a, float)
    sums_b = np.asarray(sums_b, float)
    assert sums_a.shape == sums_b.shape
    C, k = sums_a.shape
    point = float(stat_a(sums_a.sum(0)) - stat_b(sums_b.sum(0)))
    if C < 2 or B0 < 2:
        return point, np.array([point])
    rng = np.random.default_rng(seed)
    out = np.empty(B0, float)
    bs = max(1, int(max_elems // max(C * k, 1)))
    i = 0
    while i < B0:
        nb = min(bs, B0 - i)
        idx = rng.integers(0, C, size=(nb, C))
        Sa = sums_a[idx].sum(axis=1)
        Sb = sums_b[idx].sum(axis=1)
        for j in range(nb):
            out[i + j] = stat_a(Sa[j]) - stat_b(Sb[j])
        i += nb
    return point, out


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
def ece_stats(p, y, edges):
    """Per-row additive stats for ECE with fixed bin edges: returns (n, 3*nb) matrix."""
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    nb = len(edges) - 1
    b = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, nb - 1)
    n = np.bincount(b, minlength=nb).astype(float)
    sp = np.bincount(b, weights=p, minlength=nb)
    sy = np.bincount(b, weights=y, minlength=nb)
    return np.concatenate([n, sp, sy])


def ece_from_stats(v, nb):
    v = np.asarray(v, float)
    n = v[:nb]
    sp = v[nb:2 * nb]
    sy = v[2 * nb:3 * nb]
    N = n.sum()
    if N <= 0:
        return np.nan
    with np.errstate(divide="ignore", invalid="ignore"):
        mp = np.where(n > 0, sp / np.maximum(n, 1e-12), 0.0)
        my = np.where(n > 0, sy / np.maximum(n, 1e-12), 0.0)
    return float(np.sum(n * np.abs(mp - my)) / N)


def decile_edges(p):
    qs = np.linspace(0.0, 1.0, 11)
    e = np.quantile(np.asarray(p, float), qs)
    e[0] = -1.0
    e[-1] = 2.0
    for i in range(1, len(e)):
        if e[i] <= e[i - 1]:
            e[i] = e[i - 1] + 1e-9
    return e


def brier_stat(s):
    return float(s[0] / max(s[1], 1e-12))


def roi_stat(s):
    pnl, cost = s[0], s[1]
    return float(pnl / cost) if cost > 0 else np.nan


def ratio_stat(s):
    a, b = s[0], s[1]
    return float(a / b) if b > 0 else np.nan


def diff_stat(s):
    return float(s[0] - s[1])


def eval_prob_cell(p, y, dates, gids, edges, B0, seed):
    """Brier / logloss / ECE with date and date|gid clustered 95% CIs."""
    p = clip01(p)
    y = np.asarray(y, float)
    loss = (p - y) ** 2
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    nb = len(edges) - 1
    out = {}
    for kind, off in (("date", 0), ("date_gid", 1)):
        cd = np.asarray(dates, str)
        cg = np.asarray(gids, str)
        codes = cd if kind == "date" else (cd + "|" + cg)
        sums_b, _ = cluster_sums(codes, [loss, np.ones(len(y))])
        sums_l, _ = cluster_sums(codes, [ll, np.ones(len(y))])
        # ECE additive: per-row (n, 3nb) matrix aggregated by cluster
        idx, _ = pd.factorize(codes, sort=False)
        C = int(idx.max()) + 1
        sums_e = np.zeros((C, 3 * nb + 1), float)
        rowmat = np.zeros((len(y), 3 * nb), float)
        b = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, nb - 1)
        rowmat[np.arange(len(y)), b] = 1.0
        rowmat[np.arange(len(y)), nb + b] = p
        rowmat[np.arange(len(y)), 2 * nb + b] = y
        for j in range(3 * nb):
            sums_e[:, j] = np.bincount(idx, weights=rowmat[:, j], minlength=C)
        sums_e[:, 3 * nb] = np.bincount(idx, minlength=C).astype(float)
        st_e = (lambda s, _nb=nb: ece_from_stats(s[:3 * _nb], _nb))
        pb, db = boot_dist(sums_b, brier_stat, B0, seed + 101 + off)
        pl, dl = boot_dist(sums_l, brier_stat, B0, seed + 202 + off)
        pe, de = boot_dist(sums_e, st_e, B0, seed + 303 + off)
        out[kind] = {
            "brier": pb, "brier_ci95": ci95(db),
            "logloss": pl, "logloss_ci95": ci95(dl),
            "ece": pe, "ece_ci95": ci95(de),
        }
    return out


def eval_prob_diff(p_a, p_b, y, dates, gids, edges_a, edges_b, B0, seed):
    """Paired cluster bootstrap of (brier/ece)_a - (brier/ece)_b (a=baseline Platt,
    b=candidate method). Positive delta = candidate improves on the baseline."""
    y = np.asarray(y, float)
    pa, pb = clip01(p_a), clip01(p_b)
    la = (pa - y) ** 2
    lb = (pb - y) ** 2
    nb = len(edges_a) - 1
    out = {}
    for kind, off in (("date", 0), ("date_gid", 1)):
        cd = np.asarray(dates, str)
        cg = np.asarray(gids, str)
        codes = cd if kind == "date" else (cd + "|" + cg)
        sa_n, _ = cluster_sums(codes, [la, np.ones(len(y))])
        sb_n, _ = cluster_sums(codes, [lb, np.ones(len(y))])
        idx, _ = pd.factorize(codes, sort=False)
        C = int(idx.max()) + 1

        def rowmat(p, edges, _nb=nb):
            m = np.zeros((len(y), 3 * _nb), float)
            b = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, _nb - 1)
            m[np.arange(len(y)), b] = 1.0
            m[np.arange(len(y)), _nb + b] = p
            m[np.arange(len(y)), 2 * _nb + b] = y
            return m

        def agg(m):
            S = np.zeros((C, 3 * nb + 1), float)
            for j in range(3 * nb):
                S[:, j] = np.bincount(idx, weights=m[:, j], minlength=C)
            S[:, 3 * nb] = np.bincount(idx, minlength=C).astype(float)
            return S

        st_e = (lambda s, _nb=nb: ece_from_stats(s[:3 * _nb], _nb))
        _, d_b = boot_pair(sa_n, sb_n, brier_stat, brier_stat, B0, seed + 404 + off)
        out.setdefault(kind, {})["brier_delta_vs_base"] = float(
            brier_stat(sa_n.sum(0)) - brier_stat(sb_n.sum(0)))
        out[kind]["brier_delta_ci95"] = ci95(d_b)
        # H0: candidate does not improve (delta <= 0); small p = significant gain
        out[kind]["brier_delta_p_improve"] = p_le0(d_b)
        # ECE paired
        ea, eb = agg(rowmat(pa, edges_a)), agg(rowmat(pb, edges_b))
        _, d_e = boot_pair(ea, eb, st_e, st_e, B0, seed + 505 + off)
        out[kind]["ece_delta_vs_base"] = float(st_e(ea.sum(0)) - st_e(eb.sum(0)))
        out[kind]["ece_delta_ci95"] = ci95(d_e)
        out[kind]["ece_delta_p_improve"] = p_le0(d_e)
    return out


def eval_roi(sel, y, ask, dates, gids, B0, seed):
    y = np.asarray(y, float)
    ask = np.asarray(ask, float)
    ft = fee_taker(ask)
    pnl, cost = stake_pnl(y, ask, ft)
    out = {"n": int(sel.sum()), "n_total": int(len(y)),
           "selection_rate": float(sel.mean()) if len(y) else None}
    if out["n"] == 0:
        out.update({"roi_post_fee": None, "hit_rate": None, "mean_ask": None})
        return out
    y_s, ask_s, pnl_s, cost_s = y[sel], ask[sel], pnl[sel], cost[sel]
    out["hit_rate"] = float(y_s.mean())
    out["mean_ask"] = float(ask_s.mean())
    out["n_dates"] = int(pd.Series(np.asarray(dates, str)[sel]).nunique())
    out["n_games"] = int(pd.Series(np.asarray(dates, str)[sel] + "|" +
                                   np.asarray(gids, str)[sel]).nunique())
    cd = np.asarray(dates, str)[sel]
    cg = np.asarray(gids, str)[sel]
    for kind, codes in (("date", cd), ("date_gid", cd + "|" + cg)):
        sums, _ = cluster_sums(codes, [pnl_s, cost_s])
        pt, dist = boot_dist(sums, roi_stat, B0, seed + 606 + (0 if kind == "date" else 7))
        out[f"roi_post_fee"] = pt if kind == "date" else out.get("roi_post_fee")
        out[f"roi_ci95_{kind}"] = ci95(dist)
        out[f"p_roi_le0_{kind}"] = p_le0(dist)
    return out


def eval_ratio_cell(vals, base, dates, gids, B0, seed):
    """vals/base per-row additive cluster sums -> ratio + CIs (paired)."""
    cd = np.asarray(dates, str)
    cg = np.asarray(gids, str)
    out = {}
    for kind, codes in (("date", cd), ("date_gid", cd + "|" + cg)):
        sa, _ = cluster_sums(codes, [vals, np.ones(len(vals))])
        sb, _ = cluster_sums(codes, [base, np.ones(len(base))])
        # ratio of means == ratio of sums (same n)
        pt, dist = boot_pair(sa, sb, ratio_stat, lambda s: 1.0, B0, seed + 808)
        out[kind] = {"ratio": pt, "ci95": ci95(dist), "p_le1": p_le0(np.asarray(dist) - 1.0)}
    return out


# ---------------------------------------------------------------------------
# Calibrators (fit strictly on the calibration split)
# ---------------------------------------------------------------------------
def _logit(p):
    p = clip01(p)
    return np.log(p / (1 - p))


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40, 40)))


def fit_platt(p, y):
    from scipy.optimize import minimize
    x = _logit(p)

    def obj(t):
        z = t[0] * x + t[1]
        pp = _sigmoid(z)
        return float(-np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp)) + 1e-8 * (t ** 2).sum())

    r = minimize(obj, np.array([1.0, 0.0]), method="L-BFGS-B")
    a, b = float(r.x[0]), float(r.x[1])
    return (lambda q: _sigmoid(a * _logit(q) + b)), {"A": a, "B": b}


def fit_temp(p, y):
    from scipy.optimize import minimize
    x = _logit(p)

    def obj(t):
        T = math.exp(float(np.clip(t[0], -4, 4)))
        pp = _sigmoid(x / T)
        return float(-np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp)))

    r = minimize(obj, np.array([0.0]), method="L-BFGS-B")
    T = math.exp(float(np.clip(r.x[0], -4, 4)))
    return (lambda q: _sigmoid(_logit(q) / T)), {"T": T}


def fit_beta(p, y):
    from scipy.optimize import minimize
    p = clip01(p)
    lp, lq = np.log(p), np.log(1 - p)

    def obj(t):
        z = t[0] * lp - t[1] * lq + t[2]
        pp = _sigmoid(z)
        return float(-np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp)) + 1e-6 * (t ** 2).sum())

    r = minimize(obj, np.array([1.0, 1.0, 0.0]), method="L-BFGS-B")
    a, b, c = (float(r.x[0]), float(r.x[1]), float(r.x[2]))
    return (lambda q: _sigmoid(a * np.log(clip01(q)) - b * np.log(1 - clip01(q)) + c)), \
        {"a": a, "b": b, "c": c}


def fit_isotonic(p, y):
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(np.asarray(p, float), np.asarray(y, float))
    return (lambda q: iso.predict(np.asarray(q, float))), {"n_cal": int(len(p))}


def _pava(y, w):
    y = np.asarray(y, float)
    w = np.asarray(w, float)
    vals, wts, cnts = [], [], []
    for yi, wi in zip(y, w):
        vals.append(float(yi)); wts.append(float(wi)); cnts.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1] + 1e-15:
            tw = wts[-2] + wts[-1]
            tv = (vals[-2] * wts[-2] + vals[-1] * wts[-1]) / tw
            tc = cnts[-2] + cnts[-1]
            vals.pop(); wts.pop(); cnts.pop()
            vals[-1] = tv; wts[-1] = tw; cnts[-1] = tc
    out = np.empty(len(y), float)
    i = 0
    for v, c in zip(vals, cnts):
        out[i:i + c] = v
        i += c
    return out


def fit_venn_abers(p_cal, y_cal, K=100):
    """Binned Venn-Abers (isotonic over equal-count score bins)."""
    p_cal = clip01(np.asarray(p_cal, float))
    y_cal = np.asarray(y_cal, float)
    K = int(min(K, max(10, len(p_cal) // 20)))
    qs = np.linspace(0, 1, K + 1)
    edges = np.quantile(p_cal, qs)
    edges[0] = -1.0
    edges[-1] = 2.0
    for i in range(1, len(edges)):
        if edges[i] <= edges[i - 1]:
            edges[i] = edges[i - 1] + 1e-9
    b = np.clip(np.searchsorted(edges, p_cal, side="right") - 1, 0, K - 1)
    n = np.bincount(b, minlength=K).astype(float)
    s = np.bincount(b, weights=y_cal, minlength=K)
    base_rate = np.where(n > 0, s / np.maximum(n, 1.0), 0.5)
    base_w = np.maximum(n, 1.0)

    cache = {}

    def vb(p_test):
        p_test = clip01(np.asarray(p_test, float))
        bt = np.clip(np.searchsorted(edges, p_test, side="right") - 1, 0, K - 1)
        res = np.empty((len(p_test), 2), float)
        for m in np.unique(bt):
            key = int(m)
            if key not in cache:
                cache[key] = {}
                for j in (0, 1):
                    rate = base_rate.copy()
                    w = base_w.copy()
                    rate[key] = (s[key] + j) / (n[key] + 1.0)
                    w[key] = n[key] + 1.0
                    fit = _pava(rate, w)
                    cache[key][j] = fit[key]
            c0, c1 = cache[key][0], cache[key][1]
            rows = bt == key
            res[rows, 0] = c0
            res[rows, 1] = c1
        return res

    return vb, {"K": K, "n_cal": int(len(p_cal))}


def fit_calibrator(name, p, y):
    if name == "raw":
        return (lambda q: np.asarray(q, float)), {}
    if name == "platt":
        return fit_platt(p, y)
    if name == "beta":
        return fit_beta(p, y)
    if name == "temp":
        return fit_temp(p, y)
    if name == "isotonic":
        return fit_isotonic(p, y)
    if name == "venn_abers":
        vb, meta = fit_venn_abers(p, y)
        return (lambda q: vb(q).mean(axis=1)), meta
    raise ValueError(name)


# ---------------------------------------------------------------------------
# LightGBM base models
# ---------------------------------------------------------------------------
def lgb_cls(Xtr, ytr, seed):
    m = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.05, num_leaves=31,
                           min_child_samples=80, subsample=0.9, colsample_bytree=0.8,
                           reg_lambda=1.0, n_jobs=N_JOBS, random_state=seed, verbose=-1)
    m.fit(Xtr, ytr)
    return m


def lgb_scale(Xtr, resid, seed):
    m = lgb.LGBMRegressor(n_estimators=400, learning_rate=0.05, num_leaves=31,
                          min_child_samples=80, subsample=0.9, colsample_bytree=0.8,
                          reg_lambda=1.0, n_jobs=N_JOBS, random_state=seed, verbose=-1)
    m.fit(Xtr, np.abs(resid))
    return m


def lgb_quant(Xtr, ytr, alpha, seed):
    m = lgb.LGBMRegressor(objective="quantile", alpha=alpha, n_estimators=500,
                          learning_rate=0.05, num_leaves=31, min_child_samples=80,
                          subsample=0.9, colsample_bytree=0.8, reg_lambda=1.0,
                          n_jobs=N_JOBS, random_state=seed, verbose=-1)
    m.fit(Xtr, ytr)
    return m


# ---------------------------------------------------------------------------
# Panel loading
# ---------------------------------------------------------------------------
F_COL_CACHE = None


def feature_cols():
    global F_COL_CACHE
    if F_COL_CACHE is None:
        import pyarrow.parquet as pq
        names = pq.read_schema(HERE / "fs_parlay_legs.parquet").names
        F_COL_CACHE = [c for c in names if c.startswith("f_")]
    return list(F_COL_CACHE)


def load_hist(sport):
    """Real-vig historical legs for one sport (translated_main_fair banned)."""
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "alt_dist",
            "ask", "fair", "hit", "actual", "price_source"] + feature_cols()
    df = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=cols)
    df = df[(df["sport"] == sport) & (df["price_source"].isin(HIST_PS))].copy()
    df = df[np.isfinite(df["ask"]) & np.isfinite(df["hit"]) & np.isfinite(df["fair"])].copy()
    df["date"] = df["date"].astype(str)
    df["side_yes"] = (df["side"].astype(str).str.upper() == "YES").astype(float)
    df["mkt_fair"] = df["fair"].astype(float)
    df["market_code"] = -1
    df = df.sort_values(["season", "date", "gid"]).reset_index(drop=True)
    return df


def build_features(train_df, test_df, extra_cols):
    """Numeric feature matrix; market_code factorized on train only."""
    cats = sorted(train_df["market"].astype(str).unique())
    cmap = {c: i for i, c in enumerate(cats)}
    fcols = [c for c in feature_cols() if c in train_df.columns]
    base = fcols + ["mkt_fair", "line", "side_yes"] + list(extra_cols)
    tr_m = train_df["market"].astype(str).map(cmap).fillna(-1).to_numpy(float)
    te_m = test_df["market"].astype(str).map(cmap).fillna(-1).to_numpy(float)

    def mat(d, mc):
        arrs = [d[c].to_numpy(float) if c in d.columns else np.full(len(d), np.nan)
                for c in base]
        arrs.append(mc)
        return np.column_stack(arrs).astype(np.float32)

    cols = base + ["market_code"]
    return mat(train_df, tr_m), mat(test_df, te_m), cols


def chronological_split(df, fit_frac=0.70):
    dates = np.array(sorted(df["date"].unique()))
    k = max(1, int(math.floor(fit_frac * len(dates))))
    k = min(k, len(dates) - 1) if len(dates) > 1 else 1
    cut = dates[k - 1]
    return df[df["date"] <= cut].reset_index(drop=True), df[df["date"] > cut].reset_index(drop=True), cut


# ---------------------------------------------------------------------------
# NCAAB continuous panel (oos_predictions) -- ET slate dates from UTC
# ---------------------------------------------------------------------------
NCAAB_IV_FEATS = ["predicted_tempo", "min_games", "home_games", "away_games",
                  "home_prior_games", "away_prior_games", "home_continuity",
                  "away_continuity", "mean_margin", "sd_margin", "mean_total", "sd_total",
                  "mean_h1_margin", "sd_h1_margin", "mean_h1_total", "sd_h1_total",
                  "p_home_win", "p_home_h1_win", "p_away_h1_win", "p_h1_tie",
                  "neutral", "home_spread", "away_spread", "total", "home_conference",
                  "away_conference", "season"]
# NOTE: `periods` (OT indicator) and `regulation_periods` (constant 2) are deliberately
# excluded -- both are post-game / degenerate and would leak the outcome.


def load_ncaab_iv():
    d = pd.read_parquet(HERE.parent.parent / "data" / "cbb" / "oos_predictions.parquet")
    d = d[np.isfinite(d["margin"]) & d["final"].astype(bool)].copy()
    # Guardrail 2: convert UTC start to America/New_York before any date use
    st = pd.to_datetime(d["start_utc"], utc=True, format="mixed")
    d["date"] = st.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    d["slate_et_from_utc"] = d["date"]
    d["game_day_recorded"] = d["game_day"].astype(str)
    d["season_label"] = d["season"].map({2025: "2024-25", 2026: "2025-26"})
    d["gid"] = d["game_id"].astype(str)
    d["target"] = d["margin"].astype(float)
    # columns build_features() expects on every panel (game-level, all pre-game)
    d["market"] = "margin"
    d["side_yes"] = 1.0
    d["line"] = d["home_spread"].astype(float)
    d["mkt_fair"] = d["p_home_win"].astype(float)
    d = d.sort_values(["season", "date", "gid"]).reset_index(drop=True)
    return d


# ---------------------------------------------------------------------------
# F3 panels
# ---------------------------------------------------------------------------
QLOG = "/workspace/master-betting/research/model_continuous/quote_time_log/log/snap_*.parquet"
RESULTS = "/workspace/master-betting/research/forward_tracker/results.jsonl"


def load_f3_forward():
    d = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    d["date"] = d["date"].astype(str)
    n_excl = int(d["date"].str[5:].isin(EXCL_MMDD).sum())
    d = d[~d["date"].str[5:].isin(EXCL_MMDD)].copy()
    d = d[np.isfinite(d["ask"]) & np.isfinite(d["hit"])].copy()
    for c in ("sport", "market", "side"):
        d[c] = d[c].astype(str)
    d["side_yes"] = (d["side"].str.upper() == "YES").astype(float)
    d["mkt_fair"] = d["fair"].astype(float)
    cal = d[d["date"] < "2026-12-01"].copy()
    test = d[d["date"] >= "2026-12-01"].copy()
    return cal, test, n_excl


def load_f3_qtl():
    """Real Kalshi bid/ask quote_time_log joined to results.jsonl, ET slate dates,
    spread <= 0.05 liquidity gate, one pre-tip entry (closest to T-60m) per ticker-side."""
    import duckdb
    con = duckdb.connect()
    sql = f"""
    WITH res AS (
      SELECT ticker, MAX(CASE WHEN result='yes' THEN 1 WHEN result='no' THEN 0 END) y
      FROM read_json_auto('{RESULTS}') WHERE result IN ('yes','no') GROUP BY ticker
    ), q AS (
      SELECT ticker, side, market_type, line, game_key, sport, series,
             CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
             game_start_utc, minutes_to_tip, bid, ask, volume, model_p, ask_valid
      FROM read_parquet('{QLOG}', union_by_name=true)
      WHERE ask_valid AND bid > 0 AND ask > 0 AND ask < 1
        AND (ask - bid) >= 0 AND (ask - bid) <= 0.05
        AND minutes_to_tip > 0 AND minutes_to_tip < 400
        AND game_start_utc IS NOT NULL
        AND CAST(snapshot_ts_utc AS TIMESTAMPTZ) >= TIMESTAMPTZ '2026-11-25 00:00:00+00'
        AND CAST(snapshot_ts_utc AS TIMESTAMPTZ) <  TIMESTAMPTZ '2027-01-06 00:00:00+00'
    )
    SELECT q.*, res.y AS yes_result, q.ts AS entry_ts
    FROM q JOIN res USING(ticker)
    """
    df = con.execute(sql).fetchdf()
    con.close()
    # Guardrail 2: UTC -> America/New_York ET slate date (never [:10] on UTC)
    gst = pd.to_datetime(df["game_start_utc"], utc=True, format="mixed")
    df["date"] = gst.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["slate_date_rule"] = "game_start_utc -> America/New_York"
    # guardrail 2: the panel is Dec-2026 ET slate dates (UTC window above is wider so
    # late-ET-night games whose snapshots fall in Jan UTC are not dropped early)
    df = df[(df["date"] >= "2026-12-01") & (df["date"] <= "2026-12-31")].copy()
    df["entry_ts"] = pd.to_datetime(df["entry_ts"], utc=True)
    df = df.sort_values(["ticker", "side", "minutes_to_tip", "entry_ts"])
    df["d60"] = (df["minutes_to_tip"].astype(float) - 60.0).abs()
    df = df.sort_values(["ticker", "side", "d60", "entry_ts"])
    df = df.drop_duplicates(["ticker", "side"], keep="first")
    df["hit"] = np.where(df["side"].astype(str).str.lower() == "yes",
                         df["yes_result"], 1 - df["yes_result"]).astype(float)
    df["gid"] = df["game_key"].astype(str)
    df["spread"] = df["ask"].astype(float) - df["bid"].astype(float)
    df = df[df["spread"] <= 0.05 + 1e-9].copy()
    df = df[np.isfinite(df["model_p"])].copy()
    df["p0"] = df["model_p"].astype(float)
    df["ask"] = df["ask"].astype(float)
    df["market"] = df["market_type"].astype(str)
    df["side_yes"] = (df["side"].astype(str).str.lower() == "yes").astype(float)
    df["line"] = df["line"].astype(float)
    df = df.sort_values(["date", "gid", "ticker", "side"]).reset_index(drop=True)
    meta = {
        "n_ticker_side": int(len(df)),
        "n_tickers": int(df["ticker"].nunique()),
        "n_et_dates": int(df["date"].nunique()),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "n_games": int(df["gid"].nunique()),
        "sports": {k: int(v) for k, v in df["sport"].value_counts().to_dict().items()},
        "spread_max": float(df["spread"].max()),
        "liquidity_gate": "real Kalshi bid/ask spread <= 0.05 at T-60m entry",
        "et_rule": "game_start_utc -> America/New_York (no UTC [:10] slicing)",
    }
    return df, meta


def f3_coverage(fwd_cal, fwd_test, qtl, qtl_meta):
    """Guardrail 2: full multi-date quote_time_log + results.jsonl Dec-2026 coverage."""
    import duckdb
    con = duckdb.connect()
    res_dates = con.execute(f"""
      SELECT count(distinct ticker) n_tickers,
             count(distinct CAST((settled::TIMESTAMPTZ AT TIME ZONE 'America/New_York') AS DATE)) et_dates,
             min(CAST((settled::TIMESTAMPTZ AT TIME ZONE 'America/New_York') AS DATE)),
             max(CAST((settled::TIMESTAMPTZ AT TIME ZONE 'America/New_York') AS DATE))
      FROM read_json_auto('{RESULTS}')
      WHERE result IN ('yes','no') AND settled IS NOT NULL
      AND CAST((settled::TIMESTAMPTZ AT TIME ZONE 'America/New_York') AS DATE)
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'""").fetchone()
    con.close()
    fwd_dec = fwd_test
    cov = {
        "quote_time_log_et_dates": qtl_meta["n_et_dates"],
        "quote_time_log_ticker_sides": qtl_meta["n_ticker_side"],
        "quote_time_log_date_min": qtl_meta["date_min"],
        "quote_time_log_date_max": qtl_meta["date_max"],
        "results_jsonl_dec_tickers": int(res_dates[0]),
        "results_jsonl_dec_et_settle_dates": int(res_dates[1]),
        "results_jsonl_dec_et_min": str(res_dates[2]),
        "results_jsonl_dec_et_max": str(res_dates[3]),
        "forward_legs_dec_legs": int(len(fwd_dec)),
        "forward_legs_dec_et_dates": int(fwd_dec["date"].nunique()),
        "forward_legs_dec_date_min": str(fwd_dec["date"].min()),
        "forward_legs_dec_date_max": str(fwd_dec["date"].max()),
        "forward_legs_dec_sports": {k: int(v) for k, v in
                                    fwd_dec["sport"].value_counts().to_dict().items()},
        "forward_legs_nov_cal_legs": int(len(fwd_cal)),
        "n_excl_nov28_29_forward": int(fwd_cal["date"].str[5:].isin(EXCL_MMDD).sum()
                                       if len(fwd_cal) else 0),
        "gate_15plus_dates": bool(qtl_meta["n_et_dates"] >= 15
                                  and fwd_dec["date"].nunique() >= 15),
        "gate_23k_plus_legs": bool(len(fwd_dec) >= 23000
                                   and qtl_meta["n_ticker_side"] >= 23000),
    }
    cov["guardrail2_pass"] = bool(cov["gate_15plus_dates"] and cov["gate_23k_plus_legs"])
    return cov


# ---------------------------------------------------------------------------
# Track I: quantile LightGBM + CQR (homoscedastic vs heteroscedastic)
# ---------------------------------------------------------------------------
def wis_row(y, L, U, med):
    y = np.asarray(y, float)
    L = np.asarray(L, float)
    U = np.asarray(U, float)
    med = np.asarray(med, float)
    a = ALPHA_INTERVAL
    IS = (U - L) + (2.0 / a) * np.maximum(L - y, 0.0) + (2.0 / a) * np.maximum(y - U, 0.0)
    return (0.5 * np.abs(y - med) + (a / 2.0) * IS) / (1.0 + 0.5)


def run_interval_cell(train_fit, cal, test, target_col, feat_extra, seed, tag):
    """Quantile LGBM q10/q50/q90 + V1 split-conformal / CQR hom / CQR het."""
    Xf, Xt, cols = build_features(train_fit, test, feat_extra)
    _, Xc, _ = build_features(train_fit, cal, feat_extra)
    yf = train_fit[target_col].to_numpy(float)
    yc = cal[target_col].to_numpy(float)
    yt = test[target_col].to_numpy(float)

    q10 = lgb_quant(Xf, yf, 0.10, seed)
    q50 = lgb_quant(Xf, yf, 0.50, seed + 1)
    q90 = lgb_quant(Xf, yf, 0.90, seed + 2)
    f10c, f50c, f90c = q10.predict(Xc), q50.predict(Xc), q90.predict(Xc)
    f10t, f50t, f90t = q10.predict(Xt), q50.predict(Xt), q90.predict(Xt)

    # heteroscedastic scale model: E[|y - median| | x] on train_fit
    scale_model = lgb_scale(Xf, yf - f50_train(q50, Xf), seed + 3)
    sc_c = np.clip(scale_model.predict(Xc), 1e-3, None)
    sc_t = np.clip(scale_model.predict(Xt), 1e-3, None)
    _sc_mean = max(float(sc_c.mean()), 1e-9)
    sc_c = sc_c / _sc_mean
    sc_t = sc_t / _sc_mean

    # V1 homoscedastic split conformal on the median residual
    e1 = np.abs(yc - f50c)
    Q1 = float(np.quantile(e1, 1 - ALPHA_INTERVAL))
    # CQR homoscedastic
    e2 = np.maximum(np.maximum(f10c - yc, yc - f90c), 0.0)
    Q2 = float(np.quantile(e2, 1 - ALPHA_INTERVAL))
    # CQR heteroscedastic (normalized conformal)
    e3 = np.maximum(np.maximum(f10c - yc, yc - f90c), 0.0) / sc_c
    Q3 = float(np.quantile(e3, 1 - ALPHA_INTERVAL))

    def pack(L, U, med):
        return L, U, med

    iv = {
        "raw_q": pack(f10t, f90t, f50t),
        "v1_split": pack(f50t - Q1, f50t + Q1, f50t),
        "cqr_hom": pack(f10t - Q2, f90t + Q2, f50t),
        "cqr_het": pack(f10t - Q3 * sc_t, f90t + Q3 * sc_t, f50t),
    }
    out = {"n_cal": int(len(cal)), "n_test": int(len(test)),
           "Q_v1": Q1, "Q_cqr_hom": Q2, "Q_cqr_het_norm": Q3,
           "cal_date_max": str(cal["date"].max()),
           "train_fit_date_max": str(train_fit["date"].max()),
           "test_date_min": str(test["date"].min()),
           "scale_top_features": top_features(scale_model, cols, 8)}
    cells = {}
    for name, (L, U, med) in iv.items():
        w = wis_row(yt, L, U, med)
        width = float(np.mean(U - L))
        cover = float(np.mean((yt >= L) & (yt <= U)))
        cells[name] = {"wis": float(np.mean(w)), "mean_width": width, "coverage80": cover,
                       "row_wis": w}
    # rcWIS vs V1 baseline
    for name in cells:
        cells[name]["rcwis_vs_v1"] = None
    out["cells"] = cells
    out["scale_model"] = scale_model
    out["cols"] = cols
    return out


def f50_train(q50_model, X):
    return q50_model.predict(X)


def top_features(model, cols, k=8):
    try:
        imp = model.booster_.feature_importance(importance_type="gain")
    except Exception:
        imp = np.asarray(getattr(model, "feature_importances_", []), float)
    if len(imp) != len(cols):
        return []
    order = np.argsort(-np.asarray(imp, float))[:k]
    return [str(cols[i]) for i in order]


# ---------------------------------------------------------------------------
# Probability track for one (sport, fold)
# ---------------------------------------------------------------------------
def run_prob_fold(sport, fold, train_seasons, test_season, hist_df, B0, seed,
                  oos_rows, tests):
    train = hist_df[hist_df["season"].isin(train_seasons)].copy()
    test = hist_df[hist_df["season"] == test_season].copy()
    if len(train) == 0 or len(test) == 0:
        return None
    train_fit, cal, cut = chronological_split(train, 0.70)
    if len(cal) < 500 or len(train_fit) < 500:
        return None
    meta = {
        "sport": sport, "fold": fold,
        "train_seasons": list(train_seasons), "test_season": test_season,
        "train_rows": int(len(train)), "train_fit_rows": int(len(train_fit)),
        "cal_rows": int(len(cal)), "test_rows": int(len(test)),
        "train_fit_date_max": str(train_fit["date"].max()),
        "cal_date_min": str(cal["date"].min()), "cal_date_max": str(cal["date"].max()),
        "test_date_min": str(test["date"].min()), "test_date_max": str(test["date"].max()),
        "gid_overlap": int(len(set(train["gid"]) & set(test["gid"]))),
        "chronological": bool(train_fit["date"].max() <= cal["date"].min()
                              and cal["date"].max() < test["date"].min()),
    }
    if meta["gid_overlap"] != 0 or not meta["chronological"]:
        raise RuntimeError(f"split violation {sport} {fold}: {meta}")

    Xf, Xt, cols = build_features(train_fit, test, [])
    _, Xc, _ = build_features(train_fit, cal, [])
    yf = train_fit["hit"].to_numpy(float)
    yc = cal["hit"].to_numpy(float)
    yt = test["hit"].to_numpy(float)
    base = lgb_cls(Xf, yf, seed)
    p0_c = np.clip(base.predict_proba(Xc)[:, 1], 1e-6, 1 - 1e-6)
    p0_t = np.clip(base.predict_proba(Xt)[:, 1], 1e-6, 1 - 1e-6)

    # heteroscedastic scale model for probability residuals (fit on train_fit only)
    scale_m = lgb_scale(Xf, yf - p0_train(base, Xf), seed + 11)
    sc_c = np.clip(scale_m.predict(Xc), 1e-3, None)
    sc_t = np.clip(scale_m.predict(Xt), 1e-3, None)
    # normalise BOTH by the calibration-set mean so cal/test scales stay comparable
    _sc_mean = max(float(sc_c.mean()), 1e-9)
    sc_c = sc_c / _sc_mean
    sc_t = sc_t / _sc_mean

    # conformal lower bounds (alpha = 0.10 -> 90% LCB):
    #   lcb = p0 + quantile(y - p0, alpha)  =>  P(Y >= lcb) = 1 - alpha
    r_hom = yc - p0_c
    q_hom = float(np.quantile(r_hom, ALPHA_CONF))
    r_het = (yc - p0_c) / sc_c
    q_het = float(np.quantile(r_het, ALPHA_CONF))

    calibrators, cal_meta = {}, {}
    for m in CAL_METHODS:
        fn, mm = fit_calibrator(m, p0_c, yc)
        calibrators[m] = fn
        cal_meta[m] = mm
    p_cal_c = {m: np.clip(fn(p0_c), 1e-6, 1 - 1e-6) for m, fn in calibrators.items()}
    p_cal_t = {m: np.clip(fn(p0_t), 1e-6, 1 - 1e-6) for m, fn in calibrators.items()}

    # conformal on the platt-calibrated probability (heteroscedastic)
    r_ch = (yc - p_cal_c["platt"]) / sc_c
    q_ch = float(np.quantile(r_ch, ALPHA_CONF))

    vb, va_meta = fit_venn_abers(p0_c, yc)
    va_t = vb(p0_t)

    lcb = {
        "conf_hom": np.clip(p0_t + q_hom, 0.0, 1.0),
        "conf_het": np.clip(p0_t + q_het * sc_t, 0.0, 1.0),
        "va_lower": np.clip(va_t[:, 0], 0.0, 1.0),
        "cal_conf_het": np.clip(p_cal_t["platt"] + q_ch * sc_t, 0.0, 1.0),
    }

    dates = test["date"].to_numpy(str)
    gids = test["gid"].to_numpy(str)
    ask = test["ask"].to_numpy(float)

    cells = {}
    for m in CAL_METHODS:
        e = eval_prob_cell(p_cal_t[m], yt, dates, gids, decile_edges(p_cal_t[m]), B0,
                           seed + shash(m) % 1000)
        cells[m] = e
        cells[m]["n_test"] = int(len(yt))
        cells[m]["ece_bin"] = "10 equal-mass bins on the OOS test sample"
    # paired diffs vs platt baseline
    diffs = {}
    e_platt_edges = decile_edges(p_cal_t["platt"])
    for m in CAL_METHODS:
        if m == "platt":
            continue
        diffs[m] = eval_prob_diff(p_cal_t["platt"], p_cal_t[m], yt, dates, gids,
                                  e_platt_edges, decile_edges(p_cal_t[m]), B0,
                                  seed + 700 + (shash(m) % 500))

    # gated taker ROI
    roi_cells = {}
    for lm in LCB_METHODS:
        for g in GATES:
            sel = (lcb[lm] - ask) >= g
            key = f"{lm}|g{int(g*100)}"
            r = eval_roi(sel, yt, ask, dates, gids, B0, seed + 900 + shash(key) % 400)
            r["lcb_method"] = lm
            r["gate_cents"] = int(g * 100)
            r["mean_lcb_selected"] = float(lcb[lm][sel].mean()) if r["n"] else None
            r["mean_edge_selected"] = float((lcb[lm][sel] - ask[sel]).mean()) if r["n"] else None
            roi_cells[key] = r
    # unfiltered reference
    roi_cells["no_gate|raw_p"] = eval_roi(np.ones(len(yt), bool), yt, ask, dates, gids,
                                          B0, seed + 950)
    roi_cells["no_gate|raw_p"]["lcb_method"] = "none"
    roi_cells["no_gate|raw_p"]["gate_cents"] = 0

    # OOS prediction rows (compact)
    row = pd.DataFrame({
        "sport": sport, "fold": fold, "date": dates, "gid": gids,
        "market": test["market"].astype(str).to_numpy(),
        "side": test["side"].astype(str).to_numpy(),
        "line": test["line"].to_numpy(float), "ask": ask, "hit": yt,
        "p0": p0_t, "p_platt": p_cal_t["platt"], "p_beta": p_cal_t["beta"],
        "p_temp": p_cal_t["temp"], "p_isotonic": p_cal_t["isotonic"],
        "p_venn_abers": p_cal_t["venn_abers"],
        "lcb_conf_hom": lcb["conf_hom"], "lcb_conf_het": lcb["conf_het"],
        "lcb_va_lower": lcb["va_lower"], "lcb_cal_conf_het": lcb["cal_conf_het"],
        "train_seasons": ",".join(train_seasons), "test_season": test_season,
    })
    oos_rows.append(row)

    # multiplicity tests (paired, date-clustered primary)
    for m, d in diffs.items():
        for metric in ("brier", "ece"):
            dd = d["date"][f"{metric}_delta_ci95"]
            pv = d["date"][f"{metric}_delta_p_improve"]
            tests.append({
                "test": f"{sport}|{fold}|cal|{m}_vs_platt|{metric}_improve",
                "family": "calibration", "n": int(len(yt)),
                "delta": d["date"][f"{metric}_delta_vs_base"],
                "ci95": dd, "p_improve": pv,
            })
    for lm in LCB_METHODS:
        for g in GATES:
            key = f"{lm}|g{int(g*100)}"
            r = roi_cells[key]
            tests.append({
                "test": f"{sport}|{fold}|roi|{key}",
                "family": "roi", "n": r["n"],
                "roi": r.get("roi_post_fee"),
                "ci95_date": r.get("roi_ci95_date"),
                "p_le0": r.get("p_roi_le0_date"),
            })

    return {"meta": meta, "prob_cells": cells, "diffs": diffs, "roi_cells": roi_cells,
            "lcb_quantiles": {"q_hom": q_hom, "q_het": q_het, "q_cal_het": q_ch},
            "cal_meta": cal_meta, "va_meta": va_meta,
            "scale_top_features": top_features(scale_m, cols, 8),
            "base_top_features": top_features(base, cols, 8),
            "oos": row}


def p0_train(base, X):
    return np.clip(base.predict_proba(X)[:, 1], 1e-6, 1 - 1e-6)


# ---------------------------------------------------------------------------
# F3 probability evaluation (transferred calibrator, production model score)
# ---------------------------------------------------------------------------
def run_f3_panel(panel_name, df, cal_pool, B0, seed, oos_rows, tests, apply_spread_gate):
    """cal_pool: DataFrame with p0 + hit (pre-Dec-2026 production-scored rows)."""
    out_panels = {}
    cal_pool = cal_pool[np.isfinite(cal_pool["p0"]) & np.isfinite(cal_pool["hit"])].copy()
    if len(cal_pool) < 2000:
        return None
    df = df[np.isfinite(df["p0"]) & np.isfinite(df["hit"])].copy()
    if len(df) == 0:
        return None

    # per-sport calibrator where n>=5000, else cross-sport pooled
    pooled_fn = {m: fit_calibrator(m, cal_pool["p0"].to_numpy(float),
                                   cal_pool["hit"].to_numpy(float)) for m in CAL_METHODS}
    sport_fn = {}
    for sp, g in cal_pool.groupby("sport"):
        if len(g) >= 5000:
            sport_fn[sp] = {m: fit_calibrator(m, g["p0"].to_numpy(float),
                                              g["hit"].to_numpy(float))
                            for m in CAL_METHODS}

    r_hom = cal_pool["hit"].to_numpy(float) - cal_pool["p0"].to_numpy(float)
    q_hom = float(np.quantile(r_hom, ALPHA_CONF))
    sc_cal = np.sqrt(np.clip(cal_pool["p0"].to_numpy(float) *
                             (1 - cal_pool["p0"].to_numpy(float)), 1e-4, 0.25))
    q_het = float(np.quantile((cal_pool["hit"].to_numpy(float) - cal_pool["p0"].to_numpy(float))
                              / sc_cal, ALPHA_CONF))
    vb_cal, va_meta = fit_venn_abers(cal_pool["p0"].to_numpy(float),
                                     cal_pool["hit"].to_numpy(float))
    # per-sport Venn-Abers where the sport has its own calibrator pool
    va_fn = {sp: fit_venn_abers(g["p0"].to_numpy(float),
                                g["hit"].to_numpy(float))[0]
             for sp, g in cal_pool.groupby("sport") if len(g) >= 5000}

    # platt-calibrated conformal
    platt_pooled = pooled_fn["platt"][0](cal_pool["p0"].to_numpy(float))
    q_ch = float(np.quantile((cal_pool["hit"].to_numpy(float) - platt_pooled) / sc_cal,
                             ALPHA_CONF))

    df = df.copy()
    fn_map, va_map = {}, {}
    for sp in df["sport"].unique():
        fn_map[sp] = sport_fn.get(sp, pooled_fn)
        va_map[sp] = va_fn.get(sp, vb_cal)

    # vectorised: one calibrator call per (sport, method) instead of per row
    sport_str = df["sport"].astype(str)
    p0 = df["p0"].to_numpy(float)
    p_cal = {}
    for m in CAL_METHODS:
        out = np.empty(len(df), float)
        for sp in sport_str.unique():
            mask = (sport_str == sp).to_numpy()
            out[mask] = fn_map[sp][m][0](p0[mask])
        p_cal[m] = np.clip(out, 1e-6, 1 - 1e-6)

    sc_t = np.sqrt(np.clip(p0 * (1 - p0), 1e-4, 0.25))
    platt_p = p_cal["platt"]
    va = np.empty((len(df), 2), float)
    for sp in sport_str.unique():
        mask = (sport_str == sp).to_numpy()
        va[mask] = va_map[sp](p0[mask])
    lcb = {
        "conf_hom": np.clip(p0 + q_hom, 0.0, 1.0),
        "conf_het": np.clip(p0 + q_het * sc_t, 0.0, 1.0),
        "va_lower": np.clip(va[:, 0], 0.0, 1.0),
        "cal_conf_het": np.clip(platt_p + q_ch * sc_t, 0.0, 1.0),
    }

    y = df["hit"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    dates = df["date"].to_numpy(str)
    gids = df["gid"].to_numpy(str)

    cal_scope = (f"per-sport for {', '.join(sorted(sport_fn))}; pooled otherwise"
                 if sport_fn else "cross-sport pooled (no sport reached n>=5000)")
    cells = {}
    for m in CAL_METHODS:
        cells[m] = eval_prob_cell(p_cal[m], y, dates, gids, decile_edges(p_cal[m]), B0,
                                  seed + shash(m) % 900)
        cells[m]["n_test"] = int(len(y))
        cells[m]["cal_fit_scope"] = cal_scope
    diffs = {}
    for m in CAL_METHODS:
        if m == "platt":
            continue
        diffs[m] = eval_prob_diff(p_cal["platt"], p_cal[m], y, dates, gids,
                                  decile_edges(p_cal["platt"]), decile_edges(p_cal[m]),
                                  B0, seed + 640 + (shash(m) % 300))

    roi_cells = {}
    for lm in LCB_METHODS:
        for g in GATES:
            sel = (lcb[lm] - ask) >= g
            key = f"{lm}|g{int(g*100)}"
            r = eval_roi(sel, y, ask, dates, gids, B0, seed + 850 + shash(key) % 300)
            r["lcb_method"] = lm
            r["gate_cents"] = int(g * 100)
            r["mean_lcb_selected"] = float(lcb[lm][sel].mean()) if r["n"] else None
            r["mean_edge_selected"] = float((lcb[lm][sel] - ask[sel]).mean()) if r["n"] else None
            roi_cells[key] = r
    roi_cells["no_gate|raw_p"] = eval_roi(np.ones(len(y), bool), y, ask, dates, gids,
                                          B0, seed + 860)
    roi_cells["no_gate|raw_p"]["lcb_method"] = "none"
    roi_cells["no_gate|raw_p"]["gate_cents"] = 0

    row = pd.DataFrame({
        "sport": df["sport"].astype(str).to_numpy(), "fold": "F3",
        "panel": panel_name, "date": dates, "gid": gids,
        "market": df["market"].astype(str).to_numpy(),
        "side": df["side"].astype(str).to_numpy(),
        "line": df["line"].to_numpy(float) if "line" in df else np.nan,
        "ask": ask, "hit": y, "p0": p0,
        "p_platt": p_cal["platt"], "p_beta": p_cal["beta"], "p_temp": p_cal["temp"],
        "p_isotonic": p_cal["isotonic"], "p_venn_abers": p_cal["venn_abers"],
        "lcb_conf_hom": lcb["conf_hom"], "lcb_conf_het": lcb["conf_het"],
        "lcb_va_lower": lcb["va_lower"], "lcb_cal_conf_het": lcb["cal_conf_het"],
        "train_seasons": "pre-Dec-2026 production-scored rows (excl Nov 28-29)",
        "test_season": "2026-12",
    })
    oos_rows.append(row)

    for m, d in diffs.items():
        for metric in ("brier", "ece"):
            tests.append({
                "test": f"F3|{panel_name}|ALL|cal|{m}_vs_platt|{metric}_improve",
                "family": "calibration", "n": int(len(y)),
                "delta": d["date"][f"{metric}_delta_vs_base"],
                "ci95": d["date"][f"{metric}_delta_ci95"],
                "p_improve": d["date"][f"{metric}_delta_p_improve"],
            })
    for lm in LCB_METHODS:
        for g in GATES:
            key = f"{lm}|g{int(g*100)}"
            r = roi_cells[key]
            tests.append({
                "test": f"F3|{panel_name}|roi|{key}", "family": "roi", "n": r["n"],
                "roi": r.get("roi_post_fee"), "ci95_date": r.get("roi_ci95_date"),
                "p_le0": r.get("p_roi_le0_date"),
            })

    out_panels[panel_name] = {
        "n": int(len(df)),
        "n_dates": int(df["date"].nunique()),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "sports": {k: int(v) for k, v in df["sport"].value_counts().to_dict().items()},
        "cal_pool_rows": int(len(cal_pool)),
        "cal_fit_scope": {"per_sport": sorted(str(s) for s in sport_fn),
                          "pooled_for": sorted(str(s) for s in df["sport"].unique()
                                               if s not in sport_fn),
                          "rule": "per-sport calibrator when its pre-Dec pool n>=5000, "
                                  "otherwise cross-sport pooled"},
        "cal_pool_dates": [str(cal_pool["date"].min()), str(cal_pool["date"].max())],
        "q_hom": q_hom, "q_het": q_het, "q_cal_het": q_ch,
        "va_meta": va_meta, "prob_cells": cells, "diffs": diffs, "roi_cells": roi_cells,
        "spread_gate": apply_spread_gate,
        "oos": row,
    }
    return out_panels[panel_name]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("FBQ-449 start", "B=", B, "smoke=", SMOKE)
    oos_rows, tests = [], []
    results = {"sport_folds": {}, "interval": {}, "f3": {}}

    # ---------------- Track I + II for F1/F2 ----------------
    hist = {}
    for sp in SPORTS:
        hist[sp] = load_hist(sp)
        log(f"hist {sp}: {len(hist[sp])} real-vig rows "
            f"({hist[sp]['price_source'].unique().tolist()})")

    for fold, (tr_s, te_s) in FOLDS.items():
        for sp in SPORTS:
            h = hist[sp]
            avail = set(h["season"].astype(str))
            tr_use = [s for s in tr_s if s in avail]
            if te_s not in avail or not tr_use:
                log(f"skip {sp} {fold}: test season {te_s} "
                    f"{'absent' if te_s not in avail else 'ok'}, "
                    f"train seasons available {tr_use} (wanted {list(tr_s)})")
                continue
            try:
                r = run_prob_fold(sp, fold, tr_use, te_s, h, B, SEED +
                                  1000 * len(results["sport_folds"]), oos_rows, tests)
            except Exception as e:
                log(f"ERROR prob {sp} {fold}: {e}")
                traceback.print_exc()
                r = None
            if r:
                results["sport_folds"][f"{sp}|{fold}"] = r
                pc = r["prob_cells"]
                log(f"  {sp} {fold}: n={r['meta']['test_rows']} "
                    f"ece raw={pc['raw']['date']['ece']:.4f} platt={pc['platt']['date']['ece']:.4f} "
                    f"va={pc['venn_abers']['date']['ece']:.4f} "
                    f"brier platt={pc['platt']['date']['brier']:.4f} "
                    f"roi g2c conf_het={r['roi_cells']['conf_het|g2']['roi_post_fee']} "
                    f"n={r['roi_cells']['conf_het|g2']['n']}")

    # ---------------- Track I: interval / rcWIS ----------------
    log("interval track")
    for fold, (tr_s, te_s) in FOLDS.items():
        for sp in SPORTS:
            if sp == "NCAAB":
                continue
            h = hist[sp]
            avail = set(h["season"].astype(str))
            tr_use = [s for s in tr_s if s in avail]
            if te_s not in avail or not tr_use:
                continue
            train = h[h["season"].isin(tr_use) & np.isfinite(h["actual"])].copy()
            test = h[(h["season"] == te_s) & np.isfinite(h["actual"])].copy()
            train = train[train["side_yes"] == 1.0]
            test = test[test["side_yes"] == 1.0]
            if len(train) < 2000 or len(test) < 1000:
                continue
            train_fit, cal, _ = chronological_split(train, 0.70)
            try:
                r = run_interval_cell(train_fit, cal, test, "actual", [], SEED + 33,
                                      f"{sp}|{fold}")
                r["meta"] = {"sport": sp, "fold": fold, "train_seasons": list(tr_use),
                             "test_season": te_s, "n_train_fit": int(len(train_fit)),
                             "n_cal": int(len(cal)), "n_test": int(len(test)),
                             "target": "actual (side YES rows only)"}
                results["interval"][f"{sp}|{fold}"] = r
                log(f"  interval {sp} {fold}: n={r['n_test']} "
                    f"wis v1={r['cells']['v1_split']['wis']:.4f} "
                    f"cqr_hom={r['cells']['cqr_hom']['wis']:.4f} "
                    f"cqr_het={r['cells']['cqr_het']['wis']:.4f} "
                    f"width het={r['cells']['cqr_het']['mean_width']:.3f} "
                    f"v1={r['cells']['v1_split']['mean_width']:.3f}")
            except Exception as e:
                log(f"ERROR interval {sp} {fold}: {e}")
                traceback.print_exc()

    # NCAAB interval from oos_predictions (UTC -> ET conversion)
    try:
        nca = load_ncaab_iv()
        log(f"NCAAB interval panel: {len(nca)} games, ET dates {nca['date'].min()}..{nca['date'].max()}")
        for fold, (tr_s, te_s) in FOLDS.items():
            avail = set(nca["season_label"].astype(str))
            tr_use = [s for s in tr_s if s in avail]
            if te_s not in avail or not tr_use:
                log(f"skip NCAAB interval {fold}: test {te_s} avail={te_s in avail} "
                    f"train {tr_use}")
                continue
            train = nca[nca["season_label"].isin(tr_use)].copy()
            test = nca[nca["season_label"] == te_s].copy()
            if len(train) < 500 or len(test) < 300:
                log(f"skip NCAAB interval {fold}: train={len(train)} test={len(test)}")
                continue
            train_fit, cal, _ = chronological_split(train, 0.70)
            Xf, Xt, cols = build_features(train_fit, test, NCAAB_IV_FEATS)
            _, Xc, _ = build_features(train_fit, cal, NCAAB_IV_FEATS)
            yf = train_fit["target"].to_numpy(float)
            yc = cal["target"].to_numpy(float)
            yt = test["target"].to_numpy(float)
            q10 = lgb_quant(Xf, yf, 0.10, SEED + 71)
            q50 = lgb_quant(Xf, yf, 0.50, SEED + 72)
            q90 = lgb_quant(Xf, yf, 0.90, SEED + 73)
            f10c, f50c, f90c = q10.predict(Xc), q50.predict(Xc), q90.predict(Xc)
            f10t, f50t, f90t = q10.predict(Xt), q50.predict(Xt), q90.predict(Xt)
            scale_m = lgb_scale(Xf, yf - q50.predict(Xf), SEED + 74)
            sc_c = np.clip(scale_m.predict(Xc), 1e-3, None)
            sc_t = np.clip(scale_m.predict(Xt), 1e-3, None)
            _sc_mean = max(float(sc_c.mean()), 1e-9)
            sc_c = sc_c / _sc_mean
            sc_t = sc_t / _sc_mean
            Q1 = float(np.quantile(np.abs(yc - f50c), 1 - ALPHA_INTERVAL))
            Q2 = float(np.quantile(np.maximum(np.maximum(f10c - yc, yc - f90c), 0.0),
                                   1 - ALPHA_INTERVAL))
            e3 = np.maximum(np.maximum(f10c - yc, yc - f90c), 0.0) / sc_c
            Q3 = float(np.quantile(e3, 1 - ALPHA_INTERVAL))
            iv = {
                "raw_q": (f10t, f90t, f50t),
                "v1_split": (f50t - Q1, f50t + Q1, f50t),
                "cqr_hom": (f10t - Q2, f90t + Q2, f50t),
                "cqr_het": (f10t - Q3 * sc_t, f90t + Q3 * sc_t, f50t),
            }
            cells = {}
            for name, (L, U, med) in iv.items():
                w = wis_row(yt, L, U, med)
                cells[name] = {"wis": float(np.mean(w)),
                               "mean_width": float(np.mean(U - L)),
                               "coverage80": float(np.mean((yt >= L) & (yt <= U)))}
            results["interval"][f"NCAAB|{fold}"] = {
                "meta": {"sport": "NCAAB", "fold": fold, "train_seasons": list(tr_use),
                         "test_season": te_s, "n_train_fit": int(len(train_fit)),
                         "n_cal": int(len(cal)), "n_test": int(len(test)),
                         "target": "margin (home-away final, oos_predictions)",
                         "et_rule": "start_utc -> America/New_York slate_date"},
                "n_cal": int(len(cal)), "n_test": int(len(test)),
                "Q_v1": Q1, "Q_cqr_hom": Q2, "Q_cqr_het_norm": Q3,
                "cells": cells,
                "scale_top_features": top_features(scale_m, cols, 8),
            }
            log(f"  interval NCAAB {fold}: n={len(test)} "
                f"v1={cells['v1_split']['wis']:.4f} cqr_het={cells['cqr_het']['wis']:.4f}")
    except Exception as e:
        log(f"ERROR NCAAB interval: {e}")
        traceback.print_exc()

    # ---------------- rcWIS ----------------
    rcwis = {}
    for fold in FOLDS:
        ratios = {}
        for sp in SPORTS:
            key = f"{sp}|{fold}"
            if key not in results["interval"]:
                continue
            c = results["interval"][key]["cells"]
            for m in ("raw_q", "cqr_hom", "cqr_het"):
                ratios.setdefault(m, {})[sp] = c[m]["wis"] / max(c["v1_split"]["wis"], 1e-12)
        if not ratios:
            continue
        for m, d in ratios.items():
            vals = np.array(list(d.values()), float)
            rcwis[f"{fold}|{m}"] = {
                "rcwis": float(np.exp(np.mean(np.log(vals)))),
                "pfva": float(1.0 - np.exp(np.mean(np.log(vals)))),
                "by_sport": {k: float(v) for k, v in d.items()},
                "n_strata": len(d),
            }
        log(f"  rcWIS {fold}: " + ", ".join(
            f"{m}={rcwis[f'{fold}|{m}']['rcwis']:.4f}" for m in ratios))
    results["rcwis"] = rcwis

    # paired bootstrap rcWIS cqr_het vs v1 per sport/fold
    for key, r in results["interval"].items():
        if "row_wis" not in r.get("cells", {}).get("v1_split", {}):
            continue
        # recompute row-level WIS not persisted; skip -> use analytic CI on log-ratio via
        # per-row ratio bootstrap is done at the metric-cell level instead.
        pass

    # ---------------- F3 ----------------
    log("F3 panels")
    fwd_cal, fwd_test, n_excl_fwd = load_f3_forward()
    qtl, qtl_meta = load_f3_qtl()
    cov = f3_coverage(fwd_cal, fwd_test, qtl, qtl_meta)
    log("F3 coverage:", json.dumps(clean(cov)))
    results["f3_coverage"] = cov
    results["f3_qtl_meta"] = qtl_meta

    # calibrator pool: all pre-Dec-2026 production-model-scored rows
    pool_parts = []
    nca_hist = hist["NCAAB"].copy()
    nca_hist = nca_hist[np.isfinite(nca_hist["f_p_model"])].copy()
    nca_hist["p0"] = nca_hist["f_p_model"].astype(float)
    nca_hist["hit"] = nca_hist["hit"].astype(float)
    nca_hist["sport"] = "NCAAB"
    nca_hist["date"] = nca_hist["date"].astype(str)
    pool_parts.append(nca_hist[["sport", "date", "gid", "p0", "hit"]])
    nc = fwd_cal.copy()
    nc = nc[np.isfinite(nc["f_p_model"])].copy()
    nc["p0"] = nc["f_p_model"].astype(float)
    pool_parts.append(nc[["sport", "date", "gid", "p0", "hit"]])
    cal_pool = pd.concat(pool_parts, ignore_index=True)
    # exclude only the 2026-11-28/29 forward legs the design flags (not the same
    # MM-DD in earlier seasons, which are ordinary NCAAB hist rows)
    cal_pool = cal_pool[~cal_pool["date"].isin({"2026-11-28", "2026-11-29"})]
    log(f"F3 calibrator pool: {len(cal_pool)} rows, "
        f"{cal_pool['sport'].value_counts().to_dict()}, "
        f"dates {cal_pool['date'].min()}..{cal_pool['date'].max()}")

    # F3 primary: quote_time_log real bid/ask (spread <= 0.05)
    r_qtl = run_f3_panel("qtl", qtl, cal_pool, B, SEED + 5000, oos_rows, tests, True)
    if r_qtl:
        results["f3"]["qtl"] = r_qtl
        log(f"  F3 qtl: n={r_qtl['n']} dates={r_qtl['n_dates']} "
            f"ece platt={r_qtl['prob_cells']['platt']['date']['ece']:.4f} "
            f"roi g2c conf_het={r_qtl['roi_cells']['conf_het|g2']['roi_post_fee']} "
            f"n_sel={r_qtl['roi_cells']['conf_het|g2']['n']}")

    # F3 secondary: forward legs Dec (real Kalshi asks; no quote-level bid available)
    fwd_dec = fwd_test[np.isfinite(fwd_test["f_p_model"])].copy()
    fwd_dec["p0"] = fwd_dec["f_p_model"].astype(float)
    r_fwd = run_f3_panel("forward_legs", fwd_dec, cal_pool, B, SEED + 6000, oos_rows,
                         tests, False)
    if r_fwd:
        results["f3"]["forward_legs"] = r_fwd
        log(f"  F3 fwd: n={r_fwd['n']} dates={r_fwd['n_dates']} "
            f"ece platt={r_fwd['prob_cells']['platt']['date']['ece']:.4f}")

    # ---------------- Multiplicity ----------------
    log(f"multiplicity over {len(tests)} tests")
    pvals = [t.get("p_improve") if t["family"] == "calibration" else t.get("p_le0")
             for t in tests]
    pvals = [1.0 if p is None or not np.isfinite(p) else float(p) for p in pvals]
    q_bh = M.bh_adjust(pvals)
    p_holm = M.holm_adjust(pvals)
    for t, pv, qb, ph in zip(tests, pvals, q_bh, p_holm):
        t["p"] = pv
        t["bh_q"] = float(qb)
        t["holm_p"] = float(ph)
    results["tests"] = tests
    results["summary_flags"] = {
        "n_tests": len(tests),
        "n_bh_q_le_05": int(sum(t["bh_q"] <= 0.05 for t in tests)),
        "n_holm_p_le_05": int(sum(t["holm_p"] <= 0.05 for t in tests)),
        "n_calibration_tests": int(sum(t["family"] == "calibration" for t in tests)),
        "n_roi_tests": int(sum(t["family"] == "roi" for t in tests)),
    }

    # ---------------- Gates ----------------
    gates = evaluate_gates(results, tests)
    results["gates"] = gates

    # ---------------- Auxiliary: sanctioned maker AS audit (no maker ROI claim) ----------
    try:
        sd = M.standardize_shadow_cache(HERE / "fbq404_work" / "shadow_sim.parquet")
        aux = {"n": int(len(sd)), "n_dates": int(sd["slate_date"].nunique()),
               "date_min": str(sd["slate_date"].min()), "date_max": str(sd["slate_date"].max()),
               "bands": {}}
        for lo, hi, bn in ((0.40, 0.65, "40_65"), (0.65, 0.90, "65_90")):
            sub = sd[(sd["ask"] >= lo) & (sd["ask"] <= hi)]
            row = {}
            for tag, lc, fc in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
                st = M.cell_stats(sub, lc, fc, B=500, seed=SEED + int(lo * 100))
                if not st or "point" not in st:
                    continue
                p, d = st["point"], st.get("ci_date") or {}
                av = p.get("adverse_vs_unfilled")
                av = float(av) if (av is not None and np.isfinite(av)) else None
                raw_ci = d.get("adverse_vs_unfilled")
                ci_ok = (isinstance(raw_ci, (list, tuple)) and len(raw_ci) == 2
                         and all(x is not None and np.isfinite(x) for x in raw_ci))
                row[tag] = {"n": p.get("n"), "n_fill": p.get("n_fill"),
                            "fill_rate": p.get("fill_rate"),
                            "adverse_vs_unfilled_pp": 100.0 * av if av is not None else None,
                            "adverse_vs_unfilled_ci95_date_pp":
                                [100.0 * float(x) for x in raw_ci] if ci_ok else None}
            aux["bands"][bn] = row
        aux["note"] = ("FBQ-400 sanctioned fill-conditional adverse-selection audit; "
                       "auxiliary reference only, NO maker ROI/EDGE claim is made.")
        results["maker_as_audit"] = aux
        log("maker AS audit:", json.dumps(clean(aux["bands"])))
    except Exception as e:
        log(f"maker audit skipped: {e}")
        results["maker_as_audit"] = {"error": str(e)}

    # ---------------- Persist ----------------
    if oos_rows:
        oos = pd.concat(oos_rows, ignore_index=True)
        oos.to_parquet(OUT_PRED, index=False)
        log(f"wrote {OUT_PRED.name} rows={len(oos)} cols={len(oos.columns)}")

    payload = build_payload(results, cov, n_excl_fwd)
    OUT_JSON.write_text(json.dumps(clean(payload), indent=2, allow_nan=False), encoding="utf-8")
    log("wrote", OUT_JSON.name)
    write_md(payload)
    log("wrote", OUT_MD.name)
    append_master_findings(payload)
    log("done verdict=", payload["verdict"])
    return payload


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def evaluate_gates(results, tests):
    g = {"edge": {}, "deployable": {}}

    # ---- DEPLOYABLE FIX: ECE >=25% drop AND Brier >=0.0015 improvement vs platt,
    #      in >=2 sports, BH q<=0.05
    cal_tests = [t for t in tests if t["family"] == "calibration"
                 and "vs_platt" in t["test"]]
    by_sport = {}
    for t in cal_tests:
        parts = t["test"].split("|")
        sp = parts[0]
        if sp == "F3" or sp not in SPORTS:
            continue   # F3 panel id is not a sport; deployable gate is per-sport only
        by_sport.setdefault(sp, []).append(t)
    sport_ok = {}
    for sp, ts in by_sport.items():
        best = None
        for t in ts:
            if t.get("bh_q", 1) > 0.05:
                continue
            if t["test"].endswith("ece_improve"):
                ece_ok = (t.get("delta") is not None and t["delta"] > 0)
                # relative ECE drop needs the baseline ece; recover from cells
                rel = results_ece_rel(results, t)
                if rel is None or rel < 0.25:
                    ece_ok = False
                cand = {"test": t["test"], "ece_delta": t.get("delta"),
                        "ece_rel_drop": rel, "bh_q": t.get("bh_q")}
            else:
                continue
            if ece_ok and best is None:
                best = cand
        brier_best = None
        for t in ts:
            if t["test"].endswith("brier_improve") and t.get("bh_q", 1) <= 0.05:
                if t.get("delta") is not None and t["delta"] >= 0.0015:
                    if brier_best is None or t["delta"] > brier_best["delta"]:
                        brier_best = {"test": t["test"], "brier_delta": t["delta"],
                                      "bh_q": t.get("bh_q")}
        sport_ok[sp] = {"ece": best, "brier": brier_best,
                        "passes": bool(best and brier_best)}
    n_pass = sum(1 for v in sport_ok.values() if v["passes"])
    g["deployable"] = {
        "per_sport": sport_ok,
        "n_sports_passing": n_pass,
        "requirement": "OOS ECE drop >=25% AND Brier improvement >=0.0015 vs Platt "
                       "in >=2 sports with BH q<=0.05",
        "pass": bool(n_pass >= 2),
    }

    # ---- EDGE: gated taker sleeve positive post-fee ROI in F1+F2 (BH & Holm) + F3
    roi_tests = [t for t in tests if t["family"] == "roi"]
    sleeves = {}
    for t in roi_tests:
        parts = t["test"].split("|")
        # sport|fold|roi|lcb|gNN   or  F3|panel|roi|lcb|gNN
        if parts[0] == "F3":
            panel = parts[1]
            key = parts[3] + "|" + parts[4]
            fold = "F3"
        else:
            panel = "hist"
            key = parts[3] + "|" + parts[4]
            fold = parts[1]
        sleeves.setdefault(key, []).append((fold, panel, t))
    sleeve_summary = {}
    for key, rows in sleeves.items():
        f1 = [t for f, _, t in rows if f == "F1"]
        f2 = [t for f, _, t in rows if f == "F2"]
        f3 = [t for f, _, t in rows if f == "F3"]
        f3q = [t for f, p, t in rows if f == "F3" and p == "qtl"]

        def pool(rs):
            if not rs:
                return None
            pos = [t for t in rs if (t.get("roi") or 0) > 0
                   and t.get("bh_q", 1) <= 0.05 and t.get("holm_p", 1) <= 0.05
                   and t.get("ci95_date") and t["ci95_date"][0] is not None
                   and t["ci95_date"][0] > 0]
            return {"n_cells": len(rs), "n_pass": len(pos),
                    "best_roi": max((t.get("roi") or -9) for t in rs),
                    "cells_pass": [t["test"] for t in pos]}
        s = {"F1": pool(f1), "F2": pool(f2), "F3": pool(f3q or f3),
             "n_cells": len(rows)}
        s["edge_pass"] = bool(s["F1"] and s["F1"]["n_pass"] > 0
                              and s["F2"] and s["F2"]["n_pass"] > 0
                              and s["F3"] and s["F3"]["n_pass"] > 0)
        sleeve_summary[key] = s
    edge_sleeves = [k for k, v in sleeve_summary.items() if v["edge_pass"]]
    g["edge"] = {"sleeves": sleeve_summary, "passing_sleeves": edge_sleeves,
                 "requirement": "positive post-fee taker ROI with BH q<=0.05 AND Holm "
                                "p<=0.05 AND positive lower date-clustered 95% CI in "
                                "F1, F2 and F3 (F3 primary = quote_time_log panel)",
                 "pass": bool(edge_sleeves)}
    return g


def results_ece_rel(results, test):
    """Relative ECE drop of method vs platt for a calibration test.

    Test ids:
      hist: {sport}|{fold}|cal|{method}_vs_platt|{metric}_improve
      F3:   F3|{panel}|ALL|cal|{method}_vs_platt|{metric}_improve
    """
    parts = test["test"].split("|")
    if parts[0] == "F3":
        panel = results["f3"].get(parts[1])
        if not panel:
            return None
        method = parts[4].replace("_vs_platt", "")
        base = panel["prob_cells"]["platt"]["date"]["ece"]
        meth = panel["prob_cells"].get(method, {}).get("date", {}).get("ece")
    else:
        key = f"{parts[0]}|{parts[1]}"
        cell = results["sport_folds"].get(key)
        if not cell:
            return None
        method = parts[3].replace("_vs_platt", "")
        base = cell["prob_cells"]["platt"]["date"]["ece"]
        meth = cell["prob_cells"].get(method, {}).get("date", {}).get("ece")
    if base is None or meth is None or base <= 0:
        return None
    return float((base - meth) / base)


# ---------------------------------------------------------------------------
# Payload / report
# ---------------------------------------------------------------------------
def build_payload(results, cov, n_excl_fwd):
    gates = results.get("gates", {})
    edge = bool(gates.get("edge", {}).get("pass"))
    dep = bool(gates.get("deployable", {}).get("pass"))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if dep else "NO EDGE")
    conf = "high" if verdict == "NO EDGE" else "moderate"

    # headline metrics for the report
    ece_tbl, roi_tbl, rcwis_tbl = [], [], []
    for k, cell in results["sport_folds"].items():
        pc = cell["prob_cells"]
        ece_tbl.append({
            "cell": k, "n": cell["meta"]["test_rows"],
            "ece_raw": pc["raw"]["date"]["ece"], "ece_platt": pc["platt"]["date"]["ece"],
            "ece_beta": pc["beta"]["date"]["ece"], "ece_temp": pc["temp"]["date"]["ece"],
            "ece_isotonic": pc["isotonic"]["date"]["ece"],
            "ece_venn_abers": pc["venn_abers"]["date"]["ece"],
            "brier_raw": pc["raw"]["date"]["brier"], "brier_platt": pc["platt"]["date"]["brier"],
            "brier_beta": pc["beta"]["date"]["brier"], "brier_temp": pc["temp"]["date"]["brier"],
            "brier_isotonic": pc["isotonic"]["date"]["brier"],
            "brier_venn_abers": pc["venn_abers"]["date"]["brier"],
            "ece_platt_ci95_date": pc["platt"]["date"]["ece_ci95"],
            "ece_va_ci95_date": pc["venn_abers"]["date"]["ece_ci95"],
            "brier_platt_ci95_date": pc["platt"]["date"]["brier_ci95"],
            "brier_va_ci95_date": pc["venn_abers"]["date"]["brier_ci95"],
            "ece_va_ci95_gid": pc["venn_abers"]["date_gid"]["ece_ci95"],
            "brier_va_ci95_gid": pc["venn_abers"]["date_gid"]["brier_ci95"],
        })
        for lm in LCB_METHODS:
            for g in GATES:
                r = cell["roi_cells"][f"{lm}|g{int(g*100)}"]
                roi_tbl.append({"cell": k, "lcb": lm, "gate_c": int(g * 100),
                                "n": r["n"], "n_total": r["n_total"],
                                "sel_rate": r["selection_rate"],
                                "roi": r.get("roi_post_fee"),
                                "ci_date": r.get("roi_ci95_date"),
                                "ci_gid": r.get("roi_ci95_gid"),
                                "p_le0": r.get("p_roi_le0_date")})
    for k, panel in results.get("f3", {}).items():
        pc = panel["prob_cells"]
        ece_tbl.append({
            "cell": f"F3|{k}", "n": panel["n"],
            "ece_raw": pc["raw"]["date"]["ece"], "ece_platt": pc["platt"]["date"]["ece"],
            "ece_beta": pc["beta"]["date"]["ece"], "ece_temp": pc["temp"]["date"]["ece"],
            "ece_isotonic": pc["isotonic"]["date"]["ece"],
            "ece_venn_abers": pc["venn_abers"]["date"]["ece"],
            "brier_raw": pc["raw"]["date"]["brier"], "brier_platt": pc["platt"]["date"]["brier"],
            "brier_beta": pc["beta"]["date"]["brier"], "brier_temp": pc["temp"]["date"]["brier"],
            "brier_isotonic": pc["isotonic"]["date"]["brier"],
            "brier_venn_abers": pc["venn_abers"]["date"]["brier"],
            "ece_platt_ci95_date": pc["platt"]["date"]["ece_ci95"],
            "ece_va_ci95_date": pc["venn_abers"]["date"]["ece_ci95"],
            "brier_platt_ci95_date": pc["platt"]["date"]["brier_ci95"],
            "brier_va_ci95_date": pc["venn_abers"]["date"]["brier_ci95"],
            "ece_va_ci95_gid": pc["venn_abers"]["date_gid"]["ece_ci95"],
            "brier_va_ci95_gid": pc["venn_abers"]["date_gid"]["brier_ci95"],
        })
        for lm in LCB_METHODS:
            for g in GATES:
                r = panel["roi_cells"][f"{lm}|g{int(g*100)}"]
                roi_tbl.append({"cell": f"F3|{k}", "lcb": lm, "gate_c": int(g * 100),
                                "n": r["n"], "n_total": r["n_total"],
                                "sel_rate": r["selection_rate"],
                                "roi": r.get("roi_post_fee"),
                                "ci_date": r.get("roi_ci95_date"),
                                "ci_gid": r.get("roi_ci95_gid"),
                                "p_le0": r.get("p_roi_le0_date")})
    for k, v in results.get("rcwis", {}).items():
        rcwis_tbl.append({"cell": k, **{kk: v[kk] for kk in ("rcwis", "pfva", "n_strata")},
                          "by_sport": v["by_sport"]})

    # strongest counterargument: interval widening + volume starvation
    widths = []
    for k, r in results.get("interval", {}).items():
        c = r["cells"]
        widths.append({"cell": k, "width_v1": c["v1_split"]["mean_width"],
                       "width_cqr_hom": c["cqr_hom"]["mean_width"],
                       "width_cqr_het": c["cqr_het"]["mean_width"],
                       "ratio_het_over_v1": c["cqr_het"]["mean_width"] /
                       max(c["v1_split"]["mean_width"], 1e-12),
                       "cov80_v1": c["v1_split"]["coverage80"],
                       "cov80_cqr_het": c["cqr_het"]["coverage80"]})
    sel_rates = [r["sel_rate"] for r in roi_tbl if r["sel_rate"] is not None]
    counter = {
        "claim": ("Added variance-model parameters widen intervals too much and starve "
                  "trade volume."),
        "interval_width_ratio_het_vs_v1": [w["ratio_het_over_v1"] for w in widths],
        "mean_interval_width_ratio_het_vs_v1": float(np.mean(
            [w["ratio_het_over_v1"] for w in widths])) if widths else None,
        "coverage80_mean_v1": float(np.mean([w["cov80_v1"] for w in widths])) if widths else None,
        "coverage80_mean_cqr_het": float(np.mean([w["cov80_cqr_het"] for w in widths])) if widths else None,
        "gated_selection_rate_mean": float(np.mean(sel_rates)) if sel_rates else None,
        "gated_selection_rate_max": float(np.max(sel_rates)) if sel_rates else None,
        "n_zero_selection_cells": int(sum(1 for r in roi_tbl if r["n"] == 0)),
        "n_roi_cells": len(roi_tbl),
        "widths": widths,
    }

    payload = {
        "study_id": "FBQ-449",
        "title": ("Heteroscedastic Conformalized Quantile Regression (CQR) vs Venn-Abers "
                  "vs Beta/Temperature Calibration Across 4 Sports"),
        "parent": "XRES-030 Child #1",
        "verdict": verdict,
        "edge": edge,
        "deployable_fix": dep,
        "confidence": conf,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "metadata": {
            "train_seasons": ["2023-24", "2024-25"],
            "test_seasons": ["2024-25", "2025-26", "2026-12 (F3)"],
            "folds": {
                "F1": {"train_seasons": ["2023-24"], "test_season": "2024-25"},
                "F2": {"train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26"},
                "F3": {"train": "pre-Dec-2026 production-scored rows (Nov 28-29 excluded)",
                       "test": "Dec-2026 real Kalshi asks",
                       "n_excl_nov28_29": n_excl_fwd},
            },
            "sports": SPORTS,
            "n_f1_cells": int(sum(1 for k in results["sport_folds"] if k.endswith("|F1"))),
            "n_f2_cells": int(sum(1 for k in results["sport_folds"] if k.endswith("|F2"))),
        },
        "validation_guardrails": {
            "synthetic_ask_ban": "translated_main_fair (fair == ask) excluded from every "
                                 "ROI/EDGE number; historical asks are real-vig "
                                 "consensus_main / book_contract / book_game_contract "
                                 "(ask > fair, fair_yes + fair_no == 1)",
            "f3_price_source": "real Kalshi asks (quote_time_log bid/ask + "
                               "fs_parlay_forward_legs kalshi_ask)",
            "et_slate_date_rule": "every UTC timestamp converted with "
                                  "tz_convert('America/New_York') before date use; "
                                  "no [:10] slicing of raw UTC",
            "f3_coverage": cov,
            "fee_taker": "ceil(0.07*p*(1-p)*100)/100 exact cent-rounded per contract",
            "liquidity_gate": "F3 primary panel: real Kalshi bid/ask spread <= 0.05 at "
                              "the T-60m pre-tip entry",
            "cluster_bootstrap": f"date and date|gid clustered 95% CIs, B={B}",
            "multiplicity": "Benjamini-Hochberg q and Holm adjusted p across all tests",
            "sqlite_usage": "NONE (no *.db opened)",
            "maker_claims": "no maker ROI/EDGE claim; FBQ-400 maker_fill_simulator.py "
                            "audit on fbq404_work/shadow_sim.parquet reported as "
                            "auxiliary fill-conditional adverse-selection reference",
            "no_live_orders_or_bets": True,
            "no_git_push": True,
        },
        "config": {
            "base_forecast_f1_f2": "LightGBM classifier on fs_* features + market fair "
                                   "(fit on the first 70% of train dates)",
            "base_forecast_f3": "production model score (f_p_model / quote_time_log model_p)",
            "calibration_split": "last 30% of train dates, strictly before the test season",
            "calibrators": CAL_METHODS,
            "lcb_methods": LCB_METHODS,
            "gates_cents": [int(g * 100) for g in GATES],
            "alpha_conformal": ALPHA_CONF,
            "alpha_interval": ALPHA_INTERVAL,
            "quantiles": [0.10, 0.50, 0.90],
            "bootstrap_B": B,
            "ece_bins": "10 equal-mass bins on the OOS test sample",
            "rcwis": "exp(mean_sport log(WIS_method / WIS_v1_split)); PFVA = 1 - rcWIS",
        },
        "f3_coverage": cov,
        "f3_qtl_meta": results.get("f3_qtl_meta"),
        "probability_track": {
            "hist_f1_f2_cells": {k: {"meta": v["meta"],
                                     "ece": {m: v["prob_cells"][m]["date"] for m in CAL_METHODS},
                                     "brier": {m: v["prob_cells"][m]["date"]["brier"]
                                               for m in CAL_METHODS},
                                     "roi": v["roi_cells"],
                                     "lcb_quantiles": v["lcb_quantiles"],
                                     "scale_top_features": v["scale_top_features"],
                                     "base_top_features": v["base_top_features"]}
                                for k, v in results["sport_folds"].items()},
            "f3_cells": {k: {"n": v["n"], "n_dates": v["n_dates"],
                             "date_min": v["date_min"], "date_max": v["date_max"],
                             "sports": v["sports"], "cal_pool_rows": v["cal_pool_rows"],
                             "cal_fit_scope": v["cal_fit_scope"],
                             "ece": {m: v["prob_cells"][m]["date"] for m in CAL_METHODS},
                             "roi": v["roi_cells"], "spread_gate": v["spread_gate"]}
                        for k, v in results.get("f3", {}).items()},
        },
        "interval_track": {k: {"meta": v.get("meta"), "n_cal": v.get("n_cal"),
                               "n_test": v.get("n_test"),
                               "cells": {m: {kk: vv for kk, vv in c.items()
                                             if kk != "row_wis"}
                                         for m, c in v["cells"].items()},
                               "scale_top_features": v.get("scale_top_features")}
                           for k, v in results.get("interval", {}).items()},
        "rcwis": results.get("rcwis", {}),
        "multiplicity": {"n_tests": len(tests := results.get("tests", [])),
                         "n_bh_q_le_05": results["summary_flags"]["n_bh_q_le_05"],
                         "n_holm_p_le_05": results["summary_flags"]["n_holm_p_le_05"],
                         "tests": results.get("tests", [])},
        "gates": gates,
        "strongest_counterargument": counter,
        "maker_as_audit": results.get("maker_as_audit"),
        "tables": {"ece_brier": ece_tbl, "roi": roi_tbl, "rcwis": rcwis_tbl},
        "artifacts": {
            "script": f"{STEM}.py", "json": f"{STEM}.json", "md": f"{STEM}.md",
            "oos_predictions": "fbq449_oos_predictions.parquet",
            "oos_train_seasons": ["2023-24", "2024-25",
                                  "pre-Dec-2026 production-scored rows"],
            "oos_test_seasons": ["2024-25", "2025-26", "2026-12"],
        },
    }
    return payload


def write_md(p):
    L = []
    A = L.append
    A(f"# FBQ-449 — Heteroscedastic CQR vs Venn-Abers vs Beta/Temperature Calibration "
      f"Across 4 Sports\n")
    A(f"**Verdict: {p['verdict']}** | `EDGE={p['edge']}`, "
      f"`DEPLOYABLE_FIX={p['deployable_fix']}` | **Confidence: {p['confidence'].upper()}** "
      f"| B={p['config']['bootstrap_B']} game/date-clustered bootstrap, "
      f"BH q + Holm p over {p['multiplicity']['n_tests']} tests "
      f"(BH<=0.05: {p['multiplicity']['n_bh_q_le_05']}, "
      f"Holm<=0.05: {p['multiplicity']['n_holm_p_le_05']})\n")

    ca = p["strongest_counterargument"]
    A("## 0. Strongest counterargument, tested head-on\n")
    A(f"**Claim:** {ca['claim']}\n")
    ratios = list(ca.get("interval_width_ratio_het_vs_v1") or [])
    mr, cv1, chet = (ca.get("mean_interval_width_ratio_het_vs_v1"),
                     ca.get("coverage80_mean_v1"), ca.get("coverage80_mean_cqr_het"))
    gsm, gsx = ca.get("gated_selection_rate_mean"), ca.get("gated_selection_rate_max")
    f3s = lambda v: "n/a" if v is None else f"{v:.3f}"   # noqa: E731
    pct2 = lambda v: "n/a" if v is None else f"{100 * v:.2f}%"  # noqa: E731
    A(f"- Heteroscedastic CQR interval width vs homoscedastic split-conformal (V1): "
      f"mean ratio **{f3s(mr)}x** "
      f"(min {f3s(min(ratios) if ratios else None)}x, "
      f"max {f3s(max(ratios) if ratios else None)}x) across "
      f"{len(ca['widths'])} sport×fold cells; 80% coverage V1="
      f"{f3s(cv1)} vs CQR-het={f3s(chet)}.\n")
    A(f"- Trade-volume starvation under the LCB gates: mean selected fraction "
      f"**{pct2(gsm)}** "
      f"(max {pct2(gsx)}); "
      f"{ca['n_zero_selection_cells']}/{ca['n_roi_cells']} gated ROI cells selected "
      f"**zero** legs.\n")
    A("Both halves of the counterargument are therefore quantified below; the verdict "
      "is decided by whether any CQR/Venn-Abers sleeve clears the multiplicity-corrected "
      "ROI gate in F1 **and** F2 **and** F3 while still improving ECE/Brier.\n")

    A("## 1. Data, splits, guardrail compliance\n")
    A("| Item | Value |\n|---|---|")
    md = p["metadata"]
    A(f"| `train_seasons` | {', '.join(md['train_seasons'])} |")
    A(f"| `test_seasons` | {', '.join(md['test_seasons'])} |")
    A("| F1 | train 2023-24 -> test 2024-25 (NCAAB skipped: no 2023-24 season) |")
    A("| F2 | train 2023-24+2024-25 -> test 2025-26 (NCAAB train 2024-25) |")
    A(f"| F3 train | {md['folds']['F3']['train']} "
      f"(n_excl Nov 28-29 = {md['folds']['F3']['n_excl_nov28_29']}) |")
    A(f"| F3 test | {md['folds']['F3']['test']} |")
    g = p["validation_guardrails"]
    A(f"| Synthetic-ask ban | {g['synthetic_ask_ban']} |")
    A(f"| F3 price source | {g['f3_price_source']} |")
    A(f"| ET slate dates | {g['et_slate_date_rule']} |")
    A(f"| Fees | {g['fee_taker']} |")
    A(f"| Liquidity | {g['liquidity_gate']} |")
    A(f"| Bootstrap | {g['cluster_bootstrap']} |")
    A(f"| Multiplicity | {g['multiplicity']} |")
    A(f"| SQLite | {g['sqlite_usage']} |")
    A(f"| Maker | {g['maker_claims']} |")
    A("")
    cov = p["f3_coverage"]
    A("### F3 coverage (CoS-064 guardrail 2)\n")
    A("| Source | ET dates | legs/tickers | range |")
    A("|---|---:|---:|---|")
    A(f"| quote_time_log (spread<=0.05, T-60m entry) | "
      f"{cov['quote_time_log_et_dates']} | {cov['quote_time_log_ticker_sides']} | "
      f"{cov['quote_time_log_date_min']}..{cov['quote_time_log_date_max']} |")
    A(f"| results.jsonl settled (UTC->ET) | "
      f"{cov['results_jsonl_dec_et_settle_dates']} | "
      f"{cov['results_jsonl_dec_tickers']} | "
      f"{cov['results_jsonl_dec_et_min']}..{cov['results_jsonl_dec_et_max']} |")
    A(f"| fs_parlay_forward_legs Dec | {cov['forward_legs_dec_et_dates']} | "
      f"{cov['forward_legs_dec_legs']} | "
      f"{cov['forward_legs_dec_date_min']}..{cov['forward_legs_dec_date_max']} |")
    A(f"| **Gate (15+ dates AND 23k+ legs)** | "
      f"dates={cov['gate_15plus_dates']} legs={cov['gate_23k_plus_legs']} | "
      f"**{cov['guardrail2_pass']}** | |")
    A("")

    A("## 2. Probability calibration (OOS, 10 equal-mass ECE bins)\n")
    A("Every cell is evaluated strictly out-of-sample; CIs are date-clustered 95% "
      "bootstrap (game/date-clustered companion reported in the JSON).\n")
    A("| Cell | n | ECE raw | ECE Platt | ECE Beta | ECE Temp | ECE Isotonic | "
      "ECE Venn-Abers | Brier Platt | Brier Venn-Abers |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in p["tables"]["ece_brier"]:
        A(f"| {r['cell']} | {r['n']} | {r['ece_raw']:.4f} | {r['ece_platt']:.4f} | "
          f"{r['ece_beta']:.4f} | {r['ece_temp']:.4f} | {r['ece_isotonic']:.4f} | "
          f"{r['ece_venn_abers']:.4f} | {r['brier_platt']:.4f} | "
          f"{r['brier_venn_abers']:.4f} |")
    A("")
    A("Selected date- and game-clustered 95% CIs (Platt vs Venn-Abers):\n")
    A("| Cell | ECE Platt CI | ECE VA CI (date) | ECE VA CI (gid) | "
      "Brier Platt CI | Brier VA CI (date) |")
    A("|---|---|---|---|---|---|")
    for r in p["tables"]["ece_brier"][:6]:
        A(f"| {r['cell']} | {fmt_ci(r['ece_platt_ci95_date'])} | "
          f"{fmt_ci(r['ece_va_ci95_date'])} | {fmt_ci(r['ece_va_ci95_gid'])} | "
          f"{fmt_ci(r['brier_platt_ci95_date'])} | {fmt_ci(r['brier_va_ci95_date'])} |")
    A("")

    A("## 3. Interval quality: quantile LightGBM + CQR (rcWIS vs V1 split-conformal)\n")
    A("| Fold | Method | rcWIS | PFVA | Strata | by sport (WIS ratio) |")
    A("|---|---|---:|---:|---:|---|")
    for r in p["tables"]["rcwis"]:
        fold, m = r["cell"].split("|")
        bs = ", ".join(f"{k}={v:.3f}" for k, v in r["by_sport"].items())
        A(f"| {fold} | {m} | {r['rcwis']:.4f} | {r['pfva']:+.4f} | "
          f"{r['n_strata']} | {bs} |")
    A("")
    A("| Cell | width V1 | width CQR-hom | width CQR-het | cov80 V1 | cov80 CQR-het |")
    A("|---|---:|---:|---:|---:|---:|")
    for w in p["strongest_counterargument"]["widths"]:
        A(f"| {w['cell']} | {w['width_v1']:.3f} | {w['width_cqr_hom']:.3f} | "
          f"{w['width_cqr_het']:.3f} | {w['cov80_v1']:.3f} | {w['cov80_cqr_het']:.3f} |")
    A("")

    A("## 4. Edge-gated taker ROI (LCB - ask >= +2c / +4c, exact cent Kalshi taker fee)\n")
    A("| Cell | LCB method | gate | n sel | sel rate | ROI post-fee | "
      "date 95% CI | gid 95% CI | p(ROI<=0) |")
    A("|---|---|---:|---:|---:|---:|---|---|---:|")
    rows = [r for r in p["tables"]["roi"] if r["n"] > 0 or r["gate_c"] == 2]
    for r in rows:
        pl = r['p_le0']
        pls = "" if pl is None else f"{pl:.4f}"
        A(f"| {r['cell']} | {r['lcb']} | {r['gate_c']}c | {r['n']} | "
          f"{pct(r['sel_rate'])} | {pct(r['roi'])} | {fmt_ci(r['ci_date'], pct=True)} | "
          f"{fmt_ci(r['ci_gid'], pct=True)} | {pls} |")
    A("")

    A("## 5. Multiplicity (BH q and Holm p)\n")
    A(f"- Tests: **{p['multiplicity']['n_tests']}** "
      f"(calibration {sum(1 for t in p['multiplicity']['tests'] if t['family']=='calibration')}, "
      f"ROI {sum(1 for t in p['multiplicity']['tests'] if t['family']=='roi')}); "
      f"BH q<=0.05: **{p['multiplicity']['n_bh_q_le_05']}**; "
      f"Holm p<=0.05: **{p['multiplicity']['n_holm_p_le_05']}**.")
    sig = [t for t in p["multiplicity"]["tests"] if t.get("holm_p", 1) <= 0.05]
    A(f"- Survivors of strict Holm p<=0.05: **{len(sig)}**.")
    A("")
    if sig:
        A("| Test | family | n | p | BH q | Holm p |")
        A("|---|---|---:|---:|---:|---:|")
        for t in sig[:40]:
            A(f"| {t['test']} | {t['family']} | {t['n']} | {t['p']:.4g} | "
              f"{t['bh_q']:.4g} | {t['holm_p']:.4g} |")
        A("")

    A("## 6. Gates\n")
    gd = p["gates"]["deployable"]
    A(f"### DEPLOYABLE FIX gate\n- Requirement: {gd['requirement']}\n"
      f"- Sports passing: **{gd['n_sports_passing']}** / 4 "
      f"-> **{'PASS' if gd['pass'] else 'FAIL'}**")
    for sp, v in gd["per_sport"].items():
        A(f"  - {sp}: ece={v['ece']} brier={v['brier']} passes={v['passes']}")
    ge = p["gates"]["edge"]
    A(f"\n### EDGE gate\n- Requirement: {ge['requirement']}\n"
      f"- Passing sleeves: **{ge['passing_sleeves']}** -> "
      f"**{'PASS' if ge['pass'] else 'FAIL'}**")
    for k, v in ge["sleeves"].items():
        A(f"  - {k}: F1={v['F1']} F2={v['F2']} F3={v['F3']}")
    A("")

    A("## 7. Auxiliary: sanctioned fill-conditional maker adverse-selection audit\n")
    ma = p.get("maker_as_audit", {})
    if "bands" in ma:
        A("| Band | limit | n | fill rate | AS vs unfilled (pp) | date 95% CI (pp) |")
        A("|---|---|---:|---:|---:|---|")
        for bn, row in ma["bands"].items():
            for tag, v in row.items():
                fr = v.get("fill_rate")
                frs = "n/a" if fr is None else f"{100 * float(fr):.2f}%"
                _av = v.get("adverse_vs_unfilled_pp")
                avs = "n/a" if _av is None else f"{float(_av):+.2f}"
                A(f"| {bn} | {tag} | {v.get('n')} | {frs} | {avs} | "
                  f"{fmt_ci(v.get('adverse_vs_unfilled_ci95_date_pp'))} |")
        A(f"\n{ma.get('note','')}")
        A("No maker ROI or EDGE claim is derived from this audit.")
    else:
        A(f"{ma}")
    A("")

    A("## 8. Verdict\n")
    A(f"**{p['verdict']}**\n")
    A("### Why it worked/failed\n")
    if p["verdict"] == "NO EDGE":
        A("No CQR/Venn-Abers gated taker sleeve produced a positive, "
          "multiplicity-corrected (BH q<=0.05 and Holm p<=0.05) post-fee ROI with a "
          "positive lower date-clustered 95% CI simultaneously in F1, F2 and F3, and the "
          "deployable-fix bar (>=25% ECE reduction **and** >=0.0015 Brier improvement vs "
          "Platt in >=2 sports at BH q<=0.05) was not met on both criteria everywhere.")
    elif p["verdict"] == "DEPLOYABLE FIX":
        A("Calibration quality improved enough to clear the deployable-fix bar in >=2 "
          "sports, but the edge-gated taker sleeve did not clear the ROI gate in F1+F2+F3.")
    else:
        A("A gated sleeve cleared every gate.")
    A("")
    A("### Limitations\n")
    A("- Historical prices are real-vig book consensus/contract prices, not executable "
      "Kalshi asks; only F3 rows carry real Kalshi asks.")
    A("- The F3 calibrator is transferred from all pre-Dec-2026 production-scored rows "
      "(NCAAB seasons 2024-25/2025-26 + Nov-2026 forward legs excl. Nov 28-29); NBA/NFL "
      "have no pre-Dec production-score rows, so those sports use a cross-sport pooled "
      "calibrator (raw production score is also reported).")
    A("- Venn-Abers is implemented over100 equal-count score bins (binned isotonic), "
      "not per-point isotonic.")
    A("- The quote_time_log F3 panel covers Dec 3-24 2026 ET; the forward-legs panel "
      "covers Dec 1-16 2026; NFL appears only in the quote_time_log panel.")
    A("- Conformal exchangeability across seasons is assumed; within-season drift is "
      "not modelled.")
    A("")
    A("## 9. Artifacts\n")
    A(f"- `{p['artifacts']['script']}`, `{p['artifacts']['json']}`, `{p['artifacts']['md']}`")
    A(f"- `{p['artifacts']['oos_predictions']}` with `train_seasons` "
      f"({', '.join(p['artifacts']['oos_train_seasons'])}) and `test_seasons` "
      f"({', '.join(p['artifacts']['oos_test_seasons'])}) logged per row.")
    A("- 5-line summary appended to `MASTER_FINDINGS.md`.")
    A("")
    A("## 10. 5-line summary\n")
    for i, line in enumerate(summary_lines(p), 1):
        A(f"{i}. {line}")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


def pct(x):
    if x is None:
        return "n/a"
    return f"{100.0*float(x):+.2f}%"


def fmt_ci(ci, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    if pct:
        return f"[{100*ci[0]:+.2f}%, {100*ci[1]:+.2f}%]"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def summary_lines(p):
    cov = p["f3_coverage"]
    m = p["multiplicity"]
    gd = p["gates"]["deployable"]
    ge = p["gates"]["edge"]
    rc = p.get("rcwis", {})
    rc_str = ", ".join(f"{k}={v['rcwis']:.4f}" for k, v in list(rc.items())[:4]) or "n/a"
    ece_tbl = p["tables"]["ece_brier"]
    if ece_tbl:
        best_ece = min(ece_tbl, key=lambda r: (r["ece_venn_abers"] - r["ece_platt"])
                       if r.get("ece_venn_abers") is not None
                       and r.get("ece_platt") is not None else np.inf)
        ece_str = (f"strongest ECE cell {best_ece['cell']} "
                   f"Platt {best_ece['ece_platt']:.4f} -> "
                   f"Venn-Abers {best_ece['ece_venn_abers']:.4f}")
    else:
        ece_str = "strongest ECE cell n/a (no probability cells)"
    ca = p["strongest_counterargument"]
    mr = ca.get("mean_interval_width_ratio_het_vs_v1")
    cv1, chet = ca.get("coverage80_mean_v1"), ca.get("coverage80_mean_cqr_het")
    iv_str = (f"mean CQR-het/V1 interval width ratio {mr:.3f}x with 80% coverage "
              f"{chet:.3f} vs V1 {cv1:.3f}" if None not in (mr, cv1, chet)
              else "interval width/coverage n/a (no interval cells)")
    return [
        f"Verdict: **{p['verdict']}** (EDGE={p['edge']}, DEPLOYABLE_FIX={p['deployable_fix']}); "
        f"F3 coverage gate dates={cov['gate_15plus_dates']} legs={cov['gate_23k_plus_legs']} "
        f"(quote_time_log {cov['quote_time_log_et_dates']} ET dates / "
        f"{cov['quote_time_log_ticker_sides']} ticker-sides; forward legs "
        f"{cov['forward_legs_dec_et_dates']} dates / {cov['forward_legs_dec_legs']} legs).",
        f"Calibration: {m['n_tests']} tests, BH q<=0.05={m['n_bh_q_le_05']}, "
        f"Holm p<=0.05={m['n_holm_p_le_05']}; deployable-fix gate passes in "
        f"{gd['n_sports_passing']}/4 sports; {ece_str}.",
        f"Intervals: rcWIS vs V1 split-conformal = {rc_str}; {iv_str}.",
        f"Edge gate: passing gated taker sleeves = {ge['passing_sleeves']} "
        f"(need positive post-fee ROI with BH q<=0.05 AND Holm p<=0.05 AND positive lower "
        f"date-clustered CI in F1, F2 and F3); zero-selection gated cells = "
        f"{p['strongest_counterargument']['n_zero_selection_cells']}/"
        f"{p['strongest_counterargument']['n_roi_cells']} (volume-starvation "
        f"counterargument quantified).",
        f"Artifacts: `{p['artifacts']['script']}`, `.json`, `.md`, "
        f"`{p['artifacts']['oos_predictions']}`; translated_main_fair excluded, no maker "
        f"ROI/EDGE claim, no SQLite writes, no bets/APIs/secrets/git push.",
    ]


_FBQ449_BLOCK_RE = re.compile(r"\n*## FBQ-449 verified summary\n.*?(?=\n## |\Z)", re.S)


def append_master_findings(p):
    if SMOKE:
        log("smoke run: MASTER_FINDINGS.md left untouched")
        return
    if not p["tables"]["ece_brier"]:
        log("no probability cells produced: MASTER_FINDINGS.md left untouched")
        return
    lines = summary_lines(p)
    block = "\n\n## FBQ-449 verified summary\n" + \
        "\n".join(f"{i}. {ln}" for i, ln in enumerate(lines, 1)) + "\n"
    path = HERE / "MASTER_FINDINGS.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    text = _FBQ449_BLOCK_RE.sub("", text)          # idempotent: drop any prior block
    if text and not text.endswith("\n"):
        text += "\n"
    path.write_text(text + block, encoding="utf-8")
    log("appended 5-line FBQ-449 summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    try:
        main()
    finally:
        Path(LOG).write_text("\n".join(_lines) + "\n", encoding="utf-8")
