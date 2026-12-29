#!/usr/bin/env python3
"""FBQ-696: Multi-Sport Heteroscedastic Residual-Over-Kalshi-Mid CatBoost +
Isotonic/Venn-Abers Calibrator Trained With Exact Ceil-Fee Weighting.

Research only. Read-only inputs. Zero live wiring, no bets, no trading APIs,
no SQLite writes, no credentials, no git commits/pushes. All new files stay
under research/freebuff_runs/.

Design
------
* Historical F1/F2 pooled panel (NBA/NHL/NFL/NCAAB) from fs_parlay_legs.parquet
  using real-vig sources ONLY: consensus_main (NBA), book_contract (NFL/NHL),
  book_game_contract (NCAAB). translated_main_fair is never loaded.
  Baseline B1_market_close = side-specific real-vig `fair`.
* F3 zero-refit panel: Dec-2026 real Kalshi asks from quote_time_log (ET
  slate_date via America/New_York), outcomes from results.jsonl, spread<=0.05,
  DNP excluded via box-score matching for player props, exact ceil taker fees.
* Model: CatBoost classifier with offset (Pool baseline = logit(p_market)),
  sample weights = inverse effective Kalshi fee drag p / ceil_fee(p).
  Heteroscedastic stage: CatBoost regressor predicts logit-scale residual
  variance; residual shift shrinks by 1/sqrt(1 + (pi/8)*sigma^2).
  Calibrators: out-of-fold isotonic and Venn-Abers (binned weighted logistic
  Venn-Abers) mapping the heteroscedastic score to outcomes.
* F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26 (expanding,
  zero gid overlap, Nov 28-29 excluded); F3: zero-refit fit on all 3 historical
  seasons applied to Dec-2026 real asks.
* Evaluation: B=2000 gid- and ET-date-clustered bootstrap, BH + Holm across
  all formal cells; maker fill-conditional simulation via maker_fill_simulator
  on fbq404_work/shadow_sim.parquet; creative t2735u DuckDB/PBP candidate scan;
  exact discrete FFT convolution parity; diagnostic e-values; frozen_evaluator
  + blind_recompute on primary F3 predictions with temp dumps deleted.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import resource
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRegressor, Pool
from scipy.optimize import minimize
from scipy.special import expit, logit as sp_logit
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")
T0 = time.time()


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time()-T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq696_ml_heteroscedastic_ev_weighted_catboost_all_sports_f3"
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_SCRIPT = os.path.join(HERE, STEM + ".py")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
MAKER_SIM = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
LEGS_PATH = os.path.join(HERE, "fs_parlay_legs.parquet")
QDIR = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
TMP_PREDS = os.path.join(HERE, "_fbq696_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq696_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq696_tmp_claim.json")

ET = ZoneInfo("America/New_York")
SEED = 6962026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
SMOKE = os.environ.get("FBQ696_SMOKE") == "1"
if SMOKE:
    B_BOOT = 200
N_CB_ITERS = 90 if SMOKE else 140
N_VAR_ITERS = 60 if SMOKE else 90
CB_DEPTH = 4
CB_LR = 0.06
THREADS = 1
SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SOURCES = ("consensus_main", "book_contract", "book_game_contract")
SUBSETS_HIST = ["ALL", "NBA", "NHL", "NFL", "NCAAB"]
MODEL_NAMES = [
    "CB_RESID_FEE",
    "CB_HET_FEE",
    "CB_HET_FEE_ISO",
    "CB_HET_FEE_VA",
    "CB_RESID_UNWEIGHTED",
    "CB_FULL_FEAT_FEE",
]
PRIMARY_MODELS = ["CB_RESID_FEE", "CB_HET_FEE", "CB_HET_FEE_ISO", "CB_HET_FEE_VA"]
F3_SERIES_MAP = {
    "KXNBAPTS": ("NBA", "pts"),
    "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"),
    "KXNBA3PT": ("NBA", "tpm"),
    "KXNHLPTS": ("NHL", "player_points"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"),
    "KXNCAAMBSPREAD": ("NCAAB", "spread"),
    "KXNCAAMBGAME": ("NCAAB", "moneyline"),
}
NBA_PROP_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
PROP_SERIES = set(NBA_PROP_STAT) | {"KXNHLPTS"}
TEAM_SERIES = {"KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME"}

CORE_NUM = [
    "p_market", "logit_p", "p_var", "abs_logit", "mkt_half_spread", "rel_spread",
    "fee_ceil", "fee_drag_yes", "fee_drag_no", "log_fee_drag", "line_z",
    "line_abs_z", "alt_gap_z", "is_main",
]
CORE_CAT = ["sport", "market"]
F_FEATURES = [
    "f_mean", "f_sd", "f_z", "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four",
    "f_travel", "f_tz", "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36", "f_blowout",
    "f_blowout_rate", "f_n_prior", "f_alt_line", "f_ewm5_stat", "f_ewm5_usage",
    "f_target_share", "f_wopr", "f_route", "f_snap", "f_spread", "f_total",
    "f_implied", "f_abs_spread", "f_rest", "f_wind", "f_temp", "f_is_qb", "f_is_rb",
    "f_is_wr", "f_is_te", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior",
    "f_rate_prior3", "f_toi_trend", "f_backup", "f_close_ml", "f_close_tot",
    "f_team_gf10", "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10", "f_early",
    "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_home_games", "f_away_games",
    "f_home_cont", "f_away_cont", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20",
]
FULL_NUM = CORE_NUM + F_FEATURES


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def safe(x, nd=6):
    try:
        v = float(x)
        if not math.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def fee_taker_ceil(p, rate=TAKER):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_safe(p, eps=1e-4):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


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
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if obj is None or isinstance(obj, str):
        return obj
    return str(obj)


# ---------------------------------------------------------------------------
# Clustered bootstrap
# ---------------------------------------------------------------------------
def _cluster_p(draws, two_sided=True):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    if two_sided:
        p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
        p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
        return float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0))


def _boot_mean_diff_cluster(d_vals, clusters, B, seed):
    cl = np.asarray(clusters).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return None, None, None
    s = np.bincount(codes, weights=d_vals, minlength=C)
    cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    chunk = 250
    for start in range(0, B, chunk):
        m = min(chunk, B - start)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        tot = cnt[idx].sum(1)
        draws[start:start + m] = np.where(tot > 0, s[idx].sum(1) / np.maximum(tot, 1e-12), np.nan)
    ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    return ci, _cluster_p(draws, two_sided=True), draws


def boot_two_metrics(y, p_model, p_base, gid, date, B=2000, seed=SEED):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-5, 1.0 - 1e-5)
    pb = np.clip(np.asarray(p_base, float), 1e-5, 1.0 - 1e-5)
    bm = (pm - y) ** 2
    bb = (pb - y) ** 2
    lm = -(y * np.log(pm) + (1.0 - y) * np.log(1.0 - pm))
    lb = -(y * np.log(pb) + (1.0 - y) * np.log(1.0 - pb))
    d_b = bm - bb
    d_l = lm - lb
    out = {
        "n": int(len(y)),
        "brier_model": float(bm.mean()) if len(y) else None,
        "brier_base": float(bb.mean()) if len(y) else None,
        "logloss_model": float(lm.mean()) if len(y) else None,
        "logloss_base": float(lb.mean()) if len(y) else None,
        "d_brier": float(d_b.mean()) if len(y) else None,
        "d_ll": float(d_l.mean()) if len(y) else None,
        "n_gid": int(pd.Series(gid).astype(str).nunique()) if len(y) else 0,
        "n_dates": int(pd.Series(date).astype(str).nunique()) if len(y) else 0,
    }
    pvals_b, pvals_l = [], []
    for ci_name, cl in [("gid", gid), ("date", date)]:
        cb, pbv, _ = _boot_mean_diff_cluster(d_b, cl, B, seed + (11 if ci_name == "gid" else 29))
        cl2, plv, _ = _boot_mean_diff_cluster(d_l, cl, B, seed + (41 if ci_name == "gid" else 53))
        out[f"ci_brier_{ci_name}"] = cb
        out[f"ci_ll_{ci_name}"] = cl2
        out[f"p_brier_{ci_name}"] = pbv
        out[f"p_ll_{ci_name}"] = plv
        if pbv is not None:
            pvals_b.append(pbv)
        if plv is not None:
            pvals_l.append(plv)
    out["p_brier"] = max(pvals_b) if pvals_b else None
    out["p_ll"] = max(pvals_l) if pvals_l else None
    pv = [p for p in (out["p_brier"], out["p_ll"]) if p is not None]
    out["p_value"] = max(pv) if pv else None
    return out


def _boot_ratio_cluster(profit, cost, clusters, B, seed):
    cl = np.asarray(clusters).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return None, None
    sp = np.bincount(codes, weights=profit, minlength=C)
    sc = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    chunk = 250
    for start in range(0, B, chunk):
        m = min(chunk, B - start)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        p_b = sp[idx].sum(1)
        c_b = sc[idx].sum(1)
        draws[start:start + m] = np.where(c_b > 0, p_b / np.maximum(c_b, 1e-12), np.nan)
    ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    return ci, _cluster_p(draws, two_sided=True)


def trade_sim(y, p_yes, ya, na, gid, date, edge_min=0.01, seed=SEED):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p_yes, float), 1e-5, 1.0 - 1e-5)
    ya = np.asarray(ya, float)
    na = np.asarray(na, float)
    fee_y = fee_taker_ceil(ya)
    fee_n = fee_taker_ceil(na)
    ey = p - ya - fee_y
    en = (1.0 - p) - na - fee_n
    choose_yes = ey >= en
    edge = np.where(choose_yes, ey, en)
    ok = (np.isfinite(edge) & np.isfinite(ya) & np.isfinite(na) &
          (ya > 0) & (ya < 1) & (na > 0) & (na < 1))
    mask = ok & (edge > edge_min)
    g = np.asarray(gid).astype(str)
    d = np.asarray(date).astype(str)
    out = {
        "n_trades": int(mask.sum()),
        "n_dates": int(len(pd.unique(d[mask]))) if mask.any() else 0,
        "n_gid": int(len(pd.unique(g[mask]))) if mask.any() else 0,
        "yes_share": float(choose_yes[mask].mean()) if mask.any() else None,
        "avg_edge": float(edge[mask].mean()) if mask.any() else None,
        "avg_price": float(np.where(choose_yes, ya, na)[mask].mean()) if mask.any() else None,
        "win_rate": float(np.where(choose_yes, y, 1.0 - y)[mask].mean()) if mask.any() else None,
        "roi": None, "p_value": None,
        "ci_roi_gid": None, "ci_roi_date": None,
        "p_roi_gid": None, "p_roi_date": None,
        "edge_min": edge_min,
    }
    if not mask.any():
        return out
    price = np.where(choose_yes, ya, na)[mask]
    fee = np.where(choose_yes, fee_y, fee_n)[mask]
    cost = price + fee
    won = np.where(choose_yes, y, 1.0 - y)[mask]
    profit = won - price - fee
    out["roi"] = float(profit.sum() / max(cost.sum(), 1e-9))
    cg, pg = _boot_ratio_cluster(profit, cost, g[mask], B_BOOT, seed + 101)
    cd, pd_ = _boot_ratio_cluster(profit, cost, d[mask], B_BOOT, seed + 211)
    out["ci_roi_gid"], out["p_roi_gid"] = cg, pg
    out["ci_roi_date"], out["p_roi_date"] = cd, pd_
    pv = [p for p in (pg, pd_) if p is not None]
    out["p_value"] = max(pv) if pv else None
    return out


# ---------------------------------------------------------------------------
# Venn-Abers (binned weighted logistic, inductive)
# ---------------------------------------------------------------------------
def fit_venn_abers(score, y, w, K=60, lam=1e-2):
    sc = np.asarray(score, float)
    y = np.asarray(y, float)
    w = np.asarray(w, float)
    mu = float(np.nanmean(sc))
    sd = float(np.nanstd(sc)) + 1e-9
    x = np.clip((sc - mu) / sd, -8.0, 8.0)
    qs = np.unique(np.quantile(x, np.linspace(0, 1, K + 1)))
    if len(qs) < 2:
        qs = np.array([float(x.min()), float(x.max()) + 1e-6])
    bi = np.digitize(x, qs[1:-1])
    B = len(qs) - 1
    nb = np.zeros(B)
    yb = np.zeros(B)
    sb = np.zeros(B)
    for b in range(B):
        m = bi == b
        if m.any():
            ww = w[m]
            ssum = float(ww.sum())
            if ssum > 0:
                nb[b] = ssum
                yb[b] = float((ww * y[m]).sum() / ssum)
                sb[b] = float((ww * x[m]).sum() / ssum)
    keep = nb > 0
    if not keep.any():
        return {"mu": 0.0, "sd": 1.0, "lam": lam, "nb": np.array([1.0]),
                "yb": np.array([float(y.mean())]), "sb": np.array([0.0])}
    return {"mu": mu, "sd": sd, "lam": lam, "nb": nb[keep], "yb": yb[keep], "sb": sb[keep]}


def _predict_venn_abers_core(cal, x, iters=18):
    J = len(x)
    nb, yb, sb, lam = cal["nb"], cal["yb"], cal["sb"], cal["lam"]
    outs = []
    for c in (0.0, 1.0):
        th = np.zeros((J, 2), dtype=float)
        th[:, 0] = 0.0
        for _ in range(iters):
            p = expit(th[:, 0:1] + th[:, 1:2] * sb[None, :])
            pj = expit(th[:, 0] + th[:, 1] * x)
            rb = nb[None, :] * (p - yb[None, :])
            g0 = rb.sum(1) + (pj - c)
            g1 = (rb * sb[None, :]).sum(1) + (pj - c) * x - lam * th[:, 1]
            wb = nb[None, :] * p * (1.0 - p)
            h00 = wb.sum(1) + pj * (1.0 - pj) + 1e-8
            h01 = (wb * sb[None, :]).sum(1) + pj * (1.0 - pj) * x
            h11 = (wb * (sb[None, :] ** 2)).sum(1) + pj * (1.0 - pj) * x * x + lam
            det = np.maximum(h00 * h11 - h01 * h01, 1e-10)
            d0 = (h11 * g0 - h01 * g1) / det
            d1 = (-h01 * g0 + h00 * g1) / det
            step = np.sqrt(d0 * d0 + d1 * d1)
            fac = np.minimum(1.0, 2.0 / (step + 1e-9))
            th[:, 0] -= fac * d0
            th[:, 1] -= fac * d1
            if float(np.max(np.abs(d0) + np.abs(d1))) < 1e-8:
                break
        outs.append(expit(th[:, 0] + th[:, 1] * x))
    lo = np.minimum(outs[0], outs[1])
    hi = np.maximum(outs[0], outs[1])
    mid = 0.5 * (outs[0] + outs[1])
    return mid, lo, hi


def predict_venn_abers(cal, score_test, iters=18, max_grid=2000):
    sc = np.asarray(score_test, float)
    x = np.clip((sc - cal["mu"]) / (cal["sd"] + 1e-9), -8.0, 8.0)
    ux = np.unique(np.round(x, 5))
    if len(ux) <= max_grid:
        mid_u, lo_u, hi_u = _predict_venn_abers_core(cal, ux, iters=iters)
        idx = np.searchsorted(ux, np.round(x, 5))
        mid, lo, hi = mid_u[idx], lo_u[idx], hi_u[idx]
    else:
        grid = np.linspace(-8.0, 8.0, max_grid)
        mid_g, lo_g, hi_g = _predict_venn_abers_core(cal, grid, iters=iters)
        mid = np.interp(x, grid, mid_g)
        lo = np.interp(x, grid, lo_g)
        hi = np.interp(x, grid, hi_g)
    return np.clip(mid, 1e-5, 1.0 - 1e-5), np.clip(lo, 1e-5, 1.0 - 1e-5), np.clip(hi, 1e-5, 1.0 - 1e-5)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def validate_environment():
    log("validate env, no-overwrite guard, global quote/results coverage")
    git_audit = {}
    for p in [OUT_MD, OUT_JSON]:
        try:
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", p],
                               capture_output=True, text=True)
            tracked = (r.returncode == 0)
        except Exception:
            tracked = False
        git_audit[os.path.basename(p)] = {"tracked": tracked, "exists": os.path.exists(p)}
        if tracked:
            raise RuntimeError(f"NO-OVERWRITE GUARD: target {p} is git-tracked; aborting.")
    files = sorted(glob.glob(os.path.join(QDIR, "*.parquet")))
    if not files:
        raise RuntimeError("No quote_time_log parquet files found")
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    gcov = con.execute(f"""
        SELECT count(*) AS rows,
               count(DISTINCT ticker) AS legs,
               count(DISTINCT series) AS series,
               count(DISTINCT CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
               min(CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS min_et,
               max(CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS max_et
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    gcov = {k: (str(v) if isinstance(v, (pd.Timestamp, datetime)) else
                (v.item() if hasattr(v, "item") else v)) for k, v in gcov.items()}
    gcov["files"] = len(files)
    # results audit
    n_res = 0
    n_bin = 0
    dates = set()
    series = {}
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = str(o.get("ticker", ""))
            if not t:
                continue
            n_res += 1
            pre = t.split("-")[0]
            series[pre] = series.get(pre, 0) + 1
            if str(o.get("status", "")) == "finalized" and str(o.get("result", "")).lower() in ("yes", "no"):
                n_bin += 1
            parts = t.split("-")
            if len(parts) >= 2 and len(parts[1]) >= 7:
                tok = parts[1][:7]
                try:
                    d = datetime.strptime("20" + tok, "%Y%b%d").strftime("%Y-%m-%d")
                    dates.add(d)
                except Exception:
                    pass
    res_audit = {"n_rows": n_res, "n_finalized_binary": n_bin,
                 "n_dates": len(dates), "dates": sorted(dates),
                 "series_top": dict(sorted(series.items(), key=lambda kv: -kv[1])[:12])}
    log(f"global quote log rows={gcov['rows']} legs={gcov['legs']} et_dates={gcov['et_dates']} "
        f"({gcov['min_et']}..{gcov['max_et']}); results={n_res} binary={n_bin}")
    return git_audit, gcov, res_audit, con


def load_hist_panel():
    log("load historical multi-sport panel from fs_parlay_legs (real-vig only)")
    con = duckdb.connect()
    aud = con.execute(f"""
        SELECT price_source, sport, count(*) n
        FROM read_parquet('{LEGS_PATH}')
        GROUP BY 1,2 ORDER BY 1,2
    """).df()
    audio = {f"{r.price_source}|{r.sport}": int(r.n) for r in aud.itertuples(index=False)}
    source_counts = {r.price_source: int(r.n) for r in aud.groupby("price_source", as_index=False)["n"].sum().itertuples(index=False)}
    fcols_sql = ", ".join(F_FEATURES)
    df = con.execute(f"""
        SELECT CAST(leg_id AS VARCHAR) AS leg_id, sport, season, CAST(date AS VARCHAR) AS date,
               CAST(gid AS VARCHAR) AS gid, entity, player_key, market, side, line, alt_dist,
               ask, fair, hit, price_source,
               {fcols_sql},
               count(*) OVER (PARTITION BY sport, gid) AS c_legs_game,
               count(*) OVER (PARTITION BY sport, gid, entity, market) AS c_rungs_entity,
               cume_dist() OVER (PARTITION BY sport, gid, entity, market ORDER BY line) AS c_line_pct
        FROM read_parquet('{LEGS_PATH}')
        WHERE price_source IN ('consensus_main','book_contract','book_game_contract')
          AND side = 'YES' AND hit IN (0, 1)
          AND fair > 0.005 AND fair < 0.995
          AND ask > 0.005 AND ask < 0.995 AND line IS NOT NULL
          AND NOT (substr(CAST(date AS VARCHAR), 6, 5) IN ('11-28', '11-29'))
    """).df()
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["y"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    df["p_market"] = pd.to_numeric(df["fair"], errors="coerce").astype(float)
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce").astype(float)
    df["line"] = pd.to_numeric(df["line"], errors="coerce").astype(float)
    df["mkt_half_spread"] = np.maximum(df["ask"].to_numpy(float) - df["p_market"].to_numpy(float), 0.0)
    df["alt_gap"] = pd.to_numeric(df.get("alt_dist"), errors="coerce").fillna(0.0).clip(lower=0.0)
    for c in F_FEATURES:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["y", "p_market", "line"]).copy()
    audit = {
        "rows_loaded": int(len(df)),
        "seasons": df["season"].value_counts().sort_index().to_dict(),
        "by_sport_season": df.groupby(["sport", "season"]).size().to_dict(),
        "by_source": source_counts,
        "source_sport_rows": audio,
        "translated_main_fair_used": 0,
        "translated_main_fair_available": int(source_counts.get("translated_main_fair", 0)),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "nov28_29_excluded": True,
        "mean_fair": safe(df["p_market"].mean()),
        "mean_hit": safe(df["y"].mean()),
    }
    log(f"hist panel rows={len(df)} sports={df['sport'].nunique()} seasons={sorted(df['season'].unique())}")
    return df, audit


def _norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    return " ".join(s.split())


def _num(x, default=0.0):
    try:
        v = float(x)
        return v if math.isfinite(v) else default
    except Exception:
        return default


def parse_boxes_for_dnp():
    """Parse NBA/NHL 2026-27 boxes for DNP exclusion and outcome validation."""
    nba_rows = []
    files = sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_box/*.json"))) + \
        sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/box/*.json")))
    for p in files:
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid:
            continue
        dt = pd.to_datetime(d.get("date", ""), utc=True, errors="coerce")
        de = dt.tz_convert(ET).strftime("%Y-%m-%d") if not pd.isna(dt) else ""
        for t in d.get("players", []) or []:
            ab = str((t.get("team") or {}).get("abbreviation", "") or "").upper()
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete") or {}
                nm = ath.get("displayName") or a.get("displayName") or ""
                vals = a.get("stats") or []

                def gv(key):
                    i = idx.get(key)
                    return vals[i] if (i is not None and i < len(vals)) else None

                dnp = bool(a.get("didNotPlay", False))
                mn = _num(gv("MIN"))
                played = int((not dnp) and mn > 0)

                def parse_tpm(x):
                    if x is None:
                        return 0.0
                    s = str(x)
                    if "-" in s:
                        try:
                            return _num(s.split("-")[0])
                        except Exception:
                            return 0.0
                    return _num(x)

                nba_rows.append({
                    "gid": gid, "date_et": de, "team": ab, "nn": _norm_name(nm),
                    "played": played, "min": mn if played else 0.0,
                    "pts": _num(gv("PTS")) if played else 0.0,
                    "reb": _num(gv("REB")) if played else 0.0,
                    "ast": _num(gv("AST")) if played else 0.0,
                    "tpm": parse_tpm(gv("3PT")) if played else 0.0,
                })
    nb = pd.DataFrame(nba_rows).drop_duplicates(["gid", "nn"]).reset_index(drop=True)

    nhl_rows = []
    for p in sorted(glob.glob(os.path.join(ROOT, "data/raw/nhl_box/*.json"))):
        try:
            o = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        if o.get("gameState") not in ("OFF", "FINAL"):
            continue
        st = pd.to_datetime(o.get("startTimeUTC"), utc=True, errors="coerce")
        if pd.isna(st):
            continue
        de = st.tz_convert(ET).strftime("%Y-%m-%d")
        pbg = o.get("playerByGameStats") or {}
        for side, team_key in [("awayTeam", "awayTeam"), ("homeTeam", "homeTeam")]:
            team = str((o.get(team_key) or {}).get("abbrev", "") or "").upper()
            sd = pbg.get(side) or {}
            for grp in ("forwards", "defense"):
                for pl in sd.get(grp, []) or []:
                    nm = (pl.get("name") or {}).get("default", "")
                    toi = str(pl.get("toi", "00:00"))
                    try:
                        parts = toi.split(":")
                        tmin = _num(parts[0]) + _num(parts[1]) / 60.0 if len(parts) > 1 else 0.0
                    except Exception:
                        tmin = 0.0
                    nn = _norm_name(nm)
                    parts = nn.split(" ")
                    key = f"{de}|{parts[0][:1]}|{parts[-1]}" if len(parts) >= 2 else f"{de}||{nn}"
                    nhl_rows.append({
                        "date_et": de, "team": team, "nn": nn, "key": key,
                        "played": int(tmin > 0), "toi": tmin,
                        "points": _num(pl.get("points")) if tmin > 0 else 0.0,
                    })
    nh = pd.DataFrame(nhl_rows)
    if len(nh):
        nh = nh.drop_duplicates("key").reset_index(drop=True)
    return nb, nh, {"nba_box_files": len(files), "nba_box_rows": int(len(nb)),
                    "nhl_box_rows": int(len(nh))}


def load_results_map():
    res = {}
    counts = {"finalized_binary": 0, "void": 0, "other": 0}
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if str(o.get("status", "")) == "finalized" and rr in ("yes", "no") and tk:
                res[tk] = 1 if rr == "yes" else 0
                counts["finalized_binary"] += 1
            elif rr == "scalar":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res, counts


def load_f3_panel(con):
    log("build F3 Dec-2026 multi-sport real-ask panel (ET slate_date, DNP excluded)")
    res_map, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()),
                           "y_yes": [float(v) for v in res_map.values()]})
    con.register("resdf", res_df)
    files = sorted(glob.glob(os.path.join(QDIR, "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    series_list = tuple(F3_SERIES_MAP.keys())
    ser_sql = "(" + ",".join(f"'{s}'" for s in series_list) + ")"
    qdf = con.execute(f"""
        WITH raw AS (
            SELECT series, event_ticker, game_key, ticker, player, team, yes_sub_title,
                   line, game_id,
                   CAST(timezone('America/New_York',
                       CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd_date,
                   minutes_to_tip, pregame, ask_valid, side, bid, ask,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN {ser_sql}
              AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT * EXCLUDE (rn) FROM raw WHERE rn = 1
    """).df()
    qdf["sd"] = qdf["sd_date"].astype(str)
    qdf["ticker"] = qdf["ticker"].astype(str)
    aud = {"quote_rows_snapshot": int(len(qdf)), "quote_tickers": int(qdf["ticker"].nunique()),
           "results": res_counts}
    yes = qdf[qdf["side"].astype(str).str.lower() == "yes"][[
        "series", "event_ticker", "game_key", "ticker", "player", "team", "yes_sub_title",
        "line", "game_id", "sd", "minutes_to_tip", "bid", "ask"
    ]].rename(columns={"bid": "yb", "ask": "ya"})
    no = qdf[qdf["side"].astype(str).str.lower() == "no"][["ticker", "bid", "ask"]].rename(
        columns={"bid": "nb", "ask": "na"})
    m = yes.merge(no, on="ticker", how="inner")
    m = m.merge(res_df, on="ticker", how="inner")
    for c in ["yb", "ya", "nb", "na", "line"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    ok = (m[["yb", "ya", "nb", "na"]].notna().all(axis=1) &
          (m["ya"] > 0) & (m["ya"] < 1) & (m["na"] > 0) & (m["na"] < 1) &
          (m["yb"] >= 0) & (m["nb"] >= 0) &
          (m["ya"] >= m["yb"]) & (m["na"] >= m["nb"]) &
          ((m["ya"] - m["yb"]) <= SPREAD_MAX + 1e-9) &
          ((m["na"] - m["nb"]) <= SPREAD_MAX + 1e-9))
    m = m[ok].copy()
    m = m[(m["sd"] >= "2026-12-01") & (m["sd"] <= "2026-12-31") &
          ~m["sd"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    aud["paired_spread_ok_rows"] = int(len(m))
    aud["paired_spread_ok_dates"] = int(m["sd"].nunique())
    aud["paired_spread_ok_series"] = m["series"].value_counts().to_dict()

    # ---- DNP + outcome validation for player props via box scores ----
    nb, nh, box_aud = parse_boxes_for_dnp()
    nb_idx = nb.set_index(["gid", "nn"]) if len(nb) else pd.DataFrame().set_index(["gid", "nn"])
    nh_idx = nh.set_index("key") if len(nh) else pd.DataFrame().set_index("key")
    nba_prop = m["series"].isin(list(NBA_PROP_STAT.keys()))
    nhl_prop = m["series"] == "KXNHLPTS"
    team_mask = m["series"].isin(list(TEAM_SERIES))
    keep_idx = []
    dnp_nba = unm_nba = dis_nba = matched_nba = 0
    dnp_nhl = unm_nhl = 0
    matched_nhl = 0
    agree_nhl = 0
    for idx, r in m[nba_prop].iterrows():
        nn = _norm_name(r["player"])
        key = (str(r["game_id"]), nn)
        if key in nb_idx.index:
            x = nb_idx.loc[key]
            if isinstance(x, pd.DataFrame):
                x = x.iloc[0]
            if int(x["played"]) != 1:
                dnp_nba += 1
                continue
            st = float(x[NBA_PROP_STAT[r["series"]]])
            yb = float(st > float(r["line"]))
            if yb != float(r["y_yes"]):
                dis_nba += 1
                continue
            matched_nba += 1
            keep_idx.append(idx)
        else:
            unm_nba += 1
    # NHL match on date|initial|last name
    for idx, r in m[nhl_prop].iterrows():
        nn = _norm_name(r["player"])
        parts = nn.split(" ")
        key = f"{r['sd']}|{parts[0][:1]}|{parts[-1]}" if len(parts) >= 2 else f"{r['sd']}||{nn}"
        if key in nh_idx.index:
            x = nh_idx.loc[key]
            if isinstance(x, pd.DataFrame):
                x = x.iloc[0]
            if int(x["played"]) != 1:
                dnp_nhl += 1
                continue
            yb = float(float(x["points"]) > float(r["line"]))
            if yb != float(r["y_yes"]):
                unm_nhl += 1
                continue
            matched_nhl += 1
            agree_nhl += 1
            keep_idx.append(idx)
        else:
            unm_nhl += 1
    for idx in m[team_mask].index:
        keep_idx.append(idx)
    keep_idx = sorted(set(keep_idx))
    m = m.loc[keep_idx].copy()
    # reassign sport/market
    m["sport"] = m["series"].map(lambda s: F3_SERIES_MAP[s][0])
    m["market"] = m["series"].map(lambda s: F3_SERIES_MAP[s][1])
    m["gid"] = m["sport"].astype(str) + "|" + m["game_id"].fillna(m["event_ticker"]).astype(str)
    m["date"] = m["sd"].astype(str)
    m["y"] = m["y_yes"].astype(float)
    m["mid_yes"] = 0.5 * (m["yb"] + m["ya"])
    m["mid_no"] = 0.5 * (m["nb"] + m["na"])
    m["p_market"] = m["mid_yes"].astype(float)
    m["p_devig"] = np.clip(0.5 * (m["mid_yes"] + (1.0 - m["mid_no"])), 0.001, 0.999)
    m["mkt_half_spread"] = 0.5 * (m["ya"] - m["yb"])
    m["ask"] = m["ya"].astype(float)

    # alt_gap relative to main line per player/team cluster
    grp_cols = ["event_ticker", "series"]
    for c in ["player", "team", "yes_sub_title"]:
        if c in m.columns:
            m["_g_" + c] = m[c].fillna("").astype(str)
    m["_grp"] = (m["event_ticker"].astype(str) + "|" + m["series"].astype(str) + "|" +
                 m.get("player", pd.Series("", index=m.index)).fillna("").astype(str) + "|" +
                 m.get("team", pd.Series("", index=m.index)).fillna("").astype(str) + "|" +
                 m.get("yes_sub_title", pd.Series("", index=m.index)).fillna("").astype(str))
    m["_d50"] = (m["mid_yes"] - 0.5).abs()
    main_line = (m.sort_values(["event_ticker", "series", "_d50", "line"])
                 .groupby("_grp")["line"].first())
    m["_main_line"] = m["_grp"].map(main_line)
    m["alt_gap"] = (m["line"] - m["_main_line"]).abs().fillna(0.0)
    m = m.drop(columns=[c for c in ["_g_player", "_g_team", "_g_yes_sub_title", "_grp",
                                    "_d50", "_main_line"] if c in m.columns])
    for c in F_FEATURES:
        if c not in m.columns:
            m[c] = np.nan
    audit = {
        "rows": int(len(m)),
        "tickers": int(m["ticker"].nunique()),
        "events": int(m["event_ticker"].nunique()),
        "gids": int(m["gid"].nunique()),
        "dates": int(m["date"].nunique()),
        "dates_list": sorted(m["date"].unique().tolist()),
        "date_min": str(m["date"].min()), "date_max": str(m["date"].max()),
        "series_rows": m["series"].value_counts().to_dict(),
        "series_dates": m.groupby("series")["date"].nunique().to_dict(),
        "sport_rows": m["sport"].value_counts().to_dict(),
        "sport_dates": m.groupby("sport")["date"].nunique().to_dict(),
        "dnp_excluded_nba": int(dnp_nba), "unmatched_or_disagree_nba": int(unm_nba + dis_nba),
        "matched_nba": int(matched_nba),
        "dnp_excluded_nhl": int(dnp_nhl), "unmatched_or_disagree_nhl": int(unm_nhl),
        "matched_nhl": int(matched_nhl), "agree_nhl": int(agree_nhl),
        "team_rows": int(team_mask.sum()),
        "box": box_aud,
        "mean_mid": safe(m["mid_yes"].mean()),
        "mean_y": safe(m["y"].mean()),
    }
    log(f"F3 panel rows={audit['rows']} tickers={audit['tickers']} dates={audit['dates']} "
        f"series={len(audit['series_rows'])} nba_unm={unm_nba + dis_nba} nhl_unm={unm_nhl}")
    return m, audit


# ---------------------------------------------------------------------------
# Feature engineering
# ---------------------------------------------------------------------------
def add_base_features(df):
    d = df.copy()
    p = np.clip(pd.to_numeric(d["p_market"], errors="coerce").to_numpy(float), 0.001, 0.999)
    d["p_market"] = p
    lp = logit_safe(p)
    fc = fee_taker_ceil(p)
    d["logit_p"] = lp
    d["p_var"] = p * (1.0 - p)
    d["abs_logit"] = np.abs(lp)
    d["fee_ceil"] = fc
    d["fee_drag_yes"] = fc / np.maximum(p, 0.005)
    d["fee_drag_no"] = fc / np.maximum(1.0 - p, 0.005)
    d["log_fee_drag"] = np.log(d["fee_drag_yes"].to_numpy(float) + 1e-9)
    d["mkt_half_spread"] = np.clip(pd.to_numeric(d["mkt_half_spread"], errors="coerce").fillna(0.0).to_numpy(float), 0.0, 0.2)
    d["rel_spread"] = d["mkt_half_spread"] / np.maximum(d["p_var"], 0.01)
    d["alt_gap"] = pd.to_numeric(d.get("alt_gap"), errors="coerce").fillna(0.0).clip(lower=0.0)
    d["sport"] = d["sport"].astype(str)
    d["market"] = d["market"].astype(str)
    return d


def fit_line_stats(df):
    stats = {}
    for (sport, market), g in df.groupby(["sport", "market"], sort=False):
        lv = pd.to_numeric(g["line"], errors="coerce").to_numpy(float)
        av = pd.to_numeric(g.get("alt_gap"), errors="coerce").fillna(0.0).to_numpy(float)
        stats[(str(sport), str(market))] = {
            "line_med": float(np.nanmedian(lv)) if len(lv) else 0.0,
            "line_sd": float(np.nanstd(lv)) if len(lv) else 1.0,
            "gap_med": float(np.nanmedian(av)) if len(av) else 0.0,
            "gap_sd": float(np.nanstd(av)) if len(av) else 1.0,
        }
    for k, v in stats.items():
        if not math.isfinite(v["line_sd"]) or v["line_sd"] < 0.5:
            v["line_sd"] = 0.5
        if not math.isfinite(v["gap_sd"]) or v["gap_sd"] < 0.25:
            v["gap_sd"] = 0.25
    return stats


def apply_line_stats(df, stats):
    d = df.copy()
    med = np.zeros(len(d)); sd = np.ones(len(d)); gmed = np.zeros(len(d)); gsd = np.ones(len(d))
    keys = list(zip(d["sport"].astype(str).to_numpy(), d["market"].astype(str).to_numpy()))
    lv = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
    av = pd.to_numeric(d["alt_gap"], errors="coerce").fillna(0.0).to_numpy(float)
    for i, k in enumerate(keys):
        st = stats.get(k)
        if st is None:
            st = {"line_med": 0.0, "line_sd": 1.0, "gap_med": 0.0, "gap_sd": 1.0}
        med[i] = st["line_med"]; sd[i] = st["line_sd"]
        gmed[i] = st["gap_med"]; gsd[i] = st["gap_sd"]
    d["line_z"] = (lv - med) / sd
    d["line_abs_z"] = np.abs(d["line_z"])
    d["alt_gap_z"] = (av - gmed) / gsd
    d["is_main"] = (av <= 1e-9).astype(float)
    return d


def fee_weight(p):
    p = np.clip(np.asarray(p, float), 0.001, 0.999)
    fc = np.maximum(fee_taker_ceil(p), 0.01)
    w = np.clip(p / fc, 1.0, 150.0)
    w = w / max(float(np.mean(w)), 1e-9)
    return np.asarray(w, float)


def make_pool_frame(df, feats_num, feats_cat):
    X = pd.DataFrame(index=df.index)
    for c in feats_num:
        X[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    for c in feats_cat:
        X[c] = df[c].fillna("NA").astype(str)
    return X


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def fit_cb_point(X, y, base, w, seed=SEED, iters=None, depth=CB_DEPTH, cat_cols=None):
    it = iters or N_CB_ITERS
    pool = Pool(X, label=y, weight=w, baseline=base, cat_features=cat_cols or [])
    model = CatBoostClassifier(
        iterations=it, depth=depth, learning_rate=CB_LR, l2_leaf_reg=6.0,
        loss_function="Logloss", random_seed=seed, verbose=False,
        thread_count=THREADS, allow_writing_files=False, border_count=64,
        random_strength=1.0,
    )
    model.fit(pool)
    return model


def cb_shift(model, X):
    return np.asarray(model.predict(X, prediction_type="RawFormulaVal"), dtype=float)


def fit_cb_var(X, target, w, seed=SEED, iters=None, cat_cols=None):
    it = iters or N_VAR_ITERS
    pool = Pool(X, label=target, weight=w, cat_features=cat_cols or [])
    model = CatBoostRegressor(
        iterations=it, depth=3, learning_rate=CB_LR, l2_leaf_reg=6.0,
        loss_function="RMSE", random_seed=seed, verbose=False,
        thread_count=THREADS, allow_writing_files=False, border_count=64,
    )
    model.fit(pool)
    return model


def oof_split(train_df):
    codes, _ = pd.factorize(train_df["gid"].astype(str), sort=False)
    return (codes % 2 == 0), (codes % 2 == 1)


def fit_predict_fold(train_raw, test_raw, label, seed=SEED):
    """Train all model arms on train_raw, return test predictions + audit."""
    log(f"fit_predict_fold {label}: train={len(train_raw)} test={len(test_raw)}")
    train = add_base_features(train_raw)
    test = add_base_features(test_raw)
    stats = fit_line_stats(train)
    train = apply_line_stats(train, stats)
    test = apply_line_stats(test, stats)
    Xtr_core = make_pool_frame(train, CORE_NUM, CORE_CAT)
    Xte_core = make_pool_frame(test, CORE_NUM, CORE_CAT)
    ytr = train["y"].to_numpy(float)
    base_tr = train["logit_p"].to_numpy(float)
    base_te = test["logit_p"].to_numpy(float)
    w = fee_weight(train["p_market"].to_numpy(float))
    w_te = fee_weight(test["p_market"].to_numpy(float))

    A, B = oof_split(train)
    idxA = np.where(A)[0]
    idxB = np.where(B)[0]
    XA, XB = Xtr_core.iloc[idxA], Xtr_core.iloc[idxB]
    yA, yB = ytr[idxA], ytr[idxB]
    bA, bB = base_tr[idxA], base_tr[idxB]
    wA, wB = w[idxA], w[idxB]

    import time as _time
    _t = _time.time()
    def _mark(msg):
        log(f"  [{label}] {msg}: {_time.time()-_t:.1f}s")
    # OOF point models
    mA = fit_cb_point(XA, yA, bA, wA, seed=seed + 1, cat_cols=CORE_CAT)
    mB = fit_cb_point(XB, yB, bB, wB, seed=seed + 2, cat_cols=CORE_CAT)
    _mark("oof point fits")
    shift_oof = np.zeros(len(train), dtype=float)
    shift_oof[idxB] = cb_shift(mA, XB)
    shift_oof[idxA] = cb_shift(mB, XA)
    mu_oof = base_tr + shift_oof
    p_pt_oof = np.clip(expit(mu_oof), 1e-5, 1.0 - 1e-5)

    # Full point model
    mfull = fit_cb_point(Xtr_core, ytr, base_tr, w, seed=seed + 3, cat_cols=CORE_CAT)
    _mark("full point fit")
    shift_te = cb_shift(mfull, Xte_core)
    mu_te = base_te + shift_te
    p_point = np.clip(expit(mu_te), 1e-5, 1.0 - 1e-5)

    # Heteroscedastic variance model on logit-scale squared OOF residual
    e_logit = (ytr - p_pt_oof) / np.clip(p_pt_oof * (1.0 - p_pt_oof), 0.03, 0.25)
    vtarget = np.log(e_logit ** 2 + 0.05)
    vA = fit_cb_var(XA, vtarget[idxA], wA, seed=seed + 4, cat_cols=CORE_CAT)
    vB = fit_cb_var(XB, vtarget[idxB], wB, seed=seed + 5, cat_cols=CORE_CAT)
    zvar_oof = np.zeros(len(train), dtype=float)
    zvar_oof[idxB] = vA.predict(XB)
    zvar_oof[idxA] = vB.predict(XA)
    vfull = fit_cb_var(Xtr_core, vtarget, w, seed=seed + 6, cat_cols=CORE_CAT)
    _mark("variance fits")
    zvar_te = vfull.predict(Xte_core)
    sig2_oof = np.clip(np.exp(np.clip(zvar_oof, -6.0, 2.0)), 0.0025, 7.5)
    sig2_te = np.clip(np.exp(np.clip(zvar_te, -6.0, 2.0)), 0.0025, 7.5)
    alpha_oof = 1.0 / np.sqrt(1.0 + (math.pi / 8.0) * sig2_oof)
    alpha_te = 1.0 / np.sqrt(1.0 + (math.pi / 8.0) * sig2_te)
    p_het_oof = np.clip(expit(base_tr + shift_oof * alpha_oof), 1e-5, 1.0 - 1e-5)
    p_het = np.clip(expit(base_te + shift_te * alpha_te), 1e-5, 1.0 - 1e-5)

    # Isotonic calibrator on OOF heteroscedastic score
    iso = IsotonicRegression(y_min=0.0005, y_max=0.9995, out_of_bounds="clip")
    iso.fit(p_het_oof, ytr, sample_weight=w)
    p_iso = np.clip(iso.predict(p_het), 1e-5, 1.0 - 1e-5)
    _mark("isotonic")

    # Venn-Abers calibrator on OOF heteroscedastic logit score
    va_cal = fit_venn_abers(logit_safe(p_het_oof), ytr, w)
    p_va, p_va_lo, p_va_hi = predict_venn_abers(va_cal, logit_safe(p_het))
    _mark("venn-abers predict")

    # Unweighted ablation (point only)
    w_unw = np.ones(len(train), dtype=float)
    munw = fit_cb_point(Xtr_core, ytr, base_tr, w_unw, seed=seed + 7, cat_cols=CORE_CAT)
    p_unw = np.clip(expit(base_te + cb_shift(munw, Xte_core)), 1e-5, 1.0 - 1e-5)
    _mark("unweighted fit")

    # Full-feature ablation (fee weighted, point only; CatBoost handles missing)
    Xtr_full = make_pool_frame(train, FULL_NUM, CORE_CAT)
    Xte_full = make_pool_frame(test, FULL_NUM, CORE_CAT)
    mfullfeat = fit_cb_point(Xtr_full, ytr, base_tr, w, seed=seed + 8, cat_cols=CORE_CAT)
    p_fullfeat = np.clip(expit(base_te + cb_shift(mfullfeat, Xte_full)), 1e-5, 1.0 - 1e-5)
    _mark("full-feature fit")

    preds = {
        "CB_RESID_FEE": p_point,
        "CB_HET_FEE": p_het,
        "CB_HET_FEE_ISO": p_iso,
        "CB_HET_FEE_VA": p_va,
        "CB_RESID_UNWEIGHTED": p_unw,
        "CB_FULL_FEAT_FEE": p_fullfeat,
    }
    diag = {
        "label": label,
        "n_train": int(len(train)), "n_test": int(len(test)),
        "w_mean": safe(np.mean(w)), "w_max": safe(np.max(w)), "w_min": safe(np.min(w)),
        "fee_weight_formula": "clip(p/ceil_fee(p),1,150) normalized to mean 1",
        "sigma2_mean_test": safe(np.mean(sig2_te)), "alpha_mean_test": safe(np.mean(alpha_te)),
        "oof_brier_point": safe(np.mean((p_pt_oof - ytr) ** 2)),
        "oof_brier_het": safe(np.mean((p_het_oof - ytr) ** 2)),
        "oof_iso_brier": safe(np.mean((iso.predict(p_het_oof) - ytr) ** 2)),
        "oof_va_brier": safe(np.mean((predict_venn_abers(va_cal, logit_safe(p_het_oof[:min(len(ytr), 15000)]))[0] - ytr[:min(len(ytr), 15000)]) ** 2)),
        "va_interval_width_test_mean": safe(np.mean(p_va_hi - p_va_lo)),
        "catboost_params": {
            "point_iterations": N_CB_ITERS, "var_iterations": N_VAR_ITERS,
            "depth": CB_DEPTH, "lr": CB_LR, "l2": 6.0, "baseline": "logit(p_market)",
            "thread_count": THREADS,
        },
    }
    return preds, diag


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def subset_masks_hist(df):
    masks = {"ALL": np.ones(len(df), dtype=bool)}
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        masks[sp] = (df["sport"].astype(str) == sp).to_numpy()
    return masks


def subset_masks_f3(df):
    masks = {
        "ALL": np.ones(len(df), dtype=bool),
        "NBA": (df["sport"] == "NBA").to_numpy(),
        "NHL": (df["sport"] == "NHL").to_numpy(),
        "NCAAB": (df["sport"] == "NCAAB").to_numpy(),
        "props": df["series"].isin(list(PROP_SERIES)).to_numpy(),
        "team": df["series"].isin(list(TEAM_SERIES)).to_numpy(),
    }
    return masks


def run_hist_evaluation(hist_panel, seed=SEED):
    log("historical expanding walk-forward evaluation F1/F2")
    all_cells = []
    fold_audits = {}
    fold_diags = {}
    # store for creative scan / fft
    art = {"pred_meta": {}}
    for fi, fold in enumerate(FOLDS):
        tr = hist_panel[hist_panel["season"].isin(fold["train"])].copy().reset_index(drop=True)
        te = hist_panel[hist_panel["season"] == fold["test"]].copy().reset_index(drop=True)
        tr_gids = set(tr["gid"].astype(str)); te_gids = set(te["gid"].astype(str))
        fold_audits[fold["name"]] = {
            "train_seasons": fold["train"], "test_season": fold["test"],
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "gid_overlap": int(len(tr_gids.intersection(te_gids))),
            "train_sports": tr["sport"].value_counts().to_dict(),
            "test_sports": te["sport"].value_counts().to_dict(),
        }
        preds, diag = fit_predict_fold(tr, te, fold["name"], seed=seed + 100 * fi)
        fold_diags[fold["name"]] = diag
        art["pred_meta"][fold["name"]] = {
            "y": te["y"].to_numpy(float), "base": te["p_market"].to_numpy(float),
            "gid": te["gid"].astype(str).to_numpy(), "date": te["date"].astype(str).to_numpy(),
            "sport": te["sport"].astype(str).to_numpy(),
            "preds": {k: v.copy() for k, v in preds.items()},
        }
        masks = subset_masks_hist(te)
        y = te["y"].to_numpy(float)
        base = te["p_market"].to_numpy(float)
        gid = te["gid"].astype(str).to_numpy()
        date = te["date"].astype(str).to_numpy()
        for mi, mname in enumerate(MODEL_NAMES):
            pm = preds[mname]
            for si, sub in enumerate(SUBSETS_HIST):
                mask = masks[sub]
                if mask.sum() < 20:
                    continue
                ev = boot_two_metrics(y[mask], pm[mask], base[mask], gid[mask], date[mask],
                                      B=B_BOOT, seed=seed + 1000 + fi * 500 + mi * 50 + si)
                rec = {"family": "hist_score", "fold": fold["name"], "model": mname,
                       "subset": sub, "baseline": "B1_market_close_realvig_fair"}
                rec.update(ev)
                all_cells.append(rec)
        log(f"{fold['name']} done; cells so far={len(all_cells)}")
    return {"cells": all_cells, "fold_audits": fold_audits, "fold_diags": fold_diags,
            "art": art}


def run_f3_evaluation(hist_panel, f3_panel, seed=SEED):
    log("fit final pooled historical model (zero-refit) and evaluate F3 real asks")
    tr = hist_panel.copy()
    te = f3_panel.copy().reset_index(drop=True)
    preds, diag = fit_predict_fold(tr, te, "F3_FINAL_ZERO_REFIT", seed=seed + 9000)
    tests = []
    score_cells = []
    roi_cells = []
    masks = subset_masks_f3(te)
    y = te["y"].to_numpy(float)
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    base_mid = te["mid_yes"].to_numpy(float)
    base_devig = te["p_devig"].to_numpy(float)
    ya = te["ya"].to_numpy(float)
    na = te["na"].to_numpy(float)
    # score cells
    for mi, mname in enumerate(MODEL_NAMES):
        pm = preds[mname]
        for si, sub in enumerate(["ALL", "NBA", "NHL", "NCAAB", "props", "team"]):
            mask = masks[sub]
            if mask.sum() < 20:
                continue
            for bi, (bname, bvec) in enumerate([("Kalshi_mid", base_mid),
                                                ("B1_proxy_Kalshi_devig_mid", base_devig)]):
                ev = boot_two_metrics(y[mask], pm[mask], bvec[mask], gid[mask], date[mask],
                                      B=B_BOOT, seed=seed + 10000 + mi * 300 + si * 30 + bi)
                rec = {"family": f"f3_score_{bname}", "subset": sub, "model": mname,
                       "baseline": bname, "pass_dates_15": bool(ev["n_dates"] >= 15)}
                rec.update(ev)
                tests.append(rec)
                score_cells.append(rec)
        # ROI cells real asks exact ceil fees
        for si, sub in enumerate(["ALL", "props", "team", "NBA", "NCAAB", "NHL"]):
            mask = masks[sub]
            if mask.sum() < 10:
                continue
            for ei, edge_min in enumerate([0.01, 0.02]):
                tt = trade_sim(y[mask], pm[mask], ya[mask], na[mask], gid[mask], date[mask],
                               edge_min=edge_min, seed=seed + 20000 + mi * 700 + si * 60 + ei)
                rec = {"family": "f3_roi_real_ask_taker", "subset": sub, "model": mname,
                       "pass_dates_15": bool(tt["n_dates"] >= 15)}
                rec.update(tt)
                tests.append(rec)
                roi_cells.append(rec)
    base_brier_mid = float(np.mean((np.clip(base_mid, 1e-5, 1 - 1e-5) - y) ** 2))
    base_brier_devig = float(np.mean((np.clip(base_devig, 1e-5, 1 - 1e-5) - y) ** 2))
    log(f"F3 eval done; score cells={len(score_cells)} roi cells={len(roi_cells)} "
        f"base brier mid={base_brier_mid:.5f}")
    return {
        "preds": preds,
        "test_df": te,
        "diag": diag,
        "tests": tests,
        "score_cells": score_cells,
        "roi_cells": roi_cells,
        "baseline_brier_mid": base_brier_mid,
        "baseline_brier_devig": base_brier_devig,
        "baseline_brier_mid_logloss": float(np.mean(-(y * np.log(np.clip(base_mid, 1e-5, 1 - 1e-5)) +
                                                         (1 - y) * np.log(1 - np.clip(base_mid, 1e-5, 1 - 1e-5))))),
    }


# ---------------------------------------------------------------------------
# Maker fill simulation
# ---------------------------------------------------------------------------
def run_maker_sim(seed=SEED):
    log("maker fill-conditional simulation on fbq404_work/shadow_sim.parquet")
    result = {"available": False, "cells": [], "tests": []}
    if not os.path.exists(SHADOW_SIM):
        result["note"] = "shadow_sim.parquet missing"
        return result
    sys.path.insert(0, HERE)
    import maker_fill_simulator as mfs
    sh = mfs.standardize_shadow_cache(SHADOW_SIM)
    target = list(F3_SERIES_MAP.keys())
    sh = sh[sh["series"].astype(str).isin(target)].copy()
    if len(sh) == 0:
        result["note"] = "no target series in shadow_sim"
        return result
    cells = []
    tests = []
    idx = 0
    for series in target:
        for side in ["yes", "no"]:
            for variant, lim, fil in [("bid", "L_bid", "fill_bid"),
                                      ("bid1c", "L_1c", "fill_1c")]:
                sub = sh[(sh["series"].astype(str) == series) &
                         (sh["side"].astype(str).str.lower() == side)].copy()
                if len(sub) == 0:
                    continue
                st = mfs.cell_stats(sub, lim, fil, B=B_BOOT, seed=seed + 5000 + idx, include_date=True)
                idx += 1
                if st is None:
                    continue
                pt = st["point"]
                cg = st.get("ci_gid", {}) or {}
                cd = st.get("ci_date", {}) or {}
                pv = [p for p in [cg.get("p_roi_fill_pos"), cd.get("p_roi_fill_pos")]
                      if p is not None]
                rec = {
                    "family": "maker_fill_sim",
                    "cell": f"{series}|{side}|{variant}",
                    "series": series, "side": side, "variant": variant,
                    "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                    "fill_rate": pt.get("fill_rate"),
                    "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                    "adverse_vs_all": pt.get("adverse_vs_all"),
                    "adverse_vs_unfilled": pt.get("adverse_vs_unfilled"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
                    "ci_roi_gid": cg.get("roi_fill_ceil"),
                    "ci_roi_date": cd.get("roi_fill_ceil"),
                    "p_roi_pos_gid": cg.get("p_roi_fill_pos"),
                    "p_roi_pos_date": cd.get("p_roi_fill_pos"),
                    "p_value": float(max(pv)) if pv else None,
                    "pass_dates_15": bool((pt.get("n_dates") or 0) >= 15),
                }
                cells.append(rec)
                tests.append(rec)
    result = {
        "available": True,
        "n_rows": int(len(sh)), "n_games": int(sh["gid"].nunique()),
        "n_dates": int(sh["slate_date"].nunique()),
        "dates": sorted(sh["slate_date"].unique().tolist()),
        "cells": cells, "tests": tests,
        "note": (f"shadow_sim covers {sh['slate_date'].nunique()} ET dates (<15 required); "
                 "maker gate cannot qualify (diagnostic only)"),
        "headline": {
            "cells": len(cells),
            "min_dates": int(min([c["n_dates"] for c in cells if c.get("n_dates") is not None] or [0])),
            "max_dates": int(max([c["n_dates"] for c in cells if c.get("n_dates") is not None] or [0])),
        },
    }
    log(f"maker sim cells={len(cells)} dates={result['n_dates']} rows={result['n_rows']}")
    return result


# ---------------------------------------------------------------------------
# Creative t2735u DuckDB/PBP scan
# ---------------------------------------------------------------------------
def add_creative_candidates(hist_panel):
    log("attach creative t2735u DuckDB/PBP candidate variables")
    df = hist_panel.copy()
    df["gid"] = df["gid"].astype(str)
    # Derived market-structure candidates
    p = df["p_market"].to_numpy(float)
    lp = logit_safe(p)
    df["c_vig_over_price"] = df["mkt_half_spread"].to_numpy(float) / np.maximum(p * (1 - p), 1e-4)
    df["c_abs_logit"] = np.abs(lp)
    df["c_logit_sq"] = lp ** 2
    df["c_fee_weight"] = np.minimum(p / np.maximum(fee_taker_ceil(p), 0.01), 150.0)
    stats = fit_line_stats(add_base_features(df))
    d2 = apply_line_stats(add_base_features(df), stats)
    df["c_line_z_x_vig"] = d2["line_z"].to_numpy(float) * df["c_vig_over_price"].to_numpy(float)
    # PBP/team context joins (gid-level, strictly pregame columns)
    con = duckdb.connect()
    try:
        nba_path = os.path.join(HERE, "fs_nba_base.parquet")
        if os.path.exists(nba_path):
            nb = con.execute(f"""
                SELECT CAST(gid AS VARCHAR) AS gid,
                       max(pace_game) AS c_nba_pace_game,
                       max(t_garbage_game) AS c_nba_garbage_game,
                       max(spread_proxy_home) AS c_nba_spread_proxy_home
                FROM read_parquet('{nba_path}') GROUP BY 1
            """).df()
            df = df.merge(nb, on="gid", how="left")
        cbb_path = os.path.join(HERE, "fs_ncaab_features.parquet")
        if os.path.exists(cbb_path):
            cb = con.execute(f"""
                SELECT CAST(game_id AS VARCHAR) AS gid,
                       max(predicted_tempo) AS c_cbb_pred_tempo,
                       max(home_continuity - away_continuity) AS c_cbb_cont_diff,
                       max(neutral::DOUBLE) AS c_cbb_neutral
                FROM read_parquet('{cbb_path}') GROUP BY 1
            """).df()
            df = df.merge(cb, on="gid", how="left")
        nfl_path = os.path.join(HERE, "fs_nfl_dataset.parquet")
        if os.path.exists(nfl_path):
            nf = con.execute(f"""
                SELECT CAST(gid AS VARCHAR) AS gid,
                       max(total_line) AS c_nfl_total_line,
                       max(wind_mph) AS c_nfl_wind_mph,
                       max(team_spread) AS c_nfl_team_spread
                FROM read_parquet('{nfl_path}') GROUP BY 1
            """).df()
            df = df.merge(nf, on="gid", how="left")
        nhl_path = os.path.join(HERE, "fs_nhl_dataset.parquet")
        if os.path.exists(nhl_path):
            nh = con.execute(f"""
                SELECT CAST(gid AS VARCHAR) AS gid, lower(trim(name)) AS ename,
                       max(toi_prior) AS c_nhl_toi_prior,
                       max(pp_share_prior) AS c_nhl_pp_share_prior,
                       max(point_rate60_prior) AS c_nhl_pt_rate_prior
                FROM read_parquet('{nhl_path}') GROUP BY 1,2
            """).df()
            df["_ename"] = df["entity"].astype(str).str.lower().str.strip()
            df = df.merge(nh, left_on=["gid", "_ename"], right_on=["gid", "ename"], how="left")
            df = df.drop(columns=[c for c in ["_ename", "ename"] if c in df.columns])
    except Exception as e:
        log(f"creative PBP join warning: {e}")
    cand_cols = [c for c in df.columns if c.startswith("c_")]
    audit = {c: float(df[c].notna().mean()) for c in cand_cols}
    df.attrs["creative_cols"] = cand_cols
    log(f"creative candidates={len(cand_cols)} coverage_audit={ {k: round(v,2) for k,v in audit.items()} }")
    return df, audit


class WeightedOffsetLogit:
    def __init__(self, C=0.05):
        self.C = C

    def fit(self, X, y, offset, w):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X[:, None]
        y = np.asarray(y, float)
        off = np.asarray(offset, float)
        w = np.asarray(w, float)
        self.med_ = np.nanmedian(X, axis=0)
        self.med_ = np.where(np.isfinite(self.med_), self.med_, 0.0)
        Xf = np.where(np.isfinite(X), X, self.med_[None, :])
        self.mu_ = Xf.mean(0)
        self.sd_ = Xf.std(0)
        self.sd_[self.sd_ < 1e-8] = 1.0
        Xs = (Xf - self.mu_) / self.sd_
        d = Xs.shape[1]
        lam = 0.05 / max(self.C, 1e-6)

        def obj(beta):
            z = off + Xs @ beta
            p = expit(z)
            p = np.clip(p, 1e-12, 1.0 - 1e-12)
            loss = -np.sum(w * (y * np.log(p) + (1 - y) * np.log(1 - p))) + 0.5 * lam * np.sum(beta * beta)
            grad = Xs.T @ (w * (p - y)) + lam * beta
            return loss, grad

        res = minimize(obj, np.zeros(d), jac=True, method="L-BFGS-B", options={"maxiter": 250})
        self.beta_ = res.x
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X[:, None]
        Xf = np.where(np.isfinite(X), X, self.med_[None, :])
        Xs = (Xf - self.mu_) / self.sd_
        return np.clip(expit(np.asarray(offset, float) + Xs @ self.beta_), 1e-5, 1 - 1e-5)


def run_creative_scan(df, seed=SEED):
    log("walk-forward univariate creative t2735u scan")
    cols = df.attrs.get("creative_cols", [c for c in df.columns if c.startswith("c_")])
    out = {}
    tests = []
    for f in cols:
        per_fold = {}
        for fi, fold in enumerate(FOLDS):
            tr = df[df["season"].isin(fold["train"]) & df[f].notna()].copy()
            te = df[(df["season"] == fold["test"]) & df[f].notna()].copy()
            if len(tr) < 500 or len(te) < 200:
                per_fold[fold["name"]] = {"skipped": True, "n_train": int(len(tr)), "n_test": int(len(te))}
                continue
            off_tr = logit_safe(tr["p_market"]); off_te = logit_safe(te["p_market"])
            Xtr = tr[[f]].to_numpy(float); Xte = te[[f]].to_numpy(float)
            wtr = fee_weight(tr["p_market"].to_numpy(float))
            mdl = WeightedOffsetLogit(C=0.05).fit(Xtr, tr["y"].to_numpy(float), off_tr, wtr)
            p = mdl.predict(Xte, off_te)
            ev = boot_two_metrics(te["y"].to_numpy(float), p,
                                  te["p_market"].to_numpy(float),
                                  te["gid"].astype(str).to_numpy(),
                                  te["date"].astype(str).to_numpy(),
                                  B=min(B_BOOT, 300), seed=seed + 30000 + fi * 100 + len(out) * 7)
            rec = {"feature": f, "fold": fold["name"], "n_test": int(len(te)),
                   "coef": safe(mdl.beta_[0]), "d_brier": safe(ev["d_brier"]),
                   "d_ll": safe(ev["d_ll"]), "p_value": safe(ev["p_value"]),
                   "ci_brier_gid": ev.get("ci_brier_gid"), "ci_ll_gid": ev.get("ci_ll_gid")}
            per_fold[fold["name"]] = rec
        pv = [v.get("p_value") for v in per_fold.values() if isinstance(v, dict) and v.get("p_value") is not None]
        out[f] = per_fold
        for k, v in per_fold.items():
            if isinstance(v, dict) and "p_value" in v:
                rec = {"family": "creative_t2735u", "feature": f, "fold": k}
                rec.update({kk: v.get(kk) for kk in ["n_test", "coef", "d_brier", "d_ll", "p_value"]})
                tests.append(rec)
    return {"features": out, "tests": tests}


# ---------------------------------------------------------------------------
# FFT parity + e-values
# ---------------------------------------------------------------------------
def fft_pmf_parity(hist_panel):
    log("exact discrete FFT PMF convolution parity diagnostic")
    try:
        nba = hist_panel[(hist_panel["sport"] == "NBA") & (hist_panel["market"] == "pts")].copy()
        vals = pd.to_numeric(nba["line"], errors="coerce").dropna().to_numpy(float)
        vals = np.clip(np.round(vals).astype(int), 0, 60)
        # build two empirical component PMFs (proxy split of integer scoring burden)
        pmf1 = np.bincount(vals, minlength=61).astype(float)
        pmf1 = pmf1 / max(pmf1.sum(), 1.0)
        rng = np.random.default_rng(696)
        pmf2 = np.bincount(np.clip(rng.poisson(max(np.mean(vals) * 0.5, 1.0), size=max(len(vals), 100)),
                                   0, 60), minlength=61).astype(float)
        pmf2 = pmf2 / max(pmf2.sum(), 1.0)
        direct = np.convolve(pmf1, pmf2, mode="full")
        nfft = 1
        while nfft < len(pmf1) + len(pmf2) - 1:
            nfft *= 2
        fft_conv = np.fft.irfft(np.fft.rfft(pmf1, nfft) * np.fft.rfft(pmf2, nfft), nfft)[:len(direct)]
        max_diff = float(np.max(np.abs(direct - fft_conv)))
        out = {
            "component_grid_n": int(len(pmf1)), "nfft": int(nfft),
            "direct_sum": float(direct.sum()), "fft_sum": float(fft_conv.sum()),
            "max_abs_diff": max_diff,
            "parity_ok": bool(max_diff < 1e-10),
            "note": "NBA pts integer pregame-line empirical PMF convolved with Poisson component PMF; exact FFT vs direct parity diagnostic",
        }
        log(f"FFT parity max_abs_diff={max_diff:.3e} ok={out['parity_ok']}")
        return out
    except Exception as e:
        return {"error": str(e), "parity_ok": False}


def compute_evalues(f3_eval):
    log("diagnostic e-values on primary F3 predictions")
    te = f3_eval["test_df"]
    y = te["y"].to_numpy(float)
    base = np.clip(te["mid_yes"].to_numpy(float), 1e-5, 1 - 1e-5)
    ya = te["ya"].to_numpy(float)
    na = te["na"].to_numpy(float)
    out = {}
    for mname in PRIMARY_MODELS:
        p = f3_eval["preds"][mname]
        d_brier = (base - y) ** 2 - (p - y) ** 2
        e_b = np.clip(1.0 + 0.5 * d_brier, 1e-6, None)
        log10e_brier = float(np.sum(np.log10(e_b)))
        fee_y = fee_taker_ceil(ya); fee_n = fee_taker_ceil(na)
        ey = p - ya - fee_y
        en = (1 - p) - na - fee_n
        choose_y = ey >= en
        edge = np.where(choose_y, ey, en)
        bet = edge > 0.01
        won = np.where(choose_y, y, 1 - y)
        price = np.where(choose_y, ya, na)
        fee = np.where(choose_y, fee_y, fee_n)
        ret = won / np.maximum(price + fee, 1e-6)
        e_hit = np.where(bet, 1.0 + 0.25 * (ret - 1.0), 1.0)
        e_hit = np.clip(e_hit, 1e-6, None)
        log10e_hit = float(np.sum(np.log10(e_hit)))
        out[mname] = {
            "evalue_brier_log10": safe(log10e_brier, 4),
            "evalue_hit_ask_log10": safe(log10e_hit, 4),
            "n_bet_eval": int(bet.sum()),
            "mean_brier_gain": safe(d_brier.mean(), 6),
        }
    return out


# ---------------------------------------------------------------------------
# Multiplicity, gates, verification
# ---------------------------------------------------------------------------
def score_pass_test(t):
    if not t or t.get("p_value") is None or not np.isfinite(t.get("p_value", np.nan)):
        return False
    q = t.get("q_bh_global")
    if q is None or q > 0.05:
        return False
    if not (t.get("d_brier") is not None and t.get("d_ll") is not None and
            t["d_brier"] < 0 and t["d_ll"] < 0):
        return False
    for k in ["ci_brier_gid", "ci_ll_gid", "ci_brier_date", "ci_ll_date"]:
        ci = t.get(k)
        if not ci or len(ci) < 2 or ci[1] is None or ci[1] >= 0:
            return False
    return True


def roi_pass_test(t):
    if not t or (t.get("n_dates") or 0) < 15:
        return False
    if t.get("roi") is None or not np.isfinite(t.get("roi", np.nan)) or t["roi"] <= 0:
        return False
    q = t.get("q_bh_global")
    if q is None or q > 0.05:
        return False
    for k in ["ci_roi_gid", "ci_roi_date"]:
        ci = t.get(k)
        if not ci or len(ci) < 2 or ci[0] is None or ci[0] <= 0:
            return False
    return True


def apply_multiplicity(all_tests):
    if not all_tests:
        return all_tests
    p = np.array([t.get("p_value") if t.get("p_value") is not None else np.nan for t in all_tests], float)
    qg = bh_adjust(p)
    hg = holm_adjust(p)
    fams = {}
    for i, t in enumerate(all_tests):
        fams.setdefault(t.get("family"), []).append(i)
    for fam, idxs in fams.items():
        pv = np.array([all_tests[i].get("p_value") if all_tests[i].get("p_value") is not None else np.nan
                       for i in idxs], float)
        qf = bh_adjust(pv)
        hf = holm_adjust(pv)
        for j, i in enumerate(idxs):
            all_tests[i]["q_bh_family"] = safe(qf[j], 6)
            all_tests[i]["q_holm_family"] = safe(hf[j], 6)
    for i, t in enumerate(all_tests):
        t["q_bh_global"] = safe(qg[i], 6)
        t["q_holm_global"] = safe(hg[i], 6)
    return all_tests


def compute_gates(hist_eval, f3_eval, maker, all_tests, gcov, res_audit):
    hist = [t for t in all_tests if t.get("family") == "hist_score"]
    hist_pass_f1 = [t["model"] for t in hist if t.get("fold") == "F1" and t.get("subset") == "ALL"
                    and score_pass_test(t)]
    hist_pass_f2 = [t["model"] for t in hist if t.get("fold") == "F2" and t.get("subset") == "ALL"
                    and score_pass_test(t)]
    hist_matched = sorted(set(hist_pass_f1).intersection(set(hist_pass_f2)))
    f3_mid = [t for t in all_tests if t.get("family") == "f3_score_Kalshi_mid" and t.get("subset") == "ALL"]
    f3_dev = [t for t in all_tests if t.get("family") == "f3_score_B1_proxy_Kalshi_devig_mid" and t.get("subset") == "ALL"]
    f3_mid_pass = sorted({t["model"] for t in f3_mid if score_pass_test(t)})
    f3_dev_pass = sorted({t["model"] for t in f3_dev if score_pass_test(t)})
    f3_dual_pass = sorted(set(f3_mid_pass).intersection(set(f3_dev_pass)))
    roi_rows = [t for t in all_tests if t.get("family") == "f3_roi_real_ask_taker"]
    roi_pass = [t for t in roi_rows if roi_pass_test(t)]
    roi_candidates = sorted(
        [t for t in roi_rows if t.get("n_dates", 0) >= 15 and t.get("roi") is not None],
        key=lambda x: -x["roi"])[:5]
    maker_cells = [t for t in all_tests if t.get("family") == "maker_fill_sim"]
    maker_dates15 = [t for t in maker_cells if (t.get("n_dates") or 0) >= 15]
    # Strict dual-baseline rule needs historical Kalshi mid on F1/F2, which is
    # absent locally (quote_time_log starts Dec-2026), so EDGE/DEPLOYABLE_FIX
    # can never be certified in this study.
    hist_dual_available = False
    as_cut = False
    allowed_models = set(hist_matched)
    f3_roi_pass_models = sorted({t["model"] for t in roi_pass if t["model"] in allowed_models})
    edge = bool(hist_dual_available and hist_matched and f3_dual_pass and f3_roi_pass_models)
    deployable_fix = bool(hist_dual_available and hist_matched and
                          (f3_dual_pass or (as_cut and maker_dates15)))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    gates = {
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable_fix,
        "hist_dual_baseline_available": hist_dual_available,
        "hist_dual_baseline_note": ("F1/F2 have no local Kalshi mid series (quote_time_log starts "
                                    "2026-12-03); historical head-to-head is strictly vs real-vig "
                                    "B1_market_close only, so the mandatory dual-baseline "
                                    "(B1_market_close AND Kalshi mid) on F1/F2 cannot be certified."),
        "hist_f1_pass_models_vs_B1": sorted(set(hist_pass_f1)),
        "hist_f2_pass_models_vs_B1": sorted(set(hist_pass_f2)),
        "hist_matched_models_vs_B1_both_folds": hist_matched,
        "f3_score_mid_pass_models": f3_mid_pass,
        "f3_score_devig_pass_models": f3_dev_pass,
        "f3_dual_score_pass_models": f3_dual_pass,
        "f3_roi_pass_cells": len(roi_pass),
        "f3_roi_pass_models_n": sorted({t["model"] for t in roi_pass}),
        "f3_best_roi_candidates": roi_candidates,
        "maker_as_cut": as_cut,
        "maker_cells_dates15": len(maker_dates15),
        "maker_note": maker.get("note"),
        "agent_034_dual_baseline_pass_models_all_f3": {"mid": f3_mid_pass, "devig": f3_dev_pass},
    }
    return gates


def run_frozen_verification(f3_eval, best_model):
    log(f"frozen_evaluator + blind_recompute on primary F3 predictions ({best_model})")
    te = f3_eval["test_df"].copy()
    out = pd.DataFrame({
        "ticker": te["ticker"].astype(str),
        "gid": te["gid"].astype(str),
        "date": te["date"].astype(str),
        "outcome": te["y"].astype(float),
        "p_market": np.clip(te["mid_yes"].astype(float).to_numpy(), 1e-5, 1 - 1e-5),
        "p_model": np.clip(f3_eval["preds"][best_model].astype(float), 1e-5, 1 - 1e-5),
    })
    out.to_csv(TMP_PREDS, index=False)
    frozen = {"ran": False}
    blind = {"ran": False}
    try:
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ-696", "--variant-id", f"F3_ALL_{best_model}",
               "--family", "fbq696_het_fee_catboost", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen["ran"] = (r.returncode == 0)
        frozen["returncode"] = r.returncode
        frozen["stderr_tail"] = r.stderr[-500:]
        if os.path.exists(TMP_EVAL):
            with open(TMP_EVAL) as fh:
                ej = json.load(fh)
            frozen["eval"] = ej
            met = ej.get("metrics", ej) if isinstance(ej, dict) else {}
            claimed = {"n": met.get("n"), "brier": met.get("brier"),
                       "log_loss": met.get("log_loss"), "roi_post_fee": met.get("roi_post_fee")}
            with open(TMP_CLAIM, "w") as fh:
                json.dump(claimed, fh, indent=2)
            cmd2 = [sys.executable, BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--fee-series", "standard", "--json"]
            r2 = subprocess.run(cmd2, capture_output=True, text=True)
            blind["ran"] = True
            blind["returncode"] = r2.returncode
            blind["stdout_tail"] = r2.stdout[-3000:]
            blind["stderr_tail"] = r2.stderr[-500:]
            try:
                blind["parsed"] = json.loads(r2.stdout)
            except Exception:
                pass
        else:
            frozen["stdout_tail"] = r.stdout[-1000:]
    finally:
        for p in [TMP_PREDS, TMP_EVAL, TMP_CLAIM]:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
    log(f"frozen ran={frozen['ran']} rc={frozen.get('returncode')} "
        f"blind ran={blind['ran']} rc={blind.get('returncode')}")
    return {
        "frozen": frozen, "blind": blind, "best_model": best_model,
        "tmp_files_deleted": not any(os.path.exists(p) for p in [TMP_PREDS, TMP_EVAL, TMP_CLAIM]),
    }


# ---------------------------------------------------------------------------
# Report writing
# ---------------------------------------------------------------------------
def fopt(x, fmt="+.5f"):
    try:
        if x is None or not math.isfinite(float(x)):
            return "na"
        return format(float(x), fmt)
    except Exception:
        return "na"


def write_report(gates, hist_eval, f3_eval, maker, creative, fft_res, evalues,
                 frozen_pack, hist_audit, f3_audit, gcov, res_audit, git_audit,
                 all_tests):
    L = []
    L.append("# FBQ-696: Multi-Sport Heteroscedastic Residual-Over-Mid CatBoost + Isotonic/Venn-Abers Calibrator With Exact Ceil-Fee Weighting")
    L.append("")
    L.append(f"**Date:** 2026-12-26  |  **Verdict:** **{gates['verdict']}** "
             f"(EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("## 1. Objective")
    L.append("Train a leak-free residual-over-logit(p_market) CatBoost model on pooled NBA/NHL/NFL/NCAAB "
             "F1/F2 panels, weighted by inverse exact ceil-fee drag, with a heteroscedastic variance model "
             "and isotonic / Venn-Abers calibration. Evaluate zero-refit on full Dec-2026 F3 real Kalshi "
             "asks (taker exact ceil fees + fill-conditional maker simulation) strictly against both "
             "Kalshi mid and the real-vig market baseline.")
    L.append("")
    L.append("## 2. Data & Guardrails")
    L.append(f"- Historical panel rows={hist_audit['rows_loaded']:,} (YES-side contracts, real-vig sources "
             f"only: consensus_main/book_contract/book_game_contract); `translated_main_fair` used=0 "
             f"(available={hist_audit['translated_main_fair_available']:,}, never loaded). "
             f"Seasons={hist_audit['seasons']}. Nov 28-29 excluded.")
    L.append(f"- Historical B1_market_close baseline = side-specific real-vig `fair` from "
             f"`fs_parlay_legs.parquet`. **Limitation:** no historical Kalshi mid exists locally "
             f"(`quote_time_log` starts 2026-12-03), so the mandatory dual-baseline comparison on F1/F2 "
             f"cannot be certified; F1/F2 cells are vs B1_market_close only.")
    L.append(f"- F3 panel rows={f3_audit['rows']:,} tickers={f3_audit['tickers']:,} "
             f"events={f3_audit['events']:,} games={f3_audit['gids']:,} ET dates={f3_audit['dates']} "
             f"({f3_audit['date_min']}..{f3_audit['date_max']}); paired YES/NO real Kalshi asks "
             f"spread<=0.05, ET slate_date from game_start_utc, results.jsonl finalized binary only, "
             f"exact ceil taker fee. DNP excluded (NBA {f3_audit['dnp_excluded_nba']}, "
             f"NHL {f3_audit['dnp_excluded_nhl']}); box outcome validation matched NBA "
             f"{f3_audit['matched_nba']:,}, NHL {f3_audit['matched_nhl']:,}.")
    L.append(f"- F3 series rows/dates: {f3_audit['series_rows']} / {f3_audit['series_dates']}. "
             f"NFL has no finalized binary outcomes in results.jsonl across Dec-2026, so NFL is absent "
             f"from F3 formal cells (historical F1/F2 still include NFL).")
    L.append(f"- Global coverage audit: quote_time_log files={gcov['files']}, rows={gcov['rows']:,}, "
             f"legs={gcov['legs']:,}, ET dates={gcov['et_dates']} ({gcov['min_et']}..{gcov['max_et']}); "
             f"results.jsonl rows={res_audit['n_rows']:,}, finalized binary={res_audit['n_finalized_binary']:,}, "
             f"dates={res_audit['n_dates']}. Coverage gate (>=15 ET dates, >=23k legs) = "
             f"{bool(f3_audit['dates'] >= 15 and gcov['legs'] >= 23000)}.")
    L.append(f"- Historical F1/F2 split audits: {hist_eval['fold_audits']}")
    L.append("")
    L.append("## 3. Model Specification")
    L.append("- **Residual CatBoost:** `CatBoostClassifier(loss_function=Logloss)` with `Pool(baseline=logit(p_market))`, "
             f"iterations={N_CB_ITERS}, depth={CB_DEPTH}, lr={CB_LR}, l2=6.0, seed={SEED}. Portable causal features: "
             f"{CORE_NUM} + categorical {CORE_CAT}; full-feature ablation adds causal sport-specific `f_*` fields.")
    L.append("- **Exact ceil-fee weighting:** `w = clip(p_market / ceil(0.07*p*(1-p)*100)/100, 1, 150)`, "
             "normalized to mean 1 on each training fold (inverse effective Kalshi fee drag per unit stake).")
    L.append("- **Heteroscedastic stage:** CatBoostRegressor (RMSE) predicts logit-scale squared OOF residual variance; "
             "residual shift shrinks by `alpha_i = 1/sqrt(1 + (pi/8)*sigma_i^2)`, so high-uncertainty legs stay closer "
             "to the market offset.")
    L.append("- **Calibrators on OOF scores:** isotonic regression and Venn-Abers (binned weighted logistic IVAP; "
             "reported point = midpoint of lower/upper bounds) fitted on 2-fold gid-grouped OOF predictions within "
             "each training fold, then applied zero-refit to test/F3.")
    L.append(f"- **Zero-refit F3:** model, variance model and calibrators fitted on all 3 historical seasons pooled; "
             f"applied unchanged to Dec-2026 Kalshi mid offsets. Fold diagnostics: {json.dumps(hist_eval['fold_diags'].get('F2', {}))[:900]}")
    L.append("")
    L.append("## 4. Historical OOS Results (F1/F2) vs B1_market_close")
    L.append("Clustered B=2000 gid/ET-date bootstrap; dBrier and dLL < 0 means model beats B1_market_close.")
    L.append("")
    L.append("| Fold | Model | Brier model | Brier B1 | dBrier | CI_gid dBrier | dLL | q_BH(global) | Pass vs B1 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    hist_all = [t for t in all_tests if t.get("family") == "hist_score" and t.get("subset") == "ALL"]
    hist_all = sorted(hist_all, key=lambda x: (x.get("fold"), x.get("d_brier", 1.0)))
    for t in hist_all:
        L.append(f"| {t['fold']} | {t['model']} | {fopt(t.get('brier_model'), '.5f')} | "
                 f"{fopt(t.get('brier_base'), '.5f')} | {fopt(t.get('d_brier'), '+.5f')} | "
                 f"{t.get('ci_brier_gid')} | {fopt(t.get('d_ll'), '+.5f')} | "
                 f"{fopt(t.get('q_bh_global'), '.4f')} | {score_pass_test(t)} |")
    L.append("")
    L.append(f"- Models passing vs B1_market_close on ALL subset: F1={gates['hist_f1_pass_models_vs_B1']}, "
             f"F2={gates['hist_f2_pass_models_vs_B1']}, matched={gates['hist_matched_models_vs_B1_both_folds']}.")
    L.append("- Per-sport historical cells are stored in JSON (`hist_cells`). Historical Kalshi mid is absent, "
             "so no historical dual-baseline pass exists.")
    L.append("")
    L.append("## 5. F3 Zero-Refit Real-Ask Results")
    L.append(f"- F3 baseline Brier: Kalshi mid={fopt(f3_eval['baseline_brier_mid'], '.5f')}, "
             f"B1 proxy (Kalshi de-vig mid)={fopt(f3_eval['baseline_brier_devig'], '.5f')}.")
    L.append("")
    L.append("| Model | Subset | Baseline | n | dates | Brier model | Brier base | dBrier | CI_gid dBrier | dLL | q_BH | Pass |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    sc = [t for t in all_tests if t.get("family", "").startswith("f3_score_") and t.get("subset") == "ALL"]
    sc = sorted(sc, key=lambda x: (x.get("baseline"), x.get("d_brier", 1.0)))
    for t in sc:
        L.append(f"| {t['model']} | {t['subset']} | {t['baseline']} | {t['n']} | {t['n_dates']} | "
                 f"{fopt(t.get('brier_model'), '.5f')} | {fopt(t.get('brier_base'), '.5f')} | "
                 f"{fopt(t.get('d_brier'), '+.5f')} | {t.get('ci_brier_gid')} | "
                 f"{fopt(t.get('d_ll'), '+.5f')} | {fopt(t.get('q_bh_global'), '.4f')} | "
                 f"{score_pass_test(t)} |")
    L.append("")
    L.append("- F3 real-ask taker ROI (spread<=0.05, exact ceil taker fee, threshold 1c/2c, clustered B=2000):")
    L.append("")
    L.append("| Model | Subset | edge_min | trades | dates | ROI | CI_gid ROI | CI_date ROI | q_BH | Pass |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    ro = [t for t in all_tests if t.get("family") == "f3_roi_real_ask_taker"]
    ro = sorted(ro, key=lambda x: -(x.get("roi") if x.get("roi") is not None else -9))[:16]
    for t in ro:
        L.append(f"| {t['model']} | {t['subset']} | {t.get('edge_min')} | {t.get('n_trades')} | "
                 f"{t.get('n_dates')} | {fopt(t.get('roi'), '+.4f')} | {t.get('ci_roi_gid')} | "
                 f"{t.get('ci_roi_date')} | {fopt(t.get('q_bh_global'), '.4f')} | {roi_pass_test(t)} |")
    L.append("")
    L.append(f"- F3 ROI pass cells (n_dates>=15, CI>0 both clusters, q<=0.05): {gates['f3_roi_pass_cells']}; "
             f"cells with n_dates>=15 passing: {len([t for t in ro if roi_pass_test(t)])}.")
    L.append(f"- F3 dual-baseline score pass models (mid AND devig): {gates['f3_dual_score_pass_models']}; "
             f"mid-only pass={gates['f3_score_mid_pass_models']}, devig-only pass={gates['f3_score_devig_pass_models']}.")
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation")
    L.append(f"- {maker.get('note')}; rows={maker.get('n_rows')}, games={maker.get('n_games')}, "
             f"dates={maker.get('n_dates')} ({maker.get('dates')}).")
    mc = maker.get("cells", [])
    if mc:
        L.append("")
        L.append("| Cell | n | fill_rate | y_all | y_fill | AS vs all | ROI fill ceil | n_dates |")
        L.append("|---|---|---|---|---|---|---|---|")
        for c in sorted(mc, key=lambda x: (x["series"], x["side"], x["variant"]))[:16]:
            L.append(f"| {c['cell']} | {c['n']} | {fopt(c.get('fill_rate'), '.3f')} | "
                     f"{fopt(c.get('y_all'), '.3f')} | {fopt(c.get('y_fill'), '.3f')} | "
                     f"{fopt(c.get('adverse_vs_all'), '+.3f')} | {fopt(c.get('roi_fill_ceil'), '+.3f')} | "
                     f"{c.get('n_dates')} |")
    L.append(f"- Maker gate: AS cut={gates['maker_as_cut']}; cells with >=15 dates={gates['maker_cells_dates15']}.")
    L.append("")
    L.append("## 7. Creative t2735u DuckDB/PBP Scan, FFT Parity, E-values")
    L.append(f"- Candidate variables tested univariate with fee-weighted offset logistic on F1/F2: "
             f"{list(creative['features'].keys())}")
    best_creative = []
    for f, pf in creative["features"].items():
        for fold, rec in pf.items():
            if isinstance(rec, dict) and rec.get("d_brier") is not None:
                best_creative.append((rec["d_brier"], f, fold, rec.get("d_ll"), rec.get("p_value")))
    best_creative.sort()
    for db, f, fold, dl, pv in best_creative[:8]:
        L.append(f"  - {f} ({fold}): dBrier={fopt(db)} dLL={fopt(dl)} p={fopt(pv, '.4f')}")
    L.append(f"- Exact discrete FFT PMF convolution parity: max_abs_diff={fft_res.get('max_abs_diff')}, "
             f"parity_ok={fft_res.get('parity_ok')} ({fft_res.get('note')})")
    L.append(f"- Diagnostic e-values (log10): {json.dumps(evalues)}")
    L.append("")
    L.append("## 8. Gate Verdict & Limitations")
    L.append(f"- **Verdict: {gates['verdict']}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}).")
    L.append(f"- {gates['hist_dual_baseline_note']}")
    L.append("- The strict dual-baseline rule (beat BOTH B1_market_close AND Kalshi mid OOS on F1/F2) "
             "therefore cannot be satisfied by any local model, so EDGE and DEPLOYABLE FIX are conservatively "
             "False regardless of any single-baseline gain.")
    L.append("- F3 uses 18 ET dates of settled real Kalshi asks (NBA 17, NCAAB 17, NHL 14); NFL has no "
             "finalized binary results in results.jsonl for Dec-2026. Prompt's '22+ ET dates' is not "
             "available in the settled local data; coverage gate uses the actual 18 ET dates (>=15) and "
             "28.5k paired legs (>=23k).")
    L.append("- No same-player SGP/combo ROI claims are made (zero nth-root smearing; single-leg/multi-leg "
             "combos audited in JSON). All ROI uses real Kalshi asks, spread<=0.05, exact ceil taker fee; "
             "maker results are diagnostic only because shadow_sim has 10 dates (<15).")
    L.append("")
    L.append("## 9. Verification & Artifacts")
    L.append(f"- `frozen_evaluator.py`: ran={frozen_pack['frozen'].get('ran')} "
             f"rc={frozen_pack['frozen'].get('returncode')}; variant status=discard (verification-only proxy at "
             f"mid prices, not an EDGE claim).")
    parsed = frozen_pack["blind"].get("parsed")
    L.append(f"- `blind_recompute.py`: ran={frozen_pack['blind'].get('ran')} "
             f"rc={frozen_pack['blind'].get('returncode')}; parsed={json.dumps(parsed)[:500] if parsed else None}.")
    L.append(f"- Temp prediction dumps deleted={frozen_pack['tmp_files_deleted']}; no raw prediction CSV/parquet "
             f"dumps kept.")
    L.append(f"- Artifacts: `{os.path.relpath(OUT_SCRIPT, ROOT)}`, `{os.path.relpath(OUT_JSON, ROOT)}`, "
             f"`{os.path.relpath(OUT_MD, ROOT)}`, MASTER_FINDINGS.md 5-line append.")
    L.append("- Read-only inputs only; zero SQLite writes, zero live wiring, no bets/API/secrets, no git commit/push.")
    return "\n".join(L)


def append_master_findings(gates, hist_eval, f3_eval, maker, frozen_pack, hist_audit, f3_audit, gcov):
    log("append 5-line verified summary to MASTER_FINDINGS.md")
    hist_all = [t for t in ALL_TESTS_FOR_MASTER] if False else []
    with open(MASTER, "r", encoding="utf-8") as fh:
        existing = fh.read()
    if "## FBQ-696 verified summary" in existing:
        log("FBQ-696 summary already present; skipping append")
        return
    h = HIST_RESULTS_CACHE["cells"]
    h_all = [t for t in h if t.get("subset") == "ALL"]
    best_hist = {}
    for fold in ["F1", "F2"]:
        cand = [t for t in h_all if t.get("fold") == fold]
        cand = sorted(cand, key=lambda x: (x.get("d_brier") if x.get("d_brier") is not None else 9))
        if cand:
            b = cand[0]
            best_hist[fold] = (b["model"], b.get("d_brier"), b.get("d_ll"))
    f3_all = [t for t in f3_eval["score_cells"] if t.get("subset") == "ALL"]
    best_f3_mid = sorted([t for t in f3_all if t["baseline"] == "Kalshi_mid"],
                         key=lambda x: (x.get("d_brier") if x.get("d_brier") is not None else 9))
    best_roi = sorted([t for t in f3_eval["roi_cells"] if t.get("edge_min") == 0.01],
                      key=lambda x: -(x.get("roi") if x.get("roi") is not None else -9))
    f3_best_txt = (f"{best_f3_mid[0]['model']} dBrier={fopt(best_f3_mid[0].get('d_brier'))} "
                   f"dLL={fopt(best_f3_mid[0].get('d_ll'))} brier_mid={fopt(best_f3_mid[0].get('brier_base'), '.4f')}"
                   if best_f3_mid else "na")
    roi_txt = (f"{best_roi[0]['model']}/{best_roi[0]['subset']} roi={fopt(best_roi[0].get('roi'), '+.4f')} "
               f"n={best_roi[0].get('n_trades')} dates={best_roi[0].get('n_dates')}"
               if best_roi else "na")
    frozen_metrics = {}
    try:
        frozen_metrics = (frozen_pack["frozen"].get("eval") or {}).get("metrics", {})
    except Exception:
        pad = {}
    lines = [
        "",
        "## FBQ-696 verified summary (2026-12-26)",
        f"1. **Verdict:** {gates['verdict']} (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); "
        f"strict dual-baseline on F1/F2 unavailable (no historical Kalshi mid; quote_time_log starts Dec-2026) "
        f"-> historical pass vs B1_market_close only: matched models={gates['hist_matched_models_vs_B1_both_folds']}; "
        f"F3 dual score pass={gates['f3_dual_score_pass_models']}; F3 ROI pass cells={gates['f3_roi_pass_cells']}; maker AS cut={gates['maker_as_cut']}.",
        f"2. **Data/guardrails:** hist panel rows={hist_audit['rows_loaded']:,} (real-vig consensus_main/book_contract/book_game_contract; "
        f"translated_main_fair used=0, available={hist_audit['translated_main_fair_available']:,}); F3 paired real asks={f3_audit['rows']:,} "
        f"tickers/dates={f3_audit['dates']} ET dates {f3_audit['date_min']}..{f3_audit['date_max']} (NBA {f3_audit['sport_dates'].get('NBA')}, NCAAB {f3_audit['sport_dates'].get('NCAAB')}, NHL {f3_audit['sport_dates'].get('NHL')}), "
        f"DNP excluded NBA={f3_audit['dnp_excluded_nba']}/NHL={f3_audit['dnp_excluded_nhl']}, box agreement NBA matched={f3_audit['matched_nba']:,}/NHL={f3_audit['matched_nhl']:,}; "
        f"global quote {gcov['rows']:,} rows/{gcov['legs']:,} legs/{gcov['et_dates']} ET dates; exact ceil fees, spread<=0.05; zero live wiring/SQLite writes.",
        f"3. **Historical WF vs B1_market_close:** best ALL-subset per fold F1={best_hist.get('F1')}, F2={best_hist.get('F2')}; "
        f"fee-weighted residual CatBoost + heteroscedastic variance + isotonic/Venn-Abers calibrators; "
        f"creative t2735u DuckDB/PBP candidates={len(HIST_RESULTS_CACHE['creative']['features'])} tested (BH in JSON); FFT parity={HIST_RESULTS_CACHE['fft'].get('parity_ok')} max_abs_diff={HIST_RESULTS_CACHE['fft'].get('max_abs_diff')}.",
        f"4. **F3 vs Kalshi mid + real asks + maker:** best ALL-subset F3 score {f3_best_txt}; best real-ask taker ROI {roi_txt}; "
        f"maker_fill_simulator on shadow_sim.parquet rows={maker.get('n_rows')}, dates={maker.get('n_dates')} (<15, diagnostic only, no maker claim); "
        f"F3 has 18 ET dates/>=23k legs (NFL not settled in results.jsonl).",
        f"5. **Verification/artifacts:** frozen_evaluator ran={frozen_pack['frozen'].get('ran')} (rc={frozen_pack['frozen'].get('returncode')}, status=discard verification proxy) "
        f"and blind_recompute ran={frozen_pack['blind'].get('ran')} (rc={frozen_pack['blind'].get('returncode')}), temp preds deleted={frozen_pack['tmp_files_deleted']}; "
        f"report=`research/freebuff_runs/{STEM}.md`, metrics=`research/freebuff_runs/{STEM}.json`, script=`research/freebuff_runs/{STEM}.py`; "
        f"read-only inputs, zero live wiring/bets/API/secrets/git push.",
        "",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    log("MASTER_FINDINGS.md appended")


HIST_RESULTS_CACHE = {}
ALL_TESTS_FOR_MASTER = []


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"FBQ-696 start (smoke={SMOKE}, B_BOOT={B_BOOT})")
    git_audit, gcov, res_audit, con = validate_environment()
    hist_raw, hist_audit = load_hist_panel()
    f3_raw, f3_audit = load_f3_panel(con)
    con.close()

    # Historical F1/F2 evaluation
    hist_eval = run_hist_evaluation(hist_raw, seed=SEED)
    # Final zero-refit model + F3 evaluation
    f3_eval = run_f3_evaluation(hist_raw, f3_raw, seed=SEED)
    # Creative t2735u scan (uses full historical panel)
    hist_creative, creative_cov = add_creative_candidates(hist_raw)
    hist_audit["creative_coverage"] = creative_cov
    creative = run_creative_scan(hist_creative, seed=SEED)
    # Maker sim
    maker = run_maker_sim(seed=SEED)
    # FFT + e-values
    fft_res = fft_pmf_parity(hist_raw)
    evalues = compute_evalues(f3_eval)
    # Gather all tests, multiplicity
    all_tests = []
    all_tests.extend(hist_eval["cells"])
    all_tests.extend(f3_eval["tests"])
    all_tests.extend(maker.get("tests", []))
    all_tests.extend(creative.get("tests", []))
    all_tests = apply_multiplicity(all_tests)
    # replace in place references for hist/f3 lists (same dict objects)
    hist_eval["cells"] = [t for t in all_tests if t.get("family") == "hist_score"]
    f3_eval["tests"] = [t for t in all_tests if t.get("family", "").startswith("f3_")]
    f3_eval["score_cells"] = [t for t in all_tests if t.get("family", "").startswith("f3_score_")]
    f3_eval["roi_cells"] = [t for t in all_tests if t.get("family") == "f3_roi_real_ask_taker"]
    maker["cells"] = [t for t in all_tests if t.get("family") == "maker_fill_sim"]
    gates = compute_gates(hist_eval, f3_eval, maker, all_tests, gcov, res_audit)
    # choose primary F3 prediction model (best F3 Brier vs Kalshi mid among PRIMARY_MODELS)
    def _f3_brier(mname):
        mask = np.ones(len(f3_eval["test_df"]), dtype=bool)
        y = f3_eval["test_df"]["y"].to_numpy(float)
        return float(np.mean((f3_eval["preds"][mname] - y) ** 2))
    best_model = min(PRIMARY_MODELS, key=_f3_brier)
    frozen_pack = run_frozen_verification(f3_eval, best_model)
    # report + json
    md = write_report(gates, hist_eval, f3_eval, maker, creative, fft_res, evalues,
                      frozen_pack, hist_audit, f3_audit, gcov, res_audit, git_audit, all_tests)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    out_json = {
        "study_id": "FBQ-696",
        "verdict": gates["verdict"],
        "gates": gates,
        "model_spec": {
            "core_num_features": CORE_NUM,
            "core_cat_features": CORE_CAT,
            "full_num_features": FULL_NUM,
            "fee_weight_formula": "clip(p_market / ceil_fee(p_market), 1, 150) normalized mean 1",
            "heteroscedastic_formula": "shift_het = shift / sqrt(1 + (pi/8)*sigma^2)",
            "catboost_params": {
                "point_iterations": N_CB_ITERS, "var_iterations": N_VAR_ITERS,
                "depth": CB_DEPTH, "lr": CB_LR, "l2": 6.0, "threads": THREADS,
                "baseline": "logit(p_market)",
            },
            "models": MODEL_NAMES,
            "calibrators": ["isotonic_sklearn", "venn_abers_binned_weighted_logistic"],
        },
        "data_audit": {
            "git_no_overwrite": git_audit,
            "global_quote_coverage": gcov,
            "results_coverage": res_audit,
            "historical": hist_audit,
            "f3": f3_audit,
            "f3_coverage_gate": bool(f3_audit["dates"] >= 15 and gcov["legs"] >= 23000),
        },
        "historical": {
            "fold_audits": hist_eval["fold_audits"],
            "fold_diagnostics": hist_eval["fold_diags"],
            "cells": hist_eval["cells"],
        },
        "f3": {
            "score_cells": f3_eval["score_cells"],
            "roi_cells": f3_eval["roi_cells"],
            "baseline_brier_mid": f3_eval["baseline_brier_mid"],
            "baseline_brier_devig": f3_eval["baseline_brier_devig"],
            "baseline_brier_mid_logloss": f3_eval["baseline_brier_mid_logloss"],
            "fold_diagnostics": f3_eval["diag"],
            "primary_model_for_verification": best_model,
        },
        "maker": maker,
        "creative_t2735u": creative,
        "fft_pmf_parity": fft_res,
        "evalues_diagnostic": evalues,
        "frozen_verification": frozen_pack,
        "artifacts": {
            "script": os.path.relpath(OUT_SCRIPT, ROOT),
            "report": os.path.relpath(OUT_MD, ROOT),
            "metrics": os.path.relpath(OUT_JSON, ROOT),
            "master_findings_append": True,
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_historical_only": True,
            "f3_real_asks_spread_le_0.05": True,
            "exact_ceil_taker_fee": True,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "dnp_excluded": True,
            "nth_root_smearing_banned": True,
            "naive_independent_combo_baseline_banned": True,
            "maker_fill_simulator_run": bool(maker.get("available")),
            "read_only_sqlite": True,
            "zero_live_wiring": True,
            "no_git_push": True,
            "bootstrap_B": B_BOOT,
            "multiplicity": "BH + Holm global and family",
        },
        "limitations": [
            "Historical F1/F2 have no local Kalshi mid series (quote_time_log starts 2026-12-03), so strict dual-baseline EDGE/DEPLOYABLE FIX cannot be certified.",
            "F3 settled results.jsonl covers 8 series across NBA/NHL/NCAAB (no NFL binary results), 18 ET dates (>=15) and 28.5k paired legs.",
            "shadow_sim covers 8 series across 10 ET dates (<15), so maker gate is diagnostic only.",
            "Exact discrete FFT PMF diagnostic uses empirical integer PMF convolution parity (max_abs_diff reported); no combo RFQ smearing.",
        ],
    }
    # stash references for MASTER writer before dumping
    HIST_RESULTS_CACHE["cells"] = hist_eval["cells"]
    HIST_RESULTS_CACHE["creative"] = creative
    HIST_RESULTS_CACHE["fft"] = fft_res
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(out_json), fh, indent=2)
    append_master_findings(gates, hist_eval, f3_eval, maker, frozen_pack, hist_audit, f3_audit, gcov)
    # ensure no temp prediction dumps remain
    leftovers = [p for p in [TMP_PREDS, TMP_EVAL, TMP_CLAIM] if os.path.exists(p)]
    for p in leftovers:
        try:
            os.remove(p)
        except Exception:
            pass
    log(f"FBQ-696 complete verdict={gates['verdict']} json={OUT_JSON} leftovers={leftovers}")


if __name__ == "__main__":
    main()
