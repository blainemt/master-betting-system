#!/usr/bin/env python3
"""FBQ-768: Current-role ZIP, ZINB and NB2 count models.

Research only. Read-only inputs. No bets, no APIs, no live wiring, no secrets.

Tests separately:
  FBQ-725 diagnosis H1: current-season hierarchical NB2 dispersion state vs static
    historical dispersion (F3 count log-loss; also F1/F2).
  FBQ-725 diagnosis H2: ZIP/ZINB zero component depending on prior bench-stint
    patterns vs constant zero component, on low-count assists / 3PM and a blocks
    pseudo-line mechanism panel.
  FBQ-727 diagnosis H1: empirical-Bayes shrinkage of market residuals vs raw
    market residuals / raw player ratings.
  FBQ-727 diagnosis H2: role-change-adaptive shrinkage vs split-half reliability
    shrinkage.
Plus t2735u feature discovery: at least 3 new candidate variables from local PBP
and DuckDB/box tables, strict walk-forward OOS, BH/Holm corrected.

Guardrails: real-vig consensus_main only (translated_main_fair rows used=0);
F3 real Kalshi mid/asks over full 15-date Dec-2026 panel; ET slate dates;
Nov 28-29 excluded; DNP excluded; exact ceil taker fee; no maker claim.
"""
import glob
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
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
import pickle
import torch
from scipy.optimize import minimize
from scipy.special import betainc, expit
from scipy.stats import poisson

torch.set_num_threads(4)
torch.set_default_dtype(torch.float64)

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq768_work"
STEM = "fbq768_prob_current_role_zip_zinb_counts"
OUT_MD = RUNS / f"{STEM}.md"
OUT_JSON = RUNS / f"{STEM}.json"
OUT_PREDS = RUNS / f"{STEM}_preds.csv"
FROZEN_EVAL = RUNS / "frozen_evaluator.py"
BLIND_RECOMPUTE = RUNS / "blind_recompute.py"
MASTER = RUNS / "MASTER_FINDINGS.md"
SEED = 768
B_BOOT = 2000
STATS = ["pts", "reb", "ast", "tpm"]
ALL_STATS = STATS + ["blk"]
SERIES_TO_STAT = {
    "KXNBAPTS": "pts",
    "KXNBAREB": "reb",
    "KXNBAAST": "ast",
    "KXNBA3PT": "tpm",
}
MARKET_TO_STAT = {
    "player_points": "pts",
    "player_rebounds": "reb",
    "player_assists": "ast",
    "player_threes": "tpm",
}
NOV_EXCL = {"11-28", "11-29"}
ET_ZONE = ZoneInfo("America/New_York")

BASE_FEATURES = [
    "f_mean", "f_sd", "f_cv", "f_role_min", "f_starter", "f_pf36",
    "f_pace", "f_blowout", "f_brate", "f_line_rel",
]
BENCH_FEATURES = [
    "f_bench_rate5", "f_zero_rate_cs", "f_min_drop", "f_bench_consec",
    "f_starter_last", "f_zero_rate5",
]
RES_FEATURES = ["f_res_raw", "f_res_eb", "f_res_role"]
CANDIDATES = [
    "cr_rot_bench_box", "cr_diet_3pa_share", "cr_luck_fg_dev",
    "cr_sched_min_load3", "cr_rot_pbp_hook", "cr_rot_pbp_close",
    "cr_mkt_book_disp",
]
PBP_CANDIDATES = {"cr_rot_pbp_hook", "cr_rot_pbp_close"}
STAT_R_FALLBACK = {"pts": 9.2, "reb": 22.0, "ast": 24.0, "tpm": 19.5, "blk": 2.0}
L2_Z = 20.0
L2_MEAN = 100.0
L2_R = 20.0


def log(msg):
    print(msg, flush=True)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)$", "", s).strip()
    return s


def norm_team(s):
    return str(s).strip().upper()


def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return v if np.isfinite(v) else None
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return obj if np.isfinite(obj) else None
    if isinstance(obj, (pd.Timestamp, datetime)):
        return str(obj)
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


def kalshi_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p)) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    p = np.where(np.isfinite(p), p, 1.0)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = p[order] * n / np.arange(1, n + 1, dtype=float)
    q_sorted = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n, dtype=float)
    q[order] = np.clip(q_sorted, 0.0, 1.0)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    p = np.where(np.isfinite(p), p, 1.0)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = np.minimum.accumulate(p[order] * (n - np.arange(n)) / 1.0)
    out = np.empty(n, dtype=float)
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


# ------------------------------------------------------------------ count likelihoods
def nb_logpmf_t(y, mu, r):
    return (
        torch.lgamma(y + r)
        - torch.lgamma(r)
        - torch.lgamma(y + 1.0)
        + r * torch.log(r / (r + mu))
        + y * torch.log(mu / (r + mu))
    )


def _parse_params(params, model_type, pz, pm, pd, disp_mode):
    idx = 0
    if model_type in ("ZINB", "ZIP"):
        z0 = params[0]
        gamma = params[1:1 + pz]
        idx = 1 + pz
    else:
        z0 = None
        gamma = None
    beta = params[idx:idx + pm]
    idx += pm
    rho0 = None
    rho = None
    if disp_mode in ("const", "linear"):
        rho0 = params[idx]
        idx += 1
        if disp_mode == "linear":
            rho = params[idx:idx + pd]
            idx += pd
    return z0, gamma, beta, rho0, rho


def count_loss(params, Xm, Xz, Xd, y, ma, model_type, disp_mode, pz, r_init,
               r_fixed_vec=None):
    pm = Xm.shape[1]
    pd = Xd.shape[1] if disp_mode == "linear" else 0
    z0, gamma, beta, rho0, rho = _parse_params(params, model_type, pz, pm, pd, disp_mode)
    if model_type in ("ZINB", "ZIP"):
        zlin = z0 + (Xz @ gamma if pz > 0 else 0.0)
        pi = 0.95 * torch.sigmoid(zlin)
    else:
        pi = None
    mu_tot = torch.exp(torch.clamp(ma + (Xm @ beta if pm > 0 else 0.0), -8.0, 5.0))
    if model_type in ("ZINB", "ZIP"):
        mu_cond = torch.clamp(mu_tot / (1.0 - pi), 1e-5, 1e3)
    else:
        mu_cond = mu_tot
    if model_type in ("NB2", "ZINB"):
        if disp_mode == "linear":
            logr = rho0 + (Xd @ rho if pd > 0 else 0.0)
            r = torch.exp(torch.clamp(logr, math.log(0.2), math.log(100.0)))
        elif disp_mode == "const":
            r = torch.exp(torch.clamp(rho0, math.log(0.2), math.log(100.0)))
        else:
            r = r_fixed_vec
        if model_type == "NB2":
            logp = nb_logpmf_t(y, mu_cond, r)
        else:
            log_nb = nb_logpmf_t(y, mu_cond, r)
            logp0 = r * torch.log(r / (r + mu_cond))
            logp = torch.where(
                y <= 0.5,
                torch.logaddexp(torch.log(pi), torch.log1p(-pi) + logp0),
                torch.log1p(-pi) + log_nb,
            )
    else:
        logpmf = y * torch.log(mu_cond) - mu_cond - torch.lgamma(y + 1.0)
        logp0 = -mu_cond
        logp = torch.where(
            y <= 0.5,
            torch.logaddexp(torch.log(pi), torch.log1p(-pi) + logp0),
            torch.log1p(-pi) + logpmf,
        )
    pen = 0.0
    if model_type in ("ZINB", "ZIP") and pz > 0:
        pen = pen + 0.5 * L2_Z * (gamma @ gamma)
    if pm > 0:
        pen = pen + 0.5 * L2_MEAN * (beta @ beta)
    if disp_mode == "linear" and pd > 0:
        pen = pen + 0.5 * L2_R * (rho @ rho)
    return -logp.sum() + pen


def fit_count_model(model_type, Xm, Xz, Xd, y, ma, disp_mode="const",
                    r_init=10.0, maxiter=120):
    Xm_t = torch.tensor(np.asarray(Xm, dtype=float))
    Xz_t = torch.tensor(np.asarray(Xz, dtype=float)) if Xz is not None else torch.zeros((len(y), 0))
    Xd_t = torch.tensor(np.asarray(Xd, dtype=float)) if Xd is not None else torch.zeros((len(y), 0))
    y_t = torch.tensor(np.asarray(y, dtype=float))
    ma_t = torch.tensor(np.asarray(ma, dtype=float))
    pm = Xm_t.shape[1]
    pz = Xz_t.shape[1] if model_type in ("ZINB", "ZIP") else 0
    pd = Xd_t.shape[1] if disp_mode == "linear" else 0
    p0 = []
    bounds = []
    if model_type in ("ZINB", "ZIP"):
        p0.append(-1.0)
        bounds.append((-8.0, 8.0))
        p0.extend([0.0] * pz)
        bounds.extend([(-4.0, 4.0)] * pz)
    p0.extend([0.0] * pm)
    bounds.extend([(-3.0, 3.0)] * pm)
    if disp_mode in ("const", "linear"):
        p0.append(math.log(float(np.clip(r_init, 0.2, 100.0))))
        bounds.append((math.log(0.2), math.log(100.0)))
        if disp_mode == "linear":
            p0.extend([0.0] * pd)
            bounds.extend([(-3.0, 3.0)] * pd)
    p0 = np.asarray(p0, dtype=float)

    def obj(x):
        t = torch.tensor(x, dtype=torch.float64, requires_grad=True)
        v = count_loss(t, Xm_t, Xz_t, Xd_t, y_t, ma_t, model_type, disp_mode, pz, r_init)
        v.backward()
        g = t.grad.detach().numpy().copy()
        val = float(v.detach())
        if not np.isfinite(val) or not np.all(np.isfinite(g)):
            return 1e12, np.zeros_like(x)
        return val, g

    t0 = time.time()
    res = minimize(obj, p0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-5, "maxls": 30})
    return res, time.time() - t0


def anchor_logmu_nb2(line, q, r, iters=32):
    line = np.asarray(line, dtype=float)
    q = np.clip(np.asarray(q, dtype=float), 1e-5, 1.0 - 1e-5)
    k = np.ceil(line).astype(int)
    r_arr = np.broadcast_to(np.asarray(r, dtype=float), q.shape)
    lo = np.full(len(q), math.log(1e-5))
    hi = np.full(len(q), math.log(300.0))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        mu = np.exp(mid)
        p = r_arr / (r_arr + mu)
        surv = 1.0 - betainc(r_arr, k, p)
        too_high = surv > q
        hi = np.where(too_high, mid, hi)
        lo = np.where(too_high, lo, mid)
    return 0.5 * (lo + hi)


def est_r_nb2(y, mu):
    y = np.asarray(y, dtype=float)
    mu = np.asarray(mu, dtype=float)
    num = float(np.sum((y - mu) ** 2 - mu))
    den = float(np.sum(mu ** 2))
    if not np.isfinite(num) or not np.isfinite(den) or den <= 0 or num <= 0:
        return 100.0
    return float(np.clip(den / num, 0.2, 100.0))


def fit_reference_r(y, line, q, r_start=4.0, iters=6):
    r = float(r_start)
    mu = None
    for _ in range(iters):
        mu = np.exp(anchor_logmu_nb2(line, q, r))
        r_new = est_r_nb2(y, mu)
        if abs(r_new - r) < 1e-5:
            r = r_new
            break
        r = r_new
    mu = np.exp(anchor_logmu_nb2(line, q, r))
    return r, mu


def predict_count(model_type, params, Xm, Xz, Xd, ma, line, disp_mode,
                  pz, pm, pd, r_fixed=None):
    z0, gamma, beta, rho0, rho = _parse_params(params, model_type, pz, pm, pd, disp_mode)
    mu_tot = np.exp(np.clip(ma + (Xm @ beta if pm > 0 else 0.0), -8.0, 5.0))
    if model_type in ("ZINB", "ZIP"):
        zlin = z0 + (Xz @ gamma if pz > 0 else 0.0)
        pi = 0.95 * expit(zlin)
        mu_cond = np.clip(mu_tot / np.maximum(1.0 - pi, 1e-6), 1e-5, 1e3)
    else:
        pi = None
        mu_cond = mu_tot
    k = np.ceil(np.asarray(line, dtype=float)).astype(int)
    k = np.maximum(k, 0)
    if model_type in ("NB2", "ZINB"):
        if disp_mode == "linear":
            logr = rho0 + (Xd @ rho if pd > 0 else 0.0)
            r = np.exp(np.clip(logr, math.log(0.2), math.log(100.0)))
        elif disp_mode == "const":
            r = np.full(len(mu_cond), float(np.exp(np.clip(rho0, math.log(0.2), math.log(100.0)))))
        else:
            r = np.broadcast_to(np.asarray(r_fixed, dtype=float), mu_cond.shape).copy()
        p_nb = r / (r + mu_cond)
        surv = 1.0 - betainc(r, k, p_nb)
    else:
        surv = poisson.sf(k - 1, mu_cond)
    if model_type == "NB2":
        py = surv
    else:
        py = (1.0 - pi) * surv
    return np.clip(py, 1e-6, 1.0 - 1e-6)


def fit_prep(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, np.nan)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med)
    mu = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return {"cols": list(cols), "med": med, "mu": mu, "sd": sd}


def transform_prep(prep, df):
    cols = prep["cols"]
    if len(cols) == 0:
        return np.zeros((len(df), 0))
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, prep["med"])
    Z = (X - prep["mu"]) / prep["sd"]
    return np.clip(Z, -5.0, 5.0)


# ------------------------------------------------------------------ metrics
def loss_vec(p, y, metric):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def cluster_boot(d, cluster, B, rng):
    cl = pd.factorize(cluster)[0]
    G = int(cl.max()) + 1 if len(cl) else 0
    if G == 0:
        return 0.0, 0.0, 0.0, 1.0
    sums = np.bincount(cl, weights=d, minlength=G)
    cnts = np.bincount(cl, minlength=G).astype(float)
    obs = float(np.sum(sums) / np.sum(cnts))
    idx = rng.integers(0, G, size=(B, G))
    bsum = sums[idx].sum(axis=1)
    bcnt = cnts[idx].sum(axis=1)
    boot = bsum / np.maximum(bcnt, 1e-12)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = (1.0 + np.sum(boot >= 0.0)) / (B + 1.0)
    return obs, float(lo), float(hi), float(p)


def compare_rows(df, model_col, base_col, metric, cluster_col, B, seed):
    y = df["outcome"].to_numpy(float)
    lm = loss_vec(df[model_col].to_numpy(float), y, metric)
    lb = loss_vec(df[base_col].to_numpy(float), y, metric)
    d = lm - lb
    rng = np.random.default_rng(seed)
    obs, lo, hi, p = cluster_boot(d, df[cluster_col].to_numpy(), B, rng)
    return {
        "n": int(len(df)),
        "model_loss": float(np.mean(lm)),
        "base_loss": float(np.mean(lb)),
        "delta": obs,
        "ci_lower": lo,
        "ci_upper": hi,
        "p": p,
    }


