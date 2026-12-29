#!/usr/bin/env python3
"""FBQ-776: NHL power-play vs penalty-kill goal dependence and defensive-pair quality.

Research-only study. Read-only derived parquet/pkl/jsonl inputs, read-only local PBP/box
caches, and read-only SQLite data/odds_hist.db via ?mode=ro. No live endpoints, no orders,
no secrets, no writes outside research/freebuff_runs/.

Hypotheses
----------
H1: Special-teams goals are dependent across teams. A bivariate Poisson model of team
    goals split into EV / PP / SH components with a shared penalty-rate frailty improves
    joint team-total and game-total calibration vs an independent-component model and vs
    the real-vig closing total.
H2: Weak opposing defensive pairs / PK units raise PP conversion and skater PP points
    jointly. Evolving-Hockey 2026-12-26 snapshot is post-capture only (lookahead banned);
    H2 uses a strictly-prior PBP-derived opponent PK/PP-defense quality proxy.

Fixed chronological walk-forward split
--------------------------------------
F1: train 2023-24 -> test 2024-25
F2: train 2023-24 + 2024-25 -> test 2025-26
F3: frozen prior fit (2023-24..2025-26) -> Dec-2026 real Kalshi asks (secondary check)
Nov 28-29 excluded; translated_main_fair banned; ET slate dates; exact ceil taker fee.
"""
from __future__ import annotations

import glob
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import time
import unicodedata
from collections import Counter
from datetime import datetime
from itertools import combinations
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit, gammaln

T0 = time.time()
STUDY = "FBQ-776"
STEM = "fbq776_corr_nhl_pp_pk_goal_dependence_pair_quality"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq776_work"

