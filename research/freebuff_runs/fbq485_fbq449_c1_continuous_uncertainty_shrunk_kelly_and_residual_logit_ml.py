#!/usr/bin/env python3
"""FBQ-485 (FBQ-449 Child #1): Continuous Epistemic-Width Shrunk Kelly &
Differentiable Log-Wealth Residual-over-Market-Logit ML Shootout.

Research only. Read-only derived parquet/JSONL inputs. No SQLite writes, no live
recorders, no trading APIs, no bets, no credentials, no git push. All outputs stay
under research/freebuff_runs/.

Design (pre-registered)
-----------------------
All models are residual-over-market-logit:
    logit(p_hat) = logit(p_mkt) + f_theta(x)
where p_mkt = real-vig consensus/book fair (fs_parlay_legs, price_source in
{consensus_main, book_contract, book_game_contract}; translated_main_fair BANNED)
for F1/F2, and real Kalshi ask/bid quote panel (quote_time_log + results.jsonl,
ET slate_date) for F3.

Model families (4) x objectives (3) = 12 variants:
  families : LGBM, CAT, HGB (monotonic-constrained HistGradientBoosting), RESNET
             (PyTorch Tabular ResNet/MLP, dropout + weight decay)
  objectives: BCE (standard log-loss, B1 baseline = LGBM_BCE),
              TAIL (asymmetric tail-miss loss: 2.5x weight on false-positive busts
                    where ask >= 0.70),
              KELLY (direct fee-adjusted differentiable Kelly log-wealth
                    -E[log(1 + s_theta(x) * r_net)], s=s_max*sigmoid(f_theta(x))).

Sizing arms on OOS test seasons (F1/F2) and Dec-2026 F3 real Kalshi asks:
  B1_FLAT      : flat f0=0.01 on legs with p_hat - ask - fee > 0 (log-loss baseline)
  B2_BINARY_LCB: flat f0=0.01 only where Venn-Abers LCB > ask + fee (binary cliff)
  S1_VA_KELLY  : f_i = kappa * max(0, p_hat-ask-fee) / (p_hat*(1-p_hat)+c*w_VA^2)
  S2_CQR_KELLY : same with CQR/conformal interval width w_CQR = U_i - L_i
  with kappa=0.25, c=4.0, f clipped to [0, 0.05].

Validation guardrails (CoS-064):
  1. translated_main_fair (fair == ask) banned from every ROI/EDGE claim. Historical
     asks are real-vig (ask > fair, fair_yes+fair_no == 1). F3 asks are real Kalshi
     asks. Exact ceil fees: taker ceil(0.07*p*(1-p)*100)/100, maker
     ceil(0.0175*p*(1-p)*100)/100.
  2. Every UTC timestamp converted to America/New_York ET before date joins; F3
     requires >=15 ET dates and >=23k legs from quote_time_log + results.jsonl and
     fs_parlay_forward_legs Dec-2026; Nov 28-29 excluded (n_excluded reported).
  3. No maker ROI/EDGE claim. FBQ-400 maker_fill_simulator.py is run on
     fbq404_work/shadow_sim.parquet as an auxiliary fill-conditional adverse-
     selection reference (vs all and vs unfilled).

Splits: F1 2023-24 -> 2024-25; F2 2023-24+2024-25 -> 2025-26; chronological 70/30
train_fit/calibration inside each train season set; F3 Dec-2026 real Kalshi asks
with transferred production-model calibrators trained on pre-Dec-2026
production-scored rows.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import json
import math
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
import maker_fill_simulator as M  # noqa: E402

import lightgbm as lgb  # noqa: E402
from catboost import CatBoostClassifier, CatBoostRegressor  # noqa: E402
from scipy.optimize import minimize  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor  # noqa: E402
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402

torch.set_num_threads(4)

T0 = time.time()
STUDY = "FBQ-485"
STEM = "fbq485_fbq449_c1_continuous_uncertainty_shrunk_kelly_and_residual_logit_ml"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
LOG = HERE / "_fbq485_run.log"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
TMP_PREDS = HERE / "_fbq485_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq485_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq485_tmp_claim.json"

QLOG = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = str(ROOT / "research/forward_tracker/results.jsonl")
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"

SEED = 4852026
B = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 2000
SMOKE = "--smoke" in sys.argv
if SMOKE:
    B = min(B, 60)

ET = ZoneInfo("America/New_York")
HIST_PS = ("consensus_main", "book_contract", "book_game_contract")
SPORTS = ["NBA", "NFL", "NCAAB", "NHL"]
FOLDS = {"F1": (["2023-24"], "2024-25"),
         "F2": (["2023-24", "2024-25"], "2025-26")}
FAMILIES = ["LGBM", "CAT", "HGB", "RESNET"]
OBJECTIVES = ["BCE", "TAIL", "KELLY"]
VARIANTS = [f"{f}_{o}" for f in FAMILIES for o in OBJECTIVES]
B1 = "LGBM_BCE"
EXCL_DATES = {"2026-11-28", "2026-11-29"}
TAIL_PENALTY = 2.5
ASK_TAIL = 0.70
S_MAX = 0.25            # max bankroll stake for differentiable Kelly surrogate
SIZING_KAPPA = 0.25
SIZING_CPEN = 0.25
SIZING_FMAX = 0.05
FLAT_F0 = 0.01
ALPHA_INTERVAL = 0.20   # 80% central conformal interval
SIZING_ARMS = ["S1_VA_KELLY", "S2_CQR_KELLY", "B2_BINARY_LCB", "B1_FLAT"]

_lines: list[str] = []


def log(*a):
    msg = f"[{STUDY} {time.time()-T0:7.1f}s] " + " ".join(str(x) for x in a)
    print(msg, flush=True)
    _lines.append(msg)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)) and not isinstance(o, (np.bool_, bool)):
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


def shash(s):
    h = 0
    for ch in str(s):
        h = (h * 31 + ord(ch)) % 1000003
    return h


def clip01(p, lo=1e-6, hi=1 - 1e-6):
    return np.clip(np.asarray(p, float), lo, hi)


def _logit(p):
    p = clip01(p)
    return np.log(p / (1.0 - p))


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(z, float), -40.0, 40.0)))


def fee_taker(price):
    return M.kalshi_fee_ceil(np.asarray(price, float), M.FEE_TAKER_RATE)


def fee_maker(price):
    return M.kalshi_fee_ceil(np.asarray(price, float), M.FEE_MAKER_RATE)


# ---------------------------------------------------------------------------
# Cluster bootstrap helpers (additive per-cluster sufficient statistics)
# ---------------------------------------------------------------------------
def _factorize(codes):
    idx, uniq = pd.factorize(np.asarray(codes, dtype=object), sort=False)
    return idx.astype(np.int64), len(uniq)


def cluster_matrix(codes, cols):
    idx, C = _factorize(codes)
    mat = np.empty((C, len(cols)), dtype=float)
    for j, c in enumerate(cols):
        mat[:, j] = np.bincount(idx, weights=np.asarray(c, float), minlength=C)
    return mat


def _stat_ratio(S):
    S = np.asarray(S, float)
    den = S[..., 1]
    return np.where(np.abs(den) > 0, S[..., 0] / np.where(np.abs(den) > 0, den, 1.0), np.nan)


def _stat_mean(S):
    S = np.asarray(S, float)
    den = S[..., 1]
    return np.where(den > 0, S[..., 0] / np.where(den > 0, den, 1.0), np.nan)


def _stat_raw(S):
    return np.asarray(S, float)[..., 0]


def boot_vec(mat, stat_fn, B0, seed, max_elems=4_000_000):
    C, k = mat.shape
    point = float(stat_fn(mat.sum(axis=0)))
    if C < 2 or B0 < 2:
        return point, np.array([point], float)
    rng = np.random.default_rng(seed)
    out = np.empty(B0, float)
    bs = max(1, int(max_elems // max(C * k, 1)))
    i = 0
    while i < B0:
        nb = min(bs, B0 - i)
        idx = rng.integers(0, C, size=(nb, C))
        S = mat[idx].sum(axis=1)
        out[i:i + nb] = stat_fn(S)
        i += nb
    return point, out


def boot_pair(mat_a, mat_b, stat_fn, B0, seed, max_elems=4_000_000):
    C, k = mat_a.shape
    assert mat_b.shape[0] == C
    point = float(stat_fn(mat_a.sum(axis=0), mat_b.sum(axis=0)))
    if C < 2 or B0 < 2:
        return point, np.array([point], float)
    rng = np.random.default_rng(seed)
    out = np.empty(B0, float)
    bs = max(1, int(max_elems // max(C * k, 1)))
    i = 0
    while i < B0:
        nb = min(bs, B0 - i)
        idx = rng.integers(0, C, size=(nb, C))
        Sa = mat_a[idx].sum(axis=1)
        Sb = mat_b[idx].sum(axis=1)
        out[i:i + nb] = stat_fn(Sa, Sb)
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


# ---------------------------------------------------------------------------
# Calibrators / widths
# ---------------------------------------------------------------------------
def fit_platt(p, y):
    x = _logit(p)
    yv = np.asarray(y, float)

    def obj(t):
        pp = _sigmoid(t[0] * x + t[1])
        pp = np.clip(pp, 1e-9, 1 - 1e-9)
        return float(-np.mean(yv * np.log(pp) + (1 - yv) * np.log(1 - pp))
                     + 1e-8 * (t ** 2).sum())

    r = minimize(obj, np.array([1.0, 0.0]), method="L-BFGS-B")
    a, b = float(r.x[0]), float(r.x[1])
    return (lambda q: _sigmoid(a * _logit(q) + b)), {"a": a, "b": b}


def _pava(y, w):
    vals, wts, cnts = [], [], []
    for yi, wi in zip(y, w):
        vals.append(float(yi))
        wts.append(float(wi))
        cnts.append(1)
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


def fit_cqr_width(p_cal, y_cal, p_test, alpha=ALPHA_INTERVAL):
    """Heteroscedastic normalized split-conformal interval width (binary CQR).

    Widths are normalized by the median absolute interval width on the calibration
    split so VA and CQR widths enter the same variance-penalty scale.
    """
    p_cal = clip01(np.asarray(p_cal, float))
    y_cal = np.asarray(y_cal, float)
    sc_c = np.sqrt(np.clip(p_cal * (1.0 - p_cal), 1e-4, 0.25))
    e = np.abs(y_cal - p_cal) / sc_c
    Q = float(np.quantile(e, 1.0 - alpha))
    w_cal = np.clip(2.0 * Q * sc_c, 0.0, 1.0)
    pos = w_cal[w_cal > 0]
    w_ref = float(np.median(pos)) if len(pos) else 1.0
    w_ref = max(w_ref, 1e-9)
    p_test = clip01(np.asarray(p_test, float))
    sc_t = np.sqrt(np.clip(p_test * (1.0 - p_test), 1e-4, 0.25))
    L = np.clip(p_test - Q * sc_t, 0.0, 1.0)
    U = np.clip(p_test + Q * sc_t, 0.0, 1.0)
    w_raw = U - L
    return w_raw / w_ref, L, U, {"Q": Q, "w_ref_cal": w_ref, "w_raw_mean": float(w_raw.mean())}


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
def brier(p, y):
    return np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2)


def logloss(p, y):
    p = clip01(p)
    y = np.asarray(y, float)
    return np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece10(p, y):
    p = clip01(p)
    y = np.asarray(y, float)
    edges = np.linspace(0.0, 1.0, 11)
    b = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, 9)
    n = np.bincount(b, minlength=10).astype(float)
    sp = np.bincount(b, weights=p, minlength=10)
    sy = np.bincount(b, weights=y, minlength=10)
    N = n.sum()
    if N <= 0:
        return None
    mp = np.where(n > 0, sp / np.maximum(n, 1.0), 0.0)
    my = np.where(n > 0, sy / np.maximum(n, 1.0), 0.0)
    return float(np.sum(n * np.abs(mp - my)) / N)


def arm_logwealth(f, y, ask):
    fee = fee_taker(ask)
    c = np.clip(np.asarray(ask, float) + fee, 1e-6, 1 - 1e-6)
    r = (np.asarray(y, float) - c) / c
    f = np.asarray(f, float)
    pnl = f * r
    lw = np.log1p(pnl)
    return f, c, r, pnl, lw


def compute_arms(p_hat, lcb_va, w_va, w_cqr, ask, y):
    p_hat = np.asarray(p_hat, float)
    ask = np.asarray(ask, float)
    fee = fee_taker(ask)
    c = np.clip(ask + fee, 1e-6, 1 - 1e-6)
    edge = p_hat - ask - fee
    den = np.clip(p_hat * (1.0 - p_hat), 1e-6, None)
    f_b1 = np.where(edge > 0, FLAT_F0, 0.0)
    f_b2 = np.where(np.asarray(lcb_va, float) > c, FLAT_F0, 0.0)
    f_s1 = np.clip(SIZING_KAPPA * np.maximum(0.0, edge)
                   / (den + SIZING_CPEN * np.asarray(w_va, float) ** 2),
                   0.0, SIZING_FMAX)
    f_s2 = np.clip(SIZING_KAPPA * np.maximum(0.0, edge)
                   / (den + SIZING_CPEN * np.asarray(w_cqr, float) ** 2),
                   0.0, SIZING_FMAX)
    return {"S1_VA_KELLY": f_s1, "S2_CQR_KELLY": f_s2,
            "B2_BINARY_LCB": f_b2, "B1_FLAT": f_b1}


def max_drawdown_daily(lw, dates):
    d = np.asarray(dates, str)
    lw = np.asarray(lw, float)
    df = pd.DataFrame({"d": d, "lw": lw})
    daily = df.groupby("d", sort=True)["lw"].sum().to_numpy()
    if len(daily) == 0:
        return 0.0
    cum = np.cumsum(daily)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    return float(np.max(peak - cum))


def arm_metrics(f, y, ask, dates, gids, B0, seed, want_boot=True, want_mdd_boot=False):
    y = np.asarray(y, float)
    ask = np.asarray(ask, float)
    f, c, r, pnl, lw = arm_logwealth(f, y, ask)
    staked = f > 0
    n = int(len(y))
    ns = int(staked.sum())
    out = {
        "n": n, "n_staked": ns,
        "selection_rate": float(ns / n) if n else None,
        "mean_f_staked": float(f[staked].mean()) if ns else None,
        "mean_f_all": float(f.mean()) if n else None,
        "total_staked_fraction": float(f.sum()) if n else None,
        "hit_rate_staked": float(y[staked].mean()) if ns else None,
        "mean_ask_staked": float(ask[staked].mean()) if ns else None,
        "roi_post_fee": float(pnl.sum() / f.sum()) if f.sum() > 0 else None,
        "roi_pre_fee": None,
        "log_wealth_total": float(lw.sum()) if n else None,
        "log_wealth_mean": float(lw.mean()) if n else None,
        "tail_bust_rate": (float(np.mean((y[staked] == 0) & (ask[staked] >= ASK_TAIL)))
                           if ns else None),
        "max_drawdown_daily": max_drawdown_daily(lw, dates) if n else None,
    }
    # pre-fee ROI (gross, no fee) for context
    with np.errstate(divide="ignore", invalid="ignore"):
        c0 = ask
        rf = np.where(c0 > 0, (y - c0) / c0, 0.0)
        pnl0 = f * rf
    out["roi_pre_fee"] = float(pnl0.sum() / f.sum()) if f.sum() > 0 else None
    if not want_boot:
        return out
    d = np.asarray(dates, str)
    g = np.asarray(gids, str)
    dg = d + "|" + g
    seed_i = seed + shash("arm") % 5000
    for kind, codes, off in (("date", d, 0), ("date_gid", dg, 17)):
        if ns == 0:
            out[f"roi_ci95_{kind}"] = [None, None]
            out[f"p_roi_le0_{kind}"] = None
            out[f"logwealth_ci95_{kind}"] = [None, None]
            out[f"p_logwealth_le0_{kind}"] = None
            out[f"tailbust_ci95_{kind}"] = [None, None]
            continue
        M_roi = cluster_matrix(codes, [pnl, f])
        pt, dist = boot_vec(M_roi, _stat_ratio, B0, seed_i + 101 + off)
        out[f"roi_ci95_{kind}"] = ci95(dist)
        out[f"p_roi_le0_{kind}"] = p_le0(dist)
        M_lw = cluster_matrix(codes, [lw, np.ones(n)])
        ptl, distl = boot_vec(M_lw, _stat_mean, B0, seed_i + 202 + off)
        out[f"logwealth_ci95_{kind}"] = ci95(distl)
        out[f"p_logwealth_le0_{kind}"] = p_le0(distl)
        num = (staked & (y == 0) & (ask >= ASK_TAIL)).astype(float)
        M_tb = cluster_matrix(codes, [num, staked.astype(float)])
        ptt, distt = boot_vec(M_tb, _stat_ratio, B0, seed_i + 303 + off)
        out[f"tailbust_ci95_{kind}"] = ci95(distt)
    if want_mdd_boot:
        out["mdd_boot"] = _mdd_boot_cache(lw, d, g, B0, seed_i + 404)
    return out


def _mdd_boot_cache(lw, dates, gids, B0, seed):
    """Daily-aggregated max-drawdown bootstrap by date|gid clusters.

    Returns dict with samples of drawdown magnitude and cluster encoding so paired
    arms can be compared on identical draws via mdd_paired_diff().
    """
    clusters = np.asarray(dates, str) + "|" + np.asarray(gids, str)
    codes, C = _factorize(clusters)
    udates = np.sort(pd.unique(np.asarray(dates, str)))
    dmap = {d: i for i, d in enumerate(udates)}
    D = len(udates)
    c_date = np.empty(C, np.int64)
    # first row per cluster gives its date
    seen = np.zeros(C, bool)
    for ci, di in zip(codes, np.asarray(dates, str)):
        if not seen[ci]:
            c_date[ci] = dmap[di]
            seen[ci] = True
    cl_lw = np.bincount(codes, weights=np.asarray(lw, float), minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B0, float)
    for b in range(B0):
        idx = rng.integers(0, C, size=C)
        daily = np.bincount(c_date[idx], weights=cl_lw[idx], minlength=D)
        cum = np.cumsum(daily)
        peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
        draws[b] = float(np.max(peak - cum))
    return {"codes": codes, "C": C, "c_date": c_date, "cl_lw": cl_lw,
            "B": B0, "seed": seed, "draws": draws,
            "point": max_drawdown_daily(lw, dates)}


def mdd_paired_test(cache_a, cache_b):
    """Paired bootstrap difference DD_b - DD_a (positive = a has smaller drawdown)."""
    assert cache_a["C"] == cache_b["C"] and cache_a["B"] == cache_b["B"]
    C, B0 = cache_a["C"], cache_a["B"]
    c_date = cache_a["c_date"]
    D = int(c_date.max()) + 1
    la, lb = cache_a["cl_lw"], cache_b["cl_lw"]
    rng = np.random.default_rng(cache_a["seed"])
    delta = np.empty(B0, float)
    for b in range(B0):
        idx = rng.integers(0, C, size=C)
        da = np.bincount(c_date[idx], weights=la[idx], minlength=D)
        db = np.bincount(c_date[idx], weights=lb[idx], minlength=D)
        ca = np.cumsum(da); pa = np.maximum.accumulate(np.concatenate([[0.0], ca]))[1:]
        cb = np.cumsum(db); pb = np.maximum.accumulate(np.concatenate([[0.0], cb]))[1:]
        dda = float(np.max(pa - ca)); ddb = float(np.max(pb - cb))
        delta[b] = ddb - dda
    point = float(cache_b["point"] - cache_a["point"])
    return {"delta_b_minus_a": point, "ci95": ci95(delta),
            "p_not_improved": p_le0(delta), "dist": delta}


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
FCOLS_CACHE = None


def feature_cols():
    global FCOLS_CACHE
    if FCOLS_CACHE is None:
        import pyarrow.parquet as pq
        names = pq.read_schema(HERE / "fs_parlay_legs.parquet").names
        FCOLS_CACHE = [c for c in names if c.startswith("f_")
                       and c not in ("f_p_model", "f_p_market")]
    return list(FCOLS_CACHE)


def load_realvig():
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "alt_dist",
            "ask", "fair", "hit", "actual", "price_source", "f_p_model", "f_p_market"]
    cols = list(dict.fromkeys(cols + feature_cols()))
    df = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=cols)
    df = df[df["price_source"].isin(HIST_PS)].copy()
    df = df[np.isfinite(df["ask"]) & np.isfinite(df["hit"]) & np.isfinite(df["fair"])].copy()
    df["date"] = df["date"].astype(str)
    df["season"] = df["season"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["side"] = df["side"].astype(str)
    df["market"] = df["market"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["side_yes"] = (df["side"].str.upper() == "YES").astype(float)
    df["p_mkt"] = df["fair"].astype(float)
    df["mkt_logit"] = _logit(df["p_mkt"])
    df["y"] = df["hit"].astype(float)
    df["ask"] = df["ask"].astype(float)
    for c in feature_cols():
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float32")
    df = df.sort_values(["season", "date", "gid"]).reset_index(drop=True)
    return df


def chronological_split(df, fit_frac=0.70):
    dates = np.array(sorted(df["date"].unique()))
    k = max(1, int(math.floor(fit_frac * len(dates))))
    k = min(k, len(dates) - 1) if len(dates) > 1 else 1
    cut = dates[k - 1]
    return (df[df["date"] <= cut].reset_index(drop=True),
            df[df["date"] > cut].reset_index(drop=True), cut)


def build_matrices(train_fit, cal, test, feat_cols):
    cats = sorted(train_fit["market"].astype(str).unique())
    cmap = {c: i for i, c in enumerate(cats)}
    scats = sorted(train_fit["sport"].astype(str).unique())
    smap = {c: i for i, c in enumerate(scats)}
    base = list(feat_cols) + ["line", "side_yes", "alt_dist"]
    cols = base + ["market_code", "sport_code"]

    def mat(d):
        arrs = []
        for c in base:
            if c in d.columns:
                arrs.append(pd.to_numeric(d[c], errors="coerce").to_numpy(float))
            else:
                arrs.append(np.full(len(d), np.nan))
        arrs.append(d["market"].astype(str).map(cmap).fillna(-1).to_numpy(float))
        arrs.append(d["sport"].astype(str).map(smap).fillna(-1).to_numpy(float))
        return np.column_stack(arrs).astype(np.float32)

    return mat(train_fit), mat(cal), mat(test), cols


# ---------------------------------------------------------------------------
# Model fits (all return raw predicted probability on cal and test)
# ---------------------------------------------------------------------------
class _KellyCatObjective:
    def __init__(self, base_m, cost):
        self.base_m = np.asarray(base_m, float)
        self.cost = np.asarray(cost, float)
        self.n = int(len(self.base_m))
        self.pos = 0

    def calc_ders_range(self, approxes, targets, weights):
        a = np.asarray(approxes, float)
        y = np.asarray(targets, float)
        L = len(a)
        idx = (self.pos + np.arange(L)) % self.n
        self.pos = int((self.pos + L) % self.n)
        base = self.base_m[idx]
        cost = self.cost[idx]
        z = a - base
        s = S_MAX * _sigmoid(z)
        r = (y - cost) / cost
        ds = s * (1.0 - s / S_MAX)
        d2s = ds * (1.0 - 2.0 * s / S_MAX)
        u = s * r
        up = r * ds
        upp = r * d2s
        grad = -up / (1.0 + u)
        hess = -upp / (1.0 + u) + (up ** 2) / ((1.0 + u) ** 2)
        hess = np.clip(hess, 1e-6, None)
        return list(zip(grad.tolist(), hess.tolist()))


def lgb_fit_predict(obj, Xf, Xc, Xt, mf, mc, mt, yf, ask_f, seed):
    Xf = np.ascontiguousarray(Xf, dtype=np.float32)
    Xc = np.ascontiguousarray(Xc, dtype=np.float32)
    Xt = np.ascontiguousarray(Xt, dtype=np.float32)
    mf = np.asarray(mf, float)
    yf = np.asarray(yf, float)
    ask_f = np.asarray(ask_f, float)
    c_f = None
    w_f = None
    if obj == "KELLY":
        c_f = np.clip(ask_f + fee_taker(ask_f), 0.02, 0.98)
    elif obj == "TAIL":
        w_f = 1.0 + (TAIL_PENALTY - 1.0) * ((yf == 0) & (ask_f >= ASK_TAIL)).astype(float)

    def obj_fn(preds, dset):
        y = np.asarray(dset.get_label(), float)
        z = np.asarray(preds, float)
        if obj == "KELLY":
            s = S_MAX * _sigmoid(z)
            r = (y - c_f) / c_f
            ds = s * (1.0 - s / S_MAX)
            d2s = ds * (1.0 - 2.0 * s / S_MAX)
            u = s * r
            up = r * ds
            upp = r * d2s
            grad = -up / (1.0 + u)
            hess = -upp / (1.0 + u) + (up ** 2) / ((1.0 + u) ** 2)
            return grad, np.clip(hess, 1e-6, None)
        p = _sigmoid(mf + z)
        if w_f is not None:
            grad = w_f * (p - y)
            hess = w_f * p * (1.0 - p)
        else:
            grad = p - y
            hess = p * (1.0 - p)
        return grad, hess

    n_rounds = 50 if SMOKE else 400
    params = dict(objective=obj_fn, num_leaves=31, learning_rate=0.05,
                  min_child_samples=80, subsample=0.9, subsample_freq=1,
                  colsample_bytree=0.8, reg_lambda=1.0, num_threads=4,
                  verbose=-1, seed=seed)
    dtr = lgb.Dataset(Xf, label=yf)
    booster = lgb.train(params, dtr, num_boost_round=n_rounds)
    zc = booster.predict(Xc, raw_score=True)
    zt = booster.predict(Xt, raw_score=True)
    return _sigmoid(mc + zc), _sigmoid(mt + zt)


def cat_fit_predict(obj, Xf, Xc, Xt, mf, mc, mt, yf, ask_f, seed):
    Xf = np.ascontiguousarray(Xf, dtype=np.float32)
    Xc = np.ascontiguousarray(Xc, dtype=np.float32)
    Xt = np.ascontiguousarray(Xt, dtype=np.float32)
    mf = np.asarray(mf, float)
    yf = np.asarray(yf, float)
    ask_f = np.asarray(ask_f, float)
    its = 40 if SMOKE else 400
    if obj == "KELLY":
        c_f = np.clip(ask_f + fee_taker(ask_f), 0.02, 0.98)
        model = CatBoostRegressor(
            iterations=its, depth=6, learning_rate=0.05, l2_leaf_reg=3.0,
            loss_function=_KellyCatObjective(mf, c_f), eval_metric="RMSE",
            bootstrap_type="No", verbose=False, thread_count=4, random_seed=seed,
            allow_writing_files=False)
        model.fit(Xf, yf, baseline=mf)
    else:
        w = None
        if obj == "TAIL":
            w = 1.0 + (TAIL_PENALTY - 1.0) * ((yf == 0) & (ask_f >= ASK_TAIL)).astype(float)
        model = CatBoostClassifier(
            iterations=its, depth=6, learning_rate=0.05, l2_leaf_reg=3.0,
            loss_function="Logloss", verbose=False, thread_count=4,
            random_seed=seed, allow_writing_files=False)
        model.fit(Xf, yf, baseline=mf, sample_weight=w)
    zc = np.asarray(model.predict(Xc, prediction_type="RawFormulaVal"), float)
    zt = np.asarray(model.predict(Xt, prediction_type="RawFormulaVal"), float)
    # CatBoost predict raw excludes baseline; total logit = baseline + tree raw
    return _sigmoid(mc + zc), _sigmoid(mt + zt)


def hgb_fit_predict(obj, Xf, Xc, Xt, mf, mc, mt, yf, ask_f, seed):
    Xf = np.asarray(Xf, float)
    Xc = np.asarray(Xc, float)
    Xt = np.asarray(Xt, float)
    mf = np.asarray(mf, float)
    yf = np.asarray(yf, float)
    ask_f = np.asarray(ask_f, float)
    med = np.nanmedian(Xf, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)

    def prep(X, m):
        Xi = np.where(np.isfinite(X), X, med)
        Xi = np.clip(Xi, -1e6, 1e6)
        return np.hstack([Xi, np.asarray(m, float).reshape(-1, 1)]).astype(np.float32)

    Xf_h = prep(Xf, mf)
    Xc_h = prep(Xc, mc)
    Xt_h = prep(Xt, mt)
    mono = [0] * (Xf_h.shape[1] - 1) + [1]
    w_f = None
    c_f = None
    if obj == "KELLY":
        c_f = np.clip(ask_f + fee_taker(ask_f), 0.02, 0.98)
    elif obj == "TAIL":
        w_f = 1.0 + (TAIL_PENALTY - 1.0) * ((yf == 0) & (ask_f >= ASK_TAIL)).astype(float)
    z_f = np.zeros(len(yf), float)
    n_rounds = 5 if SMOKE else 50
    lr = 0.2
    models = []
    for r in range(n_rounds):
        total = mf + z_f
        p = _sigmoid(total)
        if obj == "KELLY":
            s = S_MAX * _sigmoid(z_f)
            rr = (yf - c_f) / c_f
            ds = s * (1.0 - s / S_MAX)
            d2s = ds * (1.0 - 2.0 * s / S_MAX)
            u = s * rr
            up = rr * ds
            upp = rr * d2s
            g = -up / (1.0 + u)
            h = -upp / (1.0 + u) + (up ** 2) / ((1.0 + u) ** 2)
        else:
            ww = w_f if w_f is not None else np.ones_like(yf)
            g = ww * (p - yf)
            h = ww * p * (1.0 - p)
        h = np.clip(h, 1e-6, None)
        t = -g / h
        hg = HistGradientBoostingRegressor(
            max_iter=1, max_leaf_nodes=63, min_samples_leaf=80, learning_rate=1.0,
            l2_regularization=1.0, max_bins=128, early_stopping=False,
            monotonic_cst=mono, random_state=seed + r)
        hg.fit(Xf_h, t, sample_weight=h)
        z_f += lr * hg.predict(Xf_h)
        models.append(hg)
    z_c = np.zeros(len(Xc_h), float)
    z_t = np.zeros(len(Xt_h), float)
    for hg in models:
        z_c += lr * hg.predict(Xc_h)
        z_t += lr * hg.predict(Xt_h)
    return _sigmoid(mc + z_c), _sigmoid(mt + z_t)


class _TabResBlock(nn.Module):
    def __init__(self, hid, p=0.15):
        super().__init__()
        self.fc1 = nn.Linear(hid, hid)
        self.ln1 = nn.LayerNorm(hid)
        self.fc2 = nn.Linear(hid, hid)
        self.drop = nn.Dropout(p)

    def forward(self, x):
        h = self.drop(torch.relu(self.ln1(self.fc1(x))))
        h = self.drop(self.fc2(h))
        return x + h


class _TabResNet(nn.Module):
    def __init__(self, d, hid=128):
        super().__init__()
        self.inp = nn.Linear(d, hid)
        self.ln0 = nn.LayerNorm(hid)
        self.blocks = nn.ModuleList([_TabResBlock(hid), _TabResBlock(hid)])
        self.out = nn.Linear(hid, 1)

    def forward(self, x):
        h = torch.relu(self.ln0(self.inp(x)))
        for blk in self.blocks:
            h = blk(h)
        return self.out(h).squeeze(-1)


def resnet_fit_predict(obj, Xf, Xc, Xt, mf, mc, mt, yf, ask_f, seed):
    torch.manual_seed(seed)
    np.random.seed(seed % (2 ** 31 - 1))
    Xf = np.asarray(Xf, float)
    Xc = np.asarray(Xc, float)
    Xt = np.asarray(Xt, float)
    med = np.nanmedian(Xf, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)

    def impute(X):
        return np.where(np.isfinite(X), X, med)

    Zf = impute(Xf)
    mu = Zf.mean(axis=0)
    sd = Zf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)

    def prep(X):
        return np.clip((impute(X) - mu) / sd, -8.0, 8.0).astype(np.float32)

    Xf_t = torch.tensor(prep(Xf), dtype=torch.float32)
    Xc_t = torch.tensor(prep(Xc), dtype=torch.float32)
    Xt_t = torch.tensor(prep(Xt), dtype=torch.float32)
    yf_t = torch.tensor(np.asarray(yf, float), dtype=torch.float32)
    mf_t = torch.tensor(np.asarray(mf, float), dtype=torch.float32)
    ask_f = np.asarray(ask_f, float)
    tail_w_t = None
    r_t = None
    if obj == "TAIL":
        w = 1.0 + (TAIL_PENALTY - 1.0) * ((np.asarray(yf, float) == 0) & (ask_f >= ASK_TAIL)).astype(float)
        tail_w_t = torch.tensor(w, dtype=torch.float32)
    elif obj == "KELLY":
        c_f = np.clip(ask_f + fee_taker(ask_f), 0.02, 0.98)
        r_t = torch.tensor((np.asarray(yf, float) - c_f) / c_f, dtype=torch.float32)
    model = _TabResNet(Xf.shape[1], hid=128)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    epochs = 2 if SMOKE else 10
    batch = 4096
    n = len(yf_t)
    rng = np.random.default_rng(seed)
    model.train()
    for ep in range(epochs):
        perm = rng.permutation(n)
        for i in range(0, n, batch):
            idx = perm[i:i + batch]
            xb = Xf_t[idx]
            mb = mf_t[idx]
            yb = yf_t[idx]
            z = model(xb)
            total = mb + z
            if obj == "KELLY":
                s = S_MAX * torch.sigmoid(z)
                rb = r_t[idx]
                loss = -torch.log(torch.clamp(1.0 + s * rb, min=1e-4)).mean()
            else:
                if tail_w_t is not None:
                    loss = (tail_w_t[idx] * (torch.nn.functional.softplus(total)
                                             - yb * total)).mean()
                else:
                    loss = (torch.nn.functional.softplus(total)
                            - yb * total).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
    model.eval()
    with torch.no_grad():
        zc = model(Xc_t).numpy()
        zt = model(Xt_t).numpy()
    return _sigmoid(np.asarray(mc, float) + zc), _sigmoid(np.asarray(mt, float) + zt)


def fit_variant(family, obj, Xf, Xc, Xt, mf, mc, mt, yf, ask_f, seed):
    if family == "LGBM":
        return lgb_fit_predict(obj, Xf, Xc, Xt, mf, mc, mt, yf, ask_f, seed)
    if family == "CAT":
        return cat_fit_predict(obj, Xf, Xc, Xt, mf, mc, mt, yf, ask_f, seed)
    if family == "HGB":
        return hgb_fit_predict(obj, Xf, Xc, Xt, mf, mc, mt, yf, ask_f, seed)
    if family == "RESNET":
        return resnet_fit_predict(obj, Xf, Xc, Xt, mf, mc, mt, yf, ask_f, seed)
    raise ValueError(family)


# ---------------------------------------------------------------------------
# F3 panels
# ---------------------------------------------------------------------------
def load_f3_forward():
    d = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    d["date"] = d["date"].astype(str)
    n_excl = int(d["date"].isin(EXCL_DATES).sum())
    d = d[~d["date"].isin(EXCL_DATES)].copy()
    d = d[np.isfinite(d["ask"]) & np.isfinite(d["hit"])].copy()
    for c in ("sport", "market", "side"):
        d[c] = d[c].astype(str)
    d["side_yes"] = (d["side"].str.upper() == "YES").astype(float)
    d["gid"] = d["gid"].astype(str)
    d["p0"] = pd.to_numeric(d["f_p_model"], errors="coerce").astype(float)
    cal = d[d["date"] < "2026-12-01"].copy()
    test = d[d["date"] >= "2026-12-01"].copy()
    return cal, test, n_excl


def load_f3_qtl():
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
    gst = pd.to_datetime(df["game_start_utc"], utc=True, format="mixed")
    df["date"] = gst.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["slate_date_rule"] = "game_start_utc -> America/New_York"
    df = df[(df["date"] >= "2026-12-01") & (df["date"] <= "2026-12-31")].copy()
    df = df[~df["date"].isin(EXCL_DATES)].copy()
    df["entry_ts"] = pd.to_datetime(df["entry_ts"], utc=True)
    df = df.sort_values(["ticker", "side", "minutes_to_tip", "entry_ts"])
    df["d60"] = (df["minutes_to_tip"].astype(float) - 60.0).abs()
    df = df.sort_values(["ticker", "side", "d60", "entry_ts"])
    df = df.drop_duplicates(["ticker", "side"], keep="first").copy()
    df["hit"] = np.where(df["side"].astype(str).str.lower() == "yes",
                         df["yes_result"], 1 - df["yes_result"]).astype(float)
    df["gid"] = df["game_key"].astype(str)
    df["spread"] = df["ask"].astype(float) - df["bid"].astype(float)
    df = df[df["spread"] <= 0.05 + 1e-9].copy()
    df = df[np.isfinite(df["model_p"]) & np.isfinite(df["ask"]) & np.isfinite(df["bid"])].copy()
    df["p0"] = df["model_p"].astype(float)
    df["ask"] = df["ask"].astype(float)
    df["bid"] = df["bid"].astype(float)
    df["mid"] = 0.5 * (df["ask"] + df["bid"])
    df["market"] = df["market_type"].astype(str)
    df["side_yes"] = (df["side"].astype(str).str.lower() == "yes").astype(float)
    df["line"] = pd.to_numeric(df["line"], errors="coerce").astype(float)
    df = df.sort_values(["date", "gid", "ticker", "side"]).reset_index(drop=True)
    meta = {
        "n_ticker_side": int(len(df)),
        "n_tickers": int(df["ticker"].nunique()),
        "n_et_dates": int(df["date"].nunique()),
        "date_min": str(df["date"].min()),
        "date_max": str(df["date"].max()),
        "n_games": int(df["gid"].nunique()),
        "sports": {k: int(v) for k, v in df["sport"].value_counts().to_dict().items()},
        "spread_max": float(df["spread"].max()) if len(df) else None,
        "liquidity_gate": "real Kalshi bid/ask spread <= 0.05 at T-60m entry",
        "et_rule": "game_start_utc -> America/New_York (no UTC [:10] slicing)",
    }
    return df, meta


def f3_coverage(fwd_cal, fwd_test, qtl_meta, n_excl_fwd):
    con = duckdb.connect()
    res_dates = con.execute(f"""
      SELECT count(distinct ticker) n_tickers,
             count(distinct CAST((settled::TIMESTAMPTZ AT TIME ZONE 'America/New_York') AS DATE)) et_dates,
             min(CAST((settled::TIMESTAMPTZ AT TIME ZONE 'America/New_York') AS DATE)),
             max(CAST((settled::TIMESTAMPTZ AT TIME ZONE 'America/New_York') AS DATE))
      FROM read_json_auto('{RESULTS}')
      WHERE result IN ('yes','no') AND settled IS NOT NULL
      AND CAST((settled::TIMESTAMPTZ AT TIME ZONE 'America/New_York') AS DATE)
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchone()
    con.close()
    cov = {
        "quote_time_log_et_dates": qtl_meta["n_et_dates"],
        "quote_time_log_ticker_sides": qtl_meta["n_ticker_side"],
        "quote_time_log_date_min": qtl_meta["date_min"],
        "quote_time_log_date_max": qtl_meta["date_max"],
        "results_jsonl_dec_tickers": int(res_dates[0]),
        "results_jsonl_dec_et_settle_dates": int(res_dates[1]),
        "results_jsonl_dec_et_min": str(res_dates[2]),
        "results_jsonl_dec_et_max": str(res_dates[3]),
        "forward_legs_dec_legs": int(len(fwd_test)),
        "forward_legs_dec_et_dates": int(fwd_test["date"].nunique()),
        "forward_legs_dec_date_min": str(fwd_test["date"].min()),
        "forward_legs_dec_date_max": str(fwd_test["date"].max()),
        "forward_legs_dec_sports": {k: int(v) for k, v in
                                    fwd_test["sport"].value_counts().to_dict().items()},
        "forward_legs_nov_cal_legs": int(len(fwd_cal)),
        "n_excl_nov28_29_forward": int(n_excl_fwd),
        "gate_15plus_dates": bool(qtl_meta["n_et_dates"] >= 15
                                  and fwd_test["date"].nunique() >= 15),
        "gate_23k_plus_legs": bool(len(fwd_test) >= 23000
                                   and qtl_meta["n_ticker_side"] >= 23000),
    }
    cov["guardrail2_pass"] = bool(cov["gate_15plus_dates"] and cov["gate_23k_plus_legs"])
    return cov


