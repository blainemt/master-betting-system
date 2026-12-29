#!/usr/bin/env python3
"""FBQ-534: Calibration Breakthrough: Venn-Abers + Heteroscedastic Student-t
Scale-Head Focused on the 35-65c Hidden Lock Band.

Research only. Read-only derived parquet/csv/json inputs; data/odds_hist.db is
opened read-only URI ?mode=ro for audit only. Zero live wiring, no bets/APIs,
no secrets, no git push. All outputs stay inside research/freebuff_runs/.

Models compared strictly against B1_market_close (real-vig devigged closing
market probability / real Kalshi ask, never translated_main_fair):
  - B1_market_close : devigged closing probability (baseline)
  - VA_B1           : Venn-Abers calibrated raw market logit
  - VA_M0           : logistic residual model (market logit + causal features)
                      calibrated by inductive Venn-Abers
  - ST_SCALE        : heteroscedastic Student-t scale-head link model
  - VA_ST_BLEND     : 0.5*VA_M0 + 0.5*ST_SCALE

Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test
2025-26 (zero gid overlap). F3: full 15+ ET slate_date Dec-2026 real Kalshi
asks from quote_time_log + results.jsonl with ET date conversion; ask in
35-65c band, spread <= 0.05, exact ceil taker fees, DNP excluded. Maker
simulation uses maker_fill_simulator.py against fbq404_work/shadow_sim.parquet
(diagnostic only, 10 ET dates < 15-date F3 gate).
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
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln, stdtr
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import KFold
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq534_ml_hidden_lock_35_65c_venn_abers_student_t_calibrator"
SCRIPT = Path(__file__).resolve()
REPORT = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq534_work"

SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
ODDS_DB = ROOT / "data/odds_hist.db"
FS_LEGS = HERE / "fs_parlay_legs.parquet"

ET = ZoneInfo("America/New_York")
SEED = 5342026
B = 2000
SPREAD_MAX = 0.05
TAKER_RATE = 0.07
MIN_ET_DATES = 15
NOV_EXCL = {"2026-11-28", "2026-11-29"}
BAND_LO, BAND_HI = 0.35, 0.65
SPORTS = ["NCAAB", "NBA", "NFL", "NHL"]
MODELS = ["VA_B1", "VA_M0", "ST_SCALE", "VA_ST_BLEND"]

LOG_LINES = []
T0 = time.time()


def log(msg):
    line = f"[FBQ-534 {time.time() - T0:7.1f}s] {msg}"
    LOG_LINES.append(line)
    print(line, flush=True)


def fmt(x, nd=6):
    try:
        if x is None:
            return None
        if isinstance(x, (bool, np.bool_)):
            return bool(x)
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return x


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
        v = float(o)
        return round(v, 8) if np.isfinite(v) else None
    if o is pd.NA:
        return None
    return o


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ms = load_mod("maker_sim_fbq534", MAKER_SIM)


# ---------------------------------------------------------------------------
# Numeric / fee / bootstrap / multiplicity helpers
# ---------------------------------------------------------------------------
def clip_p(p, eps=1e-3):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -35.0, 35.0)))


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def taker_fee(price, rate=TAKER_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def american_to_imp(am):
    a = pd.to_numeric(am, errors="coerce").to_numpy(float)
    out = np.full(len(a), np.nan)
    m = a > 0
    out[m] = 100.0 / (a[m] + 100.0)
    m = a < 0
    out[m] = (-a[m]) / ((-a[m]) + 100.0)
    return out


def fair_two(a, b):
    ia = american_to_imp(a)
    ib = american_to_imp(b)
    s = ia + ib
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(np.isfinite(ia) & np.isfinite(ib) & (s > 0), ia / s, np.nan)
    return out


def _ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_two(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def cluster_boot_mean(values, clusters, B=B, seed=SEED):
    v = np.asarray(values, dtype=float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(v)
    v = v[ok]
    cl = cl[ok]
    if len(v) == 0:
        return dict(point=None, ci=[None, None], p_two=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(cl.astype(str))
    C = len(uniq)
    if C < 2:
        return dict(point=float(v.mean()), ci=[None, None], p_two=1.0,
                    n=int(len(v)), n_clusters=int(C))
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, int(4_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        draws[s:s + m] = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return dict(point=float(v.mean()), ci=_ci(draws), p_two=_p_two(draws),
                n=int(len(v)), n_clusters=int(C))


def cluster_boot_ratio(profit, cost, clusters, B=B, seed=SEED):
    p = np.asarray(profit, dtype=float)
    c = np.asarray(cost, dtype=float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(p) & np.isfinite(c) & (c > 0)
    p, c, cl = p[ok], c[ok], cl[ok]
    if len(p) == 0 or c.sum() <= 0:
        return dict(point=None, ci=[None, None], p_two=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(cl.astype(str))
    C = len(uniq)
    if C < 2:
        return dict(point=float(p.sum() / c.sum()), ci=[None, None], p_two=1.0,
                    n=int(len(p)), n_clusters=int(C))
    sp = np.bincount(codes, weights=p, minlength=C)
    sc = np.bincount(codes, weights=c, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, int(4_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            draws[s:s + m] = np.where(cb > 0, pb / cb, np.nan)
    return dict(point=float(p.sum() / c.sum()), ci=_ci(draws), p_two=_p_two(draws),
                n=int(len(p)), n_clusters=int(C))


TESTS = []


def add_test(part, family, arm, cluster, metric, point, ci, p_two, n, extra=None):
    rec = dict(extra or {})
    rec.update(dict(
        id=f"{part}|{family}|{arm}|{cluster}|{metric}",
        part=part, family=family, arm=arm, cluster=cluster, metric=metric,
        n=int(n) if n is not None else 0, point=fmt(point, 6),
        ci_low=fmt(ci[0], 6), ci_high=fmt(ci[1], 6),
        p_two=fmt(p_two, 8) if p_two is not None else None,
        bh_q=None, holm_p=None,
    ))
    TESTS.append(rec)
    return rec


def apply_multiplicity():
    if not TESTS:
        return
    p = np.array([float(t["p_two"]) if t.get("p_two") is not None else 1.0 for t in TESTS])
    bh = ms.bh_adjust(p)
    ho = ms.holm_adjust(p)
    for t, q, h in zip(TESTS, bh, ho):
        t["bh_q"] = fmt(q, 8)
        t["holm_p"] = fmt(h, 8)


# ---------------------------------------------------------------------------
# Calibrators: Venn-Abers (inductive) + heteroscedastic Student-t scale head
# ---------------------------------------------------------------------------
def _pava_fit(y):
    y = np.asarray(y, dtype=float)
    n = len(y)
    if n == 0:
        return y
    vals = np.empty(n)
    wts = np.empty(n)
    starts = np.empty(n, dtype=int)
    ends = np.empty(n, dtype=int)
    m = 0
    for i in range(n):
        vals[m] = y[i]
        wts[m] = 1.0
        starts[m] = i
        ends[m] = i
        m += 1
        while m > 1 and vals[m - 2] > vals[m - 1] + 1e-15:
            w = wts[m - 2] + wts[m - 1]
            vals[m - 2] = (vals[m - 2] * wts[m - 2] + vals[m - 1] * wts[m - 1]) / w
            wts[m - 2] = w
            ends[m - 2] = ends[m - 1]
            m -= 1
    out = np.empty(n)
    for k in range(m):
        out[starts[k]:ends[k] + 1] = vals[k]
    return out


def _va_point(cs, cy, s, ytest):
    pos = int(np.searchsorted(cs, s, side="left"))
    ys = np.concatenate([cy[:pos], [float(ytest)], cy[pos:]])
    fit = _pava_fit(ys)
    return float(fit[pos])


def venn_abers_predict(cal_scores, cal_y, test_scores, max_grid=96):
    """Inductive Venn-Abers calibration interval [p0,p1] via PAVA on a test
    score grid (<=96 quantile points) with linear interpolation. Returns
    dict(p_mid, p_lo, p_hi, coverage)."""
    cal_scores = np.asarray(cal_scores, dtype=float)
    cal_y = np.asarray(cal_y, dtype=float)
    ts = np.asarray(test_scores, dtype=float)
    ok = np.isfinite(cal_scores) & np.isfinite(cal_y)
    cal_scores, cal_y = cal_scores[ok], cal_y[ok]
    if len(cal_scores) < 20 or len(ts) == 0:
        p = clip_p(ts)
        return dict(p_mid=p, p_lo=p, p_hi=p, coverage=None)
    order = np.argsort(cal_scores, kind="mergesort")
    cs = cal_scores[order]
    cy = cal_y[order]
    if len(np.unique(ts)) <= max_grid:
        grid = np.unique(ts)
    else:
        grid = np.unique(np.quantile(ts, np.linspace(0.0, 1.0, max_grid)))
    p0 = np.empty(len(grid))
    p1 = np.empty(len(grid))
    for i, s in enumerate(grid):
        p0[i] = _va_point(cs, cy, s, 0.0)
        p1[i] = _va_point(cs, cy, s, 1.0)
    lo = np.interp(ts, grid, p0)
    hi = np.interp(ts, grid, p1)
    lo2 = np.minimum(lo, hi)
    hi2 = np.maximum(lo, hi)
    mid = np.clip(0.5 * (lo2 + hi2), 1e-4, 1.0 - 1e-4)
    return dict(p_mid=mid, p_lo=np.clip(lo2, 1e-4, 1 - 1e-4),
                p_hi=np.clip(hi2, 1e-4, 1 - 1e-4), coverage=None)


def _prep_X(train_df, test_df, feats):
    cols = ["logit_p_mkt"] + [c for c in feats if c != "logit_p_mkt"]
    Xtr = train_df[cols].replace([np.inf, -np.inf], np.nan).apply(pd.to_numeric, errors="coerce")
    Xte = test_df[cols].replace([np.inf, -np.inf], np.nan).apply(pd.to_numeric, errors="coerce")
    med = Xtr.median().fillna(0.0)
    Xtr = Xtr.fillna(med)
    Xte = Xte.fillna(med)
    sc = StandardScaler().fit(Xtr.to_numpy(float))
    return sc.transform(Xtr.to_numpy(float)), sc.transform(Xte.to_numpy(float)), cols


def fit_logit_base(train_df, test_df, feats, C=0.3):
    Xtr, Xte, _ = _prep_X(train_df, test_df, feats)
    ytr = (train_df["y"].to_numpy(float) > 0.5).astype(int)
    clf = LogisticRegression(C=C, max_iter=1000, solver="lbfgs")
    clf.fit(Xtr, ytr)
    return clf, Xtr, Xte


def fit_va_model(train_df, test_df, feats, C=0.3, seed=SEED):
    """Logistic residual model with inductive Venn-Abers calibration.
    Calibration scores are 3-fold out-of-fold train scores; test scores come
    from the full-train model."""
    Xtr, Xte, cols = _prep_X(train_df, test_df, feats)
    ytr = (train_df["y"].to_numpy(float) > 0.5).astype(int)
    kf = KFold(n_splits=3, shuffle=True, random_state=seed)
    oof = np.zeros(len(ytr))
    for tr_i, va_i in kf.split(Xtr):
        clf_i = LogisticRegression(C=C, max_iter=1000, solver="lbfgs")
        clf_i.fit(Xtr[tr_i], ytr[tr_i])
        oof[va_i] = clf_i.predict_proba(Xtr[va_i])[:, 1]
    clf = LogisticRegression(C=C, max_iter=1000, solver="lbfgs")
    clf.fit(Xtr, ytr)
    te_score = clf.predict_proba(Xte)[:, 1]
    va = venn_abers_predict(oof, ytr, te_score)
    return dict(p=va["p_mid"], p_lo=va["p_lo"], p_hi=va["p_hi"],
                test_score=te_score, feats=list(cols))


def _t_pdf(t, df):
    return np.exp(gammaln((df + 1.0) / 2.0) - gammaln(df / 2.0)
                  - 0.5 * np.log(df * np.pi)
                  - ((df + 1.0) / 2.0) * np.log1p(t * t / df))


def _fit_student_t_one_df(X, y, df, ridge=1e-2, maxiter=200, use_scale_head=True):
    n, k = X.shape
    X1 = np.hstack([np.ones((n, 1)), X])
    m = k + 1
    # theta = [b (m), g (m)]
    theta0 = np.zeros(2 * m)
    theta0[0] = 0.0
    theta0[m] = -1.5
    bounds = [(-25.0, 25.0)] * m + [(-4.0, 4.0)] * m
    if not use_scale_head:
        bounds = [(-25.0, 25.0)] * m + [(0.0, 0.0)] * m
        theta0[m] = -1.5

    def obj(theta):
        b = theta[:m]
        g = theta[m:]
        mu = X1 @ b
        logsig = np.clip(X1 @ g, -6.0, 4.0)
        sig = np.exp(logsig)
        t = mu / sig
        p = np.clip(stdtr(df, t), 1e-7, 1.0 - 1e-7)
        nll = -np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
        pen = 0.5 * ridge * (np.sum(b[1:] ** 2) + np.sum(g ** 2))
        dp = -(y / p - (1.0 - y) / (1.0 - p))
        dtd = _t_pdf(t, df)
        dmu = dp * dtd / sig / n
        dlog = dp * dtd * (-t) / n
        gb = X1.T @ dmu
        gg = X1.T @ dlog
        gb[1:] += ridge * b[1:]
        gg += ridge * g
        return float(nll + pen), np.concatenate([gb, gg])

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options=dict(maxiter=maxiter, ftol=1e-12, gtol=1e-8))
    return res.x, float(res.fun)


def fit_student_t_scale(train_df, test_df, feats, dfs=(4.0, 10.0, 25.0),
                        use_scale_head=True, ridge=1e-2, seed=SEED, max_rows=20000):
    cols = ["logit_p_mkt"] + [c for c in feats if c != "logit_p_mkt"]
    Xtr = train_df[cols].replace([np.inf, -np.inf], np.nan).apply(pd.to_numeric, errors="coerce")
    Xte = test_df[cols].replace([np.inf, -np.inf], np.nan).apply(pd.to_numeric, errors="coerce")
    med = Xtr.median().fillna(0.0)
    Xtr = Xtr.fillna(med)
    Xte = Xte.fillna(med)
    sc = StandardScaler().fit(Xtr.to_numpy(float))
    Xtr_np = sc.transform(Xtr.to_numpy(float))
    Xte_np = sc.transform(Xte.to_numpy(float))
    ytr = (train_df["y"].to_numpy(float) > 0.5).astype(float)
    if len(ytr) > max_rows:
        rng = np.random.default_rng(seed)
        idx = rng.choice(len(ytr), size=max_rows, replace=False)
        Xtr_np_f, ytr_f = Xtr_np[idx], ytr[idx]
    else:
        Xtr_np_f, ytr_f = Xtr_np, ytr
    best = None
    for df in dfs:
        theta, nll = _fit_student_t_one_df(Xtr_np_f, ytr_f, df, ridge=ridge, use_scale_head=use_scale_head)
        if best is None or nll < best[1]:
            best = (df, nll, theta)
    df, nll, theta = best
    m = Xtr_np.shape[1] + 1
    b = theta[:m]
    g = np.zeros(m) if not use_scale_head else theta[m:]
    Xte1 = np.hstack([np.ones((len(Xte_np), 1)), Xte_np])
    mu = Xte1 @ b
    logsig = np.clip(Xte1 @ g, -6.0, 4.0)
    p = np.clip(stdtr(df, mu / np.exp(logsig)), 1e-4, 1.0 - 1e-4)
    return dict(p=p, df=df, nll=nll, feats=list(cols))


def brier_ll(y, p):
    y = np.asarray(y, float)
    p = clip_p(p, 0.01)
    brier = (p - y) ** 2
    ll = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    return brier, ll


# ---------------------------------------------------------------------------
# Data audits + coverage gate
# ---------------------------------------------------------------------------
def audit_sqlite():
    out = {"path": "data/odds_hist.db", "mode": "read-only URI mode=ro"}
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        cur = con.cursor()
        tabs = [r[0] for r in cur.execute(
            "select name from sqlite_master where type='table'").fetchall()]
        counts = {}
        for t in tabs:
            try:
                counts[t] = int(cur.execute(f'select count(*) from "{t}"').fetchone()[0])
            except Exception:
                counts[t] = None
        out["tables"] = tabs
        out["row_counts"] = counts
        out["audit_note"] = "opened read-only for audit only; zero writes."
        con.close()
    except Exception as e:
        out["error"] = str(e)
    return out


def audit_realvig():
    out = {"path": "research/freebuff_runs/fs_parlay_legs.parquet",
           "translated_main_fair_used_in_any_claim": False}
    try:
        pl = pd.read_parquet(FS_LEGS, columns=["sport", "market", "price_source", "season"])
        ps = pl.groupby(["sport", "price_source"]).size().to_dict()
        out["rows_total"] = int(len(pl))
        out["price_source_counts"] = {
            "translated_main_fair": int((pl["price_source"] == "translated_main_fair").sum()),
            "consensus_main": int((pl["price_source"] == "consensus_main").sum()),
            "book_contract": int((pl["price_source"] == "book_contract").sum()),
            "book_game_contract": int((pl["price_source"] == "book_game_contract").sum()),
        }
        out["suite_summary"] = {f"{k[0]}|{k[1]}": int(v) for k, v in ps.items()}
        out["audit_note"] = (
            "Real-vig rule: zero translated_main_fair rows used in any calibration/ROI "
            "gate. Historical panels use devigged real-vig book closes (fs_nba_base "
            "nv_over, fs_nhl/fs_nfl_contracts market_p, cbb closing_lines/NFL games.csv "
            "fair_two devig). F3 uses real Kalshi asks from quote_time_log.")
    except Exception as e:
        out["error"] = str(e)
    return out


def load_results_map():
    res = {}
    rows = 0
    settled = 0
    dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows += 1
            t = str(o.get("ticker"))
            v = o.get("result")
            if v in ("yes", "no"):
                res[t] = 1.0 if v == "yes" else 0.0
                settled += 1
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    dt = pd.Timestamp(ts)
                    if dt.tzinfo is None:
                        dt = dt.tz_localize("UTC")
                    dates.add(dt.tz_convert(ET).strftime("%Y-%m-%d"))
                except Exception:
                    pass
    return res, rows, settled, sorted(dates)


def f3_coverage(res_rows, res_settled, res_dates):
    con = duckdb.connect()
    q = con.execute(f"""
        SELECT count(*) AS rows_all,
               count(DISTINCT ticker) AS unique_tickers,
               count(DISTINCT game_key) AS games,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS game_et_dates,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(snapshot_ts_utc AS TIMESTAMPTZ)) AS DATE)) AS snapshot_et_dates
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
    """).fetchdf().iloc[0].to_dict()
    nov = con.execute(f"""
        SELECT count(*) AS rows_excl
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
        WHERE CAST(timezone('America/New_York',
              CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
              IN (DATE '2026-11-28', DATE '2026-11-29')
    """).fetchdf().iloc[0]["rows_excl"]
    con.close()
    out = dict(
        quote_time_log_rows=int(q["rows_all"]),
        unique_tickers=int(q["unique_tickers"]),
        games=int(q["games"]),
        game_et_dates=int(q["game_et_dates"]),
        snapshot_et_dates=int(q["snapshot_et_dates"]),
        results_rows=int(res_rows),
        results_settled_yes_no=int(res_settled),
        results_et_dates=len(res_dates),
        results_date_min=res_dates[0] if res_dates else None,
        results_date_max=res_dates[-1] if res_dates else None,
        nov28_29_rows_excluded=int(nov),
        gate_15plus_et_dates=bool(q["game_et_dates"] >= MIN_ET_DATES),
        gate_23k_plus_legs=bool(int(q["unique_tickers"]) >= 23000 and int(res_rows) >= 23000),
        gate_pass=bool(q["game_et_dates"] >= MIN_ET_DATES and res_dates and
                       int(q["unique_tickers"]) >= 23000 and int(res_rows) >= 23000),
        note=("Full F3 coverage gate uses all quote_time_log + results.jsonl Dec-2026 rows, "
              "ET slate dates from UTC->America/New_York; Nov 28-29 excluded."),
    )
    return out


# ---------------------------------------------------------------------------
# Historical panel builders (strictly pre-tip causal features, real-vig closes)
# ---------------------------------------------------------------------------
def ncaab_rolling_features(seasons=(2024, 2025, 2026)):
    tb = pd.concat([pd.read_parquet(ROOT / f"data/cbb/team_box_{y}.parquet")
                    for y in seasons], ignore_index=True)
    tb["game_id"] = tb["game_id"].astype(str)
    tb["game_date_time"] = pd.to_datetime(tb["game_date_time"], errors="coerce", utc=True)
    tb["dt"] = tb["game_date_time"].dt.tz_convert(ET).dt.tz_localize(None)
    for c in ["team_score", "opponent_team_score", "field_goals_attempted",
              "free_throws_attempted", "offensive_rebounds", "turnovers",
              "three_point_field_goals_attempted", "field_goals_made",
              "three_point_field_goals_made", "steals", "blocks", "total_rebounds",
              "fast_break_points", "points_in_paint", "lead_changes", "lead_percentage"]:
        if c in tb.columns:
            tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["poss"] = (tb["field_goals_attempted"] + 0.44 * tb["free_throws_attempted"]
                  - tb["offensive_rebounds"] + tb["turnovers"])
    tb = tb[tb["poss"] > 30].copy()
    tb["tot"] = tb["team_score"] + tb["opponent_team_score"]
    tb["off_eff"] = 100.0 * tb["team_score"] / tb["poss"]
    tb["def_eff"] = 100.0 * tb["opponent_team_score"] / tb["poss"]
    tb["pace"] = tb["poss"]
    tb["three_rate"] = tb["three_point_field_goals_attempted"] / tb["field_goals_attempted"].clip(lower=1)
    tb["ft_rate"] = tb["free_throws_attempted"] / tb["field_goals_attempted"].clip(lower=1)
    tb["tov_rate"] = tb["turnovers"] / tb["poss"]
    tb["oreb_rate"] = tb["offensive_rebounds"] / tb["poss"]
    tb["efg"] = (tb["field_goals_made"].fillna(0) + 0.5 * tb["three_point_field_goals_made"].fillna(0)) / tb["field_goals_attempted"].clip(lower=1)
    tb["ts_pct"] = tb["team_score"] / (2.0 * (tb["field_goals_attempted"] + 0.44 * tb["free_throws_attempted"]).clip(lower=1))
    tb["stl_rate"] = tb["steals"].fillna(0) / tb["poss"]
    tb["blk_rate"] = tb["blocks"].fillna(0) / tb["poss"]
    tb["reb_rate"] = tb["total_rebounds"].fillna(0) / tb["poss"]
    tb["fb_rate"] = tb["fast_break_points"].fillna(0) / tb["poss"]
    tb["pip_rate"] = tb["points_in_paint"].fillna(0) / tb["poss"]
    tb["close_game"] = (np.abs(tb["team_score"] - tb["opponent_team_score"]) <= 5).astype(float)
    tb = tb.sort_values(["team_id", "dt", "game_id"]).reset_index(drop=True)
    gby = tb.groupby("team_id", sort=False)
    rcbase = ["tot", "pace", "off_eff", "def_eff", "three_rate", "ft_rate",
              "tov_rate", "oreb_rate", "efg", "ts_pct", "stl_rate", "blk_rate",
              "reb_rate", "fb_rate", "pip_rate", "close_game"]
    for col in rcbase:
        tb[f"roll_{col}"] = gby[col].transform(
            lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        if col == "tot":
            tb["roll_tot_sd"] = gby[col].transform(
                lambda s: s.shift(1).rolling(10, min_periods=3).std())
    tb["roll_n"] = gby["game_id"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=1).count())
    tb["prev_dt"] = gby["dt"].shift(1)
    tb["rest_days"] = ((tb["dt"] - tb["prev_dt"]).dt.total_seconds() / 86400.0).clip(0, 30)
    tb["b2b"] = (tb["rest_days"] < 1.5).astype(float)
    rcols = ["roll_tot", "roll_tot_sd", "roll_pace", "roll_off_eff", "roll_def_eff",
             "roll_three_rate", "roll_ft_rate", "roll_tov_rate", "roll_oreb_rate",
             "roll_efg", "roll_ts_pct", "roll_stl_rate", "roll_blk_rate", "roll_reb_rate",
             "roll_fb_rate", "roll_pip_rate", "roll_close_game",
             "roll_n", "rest_days", "b2b"]
    rh = tb[tb["team_home_away"] == "home"][["game_id"] + rcols].rename(
        columns={c: c + "_h" for c in rcols}).drop_duplicates("game_id")
    ra = tb[tb["team_home_away"] == "away"][["game_id"] + rcols].rename(
        columns={c: c + "_a" for c in rcols}).drop_duplicates("game_id")
    return rh, ra


def ncaab_game_features(m):
    m = m.copy()
    margin = m["home_score"] - m["away_score"]
    m["margin"] = margin
    m["tot_score"] = m["home_score"] + m["away_score"]
    p_home = fair_two(m["home_ml"], m["away_ml"])
    p_away = fair_two(m["away_ml"], m["home_ml"])
    m["p_ml_home"] = p_home
    m["p_ml_away"] = p_away
    home_fav = (pd.to_numeric(m["home_spread"], errors="coerce") <= 0)
    m["home_fav"] = home_fav.astype(float)
    p_home_cov = fair_two(m["home_spread_odds"], m["away_spread_odds"])
    m["p_spread_home"] = p_home_cov
    m["p_spread_fav"] = np.where(home_fav, p_home_cov, 1.0 - p_home_cov)
    m["spread_abs"] = pd.to_numeric(m["home_spread"], errors="coerce").abs()
    m["total_line"] = pd.to_numeric(m["total"], errors="coerce")
    m["p_total_over"] = fair_two(m["over_odds"], m["under_odds"])
    m["p_ml_fav"] = np.where(home_fav, p_home, p_away)
    m["prior_total_mean"] = np.nanmean(np.vstack([m["roll_tot_h"], m["roll_tot_a"]]), axis=0)
    m["prior_total_sd"] = np.nanmean(np.vstack([m["roll_tot_sd_h"], m["roll_tot_sd_a"]]), axis=0)
    m["prior_pace"] = np.nanmean(np.vstack([m["roll_pace_h"], m["roll_pace_a"]]), axis=0)
    m["prior_off_diff"] = m["roll_off_eff_h"] - m["roll_off_eff_a"]
    m["prior_def_diff"] = m["roll_def_eff_h"] - m["roll_def_eff_a"]
    m["prior_three_diff"] = m["roll_three_rate_h"] - m["roll_three_rate_a"]
    m["prior_ft_diff"] = m["roll_ft_rate_h"] - m["roll_ft_rate_a"]
    m["prior_tov_diff"] = m["roll_tov_rate_h"] - m["roll_tov_rate_a"]
    m["prior_oreb_diff"] = m["roll_oreb_rate_h"] - m["roll_oreb_rate_a"]
    m["prior_efg_diff"] = m["roll_efg_h"] - m["roll_efg_a"]
    m["prior_ts_diff"] = m["roll_ts_pct_h"] - m["roll_ts_pct_a"]
    m["prior_close_rate"] = np.nanmean(np.vstack([m["roll_close_game_h"], m["roll_close_game_a"]]), axis=0)
    m["rest_diff"] = (m["rest_days_h"] - m["rest_days_a"]).clip(-10, 10)
    m["b2b_any"] = np.maximum(m["b2b_h"], m["b2b_a"])
    m["total_vs_prior"] = m["total_line"] - m["prior_total_mean"]
    z = logit(m["p_ml_fav"])
    m["logit_ml_fav"] = z
    return m


def build_ncaab_contracts():
    cl = pd.read_parquet(ROOT / "data/cbb/closing_lines.parquet")
    smap = {2024: "2023-24", 2025: "2024-25", 2026: "2025-26"}
    cl["season_label"] = cl["season"].map(smap)
    cl["game_id"] = cl["game_id"].astype(str)
    cl = cl[cl["season_label"].notna()].copy()
    g = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    g["game_id"] = g["game_id"].astype(str)
    g = g.drop_duplicates("game_id")
    m = cl.merge(g[["game_id", "start_utc", "home_id", "away_id", "home_abbr",
                    "away_abbr", "home_score", "away_score", "neutral",
                    "home_name", "away_name"]],
                 on="game_id", how="left")
    m["date"] = pd.to_datetime(m["start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    m = m[m["home_score"].notna() & m["away_score"].notna()].copy()
    rh, ra = ncaab_rolling_features((2024, 2025, 2026))
    m = m.merge(rh, on="game_id", how="left").merge(ra, on="game_id", how="left")
    m = ncaab_game_features(m)
    m["gid"] = m["game_id"].astype(str)
    m["sport"] = "NCAAB"
    margin = m["margin"].to_numpy(float)
    tot = m["tot_score"].to_numpy(float)
    hs = pd.to_numeric(m["home_spread"], errors="coerce").to_numpy(float)
    tot_line = pd.to_numeric(m["total"], errors="coerce").to_numpy(float)
    rows = []

    def pack(df, market, side, p, ask, y, is_fav):
        r = df.copy()
        r["group"] = f"NCAAB_GL_{market.upper()}"
        r["market"] = market
        r["side"] = side
        r["p_market"] = p
        r["ask"] = ask
        r["y"] = y
        r["is_fav"] = is_fav
        r["is_alt"] = 0
        r["logit_p_mkt"] = logit(p)
        r["line_val"] = np.where(market == "spread", np.abs(hs),
                                 np.where(market == "total", tot_line, np.nan))
        keep = ["sport", "group", "market", "season_label", "date", "gid", "side",
                "p_market", "ask", "y", "is_fav", "is_alt", "logit_p_mkt", "line_val"] + \
               FEATS_NCAAB
        keep = list(dict.fromkeys([c for c in keep if c in r.columns]))
        rows.append(r[keep])

    # ML home / away
    p_home = m["p_ml_home"].to_numpy(float)
    p_away = m["p_ml_away"].to_numpy(float)
    ask_home = american_to_imp(m["home_ml"])
    ask_away = american_to_imp(m["away_ml"])
    y_home = np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, np.nan))
    y_away = np.where(margin < 0, 1.0, np.where(margin > 0, 0.0, np.nan))
    pack(m, "ml", "home", p_home, ask_home, y_home, m["home_fav"].to_numpy(float))
    pack(m, "ml", "away", p_away, ask_away, y_away, 1.0 - m["home_fav"].to_numpy(float))
    # Spread home / away
    p_cov = m["p_spread_home"].to_numpy(float)
    ask_sh = american_to_imp(m["home_spread_odds"])
    ask_sa = american_to_imp(m["away_spread_odds"])
    cov_home = margin + hs
    y_sh = np.where(cov_home > 0, 1.0, np.where(cov_home < 0, 0.0, np.nan))
    y_sa = np.where(cov_home < 0, 1.0, np.where(cov_home > 0, 0.0, np.nan))
    pack(m, "spread", "home", p_cov, ask_sh, y_sh, m["home_fav"].to_numpy(float))
    pack(m, "spread", "away", 1.0 - p_cov, ask_sa, y_sa, 1.0 - m["home_fav"].to_numpy(float))
    # Total over / under
    p_over = m["p_total_over"].to_numpy(float)
    ask_over = american_to_imp(m["over_odds"])
    ask_under = american_to_imp(m["under_odds"])
    y_over = np.where(tot > tot_line, 1.0, np.where(tot < tot_line, 0.0, np.nan))
    y_under = np.where(tot < tot_line, 1.0, np.where(tot > tot_line, 0.0, np.nan))
    pack(m, "total", "over", p_over, ask_over, y_over, np.zeros(len(m)))
    pack(m, "total", "under", 1.0 - p_over, ask_under, y_under, np.zeros(len(m)))
    out = pd.concat(rows, ignore_index=True)
    out = out[np.isfinite(out["y"]) & np.isfinite(out["p_market"])].copy()
    out["date"] = out["date"].astype(str)
    return out


FEATS_NCAAB = ["logit_p_mkt", "spread_abs", "total_line", "line_val", "home_fav", "is_fav",
               "total_vs_prior", "prior_total_mean", "prior_total_sd", "prior_pace",
               "prior_off_diff", "prior_def_diff", "prior_three_diff", "prior_tov_diff",
               "prior_oreb_diff", "rest_diff", "b2b_any"]

GROUP_FEATS = {
    "NCAAB_GL_ML": FEATS_NCAAB,
    "NCAAB_GL_SPREAD": FEATS_NCAAB,
    "NCAAB_GL_TOTAL": FEATS_NCAAB,
    "NFL_GL_ML": ["logit_p_mkt", "spread_abs", "total_line", "home_fav", "is_fav",
                  "total_vs_prior", "prior_total_mean", "prior_total_sd", "prior_pf_diff",
                  "prior_pa_diff", "prior_margin_mean", "prior_margin_sd", "rest_diff",
                  "b2b_any", "div_game", "dome", "temp", "wind"],
    "NFL_GL_SPREAD": ["logit_p_mkt", "spread_abs", "total_line", "home_fav", "is_fav",
                      "total_vs_prior", "prior_total_mean", "prior_total_sd", "prior_pf_diff",
                      "prior_pa_diff", "prior_margin_mean", "prior_margin_sd", "rest_diff",
                      "b2b_any", "div_game", "dome", "temp", "wind"],
    "NFL_GL_TOTAL": ["logit_p_mkt", "spread_abs", "total_line", "home_fav", "is_fav",
                     "total_vs_prior", "prior_total_mean", "prior_total_sd", "prior_pf_diff",
                     "prior_pa_diff", "prior_margin_mean", "prior_margin_sd", "rest_diff",
                     "b2b_any", "div_game", "dome", "temp", "wind"],
}
FEATS_NBA = ["logit_p_mkt", "line", "n_prior", "mean_stat", "sd_stat", "z_mean",
             "min_mean", "min_sd", "pct_min24", "p_min_lt24", "prior_over_main",
             "rest_days", "b2b", "three_in_four", "travel_miles", "tz_shift",
             "opp_b2b", "rest_adv", "pace_game", "t_net_rtg", "ot_net_rtg",
             "blowout_proxy", "has_move", "move", "open_lead", "is_alt"]
FEATS_NHL = ["logit_p_mkt", "line", "books", "pos_D", "home", "rest", "b2b",
             "three_in_four", "tz_shift", "east_shift", "travel_km", "trip_idx",
             "homecoming", "backup", "goalie_b2b", "g_workload", "pdo10", "sh10",
             "shot_minus_goal", "comeback", "point_rate60_prior", "point_rate60_prior3",
             "sog_rate60_prior", "sog_rate60_prior3"]
FEATS_NFLP = ["logit_p_mkt", "line", "books", "home", "snap_pct", "offense_snaps",
              "target_share", "air_yards_share", "wopr", "spread_line", "total_line",
              "team_spread", "team_implied_total", "abs_spread", "dome", "temp_f",
              "wind_mph", "team_rest", "player_rest_days", "short_week", "long_rest",
              "games_played_prior", "targets_last", "targets_ewm5", "targets_ewm10",
              "targets_ma3", "carries_last", "carries_ewm5", "carries_ewm10",
              "receptions_last", "receptions_ewm5", "receptions_ewm10",
              "receiving_yards_last", "receiving_yards_ewm5", "receiving_yards_ewm10",
              "rushing_yards_last", "rushing_yards_ewm5", "rushing_yards_ewm10",
              "is_qb", "is_rb", "is_wr", "is_te", "div_game", "weekday_night"]


def get_feats(group, df):
    if group.startswith("NCAAB"):
        base = FEATS_NCAAB
    elif group.startswith("NFL_GL"):
        base = GROUP_FEATS.get(group, FEATS_NFLP)
    elif group.startswith("NBA"):
        base = FEATS_NBA
    elif group.startswith("NHL"):
        base = FEATS_NHL
    else:
        base = FEATS_NFLP
    feats = [c for c in base if c in df.columns]
    if "logit_p_mkt" not in feats:
        feats = ["logit_p_mkt"] + feats
    return list(dict.fromkeys(feats))


def build_nfl_game_contracts():
    ng = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
    ng = ng[ng["season"].isin([2023, 2024, 2025])].copy()
    ng["season_label"] = (ng["season"].astype(int).astype(str) + "-" +
                          ((ng["season"].astype(int) + 1) % 100).astype(str).str.zfill(2))
    ng["date"] = pd.to_datetime(ng["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    allg = ng.copy()
    allg["home_score"] = pd.to_numeric(allg["home_score"], errors="coerce")
    allg["away_score"] = pd.to_numeric(allg["away_score"], errors="coerce")
    rows = []
    for r in allg.itertuples(index=False):
        if not (np.isfinite(getattr(r, "home_score", np.nan)) and np.isfinite(getattr(r, "away_score", np.nan))):
            continue
        d = str(r.date)
        rows.append(dict(gid=r.game_id, date=d, team=str(r.home_team).upper(),
                         pf=float(r.home_score), pa=float(r.away_score)))
        rows.append(dict(gid=r.game_id, date=d, team=str(r.away_team).upper(),
                         pf=float(r.away_score), pa=float(r.home_score)))
    tb = pd.DataFrame(rows)
    tb["dt"] = pd.to_datetime(tb["date"], errors="coerce")
    tb["tot"] = tb["pf"] + tb["pa"]
    tb["margin"] = tb["pf"] - tb["pa"]
    tb = tb.sort_values(["team", "dt", "gid"]).reset_index(drop=True)
    gby = tb.groupby("team", sort=False)
    for col in ["pf", "pa", "tot", "margin"]:
        tb[f"roll_{col}_mean"] = gby[col].transform(
            lambda s: s.shift(1).rolling(8, min_periods=3).mean())
        tb[f"roll_{col}_sd"] = gby[col].transform(
            lambda s: s.shift(1).rolling(8, min_periods=3).std())
    tb["prev_dt"] = gby["dt"].shift(1)
    tb["rest_calc"] = ((tb["dt"] - tb["prev_dt"]).dt.total_seconds() / 86400.0).clip(0, 30)
    tb["b2b_calc"] = (tb["rest_calc"] < 6.0).astype(float)
    rcols = ["roll_pf_mean", "roll_pa_mean", "roll_tot_mean", "roll_tot_sd",
             "roll_margin_mean", "roll_margin_sd", "rest_calc", "b2b_calc"]
    tbr = tb[tb["gid"].notna()].copy()
    home = tbr[["gid", "team"] + rcols].rename(columns={"gid": "game_id", "team": "home_team",
              **{c: c + "_h" for c in rcols}})
    away = tbr[["gid", "team"] + rcols].rename(columns={"gid": "game_id", "team": "away_team",
              **{c: c + "_a" for c in rcols}})
    m = ng.copy()
    m["home_team"] = m["home_team"].astype(str).str.upper()
    m["away_team"] = m["away_team"].astype(str).str.upper()
    m = m.merge(home, on=["game_id", "home_team"], how="left")
    m = m.merge(away, on=["game_id", "away_team"], how="left")
    for c in ["home_score", "away_score", "home_moneyline", "away_moneyline",
              "spread_line", "home_spread_odds", "away_spread_odds", "total_line",
              "over_odds", "under_odds", "home_rest", "away_rest", "temp", "wind"]:
        if c in m.columns:
            m[c] = pd.to_numeric(m[c], errors="coerce")
    m["div_game"] = pd.to_numeric(m.get("div_game"), errors="coerce")
    m["dome"] = pd.to_numeric(m.get("dome"), errors="coerce")
    m = m[m["home_score"].notna() & m["away_score"].notna()].copy()
    m["margin"] = m["home_score"] - m["away_score"]
    m["tot_score"] = m["home_score"] + m["away_score"]
    p_home = fair_two(m["home_moneyline"], m["away_moneyline"])
    p_away = fair_two(m["away_moneyline"], m["home_moneyline"])
    m["p_ml_home"] = p_home
    m["p_ml_away"] = p_away
    # NFL spread_line in this dataset: positive => home favorite
    home_fav = (m["spread_line"] >= 0)
    m["home_fav"] = home_fav.astype(float)
    p_home_cov = fair_two(m["home_spread_odds"], m["away_spread_odds"])
    m["p_spread_home"] = np.where(home_fav, p_home_cov, 1.0 - p_home_cov)
    sp = m["spread_line"].abs()
    m["spread_abs"] = sp
    m["total_line"] = pd.to_numeric(m["total_line"], errors="coerce")
    m["p_total_over"] = fair_two(m["over_odds"], m["under_odds"])
    m["prior_total_mean"] = np.nanmean(np.vstack([m["roll_tot_mean_h"], m["roll_tot_mean_a"]]), axis=0)
    m["prior_total_sd"] = np.nanmean(np.vstack([m["roll_tot_sd_h"], m["roll_tot_sd_a"]]), axis=0)
    m["prior_pf_diff"] = m["roll_pf_mean_h"] - m["roll_pf_mean_a"]
    m["prior_pa_diff"] = m["roll_pa_mean_h"] - m["roll_pa_mean_a"]
    m["prior_margin_mean"] = np.nanmean(np.vstack([m["roll_margin_mean_h"], m["roll_margin_mean_a"]]), axis=0)
    m["prior_margin_sd"] = np.nanmean(np.vstack([m["roll_margin_sd_h"], m["roll_margin_sd_a"]]), axis=0)
    m["rest_diff"] = (pd.to_numeric(m.get("home_rest"), errors="coerce")
                      - pd.to_numeric(m.get("away_rest"), errors="coerce")).clip(-15, 15)
    m["b2b_any"] = np.maximum(m["b2b_calc_h"], m["b2b_calc_a"])
    m["total_vs_prior"] = m["total_line"] - m["prior_total_mean"]
    m["gid"] = m["game_id"].astype(str)
    m["sport"] = "NFL"
    margin = m["margin"].to_numpy(float)
    tot = m["tot_score"].to_numpy(float)
    sline = pd.to_numeric(m["spread_line"], errors="coerce").to_numpy(float)
    tline = pd.to_numeric(m["total_line"], errors="coerce").to_numpy(float)
    rows = []

    def pack(df, market, side, p, ask, y, is_fav):
        r = df.copy()
        r["group"] = f"NFL_GL_{market.upper()}"
        r["market"] = market
        r["side"] = side
        r["p_market"] = p
        r["ask"] = ask
        r["y"] = y
        r["is_fav"] = is_fav
        r["is_alt"] = 0
        r["line_val"] = np.where(market == "spread", np.abs(sline),
                                 np.where(market == "total", tline, np.nan))
        r["logit_p_mkt"] = logit(p)
        keep = ["sport", "group", "market", "season_label", "date", "gid", "side",
                "p_market", "ask", "y", "is_fav", "is_alt", "logit_p_mkt", "line_val"] + \
               GROUP_FEATS[f"NFL_GL_{market.upper()}"]
        keep = list(dict.fromkeys([c for c in keep if c in r.columns]))
        rows.append(r[keep])

    ask_h = american_to_imp(m["home_moneyline"])
    ask_a = american_to_imp(m["away_moneyline"])
    y_home = np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, np.nan))
    y_away = np.where(margin < 0, 1.0, np.where(margin > 0, 0.0, np.nan))
    pack(m, "ml", "home", m["p_ml_home"].to_numpy(float), ask_h, y_home, m["home_fav"].to_numpy(float))
    pack(m, "ml", "away", m["p_ml_away"].to_numpy(float), ask_a, y_away, 1.0 - m["home_fav"].to_numpy(float))
    # spread home cover: home margin > spread_line if home_fav; linear signed spread = sline
    # if home is favorite (spread_line>0), home covers when margin > spread_line; away covers when <
    fav_margin = np.where(m["home_fav"].to_numpy(float) == 1.0, margin, -margin)
    sa = np.abs(sline)
    y_fav = np.where(fav_margin > sa, 1.0, np.where(fav_margin < sa, 0.0, np.nan))
    y_dog = np.where(fav_margin < sa, 1.0, np.where(fav_margin > sa, 0.0, np.nan))
    pack(m, "spread", "home", m["p_spread_home"].to_numpy(float),
         american_to_imp(m["home_spread_odds"]), y_fav, m["home_fav"].to_numpy(float))
    pack(m, "spread", "away", 1.0 - m["p_spread_home"].to_numpy(float),
         american_to_imp(m["away_spread_odds"]), y_dog, 1.0 - m["home_fav"].to_numpy(float))
    p_over = m["p_total_over"].to_numpy(float)
    y_over = np.where(tot > tline, 1.0, np.where(tot < tline, 0.0, np.nan))
    y_under = np.where(tot < tline, 1.0, np.where(tot > tline, 0.0, np.nan))
    pack(m, "total", "over", p_over, american_to_imp(m["over_odds"]), y_over, np.zeros(len(m)))
    pack(m, "total", "under", 1.0 - p_over, american_to_imp(m["under_odds"]), y_under, np.zeros(len(m)))
    out = pd.concat(rows, ignore_index=True)
    out = out[np.isfinite(out["y"]) & np.isfinite(out["p_market"])].copy()
    out["date"] = out["date"].astype(str)
    return out


def build_nba_contracts():
    b = pd.read_parquet(HERE / "fs_nba_base.parquet")
    b["gid"] = b["gid"].astype(str)
    b["date"] = b["date_et"].astype(str)
    b["season_label"] = b["season"].astype(str)
    b["sport"] = "NBA"
    rows = []
    # main line over/under
    for side, pcol, acol, ycol in [
        ("over", "nv_over", "po", "over"),
        ("under", None, "pu", None),
    ]:
        r = b.copy()
        if side == "over":
            r["p_market"] = pd.to_numeric(r["nv_over"], errors="coerce")
            r["ask"] = pd.to_numeric(r["po"], errors="coerce")
            r["y"] = pd.to_numeric(r["over"], errors="coerce")
        else:
            r["p_market"] = 1.0 - pd.to_numeric(r["nv_over"], errors="coerce")
            r["ask"] = pd.to_numeric(r["pu"], errors="coerce")
            r["y"] = 1.0 - pd.to_numeric(r["over"], errors="coerce")
        r["group"] = "NBA_PROP_" + r["stat"].astype(str)
        r["market"] = r["market"].astype(str)
        r["side"] = side
        r["is_alt"] = 0
        r["line_val"] = pd.to_numeric(r["line"], errors="coerce")
        r["logit_p_mkt"] = logit(r["p_market"])
        keep = ["sport", "group", "market", "season_label", "date", "gid", "side",
                "p_market", "ask", "y", "is_alt", "logit_p_mkt", "line_val"] + FEATS_NBA
        keep = list(dict.fromkeys([c for c in keep if c in r.columns]))
        rows.append(r[keep])
    # alt rungs (yes k=1..4 and no k=1..4)
    for k in (1, 2, 3, 4):
        for kind, ycol, lcol, pcol, side, inv in [
            ("yes", f"hit_yes_{k}", f"alt_line_yes_{k}", f"p_implied_yes_{k}", "over", False),
            ("no", f"hit_no_{k}", f"alt_line_no_{k}", f"p_implied_no_{k}", "under", True),
        ]:
            if ycol not in b.columns:
                continue
            r = b.copy()
            r["p_market"] = pd.to_numeric(r[pcol], errors="coerce")
            r["ask"] = r["p_market"]
            r["y"] = pd.to_numeric(r[ycol], errors="coerce")
            r["group"] = "NBA_ALT"
            r["market"] = r["market"].astype(str)
            r["side"] = side
            r["is_alt"] = 1
            r["line_val"] = pd.to_numeric(r[lcol], errors="coerce")
            # alt rung prob features: recompute z_mean etc from line_val? keep main row features
            r["logit_p_mkt"] = logit(r["p_market"])
            keep = ["sport", "group", "market", "season_label", "date", "gid", "side",
                    "p_market", "ask", "y", "is_alt", "logit_p_mkt", "line_val"] + FEATS_NBA
            keep = list(dict.fromkeys([c for c in keep if c in r.columns]))
        rows.append(r[keep])
    out = pd.concat(rows, ignore_index=True)
    out = out[np.isfinite(out["y"]) & np.isfinite(out["p_market"])].copy()
    out["p_market"] = pd.to_numeric(out["p_market"], errors="coerce")
    out["y"] = pd.to_numeric(out["y"], errors="coerce")
    return out


def build_nhl_contracts():
    d = pd.read_parquet(HERE / "fs_nhl_contracts_features.parquet")
    d = d[d["season"] != "2026-27"].copy()
    d["gid"] = d["gid"].astype(str)
    d["date"] = d["date"].astype(str)
    d["season_label"] = d["season"].astype(str)
    d["sport"] = "NHL"
    po = 1.0 / pd.to_numeric(d["over_decimal"], errors="coerce")
    pu = 1.0 / pd.to_numeric(d["under_decimal"], errors="coerce")
    rows = []
    for side, pcol, a, y in [
        ("over", pd.to_numeric(d["market_p"], errors="coerce"), po, pd.to_numeric(d["y"], errors="coerce")),
        ("under", 1.0 - pd.to_numeric(d["market_p"], errors="coerce"), pu, 1.0 - pd.to_numeric(d["y"], errors="coerce")),
    ]:
        r = d.copy()
        r["p_market"] = pcol
        r["ask"] = a
        r["y"] = y
        r["group"] = "NHL_PROP_" + r["market"].astype(str).str.replace("player_", "", regex=False)
        r["market"] = r["market"].astype(str)
        r["side"] = side
        r["is_alt"] = 0
        r["line_val"] = pd.to_numeric(r["line"], errors="coerce")
        r["logit_p_mkt"] = logit(r["p_market"])
        keep = ["sport", "group", "market", "season_label", "date", "gid", "side",
                "p_market", "ask", "y", "is_alt", "logit_p_mkt", "line_val"] + \
               [c for c in FEATS_NHL if c in r.columns]
        keep = list(dict.fromkeys([c for c in keep if c in r.columns]))
        rows.append(r[keep])
    out = pd.concat(rows, ignore_index=True)
    out = out[np.isfinite(out["y"]) & np.isfinite(out["p_market"])].copy()
    return out


def build_nfl_prop_contracts():
    d = pd.read_parquet(HERE / "fs_nfl_contracts_features.parquet")
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    d["season_label"] = d["season"].map(smap)
    d = d[d["season_label"].notna()].copy()
    d["gid"] = d["gid"].astype(str)
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    d["sport"] = "NFL"
    po = 1.0 / pd.to_numeric(d["over_decimal"], errors="coerce")
    pu = 1.0 / pd.to_numeric(d["under_decimal"], errors="coerce")
    rows = []
    for side, pcol, a, y in [
        ("over", pd.to_numeric(d["market_p"], errors="coerce"), po, pd.to_numeric(d["y"], errors="coerce")),
        ("under", 1.0 - pd.to_numeric(d["market_p"], errors="coerce"), pu, 1.0 - pd.to_numeric(d["y"], errors="coerce")),
    ]:
        r = d.copy()
        r["p_market"] = pcol
        r["ask"] = a
        r["y"] = y
        r["group"] = "NFL_PROP_" + r["market"].astype(str).str.replace("player_", "", regex=False)
        r["market"] = r["market"].astype(str)
        r["side"] = side
        r["is_alt"] = 0
        r["line_val"] = pd.to_numeric(r["line"], errors="coerce")
        r["logit_p_mkt"] = logit(r["p_market"])
        keep = ["sport", "group", "market", "season_label", "date", "gid", "side",
                "p_market", "ask", "y", "is_alt", "logit_p_mkt", "line_val"] + \
               [c for c in FEATS_NFLP if c in r.columns]
        keep = list(dict.fromkeys([c for c in keep if c in r.columns]))
        rows.append(r[keep])
    out = pd.concat(rows, ignore_index=True)
    out = out[np.isfinite(out["y"]) & np.isfinite(out["p_market"])].copy()
    return out


def load_hist_panels():
    panels = {}
    try:
        panels["NCAAB_GL"] = build_ncaab_contracts()
    except Exception as e:
        log(f"NCAAB panel error: {e}")
    try:
        panels["NFL_GL"] = build_nfl_game_contracts()
    except Exception as e:
        log(f"NFL game panel error: {e}")
    try:
        panels["NBA_PROP"] = build_nba_contracts()
    except Exception as e:
        log(f"NBA panel error: {e}")
    try:
        panels["NHL_PROP"] = build_nhl_contracts()
    except Exception as e:
        log(f"NHL panel error: {e}")
    try:
        panels["NFL_PROP"] = build_nfl_prop_contracts()
    except Exception as e:
        log(f"NFL prop panel error: {e}")
    for k, df in panels.items():
        log(f"hist panel {k}: rows={len(df)} groups={df['group'].value_counts().to_dict()} "
            f"seasons={df['season_label'].value_counts().to_dict()}")
    return panels


def eval_hist_panels(panels):
    folds = [("F1", ["2023-24"], "2024-25"),
             ("F2", ["2023-24", "2024-25"], "2025-26")]
    hist_rows = []
    for pname, df in panels.items():
        groups = sorted(df["group"].unique().tolist())
        for g in groups:
            gd = df[df["group"] == g].copy()
            feats = get_feats(g, gd)
            for fold, train_seasons, test_season in folds:
                train = gd[gd["season_label"].isin(train_seasons)].copy()
                test = gd[gd["season_label"] == test_season].copy()
                train = train[~train["date"].isin(NOV_EXCL)].copy()
                test = test[~test["date"].isin(NOV_EXCL)].copy()
                if len(train) < 100 or len(test) < 50:
                    hist_rows.append(dict(group=g, fold=fold, status="insufficient"))
                    continue
                ov = len(set(train["gid"].astype(str)) & set(test["gid"].astype(str)))
                test_b = test[(test["p_market"] >= BAND_LO) & (test["p_market"] <= BAND_HI)].copy()
                if ov > 0 or len(test_b) < 30:
                    hist_rows.append(dict(group=g, fold=fold, status="gate_fail",
                                          gid_overlap=ov, n_band=len(test_b)))
                    continue
                # Models
                t0 = time.time()
                # VA_B1: pure Venn-Abers on raw logit scores
                va_b1 = venn_abers_predict(train["logit_p_mkt"].to_numpy(float),
                                           train["y"].to_numpy(float),
                                           test_b["logit_p_mkt"].to_numpy(float))
                # VA_M0: Venn-Abers on logistic residual model
                va_m0 = fit_va_model(train, test_b, feats)
                # ST_SCALE heteroscedastic Student-t scale head
                st = fit_student_t_scale(train, test_b, feats)
                preds = {
                    "VA_B1": va_b1["p_mid"],
                    "VA_M0": va_m0["p"],
                    "ST_SCALE": st["p"],
                    "VA_ST_BLEND": 0.5 * va_m0["p"] + 0.5 * st["p"],
                }
                yb = test_b["y"].to_numpy(float)
                pm = test_b["p_market"].to_numpy(float)
                b_mkt, ll_mkt = brier_ll(yb, pm)
                rec = dict(
                    group=g, fold=fold, status="ok", n_train=int(len(train)),
                    n_test=int(len(test_b)), dates=int(test_b["date"].nunique()),
                    games=int(test_b["gid"].nunique()), gid_overlap=int(ov),
                    base_brier=fmt(b_mkt.mean()), base_log_loss=fmt(ll_mkt.mean()),
                    st_df=fmt(st["df"], 2),
                    va_coverage=fmt(float(np.mean((yb >= va_b1["p_lo"] - 1e-9) &
                                                  (yb <= va_b1["p_hi"] + 1e-9))), 4),
                    fit_sec=fmt(time.time() - t0, 2),
                )
                for mname, p in preds.items():
                    bm, llm = brier_ll(yb, p)
                    rec[f"{mname}_brier"] = fmt(bm.mean())
                    rec[f"{mname}_log_loss"] = fmt(llm.mean())
                    rec[f"{mname}_delta_brier"] = fmt((bm - b_mkt).mean())
                    rec[f"{mname}_delta_log_loss"] = fmt((llm - ll_mkt).mean())
                    for metric, delta in (("brier", bm - b_mkt), ("log_loss", llm - ll_mkt)):
                        if metric == "brier":
                            rec[f"{mname}_delta_brier"] = fmt(delta.mean())
                        for clname, col in (("gid", "gid"), ("date", "date")):
                            stb = cluster_boot_mean(
                                delta, test_b[col].to_numpy(), B=B,
                                seed=SEED + len(hist_rows) * 31 +
                                (7 if clname == "date" else 0) + (11 if mname == "VA_ST_BLEND" else 0))
                            add_test(
                                part="hist",
                                family=f"{g}|{mname}|{fold}",
                                arm=f"{g}|{mname}",
                                cluster=clname, metric=f"delta_{metric}",
                                point=stb["point"], ci=stb["ci"], p_two=stb["p_two"],
                                n=len(test_b),
                                extra={"group": g, "model": mname, "fold": fold,
                                       "metric": metric,
                                       "dates": int(test_b["date"].nunique()),
                                       "games": int(test_b["gid"].nunique()),
                                       "base_loss": fmt((b_mkt if metric == "brier" else ll_mkt).mean()),
                                       "model_loss": fmt((bm if metric == "brier" else llm).mean())},
                            )
                hist_rows.append(rec)
                log(f"hist {g} {fold}: n_test={len(test_b)} base_brier={rec['base_brier']} "
                    f"best_dBrier={min(rec[f'{m}_delta_brier'] for m in MODELS)} "
                    f"best_dLL={min(rec[f'{m}_delta_log_loss'] for m in MODELS)}")
    return hist_rows


# ---------------------------------------------------------------------------
# F3 outcome maps + real-ask panel
# ---------------------------------------------------------------------------
NBA_CODE = {"ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
            "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
            "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
            "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
            "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
            "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTA", "WAS": "WSH"}
NHL_CODE = {"ANA": "ANA", "BOS": "BOS", "BUF": "BUF", "CGY": "CGY", "CAR": "CAR",
            "CHI": "CHI", "COL": "COL", "CBJ": "CBJ", "DAL": "DAL", "DET": "DET",
            "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "MIN": "MIN", "MTL": "MTL",
            "NSH": "NSH", "NJ": "NJD", "NYI": "NYI", "NYR": "NYR", "OTT": "OTT",
            "PHI": "PHI", "PIT": "PIT", "SJ": "SJS", "SEA": "SEA", "STL": "STL",
            "TB": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK",
            "WSH": "WSH", "WPG": "WPG"}
NFL_CODE = {"ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
            "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
            "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
            "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA", "MIA": "MIA",
            "MIN": "MIN", "NE": "NE", "NO": "NO", "NYG": "NYG", "NYJ": "NYJ",
            "PHI": "PHI", "PIT": "PIT", "SF": "SF", "SEA": "SEA", "TB": "TB",
            "TEN": "TEN", "WAS": "WAS"}
SPORT_CODE = {"NBA": NBA_CODE, "NHL": NHL_CODE, "NFL": NFL_CODE}


def parse_game_key(sport, gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        amap = SPORT_CODE[sport]
        sols = []
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in amap and r in amap:
                sols.append((amap[l], amap[r]))
        return sols[0] if sols else None
    except Exception:
        return None


def _norm_name(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def build_f3_outcome_maps(res_map):
    """Returns dict with score maps and player stat maps for F3 outcome lookup."""
    scores = {}
    # NBA box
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
    # NHL box
    for f in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            o = json.load(open(f))
            h, a, st = o.get("homeTeam"), o.get("awayTeam"), o.get("startTimeUTC")
            if not (h and a and st) or h.get("score") is None or a.get("score") is None:
                continue
            ts = pd.Timestamp(st)
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            d = {str(h["abbrev"]).upper(): float(h["score"]),
                 str(a["abbrev"]).upper(): float(a["score"])}
        except Exception:
            continue
        if len(d) == 2:
            scores[("NHL", ts.strftime("%Y-%m-%d"), frozenset(d))] = d
    # NFL scores
    try:
        ng = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
        ng = ng[(ng["season"] == 2026) & ng["home_score"].notna() & ng["away_score"].notna()]
        for r in ng.itertuples(index=False):
            d = {str(r.home_team).upper(): float(r.home_score),
                 str(r.away_team).upper(): float(r.away_score)}
            scores[("NFL", str(r.gameday)[:10], frozenset(d))] = d
    except Exception:
        pass
    # NBA player box
    nba_players = []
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
            for st in p.get("statistics", []):
                keys = st.get("keys", [])
                for ath in st.get("athletes", []):
                    nm = str(ath.get("athlete", {}).get("displayName", ""))
                    stats = ath.get("stats", [])
                    dnp = bool(ath.get("didNotPlay"))
                    rec = {"gid": gid, "sd": sd, "team": team, "name": nm,
                           "name_norm": _norm_name(nm), "dnp": dnp}
                    for key, val in zip(keys, stats):
                        rec[key] = val
                    nba_players.append(rec)
    # NHL player box
    nhl_players = []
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
                    last = _norm_name(parts[-1]) if parts else ""
                    first_init = _norm_name(parts[0])[:1] if parts else ""
                    nhl_players.append({"sd": sd, "team": ab, "name": nm,
                                        "name_norm": _norm_name(nm.replace(".", "")),
                                        "last": last, "first_init": first_init,
                                        "points": float(pl.get("points", 0) or 0)})
    return dict(scores=scores, nba_players=pd.DataFrame(nba_players),
                nhl_players=pd.DataFrame(nhl_players))


def load_f3_real_ask_panel(res_map):
    """F3 entry snapshots: one per ticker-side, ask in 35-65c band, spread<=0.05,
    ET slate_date, minutes_to_tip>5, pregame. Both sides included."""
    con = duckdb.connect()
    q = f"""
        SELECT ticker, series, sport, market_type, game_key, game_id, line,
               side, bid, ask, yes_bid, yes_ask, no_bid, no_ask,
               snapshot_id, snapshot_ts_utc, game_start_utc, minutes_to_tip,
               kalshi_title, yes_sub_title,
               CAST(player AS VARCHAR) AS player, CAST(team AS VARCHAR) AS team,
               main_line_rank,
               CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
               CAST(timezone('America/New_York',
                    CAST(snapshot_ts_utc AS TIMESTAMPTZ)) AS DATE) AS snap_sd
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
        WHERE pregame AND ask_valid AND bid > 0 AND ask > 0 AND ask < 1
          AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX + 1e-9}
          AND minutes_to_tip > 5 AND game_start_utc IS NOT NULL
          AND side IN ('yes','no')
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["sd"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
    df["snap_sd"] = pd.to_datetime(df["snap_sd"]).dt.strftime("%Y-%m-%d")
    df = df[~df["sd"].isin(NOV_EXCL)].copy()
    for c in ["line", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip", "main_line_rank"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["ask"].between(BAND_LO - 1e-9, BAND_HI + 1e-9)].copy()
    df["side_l"] = df["side"].astype(str).str.lower()
    df["mid_side"] = (df["bid"] + df["ask"]) / 2.0
    # devig using yes/no mids in same snapshot
    piv = df.pivot_table(index=["ticker", "snapshot_id"], columns="side_l",
                         values="mid_side", aggfunc="mean").reset_index()
    if "yes" in piv.columns and "no" in piv.columns:
        piv["p_yes_devig"] = np.where(
            (piv["yes"] + piv["no"]) > 0, piv["yes"] / (piv["yes"] + piv["no"]), np.nan)
    else:
        piv["p_yes_devig"] = np.nan
    df = df.merge(piv[["ticker", "snapshot_id", "p_yes_devig"]], on=["ticker", "snapshot_id"], how="left")
    df["p_mkt"] = np.where(df["side_l"] == "yes", df["p_yes_devig"], 1.0 - df["p_yes_devig"])
    df["p_mkt"] = pd.to_numeric(df["p_mkt"], errors="coerce")
    fallback = df["mid_side"]
    df["p_mkt"] = df["p_mkt"].where(df["p_mkt"].notna(), fallback)
    df["p_mkt"] = df["p_mkt"].clip(0.01, 0.99)
    # entry snapshot: closest to 30 min pre-tip in (10,120], else closest to 30 overall pregame >5
    inwin = df[(df["minutes_to_tip"] > 10) & (df["minutes_to_tip"] <= 120)].copy()
    if len(inwin):
        inwin["dev"] = (inwin["minutes_to_tip"] - 30.0).abs()
        ent = inwin.sort_values(["ticker", "side_l", "dev", "snapshot_ts_utc"]).drop_duplicates(
            ["ticker", "side_l"], keep="first")
    else:
        ent = df.copy()
    # add remaining tickers/sides via closest to 30
    have = set(zip(ent["ticker"], ent["side_l"]))
    rest = df[~df.apply(lambda r: (r["ticker"], r["side_l"]) in have, axis=1)].copy() if len(df) else df
    if len(rest):
        rest["dev"] = (rest["minutes_to_tip"] - 30.0).abs()
        rest = rest.sort_values(["ticker", "side_l", "dev", "snapshot_ts_utc"]).drop_duplicates(
            ["ticker", "side_l"], keep="first")
        ent = pd.concat([ent, rest], ignore_index=True)
    ent = ent.drop_duplicates(["ticker", "side_l"]).reset_index(drop=True)
    ent["gid"] = ent["game_key"].astype(str)
    ent["date"] = ent["sd"].astype(str)
    ent["is_prop"] = ent["market_type"].astype(str).str.startswith("prop").astype(int)
    ent["is_alt"] = np.where(pd.to_numeric(ent["main_line_rank"], errors="coerce").fillna(1) == 1, 0, 1)
    # outcomes
    om = build_f3_outcome_maps(res_map)
    n = len(ent)
    y_yes = np.full(n, np.nan)
    out_src = np.array([""] * n, dtype=object)
    res_hit = ent["ticker"].astype(str).map(res_map).to_numpy(float)
    y_yes[:] = res_hit
    out_src[np.isfinite(y_yes)] = "results_jsonl"
    # NBA/NHL/NFL game scores by date+pair
    score_cache = {}
    for i, r in enumerate(ent.itertuples(index=False)):
        if np.isfinite(y_yes[i]):
            continue
        sp = str(r.sport)
        mt = str(r.market_type)
        if sp == "NCAAB" and not mt.startswith("prop"):
            continue
        if sp in ("NBA", "NHL", "NFL") and not mt.startswith("prop"):
            pair = parse_game_key(sp, r.game_key)
            if pair is None:
                continue
            key = (sp, str(r.sd), frozenset(pair))
            sc = om["scores"].get(key)
            if sc is None:
                for off in (-1, 1):
                    d2 = (pd.Timestamp(str(r.sd)) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                    sc = om["scores"].get((sp, d2, frozenset(pair)))
                    if sc is not None:
                        break
            if sc is None:
                continue
            if mt == "total":
                vals = list(sc.values())
                if len(vals) == 2 and np.isfinite(r.line):
                    y_yes[i] = 1.0 if (vals[0] + vals[1]) > float(r.line) else 0.0
                    out_src[i] = "box_scores"
            else:
                team_code = re.sub(r"\d+$", "", str(r.ticker).split("-")[-1])
                amap = SPORT_CODE[sp]
                team = amap.get(team_code, team_code)
                if team in sc and len(sc) == 2:
                    other = [k for k in sc if k != team]
                    if len(other) == 1:
                        diff = sc[team] - sc[other[0]]
                        if mt == "moneyline":
                            y_yes[i] = 1.0 if diff > 0 else (0.0 if diff < 0 else np.nan)
                            out_src[i] = "box_scores"
                        elif mt == "spread" and np.isfinite(r.line):
                            y_yes[i] = 1.0 if diff > float(r.line) else (0.0 if diff < float(r.line) else np.nan)
                            out_src[i] = "box_scores"
    # NCAAB game outcomes via cbb games game_id (direct match)
    try:
        g = pd.read_parquet(ROOT / "data/cbb/games.parquet")
        g = g[(g["season"] == 2027) & g["home_score"].notna() & g["away_score"].notna()].copy()
        g["game_id"] = g["game_id"].astype(str)
        gmap = {r.game_id: (float(r.home_score), float(r.away_score), str(r.home_abbr),
                            str(r.away_abbr), str(r.home_name), str(r.away_name),
                            str(r.home_display), str(r.away_display))
                for r in g.itertuples(index=False)}
        for i, r in enumerate(ent.itertuples(index=False)):
            if np.isfinite(y_yes[i]) or str(r.sport) != "NCAAB" or str(r.market_type).startswith("prop"):
                continue
            gm = gmap.get(str(r.game_id))
            if gm is None:
                continue
            hs, as_, hab, aab, hnm, anm, hd, ad = gm
            mt = str(r.market_type)
            if mt == "total" and np.isfinite(r.line):
                y_yes[i] = 1.0 if (hs + as_) > float(r.line) else (0.0 if (hs + as_) < float(r.line) else np.nan)
                out_src[i] = "cbb_games"
                continue
            title = str(r.kalshi_title)
            tname = re.sub(r"\s+wins.*$", "", title, flags=re.I)
            tn = _norm_name(tname)
            cands = set(_norm_name(x) for x in [hab, hnm, hd, aab, anm, ad])
            is_home = None
            for key in [tn] + [x for x in cands if x]:
                if len(key) >= 3 and key in cands:
                    if key in set(_norm_name(x) for x in [hab, hnm, hd]):
                        is_home = True
                    if key in set(_norm_name(x) for x in [aab, anm, ad]):
                        is_home = (False if is_home is not True else is_home)
            if is_home is None:
                hs_match = any(len(tn) >= 4 and len(k) >= 4 and (tn == k or tn in k or k in tn)
                               for k in set(_norm_name(x) for x in [hab, hnm, hd]))
                as_match = any(len(tn) >= 4 and len(k) >= 4 and (tn == k or tn in k or k in tn)
                               for k in set(_norm_name(x) for x in [aab, anm, ad]))
                if hs_match and not as_match:
                    is_home = True
                elif as_match and not hs_match:
                    is_home = False
            if is_home is None:
                continue
            diff = (hs - as_) if is_home else (as_ - hs)
            if mt == "moneyline":
                y_yes[i] = 1.0 if diff > 0 else (0.0 if diff < 0 else np.nan)
                out_src[i] = "cbb_games"
            elif mt == "spread" and np.isfinite(r.line):
                y_yes[i] = 1.0 if diff > float(r.line) else (0.0 if diff < float(r.line) else np.nan)
                out_src[i] = "cbb_games"
    except Exception as e:
        log(f"NCAAB outcome map error: {e}")
    # NBA props from box
    nba_p = om["nba_players"]
    if len(nba_p):
        nba_p = nba_p.copy()
        nba_p["name_norm"] = nba_p["name_norm"].astype(str)
        by_gid = {str(k): v for k, v in nba_p.groupby("gid")}
        for i, r in enumerate(ent.itertuples(index=False)):
            if np.isfinite(y_yes[i]) or str(r.sport) != "NBA" or not str(r.market_type).startswith("prop"):
                continue
            grp = by_gid.get(str(r.game_id))
            if grp is None:
                continue
            pn = _norm_name(str(r.player))
            match = grp[grp["name_norm"] == pn]
            if len(match) == 0:
                match = grp[grp["name_norm"].str.endswith(pn[-8:])] if len(pn) >= 8 else match
            if len(match) == 0:
                continue
            rowp = match.iloc[0]
            if bool(rowp.get("dnp", False)):
                out_src[i] = "dnp"
                continue
            stat = {"prop_points": "points", "prop_rebounds": "rebounds",
                    "prop_assists": "assists", "prop_threes": "threePointFieldGoalsMade-threePointFieldGoalsAttempted"}.get(str(r.market_type))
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
            if np.isfinite(r.line):
                y_yes[i] = 1.0 if val > float(r.line) else 0.0
                out_src[i] = "nba_box"
    # NHL props from box
    nhl_p = om["nhl_players"]
    if len(nhl_p):
        by_sd_team = {(str(k[0]), str(k[1])): v for k, v in nhl_p.groupby(["sd", "team"])}
        for i, r in enumerate(ent.itertuples(index=False)):
            if np.isfinite(y_yes[i]) or str(r.sport) != "NHL" or not str(r.market_type).startswith("prop"):
                continue
            team_code = re.sub(r"\d+$", "", str(r.ticker).split("-")[-1])
            team = NHL_CODE.get(team_code, team_code)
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
            last = _norm_name(parts[-1]) if parts else ""
            fi = _norm_name(parts[0])[:1] if parts else ""
            match = grp[(grp["last"] == last) & (grp["first_init"].astype(str) == fi)]
            if len(match) == 0:
                match = grp[grp["name_norm"].str.endswith(last)] if last else match
            if len(match) == 0:
                continue
            pts = float(match.iloc[0]["points"])
            if str(r.market_type) == "prop_points" and np.isfinite(r.line):
                y_yes[i] = 1.0 if pts > float(r.line) else 0.0
                out_src[i] = "nhl_box"
    ent["y_yes"] = y_yes
    ent["outcome_src"] = out_src
    ent["y"] = np.where(ent["side_l"] == "yes", ent["y_yes"], 1.0 - ent["y_yes"])
    ent["dnp"] = ent["outcome_src"] == "dnp"
    ent = ent[np.isfinite(ent["y"]) & (~ent["dnp"])].copy()
    ent["y"] = ent["y"].astype(float)
    ent["logit_p_mkt"] = logit(ent["p_mkt"])
    log("F3 real-ask panel: rows={} tickers={} dates={} sources={}".format(
        len(ent), ent["ticker"].nunique(), ent["date"].nunique(),
        ent["outcome_src"].value_counts().to_dict()))
    return ent


# ---------------------------------------------------------------------------
# Pooled production transfer model for F3 (VA + Student-t scale head)
# ---------------------------------------------------------------------------
def fit_pooled_f3_model(panels, f3):
    all_hist = []
    for k, df in panels.items():
        cols = ["p_market", "y", "date", "gid", "season_label", "is_alt", "sport", "group"]
        d = df[[c for c in cols if c in df.columns]].copy()
        d["is_prop"] = df["group"].astype(str).str.contains("PROP|ALT").astype(int)
        d["logit_p_mkt"] = logit(d["p_market"])
        d["z_abs"] = (d["logit_p_mkt"]).abs()
        d["is_game_total"] = (df["market"].astype(str) == "total").astype(int)
        d["is_game_spread"] = (df["market"].astype(str) == "spread").astype(int)
        all_hist.append(d)
    h = pd.concat(all_hist, ignore_index=True)
    h = h[np.isfinite(h["y"]) & np.isfinite(h["logit_p_mkt"])].copy()
    # feature set common on both sides
    feats = ["logit_p_mkt", "is_prop", "is_alt", "z_abs"]
    log(f"pooled hist rows={len(h)} groups={h['group'].nunique()}")
    # family feature matrix for F3
    f3f = f3.copy()
    f3f["z_abs"] = f3f["logit_p_mkt"].abs()
    f3f["is_alt"] = pd.to_numeric(f3f["is_alt"], errors="coerce").fillna(0)
    f3f["is_prop"] = pd.to_numeric(f3f["is_prop"], errors="coerce").fillna(0)
    # Venn-Abers on pooled residual logistic
    va = fit_va_model(h, f3f, feats, C=0.2)
    st = fit_student_t_scale(h, f3f, feats, dfs=(4.0, 6.0, 10.0, 25.0))
    f3f["p_va"] = va["p"]
    f3f["p_st"] = st["p"]
    f3f["p_model"] = 0.5 * va["p"] + 0.5 * st["p"]
    return f3f, dict(va_feats=feats, st_df=st["df"], n_hist=int(len(h)),
                     n_groups=int(h["group"].nunique()))


def f3_taker_arms(f3):
    """Evaluate taker ROI arms on F3 real asks with exact ceil fees."""
    recs = []
    if f3 is None or len(f3) == 0:
        return recs

    def eval_arm(name, d):
        if len(d) < 10:
            recs.append(dict(arm=name, status="too_few", n=int(len(d))))
            return
        cost = d["ask"].to_numpy(float) + taker_fee(d["ask"].to_numpy(float))
        profit = d["y"].to_numpy(float) - cost
        g = cluster_boot_ratio(profit, cost, d["gid"].astype(str).to_numpy(), B=B,
                               seed=SEED + 101 + len(d))
        dt = cluster_boot_ratio(profit, cost, d["date"].astype(str).to_numpy(), B=B,
                                seed=SEED + 131 + len(d))
        rec = dict(arm=name, n=int(len(d)), games=int(d["gid"].nunique()),
                   dates=int(d["date"].nunique()), hit=fmt(d["y"].mean(), 5),
                   mean_ask=fmt(d["ask"].mean(), 5),
                   mean_cost=fmt(cost.mean(), 5),
                   roi_post_fee=fmt(g["point"], 6),
                   roi_ci_gid=[fmt(g["ci"][0], 6), fmt(g["ci"][1], 6)],
                   roi_ci_date=[fmt(dt["ci"][0], 6), fmt(dt["ci"][1], 6)],
                   p_two_gid=fmt(g["p_two"], 8), p_two_date=fmt(dt["p_two"], 8),
                   by_sport={sp: dict(n=int(len(sub)),
                                      roi_post_fee=fmt((sub["y"] - (sub["ask"] + taker_fee(sub["ask"]))).sum() /
                                                       (sub["ask"] + taker_fee(sub["ask"])).sum(), 6)
                                      if len(sub) else None)
                             for sp, sub in d.groupby("sport")})
        recs.append(rec)
        add_test("f3", "f3_roi", name, "gid", "roi_post_fee", g["point"], g["ci"],
                 g["p_two"], len(d), extra={"dates": int(d["date"].nunique()),
                                            "games": int(d["gid"].nunique())})
        add_test("f3", "f3_roi", name, "date", "roi_post_fee", dt["point"], dt["ci"],
                 dt["p_two"], len(d), extra={"dates": int(d["date"].nunique()),
                                             "games": int(d["gid"].nunique())})

    eval_arm("F3_ALL_BAND_TAKER", f3.copy())
    for col, pcol in [("VA", "p_va"), ("ST", "p_st"), ("VA_ST", "p_model")]:
        edge = pd.to_numeric(f3[pcol], errors="coerce") - pd.to_numeric(f3["ask"], errors="coerce")
        for thr in (0.0, 0.02, 0.04):
            sel = f3[edge >= thr].copy()
            eval_arm(f"F3_{col}_EDGE_{thr:.2f}", sel)
    # underdog / band subset arms
    mid = f3[(f3["ask"] >= 0.45) & (f3["ask"] <= 0.55)]
    eval_arm("F3_ALL_BAND_TAKER_MID45_55", mid)
    return recs


def f3_calibration_tests(f3):
    recs = []
    if f3 is None or len(f3) < 30:
        return recs
    y = f3["y"].to_numpy(float)
    pm = f3["p_mkt"].to_numpy(float)
    b_mkt, ll_mkt = brier_ll(y, pm)
    for col, name in [("p_va", "VA"), ("p_st", "ST"), ("p_model", "VA_ST_BLEND")]:
        p = f3[col].to_numpy(float)
        bm, llm = brier_ll(y, p)
        rec = dict(model=name, n=int(len(f3)), dates=int(f3["date"].nunique()),
                   base_brier=fmt(b_mkt.mean()), model_brier=fmt(bm.mean()),
                   delta_brier=fmt((bm - b_mkt).mean()),
                   base_log_loss=fmt(ll_mkt.mean()), model_log_loss=fmt(llm.mean()),
                   delta_log_loss=fmt((llm - ll_mkt).mean()))
        for metric, delta in (("brier", bm - b_mkt), ("log_loss", llm - ll_mkt)):
            for cl, colc in (("gid", "gid"), ("date", "date")):
                st = cluster_boot_mean(delta, f3[colc].astype(str).to_numpy(), B=B,
                                       seed=SEED + 211 + len(recs) * 13 + (5 if cl == "date" else 0))
                add_test("f3", "f3_calib", name, cl, f"delta_{metric}",
                         st["point"], st["ci"], st["p_two"], len(f3),
                         extra={"dates": int(f3["date"].nunique()),
                                "games": int(f3["gid"].nunique())})
        recs.append(rec)
    return recs


# ---------------------------------------------------------------------------
# Maker simulation (Guardrail 3)
# ---------------------------------------------------------------------------
def run_maker_and_shadow(f3):
    out = {"shadow_sim": {}, "f3_maker": {}}
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_sim"]["rows"] = int(len(sh))
        out["shadow_sim"]["dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
        out["shadow_sim"]["n_dates"] = int(sh["slate_date"].nunique())
        out["shadow_sim"]["series_counts"] = sh["series"].value_counts().to_dict()
        banda = sh[(sh["ask"] >= BAND_LO) & (sh["ask"] <= BAND_HI)].copy()
        out["shadow_sim"]["band_35_65_rows"] = int(len(banda))
        out["shadow_sim"]["band_35_65_dates"] = int(banda["slate_date"].nunique()) if len(banda) else 0
        cells = {}
        for policy, Lcol, Fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
            st = ms.cell_stats(banda, Lcol, Fcol, B=B,
                               seed=SEED + (17 if policy == "bid1c" else 3),
                               include_date=True) if len(banda) else None
            cells[policy] = _maker_cell_summary(st)
        out["shadow_sim"]["band_cells"] = cells
        # matched to F3 band tickers
        matched = 0
        if len(f3) and len(banda):
            keys = set(zip(f3["ticker"].astype(str), f3["side_l"].astype(str)))
            shm = banda[banda.apply(lambda r: (str(r["ticker"]), str(r["side"]).lower()) in keys, axis=1)].copy()
            matched = int(len(shm))
            out["shadow_sim"]["signal_matched_rows"] = matched
            if len(shm):
                st = ms.cell_stats(shm, "L_1c", "fill_1c", B=B, seed=SEED + 29, include_date=True)
                out["shadow_sim"]["signal_matched_cells"] = _maker_cell_summary(st)
                add_test("f3", "f3_maker_as", "SHADOW_35_65_BID1C", "date", "adverse_vs_all",
                         None if st is None else st["point"].get("adverse_vs_all"),
                         [None, None], None, matched)
        out["shadow_sim"]["gate_note"] = (
            "shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); maker simulation is "
            "diagnostic only and never used for an EDGE claim. Strict min ask <= L pre-tip fill rule.")
    except Exception as e:
        out["shadow_sim"]["error"] = str(e)
    return out


def _maker_cell_summary(st):
    if st is None:
        return None
    p = st["point"]
    return dict(
        n=int(p.get("n", 0)), n_fill=int(p.get("n_fill", 0)),
        fill_rate=fmt(p.get("fill_rate"), 5), y_all=fmt(p.get("y_all"), 5),
        y_fill=fmt(p.get("y_fill"), 5), y_unfilled=fmt(p.get("y_unfilled"), 5),
        adverse_vs_all=fmt(p.get("adverse_vs_all"), 5),
        adverse_vs_unfilled=fmt(p.get("adverse_vs_unfilled"), 5),
        roi_fill_ceil=fmt(p.get("roi_fill_ceil"), 6),
        ci_gid_adverse=st.get("ci_gid", {}).get("adverse_vs_all"),
        ci_date_adverse=st.get("ci_date", {}).get("adverse_vs_all"),
        ci_gid_roi_fill=st.get("ci_gid", {}).get("roi_fill_ceil"),
        ci_date_roi_fill=st.get("ci_date", {}).get("roi_fill_ceil"),
        p_roi_fill_le0=fmt(st.get("ci_gid", {}).get("p_roi_fill_pos"), 6),
    )


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp prediction CSV deleted after)
# ---------------------------------------------------------------------------
def frozen_eval(primary_pdf):
    fsum, blind = {"status": "not_run"}, None
    try:
        if primary_pdf is None or len(primary_pdf) < 50:
            return {"status": "insufficient_rows",
                    "rows": int(0 if primary_pdf is None else len(primary_pdf))}, None
        WORK.mkdir(parents=True, exist_ok=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(primary_pdf["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(primary_pdf["p_mkt"], errors="coerce").clip(0.01, 0.99).to_numpy(float),
            "p_model": pd.to_numeric(primary_pdf["p_model"], errors="coerce").clip(0.01, 0.99).to_numpy(float),
            "date": primary_pdf["date"].astype(str).to_numpy(),
            "gid": primary_pdf["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": primary_pdf["ticker"].astype(str).to_numpy(),
            "series": primary_pdf["series"].astype(str).to_numpy(),
        })
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        cpath = WORK / "tmp_claimed.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", "FBQ-534", "--variant-id", "F3_VA_ST_BLEND_all_band",
               "--family", "fbq534_venn_abers_student_t_35_65c",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--bootstrap", str(B), "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        fsum = {"status": "ran", "rows": int(len(pdf)), "rc": r.returncode,
                "stderr_tail": (r.stderr or "")[-300:]}
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee",
                    "roi_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            try:
                json.dump({"frozen_eval_claim": fsum["metrics"]}, open(cpath, "w"))
                cb = [sys.executable, str(BLIND), "--preds", str(tmp_csv),
                      "--claimed", str(cpath), "--claims-path", "frozen_eval_claim",
                      "--tol", "0.01", "--min-n", "40", "--stake", "contract",
                      "--liquidity", "taker", "--json"]
                rb = subprocess.run(cb, capture_output=True, text=True)
                try:
                    bj = json.loads(rb.stdout)
                    blind = {"result": bj.get("result", "UNKNOWN"), "rc": rb.returncode}
                except Exception:
                    blind = {"rc": rb.returncode, "tail": (rb.stdout or rb.stderr)[-300:]}
            except Exception as e:
                blind = {"error": str(e)}
        # cleanup temp dumps (disk hygiene: no intermediate prediction CSV kept)
        for p in (tmp_csv, outj, cpath):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        fsum["blind"] = blind
    except Exception as e:
        fsum["error"] = str(e)
    return fsum, blind


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def find_test(part=None, arm=None, cluster=None, metric=None, fold=None):
    out = []
    for t in TESTS:
        if part is not None and t.get("part") != part:
            continue
        if arm is not None and t.get("arm") != arm:
            continue
        if cluster is not None and t.get("cluster") != cluster:
            continue
        if metric is not None and t.get("metric") != metric:
            continue
        if fold is not None and t.get("fold") != fold:
            continue
        out.append(t)
    return out


def test_pass(t):
    if t is None or t.get("bh_q") is None:
        return False
    q = float(t["bh_q"])
    lo = t.get("ci_low")
    hi = t.get("ci_high")
    if lo is None or hi is None:
        return False
    return bool(q <= 0.05 and float(hi) < 0.0)


def evaluate_gates():
    # Strict historical pass: same group/model/cluster beats B1 on BOTH
    # Brier and log-loss in BOTH F1 and F2 with BH q<=0.05 and CI upper<0.
    hist_cells = []
    hist_arms = sorted(set(t["arm"] for t in TESTS if t.get("part") == "hist"))
    for arm in hist_arms:
        group, model = arm.split("|") if "|" in arm else ("", arm)
        clusters_ok = []
        for clname in ("gid", "date"):
            both_metrics = True
            for metric in ("delta_brier", "delta_log_loss"):
                ok_folds = True
                for fold in ("F1", "F2"):
                    t = find_test(part="hist", arm=arm, cluster=clname, metric=metric, fold=fold)
                    ok = bool(t is not None and test_pass(t))
                    ok_folds = ok_folds and ok
                both_metrics = both_metrics and ok_folds
            if both_metrics:
                clusters_ok.append(clname)
        if len(clusters_ok) == 2:
            hist_cells.append(dict(arm=arm, group=group, model=model,
                                   clusters=clusters_ok,
                                   basis="both_metrics_both_folds_both_clusters"))
    hist_loose = []
    for arm in hist_arms:
        group, model = arm.split("|") if "|" in arm else ("", arm)
        for clname in ("gid", "date"):
            for metric in ("delta_brier", "delta_log_loss"):
                ok = all(test_pass(find_test(part="hist", arm=arm, cluster=clname,
                                             metric=metric, fold=f))
                         for f in ("F1", "F2"))
                if ok:
                    hist_loose.append(dict(arm=arm, group=group, model=model,
                                           cluster=clname, metric=metric))
    # F3 taker ROI pass: both gid/date CI>0 and BH q<=0.05 and dates>=15
    f3_roi_arms = sorted(set(t["arm"] for t in TESTS if t.get("part") == "f3" and
                             t.get("metric") == "roi_post_fee"))
    f3_taker_pass = []
    f3_roi_all = []
    for arm in f3_roi_arms:
        tg = find_test(part="f3", arm=arm, cluster="gid", metric="roi_post_fee")
        td = find_test(part="f3", arm=arm, cluster="date", metric="roi_post_fee")
        if tg is None and td is None:
            tg = td = find_test(part="f3", arm=arm, cluster="gid", metric="roi_post_fee")
        dates = int(max((tg or {}).get("dates", 0), (td or {}).get("dates", 0)))
        ok = bool(tg is not None and td is not None and
                  (tg.get("bh_q") is not None and float(tg["bh_q"]) <= 0.05 and tg.get("ci_low") is not None and float(tg["ci_low"]) > 0) and
                  (td.get("bh_q") is not None and float(td["bh_q"]) <= 0.05 and td.get("ci_low") is not None and float(td["ci_low"]) > 0) and
                  dates >= MIN_ET_DATES)
        rec = dict(arm=arm, n=(tg or {}).get("n"), dates=dates,
                   roi_gid=(tg or {}).get("point"), roi_date=(td or {}).get("point"),
                   ci_gid=[(tg or {}).get("ci_low"), (tg or {}).get("ci_high")],
                   ci_date=[(td or {}).get("ci_low"), (td or {}).get("ci_high")],
                   bh_q_gid=(tg or {}).get("bh_q"), bh_q_date=(td or {}).get("bh_q"),
                   pass_gate=ok)
        f3_roi_all.append(rec)
        if ok:
            f3_taker_pass.append(arm)
    hist_pass = len(hist_cells) > 0
    edge = bool(hist_pass and len(f3_taker_pass) > 0)
    deployable = bool(hist_pass)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    return dict(verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deployable,
                hist_pass=hist_pass, hist_pass_cells=hist_cells,
                hist_loose_cells=hist_loose,
                f3_roi_pass_arms=f3_taker_pass,
                f3_taker_roi_arms=f3_roi_all,
                gate_definitions={
                    "EDGE": "F1 & F2 OOS Brier/log-loss beat B1_market_close on BOTH gid and ET-date clustered CI<0 with BH q<=0.05 AND positive net-of-fee real-ask taker ROI on 15+ ET date F3 (both clusters CI>0, BH q<=0.05)",
                    "DEPLOYABLE_FIX": "Strict historical pass (both metrics, both folds F1&F2, both gid and date clusters, BH q<=0.05) or fill-conditional AS reduction with BH q<=0.05",
                })


def _mdt(v, nd=4):
    if v is None:
        return "NA"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_mdt(x, nd) for x in v) + "]"
    try:
        if isinstance(v, (bool, np.bool_)):
            return str(bool(v))
        x = float(v)
        if not np.isfinite(x):
            return "NA"
        if x != 0 and (abs(x) < 10 ** (-nd) or abs(x) >= 10 ** 5):
            return f"{x:.3e}"
        return f"{x:.{nd}f}"
    except Exception:
        return str(v)


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def guard_out_path(p):
    """No-overwrite guard: if target report/json is git-tracked, use _v2."""
    try:
        rel = str(p.relative_to(ROOT))
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0 and p.exists():
            q = p.with_name(p.stem + "_v2" + p.suffix)
            log(f"no-overwrite guard: {p.name} is git-tracked, writing {q.name}")
            return q
    except Exception:
        pass
    return p


def append_master(summary_lines):
    marker = "## FBQ-534 verified summary"
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if marker in txt:
            log("MASTER_FINDINGS already contains FBQ-534 summary; append skipped")
            return False
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + marker + " (2026-12-25)\n" + "\n".join(summary_lines) + "\n")
        log("MASTER_FINDINGS appended 5-line FBQ-534 summary")
        return True
    except Exception as e:
        log(f"MASTER append error: {e}")
        return False


def main():
    log("FBQ-534 Venn-Abers + heteroscedastic Student-t scale-head calibration study starting")
    audits = {"odds_hist": audit_sqlite(), "realvig": audit_realvig()}
    res_map, res_rows, res_settled, res_dates = load_results_map()
    cov = f3_coverage(res_rows, res_settled, res_dates)
    log(f"F3 coverage: quote_rows={cov['quote_time_log_rows']:,} unique_tickers={cov['unique_tickers']:,} "
        f"game_et_dates={cov['game_et_dates']} results_rows={cov['results_rows']:,} "
        f"results_settled={cov['results_settled_yes_no']:,} gate={cov['gate_pass']}")

    panels = load_hist_panels()
    hist_rows = eval_hist_panels(panels)

    f3_raw = load_f3_real_ask_panel(res_map)
    f3, f3_model_info = fit_pooled_f3_model(panels, f3_raw) if len(f3_raw) else (pd.DataFrame(), {})
    f3_roi = f3_taker_arms(f3) if len(f3) else []
    f3_calib = f3_calibration_tests(f3) if len(f3) else []
    log(f"F3 scored rows={len(f3)} dates={0 if not len(f3) else f3['date'].nunique()} "
        f"games={0 if not len(f3) else f3['gid'].nunique()}")
    if len(f3):
        log("F3 ROI arms: " + json.dumps([{k: r.get(k) for k in ("arm", "n", "roi_post_fee", "roi_ci_gid", "roi_ci_date")} for r in f3_roi]))

    maker_res = run_maker_and_shadow(f3)

    apply_multiplicity()
    gates = evaluate_gates()
    log(f"GATES: verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"hist_pass={gates['hist_pass']} f3_pass={gates['f3_roi_pass_arms']}")

    primary = f3 if len(f3) >= 50 else None
    frozen, blind = frozen_eval(primary)
    log(f"frozen/blind: {frozen.get('status')} rows={0 if primary is None else len(primary)} "
        f"blind={frozen.get('blind')}")

    # best cells
    hist_ok = [r for r in hist_rows if r.get("status") == "ok"]
    best_b = sorted([r for r in hist_ok if r.get("VA_ST_BLEND_delta_brier") is not None],
                    key=lambda r: r["VA_ST_BLEND_delta_brier"])[:8]
    best_ll = sorted([r for r in hist_ok if r.get("VA_ST_BLEND_delta_log_loss") is not None],
                     key=lambda r: r["VA_ST_BLEND_delta_log_loss"])[:8]
    pvals = [float(t["p_two"]) for t in TESTS if t.get("p_two") is not None]
    qvals = [float(t["bh_q"]) for t in TESTS if t.get("bh_q") is not None]
    hvals = [float(t["holm_p"]) for t in TESTS if t.get("holm_p") is not None]
    mult = dict(tests_total=len(TESTS), bh_le_05=int(sum(q <= 0.05 for q in qvals)),
                holm_le_05=int(sum(h <= 0.05 for h in hvals)), B=B,
                clustering="game (gid) and ET slate_date",
                note="BH/Holm applied globally across all formal hist + F3 calibration/taker cells")

    # write JSON
    output = dict(
        study=dict(id="FBQ-534", slug=STEM,
                   title="Calibration Breakthrough: Venn-Abers + Heteroscedastic Student-t Scale-Head Focused on the 35-65c Hidden Lock Band",
                   date="2026-12-25", research_only=True, live_wiring=False,
                   baseline="B1_market_close (devigged real-vig close / real Kalshi ask)",
                   fee_schedule="exact Kalshi ceil fees (taker 0.07; maker 0.0175)",
                   bootstrap_B=B, seed=SEED, band=[BAND_LO, BAND_HI]),
        verdict=gates,
        audits=audits,
        f3_coverage=cov,
        hist_panel_summary={k: dict(rows=int(len(v)), groups=v["group"].value_counts().to_dict(),
                                    seasons=v["season_label"].value_counts().to_dict())
                            for k, v in panels.items()},
        hist_models=hist_rows,
        hist_best=dict(best_delta_brier=best_b, best_delta_log_loss=best_ll),
        f3_model_info=f3_model_info,
        f3_panel_summary=dict(
            rows=int(len(f3)), unique_tickers=int(f3["ticker"].nunique()) if len(f3) else 0,
            games=int(f3["gid"].nunique()) if len(f3) else 0,
            dates=int(f3["date"].nunique()) if len(f3) else 0,
            sport_market={f"{sp}|{mt}": int(len(sub)) for (sp, mt), sub in
                          (f3.groupby(["sport", "market_type"]) if len(f3) else [])},
            outcome_sources=f3["outcome_src"].value_counts().to_dict() if len(f3) else {},
        ),
        f3_calibration=f3_calib,
        f3_taker_arms=f3_roi,
        maker=maker_res,
        frozen_evaluator=frozen,
        multiplicity=mult,
        tests=TESTS,
        guardrails=dict(
            translated_main_fair_used=0,
            et_slate_date_joins=True,
            nov28_29_excluded=True,
            f3_real_kalshi_asks=True,
            exact_ceil_fees=True,
            dnp_excluded=True,
            shadow_maker_sim_ran=True,
        ),
    )
    out_json = guard_out_path(OUT_JSON)
    out_md = guard_out_path(REPORT)
    json.dump(sanitize(output), open(out_json, "w"), indent=2)
    log(f"wrote {out_json.name}")

    # markdown report
    lines = []
    lines.append("# FBQ-534 — Calibration Breakthrough: Venn-Abers + Heteroscedastic Student-t Scale-Head (35-65c Hidden Lock Band)")
    lines.append("")
    lines.append(f"Generated: {pd.Timestamp.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC | Seed: {SEED} | Bootstrap B={B}")
    lines.append("")
    lines.append("## Verdict")
    lines.append(f"- **{gates['verdict']}**")
    lines.append(f"- EDGE gate: `{gates['EDGE']}`")
    lines.append(f"- DEPLOYABLE FIX gate: `{gates['DEPLOYABLE_FIX']}`")
    lines.append(f"- Historical strict B1-beating cells (both metrics/folds/clusters): `{len(gates['hist_pass_cells'])}`")
    lines.append(f"- Historical loose cells (either metric, both folds, one cluster): `{len(gates.get('hist_loose_cells', []))}` — not gate-qualified")
    lines.append(f"- F3 positive net-fee taker pass arms: `{gates['f3_roi_pass_arms']}`")
    lines.append("")
    lines.append("## Data & Guardrails")
    lines.append(f"- F3 coverage gate: pass=`{cov['gate_pass']}` (quote_time_log rows={cov['quote_time_log_rows']:,}, "
                 f"unique tickers={cov['unique_tickers']:,}, game ET dates={cov['game_et_dates']}, "
                 f"snapshot ET dates={cov['snapshot_et_dates']}; results.jsonl rows={cov['results_rows']:,}, "
                 f"settled={cov['results_settled_yes_no']:,}, ET dates={cov['results_et_dates']}); Nov 28-29 excluded rows={cov['nov28_29_rows_excluded']}.")
    lines.append(f"- `translated_main_fair` rows used in any claim: 0. Historical baseline B1_market_close is devigged real-vig closing book probability "
                 f"(NBA nv_over, NHL/NFL market_p, NCAAB/NFL closing lines fair_two). F3 uses real Kalshi asks (ask 35-65c, spread<=0.05, exact ceil taker fee, DNP excluded).")
    lines.append(f"- Historical panels: " + "; ".join(
        f"{k} rows={len(v)} seasons={v['season_label'].value_counts().to_dict()}" for k, v in panels.items()))
    lines.append(f"- F3 real-ask scored panel: rows={len(f3)}, unique tickers={output['f3_panel_summary']['unique_tickers']}, "
                 f"games={output['f3_panel_summary']['games']}, ET dates={output['f3_panel_summary']['dates']}, "
                 f"outcome sources={output['f3_panel_summary']['outcome_sources']}.")
    lines.append("")
    lines.append("## Models")
    lines.append("- B1_market_close: devigged closing market probability (baseline).")
    lines.append("- VA_B1: inductive Venn-Abers calibrated raw market logit (PAVA intervals, midpoint).")
    lines.append("- VA_M0: L2 logistic residual model on market logit + causal pre-tip features, calibrated by inductive Venn-Abers (3-fold OOF).")
    lines.append("- ST_SCALE: heteroscedastic Student-t scale-head link p=t_cdf(mu(x)/sigma(x); df), df chosen on train; features include market logit and causal features.")
    lines.append("- VA_ST_BLEND: equal-weight blend of VA_M0 and ST_SCALE.")
    lines.append("")
    lines.append("## Walk-Forward Historical OOS (35-65c band, vs B1_market_close)")
    lines.append("F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap asserted.")
    lines.append("")
    rows_tbl = []
    for r in hist_ok:
        rows_tbl.append([r["group"], r["fold"], r["n_test"], r["base_brier"],
                         _mdt(r.get("VA_B1_delta_brier")), _mdt(r.get("VA_M0_delta_brier")),
                         _mdt(r.get("ST_SCALE_delta_brier")), _mdt(r.get("VA_ST_BLEND_delta_brier")),
                         _mdt(r.get("VA_ST_BLEND_delta_log_loss"))])
    lines.append(md_table(["group", "fold", "n", "B1_brier", "VA_B1_dB", "VA_M0_dB",
                           "ST_SCALE_dB", "VA_ST_dB", "VA_ST_dLL"], rows_tbl[:80]))
    lines.append("")
    lines.append("## F3 Dec-2026 Real Kalshi Ask Calibration & Taker ROI")
    lines.append(md_table(["model", "n", "dates", "B1_brier", "model_brier", "dBrier", "B1_LL", "model_LL", "dLL"],
                          [[r["model"], r["n"], r["dates"], _mdt(r["base_brier"]), _mdt(r["model_brier"]),
                            _mdt(r["delta_brier"]), _mdt(r["base_log_loss"]), _mdt(r["model_log_loss"]),
                            _mdt(r["delta_log_loss"])] for r in f3_calib]))
    lines.append("")
    lines.append(md_table(["arm", "n", "games", "dates", "hit", "mean_ask", "roi_post_fee", "CI_gid", "CI_date", "p_gid"],
                          [[r.get("arm"), r.get("n"), r.get("games"), r.get("dates"), _mdt(r.get("hit")),
                            _mdt(r.get("mean_ask")), _mdt(r.get("roi_post_fee")),
                            _mdt(r.get("roi_ci_gid")), _mdt(r.get("roi_ci_date")), _mdt(r.get("p_two_gid"))]
                           for r in f3_roi]))
    lines.append("")
    lines.append("## Maker Fill-Conditional Simulation (Guardrail 3, diagnostic)")
    shs = maker_res.get("shadow_sim", {})
    lines.append(f"- maker_fill_simulator.py on shadow_sim.parquet: rows={shs.get('rows')}, ET dates={shs.get('n_dates')} "
                 f"({shs.get('dates')}), band 35-65 rows={shs.get('band_35_65_rows')}, matched F3 band rows={shs.get('signal_matched_rows')}.")
    lines.append(f"- Gate note: {shs.get('gate_note')}")
    lines.append(f"- band_cells: {json.dumps(shs.get('band_cells'))}")
    lines.append("")
    lines.append("## Frozen Evaluator / Blind Recompute")
    lines.append(f"- frozen_evaluator: status={frozen.get('status')}, rows={frozen.get('rows')}, rc={frozen.get('rc')}, metrics={json.dumps(frozen.get('metrics'))}")
    lines.append(f"- blind_recompute: {json.dumps(frozen.get('blind'))}")
    lines.append("")
    lines.append("## Multiplicity")
    lines.append(f"- Formal tests={mult['tests_total']}, BH q<=0.05={mult['bh_le_05']}, Holm p<=0.05={mult['holm_le_05']}, "
                 f"B={mult['B']}, clustering={mult['clustering']}.")
    lines.append("")
    lines.append("## Artifacts / Guardrails")
    lines.append(f"- Script: `research/freebuff_runs/{SCRIPT.name}` (0 live wiring)")
    lines.append(f"- Metrics: `research/freebuff_runs/{out_json.name}`")
    lines.append(f"- Report: `research/freebuff_runs/{out_md.name}`")
    lines.append("- Read-only derived parquet/csv/json inputs; `data/odds_hist.db` opened `?mode=ro` audit only; "
                 "zero SQLite writes, zero `translated_main_fair` rows used, ET slate_date joins, Nov 28-29 excluded, "
                 "exact ceil fees, DNP excluded, maker simulation via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.")
    lines.append("")
    open(out_md, "w").write("\n".join(lines))
    log(f"wrote {out_md.name}")

    # MASTER_FINDINGS 5-line summary
    best = best_b[0] if best_b else {}
    f3_best = sorted(f3_roi, key=lambda r: (r.get("roi_post_fee") if r.get("roi_post_fee") is not None else -9))[-1] if f3_roi else {}
    summary = [
        f"1. **Verdict: {gates['verdict']}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); "
        f"Venn-Abers + heteroscedastic Student-t scale-head calibrator on 35-65c hidden lock band across NCAAB/NBA/NHL/NFL "
        f"game-lines & props; formal tests={mult['tests_total']}, BH q<=0.05={mult['bh_le_05']}, Holm p<=0.05={mult['holm_le_05']}.",
        f"2. **Coverage/guardrails:** F3 coverage gate={cov['gate_pass']} (quote_time_log rows={cov['quote_time_log_rows']:,}, "
        f"tickers={cov['unique_tickers']:,}, game ET dates={cov['game_et_dates']}, results.jsonl rows={cov['results_rows']:,}); "
        f"translated_main_fair used=0; ET slate_date joins; Nov 28-29 excluded; exact ceil fees; DNP excluded.",
        f"3. **F1/F2 OOS vs B1_market_close (35-65c):** hist_pass={gates['hist_pass']}; best delta Brier cell="
        f"{best.get('group')}|{best.get('fold')} dB={_mdt(best.get('VA_ST_BLEND_delta_brier'))}, "
        f"B1_brier={_mdt(best.get('base_brier'))}; "+"; ".join(
            f"{k} rows={len(v)} seasons={sorted(v['season_label'].unique().tolist())}" for k, v in panels.items()) + ".",
        f"4. **F3 Dec-2026 real Kalshi asks & maker:** rows={len(f3)}, ET dates={output['f3_panel_summary']['dates']}, "
        f"games={output['f3_panel_summary']['games']}; best taker arm={f3_best.get('arm')} "
        f"n={f3_best.get('n')} ROI={_mdt(f3_best.get('roi_post_fee'))} CI_gid={_mdt(f3_best.get('roi_ci_gid'))}; "
        f"f3_roi_pass={gates['f3_roi_pass_arms']}; shadow maker sim dates={shs.get('n_dates')} (<15 => diagnostic only).",
        f"5. **Artifacts/guardrails:** `{SCRIPT.name}`, `{out_json.name}`, `{out_md.name}`; "
        f"frozen_evaluator status={frozen.get('status')} rows={frozen.get('rows')} blind={json.dumps(frozen.get('blind'))}; "
        f"temp prediction dumps deleted; zero live wiring/API/secrets/bets/git push.",
    ]
    append_master(summary)
    log("DONE")


if __name__ == "__main__":
    main()