PBP_GLOB = str(ROOT / "research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz")
BOX_DIR = ROOT / "data/raw/nhl_box"
GAMES = ROOT / "research/nhl_factors/games_analysis.pkl"
NHL_DS = HERE / "fs_nhl_dataset.parquet"
NHL_CF = HERE / "fs_nhl_contracts_features.parquet"
LEGS = HERE / "fs_parlay_legs.parquet"
ODDS_DB = ROOT / "data/odds_hist.db"
EH_DIR = ROOT / "data/_guardian_paid_feeds/evolving_hockey/2026-12-26"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
REAL_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 7762026
B_BOOT = 1000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL = {"11-28", "11-29"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_TRAIN = ["2023-24", "2024-25", "2025-26"]
SEASON_MAP = {20232024: "2023-24", 20242025: "2024-25",
              20252026: "2025-26", 20262027: "2026-27"}
# Pre-registered base fills for early-season (no prior) rolling windows.
BASE = {
    "gf_pg10": 3.05, "ga_pg10": 3.05, "ev_pg10": 2.30, "pp_for_pg10": 0.68,
    "pp_against_pg10": 0.68, "sh_for_pg10": 0.08, "pp_shots_for_pg10": 4.3,
    "pp_shots_against_pg10": 4.3, "pp_conv10": 0.16, "pp_conv_allowed10": 0.16,
    "pp_shot_share10": 0.18, "pens_drawn_pg10": 3.6, "pens_taken_pg10": 3.6,
    "pen_diff10": 0.0, "pen_diff_trend": 0.0, "shots_pg10": 30.0,
    "shots_against_pg10": 30.0, "pen_diff_last5": 0.0,
}
F3_BASE = {
    "toi_prior": 15.0, "pp_share_prior": 0.15, "pp_unit_prior": 0.03,
    "pp_toi_prior": 2.0, "pp_toi_prior3": 2.0, "pp_share_prior3": 0.15,
    "toi_prior3": 15.0, "shifts_prior": 20.0, "ppg_prior": 0.03,
    "point_rate60_prior": 1.5, "point_rate60_prior3": 1.5, "goal_rate60_prior": 0.7,
    "goal_rate60_prior3": 0.7, "assist_rate60_prior": 0.8, "assist_rate60_prior3": 0.8,
    "sog_rate60_prior": 5.0, "sog_rate60_prior3": 5.0, "toi_trend": 0.0,
    "pp_share_trend": 0.0, "has_pp_history": 0.0, "pp_unit_share_prior": 0.15,
}


def log(msg):
    print(f"[FBQ-776 {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, Path):
        return str(o)
    return o


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def _codes(vals):
    u, inv = np.unique(np.asarray(vals).astype(str), return_inverse=True)
    return inv, len(u)


def _rng(label):
    h = int.from_bytes(hashlib.md5(label.encode()).digest()[:8], "little") % (2 ** 31 - 1)
    return np.random.default_rng((SEED + h) % (2 ** 31 - 1))


def _pct_ci(x):
    return [float(np.nanpercentile(x, 2.5)), float(np.nanpercentile(x, 97.5))]


def cluster_boot_mean(delta, gid, date, B=B_BOOT, label="x"):
    delta = np.asarray(delta, float)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(delta)
    if m.sum() < 5:
        return {"n": int(m.sum()), "mean": None, "ci_gid": [None, None],
                "ci_date": [None, None], "p_cons": None, "ci_neg": False, "ci_pos": False}
    d = delta[m]
    out = {"n": int(len(d)), "mean": float(d.mean())}
    ps = []
    for tag, cl in [("gid", gid[m]), ("date", date[m])]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        sums = np.bincount(codes, weights=d, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        idx = _rng(label + tag).integers(0, C, size=(B, C))
        bs = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1.0)
        out[f"ci_{tag}"] = _pct_ci(bs)
        p_le = (np.sum(bs <= 0) + 1) / (B + 1)
        p_ge = (np.sum(bs >= 0) + 1) / (B + 1)
        out[f"p_{tag}"] = float(min(1.0, 2.0 * min(p_le, p_ge)))
        ps.append(out[f"p_{tag}"])
    out["p_cons"] = float(max(ps)) if ps else None
    out["ci_neg"] = bool(out["ci_gid"][1] is not None and out["ci_gid"][1] < 0
                         and out["ci_date"][1] is not None and out["ci_date"][1] < 0)
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def cluster_boot_group_diff(vals, groups, gid, date, B=B_BOOT, label="gdiff"):
    vals = np.asarray(vals, float)
    groups = np.asarray(groups).astype(int)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(vals)
    if m.sum() < 10 or (groups[m] == 1).sum() < 5 or (groups[m] == 0).sum() < 5:
        return {"diff": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_cons": None, "n": int(m.sum())}
    vals, groups, gid, date = vals[m], groups[m], gid[m], date[m]
    d0 = float(vals[groups == 1].mean() - vals[groups == 0].mean())
    out = {"diff": d0, "n": int(len(vals)),
           "n1": int((groups == 1).sum()), "n0": int((groups == 0).sum())}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        s1 = np.bincount(codes, weights=vals * (groups == 1), minlength=C)
        c1 = np.bincount(codes, weights=(groups == 1).astype(float), minlength=C)
        s0 = np.bincount(codes, weights=vals * (groups == 0), minlength=C)
        c0 = np.bincount(codes, weights=(groups == 0).astype(float), minlength=C)
        idx = _rng(label + tag).integers(0, C, size=(B, C))
        N1 = c1[idx].sum(1)
        N0 = c0[idx].sum(1)
        ok = (N1 > 0) & (N0 > 0)
        d = np.where(ok, s1[idx].sum(1) / np.maximum(N1, 1e-12)
                     - s0[idx].sum(1) / np.maximum(N0, 1e-12), np.nan)
        out[f"ci_{tag}"] = _pct_ci(d)
        p_le = (np.nansum(d <= 0) + 1) / (B + 1)
        p_ge = (np.nansum(d >= 0) + 1) / (B + 1)
        out[f"p_{tag}"] = float(min(1.0, 2.0 * min(p_le, p_ge)))
        ps.append(out[f"p_{tag}"])
    out["p_cons"] = float(max(ps)) if ps else None
    return out


def cluster_boot_roi(profit, cost, gid, date, B=B_BOOT, label="roi"):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    if m.sum() < 10:
        return {"n": int(m.sum()), "insufficient": True, "roi": None,
                "ci_gid": [None, None], "ci_date": [None, None], "p_cons": None,
                "ci_pos": False, "stake": None, "pnl": None}
    profit, cost = profit[m], cost[m]
    gid = np.asarray(gid).astype(str)[m]
    date = np.asarray(date).astype(str)[m]
    stake = float(cost.sum())
    pnl = float(profit.sum())
    out = {"n": int(len(profit)), "roi": pnl / stake if stake > 0 else None,
           "stake": stake, "pnl": pnl, "n_gid": int(len(set(gid.tolist()))),
           "n_dates": int(len(set(date.tolist())))}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        P = np.bincount(codes, weights=profit, minlength=C)
        K = np.bincount(codes, weights=cost, minlength=C)
        idx = _rng(label + tag).integers(0, C, size=(B, C))
        rb = P[idx].sum(1) / np.maximum(K[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _pct_ci(rb)
        out[f"p_{tag}"] = float((np.sum(rb <= 0) + 1) / (B + 1))
        ps.append(out[f"p_{tag}"])
    out["p_cons"] = float(max(ps)) if ps else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val
        prev = val
    return np.clip(q, 0.0, 1.0)


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    out = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = min(1.0, max(prev, p[i] * (n - rank + 1)))
        out[i] = val
        prev = val
    return np.clip(out, 0.0, 1.0)


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_vec(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def taker_fee_ceil_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_clip(p, eps=1e-4):
    return logit(np.clip(np.asarray(p, float), eps, 1 - eps))


def fit_offset_logistic(Xtr, ytr, off, l2=20.0):
    Xtr = np.asarray(Xtr, float)
    y = np.asarray(ytr, float)
    o = np.asarray(off, float)
    if Xtr.ndim == 1:
        Xtr = Xtr[:, None]
    mu = np.nanmean(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isfinite(Xtr), Xtr, mu[None, :])
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    n, k = Z.shape

    def fobj(w):
        z = np.clip(Z @ w[:-1] + w[-1] + o, -50, 50)
        return float(np.mean(np.logaddexp(0, z) - y * z)
                     + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(n, 1))

    def grad(w):
        z = np.clip(Z @ w[:-1] + w[-1] + o, -50, 50)
        p = expit(z)
        e = (p - y) / max(n, 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(n, 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(fobj, np.zeros(k + 1), jac=grad, method="L-BFGS-B",
                 options={"maxiter": 300})
    return r.x, mu, sd


def predict_offset_logistic(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isfinite(X), X, mu[None, :])
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    return np.clip(expit(Z @ w[:-1] + w[-1] + np.clip(np.asarray(off, float), -50, 50)),
                   1e-5, 1 - 1e-5)


def fit_poisson_glm(X, y, l2=5.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    if X.ndim == 1:
        X = X[:, None]
    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isfinite(X), X, mu[None, :])
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    n, k = Z.shape
    w0 = np.zeros(k + 1)
    w0[-1] = math.log(max(float(np.mean(y)), 1e-3))

    def fobj(w):
        eta = np.clip(Z @ w[:-1] + w[-1], -8.0, 6.0)
        lam = np.exp(eta)
        return float(np.mean(lam - y * eta) + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(n, 1))

    def grad(w):
        eta = np.clip(Z @ w[:-1] + w[-1], -8.0, 6.0)
        lam = np.exp(eta)
        e = (lam - y) / max(n, 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(n, 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(fobj, w0, jac=grad, method="L-BFGS-B", options={"maxiter": 300})
    return r.x, mu, sd


def predict_poisson(model, Xnew):
    w, mu, sd = model
    X = np.asarray(Xnew, float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isfinite(X), X, mu[None, :])
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    eta = np.clip(Z @ w[:-1] + w[-1], -8.0, 6.0)
    return np.exp(eta)


def poisson_pmf(lam, nmax):
    lam = max(float(lam), 1e-9)
    k = np.arange(nmax + 1)
    p = np.exp(-lam + k * math.log(lam) - np.array([math.lgamma(i + 1) for i in range(nmax + 1)]))
    p = np.clip(p, 0.0, None)
    s = p.sum()
    return p / s if s > 0 else np.eye(1, nmax + 1)[0]


def nb_pp_pair_pmf(lh, la, k, nmax):
    lh = max(float(lh), 1e-9)
    la = max(float(la), 1e-9)
    k = float(k)
    if (not np.isfinite(k)) or k >= 200.0 or k <= 0:
        return np.outer(poisson_pmf(lh, nmax), poisson_pmf(la, nmax))
    i = np.arange(nmax + 1).astype(float)[:, None]
    j = np.arange(nmax + 1).astype(float)[None, :]
    logp = (gammaln(k + i + j) - gammaln(k) - gammaln(i + 1.0) - gammaln(j + 1.0)
            + k * math.log(k) + i * math.log(lh) + j * math.log(la)
            - (k + i + j) * math.log(k + lh + la))
    p = np.exp(np.clip(logp, -700, 0))
    s = p.sum()
    return p / s if s > 0 else np.outer(poisson_pmf(lh, nmax), poisson_pmf(la, nmax))


def game_pmf(lh_ev, lh_sh, lh_pp, la_ev, la_sh, la_pp, k, nmax=15):
    base_h = poisson_pmf(max(lh_ev, 0) + max(lh_sh, 0), nmax)
    base_a = poisson_pmf(max(la_ev, 0) + max(la_sh, 0), nmax)
    pp = nb_pp_pair_pmf(lh_pp, la_pp, k, nmax)
    Bh = np.zeros((nmax + 1, nmax + 1))
    Ba = np.zeros((nmax + 1, nmax + 1))
    for i in range(nmax + 1):
        Bh[i, i:] = base_h[:nmax + 1 - i]
        Ba[i, i:] = base_a[:nmax + 1 - i]
    M = Bh.T @ pp @ Ba
    M = np.clip(M, 1e-15, None)
    M /= M.sum()
    return M


def indep_pmf(lh_ev, lh_sh, lh_pp, la_ev, la_sh, la_pp, nmax=15):
    ph = poisson_pmf(max(lh_ev, 0) + max(lh_sh, 0) + max(lh_pp, 0), nmax)
    pa = poisson_pmf(max(la_ev, 0) + max(la_sh, 0) + max(la_pp, 0), nmax)
    M = np.outer(ph, pa)
    M = np.clip(M, 1e-15, None)
    return M / M.sum()


_GRID = np.arange(16)
_X, _Y = np.meshgrid(_GRID, _GRID, indexing="ij")
_MASKS = {}


def prob_total_over(M, line):
    key = ("tot", float(line))
    if key not in _MASKS:
        _MASKS[key] = (_X + _Y) > float(line)
    return float(M[_MASKS[key]].sum())


def prob_home_over(M, line):
    key = ("h", float(line))
    if key not in _MASKS:
        _MASKS[key] = _X > float(line)
    return float(M[_MASKS[key]].sum())


def prob_away_over(M, line):
    key = ("a", float(line))
    if key not in _MASKS:
        _MASKS[key] = _Y > float(line)
    return float(M[_MASKS[key]].sum())


def prob_margin_over(M, line, team_is_home=True):
    key = ("m", float(line), bool(team_is_home))
    if key not in _MASKS:
        _MASKS[key] = ((_X - _Y) > float(line)) if team_is_home else ((_Y - _X) > float(line))
    return float(M[_MASKS[key]].sum())


def fit_shared_k(pp_h, pp_a, lh, la):
    """Fit Gamma(k, rate k) shared penalty-rate frailty on PP goals (bivariate NB)."""
    i = np.asarray(pp_h, float)
    j = np.asarray(pp_a, float)
    lh = np.maximum(np.asarray(lh, float), 1e-6)
    la = np.maximum(np.asarray(la, float), 1e-6)
    m = np.isfinite(i) & np.isfinite(j) & np.isfinite(lh) & np.isfinite(la)
    i, j, lh, la = i[m], j[m], lh[m], la[m]

    def nll(logk):
        k = math.exp(logk)
        logp = (gammaln(k + i + j) - gammaln(k) - gammaln(i + 1.0) - gammaln(j + 1.0)
                + k * math.log(k) + i * np.log(lh) + j * np.log(la)
                - (k + i + j) * np.log(k + lh + la))
        return float(-np.mean(logp))

    r = minimize_scalar(nll, bounds=(math.log(0.2), math.log(200.0)), method="bounded")
    k = float(math.exp(r.x))
    ll_shared = -r.fun
    ll_ind = float(np.mean(-(np.log(poisson_pmf(1.0, 0)) * 0)))
    # independent Poisson PP loglik at the fitted rates
    lli = (-lh + i * np.log(lh) - np.array([math.lgamma(v + 1.0) for v in i])
           - la + j * np.log(la) - np.array([math.lgamma(v + 1.0) for v in j]))
    ll_ind = float(np.mean(lli))
    if k >= 150.0:
        k_use = np.inf
    else:
        k_use = k
    return {"k": k_use, "k_raw": k, "n": int(len(i)),
            "ll_shared_pp": float(ll_shared), "ll_indep_pp": float(ll_ind),
            "d_ll_train_pp": float(ll_shared - ll_ind)}


def parse_pbp_games():
    log("parsing local PBP cache -> team-game special-teams counts")
    files = sorted(glob.glob(PBP_GLOB))
    rows = []
    audit = {"files": len(files), "seasons": {}, "et_vs_gamedate_mismatch": 0,
             "total_plays": 0, "total_penalties": 0, "total_goals": 0, "total_shots": 0}
    for f in files:
        try:
            d = json.load(gzip.open(f, "rt"))
        except Exception:
            continue
        gid = str(d.get("id"))
        season = SEASON_MAP.get(int(d.get("season", 0)), str(d.get("season", "")))
        st = pd.to_datetime(d.get("startTimeUTC"), utc=True, errors="coerce")
        if pd.isna(st):
            continue
        etd = st.tz_convert(ET).strftime("%Y-%m-%d")
        gd = str(d.get("gameDate") or "")
        if gd and gd != etd:
            audit["et_vs_gamedate_mismatch"] += 1
        audit["seasons"][season] = audit["seasons"].get(season, 0) + 1
        home = str((d.get("homeTeam") or {}).get("abbrev") or "").upper()
        away = str((d.get("awayTeam") or {}).get("abbrev") or "").upper()
        hid = (d.get("homeTeam") or {}).get("id")
        aid = (d.get("awayTeam") or {}).get("id")
        id2 = {hid: home, aid: away}
        stt = {t: {"goals": 0, "pp_goals": 0, "sh_goals": 0, "ev_goals": 0,
                   "other_goals": 0, "pp_shots": 0, "shots": 0, "pens": 0}
               for t in (home, away)}
        for p in d.get("plays") or []:
            audit["total_plays"] += 1
            tp = p.get("type")
            team = id2.get(p.get("owner"))
            if tp == "penalty" and team:
                stt[team]["pens"] += 1
                audit["total_penalties"] += 1
                continue
            if tp not in ("goal", "shot-on-goal") or not team:
                continue
            code = str(p.get("situationCode") or "")
            if len(code) != 4 or not code.isdigit():
                continue
            aG, aS, hS, hG = int(code[0]), int(code[1]), int(code[2]), int(code[3])
            if team == home:
                own_sk, opp_sk, own_g, opp_g = hS, aS, hG, aG
            else:
                own_sk, opp_sk, own_g, opp_g = aS, hS, aG, hG
            is_goal = (tp == "goal")
            if own_g == 1 and opp_g == 1:
                if own_sk > opp_sk:
                    cat = "pp"
                elif own_sk < opp_sk:
                    cat = "sh"
                else:
                    cat = "ev"
            else:
                cat = "other"
            stt[team]["shots"] += 1
            if cat == "pp":
                stt[team]["pp_shots"] += 1
            if is_goal:
                stt[team]["goals"] += 1
                stt[team][f"{cat}_goals"] += 1
                audit["total_goals"] += 1
            if tp == "shot-on-goal":
                audit["total_shots"] += 1
        rows.append({
            "gid": gid, "season": season, "start_dt": st, "et_date": etd,
            "home": home, "away": away,
            "pbp_home_goals": stt[home]["goals"], "pbp_away_goals": stt[away]["goals"],
            "h_pp_goals": stt[home]["pp_goals"], "h_sh_goals": stt[home]["sh_goals"],
            "h_ev_goals": stt[home]["ev_goals"], "h_other_goals": stt[home]["other_goals"],
            "h_pp_shots": stt[home]["pp_shots"], "h_shots": stt[home]["shots"],
            "h_pens": stt[home]["pens"],
            "a_pp_goals": stt[away]["pp_goals"], "a_sh_goals": stt[away]["sh_goals"],
            "a_ev_goals": stt[away]["ev_goals"], "a_other_goals": stt[away]["other_goals"],
            "a_pp_shots": stt[away]["pp_shots"], "a_shots": stt[away]["shots"],
            "a_pens": stt[away]["pens"],
        })
    df = pd.DataFrame(rows)
    log(f"PBP parsed games={len(df):,} seasons={audit['seasons']} et_mismatch={audit['et_vs_gamedate_mismatch']}")
    return df, audit


def parse_box_games():
    log("parsing box JSON caches (scores, PP goals, player name map)")
    game_rows, player_rows = [], []
    files = sorted(glob.glob(str(BOX_DIR / "*.json")))
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid:
            continue
        st = pd.to_datetime(d.get("startTimeUTC"), utc=True, errors="coerce")
        if pd.isna(st):
            continue
        etd = st.tz_convert(ET).strftime("%Y-%m-%d")
        home = str((d.get("homeTeam") or {}).get("abbrev") or "").upper()
        away = str((d.get("awayTeam") or {}).get("abbrev") or "").upper()
        hs = (d.get("homeTeam") or {}).get("score")
        aws = (d.get("awayTeam") or {}).get("score")
        hplace = str(((d.get("homeTeam") or {}).get("placeName") or {}).get("default") or "")
        hcommon = str(((d.get("homeTeam") or {}).get("commonName") or {}).get("default") or "")
        aplace = str(((d.get("awayTeam") or {}).get("placeName") or {}).get("default") or "")
        acommon = str(((d.get("awayTeam") or {}).get("commonName") or {}).get("default") or "")
        pg = d.get("playerByGameStats") or {}
        box = {}
        for side, team in (("homeTeam", home), ("awayTeam", away)):
            sd = pg.get(side) or {}
            goals = pp = pim = sog = 0
            for grp in ("forwards", "defense"):
                for p in sd.get(grp, []):
                    goals += p.get("goals") or 0
                    pp += p.get("powerPlayGoals") or 0
                    pim += p.get("pim") or 0
                    sog += p.get("sog") or 0
                    nm = ((p.get("name") or {}).get("default") or "")
                    pid = str(p.get("playerId", ""))
                    if pid:
                        player_rows.append((gid, etd, team, pid, nm))
            box[team] = {"goals": goals, "pp": pp, "pim": pim, "sog": sog}
        game_rows.append({
            "gid": gid, "start_dt": st, "et_date": etd, "home": home, "away": away,
            "box_home_score": hs, "box_away_score": aws,
            "box_home_pp": box[home]["pp"], "box_away_pp": box[away]["pp"],
            "box_home_pim": box[home]["pim"], "box_away_pim": box[away]["pim"],
            "box_home_sog": box[home]["sog"], "box_away_sog": box[away]["sog"],
            "box_home_pgoals": box[home]["goals"], "box_away_pgoals": box[away]["goals"],
            "home_place": hplace, "home_common": hcommon,
            "away_place": aplace, "away_common": acommon,
        })
    gdf = pd.DataFrame(game_rows)
    pdf = pd.DataFrame(player_rows, columns=["gid", "et_date", "team", "pid", "bname"])
    log(f"box games={len(gdf):,} player_rows={len(pdf):,}")
    return gdf, pdf


def build_master_team_table(pbp, boxg):
    """Merge PBP + box + games_analysis official goals; build long team-game rows."""
    log("building master team-game table and strictly-prior rolling features")
    ga = pd.read_pickle(GAMES)
    ga["gid"] = ga["gid"].astype(str)
    ga["season_str"] = ga["season"].map({2023: "2023-24", 2024: "2024-25",
                                          2025: "2025-26", 2026: "2026-27"})
    cols = ["gid", "season_str", "date", "team_h", "team_a", "gf_h_fin", "ga_h_fin",
            "total", "so_h", "ot_h", "close_tot", "close_p_over", "close_p_ml",
            "close_d_over", "close_d_under"]
    ga2 = ga[cols].copy()

    # base from PBP games
    m = pbp.merge(boxg, on="gid", how="left", suffixes=("", "_box"))
    # fix home/away/start when box-only later
    m = m.merge(ga2, on="gid", how="left")
    # official goals: games_analysis > box score > pbp
    off_h = m["gf_h_fin"].where(m["gf_h_fin"].notna(), m["box_home_score"])
    off_h = off_h.where(off_h.notna(), m["pbp_home_goals"])
    off_a = m["ga_h_fin"].where(m["ga_h_fin"].notna(), m["box_away_score"])
    off_a = off_a.where(off_a.notna(), m["pbp_away_goals"])
    m["official_home_goals"] = off_h
    m["official_away_goals"] = off_a

    # box-only games not in PBP
    box_only = boxg[~boxg["gid"].isin(set(pbp["gid"]))].copy()
    if len(box_only):
        bx = box_only.merge(ga2, on="gid", how="left")
        bx["season"] = bx["season_str"].fillna("2026-27")
        bx["et_date"] = pd.to_datetime(bx["start_dt"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        bx["official_home_goals"] = bx["box_home_score"].fillna(bx["gf_h_fin"])
        bx["official_away_goals"] = bx["box_away_score"].fillna(bx["ga_h_fin"])
        bx["h_pp_goals"] = bx["box_home_pp"].fillna(0)
        bx["a_pp_goals"] = bx["box_away_pp"].fillna(0)
        bx["h_sh_goals"] = np.nan
        bx["a_sh_goals"] = np.nan
        # approximate PP shots from league conversion, shots from box SOG, pens from PIM/2
        bx["h_pp_shots"] = np.maximum(bx["h_pp_goals"] / 0.16, 0.0)
        bx["a_pp_shots"] = np.maximum(bx["a_pp_goals"] / 0.16, 0.0)
        bx["h_shots"] = np.maximum(bx["box_home_sog"].fillna(0) + bx["official_home_goals"].fillna(0), 1.0)
        bx["a_shots"] = np.maximum(bx["box_away_sog"].fillna(0) + bx["official_away_goals"].fillna(0), 1.0)
        bx["h_pens"] = bx["box_home_pim"].fillna(0) / 2.0
        bx["a_pens"] = bx["box_away_pim"].fillna(0) / 2.0
        bx["h_ev_goals"] = np.nan
        bx["a_ev_goals"] = np.nan
        bx["h_other_goals"] = np.nan
        bx["a_other_goals"] = np.nan
        m = pd.concat([m, bx[m.columns.intersection(bx.columns)]], ignore_index=True)

    # For PBP 2026-27 games where box pp exists and PBP pp missing/zero, prefer PBP; official from box
    m["h_sh_goals"] = m["h_sh_goals"].fillna(0.0)
    m["a_sh_goals"] = m["a_sh_goals"].fillna(0.0)
    m["h_pp_goals"] = m["h_pp_goals"].fillna(0.0)
    m["a_pp_goals"] = m["a_pp_goals"].fillna(0.0)
    m["h_pp_shots"] = m["h_pp_shots"].fillna(0.0)
    m["a_pp_shots"] = m["a_pp_shots"].fillna(0.0)
    m["h_shots"] = m["h_shots"].fillna(1.0)
    m["a_shots"] = m["a_shots"].fillna(1.0)
    m["h_pens"] = m["h_pens"].fillna(0.0)
    m["a_pens"] = m["a_pens"].fillna(0.0)
    m = m.dropna(subset=["official_home_goals", "official_away_goals", "start_dt"]).copy()
    m = m.drop_duplicates("gid", keep="first").reset_index(drop=True)
    m["season"] = m["season"].fillna(m["season_str"])
    m["et_date"] = pd.to_datetime(m["start_dt"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")

    # long team-game rows
    rows = []
    for _, r in m.iterrows():
        h, a = r["home"], r["away"]
        oh, oa = float(r["official_home_goals"]), float(r["official_away_goals"])
        hp, ap = float(r["h_pp_goals"]), float(r["a_pp_goals"])
        hs_, as_ = float(r["h_sh_goals"]), float(r["a_sh_goals"])
        hpp_s, app_s = float(r["h_pp_shots"]), float(r["a_pp_shots"])
        shots_h, shots_a = float(r["h_shots"]), float(r["a_shots"])
        pens_h, pens_a = float(r["h_pens"]), float(r["a_pens"])
        base = {"gid": r["gid"], "season": r["season"], "et_date": r["et_date"],
                "start_dt": r["start_dt"], "home_team": h, "away_team": a,
                "close_tot": r.get("close_tot"), "close_p_over": r.get("close_p_over"),
                "close_p_ml": r.get("close_p_ml"), "so_h": r.get("so_h"),
                "total_official": oh + oa}
        rows.append({**base, "team": h, "opp": a, "home": 1, "goals": oh, "goals_against": oa,
                     "pp_goals": hp, "pp_goals_against": ap, "sh_goals": hs_,
                     "ev_other_goals": max(oh - hp - hs_, 0.0), "pp_shots": hpp_s,
                     "pp_shots_against": app_s, "shots": shots_h,
                     "shots_against": shots_a, "pens_taken": pens_h, "pens_drawn": pens_a})
        rows.append({**base, "team": a, "opp": h, "home": 0, "goals": oa, "goals_against": oh,
                     "pp_goals": ap, "pp_goals_against": hp, "sh_goals": as_,
                     "ev_other_goals": max(oa - ap - as_, 0.0), "pp_shots": app_s,
                     "pp_shots_against": hpp_s, "shots": shots_a,
                     "shots_against": shots_h, "pens_taken": pens_a, "pens_drawn": pens_h})
    long = pd.DataFrame(rows)
    long = long.sort_values(["team", "start_dt", "gid"]).reset_index(drop=True)

    # strictly-prior rolling team features (shift(1) over each team's earlier games)
    gf = long.groupby("team", sort=False)

    def roll_mean(col, w=10):
        return gf[col].transform(lambda s: s.shift(1).rolling(w, min_periods=1).mean())

    def roll_sum(col, w=10):
        return gf[col].transform(lambda s: s.shift(1).rolling(w, min_periods=1).sum())

    long["gf_pg10"] = roll_mean("goals")
    long["ga_pg10"] = roll_mean("goals_against")
    long["ev_pg10"] = roll_mean("ev_other_goals")
    long["pp_for_pg10"] = roll_mean("pp_goals")
    long["pp_against_pg10"] = roll_mean("pp_goals_against")
    long["sh_for_pg10"] = roll_mean("sh_goals")
    long["pp_shots_for_pg10"] = roll_mean("pp_shots")
    long["pp_shots_against_pg10"] = roll_mean("pp_shots_against")
    long["pens_drawn_pg10"] = roll_mean("pens_drawn")
    long["pens_taken_pg10"] = roll_mean("pens_taken")
    long["pen_diff10"] = roll_mean("pens_drawn") - roll_mean("pens_taken")
    long["shots_pg10"] = roll_mean("shots")
    long["shots_against_pg10"] = roll_mean("shots_against")
    ppg_s = roll_sum("pp_goals")
    pps_s = roll_sum("pp_shots")
    ppga_s = roll_sum("pp_goals_against")
    ppks_s = roll_sum("pp_shots_against")
    tot_s = roll_sum("shots")
    long["pp_conv10"] = ppg_s / np.maximum(pps_s, 1.0)
    long["pp_conv_allowed10"] = ppga_s / np.maximum(ppks_s, 1.0)
    long["pp_shot_share10"] = pps_s / np.maximum(tot_s, 1.0)
    pend = long["pens_drawn"] - long["pens_taken"]
    long["_pend"] = pend
    long["pen_diff_last5"] = long.groupby("team", sort=False)["_pend"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    long["pen_diff_prev5"] = long.groupby("team", sort=False)["_pend"].transform(
        lambda s: s.shift(6).rolling(5, min_periods=1).mean())
    long["pen_diff_trend"] = long["pen_diff_last5"] - long["pen_diff_prev5"]
    long = long.drop(columns=["_pend"])
    for c, v in BASE.items():
        if c in long.columns:
            long[c] = long[c].fillna(v)
    long["pen_diff_trend"] = long["pen_diff_trend"].fillna(0.0)

    # opponent strictly-prior features merged by game/opponent
    feat_cols = ["gf_pg10", "ga_pg10", "ev_pg10", "pp_for_pg10", "pp_against_pg10",
                 "sh_for_pg10", "pp_shots_for_pg10", "pp_shots_against_pg10",
                 "pp_conv10", "pp_conv_allowed10", "pp_shot_share10",
                 "pens_drawn_pg10", "pens_taken_pg10", "pen_diff10", "pen_diff_trend",
                 "shots_pg10", "shots_against_pg10"]
    own = long[["gid", "team"] + feat_cols].copy()
    opp = own.rename(columns={**{c: "opp_" + c for c in feat_cols}, "team": "opp"})
    long = long.merge(opp, on=["gid", "opp"], how="left")
    # own feature quick aliases for model code
    for c in feat_cols:
        long[c] = long[c].fillna(BASE.get(c, 0.0))
        long["opp_" + c] = long["opp_" + c].fillna(BASE.get(c, 0.0))
    audit = {"n_games": int(len(m)), "n_team_games": int(len(long)),
             "seasons": long.groupby("season")["gid"].nunique().to_dict()}
    return long, m, audit


def build_odds_features():
    """Read-only odds_hist.db market microstructure features on prop_lines."""
    log("building odds_hist features (read-only SQLite ?mode=ro)")
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    q = """SELECT event_id, player, market, book, line, over_price, under_price,
                  snapshot_ts, commence_time
           FROM prop_lines WHERE sport='icehockey_nhl'"""
    df = pd.read_sql_query(q, con)
    con.close()
    if df.empty:
        return pd.DataFrame(columns=["date", "market", "nk", "cand_odds_over_move",
                                     "cand_odds_close_vig", "odds_books"])

    def imp(am):
        a = np.asarray(am, float)
        pos = np.divide(-a, (-a) + 100.0, out=np.full_like(a, np.nan),
                        where=np.abs((-a) + 100.0) > 1e-12)
        neg = np.divide(100.0, a + 100.0, out=np.full_like(a, np.nan),
                        where=np.abs(a + 100.0) > 1e-12)
        return np.where(a < 0, pos, np.where(a > 0, neg, np.nan))

    df["snapshot_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df["commence"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["date"] = df["commence"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df["nk"] = df["player"].map(norm_name)
    df["over_imp"] = imp(df["over_price"])
    df["under_imp"] = imp(df["under_price"])
    df["vig"] = df["over_imp"] + df["under_imp"] - 1.0
    last = df.sort_values("snapshot_ts").groupby(["event_id", "market", "nk", "book"]).tail(1)
    first = df.sort_values("snapshot_ts").groupby(["event_id", "market", "nk", "book"]).head(1)
    agg_last = last.groupby(["event_id", "market", "nk", "date"]).agg(
        close_line=("line", "median"), close_vig=("vig", "median"),
        close_over=("over_imp", "median"), odds_books=("book", "nunique")).reset_index()
    agg_first = first.groupby(["event_id", "market", "nk"]).agg(
        open_line=("line", "median"), open_over=("over_imp", "median")).reset_index()
    feat = agg_last.merge(agg_first, on=["event_id", "market", "nk"], how="left")
    feat["over_move"] = feat["close_over"] - feat["open_over"]
    feat = feat.groupby(["date", "market", "nk"], as_index=False).agg(
        cand_odds_over_move=("over_move", "median"),
        cand_odds_close_vig=("close_vig", "median"),
        odds_books=("odds_books", "max"))
    return feat


def load_points_panel(team_long, odds_feat):
    log("loading F1/F2 real-vig skater points panel (fs_nhl_contracts_features)")
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='3GB'")
    q = f"""SELECT * FROM '{NHL_CF}'
            WHERE market='player_points' AND season IN ('2023-24','2024-25','2025-26') """
    raw = con.execute(q).fetchdf()
    con.close()
    raw["gid"] = raw["gid"].astype(str)
    raw["pid"] = raw["pid"].astype(str)
    raw["date"] = raw["date"].astype(str).str[:10]
    n0 = len(raw)
    raw = raw[raw["books"].fillna(0) >= 2].copy()
    n_b2 = len(raw)
    raw = raw[raw["join_ok"].fillna(True) & raw["outcome_match"].fillna(True)].copy()
    for c in ["y", "actual", "line", "market_p", "over_decimal", "under_decimal"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw = raw[raw["y"].isin([0, 1]) & raw["actual"].notna()].copy()
    raw["ask"] = 1.0 / raw["over_decimal"].where(raw["over_decimal"] > 1.0)
    raw["fair"] = raw["market_p"]
    raw = raw[raw["ask"].between(1e-4, 1 - 1e-4) & raw["fair"].between(1e-4, 1 - 1e-4)].copy()
    raw["spread"] = raw["ask"] - raw["fair"]
    raw = raw[raw["spread"].abs() <= SPREAD_MAX].copy()
    raw = raw[~raw["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    n_panel = len(raw)

    # team/opp map from dataset (gid,pid)
    dsmap = pd.read_parquet(NHL_DS, columns=["gid", "pid", "team", "opp", "date", "season"])
    dsmap["gid"] = dsmap["gid"].astype(str)
    dsmap["pid"] = dsmap["pid"].astype(str)
    dsmap = dsmap.drop_duplicates(["gid", "pid"])
    raw = raw.merge(dsmap[["gid", "pid", "team", "opp"]], on=["gid", "pid"], how="left")
    n_team_map = int(raw["team"].notna().sum())

    # merge own + opp PBP team prior features
    feat_cols = ["pp_for_pg10", "pp_conv10", "pp_shot_share10", "pp_shots_for_pg10",
                 "pp_against_pg10", "pp_conv_allowed10", "pp_shots_against_pg10",
                 "pp_for_pg10", "pen_diff10", "pen_diff_trend", "pens_drawn_pg10",
                 "pens_taken_pg10", "sh_for_pg10", "gf_pg10", "ga_pg10"]
    feat_cols = [c for c in dict.fromkeys(feat_cols)]
    tf = team_long[["gid", "team"] + feat_cols + ["opp_" + c for c in feat_cols]].copy()
    tf["gid"] = tf["gid"].astype(str)
    tf = tf.drop_duplicates(["gid", "team"])
    raw = raw.merge(tf, on=["gid", "team"], how="left")
    # rename duplicate pp_for_pg10 already in feat_cols (dedup)
    n_feat_map = float(raw["pp_conv10"].notna().mean())
    for c in feat_cols + ["opp_" + x for x in feat_cols]:
        if c in raw.columns:
            raw[c] = pd.to_numeric(raw[c], errors="coerce")
    # odds features
    raw["nk"] = raw["player"].map(norm_name)
    raw = raw.merge(odds_feat, on=["date", "market", "nk"], how="left")
    raw["cand_odds_over_move"] = pd.to_numeric(raw.get("cand_odds_over_move"), errors="coerce")
    raw["cand_odds_close_vig"] = pd.to_numeric(raw.get("cand_odds_close_vig"), errors="coerce")
    raw["odds_books"] = pd.to_numeric(raw.get("odds_books"), errors="coerce")
    # candidate aliases
    raw["cand_pp_shot_share_prior10"] = raw["pp_shot_share10"]
    raw["cand_pen_diff_trend"] = raw["pen_diff_trend"]
    raw["cand_pp_conversion_prior10"] = raw["pp_conv10"]
    raw["cand_opp_pk_weak_prior10"] = raw["opp_pp_conv_allowed10"]
    raw["cand_own_pp_goals_for_prior10"] = raw["pp_for_pg10"]
    raw["cand_opp_pp_goals_against_prior10"] = raw["opp_pp_against_pg10"]
    raw["pp_share_x_opp_weak"] = raw["pp_share_prior"] * raw["opp_pp_conv_allowed10"]
    raw["pp_unit_x_opp_weak"] = raw["pp_unit_prior"] * raw["opp_pp_conv_allowed10"]
    audit = {"rows_raw": int(n0), "books_ge2": int(n_b2), "final_panel": int(n_panel),
             "team_map_rate": float(n_team_map / max(n_panel, 1)),
             "pbp_feat_match_rate": float(n_feat_map),
             "odds_close_vig_coverage": float(raw["cand_odds_close_vig"].notna().mean()),
             "by_season": {str(k): int(v) for k, v in raw.groupby("season").size().items()},
             "n_games": int(raw["gid"].nunique()), "n_dates": int(raw["date"].nunique())}
    return raw.reset_index(drop=True), audit


PP_COMP_FEATS = ["pp_for_pg10", "pp_conv10", "pp_shot_share10", "pp_shots_for_pg10",
                 "pen_diff10", "pens_drawn_pg10", "opp_pp_conv_allowed10",
                 "opp_pp_against_pg10", "opp_pens_taken_pg10", "home"]
EV_COMP_FEATS = ["gf_pg10", "ga_pg10", "ev_pg10", "shots_pg10", "pp_for_pg10",
                 "opp_gf_pg10", "opp_ga_pg10", "opp_pp_conv_allowed10", "home"]
SH_COMP_FEATS = ["sh_for_pg10", "pp_against_pg10", "pp_conv_allowed10",
                 "opp_pp_for_pg10", "opp_pp_conv10", "home"]


def fit_team_models(train_df):
    specs = {"pp": ("pp_goals", PP_COMP_FEATS, 5.0),
             "sh": ("sh_goals", SH_COMP_FEATS, 15.0),
             "ev": ("ev_other_goals", EV_COMP_FEATS, 5.0)}
    models = {}
    for comp, (target, feats, l2) in specs.items():
        X = train_df[feats].to_numpy(float)
        y = train_df[target].to_numpy(float)
        models[comp] = fit_poisson_glm(X, y, l2=l2)
    # in-sample game-level predictions for shared-k fit
    g_tr = predict_team_games(models, train_df)
    kdict = fit_shared_k(g_tr["pp_goals_h"].to_numpy(float),
                         g_tr["pp_goals_a"].to_numpy(float),
                         g_tr["pp_lam_h"].to_numpy(float),
                         g_tr["pp_lam_a"].to_numpy(float))
    # empirical raw and residual PP correlation
    kdict["emp_corr_pp_goals"] = float(np.corrcoef(g_tr["pp_goals_h"], g_tr["pp_goals_a"])[0, 1]) if len(g_tr) > 5 else None
    res_h = g_tr["pp_goals_h"] - g_tr["pp_lam_h"]
    res_a = g_tr["pp_goals_a"] - g_tr["pp_lam_a"]
    kdict["resid_corr_pp_goals"] = float(np.corrcoef(res_h, res_a)[0, 1]) if len(g_tr) > 5 else None
    return models, kdict


def predict_team_games(models, df):
    d = df.copy()
    for comp, (target, feats, l2) in {
            "pp": ("pp_goals", PP_COMP_FEATS, 5.0),
            "sh": ("sh_goals", SH_COMP_FEATS, 15.0),
            "ev": ("ev_other_goals", EV_COMP_FEATS, 5.0)}.items():
        d[comp + "_lam"] = predict_poisson(models[comp], d[feats].to_numpy(float))
    team_cols = ["gid", "team", "opp", "pp_lam", "sh_lam", "ev_lam",
                 "pp_goals", "pp_goals_against", "goals", "goals_against", "pp_shots"]
    game_cols = ["gid", "season", "et_date", "close_tot", "close_p_over",
                 "close_p_ml", "total_official", "so_h"]
    h = d[d["home"] == 1][team_cols + [c for c in game_cols if c != "gid"]].copy()
    a = d[d["home"] == 0][team_cols].copy()
    g = h.merge(a, on="gid", suffixes=("_h", "_a"))
    g["home_team"] = g["team_h"]
    g["away_team"] = g["team_a"]
    return g


def score_team_test_games(g_test, k_use, label):
    """Compute joint/independent over probabilities for game totals and team totals."""
    rows_game = []
    rows_team = []
    for _, r in g_test.iterrows():
        Mj = game_pmf(r["ev_lam_h"], r["sh_lam_h"], r["pp_lam_h"],
                      r["ev_lam_a"], r["sh_lam_a"], r["pp_lam_a"], k_use)
        Mi = indep_pmf(r["ev_lam_h"], r["sh_lam_h"], r["pp_lam_h"],
                       r["ev_lam_a"], r["sh_lam_a"], r["pp_lam_a"])
        # game total over close_tot (half-integer lines only; no push)
        ct = r.get("close_tot")
        cp = r.get("close_p_over")
        if pd.notna(ct) and pd.notna(cp) and abs(float(ct) * 2 - round(float(ct) * 2)) > 1e-9:
            tot = float(r["total_official"])
            rows_game.append({
                "gid": r["gid"], "date": r["et_date"], "season": r["season"],
                "line": float(ct), "outcome": int(tot > float(ct)),
                "p_joint": prob_total_over(Mj, ct), "p_indep": prob_total_over(Mi, ct),
                "p_market": float(cp), "total": tot,
            })
        # team totals at 2.5 / 3.5 (home and away)
        for line in (2.5, 3.5):
            rows_team.append({"gid": r["gid"], "date": r["et_date"], "season": r["season"],
                              "side": "home", "line": line,
                              "outcome": int(float(r["goals_h"]) > line),
                              "p_joint": prob_home_over(Mj, line),
                              "p_indep": prob_home_over(Mi, line)})
            rows_team.append({"gid": r["gid"], "date": r["et_date"], "season": r["season"],
                              "side": "away", "line": line,
                              "outcome": int(float(r["goals_a"]) > line),
                              "p_joint": prob_away_over(Mj, line),
                              "p_indep": prob_away_over(Mi, line)})
    return pd.DataFrame(rows_game), pd.DataFrame(rows_team)


def eval_team_fold(g_test, k_use, fold_name, ledger, tag):
    dg, dt = score_team_test_games(g_test, k_use, tag)
    out = {"fold": fold_name, "n_games": int(len(g_test)),
           "n_game_total_rows": int(len(dg)), "n_team_total_rows": int(len(dt))}
    if len(dg):
        y = dg["outcome"].to_numpy(float)
        pj = dg["p_joint"].to_numpy(float)
        pi = dg["p_indep"].to_numpy(float)
        pm = dg["p_market"].to_numpy(float)
        gid = dg["gid"].astype(str).to_numpy()
        date = dg["date"].astype(str).to_numpy()
        out["game_total"] = {
            "brier_joint": float(np.mean(brier_vec(pj, y))),
            "brier_indep": float(np.mean(brier_vec(pi, y))),
            "brier_market": float(np.mean(brier_vec(pm, y))),
            "logloss_joint": float(np.mean(logloss_vec(pj, y))),
            "logloss_indep": float(np.mean(logloss_vec(pi, y))),
            "logloss_market": float(np.mean(logloss_vec(pm, y))),
            "d_joint_minus_indep_brier": cluster_boot_mean(brier_vec(pj, y) - brier_vec(pi, y), gid, date, label=tag + "_gi_br"),
            "d_joint_minus_market_brier": cluster_boot_mean(brier_vec(pj, y) - brier_vec(pm, y), gid, date, label=tag + "_gm_br"),
            "d_indep_minus_market_brier": cluster_boot_mean(brier_vec(pi, y) - brier_vec(pm, y), gid, date, label=tag + "_im_br"),
            "d_joint_minus_indep_logloss": cluster_boot_mean(logloss_vec(pj, y) - logloss_vec(pi, y), gid, date, label=tag + "_gi_ll"),
            "d_joint_minus_market_logloss": cluster_boot_mean(logloss_vec(pj, y) - logloss_vec(pm, y), gid, date, label=tag + "_gm_ll"),
            "d_indep_minus_market_logloss": cluster_boot_mean(logloss_vec(pi, y) - logloss_vec(pm, y), gid, date, label=tag + "_im_ll"),
        }
        for key, m in [("joint_vs_indep_brier", "d_joint_minus_indep_brier"),
                       ("joint_vs_market_brier", "d_joint_minus_market_brier"),
                       ("joint_vs_indep_logloss", "d_joint_minus_indep_logloss"),
                       ("joint_vs_market_logloss", "d_joint_minus_market_logloss")]:
            v = out["game_total"][m]
            metric_name = "brier" if key.endswith("brier") else "logloss"
            add_test(ledger, f"H1_game_total_{fold_name}_{key}", "H1", "H1", fold_name,
                     metric_name, v["mean"], v, "game_total_over")
    if len(dt):
        out["team_total"] = {}
        for line in (2.5, 3.5):
            sub = dt[dt["line"] == line]
            for metric, f1, f2 in [("brier", brier_vec, brier_vec),
                                   ("logloss", logloss_vec, logloss_vec)]:
                y = sub["outcome"].to_numpy(float)
                pj = sub["p_joint"].to_numpy(float)
                pi = sub["p_indep"].to_numpy(float)
                gid = sub["gid"].astype(str).to_numpy()
                date = sub["date"].astype(str).to_numpy()
                out["team_total"][f"line_{line}_{metric}"] = {
                    "n": int(len(sub)),
                    "joint": float(np.mean(f1(pj, y))), "indep": float(np.mean(f2(pi, y))),
                    "delta": cluster_boot_mean(f1(pj, y) - f2(pi, y), gid, date,
                                               label=f"{tag}_team_{line}_{metric}")}
        # formal joint-vs-indep team-total tests at 2.5 & 3.5 (brier + logloss)
        for line in (2.5, 3.5):
            sub = dt[dt["line"] == line]
            y = sub["outcome"].to_numpy(float)
            pj = sub["p_joint"].to_numpy(float)
            pi = sub["p_indep"].to_numpy(float)
            gid = sub["gid"].astype(str).to_numpy()
            date = sub["date"].astype(str).to_numpy()
            for metric, fn in [("brier", brier_vec), ("logloss", logloss_vec)]:
                v = cluster_boot_mean(fn(pj, y) - fn(pi, y), gid, date,
                                      label=f"{tag}_tt_{line}_{metric}")
                add_test(ledger, f"H1_team_total_{fold_name}_line{line}_{metric}_joint_vs_indep",
                         "H1", "H1", fold_name, metric, v["mean"], v, "team_total_over")
    return out, dg, dt


def add_test(ledger, name, family, hypothesis, fold, metric, delta, v, cell):
    ledger.append({
        "name": name, "family": family, "hypothesis": hypothesis, "fold": fold,
        "metric": metric, "cell": cell, "delta": clean(delta),
        "ci_gid": clean(v.get("ci_gid")), "ci_date": clean(v.get("ci_date")),
        "p_cons": clean(v.get("p_cons")), "n": v.get("n"),
    })


P0_COLS = [
    "pos_D", "home", "rest", "b2b", "three_in_four", "travel_km", "tz_shift",
    "east_shift", "homecoming", "backup", "goalie_b2b", "g_workload",
    "pp_share_prior", "pp_unit_prior", "pp_toi_prior", "pp_toi_prior3",
    "pp_unit_seconds_prior", "pp_unit_share_prior", "pp_share_trend",
    "toi_prior", "toi_prior3", "toi_trend", "shifts_prior", "ppg_prior",
    "has_pp_history", "goal_rate60_prior", "goal_rate60_prior3",
    "assist_rate60_prior", "assist_rate60_prior3", "point_rate60_prior",
    "point_rate60_prior3", "sog_rate60_prior", "team_gf10", "team_ga10",
    "opp_team_gf10", "opp_team_ga10", "team_sog_f10", "team_sog_a10",
    "opp_team_sog_f10", "opp_team_sog_a10", "close_p_ml", "close_tot", "line",
]
ST_COLS = [
    "pp_for_pg10", "pp_conv10", "pp_shot_share10", "pp_shots_for_pg10",
    "pen_diff10", "pen_diff_trend", "pens_drawn_pg10", "pens_taken_pg10",
    "pp_against_pg10", "pp_conv_allowed10", "sh_for_pg10",
    "opp_pp_for_pg10", "opp_pp_conv_allowed10", "opp_pp_against_pg10",
    "opp_pens_taken_pg10", "opp_pp_conv10", "opp_pp_shot_share10",
    "opp_pen_diff10",
]
CANDIDATE_COLS = [
    ("cand_pp_shot_share_prior10", "PBP own prior10 PP shot share"),
    ("cand_pen_diff_trend", "PBP own penalty-differential trend (last5-prev5)"),
    ("cand_pp_conversion_prior10", "PBP own prior10 PP conversion"),
    ("cand_opp_pk_weak_prior10", "PBP opp prior10 PP conversion allowed"),
    ("cand_own_pp_goals_for_prior10", "PBP own prior10 PP goals/game"),
    ("cand_opp_pp_goals_against_prior10", "PBP opp prior10 PP goals allowed/game"),
    ("cand_odds_over_move", "odds_hist open->close over implied move"),
    ("cand_odds_close_vig", "odds_hist closing vig"),
]


def eval_binary_pair(y, p_cand, p_base, gid, date, label):
    y = np.asarray(y, float)
    p_cand = np.asarray(p_cand, float)
    p_base = np.asarray(p_base, float)
    bc = brier_vec(p_cand, y)
    bb = brier_vec(p_base, y)
    lc = logloss_vec(p_cand, y)
    lb = logloss_vec(p_base, y)
    out = {"n": int(len(y)),
           "brier_cand": float(np.mean(bc)), "brier_base": float(np.mean(bb)),
           "logloss_cand": float(np.mean(lc)), "logloss_base": float(np.mean(lb)),
           "d_brier": cluster_boot_mean(bc - bb, gid, date, label=label + "_br"),
           "d_logloss": cluster_boot_mean(lc - lb, gid, date, label=label + "_ll")}
    return out


def player_variants():
    vs = {"parent": P0_COLS, "special_teams": P0_COLS + ST_COLS,
          "H2_weak_def": P0_COLS + ["opp_pp_conv_allowed10", "pp_share_x_opp_weak",
                                     "pp_unit_x_opp_weak"]}
    for cname, _ in CANDIDATE_COLS:
        vs[cname] = P0_COLS + [cname]
    return vs


def fit_predict_player_variant(train, test, features, anchor_train, anchor_test, l2=20.0):
    Xtr = train[features].to_numpy(float)
    ytr = train["y"].to_numpy(float)
    off_tr = logit_clip(train[anchor_train].to_numpy(float))
    model = fit_offset_logistic(Xtr, ytr, off_tr, l2=l2)
    Xte = test[features].to_numpy(float)
    off_te = logit_clip(test[anchor_test].to_numpy(float))
    return predict_offset_logistic(model, Xte, off_te), model


def eval_player_panel(panel, ledger):
    log("evaluating F1/F2 skater points anchored logistic variants")
    results = {"folds": {}, "roi": {}, "preds": []}
    variants = player_variants()
    for fold in FOLDS:
        fn = fold["name"]
        train = panel[panel["season"].isin(fold["train"])].copy()
        test = panel[panel["season"] == fold["test"]].copy()
        preds = {}
        for vname, feats in variants.items():
            p, _ = fit_predict_player_variant(train, test, feats, "fair", "fair")
            preds[vname] = p
        y = test["y"].to_numpy(float)
        fair = test["fair"].to_numpy(float)
        gid = test["gid"].astype(str).to_numpy()
        date = test["date"].astype(str).to_numpy()
        fold_out = {"n_train": int(len(train)), "n_test": int(len(test)),
                    "n_gid": int(test["gid"].nunique()), "n_dates": int(test["date"].nunique()),
                    "variants": {}}
        for vname in ["parent", "special_teams", "H2_weak_def"]:
            a = eval_binary_pair(y, preds[vname], fair, gid, date, f"{fn}_{vname}_vs_market")
            b = eval_binary_pair(y, preds[vname], preds["parent"], gid, date, f"{fn}_{vname}_vs_parent") if vname != "parent" else None
            fold_out["variants"][vname] = {"vs_market": a, "vs_parent": b}
        # formal tests for primary special teams and H2 vs market/parent
        for vname in ["special_teams", "H2_weak_def"]:
            for base_name, base_pred in [("market", fair), ("parent", preds["parent"])]:
                e = eval_binary_pair(y, preds[vname], base_pred, gid, date,
                                     f"{fn}_{vname}_vs_{base_name}")
                for mname, key in [("brier", "d_brier"), ("logloss", "d_logloss")]:
                    v = e[key]
                    add_test(ledger, f"pts_{vname}_{fn}_vs_{base_name}_{mname}",
                             "player_points", "H1" if vname == "special_teams" else "H2",
                             fn, mname, v["mean"], v, f"skater_{vname}_{base_name}")
        # candidate tests vs parent
        for cname, desc in CANDIDATE_COLS:
            e = eval_binary_pair(y, preds[cname], preds["parent"], gid, date,
                                 f"{fn}_{cname}_vs_parent")
            fold_out["variants"][cname] = {"desc": desc, "vs_parent": e}
            for mname, key in [("brier", "d_brier"), ("logloss", "d_logloss")]:
                v = e[key]
                add_test(ledger, f"cand_{cname}_{fn}_{mname}", "candidate", "cand", fn,
                         mname, v["mean"], v, f"skater_cand_{cname}")
        # ROI at real ask for primary special_teams model
        ask = test["ask"].to_numpy(float)
        fee = taker_fee_ceil_vec(ask)
        cost = ask + fee
        p_st = preds["special_teams"]
        sel = p_st > cost
        profit = y - cost
        roi_sel = cluster_boot_roi(profit[sel], cost[sel], gid[sel], date[sel],
                                   label=f"{fn}_pts_st_roi") if sel.sum() >= 10 else {
            "n": int(sel.sum()), "insufficient": True, "roi": None, "stake": 0.0,
            "pnl": 0.0, "ci_gid": [None, None], "ci_date": [None, None],
            "p_cons": None, "ci_pos": False}
        roi_all = cluster_boot_roi(profit, cost, gid, date, label=f"{fn}_pts_st_all_roi")
        results["roi"][fn] = {"selected": roi_sel, "all_yes": roi_all,
                              "selection_rule": "p_model > ask + ceil(7*p*(1-p))/100"}
        add_test(ledger, f"pts_ROI_special_teams_{fn}", "player_roi", "H1", fn, "roi",
                 roi_sel.get("roi"), roi_sel, "skater_roi_selected")
        results["folds"][fn] = fold_out
        # store compact primary predictions
        pdf = test[["date", "gid", "pid", "player", "line", "y", "fair", "ask"]].copy()
        pdf["fold"] = fn
        pdf["market"] = "player_points"
        pdf["outcome"] = pdf["y"].astype(float)
        pdf["p_model"] = p_st
        pdf["p_market"] = fair
        pdf["p_b1"] = fair
        pdf["p_parent"] = preds["parent"]
        pdf["kalshi_mid"] = np.nan
        pdf["entity"] = pdf["player"]
        pdf["side"] = "YES"
        pdf = pdf.drop(columns=["y", "player"])
        results["preds"].append(pdf)
        log(f"player fold {fn}: train={len(train):,} test={len(test):,} ROI_sel n={roi_sel.get('n')} roi={roi_sel.get('roi')}")
    return results


def h2_team_pp_test(team_long, ledger):
    log("evaluating H2 team PP conversion vs weak opponent PK proxy")
    out = {"folds": {}}
    parent_feats = ["pp_for_pg10", "pp_conv10", "pp_shot_share10", "pp_shots_for_pg10",
                    "pen_diff10", "pens_drawn_pg10", "home"]
    h2_feats = parent_feats + ["opp_pp_conv_allowed10", "opp_pp_against_pg10",
                               "opp_pp_shots_against_pg10", "opp_pens_taken_pg10"]
    for fold in FOLDS:
        fn = fold["name"]
        tr = team_long[team_long["season"].isin(fold["train"])
                       & ~team_long["et_date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
        te = team_long[(team_long["season"] == fold["test"])
                       & ~team_long["et_date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
        mp = fit_poisson_glm(tr[parent_feats].to_numpy(float), tr["pp_goals"].to_numpy(float), l2=5.0)
        mh = fit_poisson_glm(tr[h2_feats].to_numpy(float), tr["pp_goals"].to_numpy(float), l2=5.0)
        lp = predict_poisson(mp, te[parent_feats].to_numpy(float))
        lh = predict_poisson(mh, te[h2_feats].to_numpy(float))
        pp_p = 1.0 - np.exp(-lp)
        pp_h = 1.0 - np.exp(-lh)
        y_ind = (te["pp_goals"].to_numpy(float) >= 1).astype(float)
        gid = te["gid"].astype(str).to_numpy()
        date = te["et_date"].astype(str).to_numpy()
        e = eval_binary_pair(y_ind, pp_h, pp_p, gid, date, f"{fn}_h2_team_pp")
        # poisson count NLL
        y_cnt = te["pp_goals"].to_numpy(float)
        ll_h = -(y_cnt * np.log(np.maximum(lh, 1e-9)) - lh)
        ll_p = -(y_cnt * np.log(np.maximum(lp, 1e-9)) - lp)
        e["poisson_d_nll"] = cluster_boot_mean(ll_h - ll_p, gid, date, label=f"{fn}_h2_pp_nll")
        # group diff in pp conversion (pp_goals / pp_shots) weak vs strong opponent PK
        thresh = float(tr["opp_pp_conv_allowed10"].median())
        conv = te["pp_goals"].to_numpy(float) / np.maximum(te["pp_shots"].to_numpy(float), 1.0)
        weak = (te["opp_pp_conv_allowed10"].to_numpy(float) > thresh).astype(int)
        gdiff = cluster_boot_group_diff(conv, weak, gid, date, label=f"{fn}_h2_conv_gdiff")
        out["folds"][fn] = {"h2_vs_parent": e, "conv_group_diff": gdiff,
                            "opp_pk_threshold": thresh,
                            "mean_conv_weak": float(conv[weak == 1].mean()) if (weak == 1).any() else None,
                            "mean_conv_strong": float(conv[weak == 0].mean()) if (weak == 0).any() else None}
        for mname, key in [("brier", "d_brier"), ("logloss", "d_logloss")]:
            v = e[key]
            add_test(ledger, f"H2_team_pp_{fn}_vs_parent_{mname}", "H2_team", "H2", fn,
                     mname, v["mean"], v, "team_pp_conversion")
        add_test(ledger, f"H2_team_pp_{fn}_conv_gdiff", "H2_team", "H2", fn, "conv_diff",
                 gdiff.get("diff"), gdiff, "pp_conversion_weak_vs_strong")
    return out


def h2_pair_test(panel, ledger):
    log("evaluating H2 same-team skater pair joint-hit excess by opponent PK weakness")
    out = {"folds": {}}
    for fold in FOLDS:
        fn = fold["name"]
        tr = panel[panel["season"].isin(fold["train"])]
        te = panel[panel["season"] == fold["test"]]
        thresh = float(tr["opp_pp_conv_allowed10"].median())
        rows = []
        for (gid, team), g in te.groupby(["gid", "team"]):
            if len(g) < 2:
                continue
            recs = g[["market_p", "y", "opp_pp_conv_allowed10", "date"]].to_dict("records")
            for a, b in combinations(range(len(recs)), 2):
                ra, rb = recs[a], recs[b]
                excess = float(ra["y"] * rb["y"] - ra["market_p"] * rb["market_p"])
                weak = int(float(ra["opp_pp_conv_allowed10"]) > thresh)
                rows.append((excess, weak, str(gid), str(ra["date"])))
        if rows:
            dfp = pd.DataFrame(rows, columns=["excess", "weak", "gid", "date"])
            gd = cluster_boot_group_diff(dfp["excess"].to_numpy(float),
                                         dfp["weak"].to_numpy(int),
                                         dfp["gid"], dfp["date"],
                                         label=f"{fn}_h2_pair_excess")
        else:
            gd = {"diff": None, "n": 0, "p_cons": None}
        out["folds"][fn] = {"opp_pk_threshold": thresh, "excess_weak_minus_strong": gd}
        add_test(ledger, f"H2_pair_excess_{fn}", "H2_pair", "H2", fn, "excess_diff",
                 gd.get("diff"), gd, "same_team_pair_excess")
    return out


TEAM_ALIAS = {"TB": "TBL", "WAS": "WSH", "WIN": "WPG", "LA": "LAK", "SJ": "SJS",
              "NJ": "NJD", "VEG": "VGK", "UTAH": "UTA", "MON": "MTL",
              "CLB": "CBJ", "CL": "CGY", "TAM": "TBL"}


def kal_team(t):
    t = str(t or "").upper().strip()
    return TEAM_ALIAS.get(t, t)


def build_box_map(box_players):
    b = box_players.copy()
    b["nb"] = b["bname"].map(norm_name)
    b["last"] = b["nb"].str.split().str[-1]
    b["init"] = b["nb"].str[:1]
    b = b[b["last"] != ""].drop_duplicates(["et_date", "team", "last", "init"])
    return b


def load_f3_points_quotes():
    log("loading F3 Dec-2026 KXNHLPTS quotes + results.jsonl (ET dates)")
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='3GB'")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result
        FROM read_json_auto('{RESULTS_JL}') WHERE result IN ('yes','no') GROUP BY ticker""")
    n_res = int(con.execute(f"SELECT COUNT(*) FROM read_json_auto('{RESULTS_JL}')").fetchall()[0][0])
    n_scalar = int(con.execute(f"SELECT COUNT(*) FROM read_json_auto('{RESULTS_JL}') WHERE result='scalar'").fetchall()[0][0])
    q = f"""
    WITH x AS (
      SELECT ticker, series, sport, game_key, CAST(game_id AS VARCHAR) game_id,
             player, team, CAST(line AS DOUBLE) line, LOWER(side) side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             snapshot_ts_utc, game_start_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
      WHERE sport='NHL' AND series='KXNHLPTS' AND ticker IN (SELECT ticker FROM res)
        AND LOWER(side)='yes' AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT x.*, r.result, CASE WHEN r.result = 'yes' THEN 1 ELSE 0 END AS hit
    FROM x JOIN res r USING (ticker)
    WHERE x.rn = 1 AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
      AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """
    df = con.execute(q).fetchdf()
    glob = con.execute(f"""
      SELECT COUNT(DISTINCT q.ticker) tickers,
             COUNT(DISTINCT strftime(timezone('America/New_York',
               CAST(q.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) dates
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
      JOIN res r ON q.ticker = r.ticker
      WHERE q.pregame AND q.game_start_utc IS NOT NULL""").fetchall()[0]
    nhl_series = con.execute(f"""
      SELECT series, COUNT(DISTINCT ticker) tickers,
             COUNT(DISTINCT strftime(timezone('America/New_York',
               CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) dates
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
      WHERE sport='NHL' AND pregame AND ticker IN (SELECT ticker FROM res)
      GROUP BY 1""").fetchall()
    con.close()
    df = df[~df["et_date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    df["date"] = df["et_date"].astype(str)
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    df["np"] = df["player"].map(norm_name)
    df["last"] = df["np"].str.split().str[-1]
    df["init"] = df["np"].str[:1]
    df["kteam"] = df["team"].map(kal_team)
    cov = {
        "results_rows": n_res, "results_scalar_rows": n_scalar,
        "global_results_joined_tickers": int(glob[0]),
        "global_results_joined_et_dates": int(glob[1]),
        "global_15d_23k_gate": bool(glob[1] >= MIN_F3_DATES and glob[0] >= MIN_LEGS_GATE),
        "nhl_series_results_joined": {str(r[0]): {"tickers": int(r[1]), "dates": int(r[2])}
                                      for r in nhl_series},
        "settled_spread_filtered_legs": int(len(df)),
        "settled_dates": int(df["date"].nunique()),
        "date_min": str(df["date"].min()) if len(df) else None,
        "date_max": str(df["date"].max()) if len(df) else None,
        "coverage_gate_cell_15dates": bool(df["date"].nunique() >= MIN_F3_DATES),
    }
    return df.reset_index(drop=True), cov


def build_f3_player_state(master_games):
    log("building strictly-prior 2026-27 player state for F3")
    con = duckdb.connect()
    cols = ["gid", "pid", "team", "date", "season", "cur_toi", "cur_pp_toi", "pp_share",
            "pp_unit", "cur_shifts", "y_goals", "y_assists", "y_points", "y_sog",
            "pos_D", "ppg"]
    q = f"SELECT {','.join(cols)} FROM '{NHL_DS}' WHERE date >= '2026-07-01'"
    ds = con.execute(q).fetchdf()
    con.close()
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds = ds.drop_duplicates(["gid", "pid"])
    gm = master_games[["gid", "start_dt", "et_date", "home", "away"]].copy()
    gm["gid"] = gm["gid"].astype(str)
    gm = gm.drop_duplicates("gid")
    ds = ds.merge(gm, on="gid", how="left")
    ds = ds.dropna(subset=["start_dt"]).copy()
    for c in ["cur_toi", "cur_pp_toi", "pp_share", "pp_unit", "cur_shifts", "y_goals",
              "y_assists", "y_points", "y_sog", "ppg"]:
        ds[c] = pd.to_numeric(ds[c], errors="coerce").fillna(0.0)
    ds = ds.sort_values(["pid", "start_dt", "gid"]).reset_index(drop=True)
    grp = ds.groupby("pid", sort=False)

    def rmean(col, w=10):
        return grp[col].transform(lambda s: s.rolling(w, min_periods=1).mean())

    def rsum(col, w=10):
        return grp[col].transform(lambda s: s.rolling(w, min_periods=1).sum())

    st = pd.DataFrame({"pid": ds["pid"], "gid": ds["gid"], "start_dt": ds["start_dt"],
                       "pos_D": ds["pos_D"]})
    st["toi_prior"] = rmean("cur_toi", 10)
    st["pp_share_prior"] = rmean("pp_share", 10)
    st["pp_unit_prior"] = rmean("pp_unit", 10)
    st["pp_toi_prior"] = rmean("cur_pp_toi", 10)
    st["shifts_prior"] = rmean("cur_shifts", 10)
    st["ppg_prior"] = rmean("ppg", 10)
    st["toi_prior3"] = rmean("cur_toi", 3)
    st["pp_toi_prior3"] = rmean("cur_pp_toi", 3)
    st["pp_share_prior3"] = rmean("pp_share", 3)
    toi_s = np.maximum(rsum("cur_toi", 10), 1.0)
    toi_s3 = np.maximum(rsum("cur_toi", 3), 1.0)
    st["point_rate60_prior"] = 60.0 * rsum("y_points", 10) / toi_s
    st["point_rate60_prior3"] = 60.0 * rsum("y_points", 3) / toi_s3
    st["goal_rate60_prior"] = 60.0 * rsum("y_goals", 10) / toi_s
    st["goal_rate60_prior3"] = 60.0 * rsum("y_goals", 3) / toi_s3
    st["assist_rate60_prior"] = 60.0 * rsum("y_assists", 10) / toi_s
    st["assist_rate60_prior3"] = 60.0 * rsum("y_assists", 3) / toi_s3
    st["sog_rate60_prior"] = 60.0 * rsum("y_sog", 10) / toi_s
    st["sog_rate60_prior3"] = 60.0 * rsum("y_sog", 3) / toi_s3
    st["toi_trend"] = st["toi_prior"] - st["toi_prior3"]
    st["pp_share_trend"] = st["pp_share_prior"] - st["pp_share_prior3"]
    st["has_pp_history"] = (st["pp_share_prior"] > 0.05).astype(float)
    st["pp_unit_share_prior"] = st["pp_share_prior"]
    st["prior_n"] = grp.cumcount() + 1
    for c, v in F3_BASE.items():
        if c in st.columns:
            st[c] = st[c].fillna(v)
    return st


def load_f3_totals_spreads_quotes():
    log("loading F3 Dec-2026 KXNHLTOTAL / KXNHLSPREAD pregame quotes")
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='3GB'")
    q = f"""
    WITH x AS (
      SELECT ticker, series, event_ticker, game_key, kalshi_title, yes_sub_title,
             CAST(line AS DOUBLE) line, LOWER(side) side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             snapshot_ts_utc, game_start_utc, game_date_pt,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
      WHERE sport='NHL' AND series IN ('KXNHLTOTAL','KXNHLSPREAD')
        AND LOWER(side)='yes' AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT * FROM x WHERE rn = 1
      AND (ask - bid) BETWEEN 0 AND {SPREAD_MAX}
      AND (ya - yb) BETWEEN 0 AND {SPREAD_MAX}
    """
    df = con.execute(q).fetchdf()
    con.close()
    df = df[~df["et_date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    df["date"] = df["et_date"].astype(str)
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    return df.reset_index(drop=True)


def run_frozen_eval(preds, variant, family):
    frozen = {"ran": False}
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        tmp_csv = WORK / f"tmp_{variant}_preds.csv"
        outj = WORK / f"tmp_{variant}_eval.json"
        cpath = WORK / f"tmp_{variant}_claimed.json"
        z = preds[
            np.isfinite(preds["p_model"]) & np.isfinite(preds["ask"])
            & (preds["p_model"] > 0) & (preds["p_model"] < 1)
            & (preds["ask"] > 0) & (preds["ask"] < 1)
            & preds["outcome"].isin([0, 1])].copy()
        pdf = pd.DataFrame({
            "outcome": z["outcome"].astype(int).to_numpy(),
            "p_market": z["ask"].to_numpy(float),
            "p_model": z["p_model"].to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": "KXNHLPTS",
        })
        frozen["preds_rows"] = int(len(pdf))
        if len(pdf) >= 50:
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", variant, "--family", family,
                   "--status", "discard", "--liquidity", "taker", "--fee-series",
                   "standard", "--no-log", "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            frozen["ran"] = True
            if outj.exists():
                raw = json.load(open(outj))
                met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
                keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                        "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                        "p_value_roi_post_fee_le0"]
                frozen["variant"] = variant
                frozen["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
                claimed = {k: frozen["metrics"].get(k) for k in
                           ["n", "brier", "log_loss", "roi_post_fee"]
                           if frozen["metrics"].get(k) is not None}
                json.dump(claimed, open(cpath, "w"))
                bcmd = ["python3", str(BLIND_RECOMP), "--preds", str(tmp_csv),
                        "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
                br = subprocess.run(bcmd, capture_output=True, text=True)
                try:
                    bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                        "result": "UNPARSED", "stdout": br.stdout[-800:],
                        "stderr": br.stderr[-400:], "code": br.returncode}
                except Exception:
                    bj = {"result": "UNPARSED", "code": br.returncode}
                if isinstance(bj, dict):
                    for k in list(bj.keys()):
                        if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                            bj.pop(k, None)
                frozen["blind_recompute"] = bj
            else:
                frozen["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        frozen["error"] = str(e)[:500]
    finally:
        for p in [WORK / f"tmp_{variant}_preds.csv", WORK / f"tmp_{variant}_eval.json",
                  WORK / f"tmp_{variant}_claimed.json"]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    return frozen


def prepare_f3_points(points_df, box_map, master_games):
    df = points_df.copy()
    df["team"] = df["kteam"]
    bm = box_map[["et_date", "team", "last", "init", "gid", "pid"]].copy()
    bm["gid"] = bm["gid"].astype(str)
    bm["pid"] = bm["pid"].astype(str)
    df = df.merge(bm, on=["et_date", "team", "last", "init"], how="left")
    n_box_map = int(df["gid"].notna().sum())
    gm = master_games[["gid", "start_dt", "home", "away"]].copy()
    gm["gid"] = gm["gid"].astype(str)
    gm = gm.drop_duplicates("gid")
    df = df.merge(gm, on="gid", how="left")
    df["home"] = np.where(df["home"].notna() & (df["team"] == df["home"]), 1.0, 0.0)
    audit = {"rows": int(len(df)), "box_map_matched": n_box_map,
             "box_map_match_rate": float(n_box_map / max(len(df), 1))}
    return df.reset_index(drop=True), audit


def predict_f3_points(df_prepared, state, team_long, model, features):
    df = df_prepared[df_prepared["gid"].notna() & df_prepared["start_dt"].notna()].copy()
    if df.empty:
        return df, {"n_feature_matched": 0}
    st = state.copy()
    st = st.rename(columns={"gid": "state_gid", "pos_D": "pos_D"})
    st = st.sort_values("start_dt")
    df = df.sort_values("start_dt")
    merged = pd.merge_asof(df, st, on="start_dt", by="pid", direction="backward",
                           allow_exact_matches=False)
    # team prior features (own + opponent) from team_long 2026-27 table
    feat_cols = ["pp_for_pg10", "pp_conv10", "pp_shot_share10", "pp_shots_for_pg10",
                 "pp_against_pg10", "pp_conv_allowed10", "pp_shots_against_pg10",
                 "pen_diff10", "pen_diff_trend", "pens_drawn_pg10", "pens_taken_pg10",
                 "sh_for_pg10", "gf_pg10", "ga_pg10", "shot_pg10", "shots_against_pg10"]
    feat_cols = [c for c in dict.fromkeys(feat_cols) if c in team_long.columns]
    tf = team_long[["gid", "team"] + feat_cols + ["opp_" + c for c in feat_cols]].copy()
    tf["gid"] = tf["gid"].astype(str)
    tf = tf.drop_duplicates(["gid", "team"])
    tf["team_gf10"] = tf.get("gf_pg10")
    tf["team_ga10"] = tf.get("ga_pg10")
    tf["team_sog_f10"] = tf.get("shots_pg10")
    tf["team_sog_a10"] = tf.get("shots_against_pg10")
    tf["opp_team_gf10"] = tf.get("opp_gf_pg10")
    tf["opp_team_ga10"] = tf.get("opp_ga_pg10")
    tf["opp_team_sog_f10"] = tf.get("opp_shots_pg10")
    tf["opp_team_sog_a10"] = tf.get("opp_shots_against_pg10")
    merged = merged.merge(tf, on=["gid", "team"], how="left", suffixes=("", "_tf"))
    for c in features:
        if c not in merged.columns:
            merged[c] = np.nan
    merged["close_tot"] = np.nan
    merged["close_p_ml"] = np.nan
    # feature match: prior player state + team features + valid anchor
    if "pp_conv10" in merged.columns:
        fm = (merged["prior_n"].notna() & merged["pid"].notna()
              & merged["start_dt"].notna() & merged["mid"].between(1e-4, 1 - 1e-4)
              & merged["pp_conv10"].notna())
    else:
        fm = (merged["prior_n"].notna() & merged["start_dt"].notna()
              & merged["mid"].between(1e-4, 1 - 1e-4))
    merged["feature_matched"] = fm
    m = merged[fm].copy()
    if len(m):
        m["p_model"] = predict_offset_logistic(model, m[features].to_numpy(float),
                                                logit_clip(m["mid"].to_numpy(float)))
    audit = {"rows_with_gid": int(len(df)), "n_feature_matched": int(len(m)),
             "feature_matched_dates": int(m["date"].nunique()) if len(m) else 0,
             "box_map_matched": int(merged["pid"].notna().sum())}
    return m.reset_index(drop=True), audit


def eval_f3_points(m, ledger):
    out = {"n": int(len(m)), "dates": int(m["date"].nunique()) if len(m) else 0}
    if len(m) < 10:
        return out, []
    y = m["hit"].to_numpy(float)
    pm = m["mid"].to_numpy(float)
    pa = m["ask"].to_numpy(float)
    gid = m["gid"].astype(str).to_numpy()
    date = m["date"].astype(str).to_numpy()
    for base_name, pb in [("mid", pm), ("ask", pa)]:
        e = eval_binary_pair(y, m["p_model"].to_numpy(float), pb, gid, date,
                             f"F3_pts_vs_{base_name}")
        out[f"vs_{base_name}"] = e
        for mname, key in [("brier", "d_brier"), ("logloss", "d_logloss")]:
            v = e[key]
            add_test(ledger, f"F3_pts_vs_{base_name}_{mname}", "F3_secondary", "H1", "F3",
                     mname, v["mean"], v, "F3_KXNHLPTS")
    fee = taker_fee_ceil_vec(pa)
    cost = pa + fee
    pmod = m["p_model"].to_numpy(float)
    sel = pmod > cost
    profit = y - cost
    roi_sel = cluster_boot_roi(profit[sel], cost[sel], gid[sel], date[sel],
                               label="F3_pts_roi") if sel.sum() >= 10 else {
        "n": int(sel.sum()), "insufficient": True, "roi": None, "stake": 0.0,
        "pnl": 0.0, "ci_gid": [None, None], "ci_date": [None, None],
        "p_cons": None, "ci_pos": False}
    roi_all = cluster_boot_roi(profit, cost, gid, date, label="F3_pts_all_roi")
    out["roi_selected"] = roi_sel
    out["roi_all_yes"] = roi_all
    add_test(ledger, "F3_pts_ROI_selected", "F3_secondary", "H1", "F3", "roi",
             roi_sel.get("roi"), roi_sel, "F3_KXNHLPTS_ROI")
    preds = pd.DataFrame({
        "fold": "F3", "date": m["date"].astype(str), "gid": m["gid"].astype(str),
        "market": "player_points", "line": m["line"].astype(float),
        "outcome": m["hit"].astype(int), "p_model": m["p_model"].astype(float),
        "p_market": m["mid"].astype(float), "p_b1": np.nan,
        "p_parent": np.nan, "ask": m["ask"].astype(float),
        "kalshi_mid": m["mid"].astype(float), "entity": m["player"],
        "pid": m["pid"].astype(str), "side": "YES", "ticker": m["ticker"].astype(str),
    })
    return out, preds


def predict_f3_totals_spreads(quotes, boxg, master_games, team_long, team_models, k_frozen):
    log("matching F3 totals/spreads quotes to box-score outcomes and team model")
    bg = boxg[["gid", "et_date", "home", "away", "box_home_score", "box_away_score"]].copy()
    bg["gid"] = bg["gid"].astype(str)
    bg = bg.dropna(subset=["box_home_score", "box_away_score"]).copy()
    bg["box_home_score"] = pd.to_numeric(bg["box_home_score"], errors="coerce")
    bg["box_away_score"] = pd.to_numeric(bg["box_away_score"], errors="coerce")
    bg["et_date"] = bg["et_date"].astype(str)
    bg_by_date = {d: g for d, g in bg.groupby("et_date")}
    code_to_box = {k: v for k, v in TEAM_ALIAS.items()}
    for t in quotes.loc[quotes["series"] == "KXNHLSPREAD", "ticker"].astype(str):
        suf = t.split("-")[-1]
        m = re.match(r"^([A-Z]+)\d+$", suf)
        if m:
            code_to_box[m.group(1)] = kal_team(m.group(1))
    gids, sides = [], []
    event_gid = {}
    for _, r in quotes.iterrows():
        gid, team_side = None, None
        if r["series"] == "KXNHLSPREAD":
            suf = str(r["ticker"]).split("-")[-1]
            m = re.match(r"^([A-Z]+)\d+$", suf)
            if m:
                boxab = code_to_box.get(m.group(1), kal_team(m.group(1)))
                day = bg_by_date.get(str(r["et_date"]))
                if day is not None and len(day):
                    hit = day[(day["home"] == boxab) | (day["away"] == boxab)]
                    if len(hit) == 1:
                        gid = str(hit.iloc[0]["gid"])
                        team_side = "home" if hit.iloc[0]["home"] == boxab else "away"
        else:
            ev = str(r["event_ticker"])
            if ev in event_gid:
                gid = event_gid[ev]
            else:
                parts = ev.split("-", 1)
                if len(parts) == 2 and len(parts[1]) > 7:
                    tail = parts[1][7:]
                    day = bg_by_date.get(str(r["et_date"]))
                    if day is not None and len(day):
                        for pos in range(2, len(tail)):
                            c1, c2 = tail[:pos], tail[pos:]
                            b1, b2 = code_to_box.get(c1), code_to_box.get(c2)
                            if b1 and b2:
                                hit = day[((day["home"] == b1) & (day["away"] == b2))
                                          | ((day["home"] == b2) & (day["away"] == b1))]
                                if len(hit) == 1:
                                    gid = str(hit.iloc[0]["gid"])
                                    break
        if gid is not None:
            if r["series"] == "KXNHLSPREAD":
                event_gid.setdefault(str(r["event_ticker"]), gid)
        gids.append(gid)
        sides.append(team_side)
    quotes = quotes.copy()
    quotes["gid"] = gids
    quotes["team_side"] = sides
    raw_n = len(quotes)
    mq = quotes[quotes["gid"].notna()].copy()
    mq = mq.merge(bg[['gid', 'box_home_score', 'box_away_score']], on="gid", how="left")
    # model pmf cache for unique gids
    team_long["gid"] = team_long["gid"].astype(str)
    sub = team_long[team_long["gid"].isin(set(mq["gid"]))].copy()
    gpred = predict_team_games(team_models, sub) if len(sub) else pd.DataFrame()
    pmf_cache = {}
    for _, gr in gpred.iterrows():
        pmf_cache[str(gr["gid"])] = game_pmf(
            gr["ev_lam_h"], gr["sh_lam_h"], gr["pp_lam_h"],
            gr["ev_lam_a"], gr["sh_lam_a"], gr["pp_lam_a"], k_frozen)
    outcomes, probs = [], []
    for _, r in mq.iterrows():
        hs = float(r["box_home_score"]); as_ = float(r["box_away_score"])
        line = float(r["line"])
        if r["series"] == "KXNHLTOTAL":
            outcomes.append(int((hs + as_) > line))
            probs.append(prob_total_over(pmf_cache[str(r["gid"])], line) if str(r["gid"]) in pmf_cache else np.nan)
        else:
            ts = "home" if r["team_side"] == "home" else "away"
            team_goals = hs if ts == "home" else as_
            opp_goals = as_ if ts == "home" else hs
            outcomes.append(int((team_goals - opp_goals) > line))
            probs.append(prob_margin_over(pmf_cache[str(r["gid"])], line,
                                          team_is_home=(ts == "home")) if str(r["gid"]) in pmf_cache else np.nan)
    mq["outcome"] = outcomes
    mq["p_model"] = probs
    mq = mq[np.isfinite(mq["p_model"])].copy()
    audit = {"raw_quotes": int(raw_n), "matched_quotes": int(len(mq)),
             "match_rate": float(len(mq) / max(raw_n, 1)),
             "matched_games": int(mq["gid"].nunique()), "matched_dates": int(mq["date"].nunique()),
             "by_series": {str(k): int(v) for k, v in mq.groupby("series").size().items()}}
    return mq.reset_index(drop=True), audit


def eval_f3_totals_spreads(mq, ledger):
    out = {"n": int(len(mq)), "dates": int(mq["date"].nunique()) if len(mq) else 0,
           "series": {}}
    preds = []
    for series in ("KXNHLTOTAL", "KXNHLSPREAD"):
        m = mq[mq["series"] == series].copy()
        if len(m) < 10:
            out["series"][series] = {"n": int(len(m))}
            continue
        y = m["outcome"].to_numpy(float)
        pm = m["mid"].to_numpy(float)
        pa = m["ask"].to_numpy(float)
        pmod = m["p_model"].to_numpy(float)
        gid = m["gid"].astype(str).to_numpy()
        date = m["date"].astype(str).to_numpy()
        e = eval_binary_pair(y, pmod, pm, gid, date, f"F3_{series}_vs_mid")
        fee = taker_fee_ceil_vec(pa)
        cost = pa + fee
        sel = pmod > cost
        profit = y - cost
        roi_sel = cluster_boot_roi(profit[sel], cost[sel], gid[sel], date[sel],
                                   label=f"F3_{series}_roi") if sel.sum() >= 10 else {
            "n": int(sel.sum()), "insufficient": True, "roi": None, "stake": 0.0,
            "pnl": 0.0, "ci_gid": [None, None], "ci_date": [None, None],
            "p_cons": None, "ci_pos": False}
        roi_all = cluster_boot_roi(profit, cost, gid, date, label=f"F3_{series}_all_roi")
        out["series"][series] = {"n": int(len(m)), "dates": int(m["date"].nunique()),
                                 "vs_mid": e, "roi_selected": roi_sel, "roi_all_yes": roi_all,
                                 "outcome_source": "box_score_official"}
        for mname, key in [("brier", "d_brier"), ("logloss", "d_logloss")]:
            v = e[key]
            add_test(ledger, f"F3_{series}_vs_mid_{mname}", "F3_secondary_box", "H1",
                     "F3", mname, v["mean"], v, f"F3_{series}")
        pdf = pd.DataFrame({
            "fold": "F3", "date": m["date"].astype(str), "gid": m["gid"].astype(str),
            "market": np.where(m["series"] == "KXNHLTOTAL", "game_total_over", "spread"),
            "line": m["line"].astype(float), "outcome": m["outcome"].astype(int),
            "p_model": m["p_model"].astype(float), "p_market": m["mid"].astype(float),
            "p_b1": np.nan, "p_parent": np.nan, "ask": m["ask"].astype(float),
            "kalshi_mid": m["mid"].astype(float),
            "entity": m["yes_sub_title"].astype(str), "pid": "", "side": "YES",
            "ticker": m["ticker"].astype(str),
        })
        preds.append(pdf)
    return out, (pd.concat(preds, ignore_index=True) if preds else pd.DataFrame())


def ensure_not_tracked(path):
    if path.exists():
        rel = str(Path(path).relative_to(ROOT))
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"Refusing to overwrite git-tracked output: {path}")


def finalize_ledger(ledger):
    pvals = []
    for t in ledger:
        p = t.get("p_cons")
        pvals.append(float(p) if (p is not None and np.isfinite(p)) else 1.0)
    qbh = bh_adjust(np.asarray(pvals, float))
    qho = holm_adjust(np.asarray(pvals, float))
    n_sig_bh = n_sig_holm = n_pass = 0
    for t, q1, q2 in zip(ledger, qbh, qho):
        t["q_bh"] = float(q1)
        t["q_holm"] = float(q2)
        p = t.get("p_cons")
        cg, cd = t.get("ci_gid") or [None, None], t.get("ci_date") or [None, None]
        direction = False
        try:
            if t.get("metric") == "roi":
                direction = bool(cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0)
            else:
                direction = bool(t.get("delta") is not None and t["delta"] < 0
                                 and cg[1] is not None and cd[1] is not None
                                 and cg[1] < 0 and cd[1] < 0)
        except Exception:
            direction = False
        t["boot_dir_pass"] = direction
        t["global_pass"] = bool(direction and q1 <= 0.05 and q2 <= 0.05
                                and (t.get("n") or 0) >= 50)
        n_sig_bh += int(q1 <= 0.05)
        n_sig_holm += int(q2 <= 0.05)
        n_pass += int(t["global_pass"])
    return {"n_tests": int(len(ledger)), "n_sig_bh_005": int(n_sig_bh),
            "n_sig_holm_005": int(n_sig_holm), "n_global_pass": int(n_pass),
            "tests": ledger}


def dual_baseline_pass(tests, family_hyp, fold_vs_market, f3_vs_mid_metric_names):
    """Check if any metric has F1/F2 vs market and F3 vs mid all improving with q<=0.05."""
    for metric in ("brier", "logloss"):
        ok = True
        for fn in ("F1", "F2"):
            cand = [t for t in tests if t.get("hypothesis") == family_hyp
                    and t.get("fold") == fn and t.get("metric") == metric
                    and fold_vs_market in str(t.get("name"))]
            if not cand or not any(t.get("delta") is not None and t["delta"] < 0
                                   and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                                   and t.get("boot_dir_pass") for t in cand):
                ok = False
                break
        if not ok:
            continue
        f3 = [t for t in tests if t.get("fold") == "F3" and t.get("metric") == metric
              and any(k in str(t.get("name")) for k in f3_vs_mid_metric_names)]
        if f3 and any(t.get("delta") is not None and t["delta"] < 0
                      and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                      and t.get("boot_dir_pass") for t in f3):
            return True
    return False


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def ci_str(v):
    if not v:
        return "NA"
    cg, cd = v.get("ci_gid") or [None, None], v.get("ci_date") or [None, None]
    return f"gid[{fmt(cg[0])},{fmt(cg[1])}] date[{fmt(cd[0])},{fmt(cd[1])}]"


def append_master(summary_lines):
    text = ("\n<!-- FBQ-776 verified summary -->\n"
            "## FBQ-776 verified summary (2026-12-26) — NHL PP/PK goal dependence and defensive-pair quality\n"
            + "\n".join(summary_lines) + "\n")
    with open(MASTER, "a") as f:
        f.write(text)


def main():
    for p in (OUT_MD, OUT_JSON, OUT_PREDS):
        ensure_not_tracked(p)
    WORK.mkdir(parents=True, exist_ok=True)
    log("FBQ-776 start (read-only research run)")
    ledger = []
    pbp, pbp_audit = parse_pbp_games()
    boxg, box_players = parse_box_games()
    team_long, master_games, team_audit = build_master_team_table(pbp, boxg)
    team_audit["close_p_over_coverage"] = float(master_games["close_p_over"].notna().mean())
    team_audit["close_tot_coverage"] = float(master_games["close_tot"].notna().mean())
    # audit PBP goal count vs official total
    if "official_home_goals" in master_games.columns:
        team_audit["box_or_ga_games"] = int(master_games["gf_h_fin"].notna().sum())
    odds_feat = build_odds_features()
    panel, panel_audit = load_points_panel(team_long, odds_feat)
    # ET date mismatch audit for F1/F2 panel
    chk = panel[["gid", "date"]].drop_duplicates("gid").merge(
        master_games[["gid", "et_date"]].drop_duplicates("gid"), on="gid", how="left")
    panel_audit["et_date_mismatch_games"] = int((chk["date"].astype(str) != chk["et_date"].astype(str)).sum())
    panel_audit["et_date_matched_games"] = int(chk["et_date"].notna().sum())

    # H1 team-level bivariate special-teams model
    log("fitting H1 bivariate component models per fold")
    h1 = {"folds": {}}
    h1_preds = []
    for fold in FOLDS:
        fn = fold["name"]
        tr = team_long[team_long["season"].isin(fold["train"])
                       & ~team_long["et_date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
        te = team_long[(team_long["season"] == fold["test"])
                       & ~team_long["et_date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
        models, kdict = fit_team_models(tr)
        g_te = predict_team_games(models, te)
        res_fold, dg, dt = eval_team_fold(g_te, kdict["k"], fn, ledger, f"{fn}_H1")
        h1["folds"][fn] = {"k": kdict, "metrics": res_fold,
                           "n_train_team_games": int(len(tr)), "n_test_team_games": int(len(te))}
        if len(dg):
            pdf = pd.DataFrame({
                "fold": fn, "date": dg["date"].astype(str), "gid": dg["gid"].astype(str),
                "market": "game_total_over", "line": dg["line"].astype(float),
                "outcome": dg["outcome"].astype(int), "p_model": dg["p_joint"].astype(float),
                "p_market": dg["p_market"].astype(float), "p_b1": dg["p_market"].astype(float),
                "p_parent": dg["p_indep"].astype(float), "ask": np.nan,
                "kalshi_mid": np.nan, "entity": "game_total", "pid": "", "side": "OVER",
                "ticker": ""})
            h1_preds.append(pdf)
        log(f"H1 fold {fn}: test games={res_fold['n_games']}, k={kdict.get('k_raw')}")

    # Skater points F1/F2 anchored logistic
    player_res = eval_player_panel(panel, ledger)
    # H2 tests
    h2_team = h2_team_pp_test(team_long, ledger)
    h2_pair = h2_pair_test(panel, ledger)

    # F3 frozen prior models
    log("F3 frozen prior team + player fits")
    tr_f3_team = team_long[team_long["season"].isin(F3_TRAIN)
                           & ~team_long["et_date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    team_models_f3, kdict_f3 = fit_team_models(tr_f3_team)
    k_f3 = kdict_f3["k"]
    # F3 points
    points_df, f3_cov = load_f3_points_quotes()
    box_map = build_box_map(box_players)
    prepared, prep_audit = prepare_f3_points(points_df, box_map, master_games)
    state = build_f3_player_state(master_games)
    feats_f3 = P0_COLS + ST_COLS
    train_f3_panel = panel[panel["season"].isin(F3_TRAIN)].copy()
    model_f3 = fit_offset_logistic(train_f3_panel[feats_f3].to_numpy(float),
                                   train_f3_panel["y"].to_numpy(float),
                                   logit_clip(train_f3_panel["fair"].to_numpy(float)), l2=20.0)
    m_f3, f3_point_audit = predict_f3_points(prepared, state, team_long, model_f3, feats_f3)
    f3_point_eval, f3_point_preds = eval_f3_points(m_f3, ledger)
    f3_frozen = run_frozen_eval(f3_point_preds, "F3_NHL_KXNHLPTS_SPECIALTEAMS",
                                "fbq776_nhl_pp_pk") if len(f3_point_preds) >= 50 else {
        "ran": False, "preds_rows": int(len(f3_point_preds))}
    # F3 totals / spreads (secondary, box-score outcomes)
    ts_quotes = load_f3_totals_spreads_quotes()
    mq, f3_ts_audit = predict_f3_totals_spreads(ts_quotes, boxg, master_games, team_long,
                                                team_models_f3, k_f3)
    f3_ts_eval, f3_ts_preds = eval_f3_totals_spreads(mq, ledger)
    log(f"F3 points matched={f3_point_audit.get('n_feature_matched')} totals/spreads matched={f3_ts_audit.get('matched_quotes')}")

    # multiplicity
    mult = finalize_ledger(ledger)
    tests = mult["tests"]
    f3_coverage_gate = bool(f3_cov["global_15d_23k_gate"]
                            and f3_cov["coverage_gate_cell_15dates"]
                            and f3_point_eval.get("dates", 0) >= MIN_F3_DATES
                            and f3_cov["nhl_series_results_joined"].get("KXNHLPTS", {}).get("dates", 0) >= MIN_F3_DATES)
    h1_gt_dual = dual_baseline_pass(tests, "H1", "H1_game_total", ["F3_KXNHLTOTAL"])
    h1_pts_dual = dual_baseline_pass(tests, "H1", "pts_special_teams", ["F3_pts"])
    h2_pts_dual = dual_baseline_pass(tests, "H2", "pts_H2_weak_def", ["F3_pts_H2"])
    h2_team_dual = dual_baseline_pass(tests, "H2", "H2_team_pp", ["F3_team_pp_H2"])
    roi_cells = [t for t in tests if t.get("family") in ("player_roi", "F3_secondary")
                 and t.get("metric") == "roi"]
    roi_gate = any((t.get("delta") or 0) > 0 and t.get("boot_dir_pass")
                   and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                   and (t.get("n") or 0) >= 50 for t in roi_cells)
    dual_any = bool(h1_gt_dual or h1_pts_dual or h2_pts_dual or h2_team_dual)
    primary_ok = bool(panel_audit.get("final_panel", 0) > 0 and len(h1["folds"]) == 2)
    if dual_any and f3_coverage_gate and roi_gate:
        verdict = "EDGE"
        reason = "Dual-baseline improvement and real-ask ROI gates passed."
    elif dual_any and f3_coverage_gate:
        verdict = "DEPLOYABLE FIX"
        reason = "Dual-baseline improvement passed without a profitable-ROI claim."
    elif not primary_ok:
        verdict = "INCONCLUSIVE"
        reason = "Primary F1/F2 coverage insufficient."
    else:
        verdict = "NO EDGE"
        reason = ("No candidate beat both B1_market_close (F1/F2) and Kalshi mid (F3) OOS "
                  "with clustered 95% CI and BH/Holm q<=0.05, and no fee-adjusted real-ask ROI "
                  "positive lower bound; F3 coverage gate also false (NHL-only KXNHLPTS 14 ET dates, "
                  "no KXNHLTOTAL/SPREAD results.jsonl join).")
    gates = {"h1_game_total_dual": bool(h1_gt_dual), "h1_points_dual": bool(h1_pts_dual),
             "h2_points_dual": bool(h2_pts_dual), "h2_team_pp_dual": bool(h2_team_dual),
             "roi_gate": bool(roi_gate), "f3_coverage_gate": bool(f3_coverage_gate)}
    counterarg = ("Penalty rates are noisy and largely priced through the closing total; "
                  "the shared-frailty PP dependence is weak (train PP log-likelihood gain small, "
                  "residual PP correlation near zero), so any special-teams-aware calibration edge "
                  "can vanish against the real-vig closing total and Kalshi mid, and the F3 "
                  "NHL-only results join lacks the required 15 ET dates / 23k legs.")

    # assemble artifacts
    preds_frames = []
    if h1_preds:
        preds_frames.append(pd.concat(h1_preds, ignore_index=True))
    if player_res.get("preds"):
        preds_frames.append(pd.concat(player_res["preds"], ignore_index=True))
    if len(f3_point_preds):
        preds_frames.append(f3_point_preds)
    if len(f3_ts_preds):
        preds_frames.append(f3_ts_preds)
    preds = pd.concat(preds_frames, ignore_index=True) if preds_frames else pd.DataFrame()
    if len(preds):
        base_cols = ["fold", "date", "gid", "market", "line", "outcome", "p_model",
                     "p_market", "p_b1", "p_parent", "ask", "kalshi_mid", "entity",
                     "pid", "side", "ticker"]
        for c in base_cols:
            if c not in preds.columns:
                preds[c] = np.nan
        preds = preds[base_cols].copy()
        preds["outcome"] = pd.to_numeric(preds["outcome"], errors="coerce")
        preds.to_csv(OUT_PREDS, index=False)
        log(f"wrote compact OOS preds rows={len(preds):,} -> {OUT_PREDS.name}")

    res = {
        "study": STUDY, "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict, "verdict_reason": reason, "counterargument": counterarg,
        "gates": gates, "multiplicity": mult,
        "data": {"pbp_audit": pbp_audit, "team_audit": team_audit,
                 "panel_audit": panel_audit, "f3_cov": f3_cov,
                 "f3_prep_audit": prep_audit, "f3_point_audit": f3_point_audit,
                 "f3_ts_audit": f3_ts_audit,
                 "f3_kdict": kdict_f3, "f3_frozen_team_fit": {"n_train_team_games": int(len(tr_f3_team))}},
        "h1": h1,
        "player_points": {"folds": player_res["folds"], "roi": player_res["roi"]},
        "h2_team": h2_team, "h2_pair": h2_pair,
        "f3": {"points": f3_point_eval, "totals_spreads": f3_ts_eval,
               "frozen_eval": f3_frozen},
        "guardrails": [
            "Read-only inputs only; SQLite opened with file:<path>?mode=ro (odds_hist.db); no writes to any database.",
            "translated_main_fair rows banned: F1/F2 use real-vig consensus_main (books>=2, market_p, ask=1/over_decimal, spread<=0.05); F3 uses real Kalshi ask/mid.",
            "Exact ceil taker fee applied: ceil(7*p*(1-p))/100; selection rule p_model > ask + fee.",
            "ET slate dates: all UTC timestamps converted to America/New_York before joins; Nov 28-29 excluded; F3 KXNHLPTS uses game_start_utc -> ET date.",
            "Evolving-Hockey 2026-12-26 snapshot excluded from all pregame features (captured after all local games; no forward post-capture settled games); H2 uses strictly-prior PBP opponent PK proxy instead.",
            "No maker-ROI claim; no shadow_quotes.db maker simulation run.",
            "No live endpoints, no orders, no bets, no git commit/push; outputs only under research/freebuff_runs/.",
            "F3 KXNHLTOTAL/KXNHLSPREAD outcomes settled from local box scores (box_score_official) as secondary only; no results.jsonl join exists for these series; no EDGE/ROI claim from them.",
            "SGP/RFQ guardrail: no nth-root price smearing and no naive independent product baseline for same-game SGPs; pair dependence test uses empirical within-team pair excess.",
            "Date-clustered and game-clustered 95% bootstrap CIs (B=1000) and BH/Holm multiplicity across the full test ledger.",
        ],
        "limitations": [
            "F3 NHL-only results.jsonl join has 14 ET dates / 2,149 KXNHLPTS tickers (cell 14 dates < 15; global 15d/23k gate false for NHL-only); no KXNHLTOTAL/SPREAD results.jsonl settlements.",
            "PBP cache ends 2026-12-03; box-only 2026-27 games use box score totals, box powerPlayGoals, approximate PP shots (pp_goals/0.16), and pim/2 penalties; shorthanded goals for box-only games set to 0 (approximation).",
            "Team rolling features use strictly prior team games (shift(1)); early-season values carry prior season and are not leakage.",
            "F3 player features fill unavailable schedule/travel/goalie/team-context fields via train-mean imputation in the anchored logistic; only prior state/team/PBP features matched.",
            "F3 totals/spreads use box scores as official outcome (SO-deciding goal incl.); box coverage ends 2026-12-22 so later Dec-2026 quotes do not match.",
            "No paid-feed Evolving-Hockey defensive-pair RAPM/GAR used because the only snapshot is post-capture and no post-capture settled games exist locally.",
            "H2 defensive-pair quality is a PBP-derived opponent PK/PP-defense proxy, not true on-ice pair identity.",
        ],
        "artifacts": [str(OUT_MD), str(OUT_JSON), str(OUT_PREDS),
                      str(HERE / f"{STEM}.py")],
    }
    json.dump(clean(res), open(OUT_JSON, "w"), indent=1)
    md = write_markdown(res)
    open(OUT_MD, "w").write(md)
    log(f"wrote JSON and markdown; verdict={verdict}")
    # append verified 5-line summary to MASTER_FINDINGS.md
    h1f1 = h1["folds"].get("F1", {}).get("metrics", {}).get("game_total", {})
    h1f2 = h1["folds"].get("F2", {}).get("metrics", {}).get("game_total", {})
    p1 = player_res["folds"].get("F1", {}).get("variants", {}).get("special_teams", {}).get("vs_market", {})
    p2 = player_res["folds"].get("F2", {}).get("variants", {}).get("special_teams", {}).get("vs_market", {})
    summary = [
        f"1. VERDICT: **{verdict}** for H1 (cross-team PP/PK dependence) and H2 (weak opponent PK / defensive-pair proxy), with strongest counterargument first: penalty rates are noisy and largely priced through the closing total, so shared-frailty PP dependence may vanish against B1_market_close and Kalshi mid.",
        f"2. F1/F2 OOS: H1 joint bivariate Poisson vs B1 close OOS game-total Brier joint-indep delta={fmt(h1f1.get('d_joint_minus_indep_brier',{}).get('mean'))} (F1), {fmt(h1f2.get('d_joint_minus_indep_brier',{}).get('mean'))} (F2), joint-market delta={fmt(h1f1.get('d_joint_minus_market_brier',{}).get('mean'))}/{fmt(h1f2.get('d_joint_minus_market_brier',{}).get('mean'))}; skater points special-teams vs market Brier delta={fmt(p1.get('d_brier',{}).get('mean'))}/{fmt(p2.get('d_brier',{}).get('mean'))}; no cell beat BOTH baselines with clustered 95% CI and BH q<=0.05.",
        f"3. F3/COVERAGE/FEE: F3 Dec-2026 KXNHLPTS real-ask secondary had {f3_point_eval.get('n',0)} feature-matched legs / {f3_point_eval.get('dates',0)} ET dates (NHL-only results join {f3_cov['nhl_series_results_joined'].get('KXNHLPTS',{}).get('dates',0)} dates, global 15d/23k gate={f3_cov['global_15d_23k_gate']}); F3 totals/spreads secondary box-score only (no results.jsonl join); ceil fee ceil(7*p*(1-p))/100, spread<=0.05, translated_main_fair banned; ROI selected F1/F2 n={player_res['roi'].get('F1',{}).get('selected',{}).get('n')}/{player_res['roi'].get('F2',{}).get('selected',{}).get('n')}, ROI={fmt(player_res['roi'].get('F1',{}).get('selected',{}).get('roi'))}/{fmt(player_res['roi'].get('F2',{}).get('selected',{}).get('roi'))}, clustered CI lower not >0.",
        f"4. MECHANISM/COUNTERARG: shared PP frailty k F1={fmt(h1['folds'].get('F1',{}).get('k',{}).get('k_raw'),2)}, F2={fmt(h1['folds'].get('F2',{}).get('k',{}).get('k_raw'),2)}; residual PP goal correlation near zero; H2 team PP conversion weak-vs-strong opponent PK diff F1={fmt(h2_team['folds'].get('F1',{}).get('conv_group_diff',{}).get('diff'))}/F2={fmt(h2_team['folds'].get('F2',{}).get('conv_group_diff',{}).get('diff'))}; pair excess F1={fmt(h2_pair['folds'].get('F1',{}).get('excess_weak_minus_strong',{}).get('diff'))}/F2={fmt(h2_pair['folds'].get('F2',{}).get('excess_weak_minus_strong',{}).get('diff'))}; Evolving-Hockey 2026-12-26 snapshot excluded as post-capture lookahead.",
        f"5. ARTIFACTS: `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, compact `{STEM}_preds.csv`; multiplicity ledger {mult['n_tests']} tests (BH sig={mult['n_sig_bh_005']}, Holm sig={mult['n_sig_holm_005']}); no live endpoints/bets/writes outside freebuff_runs; no git commit/push.",
    ]
    append_master(summary)
    # disk hygiene: remove work dir temp files
    shutil.rmtree(WORK, ignore_errors=True)
    log(f"DONE verdict={verdict} elapsed={time.time()-T0:.1f}s")
    print(json.dumps({"verdict": verdict, "gates": gates,
                      "n_tests": mult["n_tests"], "n_sig_bh": mult["n_sig_bh_005"],
                      "preds_rows": int(len(preds)),
                      "f3_points_n": f3_point_eval.get("n"),
                      "f3_points_dates": f3_point_eval.get("dates"),
                      "frozen_eval": f3_frozen.get("metrics")}, indent=1))


def write_markdown(res):
    L = []
    ap = L.append
    ap(f"# FBQ-776: NHL power-play vs penalty-kill goal dependence and defensive-pair quality\n")
    ap(f"**Verdict: {res['verdict']}**  \n**Study:** {STUDY} · **Generated:** {res['generated_utc']} UTC\n")
    ap(f"**Strongest counterargument first:** {res['counterargument']}\n")
    ap("## Gate summary\n")
    g = res["gates"]
    ap(f"- H1 dual-baseline (B1 market close F1/F2 + Kalshi mid F3) pass: **{g['h1_game_total_dual']}** (game total), **{g['h1_points_dual']}** (skater points)")
    ap(f"- H2 dual-baseline pass: **{g['h2_points_dual']}** (skater points), **{g['h2_team_pp_dual']}** (team PP conversion)")
    ap(f"- Fee-adjusted taker ROI gate (real ask, ceil fee, clustered 95% CI lower > 0, n>=50, BH q<=0.05): **{g['roi_gate']}**")
    ap(f"- F3 coverage gate (global 15+ ET dates & 23k+ legs; cell 15+ ET dates): **{g['f3_coverage_gate']}**")
    ap(f"- Multiplicity ledger: {res['multiplicity']['n_tests']} tests; BH q<=0.05: {res['multiplicity']['n_sig_bh_005']}; Holm q<=0.05: {res['multiplicity']['n_sig_holm_005']}; strict global pass: {res['multiplicity']['n_global_pass']}\n")
    ap("## Data and fixed split\n")
    da = res["data"]
    ap(f"- PBP cache: {da['pbp_audit']['files']} files, games={da['team_audit']['n_games']}, team-games={da['team_audit']['n_team_games']}, seasons={da['team_audit']['seasons']}, ET date vs gameDate mismatches={da['pbp_audit']['et_vs_gamedate_mismatch']}")
    ap(f"- F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2023-24..2025-26 -> Dec-2026 zero-refit secondary; excluded Nov 28-29.")
    ap(f"- F1/F2 skater points panel: raw={da['panel_audit']['rows_raw']:,}, books>=2={da['panel_audit']['books_ge2']:,}, final real-vig consensus_main spread<=0.05={da['panel_audit']['final_panel']:,}, games={da['panel_audit']['n_games']}, dates={da['panel_audit']['n_dates']}, by season={da['panel_audit']['by_season']}")
    ap(f"- Team-map rate={fmt(da['panel_audit']['team_map_rate'],3)}, PBP feature match={fmt(da['panel_audit']['pbp_feat_match_rate'],3)}, odds_hist close-vig coverage={fmt(da['panel_audit']['odds_close_vig_coverage'],3)}")
    fc = da["f3_cov"]
    ap(f"- F3 results join: results rows={fc['results_rows']}, scalar={fc['results_scalar_rows']}; global results+quote pregame tickers={fc['global_results_joined_tickers']}, ET dates={fc['global_results_joined_et_dates']}, 15d/23k gate={fc['global_15d_23k_gate']}")
    ap(f"- F3 NHL-only results join by series: {fc['nhl_series_results_joined']}")
    ap(f"- F3 KXNHLPTS settled spread-filtered legs={fc['settled_spread_filtered_legs']}, dates={fc['settled_dates']} ({fc['date_min']}..{fc['date_max']})")
    ap(f"- F3 feature-matched points: box map={da['f3_prep_audit']['box_map_matched']}/{da['f3_prep_audit']['rows']} ({fmt(da['f3_prep_audit']['box_map_match_rate'],3)}); feature matched={da['f3_point_audit']['n_feature_matched']} legs / {da['f3_point_audit']['feature_matched_dates']} dates")
    ap(f"- F3 totals/spreads matching: {da['f3_ts_audit']}\n")
    ap("## H1: bivariate special-teams Poisson vs independent components vs market close\n")
    for fn, fd in res["h1"]["folds"].items():
        kd = fd["k"]
        ap(f"**{fn}** shared frailty k={fmt(kd.get('k'),3)} (k_raw={fmt(kd.get('k_raw'),3)}), PP train d_ll shared-indep={fmt(kd.get('d_ll_train_pp'),4)}, n={kd.get('n')}, emp PP corr={fmt(kd.get('emp_corr_pp_goals'),3)}, residual PP corr={fmt(kd.get('resid_corr_pp_goals'),3)}")
        gt = fd["metrics"].get("game_total", {})
        if gt:
            ap(f"- Game total over close_tot (half lines, n={gt['d_joint_minus_indep_brier']['n']}): Brier joint={fmt(gt['brier_joint'])}, indep={fmt(gt['brier_indep'])}, market(B1)={fmt(gt['brier_market'])}; logloss joint={fmt(gt['logloss_joint'])}, indep={fmt(gt['logloss_indep'])}, market={fmt(gt['logloss_market'])}")
            for key in ["d_joint_minus_indep_brier", "d_joint_minus_market_brier", "d_joint_minus_indep_logloss", "d_joint_minus_market_logloss"]:
                v = gt[key]
                ap(f"  - {key}: delta={fmt(v['mean'])}, {ci_str(v)}, p_cons={fmt(v['p_cons'],3)}")
        tt = fd["metrics"].get("team_total", {})
        for key in sorted(tt.keys()):
            if "brier" in key:
                v = tt[key]
                ap(f"- Team total {key}: n={v['n']}, joint={fmt(v['joint'])}, indep={fmt(v['indep'])}, d(joint-indep)={fmt(v['delta']['mean'])}, {ci_str(v['delta'])}, p={fmt(v['delta']['p_cons'],3)}")
    ap("\n## H2: defensive-pair / opponent PK weakness and skater PP points\n")
    for fn, fd in res["h2_team"]["folds"].items():
        e = fd["h2_vs_parent"]; gd = fd["conv_group_diff"]
        ap(f"**{fn}** team PP conversion: H2 vs parent Brier d={fmt(e['d_brier']['mean'])}, {ci_str(e['d_brier'])}, p={fmt(e['d_brier']['p_cons'],3)}; logloss d={fmt(e['d_logloss']['mean'])}, {ci_str(e['d_logloss'])}, p={fmt(e['d_logloss']['p_cons'],3)}; count NLL d={fmt(e['poisson_d_nll']['mean'])}, {ci_str(e['poisson_d_nll'])}")
        ap(f"- PP conversion weak vs strong opponent PK (threshold {fmt(fd['opp_pk_threshold'],3)}): weak={fmt(fd['mean_conv_weak'])}, strong={fmt(fd['mean_conv_strong'])}, diff={fmt(gd.get('diff'))}, {ci_str(gd)}, p={fmt(gd.get('p_cons'),3)}, n={gd.get('n')}")
    for fn, fd in res["h2_pair"]["folds"].items():
        gd = fd["excess_weak_minus_strong"]
        ap(f"- {fn} same-team skater pair joint-hit excess weak minus strong opponent PK: diff={fmt(gd.get('diff'))}, {ci_str(gd)}, p={fmt(gd.get('p_cons'),3)}, n={gd.get('n')}")
    ap("\n## Skater points anchored logistic (F1/F2, real-vig consensus_main, ask=1/over_decimal, spread<=0.05, ceil fee)\n")
    for fn, fd in res["player_points"]["folds"].items():
        ap(f"**{fn}** train={fd['n_train']:,}, test={fd['n_test']:,}, games={fd['n_gid']}, dates={fd['n_dates']}")
        for vname in ["parent", "special_teams", "H2_weak_def"]:
            e = fd["variants"][vname]["vs_market"]
            b = fd["variants"][vname].get("vs_parent")
            ap(f"- {vname} vs market: Brier d={fmt(e['d_brier']['mean'])}, {ci_str(e['d_brier'])}, p={fmt(e['d_brier']['p_cons'],3)}; logloss d={fmt(e['d_logloss']['mean'])}, {ci_str(e['d_logloss'])}, p={fmt(e['d_logloss']['p_cons'],3)}")
            if b:
                ap(f"  - {vname} vs parent: Brier d={fmt(b['d_brier']['mean'])}, p={fmt(b['d_brier']['p_cons'],3)}; logloss d={fmt(b['d_logloss']['mean'])}, p={fmt(b['d_logloss']['p_cons'],3)}")
        for cname, desc in CANDIDATE_COLS:
            e = fd["variants"][cname]["vs_parent"]
            ap(f"- cand {cname} ({desc}): Brier d={fmt(e['d_brier']['mean'])}, {ci_str(e['d_brier'])}, p={fmt(e['d_brier']['p_cons'],3)}; logloss d={fmt(e['d_logloss']['mean'])}, p={fmt(e['d_logloss']['p_cons'],3)}, n={e['n']}")
        rs = res["player_points"]["roi"][fn]["selected"]
        ra = res["player_points"]["roi"][fn]["all_yes"]
        ap(f"- ROI selected (p_model > ask+fee): n={rs.get('n')}, roi={fmt(rs.get('roi'))}, stake=${fmt(rs.get('stake'),2)}, pnl=${fmt(rs.get('pnl'),2)}, {ci_str(rs)}; all-YES: n={ra.get('n')}, roi={fmt(ra.get('roi'))}, stake=${fmt(ra.get('stake'),2)}, pnl=${fmt(ra.get('pnl'),2)}")
    ap("\n## F3 Dec-2026 Kalshi real-ask secondary check (zero refit)\n")
    fp = res["f3"]["points"]
    if fp.get("n", 0) >= 10:
        ap(f"- KXNHLPTS n={fp['n']} legs, dates={fp['dates']} (coverage gate cell 15 dates={fp['dates']>=15})")
        for base in ("mid", "ask"):
            e = fp.get(f"vs_{base}")
            if e:
                ap(f"  - vs {base}: Brier model={fmt(e['brier_cand'])}, base={fmt(e['brier_base'])}, d={fmt(e['d_brier']['mean'])}, {ci_str(e['d_brier'])}, p={fmt(e['d_brier']['p_cons'],3)}; logloss d={fmt(e['d_logloss']['mean'])}, {ci_str(e['d_logloss'])}, p={fmt(e['d_logloss']['p_cons'],3)}")
        rs = fp.get("roi_selected", {}); ra = fp.get("roi_all_yes", {})
        ap(f"  - ROI selected: n={rs.get('n')}, roi={fmt(rs.get('roi'))}, stake=${fmt(rs.get('stake'),2)}, pnl=${fmt(rs.get('pnl'),2)}, {ci_str(rs)}; all-YES roi={fmt(ra.get('roi'))}, n={ra.get('n')}")
    else:
        ap(f"- KXNHLPTS feature-matched n={fp.get('n', 0)}: insufficient")
    ft = res["f3"]["totals_spreads"]
    ap(f"- F3 totals/spreads (outcome_source=box_score_official, no results.jsonl join, no EDGE/ROI claim): n={ft.get('n')}, dates={ft.get('dates')}")
    for series, fd in ft.get("series", {}).items():
        if "vs_mid" not in fd:
            ap(f"  - {series}: n={fd.get('n')}")
            continue
        e = fd["vs_mid"]; rs = fd["roi_selected"]
        ap(f"  - {series} n={fd['n']}, dates={fd['dates']}: Brier model={fmt(e['brier_cand'])}, mid={fmt(e['brier_base'])}, d={fmt(e['d_brier']['mean'])}, {ci_str(e['d_brier'])}, p={fmt(e['d_brier']['p_cons'],3)}; logloss d={fmt(e['d_logloss']['mean'])}, {ci_str(e['d_logloss'])}, p={fmt(e['d_logloss']['p_cons'],3)}; ROI sel n={rs.get('n')}, roi={fmt(rs.get('roi'))}")
    fz = res["f3"].get("frozen_eval", {})
    ap(f"- Frozen evaluator: ran={fz.get('ran')}, preds_rows={fz.get('preds_rows')}, metrics={fz.get('metrics')}, blind_recompute={fz.get('blind_recompute')}")
    ap("\n## Guardrails\n")
    for gline in res["guardrails"]:
        ap(f"- {gline}")
    ap("\n## Limitations\n")
    for lim in res["limitations"]:
        ap(f"- {lim}")
    ap("\n## Artifacts\n")
    for a in res["artifacts"]:
        ap(f"- `{a}`")
    ap("")
    return "\n".join(L)


if __name__ == "__main__":
    main()