# ---------------------------------------------------------------------------
# F3 production-model calibrators and panels
# ---------------------------------------------------------------------------
def fit_scoped_calibrators(pool, min_sport=5000):
    """Fit pooled + per-sport (n>=min_sport) Platt, Venn-Abers, CQR Q."""
    pool = pool[np.isfinite(pool["p0"]) & np.isfinite(pool["hit"])].copy()
    p = clip01(pool["p0"].to_numpy(float))
    y = pool["hit"].to_numpy(float)

    def fit_one(pp, yy):
        pf, pm = fit_platt(pp, yy)
        vb, vm = fit_venn_abers(pp, yy)
        sc = np.sqrt(np.clip(pp * (1 - pp), 1e-4, 0.25))
        Q = float(np.quantile(np.abs(yy - pp) / sc, 1.0 - ALPHA_INTERVAL))
        va_cal = vb(pp)
        w_va_cal = np.clip(va_cal[:, 1] - va_cal[:, 0], 0.0, 1.0)
        pos_v = w_va_cal[w_va_cal > 0]
        w_va_ref = float(np.median(pos_v)) if len(pos_v) else 1.0
        w_cqr_cal = np.clip(2.0 * Q * sc, 0.0, 1.0)
        pos_c = w_cqr_cal[w_cqr_cal > 0]
        w_cqr_ref = float(np.median(pos_c)) if len(pos_c) else 1.0
        return {"platt": pf, "platt_meta": pm, "vb": vb, "va_meta": vm,
                "Q": Q, "w_va_ref": max(w_va_ref, 1e-9),
                "w_cqr_ref": max(w_cqr_ref, 1e-9), "n_cal": int(len(pp))}

    pooled = fit_one(p, y)
    per_sport = {}
    for sp, g in pool.groupby("sport"):
        if len(g) >= min_sport:
            per_sport[str(sp)] = fit_one(clip01(g["p0"].to_numpy(float)),
                                         g["hit"].to_numpy(float))
    return pooled, per_sport


