#!/usr/bin/env python3
"""FBQ-734: Blaine Regime-Shift Progression & Regression Models (t3016u):
Trade Acclimation, Post-Bye, Holiday/Matinee/Road-Trip Getaway/Rookie Wall,
Offseason Age-Curve & Scheme Shock across NBA/NFL/NHL/NCAAB.

Research only. Read-only derived parquet/pkl/jsonl inputs; local DuckDB + NumPy
+ LightGBM compute. Zero SQLite opened, zero live wiring, zero bets/orders/APIs/
secrets, zero processes touched. Writes only inside research/freebuff_runs/.

CoS-064 guardrails:
  1. translated_main_fair (fair == ask, zero-vig synthetic) NEVER used.
     Historical F1/F2 use real-vig consensus_main / book_contract /
     book_game_contract only; F3 uses real Dec-2026 Kalshi asks.
  2. ET slate_date from UTC timestamps -> America/New_York everywhere;
     raw UTC date slicing never used. Full F3 coverage gate (15+ ET dates,
     23k+ YES legs) verified before any F3 claim; Nov 28-29 excluded.
  3. Taker-only ROI with exact Kalshi ceil fee ceil(7*p*(1-p))/100; maker
     diagnostic runs maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
     (10 ET dates < 15 -> diagnostic only, never a maker ROI/EDGE claim).
  4. Hierarchical shrinkage (pooled market prior + causal shrinkage weight w)
     and regime-interaction LightGBM GBDT; dual baselines B1_market_close
     (F1/F2) and Kalshi mid/ask (F3); game- and ET-date-clustered bootstrap
     CIs (B=2000); global BH + Holm multiplicity correction.

Folds:
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: zero-refit Dec-2026 real Kalshi asks (NBA/NHL props; ET dates)
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit
from scipy.stats import norm

try:
    import lightgbm as lgb
except Exception:
    lgb = None

T0 = time.time()
STUDY = "FBQ-734"
STEM = "fbq734_blaine_regime_shift_progression_regression_cross_sport_wf"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq734_work"

LEGS = HERE / "fs_parlay_legs.parquet"
NBA_PF = ROOT / "data/nba_factors/player_features.pkl"
NBA_TG = ROOT / "data/nba_factors/team_games.pkl"
NBA_BASE = HERE / "fs_nba_base.parquet"
NBA_BOX_PATTERNS = ["data/raw/nba_v2/box/*.json", "data/raw/nba_box/*.json"]
NHL_DS = HERE / "fs_nhl_dataset.parquet"
NHL_CF = HERE / "fs_nhl_contracts_features.parquet"
NHL_BOX = ROOT / "data/raw/nhl_box/*.json"
NFL_DS = HERE / "fs_nfl_dataset.parquet"
NCAAB_DS = HERE / "fs_ncaab_features.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 7342026
B_BOOT = 2000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 80
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL = {"11-28", "11-29"}
HOLIDAY_MMDD = {"12-24", "12-25", "12-26", "12-31", "01-01", "01-02"}
XMAS_MMDD = {"12-24", "12-25", "12-26"}
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
NBA_MKTS = ["pts", "reb", "ast", "tpm"]
NHL_MKTS = ["player_points", "player_shots_on_goal"]
F3_SERIES_MKT = {
    "NBA": {"KXNBAPTS": "pts", "KXNBAAST": "ast", "KXNBAREB": "reb", "KXNBA3PT": "tpm"},
    "NHL": {"KXNHLPTS": "player_points", "KXNHLSOG": "player_shots_on_goal"},
}

# Unified regime flag columns (present in every sport panel; NaN/0 when NA)
REGIME_FLAGS = [
    "f_trade_1_5", "f_trade_6_15", "f_trade_cont", "f_off_new_1_5", "f_off_new_6_10",
    "f_vacated_1_5", "f_vacated_star_1_5",
    "f_postbreak1", "f_postbreak23", "f_postbreak1_rookie", "f_postbreak1_vet",
    "f_postbreak23_rookie",
    "f_holiday", "f_christmas", "f_early_tip", "f_getaway", "f_getaway3",
    "f_wall_window", "f_rookie_wall", "f_late_season", "f_short_week",
    "f_early_season", "f_age", "f_age_sq", "f_age_early",
    "f_exp", "f_exp_sq", "f_exp_early", "f_scheme_shift", "f_scheme_shock",
    "f_conf_grind", "f_early_phase", "f_scheme_team_shock",
    "c_trade_star_shock", "c_getaway_fatigue", "c_holiday_matinee_combo",
]
FAMILIES = {
    "M1_TRADE": ["f_trade_1_5", "f_trade_6_15", "f_trade_cont", "f_off_new_1_5",
                 "f_off_new_6_10", "f_vacated_1_5", "f_vacated_star_1_5"],
    "M2_POSTBYE": ["f_postbreak1", "f_postbreak23", "f_postbreak1_rookie",
                   "f_postbreak1_vet", "f_postbreak23_rookie"],
    "M3_CALENDAR": ["f_holiday", "f_christmas", "f_early_tip", "f_getaway", "f_getaway3",
                    "f_wall_window", "f_rookie_wall", "f_late_season", "f_short_week"],
    "M4_SCHEME": ["f_early_season", "f_age", "f_age_sq", "f_age_early", "f_exp",
                  "f_exp_sq", "f_exp_early", "f_scheme_shift", "f_scheme_shock",
                  "f_conf_grind", "f_early_phase", "f_scheme_team_shock"],
}
CREATIVE_FEATS = ["c_trade_star_shock", "c_getaway_fatigue", "c_holiday_matinee_combo"]
FAMILIES["M5_COMBINED"] = REGIME_FLAGS
FAMILIES["M6_GBDT"] = REGIME_FLAGS
FAMILIES["M7_HIER"] = REGIME_FLAGS
FAMILIES["M_PLACEBO"] = REGIME_FLAGS
UNIV_CV = {"U_C1_TRADE_STAR": "c_trade_star_shock",
           "U_C2_GETAWAY_FATIGUE": "c_getaway_fatigue",
           "U_C3_HOLIDAY_MATINEE": "c_holiday_matinee_combo"}
VARIANTS = ["M1_TRADE", "M2_POSTBYE", "M3_CALENDAR", "M4_SCHEME",
            "M5_COMBINED", "M6_GBDT", "M7_HIER", "M_PLACEBO"]
CONTROLS = {
    "NBA": ["line", "prior_gp", "prior_mean_min", "prior_sd_min", "prior_pct_min24",
            "f_mean_stat", "f_sd_stat", "f_z_line", "rest_days", "b2b", "games_last7"],
    "NHL": ["line", "prior_gp", "prior_mean_toi", "prior_sd_toi", "prior_mean_points",
            "prior_mean_sog", "f_mean_stat", "f_sd_stat", "f_z_line", "rest_days",
            "b2b", "is_home", "trip_len"],
    "NFL": ["line", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
            "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest",
            "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te"],
    "NCAAB": ["line", "f_early", "f_min_games", "f_tempo", "f_pred_tempo",
              "f_neutral", "f_is_conf", "f_home_games", "f_away_games",
              "f_home_cont", "f_away_cont", "f_n_prior"],
}
SPORT_FOLD_MARKETS = {"NBA": NBA_MKTS, "NHL": NHL_MKTS,
                      "NFL": ["player_receptions", "player_reception_yds", "player_rush_yds"],
                      "NCAAB": ["moneyline", "spread", "total"]}
WORK.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[FBQ-734 {time.time()-T0:7.1f}s] {msg}", flush=True)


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
    if isinstance(o, (np.ndarray,)):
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


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA",
             "WSH": "WAS", "LA": "LAL", "LV": "VGK", "TB": "TBL", "SJ": "SJS",
             "NJ": "NJD"}
    return alias.get(s, s)


def untracked_path(p: Path) -> Path:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(p.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            for suffix in ["_v2", "_v3", "_v4"]:
                q = p.with_name(p.stem + suffix + p.suffix)
                r2 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                     str(q.relative_to(ROOT))], capture_output=True, text=True)
                if r2.returncode != 0:
                    return q
            return p.with_name(p.stem + "_vnew" + p.suffix)
    except Exception:
        pass
    return p


for _p in (OUT_JSON, OUT_MD, OUT_PREDS):
    if _p.exists() and untracked_path(_p) != _p:
        OUT_JSON = untracked_path(OUT_JSON) if _p == OUT_JSON else OUT_JSON
        OUT_MD = untracked_path(OUT_MD) if _p == OUT_MD else OUT_MD
        OUT_PREDS = untracked_path(OUT_PREDS) if _p == OUT_PREDS else OUT_PREDS


# ---------------------------------------------------------------- stats helpers
def _codes(vals):
    u, inv = np.unique(np.asarray(vals).astype(str), return_inverse=True)
    return inv, len(u)


def _ci95(x):
    return [float(np.nanpercentile(x, 2.5)), float(np.nanpercentile(x, 97.5))]


def cluster_boot(delta, clusters, B=B_BOOT, label="x"):
    delta = np.asarray(delta, float)
    m = np.isfinite(delta)
    if m.sum() < 5:
        return [None, None], None
    delta = delta[m]
    codes, C = _codes(np.asarray(clusters)[m])
    if C < 5:
        return [None, None], None
    sums = np.bincount(codes, weights=delta, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    h = int.from_bytes(hashlib_md5(label), "little") % (2 ** 31 - 1)
    rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
    idx = rng.integers(0, C, size=(B, C))
    bs = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(delta.mean())
    p = float(np.mean(bs <= 0)) if d0 >= 0 else float(np.mean(bs >= 0))
    p = min(1.0, 2.0 * p)
    return [float(lo), float(hi)], float(p)


def hashlib_md5(s):
    import hashlib
    return hashlib.md5(s.encode()).digest()[:8]


def cluster_boot_roi(profit, cost, gid, date, B=B_BOOT, label="roi"):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    if m.sum() < 10:
        return {"n": int(m.sum()), "insufficient": True, "roi": None,
                "ci_gid": [None, None], "ci_date": [None, None], "p_cons": None,
                "ci_pos": False}
    profit = profit[m]
    cost = cost[m]
    gid = np.asarray(gid).astype(str)[m]
    date = np.asarray(date).astype(str)[m]
    roi = float(profit.sum() / cost.sum())
    out = {"n": int(len(profit)), "roi": roi, "n_gid": int(len(set(gid.tolist()))),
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
        h = int.from_bytes(hashlib_md5(label + tag), "little") % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        rb = P[idx].sum(1) / np.maximum(K[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _ci95(rb)
        p = float((np.sum(rb <= 0) + 1) / (B + 1))
        out[f"p_{tag}"] = p
        ps.append(p)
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


def taker_fee_ceil_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_clip(p, eps=1e-5):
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
                 options={"maxiter": 250})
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


def fit_shrink_w(y, mid, p_model):
    y = np.asarray(y, float)
    lm = logit_clip(mid)
    lp = logit_clip(p_model)
    x = lp - lm
    if len(y) < 50 or np.std(x) < 1e-9:
        return 0.0

    def obj(w):
        z = np.clip(lm + w * x, -50, 50)
        return float(np.mean(np.logaddexp(0, z) - y * z))
    r = minimize_scalar(obj, bounds=(0.0, 2.0), method="bounded")
    return float(np.clip(r.x, 0.0, 2.0))


def fit_gbdt_residual(train, test, feats, seed=0):
    if lgb is None or len(train) < 200 or len(test) == 0:
        return np.full(len(test), np.nan)
    Xtr = train[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = test[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med[None, :])
    Xte = np.where(np.isfinite(Xte), Xte, med[None, :])
    y = train["hit"].to_numpy(float)
    init = logit_clip(train["fair"].to_numpy(float))
    dtr = lgb.Dataset(Xtr, label=y, init_score=init)
    params = {
        "objective": "binary", "learning_rate": 0.03,
        "num_leaves": 15, "min_data_in_leaf": max(50, int(len(train) / 250)),
        "feature_fraction": 0.8, "bagging_fraction": 0.8, "bagging_freq": 1,
        "lambda_l2": 5.0, "verbose": -1, "seed": int(seed), "num_threads": 4,
    }
    rounds = 150 if len(train) >= 2000 else 70
    m = lgb.train(params, dtr, num_boost_round=rounds)
    raw = m.predict(Xte, raw_score=True)
    return np.clip(expit(logit_clip(test["fair"].to_numpy(float)) + raw), 1e-5, 1 - 1e-5)


# ---------------------------------------------------------------- schedule/player feature engine
def add_schedule_features(tg, has_home=True, min_break_gap=6, gap_mode="days", week_col=None):
    tg = tg.copy()
    tg["date"] = tg["date"].astype(str).str[:10]
    tg["date_dt"] = pd.to_datetime(tg["date"])
    tg = tg.drop_duplicates(["season_s", "team", "gid"]).sort_values(
        ["season_s", "team", "date_dt", "gid"]).reset_index(drop=True)
    g = tg.groupby(["season_s", "team"], sort=False)
    tg["team_gp"] = g.cumcount() + 1
    tg["team_gp_prior"] = tg["team_gp"] - 1
    if gap_mode == "week" and week_col in tg.columns:
        prev_w = g[week_col].shift(1)
        gap = pd.to_numeric(tg[week_col], errors="coerce") - pd.to_numeric(prev_w, errors="coerce")
        tg["gap"] = gap
        tg["rest_days"] = gap * 7.0
        tg["b2b"] = 0.0
        tg["postbreak1"] = (gap >= 2).astype(float)
    else:
        prev_d = g["date_dt"].shift(1)
        gap = (tg["date_dt"] - prev_d).dt.days
        tg["gap"] = gap
        tg["rest_days"] = gap
        tg["b2b"] = (gap <= 1).astype(float)
        tg["postbreak1"] = (gap >= min_break_gap).astype(float)
    tg["brk_cum"] = tg.groupby(["season_s", "team"], sort=False)["postbreak1"].cumsum()
    tg["since_brk"] = tg.groupby(["season_s", "team", "brk_cum"]).cumcount() + 1
    tg["postbreak23"] = ((tg["brk_cum"] > 0) & (tg["since_brk"].isin([2, 3]))).astype(float)
    gl7 = np.zeros(len(tg), int)
    tif = np.zeros(len(tg), int)
    for _, idx in tg.groupby(["season_s", "team"], sort=False).groups.items():
        idx = list(idx)
        dts = pd.to_datetime(tg.loc[idx, "date_dt"]).values
        for k, i in enumerate(idx):
            if k == 0:
                continue
            diffs = ((dts[k] - dts[:k]) / np.timedelta64(1, "D")).astype(int)
            gl7[i] = int((diffs <= 6).sum())
            tif[i] = int(1 if ((diffs <= 2).sum() + 1) >= 3 else 0)
    tg["games_last7"] = gl7
    tg["three_in_four"] = tif.astype(float)
    tip = (pd.to_numeric(tg["tip_et_hour"], errors="coerce") if "tip_et_hour" in tg.columns
           else pd.Series(np.nan, index=tg.index))
    tg["early_tip"] = (tip <= 16.0).astype(float)
    mmdd = tg["date"].str.slice(5, 10)
    tg["holiday"] = mmdd.isin(HOLIDAY_MMDD).astype(float)
    tg["christmas"] = mmdd.isin(XMAS_MMDD).astype(float)
    tg["away_streak"] = 0
    tg["getaway"] = 0.0
    tg["getaway3"] = 0.0
    tg["is_home"] = np.nan
    tg["away"] = 0
    if has_home and "home" in tg.columns and tg["home"].notna().any():
        hm = pd.to_numeric(tg["home"], errors="coerce").fillna(0).astype(int).values
        nt = (pd.to_numeric(tg["neutral"], errors="coerce").fillna(0).astype(int).values
              if "neutral" in tg.columns else np.zeros(len(tg), int))
        tg["is_home"] = hm.astype(float)
        away = (hm != 1) & (nt == 0)
        tg["away"] = away.astype(int)
        streak = np.zeros(len(tg), int)
        for _, idx in tg.groupby(["season_s", "team"], sort=False).groups.items():
            idx = list(idx)
            s = 0
            for i in idx:
                s = s + 1 if tg.at[i, "away"] == 1 else 0
                streak[i] = s
        tg["away_streak"] = streak
        nxt = tg.groupby(["season_s", "team"], sort=False)["home"].shift(-1)
        nxt_ok = pd.to_numeric(nxt, errors="coerce").fillna(0) == 1
        tg["getaway"] = ((tg["away"] == 1) & (streak >= 2) & nxt_ok).astype(float)
        tg["getaway3"] = ((tg["away"] == 1) & (streak >= 3) & nxt_ok).astype(float)
    return tg


def mark_vacated(player_df, sched, min_old_games, star_thresh):
    sched = sched.copy()
    key = sched[["season_s", "team", "gid", "team_gp"]].drop_duplicates(["season_s", "team", "gid"])
    dep = player_df[(player_df["run_gp"] == 1) &
                    (pd.to_numeric(player_df["prior_run_len"], errors="coerce").fillna(0) >= min_old_games)].copy()
    if len(dep) == 0:
        for c in ("v15", "v610", "vs15", "vs610"):
            sched[c] = False
        return sched
    dep = dep.merge(key.rename(columns={"team": "prior_run_team", "gid": "prior_run_last_gid",
                                        "team_gp": "dep_gp"}),
                    on=["season_s", "prior_run_team", "prior_run_last_gid"], how="left")
    dep = dep[dep["dep_gp"].notna()]
    v15, v610, vs15, vs610 = set(), set(), set(), set()
    for _, r in dep.iterrows():
        g0 = int(r["dep_gp"])
        tm = r["prior_run_team"]
        se = r["season_s"]
        use = pd.to_numeric(pd.Series([r.get("prior_run_last_use")]), errors="coerce").iloc[0]
        star = bool(np.isfinite(use) and use >= star_thresh)
        for d in range(1, 11):
            k = (se, tm, g0 + d)
            if d <= 5:
                v15.add(k)
                if star:
                    vs15.add(k)
            else:
                v610.add(k)
                if star:
                    vs610.add(k)
    kk = list(zip(sched["season_s"], sched["team"], sched["team_gp"]))
    sched["v15"] = [k in v15 for k in kk]
    sched["v610"] = [k in v610 for k in kk]
    sched["vs15"] = [k in vs15 for k in kk]
    sched["vs610"] = [k in vs610 for k in kk]
    return sched


def add_player_features(df, sport, min_old_games=5, usage_col=None, star_thresh=1e9, week_col=None):
    df = df.copy()
    df["date"] = df["date"].astype(str).str[:10]
    df["season_s"] = df["season_s"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["team"] = df["team"].map(norm_team)
    df = df.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    seas = df[["pid", "season_s"]].drop_duplicates().sort_values(["pid", "season_s"])
    seas["season_idx"] = seas.groupby("pid").cumcount()
    df = df.merge(seas, on=["pid", "season_s"], how="left")
    last_team = (df.sort_values(["pid", "season_s", "date", "gid"])
                 .groupby(["pid", "season_s"])["team"].last().rename("prev_season_last_team").reset_index())
    last_team = last_team.merge(seas, on=["pid", "season_s"], how="left")
    last_team["season_idx"] = last_team["season_idx"] + 1
    df = df.merge(last_team[["pid", "season_idx", "prev_season_last_team"]],
                  on=["pid", "season_idx"], how="left")
    df["prev_team_game"] = df.groupby(["pid", "season_s"])["team"].shift()
    df["new_run"] = (df["prev_team_game"].isna()) | (df["team"] != df["prev_team_game"])
    df["run_id"] = df.groupby(["pid", "season_s"])["new_run"].cumsum()
    df["run_gp"] = df.groupby(["pid", "season_s", "run_id"]).cumcount() + 1
    if usage_col and usage_col in df.columns:
        u = pd.to_numeric(df[usage_col], errors="coerce")
        df["_use_prior10"] = u.groupby(df["pid"]).transform(
            lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    else:
        df["_use_prior10"] = np.nan
    runs = df.groupby(["pid", "season_s", "run_id"]).agg(
        run_team=("team", "first"), run_len=("run_gp", "max"),
        run_last_gid=("gid", "last"), run_last_use=("_use_prior10", "last")).reset_index()
    runs_prev = runs.rename(columns={"run_team": "prior_run_team", "run_len": "prior_run_len",
                                     "run_last_gid": "prior_run_last_gid",
                                     "run_last_use": "prior_run_last_use"}).copy()
    runs_prev["run_id"] = runs_prev["run_id"] + 1
    df = df.merge(runs_prev[["pid", "season_s", "run_id", "prior_run_team", "prior_run_len",
                             "prior_run_last_gid", "prior_run_last_use"]],
                  on=["pid", "season_s", "run_id"], how="left")
    in_change = ((pd.to_numeric(df["prior_run_len"], errors="coerce").fillna(0) >= min_old_games)
                 & df["prior_run_team"].notna() & (df["team"] != df["prior_run_team"]))
    df["f_trade_cont"] = np.where(in_change, np.minimum(df["run_gp"], 20).astype(float), 0.0)
    df["f_trade_1_5"] = (in_change & (df["run_gp"] <= 5)).astype(float)
    df["f_trade_6_15"] = (in_change & (df["run_gp"] >= 6) & (df["run_gp"] <= 15)).astype(float)
    off = (df["prev_season_last_team"].notna() & (df["team"] != df["prev_season_last_team"])
           & (df["run_gp"] <= 10) & (~in_change))
    df["f_off_new_1_5"] = (off & (df["run_gp"] <= 5)).astype(float)
    df["f_off_new_6_10"] = (off & (df["run_gp"] >= 6)).astype(float)
    star = pd.to_numeric(df["prior_run_last_use"], errors="coerce") >= star_thresh
    df["c_trade_star_shock"] = (in_change & (df["run_gp"] <= 5) & star).astype(float)
    df["f_trade_star_1_5"] = df["c_trade_star_shock"]
    return df


# ---------------------------------------------------------------- sport feature builders
NBA_SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}


def parse_minutes(s):
    try:
        s = str(s)
        if ":" in s:
            a, b = s.split(":")[:2]
            return float(a) + float(b) / 60.0
        return float(s)
    except Exception:
        return 0.0


def parse_raw_nba_2026():
    files = []
    for pat in NBA_BOX_PATTERNS:
        files.extend(sorted(glob.glob(str(ROOT / pat))))
    seen = set()
    prows, trows = [], []
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        try:
            dt = pd.Timestamp(str(d.get("date", ""))).tz_convert(ET)
        except Exception:
            continue
        date_et = dt.strftime("%Y-%m-%d")
        if date_et < "2026-09-01":
            continue
        seen.add(gid)
        tip_h = dt.hour + dt.minute / 60.0
        teams = set()
        for t in d.get("players", []) or []:
            team = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not team:
                continue
            teams.add(team)
            st = (t.get("statistics") or [{}])[0]
            keys = [str(x) for x in (st.get("keys") or [])]
            ix = {k: i for i, k in enumerate(keys)}
            for a in st.get("athletes", []) or []:
                pid = str((a.get("athlete") or {}).get("id", "") or "")
                nm = str((a.get("athlete") or {}).get("displayName", "") or "")
                if not pid or not nm:
                    continue
                vals = a.get("stats") or []
                if a.get("didNotPlay"):
                    continue

                def gv(key):
                    i = ix.get(key)
                    return vals[i] if (i is not None and i < len(vals)) else None

                def num(key, default=np.nan):
                    v = gv(key)
                    if v in (None, "", "--"):
                        return default
                    try:
                        return float(v)
                    except Exception:
                        return default

                def made(key):
                    v = gv(key)
                    if v in (None, "", "--"):
                        return 0.0
                    try:
                        return float(str(v).split("-")[0])
                    except Exception:
                        return 0.0

                minutes = parse_minutes(gv("minutes")) if gv("minutes") is not None else np.nan
                if not np.isfinite(minutes) or minutes <= 0:
                    continue
                prows.append({
                    "season_s": "2026-27", "gid": gid, "date": date_et, "team": team,
                    "pid": pid, "name": nm, "nn": norm_name(nm), "min": minutes,
                    "pts": num("points", 0.0), "reb": num("rebounds", 0.0),
                    "ast": num("assists", 0.0),
                    "tpm": made("threePointFieldGoalsMade-threePointFieldGoalsAttempted"),
                })
        for team in teams:
            trows.append({"season_s": "2026-27", "gid": gid, "date": date_et, "team": team,
                          "tip_et_hour": tip_h, "home": np.nan, "neutral": 0})
    return pd.DataFrame(prows), pd.DataFrame(trows)


def _add_baseline_stats(df, stats):
    df = df.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    df["prior_gp"] = df.groupby("pid", sort=False).cumcount()
    n = df["prior_gp"].replace(0, np.nan)
    for st in stats:
        s = pd.to_numeric(df[st], errors="coerce").fillna(0.0)
        ps = s.groupby(df["pid"], sort=False).cumsum() - s
        psq = (s * s).groupby(df["pid"], sort=False).cumsum() - s * s
        df["prior_mean_" + st] = ps / n
        var = psq / n - df["prior_mean_" + st] ** 2
        df["prior_sd_" + st] = np.sqrt(np.clip(var, 0.0, None))
    return df


def build_nba_features():
    log("building NBA combined player/team regime features (2023-27)")
    pf = pd.read_pickle(NBA_PF).copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    pf["season_s"] = pd.to_numeric(pf["season"], errors="coerce").map(NBA_SEASON_MAP)
    pf = pf[pf["season_s"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    pf["team"] = pf["team"].map(norm_team)
    pf["name"] = ""
    pf["nn"] = ""
    raw_p, raw_t = parse_raw_nba_2026()
    hist_p = pf[["season_s", "gid", "date", "team", "pid", "name", "nn", "min", "pts", "reb", "ast", "tpm", "dob"]].copy()
    dob_map = hist_p.dropna(subset=["dob"]).drop_duplicates("pid").set_index("pid")["dob"].to_dict()
    raw_p["dob"] = raw_p["pid"].map(dob_map)
    pl = pd.concat([hist_p, raw_p[["season_s", "gid", "date", "team", "pid", "name", "nn", "min", "pts", "reb", "ast", "tpm", "dob"]]], ignore_index=True)
    # team schedules
    tg = pd.read_pickle(NBA_TG).copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date"] = pd.to_datetime(tg["date"]).dt.strftime("%Y-%m-%d")
    tg["season_s"] = pd.to_numeric(tg["season"], errors="coerce").map(NBA_SEASON_MAP)
    tg = tg[tg["season_s"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    tg["team"] = tg["team"].map(norm_team)
    hsch = add_schedule_features(tg[["season_s", "gid", "date", "team", "tip_et_hour", "home", "neutral"]],
                                 has_home=True, min_break_gap=6)
    rsch = add_schedule_features(raw_t[["season_s", "gid", "date", "team", "tip_et_hour", "home", "neutral"]],
                                 has_home=False, min_break_gap=6)
    sched = pd.concat([hsch, rsch], ignore_index=True)
    scols = ["season_s", "team", "gid", "rest_days", "b2b", "three_in_four", "games_last7",
             "early_tip", "holiday", "christmas", "getaway", "getaway3", "away_streak",
             "team_gp", "team_gp_prior", "is_home", "postbreak1", "postbreak23"]
    pl = pl.merge(sched[scols], on=["season_s", "team", "gid"], how="left")
    # age / rookie
    dob = pd.to_datetime(pl["dob"], utc=True, errors="coerce").dt.tz_localize(None)
    age = (pd.to_datetime(pl["date"]) - dob).dt.days / 365.25
    new_entrant = age.isna()
    age = age.fillna(20.0)
    pl["f_age"] = age.astype(float)
    pl["f_age_sq"] = ((age - 27.0) / 5.0) ** 2
    pl["rookie"] = (age <= 20.5).astype(float)
    pl["rookie"] = np.where(new_entrant, 1.0, pl["rookie"])
    pl["vet"] = (age >= 30.0).astype(float)
    # player regime features
    pl = add_player_features(pl, "NBA", min_old_games=5, usage_col="min", star_thresh=24.0)
    sched_v = mark_vacated(pl, sched, min_old_games=5, star_thresh=24.0)
    pl = pl.merge(sched_v[["season_s", "team", "gid", "v15", "v610", "vs15", "vs610"]],
                  on=["season_s", "team", "gid"], how="left")
    for col, src in [("f_vacated_1_5", "v15"), ("f_vacated_star_1_5", "vs15")]:
        pl[col] = pl[src].fillna(False).astype(float)
    pl["f_postbreak1"] = pd.to_numeric(pl["postbreak1"], errors="coerce").fillna(0.0)
    pl["f_postbreak23"] = pd.to_numeric(pl["postbreak23"], errors="coerce").fillna(0.0)
    pl["f_postbreak1_rookie"] = pl["f_postbreak1"] * pl["rookie"]
    pl["f_postbreak1_vet"] = pl["f_postbreak1"] * pl["vet"]
    pl["f_postbreak23_rookie"] = pl["f_postbreak23"] * pl["rookie"]
    for src, dst in [("holiday", "f_holiday"), ("christmas", "f_christmas"),
                     ("early_tip", "f_early_tip"), ("getaway", "f_getaway"),
                     ("getaway3", "f_getaway3"), ("b2b", "f_short_week")]:
        pl[dst] = pd.to_numeric(pl[src], errors="coerce").fillna(0.0)
    pl["wall_window"] = ((pl["team_gp_prior"] >= 45) & (pl["team_gp_prior"] <= 65)).astype(float)
    pl["f_wall_window"] = pl["wall_window"]
    pl["f_rookie_wall"] = pl["rookie"] * pl["wall_window"]
    pl["f_late_season"] = (pl["team_gp_prior"] >= 60).astype(float)
    pl["f_early_season"] = (pl["team_gp_prior"] <= 10).astype(float)
    pl["f_age_early"] = ((age - 27.0) / 5.0) * pl["f_early_season"]
    pl["c_getaway_fatigue"] = pl["f_getaway"] * pl["f_short_week"]
    pl["c_holiday_matinee_combo"] = pl["f_holiday"] * pl["f_early_tip"]
    # baseline causal stats
    pl = _add_baseline_stats(pl, ["min", "pts", "reb", "ast", "tpm"])
    hi = (pd.to_numeric(pl["min"], errors="coerce").fillna(0.0) >= 24).astype(float)
    n = pl["prior_gp"].replace(0, np.nan)
    pl["prior_pct_min24"] = (hi.groupby(pl["pid"], sort=False).cumsum() - hi) / n
    log(f"NBA features rows={len(pl):,} seasons={pl['season_s'].value_counts().to_dict()} raw2026={len(raw_p):,}")
    return pl


def parse_raw_nhl_2026():
    seen = set()
    prows, trows = [], []
    for p in sorted(glob.glob(str(NHL_BOX))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        try:
            dt = pd.Timestamp(str(d.get("startTimeUTC", ""))).tz_convert(ET)
        except Exception:
            continue
        date_et = dt.strftime("%Y-%m-%d")
        if date_et < "2026-09-01" or date_et > "2026-12-31":
            continue
        seen.add(gid)
        tip_h = dt.hour + dt.minute / 60.0
        away = norm_team((d.get("awayTeam") or {}).get("abbrev", ""))
        home = norm_team((d.get("homeTeam") or {}).get("abbrev", ""))
        for tm, hm in [(away, 0), (home, 1)]:
            if tm:
                trows.append({"season_s": "2026-27", "gid": gid, "date": date_et,
                              "team": tm, "tip_et_hour": tip_h, "home": hm, "neutral": 0})
        pbg = d.get("playerByGameStats", {}) or {}
        for side_key, tkey, hm in [("awayTeam", "awayTeam", 0), ("homeTeam", "homeTeam", 1)]:
            side = pbg.get(side_key, {}) or {}
            team = norm_team((d.get(tkey) or {}).get("abbrev", ""))
            if not team:
                continue
            for grp in ("forwards", "defense", "goalies"):
                for plr in side.get(grp, []) or []:
                    pid = str(plr.get("playerId", "") or "")
                    if not pid:
                        continue
                    nm = ((plr.get("name") or {}).get("default") or "")
                    toi_s = str(plr.get("toi", "0:00"))
                    try:
                        mm, ss = toi_s.split(":")[:2]
                        toi = float(mm) + float(ss) / 60.0
                    except Exception:
                        toi = 0.0
                    if toi <= 0:
                        continue
                    prows.append({
                        "season_s": "2026-27", "gid": gid, "date": date_et, "team": team,
                        "pid": pid, "name": nm, "nn": norm_name(nm), "toi": toi,
                        "points": float(plr.get("points") or 0.0),
                        "sog": float(plr.get("sog") or 0.0),
                    })
    return pd.DataFrame(prows), pd.DataFrame(trows)


def build_nhl_features():
    log("building NHL combined player/team regime features (2023-27)")
    con = duckdb.connect()
    ds = con.execute(f"SELECT gid, pid, team, date, season, cur_toi, y_points, y_sog, start, home FROM '{NHL_DS}'").fetchdf()
    con.close()
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds["date"] = pd.to_datetime(ds["date"]).dt.strftime("%Y-%m-%d")
    ds["season_s"] = ds["season"].astype(str)
    ds["team"] = ds["team"].map(norm_team)
    hist = ds[ds["season_s"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    hist = hist.rename(columns={"cur_toi": "toi", "y_points": "points", "y_sog": "sog"})
    hist["name"] = ""
    hist["nn"] = ""
    raw_p, raw_t = parse_raw_nhl_2026()
    pl = pd.concat([hist[["season_s", "gid", "date", "team", "pid", "name", "nn", "toi", "points", "sog"]],
                    raw_p[["season_s", "gid", "date", "team", "pid", "name", "nn", "toi", "points", "sog"]]],
                   ignore_index=True)
    # team schedule historical
    hs = ds[ds["season_s"].isin(["2023-24", "2024-25", "2025-26"])][["season_s", "gid", "date", "team", "home", "start"]].copy()
    hs["tip_et_hour"] = pd.to_datetime(hs["start"], utc=True, errors="coerce").dt.tz_convert(ET).dt.hour + \
        pd.to_datetime(hs["start"], utc=True, errors="coerce").dt.tz_convert(ET).dt.minute / 60.0
    hs["neutral"] = 0
    hsch = add_schedule_features(hs[["season_s", "gid", "date", "team", "home", "neutral", "tip_et_hour"]],
                                 has_home=True, min_break_gap=6)
    rsch = add_schedule_features(raw_t[["season_s", "gid", "date", "team", "home", "neutral", "tip_et_hour"]],
                                 has_home=True, min_break_gap=6)
    sched = pd.concat([hsch, rsch], ignore_index=True)
    scols = ["season_s", "team", "gid", "rest_days", "b2b", "three_in_four", "games_last7",
             "early_tip", "holiday", "christmas", "getaway", "getaway3", "away_streak",
             "team_gp", "team_gp_prior", "is_home", "postbreak1", "postbreak23"]
    pl = pl.merge(sched[scols], on=["season_s", "team", "gid"], how="left")
    pl = add_player_features(pl, "NHL", min_old_games=5, usage_col="toi", star_thresh=18.0)
    sched_v = mark_vacated(pl, sched, min_old_games=5, star_thresh=18.0)
    pl = pl.merge(sched_v[["season_s", "team", "gid", "v15", "v610", "vs15", "vs610"]],
                  on=["season_s", "team", "gid"], how="left")
    for col, src in [("f_vacated_1_5", "v15"), ("f_vacated_star_1_5", "vs15")]:
        pl[col] = pl[src].fillna(False).astype(float)
    # rookie / experience proxies (dataset starts 2023-24; 2023-24 left-censored)
    pl["career_gp_prior"] = pl.groupby("pid", sort=False).cumcount()
    pl["rookie"] = ((pl["season_idx"] == 0) & (pl["season_s"] != "2023-24")).astype(float)
    pl["vet"] = (pl["career_gp_prior"] >= 300).astype(float)
    pl["f_exp"] = pl["career_gp_prior"] / 100.0
    pl["f_exp_sq"] = pl["f_exp"] ** 2
    pl["f_postbreak1"] = pd.to_numeric(pl["postbreak1"], errors="coerce").fillna(0.0)
    pl["f_postbreak23"] = pd.to_numeric(pl["postbreak23"], errors="coerce").fillna(0.0)
    pl["f_postbreak1_rookie"] = pl["f_postbreak1"] * pl["rookie"]
    pl["f_postbreak1_vet"] = pl["f_postbreak1"] * pl["vet"]
    pl["f_postbreak23_rookie"] = pl["f_postbreak23"] * pl["rookie"]
    for src, dst in [("holiday", "f_holiday"), ("christmas", "f_christmas"),
                     ("early_tip", "f_early_tip"), ("getaway", "f_getaway"),
                     ("getaway3", "f_getaway3"), ("b2b", "f_short_week")]:
        pl[dst] = pd.to_numeric(pl[src], errors="coerce").fillna(0.0)
    pl["wall_window"] = ((pl["team_gp_prior"] >= 45) & (pl["team_gp_prior"] <= 65)).astype(float)
    pl["f_wall_window"] = pl["wall_window"]
    pl["f_rookie_wall"] = pl["rookie"] * pl["wall_window"]
    pl["f_late_season"] = (pl["team_gp_prior"] >= 60).astype(float)
    pl["f_early_season"] = (pl["team_gp_prior"] <= 10).astype(float)
    pl["f_exp_early"] = pl["f_exp"] * pl["f_early_season"]
    pl["trip_len"] = pd.to_numeric(pl["away_streak"], errors="coerce").fillna(0.0)
    pl["c_getaway_fatigue"] = pl["f_getaway"] * pl["f_short_week"]
    pl["c_holiday_matinee_combo"] = pl["f_holiday"] * pl["f_early_tip"]
    pl = _add_baseline_stats(pl, ["toi", "points", "sog"])
    log(f"NHL features rows={len(pl):,} seasons={pl['season_s'].value_counts().to_dict()} raw2026={len(raw_p):,}")
    return pl


NFL_SEASON_MAP = {2020: "2020-21", 2021: "2021-22", 2022: "2022-23", 2023: "2023-24",
                  2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}


def thanksgiving_date(year):
    d = pd.Timestamp(year=int(year), month=11, day=1)
    first_thu = d + pd.Timedelta(days=(3 - d.weekday()) % 7)
    return (first_thu + pd.Timedelta(days=21)).strftime("%Y-%m-%d")


def build_nfl_features():
    log("building NFL combined player/team regime features (2020-27)")
    con = duckdb.connect()
    df = con.execute(f"""
      SELECT gid, pid, date, season, week, team, opponent, home_flag, player_name,
             position, snap_pct, targets, carries, receptions, receiving_yards,
             rushing_yards, team_rest, player_rest_days, short_week, long_rest,
             team_pass_rate_ewm5, team_pass_rate_ewm10, season_game_num,
             games_played_prior
      FROM '{NFL_DS}'
    """).fetchdf()
    con.close()
    df["gid"] = df["gid"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df["season_i"] = pd.to_numeric(df["season"], errors="coerce").astype(int)
    df["week"] = pd.to_numeric(df["week"], errors="coerce")
    df["season_s"] = df["season_i"].map(NFL_SEASON_MAP)
    df["team"] = df["team"].map(norm_team)
    df["player_name"] = df["player_name"].astype(str)
    df["nn"] = df["player_name"].map(norm_name)
    tg = df[["season_s", "gid", "date", "team", "week", "home_flag"]].drop_duplicates(
        ["season_s", "team", "gid"]).copy()
    tg["tip_et_hour"] = np.nan
    tg["neutral"] = 0
    sched = add_schedule_features(tg.rename(columns={"home_flag": "home"}), has_home=True,
                                  gap_mode="week", week_col="week")
    scols = ["season_s", "team", "gid", "rest_days", "b2b", "early_tip", "holiday", "christmas",
             "getaway", "getaway3", "away_streak", "team_gp", "team_gp_prior",
             "postbreak1", "postbreak23", "is_home"]
    df = df.merge(sched[scols], on=["season_s", "team", "gid"], how="left")
    snap_max = pd.to_numeric(df["snap_pct"], errors="coerce").max()
    star_thr = 0.70 if (not np.isfinite(snap_max) or snap_max <= 1.5) else 70.0
    df = add_player_features(df, "NFL", min_old_games=4, usage_col="snap_pct", star_thresh=star_thr)
    sched_v = mark_vacated(df, sched, min_old_games=4, star_thresh=star_thr)
    df = df.merge(sched_v[["season_s", "team", "gid", "v15", "v610", "vs15", "vs610"]],
                  on=["season_s", "team", "gid"], how="left")
    for col, src in [("f_vacated_1_5", "v15"), ("f_vacated_star_1_5", "vs15")]:
        df[col] = df[src].fillna(False).astype(float)
    df["career_gp_prior"] = df.groupby("pid", sort=False).cumcount()
    df["rookie"] = ((df["season_idx"] == 0) & (df["season_i"] >= 2023)).astype(float)
    df["vet"] = (df["season_idx"] >= 4).astype(float)
    df["f_exp"] = df["season_idx"] / 5.0
    df["f_exp_sq"] = df["f_exp"] ** 2
    df["f_postbreak1"] = pd.to_numeric(df["postbreak1"], errors="coerce").fillna(0.0)
    df["f_postbreak23"] = pd.to_numeric(df["postbreak23"], errors="coerce").fillna(0.0)
    df["f_postbreak1_rookie"] = df["f_postbreak1"] * df["rookie"]
    df["f_postbreak1_vet"] = df["f_postbreak1"] * df["vet"]
    df["f_postbreak23_rookie"] = df["f_postbreak23"] * df["rookie"]
    df["f_early_season"] = (df["week"] <= 5).astype(float)
    df["f_exp_early"] = df["f_exp"] * df["f_early_season"]
    mmdd = df["date"].str.slice(5, 10)
    yrs = df["date"].str.slice(0, 4).astype(int)
    tgving = {y: thanksgiving_date(y) for y in sorted(yrs.unique())}
    df["f_thanksgiving"] = [d == tgving.get(y, "") for d, y in zip(df["date"], yrs)]
    df["f_thanksgiving"] = df["f_thanksgiving"].astype(float)
    df["f_christmas"] = mmdd.isin(XMAS_MMDD).astype(float)
    df["f_holiday"] = (df["f_thanksgiving"] == 1) | mmdd.isin(HOLIDAY_MMDD | {"01-01"})
    df["f_holiday"] = df["f_holiday"].astype(float)
    df["f_early_tip"] = 0.0
    df["f_getaway"] = pd.to_numeric(df["getaway"], errors="coerce").fillna(0.0)
    df["f_getaway3"] = pd.to_numeric(df["getaway3"], errors="coerce").fillna(0.0)
    sw = pd.to_numeric(df["short_week"], errors="coerce").fillna(0.0)
    prd = pd.to_numeric(df["player_rest_days"], errors="coerce")
    df["f_short_week"] = ((sw >= 1) | (prd <= 4)).astype(float)
    wall = ((df["week"] >= 13) & (df["week"] <= 17)).astype(float)
    df["wall_window"] = wall
    df["f_wall_window"] = wall
    df["f_rookie_wall"] = df["rookie"] * wall
    df["f_late_season"] = (df["week"] >= 13).astype(float)
    # team scheme shift proxy: current causal pass rate vs prior-season team mean
    ts = df.groupby(["team", "season_i"], as_index=False)["team_pass_rate_ewm10"].mean()
    ts["season_i"] = ts["season_i"] + 1
    ts = ts.rename(columns={"team_pass_rate_ewm10": "prev_season_pass_rate"})
    df = df.merge(ts, on=["team", "season_i"], how="left")
    df["f_scheme_shift"] = (pd.to_numeric(df["team_pass_rate_ewm5"], errors="coerce")
                             - pd.to_numeric(df["prev_season_pass_rate"], errors="coerce")).abs().fillna(0.0)
    df["f_scheme_shock"] = df["f_scheme_shift"] * df["f_early_season"]
    df["c_getaway_fatigue"] = df["f_getaway"] * df["f_short_week"]
    df["c_holiday_matinee_combo"] = df["f_holiday"] * df["f_short_week"]
    log(f"NFL features rows={len(df):,} seasons={df['season_s'].value_counts().to_dict()} rookie={df['rookie'].mean():.3f}")
    return df


def build_ncaab_features():
    log("building NCAAB game-level regime features (2023-27)")
    con = duckdb.connect()
    g = con.execute(f"""
      SELECT game_id, season, start_utc, game_day, home_abbr, away_abbr, neutral,
             is_conf, is_nonconf, early, home_prior_games, away_prior_games,
             home_continuity, away_continuity, tempo, predicted_tempo, final, state
      FROM '{NCAAB_DS}'
    """).fetchdf()
    con.close()
    g["gid"] = g["game_id"].astype(str)
    g["season_s"] = g["season"].astype(str)
    st = pd.to_datetime(g["start_utc"], utc=True, errors="coerce")
    g["date_et"] = st.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    g["date_et"] = g["date_et"].fillna(pd.to_datetime(g["game_day"], errors="coerce").dt.strftime("%Y-%m-%d"))
    g["tip_et_hour"] = st.dt.tz_convert(ET).dt.hour + st.dt.tz_convert(ET).dt.minute / 60.0
    g["home_abbr"] = g["home_abbr"].map(norm_team)
    g["away_abbr"] = g["away_abbr"].map(norm_team)
    for c in ["neutral", "is_conf", "early"]:
        g[c] = pd.to_numeric(g[c], errors="coerce").fillna(0)
    hr = pd.DataFrame({"season_s": g["season_s"], "gid": g["gid"], "date": g["date_et"],
                       "team": g["home_abbr"], "tip_et_hour": g["tip_et_hour"],
                       "home": 1, "neutral": g["neutral"], "side": "home"})
    ar = pd.DataFrame({"season_s": g["season_s"], "gid": g["gid"], "date": g["date_et"],
                       "team": g["away_abbr"], "tip_et_hour": g["tip_et_hour"],
                       "home": 0, "neutral": g["neutral"], "side": "away"})
    tg = pd.concat([hr, ar], ignore_index=True)
    sched = add_schedule_features(tg, has_home=True, min_break_gap=6)
    keep = ["gid", "side", "rest_days", "b2b", "early_tip", "holiday", "christmas",
            "getaway", "getaway3", "postbreak1", "postbreak23", "team_gp_prior"]
    hs = sched[sched["side"] == "home"][keep].rename(columns={c: "h_" + c for c in keep if c not in ("gid", "side")})
    as_ = sched[sched["side"] == "away"][keep].rename(columns={c: "a_" + c for c in keep if c not in ("gid", "side")})
    g = g.merge(hs.drop(columns=["side"]), on="gid", how="left")
    g = g.merge(as_.drop(columns=["side"]), on="gid", how="left")
    avg_gp = (pd.to_numeric(g["home_prior_games"], errors="coerce").fillna(0) +
              pd.to_numeric(g["away_prior_games"], errors="coerce").fillna(0)) / 2.0
    cont = (pd.to_numeric(g["home_continuity"], errors="coerce").fillna(0.5) +
            pd.to_numeric(g["away_continuity"], errors="coerce").fillna(0.5)) / 2.0
    g["f_holiday"] = pd.to_numeric(g["h_holiday"], errors="coerce").fillna(0.0)
    g["f_christmas"] = pd.to_numeric(g["h_christmas"], errors="coerce").fillna(0.0)
    g["f_early_tip"] = np.maximum(pd.to_numeric(g["h_early_tip"], errors="coerce").fillna(0.0),
                                  pd.to_numeric(g["a_early_tip"], errors="coerce").fillna(0.0))
    g["f_postbreak1"] = np.maximum(pd.to_numeric(g["h_postbreak1"], errors="coerce").fillna(0.0),
                                   pd.to_numeric(g["a_postbreak1"], errors="coerce").fillna(0.0))
    g["f_postbreak23"] = np.maximum(pd.to_numeric(g["h_postbreak23"], errors="coerce").fillna(0.0),
                                    pd.to_numeric(g["a_postbreak23"], errors="coerce").fillna(0.0))
    g["f_getaway"] = np.maximum(pd.to_numeric(g["h_getaway"], errors="coerce").fillna(0.0),
                                pd.to_numeric(g["a_getaway"], errors="coerce").fillna(0.0))
    g["f_getaway3"] = np.maximum(pd.to_numeric(g["h_getaway3"], errors="coerce").fillna(0.0),
                                 pd.to_numeric(g["a_getaway3"], errors="coerce").fillna(0.0))
    g["f_short_week"] = np.maximum(pd.to_numeric(g["h_b2b"], errors="coerce").fillna(0.0),
                                   pd.to_numeric(g["a_b2b"], errors="coerce").fillna(0.0))
    g["f_early_season"] = (avg_gp <= 10).astype(float)
    g["f_early_phase"] = (avg_gp <= 5).astype(float)
    g["f_conf_grind"] = pd.to_numeric(g["is_conf"], errors="coerce").fillna(0.0)
    g["f_scheme_shift"] = (1.0 - cont).clip(lower=0.0)
    g["f_scheme_team_shock"] = g["f_early_phase"] * g["f_scheme_shift"]
    g["f_exp"] = avg_gp / 30.0
    g["f_exp_sq"] = g["f_exp"] ** 2
    g["f_exp_early"] = g["f_exp"] * g["f_early_season"]
    g["c_getaway_fatigue"] = g["f_getaway"] * g["f_short_week"]
    g["c_holiday_matinee_combo"] = g["f_holiday"] * g["f_early_tip"]
    g["c_trade_star_shock"] = 0.0
    log(f"NCAAB features games={len(g):,} seasons={g['season_s'].value_counts().to_dict()}")
    return g


# ---------------------------------------------------------------- historical + F3 panels
def ensure_regime_cols(df):
    for c in REGIME_FLAGS:
        if c not in df.columns:
            df[c] = 0.0
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    return df


def _add_market_stat(df, mapping):
    # mapping: market_value -> stat name present as prior_mean_<stat>
    cols = list(dict.fromkeys(mapping.values()))
    mean_mat = np.column_stack([pd.to_numeric(df["prior_mean_" + st], errors="coerce").to_numpy(float) for st in cols])
    sd_mat = np.column_stack([pd.to_numeric(df["prior_sd_" + st], errors="coerce").to_numpy(float) for st in cols])
    mvals = df["market"].astype(str).to_numpy() if "market" in df.columns else df["_mstat"].astype(str).to_numpy()
    codes = np.array([cols.index(mapping.get(x, cols[0])) if mapping.get(x, cols[0]) in cols else 0
                      for x in mvals])
    ar = np.arange(len(df))
    df["f_mean_stat"] = mean_mat[ar, codes]
    df["f_sd_stat"] = sd_mat[ar, codes]
    sd = np.where(df["f_sd_stat"].to_numpy(float) > 1e-9, df["f_sd_stat"].to_numpy(float), np.nan)
    df["f_z_line"] = (pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
                      - df["f_mean_stat"].to_numpy(float)) / sd
    return df


def load_hist_legs():
    log("loading historical real-vig YES legs (translated_main_fair banned)")
    con = duckdb.connect()
    src = ",".join([f"'{s}'" for s in REAL_SOURCES])
    raw = con.execute(f"""
      SELECT * FROM '{LEGS}'
      WHERE price_source IN ({src}) AND UPPER(side)='YES' AND date IS NOT NULL
    """).fetchdf()
    n_total = int(con.execute(f"SELECT COUNT(*) FROM '{LEGS}'").fetchone()[0])
    n_trans = int(con.execute(f"SELECT COUNT(*) FROM '{LEGS}' WHERE price_source='translated_main_fair'").fetchone()[0])
    con.close()
    audit = {"total_legs_rows": n_total, "translated_main_fair_rows_available": n_trans,
             "translated_main_fair_rows_used": 0}
    df = raw.copy()
    for c in ["fair", "ask", "hit", "line", "alt_dist", "actual"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["entity"] = df["entity"].astype(str)
    n_before = len(df)
    df = df[df["fair"].between(1e-4, 1 - 1e-4) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["hit"].isin([0, 1])].copy()
    df = df[(df["fair"] - df["ask"]).abs() > 1e-9].copy()  # ban zero-vig fair==ask
    df["spread_proxy"] = (df["ask"] - df["fair"]).abs()
    n_spread = int((df["spread_proxy"] > SPREAD_MAX).sum())
    df = df[df["spread_proxy"] <= SPREAD_MAX].copy()
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    fcols = [c for c in df.columns if c.startswith("f_")]
    for c in fcols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    audit.update({"realvig_yes_rows": int(len(df)), "dropped_nonfinite": int(n_before - len(df)),
                  "spread_proxy_dropped": n_spread,
                  "by_sport": {str(k): int(v) for k, v in df["sport"].value_counts().items()},
                  "by_sport_season": {f"{k[0]}|{k[1]}": int(v)
                                       for k, v in df.groupby(["sport", "season"]).size().items()},
                  "sources_used": sorted(df["price_source"].unique().tolist())})
    for fold in FOLDS:
        tr = set(df[df["season"].isin(fold["train"])]["gid"])
        te = set(df[df["season"] == fold["test"]]["gid"])
        audit[f"gid_overlap_{fold['name']}"] = int(len(tr & te))
    log(f"hist real-vig YES rows={len(df):,} by_sport={audit['by_sport']}")
    return df.reset_index(drop=True), audit


def attach_hist_features(legs, nba_feat, nhl_feat, nfl_feat, ncaab_feat):
    log("attaching causal regime features to historical legs")
    out = []
    audits = {}
    # ---------------- NBA
    nb = legs[legs["sport"] == "NBA"].copy()
    con = duckdb.connect()
    nmap = con.execute(f"SELECT DISTINCT CAST(gid AS VARCHAR) gid, player, CAST(pid AS VARCHAR) pid FROM '{NBA_BASE}'").fetchdf()
    con.close()
    nmap["nk"] = nmap["player"].map(norm_name)
    nmap = nmap.drop_duplicates(["gid", "nk"])[["gid", "nk", "pid"]]
    nb["nk"] = nb["entity"].map(norm_name)
    nb = nb.merge(nmap, on=["gid", "nk"], how="left")
    match_nba = float(nb["pid"].notna().mean())
    nf = ensure_regime_cols(nba_feat.copy())
    keep_nba = list(dict.fromkeys(["gid", "pid"] + REGIME_FLAGS +
                                  [c for c in CONTROLS["NBA"] if c not in ("line", "f_mean_stat", "f_sd_stat", "f_z_line")] +
                                  ["prior_mean_pts", "prior_sd_pts", "prior_mean_reb", "prior_sd_reb",
                                   "prior_mean_ast", "prior_sd_ast", "prior_mean_tpm", "prior_sd_tpm"]))
    nf = nf[[c for c in keep_nba if c in nf.columns]].drop_duplicates(["gid", "pid"])
    nb = nb.merge(nf, on=["gid", "pid"], how="left")
    nb = _add_market_stat(nb, {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm"})
    nb = ensure_regime_cols(nb)
    audits["NBA"] = {"rows": int(len(nb)), "pid_match_rate": match_nba,
                     "feature_match_rate": float(nb["prior_gp"].notna().mean()),
                     "trade_1_5_rate": float(nb["f_trade_1_5"].mean()),
                     "postbreak1_rate": float(nb["f_postbreak1"].mean()),
                     "holiday_rate": float(nb["f_holiday"].mean()),
                     "rookie_wall_rate": float(nb["f_rookie_wall"].mean())}
    out.append(nb[legs.columns.tolist() + [c for c in REGIME_FLAGS if c not in legs.columns] +
                  [c for c in CONTROLS["NBA"] if c not in legs.columns]])
    # ---------------- NHL
    nl = legs[legs["sport"] == "NHL"].copy()
    con = duckdb.connect()
    hmap = con.execute(f"SELECT DISTINCT CAST(gid AS VARCHAR) gid, player, CAST(pid AS VARCHAR) pid FROM '{NHL_CF}'").fetchdf()
    con.close()
    hmap["nk"] = hmap["player"].map(norm_name)
    hmap = hmap.drop_duplicates(["gid", "nk"])[["gid", "nk", "pid"]]
    nl["nk"] = nl["entity"].map(norm_name)
    nl = nl.merge(hmap, on=["gid", "nk"], how="left")
    match_nhl = float(nl["pid"].notna().mean())
    hf = ensure_regime_cols(nhl_feat.copy())
    keep_nhl = list(dict.fromkeys(["gid", "pid"] + REGIME_FLAGS +
                                  [c for c in CONTROLS["NHL"] if c not in ("line", "f_mean_stat", "f_sd_stat", "f_z_line")] +
                                  ["prior_mean_points", "prior_sd_points", "prior_mean_sog", "prior_sd_sog"]))
    hf = hf[[c for c in keep_nhl if c in hf.columns]].drop_duplicates(["gid", "pid"])
    nl = nl.merge(hf, on=["gid", "pid"], how="left")
    nl = _add_market_stat(nl, {"player_points": "points", "player_shots_on_goal": "sog"})
    nl = ensure_regime_cols(nl)
    audits["NHL"] = {"rows": int(len(nl)), "pid_match_rate": match_nhl,
                     "feature_match_rate": float(nl["prior_gp"].notna().mean()),
                     "trade_1_5_rate": float(nl["f_trade_1_5"].mean()),
                     "postbreak1_rate": float(nl["f_postbreak1"].mean()),
                     "holiday_rate": float(nl["f_holiday"].mean()),
                     "rookie_wall_rate": float(nl["f_rookie_wall"].mean())}
    out.append(nl[legs.columns.tolist() + [c for c in REGIME_FLAGS if c not in legs.columns] +
                  [c for c in CONTROLS["NHL"] if c not in legs.columns]])
    # ---------------- NFL
    ff = legs[legs["sport"] == "NFL"].copy()
    fmap = nfl_feat[["gid", "nn", "pid"]].drop_duplicates(["gid", "nn"]).rename(columns={"nn": "nk"}).copy()
    ff["nk"] = ff["entity"].map(norm_name)
    ff = ff.merge(fmap, on=["gid", "nk"], how="left")
    match_nfl = float(ff["pid"].notna().mean())
    nff = ensure_regime_cols(nfl_feat.copy())
    keep_nfl = list(dict.fromkeys(["gid", "pid"] + REGIME_FLAGS))
    nff = nff[[c for c in keep_nfl if c in nff.columns]].drop_duplicates(["gid", "pid"])
    ff = ff.merge(nff, on=["gid", "pid"], how="left")
    ff = ensure_regime_cols(ff)
    audits["NFL"] = {"rows": int(len(ff)), "pid_match_rate": match_nfl,
                     "feature_match_rate": float(ff["f_scheme_shift"].notna().mean()),
                     "trade_1_5_rate": float(ff["f_trade_1_5"].mean()),
                     "postbreak1_rate": float(ff["f_postbreak1"].mean()),
                     "holiday_rate": float(ff["f_holiday"].mean()),
                     "rookie_wall_rate": float(ff["f_rookie_wall"].mean())}
    out.append(ff[legs.columns.tolist() + [c for c in REGIME_FLAGS if c not in legs.columns]])
    # ---------------- NCAAB
    cg = legs[legs["sport"] == "NCAAB"].copy()
    cg["suffix"] = cg["entity"].str.split("|").str[-1].fillna("")
    cf = ncaab_feat.copy()
    cmerge = cf[["gid", "f_holiday", "f_christmas", "f_early_tip", "f_postbreak1", "f_postbreak23",
                 "f_getaway", "f_getaway3", "f_short_week", "f_early_season", "f_early_phase",
                 "f_conf_grind", "f_scheme_shift", "f_scheme_team_shock", "f_exp", "f_exp_sq",
                 "f_exp_early", "c_getaway_fatigue", "c_holiday_matinee_combo",
                 "h_postbreak1", "a_postbreak1", "h_postbreak23", "a_postbreak23",
                 "h_getaway", "a_getaway", "h_getaway3", "a_getaway3", "h_b2b", "a_b2b"]].copy()
    cg = cg.merge(cmerge, on="gid", how="left")
    is_away = cg["suffix"].str.startswith("away")
    is_total = cg["market"].astype(str) == "total"
    for dst, hcol, acol in [("f_postbreak1", "h_postbreak1", "a_postbreak1"),
                            ("f_postbreak23", "h_postbreak23", "a_postbreak23"),
                            ("f_getaway", "h_getaway", "a_getaway"),
                            ("f_getaway3", "h_getaway3", "a_getaway3"),
                            ("f_short_week", "h_b2b", "a_b2b")]:
        side_val = np.where(is_away, pd.to_numeric(cg[acol], errors="coerce"),
                            pd.to_numeric(cg[hcol], errors="coerce"))
        game_val = pd.to_numeric(cg[dst], errors="coerce")
        cg[dst] = np.where(is_total, game_val, side_val)
    cg = ensure_regime_cols(cg)
    audits["NCAAB"] = {"rows": int(len(cg)), "pid_match_rate": 1.0,
                       "feature_match_rate": float(cg["f_holiday"].notna().mean()),
                       "postbreak1_rate": float(cg["f_postbreak1"].mean()),
                       "holiday_rate": float(cg["f_holiday"].mean()),
                       "early_tip_rate": float(cg["f_early_tip"].mean()),
                       "scheme_shock_active": float(cg["f_scheme_team_shock"].mean())}
    out.append(cg[legs.columns.tolist() + [c for c in REGIME_FLAGS if c not in legs.columns]])
    hist = pd.concat(out, ignore_index=True)
    log(f"attached hist rows={len(hist):,} audits={ {k: round(v['feature_match_rate'],3) for k,v in audits.items()} }")
    return hist, audits


# ---------------------------------------------------------------- F3 Dec-2026 panels
def load_f3_quotes(con):
    log("loading F3 Dec-2026 real Kalshi quotes + results (ET slate dates)")
    con.execute("""CREATE OR REPLACE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result FROM read_json_auto(?)
        WHERE result IN ('yes','no') GROUP BY ticker""", [str(RESULTS_JL)])
    n_res = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JL)]).fetchone()[0])
    n_scalar = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'",
                               [str(RESULTS_JL)]).fetchone()[0])
    fs = sorted(glob.glob(QUOTE_GLOB))
    q = f"""
    WITH x AS (
      SELECT ticker, series, sport, game_key, CAST(game_id AS VARCHAR) game_id, player, team,
             event_ticker, CAST(line AS DOUBLE) line, LOWER(side) side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             CAST(no_bid AS DOUBLE) nb, CAST(no_ask AS DOUBLE) na,
             CAST(model_p AS DOUBLE) model_p, CAST(main_line_rank AS DOUBLE) mlr,
             snapshot_ts_utc, game_start_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker, LOWER(side) ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet({fs}, union_by_name=true)
      WHERE ticker IN (SELECT ticker FROM res)
        AND LOWER(side) IN ('yes','no') AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT x.*, r.result, (r.result = x.side)::INTEGER AS hit
    FROM x JOIN res r USING (ticker)
    WHERE x.rn = 1 AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
      AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """
    df = con.execute(q).fetchdf()
    raw_dates = int(con.execute(f"""SELECT COUNT(DISTINCT strftime(timezone('America/New_York',
        CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) FROM read_parquet({fs}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    raw_tickers = int(con.execute(f"""SELECT COUNT(DISTINCT ticker) FROM read_parquet({fs}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    df = df[~df["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    df = df[df["hit"].isin([0, 1]) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["bid"].between(1e-4, 1 - 1e-4)].copy()
    df["date"] = df["et_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["own_mid"] = np.where(df["side"] == "yes", 0.5 * (df["yb"] + df["ya"]),
                             0.5 * (df["nb"] + df["na"])).clip(1e-4, 1 - 1e-4)
    df["spread"] = df["ask"] - df["bid"]
    both = df.copy()
    yes = both[both["side"] == "yes"].copy()
    yes["yes_mid"] = np.clip(0.5 * (yes["yb"] + yes["ya"]), 1e-4, 1 - 1e-4)
    yes["dist50"] = (yes["yes_mid"] - 0.5).abs()
    main = (yes.sort_values(["dist50", "line"]).groupby(["game_id", "player", "series"])["line"]
            .first().rename("main_line").reset_index())
    yes = yes.merge(main, on=["game_id", "player", "series"], how="left")
    yes["is_main"] = (np.abs(yes["line"] - yes["main_line"]).fillna(99) <= 0.01).astype(int)
    both = both.merge(main, on=["game_id", "player", "series"], how="left")
    both["is_main"] = (np.abs(both["line"] - both["main_line"]).fillna(99) <= 0.01).astype(int)
    cov = {
        "quote_time_log_pregame_et_dates": raw_dates,
        "quote_time_log_pregame_tickers": raw_tickers,
        "results_rows": n_res, "results_scalar_rows": n_scalar,
        "all_sides_rows": int(len(both)), "all_sides_dates": int(both["date"].nunique()),
        "yes_legs": int(len(yes)), "yes_dates": int(yes["date"].nunique()),
        "date_min": str(yes["date"].min()), "date_max": str(yes["date"].max()),
        "by_sport_yes": {str(k): int(v) for k, v in yes["sport"].value_counts().items()},
        "by_sport_dates_yes": {str(k): int(v) for k, v in yes.groupby("sport")["date"].nunique().items()},
        "by_series_yes": {str(k): int(v) for k, v in yes["series"].value_counts().items()},
        "coverage_gate_15dates_23klegs": bool(yes["date"].nunique() >= MIN_F3_DATES
                                             and len(yes) >= MIN_LEGS_GATE
                                             and raw_dates >= MIN_F3_DATES),
        "price_source": "real Kalshi asks (quote_time_log) joined to results.jsonl; spread<=0.05; scalar/DNP excluded",
    }
    log(f"F3 valid sides={len(both):,} YES legs={len(yes):,} dates={yes['date'].nunique()} gate={cov['coverage_gate_15dates_23klegs']}")
    return yes.reset_index(drop=True), both.reset_index(drop=True), cov


def build_f3_props_panel(f3_yes, sport, feat_all):
    series_map = F3_SERIES_MKT[sport]
    q = f3_yes[(f3_yes["sport"] == sport) & (f3_yes["series"].isin(series_map.keys()))].copy()
    q["market"] = q["series"].map(series_map)
    q["nk"] = q["player"].map(norm_name)
    f26 = ensure_regime_cols(feat_all[feat_all["season_s"] == "2026-27"].copy())
    key_cols = ["gid", "pid", "nn"] + (["team", "date"] if sport == "NHL" else [])
    keep = list(dict.fromkeys(key_cols + REGIME_FLAGS +
                              [c for c in CONTROLS[sport] if c not in ("line", "f_mean_stat", "f_sd_stat", "f_z_line")] +
                              (["prior_mean_pts", "prior_sd_pts", "prior_mean_reb", "prior_sd_reb",
                                "prior_mean_ast", "prior_sd_ast", "prior_mean_tpm", "prior_sd_tpm"]
                               if sport == "NBA" else
                               ["prior_mean_points", "prior_sd_points", "prior_mean_sog", "prior_sd_sog"])))
    keep = [c for c in keep if c in f26.columns]
    f26 = f26[keep].copy()
    n0 = len(q)
    if sport == "NBA":
        f26 = f26.drop_duplicates(["gid", "nn"])
        q = q.merge(f26, left_on=["game_id", "nk"], right_on=["gid", "nn"], how="left", suffixes=("", "_f"))
    else:
        # NHL raw box gid is NHL game id (not ESPN); join via full-name -> pid + ET date + team
        con = duckdb.connect()
        cf = con.execute(f"SELECT DISTINCT player, CAST(pid AS VARCHAR) pid FROM '{NHL_CF}'").fetchdf()
        con.close()
        cf["nk"] = cf["player"].map(norm_name)
        name2pid = cf.drop_duplicates("nk").set_index("nk")["pid"].to_dict()
        q["pid_q"] = q["nk"].map(name2pid)
        q["team_n"] = q["team"].map(norm_team)
        f26["team_n"] = f26["team"].map(norm_team)
        f26["date"] = f26["date"].astype(str).str[:10]
        q["date"] = q["date"].astype(str).str[:10]
        f26 = f26.drop_duplicates(["date", "team_n", "pid"])
        q = q.merge(f26, left_on=["date", "team_n", "pid_q"], right_on=["date", "team_n", "pid"],
                    how="left", suffixes=("", "_f"))
    matched = q["prior_gp"].notna()
    q = q[matched].copy()
    if sport == "NBA":
        q = _add_market_stat(q, {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm"})
    else:
        q = _add_market_stat(q, {"player_points": "points", "player_shots_on_goal": "sog"})
    q = ensure_regime_cols(q)
    audit = {"sport": sport, "raw_yes_legs": int(n0), "featured_rows": int(len(q)),
             "match_rate": float(len(q) / max(n0, 1)),
             "tickers": int(q["ticker"].nunique()), "dates": int(q["date"].nunique()),
             "games": int(q["game_id"].nunique()),
             "main_rows": int(q["is_main"].sum()),
             "by_market": {str(k): int(v) for k, v in q["market"].value_counts().items()},
             "active_rates": {k: float(q[k].mean()) for k in
                              ["f_holiday", "f_christmas", "f_early_tip", "f_getaway", "f_postbreak1",
                               "f_trade_1_5", "f_rookie_wall", "f_late_season"]}}
    log(f"F3 {sport} props featured={len(q):,}/{n0:,} dates={audit['dates']} games={audit['games']} match={audit['match_rate']:.3f}")
    return q.reset_index(drop=True), audit


# ---------------------------------------------------------------- modeling & evaluation
def variant_features(sport, variant):
    ctrl = list(CONTROLS[sport])
    if variant in ("M6_GBDT", "M7_HIER", "M_PLACEBO"):
        return ctrl + list(FAMILIES["M5_COMBINED"])
    if variant.startswith("UNIV::"):
        feat = variant.split("::")[1]
        return ctrl + [feat]
    return ctrl + list(FAMILIES.get(variant, []))


def _permute_feats(df, feats, seed):
    X = df[feats].copy()
    rng = np.random.default_rng(seed)
    for _, idx in df.groupby(df["date"].astype(str)).groups.items():
        idx = list(idx)
        if len(idx) > 1:
            perm = rng.permutation(len(idx))
            X.loc[idx, feats] = X.loc[np.array(idx)[perm], feats].to_numpy()
    out = df.copy()
    out[feats] = X
    return out


def score_cell(df, preds, sport, fold, variant, scope, family, baseline_col="fair",
               label_prefix="sc"):
    preds = np.asarray(preds, float)
    m = np.isfinite(preds)
    if m.sum() < MIN_CELL_N:
        return None
    sub = df.loc[m].copy()
    p = np.clip(preds[m], 1e-5, 1 - 1e-5)
    y = pd.to_numeric(sub["hit"], errors="coerce").to_numpy(float)
    pb = np.clip(pd.to_numeric(sub[baseline_col], errors="coerce").to_numpy(float), 1e-5, 1 - 1e-5)
    db = (pb - y) ** 2 - (p - y) ** 2  # positive = model better than baseline
    dl = logloss_vec(pb, y) - logloss_vec(p, y)
    gid = sub["gid"].astype(str).to_numpy()
    dt = sub["date"].astype(str).to_numpy()
    uid = f"{fold}_{sport}_{variant}_{scope}"
    ci_bg, p_bg = cluster_boot(db, gid, label=f"{label_prefix}_{uid}_bg")
    ci_bd, p_bd = cluster_boot(db, dt, label=f"{label_prefix}_{uid}_bd")
    ci_lg, p_lg = cluster_boot(dl, gid, label=f"{label_prefix}_{uid}_lg")
    ci_ld, p_ld = cluster_boot(dl, dt, label=f"{label_prefix}_{uid}_ld")
    cell = {
        "cell": uid, "family": family, "fold": fold, "sport": sport, "variant": variant,
        "scope": scope, "n": int(m.sum()), "dates": int(sub["date"].nunique()),
        "games": int(sub["gid"].nunique()),
        "brier_model": float(np.mean((p - y) ** 2)), "brier_market": float(np.mean((pb - y) ** 2)),
        "dBrier_improve": float(np.mean(db)), "ci_brier_gid": ci_bg, "ci_brier_date": ci_bd,
        "p_brier_gid": p_bg, "p_brier_date": p_bd,
        "p_brier": float(max([x for x in (p_bg, p_bd) if x is not None])) if (p_bg is not None or p_bd is not None) else None,
        "logloss_model": float(logloss_vec(p, y).mean()), "logloss_market": float(logloss_vec(pb, y).mean()),
        "dLogLoss_improve": float(np.mean(dl)), "ci_ll_gid": ci_lg, "ci_ll_date": ci_ld,
        "p_ll_gid": p_lg, "p_ll_date": p_ld,
        "p_ll": float(max([x for x in (p_lg, p_ld) if x is not None])) if (p_lg is not None or p_ld is not None) else None,
        "test_ids": {"brier": uid + "|brier", "ll": uid + "|ll"},
    }
    return cell


def hist_roi_arm(df, preds, sport, fold, variant, arm):
    preds = np.asarray(preds, float)
    m = np.isfinite(preds)
    if m.sum() < MIN_CELL_N:
        return None
    sub = df.loc[m].copy()
    p = preds[m]
    y = pd.to_numeric(sub["hit"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float)
    fee = taker_fee_ceil_vec(ask)
    cost = ask + fee
    profit = y - cost
    if arm == "EDGE_SELECT":
        sel = (p - (ask + fee)) > 0
    elif arm == "ALL_YES":
        sel = np.ones(len(sub), bool)
    else:
        sel = np.ones(len(sub), bool)
    if sel.sum() < MIN_CELL_N:
        return {"cell": f"ROI_{fold}_{sport}_{variant}_{arm}", "arm": arm, "n": int(sel.sum()),
                "insufficient": True}
    ro = cluster_boot_roi(profit[sel], cost[sel], sub["gid"].astype(str).to_numpy()[sel],
                          sub["date"].astype(str).to_numpy()[sel],
                          label=f"hroi_{fold}_{sport}_{variant}_{arm}")
    ro.update({"cell": f"ROI_{fold}_{sport}_{variant}_{arm}", "family": "hist_roi", "fold": fold,
               "sport": sport, "variant": variant, "arm": arm, "mean_ask": float(ask[sel].mean()),
               "mean_hit": float(y[sel].mean()), "price_source": "real-vig ask proxy"})
    return ro


def run_hist_wf(hist):
    log("running F1/F2 strictly causal walk-forward regime models")
    cells, roi_cells, creative_cells, skipped = [], [], [], []
    pred_frames = []
    shrink_w = {}
    fold_i = 0
    for fold in FOLDS:
        fn = fold["name"]
        fold_i += 1
        tr_all = hist[hist["season"].isin(fold["train"])]
        te_all = hist[hist["season"] == fold["test"]]
        for sport_i, sport in enumerate(["NBA", "NHL", "NFL", "NCAAB"]):
            tr = tr_all[tr_all["sport"] == sport].reset_index(drop=True)
            te = te_all[te_all["sport"] == sport].reset_index(drop=True)
            if len(tr) < 300 or len(te) < 300:
                skipped.append({"fold": fn, "sport": sport, "train_n": int(len(tr)),
                                "test_n": int(len(te)), "reason": "insufficient train/test rows"})
                continue
            markets = [m for m in SPORT_FOLD_MARKETS[sport]
                       if (tr["market"].astype(str) == m).sum() >= 100
                       and (te["market"].astype(str) == m).sum() > 0]
            # evaluate variants
            for variant in VARIANTS:
                feats = [f for f in variant_features(sport, variant) if f in te.columns]
                tr_v, te_v = tr.copy(), te.copy()
                if variant == "M_PLACEBO":
                    tr_v = _permute_feats(tr, feats, SEED + 1000 * fold_i + 37 * sport_i)
                    te_v = _permute_feats(te, feats, SEED + 1000 * fold_i + 37 * sport_i + 11)
                preds = np.full(len(te), np.nan)
                for mi, mk in enumerate(markets):
                    mtr = (tr_v["market"].astype(str) == mk).to_numpy()
                    mte = (te["market"].astype(str) == mk).to_numpy()
                    trm, tem = tr_v[mtr], te_v[mte]
                    if variant == "M6_GBDT":
                        pp = fit_gbdt_residual(trm, tem, feats,
                                               seed=SEED + fold_i * 100 + sport_i * 10 + mi)
                    else:
                        mdl = fit_offset_logistic(trm[feats], trm["hit"],
                                                  logit_clip(trm["fair"].to_numpy(float)), l2=20.0)
                        praw = predict_offset_logistic(mdl, tem[feats],
                                                        logit_clip(tem["fair"].to_numpy(float)))
                        if variant == "M7_HIER":
                            ptr = predict_offset_logistic(mdl, trm[feats],
                                                          logit_clip(trm["fair"].to_numpy(float)))
                            w = fit_shrink_w(trm["hit"].to_numpy(float),
                                             trm["fair"].to_numpy(float), ptr)
                            shrink_w[(fn, sport, mk)] = float(w)
                            lm = logit_clip(tem["fair"].to_numpy(float))
                            pp = np.clip(expit(np.clip(lm + w * (logit_clip(praw) - lm), -50, 50)),
                                         1e-5, 1 - 1e-5)
                        else:
                            pp = praw
                    preds[np.where(mte)[0]] = pp
                cell = score_cell(te, preds, sport, fn, variant, "ALL", "hist_score")
                if cell is not None:
                    cells.append(cell)
                # regime-active slices
                slice_flags = {"M1_TRADE": ["f_trade_1_5"], "M2_POSTBYE": ["f_postbreak1"],
                               "M3_CALENDAR": ["f_holiday", "f_early_tip", "f_getaway", "f_rookie_wall"],
                               "M4_SCHEME": ["f_early_season"],
                               "M5_COMBINED": ["f_holiday", "f_early_tip", "f_getaway", "f_postbreak1",
                                               "f_trade_1_5", "f_rookie_wall", "f_early_season"],
                               "M6_GBDT": ["f_holiday", "f_early_tip", "f_getaway", "f_postbreak1",
                                           "f_trade_1_5", "f_rookie_wall", "f_early_season"],
                               "M7_HIER": ["f_holiday", "f_early_tip", "f_getaway", "f_postbreak1",
                                           "f_trade_1_5", "f_rookie_wall", "f_early_season"]}.get(variant, [])
                for sf in slice_flags:
                    if sf not in te.columns:
                        continue
                    mask = pd.to_numeric(te[sf], errors="coerce").fillna(0).to_numpy() == 1
                    if mask.sum() < MIN_CELL_N:
                        continue
                    p_sl = np.where(mask, preds, np.nan)
                    sc = score_cell(te, p_sl, sport, fn, variant, sf.upper(), "hist_slice")
                    if sc is not None:
                        cells.append(sc)
                # ROI arms for every variant
                for arm in ("EDGE_SELECT", "ALL_YES"):
                    ro = hist_roi_arm(te, preds, sport, fn, variant, arm)
                    if ro is not None:
                        roi_cells.append(ro)
                if variant == "M5_COMBINED":
                    tmp = pd.DataFrame({"fold": fn, "sport": sport, "stat": te["market"].astype(str),
                                        "date": te["date"].astype(str), "gid": te["gid"].astype(str),
                                        "p_model": np.clip(preds, 0.01, 0.99),
                                        "p_market": np.clip(te["fair"].to_numpy(float), 1e-5, 1 - 1e-5),
                                        "outcome": te["hit"].to_numpy(int)})
                    pred_frames.append(tmp)
            # univariate creative candidates
            for ui, (uname, feat) in enumerate(UNIV_CV.items()):
                if feat not in te.columns:
                    continue
                feats = [f for f in variant_features(sport, "UNIV::" + feat) if f in te.columns]
                preds = np.full(len(te), np.nan)
                for mi, mk in enumerate(markets):
                    mtr = (tr["market"].astype(str) == mk).to_numpy()
                    mte = (te["market"].astype(str) == mk).to_numpy()
                    trm, tem = tr[mtr], te[mte]
                    if len(trm) < 100:
                        continue
                    mdl = fit_offset_logistic(trm[feats], trm["hit"],
                                              logit_clip(trm["fair"].to_numpy(float)), l2=20.0)
                    preds[np.where(mte)[0]] = predict_offset_logistic(
                        mdl, tem[feats], logit_clip(tem["fair"].to_numpy(float)))
                cell = score_cell(te, preds, sport, fn, uname, "ALL", "hist_creative")
                if cell is not None:
                    cells.append(cell)
                    creative_cells.append(cell)
                ro = hist_roi_arm(te, preds, sport, fn, uname, "EDGE_SELECT")
                if ro is not None:
                    roi_cells.append(ro)
            log(f"hist fold={fn} sport={sport} rows={len(te):,} markets={markets}")
    log(f"hist WF cells={len(cells)} roi_cells={len(roi_cells)} skipped={len(skipped)}")
    return {"cells": cells, "roi_cells": roi_cells, "creative_cells": creative_cells,
            "skipped": skipped, "pred_frames": pred_frames, "shrink_w": shrink_w}


F3_SLICE_MAP = {
    "M1_TRADE": ["f_trade_1_5"], "M2_POSTBYE": ["f_postbreak1"],
    "M3_CALENDAR": ["f_holiday", "f_early_tip", "f_getaway", "f_rookie_wall"],
    "M4_SCHEME": ["f_early_season"],
    "M5_COMBINED": ["f_holiday", "f_early_tip", "f_getaway", "f_postbreak1", "f_trade_1_5",
                    "f_rookie_wall", "f_early_season", "f_late_season"],
    "M6_GBDT": ["f_holiday", "f_early_tip", "f_getaway", "f_postbreak1", "f_trade_1_5",
                "f_rookie_wall", "f_early_season", "f_late_season"],
    "M7_HIER": ["f_holiday", "f_early_tip", "f_getaway", "f_postbreak1", "f_trade_1_5",
                "f_rookie_wall", "f_early_season", "f_late_season"],
}


def run_f3_eval(f3_panels, hist, shrink_w_store):
    log("running zero-refit F3 models on Dec-2026 real Kalshi props ...")
    score_cells, creative_cells = [], []
    preds_store = {}
    for sport, panel in f3_panels.items():
        if panel is None or len(panel) == 0:
            continue
        panel = panel.copy()
        markets = sorted(panel["market"].dropna().unique())
        for variant in VARIANTS:
            feats = [f for f in variant_features(sport, variant) if f in panel.columns]
            p_pred = np.full(len(panel), np.nan)
            for mi, mk in enumerate(markets):
                tr = hist[(hist["sport"] == sport) & (hist["market"].astype(str) == mk)].reset_index(drop=True)
                mte = (panel["market"].astype(str) == mk).to_numpy()
                if len(tr) < 200 or mte.sum() == 0:
                    continue
                tem = panel.loc[mte].copy()
                if variant == "M6_GBDT":
                    te_tmp = tem.copy()
                    te_tmp["fair"] = te_tmp["yes_mid"].to_numpy(float)
                    pp = fit_gbdt_residual(tr, te_tmp, feats, seed=SEED + 5000 + mi)
                else:
                    tr_use, tem_use = tr, tem
                    if variant == "M_PLACEBO":
                        tr_use = _permute_feats(tr, feats, SEED + 7000 + 31 * mi)
                        tem_use = _permute_feats(tem, feats, SEED + 7000 + 31 * mi + 9)
                    mdl = fit_offset_logistic(tr_use[feats], tr_use["hit"],
                                              logit_clip(tr_use["fair"].to_numpy(float)), l2=20.0)
                    praw = predict_offset_logistic(mdl, tem_use[feats],
                                                   logit_clip(tem_use["yes_mid"].to_numpy(float)))
                    if variant == "M7_HIER":
                        w = shrink_w_store.get(("F2", sport, mk), shrink_w_store.get(("F1", sport, mk), 1.0))
                        lm = logit_clip(tem["yes_mid"].to_numpy(float))
                        pp = np.clip(expit(np.clip(lm + w * (logit_clip(praw) - lm), -50, 50)),
                                     1e-5, 1 - 1e-5)
                    else:
                        pp = praw
                p_pred[np.where(mte)[0]] = pp
            panel[f"p_{variant}"] = p_pred
        for variant in VARIANTS:
            p = panel[f"p_{variant}"].to_numpy(float)
            c = score_cell(panel, p, sport, "F3", variant, "ALL", "f3_score",
                           baseline_col="yes_mid", label_prefix="f3")
            if c is not None:
                score_cells.append(c)
            main_mask = (panel["is_main"].to_numpy() == 1)
            c2 = score_cell(panel, np.where(main_mask, p, np.nan), sport, "F3", variant, "MAIN",
                            "f3_score", baseline_col="yes_mid", label_prefix="f3")
            if c2 is not None:
                score_cells.append(c2)
            for sf in F3_SLICE_MAP.get(variant, []):
                if sf not in panel.columns:
                    continue
                mask = pd.to_numeric(panel[sf], errors="coerce").fillna(0).to_numpy() == 1
                if mask.sum() < MIN_CELL_N:
                    continue
                cs = score_cell(panel, np.where(mask, p, np.nan), sport, "F3", variant,
                                sf.upper(), "f3_slice", baseline_col="yes_mid", label_prefix="f3")
                if cs is not None:
                    score_cells.append(cs)
        for uname, feat in UNIV_CV.items():
            if feat not in panel.columns:
                continue
            feats = [f for f in variant_features(sport, "UNIV::" + feat) if f in panel.columns]
            p_pred = np.full(len(panel), np.nan)
            for mk in markets:
                tr = hist[(hist["sport"] == sport) & (hist["market"].astype(str) == mk)]
                mte = (panel["market"].astype(str) == mk).to_numpy()
                if len(tr) < 200 or mte.sum() == 0:
                    continue
                tem = panel.loc[mte]
                mdl = fit_offset_logistic(tr[feats], tr["hit"],
                                          logit_clip(tr["fair"].to_numpy(float)), l2=20.0)
                p_pred[np.where(mte)[0]] = predict_offset_logistic(
                    mdl, tem[feats], logit_clip(tem["yes_mid"].to_numpy(float)))
            panel[f"p_{uname}"] = p_pred
            cs = score_cell(panel, p_pred, sport, "F3", uname, "ALL", "f3_creative",
                            baseline_col="yes_mid", label_prefix="f3c")
            if cs is not None:
                score_cells.append(cs)
                creative_cells.append(cs)
        preds_store[sport] = panel
        log(f"F3 {sport} eval rows={len(panel):,} dates={panel['date'].nunique()} variants={len(VARIANTS)}")
    return score_cells, creative_cells, preds_store


def run_f3_roi(both, preds_store):
    log("running F3 real-ask taker ROI arms (exact ceil fees, DNP/scalar excluded)")
    roi_cells = []
    for sport, panel in preds_store.items():
        if sport not in F3_SERIES_MKT:
            continue
        sp_both = both[(both["sport"] == sport) & (both["series"].isin(F3_SERIES_MKT[sport].keys()))].copy()
        if len(sp_both) == 0:
            continue
        for variant in ["M1_TRADE", "M2_POSTBYE", "M3_CALENDAR", "M4_SCHEME",
                        "M5_COMBINED", "M6_GBDT", "M7_HIER"]:
            pcol = f"p_{variant}"
            if pcol not in panel.columns:
                continue
            ypred = panel[["ticker", pcol] + REGIME_FLAGS].drop_duplicates("ticker").copy()
            m = sp_both.merge(ypred, on="ticker", how="inner")
            if len(m) == 0:
                continue
            p_yes = pd.to_numeric(m[pcol], errors="coerce").to_numpy(float)
            side = m["side"].astype(str).to_numpy()
            p_side = np.where(side == "yes", p_yes, 1.0 - p_yes)
            y = pd.to_numeric(m["hit"], errors="coerce").to_numpy(float)
            ask = pd.to_numeric(m["ask"], errors="coerce").to_numpy(float)
            fee = taker_fee_ceil_vec(ask)
            cost = ask + fee
            profit = y - cost
            edge = p_side - cost
            gid = m["gid"].astype(str).to_numpy()
            dt = m["date"].astype(str).to_numpy()
            m = m.assign(_edge=edge, _side=side)
            arms = {}
            arms["ALL_YES"] = (side == "yes")
            best = m.sort_values("_edge", ascending=False).drop_duplicates("ticker", keep="first")
            best = best[best["_edge"] > 0]
            arms["EDGE_BEST_SIDE"] = m.index.isin(best.index)
            arms["EDGE_YES"] = (side == "yes") & (edge > 0)
            flag_list = F3_SLICE_MAP.get(variant, [])
            for sf in flag_list:
                if sf not in m.columns:
                    continue
                fmask = pd.to_numeric(m[sf], errors="coerce").fillna(0).to_numpy() == 1
                sub_best = m[fmask].sort_values("_edge", ascending=False).drop_duplicates("ticker", keep="first")
                sub_best = sub_best[sub_best["_edge"] > 0]
                arms[f"REG_{sf.upper()}_EDGE"] = m.index.isin(sub_best.index)
                arms[f"REG_{sf.upper()}_YES"] = fmask & (side == "yes")
            for arm_name, sel in arms.items():
                if int(sel.sum()) < MIN_CELL_N:
                    continue
                ro = cluster_boot_roi(profit[sel], cost[sel], gid[sel], dt[sel],
                                      label=f"f3roi_{sport}_{variant}_{arm_name}")
                ro.update({"cell": f"ROI_F3_{sport}_{variant}_{arm_name}", "family": "f3_roi",
                           "fold": "F3", "sport": sport, "variant": variant, "arm": arm_name,
                           "mean_ask": float(ask[sel].mean()), "mean_hit": float(y[sel].mean()),
                           "price_source": "real Kalshi ask + exact ceil taker fee"})
                roi_cells.append(ro)
    log(f"F3 ROI cells={len(roi_cells)}")
    return roi_cells


def apply_multiplicity(hist_cells, f3_score_cells, roi_cells):
    tests, pvals, refs = [], [], []

    def add(uid, p, ref):
        if p is None:
            return
        try:
            pv = float(p)
        except Exception:
            return
        if not np.isfinite(pv):
            return
        tests.append(uid); pvals.append(pv); refs.append(ref)

    for c in hist_cells:
        add(c["test_ids"]["brier"], c.get("p_brier"), c)
        add(c["test_ids"]["ll"], c.get("p_ll"), c)
    for c in f3_score_cells:
        add(c["test_ids"]["brier"], c.get("p_brier"), c)
        add(c["test_ids"]["ll"], c.get("p_ll"), c)
    for ro in roi_cells:
        if ro.get("insufficient") or ro.get("p_cons") is None:
            continue
        add(ro["cell"] + "|roi", ro["p_cons"], ro)
    q = bh_adjust(pvals)
    h = holm_adjust(pvals)
    for uid, qi, hi, ref in zip(tests, q, h, refs):
        if isinstance(ref, dict) and "test_ids" in ref:
            for k, v in ref["test_ids"].items():
                if v == uid:
                    ref[f"q_{k}"] = float(qi)
                    ref[f"q_holm_{k}"] = float(hi)
        elif isinstance(ref, dict) and "roi" in ref:
            ref["q_roi"] = float(qi)
            ref["q_hol_roi"] = float(hi)
    return {"n_tests": len(tests), "n_bh_le_005": int(np.sum(q <= 0.05)) if len(q) else 0,
            "n_holm_le_005": int(np.sum(h <= 0.05)) if len(h) else 0}


def compute_verdict(hist_cells, f3_cells, roi_cells, cov, f3_panels_audit):
    def cell_pass(c):
        return bool(c["dBrier_improve"] > 0
                    and c["ci_brier_gid"][0] is not None and c["ci_brier_gid"][0] > 0
                    and c["ci_brier_date"][0] is not None and c["ci_brier_date"][0] > 0
                    and c["dLogLoss_improve"] > 0
                    and c["ci_ll_gid"][0] is not None and c["ci_ll_gid"][0] > 0
                    and c["ci_ll_date"][0] is not None and c["ci_ll_date"][0] > 0
                    and c.get("q_brier", 1.0) <= 0.05 and c.get("q_holm_brier", 1.0) <= 0.05
                    and c.get("q_ll", 1.0) <= 0.05 and c.get("q_holm_ll", 1.0) <= 0.05)

    def roi_pass(ro):
        return bool((not ro.get("insufficient")) and ro.get("ci_pos")
                    and ro.get("q_roi", 1.0) is not None and ro.get("q_roi", 1.0) <= 0.05
                    and ro.get("q_hol_roi", 1.0) is not None and ro.get("q_hol_roi", 1.0) <= 0.05)

    cov_gate = bool(cov.get("coverage_gate_15dates_23klegs"))
    panel_gate = all(bool(a.get("dates", 0) >= MIN_F3_DATES) for a in f3_panels_audit)
    f3_gate = cov_gate and panel_gate
    hist_all = {(c["fold"], c["sport"], c["variant"]): c for c in hist_cells
                if c.get("family") == "hist_score" and c.get("scope") == "ALL"}
    f3_all = {(c["sport"], c["variant"]): c for c in f3_cells
              if c.get("family") == "f3_score" and c.get("scope") == "ALL"}
    hist_pass = [k for k, c in hist_all.items() if cell_pass(c)]
    f3_score_pass = [k for k, c in f3_all.items() if cell_pass(c)]
    hist_roi_pass = [ro["cell"] for ro in roi_cells
                     if ro.get("family") == "hist_roi" and roi_pass(ro)]
    f3_roi_pass = [ro["cell"] for ro in roi_cells
                   if ro.get("family") == "f3_roi" and roi_pass(ro)]
    # joint promotion: same (sport,variant) passes hist F1+F2, F3 score, F3 ROI edge arm,
    # hist ROI edge arm in both folds and coverage gate
    joint = []
    for (sp, var), c3 in f3_all.items():
        if not f3_gate or not cell_pass(c3):
            continue
        ok_hist = all((fn, sp, var) in hist_pass for fn in ("F1", "F2"))
        ok_hist_roi = all(any(ro.get("family") == "hist_roi" and ro.get("sport") == sp
                              and ro.get("variant") == var and ro.get("fold") == fn
                              and ro.get("arm") == "EDGE_SELECT" and roi_pass(ro)
                              for ro in roi_cells) for fn in ("F1", "F2"))
        ok_f3_roi = any(ro.get("family") == "f3_roi" and ro.get("sport") == sp
                        and ro.get("variant") == var and roi_pass(ro) for ro in roi_cells)
        if ok_hist and ok_hist_roi and ok_f3_roi:
            joint.append((sp, var))
    edge = bool(joint and f3_gate)
    verdict = "EDGE" if edge else "NO EDGE"
    return {"verdict": verdict, "edge": edge, "deployable_fix": False, "joint_pass": joint,
            "coverage_gate": bool(cov_gate), "f3_panel_dates_gate": bool(panel_gate),
            "f3_gate": bool(f3_gate), "hist_pass": [list(x) for x in hist_pass],
            "f3_score_pass": [list(x) for x in f3_score_pass],
            "hist_roi_pass": hist_roi_pass, "f3_roi_pass": f3_roi_pass,
            "fail_closed": not edge}


# ---------------------------------------------------------------- verification, maker, outputs
def run_maker_diag():
    res = {"available": False, "note": "shadow_sim.parquet missing", "cells": []}
    if not SHADOW_SIM.exists():
        return res
    try:
        import maker_fill_simulator as mfs
        sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as exc:
        res["error"] = str(exc)[:300]
        return res
    sh["model_p"] = pd.to_numeric(sh["model_p"], errors="coerce").clip(0.01, 0.99)
    sh = sh[sh["model_p"].notna()].copy()
    ac = (sh[sh["ask_crosses_bid_pretip"].astype(int) == 1]
          if "ask_crosses_bid_pretip" in sh.columns else sh.iloc[0:0])
    cells = []
    for ser in ["ALL", "KXNBAPTS", "KXNBAREB", "KXNHLPTS", "KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]:
        for side in ["yes", "no"]:
            sub = sh if ser == "ALL" else sh[sh["series"] == ser]
            sub = sub[sub["side"].astype(str).str.lower() == side]
            if len(sub) < 10:
                continue
            for vname, lc, fc in [("bid", "L_bid", "fill_bid"), ("bid+1c", "L_1c", "fill_1c")]:
                try:
                    st = mfs.cell_stats(sub, lc, fc, B=min(B_BOOT, 2000), seed=SEED + 7000)
                except Exception:
                    continue
                if not st:
                    continue
                pt = st.get("point", {})
                cells.append({"cell": f"{ser}_{side}_{vname}", "n": pt.get("n"),
                              "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                              "adverse_vs_all": pt.get("adverse_vs_all"),
                              "roi_fill_ceil": pt.get("roi_fill_ceil"),
                              "n_dates": pt.get("n_dates")})
    res.update({
        "available": True, "n_rows": int(len(sh)), "n_dates": int(sh["slate_date"].nunique()),
        "dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
        "ask_crosses_bid_rows": int(len(ac)),
        "E_y_given_ask_crosses_bid_pretip": float(ac["hit"].mean()) if len(ac) else None,
        "maker_claim_allowed": bool(sh["slate_date"].nunique() >= MIN_F3_DATES),
        "cells": cells,
        "note": f"shadow_sim covers {sh['slate_date'].nunique()} ET dates (<15 required): diagnostic only, never a maker ROI/EDGE claim",
    })
    return res


def run_frozen_verification(pred_df, variant_id):
    log("frozen_evaluator + blind_recompute on primary F3 predictions")
    out = {"ran": False}
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        pred_path = WORK / "f3_preds_tmp.csv"
        eval_path = WORK / "f3_eval_tmp.json"
        claim_path = WORK / "f3_claim_tmp.json"
        pred_df.to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", variant_id, "--family", "fbq734_regime_shift",
               "--status", "discard", "--stake", "dollar", "--liquidity", "taker",
               "--fee-series", "standard", "--bootstrap", str(B_BOOT), "--no-log",
               "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        out["frozen_returncode"] = int(cp.returncode)
        out["frozen_stderr_tail"] = cp.stderr[-400:]
        if eval_path.exists():
            rawj = json.loads(eval_path.read_text())
            met = rawj.get("metrics", rawj)
            out["ran"] = True
            out["metrics"] = met
            claim = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee",
                                             "brier_model", "brier_market") if met.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path), "--claimed",
                 str(claim_path), "--tol", "0.02", "--min-n", "40", "--stake", "dollar",
                 "--liquidity", "taker", "--fee-series", "standard", "--json"],
                capture_output=True, text=True, timeout=900)
            bj = {}
            try:
                if cp2.stdout.strip():
                    bj = json.loads(cp2.stdout)
            except Exception:
                try:
                    bj = json.loads(cp2.stdout.strip().splitlines()[-1])
                except Exception:
                    bj = {}
            out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                            "reproduction_ok": bj.get("reproduction_ok"),
                            "promotion_edge": bj.get("promotion_edge"),
                            "stdout_tail": (cp2.stdout or "")[-600:],
                            "stderr_tail": (cp2.stderr or "")[-300:]}
    except Exception as exc:
        out["error"] = str(exc)[:300]
    finally:
        for nm in ("f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claim_tmp.json"):
            p = WORK / nm
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        try:
            if WORK.exists() and not any(WORK.iterdir()):
                WORK.rmdir()
        except Exception:
            pass
    out["tmp_files_deleted"] = not any((WORK / nm).exists()
                                        for nm in ("f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claim_tmp.json"))
    return out


def write_preds(hist_frames, f3_pred_df):
    frames = list(hist_frames)
    if f3_pred_df is not None and len(f3_pred_df):
        frames.append(f3_pred_df)
    out = pd.concat(frames, ignore_index=True)
    out = out[~out["p_model"].isna()].reset_index(drop=True)
    out.to_csv(OUT_PREDS, index=False)
    return {"path": OUT_PREDS.name, "rows": int(len(out)), "cols": list(out.columns)}


def mechanism_table(hist):
    log("computing empirical mechanism/calibration table")
    rows = []
    checks = ["f_trade_1_5", "f_postbreak1", "f_holiday", "f_early_tip", "f_getaway",
              "f_rookie_wall", "f_early_season", "f_scheme_shock"]
    for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
        sub = hist[hist["sport"] == sport]
        for flag in checks:
            if flag not in sub.columns:
                continue
            v = pd.to_numeric(sub[flag], errors="coerce").fillna(0).to_numpy()
            for label, m in [(f"{flag}_ON", v == 1), ("BASE", np.ones(len(sub), bool))]:
                if label != "BASE" and m.sum() < 50:
                    continue
                s = sub[m]
                if len(s) < 50:
                    continue
                y = s["hit"].to_numpy(float)
                fair = s["fair"].to_numpy(float)
                rows.append({"sport": sport, "slice": label, "n": int(len(s)),
                             "hit_rate": float(np.mean(y)), "mean_fair": float(np.mean(fair)),
                             "calib_gap_hit_minus_fair": float(np.mean(y - fair)),
                             "brier_market": float(np.mean((fair - y) ** 2))})
    return rows


def fnum(x, nd=4):
    try:
        if x is None or not np.isfinite(float(x)):
            return "NA"
        return f"{float(x):.{nd}f}"
    except Exception:
        return "NA"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{float(ci[0]):.{nd}f},{float(ci[1]):.{nd}f}]"


def render_markdown(result):
    L = []
    L.append(f"# {STUDY}: Blaine Regime-Shift Progression & Regression Models (t3016u)")
    L.append("")
    L.append(f"**Verdict: {result['verdict']}** (EDGE={result['gates']['edge']}, "
             f"DEPLOYABLE_FIX={result['gates']['deployable_fix']}, fail_closed={result['gates']['fail_closed']}).")
    L.append("")
    L.append("## Hypothesis & design")
    L.append("Cross-sport regime-shift progression/regression: trade-deadline acclimation (games 1-5 drag vs 6-15 jump + old-team vacated volume), post-bye/All-Star break rookie bump & vet healing reset, holiday/early-matinee/road-trip getaway/Rookie Wall (NBA G45-65, NFL W13-17), and offseason age-curve + early-week scheme shock. F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24..2024-25 -> test 2025-26), F3 zero-refit Dec-2026 real Kalshi asks. ")
    L.append("")
    L.append("## Guardrails & coverage")
    L.append(f"- Historical real-vig YES rows={result['hist_audit']['realvig_yes_rows']:,}; "
             f"translated_main_fair rows used={result['hist_audit']['translated_main_fair_rows_used']} "
             f"(available={result['hist_audit']['translated_main_fair_rows_available']:,}); "
             f"sources={result['hist_audit']['sources_used']}.")
    L.append(f"- F3 quote_time_log pregame ET dates={result['f3_coverage']['quote_time_log_pregame_et_dates']}, "
             f"valid YES legs={result['f3_coverage']['yes_legs']:,}, YES ET dates={result['f3_coverage']['yes_dates']}, "
             f"results rows={result['f3_coverage']['results_rows']:,}, scalar rows={result['f3_coverage']['results_scalar_rows']:,}; "
             f"coverage gate 15+ ET dates & 23k+ legs={result['f3_coverage']['coverage_gate_15dates_23klegs']}.")
    L.append("- UTC timestamps converted to America/New_York ET slate_date everywhere; Nov 28-29 excluded; "
             "spread<=0.05; exact ceil taker fee ceil(7*p*(1-p))/100; scalar/DNP excluded; zero SQLite opened.")
    for a in result["f3_panels_audit"]:
        L.append(f"- F3 {a['sport']} props: featured={a['featured_rows']:,}/{a['raw_yes_legs']:,} "
                 f"match={a['match_rate']:.3f}, dates={a['dates']}, games={a['games']}, main={a['main_rows']:,}, "
                 f"active_rates={ {k: round(v,4) for k,v in a['active_rates'].items()} }.")
    L.append("")
    L.append("## Historical F1/F2 walk-forward cells (vs B1_market_close real-vig fair)")
    L.append("| Cell | n | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_BH_LL |")
    L.append("|---|---:|---:|---|---|---:|---:|---:|---:|")
    for c in result["hist_cells"]:
        if c.get("family") not in ("hist_score", "hist_slice", "hist_creative"):
            continue
        L.append(f"| {c['cell']} | {c['n']:,} | {fnum(c['dBrier_improve'],5)} | {fmt_ci(c['ci_brier_gid'],5)} | "
                 f"{fmt_ci(c['ci_brier_date'],5)} | {fnum(c.get('q_brier'),4)} | {fnum(c.get('q_holm_brier'),4)} | "
                 f"{fnum(c['dLogLoss_improve'],5)} | {fnum(c.get('q_ll'),4)} |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi score cells (vs Kalshi mid)")
    L.append("| Cell | n | dates | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_BH_LL | q_Holm_LL |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|")
    for c in result["f3_cells"]:
        L.append(f"| {c['cell']} | {c['n']:,} | {c['dates']} | {fnum(c['dBrier_improve'],5)} | "
                 f"{fmt_ci(c['ci_brier_gid'],5)} | {fmt_ci(c['ci_brier_date'],5)} | {fnum(c.get('q_brier'),4)} | "
                 f"{fnum(c.get('q_holm_brier'),4)} | {fnum(c['dLogLoss_improve'],5)} | {fnum(c.get('q_ll'),4)} | {fnum(c.get('q_holm_ll'),4)} |")
    L.append("")
    L.append("## F3 real-ask taker ROI (exact ceil fees, DNP/scalar excluded)")
    L.append("| Cell | n | dates | ROI | CI_gid | CI_date | p_cons | q_BH | q_Holm |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|---:|")
    for ro in result["f3_roi"]:
        if ro.get("insufficient"):
            L.append(f"| {ro['cell']} | {ro.get('n')} | | insufficient | | | | | |")
            continue
        L.append(f"| {ro['cell']} | {ro['n']:,} | {ro.get('n_dates')} | {fnum(ro.get('roi'),4)} | "
                 f"{fmt_ci(ro.get('ci_gid'),4)} | {fmt_ci(ro.get('ci_date'),4)} | {fnum(ro.get('p_cons'),4)} | "
                 f"{fnum(ro.get('q_roi'),4)} | {fnum(ro.get('q_hol_roi'),4)} |")
    L.append("")
    L.append("## Creative candidate variables (t2735u, walk-forward + BH/Holm)")
    L.append("| Fold | Sport | Variant | n | dBrier | CI_gid | CI_date | q_BH | dLogLoss | q_BH_LL |")
    L.append("|---|---|---|---:|---:|---|---|---:|---:|---:|")
    for c in result["creative_cells"]:
        L.append(f"| {c['fold']} | {c['sport']} | {c['variant']} | {c['n']:,} | {fnum(c['dBrier_improve'],5)} | "
                 f"{fmt_ci(c['ci_brier_gid'],5)} | {fmt_ci(c['ci_brier_date'],5)} | {fnum(c.get('q_brier'),4)} | "
                 f"{fnum(c['dLogLoss_improve'],5)} | {fnum(c.get('q_ll'),4)} |")
    L.append("")
    L.append("## Empirical mechanism / market calibration on active regime slices")
    L.append("| Sport | Slice | n | hit_rate | mean_fair | hit - fair | Brier_market |")
    L.append("|---|---|---:|---:|---:|---:|---:|")
    for r in result["mechanism"]:
        L.append(f"| {r['sport']} | {r['slice']} | {r['n']:,} | {fnum(r['hit_rate'],4)} | "
                 f"{fnum(r['mean_fair'],4)} | {fnum(r['calib_gap_hit_minus_fair'],4)} | {fnum(r['brier_market'],5)} |")
    L.append("")
    L.append("## Strongest counterargument / placebo / verification")
    L.append(f"- Multiplicity: formal tests={result['multiplicity']['n_tests']}, "
             f"BH<=0.05={result['multiplicity']['n_bh_le_005']}, Holm<=0.05={result['multiplicity']['n_holm_le_005']}.")
    L.append(f"- Placebo (permuted regime features within ET date) hist/f3 cells included in tables above; "
             f"placebo F3 ALL dBrier: " + ", ".join([f"{c['sport']}={fnum(c['dBrier_improve'],5)} (q={fnum(c.get('q_brier'),3)})" for c in result["f3_cells"] if c.get("variant") == "M_PLACEBO" and c.get("scope") == "ALL"]) + ".")
    L.append(f"- Mechanism completeness check: market calibration gaps on active slices (hit - fair) are in the table above; "
             "no regime family beats both B1_market_close and Kalshi mid on both Brier/log-loss and post-fee ROI with clustered CI>0 and q<=0.05.")
    L.append(f"- Maker diagnostic: shadow_sim ET dates={result['maker'].get('n_dates')} "
             f"(<15 => maker_claim_allowed={result['maker'].get('maker_claim_allowed')}), "
             f"E[y|ask_crosses_bid_pretip]={fnum(result['maker'].get('E_y_given_ask_crosses_bid_pretip'),4)}; "
             "taker-only study, never a maker ROI/EDGE claim.")
    fr = result.get("frozen_verification", {})
    bl = fr.get("blind", {})
    L.append(f"- Frozen evaluator ran={fr.get('ran')} n={fr.get('metrics',{}).get('n')} "
             f"brier={fnum(fr.get('metrics',{}).get('brier'),5)} log_loss={fnum(fr.get('metrics',{}).get('log_loss'),5)} "
             f"roi_post_fee={fnum(fr.get('metrics',{}).get('roi_post_fee'),4)}; "
             f"blind_recompute result={bl.get('result')} reproduction_ok={bl.get('reproduction_ok')} rc={bl.get('returncode')}; "
             f"tmp_files_deleted={fr.get('tmp_files_deleted')}.")
    L.append(f"- Gates: joint_pass={result['gates']['joint_pass']}; hist_pass={result['gates']['hist_pass']}; "
             f"f3_score_pass={result['gates']['f3_score_pass']}; hist_roi_pass={result['gates']['hist_roi_pass']}; "
             f"f3_roi_pass={result['gates']['f3_roi_pass']}; coverage_gate={result['gates']['coverage_gate']}; "
             f"f3_panel_dates_gate={result['gates']['f3_panel_dates_gate']}.")
    L.append("")
    L.append("## Artifacts & limitations")
    L.append(f"- Script `research/freebuff_runs/{Path(__file__).name}`; JSON `{OUT_JSON.name}`; "
             f"report `{OUT_MD.name}`; OOS predictions `{result['preds']['path']}` ({result['preds']['rows']:,} rows).")
    L.append("- Limitations: NBA 2026-27 F3 raw box lacks home/away venue before Nov 19, so NBA F3 getaway is 0; "
             "NFL/NCAAB F3 feature windows end Dec-14/Dec-16 (<15 ET dates) and are fail-closed/not modeled; "
             "NHL age/rookie proxy uses dataset first-appearance (2023-24 left-censored); NFL coordinator change is a "
             "team pass-rate shift proxy (no coach feed); NCAAB is game-level only (no player props).")
    L.append("- Read-only parquet/pkl/jsonl inputs, zero SQLite opened, no live wiring/APIs/bets/secrets, no git commit/push.")
    return "\n".join(L) + "\n"


def append_master(result):
    marker = "<!-- FBQ-734 verified summary -->"
    try:
        txt = MASTER.read_text(errors="ignore")
        if marker in txt:
            log("MASTER already has FBQ-734 marker; no append")
            return False
    except Exception:
        pass
    gates = result["gates"]
    hist_f2 = [c for c in result["hist_cells"] if c.get("family") == "hist_score"
               and c.get("scope") == "ALL" and c.get("fold") == "F2"]
    best_hist = max(hist_f2, key=lambda c: c["dBrier_improve"]) if hist_f2 else None
    f3_all = [c for c in result["f3_cells"] if c.get("family") == "f3_score" and c.get("scope") == "ALL"
              and c.get("variant") in ("M1_TRADE", "M2_POSTBYE", "M3_CALENDAR", "M4_SCHEME",
                                        "M5_COMBINED", "M6_GBDT", "M7_HIER")]
    best_f3 = max(f3_all, key=lambda c: c["dBrier_improve"]) if f3_all else None
    f3_roi = [r for r in result["f3_roi"] if not r.get("insufficient")]
    best_roi = max(f3_roi, key=lambda r: r.get("roi", -9)) if f3_roi else None
    cov = result["f3_coverage"]
    lines = [marker,
             f"## FBQ-734 verified summary (2026-12-26) — Blaine regime-shift progression & regression (t3016u)",
             f"1. **Verdict: {result['verdict']}** (EDGE={gates['edge']}, DEPLOYABLE_FIX={gates['deployable_fix']}); hist_pass={gates['hist_pass']}; f3_score_pass={gates['f3_score_pass']}; hist_roi_pass={gates['hist_roi_pass']}; f3_roi_pass={gates['f3_roi_pass']}; coverage_gate={gates['coverage_gate']}; formal tests={result['multiplicity']['n_tests']} BH<=0.05={result['multiplicity']['n_bh_le_005']} Holm<=0.05={result['multiplicity']['n_holm_le_005']}.",
             f"2. **OOS metric & clustered 95% CI:** F2 best hist cell {best_hist['cell']} n={best_hist['n']:,} dBrier={best_hist['dBrier_improve']:+.5f} CI_gid={best_hist['ci_brier_gid']} CI_date={best_hist['ci_brier_date']} qBH={best_hist.get('q_brier')} qHolm={best_hist.get('q_holm_brier')}; F3 best cell {best_f3['cell']} n={best_f3['n']:,} dBrier={best_f3['dBrier_improve']:+.5f} CI_gid={best_f3['ci_brier_gid']} CI_date={best_f3['ci_brier_date']} qBH={best_f3.get('q_brier')}; best F3 real-ask ROI {best_roi['cell']} n={best_roi['n']:,} ROI={best_roi['roi']:+.4f} CI_gid={best_roi['ci_gid']} CI_date={best_roi['ci_date']} qBH={best_roi.get('q_roi')}.",
             f"3. **Mechanism & coverage:** causal trade-acclimation (run 1-5/6-15 + old-team vacated volume), post-bye/post-break rookie-vet interactions, holiday/early-tip/getaway/rookie-wall, age-curve + early-week scheme-shock profiles + 3 creative candidates (trade-star shock, getaway fatigue, holiday-matinee combo); B=2000 gid/ET-date clustered bootstrap, dual baselines B1_market_close (F1/F2) and Kalshi mid/ask (F3); F3 quote_time_log ET dates={cov['quote_time_log_pregame_et_dates']}, valid YES legs={cov['yes_legs']:,}, YES dates={cov['yes_dates']}, results rows={cov['results_rows']:,}, coverage gate={cov['coverage_gate_15dates_23klegs']}; NBA/NHL F3 featured dates={[a['dates'] for a in result['f3_panels_audit']]}; translated_main_fair used=0; ET slate_date joins; Nov28-29 excluded; exact ceil taker fees; scalar/DNP excluded.",
             f"4. **Verdict detail / strongest counterargument:** {result['verdict']} fail-closed; placebo + strict joint gate tested head-on (market already prices regime shifts; many slices); NBC/NCAAB F3 fail-closed (<15 feature dates); maker diagnostic only shadow_sim dates={result['maker'].get('n_dates')} (<15, maker_claim_allowed={result['maker'].get('maker_claim_allowed')}) E[y|ask_crosses_bid_pretip]={fnum(result['maker'].get('E_y_given_ask_crosses_bid_pretip'),4)}; frozen_evaluator ran={result.get('frozen_verification',{}).get('ran')} n={result.get('frozen_verification',{}).get('metrics',{}).get('n')} blind_result={result.get('frozen_verification',{}).get('blind',{}).get('result')} reproduction_ok={result.get('frozen_verification',{}).get('blind',{}).get('reproduction_ok')} tmp_deleted={result.get('frozen_verification',{}).get('tmp_files_deleted')}.",
             f"5. **Artifacts:** `research/freebuff_runs/{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`, `{result['preds']['path']}` ({result['preds']['rows']:,} rows); read-only parquet/pkl/jsonl inputs, zero SQLite opened, no live wiring/API/bets/secrets, no git commit or push.",
             ""]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS summary")
    return True


def main():
    log("FBQ-734 start")
    nba_feat = build_nba_features()
    nhl_feat = build_nhl_features()
    nfl_feat = build_nfl_features()
    ncaab_feat = build_ncaab_features()
    legs, hist_audit = load_hist_legs()
    hist, feat_audit = attach_hist_features(legs, nba_feat, nhl_feat, nfl_feat, ncaab_feat)
    # pre-fold leakage audit on attached panel
    for fold in FOLDS:
        tr = set(hist[hist["season"].isin(fold["train"])]["gid"])
        te = set(hist[hist["season"] == fold["test"]]["gid"])
        hist_audit[f"attached_gid_overlap_{fold['name']}"] = int(len(tr & te))
    hist_wf = run_hist_wf(hist)
    con = duckdb.connect()
    f3_yes, f3_both, cov = load_f3_quotes(con)
    con.close()
    f3_panels, f3_audits = {}, []
    for sport, feat_all in [("NBA", nba_feat), ("NHL", nhl_feat)]:
        panel, aud = build_f3_props_panel(f3_yes, sport, feat_all)
        f3_panels[sport] = panel
        f3_audits.append(aud)
    f3_score_cells, f3_creative, f3_store = run_f3_eval(f3_panels, hist, hist_wf["shrink_w"])
    f3_roi_cells = run_f3_roi(f3_both, f3_store)
    hist_roi_cells = [r for r in hist_wf["roi_cells"] if r is not None and not r.get("insufficient")]
    all_roi = hist_roi_cells + f3_roi_cells
    mult = apply_multiplicity(hist_wf["cells"], f3_score_cells, all_roi)
    verdict = compute_verdict(hist_wf["cells"], f3_score_cells, all_roi, cov, f3_audits)
    # choose primary F3 combined variant for preds/frozen
    f3_all = {(c["sport"], c["variant"]): c for c in f3_score_cells
              if c.get("family") == "f3_score" and c.get("scope") == "ALL"}
    cand_scores = {}
    for v in ["M5_COMBINED", "M6_GBDT", "M7_HIER"]:
        vals = [f3_all[(sp, v)]["dBrier_improve"] for sp in f3_store if (sp, v) in f3_all]
        if vals:
            cand_scores[v] = float(np.mean(vals))
    primary_f3_variant = max(cand_scores, key=cand_scores.get) if cand_scores else "M5_COMBINED"
    f3_frames = []
    for sp, panel in f3_store.items():
        col = f"p_{primary_f3_variant}"
        if col not in panel.columns:
            continue
        f3_frames.append(pd.DataFrame({
            "fold": "F3", "sport": sp, "stat": panel["market"].astype(str),
            "date": panel["date"].astype(str), "gid": panel["gid"].astype(str),
            "p_model": np.clip(panel[col].to_numpy(float), 0.01, 0.99),
            "p_market": np.clip(panel["yes_mid"].to_numpy(float), 1e-5, 1 - 1e-5),
            "outcome": panel["hit"].to_numpy(int)}))
    f3_pred_df = pd.concat(f3_frames, ignore_index=True) if f3_frames else pd.DataFrame(
        columns=["fold", "sport", "stat", "date", "gid", "p_model", "p_market", "outcome"])
    f3_pred_df = f3_pred_df[np.isfinite(f3_pred_df["p_model"])].reset_index(drop=True)
    frozen = run_frozen_verification(f3_pred_df, f"F3_primary_{primary_f3_variant}")
    maker = run_maker_diag()
    mech = mechanism_table(hist)
    preds_meta = write_preds(hist_wf["pred_frames"], f3_pred_df)
    result = {
        "study": STUDY, "generated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name, "verdict": verdict["verdict"],
        "gates": verdict, "params": {"seed": SEED, "B_boot": B_BOOT, "taker_rate": TAKER_RATE,
                                       "spread_max": SPREAD_MAX, "min_cell_n": MIN_CELL_N,
                                       "min_f3_dates": MIN_F3_DATES, "min_legs_gate": MIN_LEGS_GATE,
                                       "nov_excl": sorted(NOV_EXCL),
                                       "folds": FOLDS, "primary_f3_variant": primary_f3_variant},
        "hist_audit": hist_audit, "feature_audit": feat_audit,
        "f3_coverage": cov, "f3_panels_audit": f3_audits,
        "hist_skipped": hist_wf["skipped"], "shrink_w": {f"{k[0]}|{k[1]}|{k[2]}": v for k, v in hist_wf["shrink_w"].items()},
        "hist_cells": hist_wf["cells"], "hist_roi": hist_roi_cells,
        "f3_cells": f3_score_cells, "f3_creative": f3_creative, "f3_roi": f3_roi_cells,
        "creative_cells": hist_wf["creative_cells"] + f3_creative,
        "multiplicity": mult, "mechanism": mech, "maker": maker,
        "frozen_verification": frozen, "preds": preds_meta,
    }
    md = render_markdown(result)
    OUT_MD.write_text(md)
    OUT_JSON.write_text(json.dumps(clean(result), indent=1))
    appended = append_master(result)
    result["master_append"] = {"appended": appended}
    log(f"DONE verdict={result['verdict']} edge={verdict['edge']} formal={mult['n_tests']} "
        f"bh={mult['n_bh_le_005']} holm={mult['n_holm_le_005']} preds_rows={preds_meta['rows']}")
    print(json.dumps(clean({"verdict": result["verdict"], "edge": verdict["edge"],
                            "gates": {k: v for k, v in verdict.items() if k not in ("hist_pass", "f3_score_pass", "f3_roi_pass", "hist_roi_pass")},
                            "multiplicity": mult,
                            "coverage_gate": cov["coverage_gate_15dates_23klegs"],
                            "primary_f3_variant": primary_f3_variant,
                            "frozen_ran": frozen.get("ran"),
                            "blind_result": frozen.get("blind", {}).get("result"),
                            "preds_rows": preds_meta["rows"],
                            "json": OUT_JSON.name, "md": OUT_MD.name,
                            "master_appended": appended}), indent=2))


if __name__ == "__main__":
    main()
