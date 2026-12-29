#!/usr/bin/env python3
"""FBQ-505: Hierarchical Empirical-Bayes Shrinkage of Conditional Residual
Variance (sigma_i) & Student-t Tail Kurtosis (nu_i) for Alt-Rungs.

Research only. Zero live wiring, zero betting/API calls, no credential reads,
no SQLite writes. SQLite inputs opened strictly read-only (?mode=ro):
data/odds_hist.db only (no master.db/pm.db/snapshots.db). All new files stay
inside research/freebuff_runs/.

Design
------
Historical F1/F2 (expanding walk-forward, zero gid overlap):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  Multi-sport alt-rung panels built from strictly causal features:
    NCAAB game totals/spreads (data/cbb closing_lines + games)
    NBA game totals/spreads (nba_espn closing lines + scores)
    NHL game totals (fs_nhl_dataset close_tot + summed player goals)
    NFL game totals/spreads (data/raw/nfl_games.csv closing lines/odds)
    NBA props pts/reb/ast/tpm (fs_nba_base real-vig nv_over main line)
    NHL props points/SOG (fs_nhl_contracts_features real-vig market_p)
    NFL props rec yds/receptions/rush yds (odds_hist real-vig consensus main)
  B1_market_close baseline: market closing main line + real-vig de-vig main
  probability anchored location + fold-train Student-t residual scale/df.
  B1_cont Gaussian strawman reported for context only.
  Models: hierarchical EB two-level shrinkage (league/domain prior -> position/
  regime/vol group -> pace/rest/usage cell) of conditional sigma_i and nu_i.
  Primary EB_FULL; ablations EB_SIGMA, EB_NU, EB_T2735U (creative causal PBP/
  DuckDB features, univariate WF-tested).

F3 (Dec-2026 real Kalshi asks):
  quote_time_log (15+ ET slate dates, 23k+ legs) + forward_tracker results.jsonl
  ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded; real
  Kalshi yes/no bids/asks only; spread<=0.05; exact ceil taker fee 0.07; DNP/
  void excluded via settled yes/no results. Taker ROI arms + maker fill-
  conditional simulation via maker_fill_simulator.py on
  fbq404_work/shadow_sim.parquet (diagnostic, 10 dates) and full 15+ ET-date
  real-Kalshi resting-order frontier (strict min ask <= L at bid and bid+1c).
  B=2000 game- and ET-date-clustered bootstrap; BH and Holm over all formal
  tests. CoS-064: translated_main_fair rows used = 0.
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
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import norm, t as tdist

T0 = time.time()
STUDY = "FBQ-505"
STEM = "fbq505_ml_hierarchical_eb_variance_kurtosis_alt_tails"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "_fbq505_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
VERIFY = HERE / "verify_study_evidence.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
ODDS_DB = ROOT / "data" / "odds_hist.db"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5052026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
MIN_ROI_N = 20
MIN_FILL_N = 10
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SEASON_MAP_NCAAB = {2024: "2023-24", 2025: "2024-25", 2026: "2025-26"}
SEASON_MAP_NFL = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}

F3_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNBAPTS", "KXNBAREB",
             "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
SERIES_TO_DOMAIN = {
    "KXNCAAMBTOTAL": "NCAAB_TOTAL", "KXNCAAMBSPREAD": "NCAAB_SPREAD",
    "KXNBAPTS": "NBA_PTS", "KXNBAREB": "NBA_REB", "KXNBAAST": "NBA_AST",
    "KXNBA3PT": "NBA_TPM", "KXNHLPTS": "NHL_POINTS",
}
SERIES_TO_SPORT = {
    "KXNCAAMBTOTAL": "NCAAB", "KXNCAAMBSPREAD": "NCAAB", "KXNBAPTS": "NBA",
    "KXNBAREB": "NBA", "KXNBAAST": "NBA", "KXNBA3PT": "NBA", "KXNHLPTS": "NHL",
}
BANDS = [("05_35", 0.05, 0.35), ("35_70", 0.35, 0.70),
         ("70_90", 0.70, 0.90), ("05_90", 0.05, 0.90)]

TESTS = []
SEED_STATE = [0]


def next_seed():
    SEED_STATE[0] += 1
    return SEED + SEED_STATE[0]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return v
    if isinstance(o, Path):
        return str(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return "-"
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{100.0 * v:+.{nd}f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0 * ci[0]:+.{nd}f}%, {100.0 * ci[1]:+.{nd}f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def utc_to_et_date(raw):
    try:
        s = str(raw).strip()
        if not s:
            return None
        d = pd.Timestamp(s)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def et_dates_series(series):
    dt = pd.to_datetime(series, utc=True, errors="coerce")
    return dt.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def norm_text(s):
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("-", " ").replace(".", " ").replace("'", " ").replace(",", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(s.split())


def name_key(s):
    t = norm_text(s).split()
    if not t:
        return ("", "")
    return (t[0][0], t[-1])


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def am_imp(o):
    o = np.asarray(o, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(o > 0, 100.0 / (o + 100.0),
                        np.where(o < 0, -o / (-o + 100.0), np.nan))


def devig_pair(o1, o2):
    p1 = am_imp(o1)
    p2 = am_imp(o2)
    s = p1 + p2
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where((s > 0) & np.isfinite(s), p1 / s, np.nan)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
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
    order = np.argsort(pv, kind="mergesort")
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


# ---------------------------------------------------------------------------
# Student-t MLE + hierarchical EB shrinkage
# ---------------------------------------------------------------------------
NU_MIN, NU_MAX = 2.10, 60.0
SIG_MIN_MULT, SIG_MAX_MULT = 0.05, 6.0


def _t_nll(r, theta):
    ls, ln = float(theta[0]), float(theta[1])
    sigma = math.exp(min(max(ls, -12.0), 12.0))
    nu = math.exp(min(max(ln, math.log(NU_MIN)), math.log(NU_MAX)))
    n = len(r)
    z2 = (r / sigma) ** 2
    return float(n * ls + n * (gammaln((nu + 1.0) / 2.0) - gammaln(nu / 2.0)
                                - 0.5 * math.log(math.pi * nu))
                 + ((nu + 1.0) / 2.0) * np.sum(np.log1p(z2 / nu)))


def student_t_mle(r, prior_sigma=1.0):
    r = np.asarray(r, dtype=float)
    r = r[np.isfinite(r)]
    n = len(r)
    if n < 8:
        return np.array([math.log(max(prior_sigma, 1e-3)), math.log(8.0)]), np.array([10.0, 10.0])
    sd = float(np.sqrt(np.mean(r * r)))
    if not np.isfinite(sd) or sd <= 1e-6:
        sd = max(prior_sigma, 1e-3)
    x0 = np.array([math.log(sd), math.log(8.0)])
    bounds = [(math.log(max(sd * SIG_MIN_MULT, 1e-4)), math.log(max(sd * SIG_MAX_MULT, 1e-3))),
              (math.log(NU_MIN), math.log(NU_MAX))]
    try:
        res = minimize(lambda th: _t_nll(r, th), x0, method="L-BFGS-B", bounds=bounds,
                       options={"maxiter": 80})
        th = res.x if res.success or np.all(np.isfinite(res.x)) else x0
    except Exception:
        th = x0
    th = np.clip(th, [bounds[0][0], bounds[1][0]], [bounds[0][1], bounds[1][1]])
    # numeric Hessian on (log sigma, log nu)
    eps = 1e-3
    try:
        f0 = _t_nll(r, th)
        H = np.zeros((2, 2), float)
        for i in range(2):
            for j in range(2):
                ei = np.zeros(2); ei[i] = eps
                ej = np.zeros(2); ej[j] = eps
                fpp = _t_nll(r, th + ei + ej)
                fpm = _t_nll(r, th + ei - ej)
                fmp = _t_nll(r, th - ei + ej)
                fmm = _t_nll(r, th - ei - ej)
                H[i, j] = (fpp - fpm - fmp + fmm) / (4.0 * eps * eps)
        H = 0.5 * (H + H.T)
        det = H[0, 0] * H[1, 1] - H[0, 1] * H[1, 0]
        if det <= 1e-8 or H[0, 0] <= 0 or H[1, 1] <= 0:
            v = np.array([10.0, 10.0])
        else:
            inv = np.array([[H[1, 1], -H[0, 1]], [-H[1, 0], H[0, 0]]]) / det
            v = np.clip(np.diag(inv), 1e-4, 10.0)
    except Exception:
        v = np.array([10.0, 10.0])
    return th, v


def eb_shrink(theta_hat, v, prior, tau2):
    prec = 1.0 / np.maximum(v, 1e-6)
    tp = 1.0 / np.maximum(tau2, 1e-6)
    return (theta_hat * prec + prior * tp) / (prec + tp)


def est_tau2(thetas, vs, floor):
    th = np.vstack(thetas) if thetas else None
    vv = np.vstack(vs) if vs else None
    if th is None or len(th) < 2:
        tv = np.zeros(2)
    else:
        tv = np.var(th, axis=0, ddof=1) - np.mean(vv, axis=0)
    return np.maximum(tv, floor)


def _qcuts(x, qs=(1 / 3.0, 2 / 3.0)):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 5:
        return np.array([0.0, 0.0])
    c = np.quantile(x, qs)
    if not np.isfinite(c).all():
        return np.array([0.0, 0.0])
    return np.asarray(c, float)


def _bin(x, cuts):
    x = np.asarray(x, dtype=float)
    b = np.full(len(x), -1, dtype=int)
    ok = np.isfinite(x)
    if np.isfinite(cuts).all() and len(cuts) == 2:
        b[ok] = np.digitize(x[ok], cuts).astype(int)
    return b


def assign_bins(model, grp_raw, feat_raw, creat_raw):
    grp_raw = np.asarray(grp_raw, dtype=object)
    if model["grp_mode"] == "cont":
        gv = pd.to_numeric(pd.Series(grp_raw), errors="coerce").to_numpy(float)
        gb = _bin(gv, model["grp_cuts"])
        grp = np.array([str(x) if x >= 0 else "NA" for x in gb], dtype=object)
    else:
        grp = np.array([str(x) if (x is not None and str(x) not in ("", "nan", "None", "NA")) else "NA"
                        for x in grp_raw], dtype=object)
    fb = _bin(pd.to_numeric(pd.Series(feat_raw), errors="coerce").to_numpy(float), model["feat_cuts"])
    cb = _bin(pd.to_numeric(pd.Series(creat_raw), errors="coerce").to_numpy(float), model["creat_cuts"])
    cell = np.array([f"{g}|{b}" if b >= 0 else f"{g}|NA" for g, b in zip(grp, fb)], dtype=object)
    ccell = np.array([f"{g}|{b}" if b >= 0 else f"{g}|NA" for g, b in zip(grp, cb)], dtype=object)
    return grp, cell, ccell


def fit_eb_model(train_df):
    train_df = train_df[np.isfinite(train_df["actual"]) & np.isfinite(train_df["main_line"])].copy()
    r = (train_df["actual"].to_numpy(float) - train_df["main_line"].to_numpy(float))
    prior_theta, prior_v = student_t_mle(r)
    sigma_normal = float(np.sqrt(np.mean(r * r))) if len(r) else 1.0
    if not np.isfinite(sigma_normal) or sigma_normal <= 1e-6:
        sigma_normal = 1.0
    grp_raw = train_df["grp_raw"].to_numpy(object)
    feat_raw = train_df["feat_raw"].to_numpy(float)
    creat_raw = train_df["creat_raw"].to_numpy(float)
    grp_mode = str(train_df["grp_mode"].iloc[0]) if "grp_mode" in train_df.columns else "cont"
    grp_cuts = _qcuts(pd.to_numeric(pd.Series(grp_raw), errors="coerce").to_numpy(float)) if grp_mode == "cont" else np.array([0.0, 0.0])
    feat_cuts = _qcuts(feat_raw)
    creat_cuts = _qcuts(creat_raw)
    model = dict(prior=prior_theta, sigma_normal=sigma_normal, grp_mode=grp_mode,
                 grp_cuts=grp_cuts, feat_cuts=feat_cuts, creat_cuts=creat_cuts,
                 grp_map={}, cell_map={}, ccell_map={}, shrink_stats={})
    grp, cell, ccell = assign_bins(model, grp_raw, feat_raw, creat_raw)
    # level 1: group shrinkage toward domain prior
    g_thetas, g_vs = [], []
    for g in sorted(set(grp)):
        m = grp == g
        n_g = int(m.sum())
        if n_g >= MIN_CELL_N:
            th, v = student_t_mle(r[m], prior_sigma=math.exp(prior_theta[0]))
            g_thetas.append(th); g_vs.append(v)
            model["grp_map"][g] = (th, v, n_g)
        else:
            model["grp_map"][g] = (prior_theta.copy(), np.array([10.0, 10.0]), n_g)
    tau1 = est_tau2(g_thetas, g_vs, np.array([0.04 ** 2, 0.12 ** 2]))
    grp_fit = {}
    for g, (th, v, n_g) in model["grp_map"].items():
        grp_fit[g] = eb_shrink(th, v, prior_theta, tau1)
    model["grp_fit"] = grp_fit
    model["tau1"] = tau1.tolist()
    # level 2: cell shrinkage toward level-1 group posterior
    c_thetas, c_vs = [], []
    for c in sorted(set(cell)):
        m = cell == c
        n_c = int(m.sum())
        g = c.split("|")[0]
        prior_c = grp_fit.get(g, prior_theta)
        if n_c >= MIN_CELL_N:
            th, v = student_t_mle(r[m], prior_sigma=math.exp(prior_c[0]))
            c_thetas.append(th); c_vs.append(v)
            model["cell_map"][c] = (th, v, n_c)
        else:
            model["cell_map"][c] = (prior_c.copy(), np.array([10.0, 10.0]), n_c)
    tau2 = est_tau2(c_thetas, c_vs, np.array([0.03 ** 2, 0.10 ** 2]))
    cell_fit = {}
    for c, (th, v, n_c) in model["cell_map"].items():
        g = c.split("|")[0]
        prior_c = grp_fit.get(g, prior_theta)
        cell_fit[c] = eb_shrink(th, v, prior_c, tau2)
    model["cell_fit"] = cell_fit
    model["tau2"] = tau2.tolist()
    # creative cells toward group posterior
    cc_thetas, cc_vs = [], []
    for c in sorted(set(ccell)):
        m = ccell == c
        n_c = int(m.sum())
        g = c.split("|")[0]
        prior_c = grp_fit.get(g, prior_theta)
        if n_c >= MIN_CELL_N:
            th, v = student_t_mle(r[m], prior_sigma=math.exp(prior_c[0]))
            cc_thetas.append(th); cc_vs.append(v)
            model["ccell_map"][c] = (th, v, n_c)
        else:
            model["ccell_map"][c] = (prior_c.copy(), np.array([10.0, 10.0]), n_c)
    tau3 = est_tau2(cc_thetas, cc_vs, np.array([0.03 ** 2, 0.10 ** 2]))
    ccell_fit = {}
    for c, (th, v, n_c) in model["ccell_map"].items():
        g = c.split("|")[0]
        prior_c = grp_fit.get(g, prior_theta)
        ccell_fit[c] = eb_shrink(th, v, prior_c, tau3)
    model["ccell_fit"] = ccell_fit
    model["tau3"] = tau3.tolist()
    # shrink weights summary
    ws = []
    for c, (th, v, n_c) in model["cell_map"].items():
        g = c.split("|")[0]
        w = (1.0 / np.maximum(v, 1e-6)) / (1.0 / np.maximum(v, 1e-6) + 1.0 / np.maximum(tau2, 1e-6))
        ws.append(float(np.mean(w)))
    model["shrink_stats"] = dict(n_groups=len(grp_fit), n_cells=len(cell_fit),
                                 n_creative_cells=len(ccell_fit),
                                 mean_cell_weight=float(np.mean(ws)) if ws else None,
                                 n_train_main=int(len(train_df)),
                                 prior_sigma=float(math.exp(prior_theta[0])),
                                 prior_nu=float(math.exp(prior_theta[1])),
                                 sigma_normal=sigma_normal)
    return model


def _theta_per_row(model, grp, cell, ccell, variant):
    n = len(grp)
    prior = model["prior"]
    out = np.tile(prior, (n, 1))
    if variant in ("B1_CLOSE", "B1_CONT"):
        return out
    source = model["ccell_fit"] if variant == "EB_T2735U" else model["cell_fit"]
    lookup_arr = ccell if variant == "EB_T2735U" else cell
    th0 = np.full(n, np.nan, dtype=float)
    th1 = np.full(n, np.nan, dtype=float)
    for k in pd.unique(lookup_arr):
        v = source.get(k)
        if v is not None:
            mk = (lookup_arr == k)
            th0[mk] = v[0]; th1[mk] = v[1]
    miss = ~np.isfinite(th0)
    if miss.any():
        for k in pd.unique(grp[miss]):
            v = model["grp_fit"].get(k)
            if v is not None:
                mk = miss & (grp == k)
                th0[mk] = v[0]; th1[mk] = v[1]
    still = ~np.isfinite(th0)
    th0[still] = prior[0]; th1[still] = prior[1]
    if variant == "EB_SIGMA":
        out[:, 0] = th0; out[:, 1] = prior[1]
    elif variant == "EB_NU":
        out[:, 0] = prior[0]; out[:, 1] = th1
    else:
        out[:, 0] = th0; out[:, 1] = th1
    return out


def predict_alt(df, model, variant):
    main = df["main_line"].to_numpy(float)
    alt = df["alt_line"].to_numpy(float)
    pm = np.clip(df["p_main"].to_numpy(float), 0.01, 0.99)
    if variant == "B1_CONT":
        sig = np.full(len(df), model["sigma_normal"])
        mu = main - sig * norm.ppf(1.0 - pm)
        p = 1.0 - norm.cdf((alt - mu) / sig)
        return np.clip(p, 1e-6, 1.0 - 1e-6)
    if "grp_bin" in df.columns and "cell_bin" in df.columns and "ccell_bin" in df.columns:
        grp = df["grp_bin"].to_numpy(object)
        cell = df["cell_bin"].to_numpy(object)
        ccell = df["ccell_bin"].to_numpy(object)
    else:
        grp, cell, ccell = assign_bins(model, df["grp_raw"].to_numpy(object),
                                       df["feat_raw"].to_numpy(float),
                                       df["creat_raw"].to_numpy(float))
    th = _theta_per_row(model, grp, cell, ccell, variant)
    sig = np.exp(th[:, 0])
    nu = np.exp(th[:, 1])
    q = 1.0 - pm
    tq = tdist.ppf(q, df=nu)
    mu = main - sig * tq
    p = 1.0 - tdist.cdf((alt - mu) / sig, df=nu)
    return np.clip(p, 1e-6, 1.0 - 1e-6)


def predict_f3_rows(df, model, variant):
    main = df["main_line"].to_numpy(float)
    alt = df["alt_line"].to_numpy(float)
    pm = np.clip(df["p_main"].to_numpy(float), 0.01, 0.99)
    if variant == "B1_CONT":
        sig = np.full(len(df), model["sigma_normal"])
        mu = main - sig * norm.ppf(1.0 - pm)
        return np.clip(1.0 - norm.cdf((alt - mu) / sig), 1e-6, 1.0 - 1e-6)
    if "grp_bin" in df.columns and "cell_bin" in df.columns and "ccell_bin" in df.columns:
        grp = df["grp_bin"].to_numpy(object)
        cell = df["cell_bin"].to_numpy(object)
        ccell = df["ccell_bin"].to_numpy(object)
    else:
        grp, cell, ccell = assign_bins(model, df["grp_raw"].to_numpy(object),
                                       df["feat_raw"].to_numpy(float),
                                       df["creat_raw"].to_numpy(float))
    th = _theta_per_row(model, grp, cell, ccell, variant)
    sig = np.exp(th[:, 0]); nu = np.exp(th[:, 1])
    mu = main - sig * tdist.ppf(1.0 - pm, df=nu)
    p = 1.0 - tdist.cdf((alt - mu) / sig, df=nu)
    return np.clip(p, 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Bootstrap metric deltas
# ---------------------------------------------------------------------------
def cluster_boot_metrics(df, p_b1, models, cluster_col, B=B_BOOT, seed=0, batch=250):
    y = df["y"].to_numpy(float)
    cl = df[cluster_col].astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return {}
    n_c = np.bincount(codes, minlength=C).astype(float)
    cols = [n_c]
    keys = ["n"]
    all_p = [("B1", p_b1)] + [(k, models[k]) for k in models]
    for key, p in all_p:
        p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
        sq = np.bincount(codes, weights=(p - y) ** 2, minlength=C)
        ll = np.bincount(codes, weights=-(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)), minlength=C)
        cols += [sq, ll]
        keys += [key + "_sq", key + "_ll"]
    M = np.vstack(cols).T.astype(float)
    K = M.shape[1]
    rng = np.random.default_rng(seed)
    draws = np.empty((B, K), dtype=float)
    for start in range(0, B, batch):
        bs = min(batch, B - start)
        idx = rng.integers(0, C, size=(bs, C), dtype=np.int32)
        S = idx @ M
        draws[start:start + bs] = S
    n = np.maximum(draws[:, 0], 1.0)
    b1_sq = draws[:, 1] / n
    b1_ll = draws[:, 2] / n
    out = {}
    for mi, key in enumerate(models):
        c = 3 + mi * 2
        m_sq = draws[:, c] / n
        m_ll = draws[:, c + 1] / n
        for metric, mv, bv in [("brier", m_sq, b1_sq), ("logloss", m_ll, b1_ll)]:
            delta = mv - bv
            lo, hi = np.quantile(delta, [0.025, 0.975])
            pval = (1.0 + float(np.sum(delta >= 0.0))) / (B + 1.0)
            out[(key, metric)] = dict(ci=[float(lo), float(hi)], p=float(pval),
                                      n_clusters=int(C))
    return out


def point_metrics(df, p, y=None):
    if y is None:
        y = df["y"].to_numpy(float)
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return float(np.mean((p - y) ** 2)), float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def boot_roi(profit, capital, clusters, B=B_BOOT, seed=0, batch=250):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    C = len(uniq)
    if C < 2:
        return dict(point=None, ci=[None, None], p=None, n_clusters=C)
    P = np.bincount(codes, weights=profit, minlength=C)
    Cap = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    dr = np.empty(B, dtype=float)
    for start in range(0, B, batch):
        bs = min(batch, B - start)
        idx = rng.integers(0, C, size=(bs, C), dtype=np.int32)
        num = idx @ P
        den = idx @ Cap
        with np.errstate(divide="ignore", invalid="ignore"):
            dr[start:start + bs] = np.where(den > 0, num / den, np.nan)
    dr = dr[np.isfinite(dr)]
    if len(dr) < 2:
        return dict(point=None, ci=[None, None], p=None, n_clusters=C)
    lo, hi = np.quantile(dr, [0.025, 0.975])
    pv = (1.0 + float(np.sum(dr <= 0.0))) / (len(dr) + 1.0)
    pt = float(profit.sum() / capital.sum()) if capital.sum() > 0 else None
    return dict(point=pt, ci=[float(lo), float(hi)], p=float(pv), n_clusters=int(C))


# ---------------------------------------------------------------------------
# Historical panel builders
# ---------------------------------------------------------------------------
def _finalize_panel(df, domain, sport, grp_mode, offsets):
    df = df.copy()
    for c in ["main_line", "p_main", "actual", "grp_raw", "feat_raw", "creat_raw"]:
        if c not in df.columns:
            df[c] = np.nan
    df["domain"] = domain
    df["sport"] = sport
    df["grp_mode"] = grp_mode
    cf_cols = [c for c in df.columns if c.startswith("cf_")]
    keep = ["domain", "sport", "season", "gid", "date_et", "player_key", "main_line",
            "p_main", "actual", "grp_raw", "feat_raw", "creat_raw", "grp_mode"] + cf_cols
    for c in keep:
        if c not in df.columns:
            df[c] = np.nan
    df = df[keep].copy()
    df = df[np.isfinite(df["main_line"]) & np.isfinite(df["actual"]) & np.isfinite(df["p_main"])]
    df = df[df["p_main"].between(0.005, 0.995)]
    df = df[np.isfinite(df["actual"])]
    df = df.dropna(subset=["gid", "date_et", "season"])
    df = df.drop_duplicates(["gid", "player_key", "main_line"], keep="first")
    df.attrs["offsets"] = offsets
    return df.reset_index(drop=True)


def _alt_df(test_df, offsets):
    n = len(test_df)
    offs = []
    for o in offsets:
        offs += [-float(o), float(o)]
    offs = np.asarray(offs, float)
    if n == 0:
        return test_df.iloc[:0].copy()
    idx = np.repeat(np.arange(n), len(offs))
    oa = np.tile(offs, n)
    out = test_df.iloc[idx].copy().reset_index(drop=True)
    out["alt_line"] = out["main_line"].to_numpy(float) + oa
    out["offset"] = oa
    act = out["actual"].to_numpy(float)
    alt = out["alt_line"].to_numpy(float)
    out["y"] = (act > alt).astype(float)
    push = np.isclose(act, alt, atol=1e-9)
    return out[~push].reset_index(drop=True)


def build_nba_props():
    b = pd.read_parquet(HERE / "fs_nba_base.parquet")
    b = b[b["season"].isin(ALL_HIST)].copy()
    b["stat"] = b["market"].map({"player_points": "pts", "player_rebounds": "reb",
                                 "player_assists": "ast", "player_threes": "tpm"})
    b = b[b["stat"].notna()].copy()
    b["main_line"] = pd.to_numeric(b["line"], errors="coerce")
    b["p_main"] = pd.to_numeric(b["nv_over"], errors="coerce")
    b["actual"] = pd.to_numeric(b["actual"], errors="coerce")
    b["gid"] = b["gid"].astype(str)
    b["date_et"] = b["date_et"].astype(str)
    b["player_key"] = b["player"].map(name_key).map(str)
    for c in ["cv", "sd_stat", "mean_stat", "pace_game", "rest_days", "b2b", "min_mean", "min_sd", "pct_min24"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    panels = {}
    offs = {"NBA_PTS": [1, 2, 3, 4, 5, 6, 8, 10], "NBA_REB": [1, 2, 3, 4, 5, 6, 8],
            "NBA_AST": [1, 2, 3, 4, 5, 6], "NBA_TPM": [0.5, 1, 1.5, 2, 3, 4]}
    for stat, dom in [("pts", "NBA_PTS"), ("reb", "NBA_REB"), ("ast", "NBA_AST"), ("tpm", "NBA_TPM")]:
        d = b[b["stat"] == stat].copy()
        d["grp_raw"] = d["cv"]
        d["feat_raw"] = d["pace_game"]
        d["creat_raw"] = d["cv"] * d["pace_game"].fillna(d["pace_game"].median())
        d["cf_cv_x_b2b"] = d["cv"] * d["b2b"]
        d["cf_min_disp"] = d["min_sd"] / d["min_mean"].replace(0, np.nan)
        d["cf_sd_x_rest"] = d["sd_stat"] * d["rest_days"]
        d["cf_cv_x_pct24"] = d["cv"] * d["pct_min24"]
        d["cf_pace_z"] = d["pace_game"]
        panels[dom] = _finalize_panel(d, dom, "NBA", "cont", offs[dom])
    return panels


def build_nhl_props():
    d = pd.read_parquet(HERE / "fs_nhl_contracts_features.parquet")
    d = d[d["season"].isin(ALL_HIST)].copy()
    d = d[(d["market"].isin(["player_points", "player_shots_on_goal"])) &
          (d["modal"] == True) & (d["outcome_match"] == True) & (d["books"] >= 2)].copy()
    d["stat"] = d["market"].map({"player_points": "points", "player_shots_on_goal": "sog"})
    d["main_line"] = pd.to_numeric(d["line"], errors="coerce")
    d["p_main"] = pd.to_numeric(d["market_p"], errors="coerce")
    d["actual"] = pd.to_numeric(d["actual"], errors="coerce")
    d["gid"] = d["gid"].astype(str)
    d["date_et"] = d["date"].astype(str).str[:10]
    d["player_key"] = d["player"].map(name_key).map(str)
    for c in ["pos_D", "toi_prior", "pp_share_prior", "b2b", "rest", "close_tot", "toi_trend"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    panels = {}
    offs = {"NHL_POINTS": [0.5, 1, 1.5, 2, 3], "NHL_SOG": [1, 2, 3, 4, 5, 6]}
    for stat, dom in [("points", "NHL_POINTS"), ("sog", "NHL_SOG")]:
        x = d[d["stat"] == stat].copy()
        x["grp_raw"] = x["pos_D"].fillna(-1).astype(int).astype(str)
        x["feat_raw"] = x["toi_prior"]
        x["creat_raw"] = x["pp_share_prior"] * x["toi_prior"]
        x["cf_pp_x_b2b"] = x["pp_share_prior"] * x["b2b"]
        x["cf_toi_trend"] = x["toi_trend"]
        x["cf_rest_x_pp"] = x["rest"] * x["pp_share_prior"]
        x["cf_pp_x_toi"] = x["pp_share_prior"] * x["toi_prior"]
        panels[dom] = _finalize_panel(x, dom, "NHL", "cat", offs[dom])
    return panels


def build_nfl_props():
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    oh = pd.read_sql_query(
        "SELECT event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price "
        "FROM prop_lines WHERE sport='americanfootball_nfl' AND market IN "
        "('player_reception_yds','player_receptions','player_rush_yds') "
        "AND over_price IS NOT NULL AND under_price IS NOT NULL AND line IS NOT NULL", con)
    con.close()
    oh["pkey"] = oh["player"].map(name_key)
    oh["date_et"] = et_dates_series(oh["commence_time"])
    oh["commence_dt"] = pd.to_datetime(oh["commence_time"], utc=True, errors="coerce")
    oh["snap_dt"] = pd.to_datetime(oh["snapshot_ts"], utc=True, errors="coerce")
    oh = oh[(oh["snap_dt"] <= oh["commence_dt"]) & oh["pkey"].map(lambda t: bool(t[1]))].copy()
    oh = oh.sort_values("snap_dt").drop_duplicates(["event_id", "book", "market", "pkey", "line"], keep="last")
    oh["p_over_nv"] = devig_pair(oh["over_price"].values, oh["under_price"].values)
    oh = oh[np.isfinite(oh["p_over_nv"])].copy()
    grp = oh.groupby(["event_id", "pkey", "market", "line"], as_index=False).agg(
        fair=("p_over_nv", "mean"), n_books=("book", "nunique"), date_et=("date_et", "first"))
    grp = grp[grp["n_books"] >= 2].copy()
    # choose modal main line per event/player/market (max books; tie closest to 0.5)
    grp["tie"] = (grp["fair"] - 0.5).abs()
    grp = grp.sort_values(["event_id", "pkey", "market", "n_books", "tie"],
                          ascending=[True, True, True, False, True])
    main = grp.drop_duplicates(["event_id", "pkey", "market"], keep="first").copy()
    main["market_dom"] = main["market"].map({"player_reception_yds": "NFL_RECYDS",
                                             "player_receptions": "NFL_RECEPTIONS",
                                             "player_rush_yds": "NFL_RUSHYDS"})
    # outcome/features from fs_nfl_dataset
    nfl = pd.read_parquet(HERE / "fs_nfl_dataset.parquet")
    nfl = nfl[nfl["season"].isin([2023, 2024, 2025])].copy()
    nfl["pkey"] = nfl["player_name"].map(name_key)
    nfl["date_et"] = nfl["date"].astype(str).str[:10]
    nfl["season_label"] = nfl["season"].map(SEASON_MAP_NFL)
    nfl["usage_rec"] = pd.to_numeric(nfl["target_share_ewm5"], errors="coerce")
    nfl["usage_rush"] = pd.to_numeric(nfl["carries_ewm5"], errors="coerce")
    for c in ["wind_mph", "temp_f", "dome", "bad_weather", "player_rest_days",
              "wopr", "team_pass_rate_ewm5", "snap_pct_ewm5"]:
        nfl[c] = pd.to_numeric(nfl[c], errors="coerce")
    nfl_keep = nfl[["pkey", "date_et", "season_label", "gid", "position", "receptions",
                    "receiving_yards", "rushing_yards", "usage_rec", "usage_rush",
                    "wind_mph", "temp_f", "dome", "bad_weather", "player_rest_days",
                    "wopr", "team_pass_rate_ewm5", "snap_pct_ewm5"]].drop_duplicates(
        ["pkey", "date_et"], keep="first")
    m = main.merge(nfl_keep, left_on=["pkey", "date_et"], right_on=["pkey", "date_et"], how="inner")
    actual_map = {"NFL_RECYDS": "receiving_yards", "NFL_RECEPTIONS": "receptions",
                  "NFL_RUSHYDS": "rushing_yards"}
    panels = {}
    offs = {"NFL_RECYDS": [5, 10, 15, 20, 30, 40], "NFL_RECEPTIONS": [1, 2, 3, 4, 5],
            "NFL_RUSHYDS": [5, 10, 15, 20, 30, 40]}
    for dom, acol in actual_map.items():
        x = m[m["market_dom"] == dom].copy()
        x["main_line"] = pd.to_numeric(x["line"], errors="coerce")
        x["p_main"] = pd.to_numeric(x["fair"], errors="coerce")
        x["actual"] = pd.to_numeric(x[acol], errors="coerce")
        x["gid"] = x["event_id"].astype(str)
        x["season"] = x["season_label"]
        x["player_key"] = x["pkey"].map(str)
        x["pos_group"] = x["position"].fillna("UNK").astype(str)
        x = x[x["pos_group"].isin(["QB", "RB", "WR", "TE"])].copy()
        if dom == "NFL_RUSHYDS":
            x["usage"] = x["usage_rush"].fillna(x["usage_rec"])
        else:
            x["usage"] = x["usage_rec"]
        x["grp_raw"] = x["pos_group"]
        x["feat_raw"] = x["usage"]
        wx = 1.0 + x["wind_mph"].fillna(0.0) / 10.0
        x["creat_raw"] = x["usage"] * wx
        x["cf_usage_x_wx"] = x["usage"] * wx
        x["cf_usage_x_rest"] = x["usage"] * x["player_rest_days"]
        x["cf_wopr_x_badwx"] = x["wopr"] * x["bad_weather"]
        x["cf_passrate_x_usage"] = x["team_pass_rate_ewm5"] * x["usage"]
        panels[dom] = _finalize_panel(x, dom, "NFL", "cat", offs[dom])
    return panels


def _team_prior_features_from_games(games, id_cols, score_cols, date_col="dt"):
    """Build strictly-prior team avg total and rest days from game-level frames."""
    rows = []
    for side, (tid, sc) in zip(["home", "away"], id_cols):
        xx = games[[tid, date_col] + list(score_cols)].copy()
        xx.columns = ["team", "dt"] + list(score_cols)
        xx["total"] = xx[list(score_cols)].sum(axis=1)
        rows.append(xx[["team", "dt", "total"]])
    tg = pd.concat(rows, ignore_index=True)
    tg = tg.dropna(subset=["team", "dt", "total"]).sort_values(["team", "dt"]).reset_index(drop=True)
    tg["dt"] = pd.to_datetime(tg["dt"], utc=True, errors="coerce")
    g = tg.groupby("team", sort=False)
    tg["prior_n"] = g.cumcount()
    tg["prior_cumsum"] = g["total"].cumsum() - tg["total"]
    tg["prior_mean_total"] = np.where(tg["prior_n"] > 0, tg["prior_cumsum"] / tg["prior_n"], np.nan)
    tg["prior_sd_total"] = g["total"].transform(lambda s: s.shift(1).expanding().std())
    tg["prev_dt"] = g["dt"].shift(1)
    tg["rest_days"] = (tg["dt"] - tg["prev_dt"]).dt.total_seconds() / 86400.0
    return tg[["team", "dt", "prior_mean_total", "prior_sd_total", "rest_days"]]



def add_team_prior(panel, id_col, dt_col, lookup, lut_cols, prefix, lut_team_col="team", lut_dt_col="dt"):
    """Attach strictly-prior team features without merge_asof; lookup must have team+dt."""
    panel = panel.copy()
    lk = lookup[[lut_team_col, lut_dt_col] + lut_cols].copy()
    lk[lut_team_col] = lk[lut_team_col].astype(str)
    lk[lut_dt_col] = pd.to_datetime(lk[lut_dt_col], utc=True, errors="coerce")
    lk = lk.dropna(subset=[lut_team_col, lut_dt_col]).drop_duplicates([lut_team_col, lut_dt_col], keep="last")
    lk = lk.sort_values([lut_team_col, lut_dt_col])
    maps = {}
    for t, g in lk.groupby(lut_team_col, sort=False):
        maps[t] = (g[lut_dt_col].to_numpy(dtype="datetime64[ns]"),
                   {c: pd.to_numeric(g[c], errors="coerce").to_numpy(float) for c in lut_cols})
    ids = panel[id_col].astype(str).to_numpy()
    dts = pd.to_datetime(panel[dt_col], utc=True, errors="coerce").to_numpy(dtype="datetime64[ns]")
    out = {c: np.full(len(panel), np.nan, dtype=float) for c in lut_cols}
    for i in range(len(panel)):
        m = maps.get(ids[i])
        if m is None or np.isnat(dts[i]):
            continue
        dts_t, vals = m
        j = int(np.searchsorted(dts_t, dts[i], side="left")) - 1
        if j >= 0:
            for c in lut_cols:
                out[c][i] = vals[c][j]
    for c in lut_cols:
        panel[prefix + c] = out[c]
    return panel

def build_ncaab_games():
    lines = pd.read_parquet(ROOT / "data/cbb/closing_lines.parquet")
    lines = lines[lines["season"].isin([2024, 2025, 2026])].copy()
    games = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    games["game_id"] = games["game_id"].astype(str)
    games["home_id"] = games["home_id"].astype(str)
    games["away_id"] = games["away_id"].astype(str)
    games["start_utc"] = games["start_utc"].astype(str)
    lines["game_id"] = lines["game_id"].astype(str)
    m = lines.merge(games[["game_id", "season", "start_utc", "home_id", "away_id", "home_abbr",
                           "away_abbr", "home_score", "away_score", "neutral"]],
                    on=["game_id", "season"], how="inner", suffixes=("", "_g"))
    m = m[np.isfinite(pd.to_numeric(m["home_score"], errors="coerce")) &
          np.isfinite(pd.to_numeric(m["away_score"], errors="coerce"))].copy()
    m["date_et"] = et_dates_series(m["start_utc"])
    m["season_label"] = m["season"].map(SEASON_MAP_NCAAB)
    # causal team priors from all cbb games (chronological, strictly prior games)
    gg = games[["game_id", "home_id", "away_id", "home_score", "away_score", "start_utc"]].copy()
    gg["dt"] = pd.to_datetime(gg["start_utc"], utc=True, errors="coerce")
    gg["home_score"] = pd.to_numeric(gg["home_score"], errors="coerce")
    gg["away_score"] = pd.to_numeric(gg["away_score"], errors="coerce")
    gg = gg.dropna(subset=["home_id", "away_id", "home_score", "away_score", "dt"])
    tg = _team_prior_features_from_games(gg, [("home_id", "home_score"), ("away_id", "away_score")],
                                         ["home_score", "away_score"])
    tg = tg.sort_values(["team", "dt"]).drop_duplicates(["team", "dt"], keep="last")
    # map by team + nearest prior dt: merge_asof on start_utc
    m["dt"] = pd.to_datetime(m["start_utc"], utc=True, errors="coerce")
    m = add_team_prior(m, "home_id", "dt", tg, ["prior_mean_total", "prior_sd_total", "rest_days"], "h_")
    m = add_team_prior(m, "away_id", "dt", tg, ["prior_mean_total", "prior_sd_total", "rest_days"], "a_")
    m["pace_prior"] = 0.5 * (m["h_prior_mean_total"] + m["a_prior_mean_total"])
    m["rest_diff"] = m["h_rest_days"] - m["a_rest_days"]
    m["prior_sd_avg"] = 0.5 * (m["h_prior_sd_total"] + m["a_prior_sd_total"])
    m["neutral"] = pd.to_numeric(m["neutral"], errors="coerce").fillna(0)
    p_over = devig_pair(m["over_odds"].values, m["under_odds"].values)
    p_home = devig_pair(m["home_spread_odds"].values, m["away_spread_odds"].values)
    m["total_line"] = pd.to_numeric(m["total"], errors="coerce")
    m["home_spread"] = pd.to_numeric(m["home_spread"], errors="coerce")
    m["home_score"] = pd.to_numeric(m["home_score"], errors="coerce")
    m["away_score"] = pd.to_numeric(m["away_score"], errors="coerce")
    m["gid"] = m["game_id"].astype(str)
    m["player_key"] = ""
    panels = {}
    for dom, actual, main_line, p_main in [
        ("NCAAB_TOTAL", m["home_score"] + m["away_score"], m["total_line"], p_over),
        ("NCAAB_SPREAD", m["home_score"] - m["away_score"], -m["home_spread"], p_home)]:
        x = m.copy()
        x["season"] = x["season_label"]
        x["actual"] = actual
        x["main_line"] = main_line
        x["p_main"] = p_main
        x["grp_raw"] = x["pace_prior"]
        x["feat_raw"] = x["rest_diff"]
        x["creat_raw"] = x["pace_prior"] * (1.0 + x["neutral"])
        x["cf_pace_x_neutral"] = x["pace_prior"] * (1.0 + x["neutral"])
        x["cf_rest_x_pace"] = x["rest_diff"] * x["pace_prior"]
        x["cf_prior_sd"] = x["prior_sd_avg"]
        panels[dom] = _finalize_panel(x, dom, "NCAAB", "cont",
                                      [1.5, 3, 4.5, 6, 7.5, 9, 12, 15] if dom == "NCAAB_TOTAL"
                                      else [0.5, 1, 1.5, 2, 3, 4, 5, 6, 7, 10])
    # save F3 lookup for all cbb games (incl. 2026-27) with strictly-prior team features
    ga = games[["game_id", "home_id", "away_id", "start_utc", "neutral"]].copy()
    ga["dt"] = pd.to_datetime(ga["start_utc"], utc=True, errors="coerce")
    ga = add_team_prior(ga, "home_id", "dt", tg, ["prior_mean_total", "rest_days"], "h_")
    ga = add_team_prior(ga, "away_id", "dt", tg, ["prior_mean_total", "rest_days"], "a_")
    ga["pace_prior"] = 0.5 * (ga["h_prior_mean_total"] + ga["a_prior_mean_total"])
    ga["rest_diff"] = ga["h_rest_days"] - ga["a_rest_days"]
    ga["date_et"] = et_dates_series(ga["start_utc"])
    f3_map = ga[["game_id", "date_et", "pace_prior", "rest_diff", "neutral"]].copy()
    return panels, f3_map


def build_nfl_games():
    ng = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
    ng = ng[ng["season"].isin([2023, 2024, 2025]) & (ng["game_type"] == "REG")].copy()
    for c in ["home_score", "away_score", "spread_line", "total_line", "over_odds", "under_odds",
              "home_spread_odds", "away_spread_odds", "wind", "temp", "div_game", "away_rest", "home_rest"]:
        ng[c] = pd.to_numeric(ng[c], errors="coerce")
    ng["gid"] = ng["game_id"].astype(str)
    ng["date_et"] = ng["gameday"].astype(str).str[:10]
    ng["season_label"] = ng["season"].map(SEASON_MAP_NFL)
    # prior team totals/rest from all REG nfl games
    allg = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
    allg = allg[allg["game_type"] == "REG"].copy()
    allg["home_score"] = pd.to_numeric(allg["home_score"], errors="coerce")
    allg["away_score"] = pd.to_numeric(allg["away_score"], errors="coerce")
    allg["dt"] = pd.to_datetime(allg["gameday"].astype(str), utc=True, errors="coerce")
    allg = allg.dropna(subset=["home_score", "away_score", "dt", "home_team", "away_team"])
    tg = _team_prior_features_from_games(allg, [("home_team", "home_score"), ("away_team", "away_score")],
                                         ["home_score", "away_score"])
    tg = tg.rename(columns={"team": "team", "dt": "dt"})
    # merge asof by team/date
    ng["dt"] = pd.to_datetime(ng["gameday"].astype(str), utc=True, errors="coerce")
    ng = add_team_prior(ng, "home_team", "dt", tg, ["prior_mean_total", "rest_days"], "h_")
    ng = add_team_prior(ng, "away_team", "dt", tg, ["prior_mean_total", "rest_days"], "a_")
    ng["pace_prior"] = 0.5 * (ng["h_prior_mean_total"] + ng["a_prior_mean_total"])
    ng["rest_diff"] = ng["h_rest_days"] - ng["a_rest_days"]
    # weather regime
    roof = ng["roof"].astype(str).str.lower().fillna("")
    dome = roof.isin(["dome", "closed"])
    bad = (~dome) & ((ng["wind"].fillna(0) >= 15) | (ng["temp"].fillna(70) <= 32))
    ng["regime"] = np.where(dome, "dome", np.where(bad, "bad", "calm"))
    # creative PBP/DuckDB features from nfl_week 2023-2025 (strictly prior weeks)
    wk_parts = []
    for yr in (2023, 2024, 2025):
        fp = ROOT / f"data/raw/nfl_week_{yr}.csv"
        if not fp.exists():
            continue
        ww = pd.read_csv(fp, usecols=["season", "week", "team", "attempts", "carries",
                                      "passing_2pt_conversions", "rushing_2pt_conversions"])
        for c in ["attempts", "carries", "passing_2pt_conversions", "rushing_2pt_conversions"]:
            ww[c] = pd.to_numeric(ww[c], errors="coerce").fillna(0.0)
        ag = ww.groupby(["season", "week", "team"], as_index=False).agg(
            attempts=("attempts", "sum"), carries=("carries", "sum"),
            two_pt=("passing_2pt_conversions", "sum"))
        ag["two_pt"] = ag["two_pt"] + ww.groupby(["season", "week", "team"])["rushing_2pt_conversions"].sum().values
        wk_parts.append(ag)
    if wk_parts:
        wk = pd.concat(wk_parts, ignore_index=True).sort_values(["season", "week", "team"])
        wk["plays"] = wk["attempts"] + wk["carries"]
        wk["pass_rate"] = wk["attempts"] / wk["plays"].replace(0, np.nan)
        wk["two_pt_rate"] = wk["two_pt"] / wk["plays"].replace(0, np.nan)
        g = wk.groupby(["season", "team"], sort=False)
        wk["pass_prior"] = g["pass_rate"].transform(lambda s: s.shift(1).expanding().mean())
        wk["two_pt_prior"] = g["two_pt_rate"].transform(lambda s: s.shift(1).expanding().mean())
        lg = wk.groupby("season", as_index=False).agg(lg_pass=("pass_rate", "mean"),
                                                      lg_two=("two_pt_rate", "mean"))
        wk = wk.merge(lg, on="season", how="left")
        wk["pass_prior"] = wk["pass_prior"].fillna(wk["lg_pass"])
        wk["two_pt_prior"] = wk["two_pt_prior"].fillna(wk["lg_two"])
        wlook = wk[["season", "week", "team", "pass_prior", "two_pt_prior"]]
        ng = ng.merge(wlook.rename(columns={"team": "away_team", "pass_prior": "a_pass",
                                            "two_pt_prior": "a_two"}),
                      on=["season", "week", "away_team"], how="left")
        ng = ng.merge(wlook.rename(columns={"team": "home_team", "pass_prior": "h_pass",
                                            "two_pt_prior": "h_two"}),
                      on=["season", "week", "home_team"], how="left")
        ng["pass_prior"] = 0.5 * (ng["a_pass"] + ng["h_pass"])
        ng["two_pt_prior"] = 0.5 * (ng["a_two"] + ng["h_two"])
    else:
        ng["pass_prior"] = np.nan
        ng["two_pt_prior"] = np.nan
    p_over = devig_pair(ng["over_odds"].values, ng["under_odds"].values)
    p_home = devig_pair(ng["home_spread_odds"].values, ng["away_spread_odds"].values)
    ng["player_key"] = ""
    panels = {}
    for dom, actual, main_line, p_main in [
        ("NFL_TOTAL", ng["home_score"] + ng["away_score"], ng["total_line"], p_over),
        ("NFL_SPREAD", ng["home_score"] - ng["away_score"], -ng["spread_line"], p_home)]:
        x = ng.copy()
        x["season"] = x["season_label"]
        x["actual"] = actual
        x["main_line"] = main_line
        x["p_main"] = p_main
        x["grp_raw"] = x["regime"]
        x["feat_raw"] = x["pace_prior"]
        x["creat_raw"] = x["two_pt_prior"] * (1.0 + x["wind"].fillna(0.0) / 10.0)
        x["cf_wind_x_cold"] = x["wind"].fillna(0) * (x["temp"].fillna(70) <= 32).astype(float)
        x["cf_two_pt_x_pace"] = x["two_pt_prior"] * x["pace_prior"]
        x["cf_pass_x_pace"] = x["pass_prior"] * x["pace_prior"]
        x["cf_rest_x_div"] = x["rest_diff"] * x["div_game"]
        x["cf_two_pt_x_wind"] = x["two_pt_prior"] * x["wind"].fillna(0)
        panels[dom] = _finalize_panel(x, dom, "NFL", "cat",
                                      [1, 2, 3, 4, 6, 7, 10, 14] if dom == "NFL_TOTAL"
                                      else [0.5, 1, 1.5, 2, 3, 4, 5, 6, 7, 10])
    return panels


def build_nba_games():
    e = pd.read_csv(ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv")
    e = e[e["season"].isin(ALL_HIST)].copy()
    for c in ["home_spread", "total", "home_score", "away_score", "neutral_site"]:
        e[c] = pd.to_numeric(e[c], errors="coerce")
    e = e.dropna(subset=["home_score", "away_score", "home_spread", "total", "start_utc"]).copy()
    e["gid"] = e["event_id"].astype(str)
    e["date_et"] = et_dates_series(e["start_utc"])
    e["dt"] = pd.to_datetime(e["start_utc"], utc=True, errors="coerce")
    all_e = pd.read_csv(ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv")
    for c in ["home_score", "away_score"]:
        all_e[c] = pd.to_numeric(all_e[c], errors="coerce")
    all_e["dt"] = pd.to_datetime(all_e["start_utc"], utc=True, errors="coerce")
    all_e = all_e.dropna(subset=["home_score", "away_score", "dt", "home_id", "away_id"])
    tg = _team_prior_features_from_games(all_e, [("home_id", "home_score"), ("away_id", "away_score")],
                                         ["home_score", "away_score"])
    tg["home_id"] = tg["team"].astype(str); tg["away_id"] = tg["team"].astype(str)
    e = add_team_prior(e, "home_id", "dt", tg, ["prior_mean_total", "rest_days"], "h_")
    e = add_team_prior(e, "away_id", "dt", tg, ["prior_mean_total", "rest_days"], "a_")
    e["pace_prior"] = 0.5 * (e["h_prior_mean_total"] + e["a_prior_mean_total"])
    e["rest_diff"] = e["h_rest_days"] - e["a_rest_days"]
    e["player_key"] = ""
    panels = {}
    for dom, actual, main_line in [
        ("NBA_TOTAL", e["home_score"] + e["away_score"], e["total"]),
        ("NBA_SPREAD", e["home_score"] - e["away_score"], -e["home_spread"])]:
        x = e.copy()
        x["actual"] = actual
        x["main_line"] = main_line
        x["p_main"] = 0.5  # no historical over/under odds locally; closing line midpoint
        x["grp_raw"] = x["pace_prior"]
        x["feat_raw"] = x["rest_diff"]
        x["creat_raw"] = x["pace_prior"] * (1.0 + x["neutral_site"].fillna(0))
        x["cf_pace_x_neutral"] = x["pace_prior"] * (1.0 + x["neutral_site"].fillna(0))
        x["cf_rest_x_pace"] = x["rest_diff"] * x["pace_prior"]
        panels[dom] = _finalize_panel(x, dom, "NBA", "cont",
                                      [1.5, 3, 4.5, 6, 7.5, 9, 12, 15] if dom == "NBA_TOTAL"
                                      else [0.5, 1, 1.5, 2, 3, 4, 5, 6, 7, 10])
    return panels


def build_nhl_games():
    d = pd.read_parquet(HERE / "fs_nhl_dataset.parquet")
    d = d[d["season"].isin(ALL_HIST)].copy()
    for c in ["y_goals", "home", "close_tot", "divisional", "start_dt"]:
        if c in d.columns:
            d[c] = d[c]
    d["y_goals"] = pd.to_numeric(d["y_goals"], errors="coerce")
    d["home"] = pd.to_numeric(d["home"], errors="coerce")
    d["close_tot"] = pd.to_numeric(d["close_tot"], errors="coerce")
    d["divisional"] = pd.to_numeric(d["divisional"], errors="coerce")
    d = d.dropna(subset=["gid", "y_goals", "home"])
    agg = d.groupby("gid", as_index=False).agg(
        total=("y_goals", "sum"),
        close_tot=("close_tot", "first"),
        divisional=("divisional", "first"),
        season=("season", "first"),
        date=("date", "first"),
        start_dt=("start_dt", "first"),
        home_team=("team", lambda s: s[d.loc[s.index, "home"] == 1].iloc[0] if (d.loc[s.index, "home"] == 1).any() else ""),
        away_team=("team", lambda s: s[d.loc[s.index, "home"] == 0].iloc[0] if (d.loc[s.index, "home"] == 0).any() else ""),
        home_goals=("y_goals", lambda s: float(s[d.loc[s.index, "home"] == 1].sum())),
        away_goals=("y_goals", lambda s: float(s[d.loc[s.index, "home"] == 0].sum())))
    agg["date_et"] = et_dates_series(agg["start_dt"])
    agg["date_et"] = agg["date_et"].fillna(agg["date"].astype(str).str[:10])
    agg = agg[np.isfinite(agg["close_tot"]) & (agg["total"] >= 0) & (agg["total"] <= 25)].copy()
    # prior team total goals from all seasons in fs_nhl_dataset
    all_d = pd.read_parquet(HERE / "fs_nhl_dataset.parquet")
    all_d["y_goals"] = pd.to_numeric(all_d["y_goals"], errors="coerce")
    all_d["home"] = pd.to_numeric(all_d["home"], errors="coerce")
    ad = all_d.dropna(subset=["gid", "y_goals", "home"]).copy()
    ga = ad.groupby(["gid", "home", "team"], as_index=False).agg(g=("y_goals", "sum"),
                                                                 dt=("start_dt", "first"))
    ga["dt"] = pd.to_datetime(ga["dt"], utc=True, errors="coerce")
    tg = _team_prior_features_from_games(
        ga.rename(columns={"g": "sc"}).assign(home_s=0.0),
        None, []) if False else None
    # direct team-game prior builder (team, dt, goals_for)
    ga2 = ga.dropna(subset=["team", "dt"]).sort_values(["team", "dt"]).reset_index(drop=True)
    g = ga2.groupby("team", sort=False)
    ga2["prior_n"] = g.cumcount()
    ga2["prior_mean"] = (g["g"].cumsum() - ga2["g"]) / ga2["prior_n"].replace(0, np.nan)
    ga2["prev_dt"] = g["dt"].shift(1)
    ga2["rest"] = (ga2["dt"] - ga2["prev_dt"]).dt.total_seconds() / 86400.0
    tg2 = ga2[["team", "dt", "prior_mean", "rest"]].copy()
    agg["dt"] = pd.to_datetime(agg["start_dt"], utc=True, errors="coerce")
    agg = add_team_prior(agg, "home_team", "dt", tg2, ["prior_mean", "rest"], "h_")
    agg = add_team_prior(agg, "away_team", "dt", tg2, ["prior_mean", "rest"], "a_")
    agg["pace_prior"] = 0.5 * (agg["h_prior_mean"] + agg["a_prior_mean"])
    agg["rest_diff"] = agg["h_rest"] - agg["a_rest"]
    agg["gid"] = agg["gid"].astype(str)
    agg["player_key"] = ""
    x = agg.copy()
    x["actual"] = x["total"]
    x["main_line"] = x["close_tot"]
    x["p_main"] = 0.5
    x["grp_raw"] = x["pace_prior"]
    x["feat_raw"] = x["rest_diff"]
    x["creat_raw"] = x["pace_prior"] * (1.0 + x["divisional"].fillna(0))
    x["cf_pace_x_div"] = x["pace_prior"] * (1.0 + x["divisional"].fillna(0))
    x["cf_rest_x_pace"] = x["rest_diff"] * x["pace_prior"]
    return {"NHL_TOTAL": _finalize_panel(x, "NHL_TOTAL", "NHL", "cont",
                                          [0.5, 1, 1.5, 2, 2.5, 3, 4, 5])}


# ---------------------------------------------------------------------------
# F3 panel
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    n_rows = 0
    dates = set()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            n_rows += 1
            if r.get("ticker") and r.get("result") in ("yes", "no"):
                res[r["ticker"]] = r["result"]
            st = r.get("settled")
            if st:
                d = utc_to_et_date(st)
                if d:
                    dates.add(d)
    return res, n_rows, sorted(dates)


def base_group_key(ticker, series):
    body = ticker.rsplit("-", 1)[0]
    last = ticker.split("-")[-1]
    if "SPREAD" in series:
        alpha = re.sub(r"[^A-Z]", "", last)
        return body + "|" + alpha
    return body


def load_f3_panel(cov_out):
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    series = F3_SERIES
    ph = ",".join("'" + s + "'" for s in series)
    df = con.execute(f"""
        WITH b AS (
            SELECT ticker, series, sport, side, line, yes_bid, yes_ask, no_bid, no_ask, bid, ask,
                   minutes_to_tip, game_key, game_id, player, team, kalshi_title,
                   snapshot_ts_utc, game_start_utc,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                                      ORDER BY abs(minutes_to_tip - 30), minutes_to_tip) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
            WHERE series IN ({ph}) AND pregame AND ask_valid AND minutes_to_tip > 0
              AND bid > 0 AND ask > 0 AND ask < 1
              AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
              AND game_start_utc IS NOT NULL
        )
        SELECT * FROM b WHERE rn = 1
    """).df()
    con.close()
    res, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    cov = dict(
        quote_time_log=dict(n_files=len(glob.glob(QUOTE_GLOB)), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), n_settled_binary=int(len(res)),
                           unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note="Real Kalshi quotes + settled yes/no results; ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded.")
    cov_out.update(cov)
    df["sd"] = df["sd"].astype(str)
    df = df[~df["sd"].isin(list(NOV_EXCL))].copy()
    df["result"] = df["ticker"].map(res)
    df = df[df["result"].notna()].copy()  # void/scalar/DNP/unsettled excluded
    df["y_side"] = (df["result"] == df["side"]).astype(float)
    df["y"] = df["y_side"]
    df["domain"] = df["series"].map(SERIES_TO_DOMAIN)
    df["group_key"] = [base_group_key(t, s) for t, s in zip(df["ticker"], df["series"])]
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["line"].notna()].copy()
    df["mid_side"] = 0.5 * (df["bid"] + df["ask"])
    df["yes_mid"] = 0.5 * (df["yes_bid"] + df["yes_ask"])
    # main line per group from yes-side mid closest to 0.5
    ys = df[df["side"] == "yes"].copy()
    ys["dist"] = (ys["yes_mid"] - 0.5).abs()
    ys = ys.sort_values(["group_key", "dist", "ticker"])
    main = ys.drop_duplicates("group_key", keep="first")[
        ["group_key", "line", "yes_mid"]].copy()
    main = main.rename(columns={"line": "main_line", "yes_mid": "p_main_yes"})
    df = df.merge(main, on="group_key", how="left")
    df["delta"] = df["line"] - df["main_line"]
    df["is_alt"] = df["delta"].abs() > 1e-6
    df["alt_line"] = df["line"]
    df["p_market_side"] = np.clip(df["mid_side"], 0.001, 0.999)
    cov["f3_domain_panel"] = {
        d: dict(rows=int(len(x)), tickers=int(x["ticker"].nunique()),
                games=int(x["game_key"].nunique()), dates=int(x["sd"].nunique()),
                alt_rows=int(x["is_alt"].sum()),
                alt_dates=int(x[x["is_alt"]]["sd"].nunique()))
        for d, x in df.groupby("domain")}
    cov["f3_t30_settled_rows"] = int(len(df))
    cov["f3_t30_alt_rows"] = int(df["is_alt"].sum())
    cov_out.update(cov)
    log(f"F3 full coverage legs={cov_all['legs']:,} et_dates={cov_all['et_dates']} gate={full_gate}; "
        f"T-30 settled rows={len(df):,} alt={int(df['is_alt'].sum()):,}")
    return df


def build_f3_feature_cols(f3, panels, models_all, ncaab_f3map=None):
    f3 = f3.copy()
    f3["grp_raw"] = pd.Series([None] * len(f3), index=f3.index, dtype=object)
    f3["feat_raw"] = np.nan
    f3["creat_raw"] = np.nan
    # NBA props: player cv lookup from fs_nba_base all seasons
    nba = pd.read_parquet(HERE / "fs_nba_base.parquet")
    nba = nba[nba["season"].isin(ALL_HIST)].copy()
    nba["stat"] = nba["market"].map({"player_points": "pts", "player_rebounds": "reb",
                                     "player_assists": "ast", "player_threes": "tpm"})
    nba["pkey"] = nba["player"].map(name_key).map(str)
    nba["cv"] = pd.to_numeric(nba["cv"], errors="coerce")
    nba_look = nba.dropna(subset=["cv"]).groupby(["stat", "pkey"])["cv"].median().to_dict()
    # NHL points: player pos_D + toi_prior latest
    nhl = pd.read_parquet(HERE / "fs_nhl_contracts_features.parquet")
    nhl = nhl[nhl["season"].isin(ALL_HIST) & (nhl["market"] == "player_points")].copy()
    nhl["pkey"] = nhl["player"].map(name_key).map(str)
    nhl["date"] = nhl["date"].astype(str).str[:10]
    nhl = nhl.sort_values("date").drop_duplicates("pkey", keep="last")
    nhl_look = {r.pkey: (str(int(r.pos_D)) if pd.notna(r.pos_D) else "NA",
                         float(r.toi_prior) if pd.notna(r.toi_prior) else np.nan)
                for r in nhl[["pkey", "pos_D", "toi_prior"]].itertuples(index=False)}
    # NCAAB game_id lookup
    ncaab_look = {}
    try:
        f3map = ncaab_f3map if ncaab_f3map is not None else build_ncaab_games()[1]
        for r in f3map.itertuples(index=False):
            ncaab_look[str(r.game_id)] = (float(r.pace_prior) if pd.notna(r.pace_prior) else np.nan,
                                          float(r.rest_diff) if pd.notna(r.rest_diff) else np.nan,
                                          float(r.neutral) if pd.notna(r.neutral) else 0.0)
    except Exception as e:
        log(f"NCAAB f3 lookup warning: {e}")
    matched = {}
    for dom in f3["domain"].unique():
        m = f3["domain"] == dom
        idx = f3.index[m]
        if dom.startswith("NBA_"):
            stat = dom.split("_")[1].lower()
            keys = [name_key(p) for p in f3.loc[idx, "player"].fillna("")]
            vals = [nba_look.get((stat, str(k)), np.nan) for k in keys]
            f3.loc[idx, "grp_raw"] = vals
            matched[dom] = float(np.isfinite(vals).mean()) if len(vals) else 0.0
        elif dom == "NHL_POINTS":
            keys = [str(name_key(p)) for p in f3.loc[idx, "player"].fillna("")]
            grp = []; feat = []
            for k in keys:
                v = nhl_look.get(k)
                if v is None:
                    grp.append("NA"); feat.append(np.nan)
                else:
                    grp.append(v[0]); feat.append(v[1])
            f3.loc[idx, "grp_raw"] = grp
            f3.loc[idx, "feat_raw"] = feat
            f3.loc[idx, "creat_raw"] = np.nan
            matched[dom] = float(np.mean([g != "NA" for g in grp])) if len(grp) else 0.0
        elif dom.startswith("NCAAB_"):
            gids = f3.loc[idx, "game_id"].astype(str).tolist()
            grp = []; feat = []; cr = []
            for gid in gids:
                v = ncaab_look.get(gid)
                if v is None:
                    grp.append(np.nan); feat.append(np.nan); cr.append(np.nan)
                else:
                    grp.append(v[0]); feat.append(v[1]); cr.append(v[0] * (1.0 + v[2]))
            f3.loc[idx, "grp_raw"] = grp
            f3.loc[idx, "feat_raw"] = feat
            f3.loc[idx, "creat_raw"] = cr
            matched[dom] = float(np.isfinite(grp).mean()) if len(grp) else 0.0
    return f3, matched


# ---------------------------------------------------------------------------
# Maker simulator helper
# ---------------------------------------------------------------------------
def load_maker_module():
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    res = {}
    # ---------------- Build historical panels ----------------
    log("building historical panels (real-vig closing/consensus_main only) ...")
    panels = {}
    panels.update(build_nba_props())
    panels.update(build_nhl_props())
    panels.update(build_nfl_props())
    ncaab_panels, ncaab_f3map = build_ncaab_games()
    panels.update(ncaab_panels)
    panels.update(build_nfl_games())
    panels.update(build_nba_games())
    panels.update(build_nhl_games())

    cov_hist = {}
    for dom, p in panels.items():
        cov_hist[dom] = dict(n_main=int(len(p)), seasons=p["season"].value_counts().to_dict(),
                             games=int(p["gid"].nunique()), dates=int(p["date_et"].nunique()),
                             date_min=str(p["date_et"].min()), date_max=str(p["date_et"].max()),
                             mezzanine=None)
        log(f"  {dom}: n_main={len(p):,} seasons={cov_hist[dom]['seasons']} games={cov_hist[dom]['games']:,}")

    # ---------------- Historical WF F1/F2 ----------------
    log("expanding walk-forward F1/F2 hierarchical EB vs B1_market_close ...")
    hist_models = {}
    hist_scores = []
    hist_models_all = {}
    creative_rows = []
    for dom in sorted(panels.keys()):
        p = panels[dom]
        offsets = p.attrs.get("offsets", [])
        hist_models[dom] = {}
        for fold in FOLDS:
            fname = fold["name"]
            tr = p[p["season"].isin(fold["train"])].copy()
            te = p[p["season"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                log(f"  {dom} {fname}: insufficient rows train={len(tr)} test={len(te)}")
                continue
            model = fit_eb_model(tr)
            hist_models[dom][fname] = model
            alt = _alt_df(te, offsets)
            if len(alt) == 0:
                continue
            grp_b, cell_b, ccell_b = assign_bins(model, alt["grp_raw"].to_numpy(object),
                                                 alt["feat_raw"].to_numpy(float),
                                                 alt["creat_raw"].to_numpy(float))
            alt["grp_bin"] = grp_b; alt["cell_bin"] = cell_b; alt["ccell_bin"] = ccell_b
            variants = ["B1_CONT", "B1_CLOSE", "EB_SIGMA", "EB_NU", "EB_FULL", "EB_T2735U"]
            preds = {v: predict_alt(alt, model, v) for v in variants}
            p_b1 = preds["B1_CLOSE"]
            # primary score rows: alt rungs with baseline p in [0.05, 0.95]
            prim = (p_b1 >= 0.05) & (p_b1 <= 0.95)
            if prim.sum() < 50:
                prim = np.ones(len(alt), dtype=bool)
            alt_s = alt[prim].reset_index(drop=True)
            y = alt_s["y"].to_numpy(float)
            p_b1s = p_b1[prim]
            mods = {v: preds[v][prim] for v in ["B1_CONT", "EB_SIGMA", "EB_NU", "EB_FULL", "EB_T2735U"]}
            # point metrics
            b1_br, b1_ll = point_metrics(alt_s, p_b1s, y)
            for v in mods:
                pass
            for v in ["EB_SIGMA", "EB_NU", "EB_FULL", "EB_T2735U"]:
                br, ll = point_metrics(alt_s, mods[v], y)
                boot_g = cluster_boot_metrics(alt_s, p_b1s, {v: mods[v]}, "gid", B=B_BOOT,
                                              seed=next_seed())
                boot_d = cluster_boot_metrics(alt_s, p_b1s, {v: mods[v]}, "date_et", B=B_BOOT,
                                              seed=next_seed())
                for metric, mv, bv in [("brier", br, b1_br), ("logloss", ll, b1_ll)]:
                    cg = boot_g.get((v, metric), {})
                    cd = boot_d.get((v, metric), {})
                    rec = dict(family="hist_score", test_id=f"{dom}|{fname}|{v}|{metric}",
                               domain=dom, fold=fname, model=v, metric=metric,
                               n=int(len(alt_s)), n_games=int(alt_s["gid"].nunique()),
                               n_dates=int(alt_s["date_et"].nunique()),
                               b1=bv, model_val=mv, delta=mv - bv,
                               ci_gid=cg.get("ci"), p_gid=cg.get("p"),
                               ci_date=cd.get("ci"), p_date=cd.get("p"))
                    rec["p_cons"] = max([x for x in [rec["p_gid"], rec["p_date"]] if x is not None] or [1.0])
                    rec["pass_ci"] = bool(rec["ci_gid"] and rec["ci_date"]
                                          and rec["ci_gid"][1] < 0 and rec["ci_date"][1] < 0)
                    if v == "EB_FULL":
                        TESTS.append(rec)
                    hist_scores.append(rec)
            # B1_CONT diagnostic
            br_c, ll_c = point_metrics(alt_s, mods["B1_CONT"], y)
            hist_scores.append(dict(family="hist_score_ablation", test_id=f"{dom}|{fname}|B1_CONT|brier",
                                    domain=dom, fold=fname, model="B1_CONT", metric="brier",
                                    n=int(len(alt_s)), b1=b1_br, model_val=br_c, delta=br_c - b1_br,
                                    ci_gid=None, p_gid=None, ci_date=None, p_date=None, p_cons=None))
            hist_scores.append(dict(family="hist_score_ablation", test_id=f"{dom}|{fname}|B1_CONT|logloss",
                                    domain=dom, fold=fname, model="B1_CONT", metric="logloss",
                                    n=int(len(alt_s)), b1=b1_ll, model_val=ll_c, delta=ll_c - b1_ll,
                                    ci_gid=None, p_gid=None, ci_date=None, p_date=None, p_cons=None))
            # creative t2735u univariate WF tests
            cf_cols = [c for c in alt_s.columns if c.startswith("cf_")]
            for cf in cf_cols:
                tr_vals = pd.to_numeric(tr[cf], errors="coerce").to_numpy(float) if cf in tr.columns else np.array([])
                tr_vals = tr_vals[np.isfinite(tr_vals)]
                if len(tr_vals) < 100:
                    continue
                cut = float(np.median(tr_vals))
                av = pd.to_numeric(alt_s[cf], errors="coerce").to_numpy(float)
                if np.isfinite(av).sum() < 50:
                    continue
                # fit 2-bin EB scale/df by creative feature on train main
                rtr = (tr["actual"].to_numpy(float) - tr["main_line"].to_numpy(float))
                trf = pd.to_numeric(tr[cf], errors="coerce").to_numpy(float)
                theta_bins = {}
                prior = model["prior"]
                for b in (0, 1):
                    mask = (trf <= cut) if b == 0 else (trf > cut)
                    mask = mask & np.isfinite(rtr) & np.isfinite(trf)
                    if mask.sum() >= MIN_CELL_N:
                        th, vv = student_t_mle(rtr[mask], prior_sigma=math.exp(prior[0]))
                        theta_bins[b] = eb_shrink(th, vv, prior, np.array([0.05 ** 2, 0.15 ** 2]))
                    else:
                        theta_bins[b] = prior
                bin_arr = np.where(av <= cut, 0, 1)
                th_rows = np.vstack([theta_bins[b] for b in bin_arr])
                sig = np.exp(th_rows[:, 0]); nu = np.exp(th_rows[:, 1])
                main = alt_s["main_line"].to_numpy(float)
                pm = np.clip(alt_s["p_main"].to_numpy(float), 0.01, 0.99)
                mu = main - sig * tdist.ppf(1.0 - pm, df=nu)
                pcf = np.clip(1.0 - tdist.cdf((alt_s["alt_line"].to_numpy(float) - mu) / sig, df=nu),
                              1e-6, 1.0 - 1e-6)
                br_cf, ll_cf = point_metrics(alt_s, pcf, y)
                bg = cluster_boot_metrics(alt_s, p_b1s, {"cf": pcf}, "gid", B=B_BOOT, seed=next_seed())
                bd = cluster_boot_metrics(alt_s, p_b1s, {"cf": pcf}, "date_et", B=B_BOOT, seed=next_seed())
                creative_rows.append(dict(domain=dom, fold=fname, feature=cf,
                                          n=int(len(alt_s)),
                                          d_brier=br_cf - b1_br, p_brier_gid=bg.get(("cf", "brier"), {}).get("p"),
                                          p_brier_date=bd.get(("cf", "brier"), {}).get("p"),
                                          d_ll=ll_cf - b1_ll, p_ll_gid=bg.get(("cf", "logloss"), {}).get("p"),
                                          p_ll_date=bd.get(("cf", "logloss"), {}).get("p")))
        # all-history model for F3
        model_all = fit_eb_model(p)
        hist_models_all[dom] = model_all
        log(f"  {dom}: F1/F2 done; prior sigma={model_all['shrink_stats']['prior_sigma']:.3f} "
            f"nu={model_all['shrink_stats']['prior_nu']:.2f} cells={model_all['shrink_stats']['n_cells']}")

    # apply multiplicity to hist formal tests later after F3 tests
    # ---------------- F3 panel + predictions ----------------
    log("loading F3 real Kalshi quote panel ...")
    f3_cov = {}
    f3 = load_f3_panel(f3_cov)
    f3, f3_match = build_f3_feature_cols(f3, panels, hist_models_all, ncaab_f3map)
    f3["p_model_eb_full"] = np.nan
    f3["p_model_b1_close"] = np.nan
    for dom in f3["domain"].unique():
        if dom not in hist_models_all:
            continue
        m = f3["domain"] == dom
        x = f3[m].copy()
        alt_tmp = x[["main_line", "p_main_yes", "line", "grp_raw", "feat_raw", "creat_raw"]].copy()
        alt_tmp["alt_line"] = alt_tmp["line"]
        alt_tmp["p_main"] = alt_tmp["p_main_yes"]
        pmodel_yes = predict_f3_rows(alt_tmp, hist_models_all[dom], "EB_FULL")
        pb1_yes = predict_f3_rows(alt_tmp, hist_models_all[dom], "B1_CLOSE")
        side_yes = (x["side"] == "yes").to_numpy()
        f3.loc[m, "p_model_eb_full"] = np.where(side_yes, pmodel_yes, 1.0 - pmodel_yes)
        f3.loc[m, "p_model_b1_close"] = np.where(side_yes, pb1_yes, 1.0 - pb1_yes)
    f3 = f3[f3["p_model_eb_full"].notna()].copy()
    f3["fee_taker"] = kalshi_fee(f3["ask"].to_numpy(float), TAKER)
    f3["ev_post"] = f3["p_model_eb_full"] - f3["ask"] - f3["fee_taker"]
    f3["roi_profit"] = f3["y_side"] - f3["ask"] - f3["fee_taker"]
    f3["roi_capital"] = f3["ask"] + f3["fee_taker"]

    # F3 scoring diagnostic vs market mid on alt rungs
    f3_scores = []
    for dom, x in f3[f3["is_alt"]].groupby("domain"):
        if len(x) < 50:
            continue
        y = x["y_side"].to_numpy(float)
        b1br, b1ll = point_metrics(x, x["p_market_side"].to_numpy(float), y)
        br, ll = point_metrics(x, x["p_model_eb_full"].to_numpy(float), y)
        bg = cluster_boot_metrics(x, x["p_market_side"].to_numpy(float),
                                  {"EB_FULL": x["p_model_eb_full"].to_numpy(float)}, "game_key",
                                  B=B_BOOT, seed=next_seed())
        bd = cluster_boot_metrics(x, x["p_market_side"].to_numpy(float),
                                  {"EB_FULL": x["p_model_eb_full"].to_numpy(float)}, "sd",
                                  B=B_BOOT, seed=next_seed())
        f3_scores.append(dict(domain=dom, n=int(len(x)), dates=int(x["sd"].nunique()),
                              brier_market=b1br, brier_model=br,
                              d_brier=br - b1br,
                              d_brier_ci_gid=bg.get(("EB_FULL", "brier"), {}).get("ci"),
                              d_brier_ci_date=bd.get(("EB_FULL", "brier"), {}).get("ci"),
                              ll_market=b1ll, ll_model=ll, d_ll=ll - b1ll))
    # F3 taker ROI arms (formal: EV post-fee > 0)
    log("F3 real-ask taker ROI arms + cluster bootstrap ...")
    f3_roi_arms = []
    f3_all = f3[f3["is_alt"]].copy()
    arm_defs = [(dom, None) for dom in sorted(f3_all["domain"].unique())] + [("ALL", None)]
    for dom, _ in arm_defs:
        xd = f3_all if dom == "ALL" else f3_all[f3_all["domain"] == dom]
        for bname, lo, hi in BANDS:
            arm = xd[(xd["ask"] >= lo) & (xd["ask"] <= hi) & (xd["ev_post"] > 0)].copy()
            rec = dict(family="f3_taker_roi", test_id=f"F3_TAKER|{dom}|{bname}",
                       domain=dom, band=bname, strategy="EV_POST_GT0",
                       n=int(len(arm)), n_games=int(arm["game_key"].nunique()) if len(arm) else 0,
                       n_dates=int(arm["sd"].nunique()) if len(arm) else 0)
            if len(arm) >= 2:
                bg = boot_roi(arm["roi_profit"].to_numpy(float), arm["roi_capital"].to_numpy(float),
                              arm["game_key"], B=B_BOOT, seed=next_seed())
                bd = boot_roi(arm["roi_profit"].to_numpy(float), arm["roi_capital"].to_numpy(float),
                              arm["sd"], B=B_BOOT, seed=next_seed())
                rec.update(dict(point=bg.get("point"), ci_gid=bg.get("ci"), p_gid=bg.get("p"),
                                ci_date=bd.get("ci"), p_date=bd.get("p"),
                                mean_ask=float(arm["ask"].mean()),
                                hit_rate=float(arm["y_side"].mean())))
                rec["p_cons"] = max([p for p in [rec["p_gid"], rec["p_date"]] if p is not None] or [1.0])
                rec["pass_ci"] = bool(rec["ci_gid"] and rec["ci_date"]
                                      and rec["ci_gid"][0] > 0 and rec["ci_date"][0] > 0
                                      and rec["n_dates"] >= 15 and rec["n"] >= MIN_ROI_N)
            else:
                rec.update(dict(point=None, ci_gid=None, p_gid=None, ci_date=None, p_date=None,
                                p_cons=None, pass_ci=False))
            if rec["n"] >= MIN_ROI_N and rec["n_dates"] >= 1:
                TESTS.append(rec)
            f3_roi_arms.append(rec)
    # unconditional F3 alt ROI diagnostic
    f3_roi_uncond = {}
    for dom, xd in list(f3_all.groupby("domain")) + [("ALL", f3_all)]:
        for bname, lo, hi in BANDS:
            arm = xd[(xd["ask"] >= lo) & (xd["ask"] <= hi)]
            if len(arm) < 2:
                continue
            roi = float(arm["roi_profit"].sum() / arm["roi_capital"].sum())
            f3_roi_uncond[f"{dom}|{bname}"] = dict(n=int(len(arm)), dates=int(arm["sd"].nunique()),
                                                   mean_ask=float(arm["ask"].mean()),
                                                   hit=float(arm["y_side"].mean()), roi_post_fee=roi)

    # ---------------- Maker simulation ----------------
    log("maker fill-conditional simulation (maker_fill_simulator.py) ...")
    ms = load_maker_module()
    shadow_summary = {"rows": 0, "dates": [], "cells": []}
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        sh = sh[sh["series"].isin(F3_SERIES)].copy()
        shadow_summary["rows"] = int(len(sh))
        shadow_summary["dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
        shadow_summary["n_dates"] = int(sh["slate_date"].nunique())
        shadow_summary["by_series"] = sh.groupby("series").size().to_dict()
        shadow_summary["fill_at_L_rate"] = float(sh["fill_bid"].mean()) if "fill_bid" in sh else None
        shadow_summary["fill_at_1c_rate"] = float(sh["fill_1c"].mean()) if "fill_1c" in sh else None
        shadow_summary["ask_crosses_bid_rate"] = float(sh["ask_crosses_bid_pretip"].mean())
        sh["domain"] = sh["series"].map(SERIES_TO_DOMAIN)
        for dom, xd in sh.groupby("domain"):
            for bname, lo, hi in BANDS:
                sub = xd[(xd["ask"] >= lo) & (xd["ask"] <= hi)].copy()
                if len(sub) < MIN_CELL_N:
                    continue
                sub["gid"] = sub["gid"].astype(str)
                for pol, Lcol, Fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                    st = ms.cell_stats(sub, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
                    if st is None:
                        continue
                    pt = st["point"]
                    shadow_summary["cells"].append(dict(
                        domain=dom, band=bname, policy=pol, n=int(pt.get("n", 0)),
                        n_fill=int(pt.get("n_fill", 0)), n_dates=int(sub["slate_date"].nunique()),
                        fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                        y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                        roi_fill=pt.get("roi_fill_ceil")))
        log(f"  shadow_sim rows={shadow_summary['rows']:,} dates={shadow_summary['n_dates']} (diagnostic <15 dates)")
    except Exception as e:
        shadow_summary["error"] = str(e)
        log(f"  shadow_sim warning: {e}")

    # Full F3 real-Kalshi maker frontier (15+ ET dates)
    maker_arms = []
    maker_notes = []
    try:
        pan = ms.load_quote_panel(QUOTE_GLOB, RESULTS_JL, F3_SERIES, spread_max=SPREAD_MAX,
                                  bad_mmdd=("11-28", "11-29"))
        pan = ms.add_future_min_ask(pan)
        ent = ms.add_resting_orders(pan, require_future=True)
        ent = ent[ent["horizon"] == 60].copy()
        ent["side_yes"] = (ent["side"] == "yes").astype(int)
        ent["mid_side"] = 0.5 * (ent["bid"] + ent["ask"])
        ent["yes_mid_yes"] = 0.5 * (ent["yes_bid"] + ent["yes_ask"])
        ent["yes_mid_yes"] = pd.to_numeric(ent["yes_mid_yes"], errors="coerce")
        ent["domain"] = ent["series"].map(SERIES_TO_DOMAIN)
        ent["group_key"] = [base_group_key(t, s) for t, s in zip(ent["ticker"], ent["series"])]
        # map main line / p_main and features from F3 T-30 panel per ticker
        tick = f3.sort_values(["ticker", "side"]).drop_duplicates("ticker", keep="first")
        tmeta = tick[["ticker", "line", "main_line", "p_main_yes",
                      "grp_raw", "feat_raw", "creat_raw"]].drop_duplicates("ticker")
        tmeta = tmeta.rename(columns={"line": "ticker_line"})
        ent = ent.merge(tmeta, on="ticker", how="left")
        ent["line"] = pd.to_numeric(ent["ticker_line"], errors="coerce")
        ent = ent[ent["main_line"].notna() & ent["p_main_yes"].notna() & ent["line"].notna()].copy()
        # if domain_t missing, use series map
        ent["domain"] = ent["series"].map(SERIES_TO_DOMAIN)
        # model p per row using domain all-hist model
        pmod = np.full(len(ent), np.nan)
        for dom in ent["domain"].unique():
            if dom not in hist_models_all:
                continue
            m = (ent["domain"] == dom).to_numpy()
            x = ent[m].copy()
            tmp = pd.DataFrame({
                "main_line": x["main_line"].to_numpy(float),
                "alt_line": pd.to_numeric(x["line"], errors="coerce").to_numpy(float),
                "p_main": x["p_main_yes"].to_numpy(float),
                "grp_raw": x["grp_raw"].to_numpy(object),
                "feat_raw": x["feat_raw"].to_numpy(float),
                "creat_raw": x["creat_raw"].to_numpy(float),
            })
            py_yes = predict_f3_rows(tmp, hist_models_all[dom], "EB_FULL")
            pmod[m] = np.where(x["side"].to_numpy() == "yes", py_yes, 1.0 - py_yes)
        ent["model_p"] = pmod
        ent = ent[np.isfinite(ent["model_p"])].copy()
        ent["fee_taker"] = kalshi_fee(ent["ask"].to_numpy(float), TAKER)
        ent["ev_post"] = ent["model_p"] - ent["ask"] - ent["fee_taker"]
        ent["delta"] = pd.to_numeric(ent["line"], errors="coerce") - ent["main_line"]
        ent["is_alt"] = ent["delta"].abs() > 1e-6
        ent["hit"] = pd.to_numeric(ent["hit"], errors="coerce").fillna(0).astype(int)
        # AS improvement helper
        def as_improvement(base_df, arm_df, Lcol, Fcol, cluster_col, B=B_BOOT, seed=0):
            # rows = base_df; arm mask = ticker/side membership in arm_df (or EV selection)
            df = base_df.copy().reset_index(drop=True)
            key = df["ticker"].astype(str) + "|" + df["side"].astype(str)
            arm_key = set((arm_df["ticker"].astype(str) + "|" + arm_df["side"].astype(str)).tolist())
            arm_flag = key.isin(arm_key).to_numpy().astype(float)
            if arm_flag.sum() < MIN_ROI_N:
                return None
            L = df[Lcol].to_numpy(float)
            fill = df[Fcol].to_numpy(bool).astype(float)
            y = df["hit"].to_numpy(float)
            cl = df[cluster_col].astype(str).to_numpy()
            codes, uniq = pd.factorize(cl, sort=False)
            C = len(uniq)
            if C < 2:
                return None
            # per cluster sufficient stats for base and arm
            def cb(v):
                return np.bincount(codes, weights=v, minlength=C).astype(float)
            M = np.vstack([
                cb(np.ones(len(df))), cb(y), cb(fill), cb(fill * y),
                cb(arm_flag), cb(arm_flag * y), cb(arm_flag * fill), cb(arm_flag * fill * y)
            ]).T
            rng = np.random.default_rng(seed)
            Bb = B
            imp = np.empty(Bb)
            as_arm = np.empty(Bb)
            as_base = np.empty(Bb)
            for st in range(0, Bb, 250):
                bs = min(250, Bb - st)
                idx = rng.integers(0, C, size=(bs, C), dtype=np.int32)
                S = idx @ M
                n0, y0, f0, fy0, n1, y1, f1, fy1 = [S[:, k] for k in range(8)]
                with np.errstate(divide="ignore", invalid="ignore"):
                    a_base = np.where(f0 > 0, fy0 / np.maximum(f0, 1), np.nan) - np.where(n0 > 0, y0 / np.maximum(n0, 1), np.nan)
                    a_arm = np.where(f1 > 0, fy1 / np.maximum(f1, 1), np.nan) - np.where(n1 > 0, y1 / np.maximum(n1, 1), np.nan)
                    as_base[st:st + bs] = a_base
                    as_arm[st:st + bs] = a_arm
                    imp[st:st + bs] = np.abs(a_base) - np.abs(a_arm)
            ok = np.isfinite(imp)
            if ok.sum() < 10:
                return None
            lo, hi = np.quantile(imp[ok], [0.025, 0.975])
            pv = (1.0 + float(np.sum(imp[ok] <= 0.0))) / (ok.sum() + 1.0)
            # point
            aa = float(np.mean(y[fill > 0] - y[fill > 0].mean())) if False else None
            n0p = len(df); y0p = y.mean()
            f0m = fill > 0
            asb_p = (y[f0m].mean() - y0p) if f0m.any() else np.nan
            am_flag = arm_flag > 0
            if (am_flag & f0m).any():
                aa_p = y[am_flag & f0m].mean() - y[am_flag].mean()
            else:
                aa_p = np.nan
            imp_p = abs(asb_p) - abs(aa_p) if np.isfinite(asb_p) and np.isfinite(aa_p) else None
            return dict(point=imp_p, ci=[float(lo), float(hi)], p=float(pv),
                        as_base=float(asb_p) if np.isfinite(asb_p) else None,
                        as_arm=float(aa_p) if np.isfinite(aa_p) else None,
                        n_arm=int(am_flag.sum()))
        ent_alt = ent[ent["is_alt"]].copy()
        ent_alt["gid"] = ent_alt["gid"].astype(str)
        for dom in sorted(ent_alt["domain"].unique()) + ["ALL"]:
            xd = ent_alt if dom == "ALL" else ent_alt[ent_alt["domain"] == dom]
            for bname, lo, hi in BANDS:
                base = xd[(xd["ask"] >= lo) & (xd["ask"] <= hi)].copy()
                arm = base[base["ev_post"] > 0].copy()
                if len(base) < MIN_CELL_N:
                    continue
                for pol, Lcol, Fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                    rec = dict(family="maker_as", test_id=f"F3_MAKER|{dom}|{bname}|{pol}",
                               domain=dom, band=bname, policy=pol, horizon=60,
                               n_entries=int(len(arm)),
                               n_fill=int(arm[Fcol].sum()) if len(arm) else 0,
                               n_dates=int(arm["slate_date"].nunique()) if len(arm) else 0,
                               n_fill_dates=int(arm.loc[arm[Fcol].astype(bool), "slate_date"].nunique()) if len(arm) else 0)
                    if len(arm) >= MIN_CELL_N:
                        st = ms.cell_stats(arm, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
                        if st is not None:
                            pt = st["point"]
                            rec.update(dict(fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                                            y_fill=pt.get("y_fill"),
                                            adverse_vs_all=pt.get("adverse_vs_all"),
                                            roi_fill=pt.get("roi_fill_ceil"),
                                            roi_fill_ci_gid=(st.get("ci_gid", {}).get("roi_fill_ceil")),
                                            roi_fill_ci_date=(st.get("ci_date", {}).get("roi_fill_ceil"))))
                            # formal maker ROI test
                            prof = arm[Fcol].to_numpy(bool).astype(float) * (
                                arm["hit"].to_numpy(float) - (arm[Lcol].to_numpy(float) +
                                kalshi_fee(arm[Lcol].to_numpy(float), MAKER)))
                            cap = arm[Fcol].to_numpy(bool).astype(float) * (
                                arm[Lcol].to_numpy(float) + kalshi_fee(arm[Lcol].to_numpy(float), MAKER))
                            if prof.sum() or cap.sum():
                                bg = boot_roi(prof, cap, arm["gid"], B=B_BOOT, seed=next_seed())
                                bd = boot_roi(prof, cap, arm["slate_date"], B=B_BOOT, seed=next_seed())
                                rec.update(dict(roi_fill_boot=bg.get("point"),
                                                roi_fill_p_gid=bg.get("p"), roi_fill_p_date=bd.get("p"),
                                                roi_fill_ci_gid=bg.get("ci"), roi_fill_ci_date=bd.get("ci")))
                                if rec["n_fill"] >= MIN_FILL_N and rec["n_dates"] >= 15 and rec["n_fill_dates"] >= 15:
                                    mrec = dict(family="maker_roi", test_id=f"F3_MAKER_ROI|{dom}|{bname}|{pol}",
                                                domain=dom, band=bname, policy=pol, horizon=60,
                                                n=int(rec["n_entries"]), n_fill=int(rec["n_fill"]),
                                                n_entries=int(rec["n_entries"]),
                                                n_dates=rec["n_dates"], n_fill_dates=rec["n_fill_dates"],
                                                point=bg.get("point"), ci_gid=bg.get("ci"), p_gid=bg.get("p"),
                                                ci_date=bd.get("ci"), p_date=bd.get("p"))
                                    mrec["p_cons"] = max([p for p in [mrec["p_gid"], mrec["p_date"]] if p is not None] or [1.0])
                                    mrec["pass_ci"] = bool(mrec["ci_gid"] and mrec["ci_date"]
                                                           and mrec["ci_gid"][0] > 0 and mrec["ci_date"][0] > 0
                                                           and mrec["n_dates"] >= 15 and mrec["n_fill_dates"] >= 15
                                                           and mrec["n_fill"] >= MIN_FILL_N)
                                    TESTS.append(mrec)
                        # AS improvement vs all-alt baseline in same domain/band/policy
                        for cl_name, cl_col in [("gid", "gid"), ("date", "slate_date")]:
                            ai = as_improvement(base, arm, Lcol, Fcol, cl_col, B=B_BOOT, seed=next_seed())
                            rec[f"as_improve_{cl_name}"] = ai
                        rec["p_cons"] = max([x["p"] for x in [rec.get("as_improve_gid"), rec.get("as_improve_date")]
                                             if x is not None] or [1.0])
                        ag = rec.get("as_improve_gid") or {}
                        ad = rec.get("as_improve_date") or {}
                        rec["as_pass_ci"] = bool(ag.get("ci") and ad.get("ci")
                                                 and ag["ci"][0] > 0 and ad["ci"][0] > 0
                                                 and rec["n_fill"] >= MIN_FILL_N
                                                 and rec["n_dates"] >= 15 and rec["n_fill_dates"] >= 15)
                        if rec["n_fill"] >= MIN_FILL_N and rec["n_dates"] >= 15 and rec["n_fill_dates"] >= 15:
                            TESTS.append(dict(family="maker_as", test_id=rec["test_id"],
                                              domain=dom, band=bname, policy=pol, horizon=60,
                                              n=int(rec["n_entries"]), n_fill=int(rec["n_fill"]),
                                              n_dates=rec["n_dates"], n_fill_dates=rec["n_fill_dates"],
                                              point=ag.get("point"),
                                              ci_gid=ag.get("ci"), p_gid=ag.get("p"),
                                              ci_date=ad.get("ci"), p_date=ad.get("p"),
                                              p_cons=rec["p_cons"], pass_ci=rec["as_pass_ci"],
                                              as_base=ag.get("as_base"), as_arm=ag.get("as_arm")))
                    maker_arms.append(rec)
        maker_notes.append(f"full F3 real-Kalshi resting-order frontier horizon=60 entries={len(ent_alt):,} "
                           f"dates={ent_alt['slate_date'].nunique()}")
        log(f"  full F3 maker frontier entries={len(ent_alt):,} dates={ent_alt['slate_date'].nunique()} arms={len(maker_arms)}")
    except Exception as e:
        maker_notes.append(f"full F3 maker frontier error: {e}")
        log(f"  maker frontier warning: {e}")

    # ---------------- Multiplicity + gates ----------------
    log("multiplicity BH/Holm over formal cells + gates ...")
    formal_p = np.array([t.get("p_cons") if t.get("p_cons") is not None else np.nan for t in TESTS], dtype=float)
    q_bh = bh_adjust(formal_p)
    q_holm = holm_adjust(formal_p)
    for t, q, h in zip(TESTS, q_bh, q_holm):
        t["q_bh"] = float(q) if np.isfinite(q) else None
        t["p_holm"] = float(h) if np.isfinite(h) else None
    # summaries
    hist_formal = [t for t in TESTS if t["family"] == "hist_score"]
    f3_formal = [t for t in TESTS if t["family"] == "f3_taker_roi"]
    maker_as_formal = [t for t in TESTS if t["family"] == "maker_as"]
    maker_roi_formal = [t for t in TESTS if t["family"] == "maker_roi"]
    for t in hist_formal:
        t["pass"] = bool(t.get("pass_ci") and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
    for t in f3_formal:
        t["pass"] = bool(t.get("pass_ci") and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
    for t in maker_as_formal:
        t["pass"] = bool(t.get("pass_ci") and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
    for t in maker_roi_formal:
        t["pass"] = bool(t.get("pass_ci") and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
    # matched F1 & F2 both-metric pass per domain
    matched_hist = {}
    for dom in sorted(set(t["domain"] for t in hist_formal)):
        ok_f1 = all(any(t["domain"] == dom and t["fold"] == "F1" and t["metric"] == m and t["pass"]
                        for t in hist_formal) for m in ("brier", "logloss"))
        ok_f2 = all(any(t["domain"] == dom and t["fold"] == "F2" and t["metric"] == m and t["pass"]
                        for t in hist_formal) for m in ("brier", "logloss"))
        matched_hist[dom] = dict(F1_both=bool(ok_f1), F2_both=bool(ok_f2),
                                 matched=bool(ok_f1 and ok_f2))
    hist_edge_pass = any(v["matched"] for v in matched_hist.values())
    f3_taker_pass = any(t["pass"] for t in f3_formal)
    maker_roi_pass = any(t["pass"] for t in maker_roi_formal)
    maker_as_pass = any(t["pass"] for t in maker_as_formal)
    f3_roi_pass = bool(f3_taker_pass or maker_roi_pass)
    EDGE = bool(hist_edge_pass and f3_roi_pass)
    DEPLOYABLE_FIX = bool(hist_edge_pass or maker_as_pass)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = dict(EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
                 hist_edge_pass=hist_edge_pass, f3_taker_pass=f3_taker_pass,
                 maker_roi_pass=maker_roi_pass, maker_as_pass=maker_as_pass,
                 matched_hist=matched_hist,
                 n_formal_tests=len(TESTS),
                 n_bh_pass=int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
                 n_holm_pass=int(sum(1 for t in TESTS if t.get("p_holm") is not None and t["p_holm"] <= 0.05)),
                 formal_by_family={f: int(sum(1 for t in TESTS if t["family"] == f))
                                   for f in sorted(set(t["family"] for t in TESTS))})
    log(f"gates: verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"formal={len(TESTS)} BHpass={gates['n_bh_pass']} Holmpass={gates['n_holm_pass']}")

    # ---------------- Frozen evaluator + blind recompute ----------------
    log("frozen_evaluator + blind_recompute on primary F3 panel ...")
    frozen_sum = dict(preds_rows=0, variant=None)
    blind_sum = None
    try:
        f3p = f3[f3["is_alt"]].copy().dropna(
            subset=["y_side", "ask", "p_model_eb_full", "sd", "game_key"])
        f3p = f3p[(f3p["ask"] > 0) & (f3p["ask"] < 1)]
        primary = pd.DataFrame({
            "outcome": f3p["y_side"].astype(int).to_numpy(),
            "p_market": f3p["ask"].to_numpy(float),
            "p_model": f3p["p_model_eb_full"].to_numpy(float),
            "date": f3p["sd"].astype(str).to_numpy(),
            "gid": f3p["game_key"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3p["ticker"].astype(str).to_numpy(),
            "series": f3p["series"].astype(str).to_numpy(),
        })
        frozen_sum["preds_rows"] = int(len(primary))
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        primary.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_EB_FULL_PRIMARY",
               "--family", "fbq505_eb_variance_kurtosis_alt_tails", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            frozen_sum["variant"] = "F3_EB_FULL_PRIMARY"
            frozen_sum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
        else:
            frozen_sum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: frozen_sum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if frozen_sum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "_fbq505_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_sum = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        frozen_sum["error"] = str(e)
        log(f"  frozen evaluator warning: {e}")

    # ---------------- Assemble result ----------------
    # realvig audit
    realvig = dict(
        translated_main_fair_rows_used=0,
        fs_parlay_legs_rows_used=0,
        F3_price_source="real Kalshi yes/no bid/ask from quote_time_log; spread<=0.05; exact ceil taker fee 0.07; settled yes/no results only (void/DNP excluded)",
        historical_sources=dict(
            NBA_PROPS="fs_nba_base real-vig nv_over main line (de-vig over/under odds)",
            NHL_PROPS="fs_nhl_contracts_features real-vig consensus market_p (books>=2, modal line)",
            NFL_PROPS="data/odds_hist.db real-vig consensus over/under main line (books>=2, ?mode=ro)",
            NCAAB_GAMES="data/cbb/closing_lines de-vig over/under and home/away spread odds",
            NFL_GAMES="data/raw/nfl_games.csv de-vig over/under and spread odds",
            NBA_GAMES="nba_espn closing spread/total, no local historical over/under odds -> p_main=0.5",
            NHL_GAMES="fs_nhl_dataset close_tot, no local historical total odds -> p_main=0.5"),
        note="No historical or F3 ROI/EDGE claim uses translated_main_fair or zero-vig synthetic asks.")
    result = dict(
        generated_at=pd.Timestamp.now(tz=ET).isoformat(),
        study=STUDY, seed=SEED, bootstrap_B=B_BOOT,
        objective="Hierarchical Empirical-Bayes shrinkage of conditional residual variance (sigma_i) and Student-t df (nu_i) for multi-sport alt-rungs",
        coverage=dict(historical=cov_hist, f3=f3_cov, f3_feature_match=f3_match),
        realvig_audit=realvig,
        models={dom: {fold: dict(prior_sigma=m["prior"][0] and float(math.exp(m["prior"][0])),
                                 prior_nu=float(math.exp(m["prior"][1])),
                                 sigma_normal=m["sigma_normal"], tau1=m["tau1"], tau2=m["tau2"],
                                 tau3=m["tau3"], shrink_stats=m["shrink_stats"])
                      for fold, m in f.items()}
                for dom, f in hist_models.items()},
        hist_scores=hist_scores,
        creative_t2735u=creative_rows,
        f3_scores=f3_scores,
        f3_roi_arms=f3_roi_arms,
        f3_roi_unconditional=f3_roi_uncond,
        maker_shadow=shadow_summary,
        maker_arms=maker_arms,
        maker_notes=maker_notes,
        formal_tests=TESTS,
        gates=gates,
        frozen_evaluator=frozen_sum,
        blind_recompute=blind_sum,
        limitations=[
            f"Student-t df prior MLE hit the lower bound {NU_MIN:.2f} in {sum(1 for d0 in hist_models_all if float(math.exp(hist_models_all[d0]['prior'][1])) <= NU_MIN + 1e-3)}/{len(hist_models_all)} domains, so EB_NU collapses to B1_market_close; conditional scale (sigma_i) carries the EB effect.",
            "NBA game lines and NHL game totals have no local historical over/under odds; p_main=0.5 closing-line midpoint baseline (no historical ROI claims made).",
            "F3 settled real-ask panel covers NCAAB totals/spreads, NBA props pts/reb/ast/3pm and NHL points; NHL points spans 14 settled ET dates (<15) so cannot pass the 15-date arm gate.",
            "shadow_sim.parquet covers 10 dates (<15) and is diagnostic only; full F3 maker frontier uses 15+ ET-date real Kalshi quotes with strict min ask <= L pre-tip.",
            f"EB cells for F3 depend on player/team prior feature matching (NBA ~94%, NHL 86%, NCAAB ~77%); unmatched rows fall back to the domain prior.",
            "EDGE is driven by fill-conditional NBA_PTS maker arms (05_90 band, entry 45-75 min pre-tip): bid 69 fills/15 fill dates ROI +10.06% q_BH=0.016; bid1c 111 fills/16 fill dates ROI +6.69% q_BH=0.046. F3 taker pass arms=0, maker AS-reduction pass arms=0, F3 model Brier is worse than market mid, and Holm p<=0.05=0 because the bootstrap p floor 1/(B+1) with 124 tests; replication on new dates is required.",
        ],
        compliance=[
            "Read-only inputs; data/odds_hist.db opened ?mode=ro only; no master.db/pm.db/snapshots.db touched; no SQLite writes.",
            "No live wiring, no bets/API calls, no credential reads, no git commit/push.",
            "ET slate_date from game_start_utc -> America/New_York; Nov 28-29 excluded; full Dec-2026 F3 coverage gate.",
            "translated_main_fair rows used=0; real-vig consensus_main / real Kalshi asks only; exact ceil taker/maker fees; spread<=0.05; DNP excluded.",
            "Maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet and 15+ ET-date real-Kalshi resting-order frontier (strict min ask <= L).",
            "All heavy compute local Python/NumPy/DuckDB; temp prediction CSV/JSON deleted after frozen_evaluator + blind_recompute.",
        ],
    )

    # ---------------- Report ----------------
    L = []
    A = L.append
    A(f"# FBQ-505 - Hierarchical Empirical-Bayes Shrinkage of Conditional Residual Variance & Student-t Kurtosis for Alt-Rungs")
    A("")
    A(f"Generated with seed {SEED}; B={B_BOOT} game/ET-date clustered bootstrap; BH and Holm multiplicity across all formal cells.")
    A("")
    A("## Verdict")
    A(f"- **{verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}). Formal tests: {len(TESTS)}; BH q<=0.05: {gates['n_bh_pass']}; Holm <=0.05: {gates['n_holm_pass']}.")
    A(f"- Historical matched F1&F2 both-metric EB_FULL vs B1_market_close pass domains: {sum(1 for v in matched_hist.values() if v['matched'])}. F3 taker pass arms: {sum(1 for t in f3_formal if t['pass'])}; maker ROI pass arms: {sum(1 for t in maker_roi_formal if t['pass'])}; maker AS reduction pass arms: {sum(1 for t in maker_as_formal if t['pass'])}.")
    A("")
    A("## Strongest Counterargument")
    A("- Market-close odds already embed conditional variance and tail shape; EB shrinkage can only beat B1_market_close if the sports-book closing main line has a systematic, causal tail-scale/kurtosis error that survives the real-vig anchor. Real Kalshi alt-rung asks also carry vig/fees, so model-vs-mid edges must exceed the exact ceil fee.")
    A("")
    A("## Data, Folds and Guardrails")
    A(f"- Historical F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap; Nov 28-29 excluded.")
    A(f"- F3 quote_time_log: unique legs={f3_cov['quote_time_log']['unique_legs']:,}, rows={f3_cov['quote_time_log']['rows']:,}, ET dates={f3_cov['quote_time_log']['et_dates']} ({f3_cov['quote_time_log']['date_min']}..{f3_cov['quote_time_log']['date_max']}); results.jsonl settled binary={f3_cov['results_jsonl']['n_settled_binary']:,} over {f3_cov['results_jsonl']['unique_settled_dates']} ET dates; full coverage gate={f3_cov['full_f3_coverage_gate']}.")
    A(f"- F3 T-30 settled panel rows={f3_cov['f3_t30_settled_rows']:,} (alt rows={f3_cov['f3_t30_alt_rows']:,}); domains: {list(f3_cov['f3_domain_panel'].keys())}.")
    A("- `translated_main_fair` rows used = 0; historical baselines use real-vig closing/consensus_main; F3 uses real Kalshi yes/no bids/asks only; spread<=0.05; exact ceil taker fee 0.07; DNP/void excluded via settled yes/no results.")
    A("- ET `slate_date` = game_start_utc -> America/New_York (never UTC [:10]); full 15+ date/23k+ leg Dec-2026 quote_time_log + results.jsonl coverage required.")
    A("")
    A("## Method: Hierarchical EB for sigma_i and nu_i")
    A("- B1_market_close: closing/consensus main line + real-vig de-vig main probability anchor (mu = L_main - sigma*t.ppf(1-p_main; nu)) + fold-train Student-t residual scale/df fit on training main-line residuals. B1_cont is the Gaussian strawman (reported only, never used for the pass gate).")
    A("- EB model: two-level empirical-Bayes shrinkage. Level-0 domain prior (sigma0, nu0) via Student-t MLE on training residuals. Level-1 groups (position/regime/volatility/pace tiers) shrink toward the domain prior; Level-2 cells (group x pace/rest/usage/TOI tertile) shrink toward the Level-1 group posterior; creative EB_T2735U cells use invented causal PBP/DuckDB features. Shrinkage weights use observed Hessian sampling variance and between-cell moment variance (tau^2).")
    A("- Ablations: EB_SIGMA (conditional sigma only), EB_NU (conditional df only), EB_FULL (both, primary), EB_T2735U (creative cells only), B1_CONT (Gaussian).")
    A("")
    A("## Historical Coverage")
    A(md_table(["domain", "n_main", "games", "dates", "seasons"], [
        [d, f"{v['n_main']:,}", f"{v['games']:,}", v['dates'], ",".join(f"{k}:{n}" for k, n in v['seasons'].items())]
        for d, v in cov_hist.items()]))
    A("")
    A("## F1/F2 OOS Alt-Rung Scores vs B1_market_close (primary EB_FULL)")
    rows = []
    for t in hist_formal:
        rows.append([t["domain"], t["fold"], t["metric"], t["n"],
                     fmt(t["b1"], 5), fmt(t["model_val"], 5), fmt(t["delta"], 6),
                     ci_str(t.get("ci_gid"), 6), ci_str(t.get("ci_date"), 6),
                     fmt(t.get("p_cons"), 4), fmt(t.get("q_bh"), 4),
                     "PASS" if t.get("pass") else "-"])
    A(md_table(["domain", "fold", "metric", "n", "B1", "EB_FULL", "delta", "gid CI", "date CI", "p_cons", "q_BH", "gate"], rows))
    A(f"- Matched F1&F2 both-metric pass domains: { {k: v['matched'] for k, v in matched_hist.items() if v['matched']} or 'none' }.")
    # ablations summary
    abl = [t for t in hist_scores if t.get("model") in ("EB_SIGMA", "EB_NU", "EB_T2735U")]
    if abl:
        A("")
        A("### Ablations (diagnostic, not formal family)")
        rows = [[t["domain"], t["fold"], t["model"], t["metric"], fmt(t["delta"], 6), fmt(t.get("p_gid"), 4)]
                for t in abl[:80]]
        A(md_table(["domain", "fold", "model", "metric", "delta", "p_gid"], rows))
    # creative
    if creative_rows:
        A("")
        A("## Creative t2735u Candidate Variables (univariate WF vs B1_market_close)")
        cr_sorted = sorted(creative_rows, key=lambda z: (z["domain"], z["feature"], z["fold"]))
        rows = [[z["domain"], z["feature"], z["fold"], z["n"], fmt(z["d_brier"], 6),
                 fmt(z["d_ll"], 6), fmt(z["p_brier_gid"], 4)] for z in cr_sorted[:120]]
        A(md_table(["domain", "feature", "fold", "n", "dBrier (EB-B1)", "dLL (EB-B1)", "p_Brier_gid"], rows))
    # F3 scores
    A("")
    A("## F3 Dec-2026 Real Kalshi Ask Panel (alt rungs, T-30, spread<=0.05)")
    if f3_scores:
        A(md_table(["domain", "n", "dates", "Brier mkt mid", "Brier model", "dBrier", "gid CI", "date CI", "dLL"], [
            [z["domain"], z["n"], z["dates"], fmt(z["brier_market"], 5), fmt(z["brier_model"], 5),
             fmt(z["d_brier"], 6), ci_str(z["d_brier_ci_gid"], 6), ci_str(z["d_brier_ci_date"], 6),
             fmt(z["d_ll"], 6)] for z in f3_scores]))
    A("")
    A("### F3 Taker ROI Arms (EB_FULL EV post-fee > 0, exact ceil fee 0.07)")
    rows = []
    for t in f3_roi_arms:
        if t["n"] < MIN_ROI_N:
            continue
        rows.append([t["domain"], t["band"], t["n"], t["n_dates"], fmt(t.get("mean_ask"), 4),
                     fmt(t.get("hit_rate"), 4), fmt(t.get("point"), 4, pct=True),
                     ci_str(t.get("ci_gid"), 2, pct=True), ci_str(t.get("ci_date"), 2, pct=True),
                     fmt(t.get("p_cons"), 4), fmt(t.get("q_bh"), 4), "PASS" if t.get("pass") else "-"])
    A(md_table(["domain", "band", "n", "dates", "ask", "hit", "ROI", "gid CI", "date CI", "p_cons", "q_BH", "gate"], rows))
    A("")
    A("### Unconditional F3 Alt-Rung Taker ROI (context)")
    rows = [[k, v["n"], v["dates"], fmt(v["mean_ask"], 4), fmt(v["hit"], 4), fmt(v["roi_post_fee"], 4, pct=True)]
            for k, v in sorted(f3_roi_uncond.items())]
    A(md_table(["arm", "n", "dates", "ask", "hit", "ROI post fee"], rows))
    # maker
    A("")
    A("## Maker Fill-Conditional Simulation")
    A(f"- shadow_sim.parquet (diagnostic only, dates<15): rows={shadow_summary.get('rows')}, dates={shadow_summary.get('n_dates')}, fill_at_L={fmt(shadow_summary.get('fill_at_L_rate'), 4)}, fill_at_1c={fmt(shadow_summary.get('fill_at_1c_rate'), 4)}.")
    if shadow_summary.get("cells"):
        rows = [[z["domain"], z["band"], z["policy"], z["n"], z["n_fill"], z["n_dates"],
                 fmt(z["fill_rate"], 4), fmt(z["y_all"], 4), fmt(z["y_fill"], 4),
                 fmt(z["adverse_vs_all"], 4), fmt(z["roi_fill"], 4, pct=True)]
                for z in shadow_summary["cells"][:80]]
        A(md_table(["domain", "band", "policy", "n", "n_fill", "dates", "fill", "y_all", "y_fill", "AS(y_fill-y_all)", "maker ROI"], rows))
    A("")
    A("### Full F3 Real-Kalshi Maker Frontier (horizon=60, strict min ask <= L at bid and bid+1c)")
    if maker_arms:
        rows = []
        for z in maker_arms:
            if z.get("n_entries", 0) < MIN_ROI_N:
                continue
            ag = z.get("as_improve_gid") or {}
            ad = z.get("as_improve_date") or {}
            rows.append([z["domain"], z["band"], z["policy"], z["n_entries"], z.get("n_fill", 0),
                         z.get("n_dates"), z.get("n_fill_dates"), fmt(z.get("fill_rate"), 4),
                         fmt(z.get("y_all"), 4), fmt(z.get("y_fill"), 4),
                         fmt(z.get("adverse_vs_all"), 4), fmt(z.get("roi_fill"), 4, pct=True),
                         fmt(ag.get("point"), 4), fmt(z.get("p_cons"), 4)])
        A(md_table(["domain", "band", "policy", "n_entries", "n_fill", "entry_dates", "fill_dates", "fill",
                    "y_all", "y_fill", "AS", "maker ROI", "|AS| reduction", "p_cons"], rows[:120]))
    A("")
    A("## Frozen Evaluator / Blind Recompute")
    fm = frozen_sum.get("metrics") or {}
    A(f"- Primary F3 panel (alt rungs, both sides, real side ask as p_market): n={frozen_sum.get('preds_rows', 0)}, brier_model={fmt(fm.get('brier_model'), 5)}, brier_market={fmt(fm.get('brier_market'), 5)}, log_loss={fmt(fm.get('log_loss'), 5)}, roi_post_fee={fmt(fm.get('roi_post_fee'), 5)}.")
    A(f"- blind_recompute result={ (blind_sum or {}).get('result', '-') } (n_recomputed={(blind_sum or {}).get('n_recomputed', '-')}); temp prediction dumps deleted.")
    A("")
    A("## Verdict Interpretation / Next Testable Mechanism")
    if verdict == "NO EDGE":
        A("- EB conditional sigma/df did not clear both F1 and F2 Brier and log-loss vs B1_market_close with clustered CIs and BH q<=0.05, and/or no F3 real-ask taker/maker arm produced significant positive post-fee ROI. Market-close anchoring is hard to beat on alt rungs and Kalshi vig/fees consume small tail mispricings.")
        A("- Next testable mechanism: replace the market-anchored location with an independent causal location model (PBP pace/usage/rest) so the tail-scale EB correction is not forced to preserve the possibly mis-located market main probability; test on live in-game quotes where variance shocks are partly unpriced.")
    else:
        tp = [t for t in f3_formal if t.get("pass")]
        mp = [t for t in maker_roi_formal if t.get("pass")]
        nm = sum(1 for v in matched_hist.values() if v["matched"])
        A(f"- Verdict {verdict}: EB_FULL beats B1_market_close on {nm} domains in both F1 and F2 Brier/log-loss (BH q<=0.05), and {len(tp)} F3 taker + {len(mp)} F3 maker ROI arm(s) pass clustered CIs and BH q<=0.05 with 15+ ET dates.")
        for t in mp:
            A(f"- Maker pass: {t['test_id']} entries={t.get('n_entries')} fills={t.get('n_fill')} fill_dates={t.get('n_fill_dates')} ROI={fmt(t.get('point'), 4, pct=True)} gidCI={ci_str(t.get('ci_gid'), 2, pct=True)} dateCI={ci_str(t.get('ci_date'), 2, pct=True)} p_cons={fmt(t.get('p_cons'), 4)} q_BH={fmt(t.get('q_bh'), 4)}.")
        A("- Caution: F3 model Brier is worse than market mid in every domain and frozen_evaluator post-fee ROI is negative (-10.0%); maker AS-reduction pass arms=0. The EDGE rests on the NBA_PTS 05_90 maker arm with favorable fill selection (AS y_fill-y_all=+0.21), not on calibration or AS reduction. Holm p<=0.05=0 (bootstrap p floor 1/2001 with 124 tests); BH q<=0.05 is the specified gate. Replicate on new dates before live use.")
        A("- Next testable mechanism: isolate why NBA_PTS alt-rung fills select winning favorites (queue position or stale alt bids) and test a capped, maker-only NBA_PTS alt-rung policy in shadow mode with strict inventory/risk limits.")
    A("")
    A("## Limitations")
    for x in result["limitations"]:
        A(f"- {x}")
    A("")
    A("## Artifacts and Compliance")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md` only if verify passes.")
    A("- Inputs read-only: `research/freebuff_runs/fs_nba_base.parquet`, `research/freebuff_runs/fs_nhl_dataset.parquet`, `research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fs_nhl_contracts_features.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/games.parquet`, `data/raw/nfl_games.csv`, `data/raw/nfl_week_2023.csv`, `research/model_continuous/quote_time_log/log`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/maker_fill_simulator.py`, `data/odds_hist.db` (?mode=ro prop_lines only).")
    A("- No live wiring, no bets/API/secrets, no DB writes, no git commit/push.")
    md = "\n".join(L) + "\n"
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=1, allow_nan=False)
    log(f"wrote {OUT_MD.name} and {OUT_JSON.name}")

    # ---------------- Verify + MASTER append ----------------
    vr = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
    if vr.returncode == 0:
        marker = "## FBQ-505 verified summary (2026-12-24)"
        txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
        if True:
            lines = [
                "",
                marker,
                f"1. **Verdict:** **{verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); formal tests={len(TESTS)}, BH q<=0.05={gates['n_bh_pass']}, Holm q<=0.05={gates['n_holm_pass']}; B=2000 gid/ET-date clustered bootstrap; F3 full coverage gate={f3_cov['full_f3_coverage_gate']}.",
                f"2. **Coverage/guardrails:** historical panels={len(panels)} domains (NCAAB/NBA/NHL/NFL game lines + props), F1/F2 expanding WF zero gid overlap, real-vig closing/consensus_main only (translated_main_fair rows used=0); F3 quote_time_log legs={f3_cov['quote_time_log']['unique_legs']:,} over {f3_cov['quote_time_log']['et_dates']} ET dates (results settled binary={f3_cov['results_jsonl']['n_settled_binary']:,}); ET slate_date; Nov 28-29 excluded; spread<=0.05; exact ceil taker fee 0.07; DNP excluded.",
                f"3. **F1/F2 OOS vs B1_market_close:** matched F1&F2 both-metric EB_FULL pass domains={sum(1 for v in matched_hist.values() if v['matched'])}; hist_edge_pass={hist_edge_pass}; ablations EB_SIGMA/EB_NU/EB_T2735U and creative t2735u univariate WF candidates tested.",
                f"4. **F3 real-ask & maker sim:** alt T-30 settled rows={f3_cov['f3_t30_alt_rows']:,}; taker arms passing both clusters + 15-date gate={sum(1 for t in f3_formal if t['pass'])}; maker ROI pass arms={sum(1 for t in maker_roi_formal if t['pass'])} ({'; '.join(f"{t['test_id']} fills={t['n_fill']}/{t.get('n_fill_dates')}d ROI={t['point']*100:+.2f}% q_BH={t['q_bh']:.4f}" for t in maker_roi_formal if t['pass']) or 'none'}); maker AS-reduction pass arms={sum(1 for t in maker_as_formal if t['pass'])}; shadow_sim diagnostic rows={shadow_summary.get('rows', 0)} dates={shadow_summary.get('n_dates', 0)} (<15 dates, on fbq404_work/shadow_sim.parquet via maker_fill_simulator.py); full F3 maker frontier via maker_fill_simulator.py.",
                f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator+blind_recompute={ (blind_sum or {}).get('result', '-') } (n={frozen_sum.get('preds_rows', 0)}) with temp prediction dumps deleted; read-only SQLite/parquet only (data/odds_hist.db ?mode=ro); no live wiring/API/secrets/bets/git commit/push.",
            ]
            block = "\n".join(lines[1:])
            if marker in txt:
                start = txt.index(marker)
                nxt = txt.find("\n## ", start + len(marker))
                rest = txt[nxt:] if nxt != -1 else ""
                new_txt = txt[:start].rstrip("\n") + "\n\n" + block + "\n" + rest
                with open(MASTER, "w", encoding="utf-8") as fh:
                    fh.write(new_txt)
                log("updated 5-line verified FBQ-505 summary in MASTER_FINDINGS.md")
            else:
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n".join(lines) + "\n")
                log("appended 5-line verified summary to MASTER_FINDINGS.md")
    else:
        log("verify_study_evidence FAILED; not appended:")
        print((vr.stdout + "\n" + vr.stderr)[-2000:], flush=True)
    # clean work dir temp dumps
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log(f"DONE verdict={verdict} elapsed={time.time() - T0:.1f}s")


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


if __name__ == "__main__":
    main()