def apply_scoped_calibrators(df, pooled, per_sport):
    n = len(df)
    p0 = clip01(df["p0"].to_numpy(float))
    p_platt = np.empty(n, float)
    lcb = np.empty(n, float)
    w_va = np.empty(n, float)
    w_cqr = np.empty(n, float)
    p_va = np.empty(n, float)
    sport = df["sport"].astype(str).to_numpy()
    for sp in pd.unique(sport):
        mask = sport == sp
        cal = per_sport.get(sp, pooled)
        p_platt[mask] = cal["platt"](p0[mask])
        va = cal["vb"](p0[mask])
        lcb[mask] = np.clip(va[:, 0], 0, 1)
        w_va[mask] = np.clip(va[:, 1] - va[:, 0], 0, 1) / cal["w_va_ref"]
        p_va[mask] = np.clip(0.5 * (va[:, 0] + va[:, 1]), 0, 1)
        sc = np.sqrt(np.clip(p0[mask] * (1 - p0[mask]), 1e-4, 0.25))
        w_cqr[mask] = np.clip(2.0 * cal["Q"] * sc, 0, 1) / cal["w_cqr_ref"]
    return {"p_platt": p_platt, "p_va": p_va, "lcb_va": lcb,
            "w_va": w_va, "w_cqr": w_cqr}


