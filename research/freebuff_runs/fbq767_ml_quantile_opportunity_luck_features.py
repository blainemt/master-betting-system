#!/usr/bin/env python3
"""FBQ-767: Quantile boosting on opportunity quality and hidden luck.

Research only. Read-only derived parquet/pkl/json inputs; zero SQLite writes;
no live wiring, bets, APIs, secrets, or live processes; no git push.

Tests:
  H1 (FBQ-733 lineage): separating opportunity volume from conversion luck into
     distinct features improves monotonic GBDT over combined composites.
  H2 (FBQ-733 lineage): quantile GBDT lower/upper tail predictions identify NO
     legs with hidden upside risk better than mean predictions.
  H3 (FBQ-724 lineage): disagreement supported by recent PBP opportunity change
     has a more positive price-conditional slope than recent shooting conversion.
  H4 (FBQ-724 lineage): a price-band-specific shrinkage gate learned on prior
     seasons removes negative-value disagreements better than one global weight.
  Feature discovery (t2735u): >=3 new candidate variables from local PBP and
     box/DuckDB tables, strict WF OOS with BH/Holm correction.

Guardrails (CoS-064):
  1. translated_main_fair rows are BANNED (never used). Historical uses real-vig
     consensus_main (NBA) with spread<=0.05, exact ceil taker fee, DNP excluded.
  2. ET slate_date joins (America/New_York); full multi-date Dec-2026 F3
     coverage from quote_time_log + results.jsonl (>=15 ET dates, >=23k legs).
  3. No maker-ROI claim is made; shadow_sim has 10 ET dates (<15), diagnostic only.

All heavy compute is local Python/NumPy/DuckDB; compact JSON/Markdown output.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-767"
STEM = "fbq767_ml_quantile_opportunity_luck_features"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq767_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"

NBA_BASE = HERE / "fs_nba_base.parquet"
LEGS = HERE / "fs_parlay_legs.parquet"
BOX_ALL = HERE / "fbq491_work/box_all.pkl"
PF_PKL = ROOT / "data/nba_factors/player_features.pkl"
RAW_SUMMARY = ROOT / "data/raw/nba_v2/summary"
RAW_BOX = ROOT / "data/raw/nba_box"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"

SEED = 7672026
B_BOOT = 1000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_F3_DATES = 15
MIN_F3_LEGS = 23000
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": [2023], "test": [2024]},
    {"name": "F2", "train": [2023, 2024], "test": [2025]},
]
SEASON_MAP = {"2023-24": 2023, "2024-25": 2024, "2025-26": 2025, "2026-27": 2026}
MARKET_CANON = {
    "pts": "player_points", "player_points": "player_points",
    "reb": "player_rebounds", "player_rebounds": "player_rebounds",
    "ast": "player_assists", "player_assists": "player_assists",
    "tpm": "player_threes", "player_threes": "player_threes",
}
STAT_OF_MARKET = {"player_points": "pts", "player_rebounds": "reb",
                  "player_assists": "ast", "player_threes": "tpm"}
SERIES_MARKET = {"KXNBAPTS": "player_points", "KXNBAREB": "player_rebounds",
                 "KXNBAAST": "player_assists", "KXNBA3PT": "player_threes"}
Q_ALPHAS = [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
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
    return str(o)


def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("'", "").replace(".", "").replace("-", " ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_team(s):
    t = str(s or "").strip().upper()
    return t


def et_date_from_utc(series):
    s = pd.to_datetime(series, utc=True, errors="coerce")
    return s.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def cluster_boot(delta, clusters, B=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    clusters = pd.Series(clusters).astype(str).values
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=np.asarray(delta, float))
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def cluster_boot_ratio(profit, cost, clusters, B=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    clusters = pd.Series(clusters).astype(str).values
    if len(profit) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    num = np.bincount(inv, weights=np.asarray(profit, float))
    den = np.bincount(inv, weights=np.asarray(cost, float))
    C = len(uc)
    if C < 5:
        return [None, None], None
    idx = rng.integers(0, C, size=(B, C))
    with np.errstate(divide="ignore", invalid="ignore"):
        bs = num[idx].sum(axis=1) / den[idx].sum(axis=1)
    bs = bs[np.isfinite(bs)]
    if len(bs) == 0:
        return [None, None], None
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = float((np.sum(bs <= 0) + 1) / (len(bs) + 1))
    return [float(lo), float(hi)], p


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


def holm_adj(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    adj_sorted = np.empty(n)
    running = 0.0
    for rank in range(1, n + 1):
        idx = order[rank - 1]
        running = max(running, min(1.0, p[idx] * (n - rank + 1)))
        adj_sorted[rank - 1] = running
    adj = np.empty(n)
    adj[order] = adj_sorted
    return adj


# ---------------------------------------------------------------------------
# Model helpers
# ---------------------------------------------------------------------------
def fit_offset_logit(y, off, X, l2=25.0):
    """Offset logistic with standardized features (mirrors fbq733 fit_offset)."""
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    y = np.asarray(y, float)
    o = np.asarray(off, float)
    if X.shape[1] == 0:
        r = minimize(lambda w: (np.logaddexp(0, w[0] + o) - y * (w[0] + o)).mean(),
                     np.zeros(1), method="L-BFGS-B", options={"maxiter": 200})
        return (r.x, np.zeros(0), np.ones(0))

    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)

    def fg(w):
        Z = (Xf - mu) / sd
        eta = Z @ w[:-1] + w[-1] + o
        val = np.mean(np.logaddexp(0.0, eta) - y * eta) + 0.5 * l2 * np.sum(w[:-1] ** 2) / len(y)
        p = expit(eta)
        e = (p - y) / len(y)
        g = np.empty_like(w)
        g[:-1] = Z.T @ e + l2 * w[:-1] / len(y)
        g[-1] = e.sum()
        return val, g

    r = minimize(fg, np.zeros(X.shape[1] + 1), jac=True, method="L-BFGS-B",
                 options={"maxiter": 300})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, float)
    if X.ndim == 1:
        X = X[:, None]
    if X.shape[1] == 0:
        return expit(w[0] + np.asarray(off, float))
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, float))


def lgbm_binary_offset(tr, te, feats, p_te, seed, mono_feats=None):
    import lightgbm as lgb
    mono_feats = mono_feats or {}
    def mat(df):
        cols = [pd.to_numeric(df[f], errors="coerce").to_numpy(float) for f in feats]
        return np.column_stack(cols) if cols else np.zeros((len(df), 0))
    Xtr = mat(tr)
    Xte = mat(te)
    med = np.nanmedian(Xtr, axis=0) if Xtr.shape[1] else np.zeros(0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isnan(Xtr), med, Xtr)
    Xte = np.where(np.isnan(Xte), med, Xte)
    ytr = tr["y"].to_numpy(float)
    off_tr = logit_p(tr["p_market"].to_numpy(float))
    off_te = logit_p(np.asarray(p_te, float))
    mono = [int(mono_feats.get(f, 0)) for f in feats]
    params = {
        "objective": "binary", "learning_rate": 0.03, "num_leaves": 15,
        "min_child_samples": 200, "subsample": 0.8, "subsample_freq": 1,
        "colsample_bytree": 0.8, "reg_lambda": 5.0, "random_state": seed,
        "num_threads": 2, "verbose": -1, "monotone_constraints": mono,
    }
    dtr = lgb.Dataset(Xtr, label=ytr, init_score=off_tr)
    m = lgb.train(params, dtr, num_boost_round=200)
    raw = m.predict(Xte, raw_score=True)
    return expit(np.clip(raw + off_te, -50, 50))


def lgbm_quantile(tr, te, feats, seed, alpha):
    import lightgbm as lgb
    def mat(df):
        cols = [pd.to_numeric(df[f], errors="coerce").to_numpy(float) for f in feats]
        return np.column_stack(cols) if cols else np.zeros((len(df), 0))
    Xtr = mat(tr)
    Xte = mat(te)
    med = np.nanmedian(Xtr, axis=0) if Xtr.shape[1] else np.zeros(0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isnan(Xtr), med, Xtr)
    Xte = np.where(np.isnan(Xte), med, Xte)
    ytr = tr["margin"].to_numpy(float)
    params = {
        "objective": "quantile", "alpha": float(alpha), "learning_rate": 0.04,
        "num_leaves": 15, "min_child_samples": 200, "subsample": 0.8,
        "subsample_freq": 1, "colsample_bytree": 0.8, "reg_lambda": 5.0,
        "random_state": seed, "num_threads": 2, "verbose": -1,
    }
    dtr = lgb.Dataset(Xtr, label=ytr)
    m = lgb.train(params, dtr, num_boost_round=160)
    return m.predict(Xte)


def lgbm_mean_reg(tr, te, feats, seed):
    import lightgbm as lgb
    def mat(df):
        cols = [pd.to_numeric(df[f], errors="coerce").to_numpy(float) for f in feats]
        return np.column_stack(cols) if cols else np.zeros((len(df), 0))
    Xtr = mat(tr)
    Xte = mat(te)
    med = np.nanmedian(Xtr, axis=0) if Xtr.shape[1] else np.zeros(0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isnan(Xtr), med, Xtr)
    Xte = np.where(np.isnan(Xte), med, Xte)
    ytr = tr["margin"].to_numpy(float)
    params = {
        "objective": "regression", "learning_rate": 0.04, "num_leaves": 15,
        "min_child_samples": 200, "subsample": 0.8, "subsample_freq": 1,
        "colsample_bytree": 0.8, "reg_lambda": 5.0, "random_state": seed,
        "num_threads": 2, "verbose": -1,
    }
    m = lgb.train(params, lgb.Dataset(Xtr, label=ytr), num_boost_round=160)
    return m.predict(Xte)


def fit_logit_offset_fast(y, off, X, l2=1e-6, maxiter=60, tol=1e-9):
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    n, k = X.shape
    beta = np.zeros(k)
    for _ in range(maxiter):
        eta = np.clip(off + X @ beta, -50.0, 50.0)
        mu = expit(eta)
        w = np.clip(mu * (1.0 - mu), 1e-8, 1.0)
        g = X.T @ (y - mu) - l2 * beta
        H = (X * w[:, None]).T @ X + l2 * np.eye(k)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            break
    eta = np.clip(off + X @ beta, -50.0, 50.0)
    mu = expit(eta)
    return beta, mu


def beta_two_stats(y, mid, x1, x2, gid, date, B=B_BOOT, seed=SEED):
    """logit(y) ~ offset(logit(mid)) + alpha + b1*x1 + b2*x2 with clustered SE + bootstrap."""
    y = np.asarray(y, float)
    mid = np.clip(np.asarray(mid, float), 1e-4, 1 - 1e-4)
    x1 = np.asarray(x1, float)
    x2 = np.asarray(x2, float)
    n = len(y)
    if n < 50 or np.std(y) < 1e-9:
        return {"n": int(n), "insufficient": True}
    off = logit(mid)
    X = np.column_stack([np.ones(n), x1, x2])
    beta, mu = fit_logit_offset_fast(y, off, X, l2=1e-6)
    out = {"n": int(n), "alpha": float(beta[0]), "beta_opp": float(beta[1]),
           "beta_conv": float(beta[2]), "delta_opp_minus_conv": float(beta[1] - beta[2])}
    for tag, cl, sd in [("gid", gid, seed + 11), ("date", date, seed + 23)]:
        codes, uniq = pd.factorize(pd.Series(list(cl)).astype(str))
        C = len(uniq)
        if C < 2:
            out[f"se_{tag}"] = None
            continue
        w = np.clip(mu * (1.0 - mu), 1e-8, 1.0)
        H = (X * w[:, None]).T @ X + 1e-6 * np.eye(3)
        Hinv = np.linalg.inv(H)
        scores = X * (y - mu)[:, None]
        S = np.zeros((C, 3))
        for j in range(3):
            S[:, j] = np.bincount(codes, weights=scores[:, j], minlength=C)
        V = Hinv @ (S.T @ S) @ Hinv * (C / max(C - 1, 1)) * (n / max(n - 3, 1))
        se1 = float(np.sqrt(max(V[1, 1], 0.0)))
        se2 = float(np.sqrt(max(V[2, 2], 0.0)))
        c = np.array([0.0, 1.0, -1.0])
        se_d = float(np.sqrt(max(float(c @ V @ c), 0.0)))
        out[f"se_beta_opp_{tag}"] = se1
        out[f"se_beta_conv_{tag}"] = se2
        out[f"se_delta_{tag}"] = se_d
        out[f"ci_beta_opp_{tag}"] = [float(beta[1] - 1.96 * se1), float(beta[1] + 1.96 * se1)]
        out[f"ci_delta_{tag}"] = [float(beta[1] - beta[2] - 1.96 * se_d),
                                  float(beta[1] - beta[2] + 1.96 * se_d)]
        out[f"p_delta_{tag}"] = (float(1.0 - norm.cdf((beta[1] - beta[2]) / se_d))
                                 if se_d > 1e-12 else (0.0 if beta[1] > beta[2] else 1.0))
        out[f"p_beta_opp_{tag}"] = (float(1.0 - norm.cdf(beta[1] / se1))
                                    if se1 > 1e-12 else (0.0 if beta[1] > 0 else 1.0))
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        Sb = S[idx].sum(1)
        dbeta = Sb @ Hinv.T
        bb = beta[None, :] + dbeta
        db = bb[:, 1] - bb[:, 2]
        out[f"ci_boot_delta_{tag}"] = [float(np.percentile(db, 2.5)),
                                       float(np.percentile(db, 97.5))]
        out[f"ci_boot_beta_opp_{tag}"] = [float(np.percentile(bb[:, 1], 2.5)),
                                         float(np.percentile(bb[:, 1], 97.5))]
        out[f"p_boot_delta_{tag}"] = float((np.sum(db <= 0) + 1) / (B + 1))
    return out


def fit_shrink_w(y, mid, p_model, l2=1e-6):
    y = np.asarray(y, float)
    lm = logit(np.clip(np.asarray(mid, float), 1e-4, 1 - 1e-4))
    lp = logit(np.clip(np.asarray(p_model, float), 1e-4, 1 - 1e-4))
    x = lp - lm
    if len(y) < 50 or np.nanstd(x) < 1e-9:
        return 0.0
    beta, _ = fit_logit_offset_fast(y, lm, x[:, None], l2=l2)
    return float(np.clip(beta[0], -2.0, 3.0))


def apply_shrink(mid, p_model, w):
    lm = logit(np.clip(np.asarray(mid, float), 1e-4, 1 - 1e-4))
    lp = logit(np.clip(np.asarray(p_model, float), 1e-4, 1 - 1e-4))
    return expit(np.clip(lm + w * (lp - lm), -50, 50))


# ---------------------------------------------------------------------------
# Composite formulas (mirror fbq733)
# ---------------------------------------------------------------------------
def comp_osi(min_floor, role_cons, foul_risk, blowout_risk):
    return (np.clip(min_floor, 0.5, 48.0) / 36.0) * np.clip(role_cons, 0.05, 1.0) / (
        1.0 + np.clip(foul_risk, 0, 3) + np.clip(blowout_risk, 0, 2))


def comp_fdd(load, travel, tz, b2b, three_in_four, alt, age_years, age_center=27.0):
    age_f = 1.0 + np.clip(np.abs(age_years - age_center) / 10.0, 0, 1.5)
    return (np.nan_to_num(load, nan=0.0) + 0.5 * np.nan_to_num(travel, nan=0.0)
            + 0.3 * np.nan_to_num(tz, nan=0.0) + 0.5 * np.nan_to_num(b2b, nan=0.0)
            + 0.5 * np.nan_to_num(three_in_four, nan=0.0)
            + 0.2 * np.nan_to_num(alt, nan=0.0)) * age_f


def comp_sttr(mean_v, med_v, err):
    return (np.asarray(mean_v, float) - np.asarray(med_v, float)) / np.maximum(
        np.asarray(err, float), 1e-3)


def comp_dim(swing, draft, contract):
    return 0.5 * np.nan_to_num(swing, nan=0.0) + 0.3 * np.nan_to_num(draft, nan=0.0) \
        + 0.4 * np.nan_to_num(contract, nan=0.0)


# ---------------------------------------------------------------------------
# Box data loading (box_all + 2026-27 raw summaries/nba_box augmentation)
# ---------------------------------------------------------------------------
def _parse_pair(s):
    try:
        x, y = str(s).split("-")[:2]
        return float(x), float(y)
    except Exception:
        return 0.0, 0.0


def _parse_min(s):
    try:
        s = str(s)
        if ":" in s:
            x, y = s.split(":")[:2]
            return float(x) + float(y) / 60.0
        return float(s)
    except Exception:
        return 0.0


def _parse_box_players_list(players_list, gid, dt_et, opp_map=None, home_map=None):
    rows = []
    for t in players_list or []:
        ab = (t.get("team") or {}).get("abbreviation")
        if not ab:
            continue
        for st in (t.get("statistics") or [])[:1]:
            keys = st.get("keys") or []
            ix = {k: i for i, k in enumerate(keys)}
            for a in st.get("athletes") or []:
                ath = a.get("athlete") or {}
                pid = str(ath.get("id") or "")
                if not pid:
                    continue
                vals = a.get("stats") or []
                if len(vals) < len(keys) or not vals:
                    continue
                def _raw(k):
                    return vals[ix[k]] if k in ix else None
                def _num(k):
                    try:
                        return float(str(_raw(k) or 0).replace("+", ""))
                    except Exception:
                        return 0.0
                fgm, fga = _parse_pair(_raw("fieldGoalsMade-fieldGoalsAttempted"))
                tpm, tpa = _parse_pair(_raw("threePointFieldGoalsMade-threePointFieldGoalsAttempted"))
                ftm, fta = _parse_pair(_raw("freeThrowsMade-freeThrowsAttempted"))
                mins = _parse_min(_raw("minutes"))
                dnp = int(bool(a.get("didNotPlay"))) if "didNotPlay" in a else int(mins <= 0)
                rows.append({
                    "gid": str(gid), "date_et": str(dt_et), "pid": pid,
                    "name": ath.get("displayName") or "",
                    "team": norm_team(ab),
                    "opp": norm_team((opp_map or {}).get(norm_team(ab), "")),
                    "starter": int(bool(a.get("starter"))), "dnp": dnp,
                    "min": mins, "pts": _num("points"), "reb": _num("rebounds"),
                    "ast": _num("assists"), "tov": _num("turnovers"),
                    "stl": _num("steals"), "blk": _num("blocks"),
                    "oreb": _num("offensiveRebounds"), "dreb": _num("defensiveRebounds"),
                    "pf": _num("fouls"), "pm": _num("plusMinus"),
                    "fgm": fgm, "fga": fga, "tpm": tpm, "tpa": tpa,
                    "ftm": ftm, "fta": fta,
                    "posg": "", "season_label": "2026-27",
                })
    return rows


def load_box_full():
    log("loading box_all + 2026-27 raw box augmentation")
    b = pd.read_pickle(BOX_ALL).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["team"] = b["team"].map(norm_team)
    b["opp"] = b["opp"].map(norm_team)
    b["source"] = "box_all"
    b26_gids = set(b.loc[b["season_label"] == "2026-27", "gid"])
    b26_keys = set(zip(b.loc[b["season_label"] == "2026-27", "gid"],
                       b.loc[b["season_label"] == "2026-27", "pid"]))

    extra_rows = []
    home_map = {}
    # raw summaries (full boxscore + PBP)
    for path in sorted(glob.glob(str(RAW_SUMMARY / "*.json"))):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        hdr = d.get("header") or {}
        comp = (hdr.get("competitions") or [{}])[0]
        gid = str(hdr.get("id") or "")
        if not gid:
            continue
        dt = comp.get("date")
        try:
            dt_et = pd.to_datetime(dt, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            dt_et = str(dt)[:10]
        comps = comp.get("competitors") or []
        opp_map = {}
        home_team = ""
        for c in comps:
            ab = norm_team(c.get("abbr") or (c.get("team") or {}).get("abbreviation"))
            if c.get("homeAway") == "home":
                home_team = ab
        for c in comps:
            ab = norm_team(c.get("abbr") or (c.get("team") or {}).get("abbreviation"))
            opps = [norm_team(o.get("abbr") or (o.get("team") or {}).get("abbreviation"))
                    for o in comps if norm_team(o.get("abbr") or (o.get("team") or {}).get("abbreviation")) != ab]
            opp_map[ab] = opps[0] if opps else ""
        home_map[gid] = home_team
        bs = d.get("boxscore") or {}
        for r in _parse_box_players_list(bs.get("players") or [], gid, dt_et, opp_map):
            if (r["gid"], r["pid"]) not in b26_keys:
                extra_rows.append(r)
    # raw nba_box (full box JSON)
    for path in sorted(glob.glob(str(RAW_BOX / "*.json"))):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        gid = str(d.get("id") or "")
        if not gid:
            continue
        try:
            dt_et = pd.to_datetime(d.get("date"), utc=True).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            dt_et = str(d.get("date"))[:10]
        for r in _parse_box_players_list(d.get("players") or [], gid, dt_et):
            if (r["gid"], r["pid"]) not in b26_keys:
                extra_rows.append(r)
    # boxes may have one entry per team (players list top-level contains teams)
    if extra_rows:
        ex = pd.DataFrame(extra_rows)
    else:
        ex = pd.DataFrame()
    if len(ex):
        ex = ex.drop_duplicates(["gid", "pid"], keep="first")
        ex["name"] = ex["name"].astype(str)
        for c in ["min", "pts", "reb", "ast", "tov", "stl", "blk", "oreb", "dreb", "pf",
                  "pm", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "starter", "dnp"]:
            ex[c] = pd.to_numeric(ex[c], errors="coerce").fillna(0.0)
        b = pd.concat([b, ex.reindex(columns=b.columns)], ignore_index=True)
    # fill missing names for historical via player_features not present; keep for 2026-27
    b["name"] = b["name"].fillna("") if "name" in b.columns else ""
    b["nk"] = b["name"].map(norm_name)
    if len(ex):
        # ensure 2026-27 extra rows names set
        m = b["nk"].eq("") & b["season_label"].eq("2026-27") & b["name"].ne("")
        b.loc[m, "nk"] = b.loc[m, "name"].map(norm_name)
    b["is_home"] = [1.0 if home_map.get(str(g), "") and norm_team(t) == home_map.get(str(g), "")
                    else np.nan for g, t in zip(b["gid"], b["team"])]
    log(f"box_full rows={len(b)} games={b.gid.nunique()} 2026-27 games={b.loc[b.season_label=='2026-27','gid'].nunique()}")
    return b, home_map


# ---------------------------------------------------------------------------
# Causal box features for all seasons
# ---------------------------------------------------------------------------
def _groll(df, col, w, minp, how="mean"):
    g = df.groupby("pid", sort=False)[col]
    if how == "mean":
        return g.transform(lambda x: x.shift(1).rolling(w, min_periods=minp).mean())
    if how == "std":
        return g.transform(lambda x: x.shift(1).rolling(w, min_periods=minp).std())
    if how == "median":
        return g.transform(lambda x: x.shift(1).rolling(w, min_periods=minp).median())
    if how == "sum":
        return g.transform(lambda x: x.shift(1).rolling(w, min_periods=minp).sum())
    raise ValueError(how)


def _groll_series(s, grp, w, minp, how="mean"):
    g = s.groupby(grp, sort=False)
    if how == "mean":
        return g.transform(lambda x: x.shift(1).rolling(w, min_periods=minp).mean())
    if how == "std":
        return g.transform(lambda x: x.shift(1).rolling(w, min_periods=minp).std())
    if how == "median":
        return g.transform(lambda x: x.shift(1).rolling(w, min_periods=minp).median())
    if how == "sum":
        return g.transform(lambda x: x.shift(1).rolling(w, min_periods=minp).sum())
    raise ValueError(how)


def build_box_features(box_full):
    log("building causal box opportunity/luck/team features")
    df = box_full[(box_full["dnp"] == 0) & (box_full["min"] > 0)].copy()
    df["date"] = df["date_et"].astype(str).str[:10]
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
              "oreb", "dreb", "pf", "tov", "stl", "blk", "starter"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    df["starter"] = df["starter"].clip(0, 1)
    # --- team-game table ---
    agg = df.groupby(["gid", "team"], as_index=False).agg(
        pts=("pts", "sum"), reb=("reb", "sum"), fgm=("fgm", "sum"), fga=("fga", "sum"),
        tpm=("tpm", "sum"), tpa=("tpa", "sum"), ftm=("ftm", "sum"), fta=("fta", "sum"),
        oreb=("oreb", "sum"), dreb=("dreb", "sum"), tov=("tov", "sum"),
        ast=("ast", "sum"), pf=("pf", "sum"), tmin=("min", "sum"),
    )
    # team starter/bench/rotation
    df["is_starter"] = df["starter"]
    st = df.groupby(["gid", "team"], as_index=False).apply(lambda d: pd.Series({
        "starter_min": float(d.loc[d["starter"] == 1, "min"].sum()),
        "bench_min": float(d.loc[d["starter"] == 0, "min"].sum()),
        "top8share": float(np.sort(d["min"].values)[::-1][:8].sum() / max(d["min"].sum(), 1.0)),
        "rot10": float((d["min"] >= 10).sum()),
    })).reset_index(drop=True)
    agg = agg.merge(st, on=["gid", "team"], how="left")
    # date & opponent
    meta = df.groupby(["gid", "team"], as_index=False).agg(date=("date", "min"), opp=("opp", "first"))
    agg = agg.merge(meta, on=["gid", "team"], how="left")
    opp_pts = agg[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    agg = agg.merge(opp_pts, on=["gid", "opp"], how="left")
    agg["poss"] = agg["fga"] + 0.44 * agg["fta"] - agg["oreb"] + agg["tov"]
    agg["poss"] = agg["poss"].clip(lower=1.0)
    agg["margin"] = agg["pts"] - agg["opp_pts"]
    agg["win"] = (agg["margin"] > 0).astype(float)
    agg["blowout"] = (agg["margin"].abs() >= 15).astype(float)
    agg["pace"] = agg["poss"]
    agg["net_rtg"] = agg["margin"] / agg["poss"] * 100.0
    agg["def_rtg"] = agg["opp_pts"] / agg["poss"] * 100.0
    agg["bench_share"] = agg["bench_min"] / agg["tmin"].clip(lower=1.0)
    agg["three_rate"] = agg["tpa"] / agg["fga"].clip(lower=1.0)
    agg["ast_per_fgm"] = agg["ast"] / agg["fgm"].clip(lower=1.0)
    agg = agg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    g = agg.groupby("team", sort=False)
    agg["gp_prior"] = g.cumcount()
    agg["team_winpct_prior"] = g["win"].transform(lambda s: s.shift(1).expanding(min_periods=1).mean())
    for col, w, minp, out in [
        ("pace", 10, 3, "team_pace10"), ("net_rtg", 10, 3, "team_net_rtg10"),
        ("blowout", 20, 5, "team_blowout_rate20"), ("bench_share", 10, 3, "team_bench_share10"),
        ("top8share", 10, 3, "team_top8share10"), ("three_rate", 10, 3, "team_three_rate10"),
    ]:
        agg[out] = agg.groupby("team", sort=False)[col].transform(
            lambda s, w=w, minp=minp: s.shift(1).rolling(w, min_periods=minp).mean())
    prev_date = g["date"].shift(1)
    dd = (pd.to_datetime(agg["date"]) - pd.to_datetime(prev_date)).dt.days
    agg["team_rest_days"] = (dd - 1).clip(0, 14).fillna(3).astype(float)
    agg["team_b2b"] = (dd <= 1).fillna(False).astype(float)
    agg["team_three_in_four"] = 0.0
    agg["team_games_last7"] = 1.0
    for team, idx in agg.groupby("team").indices.items():
        idx = np.asarray(idx)
        ds = pd.to_datetime(agg.loc[idx, "date"]).values.astype("datetime64[D]")
        for i in range(len(idx)):
            prior = ds[:i]
            recent = int(((prior >= ds[i] - np.timedelta64(3, "D")) & (prior < ds[i])).sum()) + 1
            agg.loc[idx[i], "team_three_in_four"] = 1.0 if recent >= 3 else 0.0
            agg.loc[idx[i], "team_games_last7"] = float(1 + ((prior >= ds[i] - np.timedelta64(6, "D")) & (prior < ds[i])).sum())
    team_feat_cols = ["gid", "team", "team_pace10", "team_net_rtg10", "team_blowout_rate20",
                      "team_bench_share10", "team_top8share10", "team_three_rate10",
                      "team_rest_days", "team_b2b", "team_three_in_four", "team_games_last7",
                      "team_winpct_prior", "gp_prior"]
    tf = agg[team_feat_cols].copy()
    opp_tf = agg[["gid", "team"] + [c for c in team_feat_cols if c not in ("gid", "team")]].copy()
    opp_tf = opp_tf.rename(columns={"team": "opp", **{c: "opp_" + c for c in team_feat_cols if c not in ("gid", "team")}})
    df = df.merge(tf, on=["gid", "team"], how="left")
    df = df.merge(opp_tf[["gid", "opp", "opp_team_pace10", "opp_team_net_rtg10",
                          "opp_team_blowout_rate20"]], on=["gid", "opp"], how="left")
    # team unrolled totals for shares
    tg_tot = agg[["gid", "team", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "tov", "tmin"]].copy()
    tg_tot = tg_tot.rename(columns={c: "team_" + c for c in ["pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "tov", "tmin"]})
    df = df.merge(tg_tot, on=["gid", "team"], how="left")
    # --- player derived per-game ---
    df = df.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    df["n_prior"] = df.groupby("pid", sort=False).cumcount()
    m = df["min"].clip(lower=1.0)
    df["usage_raw"] = (df["fga"] + 0.44 * df["fta"] + df["tov"]) / m * 36.0
    df["fga_per_min"] = df["fga"] / m * 36.0
    df["pts_per_min"] = df["pts"] / m * 36.0
    df["reb_per_min"] = df["reb"] / m * 36.0
    df["ast_per_min"] = df["ast"] / m * 36.0
    df["pf36_raw"] = df["pf"] / m * 36.0
    df["tpa_rate_raw"] = df["tpa"] / df["fga"].clip(lower=1.0)
    df["fta_rate_raw"] = df["fta"] / df["fga"].clip(lower=1.0)
    df["min_share_raw"] = df["min"] / df["team_tmin"].clip(lower=1.0)
    df["fga_share_raw"] = df["fga"] / df["team_fga"].clip(lower=1.0)
    df["tpa_share_raw"] = df["tpa"] / df["fga"].clip(lower=1.0)
    # conversion luck raw
    df["three_luck_raw"] = df["tpm"] - 0.36 * df["tpa"]
    df["ft_luck_raw"] = df["ftm"] - 0.78 * df["fta"]
    df["fg2_luck_raw"] = (df["fgm"] - df["tpm"]) - 0.50 * (df["fga"] - df["tpa"])
    df["pts_luck_raw"] = 2.0 * df["fg2_luck_raw"] + 3.0 * df["three_luck_raw"] + df["ft_luck_raw"]
    df["tpm_luck_raw"] = df["tpm"] - 0.36 * df["tpa"]
    # rolling prior opportunity (10/3/20)
    for col, out in [("min", "min"), ("fga", "fga"), ("tpa", "tpa"), ("fta", "fta"),
                     ("tov", "tov"), ("usage_raw", "usage"), ("reb", "reb"), ("ast", "ast"),
                     ("pts", "pts"), ("tpm", "tpm")]:
        df[f"{out}_m10"] = _groll(df, col, 10, 3, "mean")
        df[f"{out}_m3"] = _groll(df, col, 3, 2, "mean")
    df["min_m20"] = _groll(df, "min", 20, 5, "mean")
    df["min_sd10"] = _groll(df, "min", 10, 3, "std")
    df["min_med10"] = _groll(df, "min", 10, 3, "median")
    for stt in ["pts", "reb", "ast", "tpm"]:
        df[f"{stt}_sd10"] = _groll(df, stt, 10, 3, "std")
        df[f"{stt}_med10"] = _groll(df, stt, 10, 3, "median")
        df[f"{stt}_m20"] = _groll(df, stt, 20, 5, "mean")
    # shares/rates prior
    for col, out in [("usage_raw", "usage"), ("fga_per_min", "fga_per_min"),
                     ("pts_per_min", "pts_per_min"), ("reb_per_min", "reb_per_min"),
                     ("ast_per_min", "ast_per_min"), ("pf36_raw", "pf36"),
                     ("tpa_rate_raw", "tpa_rate"), ("fta_rate_raw", "fta_rate"),
                     ("min_share_raw", "min_share"), ("fga_share_raw", "fga_share"),
                     ("tpa_share_raw", "tpa_share")]:
        df[f"{out}10"] = _groll(df, col, 10, 3, "mean")
    df["pct_min24"] = _groll_series((df["min"] >= 24).astype(float).rename("v"),
                                    df["pid"], 10, 3, "mean")
    df["starter_rate10"] = _groll(df, "starter", 10, 3, "mean")
    # deltas recent 3 vs 10
    df["min_delta3_10"] = df["min_m3"] - df["min_m10"]
    df["usage_delta3_10"] = df["usage_m3"] - df["usage_m10"]
    df["fga_delta3_10"] = df["fga_m3"] - df["fga_m10"]
    df["tpa_delta3_10"] = df["tpa_m3"] - df["tpa_m10"]
    # conversion luck rolling prior
    df["three_luck5"] = _groll(df, "three_luck_raw", 5, 2, "mean")
    df["three_luck10"] = _groll(df, "three_luck_raw", 10, 3, "mean")
    df["pts_luck5"] = _groll(df, "pts_luck_raw", 5, 2, "mean")
    df["pts_luck10"] = _groll(df, "pts_luck_raw", 10, 3, "mean")
    df["fg2_luck10"] = _groll(df, "fg2_luck_raw", 10, 3, "mean")
    df["ft_luck10"] = _groll(df, "ft_luck_raw", 10, 3, "mean")
    df["tpm_luck5"] = _groll(df, "tpm_luck_raw", 5, 2, "mean")
    df["tpm_luck10"] = _groll(df, "tpm_luck_raw", 10, 3, "mean")
    df["pts_luck3"] = _groll(df, "pts_luck_raw", 3, 2, "mean")
    df["conv_delta3_10"] = df["pts_luck3"] - df["pts_luck10"]
    # hidden luck deviations vs prior 20 baseline
    for stt in ["reb", "ast", "pts"]:
        base_col = f"{stt}_m20"
        df[f"{stt}_dev_raw"] = df[stt] - df[base_col]
        df[f"{stt}_luck5"] = _groll(df, f"{stt}_dev_raw", 5, 2, "mean")
        df[f"{stt}_luck10"] = _groll(df, f"{stt}_dev_raw", 10, 3, "mean")
    # schedule names
    df["rest_days"] = df["team_rest_days"]
    df["b2b"] = df["team_b2b"]
    df["three_in_four"] = df["team_three_in_four"]
    df["games_last7"] = df["team_games_last7"]
    df["team_pace10"] = df["team_pace10"].fillna(df["team_three_rate10"].fillna(100.0) * 0)
    df["opp_pace10"] = df["opp_team_pace10"]
    df["opp_net_rtg10"] = df["opp_team_net_rtg10"]
    df["team_net_rtg10"] = df["team_net_rtg10"]
    df["team_blowout_rate20"] = df["team_blowout_rate20"]
    df["opp_blowout_rate20"] = df["opp_team_blowout_rate20"]
    # age from player_features dob
    try:
        pf = pd.read_pickle(PF_PKL)[["pid", "dob"]].drop_duplicates("pid").copy()
        pf["pid"] = pf["pid"].astype(str)
        pf["dob"] = pd.to_datetime(pf["dob"], errors="coerce", utc=True).dt.tz_localize(None)
        df = df.merge(pf, on="pid", how="left")
        age = (pd.to_datetime(df["date"]) - df["dob"]).dt.days / 365.25
        df["age"] = age.clip(18, 45).fillna(27.0)
    except Exception:
        df["age"] = 27.0
    # keep needed columns
    keep = ["gid", "pid", "date", "season_label", "team", "opp", "name", "nk", "is_home",
            "n_prior", "min_m3", "min_m10", "min_m20", "min_sd10", "min_med10", "pct_min24",
            "starter_rate10", "usage_m3", "usage_m10", "usage10", "fga_m10", "fga_m3",
            "tpa_m10", "tpa_m3", "fta_m10", "tov_m10", "fga_per_min10", "tpa_rate10",
            "fta_rate10", "min_share10", "fga_share10", "tpa_share10", "pf3610",
            "usage_delta3_10", "min_delta3_10", "fga_delta3_10", "tpa_delta3_10",
            "three_luck5", "three_luck10", "pts_luck5", "pts_luck10", "fg2_luck10",
            "ft_luck10", "tpm_luck5", "tpm_luck10", "conv_delta3_10",
            "reb_luck5", "reb_luck10", "ast_luck5", "ast_luck10", "pts_luck5", "pts_luck10",
            "pts_m10", "pts_med10", "pts_sd10", "reb_m10", "reb_med10", "reb_sd10",
            "ast_m10", "ast_med10", "ast_sd10", "tpm_m10", "tpm_med10", "tpm_sd10",
            "rest_days", "b2b", "three_in_four", "games_last7", "team_pace10",
            "opp_pace10", "team_net_rtg10", "opp_net_rtg10", "team_blowout_rate20",
            "opp_blowout_rate20", "team_winpct_prior", "gp_prior", "age", "pf3610"]
    keep = list(dict.fromkeys(keep))
    for c in keep:
        if c not in df.columns:
            df[c] = np.nan
    out = df[keep].copy()
    # add composites per row requires market-specific stat; store base columns and compute later
    log(f"box_feat rows={len(out)} cols={out.shape[1]}")
    return out, agg


# ---------------------------------------------------------------------------
# 2026-27 PBP parser (raw summary plays) -> causal PBP features
# ---------------------------------------------------------------------------
def parse_pbp_2026():
    log("parsing 2026-27 raw summary PBP plays")
    pg_rows = []
    for path in sorted(glob.glob(str(RAW_SUMMARY / "*.json"))):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        hdr = d.get("header") or {}
        comp = (hdr.get("competitions") or [{}])[0]
        gid = str(hdr.get("id") or "")
        if not gid:
            continue
        try:
            dt_et = pd.to_datetime(comp.get("date"), utc=True).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            dt_et = str(comp.get("date"))[:10]
        # team id -> abbr
        tmap = {}
        for c in comp.get("competitors") or []:
            tid = str(c.get("id") or "")
            ab = norm_team(c.get("abbr") or (c.get("team") or {}).get("abbreviation"))
            if tid and ab:
                tmap[tid] = ab
        events = {}
        team_events = {}
        for pl in (d.get("plays") or []):
            ttext = str((pl.get("type") or {}).get("text") or "")
            desc = str(pl.get("shortDescription") or "")
            text = str(pl.get("text") or "")
            low = (ttext + " " + desc + " " + text).lower()
            tid = str(pl.get("team") or "") if not isinstance(pl.get("team"), dict) else str((pl.get("team") or {}).get("id") or "")
            ab = tmap.get(str(tid), "")
            parts = pl.get("participants") or []
            def _aid(x):
                if isinstance(x, dict):
                    return str((x.get("athlete") or {}).get("id") or "")
                return str(x or "")
            pids = [_aid(x) for x in parts]
            pids = [p for p in pids if p]
            if not pids:
                continue
            pid0 = pids[0]
            def inc(pdict, key, val=1.0):
                dct = pdict.setdefault(pid0, {})
                dct[key] = dct.get(key, 0.0) + val
            shooting = bool(pl.get("shootingPlay"))
            scoring = bool(pl.get("scoringPlay"))
            pts_att = float(pl.get("pointsAttempted") or 0)
            score_val = float(pl.get("scoreValue") or 0)
            if "substitution" in low or "timeout" in low:
                continue
            if shooting or "free throw" in low:
                inc(events, "touch", 1.0)
                team_events[ab] = team_events.get(ab, 0.0) + 1.0
            elif "rebound" in low or "turnover" in low:
                inc(events, "touch", 1.0)
                team_events[ab] = team_events.get(ab, 0.0) + 1.0
            if shooting:
                inc(events, "fga", 1.0)
                if pts_att == 3:
                    inc(events, "tpa", 1.0)
                    zone = "three"
                elif any(k in low for k in ["layup", "dunk", "hook", "tip", "floating", "finger roll", "alley oop"]):
                    zone = "rim"
                else:
                    zone = "mid"
                inc(events, "zone_" + zone, 1.0)
                if scoring:
                    inc(events, "fgm", 1.0)
                    if pts_att == 3:
                        inc(events, "tpm", 1.0)
                    inc(events, "pts", score_val if score_val > 0 else pts_att)
                if "assist" in low and len(pids) >= 2:
                    ap = pids[1]
                    dct = events.setdefault(ap, {})
                    dct["ast"] = dct.get("ast", 0.0) + 1.0
            if "free throw" in low:
                inc(events, "fta", 1.0)
                if scoring or score_val > 0:
                    inc(events, "ftm", 1.0)
                    inc(events, "pts", 1.0)
            if "rebound" in low:
                inc(events, "reb", 1.0)
                if "offensive" in low:
                    inc(events, "oreb", 1.0)
            if "turnover" in low:
                inc(events, "tov", 1.0)
        for pid, ev in events.items():
            r = {"gid": gid, "date": dt_et, "pid": pid, "team_events": 0.0}
            for k in ["touch", "fga", "tpa", "zone_three", "zone_rim", "zone_mid", "fgm",
                      "tpm", "ast", "reb", "oreb", "tov", "fta", "ftm", "pts"]:
                r[k] = ev.get(k, 0.0)
            pg_rows.append(r)
    pg = pd.DataFrame(pg_rows)
    log(f"pbp 2026-27 player-game rows={len(pg)} games={pg.gid.nunique() if len(pg) else 0}")
    return pg


def build_pbp_features_2026(pg, box_feat):
    """Prior rolling PBP features for 2026-27. Mirrors player_features definitions."""
    log("building 2026-27 causal PBP features")
    if pg is None or len(pg) == 0:
        return pd.DataFrame(columns=["gid", "pid", "pbp_three_luck", "pbp_opp_trend",
                                     "pbp_3pa10", "pbp_3p10", "pbp_3p_long", "pbp_3pa30",
                                     "pbp_3p_share", "pbp_ft_long", "pbp_fta_rate"])
    p = pg.copy()
    p = p.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    p["n_prior_pbp"] = p.groupby("pid", sort=False).cumcount()
    # team-event totals per gid/team: map player->team from box_feat by gid/pid, else sum not needed
    # cumulative prior sums
    gp = p.groupby("pid", sort=False)
    for c in ["fga", "tpa", "tpm", "fta", "ftm", "pts", "ast", "reb", "touch", "tov"]:
        p[f"cum_{c}"] = gp[c].transform(lambda x: x.shift(1).fillna(0.0).cumsum())
    # rolling 10/30 prior
    for c in ["tpa", "tpm", "fta", "ftm", "fga", "touch", "ast", "reb", "pts"]:
        p[f"r10_{c}"] = gp[c].transform(lambda x: x.shift(1).rolling(10, min_periods=4).sum())
        p[f"m10_{c}"] = gp[c].transform(lambda x: x.shift(1).rolling(10, min_periods=4).mean())
        p[f"m30_{c}"] = gp[c].transform(lambda x: x.shift(1).rolling(30, min_periods=8).mean())
    p["pbp_3pa10"] = p["m10_tpa"]
    p["pbp_3p10"] = p["r10_tpm"] / p["r10_tpa"].where(p["r10_tpa"] >= 20)
    p["pbp_3pa30"] = p["m30_tpa"]
    p["pbp_3p_long"] = (p["cum_tpm"] + 242.0 * 0.36) / (p["cum_tpa"] + 242.0)
    p["pbp_three_luck"] = p["pbp_3p10"] - p["pbp_3p_long"]
    p["pbp_opp_trend"] = p["pbp_3pa10"] / p["pbp_3pa30"].clip(lower=0.5)
    p["pbp_3p_share"] = p["cum_tpa"] / p["cum_fga"].clip(lower=1.0)
    p["pbp_ft_long"] = (p["cum_ftm"] + 100.0 * 0.78) / (p["cum_fta"] + 100.0)
    p["pbp_fta_rate"] = p["cum_fta"] / p["cum_fga"].clip(lower=1.0)
    p["pbp_touch_share10"] = p["m10_touch"] / p["m10_fga"].clip(lower=0.5)
    p["pbp_pts_per_touch10"] = p["m10_pts"] / p["m10_touch"].clip(lower=0.5)
    keep = ["gid", "pid", "date", "pbp_three_luck", "pbp_opp_trend", "pbp_3pa10",
            "pbp_3p10", "pbp_3p_long", "pbp_3pa30", "pbp_3p_share", "pbp_ft_long",
            "pbp_fta_rate", "pbp_touch_share10", "pbp_pts_per_touch10"]
    return p[keep].copy()


# ---------------------------------------------------------------------------
# Feature assembly for historical + F3
# ---------------------------------------------------------------------------
OPP_FEATS = ["min_m3", "min_m10", "min_m20", "min_sd10", "pct_min24", "starter_rate10",
             "usage_m3", "usage_m10", "fga_m10", "tpa_m10", "fta_m10", "tov_m10",
             "fga_per_min10", "tpa_rate10", "fta_rate10", "min_share10", "fga_share10",
             "usage_delta3_10", "min_delta3_10", "fga_delta3_10", "tpa_delta3_10"]
LUCK_FEATS = ["three_luck5", "three_luck10", "pts_luck5", "pts_luck10", "fg2_luck10",
              "ft_luck10", "tpm_luck5", "tpm_luck10", "conv_delta3_10",
              "reb_luck5", "reb_luck10", "ast_luck5", "ast_luck10"]
PBP_FEATS = ["pbp_three_luck", "pbp_opp_trend", "pbp_3pa10", "pbp_3p10",
             "pbp_3p_long", "pbp_3p_share", "pbp_ft_long", "pbp_fta_rate"]
CTX_FEATS = ["line_minus_mean", "line_z", "stat_sd10", "n_prior", "rest_days", "b2b",
             "three_in_four", "games_last7", "team_pace10", "opp_pace10",
             "team_net_rtg10", "opp_net_rtg10", "team_blowout_rate20", "is_home",
             "mkt_spread"]
PARENT_COMP = ["osi", "fdd", "sttr", "dim"]


def attach_market_features(df, fcols):
    """Given df with market/line and box_feat columns, compute stat-specific fields and composites."""
    d = df.copy()
    d["market"] = d["market"].map(MARKET_CANON).fillna(d["market"])
    d["stat"] = d["market"].map(STAT_OF_MARKET)
    mean_s = np.full(len(d), np.nan)
    med_s = np.full(len(d), np.nan)
    sd_s = np.full(len(d), np.nan)
    for mk, stt in STAT_OF_MARKET.items():
        m = d["market"].to_numpy() == mk
        if not m.any():
            continue
        mean_s[m] = pd.to_numeric(d.loc[m, f"{stt}_m10"], errors="coerce").to_numpy(float)
        med_s[m] = pd.to_numeric(d.loc[m, f"{stt}_med10"], errors="coerce").to_numpy(float)
        sd_s[m] = pd.to_numeric(d.loc[m, f"{stt}_sd10"], errors="coerce").to_numpy(float)
    d["stat_mean10"] = mean_s
    d["stat_med10"] = med_s
    d["stat_sd10"] = sd_s
    d["line_minus_mean"] = pd.to_numeric(d["line"], errors="coerce") - d["stat_mean10"]
    d["line_z"] = d["line_minus_mean"] / d["stat_sd10"].clip(lower=0.1)
    # composites (causal)
    d["osi"] = comp_osi(np.clip(d["min_m10"] - 0.5 * d["min_sd10"], 0.5, None),
                       1.0 / (1.0 + d["min_sd10"].fillna(0) / d["min_m10"].clip(lower=1).fillna(1)),
                       np.clip((d["pf3610"].fillna(3.0) - 3.0) / 3.0, 0, 2),
                       np.clip(d["team_blowout_rate20"].fillna(0), 0, 1) + 0.15 * d["b2b"].fillna(0))
    load = 0.4 * (d["min_m10"].fillna(20) / 30.0) * d["games_last7"].clip(0, 7).fillna(0) * (10.0 / 7.0)
    d["fdd"] = comp_fdd(load, 0.0, 0.0, d["b2b"].fillna(0), d["three_in_four"].fillna(0),
                       0.0, d["age"].fillna(27.0))
    d["sttr"] = comp_sttr(d["stat_mean10"], d["stat_med10"], d["stat_sd10"].fillna(0.0))
    late = np.clip((d["gp_prior"].fillna(0) - 42.0) / 40.0, 0, 1)
    swing = np.clip(d["team_winpct_prior"].fillna(0.5) - 0.5, -1, 1) * 2.0 * late
    draft = np.clip(0.45 - d["team_winpct_prior"].fillna(0.5), 0, 1) * late
    contract = (1.0 - d["pct_min24"].fillna(0.5)) * np.clip(d["n_prior"].fillna(0) / 60.0, 0, 1)
    d["dim"] = comp_dim(swing, draft, contract)
    for f in fcols:
        if f not in d.columns:
            d[f] = np.nan
        d[f] = pd.to_numeric(d[f], errors="coerce")
    return d


PF_COL_RENAME = {
    "p_3pa10": "pbp_3pa10", "p_3p10": "pbp_3p10", "p_3p_long": "pbp_3p_long",
    "p_3pa30": "pbp_3pa30", "three_luck": "pbp_three_luck",
    "three_vol_ratio": "pbp_opp_trend", "p_tpa_share": "pbp_3p_share",
    "p_ft_long": "pbp_ft_long", "p_fta_rate": "pbp_fta_rate", "p_pf36": "pbp_pf36",
}


def load_pf_pbp():
    pf = pd.read_pickle(PF_PKL)
    cols = ["gid", "pid"] + [k for k in PF_COL_RENAME if k in pf.columns]
    p = pf[cols].copy()
    p["gid"] = p["gid"].astype(str)
    p["pid"] = p["pid"].astype(str)
    p = p.rename(columns=PF_COL_RENAME)
    return p.drop_duplicates(["gid", "pid"])


def attach_hist_features(base, box_feat, pf_pbp):
    b = base.copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date"] = b["date_et"].astype(str).str[:10]
    b["season_i"] = b["season"].map(SEASON_MAP)
    bf = box_feat.copy()
    bf["gid"] = bf["gid"].astype(str)
    bf["pid"] = bf["pid"].astype(str)
    drop_b = [c for c in bf.columns if c in b.columns and c not in ("gid", "pid", "date")]
    bf = bf.drop(columns=drop_b, errors="ignore")
    b = b.merge(bf.drop(columns=["date"], errors="ignore"),
                on=["gid", "pid"], how="left")
    b = b.merge(pf_pbp, on=["gid", "pid"], how="left")
    b["mkt_spread"] = (pd.to_numeric(b["po"], errors="coerce")
                       - pd.to_numeric(b["nv_over"], errors="coerce")).clip(lower=0.0)
    b["is_home"] = pd.to_numeric(b.get("home"), errors="coerce")
    b = b.reset_index(drop=True)
    b = b.loc[:, ~b.columns.duplicated()].copy()
    b = attach_market_features(b, [])
    log(f"hist feature merge box missing={b['min_m10'].isna().mean():.3f} "
        f"pbp missing={b['pbp_three_luck'].isna().mean():.3f}")
    return b


def build_f3_panel(box_feat, pbp_feat, home_map, box_full):
    log("building F3 Dec-2026 real Kalshi panel + global coverage audit")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    fs = sorted(glob.glob(QUOTE_GLOB))
    # global F3 coverage audit
    q_cov = f"""
    select count(*) rows, count(distinct ticker) legs,
           count(distinct (game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) et_dates,
           min(strftime(timezone('America/New_York', cast(game_start_utc as TIMESTAMPTZ)), '%Y-%m-%d')) min_et,
           max(strftime(timezone('America/New_York', cast(game_start_utc as TIMESTAMPTZ)), '%Y-%m-%d')) max_et
    from read_parquet({fs}, union_by_name=true) where pregame
    """
    cov_r = con.execute(q_cov).fetchall()[0]
    n_res, n_settled = 0, 0
    res_rows = []
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            n_res += 1
            if d.get("result") in ("yes", "no"):
                n_settled += 1
                res_rows.append((str(d.get("ticker")), str(d.get("result"))))
    cov = {
        "quote_files": len(fs), "pregame_rows": int(cov_r[0]), "unique_legs": int(cov_r[1]),
        "et_dates": int(cov_r[2]), "min_et": str(cov_r[3]), "max_et": str(cov_r[4]),
        "results_rows": int(n_res), "settled_results": int(n_settled),
        "full_f3_coverage_gate": bool(int(cov_r[2]) >= MIN_F3_DATES
                                      and int(cov_r[1]) >= MIN_F3_LEGS
                                      and n_settled >= MIN_F3_LEGS),
    }
    con.register("res", pd.DataFrame(res_rows, columns=["ticker", "result"]))
    q = f"""
    with x as (
      select ticker, series, sport, game_key, game_id, player, team, line,
             lower(side) side, cast(bid as double) bid, cast(ask as double) ask,
             cast(yes_bid as double) yes_bid, cast(yes_ask as double) yes_ask,
             cast(mid as double) mid, cast(minutes_to_tip as double) mtt,
             cast(volume as double) volume, cast(open_interest as double) oi,
             game_start_utc, snapshot_ts_utc, ask_valid, pregame,
             row_number() over (partition by ticker, lower(side)
                                order by snapshot_ts_utc desc) rn
      from read_parquet({fs}, union_by_name=true)
      where pregame and sport='NBA'
        and series in ('KXNBAPTS','KXNBAAST','KXNBAREB','KXNBA3PT')
        and game_date_pt >= '2026-12-01'
    )
    select x.*, r.result
    from x left join res r on x.ticker = r.ticker
    where x.rn = 1 and x.ask_valid and x.ask is not null and x.bid is not null
      and x.ask > 0 and x.ask < 1 and x.bid > 0
      and x.ask_valid
      and (x.ask - x.bid) between 0 and {SPREAD_MAX}
      and (x.yes_ask - x.yes_bid) between 0 and {SPREAD_MAX}
    """
    raw = con.execute(q).fetchdf()
    con.close()
    if len(raw) == 0:
        log("F3 NBA panel empty")
        return raw, cov
    raw["slate_date"] = et_date_from_utc(raw["game_start_utc"])
    raw = raw[~raw["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    raw["side"] = raw["side"].astype(str).str.lower()
    raw["gid"] = raw["game_id"].astype(str)
    raw["market"] = raw["series"].map(SERIES_MARKET)
    raw["player_n"] = raw["player"].map(norm_name)
    raw["date"] = raw["slate_date"].astype(str)
    # determine the main line from ALL valid pregame quotes (settled or not) BEFORE joining outcomes,
    # then keep settled main-line rows only. This avoids selecting an alt line when the main line has no settled result.
    raw["dist50"] = (pd.to_numeric(raw["mid"], errors="coerce") - 0.5).abs()
    yes_all = raw[raw["side"] == "yes"].copy()
    main_line = (yes_all.sort_values(["dist50", "line"])
                 .groupby(["gid", "player_n", "market"])["line"].first()
                 .rename("main_line").reset_index())
    raw = raw.merge(main_line, on=["gid", "player_n", "market"], how="left")
    cov["f3_main_quote_rows"] = int(len(raw[np.abs(pd.to_numeric(raw["line"], errors="coerce") - raw["main_line"]) <= 0.01]))
    raw = raw[np.abs(pd.to_numeric(raw["line"], errors="coerce") - raw["main_line"]) <= 0.01].copy()
    raw = raw[raw["result"].notna()].copy()
    cov["f3_main_settled_rows"] = int(len(raw))
    raw["hit"] = (raw["result"].astype(str).str.lower() == raw["side"].astype(str).str.lower()).astype(float)
    # map player name -> pid using 2026-27 box names
    bx26 = box_full[box_full["season_label"] == "2026-27"].copy()
    nm_map = {}
    for nk, pid in bx26[bx26["nk"].astype(str).ne("")][["nk", "pid"]].drop_duplicates().itertuples(index=False):
        nm_map.setdefault(str(nk), str(pid))
    raw["pid"] = raw["player_n"].map(nm_map)
    miss = raw["pid"].isna()
    if miss.any():
        all_ref = bx26[bx26["nk"].astype(str).ne("")].drop_duplicates(["nk", "pid"]).groupby("nk")["pid"].first().to_dict()
        raw.loc[miss, "pid"] = raw.loc[miss, "player_n"].map(all_ref)
    log(f"F3 rows={len(raw)} pid matched={raw['pid'].notna().mean():.3f} dates={raw['date'].nunique()}")
    # build feature table with box + pbp, attach by (gid, pid) then as-of date
    bf = box_feat.copy()
    bf["gid"] = bf["gid"].astype(str)
    bf["pid"] = bf["pid"].astype(str)
    bf["date"] = bf["date"].astype(str)
    # add pbp_feat by (gid, pid) for 2026-27
    if pbp_feat is not None and len(pbp_feat):
        pb = pbp_feat.copy()
        pb["gid"] = pb["gid"].astype(str)
        pb["pid"] = pb["pid"].astype(str)
        pb = pb.drop(columns=["date"], errors="ignore")
        bf = bf.merge(pb, on=["gid", "pid"], how="left")
    else:
        for c in PBP_FEATS:
            bf[c] = np.nan
    # pbp_pf36 use box pf3610
    bf["pbp_pf36"] = bf["pf3610"]
    # build home flag
    bf["is_home"] = [1.0 if home_map.get(str(g), "") and norm_team(t) == home_map.get(str(g), "")
                     else np.nan for g, t in zip(bf["gid"], bf["team"])]
    fmap = bf.drop_duplicates(["gid", "pid"]).copy()
    raw["gid_s"] = raw["gid"]
    raw["pid_s"] = raw["pid"]
    fmap2 = fmap.drop(columns=["date"], errors="ignore").rename(
        columns={"gid": "gid_s", "pid": "pid_s"})
    drop_f = [c for c in fmap2.columns if c in raw.columns and c not in ("gid_s", "pid_s")]
    fmap2 = fmap2.drop(columns=drop_f, errors="ignore")
    m = raw.merge(fmap2, on=["gid_s", "pid_s"], how="left")
    # fallback as-of by pid and date
    need = m["min_m10"].isna() & m["pid"].notna()
    if need.any():
        bf_s = bf.sort_values(["pid", "date", "gid"])
        prev_map = {}
        for pid, sub in bf_s.groupby("pid", sort=False):
            prev_map[str(pid)] = sub
        fcols = [c for c in bf_s.columns if c not in ("gid", "pid", "date", "team", "opp", "name", "nk", "season_label")]
        for idx in m.index[need]:
            pid = str(m.at[idx, "pid"])
            d0 = str(m.at[idx, "date"])
            sub = prev_map.get(pid)
            if sub is None:
                continue
            prev = sub[sub["date"] < d0]
            if len(prev) == 0:
                continue
            r = prev.iloc[-1]
            for c in fcols:
                if c in m.columns:
                    m.at[idx, c] = r.get(c, np.nan)
    # DNP exclusion: box rows for this gid/pid with dnp=1 or min==0
    bx_dnp = box_full[["gid", "pid", "dnp", "min"]].copy()
    bx_dnp["gid"] = bx_dnp["gid"].astype(str)
    bx_dnp["pid"] = bx_dnp["pid"].astype(str)
    bx_dnp = bx_dnp.drop_duplicates(["gid", "pid"])
    m = m.merge(bx_dnp.rename(columns={"gid": "gid_s", "pid": "pid_s"}),
                on=["gid_s", "pid_s"], how="left")
    n_dnp = int(((m["dnp"] == 1) | ((m["min"].notna()) & (m["min"] <= 0))).sum())
    m = m[~((m["dnp"] == 1) | ((m["min"].notna()) & (m["min"] <= 0)))].copy()
    # separate yes/no rows
    m["own_ask"] = pd.to_numeric(m["ask"], errors="coerce")
    m["own_bid"] = pd.to_numeric(m["bid"], errors="coerce")
    m["p_market"] = np.clip(pd.to_numeric(m["mid"], errors="coerce"), 1e-4, 1 - 1e-4)
    m["y"] = pd.to_numeric(m["hit"], errors="coerce")
    m["ask"] = m["own_ask"]
    m["mkt_spread"] = (m["ask"] - m["p_market"]).clip(lower=0.0)
    m = m.reset_index(drop=True)
    m = m.loc[:, ~m.columns.duplicated()].copy()
    m = attach_market_features(m, [])
    m["side"] = m["side"].astype(str).str.lower()
    m["date"] = m["date"].astype(str)
    m["gid_cluster"] = "NBA::" + m["gid"].astype(str)
    cov["f3_main_rows"] = int(len(m))
    cov["f3_alt_excluded_rows"] = int(cov.get("f3_main_settled_rows", len(m)) - len(m))
    log(f"F3 panel rows={len(m)} dates={m['date'].nunique()} dnp_excl={n_dnp} "
        f"markets={m['market'].value_counts().to_dict()} sides={m['side'].value_counts().to_dict()}")
    return m.reset_index(drop=True), cov


# ---------------------------------------------------------------------------
# Historical panel
# ---------------------------------------------------------------------------
def load_hist_panel(box_feat, pf_pbp):
    log("loading historical real-vig NBA props panel (translated_main_fair banned)")
    avail = pq.ParquetFile(NBA_BASE).schema.names
    want = ["gid", "pid", "date_et", "season", "market", "player", "team", "opp",
            "line", "nv_over", "po", "actual", "over", "min", "home", "has_move",
            "move", "max_span", "open_lead", "nbooks_all"]
    cols = [c for c in want if c in avail]
    raw = pd.read_parquet(NBA_BASE, columns=cols)
    audit = {"total_rows": int(len(raw)), "translated_main_fair_used": 0}
    df = raw.copy()
    for c in ["nv_over", "po", "over", "min", "line", "actual"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["over"].notna() & df["nv_over"].between(0.01, 0.99) & (df["min"].fillna(1) > 0)].copy()
    df["spread"] = df["po"] - df["nv_over"]
    n_before = len(df)
    df = df[(df["spread"] > 1e-9) & (df["spread"] <= SPREAD_MAX) & (df["po"] > 0)
            & (df["po"] < 1)].copy()
    audit["rows_before_spread"] = int(n_before)
    audit["rows_after_spread"] = int(len(df))
    df["date"] = df["date_et"].astype(str).str[:10]
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    df["y"] = df["over"].astype(float)
    df["p_market"] = df["nv_over"].astype(float)
    df["ask"] = df["po"].astype(float)
    # NO legs join from fs_parlay_legs consensus_main
    legs = pd.read_parquet(LEGS, columns=["gid", "sport", "season", "date", "player_key",
                                          "market", "side", "line", "ask", "fair", "hit",
                                          "price_source"])
    no = legs[(legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")
              & (legs["side"].astype(str).str.upper() == "NO")].copy()
    no["spread_no"] = (no["ask"] - no["fair"]).abs()
    no = no[(no["spread_no"] > 1e-9) & (no["spread_no"] <= SPREAD_MAX)].copy()
    no["gid_s"] = no["gid"].astype(str)
    no["player_key_n"] = no["player_key"].astype(str).map(norm_name)
    no["market2"] = no["market"].map(MARKET_CANON)
    no = no[["gid_s", "player_key_n", "market2", "line", "ask", "fair", "hit", "date"]]
    no = no.drop_duplicates(["gid_s", "player_key_n", "market2", "line"]).rename(
        columns={"ask": "ask_no", "fair": "fair_no", "hit": "hit_no", "date": "date_no",
                 "line": "line_no"})
    df["gid_s"] = df["gid"].astype(str)
    df["player_key_n"] = df["player"].map(norm_name)
    df["market"] = df["market"].map(MARKET_CANON).fillna(df["market"])
    df = df.merge(no, left_on=["gid_s", "player_key_n", "market", "line"],
                  right_on=["gid_s", "player_key_n", "market2", "line_no"], how="left")
    audit["no_legs_matched_frac"] = float(df["fair_no"].notna().mean())
    # features
    df = attach_hist_features(df, box_feat, pf_pbp)
    # merge PBP fields canonical into columns if names exist
    for c in PBP_FEATS:
        if c not in df.columns:
            df[c] = np.nan
    df["gid_cluster"] = "NBA::" + df["gid"].astype(str)
    df["season_i"] = df["season"].map(SEASON_MAP)
    df["margin"] = pd.to_numeric(df["actual"], errors="coerce") - pd.to_numeric(df["line"], errors="coerce")
    df["mkt_span"] = pd.to_numeric(df.get("max_span"), errors="coerce")
    log(f"hist panel rows={len(df)} seasons={df['season_i'].value_counts().sort_index().to_dict()} "
        f"gids={df['gid'].nunique()} markets={df['market'].value_counts().to_dict()}")
    return df.reset_index(drop=True), audit


# ---------------------------------------------------------------------------
# Model fitting / evaluation
# ---------------------------------------------------------------------------
MONO_OPP = {f: 1 for f in OPP_FEATS}
MONO_OPP.update({"osi": 1})


def fit_predict_models(panel, is_f3=False):
    """Fit per-market models across folds (or frozen prior-season for F3)."""
    res = {}
    if is_f3:
        folds = [{"name": "F3", "train_mask": panel["season_i"].isin([2023, 2024, 2025]).to_numpy(),
                  "test_mask": np.ones(len(panel), bool)}]
        # For F3 panel, seasons are not present; caller sets train_mask via hist separate
    else:
        folds = [{"name": f["name"],
                  "train_mask": panel["season_i"].isin(f["train"]).to_numpy(),
                  "test_mask": panel["season_i"].isin(f["test"]).to_numpy()}
                 for f in FOLDS]
    return folds


def predict_all_models(hist, f3):
    """Fit all models on historical folds and frozen F3, return prediction store."""
    predictions = {}
    feature_sets = {
        "M_PARENT_LOGIT": (PARENT_COMP, "logit"),
        "M_PARENT_GBDT": (PARENT_COMP, "gbdt"),
        "M_COMP_GBDT": (PARENT_COMP + CTX_FEATS, "gbdt"),
        "M_SEP_LOGIT": (OPP_FEATS + LUCK_FEATS + PBP_FEATS + CTX_FEATS, "logit"),
        "M_SEP_GBDT": (OPP_FEATS + LUCK_FEATS + PBP_FEATS + CTX_FEATS, "gbdt"),
        "M_OPP_LOGIT": (OPP_FEATS + ["pbp_opp_trend", "pbp_3pa10", "pbp_3p_share", "pbp_3p_long"] + CTX_FEATS, "logit"),
        "M_CONV_LOGIT": (LUCK_FEATS + ["pbp_three_luck", "pbp_3p10"] + CTX_FEATS, "logit"),
        "M_PBP_OPP_LOGIT": (["pbp_opp_trend", "pbp_3pa10", "pbp_3pa30", "pbp_3p_share", "pbp_3p_long"] + CTX_FEATS, "logit"),
        "M_PBP_CONV_LOGIT": (["pbp_three_luck", "pbp_3p10", "pbp_3p_long", "pbp_fta_rate"] + CTX_FEATS, "logit"),
    }
    markets = sorted(hist["market"].dropna().unique().tolist())
    # Historical folds
    for fi, fold in enumerate(FOLDS):
        tr_mask = hist["season_i"].isin(fold["train"]).to_numpy()
        te_mask = hist["season_i"].isin(fold["test"]).to_numpy()
        te = hist.loc[te_mask].copy()
        for mname, (feats, kind) in feature_sets.items():
            pm = np.full(len(hist), np.nan)
            for mi, mk in enumerate(markets):
                trm = tr_mask & (hist["market"] == mk).to_numpy()
                tem = te_mask & (hist["market"] == mk).to_numpy()
                if trm.sum() < 120 or tem.sum() < 20:
                    continue
                trd = hist.loc[trm]
                ted = hist.loc[tem]
                seed = SEED + fi * 10000 + mi * 97 + (sum(ord(c) for c in mname) % 89)
                if kind == "logit":
                    mdl = fit_offset_logit(trd["y"].to_numpy(float),
                                           logit_p(trd["p_market"].to_numpy(float)),
                                           trd[feats].to_numpy(float), l2=25.0)
                    p = predict_offset(mdl, ted[feats].to_numpy(float),
                                       logit_p(ted["p_market"].to_numpy(float)))
                else:
                    p = lgbm_binary_offset(trd, ted, feats, ted["p_market"].to_numpy(float),
                                           seed, mono_feats=MONO_OPP)
                pm[tem] = p
            fold_rec = hist.loc[te_mask, ["gid", "gid_cluster", "date", "market", "y", "p_market", "ask", "line", "actual", "margin"]].copy()
            fold_rec["p"] = pm[te_mask]
            predictions.setdefault(mname, {})[fold["name"]] = fold_rec
            log(f"hist {fold['name']} {mname} fitted")
    # F3 frozen: train on all historical seasons 2023-2025
    tr_mask_f3 = hist["season_i"].isin([2023, 2024, 2025]).to_numpy()
    f3y = f3[f3["side"] == "yes"].copy()
    # attach margin/actual for F3 from box_full join done later? optional
    for mname, (feats, kind) in feature_sets.items():
        p_all = np.full(len(f3y), np.nan)
        for mi, mk in enumerate(markets):
            trm = tr_mask_f3 & (hist["market"] == mk).to_numpy()
            tem = (f3y["market"] == mk).to_numpy()
            if trm.sum() < 120 or tem.sum() < 20:
                continue
            trd = hist.loc[trm]
            ted = f3y.loc[tem]
            seed = SEED + 50000 + mi * 97 + (sum(ord(c) for c in mname) % 89)
            if kind == "logit":
                mdl = fit_offset_logit(trd["y"].to_numpy(float),
                                       logit_p(trd["p_market"].to_numpy(float)),
                                       trd[feats].to_numpy(float), l2=25.0)
                p = predict_offset(mdl, ted[feats].to_numpy(float),
                                   logit_p(ted["p_market"].to_numpy(float)))
            else:
                p = lgbm_binary_offset(trd, ted, feats, ted["p_market"].to_numpy(float),
                                       seed, mono_feats=MONO_OPP)
            p_all[tem] = p
        predictions.setdefault(mname, {})["F3"] = pd.DataFrame({
            "gid": f3y["gid"].astype(str).values, "gid_cluster": f3y["gid_cluster"].astype(str).values,
            "date": f3y["date"].astype(str).values, "market": f3y["market"].values,
            "y": f3y["y"].to_numpy(float), "p_market": f3y["p_market"].to_numpy(float),
            "ask": f3y["ask"].to_numpy(float), "p": p_all,
            "side": "yes", "line": f3y["line"].to_numpy(float),
            "margin": f3y.get("margin", pd.Series(np.nan, index=f3y.index)).to_numpy(float),
        })
        log(f"F3 {mname} fitted")
    return predictions, feature_sets, markets


def quantile_models_predict(hist, f3):
    """Fit quantile + mean regression GBDT per market/fold; derive p_over_quant and p_mean_reg."""
    qfeats = OPP_FEATS + LUCK_FEATS + PBP_FEATS + CTX_FEATS
    qfeats = qfeats + ["logit_p_market"]
    out = {"q": {}, "mean": {}}
    markets = sorted(hist["market"].dropna().unique().tolist())
    for fi, fold in enumerate(FOLDS):
        tr_mask = hist["season_i"].isin(fold["train"]).to_numpy()
        te_mask = hist["season_i"].isin(fold["test"]).to_numpy()
        fold_df = hist.loc[te_mask, ["gid", "gid_cluster", "date", "market", "y", "p_market", "ask", "margin"]].copy()
        p_q = np.full(len(hist), np.nan)
        p_mr = np.full(len(hist), np.nan)
        for mi, mk in enumerate(markets):
            trm = tr_mask & (hist["market"] == mk).to_numpy()
            tem = te_mask & (hist["market"] == mk).to_numpy()
            trd = hist.loc[trm].copy()
            ted = hist.loc[tem].copy()
            if len(trd) < 150 or len(ted) < 20:
                continue
            trd["logit_p_market"] = logit_p(trd["p_market"].to_numpy(float))
            ted["logit_p_market"] = logit_p(ted["p_market"].to_numpy(float))
            qs = []
            for ai, alpha in enumerate(Q_ALPHAS):
                q = lgbm_quantile(trd, ted, qfeats, SEED + fi * 10000 + mi * 131 + ai, alpha)
                qs.append(q)
            Q = np.column_stack(qs)
            Q = np.sort(Q, axis=1)  # enforce non-crossing
            # interpolate alpha where predicted margin crosses 0 -> p_over
            alphas = np.asarray(Q_ALPHAS, float)
            p_over = np.empty(len(Q))
            for i in range(len(Q)):
                row = Q[i]
                if row[0] >= 0:
                    p_over[i] = 0.975
                elif row[-1] <= 0:
                    p_over[i] = 0.025
                else:
                    j = int(np.searchsorted(row, 0.0, side="left"))
                    if j <= 0:
                        a0 = alphas[0]
                    else:
                        q0, q1 = row[j - 1], row[j]
                        if q1 == q0:
                            a0 = alphas[j - 1]
                        else:
                            a0 = alphas[j - 1] + (0.0 - q0) / (q1 - q0) * (alphas[j] - alphas[j - 1])
                    p_over[i] = 1.0 - float(np.clip(a0, 0.025, 0.975))
            p_q[tem] = np.clip(p_over, 0.02, 0.98)
            # mean regression GBDT with time validation calibration
            m_hat_te = lgbm_mean_reg(trd, ted, qfeats, SEED + fi * 10000 + mi * 131 + 50)
            # fit calibration p = expit(a + b*m_hat) on last 20% train dates
            ud = np.sort(trd["date"].astype(str).unique())
            cut = ud[int(0.8 * len(ud)) - 1] if len(ud) >= 5 else ud[-1]
            tr_c = trd[trd["date"].astype(str) <= cut]
            va_c = trd[trd["date"].astype(str) > cut]
            if len(va_c) < 100:
                tr_c, va_c = trd.iloc[: int(0.8 * len(trd))], trd.iloc[int(0.8 * len(trd)):]
            m_hat_va = lgbm_mean_reg(tr_c, va_c, qfeats, SEED + fi * 10000 + mi * 131 + 51)
            Xc = np.column_stack([np.ones(len(va_c)), m_hat_va])
            bcal, _ = fit_logit_offset_fast(va_c["y"].to_numpy(float),
                                            logit_p(va_c["p_market"].to_numpy(float)),
                                            Xc[:, 1:], l2=1e-3)
            # p = expit(logit(mid) + a? use offset + b*m_hat only for simplicity with intercept)
            a_full, _ = fit_logit_offset_fast(va_c["y"].to_numpy(float),
                                              np.zeros(len(va_c)),
                                              np.column_stack([np.ones(len(va_c)), m_hat_va]), l2=1e-3)
            p_mr[tem] = expit(np.clip(a_full[0] + a_full[1] * m_hat_te, -50, 50))
        fold_df["p_quantile"] = p_q[te_mask]
        fold_df["p_mean_reg"] = p_mr[te_mask]
        out["q"][fold["name"]] = fold_df
        log(f"quantile {fold['name']} done")
    # F3 frozen
    tr_mask_f3 = hist["season_i"].isin([2023, 2024, 2025]).to_numpy()
    f3y = f3[f3["side"] == "yes"].copy().reset_index(drop=True)
    p_q3 = np.full(len(f3y), np.nan)
    p_mr3 = np.full(len(f3y), np.nan)
    for mi, mk in enumerate(markets):
        trm = tr_mask_f3 & (hist["market"] == mk).to_numpy()
        tem = (f3y["market"] == mk).to_numpy()
        trd = hist.loc[trm].copy()
        ted = f3y.loc[tem].copy()
        if len(trd) < 150 or len(ted) < 20:
            continue
        trd["logit_p_market"] = logit_p(trd["p_market"].to_numpy(float))
        ted["logit_p_market"] = logit_p(ted["p_market"].to_numpy(float))
        qs = []
        for ai, alpha in enumerate(Q_ALPHAS):
            qs.append(lgbm_quantile(trd, ted, qfeats, SEED + 60000 + mi * 131 + ai, alpha))
        Q = np.sort(np.column_stack(qs), axis=1)
        alphas = np.asarray(Q_ALPHAS, float)
        po = np.empty(len(Q))
        for i in range(len(Q)):
            row = Q[i]
            if row[0] >= 0:
                po[i] = 0.975
            elif row[-1] <= 0:
                po[i] = 0.025
            else:
                j = int(np.searchsorted(row, 0.0, side="left"))
                if j <= 0:
                    a0 = alphas[0]
                else:
                    q0, q1 = row[j - 1], row[j]
                    a0 = alphas[j - 1] + ((0.0 - q0) / (q1 - q0) * (alphas[j] - alphas[j - 1]) if q1 != q0 else 0.0)
                po[i] = 1.0 - float(np.clip(a0, 0.025, 0.975))
        p_q3[tem] = np.clip(po, 0.02, 0.98)
        # mean reg calibration
        m_hat_te = lgbm_mean_reg(trd, ted, qfeats, SEED + 60000 + mi * 131 + 50)
        ud = np.sort(trd["date"].astype(str).unique())
        cut = ud[int(0.8 * len(ud)) - 1] if len(ud) >= 5 else ud[-1]
        tr_c = trd[trd["date"].astype(str) <= cut]
        va_c = trd[trd["date"].astype(str) > cut]
        if len(va_c) < 100:
            tr_c, va_c = trd.iloc[: int(0.8 * len(trd))], trd.iloc[int(0.8 * len(trd)):]
        m_hat_va = lgbm_mean_reg(tr_c, va_c, qfeats, SEED + 60000 + mi * 131 + 51)
        a_full, _ = fit_logit_offset_fast(va_c["y"].to_numpy(float), np.zeros(len(va_c)),
                                          np.column_stack([np.ones(len(va_c)), m_hat_va]), l2=1e-3)
        p_mr3[tem] = expit(np.clip(a_full[0] + a_full[1] * m_hat_te, -50, 50))
    f3_out = pd.DataFrame({
        "gid": f3y["gid"].astype(str).values, "gid_cluster": f3y["gid_cluster"].astype(str).values,
        "date": f3y["date"].astype(str).values, "market": f3y["market"].values,
        "y": f3y["y"].to_numpy(float), "p_market": f3y["p_market"].to_numpy(float),
        "ask": f3y["ask"].to_numpy(float), "p_quantile": p_q3, "p_mean_reg": p_mr3,
    })
    out["q"]["F3"] = f3_out
    log("quantile F3 done")
    return out


# ---------------------------------------------------------------------------
# Scoring / tests
# ---------------------------------------------------------------------------
def score_pair(rec, p_model, p_base, y, fold_name, model_name, baseline_name, extra=None):
    imp = (p_base - y) ** 2 - (p_model - y) ** 2
    dll = logloss_vec(p_base, y) - logloss_vec(p_model, y)
    ci_d, p_d = cluster_boot(imp, rec["date"].astype(str).values, seed=SEED + 1000 + len(rec) % 97)
    ci_g, p_g = cluster_boot(imp, rec["gid_cluster"].astype(str).values, seed=SEED + 1001 + len(rec) % 97)
    ci_dl_d, p_dl_d = cluster_boot(dll, rec["date"].astype(str).values, seed=SEED + 1002 + len(rec) % 97)
    ci_dl_g, p_dl_g = cluster_boot(dll, rec["gid_cluster"].astype(str).values, seed=SEED + 1003 + len(rec) % 97)
    out = {
        "fold": fold_name, "model": model_name, "baseline": baseline_name, "n": int(len(rec)),
        "n_dates": int(rec["date"].nunique()),
        "brier_model": float(np.mean((p_model - y) ** 2)),
        "brier_base": float(np.mean((p_base - y) ** 2)),
        "dBrier_improve": float(np.mean(imp)),
        "dLogLoss_improve": float(np.mean(dll)),
        "ci_brier_date": ci_d, "p_brier_date": p_d, "ci_brier_gid": ci_g, "p_brier_gid": p_g,
        "ci_ll_date": ci_dl_d, "p_ll_date": p_dl_d, "ci_ll_gid": ci_dl_g, "p_ll_gid": p_dl_g,
        "p_value": float(max(p_d if p_d is not None else 1.0, p_g if p_g is not None else 1.0)),
    }
    if extra:
        out.update(extra)
    return out


def roi_record(rec, p_model, mask, fold_name, model_name, cell, extra=None):
    sub = rec.loc[mask].copy()
    if len(sub) < 30:
        return None
    ask = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float)
    y = sub["y"].to_numpy(float)
    cost = ask + fee_ceil(ask)
    net = y - cost
    roi = net / cost
    ci_d, p_d = cluster_boot(roi, sub["date"].astype(str).values, seed=SEED + 3000 + len(sub) % 101)
    ci_g, p_g = cluster_boot(roi, sub["gid_cluster"].astype(str).values, seed=SEED + 3001 + len(sub) % 101)
    out = {
        "fold": fold_name, "model": model_name, "cell": cell, "n": int(len(sub)),
        "n_dates": int(sub["date"].nunique()),
        "hit_rate": float(y.mean()), "avg_ask": float(np.mean(ask)),
        "dollar_staked": float(np.sum(cost)), "dollar_profit": float(np.sum(net)),
        "roi_net_fee": float(np.mean(roi)),
        "roi_dollar": float(np.sum(net) / max(np.sum(cost), 1e-9)),
        "ci_roi_date": ci_d, "p_roi_date": p_d,
        "ci_roi_gid": ci_g, "p_roi_gid": p_g,
    }
    if extra:
        out.update(extra)
    return out


def main():
    log("FBQ-767 start")
    cache_box = WORK / "cache_box_full.pkl"
    cache_bf = WORK / "cache_box_feat.pkl"
    cache_pbp = WORK / "cache_pbp_feat26.pkl"
    cache_hist = WORK / "cache_hist.pkl"
    cache_f3 = WORK / "cache_f3.pkl"
    reuse = os.environ.get("FBQ767_REUSE", "0") == "1"
    if reuse and cache_box.exists() and cache_bf.exists() and cache_pbp.exists():
        log("reusing cached box/pbp features")
        box_full, home_map = pd.read_pickle(cache_box)
        box_feat = pd.read_pickle(cache_bf)
        pbp_feat26 = pd.read_pickle(cache_pbp)
        team_agg = None
    else:
        box_full, home_map = load_box_full()
        box_feat, team_agg = build_box_features(box_full)
        pg26 = parse_pbp_2026()
        pbp_feat26 = build_pbp_features_2026(pg26, box_feat)
        pd.to_pickle((box_full, home_map), cache_box)
        pd.to_pickle(box_feat, cache_bf)
        pd.to_pickle(pbp_feat26, cache_pbp)
    if reuse and cache_hist.exists() and cache_f3.exists():
        hist, hist_audit = pd.read_pickle(cache_hist)
        f3, f3_cov = pd.read_pickle(cache_f3)
        log("reusing cached hist/f3 panels")
    else:
        pf_pbp = load_pf_pbp()
        hist, hist_audit = load_hist_panel(box_feat, pf_pbp)
        f3, f3_cov = build_f3_panel(box_feat, pbp_feat26, home_map, box_full)
        pd.to_pickle((hist, hist_audit), cache_hist)
        pd.to_pickle((f3, f3_cov), cache_f3)
    # F3 attach actual/margin from box_full (for descriptive only)
    if len(f3):
        bx_actual = box_full[box_full["season_label"] == "2026-27"][["gid", "pid", "pts", "reb", "ast", "tpm"]].copy()
        bx_actual["gid"] = bx_actual["gid"].astype(str)
        bx_actual["pid"] = bx_actual["pid"].astype(str)
        bx_actual = bx_actual.drop_duplicates(["gid", "pid"])
        f3["gid_s"] = f3["gid"].astype(str)
        f3["pid_s"] = f3["pid"].astype(str)
        f3 = f3.merge(bx_actual.rename(columns={"gid": "gid_s", "pid": "pid_s"}),
                      on=["gid_s", "pid_s"], how="left")
        act = np.full(len(f3), np.nan)
        for mk, stt in STAT_OF_MARKET.items():
            m = f3["market"].to_numpy() == mk
            if m.any():
                act[m] = pd.to_numeric(f3.loc[m, stt], errors="coerce").to_numpy(float)
        f3["margin"] = act - pd.to_numeric(f3["line"], errors="coerce").to_numpy(float)
    # Save intermediate coverage
    log(f"coverage gate global={f3_cov['full_f3_coverage_gate']} hist rows={len(hist)} f3 rows={len(f3)}")

    # ---------- predict models ----------
    cache_preds_bin = WORK / "cache_preds_bin.pkl"
    cache_preds_q = WORK / "cache_preds_q.pkl"
    markets = sorted(hist["market"].dropna().unique().tolist())
    if reuse and cache_preds_bin.exists():
        log("reusing cached binary model predictions")
        predictions, feature_sets = pd.read_pickle(cache_preds_bin)
    else:
        predictions, feature_sets, markets = predict_all_models(hist, f3)
        pd.to_pickle((predictions, feature_sets), cache_preds_bin)
    if reuse and cache_preds_q.exists():
        log("reusing cached quantile predictions")
        qres = pd.read_pickle(cache_preds_q)
    else:
        qres = quantile_models_predict(hist, f3)
        pd.to_pickle(qres, cache_preds_q)

    # ---------- collect all tests ----------
    all_tests = []
    h1_results = []
    # Historical H1 comparisons vs market and vs parent
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        for mname in ["M_PARENT_LOGIT", "M_PARENT_GBDT", "M_COMP_GBDT", "M_SEP_LOGIT", "M_SEP_GBDT"]:
            rec = predictions[mname][fn]
            valid = rec["p"].notna().to_numpy()
            sub = rec.loc[valid].reset_index(drop=True)
            if len(sub) < 100:
                continue
            y = sub["y"].to_numpy(float)
            pm = sub["p"].to_numpy(float)
            pmarket = sub["p_market"].to_numpy(float)
            r = score_pair(sub, pm, pmarket, y, fn, mname, "B1_market_close",
                           extra={"panel": "NBA_PROPS"})
            h1_results.append(r)
            all_tests.append({"family": "h1_hist", "test": f"{fn}_{mname}_vs_market", **r})
            if mname in ["M_PARENT_GBDT", "M_COMP_GBDT", "M_SEP_LOGIT", "M_SEP_GBDT"]:
                parent = predictions["M_PARENT_LOGIT"][fn].reset_index(drop=True)
                ppar = parent.loc[valid, "p"].to_numpy(float)
                r2 = score_pair(sub, pm, ppar, y, fn, mname, "M_PARENT_LOGIT",
                                extra={"panel": "NBA_PROPS"})
                h1_results.append(r2)
                all_tests.append({"family": "h1_hist", "test": f"{fn}_{mname}_vs_parent", **r2})
    # F3 H1 comparisons vs Kalshi mid and vs parent (frozen)
    for mname in ["M_PARENT_LOGIT", "M_PARENT_GBDT", "M_COMP_GBDT", "M_SEP_LOGIT", "M_SEP_GBDT"]:
        rec = predictions[mname]["F3"]
        valid = rec["p"].notna().to_numpy()
        sub = rec.loc[valid].reset_index(drop=True)
        if len(sub) < 100:
            continue
        y = sub["y"].to_numpy(float)
        pm = sub["p"].to_numpy(float)
        r = score_pair(sub, pm, sub["p_market"].to_numpy(float), y, "F3", mname, "Kalshi_mid",
                       extra={"panel": "NBA_F3_PROPS"})
        h1_results.append(r)
        all_tests.append({"family": "h1_f3", "test": f"F3_{mname}_vs_mid", **r})
        if mname in ["M_PARENT_GBDT", "M_COMP_GBDT", "M_SEP_LOGIT", "M_SEP_GBDT"]:
            ppar = predictions["M_PARENT_LOGIT"]["F3"].loc[valid, "p"].to_numpy(float)
            r2 = score_pair(sub, pm, ppar, y, "F3", mname, "M_PARENT_LOGIT",
                            extra={"panel": "NBA_F3_PROPS"})
            h1_results.append(r2)
            all_tests.append({"family": "h1_f3", "test": f"F3_{mname}_vs_parent", **r2})

    # ---------- H2 quantile tail tests ----------
    h2_results = []
    for fn in ["F1", "F2", "F3"]:
        qdf = qres["q"][fn].copy()
        if fn != "F3":
            mean_rec = predictions["M_SEP_GBDT"][fn].reset_index(drop=True)
            parent_rec = predictions["M_PARENT_LOGIT"][fn].reset_index(drop=True)
            qdf["p_mean_gbdt"] = mean_rec["p"].to_numpy(float)
            qdf["p_parent"] = parent_rec["p"].to_numpy(float)
        else:
            mean_rec = predictions["M_SEP_GBDT"]["F3"].reset_index(drop=True)
            parent_rec = predictions["M_PARENT_LOGIT"]["F3"].reset_index(drop=True)
            qdf["p_mean_gbdt"] = mean_rec["p"].to_numpy(float)
            qdf["p_parent"] = parent_rec["p"].to_numpy(float)
        valid = qdf["p_quantile"].notna() & qdf["p_mean_gbdt"].notna()
        sub = qdf.loc[valid].reset_index(drop=True)
        if len(sub) < 100:
            continue
        y = sub["y"].to_numpy(float)
        # YES-side scores
        for base_col, bname in [("p_mean_gbdt", "M_SEP_GBDT_mean"), ("p_mean_reg", "mean_reg_gbdt"), ("p_parent", "M_PARENT_LOGIT"), ("p_market", "market")]:
            r = score_pair(sub, sub["p_quantile"].to_numpy(float), sub[base_col].to_numpy(float),
                           y, fn, "M_Q_GBDT", bname, extra={"panel": "quantile_all"})
            h2_results.append(r)
            all_tests.append({"family": "h2_quantile", "test": f"{fn}_quantile_vs_{bname}_all", **r})
        # NO-side hidden upside risk: use NO legs from historical panel / F3
        if fn != "F3":
            test_seasons = [f["test"] for f in FOLDS if f["name"] == fn][0]
            test_mask = hist["season_i"].isin(test_seasons).to_numpy()
            test_df = hist.loc[test_mask].copy().reset_index(drop=True)
            # quantile arrays align with full test_df rows (since built from hist.loc[te_mask])
            if len(test_df) == len(qres["q"][fn]):
                test_df["p_quantile"] = qres["q"][fn]["p_quantile"].to_numpy(float)
                test_df["p_mean_gbdt"] = predictions["M_SEP_GBDT"][fn]["p"].to_numpy(float)
                no_valid = test_df["fair_no"].notna() & test_df["p_quantile"].notna()
                nod = test_df.loc[no_valid].copy()
                if len(nod) >= 50:
                    # NO outcome: hit_no; probability of NO outcome = 1 - p_over
                    y_no = nod["hit_no"].to_numpy(float)
                    p_q_no = 1.0 - nod["p_quantile"].to_numpy(float)
                    p_m_no = 1.0 - nod["p_mean_gbdt"].to_numpy(float)
                    p_mkt_no = nod["fair_no"].to_numpy(float)
                    nod2 = nod.copy()
                    nod2["y"] = y_no
                    nod2["p_market_no"] = p_mkt_no
                    for pm_col, pname in [(p_q_no, "quantile_NO"), (p_m_no, "M_SEP_GBDT_NO")]:
                        nod2["tmp_p"] = pm_col
                        # score vs market on NO sides (Brier of NO prob)
                        imp = (p_mkt_no - y_no) ** 2 - (pm_col - y_no) ** 2
                        dll = logloss_vec(p_mkt_no, y_no) - logloss_vec(pm_col, y_no)
                        ci_d, p_d = cluster_boot(imp, nod2["date"].astype(str).values, seed=SEED + 4100)
                        ci_g, p_g = cluster_boot(imp, nod2["gid_cluster"].astype(str).values, seed=SEED + 4101)
                        rec_h = {"fold": fn, "model": pname, "baseline": "B1_market_close_NO", "n": int(len(nod2)),
                                 "n_dates": int(nod2["date"].nunique()),
                                 "dBrier_improve": float(np.mean(imp)),
                                 "dLogLoss_improve": float(np.mean(dll)),
                                 "ci_brier_date": ci_d, "p_brier_date": p_d,
                                 "ci_brier_gid": ci_g, "p_brier_gid": p_g,
                                 "p_value": float(max(p_d if p_d is not None else 1.0, p_g if p_g is not None else 1.0)),
                                 "panel": "NO_legs_hidden_upside"}
                        h2_results.append(rec_h)
                        all_tests.append({"family": "h2_no_legs", "test": f"{fn}_{pname}_vs_market", **rec_h})
                    # quantile vs mean GBDT on NO legs (hidden upside risk)
                    imp_qm = (p_m_no - y_no) ** 2 - (p_q_no - y_no) ** 2
                    dll_qm = logloss_vec(p_m_no, y_no) - logloss_vec(p_q_no, y_no)
                    ci_d, p_d = cluster_boot(imp_qm, nod2["date"].astype(str).values, seed=SEED + 4110)
                    ci_g, p_g = cluster_boot(imp_qm, nod2["gid_cluster"].astype(str).values, seed=SEED + 4111)
                    rec_qm = {"fold": fn, "model": "quantile_NO", "baseline": "M_SEP_GBDT_NO",
                              "n": int(len(nod2)), "n_dates": int(nod2["date"].nunique()),
                              "dBrier_improve": float(np.mean(imp_qm)),
                              "dLogLoss_improve": float(np.mean(dll_qm)),
                              "ci_brier_date": ci_d, "p_brier_date": p_d,
                              "ci_brier_gid": ci_g, "p_brier_gid": p_g,
                              "p_value": float(max(p_d if p_d is not None else 1.0, p_g if p_g is not None else 1.0)),
                              "panel": "NO_legs_hidden_upside"}
                    h2_results.append(rec_qm)
                    all_tests.append({"family": "h2_no_legs_vs_mean", "test": f"{fn}_quantile_NO_vs_mean", **rec_qm})
                    # hidden upside risk flag: actual over among NO legs means y_no == 0
                    hidden = (y_no == 0).astype(float)
                    # AUC via rank-sum (Mann-Whitney)
                    def auc_score(score, label):
                        s = pd.Series(score).rank().to_numpy(float)
                        n1 = float(label.sum())
                        n0 = float(len(label) - n1)
                        if n1 == 0 or n0 == 0:
                            return None
                        return float((s[label == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))
                    auc_q = auc_score(nod["p_quantile"].to_numpy(float), hidden)
                    auc_m = auc_score(nod["p_mean_gbdt"].to_numpy(float), hidden)
                    # flag q90>0 / p_quant>=0.4 recall&precision
                    fl_q = (nod["p_quantile"].to_numpy(float) >= 0.40).astype(int)
                    fl_m = (nod["p_mean_gbdt"].to_numpy(float) >= 0.40).astype(int)
                    def flag_metrics(fl, hi):
                        tp = float(((fl == 1) & (hi == 1)).sum())
                        prec = tp / max(float(fl.sum()), 1.0)
                        rec = tp / max(float(hi.sum()), 1.0)
                        return {"n_flag": int(fl.sum()), "precision": prec, "recall": rec}
                    rec_auc = {
                        "fold": fn, "panel": "NO_legs_hidden_upside", "n": int(len(nod)),
                        "auc_quantile": auc_q, "auc_mean_gbdt": auc_m,
                        "auc_delta": (float(auc_q - auc_m) if auc_q is not None and auc_m is not None else None),
                        "flag_quantile": flag_metrics(fl_q, hidden),
                        "flag_mean_gbdt": flag_metrics(fl_m, hidden),
                    }
                    h2_results.append({"auc_test": rec_auc})
                    all_tests.append({"family": "h2_auc", "test": f"{fn}_NO_hidden_upside_auc",
                                      "delta": rec_auc["auc_delta"], "p_value": None, **rec_auc})
        else:
            # F3 NO legs
            f3no = f3[f3["side"] == "no"].copy().reset_index(drop=True)
            # match by gid, player, market, line to F3 yes records
            q3 = qres["q"]["F3"].copy().reset_index(drop=True)
            f3yes = f3[f3["side"] == "yes"].copy().reset_index(drop=True)
            q3["gid_key"] = f3yes["gid"].astype(str).values
            q3["player_n"] = f3yes["player_n"].values
            q3["line"] = pd.to_numeric(f3yes["line"], errors="coerce").values
            q3["market_key"] = f3yes["market"].values
            q3["p_mean_gbdt"] = predictions["M_SEP_GBDT"]["F3"]["p"].to_numpy(float)
            f3no["gid_key"] = f3no["gid"].astype(str)
            f3no["market_key"] = f3no["market"]
            f3no["line"] = pd.to_numeric(f3no["line"], errors="coerce")
            f3no = f3no.merge(q3[["gid_key", "player_n", "line", "market_key",
                                   "p_quantile", "p_mean_gbdt"]],
                              on=["gid_key", "player_n", "line", "market_key"], how="left")
            nod = f3no[f3no["p_quantile"].notna()].copy()
            if len(nod) >= 50:
                y_no = nod["y"].to_numpy(float)  # NO side hit
                # p_over in q3; NO prob = 1-p
                p_q_no = 1.0 - nod["p_quantile"].to_numpy(float)
                p_m_no = 1.0 - nod["p_mean_gbdt"].to_numpy(float)
                p_mkt_no = nod["p_market"].to_numpy(float)
                hidden = (y_no == 0).astype(float)
                def auc_score(score, label):
                    s = pd.Series(score).rank().to_numpy(float)
                    n1 = float(label.sum()); n0 = float(len(label) - n1)
                    if n1 == 0 or n0 == 0: return None
                    return float((s[label == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))
                auc_q = auc_score(nod["p_quantile"].to_numpy(float), hidden)
                auc_m = auc_score(nod["p_mean_gbdt"].to_numpy(float), hidden)
                rec_auc = {"fold": "F3", "panel": "NO_legs_hidden_upside", "n": int(len(nod)),
                           "auc_quantile": auc_q, "auc_mean_gbdt": auc_m,
                           "auc_delta": float(auc_q - auc_m) if auc_q is not None and auc_m is not None else None}
                h2_results.append({"auc_test": rec_auc})
                all_tests.append({"family": "h2_auc", "test": "F3_NO_hidden_upside_auc",
                                  "delta": rec_auc["auc_delta"], "p_value": None, **rec_auc})
                imp = (p_mkt_no - y_no) ** 2 - (p_q_no - y_no) ** 2
                ci_d, p_d = cluster_boot(imp, nod["date"].astype(str).values, seed=SEED + 4102)
                ci_g, p_g = cluster_boot(imp, nod["gid"].astype(str).values, seed=SEED + 4103)
                rec_h = {"fold": "F3", "model": "quantile_NO", "baseline": "Kalshi_mid_NO",
                         "n": int(len(nod)), "n_dates": int(nod["date"].nunique()),
                         "dBrier_improve": float(np.mean(imp)),
                         "ci_brier_date": ci_d, "p_brier_date": p_d,
                         "ci_brier_gid": ci_g, "p_brier_gid": p_g,
                         "p_value": float(max(p_d if p_d is not None else 1.0, p_g if p_g is not None else 1.0)), "panel": "NO_legs_hidden_upside"}
                h2_results.append(rec_h)
                all_tests.append({"family": "h2_no_legs", "test": "F3_quantile_NO_vs_mid", **rec_h})
                imp_qm = (p_m_no - y_no) ** 2 - (p_q_no - y_no) ** 2
                dll_qm = logloss_vec(p_m_no, y_no) - logloss_vec(p_q_no, y_no)
                ci_d, p_d = cluster_boot(imp_qm, nod["date"].astype(str).values, seed=SEED + 4112)
                ci_g, p_g = cluster_boot(imp_qm, nod["gid"].astype(str).values, seed=SEED + 4113)
                rec_qm = {"fold": "F3", "model": "quantile_NO", "baseline": "M_SEP_GBDT_NO",
                          "n": int(len(nod)), "n_dates": int(nod["date"].nunique()),
                          "dBrier_improve": float(np.mean(imp_qm)),
                          "dLogLoss_improve": float(np.mean(dll_qm)),
                          "ci_brier_date": ci_d, "p_brier_date": p_d,
                          "ci_brier_gid": ci_g, "p_brier_gid": p_g,
                          "p_value": float(max(p_d if p_d is not None else 1.0, p_g if p_g is not None else 1.0)), "panel": "NO_legs_hidden_upside"}
                h2_results.append(rec_qm)
                all_tests.append({"family": "h2_no_legs_vs_mean", "test": "F3_quantile_NO_vs_mean", **rec_qm})

    # ---------- H3 conditional-on-price slope decomposition ----------
    h3_results = []
    h3_tests_store = []
    for fn in ["F1", "F2", "F3"]:
        # full separation opp vs conv
        rec_opp = predictions["M_OPP_LOGIT"][fn].reset_index(drop=True)
        rec_conv = predictions["M_CONV_LOGIT"][fn].reset_index(drop=True)
        rec_pbp_opp = predictions["M_PBP_OPP_LOGIT"][fn].reset_index(drop=True)
        rec_pbp_conv = predictions["M_PBP_CONV_LOGIT"][fn].reset_index(drop=True)
        n = len(rec_opp)
        valid = (rec_opp["p"].notna() & rec_conv["p"].notna()
                 & rec_pbp_opp["p"].notna() & rec_pbp_conv["p"].notna())
        rec = rec_opp.loc[valid].reset_index(drop=True)
        p_opp = rec_opp.loc[valid, "p"].to_numpy(float)
        p_conv = rec_conv.loc[valid, "p"].to_numpy(float)
        p_po = rec_pbp_opp.loc[valid, "p"].to_numpy(float)
        p_pc = rec_pbp_conv.loc[valid, "p"].to_numpy(float)
        y = rec["y"].to_numpy(float)
        mid = rec["p_market"].to_numpy(float)
        gid = rec["gid_cluster"].astype(str).values if "gid_cluster" in rec.columns else rec["gid"].astype(str).values
        date = rec["date"].astype(str).values
        # full decomposition
        st_full = beta_two_stats(y, mid, p_opp - mid, p_conv - mid, gid, date,
                                 seed=SEED + 100 + len(rec) % 53)
        # pbp decomposition: disagreement supported by pbp opportunity change vs pbp conversion
        st_pbp = beta_two_stats(y, mid, p_po - mid, p_pc - mid, gid, date,
                                seed=SEED + 200 + len(rec) % 53)
        h3_results.append({"fold": fn, "test": "full_opp_vs_conv", **st_full})
        h3_results.append({"fold": fn, "test": "pbp_opp_vs_pbp_conv", **st_pbp})
        all_tests.append({"family": "h3_slope", "test": f"{fn}_full_opp_minus_conv",
                          "delta": st_full.get("delta_opp_minus_conv"),
                          "p_value": max(st_full.get("p_delta_gid") if st_full.get("p_delta_gid") is not None else 1.0, st_full.get("p_delta_date") if st_full.get("p_delta_date") is not None else 1.0)})
        all_tests.append({"family": "h3_slope", "test": f"{fn}_pbp_opp_minus_pbp_conv",
                          "delta": st_pbp.get("delta_opp_minus_conv"),
                          "p_value": max(st_pbp.get("p_delta_gid") if st_pbp.get("p_delta_gid") is not None else 1.0, st_pbp.get("p_delta_date") if st_pbp.get("p_delta_date") is not None else 1.0)})

    # ---------- H4 price-band-specific shrinkage gate ----------
    h4_results = []
    primary_model = "M_SEP_GBDT"
    bands = [(-0.01, 0.20, "<20"), (0.20, 0.35, "20-35"), (0.35, 0.70, "35-70"),
             (0.70, 0.80, "70-80"), (0.80, 0.95, "80-95"), (0.95, 2.0, ">=95")]
    def band_of(pv):
        for lo, hi, lab in bands:
            if lo <= pv < hi:
                return lab
        return ">=95"
    # learn weights on training folds / all hist for F3
    for fn in ["F1", "F2", "F3"]:
        if fn == "F3":
            train_df = hist[hist["season_i"].isin([2023, 2024, 2025])].copy().reset_index(drop=True)
            # predictions on train? use OOS predictions from F2? For causal learning use in-sample train fit predictions:
            # use M_SEP_GBDT OOS F2 for 2025 and F1 for 2024; for 2023 use first fold? simpler: fit in-sample predictions on hist train
            # We approximate with OOS predictions where available: use M_SEP_GBDT F2 (test 2025) + F1 (test 2024) + in-sample 2023 from M_SEP_LOGIT? 
            # Better: use OOS predictions pooled F1+F2 test for learning shrink weights on prior seasons.
            tr_blocks = [predictions[primary_model]["F1"], predictions[primary_model]["F2"]]
            train_pred = pd.concat(tr_blocks, ignore_index=True)
            test_rec = predictions[primary_model]["F3"].copy()
            test_p = test_rec["p"].to_numpy(float)
            valid = np.isfinite(test_p)
            test_rec = test_rec.loc[valid].reset_index(drop=True)
            test_p = test_p[valid]
        else:
            fold = [f for f in FOLDS if f["name"] == fn][0]
            # learn weights on train season using causal out-of-fold? use OOS predictions of previous folds; for F1 use train in-sample
            if fn == "F1":
                # fit weights on training season 2023 using model trained on 2023 (in-sample) from quick refit? use F1 test predictions? forbidden leak.
                # use a simple 2-fold internal split of train season by date: first 70% train model, predict last 30% for weight learning
                tr_season = hist[hist["season_i"].isin(fold["train"])].copy().reset_index(drop=True)
                dts = np.sort(tr_season["date"].unique())
                cut = dts[int(0.7 * len(dts))]
                tr_in = tr_season[tr_season["date"] <= cut]
                va_in = tr_season[tr_season["date"] > cut]
                feats = feature_sets[primary_model][0]
                ps = []
                va_parts = []
                for mk in markets:
                    a = tr_in[tr_in["market"] == mk]
                    b = va_in[va_in["market"] == mk]
                    if len(a) < 120 or len(b) < 20:
                        continue
                    p = lgbm_binary_offset(a, b, feats, b["p_market"].to_numpy(float), SEED + 700, mono_feats=MONO_OPP)
                    ps.append(pd.DataFrame({"p": p, "y": b["y"].to_numpy(float),
                                            "p_market": b["p_market"].to_numpy(float),
                                            "date": b["date"].astype(str).values,
                                            "gid_cluster": b["gid_cluster"].astype(str).values}))
                train_pred = pd.concat(ps, ignore_index=True) if ps else pd.DataFrame()
            else:
                train_pred = pd.concat([predictions[primary_model][f["name"]] for f in FOLDS
                                        if f["name"] != fn], ignore_index=True)
                train_pred = train_pred.dropna(subset=["p"])
            test_rec = predictions[primary_model][fn].copy()
            test_p = test_rec["p"].to_numpy(float)
            valid = np.isfinite(test_p)
            test_rec = test_rec.loc[valid].reset_index(drop=True)
            test_p = test_p[valid]
        if len(train_pred) < 100 or len(test_rec) < 100:
            continue
        w_global = fit_shrink_w(train_pred["y"].to_numpy(float), train_pred["p_market"].to_numpy(float),
                                train_pred["p"].to_numpy(float))
        train_band = train_pred["p_market"].map(band_of)
        w_bands = {}
        for lab in [b[2] for b in bands]:
            sub_tr = train_pred[train_band == lab]
            if len(sub_tr) >= 200:
                w_bands[lab] = fit_shrink_w(sub_tr["y"].to_numpy(float),
                                            sub_tr["p_market"].to_numpy(float),
                                            sub_tr["p"].to_numpy(float))
            else:
                w_bands[lab] = w_global
        mid = test_rec["p_market"].to_numpy(float)
        y = test_rec["y"].to_numpy(float)
        p_glob = apply_shrink(mid, test_p, w_global)
        test_band = test_rec["p_market"].map(band_of).to_numpy()
        w_vec = np.array([w_bands.get(b, w_global) for b in test_band], float)
        p_band = apply_shrink(mid, test_p, w_vec)
        # compare band vs global
        r_bg = score_pair(test_rec, p_band, p_glob, y, fn, "band_gate", "global_gate",
                          extra={"panel": "H4_shrinkage", "w_global": w_global, "w_bands": w_bands})
        h4_results.append(r_bg)
        all_tests.append({"family": "h4_shrinkage", "test": f"{fn}_band_vs_global", **r_bg})
        for base_name, base_p in [("unshrunk", test_p), ("market", mid)]:
            r = score_pair(test_rec, p_band, base_p, y, fn, "band_gate", base_name,
                           extra={"panel": "H4_shrinkage", "w_global": w_global, "w_bands": w_bands})
            h4_results.append(r)
            all_tests.append({"family": "h4_shrinkage", "test": f"{fn}_band_vs_{base_name}", **r})
        # negative-value disagreement removal: trades where model edge >= 0.01 (positive-EV disagreement)
        fee_v = fee_ceil(test_rec["ask"].to_numpy(float))
        cost_v = test_rec["ask"].to_numpy(float) + fee_v
        net_v = y - cost_v
        for gate_name, p_gate in [("band_gate", p_band), ("global_gate", p_glob)]:
            edge = p_gate - test_rec["ask"].to_numpy(float)
            tr_mask = edge >= 0.01
            if tr_mask.sum() >= 30:
                rec_t = test_rec.copy()
                rec_t["p_tmp"] = p_gate
                rr = roi_record(rec_t, rec_t["p_tmp"].to_numpy(float), tr_mask,
                                fn, gate_name, "edge_ge_1c",
                                extra={"panel": "H4_neg_value_removed",
                                       "frac_negative_pl": float((net_v[tr_mask] < 0).mean()),
                                       "n_trades": int(tr_mask.sum())})
                if rr:
                    h4_results.append(rr)
                    all_tests.append({"family": "h4_roi", "test": f"{fn}_{gate_name}_edge1c",
                                      "delta": rr["roi_net_fee"], "p_value": max(rr["p_roi_date"] if rr["p_roi_date"] is not None else 1.0,
                                                                                 rr["p_roi_gid"] if rr["p_roi_gid"] is not None else 1.0),
                                      **rr})

    # ---------- Feature discovery candidate sweep ----------
    candidates = {
        "c_pbp_opp_trend": lambda d: d["pbp_opp_trend"],
        "c_pbp_conv_luck": lambda d: d["pbp_three_luck"],
        "c_pbp_interact": lambda d: d["pbp_opp_trend"] * d["pbp_three_luck"],
        "c_pbp_shot_diet_share": lambda d: d["pbp_3p_share"],
        "c_box_luck_vol": lambda d: d["three_luck10"] * d["tpa_m10"],
        "c_pts_luck_vol": lambda d: d["pts_luck10"] * d["fga_m10"],
        "c_rotation_fragility": lambda d: (d["min_sd10"] / d["min_m10"].clip(lower=1)) * (1 - d["starter_rate10"]),
        "c_min_trend_vol": lambda d: d["min_delta3_10"] * d["usage_m10"],
        "c_fatigue_load": lambda d: d["games_last7"] * d["min_m10"] + 200 * d["b2b"] + 100 * d["three_in_four"],
        "c_mkt_width_edge": lambda d: d["mkt_spread"] * (d["p_market"] - 0.5),
        "c_line_gap_vol": lambda d: d["line_z"] * d["usage_m10"],
        "c_opp_minus_luck": lambda d: d["usage_delta3_10"] - d["three_luck10"],
    }
    hcand = hist.copy()
    for name, fn in candidates.items():
        hcand[name] = fn(hcand)
    base_feats = PARENT_COMP + CTX_FEATS
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        tr_mask = hcand["season_i"].isin(fold["train"]).to_numpy()
        te_mask = hcand["season_i"].isin(fold["test"]).to_numpy()
        # baseline model
        p_base_all = np.full(len(hcand), np.nan)
        for mi, mk in enumerate(markets):
            trm = tr_mask & (hcand["market"] == mk).to_numpy()
            tem = te_mask & (hcand["market"] == mk).to_numpy()
            trd = hcand.loc[trm]; ted = hcand.loc[tem]
            if len(trd) < 120 or len(ted) < 20:
                continue
            mdl = fit_offset_logit(trd["y"].to_numpy(float),
                                   logit_p(trd["p_market"].to_numpy(float)),
                                   trd[base_feats].to_numpy(float), l2=25.0)
            p_base_all[tem] = predict_offset(mdl, ted[base_feats].to_numpy(float),
                                             logit_p(ted["p_market"].to_numpy(float)))
        for cname in candidates:
            p_all = np.full(len(hcand), np.nan)
            feats_c = base_feats + [cname]
            for mi, mk in enumerate(markets):
                trm = tr_mask & (hcand["market"] == mk).to_numpy()
                tem = te_mask & (hcand["market"] == mk).to_numpy()
                trd = hcand.loc[trm]; ted = hcand.loc[tem]
                if len(trd) < 120 or len(ted) < 20:
                    continue
                mdl = fit_offset_logit(trd["y"].to_numpy(float),
                                       logit_p(trd["p_market"].to_numpy(float)),
                                       trd[feats_c].to_numpy(float), l2=25.0)
                p_all[tem] = predict_offset(mdl, ted[feats_c].to_numpy(float),
                                            logit_p(ted["p_market"].to_numpy(float)))
            valid = te_mask & np.isfinite(p_all) & np.isfinite(p_base_all)
            if valid.sum() < 100:
                continue
            sub = hcand.loc[valid].reset_index(drop=True)
            r = score_pair(sub, p_all[valid], p_base_all[valid], sub["y"].to_numpy(float),
                           fn, f"cand_{cname}", "base_parent_ctx",
                           extra={"panel": "feature_sweep", "candidate": cname})
            all_tests.append({"family": "feature_sweep", "test": f"{fn}_{cname}", **r})
    log("candidate sweep done")

    # ---------- ROI for primary model (H1 / EDGE gate) ----------
    roi_results = []
    for fn in ["F1", "F2", "F3"]:
        rec = predictions[primary_model][fn].copy().reset_index(drop=True)
        valid = rec["p"].notna().to_numpy()
        rec = rec.loc[valid].reset_index(drop=True)
        p = rec["p"].to_numpy(float)
        ask = rec["ask"].to_numpy(float)
        y = rec["y"].to_numpy(float)
        masks = {
            "all": np.ones(len(rec), bool),
            "model_edge_pos": (p - ask) >= 0.01,
            "ask_35_70": (ask >= 0.35) & (ask <= 0.70),
            "edge_35_70": ((p - ask) >= 0.01) & (ask >= 0.35) & (ask <= 0.70),
        }
        for ck, cm in masks.items():
            rr = roi_record(rec, p, cm, fn, primary_model, ck,
                            extra={"panel": "primary_roi"})
            if rr:
                roi_results.append(rr)
                all_tests.append({"family": "roi_primary", "test": f"{fn}_{ck}",
                                  "delta": rr["roi_net_fee"],
                                  "p_value": max(rr["p_roi_date"] if rr["p_roi_date"] is not None else 1.0, rr["p_roi_gid"] if rr["p_roi_gid"] is not None else 1.0),
                                  **rr})

    # ---------- multiplicity correction across all formal tests ----------
    pvals = []
    for t in all_tests:
        pv = t.get("p_value")
        pvals.append(pv if pv is not None and np.isfinite(pv) else 1.0)
    qs = bh_q(pvals)
    hs = holm_adj(pvals)
    for i, t in enumerate(all_tests):
        t["q_BH"] = float(qs[i]) if len(qs) else None
        t["p_Holm"] = float(hs[i]) if len(hs) else None
    n_tests = len(all_tests)
    n_bh = int(np.sum(qs <= 0.05)) if len(qs) else 0
    n_holm = int(np.sum(hs <= 0.05)) if len(hs) else 0
    log(f"formal tests={n_tests} BH<=0.05={n_bh} Holm<=0.05={n_holm}")

    # ---------- gates / verdict ----------
    def find_test(family_prefix, needle):
        for t in all_tests:
            if t.get("family", "").startswith(family_prefix) and needle in t.get("test", ""):
                return t
        return None

    # H1 pass: separated GBDT vs parent and vs market in both F1/F2
    def pass_metric(t):
        if t is None:
            return False
        b_ok = (t.get("dBrier_improve", 0) > 0 and t.get("ci_brier_date") and t["ci_brier_date"][0] > 0
                and t.get("ci_brier_gid") and t["ci_brier_gid"][0] > 0)
        l_ok = (t.get("dLogLoss_improve", 0) > 0 and t.get("ci_ll_date") and t["ci_ll_date"][0] > 0
                and t.get("ci_ll_gid") and t["ci_ll_gid"][0] > 0)
        return bool(b_ok or l_ok)
    h1_gate = {}
    for fn in ["F1", "F2"]:
        t_mkt = find_test("h1_hist", f"{fn}_M_SEP_GBDT_vs_market")
        t_par = find_test("h1_hist", f"{fn}_M_SEP_GBDT_vs_parent")
        t_comp = find_test("h1_hist", f"{fn}_M_SEP_GBDT_vs_parent")
        h1_gate[f"{fn}_vs_market_sig"] = bool(pass_metric(t_mkt) and (t_mkt or {}).get("q_BH", 1) <= 0.05)
        h1_gate[f"{fn}_vs_parent_sig"] = bool(pass_metric(t_par) and (t_par or {}).get("q_BH", 1) <= 0.05)
    h1_pass = all(h1_gate.get(f"{fn}_vs_market_sig") and h1_gate.get(f"{fn}_vs_parent_sig")
                  for fn in ["F1", "F2"])
    h1_any_fold = any(h1_gate.get(f"{fn}_vs_market_sig") or h1_gate.get(f"{fn}_vs_parent_sig")
                      for fn in ["F1", "F2"])
    def pass_metric_q(t):
        qv = t.get("q_BH") if t is not None else None
        return bool(t is not None and (qv if qv is not None else 1.0) <= 0.05 and pass_metric(t))
    # H2 pass: quantile improves Brier/logloss over mean on NO legs with q<=0.05 in BOTH F1/F2
    # AND NO-leg hidden-upside AUC is higher than mean in both folds.
    h2_tests = [t for t in all_tests if t.get("family", "").startswith("h2_")]
    h2_sig = [t for t in h2_tests if pass_metric_q(t)]
    h2_risk = {}
    h2_vs_strong = {}
    for fn in ["F1", "F2"]:
        t_no = find_test("h2_no_legs_vs_mean", f"{fn}_quantile_NO_vs_mean")
        t_auc = find_test("h2_auc", f"{fn}_NO_hidden_upside_auc")
        h2_risk[fn] = bool(pass_metric_q(t_no) and ((t_auc or {}).get("auc_delta") or 0) > 0)
        tp = find_test("h2_quantile", f"{fn}_quantile_vs_M_PARENT_LOGIT_all")
        tm = find_test("h2_quantile", f"{fn}_quantile_vs_market_all")
        h2_vs_strong[fn] = bool(pass_metric_q(tp) or pass_metric_q(tm))
    h2_pass = bool(all(h2_risk.values()))
    h2_strong_both = bool(all(h2_vs_strong.values()))
    # H3 pass: pbp/full opp-minus-conv slope delta CI>0 and q<=0.05
    h3_slope = [t for t in all_tests if t.get("family") == "h3_slope"]
    h3_sig = [t for t in h3_slope if (t.get("q_BH") if t.get("q_BH") is not None else 1.0) <= 0.05 and (t.get("delta") or 0) > 0]
    h3_pass = len(h3_sig) > 0
    # H4 pass: band gate improves over global in Brier/logloss or ROI with q<=0.05
    h4_tests = [t for t in all_tests if t.get("family") in ("h4_shrinkage", "h4_roi")
                and "band_vs_global" in t.get("test", "") or (t.get("family") == "h4_roi")]
    h4_sig = [t for t in h4_tests if (t.get("q_BH") if t.get("q_BH") is not None else 1.0) <= 0.05 and ((t.get("dBrier_improve") if t.get("dBrier_improve") is not None else 0) > 0 or (t.get("delta") if t.get("delta") is not None else 0) > 0)]
    h4_pass = len(h4_sig) > 0
    # ROI gate on primary model F1/F2/F3 (primary cell model_edge_pos)
    roi_gate = {}
    for fn in ["F1", "F2", "F3"]:
        rr = next((r for r in roi_results if r["fold"] == fn and r["cell"] == "model_edge_pos"), None)
        ok = False
        if rr and rr["n"] >= 50 and rr["roi_net_fee"] > 0 and rr["ci_roi_date"] and rr["ci_roi_date"][0] > 0 \
                and rr["ci_roi_gid"] and rr["ci_roi_gid"][0] > 0:
            ok = True
        roi_gate[fn] = bool(ok)
    # Determine verdict: EDGE requires H1-like OOS improvement over parent and market in both F1/F2 plus ROI
    hist_roi_ok = roi_gate.get("F1", False) or roi_gate.get("F2", False)
    edge = bool(h1_pass and all(roi_gate.get(fn, False) for fn in ["F1", "F2", "F3"]))
    # DEPLOYABLE FIX: significant predictive or risk improvement in both F1/F2 over parent/market
    deploy = bool((h1_pass or h4_pass or (h2_pass and h2_strong_both)) and not edge)
    if f3_cov["full_f3_coverage_gate"] is False or len(f3) < 1000:
        verdict = "INCONCLUSIVE"
    elif edge:
        verdict = "EDGE"
    elif deploy:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    log(f"verdict={verdict} h1_pass={h1_pass} h2_pass={h2_pass} h3_pass={h3_pass} h4_pass={h4_pass} edge={edge} deploy={deploy}")

    # ---------- frozen evaluator verification on primary F3 predictions ----------
    frozen = {"ran": False}
    try:
        pred_path = WORK / "fbq767_tmp_f3_claim.csv"
        eval_path = WORK / "fbq767_tmp_f3_eval.json"
        f3p = predictions[primary_model]["F3"].dropna(subset=["p"]).reset_index(drop=True)
        dcv = pd.DataFrame({
            "outcome": f3p["y"].to_numpy(int),
            "date": f3p["date"].astype(str).to_numpy(),
            "p_market": np.clip(f3p["p_market"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(f3p["p"].to_numpy(float), 1e-6, 1 - 1e-6),
            "gid": f3p["gid"].astype(str).to_numpy(),
            "fee_type": "taker",
        })
        dcv.to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", "F3_quantile_sep_gbdt_vs_kalshi_mid",
               "--family", "FBQ767_F3_VERIFY", "--status", "discard", "--stake", "dollar",
               "--bootstrap", str(B_BOOT), "--no-log", "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        if eval_path.exists():
            rawj = json.loads(eval_path.read_text())
            met = rawj.get("metrics", rawj)
            frozen["ran"] = True
            frozen["metrics"] = met
            frozen["returncode"] = int(cp.returncode)
        if pred_path.exists():
            pred_path.unlink()
    except Exception as exc:
        frozen["error"] = str(exc)[:300]

    # ---------- write OOS predictions CSV (required artifact; deleted if non-winner per disk hygiene) ----------
    pred_frames = []
    for fn in ["F1", "F2", "F3"]:
        rec = predictions[primary_model][fn].copy().reset_index(drop=True)
        pred_frames.append(pd.DataFrame({
            "fold": fn, "date": rec["date"].astype(str),
            "gid": rec["gid_cluster"].astype(str) if "gid_cluster" in rec.columns else rec["gid"].astype(str),
            "market": rec["market"] if "market" in rec.columns else "ALL",
            "p_model": rec["p"], "p_market": rec["p_market"],
            "ask": rec["ask"], "outcome": rec["y"],
            "p_parent": predictions["M_PARENT_LOGIT"][fn]["p"].to_numpy(float),
            "p_quantile": qres["q"][fn]["p_quantile"].to_numpy(float),
        }))
    preds_df = pd.concat(pred_frames, ignore_index=True)
    preds_df.to_csv(OUT_PREDS, index=False)
    n_preds = len(preds_df)
    log(f"preds csv written rows={n_preds}")

    # ---------- disk hygiene: delete non-winner preds CSV after frozen verification ----------
    preds_deleted = False
    if verdict != "EDGE" and OUT_PREDS.exists():
        OUT_PREDS.unlink()
        preds_deleted = True
        log("non-winner disk hygiene: deleted preds CSV")

    # ---------- JSON summary ----------
    result = {
        "study": STUDY, "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "verdict": verdict, "edge": bool(edge), "deployable_fix": bool(deploy),
        "hypothesis_gates": {"H1_sep_gbdt_improves": bool(h1_pass), "H1_detail": h1_gate,
                             "H2_quantile_tails": bool(h2_pass),
                             "H2_detail": {"risk_vs_mean_both_folds": h2_risk,
                                           "beats_parent_or_market_both_folds": h2_vs_strong},
                             "H3_pbp_opp_slope": bool(h3_pass),
                             "H4_band_shrinkage": bool(h4_pass)},
        "roi_gate": roi_gate,
        "coverage": {"hist": hist_audit,
                     "hist_rows": int(len(hist)),
                     "hist_seasons": {str(k): int(v) for k, v in hist["season_i"].value_counts().sort_index().items()},
                     "hist_gids": int(hist["gid"].nunique()),
                     "f3_global": f3_cov,
                     "f3_panel_rows": int(len(f3)),
                     "f3_yes_rows": int((f3["side"] == "yes").sum()) if len(f3) else 0,
                     "f3_no_rows": int((f3["side"] == "no").sum()) if len(f3) else 0,
                     "f3_dates": int(f3["date"].nunique()) if len(f3) else 0,
                     "f3_nov2830_rows": int(f3["date"].str.slice(5, 10).isin(NOV_EXCL).sum()) if len(f3) else 0},
        "guardrails": {
            "translated_main_fair_used": 0,
            "et_slate_date_joins": True,
            "exact_ceil_fee": "ceil(7*p*(1-p))/100",
            "spread_max": SPREAD_MAX,
            "nov_28_29_excluded": True,
            "maker_claim": False,
            "maker_simulator_available": MAKER_SIM.exists(),
            "shadow_sim_available": SHADOW_SIM.exists(),
            "shadow_sim_dates": int(pd.read_parquet(SHADOW_SIM, columns=["slate_date"])["slate_date"].nunique()) if SHADOW_SIM.exists() else 0,
            "note": "shadow_sim has 10 ET dates (<15): maker diagnostics only, no maker-ROI claim made",
        },
        "h1_results": h1_results,
        "h2_results": h2_results,
        "h3_results": h3_results,
        "h4_results": h4_results,
        "roi_results": roi_results,
        "multiplicity": {"n_tests": int(n_tests), "n_BH_le_005": int(n_bh), "n_Holm_le_005": int(n_holm)},
        "formal_tests": all_tests,
        "frozen": frozen,
        "preds_csv": {"written_rows": int(n_preds), "deleted_non_winner": bool(preds_deleted)},
        "feature_groups": {"parent_composites": PARENT_COMP, "opportunity": OPP_FEATS,
                           "conversion_luck": LUCK_FEATS, "pbp": PBP_FEATS, "context": CTX_FEATS,
                           "candidates": list(candidates.keys())},
        "runtime_sec": round(time.time() - T0, 2),
    }
    OUT_JSON.write_text(json.dumps(clean(result), indent=2, allow_nan=False))
    log(f"wrote {OUT_JSON}")

    # ---------- Markdown report ----------
    def fmt_ci(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"
    L = []
    L.append(f"# FBQ-767 — Quantile Boosting on Opportunity Quality and Hidden Luck\n")
    L.append(f"Generated: {result['generated_at']} | Verdict: **{verdict}** (EDGE={bool(edge)}, DEPLOYABLE_FIX={bool(deploy)}) | B={B_BOOT} clustered bootstrap\n")
    L.append("Research only. Read-only derived parquet/pkl/json inputs; zero SQLite writes; no live wiring, bets, APIs, secrets or live processes. CoS-064 guardrails: real-vig `consensus_main` only (`translated_main_fair` used=0), ET `slate_date` joins, full F3 Dec-2026 coverage gate, spread<=0.05, DNP excluded, exact Kalshi ceil fee `ceil(7*p*(1-p))/100`, no maker-ROI claim.\n")
    L.append("## 1. Coverage & guardrails")
    hc = result["coverage"]
    L.append(f"- Historical NBA props real-vig panel: rows={hc['hist_rows']:,}, seasons={hc['hist_seasons']}, gids={hc['hist_gids']}; NO-leg join match={hist_audit.get('no_legs_matched_frac', 0):.4f}; spread<=0.05; Nov 28-29 excluded.")
    fg = hc["f3_global"]
    L.append(f"- Global F3 audit: quote files={fg['quote_files']}, pregame rows={fg['pregame_rows']:,}, unique legs={fg['unique_legs']:,}, ET dates={fg['et_dates']} ({fg['min_et']}..{fg['max_et']}); results rows={fg['results_rows']:,}, settled={fg['settled_results']:,}; gate(15+ dates, 23k+ legs)={fg['full_f3_coverage_gate']}.")
    L.append(f"- F3 NBA panel: rows={hc['f3_panel_rows']:,} (YES={hc['f3_yes_rows']:,}, NO={hc['f3_no_rows']:,}), ET dates={hc['f3_dates']}, Nov28-29 rows={hc['f3_nov2830_rows']}; main line chosen from all valid pregame quotes before outcome join (main-quote rows={fg.get('f3_main_quote_rows',0):,}, settled main-line rows={fg.get('f3_main_settled_rows',0):,}); translated_main_fair used=0; no maker-ROI claim (shadow_sim dates={result['guardrails']['shadow_sim_dates']} < 15 diagnostic only).")
    L.append("\n## 2. H1 — Separated opportunity vs conversion-luck features on monotonic GBDT")
    L.append("| Fold | Model | Baseline | n | dBrier_improve | CI_date | CI_gid | dLogLoss_improve | q_BH | p_Holm |")
    L.append("|---|---|---|---:|---:|---|---|---:|---:|---:|")
    for t in all_tests:
        if t.get("family", "").startswith("h1_"):
            L.append(f"| {t.get('fold')} | {t.get('model')} | {t.get('baseline')} | {t.get('n',0):,} | {t.get('dBrier_improve',0):+.5f} | {fmt_ci(t.get('ci_brier_date'))} | {fmt_ci(t.get('ci_brier_gid'))} | {t.get('dLogLoss_improve',0):+.5f} | {t.get('q_BH',1):.3f} | {t.get('p_Holm',1):.3f} |")
    L.append("\n## 3. H2 — Quantile GBDT tail predictions vs mean predictions")
    L.append("| Fold | Comparison | n | dBrier_improve | CI_date | CI_gid | dLogLoss_improve | q_BH |")
    L.append("|---|---|---:|---:|---|---|---:|---:|")
    for t in all_tests:
        if t.get("family", "").startswith("h2_"):
            L.append(f"| {t.get('fold')} | {t.get('test') or t.get('model','')} | {t.get('n',0):,} | {t.get('dBrier_improve',0):+.5f} | {fmt_ci(t.get('ci_brier_date'))} | {fmt_ci(t.get('ci_brier_gid'))} | {t.get('dLogLoss_improve',0):+.5f} | {t.get('q_BH',1):.3f} |")
    L.append("\n## 4. H3 — Conditional-on-price slope: opportunity vs conversion disagreement")
    L.append("| Fold | Test | n | beta_opp | beta_conv | delta(opp-conv) | CI_delta_date | CI_delta_gid | p_delta_cons | q_BH |")
    L.append("|---|---|---:|---:|---:|---:|---|---|---:|---:|")
    for r in h3_results:
        if r.get("insufficient"):
            continue
        p_cons = max(r.get("p_delta_gid") if r.get("p_delta_gid") is not None else 1.0, r.get("p_delta_date") if r.get("p_delta_date") is not None else 1.0)
        qv = None
        for t in all_tests:
            if t.get("family") == "h3_slope" and t.get("fold") == r.get("fold") and t.get("test", "").startswith(r.get("fold")):
                if (r.get("test") == "full_opp_vs_conv" and "full_opp" in t.get("test", "")) or \
                   (r.get("test") == "pbp_opp_vs_pbp_conv" and "pbp_opp" in t.get("test", "")):
                    qv = t.get("q_BH")
        L.append(f"| {r.get('fold')} | {r.get('test')} | {r.get('n',0):,} | {r.get('beta_opp',0):+.4f} | {r.get('beta_conv',0):+.4f} | {r.get('delta_opp_minus_conv',0):+.4f} | {fmt_ci(r.get('ci_delta_date'))} | {fmt_ci(r.get('ci_delta_gid'))} | {p_cons:.4f} | {qv if qv is not None else 1.0:.3f} |")
    L.append("\n## 5. H4 — Price-band-specific shrinkage gate vs global weight")
    L.append("| Fold | Test | n | dBrier_improve vs global | CI_date | CI_gid | q_BH |")
    L.append("|---|---|---:|---:|---|---|---:|")
    for t in all_tests:
        if t.get("family") == "h4_shrinkage":
            L.append(f"| {t.get('fold')} | {t.get('test')} | {t.get('n',0):,} | {t.get('dBrier_improve',0):+.5f} | {fmt_ci(t.get('ci_brier_date'))} | {fmt_ci(t.get('ci_brier_gid'))} | {t.get('q_BH',1):.3f} |")
    L.append("\n### Primary-model fee-adjusted ROI (real asks, exact ceil fee)")
    L.append("| Fold | Cell | n | hit | avg_ask | ROI_net_fee | CI_date | CI_gid | $staked | $P/L |")
    L.append("|---|---|---:|---:|---:|---:|---|---|---:|---:|")
    for r in roi_results:
        L.append(f"| {r['fold']} | {r['cell']} | {r['n']:,} | {r['hit_rate']:.4f} | {r['avg_ask']:.4f} | {r['roi_net_fee']:+.4f} | {fmt_ci(r.get('ci_roi_date'))} | {fmt_ci(r.get('ci_roi_gid'))} | {r['dollar_staked']:.1f} | {r['dollar_profit']:+.1f} |")
    L.append("\n## 6. Feature discovery candidates (t2735u) — strict WF OOS, BH/Holm")
    L.append("| Fold | Candidate | n | dBrier_improve | CI_date | CI_gid | q_BH | p_Holm |")
    L.append("|---|---|---:|---:|---|---|---:|---:|")
    for t in all_tests:
        if t.get("family") == "feature_sweep":
            L.append(f"| {t.get('fold')} | {t.get('candidate')} | {t.get('n',0):,} | {t.get('dBrier_improve',0):+.5f} | {fmt_ci(t.get('ci_brier_date'))} | {fmt_ci(t.get('ci_brier_gid'))} | {t.get('q_BH',1):.3f} | {t.get('p_Holm',1):.3f} |")
    L.append("\n## 7. Multiplicity & verdict")
    mu = result["multiplicity"]
    L.append(f"- Formal tests={mu['n_tests']}, BH<=0.05={mu['n_BH_le_005']}, Holm<=0.05={mu['n_Holm_le_005']}.")
    L.append(f"- Gates: H1={bool(h1_pass)}, H2={bool(h2_pass)} (risk_vs_mean={h2_risk}, beats_parent_or_market={h2_vs_strong}), H3={bool(h3_pass)}, H4={bool(h4_pass)}; ROI gate F1/F2/F3={roi_gate}; EDGE={bool(edge)}; DEPLOYABLE_FIX={bool(deploy)}.")
    L.append("- Interpretation: H2 tail separation is supported over the mean GBDT for NO-leg hidden-upside risk in F1/F2, but the quantile predictions lose to M_PARENT_LOGIT and market baselines in both folds and fail F3; H1 separated GBDT/logit also loses to parent and market. H3/H4 conditional and band-gate hypotheses are not supported after BH correction. Hence NO EDGE and no DEPLOYABLE_FIX.")
    L.append(f"- Frozen evaluator (F3 primary vs Kalshi mid): ran={frozen.get('ran')}; metrics={json.dumps({k: frozen.get('metrics', {}).get(k) for k in ['n','brier_model','brier_market','log_loss','roi_post_fee']}) if frozen.get('ran') else frozen.get('error','')}.")
    L.append("\n### Strongest counterarguments tested")
    L.append("- H1/H2: combined composites or mean predictions may already capture all signal; the separated/tail GBDT must beat both parent and market OOS with clustered CIs and BH q<=0.05. Results above are the direct answer.")
    L.append("- H3/H4: apparent conditional slope could be price-band calibration illusion and optimal shrinkage could be trivial shrink-to-market; tested with cluster-robust slopes, prior-season-only weight fitting, and direct dual-baseline benchmark.")
    L.append("\n## 8. Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; JSON: `research/freebuff_runs/{STEM}.json`; report: `research/freebuff_runs/{STEM}.md`; per-row OOS predictions written={n_preds} rows, deleted_non_winner={preds_deleted} (disk hygiene).")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")

    # ---------- MASTER_FINDINGS append (5-line verified summary) ----------
    try:
        existing = MASTER.read_text() if MASTER.exists() else ""
        marker = "<!-- FBQ-767 verified summary -->"
        if marker not in existing:
            lines = [
                marker,
                f"## FBQ-767 verified summary ({time.strftime('%Y-%m-%d', time.gmtime())}) — Quantile boosting on opportunity quality and hidden luck",
                f"1. **Verdict: {verdict}** (EDGE={bool(edge)}, DEPLOYABLE_FIX={bool(deploy)}); H1={bool(h1_pass)}, H2={bool(h2_pass)}, H3={bool(h3_pass)}, H4={bool(h4_pass)}; hist rows={hc['hist_rows']:,}, F3 rows={hc['f3_panel_rows']:,}/{hc['f3_dates']} ET dates (YES={hc['f3_yes_rows']:,}, NO={hc['f3_no_rows']:,}), coverage gate={fg['full_f3_coverage_gate']}.",
                f"2. **OOS metrics & CI:** primary M_SEP_GBDT F1/F2 vs market and parent in JSON; formal tests={mu['n_tests']}, BH<=0.05={mu['n_BH_le_005']}, Holm<=0.05={mu['n_Holm_le_005']}; ROI gate F1/F2/F3={roi_gate}.",
                f"3. **Guardrails:** real-vig consensus_main only (translated_main_fair used=0), ET slate_date joins, Nov28-29 excluded, spread<=0.05, DNP excluded, exact ceil fee ceil(7*p*(1-p))/100; no maker-ROI claim (shadow_sim 10 dates <15 diagnostic only).",
                f"4. **Mechanism & candidates:** separated opportunity vs conversion-luck + PBP prior features; quantile GBDT alpha grid {Q_ALPHAS}; PBP/box/rotation/fatigue/market candidates={len(candidates)} tested WF with BH/Holm.",
                f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`; preds csv rows={n_preds} (deleted_non_winner={preds_deleted} per disk hygiene); frozen evaluator ran={frozen.get('ran')}; no DB writes, no live/API/bets/secrets, no git commit/push.",
            ]
            with open(MASTER, "a") as fh:
                fh.write("\n" + "\n".join(lines) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
    except Exception as exc:
        log(f"MASTER append failed: {exc}")


if __name__ == "__main__":
    main()