def roi_boot(df, B, seed):
    if len(df) == 0:
        return None
    y = df["outcome"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    fee = df["fee"].to_numpy(float)
    profit = y - ask - fee
    cl = pd.factorize(df["gid"].to_numpy())[0]
    G = int(cl.max()) + 1 if len(cl) else 0
    if G == 0:
        return None
    sums = np.bincount(cl, weights=profit, minlength=G)
    costs = np.bincount(cl, weights=ask, minlength=G)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(costs[idx].sum(axis=1), 1e-12)
    roi = float(profit.sum() / max(ask.sum(), 1e-12))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = (1.0 + np.sum(boot <= 0.0)) / (B + 1.0)
    cl_d = pd.factorize(df["date"].to_numpy())[0]
    Gd = int(cl_d.max()) + 1
    sums_d = np.bincount(cl_d, weights=profit, minlength=Gd)
    costs_d = np.bincount(cl_d, weights=ask, minlength=Gd)
    idx_d = rng.integers(0, Gd, size=(B, Gd))
    boot_d = sums_d[idx_d].sum(axis=1) / np.maximum(costs_d[idx_d].sum(axis=1), 1e-12)
    lo_d, hi_d = np.percentile(boot_d, [2.5, 97.5])
    p_d = (1.0 + np.sum(boot_d <= 0.0)) / (B + 1.0)
    return {
        "n_trades": int(len(df)),
        "n_games": int(G),
        "n_dates": int(Gd),
        "hit_rate": float(y.mean()),
        "avg_ask": float(ask.mean()),
        "total_stake": float(ask.sum()),
        "total_profit": float(profit.sum()),
        "roi": roi,
        "ci_gid": [float(lo), float(hi)],
        "ci_date": [float(lo_d), float(hi_d)],
        "p_gid": float(p),
        "p_date": float(p_d),
    }


# ------------------------------------------------------------------ data loading
def load_base_hist():
    base = pd.read_parquet(RUNS / "fs_nba_base.parquet")
    legs_ps = pd.read_parquet(RUNS / "fs_parlay_legs.parquet", columns=["price_source"])
    ps_counts = legs_ps["price_source"].value_counts().to_dict()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["player"] = base["player"].astype(str)
    base["pn"] = base["player"].map(norm_name)
    base["date_et"] = base["date_et"].astype(str).str[:10]
    base["season"] = base["season"].astype(str)
    base["stat"] = base["stat"].astype(str)
    base["line"] = pd.to_numeric(base["line"], errors="coerce")
    base["p_market"] = pd.to_numeric(base["nv_over"], errors="coerce")
    base["ask"] = pd.to_numeric(base["po"], errors="coerce")
    base["actual_y"] = pd.to_numeric(base["actual"], errors="coerce")
    base["y_over"] = pd.to_numeric(base["over"], errors="coerce")
    base["hit_over"] = base["y_over"]
    base["outcome"] = base["y_over"]
    base["spread"] = base["ask"] - base["p_market"]
    min_act = pd.to_numeric(base["min_actual"], errors="coerce")
    if min_act.isna().all():
        min_act = pd.to_numeric(base["min"], errors="coerce")
    n0 = len(base)
    nov_mask = base["date_et"].str.slice(5, 10).isin(NOV_EXCL)
    nov_excl = int(nov_mask.sum())
    base = base[~nov_mask].copy()
    dnp_excl = int((min_act.loc[base.index] <= 0).sum())
    base = base[min_act.loc[base.index] >= 1].copy()
    spread_bad = int(((base["spread"] > 0.05) | (base["spread"] < -0.1) |
                      ~base["ask"].between(1e-4, 1 - 1e-4) |
                      ~base["p_market"].between(1e-4, 1 - 1e-4)).sum())
    base = base[(base["spread"] <= 0.05) & (base["spread"] > -0.10) &
                base["ask"].between(1e-4, 1 - 1e-4) &
                base["p_market"].between(1e-4, 1 - 1e-4)].copy()
    base["f_mean"] = pd.to_numeric(base["mean_stat"], errors="coerce")
    base["f_sd"] = pd.to_numeric(base["sd_stat"], errors="coerce")
    base["f_cv"] = pd.to_numeric(base["cv"], errors="coerce")
    base["f_role_min"] = pd.to_numeric(base["min_mean"], errors="coerce")
    base["f_starter"] = pd.to_numeric(base["starter_pf"], errors="coerce")
    base["f_pf36"] = pd.to_numeric(base["p_pf36"], errors="coerce")
    base["f_pace"] = pd.to_numeric(base["pace_game"], errors="coerce")
    base["f_blowout"] = pd.to_numeric(base["blowout_proxy"], errors="coerce")
    base["f_brate"] = pd.to_numeric(base["blowout_rate_prior"], errors="coerce")
    base["f_line_rel"] = (base["line"] - base["f_mean"]) / np.maximum(base["f_sd"], 0.5)
    meta = {
        "base_source_rows": int(len(base) + (n0 - len(base))),
        "base_initial_rows": int(n0),
        "consensus_minus_translated_note": "fs_nba_base nv_over equals fs_parlay_legs consensus_main fair (max diff <3e-8); po equals consensus_main ask",
        "price_source_counts": {str(k): int(v) for k, v in ps_counts.items()},
        "translated_main_fair_rows_used": 0,
        "translated_main_fair_rows_present": int(ps_counts.get("translated_main_fair", 0)),
        "consensus_main_rows_present": int(ps_counts.get("consensus_main", 0)),
        "nov28_29_excluded": int(nov_excl),
        "base_dnp_excluded": int(dnp_excl),
        "spread_filter_excluded": int(spread_bad),
        "hist_rows_eligible": int(len(base)),
        "season_counts": {str(k): int(v) for k, v in base["season"].value_counts().sort_index().items()},
        "stat_counts": {str(k): int(v) for k, v in base["stat"].value_counts().items()},
        "date_min": str(base["date_et"].min()),
        "date_max": str(base["date_et"].max()),
    }
    return base, meta


def _prev_roll(series, group, window, how="mean"):
    if how == "mean":
        return group[series].transform(lambda x: x.shift(1).rolling(window, min_periods=1).mean())
    if how == "sum":
        return group[series].transform(lambda x: x.shift(1).rolling(window, min_periods=1).sum())
    if how == "last":
        return group[series].transform(lambda x: x.shift(1))
    raise ValueError(how)


def _consec_bench(starter):
    out = []
    c = 0
    for v in starter:
        out.append(c)
        c = c + 1 if float(v) == 0.0 else 0
    return pd.Series(out, index=starter.index)


def parse_pbp_game_features(box_game):
    starters = {}
    for r in box_game.itertuples(index=False):
        if int(r.starter) == 1:
            starters.setdefault((str(r.gid), str(r.team)), set()).add(str(r.pid))
    box_gids = set(box_game["gid"].astype(str))
    files = [(p, "slim") for p in sorted(glob.glob(str(ROOT / "data/nba_factors/summary_slim/*.json")))]
    files += [(p, "raw") for p in sorted(glob.glob(str(ROOT / "data/raw/nba_v2/summary/*.json")))]
    seen = set()
    rows = []
    n_files = 0
    n_sub = 0

    def _elapsed(p, c):
        try:
            p = int(p)
        except Exception:
            return None
        if c is None:
            return None
        if isinstance(c, dict):
            c = c.get("displayValue", "")
        c = str(c)
        if ":" not in c:
            return None
        try:
            mm, ss = c.split(":")[:2]
            rem = float(mm) * 60.0 + float(ss)
        except Exception:
            return None
        if p <= 4:
            return (p - 1) * 720.0 + (720.0 - rem)
        return 2880.0 + (p - 5) * 300.0 + (300.0 - rem)

    for path, kind in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            tmap = {str(c["id"]): norm_team(c.get("abbr", ""))
                    for c in (d.get("competitors") or [])
                    if c.get("id") is not None and c.get("abbr")}
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comp = (hdr.get("competitions") or [{}])[0]
            tmap = {}
            for c in comp.get("competitors") or []:
                tm = c.get("team") or {}
                if tm.get("id") is not None and tm.get("abbreviation"):
                    tmap[str(tm["id"])] = norm_team(tm["abbreviation"])
            plays = d.get("plays") or []
        if not gid or gid in seen or gid not in box_gids or not plays or not tmap:
            continue
        if not any(starters.get((gid, t)) for t in tmap.values()):
            continue
        seen.add(gid)
        n_files += 1
        state = {t: {pid: 0.0 for pid in starters.get((gid, t), set())} for t in tmap.values()}
        ints = {}
        maxp = 4
        last_elapsed = 0.0
        for pl in plays:
            if kind == "slim":
                p = pl.get("p")
                c = pl.get("c")
                typ = str(pl.get("t", ""))
                tid = str(pl.get("tm", ""))
                ath = pl.get("ath") or []
                in_pid = str(ath[0]) if len(ath) > 0 and ath[0] is not None else ""
                out_pid = str(ath[1]) if len(ath) > 1 and ath[1] is not None else ""
            else:
                per = pl.get("period") or {}
                clk = pl.get("clock") or {}
                p = per.get("number") if isinstance(per, dict) else per
                c = clk.get("displayValue") if isinstance(clk, dict) else clk
                typ = str((pl.get("type") or {}).get("text", "") or pl.get("shortDescription", ""))
                tm = pl.get("team")
                tid = str((tm or {}).get("id", "") if isinstance(tm, dict) else (tm or ""))
                parts = pl.get("participants") or []

                def _ath(x):
                    if isinstance(x, dict):
                        return str((x.get("athlete") or {}).get("id", "") or "")
                    return str(x) if x is not None else ""

                in_pid = _ath(parts[0]) if len(parts) > 0 else ""
                out_pid = _ath(parts[1]) if len(parts) > 1 else ""
            if p is not None:
                try:
                    maxp = max(maxp, int(p))
                except Exception:
                    pass
            el = _elapsed(p, c)
            if el is None:
                continue
            last_elapsed = max(last_elapsed, float(el))
            if typ != "Substitution":
                continue
            team = tmap.get(str(tid))
            if not team:
                continue
            n_sub += 1
            st = state.setdefault(team, {})
            if out_pid and out_pid in st and st[out_pid] is not None:
                s0 = st[out_pid]
                if el > s0:
                    ints.setdefault((gid, team, out_pid), []).append((float(s0), float(el)))
                st[out_pid] = None
            if in_pid and (in_pid not in st or st[in_pid] is None):
                st[in_pid] = float(el)
        end_elapsed = 2880.0 if maxp <= 4 else 2880.0 + (maxp - 4) * 300.0
        end_elapsed = max(end_elapsed, last_elapsed)
        for team, st in state.items():
            for pid, s0 in st.items():
                if s0 is not None and end_elapsed > s0:
                    ints.setdefault((gid, team, pid), []).append((float(s0), float(end_elapsed)))
        for (g, team, pid), ilist in ints.items():
            ilist = sorted(ilist)
            if not ilist:
                continue
            starter = int(pid in starters.get((g, team), set()))
            total_s = sum(b - a for a, b in ilist)
            if total_s <= 0:
                continue
            first_start = ilist[0][0]
            first_end = ilist[0][1]
            close = int(any(a <= end_elapsed - 120.0 < b or b >= end_elapsed - 1e-6 for a, b in ilist))
            durs = np.array([b - a for a, b in ilist], dtype=float)
            rows.append({
                "gid": g,
                "pid": pid,
                "team": team,
                "pbp_starter": starter,
                "pbp_first_event_min": (first_end if starter else first_start) / 60.0,
                "pbp_close": float(close),
                "pbp_n_stints": float(len(ilist)),
                "pbp_stint_sd": float(np.std(durs, ddof=1)) / 60.0 if len(durs) >= 2 else 0.0,
                "pbp_total_min": total_s / 60.0,
            })
    pbp = pd.DataFrame(rows)
    meta = {
        "pbp_files_scanned": len(files),
        "pbp_games_used": int(n_files),
        "pbp_substitutions": int(n_sub),
        "pbp_player_game_rows": int(len(pbp)),
    }
    return pbp, meta


def build_box_features():
    b = pickle.load(open(RUNS / "fbq491_work" / "box_all.pkl", "rb"))
    b["season"] = b["season_label"].astype(str)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["team"] = b["team"].astype(str).map(norm_team)
    b["date_et"] = pd.to_datetime(b["date_et"]).dt.strftime("%Y-%m-%d")
    for c in ["min", "pts", "reb", "ast", "tpm", "blk", "fgm", "fga", "tpa", "fta",
              "oreb", "dreb", "pf", "tov", "stl", "starter", "dnp"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b = b[(b["dnp"] == 0) & (b["min"] > 0)].copy()
    b = b.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    grp = b.groupby("pid", sort=False)
    b["min_prev3"] = _prev_roll("min", grp, 3, "mean")
    b["min_prev5"] = _prev_roll("min", grp, 5, "mean")
    b["min_prev10"] = _prev_roll("min", grp, 10, "mean")
    b["bench_rate5"] = _prev_roll("starter", grp, 5, "mean")
    b["bench_rate5"] = 1.0 - b["bench_rate5"]
    b["bench_rate10"] = 1.0 - _prev_roll("starter", grp, 10, "mean")
    b["starter_prev5"] = _prev_roll("starter", grp, 5, "mean")
    b["starter_last"] = _prev_roll("starter", grp, 1, "last")
    b["bench_consec"] = b.groupby("pid", sort=False)["starter"].transform(_consec_bench)
    b["bench_rate5"] = b["bench_rate5"].fillna(0.0)
    b["bench_rate10"] = b["bench_rate10"].fillna(0.0)
    b["starter_prev5"] = b["starter_prev5"].fillna(0.0)
    b["starter_last"] = b["starter_last"].fillna(0.0)
    b["bench_consec"] = b["bench_consec"].fillna(0.0)
    b["min_prev3"] = b["min_prev3"].fillna(b["min_mean"] if "min_mean" in b else 20.0)
    b["min_prev5"] = b["min_prev5"].fillna(20.0)
    b["min_prev10"] = b["min_prev10"].fillna(20.0)
    fg_pct = b["fgm"] / np.maximum(b["fga"], 1.0)
    tpa_share = b["tpa"] / np.maximum(b["fga"], 1.0)
    b["_fg_pct"] = fg_pct
    b["_tpa_share"] = tpa_share
    b["_low_min"] = ((b["min"] < 20) | (b["starter"] == 0)).astype(float)
    # prior-season aggregates per player
    sa = b.groupby(["pid", "season"], as_index=False).agg(
        min_sum=("min", "sum"), min_cnt=("min", "count"),
        min_sq=("min", lambda x: float(np.sum(np.asarray(x, float) ** 2))),
        st_sum=("starter", "sum"),
        fg_sum=("fgm", "sum"), fga_sum=("fga", "sum"),
        tpa_sum=("tpa", "sum"),
    ).sort_values(["pid", "season"])
    for c in ["min_sum", "min_cnt", "min_sq", "st_sum", "fg_sum", "fga_sum", "tpa_sum"]:
        sa[c + "_prior"] = sa.groupby("pid")[c].cumsum() - sa[c]
    b = b.merge(sa[["pid", "season", "min_sum_prior", "min_cnt_prior", "min_sq_prior",
                    "st_sum_prior", "fg_sum_prior", "fga_sum_prior", "tpa_sum_prior"]],
                on=["pid", "season"], how="left")
    prior_min_mean = b["min_sum_prior"] / b["min_cnt_prior"].replace(0, np.nan)
    prior_min_var = (b["min_sq_prior"] / b["min_cnt_prior"].replace(0, np.nan)) - prior_min_mean ** 2
    prior_min_sd = np.sqrt(np.maximum(prior_min_var, 0.0))
    b["prior_min_mean"] = prior_min_mean.fillna(b["min_prev5"])
    b["prior_min_sd"] = prior_min_sd.fillna(8.0).clip(lower=3.0)
    b["prior_starter_rate"] = (b["st_sum_prior"] / b["min_cnt_prior"].replace(0, np.nan)).fillna(0.5)
    b["prior_fg_pct"] = (b["fg_sum_prior"] / b["fga_sum_prior"].replace(0, np.nan)).fillna(fg_pct.mean())
    b["prior_tpa_share"] = (b["tpa_sum_prior"] / b["fga_sum_prior"].replace(0, np.nan)).fillna(tpa_share.mean())
    b["f_min_drop"] = ((b["min_prev3"] - b["prior_min_mean"]) / b["prior_min_sd"]).replace([np.inf, -np.inf], 0).fillna(0.0)
    b["min_drop_abs"] = b["f_min_drop"].abs()
    b["starter_change"] = (b["starter_prev5"] - b["prior_starter_rate"]).abs()
    # candidate box features
    b["cr_rot_bench_box"] = _prev_roll("_low_min", grp, 10, "mean").fillna(0.0)
    b["cr_diet_3pa_share"] = _prev_roll("_tpa_share", grp, 10, "mean").fillna(tpa_share.mean())
    b["cr_luck_fg_dev"] = (_prev_roll("_fg_pct", grp, 10, "mean") - b["prior_fg_pct"]).fillna(0.0)
    b["_date_dt"] = pd.to_datetime(b["date_et"])
    b["_days_prev"] = b.groupby("pid", sort=False)["_date_dt"].diff().dt.days.fillna(2.0).clip(1, 10)
    b["cr_sched_min_load3"] = (_prev_roll("min", grp, 3, "sum").fillna(60.0) /
                               b["_days_prev"].clip(lower=1.0)).clip(0, 60.0)
    # PBP per-game features and prior rolling
    pbp, pbp_meta = parse_pbp_game_features(b)
    if len(pbp):
        b = b.merge(pbp[["gid", "pid", "pbp_starter", "pbp_first_event_min", "pbp_close",
                         "pbp_n_stints", "pbp_stint_sd", "pbp_total_min"]],
                    on=["gid", "pid"], how="left")
    else:
        for c in ["pbp_starter", "pbp_first_event_min", "pbp_close", "pbp_n_stints",
                  "pbp_stint_sd", "pbp_total_min"]:
            b[c] = np.nan
    b = b.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    grp = b.groupby("pid", sort=False)
    for c in ["pbp_first_event_min", "pbp_close", "pbp_n_stints", "pbp_stint_sd"]:
        b[c + "_prev5"] = grp[c].transform(lambda x: x.shift(1).rolling(5, min_periods=1).mean())
    b["cr_rot_pbp_hook"] = b["pbp_first_event_min_prev5"]
    b["cr_rot_pbp_close"] = b["pbp_close_prev5"]
    b["pbp_ever"] = b["pbp_first_event_min"].notna().astype(float)
    b["pbp_role_change"] = 0.0
    g_prev = b.groupby("pid", sort=False)["pbp_first_event_min_prev5"]
    b["pbp_role_change"] = (b["pbp_first_event_min_prev5"] - grp["pbp_first_event_min_prev5"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=1).mean())).abs().fillna(0.0) / 10.0
    b["pbp_role_change"] = b["pbp_role_change"].clip(0, 3.0)
    b["f_role_change"] = (b["min_drop_abs"] + 2.0 * b["starter_change"] + b["pbp_role_change"]).clip(0, 3.0)
    # stat-long causal features
    seasons = sorted(b["season"].unique())
    stat_frames = []
    gen_feature_cols = ["f_min_drop", "min_drop_abs", "f_bench_rate5", "f_starter_last",
                        "f_bench_consec", "f_role_change", "cr_rot_bench_box",
                        "cr_diet_3pa_share", "cr_luck_fg_dev", "cr_sched_min_load3",
                        "cr_rot_pbp_hook", "cr_rot_pbp_close", "pbp_ever"]
    gen_cols = ["gid", "pid"] + gen_feature_cols
    # map min-specific names
    b["f_bench_rate5"] = b["bench_rate5"]
    b["f_bench_consec"] = b["bench_consec"]
    b["f_starter_last"] = b["starter_last"]
    for stat in ALL_STATS:
        yv = b[stat].astype(float)
        g_season = b.groupby(["pid", "season"], sort=False)[stat]
        n_cs = b.groupby(["pid", "season"], sort=False).cumcount()
        yv_np = yv.to_numpy(float)
        cs_sum_np = g_season.cumsum().to_numpy(float) - yv_np
        cs_sum2_np = (yv ** 2).groupby([b["pid"], b["season"]], sort=False).cumsum().to_numpy(float) - yv_np ** 2
        cs_zero_np = (yv == 0).astype(float).groupby([b["pid"], b["season"]], sort=False).cumsum().to_numpy(float) - (yv == 0).astype(float).to_numpy(float)
        ncs_np = n_cs.to_numpy(float)
        cs_sum = pd.Series(cs_sum_np, index=b.index)
        cs_sum2 = pd.Series(cs_sum2_np, index=b.index)
        cs_mean = cs_sum / n_cs.replace(0, np.nan)
        cs_var = cs_sum2 / n_cs.replace(0, np.nan) - cs_mean ** 2
        cs_zero = pd.Series(cs_zero_np / np.maximum(ncs_np, 1.0), index=b.index).where(ncs_np > 0, np.nan)
        cs_zero5 = g_season.transform(lambda x: (x.astype(float) == 0).shift(1).rolling(5, min_periods=1).mean())
        prev5_mean = g_season.transform(lambda x: x.astype(float).shift(1).rolling(5, min_periods=1).mean())
        prev20_mean = g_season.transform(lambda x: x.astype(float).shift(1).rolling(20, min_periods=1).mean())
        # prior season aggregates per player
        sa2 = b.groupby(["pid", "season"], as_index=False).agg(
            s_sum=(stat, "sum"), s_cnt=(stat, "count"),
            s_sq=(stat, lambda x: float(np.sum(np.asarray(x, float) ** 2))),
        ).sort_values(["pid", "season"])
        for c in ["s_sum", "s_cnt", "s_sq"]:
            sa2[c + "_p"] = sa2.groupby("pid")[c].cumsum() - sa2[c]
        # stat-level prior dispersion per season (from prior box seasons)
        stat_r_map = {}
        for i, S in enumerate(seasons):
            if i == 0:
                stat_r_map[S] = STAT_R_FALLBACK[stat]
            else:
                prior_df = b[b["season"].isin(seasons[:i])]
                gg = prior_df.groupby(["pid", "season"])[stat].agg(["mean", "var", "count"])
                gg = gg[(gg["count"] >= 5) & gg["var"].notna()]
                if len(gg) >= 20:
                    mu_avg = float(gg["mean"].mean())
                    var_avg = float(gg["var"].mean())
                    rv = mu_avg ** 2 / max(var_avg - mu_avg, 0.2)
                    stat_r_map[S] = float(np.clip(rv, 0.5, 100.0))
                else:
                    stat_r_map[S] = STAT_R_FALLBACK[stat]
        tmp = pd.DataFrame({
            "gid": b["gid"], "pid": b["pid"], "date_et": b["date_et"],
            "season": b["season"], "team": b["team"], "stat": stat,
            "actual_box": yv,
            "cs_n": n_cs.astype(float),
            "cs_mean": cs_mean,
            "cs_var": cs_var,
            "cs_zero": cs_zero,
            "cs_zero5": cs_zero5,
            "prev5_mean": prev5_mean,
            "prev20_mean": prev20_mean,
        })
        tmp = tmp.merge(sa2[["pid", "season", "s_sum_p", "s_cnt_p", "s_sq_p"]], on=["pid", "season"], how="left")
        prior_cnt = tmp["s_cnt_p"].fillna(0.0)
        prior_mean = tmp["s_sum_p"] / prior_cnt.replace(0, np.nan)
        prior_var = tmp["s_sq_p"] / prior_cnt.replace(0, np.nan) - prior_mean ** 2
        prior_r = prior_mean ** 2 / np.maximum(prior_var - prior_mean, 0.2)
        valid_prior_r = (prior_cnt >= 10) & (prior_var > prior_mean) & (prior_mean > 0)
        stat_r_row = tmp["season"].map(stat_r_map).astype(float)
        prior_r = np.where(valid_prior_r, np.clip(prior_r, 0.5, 100.0), stat_r_row)
        r_hat_cs = tmp["cs_mean"] ** 2 / np.maximum(tmp["cs_var"] - tmp["cs_mean"], 0.1)
        valid_cs = (tmp["cs_n"] >= 3) & (tmp["cs_var"] > tmp["cs_mean"] * 1.05) & (tmp["cs_mean"] > 0)
        r_hat_cs = np.where(valid_cs, np.clip(r_hat_cs, 0.5, 100.0), np.nan)
        log_r_prior = np.log(np.clip(prior_r, 0.5, 100.0))
        log_r_cs_hat = np.log(np.clip(r_hat_cs, 0.5, 100.0))
        logr_cs = np.where(
            valid_cs & np.isfinite(log_r_cs_hat),
            (tmp["cs_n"].to_numpy(float) * log_r_cs_hat + 5.0 * log_r_prior) /
            (tmp["cs_n"].to_numpy(float) + 5.0),
            log_r_prior,
        )
        tmp["f_logr_cs"] = logr_cs
        tmp["f_zero_rate_cs"] = tmp["cs_zero"]
        tmp["f_zero_rate5"] = tmp["cs_zero5"]
        tmp["f_prior_mean"] = prior_mean
        tmp["f_prior_n"] = prior_cnt
        tmp["f_prior_r"] = prior_r
        tmp["f_rhat_cs"] = r_hat_cs
        tmp = tmp.merge(b[gen_cols].drop_duplicates(["gid", "pid"]),
                        on=["gid", "pid"], how="left")
        stat_frames.append(tmp)
    box_long = pd.concat(stat_frames, ignore_index=True)
    meta = {
        "box_rows_played": int(len(b)),
        "box_games": int(b["gid"].nunique()),
        "box_players": int(b["pid"].nunique()),
        "box_seasons": {str(k): int(v) for k, v in b["season"].value_counts().sort_index().items()},
        "box_date_min": str(b["date_et"].min()),
        "box_date_max": str(b["date_et"].max()),
        "pbp": pbp_meta,
        "pbp_by_season": {str(s): int(b.loc[(b["season"] == s) & b["pbp_ever"] == 1, "gid"].nunique())
                          for s in seasons},
        "logr_cs_finite_rate": float(np.isfinite(box_long["f_logr_cs"]).mean()),
        "feature_coverage_by_stat": {
            st: {
                "n": int(len(box_long[box_long["stat"] == st])),
                "f_logr_cs_finite": float(np.isfinite(box_long.loc[box_long["stat"] == st, "f_logr_cs"]).mean()),
                "f_zero_rate_cs": float(pd.to_numeric(box_long.loc[box_long["stat"] == st, "f_zero_rate_cs"], errors="coerce").notna().mean()),
            } for st in ALL_STATS
        },
    }
    return box_long, meta


def load_odds_market_candidate():
    con = sqlite3.connect("file:data/odds_hist.db?mode=ro", uri=True)
    q = """
    SELECT event_id, market, player, COUNT(DISTINCT book) AS nb,
           MAX(line) - MIN(line) AS line_range, AVG(line) AS mean_line
    FROM prop_lines
    WHERE sport = 'basketball_nba'
    GROUP BY 1, 2, 3
    """
    df = pd.read_sql_query(q, con)
    con.close()
    df["stat"] = df["market"].map(MARKET_TO_STAT)
    df = df[df["stat"].notna()].copy()
    df["pn"] = df["player"].map(norm_name)
    df["cr_mkt_book_disp"] = pd.to_numeric(df["line_range"], errors="coerce") / np.maximum(
        pd.to_numeric(df["mean_line"], errors="coerce").abs(), 0.5)
    df["cr_mkt_nbooks"] = pd.to_numeric(df["nb"], errors="coerce")
    agg = df.groupby(["event_id", "pn", "stat"], as_index=False).agg(
        cr_mkt_book_disp=("cr_mkt_book_disp", "mean"),
        cr_mkt_nbooks=("cr_mkt_nbooks", "mean"),
    )
    return agg, {"odds_hist_rows_read": int(len(df)), "odds_hist_market_groups": int(len(agg))}


def pooled_rxx(panel, stats=STATS):
    out = {}
    for stat in stats:
        d = panel[panel["stat"] == stat].sort_values(["pid", "season", "date_et", "gid"])
        pairs = []
        for (_, _), g in d.groupby(["pid", "season"], sort=False):
            vals = pd.to_numeric(g["actual_y"], errors="coerce").to_numpy(float)
            vals = vals[np.isfinite(vals)]
            if len(vals) >= 6:
                a = vals[0::2]
                b = vals[1::2]
                if len(a) >= 2 and len(b) >= 2:
                    pairs.append((float(a.mean()), float(b.mean())))
        if len(pairs) >= 20:
            arr = np.asarray(pairs)
            if np.std(arr[:, 0]) > 1e-9 and np.std(arr[:, 1]) > 1e-9:
                rr = float(np.corrcoef(arr[:, 0], arr[:, 1])[0, 1])
                rr = float(np.clip(rr, 0.0, 0.99))
                out[stat] = float(2.0 * rr / (1.0 + rr)) if rr > 1e-6 else 0.0
            else:
                out[stat] = 0.0
        else:
            out[stat] = 0.5
    return out


def add_hist_residual_features(hist):
    hist = hist.sort_values(["pid", "stat", "date_et", "gid"]).reset_index(drop=True)
    hist["res"] = hist["outcome"] - hist["p_market"]
    g = hist.groupby(["pid", "stat"], sort=False)
    hist["prior_all_sum"] = g["res"].transform(lambda x: x.shift(1).expanding().sum())
    hist["prior_all_n"] = g.cumcount().astype(float)
    gc = hist.groupby(["pid", "stat", "season"], sort=False)
    hist["prior_cs_sum"] = gc["res"].transform(lambda x: x.shift(1).expanding().sum())
    hist["prior_cs_n"] = gc.cumcount().astype(float)
    # prior-season only aggregates
    sa = hist.groupby(["pid", "stat", "season"], as_index=False).agg(
        res_sum=("res", "sum"), res_cnt=("res", "count")
    ).sort_values(["pid", "stat", "season"])
    for c in ["res_sum", "res_cnt"]:
        sa[c + "_p"] = sa.groupby(["pid", "stat"])[c].cumsum() - sa[c]
    hist = hist.merge(sa[["pid", "stat", "season", "res_sum_p", "res_cnt_p"]],
                      on=["pid", "stat", "season"], how="left")
    # causal pooled rxx by prior seasons
    seasons = sorted(hist["season"].unique())
    rxx_map = {}
    for i, S in enumerate(seasons):
        if i == 0:
            rxx_map[S] = {st: 0.5 for st in STATS}
        else:
            rxx_map[S] = pooled_rxx(hist[hist["season"].isin(seasons[:i])], STATS)
    # map per row
    for st in STATS:
        mask = hist["stat"] == st
        hist.loc[mask, "f_rxx"] = hist.loc[mask, "season"].map({S: rxx_map[S][st] for S in seasons}).astype(float)
    hist["f_rxx"] = hist["f_rxx"].fillna(0.5)
    res_all = hist["prior_all_sum"] / hist["prior_all_n"].replace(0, np.nan)
    res_cs = hist["prior_cs_sum"] / hist["prior_cs_n"].replace(0, np.nan)
    res_hist = hist["res_sum_p"] / hist["res_cnt_p"].replace(0, np.nan)
    hist["f_res_raw"] = res_all.fillna(0.0)
    w_rel = hist["f_rxx"] * hist["prior_all_n"] / (hist["prior_all_n"] + 10.0)
    hist["f_res_eb"] = (w_rel * res_all).fillna(0.0)
    rc = pd.to_numeric(hist.get("f_role_change", 0.0), errors="coerce").fillna(0.0).clip(0, 3.0)
    n_cs = hist["prior_cs_n"].fillna(0.0)
    n_hist = pd.to_numeric(hist["res_cnt_p"], errors="coerce").fillna(0.0)
    w_cs = n_cs * (1.0 + rc)
    w_hist = n_hist / (1.0 + rc)
    n_eff = w_cs + w_hist
    num = w_cs * res_cs.fillna(0.0) + w_hist * res_hist.fillna(0.0)
    res_role_base = np.where(n_eff > 0, num / np.maximum(n_eff, 1e-9), 0.0)
    w_role = hist["f_rxx"].to_numpy(float) * n_eff.to_numpy(float) / (
        n_eff.to_numpy(float) + 10.0 * np.exp(-0.7 * rc.to_numpy(float)))
    hist["f_res_role"] = np.clip(w_role, 0.0, 0.95) * res_role_base
    rxx_all = pooled_rxx(hist, STATS)
    return hist, rxx_all, rxx_map


def load_f3_panel(base_hist, box_long, name_map, rxx_all):
    audit = pd.read_parquet(RUNS / "fbq404_work" / "f3_audit.parquet")
    audit["sport"] = audit["sport"].astype(str)
    audit["series"] = audit["series"].astype(str)
    audit["slate_date"] = audit["slate_date"].astype(str)
    audit["side"] = audit["side"].astype(str).str.lower()
    raw = audit[(audit["sport"] == "NBA") & audit["series"].isin(SERIES_TO_STAT)].copy()
    nov_excl = int(raw["slate_date"].isin(["2026-11-28", "2026-11-29"]).sum())
    raw = raw[~raw["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    n_raw = len(raw)
    # quote metadata
    fs = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")))
    pf = f"read_parquet({fs}, union_by_name=True)"
    con = duckdb.connect()
    fk = raw[["ticker", "side", "snapshot_ts_utc"]].astype(str).drop_duplicates().copy()
    con.register("f3k", fk)
    q = f"""
    SELECT DISTINCT q.ticker, q.side, CAST(q.snapshot_ts_utc AS VARCHAR) AS snapshot_ts_utc,
           q.player, q.team, q.proj_minutes, q.game_id, q.game_date_pt
    FROM {pf} q
    JOIN f3k k ON CAST(q.ticker AS VARCHAR) = k.ticker
             AND LOWER(CAST(q.side AS VARCHAR)) = k.side
             AND CAST(q.snapshot_ts_utc AS VARCHAR) = k.snapshot_ts_utc
    WHERE q.pregame AND q.sport = 'NBA'
      AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
    """
    meta_df = con.execute(q).fetchdf()
    meta_df["ticker"] = meta_df["ticker"].astype(str)
    meta_df["side"] = meta_df["side"].astype(str).str.lower()
    meta_df["snapshot_ts_utc"] = meta_df["snapshot_ts_utc"].astype(str)
    meta_df = meta_df.drop_duplicates(["ticker", "side", "snapshot_ts_utc"])
    raw["ticker"] = raw["ticker"].astype(str)
    raw["snapshot_ts_utc_s"] = raw["snapshot_ts_utc"].astype(str)
    meta_df = meta_df.rename(columns={"snapshot_ts_utc": "snapshot_ts_utc_s"})
    f = raw.merge(meta_df, on=["ticker", "side", "snapshot_ts_utc_s"], how="left")
    meta_match = float(f["player"].notna().mean())
    # filter binary settled, ask valid, spread <= 0.05
    scalar_excl = 0
    results_total = 0
    res_dec = 0
    res_dates = set()
    res_prefix = Counter()
    with open(ROOT / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            results_total += 1
            r = str(o.get("result"))
            if r == "scalar":
                scalar_excl += 1
            s = str(o.get("settled", ""))
            if s.startswith("2026-12"):
                res_dec += 1
                res_dates.add(s[:10])
            res_prefix[str(o.get("ticker", "")).split("-")[0]] += 1
    f = f[f["result"].isin(["yes", "no"])].copy()
    f = f[f["ask_valid"].astype(bool)].copy()
    f = f[f["spread"] <= 0.05].copy()
    f = f[f["line"].notna() & f["bid"].notna() & f["ask"].notna() &
          f["ask"].between(1e-4, 1 - 1e-4) & f["bid"].between(0.0, 1.0)].copy()
    f["stat"] = f["series"].map(SERIES_TO_STAT)
    f["pn"] = f["player"].map(norm_name)
    f["pid"] = f["pn"].map(name_map)
    f["team"] = f["team"].astype(str).map(norm_team)
    f["date"] = f["slate_date"].astype(str)
    f["game_id"] = f["game_id"].astype(str)
    f["gid"] = f["game_key"].astype(str)
    f["line"] = pd.to_numeric(f["line"], errors="coerce").astype(float)
    f["bid"] = pd.to_numeric(f["bid"], errors="coerce").astype(float)
    f["ask"] = pd.to_numeric(f["ask"], errors="coerce").astype(float)
    yes_mid = (pd.to_numeric(f["yes_bid"], errors="coerce") + pd.to_numeric(f["yes_ask"], errors="coerce")) / 2.0
    side_mid = (f["bid"] + f["ask"]) / 2.0
    q_yes = np.where(f["side"].to_numpy() == "yes", side_mid.to_numpy(), 1.0 - side_mid.to_numpy())
    q_yes = np.where(np.isfinite(yes_mid.to_numpy()), yes_mid.to_numpy(), q_yes)
    f["q_yes"] = np.clip(q_yes, 1e-5, 1.0 - 1e-5)
    f["p_market_mid"] = side_mid.to_numpy(float)
    f["outcome"] = pd.to_numeric(f["hit"], errors="coerce").astype(float)
    f["y_over"] = (f["result"] == "yes").astype(float)
    # join box features
    bl = box_long[box_long["stat"].isin(STATS)].copy()
    f = f.merge(
        bl.drop(columns=["team", "date_et"], errors="ignore"),
        left_on=["pid", "game_id", "stat"],
        right_on=["pid", "gid", "stat"],
        how="left",
        suffixes=("", "_box"),
    )
    # if gid suffix got created, normalize
    if "gid_box" in f.columns:
        f["gid"] = f["gid_box"]
    box_feat_cov = float(f["actual_box"].notna().mean())
    # historical player/stat aggregates from base_hist (2023-26)
    hp = base_hist.groupby(["pid", "stat"], as_index=False).agg(
        f_mean=("actual_y", "mean"),
        f_sd=("actual_y", lambda x: float(np.std(np.asarray(x, float), ddof=1)) if len(x) > 1 else 1.0),
        hist_min=("f_role_min", "mean"),
        f_starter=("f_starter", "mean"),
        f_pf36=("f_pf36", "mean"),
        hist_n=("actual_y", "size"),
    )
    f = f.merge(hp, on=["pid", "stat"], how="left")
    f["f_cv"] = f["f_sd"] / f["f_mean"].replace(0, np.nan)
    f["f_role_min"] = pd.to_numeric(f["proj_minutes"], errors="coerce").fillna(pd.to_numeric(f["hist_min"], errors="coerce"))
    # team aggregates from base_hist unique game-team
    tg = base_hist.drop_duplicates(["gid", "team"])[["team", "f_pace", "f_blowout", "f_brate"]].copy()
    team_hist = tg.groupby("team", as_index=False).mean()
    team_hist = team_hist.rename(columns={"f_pace": "team_pace", "f_blowout": "team_blowout", "f_brate": "team_brate"})
    f = f.merge(team_hist, on="team", how="left")
    f["f_pace"] = f["team_pace"]
    f["f_blowout"] = f["team_blowout"]
    f["f_brate"] = f["team_brate"]
    f["f_line_rel"] = (f["line"] - f["f_mean"]) / np.maximum(f["f_sd"], 0.5)
    # residual features: history from base_hist + current-season F3 residual prior to date
    bh_tmp = base_hist.copy()
    bh_tmp["res"] = bh_tmp["outcome"] - bh_tmp["p_market"]
    hist_res = bh_tmp.groupby(["pid", "stat"], as_index=False).agg(
        res_hist_sum=("res", "sum"), res_hist_n=("res", "count")
    )
    f = f.merge(hist_res, on=["pid", "stat"], how="left")
    f["res_hist_n"] = f["res_hist_n"].fillna(0.0)
    res_hist = f["res_hist_sum"] / f["res_hist_n"].replace(0, np.nan)
    # F3 current-season prior residual from prior dates over-side tickers
    yes = f[f["side"] == "yes"].copy()
    yes["res_yes"] = yes["y_over"] - yes["q_yes"]
    dly = yes.groupby(["pid", "stat", "date"], as_index=False)["res_yes"].mean().sort_values(["pid", "stat", "date"])
    dly["cs_sum_prior"] = dly.groupby(["pid", "stat"])["res_yes"].transform(lambda x: x.shift(1).expanding().sum())
    dly["cs_n_prior"] = dly.groupby(["pid", "stat"]).cumcount().astype(float)
    f = f.merge(dly[["pid", "stat", "date", "cs_sum_prior", "cs_n_prior"]],
                on=["pid", "stat", "date"], how="left")
    cs_n = f["cs_n_prior"].fillna(0.0)
    res_cs = f["cs_sum_prior"] / cs_n.replace(0, np.nan)
    n_hist = f["res_hist_n"].fillna(0.0)
    # combine prior residual: history + current-season prior
    tot_sum = f["res_hist_sum"].fillna(0.0) + f["cs_sum_prior"].fillna(0.0)
    tot_n = n_hist + cs_n
    f["f_res_raw"] = np.where(tot_n > 0, tot_sum / np.maximum(tot_n, 1e-9), 0.0)
    f["f_rxx"] = f["stat"].map(rxx_all).astype(float).fillna(0.5)
    w_rel = f["f_rxx"].to_numpy(float) * tot_n.to_numpy(float) / (tot_n.to_numpy(float) + 10.0)
    f["f_res_eb"] = w_rel * f["f_res_raw"].to_numpy(float)
    rc = pd.to_numeric(f.get("f_role_change", 0.0), errors="coerce").fillna(0.0).clip(0, 3.0)
    w_hist = n_hist / (1.0 + rc)
    w_cs = cs_n * (1.0 + rc)
    n_eff = w_hist + w_cs
    num = w_hist * res_hist.fillna(0.0) + w_cs * res_cs.fillna(0.0)
    res_role_base = np.where(n_eff > 0, num / np.maximum(n_eff, 1e-9), 0.0)
    w_role = f["f_rxx"].to_numpy(float) * n_eff.to_numpy(float) / (
        n_eff.to_numpy(float) + 10.0 * np.exp(-0.7 * rc.to_numpy(float)))
    f["f_res_role"] = np.clip(w_role, 0.0, 0.95) * res_role_base
    # salvage missing box-derived numeric features with NaN; fit prep will impute
    f["f_line_rel"] = pd.to_numeric(f["f_line_rel"], errors="coerce")
    f["f_mean"] = pd.to_numeric(f["f_mean"], errors="coerce")
    f["f_sd"] = pd.to_numeric(f["f_sd"], errors="coerce")
    f["f_cv"] = pd.to_numeric(f["f_cv"], errors="coerce")
    f["f_role_min"] = pd.to_numeric(f["f_role_min"], errors="coerce")
    f["f_starter"] = pd.to_numeric(f["f_starter"], errors="coerce")
    f["f_pf36"] = pd.to_numeric(f["f_pf36"], errors="coerce")
    f["f_pace"] = pd.to_numeric(f["f_pace"], errors="coerce")
    f["f_blowout"] = pd.to_numeric(f["f_blowout"], errors="coerce")
    f["f_brate"] = pd.to_numeric(f["f_brate"], errors="coerce")
    for c in ["f_bench_rate5", "f_zero_rate_cs", "f_min_drop", "f_bench_consec",
              "f_starter_last", "f_zero_rate5", "f_role_change", "f_logr_cs",
              "f_bench_rate5", "cr_rot_bench_box", "cr_diet_3pa_share", "cr_luck_fg_dev",
              "cr_sched_min_load3", "cr_rot_pbp_hook", "cr_rot_pbp_close", "cr_mkt_book_disp"]:
        if c in f.columns:
            f[c] = pd.to_numeric(f[c], errors="coerce")
    f["f_bench_rate5"] = pd.to_numeric(f.get("f_bench_rate5"), errors="coerce")
    meta = {
        "f3_raw_nba_prop_rows": int(n_raw),
        "f3_raw_binary_rows": int(n_raw),
        "f3_raw_et_dates": int(raw["slate_date"].nunique()),
        "f3_nov28_29_excluded": int(nov_excl),
        "f3_scalar_results_excluded": int(scalar_excl),
        "f3_eligible_rows": int(len(f)),
        "f3_eligible_tickers": int(f["ticker"].nunique()),
        "f3_eligible_et_dates": int(f["date"].nunique()),
        "f3_eligible_games": int(f["gid"].nunique()),
        "f3_eligible_side_counts": {str(k): int(v) for k, v in f["side"].value_counts().items()},
        "f3_eligible_series_counts": {str(k): int(v) for k, v in f["series"].value_counts().items()},
        "f3_quote_snapshot_meta_matched": float(meta_match),
        "f3_pid_match_rate": float(f["pid"].notna().mean()),
        "f3_box_feature_match_rate": float(box_feat_cov),
        "f3_dnp_excluded": 0,
        "f3_hist_player_feature_match": float(f["f_mean"].notna().mean()),
        "results_jsonl_total_rows": int(results_total),
        "results_jsonl_dec2026_rows": int(res_dec),
        "results_jsonl_dec2026_settled_dates": int(len(res_dates)),
        "results_jsonl_dec2026_date_min": str(min(res_dates)) if res_dates else None,
        "results_jsonl_dec2026_date_max": str(max(res_dates)) if res_dates else None,
        "results_jsonl_top_series": dict(res_prefix.most_common(12)),
        "quote_time_log_files": int(len(fs)),
        "f3_coverage_gate": bool(f["date"].nunique() >= 15 and len(f) >= 23000 and res_dec >= 23000),
        "f3_creative_coverage": {
            c: float(f[c].notna().mean()) if c in f.columns else None for c in CANDIDATES
        },
    }
    # global quote_time_log audit (compact)
    try:
        gq = con.execute(f"""
          SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_date_pt) et_dates
          FROM {pf} WHERE pregame
        """).fetchdf().iloc[0].to_dict()
        meta["quote_time_log_global"] = {
            "rows_pregame": int(gq.get("rows", 0)),
            "unique_legs": int(gq.get("legs", 0)),
            "et_dates": int(gq.get("et_dates", 0)),
        }
    except Exception as e:
        meta["quote_time_log_global_error"] = str(e)
    return f, meta


# ------------------------------------------------------------------ model variants
HYP_VARIANTS = [
    {"name": "NB2_STATIC", "type": "NB2", "zero": False, "disp": "const", "disp_cols": [], "mean_extra": []},
    {"name": "NB2_ROLE_R", "type": "NB2", "zero": False, "disp": "linear", "disp_cols": ["f_logr_cs"], "mean_extra": []},
    {"name": "NB2_ROLE_R_FULL", "type": "NB2", "zero": False, "disp": "linear",
     "disp_cols": ["f_logr_cs", "f_min_drop", "f_bench_rate5"], "mean_extra": []},
    {"name": "ZINB_CONST", "type": "ZINB", "zero": True, "disp": "const", "disp_cols": [], "mean_extra": []},
    {"name": "ZINB_BENCH", "type": "ZINB", "zero": True, "disp": "const", "disp_cols": [],
     "zero_cols": BENCH_FEATURES, "mean_extra": []},
    {"name": "ZIP_CONST", "type": "ZIP", "zero": True, "disp": "none", "disp_cols": [], "mean_extra": []},
    {"name": "ZIP_BENCH", "type": "ZIP", "zero": True, "disp": "none", "disp_cols": [],
     "zero_cols": BENCH_FEATURES, "mean_extra": []},
    {"name": "NB2_RES_RAW", "type": "NB2", "zero": False, "disp": "const", "disp_cols": [], "mean_extra": ["f_res_raw"]},
    {"name": "NB2_RES_EB", "type": "NB2", "zero": False, "disp": "const", "disp_cols": [], "mean_extra": ["f_res_eb"]},
    {"name": "NB2_RES_ROLE", "type": "NB2", "zero": False, "disp": "const", "disp_cols": [], "mean_extra": ["f_res_role"]},
]
VARIANT_BY_NAME = {v["name"]: v for v in HYP_VARIANTS}


def fit_predict_variant(variant, tr, te, ytr, ma_tr, ma_te, r_ref, return_diag=False):
    mean_cols = BASE_FEATURES + list(variant.get("mean_extra", []))
    zero_cols = list(variant.get("zero_cols", [])) if variant.get("zero") else []
    disp_cols = list(variant.get("disp_cols", []))
    prep_m = fit_prep(tr, mean_cols)
    Xm_tr = transform_prep(prep_m, tr)
    Xm_te = transform_prep(prep_m, te)
    if variant.get("zero"):
        prep_z = fit_prep(tr, zero_cols) if zero_cols else {"cols": [], "med": np.array([]), "mu": np.array([]), "sd": np.array([])}
        Xz_tr = transform_prep(prep_z, tr)
        Xz_te = transform_prep(prep_z, te)
    else:
        Xz_tr = np.zeros((len(tr), 0))
        Xz_te = np.zeros((len(te), 0))
    if variant["disp"] == "linear":
        prep_d = fit_prep(tr, disp_cols)
        Xd_tr = transform_prep(prep_d, tr)
        Xd_te = transform_prep(prep_d, te)
    else:
        Xd_tr = np.zeros((len(tr), 0))
        Xd_te = np.zeros((len(te), 0))
    model_type = variant["type"]
    res, elapsed = fit_count_model(
        model_type, Xm_tr, Xz_tr, Xd_tr, ytr, ma_tr,
        disp_mode=variant["disp"], r_init=r_ref, maxiter=120,
    )
    params = res.x
    pz = Xz_tr.shape[1] if model_type in ("ZINB", "ZIP") else 0
    pm = Xm_tr.shape[1]
    pd = Xd_tr.shape[1] if variant["disp"] == "linear" else 0
    py = predict_count(model_type, params, Xm_te, Xz_te, Xd_te, ma_te,
                       te["line"].to_numpy(float), variant["disp"], pz, pm, pd,
                       r_fixed=r_ref)
    diag = {
        "success": bool(res.success), "nit": int(res.nit), "nll": float(res.fun),
        "time_sec": float(elapsed), "n_params": int(len(params)),
    }
    return py, diag


def add_pred_frame(parts, fold, stat, model, df, p_model, p_market, p_ask):
    parts.append(pd.DataFrame({
        "fold": fold,
        "stat": stat,
        "model": model,
        "gid": df["gid"].astype(str).to_numpy(),
        "date": df["date"].astype(str).to_numpy(),
        "side": df["side"].astype(str).to_numpy() if "side" in df else "YES",
        "pid": df["pid"].astype(str).to_numpy() if "pid" in df else "",
        "line": df["line"].to_numpy(float),
        "ticker": df["ticker"].astype(str).to_numpy() if "ticker" in df else df["gid"].astype(str).to_numpy(),
        "p_model": np.asarray(p_model, dtype=float),
        "p_market": np.asarray(p_market, dtype=float),
        "p_ask": np.asarray(p_ask, dtype=float),
        "ask": df["ask"].to_numpy(float),
        "outcome": df["outcome"].to_numpy(float),
    }))


def permute_cols(df, cols, rng):
    out = df.copy()
    for c in cols:
        vals = out[c].to_numpy(float).copy()
        rng.shuffle(vals)
        out[c] = vals
    return out


def main():
    t_start = time.time()
    WORK.mkdir(parents=True, exist_ok=True)
    log("loading base historical panel")
    base, base_meta = load_base_hist()
    log(f"base eligible={len(base)} seasons={base_meta['season_counts']}")

    log("building box causal role/dispersion features and PBP features")
    box_long, box_meta = build_box_features()
    log(f"box_long rows={len(box_long)} pbp={box_meta['pbp']} pbp_by_season={box_meta['pbp_by_season']}")

    nm2pid = {}
    for pid, pl in base[["pid", "player"]].drop_duplicates().itertuples(index=False):
        nm2pid[norm_name(pl)] = str(pid)
    braw = pickle.load(open(RUNS / "fbq491_work" / "box_all.pkl", "rb"))
    for pid, nm in braw[braw["name"].notna()][["pid", "name"]].drop_duplicates().itertuples(index=False):
        nm2pid.setdefault(norm_name(nm), str(pid))

    log("loading F3 Dec-2026 panel")
    hist_tmp = base.copy()
    hist_tmp["res"] = hist_tmp["outcome"] - hist_tmp["p_market"]
    rxx_all_pre = pooled_rxx(hist_tmp, STATS)
    f3, f3_meta = load_f3_panel(base, box_long, nm2pid, rxx_all_pre)
    log(f"F3 eligible={len(f3)} dates={f3_meta['f3_eligible_et_dates']} gate={f3_meta['f3_coverage_gate']}")

    log("merging historical features")
    hist = base.merge(
        box_long.drop(columns=["team", "date_et"], errors="ignore"),
        on=["gid", "pid", "stat"], how="left", suffixes=("", "_box")
    )
    if "actual_box" in hist.columns:
        box_cov_hist = float(hist["actual_box"].notna().mean())
    else:
        box_cov_hist = 0.0
    log(f"hist box feature merge coverage={box_cov_hist:.4f}")
    odds_feat, odds_meta = load_odds_market_candidate()
    hist = hist.merge(odds_feat, on=["event_id", "pn", "stat"], how="left")
    odds_cov = float(hist["cr_mkt_book_disp"].notna().mean())
    log(f"hist odds_hist market feature coverage={odds_cov:.4f} groups={odds_meta['odds_hist_market_groups']}")
    hist, rxx_all, rxx_map = add_hist_residual_features(hist)
    # roles/bench features numeric
    for c in BASE_FEATURES + BENCH_FEATURES + RES_FEATURES + ["f_role_change", "f_rxx",
                                                             "f_logr_cs", "f_zero_rate_cs",
                                                             "f_zero_rate5", "f_bench_rate5"] + CANDIDATES:
        if c in hist.columns:
            hist[c] = pd.to_numeric(hist[c], errors="coerce")
    # F3 market candidate unavailable (odds_hist stops 2026-04)
    if "cr_mkt_book_disp" not in f3.columns:
        f3["cr_mkt_book_disp"] = np.nan

    log("fitting walk-forward folds")
    splits = [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]
    pred_parts = []
    fold_sizes = []
    fit_diags = []
    r_refs = {}
    test_seed = SEED
    # standard hypothesis variants
    for fold, train_seasons, test_season in splits:
        for stat in STATS:
            tr = hist[(hist["season"].isin(train_seasons)) & (hist["stat"] == stat)].copy()
            te = hist[(hist["season"] == test_season) & (hist["stat"] == stat)].copy().reset_index(drop=True)
            ytr = np.rint(tr["actual_y"].to_numpy(float)).astype(float)
            qtr = np.clip(tr["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
            qte = np.clip(te["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
            r_ref, mu_tr = fit_reference_r(ytr, tr["line"].to_numpy(float), qtr)
            ma_tr = np.log(mu_tr)
            ma_te = anchor_logmu_nb2(te["line"].to_numpy(float), qte, r_ref)
            r_refs[f"{fold}|{stat}"] = r_ref
            te["date"] = te["date_et"].astype(str)
            te["side"] = "YES"
            tr_dates = int(tr["date_et"].nunique())
            fold_sizes.append({
                "fold": fold, "stat": stat, "train_seasons": train_seasons, "test_season": test_season,
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_dates": tr_dates, "test_dates": int(te["date_et"].nunique()),
                "test_games": int(te["gid"].nunique()), "r_ref": float(r_ref),
                "anchor_mu_train_mean": float(np.exp(ma_tr).mean()),
                "anchor_mu_test_mean": float(np.exp(ma_te).mean()),
            })
            for v in HYP_VARIANTS:
                py, diag = fit_predict_variant(v, tr, te, ytr, ma_tr, ma_te, r_ref)
                add_pred_frame(pred_parts, fold, stat, v["name"], te, py,
                               te["p_market"].to_numpy(float), te["ask"].to_numpy(float))
                fit_diags.append({"fold": fold, "stat": stat, "model": v["name"], **diag})
    # F3 zero-refit fits (train 2023-26)
    for stat in STATS:
        tr = hist[hist["stat"] == stat].copy()
        te = f3[f3["stat"] == stat].copy().reset_index(drop=True)
        ytr = np.rint(tr["actual_y"].to_numpy(float)).astype(float)
        qtr = np.clip(tr["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
        qte = np.clip(te["q_yes"].to_numpy(float), 1e-5, 1 - 1e-5)
        r_ref, mu_tr = fit_reference_r(ytr, tr["line"].to_numpy(float), qtr)
        ma_tr = np.log(mu_tr)
        ma_te = anchor_logmu_nb2(te["line"].to_numpy(float), qte, r_ref)
        r_refs[f"F3|{stat}"] = r_ref
        te["date"] = te["date"].astype(str)
        fold_sizes.append({
            "fold": "F3", "stat": stat, "train_seasons": ["2023-24", "2024-25", "2025-26"],
            "test_season": "2026-12-03..2026-12-22", "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_dates": int(tr["date_et"].nunique()), "test_dates": int(te["date"].nunique()),
            "test_games": int(te["gid"].nunique()), "r_ref": float(r_ref),
            "anchor_mu_train_mean": float(np.exp(ma_tr).mean()),
            "anchor_mu_test_mean": float(np.exp(ma_te).mean()),
        })
        for v in HYP_VARIANTS:
            py_over, diag = fit_predict_variant(v, tr, te, ytr, ma_tr, ma_te, r_ref)
            p_side = np.where(te["side"].to_numpy() == "yes", py_over, 1.0 - py_over)
            add_pred_frame(pred_parts, "F3", stat, v["name"], te, p_side,
                           te["p_market_mid"].to_numpy(float), te["ask"].to_numpy(float))
            fit_diags.append({"fold": "F3", "stat": stat, "model": v["name"], **diag})
    log(f"hypothesis fits done t={time.time()-t_start:.1f}s")

    # candidate variants full folds (non-PBP) and PBP supplementary
    cand_pred_parts = []
    cand_fit_diags = []
    for fold, train_seasons, test_season in splits:
        for cand in CANDIDATES:
            if cand in PBP_CANDIDATES:
                continue
            for stat in STATS:
                tr = hist[(hist["season"].isin(train_seasons)) & (hist["stat"] == stat)].copy()
                te = hist[(hist["season"] == test_season) & (hist["stat"] == stat)].copy().reset_index(drop=True)
                if cand == "cr_mkt_book_disp" and tr[cand].notna().sum() < 100:
                    continue
                ytr = np.rint(tr["actual_y"].to_numpy(float)).astype(float)
                qtr = np.clip(tr["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
                qte = np.clip(te["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
                r_ref, mu_tr = fit_reference_r(ytr, tr["line"].to_numpy(float), qtr)
                ma_tr = np.log(mu_tr)
                ma_te = anchor_logmu_nb2(te["line"].to_numpy(float), qte, r_ref)
                te["date"] = te["date_et"].astype(str)
                te["side"] = "YES"
                v = {"name": f"CAND_{cand}", "type": "NB2", "zero": False, "disp": "const",
                     "disp_cols": [], "mean_extra": [cand]}
                py, diag = fit_predict_variant(v, tr, te, ytr, ma_tr, ma_te, r_ref)
                add_pred_frame(cand_pred_parts, fold, stat, v["name"], te, py,
                               te["p_market"].to_numpy(float), te["ask"].to_numpy(float))
                cand_fit_diags.append({"fold": fold, "stat": stat, "model": v["name"], **diag})
    # candidate F3
    for cand in CANDIDATES:
        if cand in PBP_CANDIDATES:
            continue
        if cand == "cr_mkt_book_disp":
            continue  # unavailable on Dec-2026 Kalshi panel; marked inconclusive
        for stat in STATS:
            tr = hist[hist["stat"] == stat].copy()
            te = f3[f3["stat"] == stat].copy().reset_index(drop=True)
            ytr = np.rint(tr["actual_y"].to_numpy(float)).astype(float)
            qtr = np.clip(tr["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
            qte = np.clip(te["q_yes"].to_numpy(float), 1e-5, 1 - 1e-5)
            r_ref, mu_tr = fit_reference_r(ytr, tr["line"].to_numpy(float), qtr)
            ma_tr = np.log(mu_tr)
            ma_te = anchor_logmu_nb2(te["line"].to_numpy(float), qte, r_ref)
            te["date"] = te["date"].astype(str)
            v = {"name": f"CAND_{cand}", "type": "NB2", "zero": False, "disp": "const",
                 "disp_cols": [], "mean_extra": [cand]}
            py_over, diag = fit_predict_variant(v, tr, te, ytr, ma_tr, ma_te, r_ref)
            p_side = np.where(te["side"].to_numpy() == "yes", py_over, 1.0 - py_over)
            add_pred_frame(cand_pred_parts, "F3", stat, v["name"], te, p_side,
                           te["p_market_mid"].to_numpy(float), te["ask"].to_numpy(float))
            cand_fit_diags.append({"fold": "F3", "stat": stat, "model": v["name"], **diag})
    # PBP candidates supplementary internal 2025-26 walk-forward (train before Feb-01, test Feb-Apr) + F3 frozen
    for cand in PBP_CANDIDATES:
        for stat in STATS:
            tr_all = hist[(hist["season"] == "2025-26") & (hist["stat"] == stat)].copy()
            tr = tr_all[tr_all["date_et"] < "2026-02-01"].dropna(subset=[cand]).copy()
            te = tr_all[tr_all["date_et"] >= "2026-02-01"].dropna(subset=[cand]).copy().reset_index(drop=True)
            if len(tr) < 200 or len(te) < 200:
                continue
            ytr = np.rint(tr["actual_y"].to_numpy(float)).astype(float)
            qtr = np.clip(tr["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
            qte = np.clip(te["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
            r_ref, mu_tr = fit_reference_r(ytr, tr["line"].to_numpy(float), qtr)
            ma_tr = np.log(mu_tr)
            ma_te = anchor_logmu_nb2(te["line"].to_numpy(float), qte, r_ref)
            te["date"] = te["date_et"].astype(str)
            te["side"] = "YES"
            v_base = {"name": "NB2_STATIC", "type": "NB2", "zero": False, "disp": "const",
                      "disp_cols": [], "mean_extra": []}
            v = {"name": f"CAND_{cand}", "type": "NB2", "zero": False, "disp": "const",
                 "disp_cols": [], "mean_extra": [cand]}
            py_b, _ = fit_predict_variant(v_base, tr, te, ytr, ma_tr, ma_te, r_ref)
            add_pred_frame(cand_pred_parts, "F2_PBP", stat, "NB2_STATIC", te, py_b,
                           te["p_market"].to_numpy(float), te["ask"].to_numpy(float))
            py, diag = fit_predict_variant(v, tr, te, ytr, ma_tr, ma_te, r_ref)
            add_pred_frame(cand_pred_parts, "F2_PBP", stat, v["name"], te, py,
                           te["p_market"].to_numpy(float), te["ask"].to_numpy(float))
            cand_fit_diags.append({"fold": "F2_PBP", "stat": stat, "model": v["name"], **diag})
            # F3: train on 2025-26 valid rows with PBP, test F3
            trf = hist[(hist["season"] == "2025-26") & (hist["stat"] == stat)].dropna(subset=[cand]).copy()
            tef = f3[(f3["stat"] == stat)].dropna(subset=[cand]).copy().reset_index(drop=True)
            if len(trf) >= 200 and len(tef) >= 200:
                ytrf = np.rint(trf["actual_y"].to_numpy(float)).astype(float)
                qtrf = np.clip(trf["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
                qtef = np.clip(tef["q_yes"].to_numpy(float), 1e-5, 1 - 1e-5)
                r_ref_f, mu_trf = fit_reference_r(ytrf, trf["line"].to_numpy(float), qtrf)
                ma_trf = np.log(mu_trf)
                ma_tef = anchor_logmu_nb2(tef["line"].to_numpy(float), qtef, r_ref_f)
                tef["date"] = tef["date"].astype(str)
                py_over, _ = fit_predict_variant(v, trf, tef, ytrf, ma_trf, ma_tef, r_ref_f)
                p_side = np.where(tef["side"].to_numpy() == "yes", py_over, 1.0 - py_over)
                add_pred_frame(cand_pred_parts, "F3_PBP", stat, v["name"], tef, p_side,
                               tef["p_market_mid"].to_numpy(float), tef["ask"].to_numpy(float))
                py_b2, _ = fit_predict_variant(v_base, trf, tef, ytrf, ma_trf, ma_tef, r_ref_f)
                p_side_b = np.where(tef["side"].to_numpy() == "yes", py_b2, 1.0 - py_b2)
                add_pred_frame(cand_pred_parts, "F3_PBP", stat, "NB2_STATIC", tef, p_side_b,
                               tef["p_market_mid"].to_numpy(float), tef["ask"].to_numpy(float))
    log(f"candidate fits done t={time.time()-t_start:.1f}s")

    preds = pd.concat(pred_parts, ignore_index=True)
    preds = preds.drop_duplicates(["fold", "stat", "model", "gid", "date", "side", "pid", "line", "ticker"], keep="first").reset_index(drop=True)
    cand_preds = pd.concat(cand_pred_parts, ignore_index=True) if cand_pred_parts else pd.DataFrame()
    if len(cand_preds):
        cand_preds = cand_preds.drop_duplicates(
            ["fold", "stat", "model", "gid", "date", "side", "pid", "line", "ticker"],
            keep="first").reset_index(drop=True)
    log(f"pred rows={len(preds)} cand rows={len(cand_preds)}")

    # ---------- score tests
    def build_score_tests(df, variant_specs):
        tests = []
        seed = SEED + 10000
        for spec in variant_specs:
            mname = spec["model"]
            for fold in spec["folds"]:
                for stat in ["ALL"] + STATS:
                    d = df[(df["fold"] == fold) & (df["model"] == mname)]
                    if stat != "ALL":
                        d = d[d["stat"] == stat]
                    if len(d) < 2:
                        continue
                    baselines = spec["baselines"](fold)
                    for base_name, base_col in baselines:
                        if base_col == mname:
                            continue
                        if base_col.startswith("MODEL:"):
                            bm = base_col.split(":", 1)[1]
                            db = df[(df["fold"] == fold) & (df["model"] == bm)]
                            if stat != "ALL":
                                db = db[db["stat"] == stat]
                            if len(db) == 0:
                                continue
                            keys = ["gid", "date", "stat", "line", "ticker", "side", "pid"]
                            d = d.drop(columns=["_base_model"], errors="ignore").merge(
                                db[keys + ["p_model"]].rename(columns={"p_model": "_base_model"}),
                                on=keys, how="left", validate="many_to_one")
                            if d["_base_model"].isna().any():
                                continue
                            use_col = "_base_model"
                        else:
                            use_col = base_col
                            d = d.copy()
                        for metric in ["brier", "logloss"]:
                            seed += 1
                            r = compare_rows(d, "p_model", use_col, metric, "gid", B_BOOT, seed)
                            seed += 1
                            rd = compare_rows(d, "p_model", use_col, metric, "date", B_BOOT, seed)
                            tests.append({
                                "family": spec.get("family", "hypothesis"),
                                "model": mname, "fold": fold, "stat": stat,
                                "metric": metric, "baseline": base_name,
                                "n": r["n"], "model_loss": r["model_loss"],
                                "base_loss": r["base_loss"], "delta": r["delta"],
                                "ci_gid": [r["ci_lower"], r["ci_upper"]], "p_gid": r["p"],
                                "ci_date": [rd["ci_lower"], rd["ci_upper"]], "p_date": rd["p"],
                            })
                        # avoid duplicate merging issues on next loop; recompute d from df
        return tests

    def baselines_hyp(model):
        def f(fold):
            if fold in ("F1", "F2", "F2_PBP"):
                out = [("market_fair", "p_market"), ("parent_NB2_STATIC", "MODEL:NB2_STATIC")]
            else:
                out = [("mid", "p_market"), ("ask", "p_ask"), ("parent_NB2_STATIC", "MODEL:NB2_STATIC")]
            if model == "NB2_ROLE_R_FULL":
                out.append(("ablation_NB2_ROLE_R", "MODEL:NB2_ROLE_R"))
            if model in ("ZINB_BENCH",):
                out.append(("ablation_ZINB_CONST", "MODEL:ZINB_CONST"))
            if model in ("ZIP_BENCH",):
                out.append(("ablation_ZIP_CONST", "MODEL:ZIP_CONST"))
            if model == "NB2_RES_EB":
                out.append(("ablation_NB2_RES_RAW", "MODEL:NB2_RES_RAW"))
            if model == "NB2_RES_ROLE":
                out.append(("ablation_NB2_RES_EB", "MODEL:NB2_RES_EB"))
            return out
        return f

    hyp_specs = []
    for v in HYP_VARIANTS:
        if v["name"] == "NB2_STATIC":
            continue
        hyp_specs.append({
            "model": v["name"], "folds": ["F1", "F2", "F3"],
            "baselines": baselines_hyp(v["name"]), "family": "hypothesis",
        })
    hyp_tests = build_score_tests(preds, hyp_specs)
    # candidate tests
    cand_specs = []
    for cand in CANDIDATES:
        if cand in PBP_CANDIDATES:
            folds = ["F2_PBP", "F3_PBP"]
            def bl(fold, cand=cand):
                if fold == "F2_PBP":
                    return [("market_fair", "p_market"),
                            ("parent_NB2_STATIC", "MODEL:NB2_STATIC")]
                return [("mid", "p_market"), ("ask", "p_ask"), ("parent_NB2_STATIC", "MODEL:NB2_STATIC")]
        elif cand == "cr_mkt_book_disp":
            folds = ["F1", "F2"]
            def bl(fold, cand=cand):
                return [("market_fair", "p_market"),
                        ("parent_NB2_STATIC", "MODEL:NB2_STATIC")]
        else:
            folds = ["F1", "F2", "F3"]
            def bl(fold, cand=cand):
                if fold == "F3":
                    return [("mid", "p_market"), ("ask", "p_ask"), ("parent_NB2_STATIC", "MODEL:NB2_STATIC")]
                return [("market_fair", "p_market"),
                        ("parent_NB2_STATIC", "MODEL:NB2_STATIC")]
        cand_specs.append({
            "model": f"CAND_{cand}", "folds": folds, "baselines": bl, "family": "candidate"
        })
    cand_tests = build_score_tests(cand_preds, cand_specs) if len(cand_preds) else []
    log(f"score tests hyp={len(hyp_tests)} cand={len(cand_tests)} t={time.time()-t_start:.1f}s")

    # ---------- placebo permutation tests for main hypothesis features
    placebo_pred_parts = []
    placebo_specs = [
        ("NB2_ROLE_R", ["f_logr_cs"]),
        ("ZINB_BENCH", BENCH_FEATURES),
        ("NB2_RES_EB", ["f_res_eb"]),
    ]
    rng_p = np.random.default_rng(SEED + 999)
    for fold, train_seasons, test_season in splits:
        for pname, pcols in placebo_specs:
            v = VARIANT_BY_NAME[pname]
            for stat in STATS:
                tr = hist[(hist["season"].isin(train_seasons)) & (hist["stat"] == stat)].copy()
                te = hist[(hist["season"] == test_season) & (hist["stat"] == stat)].copy().reset_index(drop=True)
                ytr = np.rint(tr["actual_y"].to_numpy(float)).astype(float)
                qtr = np.clip(tr["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
                qte = np.clip(te["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
                r_ref, mu_tr = fit_reference_r(ytr, tr["line"].to_numpy(float), qtr)
                ma_tr = np.log(mu_tr)
                ma_te = anchor_logmu_nb2(te["line"].to_numpy(float), qte, r_ref)
                trp = permute_cols(tr, pcols, rng_p)
                tep = permute_cols(te, pcols, rng_p)
                py, _ = fit_predict_variant(v, trp, tep, ytr, ma_tr, ma_te, r_ref)
                tep["date"] = tep["date_et"].astype(str)
                tep["side"] = "YES"
                add_pred_frame(placebo_pred_parts, fold, stat, f"PLACEBO_{pname}", tep, py,
                               tep["p_market"].to_numpy(float), tep["ask"].to_numpy(float))
    for stat in STATS:
        tr = hist[hist["stat"] == stat].copy()
        te = f3[f3["stat"] == stat].copy().reset_index(drop=True)
        ytr = np.rint(tr["actual_y"].to_numpy(float)).astype(float)
        qtr = np.clip(tr["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
        qte = np.clip(te["q_yes"].to_numpy(float), 1e-5, 1 - 1e-5)
        r_ref, mu_tr = fit_reference_r(ytr, tr["line"].to_numpy(float), qtr)
        ma_tr = np.log(mu_tr)
        ma_te = anchor_logmu_nb2(te["line"].to_numpy(float), qte, r_ref)
        for pname, pcols in placebo_specs:
            v = VARIANT_BY_NAME[pname]
            trp = permute_cols(tr, pcols, rng_p)
            tep = permute_cols(te, pcols, rng_p)
            py_over, _ = fit_predict_variant(v, trp, tep, ytr, ma_tr, ma_te, r_ref)
            p_side = np.where(tep["side"].to_numpy() == "yes", py_over, 1.0 - py_over)
            tep["date"] = tep["date"].astype(str)
            add_pred_frame(placebo_pred_parts, "F3", stat, f"PLACEBO_{pname}", tep, p_side,
                           tep["p_market_mid"].to_numpy(float), tep["ask"].to_numpy(float))
    placebo_preds = pd.concat(placebo_pred_parts, ignore_index=True)
    placebo_specs_eval = []
    for pname, _ in placebo_specs:
        placebo_specs_eval.append({
            "model": f"PLACEBO_{pname}", "folds": ["F1", "F2", "F3"],
            "baselines": baselines_hyp(pname), "family": "placebo",
        })
    placebo_preds_plus = pd.concat(
        [placebo_preds, preds[preds["model"] == "NB2_STATIC"]], ignore_index=True)
    placebo_tests = build_score_tests(placebo_preds_plus, placebo_specs_eval)
    log(f"placebo tests={len(placebo_tests)} t={time.time()-t_start:.1f}s")

    # ---------- blocks pseudo-line mechanism panel (box)
    blocks_res = None
    try:
        bl = box_long[box_long["stat"] == "blk"].copy()
        bl = bl.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
        bl["pseudo_line"] = np.maximum(0.5, np.round(bl["prev20_mean"].fillna(0.5) * 2.0) / 2.0)
        bl["line"] = bl["pseudo_line"].astype(float)
        bl["outcome_over"] = (bl["actual_box"].to_numpy(float) > bl["pseudo_line"].to_numpy(float)).astype(float)
        bl["anchor_mu"] = np.maximum(bl["prev20_mean"].fillna(0.5), 0.15)
        bl["f_mean"] = bl["prev20_mean"].fillna(0.5)
        bl["f_sd"] = np.sqrt(np.maximum(bl["cs_var"].fillna(0.5), 0.1))
        bl["f_cv"] = bl["f_sd"] / np.maximum(bl["f_mean"], 0.1)
        bl["f_role_min"] = bl["f_bench_rate5"].fillna(0.0) * 0.0 + 20.0
        bl["f_starter"] = bl["f_starter_last"].fillna(0.5)
        bl["f_pf36"] = 0.0
        bl["f_pace"] = 0.0
        bl["f_blowout"] = 0.0
        bl["f_brate"] = 0.0
        bl["f_line_rel"] = (bl["pseudo_line"] - bl["f_mean"]) / np.maximum(bl["f_sd"], 0.5)
        bl["f_logr_cs"] = bl["f_logr_cs"].fillna(np.log(2.0))
        bl["f_zero_rate_cs"] = bl["f_zero_rate_cs"].fillna(0.5)
        bl["f_zero_rate5"] = bl["f_zero_rate5"].fillna(0.5)
        bl["f_bench_rate5"] = bl["f_bench_rate5"].fillna(0.0)
        bl["f_min_drop"] = bl["f_min_drop"].fillna(0.0)
        bl["f_bench_consec"] = bl["f_bench_consec"].fillna(0.0)
        bl["f_starter_last"] = bl["f_starter_last"].fillna(0.5)
        for c in BASE_FEATURES + BENCH_FEATURES:
            bl[c] = pd.to_numeric(bl[c], errors="coerce")
        blocks_variants = [
            {"name": "ZINB_CONST", "type": "ZINB", "zero": True, "disp": "const", "disp_cols": [], "mean_extra": []},
            {"name": "ZINB_BENCH", "type": "ZINB", "zero": True, "disp": "const", "disp_cols": [],
             "zero_cols": BENCH_FEATURES, "mean_extra": []},
            {"name": "ZIP_CONST", "type": "ZIP", "zero": True, "disp": "none", "disp_cols": [], "mean_extra": []},
            {"name": "ZIP_BENCH", "type": "ZIP", "zero": True, "disp": "none", "disp_cols": [],
             "zero_cols": BENCH_FEATURES, "mean_extra": []},
            {"name": "NB2_STATIC", "type": "NB2", "zero": False, "disp": "const", "disp_cols": [], "mean_extra": []},
        ]
        blocks_folds = [
            ("B_F1", ["2023-24"], "2024-25"),
            ("B_F2", ["2023-24", "2024-25"], "2025-26"),
            ("B_F3", ["2023-24", "2024-25", "2025-26"], "2026-27"),
        ]
        b_parts = []
        for bf, trs, tes in blocks_folds:
            tr = bl[bl["season"].isin(trs)].copy()
            te = bl[bl["season"] == tes].copy()
            if tes == "2026-27":
                te = te[te["date_et"] <= "2026-12-22"].copy()
            te = te.reset_index(drop=True)
            ytr = tr["actual_box"].to_numpy(float)
            r_ref, _ = fit_reference_r(ytr, tr["pseudo_line"].to_numpy(float),
                                       np.clip(tr["outcome_over"].to_numpy(float), 0.05, 0.95))
            ma_tr = np.log(tr["anchor_mu"].to_numpy(float))
            ma_te = np.log(te["anchor_mu"].to_numpy(float))
            te["date"] = te["date_et"].astype(str)
            te["side"] = "YES"
            te["outcome"] = te["outcome_over"]
            te["ask"] = 0.5
            for v in blocks_variants:
                py, _ = fit_predict_variant(v, tr, te, ytr, ma_tr, ma_te, r_ref)
                add_pred_frame(b_parts, bf, "blk", v["name"], te, py,
                               np.full(len(te), 0.5), np.full(len(te), 0.5))
        b_preds = pd.concat(b_parts, ignore_index=True)
        b_tests = []
        bs = SEED + 30000
        for bf in ["B_F1", "B_F2", "B_F3"]:
            for mname, bname in [("ZINB_BENCH", "ZINB_CONST"), ("ZIP_BENCH", "ZIP_CONST"),
                                 ("ZINB_BENCH", "NB2_STATIC"), ("ZINB_CONST", "NB2_STATIC")]:
                dm = b_preds[(b_preds["fold"] == bf) & (b_preds["model"] == mname)]
                db = b_preds[(b_preds["fold"] == bf) & (b_preds["model"] == bname)]
                if len(dm) == 0 or len(db) != len(dm):
                    continue
                dm = dm.copy()
                dm["_base"] = db["p_model"].to_numpy(float)
                for metric in ["brier", "logloss"]:
                    bs += 1
                    r = compare_rows(dm, "p_model", "_base", metric, "gid", B_BOOT, bs)
                    bs += 1
                    rd = compare_rows(dm, "p_model", "_base", metric, "date", B_BOOT, bs)
                    b_tests.append({
                        "model": mname, "baseline": bname, "fold": bf, "metric": metric,
                        "n": r["n"], "model_loss": r["model_loss"], "base_loss": r["base_loss"],
                        "delta": r["delta"], "ci_gid": [r["ci_lower"], r["ci_upper"]],
                        "ci_date": [rd["ci_lower"], rd["ci_upper"]], "p_gid": r["p"],
                    })
        pv = [x["p_gid"] for x in b_tests]
        qv = bh_adjust(pv)
        hv = holm_adjust(pv)
        for x, q, h in zip(b_tests, qv, hv):
            x["q_bh"] = float(q)
            x["q_holm"] = float(h)
            x["beat"] = bool(x["delta"] < 0 and x["ci_gid"][1] < 0 and x["ci_date"][1] < 0 and q <= 0.05)
        blocks_res = {
            "n_rows_test_by_fold": {bf: int(len(b_preds[(b_preds["fold"] == bf) & (b_preds["model"] == "ZINB_CONST")]))
                                    for bf in ["B_F1", "B_F2", "B_F3"]},
            "pseudo_line_rule": "max(0.5, round(prior20_mean*2)/2) causal box prior; no market price (mechanism only, no ROI/EDGE claim)",
            "tests": b_tests,
        }
        log(f"blocks mechanism tests={len(b_tests)} t={time.time()-t_start:.1f}s")
    except Exception as e:
        blocks_res = {"error": str(e)}
        log(f"blocks block error: {e}")

    # ---------- ROI
    def compute_roi(df, model_name, fold, scope, seed_val):
        d = df[(df["fold"] == fold) & (df["model"] == model_name)].copy()
        if scope != "ALL":
            d = d[d["stat"] == scope]
        d["fee"] = kalshi_fee(d["ask"].to_numpy(float))
        if fold in ("F1", "F2"):
            # over-side real-vig ask; require ask 20-85c
            m = (d["p_model"] > d["ask"] + d["fee"]) & d["ask"].between(0.20, 0.85)
        else:
            m = (d["p_model"] > d["ask"] + d["fee"]) & d["ask"].between(0.20, 0.85)
        sel = d[m].copy()
        rb = roi_boot(sel, B_BOOT, seed_val)
        if rb is None:
            return {"model": model_name, "fold": fold, "scope": scope, "n_trades": 0,
                    "roi": None, "ci_gid": None, "ci_date": None, "p_gid": None, "pass": False}
        return {"model": model_name, "fold": fold, "scope": scope, **rb, "pass": False}

    roi_rows = []
    roi_seed = SEED + 50000
    for v in HYP_VARIANTS:
        if v["name"] == "NB2_STATIC":
            continue
        for fold in ["F1", "F2", "F3"]:
            for scope in ["ALL"] + STATS:
                roi_seed += 1
                roi_rows.append(compute_roi(preds, v["name"], fold, scope, roi_seed))
    # candidate ROI primary ALL
    for cand in CANDIDATES:
        if cand in PBP_CANDIDATES:
            for fold in ["F2_PBP", "F3_PBP"]:
                roi_seed += 1
                roi_rows.append(compute_roi(cand_preds, f"CAND_{cand}", fold, "ALL", roi_seed))
        elif cand == "cr_mkt_book_disp":
            for fold in ["F1", "F2"]:
                roi_seed += 1
                roi_rows.append(compute_roi(cand_preds, f"CAND_{cand}", fold, "ALL", roi_seed))
        else:
            for fold in ["F1", "F2", "F3"]:
                roi_seed += 1
                roi_rows.append(compute_roi(cand_preds, f"CAND_{cand}", fold, "ALL", roi_seed))
    log(f"ROI computed rows={len(roi_rows)} t={time.time()-t_start:.1f}s")

    # ---------- multiplicity across formal families
    # family 1: hypothesis score tests + primary ROI cells (ALL and stats for hypothesis models)
    hyp_p = [x["p_gid"] for x in hyp_tests]
    roi_hyp = [x for x in roi_rows if not x["model"].startswith("CAND_")]
    hyp_p_roi = [x["p_gid"] if x.get("p_gid") is not None else 1.0 for x in roi_hyp]
    all_hyp_p = hyp_p + hyp_p_roi
    q_bh = bh_adjust(all_hyp_p)
    q_hol = holm_adjust(all_hyp_p)
    for x, q, h in zip(hyp_tests, q_bh[:len(hyp_tests)], q_hol[:len(hyp_tests)]):
        x["q_bh"] = float(q)
        x["q_holm"] = float(h)
        x["beat"] = bool(x["delta"] < 0 and x["ci_gid"][1] < 0 and x["ci_date"][1] < 0 and q <= 0.05)
    for x, q, h in zip(roi_hyp, q_bh[len(hyp_tests):], q_hol[len(hyp_tests):]):
        x["q_bh"] = float(q)
        x["q_holm"] = float(h)
        x["pass"] = bool(x.get("n_trades", 0) >= 50 and x.get("roi") is not None and x["roi"] > 0 and
                         x["ci_gid"][0] > 0 and x["ci_date"][0] > 0 and q <= 0.05)
    # placebos family
    pv = [x["p_gid"] for x in placebo_tests]
    if pv:
        qp = bh_adjust(pv)
        hp = holm_adjust(pv)
        for x, q, h in zip(placebo_tests, qp, hp):
            x["q_bh"] = float(q)
            x["q_holm"] = float(h)
            x["beat"] = bool(x["delta"] < 0 and x["ci_gid"][1] < 0 and x["ci_date"][1] < 0 and q <= 0.05)
    # candidates family (score + ROI)
    cand_p = [x["p_gid"] for x in cand_tests]
    roi_cand = [x for x in roi_rows if x["model"].startswith("CAND_")]
    cand_p_roi = [x["p_gid"] if x.get("p_gid") is not None else 1.0 for x in roi_cand]
    all_cand_p = cand_p + cand_p_roi
    if all_cand_p:
        qc = bh_adjust(all_cand_p)
        hc = holm_adjust(all_cand_p)
        for x, q, h in zip(cand_tests, qc[:len(cand_tests)], hc[:len(cand_tests)]):
            x["q_bh"] = float(q)
            x["q_holm"] = float(h)
            x["beat"] = bool(x["delta"] < 0 and x["ci_gid"][1] < 0 and x["ci_date"][1] < 0 and q <= 0.05)
        for x, q, h in zip(roi_cand, qc[len(cand_tests):], hc[len(cand_tests):]):
            x["q_bh"] = float(q)
            x["q_holm"] = float(h)
            x["pass"] = bool(x.get("n_trades", 0) >= 50 and x.get("roi") is not None and x["roi"] > 0 and
                             x["ci_gid"][0] > 0 and x["ci_date"][0] > 0 and q <= 0.05)

    # ---------- verdict logic
    # helper to look up a score test
    def find_test(tests, model, fold, stat, metric, baseline):
        for x in tests:
            if (x["model"] == model and x["fold"] == fold and x["stat"] == stat and
                    x["metric"] == metric and x["baseline"] == baseline):
                return x
        return None

    hyp_models_primary = [v["name"] for v in HYP_VARIANTS if v["name"] != "NB2_STATIC"]
    cell_summary = []
    deployable_cells = []
    edge_cells = []
    for mname in hyp_models_primary:
        for stat in STATS:
            # F1/F2 beat market_fair + parent_NB2_STATIC on Brier+logloss
            f12_ok = True
            f12_detail = {}
            for fold in ["F1", "F2"]:
                for metric in ["brier", "logloss"]:
                    for base in ["market_fair", "parent_NB2_STATIC"]:
                        t = find_test(hyp_tests, mname, fold, stat, metric, base)
                        ok = bool(t is not None and t["beat"])
                        f12_ok = f12_ok and ok
                        f12_detail[f"{fold}_{metric}_{base}"] = ok
            f3_ok = True
            f3_detail = {}
            for metric in ["brier", "logloss"]:
                for base in ["mid", "ask", "parent_NB2_STATIC"]:
                    t = find_test(hyp_tests, mname, "F3", stat, metric, base)
                    ok = bool(t is not None and t["beat"])
                    f3_ok = f3_ok and ok
                    f3_detail[f"F3_{metric}_{base}"] = ok
            # ablation support for H2 etc (for reporting only)
            ablation = None
            if mname == "ZINB_BENCH":
                ablation = bool(all(find_test(hyp_tests, "ZINB_BENCH", fold, stat, metric, "ablation_ZINB_CONST") is not None and
                                      find_test(hyp_tests, "ZINB_BENCH", fold, stat, metric, "ablation_ZINB_CONST")["beat"]
                                      for fold in ["F1", "F2"] for metric in ["brier", "logloss"]))
            if mname == "ZIP_BENCH":
                ablation = bool(all(find_test(hyp_tests, "ZIP_BENCH", fold, stat, metric, "ablation_ZIP_CONST") is not None and
                                      find_test(hyp_tests, "ZIP_BENCH", fold, stat, metric, "ablation_ZIP_CONST")["beat"]
                                      for fold in ["F1", "F2"] for metric in ["brier", "logloss"]))
            if mname == "NB2_RES_EB":
                ablation = bool(all(find_test(hyp_tests, "NB2_RES_EB", fold, stat, metric, "ablation_NB2_RES_RAW") is not None and
                                      find_test(hyp_tests, "NB2_RES_EB", fold, stat, metric, "ablation_NB2_RES_RAW")["beat"]
                                      for fold in ["F1", "F2"] for metric in ["brier", "logloss"]))
            if mname == "NB2_RES_ROLE":
                ablation = bool(all(find_test(hyp_tests, "NB2_RES_ROLE", fold, stat, metric, "ablation_NB2_RES_EB") is not None and
                                      find_test(hyp_tests, "NB2_RES_ROLE", fold, stat, metric, "ablation_NB2_RES_EB")["beat"]
                                      for fold in ["F1", "F2"] for metric in ["brier", "logloss"]))
            # ROI pass on F3 ALL/stat and F1/F2 stat
            roi_f3 = next((x for x in roi_rows if x["model"] == mname and x["fold"] == "F3" and x["scope"] == stat), None)
            roi_f12 = [x for x in roi_rows if x["model"] == mname and x["fold"] in ("F1", "F2") and x["scope"] == stat]
            roi_edge = bool(roi_f3 is not None and roi_f3.get("pass") and
                            any(x.get("pass") for x in roi_f12))
            cell_summary.append({
                "model": mname, "stat": stat,
                "f12_beat_market_and_parent": f12_ok,
                "f3_beat_mid_ask_parent": f3_ok,
                "ablation_beat_f12": ablation,
                "roi_f3": roi_f3, "roi_f12": roi_f12,
                "deployable": bool(f12_ok and f3_ok),
                "edge": bool(f12_ok and f3_ok and roi_edge),
            })
            if f12_ok and f3_ok:
                deployable_cells.append({"model": mname, "stat": stat})
            if f12_ok and f3_ok and roi_edge:
                edge_cells.append({"model": mname, "stat": stat})

    verdict = "NO EDGE"
    if edge_cells:
        verdict = "EDGE"
    elif deployable_cells:
        verdict = "DEPLOYABLE FIX"
    verdict_bits = {
        "verdict": verdict,
        "EDGE": bool(edge_cells),
        "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX" or edge_cells),
        "edge_cells": edge_cells,
        "deployable_cells": deployable_cells,
        "f3_coverage_gate": bool(f3_meta["f3_coverage_gate"]),
        "hypothesis_beats_total": int(sum(1 for x in hyp_tests if x.get("beat"))),
        "candidate_beats_total": int(sum(1 for x in cand_tests if x.get("beat"))),
        "roi_pass_total": int(sum(1 for x in roi_rows if x.get("pass"))),
        "placebo_beats_total": int(sum(1 for x in placebo_tests if x.get("beat"))),
    }

    # ---------- primary model predictions artifact and frozen evaluator
    primary_model = "NB2_ROLE_R"
    pm_df = preds[preds["model"] == primary_model][["p_model", "p_market", "outcome", "date", "gid"]].copy()
    pm_df.to_csv(OUT_PREDS, index=False)
    fe_summary = {"ran": False}
    try:
        f3p = preds[(preds["model"] == primary_model) & (preds["fold"] == "F3")].copy()
        fe_preds = WORK / "fbq768_f3_eval_preds.csv"
        tmp = pd.DataFrame({
            "outcome": f3p["outcome"].to_numpy(float),
            "date": f3p["date"].astype(str).to_numpy(),
            "p_market": f3p["p_market"].to_numpy(float),
            "p_model": f3p["p_model"].to_numpy(float),
            "fee_type": "taker",
            "group": f3p["gid"].astype(str).to_numpy(),
        })
        tmp.to_csv(fe_preds, index=False)
        out_m = WORK / "fe_metrics.json"
        status = "keep" if verdict_bits["EDGE"] else "discard"
        p = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(fe_preds),
                            "--study-id", "FBQ768", "--variant-id", "F3_NB2_ROLE_R_PRIMARY",
                            "--status", status, "--family", "prob_current_role_zip_zinb",
                            "--col", "p_model=p_model", "--out", str(out_m)],
                           capture_output=True, text=True, timeout=300)
        fe_raw = json.loads(out_m.read_text()) if out_m.exists() else {}
        fe_out = fe_raw.get("metrics", {})
        fe_summary = {
            "ran": p.returncode == 0, "rc": p.returncode,
            "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
            "brier_market": fe_out.get("brier_market"),
            "brier_skill_vs_market": fe_out.get("brier_skill_vs_market"),
            "log_loss": fe_out.get("log_loss"),
        }
        claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market",
                                             "brier_skill_vs_market", "log_loss")}
        claims_p = WORK / "claims.json"
        claims_p.write_text(json.dumps(clean_json(claims)))
        br = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(fe_preds),
                             "--claimed", str(claims_p), "--tol", "0.005"],
                            capture_output=True, text=True, timeout=300)
        first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
        fe_summary["blind_recompute"] = {
            "rc": br.returncode,
            "result": first_line.split()[0] if first_line else "",
        }
        log(f"frozen evaluator rc={p.returncode} blind={fe_summary.get('blind_recompute')}")
    except Exception as e:
        fe_summary["error"] = str(e)
        log(f"frozen evaluator error: {e}")
    # delete intermediate evaluator temp files (keep requested primary preds CSV artifact)
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    preds_retention = {
        "primary_preds_csv": str(OUT_PREDS.name),
        "primary_preds_rows": int(len(pm_df)),
        "primary_model": primary_model,
        "intermediate_variant_dumps_deleted": True,
        "preds_csv_kept_because": "requested output artifact (single primary model OOS predictions only)",
    }

    # summary table compact for report
    def trow(t):
        return {
            "fold": t["fold"], "stat": t["stat"], "model": t["model"],
            "metric": t["metric"], "baseline": t["baseline"], "n": t["n"],
            "model_loss": t["model_loss"], "base_loss": t["base_loss"],
            "delta": t["delta"], "ci_gid": t["ci_gid"], "ci_date": t["ci_date"],
            "p_gid": t["p_gid"], "q_bh": t.get("q_bh"), "q_holm": t.get("q_holm"),
            "beat": bool(t.get("beat")),
        }

    hyp_compact = [trow(x) for x in hyp_tests if x["stat"] != "ALL"]
    hyp_all_compact = [trow(x) for x in hyp_tests if x["stat"] == "ALL"]
    top_hyp = sorted([x for x in hyp_compact if x["baseline"] in ("market_fair", "mid")],
                     key=lambda x: x["delta"])[:30]
    cand_compact = [trow(x) for x in cand_tests if x["stat"] != "ALL"]
    cand_top = sorted([x for x in cand_compact if x["baseline"] in ("market_fair", "mid")],
                      key=lambda x: x["delta"])[:30]
    placebo_compact = [trow(x) for x in placebo_tests if x["stat"] != "ALL"]

    metrics = {
        "study": "FBQ-768",
        "stem": STEM,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_sec": float(time.time() - t_start),
        "verdict": verdict_bits,
        "base_meta": base_meta,
        "box_meta": box_meta,
        "odds_meta": odds_meta,
        "f3_meta": f3_meta,
        "feature_coverage": {
            "hist_box_feature_merge": float(box_cov_hist),
            "hist_odds_market_feature": float(odds_cov),
            "hist_feature_nonnull": {c: float(hist[c].notna().mean()) if c in hist.columns else None
                                     for c in BASE_FEATURES + BENCH_FEATURES + RES_FEATURES + CANDIDATES},
            "f3_feature_nonnull": {c: float(f3[c].notna().mean()) if c in f3.columns else None
                                   for c in BASE_FEATURES + BENCH_FEATURES + RES_FEATURES + CANDIDATES},
            "rxx_all": rxx_all,
            "rxx_by_season_prior": {str(k): v for k, v in rxx_map.items()},
        },
        "fold_sizes": fold_sizes,
        "fit_diagnostics": {
            "n_fits_hyp": len(fit_diags),
            "n_fits_cand": len(cand_fit_diags),
            "non_success_hyp": int(sum(1 for x in fit_diags if not x["success"])),
            "non_success_cand": int(sum(1 for x in cand_fit_diags if not x["success"])),
            "max_fit_time_sec": float(max([x["time_sec"] for x in fit_diags + cand_fit_diags] or [0])),
            "mean_fit_time_sec": float(np.mean([x["time_sec"] for x in fit_diags + cand_fit_diags] or [0])),
        },
        "hypothesis_score_tests": hyp_compact,
        "hypothesis_ALL_cells": hyp_all_compact,
        "candidate_score_tests": cand_compact,
        "placebo_score_tests": placebo_compact,
        "roi": roi_rows,
        "blocks_mechanism": blocks_res,
        "cell_summary": cell_summary,
        "top_hypothesis_market_deltas": top_hyp,
        "top_candidate_market_deltas": cand_top,
        "frozen_evaluator": fe_summary,
        "preds_retention": preds_retention,
        "compliance": {
            "read_only_sqlite_odds_hist": True,
            "shadow_quotes_db_opened": False,
            "translated_main_fair_used": 0,
            "et_slate_dates": True,
            "nov28_29_excluded": True,
            "dnp_excluded": True,
            "exact_ceil_fee": "ceil(7*p*(1-p))/100",
            "maker_roi_claim": False,
            "maker_note": "No maker ROI/EDGE claim; shadow_quotes.db is 0 bytes and shadow_sim.parquet has 10 dates (<15) so maker diagnostic invalid; taker-only.",
            "live_wiring_or_bets": False,
            "git_commit_or_push": False,
        },
        "artifacts": {
            "script": str(Path(__file__).name),
            "report": OUT_MD.name,
            "metrics": OUT_JSON.name,
            "preds": OUT_PREDS.name,
            "master_findings_append": True,
        },
    }
    OUT_JSON.write_text(json.dumps(clean_json(metrics), indent=1, allow_nan=False))

    # ---------- report markdown
    md = []
    A = md.append
    A(f"# FBQ-768: Current-role ZIP, ZINB and NB2 count models")
    A("")
    A(f"**Generated:** {metrics['generated_utc']} | **Verdict:** **{verdict}** "
      f"(EDGE={verdict_bits['EDGE']}, DEPLOYABLE_FIX={verdict_bits['DEPLOYABLE_FIX']})")
    A("")
    A("Research only. Read-only inputs; zero SQLite writes; zero bets/APIs/live wiring; no maker-ROI claim.")
    A("")
    A("## 1. Objective & Hypothesis")
    A("- **FBQ-725 diagnosis H1:** Hierarchical current-season NB2 dispersion state (causal prior same-season games + shrinkage to prior-season player dispersion + stat prior) improves count log-loss over static historical dispersion, primarily on F3 Dec-2026.")
    A("- **FBQ-725 diagnosis H2:** ZIP/ZINB zero probability depending on prior bench-stint patterns predicts low-count assists/3PM better than a constant zero component; blocks checked on a no-price pseudo-line mechanism panel (blocks have no local prop lines).")
    A("- **FBQ-727 diagnosis H1:** Empirical-Bayes shrinkage of market residuals (probability residual y - p_market, shrunk by prior-game reliability and sample size) yields incremental information beyond raw market residuals.")
    A("- **FBQ-727 diagnosis H2:** Shrinkage strength based on role changes (minutes/starter/PBP substitution hook changes from prior games) adapts faster than split-half reliability alone.")
    A("- Strongest counterargument tested: all role/dispersion/zero/residual information is already reflected in the market, and any gain is overfitting. Evidence: market-anchored count models, real-vig/Kalshi baselines, parent ablation comparisons, clustered CIs, BH/Holm, and permuted-feature placebo negative controls.")
    A("")
    A("## 2. Data & Guardrails")
    A(f"- Historical panel: `fs_nba_base.parquet` real-vig consensus_main (`nv_over`==consensus fair max diff <3e-8; `po`==consensus ask); eligible rows={base_meta['hist_rows_eligible']} seasons={base_meta['season_counts']} stats={base_meta['stat_counts']}; translated_main_fair rows used=0 (present {base_meta['translated_main_fair_rows_present']}); Nov28-29 excluded={base_meta['nov28_29_excluded']}; DNP excluded={base_meta['base_dnp_excluded']}; spread>0.05 excluded={base_meta['spread_filter_excluded']}.")
    A(f"- Box / PBP causal features: box played rows={box_meta['box_rows_played']} games={box_meta['box_games']} seasons={box_meta['box_seasons']}; box feature merge hist={box_cov_hist:.3f}; PBP parsed games={box_meta['pbp']['pbp_games_used']} subs={box_meta['pbp']['pbp_substitutions']} player-games={box_meta['pbp']['pbp_player_game_rows']}; PBP by season={box_meta['pbp_by_season']}.")
    A(f"- F3 Dec-2026 panel: `f3_audit.parquet` NBA props rows={f3_meta['f3_eligible_rows']} tickers={f3_meta['f3_eligible_tickers']} ET dates={f3_meta['f3_eligible_et_dates']} games={f3_meta['f3_eligible_games']} sides={f3_meta['f3_eligible_side_counts']}; meta match={f3_meta['f3_quote_snapshot_meta_matched']:.3f}; pid match={f3_meta['f3_pid_match_rate']:.3f}; box feature match={f3_meta['f3_box_feature_match_rate']:.3f}; DNP excluded=0; Nov28-29 excluded={f3_meta['f3_nov28_29_excluded']}; scalar excluded={f3_meta['f3_scalar_results_excluded']}.")
    A(f"- F3 global coverage: quote_time_log files={f3_meta['quote_time_log_files']} pregame rows={f3_meta.get('quote_time_log_global',{}).get('rows_pregame')} unique legs={f3_meta.get('quote_time_log_global',{}).get('unique_legs')} ET dates={f3_meta.get('quote_time_log_global',{}).get('et_dates')}; results.jsonl Dec-2026 rows={f3_meta['results_jsonl_dec2026_rows']} over {f3_meta['results_jsonl_dec2026_settled_dates']} dates; coverage gate={f3_meta['f3_coverage_gate']}.")
    A(f"- Market microstructure: `data/odds_hist.db` opened read-only URI (`?mode=ro`); prop_lines NBA groups={odds_meta['odds_hist_market_groups']}; hist coverage={odds_cov:.3f}; unavailable on Dec-2026 F3 (odds_hist ends 2026-04).")
    A("- Guardrails: ET slate dates (box date_et / F3 game_date_pt); exact ceil taker fee `ceil(7*p*(1-p))/100`; taker-only; zero translated_main_fair usage; no maker claim; no SQLite writes; no live/model/API/secrets/bets.")
    A("")
    A("## 3. Method")
    A("- **Causal role/dispersion state:** for each player-stat and row, strictly prior same-season box games give current-season NB2 moment dispersion `r_hat_cs` and zero rate; hierarchical log dispersion `f_logr_cs = (n_cs*log r_hat_cs + 5*log r_prior_player)/(n_cs+5)` where `r_prior_player` is prior-season pooled player dispersion or stat-level prior. No same-game or future information; lagged box/PBP.")
    A("- **Bench-stint zero features:** prior-5 bench rate, prior same-season zero rate, prior-5 zero rate, minutes drop vs prior-season mean, consecutive bench games, last-game starter flag.")
    A("- **Market residual EB features:** probability residual `y - p_market`; causal prior-all mean residual, prior within-season residual and prior-season residual; EB-shrunk with `w = r_xx * n/(n+10)` (split-half reliability from prior seasons); role-change variant blends current-season and historical residual with role-change weights and effective shrinkage `k_eff = 10*exp(-0.7*role_change)`.")
    A("- **Count models:** market-anchored NB2/ZINB/ZIP fitted by Torch autograd L-BFGS-B; log-mean anchor inverts fair/mid probability through the NB2 CDF; static historical dispersion baseline has fitted constant dispersion initialized at train `r_ref`; H1 adds dispersion linear predictor on `f_logr_cs`; H2 adds zero-logit bench features vs constant zero; ZIP replaces NB2 conditional with Poisson. Ridge penalties zero=20, mean=100, dispersion=20.")
    A("- **Splits:** strict chronological F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24+2024-25 -> test 2025-26), F3 frozen prior-season fit (2023-26) -> Dec-2026 / 2026-27. B=2000 gid/date clustered bootstrap; BH and Holm corrections per formal family.")
    A("- **t2735u feature discovery:** 7 new candidate variables across rotation (box bench/minutes and PBP hook/close-share), shot diet (3PA share), hidden box-score luck (FG% deviation), schedule/fatigue load, and market microstructure (odds_hist book line dispersion); strict WF OOS, PBP candidates on within-2025-26 WF and F3 because PBP starts 2025-26.")
    A("- **Blocks:** no local block prop lines; box-only causal pseudo-line mechanism test (no price, no ROI/EDGE claim).")
    A("")
    A("## 4. Fold Sizes and Fits")
    A("| fold | stat | train seasons | n train | n test | test dates | test games | r_ref | anchor mu train | anchor mu test |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for fs in fold_sizes:
        A(f"| {fs['fold']} | {fs['stat']} | {','.join(fs['train_seasons'])} | {fs['n_train']} | {fs['n_test']} | {fs['test_dates']} | {fs['test_games']} | {fs['r_ref']:.4f} | {fs['anchor_mu_train_mean']:.3f} | {fs['anchor_mu_test_mean']:.3f} |")
    A("")
    A(f"- Fit diagnostics: hyp fits={metrics['fit_diagnostics']['n_fits_hyp']} non-success={metrics['fit_diagnostics']['non_success_hyp']}; cand fits={metrics['fit_diagnostics']['n_fits_cand']} non-success={metrics['fit_diagnostics']['non_success_cand']}; mean fit={metrics['fit_diagnostics']['mean_fit_time_sec']:.2f}s max={metrics['fit_diagnostics']['max_fit_time_sec']:.2f}s.")
    A("")
    A("## 5. Primary OOS Results (B=2000 clustered bootstrap; negative delta = beats baseline)")
    A("| fold | model | stat | metric | baseline | n | model | base | delta | CI_gid | CI_date | q_BH | q_Holm | beat |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    # show top hypothesis test rows plus all F3/F1/F2 main model market/parent comparisons? Show compact table for all hypothesis tests with stat!=ALL but maybe too many; print selected key rows: all NB2_ROLE_R, ZINB_BENCH, ZIP_BENCH, NB2_RES_EB, NB2_RES_ROLE vs market/parent/ablation, and best others
    show_models = ["NB2_ROLE_R", "NB2_ROLE_R_FULL", "ZINB_BENCH", "ZIP_BENCH", "NB2_RES_RAW", "NB2_RES_EB", "NB2_RES_ROLE", "ZINB_CONST", "ZIP_CONST"]
    n_rows = 0
    for t in hyp_compact:
        if t["model"] not in show_models:
            continue
        if t["baseline"] not in ("market_fair", "mid", "ask", "parent_NB2_STATIC",
                                  "ablation_ZINB_CONST", "ablation_ZIP_CONST",
                                  "ablation_NB2_RES_RAW", "ablation_NB2_RES_EB",
                                  "ablation_NB2_ROLE_R"):
            continue
        # keep table manageable: include all F3 + best/F1/F2 key cells for primary models
        A(f"| {t['fold']} | {t['model']} | {t['stat']} | {t['metric']} | {t['baseline']} | {t['n']} | {t['model_loss']:.5f} | {t['base_loss']:.5f} | {t['delta']:+.5f} | [{t['ci_gid'][0]:+.5f},{t['ci_gid'][1]:+.5f}] | [{t['ci_date'][0]:+.5f},{t['ci_date'][1]:+.5f}] | {t['q_bh']:.4f} | {t['q_holm']:.4f} | {t['beat']} |")
        n_rows += 1
        if n_rows >= 160:
            A("| ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |")
            break
    A("")
    A("### Pooled ALL-stat cells (diagnostic, also included in multiplicity)")
    A("| fold | model | metric | baseline | n | model | base | delta | CI_gid | CI_date | q_BH | beat |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for t in hyp_all_compact:
        if t["model"] in ("NB2_ROLE_R", "ZINB_BENCH", "ZIP_BENCH", "NB2_RES_EB", "NB2_RES_ROLE") and t["baseline"] in ("market_fair", "mid", "ask", "parent_NB2_STATIC"):
            A(f"| {t['fold']} | {t['model']} | {t['metric']} | {t['baseline']} | {t['n']} | {t['model_loss']:.5f} | {t['base_loss']:.5f} | {t['delta']:+.5f} | [{t['ci_gid'][0]:+.5f},{t['ci_gid'][1]:+.5f}] | [{t['ci_date'][0]:+.5f},{t['ci_date'][1]:+.5f}] | {t['q_bh']:.4f} | {t['beat']} |")
    A("")
    A("## 6. Hypothesis Verdicts")
    A(f"- Formal hypothesis tests: {len(hyp_tests)}; beat all gate criteria: {verdict_bits['hypothesis_beats_total']}; ROI pass cells: {verdict_bits['roi_pass_total']}; candidate beats: {verdict_bits['candidate_beats_total']}; placebo beats (should be ~0): {verdict_bits['placebo_beats_total']}.")
    A(f"- Deployable cells (F1/F2 market+parent Brier+logloss beat + F3 mid/ask/parent beat): {len(deployable_cells)} {deployable_cells[:8]}.")
    A(f"- EDGE cells (deployable + positive F1/F2/F3 fee-adjusted ROI with both cluster CI lower>0, n>=50, BH q<=0.05): {len(edge_cells)} {edge_cells[:8]}.")
    A("- Hypothesis-level outcomes are reported separately in JSON (`hypothesis_score_tests`, `cell_summary`, `top_hypothesis_market_deltas`).")
    A("")
    A("## 7. Post-Fee Taker ROI (F1/F2 real-vig ask; F3 real Kalshi ask; exact ceil fee; ask 20-85c)")
    A("| model | fold | scope | n trades | hit | avg ask | total stake $ | total P/L $ | ROI | CI_gid | CI_date | q_BH | pass |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for x in roi_rows:
        if x["model"].startswith("CAND_"):
            continue
        if x["scope"] != "ALL":
            continue
        if x.get("n_trades", 0) == 0:
            A(f"| {x['model']} | {x['fold']} | {x['scope']} | 0 | NA | NA | NA | NA | NA | NA | NA | {x.get('q_bh')} | False |")
        else:
            A(f"| {x['model']} | {x['fold']} | {x['scope']} | {x['n_trades']} | {x['hit_rate']:.4f} | {x['avg_ask']:.4f} | {x['total_stake']:.2f} | {x['total_profit']:+.2f} | {x['roi']:+.4f} | [{x['ci_gid'][0]:+.5f},{x['ci_gid'][1]:+.5f}] | [{x['ci_date'][0]:+.5f},{x['ci_date'][1]:+.5f}] | {x.get('q_bh')} | {x.get('pass')} |")
    A("")
    A("## 8. t2735u Feature Discovery Candidates")
    A("| fold | candidate model | stat | metric | baseline | n | delta | CI_gid | CI_date | q_BH | q_Holm | beat |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for t in cand_top:
        A(f"| {t['fold']} | {t['model']} | {t['stat']} | {t['metric']} | {t['baseline']} | {t['n']} | {t['delta']:+.5f} | [{t['ci_gid'][0]:+.5f},{t['ci_gid'][1]:+.5f}] | [{t['ci_date'][0]:+.5f},{t['ci_date'][1]:+.5f}] | {t['q_bh']:.4f} | {t['q_holm']:.4f} | {t['beat']} |")
    A(f"- Candidate sweep: {len(cand_tests)} formal tests; beat all gate criteria={verdict_bits['candidate_beats_total']}. PBP hook/close candidates are F2-within-2025-26 and F3 only (PBP starts 2025-26; F1/F2 fixed folds inconclusive). `cr_mkt_book_disp` is F1/F2 only (odds_hist has no 2026-27 rows; F3 inconclusive).")
    A("")
    A("## 9. Placebo Negative Controls")
    A("| fold | model | stat | metric | baseline | n | delta | CI_gid | q_BH | beat |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for t in placebo_compact[:60]:
        if t["stat"] in ("ast", "tpm") and t["baseline"] in ("market_fair", "mid", "parent_NB2_STATIC"):
            A(f"| {t['fold']} | {t['model']} | {t['stat']} | {t['metric']} | {t['baseline']} | {t['n']} | {t['delta']:+.5f} | [{t['ci_gid'][0]:+.5f},{t['ci_gid'][1]:+.5f}] | {t['q_bh']:.4f} | {t['beat']} |")
    A("")
    A("## 10. Blocks Pseudo-Line Mechanism (no price; mechanism only)")
    if blocks_res and "tests" in blocks_res:
        A(f"- Pseudo-line rule: {blocks_res['pseudo_line_rule']}; test rows={blocks_res['n_rows_test_by_fold']}.")
        A("| fold | model | baseline | metric | n | model | base | delta | CI_gid | CI_date | q_BH | beat |")
        A("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for x in blocks_res["tests"]:
            A(f"| {x['fold']} | {x['model']} | {x['baseline']} | {x['metric']} | {x['n']} | {x['model_loss']:.5f} | {x['base_loss']:.5f} | {x['delta']:+.5f} | [{x['ci_gid'][0]:+.5f},{x['ci_gid'][1]:+.5f}] | [{x['ci_date'][0]:+.5f},{x['ci_date'][1]:+.5f}] | {x['q_bh']:.4f} | {x['beat']} |")
    else:
        A(f"- Blocks mechanism unavailable/error: {blocks_res}")
    A("")
    A("## 11. Guardrail / Verification Notes")
    A(f"- F3 coverage gate=True; F3 rows={f3_meta['f3_eligible_rows']} over {f3_meta['f3_eligible_et_dates']} ET dates; results Dec-2026 rows={f3_meta['results_jsonl_dec2026_rows']}.")
    A("- No translated_main_fair used; all historical baselines/asks are real-vig consensus_main; F3 baselines are real Kalshi mid/asks.")
    A("- No maker-ROI claim: shadow_quotes.db is 0 bytes; shadow_sim.parquet covers 10 dates (<15); maker_fill_simulator not invoked because no maker ROI claim is made.")
    A(f"- frozen_evaluator ran={fe_summary.get('ran')} rc={fe_summary.get('rc')} n={fe_summary.get('n')} brier_model={fe_summary.get('brier_model')} brier_market={fe_summary.get('brier_market')} log_loss={fe_summary.get('log_loss')} blind_recompute={fe_summary.get('blind_recompute')}.")
    A(f"- Artifacts: `{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`, `{OUT_PREDS.name}` (primary model {primary_model}, one row per OOS eval row; intermediate variant dumps deleted); 5-line MASTER_FINDINGS append; no git commit/push.")
    A("")

    # write report (no-overwrite guard: target untracked per precheck)
    OUT_MD.write_text("\n".join(md))

    # ---------- append 5-line verified summary to MASTER_FINDINGS.md
    best_hyp = top_hyp[0] if top_hyp else None
    best_cand = cand_top[0] if cand_top else None
    roi_best = None
    for x in roi_rows:
        if x["model"] == primary_model and x["fold"] == "F3" and x["scope"] == "ALL":
            roi_best = x
    summary = [
        f"<!-- FBQ-768 {STEM} -->",
        f"## FBQ-768 verified summary (2026-12-26)",
        f"1. **Verdict: {verdict}** (EDGE={verdict_bits['EDGE']}, DEPLOYABLE_FIX={verdict_bits['DEPLOYABLE_FIX']}); hypothesis cells passing all gates={len(deployable_cells)}/edge={len(edge_cells)}; candidate beats={verdict_bits['candidate_beats_total']}; F3 coverage gate={f3_meta['f3_coverage_gate']} ({f3_meta['f3_eligible_et_dates']} ET dates, {f3_meta['f3_eligible_rows']} eligible NBA-prop side rows; results Dec-2026 rows={f3_meta['results_jsonl_dec2026_rows']}); translated_main_fair used=0, ET slate joins, Nov28-29 excluded, DNP excluded, exact ceil fees, taker-only (no maker claim).",
        f"2. **Hypothesis OOS:** H1 current-role NB2 dispersion `NB2_ROLE_R` vs parent/market; best market baseline delta={best_hyp['delta'] if best_hyp else None:+.5f} (fold={best_hyp['fold'] if best_hyp else None}, stat={best_hyp['stat'] if best_hyp else None}, model={best_hyp['model'] if best_hyp else None}, CI_gid={best_hyp['ci_gid'] if best_hyp else None}, q_BH={best_hyp['q_bh'] if best_hyp else None})" if best_hyp else "2. **Hypothesis OOS:** no formal tests",
        f"3. **H2 / FBQ-727 / candidates:** ZINB_BENCH/ZIP_BENCH zero-component and NB2_RES_RAW/EB/ROLE residual-shrinkage tested separately; best candidate={best_cand['model'] if best_cand else None} delta={best_cand['delta'] if best_cand else None:+.5f} fold={best_cand['fold'] if best_cand else None} stat={best_cand['stat'] if best_cand else None} q_BH={best_cand['q_bh'] if best_cand else None}; blocks pseudo-line mechanism in JSON; placebo beats={verdict_bits['placebo_beats_total']}.",
        f"4. **ROI/verification:** F3 `{primary_model}` ALL taker ROI={roi_best['roi'] if roi_best and roi_best.get('roi') is not None else None} n={roi_best.get('n_trades') if roi_best else None} CI_gid={roi_best.get('ci_gid') if roi_best else None} CI_date={roi_best.get('ci_date') if roi_best else None}; ROI pass cells={verdict_bits['roi_pass_total']}; frozen_evaluator ran={fe_summary.get('ran')} rc={fe_summary.get('rc')} blind_recompute={fe_summary.get('blind_recompute')}.",
        f"5. **Artifacts:** `research/freebuff_runs/{Path(__file__).name}`, `.json`, `.md`, `_preds.csv`; read-only inputs (SQLite ?mode=ro only), no DB writes, no bets/APIs/secrets/live wiring, no git commit or push; intermediate dumps deleted; 5-line summary appended.",
    ]
    # ensure exactly 5 numbered lines (plus header comment/heading)
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(summary) + "\n")
    log(f"done verdict={verdict} elapsed={time.time()-t_start:.1f}s preds={len(pm_df)} json={OUT_JSON.name}")


if __name__ == "__main__":
    main()