def prob_metrics_block(p, y):
    return {"brier": float(brier(p, y)), "logloss": float(logloss(p, y)),
            "ece10": ece10(p, y), "n": int(len(y))}


# ---------------------------------------------------------------------------
# Multiplicity
# ---------------------------------------------------------------------------
def apply_multiplicity(tests):
    pvals = []
    for t in tests:
        pv = t.get("p")
        pvals.append(1.0 if pv is None or not np.isfinite(pv) else float(pv))
    q_bh = M.bh_adjust(pvals)
    p_holm = M.holm_adjust(pvals)
    for t, pv, qb, ph in zip(tests, pvals, q_bh, p_holm):
        t["p"] = pv
        t["bh_q"] = float(qb)
        t["holm_p"] = float(ph)
    return tests


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 S1_VA_KELLY rows
# ---------------------------------------------------------------------------
def run_frozen_eval(rows_pdf):
    log("running frozen_evaluator + blind_recompute on F3 S1_VA_KELLY staked rows ...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        if rows_pdf is None or len(rows_pdf) < 40:
            fsum["error"] = "fewer than 40 staked rows"
            return fsum, blind_summary
        pdf = rows_pdf.copy()
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", "FBQ485_F3_S1_VA_KELLY",
               "--family", "fbq485_continuous_uncertainty_shrunk_kelly",
               "--status", "discard", "--liquidity", "taker", "--stake", "dollar",
               "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if TMP_EVAL.exists():
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["variant"] = "FBQ485_F3_S1_VA_KELLY"
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split",
                                  "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                pth.unlink()
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("FBQ-485 start", "B=", B, "smoke=", SMOKE)
    if SMOKE:
        log("SMOKE run: reduced models/sample; final JSON/MD/MASTER untouched")

    # ---- Guardrail: no-overwrite of git-tracked target reports ----
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                str(pth.relative_to(ROOT))], capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked report {pth}")

    # ---------------- Historical real-vig data ----------------
    hist = load_realvig()
    n_banned = None
    log(f"real-vig hist rows={len(hist):,} sports={hist['sport'].value_counts().to_dict()} "
        f"seasons={hist['season'].value_counts().to_dict()}")
    log("translated_main_fair rows excluded by price_source filter (banned)")

    # ---------------- F1/F2 shootout ----------------
    fold_store = {}
    fold_shared = {}
    variant_rows = []
    for fold, (tr_seasons, te_season) in FOLDS.items():
        train = hist[hist["season"].isin(tr_seasons)].copy()
        test = hist[hist["season"] == te_season].copy()
        if SMOKE:
            train = train.sort_values(["date", "gid"]).iloc[::max(1, len(train) // 8000)].copy()
            test = test.sort_values(["date", "gid"]).iloc[::max(1, len(test) // 4000)].copy()
        if len(train) == 0 or len(test) == 0:
            log(f"skip fold {fold}: empty train/test")
            continue
        train_fit, cal, cut = chronological_split(train, 0.70)
        meta = {
            "sport_pool": "pooled_all_sports",
            "fold": fold, "train_seasons": list(tr_seasons), "test_season": te_season,
            "train_rows": int(len(train)), "train_fit_rows": int(len(train_fit)),
            "cal_rows": int(len(cal)), "test_rows": int(len(test)),
            "train_fit_date_max": str(train_fit["date"].max()),
            "cal_date_min": str(cal["date"].min()),
            "cal_date_max": str(cal["date"].max()),
            "test_date_min": str(test["date"].min()),
            "test_date_max": str(test["date"].max()),
            "gid_overlap": int(len(set(train["gid"]) & set(test["gid"]))),
            "chronological": bool(train_fit["date"].max() <= cal["date"].min()
                                  and cal["date"].max() < test["date"].min()),
            "train_fit_markets": int(train_fit["market"].nunique()),
            "train_fit_sports": int(train_fit["sport"].nunique()),
        }
        if meta["gid_overlap"] != 0 or not meta["chronological"]:
            raise RuntimeError(f"split violation {fold}: {meta}")
        fcols = [c for c in feature_cols()
                 if c in train_fit.columns and train_fit[c].notna().any()
                 and train_fit[c].nunique(dropna=True) > 1]
        Xf, Xc, Xt, cols = build_matrices(train_fit, cal, test, fcols)
        mf = train_fit["mkt_logit"].to_numpy(float)
        mc = cal["mkt_logit"].to_numpy(float)
        mt = test["mkt_logit"].to_numpy(float)
        yf = train_fit["y"].to_numpy(float)
        yc = cal["y"].to_numpy(float)
        yt = test["y"].to_numpy(float)
        ask_f = train_fit["ask"].to_numpy(float)
        ask_t = test["ask"].to_numpy(float)
        dates_t = test["date"].astype(str).to_numpy()
        gids_t = test["gid"].astype(str).to_numpy()
        p_mkt_t = test["p_mkt"].to_numpy(float)
        log(f"fold {fold}: train_fit={len(train_fit):,} cal={len(cal):,} test={len(test):,} "
            f"features={len(cols)} date_cut={cut}")
        fstore = {}
        for vi, variant in enumerate(VARIANTS):
            family, obj = variant.split("_", 1)
            t0 = time.time()
            try:
                p_c_raw, p_t_raw = fit_variant(family, obj, Xf, Xc, Xt, mf, mc, mt,
                                               yf, ask_f, SEED + 1000 * vi + shash(fold) % 100)
            except Exception as e:
                log(f"ERROR fit {fold} {variant}: {e}")
                traceback.print_exc()
                raise
            p_c_raw = clip01(p_c_raw)
            p_t_raw = clip01(p_t_raw)
            platt_fn, platt_meta = fit_platt(p_c_raw, yc)
            p_hat_c = clip01(platt_fn(p_c_raw))
            p_hat_t = clip01(platt_fn(p_t_raw))
            vb, va_meta = fit_venn_abers(p_c_raw, yc)
            va_t = vb(p_t_raw)
            lcb_va = np.clip(va_t[:, 0], 0.0, 1.0)
            w_va_raw = np.clip(va_t[:, 1] - va_t[:, 0], 0.0, 1.0)
            va_c = vb(p_c_raw)
            w_va_cal = np.clip(va_c[:, 1] - va_c[:, 0], 0.0, 1.0)
            pos = w_va_cal[w_va_cal > 0]
            w_va_ref = float(np.median(pos)) if len(pos) else 1.0
            w_va = w_va_raw / max(w_va_ref, 1e-9)
            w_cqr, _, _, cqr_meta = fit_cqr_width(p_hat_c, yc, p_hat_t)
            cqr_meta["w_va_ref_cal"] = w_va_ref
            cqr_meta["w_va_raw_mean"] = float(w_va_raw.mean())
            arms_f = compute_arms(p_hat_t, lcb_va, w_va, w_cqr, ask_t, yt)
            arms_point = {}
            for arm, f in arms_f.items():
                m_arm = arm_metrics(f, yt, ask_t, dates_t, gids_t, B, SEED + 2000 + vi,
                                    want_boot=False)
                arms_point[arm] = {k: m_arm[k] for k in
                                   ("n", "n_staked", "selection_rate", "mean_f_staked",
                                    "mean_f_all", "roi_post_fee", "roi_pre_fee",
                                    "log_wealth_total", "log_wealth_mean",
                                    "tail_bust_rate", "max_drawdown_daily",
                                    "hit_rate_staked", "mean_ask_staked")}
            pm_raw = prob_metrics_block(p_t_raw, yt)
            pm_hat = prob_metrics_block(p_hat_t, yt)
            fstore[variant] = {
                "p_hat_t": p_hat_t.astype(np.float32),
                "p_raw_t": p_t_raw.astype(np.float32),
                "lcb_va": lcb_va.astype(np.float32),
                "w_va": w_va.astype(np.float32),
                "w_cqr": w_cqr.astype(np.float32),
                "prob_raw": pm_raw, "prob_hat": pm_hat,
                "platt_meta": platt_meta, "va_meta": va_meta, "cqr_meta": cqr_meta,
            }
            variant_rows.append({
                "fold": fold, "variant": variant, "family": family, "objective": obj,
                "brier_raw": pm_raw["brier"], "logloss_raw": pm_raw["logloss"],
                "brier_platt": pm_hat["brier"], "logloss_platt": pm_hat["logloss"],
                "ece10_platt": pm_hat["ece10"],
                "mean_w_va_norm": float(w_va.mean()), "mean_w_cqr_norm": float(w_cqr.mean()),
                "mean_w_va_raw": float(w_va_raw.mean()),
                "mean_w_cqr_raw": cqr_meta.get("w_raw_mean"),
                "arms_point": arms_point,
            })
            log(f"  {fold} {variant}: brier={pm_hat['brier']:.5f} "
                f"ll={pm_hat['logloss']:.5f} raw_ll={pm_raw['logloss']:.5f} "
                f"wVA_n={w_va.mean():.3f} wCQR_n={w_cqr.mean():.3f} "
                f"S1_lw={arms_point['S1_VA_KELLY']['log_wealth_total']:.4f} "
                f"S1_staked={arms_point['S1_VA_KELLY']['n_staked']} "
                f"({time.time()-t0:.1f}s)")
        fold_store[fold] = fstore
        fold_shared[fold] = {
            "meta": meta, "y": yt, "ask": ask_t, "fair": p_mkt_t,
            "dates": dates_t, "gids": gids_t, "n": len(yt),
            "cols": cols,
        }

    # ---------------- Select model by pre-registered rule ----------------
    pooled_ll = {}
    for variant in VARIANTS:
        tot = 0.0
        n = 0
        for fold in fold_store:
            fstore = fold_store[fold]
            sh = fold_shared[fold]
            ll = logloss(fstore[variant]["p_hat_t"], sh["y"])
            tot += ll * sh["n"]
            n += sh["n"]
        pooled_ll[variant] = tot / max(n, 1)
    selected = min(VARIANTS, key=lambda v: (pooled_ll[v], VARIANTS.index(v)))
    log("pooled F1+F2 OOS logloss by variant:", json.dumps({k: round(v, 6) for k, v in pooled_ll.items()}))
    log("selected variant (pre-registered min pooled OOS logloss):", selected)

    # ---------------- F1/F2 tests (A: 11, C: 2, E: 1) ----------------
    tests = []
    # A: pooled F1+F2 variant vs B1 logloss improvement (11 tests)
    for variant in VARIANTS:
        if variant == B1:
            continue
        delta_rows = []
        d_date = []
        d_gid_fold = []
        fold_deltas = {}
        for fold in fold_store:
            fs = fold_store[fold]
            sh = fold_shared[fold]
            y = sh["y"]
            ll_b1 = -(y * np.log(clip01(fs[B1]["p_hat_t"]))
                      + (1 - y) * np.log(1 - clip01(fs[B1]["p_hat_t"])))
            ll_v = -(y * np.log(clip01(fs[variant]["p_hat_t"]))
                     + (1 - y) * np.log(1 - clip01(fs[variant]["p_hat_t"])))
            delta_rows.append(ll_b1 - ll_v)
            d_date.append(sh["dates"])
            d_gid_fold.append(np.char.add(np.char.add(fold + "|", sh["gids"]),
                                          np.zeros(sh["n"], dtype="U1")))
            fold_deltas[fold] = float(np.mean(ll_b1 - ll_v))
        delta = np.concatenate(delta_rows)
        dates_all = np.concatenate(d_date)
        gids_all = np.concatenate(d_gid_fold)
        ones = np.ones(len(delta))
        out = {}
        for kind, codes, off in (("date", dates_all, 0),
                                 ("date_gid", dates_all + "|" + gids_all, 11)):
            Mx = cluster_matrix(codes, [delta, ones])
            pt, dist = boot_vec(Mx, _stat_mean, B, SEED + 3000 + shash(variant) % 500 + off)
            out[kind] = {"delta": pt, "ci95": ci95(dist), "p_improve": p_le0(dist)}
        # Brier companion (point only + date CI) for record
        brier_delta = {}
        for fold in fold_store:
            fs = fold_store[fold]
            sh = fold_shared[fold]
            y = sh["y"]
            b1 = np.mean((clip01(fs[B1]["p_hat_t"]) - y) ** 2)
            vv = np.mean((clip01(fs[variant]["p_hat_t"]) - y) ** 2)
            brier_delta[fold] = float(b1 - vv)
        tests.append({
            "id": f"F1F2|pool|{variant}|logloss_improve_vs_B1",
            "family": "probability_shootout", "variant": variant,
            "metric": "logloss_delta_vs_B1", "n": int(len(delta)),
            "delta": out["date"]["delta"], "ci95_date": out["date"]["ci95"],
            "ci95_date_gid": out["date_gid"]["ci95"],
            "p": out["date"]["p_improve"], "p_date_gid": out["date_gid"]["p_improve"],
            "fold_deltas_logloss": fold_deltas,
            "fold_deltas_brier": brier_delta,
            "fold_sign_both_positive": bool(all(v > 0 for v in fold_deltas.values())),
        })

    # C: selected model S1_VA_KELLY vs B1_FLAT log-wealth improvement on F1 and F2
    for fold in fold_store:
        fs = fold_store[fold]
        sh = fold_shared[fold]
        y = sh["y"]
        ask = sh["ask"]
        dates = sh["dates"]
        gids = sh["gids"]
        z = fs[selected]
        arms = compute_arms(z["p_hat_t"], z["lcb_va"], z["w_va"], z["w_cqr"], ask, y)
        _, _, _, _, lw_s1 = arm_logwealth(arms["S1_VA_KELLY"], y, ask)
        _, _, _, _, lw_b1 = arm_logwealth(arms["B1_FLAT"], y, ask)
        delta = lw_s1 - lw_b1
        ones = np.ones(len(delta))
        out = {}
        for kind, codes, off in (("date", dates, 0), ("date_gid", dates + "|" + gids, 13)):
            Mx = cluster_matrix(codes, [delta, ones])
            pt, dist = boot_vec(Mx, _stat_mean, B, SEED + 4000 + shash(fold) % 300 + off)
            out[kind] = {"delta": pt, "ci95": ci95(dist), "p_improve": p_le0(dist)}
        tests.append({
            "id": f"{fold}|{selected}|S1_VA_KELLY_vs_B1_FLAT|log_wealth_improve",
            "family": "sizing_f1f2", "variant": selected, "fold": fold,
            "metric": "log_wealth_delta_S1_minus_B1", "n": int(len(delta)),
            "delta": out["date"]["delta"], "ci95_date": out["date"]["ci95"],
            "ci95_date_gid": out["date_gid"]["ci95"],
            "p": out["date"]["p_improve"], "p_date_gid": out["date_gid"]["p_improve"],
        })

    # E: B1 vs raw market fair logloss improvement on pooled F1+F2
    delta_rows, d_date, d_gid_fold = [], [], []
    for fold in fold_store:
        fs = fold_store[fold]
        sh = fold_shared[fold]
        y = sh["y"]
        fair = clip01(sh["fair"])
        p_b1 = clip01(fs[B1]["p_hat_t"])
        ll_b1 = -(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))
        ll_m = -(y * np.log(fair) + (1 - y) * np.log(1 - fair))
        delta_rows.append(ll_m - ll_b1)
        d_date.append(sh["dates"])
        d_gid_fold.append(np.char.add(fold + "|", sh["gids"]))
    delta = np.concatenate(delta_rows)
    dates_all = np.concatenate(d_date)
    gids_all = np.concatenate(d_gid_fold)
    ones = np.ones(len(delta))
    Mx = cluster_matrix(dates_all, [delta, ones])
    pt, dist = boot_vec(Mx, _stat_mean, B, SEED + 4500)
    tests.append({
        "id": "F1F2|pool|B1_vs_market_raw|logloss_improve",
        "family": "sanity", "variant": B1, "metric": "logloss_market_minus_B1",
        "n": int(len(delta)), "delta": pt, "ci95_date": ci95(dist),
        "p": p_le0(dist),
    })
    log(f"F1/F2 tests built: {len(tests)} (11 A + 2 C + 1 E)")

    # ---------------- F3 panels + production calibrators ----------------
    log("loading F3 panels ...")
    fwd_cal, fwd_test, n_excl_fwd = load_f3_forward()
    qtl, qtl_meta = load_f3_qtl()
    cov = f3_coverage(fwd_cal, fwd_test, qtl_meta, n_excl_fwd)
    log("F3 coverage:", json.dumps(clean(cov)))

    # production-scored calibration pool (strictly pre-Dec-2026, Nov28-29 excluded)
    nca = hist[(hist["sport"] == "NCAAB") & np.isfinite(hist["f_p_model"])].copy()
    pool_parts = [pd.DataFrame({
        "sport": nca["sport"].astype(str).to_numpy(),
        "date": nca["date"].astype(str).to_numpy(),
        "p0": nca["f_p_model"].to_numpy(float),
        "hit": nca["hit"].to_numpy(float),
    })]
    fw_pre = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    fw_pre["date"] = fw_pre["date"].astype(str)
    fw_pre = fw_pre[(fw_pre["date"] < "2026-12-01") & (~fw_pre["date"].isin(EXCL_DATES))]
    fw_pre = fw_pre[np.isfinite(fw_pre["f_p_model"]) & np.isfinite(fw_pre["hit"])].copy()
    pool_parts.append(pd.DataFrame({
        "sport": fw_pre["sport"].astype(str).to_numpy(),
        "date": fw_pre["date"].astype(str).to_numpy(),
        "p0": fw_pre["f_p_model"].to_numpy(float),
        "hit": fw_pre["hit"].to_numpy(float),
    }))
    cal_pool = pd.concat(pool_parts, ignore_index=True)
    cal_pool = cal_pool[~cal_pool["date"].isin(EXCL_DATES)].copy()
    log(f"F3 production cal pool rows={len(cal_pool):,} sports="
        f"{cal_pool['sport'].value_counts().to_dict()} "
        f"dates {cal_pool['date'].min()}..{cal_pool['date'].max()}")
    pooled_cal, sport_cal = fit_scoped_calibrators(cal_pool, min_sport=5000)
    log(f"F3 calibrators: pooled n={pooled_cal['n_cal']}, per-sport={list(sport_cal.keys())}")
    for sp, c in sport_cal.items():
        log(f"  sport {sp}: n_cal={c['n_cal']} Q={c['Q']:.4f} platt={c['platt_meta']}")

    f3_res = {}
    f3_qtl_rows = None
    for panel_name, panel in (("qtl", qtl), ("forward_legs", fwd_test)):
        if len(panel) == 0:
            continue
        panel = panel[np.isfinite(panel["p0"])].copy()
        if len(panel) == 0:
            continue
        if SMOKE:
            panel = panel.iloc[::max(1, len(panel) // 3000)].copy()
        calz = apply_scoped_calibrators(panel, pooled_cal, sport_cal)
        y = panel["hit"].to_numpy(float)
        ask = panel["ask"].to_numpy(float)
        dates = panel["date"].astype(str).to_numpy()
        gids = panel["gid"].astype(str).to_numpy()
        p0 = clip01(panel["p0"].to_numpy(float))
        prob_cols = {
            "raw_production": prob_metrics_block(p0, y),
            "platt_transferred": prob_metrics_block(calz["p_platt"], y),
            "venn_abers_mean": prob_metrics_block(calz["p_va"], y),
        }
        arms_f = compute_arms(calz["p_platt"], calz["lcb_va"], calz["w_va"],
                              calz["w_cqr"], ask, y)
        arms = {}
        for arm, f in arms_f.items():
            arms[arm] = arm_metrics(f, y, ask, dates, gids, B,
                                    SEED + 5000 + shash(panel_name + arm) % 1000,
                                    want_boot=True, want_mdd_boot=(arm in
                                                                   ("S1_VA_KELLY", "B2_BINARY_LCB", "S2_CQR_KELLY", "B1_FLAT")))
        # paired tests on primary qtl panel
        if panel_name == "qtl":
            # B: 8 positivity tests (ROI and log-wealth per arm)
            for arm in SIZING_ARMS:
                a = arms[arm]
                tests.append({
                    "id": f"F3|qtl|{arm}|roi_post_fee_gt0",
                    "family": "f3_sizing", "arm": arm, "metric": "roi_post_fee",
                    "n": int(a["n"]), "n_staked": int(a["n_staked"]),
                    "point": a["roi_post_fee"],
                    "ci95_date": a["roi_ci95_date"],
                    "ci95_date_gid": a["roi_ci95_date_gid"],
                    "p": (1.0 if a["p_roi_le0_date"] is None
                          else float(a["p_roi_le0_date"])),
                    "p_date_gid": a["p_roi_le0_date_gid"],
                })
                tests.append({
                    "id": f"F3|qtl|{arm}|log_wealth_gt0",
                    "family": "f3_sizing", "arm": arm, "metric": "log_wealth_mean",
                    "n": int(a["n"]), "n_staked": int(a["n_staked"]),
                    "point": a["log_wealth_mean"],
                    "log_wealth_total": a["log_wealth_total"],
                    "ci95_date": a["logwealth_ci95_date"],
                    "ci95_date_gid": a["logwealth_ci95_date_gid"],
                    "p": (1.0 if a["p_logwealth_le0_date"] is None
                          else float(a["p_logwealth_le0_date"])),
                    "p_date_gid": a["p_logwealth_le0_date_gid"],
                })
            # D1: tail-bust rate reduction S1 vs B2
            f_s1 = arms_f["S1_VA_KELLY"]
            f_b2 = arms_f["B2_BINARY_LCB"]
            st_s1 = f_s1 > 0
            st_b2 = f_b2 > 0
            num_s1 = (st_s1 & (y == 0) & (ask >= ASK_TAIL)).astype(float)
            num_b2 = (st_b2 & (y == 0) & (ask >= ASK_TAIL)).astype(float)
            rate_s1 = float(num_s1.sum() / st_s1.sum()) if st_s1.sum() > 0 else None
            rate_b2 = float(num_b2.sum() / st_b2.sum()) if st_b2.sum() > 0 else None
            tb_res = None
            if st_s1.sum() > 0 and st_b2.sum() > 0:
                out_tb = {}
                for kind, codes, off in (("date", dates, 0),
                                         ("date_gid", dates + "|" + gids, 19)):
                    Ma = cluster_matrix(codes, [num_s1, st_s1.astype(float)])
                    Mb = cluster_matrix(codes, [num_b2, st_b2.astype(float)])
                    pt, dist = boot_pair(
                        Ma, Mb,
                        lambda Sa, Sb: _stat_ratio(Sa) - _stat_ratio(Sb),
                        B, SEED + 6000 + off)
                    out_tb[kind] = {"delta_s1_minus_b2": pt, "ci95": ci95(dist),
                                    "p_not_lower": p_ge0(dist)}
                tb_res = out_tb
                p_tb = out_tb["date"]["p_not_lower"]
                d_tb = out_tb["date"]["delta_s1_minus_b2"]
            else:
                p_tb, d_tb = 1.0, None
            tests.append({
                "id": "F3|qtl|S1_VA_KELLY_vs_B2_BINARY_LCB|tail_bust_rate_reduction",
                "family": "deployable_fix", "metric": "tail_bust_rate_diff",
                "n": int(len(y)),
                "tail_bust_rate_S1": rate_s1, "tail_bust_rate_B2": rate_b2,
                "delta_s1_minus_b2": d_tb,
                "ci95_date": tb_res["date"]["ci95"] if tb_res else None,
                "ci95_date_gid": tb_res["date_gid"]["ci95"] if tb_res else None,
                "p": float(p_tb) if p_tb is not None else 1.0,
                "p_improve_direction": "lower tail-bust rate (delta<0)",
            })
            # D2: max drawdown daily reduction S1 vs B2 (paired date|gid cluster boot)
            mdd_a = arms["S1_VA_KELLY"].get("mdd_boot")
            mdd_b = arms["B2_BINARY_LCB"].get("mdd_boot")
            if mdd_a and mdd_b and mdd_a["C"] == mdd_b["C"]:
                mdd_res = mdd_paired_test(mdd_a, mdd_b)
                p_mdd = mdd_res["p_not_improved"]
                dd_s1 = arms["S1_VA_KELLY"]["max_drawdown_daily"]
                dd_b2 = arms["B2_BINARY_LCB"]["max_drawdown_daily"]
                mdd_out = {
                    "max_drawdown_S1": dd_s1, "max_drawdown_B2": dd_b2,
                    "delta_b2_minus_s1": mdd_res["delta_b_minus_a"],
                    "ci95_pair_boot": mdd_res["ci95"],
                    "p_not_improved": p_mdd,
                }
            else:
                p_mdd = 1.0
                mdd_out = {"max_drawdown_S1": arms["S1_VA_KELLY"]["max_drawdown_daily"],
                           "max_drawdown_B2": arms["B2_BINARY_LCB"]["max_drawdown_daily"]}
            tests.append({
                "id": "F3|qtl|S1_VA_KELLY_vs_B2_BINARY_LCB|max_drawdown_reduction",
                "family": "deployable_fix", "metric": "max_drawdown_daily_diff",
                "n": int(len(y)), **mdd_out,
                "p": float(p_mdd) if p_mdd is not None else 1.0,
                "p_improve_direction": "lower max drawdown (delta>0 is reduction)",
            })
            # rows for frozen evaluator: staked S1 rows
            st = arms_f["S1_VA_KELLY"] > 0
            if st.sum() >= 40:
                f3_qtl_rows = pd.DataFrame({
                    "outcome": y[st].astype(int),
                    "p_market": ask[st],
                    "p_model": calz["p_platt"][st],
                    "date": dates[st],
                    "gid": gids[st],
                    "split": "F3_OOS",
                })
            # store detailed per-row arrays for report? keep compact only
        f3_res[panel_name] = {
            "meta": qtl_meta if panel_name == "qtl" else {
                "n": int(len(panel)),
                "n_et_dates": int(panel["date"].nunique()),
                "date_min": str(panel["date"].min()),
                "date_max": str(panel["date"].max()),
                "sports": {k: int(v) for k, v in panel["sport"].value_counts().to_dict().items()},
            },
            "prob_cols": prob_cols,
            "arms": {arm: {k: v for k, v in arms[arm].items() if k != "mdd_boot"}
                     for arm in arms},
            "cal_scope": {
                "pooled_n_cal": pooled_cal["n_cal"],
                "per_sport": {sp: c["n_cal"] for sp, c in sport_cal.items()},
                "Q_pooled": pooled_cal["Q"],
                "platt_pooled": pooled_cal["platt_meta"],
            },
            "spread_gate": True,
        }
        log(f"F3 {panel_name}: n={len(panel):,} dates={panel['date'].nunique()} "
            f"brier raw={prob_cols['raw_production']['brier']:.4f} "
            f"platt={prob_cols['platt_transferred']['brier']:.4f} | "
            + " ".join(f"{arm}: n_staked={arms[arm]['n_staked']} "
                       f"roi={arms[arm]['roi_post_fee']} lw={arms[arm]['log_wealth_mean']}"
                       for arm in SIZING_ARMS))

    # ---------------- Multiplicity over <=24 pre-registered tests ----------------
    apply_multiplicity(tests)
    n_bh = int(sum(t["bh_q"] <= 0.05 for t in tests))
    n_holm = int(sum(t["holm_p"] <= 0.05 for t in tests))
    log(f"multiplicity: n_tests={len(tests)} BH<=0.05={n_bh} Holm<=0.05={n_holm}")

    # ---------------- Gates ----------------
    prob_variant_pass = []
    for t in tests:
        if t["family"] == "probability_shootout" and t["bh_q"] <= 0.05:
            if (t.get("delta") or 0) > 0 and t.get("fold_sign_both_positive"):
                prob_variant_pass.append(t["variant"])
    lw_f1f2_pass = all(
        any(t["family"] == "sizing_f1f2" and t.get("fold") == f
            and t["bh_q"] <= 0.05 and (t.get("delta") or 0) > 0 for t in tests)
        for f in ("F1", "F2")
    )
    beats_b1_f1f2 = bool(prob_variant_pass or lw_f1f2_pass)

    def _f3_arm_positive_q(arm):
        tr = next((t for t in tests if t["id"] == f"F3|qtl|{arm}|roi_post_fee_gt0"), None)
        tl = next((t for t in tests if t["id"] == f"F3|qtl|{arm}|log_wealth_gt0"), None)
        if not tr or not tl:
            return False, {}
        roi_ok = (tr["bh_q"] <= 0.05 and tr["p"] <= 0.05
                  and (tr["point"] or -1) > 0
                  and tr["ci95_date"] and tr["ci95_date"][0] is not None and tr["ci95_date"][0] > 0
                  and tr["ci95_date_gid"] and tr["ci95_date_gid"][0] is not None
                  and tr["ci95_date_gid"][0] > 0)
        lw_ok = (tl["bh_q"] <= 0.05 and tl["p"] <= 0.05
                 and (tl["point"] or -1) > 0
                 and tl["ci95_date"] and tl["ci95_date"][0] is not None and tl["ci95_date"][0] > 0
                 and tl["ci95_date_gid"] and tl["ci95_date_gid"][0] is not None
                 and tl["ci95_date_gid"][0] > 0)
        return bool(roi_ok and lw_ok), {"roi_ok": roi_ok, "logwealth_ok": lw_ok,
                                        "roi_q": tr["bh_q"], "lw_q": tl["bh_q"]}

    f3_positive_arms = {}
    for arm in ("S1_VA_KELLY", "S2_CQR_KELLY"):
        ok, detail = _f3_arm_positive_q(arm)
        f3_positive_arms[arm] = {"pass": ok, **detail}
    f3_ok = any(v["pass"] for v in f3_positive_arms.values())

    t_tb = next(t for t in tests if t["id"].endswith("tail_bust_rate_reduction"))
    t_mdd = next(t for t in tests if t["id"].endswith("max_drawdown_reduction"))
    d_tb_pass = bool(t_tb["bh_q"] <= 0.05 and t_tb["p"] <= 0.05
                     and t_tb.get("delta_s1_minus_b2") is not None
                     and t_tb["delta_s1_minus_b2"] < 0)
    d_mdd_pass = bool(t_mdd["bh_q"] <= 0.05 and t_mdd["p"] <= 0.05
                      and (t_mdd.get("delta_b2_minus_s1") or 0) > 0)

    edge = bool(beats_b1_f1f2 and f3_ok)
    deployable_fix = bool(beats_b1_f1f2 or d_tb_pass or d_mdd_pass)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    confidence = "high" if verdict == "NO EDGE" else "moderate"
    gates = {
        "edge": {
            "pass": edge,
            "requirement": ("Beats B1 on F1 & F2 OOS Brier/log-loss or log-wealth growth "
                            "(BH q<=0.05) AND strictly positive net-of-fee real-ask ROI "
                            "and log-wealth growth on Dec-2026 F3 (game- and date-clustered "
                            "95% CI >0, BH q<=0.05)."),
            "beats_b1_f1f2": beats_b1_f1f2,
            "prob_variants_passing": prob_variant_pass,
            "lw_f1f2_pass": lw_f1f2_pass,
            "f3_positive_arms": f3_positive_arms,
            "f3_ok": f3_ok,
        },
        "deployable": {
            "pass": deployable_fix,
            "requirement": ("Beats B1 on F1 & F2 OOS Brier/log-loss or log-wealth growth, "
                            "OR reduces max drawdown / tail-bust rate vs binary LCB B2, "
                            "with BH q<=0.05."),
            "beats_b1_f1f2": beats_b1_f1f2,
            "tail_bust_reduction_pass": d_tb_pass,
            "max_drawdown_reduction_pass": d_mdd_pass,
        },
    }
    log(f"GATES: edge={edge} deployable_fix={deployable_fix} verdict={verdict}")

    # ---------------- Auxiliary maker AS audit (no maker ROI/EDGE claim) ----------------
    maker_audit = None
    try:
        sd = M.standardize_shadow_cache(SHADOW_SIM)
        aux = {"n": int(len(sd)), "n_dates": int(sd["slate_date"].nunique()),
               "date_min": str(sd["slate_date"].min()),
               "date_max": str(sd["slate_date"].max()), "bands": {}}
        for lo, hi, bn in ((0.40, 0.65, "40_65"), (0.65, 0.90, "65_90")):
            sub = sd[(sd["ask"] >= lo) & (sd["ask"] <= hi)]
            row = {}
            for tag, lc, fc in (("bid", "L_bid", "fill_bid"),
                                ("bid1c", "L_1c", "fill_1c")):
                st = M.cell_stats(sub, lc, fc, B=min(B, 1000), seed=SEED + int(lo * 100))
                if not st or "point" not in st:
                    continue
                p, d = st["point"], st.get("ci_date") or {}
                av_all = p.get("adverse_vs_all")
                av_unf = p.get("adverse_vs_unfilled")
                raw_ci = d.get("adverse_vs_unfilled")
                ci_ok = (isinstance(raw_ci, (list, tuple)) and len(raw_ci) == 2
                         and all(x is not None and np.isfinite(x) for x in raw_ci))
                row[tag] = {
                    "n": p.get("n"), "n_fill": p.get("n_fill"),
                    "fill_rate": p.get("fill_rate"),
                    "adverse_vs_all_pp": None if av_all is None else 100.0 * float(av_all),
                    "adverse_vs_unfilled_pp": None if av_unf is None else 100.0 * float(av_unf),
                    "adverse_vs_unfilled_ci95_date_pp":
                        [100.0 * float(x) for x in raw_ci] if ci_ok else None,
                }
            aux["bands"][bn] = row
        aux["note"] = ("FBQ-400 sanctioned fill-conditional adverse-selection audit via "
                       "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; "
                       "auxiliary reference only, NO maker ROI/EDGE claim is made.")
        maker_audit = aux
        log("maker AS audit:", json.dumps(clean(aux["bands"])))
    except Exception as e:
        log(f"maker audit skipped: {e}")
        maker_audit = {"error": str(e)}

    # ---------------- Frozen evaluator + blind recompute ----------------
    frozen_sum, blind_sum = run_frozen_eval(f3_qtl_rows)

    # ---------------- Strongest counterargument ----------------
    f3arms = f3_res.get("qtl", {}).get("arms", {})
    counter = {
        "claim": ("Continuous epistemic-width Kelly shrinkage only works by starving "
                  "volume or by concentrating on overconfident favorite legs, and any "
                  "F1/F2 model gain does not transfer to Dec-2026 F3 real asks."),
        "f3_arm_selection_rate": {arm: f3arms.get(arm, {}).get("selection_rate")
                                  for arm in SIZING_ARMS},
        "f3_arm_n_staked": {arm: f3arms.get(arm, {}).get("n_staked")
                            for arm in SIZING_ARMS},
        "f3_arm_tail_bust_rate": {arm: f3arms.get(arm, {}).get("tail_bust_rate")
                                  for arm in SIZING_ARMS},
        "f3_arm_max_drawdown_daily": {arm: f3arms.get(arm, {}).get("max_drawdown_daily")
                                      for arm in SIZING_ARMS},
        "f1f2_arms_point_selected": {
            fold: next((r["arms_point"] for r in variant_rows
                        if r["fold"] == fold and r["variant"] == selected), None)
            for fold in fold_store
        },
        "transfer_limitation": ("F1/F2 models use fs_parlay_legs features not present "
                                "at Dec-2026 quote time; F3 applies transferred "
                                "production-model calibrators (model_p / f_p_model) "
                                "with the same sizing arms."),
    }

    # ---------------- Payload ----------------
    payload = {
        "study_id": STUDY,
        "title": ("Continuous Epistemic-Width Shrunk Kelly & Differentiable Log-Wealth "
                  "Residual-over-Market-Logit ML Shootout"),
        "parent": "FBQ-449 Child #1",
        "verdict": verdict,
        "edge": edge,
        "deployable_fix": deployable_fix,
        "confidence": confidence,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "metadata": {
            "folds": {
                "F1": {"train_seasons": ["2023-24"], "test_season": "2024-25"},
                "F2": {"train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26"},
                "F3": {"train": "pre-Dec-2026 production-scored rows "
                                "(NCAAB hist + forward pre-Dec; Nov 28-29 excluded)",
                       "test": "Dec-2026 real Kalshi asks (quote_time_log + results.jsonl)",
                       "n_excl_nov28_29_forward": n_excl_fwd},
            },
            "variants": VARIANTS,
            "baseline_B1": B1,
            "sizing_arms": SIZING_ARMS,
            "selected_variant_rule": "min pooled F1+F2 OOS Platt-calibrated logloss",
            "selected_variant": selected,
            "pooled_oos_logloss_platt": pooled_ll,
            "fold_meta": {f: fold_shared[f]["meta"] for f in fold_shared},
        },
        "config": {
            "residual_structure": "logit(p_hat) = logit(p_mkt) + f_theta(x)",
            "families": FAMILIES,
            "objectives": OBJECTIVES,
            "tail_penalty": TAIL_PENALTY,
            "ask_tail_threshold": ASK_TAIL,
            "kelly_surrogate_s_max": S_MAX,
            "sizing_kappa": SIZING_KAPPA,
            "sizing_c_penalty_normalized": SIZING_CPEN,
            "width_normalization": "w_i / median(calibration-split absolute interval width); "
                                   "raw widths reported alongside normalized widths",
            "sizing_f_max": SIZING_FMAX,
            "flat_f0": FLAT_F0,
            "alpha_interval": ALPHA_INTERVAL,
            "bootstrap_B": B,
            "pre_registered_tests": len(tests),
            "cluster_bootstrap": "date and date|gid clustered 95% CIs",
            "fees": "taker ceil(0.07*p*(1-p)*100)/100; maker ceil(0.0175*p*(1-p)*100)/100",
            "chronological_split": "first 70% train dates -> train_fit, last 30% -> cal; "
                                   "next season strictly OOS",
        },
        "validation_guardrails": {
            "synthetic_ask_ban": ("translated_main_fair (fair == ask) excluded from every "
                                  "ROI/EDGE number; historical asks are real-vig "
                                  "consensus_main/book_contract/book_game_contract "
                                  "(ask > fair, fair_yes+fair_no == 1); F3 asks are real "
                                  "Kalshi asks"),
            "et_slate_date_rule": ("every UTC timestamp converted with "
                                   "tz_convert('America/New_York') before date use; "
                                   "no [:10] slicing of raw UTC"),
            "f3_coverage": cov,
            "sqlite_usage": "NONE (no *.db opened)",
            "maker_claims": ("no maker ROI/EDGE claim; FBQ-400 maker_fill_simulator.py "
                             "audit on fbq404_work/shadow_sim.parquet reported as "
                             "auxiliary fill-conditional adverse-selection reference"),
            "no_live_orders_or_bets": True,
            "no_git_push": True,
            "disk_hygiene": "no raw prediction dumps persisted; temp frozen-eval files deleted",
        },
        "f3_coverage": cov,
        "f3_qtl_meta": qtl_meta,
        "f1f2_probability_shootout": variant_rows,
        "f1f2_sizing_selected_variant": selected,
        "f3_panels": f3_res,
        "multiplicity": {
            "n_tests": len(tests),
            "n_bh_q_le_05": n_bh,
            "n_holm_p_le_05": n_holm,
            "tests": tests,
        },
        "gates": gates,
        "strongest_counterargument": counter,
        "maker_as_audit": maker_audit,
        "frozen_evaluator": frozen_sum,
        "blind_recompute": blind_sum,
        "artifacts": {
            "script": f"{STEM}.py", "json": f"{STEM}.json", "md": f"{STEM}.md",
            "raw_prediction_dumps": "none persisted (deleted/no dump policy)",
        },
    }

    if SMOKE:
        log("SMOKE run complete; not writing final artifacts. verdict=", verdict)
        log("smoke tests summary: " + json.dumps(
            [{"id": t["id"], "p": round(t["p"], 4), "delta": t.get("delta")}
             for t in tests], default=str)[:2000])
        return payload

    OUT_JSON.write_text(json.dumps(clean(payload), indent=2, allow_nan=False), encoding="utf-8")
    log("wrote", OUT_JSON.name)
    write_md(payload)
    log("wrote", OUT_MD.name)
    append_master_findings(payload)
    log("done verdict=", verdict)
    return payload


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def fmt_pct(v):
    return "n/a" if v is None else f"{100.0 * v:.2f}%"


def fmt_ci(ci, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    if pct:
        return f"[{100.0*ci[0]:.2f}%, {100.0*ci[1]:.2f}%]"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def write_md(p):
    L = []
    A = L.append
    A(f"# FBQ-485 — Continuous Epistemic-Width Shrunk Kelly & Differentiable "
      f"Log-Wealth Residual-over-Market-Logit ML Shootout\n")
    A(f"**Verdict: {p['verdict']}** | `EDGE={p['edge']}`, "
      f"`DEPLOYABLE_FIX={p['deployable_fix']}` | **Confidence: "
      f"{p['confidence'].upper()}** | B={p['config']['bootstrap_B']} date/date|gid "
      f"clustered bootstrap; BH q + Holm p over {p['multiplicity']['n_tests']} "
      f"pre-registered tests (BH<=0.05: {p['multiplicity']['n_bh_q_le_05']}, "
      f"Holm<=0.05: {p['multiplicity']['n_holm_p_le_05']})\n")

    ca = p["strongest_counterargument"]
    A("## 0. Strongest counterargument, tested head-on\n")
    A(f"**Claim:** {ca['claim']}\n")
    A("- F3 selection/staked counts by arm: " + ", ".join(
        f"{arm}=n_staked {ca['f3_arm_n_staked'].get(arm)} "
        f"(sel {fmt_pct(ca['f3_arm_selection_rate'].get(arm))}, "
        f"tail-bust {fmt_pct(ca['f3_arm_tail_bust_rate'].get(arm))}, "
        f"MDD {ca['f3_arm_max_drawdown_daily'].get(arm)})" for arm in SIZING_ARMS) + ".")
    A(f"- Transfer limitation: {ca['transfer_limitation']}\n")

    A("## 1. Data, splits, guardrail compliance\n")
    A("| Item | Value |\n|---|---|")
    md = p["metadata"]
    A(f"| F1 | train 2023-24 -> test 2024-25 (pooled 4 sports; NCAAB absent in 2023-24) |")
    A(f"| F2 | train 2023-24+2024-25 -> test 2025-26 |")
    A(f"| F3 train | {md['folds']['F3']['train']} |")
    A(f"| F3 test | {md['folds']['F3']['test']} |")
    A(f"| n_excluded Nov 28-29 (forward legs) | {md['folds']['F3']['n_excl_nov28_29_forward']} |")
    g = p["validation_guardrails"]
    A(f"| Synthetic-ask ban | {g['synthetic_ask_ban']} |")
    A(f"| ET slate dates | {g['et_slate_date_rule']} |")
    A(f"| Fees | {g['fees']} |")
    A(f"| Bootstrap | {g['cluster_bootstrap']}, B={p['config']['bootstrap_B']} |")
    A(f"| SQLite | {g['sqlite_usage']} |")
    A(f"| Maker | {g['maker_claims']} |")
    A("")
    cov = p["f3_coverage"]
    A("### F3 coverage (CoS-064 guardrail 2)\n")
    A("| Source | ET dates | legs/tickers | range |\n|---|---:|---:|---|")
    A(f"| quote_time_log (spread<=0.05, T-60m entry) | {cov['quote_time_log_et_dates']} | "
      f"{cov['quote_time_log_ticker_sides']} | {cov['quote_time_log_date_min']}.."
      f"{cov['quote_time_log_date_max']} |")
    A(f"| results.jsonl settled (UTC->ET) | {cov['results_jsonl_dec_et_settle_dates']} | "
      f"{cov['results_jsonl_dec_tickers']} | {cov['results_jsonl_dec_et_min']}.."
      f"{cov['results_jsonl_dec_et_max']} |")
    A(f"| fs_parlay_forward_legs Dec | {cov['forward_legs_dec_et_dates']} | "
      f"{cov['forward_legs_dec_legs']} | {cov['forward_legs_dec_date_min']}.."
      f"{cov['forward_legs_dec_date_max']} |")
    A(f"| **Gate (15+ dates AND 23k+ legs)** | dates={cov['gate_15plus_dates']} "
      f"legs={cov['gate_23k_plus_legs']} | **{cov['guardrail2_pass']}** | |\n")

    A("## 2. F1/F2 residual-logit ML shootout (pooled 4 sports, OOS Platt-calibrated)\n")
    A("All models are residual-over-market-logit `logit(p_hat)=logit(p_mkt)+f_theta(x)` "
      "trained on train_fit, Platt/Venn-Abers/CQR calibrated on the chronological cal "
      "split, evaluated strictly OOS on the next season. `B1 = LGBM_BCE`.\n")
    rows = p["f1f2_probability_shootout"]
    A("| Fold | Variant | Brier (Platt) | LogLoss (Platt) | LogLoss raw | ECE10 | "
      "mean wVA raw | mean wVA norm | mean wCQR raw | S1 log-wealth | S1 n_staked | S1 ROI |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in rows:
        ap = r["arms_point"]["S1_VA_KELLY"]
        ece_v = r['ece10_platt'] if r['ece10_platt'] is not None else float('nan')
        wcqr_raw = r.get('mean_w_cqr_raw')
        wcqr_s = "n/a" if wcqr_raw is None else f"{wcqr_raw:.4f}"
        A(f"| {r['fold']} | {r['variant']} | {r['brier_platt']:.5f} | "
          f"{r['logloss_platt']:.5f} | {r['logloss_raw']:.5f} | "
          f"{ece_v:.5f} | "
          f"{r['mean_w_va_raw']:.4f} | {r['mean_w_va_norm']:.3f} | {wcqr_s} | "
          f"{ap['log_wealth_total']:.5f} | {ap['n_staked']} | "
          f"{fmt_pct(ap['roi_post_fee'])} |")
    A("")
    A(f"Pre-registered selection rule (min pooled F1+F2 OOS Platt log-loss) selected "
      f"**{p['f1f2_sizing_selected_variant']}**.\n")
    A("Pooled F1+F2 OOS log-loss by variant:\n")
    A("| Variant | LogLoss (Platt) |")
    A("|---|---:|")
    for v, ll in p["metadata"]["pooled_oos_logloss_platt"].items():
        A(f"| {v} | {ll:.6f} |")
    A("")

    A("## 3. F1/F2 sizing (selected model, OOS test season): arms point estimates\n")
    A("| Fold | Arm | n_staked | sel rate | ROI post-fee | log-wealth total | "
      "tail-bust rate | MDD daily |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for fold, arms in ca["f1f2_arms_point_selected"].items():
        if not arms:
            continue
        for arm in SIZING_ARMS:
            a = arms.get(arm, {})
            lwt = a.get("log_wealth_total")
            mdd = a.get("max_drawdown_daily")
            lwt_s = "" if lwt is None else f"{lwt:.5f}"
            mdd_s = "" if mdd is None else f"{mdd:.5f}"
            A(f"| {fold} | {arm} | {a.get('n_staked')} | "
              f"{fmt_pct(a.get('selection_rate'))} | {fmt_pct(a.get('roi_post_fee'))} | "
              f"{lwt_s} | {fmt_pct(a.get('tail_bust_rate'))} | {mdd_s} |")
    A("")

    A("## 4. Dec-2026 F3 real Kalshi asks (primary quote_time_log T-60m panel)\n")
    q = p["f3_panels"].get("qtl", {})
    A(f"Panel: n={q.get('meta', {}).get('n_ticker_side')} ticker-sides, "
      f"{q.get('meta', {}).get('n_et_dates')} ET dates, "
      f"sports={q.get('meta', {}).get('sports')}; real Kalshi bid/ask spread<=0.05; "
      f"Platt/Venn-Abers/CQR transferred from pre-Dec-2026 production-scored rows "
      f"(pooled n={q.get('cal_scope', {}).get('pooled_n_cal')}, "
      f"per-sport={q.get('cal_scope', {}).get('per_sport')}).\n")
    A("| Arm | n_staked | sel rate | ROI post-fee (date CI) | ROI gid CI | "
      "p(ROI<=0) | log-wealth mean (date CI) | log-wealth total | tail-bust | MDD daily |")
    A("|---|---:|---:|---|---|---:|---|---:|---:|---:|")
    for arm in SIZING_ARMS:
        a = q.get("arms", {}).get(arm, {})
        p_le0_v = a.get("p_roi_le0_date")
        lw_mean = a.get("log_wealth_mean")
        lw_tot = a.get("log_wealth_total")
        mdd = a.get("max_drawdown_daily")
        p_s = "" if p_le0_v is None else f"{p_le0_v:.4f}"
        lw_s = "" if lw_mean is None else f"{lw_mean:.5f}"
        lwt_s = "" if lw_tot is None else f"{lw_tot:.4f}"
        mdd_s = "" if mdd is None else f"{mdd:.5f}"
        A(f"| {arm} | {a.get('n_staked')} | {fmt_pct(a.get('selection_rate'))} | "
          f"{fmt_pct(a.get('roi_post_fee'))} {fmt_ci(a.get('roi_ci95_date'), pct=True)} | "
          f"{fmt_ci(a.get('roi_ci95_date_gid'), pct=True)} | {p_s} | "
          f"{lw_s} {fmt_ci(a.get('logwealth_ci95_date'))} | {lwt_s} | "
          f"{fmt_pct(a.get('tail_bust_rate'))} | {mdd_s} |")
    A("")
    A("Production-model calibration on F3 qtl (real Kalshi asks):")
    A("| Score | Brier | LogLoss | ECE10 | n |\n|---|---:|---:|---:|---:|")
    for k, v in q.get("prob_cols", {}).items():
        A(f"| {k} | {v['brier']:.5f} | {v['logloss']:.5f} | "
          f"{v['ece10'] if v['ece10'] is not None else float('nan'):.5f} | {v['n']} |")
    A("")
    if "forward_legs" in p["f3_panels"]:
        f = p["f3_panels"]["forward_legs"]
        A("### F3 secondary panel: fs_parlay_forward_legs Dec-2026 real Kalshi asks\n")
        A(f"n={f['meta']['n']}, ET dates={f['meta']['n_et_dates']}, "
          f"range {f['meta']['date_min']}..{f['meta']['date_max']}, "
          f"sports={f['meta']['sports']}.\n")
        A("| Score | Brier | LogLoss | n |\n|---|---:|---:|---:|")
        for k, v in f["prob_cols"].items():
            A(f"| {k} | {v['brier']:.5f} | {v['logloss']:.5f} | {v['n']} |")
        A("")
        A("| Arm | n_staked | sel rate | ROI post-fee | log-wealth total | tail-bust |")
        A("|---|---:|---:|---:|---:|---:|")
        for arm in SIZING_ARMS:
            a = f["arms"].get(arm, {})
            lwt = a.get("log_wealth_total")
            lwt_s = "" if lwt is None else f"{lwt:.4f}"
            A(f"| {arm} | {a.get('n_staked')} | {fmt_pct(a.get('selection_rate'))} | "
              f"{fmt_pct(a.get('roi_post_fee'))} | {lwt_s} | "
              f"{fmt_pct(a.get('tail_bust_rate'))} |")
        A("")

    A("## 5. Pre-registered multiplicity tests (24 tests max)\n")
    m = p["multiplicity"]
    A(f"- Tests: **{m['n_tests']}**; BH q<=0.05: **{m['n_bh_q_le_05']}**; "
      f"Holm p<=0.05: **{m['n_holm_p_le_05']}**.\n")
    A("| Test ID | Family | n | point/delta | p | BH q | Holm p |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for t in m["tests"]:
        pt = t.get("point", t.get("delta"))
        A(f"| {t['id']} | {t['family']} | {t.get('n')} | "
          f"{'' if pt is None else f'{pt:.5f}'} | {t['p']:.4g} | "
          f"{t['bh_q']:.4g} | {t['holm_p']:.4g} |")
    A("")

    A("## 6. Gates\n")
    ge = p["gates"]["edge"]
    gd = p["gates"]["deployable"]
    A(f"### EDGE gate -> **{'PASS' if ge['pass'] else 'FAIL'}**\n")
    A(f"- Requirement: {ge['requirement']}")
    A(f"- Beats B1 on F1 & F2: {ge['beats_b1_f1f2']} "
      f"(variants={ge['prob_variants_passing']}, lw_f1f2={ge['lw_f1f2_pass']})")
    A(f"- F3 positive arms: {json.dumps(clean(ge['f3_positive_arms']))}\n")
    A(f"### DEPLOYABLE FIX gate -> **{'PASS' if gd['pass'] else 'FAIL'}**\n")
    A(f"- Requirement: {gd['requirement']}")
    A(f"- beats_b1_f1f2={gd['beats_b1_f1f2']}, tail_bust_reduction="
      f"{gd['tail_bust_reduction_pass']}, max_drawdown_reduction="
      f"{gd['max_drawdown_reduction_pass']}\n")

    A("## 7. Auxiliary: sanctioned fill-conditional maker adverse-selection audit\n")
    ma = p.get("maker_as_audit") or {}
    if "bands" in ma:
        A(f"`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: n={ma['n']}, "
          f"dates={ma['n_dates']} ({ma['date_min']}..{ma['date_max']}). "
          f"{ma['note']}\n")
        A("| Ask band | Variant | n | n_fill | fill rate | AS vs all (pp) | "
          "AS vs unfilled (pp) | AS vs unfilled date 95% CI (pp) |")
        A("|---|---|---:|---:|---:|---:|---:|---|")
        for bn, row in ma["bands"].items():
            for tag, v in row.items():
                av_all = v.get("adverse_vs_all_pp")
                av_unf = v.get("adverse_vs_unfilled_pp")
                av_all_s = "" if av_all is None else f"{av_all:.2f}"
                av_unf_s = "" if av_unf is None else f"{av_unf:.2f}"
                A(f"| {bn} | {tag} | {v.get('n')} | {v.get('n_fill')} | "
                  f"{fmt_pct(v.get('fill_rate'))} | {av_all_s} | {av_unf_s} | "
                  f"{fmt_ci(v.get('adverse_vs_unfilled_ci95_date_pp'))} |")
        A("")
    else:
        A(f"Maker audit unavailable: {ma}\n")

    A("## 8. Frozen evaluator + blind recompute\n")
    A(f"- frozen_evaluator: `{json.dumps(clean(p.get('frozen_evaluator')))[:1200]}`")
    A(f"- blind_recompute: `{json.dumps(clean(p.get('blind_recompute')))[:1200]}`\n")

    A("## 9. Why it missed / Next hypothesis\n")
    if p["verdict"] == "NO EDGE":
        A("- **Why it missed:** "
          + ("No residual-logit model family/objective beat the LightGBM BCE B1 baseline on "
             "F1 & F2 OOS probability with BH q<=0.05, " if not ge["beats_b1_f1f2"] else
             "A model beat B1 on F1 & F2, ")
          + ("and no continuous uncertainty-shrunk sizing arm delivered strictly positive "
             "net-of-fee real-ask ROI and log-wealth on Dec-2026 F3 with both game- and "
             "date-clustered 95% CIs > 0 and BH q<=0.05." if not ge["f3_ok"] else
             "but the F3 positivity gate still failed."))
        A("- **Next hypothesis:** try (a) sizing only where the residual-logit ML model "
          "has a transferable feature set at quote time (reconstruct F3 features from "
          "fs_nba_base/fs_nhl_dataset/fs_ncaab_features + quote_time_log), and "
          "(b) per-sport Kelly shrinkage on maker bids via the sanctioned "
          "maker_fill_simulator adverse-selection penalty rather than taker asks.")
    else:
        A("- Deployable improvement found; validate on an independent forward window "
          "and with blind_recompute before any live wiring.")
    A("")

    A("## 10. Artifacts\n")
    A(f"- Script: `{p['artifacts']['script']}`")
    A(f"- Metrics JSON: `{p['artifacts']['json']}`")
    A(f"- Report: `{p['artifacts']['md']}`")
    A("- Raw prediction dumps: none persisted (disk hygiene policy).")
    A("- No live wiring, no API/orders/bets, no secrets, no git push.\n")

    OUT_MD.write_text("\n".join(L), encoding="utf-8")


_BLOCK_RE = re.compile(r"\n*## FBQ-485 verified summary\n.*?(?=\n## |\Z)", re.S)


def summary_lines(p):
    cov = p["f3_coverage"]
    ge = p["gates"]["edge"]
    gd = p["gates"]["deployable"]
    m = p["multiplicity"]
    q = p["f3_panels"].get("qtl", {}).get("arms", {})
    s1 = q.get("S1_VA_KELLY", {})
    b2 = q.get("B2_BINARY_LCB", {})
    b1f = q.get("B1_FLAT", {})
    return [
        f"Verdict: **{p['verdict']}** (EDGE={p['edge']}, DEPLOYABLE_FIX={p['deployable_fix']}; "
        f"F3 coverage gate dates={cov['gate_15plus_dates']} legs={cov['gate_23k_plus_legs']} "
        f"[quote_time_log {cov['quote_time_log_et_dates']} ET dates / "
        f"{cov['quote_time_log_ticker_sides']} ticker-sides; forward legs "
        f"{cov['forward_legs_dec_et_dates']} dates / {cov['forward_legs_dec_legs']} legs]; "
        f"n_excluded Nov28-29={p['metadata']['folds']['F3']['n_excl_nov28_29_forward']}).",
        f"Shootout: 12 residual-over-market-logit variants (4 families x 3 objectives); "
        f"{m['n_tests']} pre-registered tests, BH q<=0.05={m['n_bh_q_le_05']}, "
        f"Holm p<=0.05={m['n_holm_p_le_05']}; selected={p['f1f2_sizing_selected_variant']}; "
        f"beats B1 on F1&F2={ge['beats_b1_f1f2']} "
        f"(variants={ge['prob_variants_passing']}); "
        f"B1 OOS Platt logloss={p['metadata']['pooled_oos_logloss_platt'].get(p['metadata']['baseline_B1'])}.",
        f"F3 real Kalshi asks (T-60m, spread<=0.05): S1_VA_KELLY n_staked={s1.get('n_staked')} "
        f"ROI={fmt_pct(s1.get('roi_post_fee'))} CI_date={fmt_ci(s1.get('roi_ci95_date'), pct=True)} "
        f"CI_gid={fmt_ci(s1.get('roi_ci95_date_gid'), pct=True)} "
        f"log-wealth mean={s1.get('log_wealth_mean')} CI_date={fmt_ci(s1.get('logwealth_ci95_date'))}; "
        f"B1_FLAT ROI={fmt_pct(b1f.get('roi_post_fee'))} lw_mean={b1f.get('log_wealth_mean')}; "
        f"B2_BINARY_LCB n_staked={b2.get('n_staked')} ROI={fmt_pct(b2.get('roi_post_fee'))} "
        f"lw_mean={b2.get('log_wealth_mean')}; "
        f"F3 positive arms pass={ge['f3_ok']}.",
        f"Gates: EDGE={ge['pass']} (beats_B1_F1F2={ge['beats_b1_f1f2']}, F3_positive={ge['f3_ok']}); "
        f"DEPLOYABLE_FIX={gd['pass']} (beats_B1={gd['beats_b1_f1f2']}, "
        f"tail_bust_reduction={gd['tail_bust_reduction_pass']}, "
        f"max_drawdown_reduction={gd['max_drawdown_reduction_pass']}); "
        f"maker AS audit via maker_fill_simulator.py on shadow_sim.parquet (no maker ROI claim).",
        f"Artifacts: script `{p['artifacts']['script']}`, JSON `{p['artifacts']['json']}`, "
        f"MD `{p['artifacts']['md']}`; translated_main_fair banned, ET slate_date joins, "
        f"full F3 coverage, frozen_evaluator+blind_recompute run then temp preds deleted; "
        f"no SQLite writes, no live wiring/API/secrets/bets/git commit/push.",
    ]


def append_master_findings(p):
    lines = summary_lines(p)
    block = "\n\n## FBQ-485 verified summary\n" + \
        "\n".join(f"{i}. {ln}" for i, ln in enumerate(lines, 1)) + "\n"
    text = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    text = _BLOCK_RE.sub("", text)
    if text and not text.endswith("\n"):
        text += "\n"
    MASTER.write_text(text + block, encoding="utf-8")
    log("appended 5-line FBQ-485 summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    try:
        main()
    finally:
        Path(LOG).write_text("\n".join(_lines) + "\n", encoding="utf-8")
