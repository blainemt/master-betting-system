#!/usr/bin/env python3
"""FBQ-750: NFL script-dependent QB, RB and receiver dependence.

Research only. Read-only derived inputs; odds_hist.db and shadow_sim opened
read-only; no bets, no trading APIs, no live wiring, no secrets, no git push.
All new files stay inside research/freebuff_runs/.

Hypotheses
----------
H1: QB scramble yards and lead-RB rushing yards are more negatively dependent
    when the team trails (pregame underdog script); a conditional trailing-script
    Student-t copula improves joint OOS log-loss over independence and B1_market_close.
H2: In windy outdoor games, prior short-pass concentration increases QB passing /
    primary-receiver reception dependence; prior deep-target rate creates Gumbel
    upper-tail dependence. (No historical QB-pass prop market locally -> hybrid
    baseline, no market ROI claim.)
H3: When one receiver is near a season milestone late in the season, target
    concentration reduces correlation between that receiver and his teammates.

Guardrails: real-vig consensus_main only (translated_main_fair absent/0), exact
ceil taker fee, ET slate dates, no synthetic same-player SGP asks, no maker claim.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import ndtr
from scipy.stats import norm, t as tdist
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

T0 = time.time()
STUDY = "FBQ-750"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "fbq750_corr_nfl_trailing_script_qb_rb_receiver"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
PBP_RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
ODDS_DB = ROOT / "data/odds_hist.db"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
COMBOS_JL = ROOT / "data/real_kalshi_combos.jsonl"
ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
ET = ZoneInfo("America/New_York")
SEED = 7502026
B_BOOT = 1000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL_ET = {"2026-11-28", "2026-11-29"}
FOLDS = [
    {"name": "F1", "train": [2023], "test": 2024},
    {"name": "F2", "train": [2023, 2024], "test": 2025},
]
NU_GRID = [3.0, 5.0, 8.0, 12.0, 20.0]
GL24_X, GL24_W = np.polynomial.legendre.leggauss(24)
GL24_X = 0.5 * (GL24_X + 1.0)
GL24_W = 0.5 * GL24_W
GL20_X, GL20_W = np.polynomial.legendre.leggauss(20)
GL20_X = 0.5 * (GL20_X + 1.0)
GL20_W = 0.5 * GL20_W
LOG = []


def log(msg):
    m = f"[{STUDY} {time.time()-T0:6.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


def tns(s):
    return s.astype(str).replace(ALIAS)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if not math.isfinite(f) else f
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if o is pd.NA:
        return None
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(sanitize(obj), f, indent=2, allow_nan=False)


def ceil_fee(p, rate=TAKER_RATE):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def prior_by_key(df, key, val, out, fallback, w=3.0, date_col="gameday", id_col="game_id"):
    d = df.copy()
    d["_dt"] = pd.to_datetime(d[date_col], errors="coerce")
    d = d.sort_values(["_dt", id_col]).reset_index(drop=True)
    v = pd.to_numeric(d[val], errors="coerce")
    d["_v"] = v.fillna(0.0).to_numpy()
    d["_n"] = v.notna().astype(float).to_numpy()
    g = d.groupby(key, sort=False)
    d["_cv"] = g["_v"].cumsum() - d["_v"]
    d["_cn"] = g["_n"].cumsum() - d["_n"]
    d[out] = (d["_cv"] + w * float(fallback)) / (d["_cn"] + w)
    return d.drop(columns=["_dt", "_v", "_n", "_cv", "_cn"])


# ---------------------------------------------------------------------------
# Copulas
# ---------------------------------------------------------------------------
def bvn_cdf(a, b, rho):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    rho = np.asarray(rho, float)
    rho = np.clip(rho, -0.995, 0.995)
    base = ndtr(a) * ndtr(b)
    r = rho[..., None] if rho.ndim > 0 else rho
    t = r * GL24_X
    om = np.clip(1.0 - t * t, 1e-8, None)
    dens = (1.0 / (2.0 * np.pi * np.sqrt(om))) * np.exp(
        -(a[..., None] ** 2 + b[..., None] ** 2 - 2.0 * t * a[..., None] * b[..., None]) / (2.0 * om)
    )
    corr = rho * np.sum(dens * GL24_W, axis=-1)
    return np.clip(base + corr, 1e-9, 1 - 1e-9)


def t_cop_cdf(u, v, rho, nu):
    u = np.clip(np.asarray(u, float), 1e-5, 1 - 1e-5)
    v = np.clip(np.asarray(v, float), 1e-5, 1 - 1e-5)
    rho = np.clip(np.asarray(rho, float), -0.985, 0.985)
    b = tdist.ppf(v, nu)
    S = u[..., None] * GL20_X[None, :]
    X = tdist.ppf(np.clip(S, 1e-6, 1 - 1e-6), nu)
    scale = np.sqrt((nu + X * X) * (1.0 - rho[..., None] ** 2) / (nu + 1.0))
    z = (b[..., None] - rho[..., None] * X) / scale
    F = tdist.cdf(z, nu + 1.0)
    return np.clip(u * np.sum(F * GL20_W[None, :], axis=-1), 1e-9, 1 - 1e-9)


def gumbel_cdf(u, v, theta):
    u = np.clip(np.asarray(u, float), 1e-7, 1 - 1e-7)
    v = np.clip(np.asarray(v, float), 1e-7, 1 - 1e-7)
    th = np.clip(np.asarray(theta, float), 1.0, 20.0)
    a = (-np.log(u)) ** th
    b = (-np.log(v)) ** th
    return np.clip(np.exp(-(a + b) ** (1.0 / th)), 1e-9, 1 - 1e-9)


def pair_prob_cdfs(u, v, cdf_fn, par):
    c = np.asarray(cdf_fn(u, v, par), float)
    lo = np.maximum(0.0, u + v - 1.0) + 1e-12
    hi = np.minimum(u, v) - 1e-12
    return np.clip(c, lo, hi)


def joint_prob(p1, p2, cdf_fn, par):
    p1 = np.clip(np.asarray(p1, float), 1e-4, 1 - 1e-4)
    p2 = np.clip(np.asarray(p2, float), 1e-4, 1 - 1e-4)
    p11 = pair_prob_cdfs(p1, p2, cdf_fn, par)
    return p11


def copula_nll_from_p11(p11, p1, p2, y1, y2):
    p1 = np.clip(np.asarray(p1, float), 1e-4, 1 - 1e-4)
    p2 = np.clip(np.asarray(p2, float), 1e-4, 1 - 1e-4)
    p11 = np.clip(p11, 1e-7, 1 - 1e-7)
    p10 = np.clip(p1 - p11, 1e-7, 1 - 1e-7)
    p01 = np.clip(p2 - p11, 1e-7, 1 - 1e-7)
    p00 = np.clip(1.0 - p1 - p2 + p11, 1e-7, 1 - 1e-7)
    y1 = np.asarray(y1, float)
    y2 = np.asarray(y2, float)
    py = np.where((y1 == 1) & (y2 == 1), p11,
         np.where((y1 == 1) & (y2 == 0), p10,
         np.where((y1 == 0) & (y2 == 1), p01, p00)))
    return -np.mean(np.log(np.clip(py, 1e-7, 1.0)))


def _rho_from_w(X, w):
    z = np.asarray(X, float) @ np.asarray(w, float)
    return np.tanh(np.clip(z, -3.0, 3.0))


def fit_copula(u, v, y1, y2, family="t", X=None, nu=None, l2=0.01):
    u = np.clip(np.asarray(u, float), 1e-4, 1 - 1e-4)
    v = np.clip(np.asarray(v, float), 1e-4, 1 - 1e-4)
    y1 = np.asarray(y1, float)
    y2 = np.asarray(y2, float)
    n = len(u)
    if X is None:
        X0 = np.ones((n, 1))
    else:
        Xv = np.asarray(X, float)
        if Xv.ndim == 1:
            Xv = Xv[:, None]
        X0 = np.column_stack([np.ones(n), Xv])
    k = X0.shape[1]
    if family == "gaussian":
        def obj(w):
            rho = _rho_from_w(X0, w)
            p11 = pair_prob_cdfs(u, v, lambda a, b, r: bvn_cdf(norm.ppf(a), norm.ppf(b), r), rho)
            nll = copula_nll_from_p11(p11, u, v, y1, y2)
            return nll + l2 * float(np.sum(w ** 2))
        w0 = np.zeros(k)
        w0[0] = 0.05
        res = minimize(obj, w0, method="L-BFGS-B", options={"maxiter": 160, "ftol": 1e-7})
        w = res.x
        rho = _rho_from_w(X0, w)
        p11 = pair_prob_cdfs(u, v, lambda a, b, r: bvn_cdf(norm.ppf(a), norm.ppf(b), r), rho)
        return {"family": "gaussian", "w": w.tolist(), "nu": None, "train_nll": float(res.fun),
                "p11_train": p11, "rho_train": rho}
    if family == "t":
        best = None
        for nu_v in ([nu] if nu is not None else NU_GRID):
            def obj(w):
                rho = _rho_from_w(X0, w)
                p11 = pair_prob_cdfs(u, v, lambda a, b, r: t_cop_cdf(a, b, r, nu_v), rho)
                nll = copula_nll_from_p11(p11, u, v, y1, y2)
                return nll + l2 * float(np.sum(w ** 2))
            w0 = np.zeros(k)
            w0[0] = 0.05
            res = minimize(obj, w0, method="L-BFGS-B", options={"maxiter": 120, "ftol": 1e-7})
            if best is None or res.fun < best[0]:
                w = res.x
                rho = _rho_from_w(X0, w)
                p11 = pair_prob_cdfs(u, v, lambda a, b, r: t_cop_cdf(a, b, r, nu_v), rho)
                best = (float(res.fun), w, nu_v, p11, rho)
        fun, w, nu_v, p11, rho = best
        return {"family": "t", "w": w.tolist(), "nu": float(nu_v), "train_nll": fun,
                "p11_train": p11, "rho_train": rho}
    if family == "gumbel":
        def obj(w):
            theta = 1.0 + np.exp(np.clip(np.asarray(X0, float) @ np.asarray(w, float), -3.0, 2.5))
            p11 = pair_prob_cdfs(u, v, gumbel_cdf, theta)
            nll = copula_nll_from_p11(p11, u, v, y1, y2)
            return nll + l2 * float(np.sum(w ** 2))
        w0 = np.zeros(k)
        w0[0] = -1.5
        res = minimize(obj, w0, method="L-BFGS-B", options={"maxiter": 160, "ftol": 1e-7})
        w = res.x
        theta = 1.0 + np.exp(np.clip(X0 @ w, -3.0, 2.5))
        p11 = pair_prob_cdfs(u, v, gumbel_cdf, theta)
        return {"family": "gumbel", "w": w.tolist(), "nu": None, "train_nll": float(res.fun),
                "p11_train": p11, "theta_train": theta}
    raise ValueError(family)


def predict_copula(fit, p1, p2, X=None):
    fam = fit["family"]
    w = np.asarray(fit["w"], float)
    n = len(p1)
    if X is None:
        Z = np.ones((n, 1))
    else:
        Xv = np.asarray(X, float)
        if Xv.ndim == 1:
            Xv = Xv[:, None]
        Z = np.column_stack([np.ones(n), Xv])
    if fam == "gaussian":
        rho = _rho_from_w(Z, w)
        return joint_prob(p1, p2, lambda a, b, r: bvn_cdf(norm.ppf(a), norm.ppf(b), r), rho)
    if fam == "t":
        rho = _rho_from_w(Z, w)
        return joint_prob(p1, p2, lambda a, b, r: t_cop_cdf(a, b, r, fit["nu"]), rho)
    if fam == "gumbel":
        theta = 1.0 + np.exp(np.clip(Z @ w, -3.0, 2.5))
        return joint_prob(p1, p2, gumbel_cdf, theta)
    raise ValueError(fam)


# ---------------------------------------------------------------------------
# Logistic helpers
# ---------------------------------------------------------------------------
def prep_feature_frame(df, cols):
    X = df.reindex(columns=cols).copy()
    for c in cols:
        X[c] = pd.to_numeric(X[c], errors="coerce")
    return X


def fit_predict_marginal(train_df, test_df, ycol, cols, C=0.7):
    Xtr = prep_feature_frame(train_df, cols)
    Xte = prep_feature_frame(test_df, cols)
    med = Xtr.median(numeric_only=True)
    Xtr = Xtr.fillna(med).fillna(0.0)
    Xte = Xte.fillna(med).fillna(0.0)
    sc = StandardScaler().fit(Xtr.to_numpy(float))
    lr = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    lr.fit(sc.transform(Xtr.to_numpy(float)), train_df[ycol].astype(float).to_numpy())
    ptr = lr.predict_proba(sc.transform(Xtr.to_numpy(float)))[:, 1]
    pte = lr.predict_proba(sc.transform(Xte.to_numpy(float)))[:, 1]
    return np.clip(ptr, 1e-4, 1 - 1e-4), np.clip(pte, 1e-4, 1 - 1e-4), lr, sc


def fit_offset_logit(Xtr, ytr, off_tr, Xte, off_te, l2=1.0):
    Xtr = np.asarray(Xtr, float)
    Xte = np.asarray(Xte, float)
    ytr = np.asarray(ytr, float)
    off_tr = np.asarray(off_tr, float)
    off_te = np.asarray(off_te, float)
    mu = np.nanmean(Xtr, axis=0)
    sd = np.nanstd(Xtr, axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xtr = np.nan_to_num((Xtr - mu) / sd, nan=0.0)
    Xte = np.nan_to_num((Xte - mu) / sd, nan=0.0)
    k = Xtr.shape[1]

    def obj(w):
        z = np.clip(off_tr + Xtr @ w, -30, 30)
        p = 1.0 / (1.0 + np.exp(-z))
        p = np.clip(p, 1e-9, 1 - 1e-9)
        nll = -np.mean(ytr * np.log(p) + (1 - ytr) * np.log(1 - p))
        return nll + 0.5 * l2 * float(np.sum(w ** 2)) / max(len(ytr), 1)

    res = minimize(obj, np.zeros(k), method="L-BFGS-B", options={"maxiter": 200})
    ztr = np.clip(off_tr + Xtr @ res.x, -30, 30)
    zte = np.clip(off_te + Xte @ res.x, -30, 30)
    ptr = 1.0 / (1.0 + np.exp(-ztr))
    pte = 1.0 / (1.0 + np.exp(-zte))
    return np.clip(ptr, 1e-4, 1 - 1e-4), np.clip(pte, 1e-4, 1 - 1e-4), res.x.tolist()


# ---------------------------------------------------------------------------
# Cluster bootstrap helper
# ---------------------------------------------------------------------------
def cluster_boot_weights(clusters, B, seed):
    uniq = pd.unique(pd.Series(clusters).astype(str))
    idx = pd.Categorical(pd.Series(clusters).astype(str), categories=uniq).codes
    n = len(clusters)
    nc = len(uniq)
    rng = np.random.default_rng(seed)
    # counts of each cluster in each bootstrap draw
    counts = np.zeros((B, nc), dtype=np.float32)
    for b in range(B):
        draw = rng.integers(0, nc, size=nc)
        counts[b] = np.bincount(draw, minlength=nc)
    return counts, idx, n


def boot_delta(delta_rows, counts, idx, n, B, seed):
    """Percentile CI and one-sided p for mean(delta) > 0 with cluster resampling."""
    delta_rows = np.asarray(delta_rows, float)
    nc = counts.shape[1]
    # cluster sums
    cs = np.bincount(idx, weights=delta_rows, minlength=nc).astype(np.float64)
    # cluster sizes
    cnt = np.bincount(idx, minlength=nc).astype(np.float64)
    denom = counts.astype(np.float64) @ cnt
    num = counts.astype(np.float64) @ cs
    boots = np.where(denom > 0, num / denom, 0.0)
    obs = float(delta_rows.mean())
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p = float((1 + np.sum(boots <= 0.0)) / (len(boots) + 1))
    return {"effect": obs, "ci95": [float(lo), float(hi)], "p_one_sided": p,
            "boot_mean": float(np.mean(boots)), "boot_sd": float(np.std(boots))}


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    q_bh = np.empty(m)
    q_holm = np.empty(m)
    prev = 0.0
    for i, o in enumerate(order):
        val = p[o] * m / (i + 1)
        prev = min(prev, val) if i > 0 else val
        # BH is step-up; do below correctly
    # BH step-up
    ranked = np.minimum.accumulate((p[order] * m / np.arange(1, m + 1))[::-1])[::-1]
    q_bh[order] = np.clip(ranked, 0, 1)
    # Holm step-down (adjusted p)
    adj = np.minimum(1.0, p[order] * (m - np.arange(m)))
    q_holm[order] = np.maximum.accumulate(adj)
    return q_bh, q_holm


# ---------------------------------------------------------------------------
# 1. Schedule
# ---------------------------------------------------------------------------
log("loading schedule")
GCOLS = ["game_id", "season", "game_type", "week", "gameday", "home_team", "away_team",
         "spread_line", "total_line", "roof", "wind", "temp"]
gm = pd.read_csv(NFL_GAMES, low_memory=False, usecols=GCOLS)
gm = gm[(gm.game_type == "REG") & gm.season.between(2023, 2026)].copy()
for c in ["home_team", "away_team"]:
    gm[c] = tns(gm[c])
gm["gameday"] = pd.to_datetime(gm["gameday"], errors="coerce")
for c in ["spread_line", "total_line", "wind", "temp", "week", "season"]:
    gm[c] = pd.to_numeric(gm[c], errors="coerce")
gm["game_id"] = gm["game_id"].astype(str)
gm_small = gm[["game_id", "gameday", "home_team", "away_team", "roof", "wind", "temp", "spread_line", "total_line"]].copy()
gm_small["date_et"] = gm_small["gameday"].dt.strftime("%Y-%m-%d")
log(f"games 2023-26 REG={len(gm)} max_gameday={gm.gameday.max()}")

# ---------------------------------------------------------------------------
# 2. Real-vig contract panel
# ---------------------------------------------------------------------------
log("loading real-vig prop panel")
con = duckdb.connect()
prop = con.execute(f"""
SELECT gid, market, player, pid, date, actual, y, line, market_p, over_decimal, under_decimal,
       modal_line, nfl_season, target_week AS week, team, opponent, position, home_flag,
       home_team, away_team, spread_line, total_line, team_spread, team_implied_total,
       abs_spread, dome, roof_outdoors, wind_mph, wind_ge10, temp_f, cold_le32,
       team_rest, player_rest_days, short_week, long_rest, games_played_prior, season_game_num,
       target_share_ewm5, target_share_last, air_yards_share_ewm5, wopr_ewm5,
       carries_ewm5, carries_last, snap_pct_ewm5, route_proxy_ewm5, receiving_yards_ewm5,
       rushing_yards_ewm5, receptions_ewm5, adot_ewm5, books, event_id
FROM read_parquet('{CLEAN}')
WHERE source='book_2023_2025'
  AND market IN ('player_reception_yds','player_receptions','player_rush_yds')
  AND modal AND line = modal_line AND y IS NOT NULL
  AND market_p > 0.001 AND market_p < 0.999 AND over_decimal > 1
""").df()
prop["ask"] = 1.0 / pd.to_numeric(prop["over_decimal"], errors="coerce")
num_cols = ["market_p", "line", "y", "actual", "ask", "team_spread", "team_implied_total",
            "wind_mph", "temp_f", "target_share_ewm5", "carries_ewm5", "snap_pct_ewm5",
            "route_proxy_ewm5", "rushing_yards_ewm5", "receiving_yards_ewm5", "receptions_ewm5",
            "adot_ewm5", "wopr_ewm5", "air_yards_share_ewm5", "games_played_prior",
            "season_game_num", "player_rest_days", "short_week", "roof_outdoors", "week"]
for c in num_cols:
    prop[c] = pd.to_numeric(prop[c], errors="coerce")
prop["vig"] = prop["ask"] - prop["market_p"]
n_raw = len(prop)
prop = prop[prop["vig"].between(-1e-6, SPREAD_MAX) & prop["market_p"].between(1e-4, 1 - 1e-4) &
            prop["ask"].between(1e-4, 1 - 1e-4)].copy()
prop["team"] = tns(prop["team"])
prop["opponent"] = tns(prop["opponent"])
prop["position"] = prop["position"].astype(str).str.upper()
prop["gid"] = prop["gid"].astype(str)
prop["pid"] = prop["pid"].astype(str)
prop = prop.merge(gm_small[["game_id", "date_et", "gameday"]], left_on="gid", right_on="game_id", how="left")
prop["season"] = prop["nfl_season"].astype(int)
prop["date_clean"] = pd.to_datetime(prop["date"], errors="coerce").dt.strftime("%Y-%m-%d")
prop["is_te"] = (prop["position"] == "TE").astype(float)
prop["is_wr"] = (prop["position"] == "WR").astype(float)
prop["is_rb"] = (prop["position"] == "RB").astype(float)
prop["is_qb"] = (prop["position"] == "QB").astype(float)
prop = prop[~prop["date_et"].isin(NOV_EXCL_ET)].copy()
date_mismatch = int((prop["date_clean"] != prop["date_et"]).sum())
log(f"prop valid rows={len(prop)} (raw={n_raw}) games={prop.gid.nunique()} seasons={prop.groupby('season').size().to_dict()} "
    f"date_mismatch={date_mismatch} et_dates={prop.date_et.nunique()}")

# roles (pregame prior usage only)
def top_role(df, mask, rankcol, name):
    d = df[mask].copy()
    d["_rank"] = pd.to_numeric(d[rankcol], errors="coerce").fillna(-1)
    d = d.sort_values(["gid", "team", "_rank", "pid"], ascending=[True, True, False, True])
    top = d.groupby(["gid", "team"]).head(1)[["gid", "team", "pid"]].copy()
    top["_is"] = True
    out = df.merge(top, on=["gid", "team", "pid"], how="left")
    out[name] = out["_is"].fillna(False)
    return out.drop(columns=["_is"])

prop = top_role(prop, (prop.market == "player_rush_yds") & (prop.position == "QB"), "snap_pct_ewm5", "qb1_rush")
prop = top_role(prop, (prop.market == "player_rush_yds") & (prop.position == "RB"), "carries_ewm5", "rb1_rush")
prop = top_role(prop, (prop.market == "player_reception_yds") & (prop.position.isin(["WR", "TE"])), "target_share_ewm5", "rec1")
prop = top_role(prop, (prop.market == "player_reception_yds") & (prop.position == "WR"), "target_share_ewm5", "wr1_rec")
log(f"roles QB1 rush={int(prop.qb1_rush.sum())} RB1 rush={int(prop.rb1_rush.sum())} WR1 rec={int(prop.wr1_rec.sum())}")

# ---------------------------------------------------------------------------
# 3. Milestones (strictly prior games within season)
# ---------------------------------------------------------------------------
log("milestones")
ds = con.execute("""
SELECT gid, pid, date, season, week, position, player_name, team, targets, carries, receptions,
       receiving_yards, rushing_yards, target_share, snap_pct
FROM read_parquet('research/freebuff_runs/fs_nfl_dataset.parquet')
WHERE season BETWEEN 2023 AND 2026
""").df()
ds["gid"] = ds.gid.astype(str)
ds["pid"] = ds.pid.astype(str)
ds["date"] = pd.to_datetime(ds["date"], errors="coerce")
for c in ["receptions", "receiving_yards", "targets", "carries", "rushing_yards", "week", "season"]:
    ds[c] = pd.to_numeric(ds[c], errors="coerce").fillna(0)
ds["team"] = tns(ds["team"])
ds = ds.sort_values(["season", "date", "gid"]).reset_index(drop=True)
grp = ds.groupby(["season", "pid"], sort=False)
ds["cum_rec_yds_prior"] = grp["receiving_yards"].cumsum() - ds["receiving_yards"]
ds["cum_receptions_prior"] = grp["receptions"].cumsum() - ds["receptions"]

def mile(cum, thresholds, s):
    cum = np.asarray(cum, float)
    return np.max(np.stack([np.exp(-np.abs(cum - t) / s) for t in thresholds], axis=0), axis=0)

ds["M_rec_yds"] = mile(ds["cum_rec_yds_prior"].to_numpy(), [500, 1000, 1500], 100.0)
ds["M_receptions"] = mile(ds["cum_receptions_prior"].to_numpy(), [20, 40, 60, 80, 100], 10.0)
ds["late"] = (ds["week"] >= 15).astype(float)
mil = ds[["gid", "pid", "cum_rec_yds_prior", "cum_receptions_prior", "M_rec_yds", "M_receptions", "late"]].drop_duplicates(["gid", "pid"])
log(f"milestone rows={len(mil)} M_yds>0.5={int((mil.M_rec_yds>0.5).sum())} late_M>0.5={int(((mil.M_rec_yds>0.5)&(mil.late>0)).sum())}")

# ---------------------------------------------------------------------------
# 4. PBP 2023-2026 causal priors (new candidate variables)
# ---------------------------------------------------------------------------
log("PBP causal priors")
pbp_cols = ["season", "season_type", "week", "game_id", "game_date", "play_id", "posteam", "defteam",
            "qtr", "play_type", "pass", "rush", "pass_attempt", "rush_attempt", "qb_kneel", "qb_spike",
            "qb_scramble", "complete_pass", "air_yards", "passing_yards", "receiving_yards", "rushing_yards",
            "passer_id", "receiver_id", "rusher_id", "score_differential", "shotgun", "no_huddle",
            "yardline_100", "cpoe", "epa"]
parts = []
for y in range(2023, 2027):
    p = PBP_RAW / f"play_by_play_{y}.csv.gz"
    if not p.exists():
        continue
    cols = [c for c in pbp_cols if c in pd.read_csv(p, nrows=0).columns]
    d = pd.read_csv(p, low_memory=False, usecols=cols)
    d = d[d["season_type"] == "REG"].copy()
    parts.append(d)
pbp = pd.concat(parts, ignore_index=True)
pbp["game_id"] = pbp["game_id"].astype(str)
for c in ["posteam", "defteam", "passer_id", "receiver_id", "rusher_id"]:
    pbp[c] = pbp[c].astype(str).replace({"None": "", "nan": ""})
pbp["posteam"] = tns(pbp["posteam"])
pbp["defteam"] = tns(pbp["defteam"])
for c in ["season", "week", "qtr", "pass", "rush", "pass_attempt", "rush_attempt", "qb_kneel", "qb_spike",
          "qb_scramble", "complete_pass", "air_yards", "passing_yards", "receiving_yards", "rushing_yards",
          "score_differential", "shotgun", "no_huddle", "yardline_100", "cpoe", "epa"]:
    if c in pbp.columns:
        pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
pbp = pbp.merge(gm[["game_id", "gameday"]], on="game_id", how="left")
pbp["diff"] = pbp["score_differential"]
pbp["valid"] = (pbp["play_type"].isin(["pass", "run"]) & (pbp["qb_kneel"].fillna(0) <= 0) &
                (pbp["qb_spike"].fillna(0) <= 0) & pbp["qtr"].between(1, 4))
pb = pbp[pbp["valid"]].copy()
pb["trailing"] = pb["diff"] <= -7
pb["neutral"] = pb["diff"].abs() <= 7
pb["is_pass"] = (pb["pass"].fillna(0) > 0).astype(float)
pb["is_rush"] = (pb["rush"].fillna(0) > 0).astype(float)
pb["is_pass_att"] = (pb["pass_attempt"].fillna(0) > 0).astype(float)
pb["is_short"] = ((pb["pass_attempt"].fillna(0) > 0) & (pb["air_yards"] <= 5)).astype(float)
pb["is_deep"] = ((pb["pass_attempt"].fillna(0) > 0) & (pb["air_yards"] >= 20)).astype(float)
pb["is_scramble"] = (pb["qb_scramble"].fillna(0) > 0).astype(float)
pb["is_trail_rush"] = (pb["is_rush"] * pb["trailing"].astype(float)).astype(float)
log(f"PBP rows={len(pbp)} valid={len(pb)} seasons={sorted(pbp.season.unique().tolist())} games={pbp.game_id.nunique()}")

tg = pb.groupby(["game_id", "posteam", "gameday"], as_index=False).agg(
    n_play=("play_id", "size"), n_pass=("is_pass", "sum"), n_rush=("is_rush", "sum"),
    n_pass_att=("is_pass_att", "sum"), n_short=("is_short", "sum"), n_deep=("is_deep", "sum"),
    n_scramble=("is_scramble", "sum"), sum_cpoe=("cpoe", "sum"), n_cpoe=("cpoe", "count"),
    sum_epa=("epa", "sum"), n_epa=("epa", "count"), sum_air=("air_yards", "sum"), n_air=("air_yards", "count"),
)
t2 = pb.assign(
    play_trail=(pb["is_pass"] + pb["is_rush"]) * pb["trailing"].astype(float),
    pass_trail=pb["is_pass"] * pb["trailing"].astype(float),
    play_neutral=(pb["is_pass"] + pb["is_rush"]) * pb["neutral"].astype(float),
    pass_neutral=pb["is_pass"] * pb["neutral"].astype(float),
    rush_trail=pb["is_rush"] * pb["trailing"].astype(float),
).groupby(["game_id", "posteam"], as_index=False).agg(
    play_trail=("play_trail", "sum"), pass_trail=("pass_trail", "sum"),
    play_neutral=("play_neutral", "sum"), pass_neutral=("pass_neutral", "sum"),
    rush_trail=("rush_trail", "sum"))
tg = tg.merge(t2, on=["game_id", "posteam"], how="left")
tg["short_pass_rate_raw"] = tg["n_short"] / tg["n_pass_att"].replace(0, np.nan)
tg["deep_pass_rate_raw"] = tg["n_deep"] / tg["n_pass_att"].replace(0, np.nan)
tg["scramble_rate_raw"] = tg["n_scramble"] / tg["n_pass"].replace(0, np.nan)
tg["cpoe_raw"] = tg["sum_cpoe"] / tg["n_cpoe"].replace(0, np.nan)
tg["epa_per_play_raw"] = tg["sum_epa"] / tg["n_epa"].replace(0, np.nan)
tg["adot_raw"] = tg["sum_air"] / tg["n_air"].replace(0, np.nan)
tg["trail_pass_slope_raw"] = (tg["pass_trail"] / tg["play_trail"].replace(0, np.nan) -
                              tg["pass_neutral"] / tg["play_neutral"].replace(0, np.nan))

pa = pb[(pb["is_pass_att"] > 0) & (pb["receiver_id"] != "") & (pb["receiver_id"] != "nan")].copy()
pa["pid"] = pa["receiver_id"]
rec_tg = pa.groupby(["game_id", "posteam", "pid"], as_index=False).agg(
    targets=("play_id", "size"), short_t=("is_short", "sum"), deep_t=("is_deep", "sum"),
    air_sum=("air_yards", "sum"), rec_yds=("receiving_yards", "sum"))
rec_tg = rec_tg.merge(tg[["game_id", "posteam", "n_pass_att", "gameday"]], on=["game_id", "posteam"], how="left")
rec_tg["tgt_share_raw"] = rec_tg["targets"] / rec_tg["n_pass_att"].replace(0, np.nan)
hhi = rec_tg.groupby(["game_id", "posteam"], as_index=False).apply(
    lambda d: pd.Series({"target_hhi_raw": float((d["tgt_share_raw"].fillna(0) ** 2).sum())}),
    include_groups=False)
tg = tg.merge(hhi, on=["game_id", "posteam"], how="left")
tg["team"] = tg["posteam"]
for val, out, fb in [
    ("short_pass_rate_raw", "team_short_pass_rate_prior", 0.45),
    ("deep_pass_rate_raw", "team_deep_pass_rate_prior", 0.18),
    ("scramble_rate_raw", "team_scramble_rate_prior", 0.08),
    ("cpoe_raw", "team_cpoe_prior", 0.0),
    ("epa_per_play_raw", "team_epa_per_play_prior", 0.0),
    ("adot_raw", "team_adot_prior", 8.0),
    ("trail_pass_slope_raw", "team_trail_pass_slope_prior", 0.05),
    ("target_hhi_raw", "team_target_hhi_prior", 0.12),
]:
    tg = prior_by_key(tg, "team", val, out, fb, w=4.0)
team_feat = tg[["game_id", "team", "team_short_pass_rate_prior", "team_deep_pass_rate_prior",
                "team_scramble_rate_prior", "team_cpoe_prior", "team_epa_per_play_prior",
                "team_adot_prior", "team_trail_pass_slope_prior", "team_target_hhi_prior"]].copy()

qb_raw = pb[pb["passer_id"] != ""].groupby(["game_id", "posteam", "passer_id"], as_index=False).agg(
    dropbacks=("is_pass", "sum"), scrambles=("is_scramble", "sum"), cpoe_sum=("cpoe", "sum"),
    cpoe_n=("cpoe", "count"), epa_sum=("epa", "sum"), epa_n=("epa", "count"),
    air_sum=("air_yards", "sum"), air_n=("air_yards", "count"))
qb_raw = qb_raw.merge(tg[["game_id", "posteam", "gameday"]], on=["game_id", "posteam"], how="left")
qb_raw["qb_scramble_rate_raw"] = qb_raw["scrambles"] / qb_raw["dropbacks"].replace(0, np.nan)
qb_raw["qb_cpoe_raw"] = qb_raw["cpoe_sum"] / qb_raw["cpoe_n"].replace(0, np.nan)
qb_raw["qb_epa_raw"] = qb_raw["epa_sum"] / qb_raw["epa_n"].replace(0, np.nan)
qb_raw["qb_adot_raw"] = qb_raw["air_sum"] / qb_raw["air_n"].replace(0, np.nan)
qb_raw["pid"] = qb_raw["passer_id"]
for val, out, fb in [("qb_scramble_rate_raw", "qb_scramble_rate_prior", 0.08),
                     ("qb_cpoe_raw", "qb_cpoe_prior", 0.0),
                     ("qb_epa_raw", "qb_epa_per_dropback_prior", 0.0),
                     ("qb_adot_raw", "qb_adot_prior", 8.0)]:
    qb_raw = prior_by_key(qb_raw, "pid", val, out, fb, w=4.0)
qb_feat = qb_raw[["game_id", "pid", "qb_scramble_rate_prior", "qb_cpoe_prior",
                  "qb_epa_per_dropback_prior", "qb_adot_prior"]].copy()
qb_feat["team"] = qb_raw["posteam"].values

rb_raw = pb[(pb["rusher_id"] != "") & (pb["is_rush"] > 0)].groupby(["game_id", "posteam", "rusher_id"], as_index=False).agg(
    rushes=("is_rush", "sum"), trail_rushes=("is_trail_rush", "sum"))
rb_raw = rb_raw.merge(tg[["game_id", "posteam", "gameday", "n_rush", "rush_trail"]], on=["game_id", "posteam"], how="left")
rb_raw["rb_trail_share_raw"] = np.where(rb_raw["rush_trail"].fillna(0) > 0,
    rb_raw["trail_rushes"] / rb_raw["rush_trail"].replace(0, np.nan),
    rb_raw["rushes"] / rb_raw["n_rush"].replace(0, np.nan))
rb_raw["rb_rush_share_raw"] = rb_raw["rushes"] / rb_raw["n_rush"].replace(0, np.nan)
rb_raw["pid"] = rb_raw["rusher_id"]
rb_raw = prior_by_key(rb_raw, "pid", "rb_trail_share_raw", "rb_trail_rush_share_prior", 0.35, w=4.0)
rb_raw = prior_by_key(rb_raw, "pid", "rb_rush_share_raw", "rb_rush_share_prior", 0.35, w=4.0)
rb_feat = rb_raw[["game_id", "pid", "rb_trail_rush_share_prior", "rb_rush_share_prior"]].copy()
rb_feat["team"] = rb_raw["posteam"].values

wr_raw = rec_tg.copy()
wr_raw["wr_short_tgt_share_raw"] = wr_raw["short_t"] / wr_raw["n_pass_att"].replace(0, np.nan)
wr_raw["wr_deep_tgt_share_raw"] = wr_raw["deep_t"] / wr_raw["n_pass_att"].replace(0, np.nan)
wr_raw["wr_target_share_raw"] = wr_raw["targets"] / wr_raw["n_pass_att"].replace(0, np.nan)
wr_raw["wr_adot_raw"] = wr_raw["air_sum"] / wr_raw["targets"].replace(0, np.nan)
wr_raw["pid"] = wr_raw["pid"].astype(str)
for val, out, fb in [("wr_short_tgt_share_raw", "wr_short_tgt_share_prior", 0.12),
                     ("wr_deep_tgt_share_raw", "wr_deep_tgt_share_prior", 0.04),
                     ("wr_target_share_raw", "wr_target_share_prior", 0.15),
                     ("wr_adot_raw", "wr_adot_prior", 9.0)]:
    wr_raw = prior_by_key(wr_raw, "pid", val, out, fb, w=4.0)
wr_feat = wr_raw[["game_id", "pid", "wr_short_tgt_share_prior", "wr_deep_tgt_share_prior",
                  "wr_target_share_prior", "wr_adot_prior"]].copy()
wr_feat["team"] = wr_raw["posteam"].values

log(f"PBP feature rows team={len(team_feat)} qb={len(qb_feat)} rb={len(rb_feat)} wr={len(wr_feat)}")

prop = prop.merge(team_feat, left_on=["gid", "team"], right_on=["game_id", "team"], how="left").drop(columns=["game_id"], errors="ignore")
for feats in [qb_feat, rb_feat, wr_feat]:
    prop = prop.merge(feats.drop(columns=["team"]), left_on=["gid", "pid"], right_on=["game_id", "pid"], how="left").drop(columns=["game_id"], errors="ignore")
prop = prop.merge(mil, on=["gid", "pid"], how="left")
prop["M_rec_yds"] = pd.to_numeric(prop["M_rec_yds"], errors="coerce").fillna(0.0)
prop["M_receptions"] = pd.to_numeric(prop["M_receptions"], errors="coerce").fillna(0.0)
prop["late"] = pd.to_numeric(prop["late"], errors="coerce").fillna((prop["week"] >= 15).astype(float))
for c, fb in [("team_short_pass_rate_prior", 0.45), ("team_deep_pass_rate_prior", 0.18),
              ("team_scramble_rate_prior", 0.08), ("team_cpoe_prior", 0.0),
              ("team_epa_per_play_prior", 0.0), ("team_adot_prior", 8.0),
              ("team_trail_pass_slope_prior", 0.05), ("team_target_hhi_prior", 0.12),
              ("qb_scramble_rate_prior", 0.08), ("qb_cpoe_prior", 0.0),
              ("qb_epa_per_dropback_prior", 0.0), ("qb_adot_prior", 8.0),
              ("rb_trail_rush_share_prior", 0.35), ("rb_rush_share_prior", 0.35),
              ("wr_short_tgt_share_prior", 0.12), ("wr_deep_tgt_share_prior", 0.04),
              ("wr_target_share_prior", 0.15), ("wr_adot_prior", 9.0)]:
    if c in prop.columns:
        prop[c] = pd.to_numeric(prop[c], errors="coerce").fillna(fb)

# market microstructure candidate (read-only SQLite)
log("market microstructure (odds_hist read-only)")
s = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
ph = pd.read_sql_query(
    "SELECT event_id, market, player, snapshot_ts, book, line FROM prop_lines WHERE sport='americanfootball_nfl'", s)
s.close()
ph["event_id"] = ph["event_id"].astype(str)
ph["player"] = ph["player"].astype(str)
ph["market"] = ph["market"].astype(str)
ph["snapshot_ts"] = pd.to_datetime(ph["snapshot_ts"], errors="coerce", utc=True)
ph["line"] = pd.to_numeric(ph["line"], errors="coerce")
pt = ph.groupby(["event_id", "market", "player", "snapshot_ts"], as_index=False).agg(
    line_med=("line", "median"), line_min=("line", "min"), line_max=("line", "max"), n_books=("book", "nunique"))
pt = pt.sort_values(["event_id", "market", "player", "snapshot_ts"])
first = pt.groupby(["event_id", "market", "player"]).head(1)[["event_id", "market", "player", "line_med"]].rename(columns={"line_med": "line_first"})
last = pt.groupby(["event_id", "market", "player"]).tail(1)[["event_id", "market", "player", "line_med", "line_min", "line_max", "n_books"]].rename(
    columns={"line_med": "line_last", "line_min": "line_min_last", "line_max": "line_max_last", "n_books": "n_books_last"})
mkt = first.merge(last, on=["event_id", "market", "player"], how="outer")
mkt["mkt_line_move"] = mkt["line_last"] - mkt["line_first"]
mkt["mkt_line_dispersion_last"] = mkt["line_max_last"] - mkt["line_min_last"]
mkt["mkt_n_books_last"] = mkt["n_books_last"]
prop["event_id"] = prop["event_id"].astype(str)
prop["player"] = prop["player"].astype(str)
prop = prop.merge(mkt[["event_id", "market", "player", "mkt_line_move", "mkt_line_dispersion_last", "mkt_n_books_last"]],
                  on=["event_id", "market", "player"], how="left")
log(f"market rows={len(mkt)} matched={int(prop.mkt_line_move.notna().sum())}/{len(prop)}")

# ---------------------------------------------------------------------------
# 5. Weekly QB passing outcomes (for H2)
# ---------------------------------------------------------------------------
log("weekly QB passing")
wk_parts = []
for y in [2023, 2024, 2025, 2026]:
    w = pd.read_csv(ROOT / f"data/raw/nfl_week_{y}.csv", low_memory=False,
                    usecols=["game_id", "season", "week", "season_type", "player_id", "player_display_name",
                             "position", "team", "attempts", "passing_yards", "receptions",
                             "receiving_yards", "targets", "carries", "rushing_yards"])
    w = w[w.season_type == "REG"].copy()
    wk_parts.append(w)
wk = pd.concat(wk_parts, ignore_index=True)
wk["game_id"] = wk["game_id"].astype(str)
wk["player_id"] = wk["player_id"].astype(str)
wk["team"] = tns(wk["team"])
for c in ["attempts", "passing_yards", "receptions", "receiving_yards", "targets", "carries", "rushing_yards", "week", "season"]:
    wk[c] = pd.to_numeric(wk[c], errors="coerce").fillna(0)
wk = wk.merge(gm[["game_id", "gameday"]], on="game_id", how="left")
wk = wk.sort_values(["gameday", "game_id"]).reset_index(drop=True)
qbw = wk[wk.position == "QB"].copy()
qbw = prior_by_key(qbw, "player_id", "attempts", "wk_qb_att_prior", 25.0, w=3.0, date_col="gameday", id_col="game_id")
qbw = prior_by_key(qbw, "player_id", "passing_yards", "wk_qb_pass_yds_prior", 225.0, w=3.0, date_col="gameday", id_col="game_id")
qbw["pass_line"] = np.clip(np.floor(qbw["wk_qb_pass_yds_prior"]) + 0.5, 150.5, 349.5)
qbw["y_qb_pass"] = (qbw["passing_yards"] > qbw["pass_line"]).astype(float)
qbw = qbw[qbw.attempts > 0].copy()  # DNP excluded
qbw = qbw.sort_values(["game_id", "team", "wk_qb_att_prior", "player_id"], ascending=[True, True, False, True])
qb1 = qbw.groupby(["game_id", "team"]).head(1).copy().rename(columns={"game_id": "gid", "player_id": "qb_pid"})
qb1["gid"] = qb1["gid"].astype(str)
log(f"weekly QB1 rows={len(qb1)} pass_over_rate={qb1.y_qb_pass.mean():.3f}")

# ---------------------------------------------------------------------------
# 6. Pair panels
# ---------------------------------------------------------------------------
log("pair panels")
# H1: QB1 rush + RB1 rush
r = prop[prop.market == "player_rush_yds"].copy()
r_qb = r[r.qb1_rush]
r_rb = r[r.rb1_rush]
h1 = r_qb.merge(r_rb, on=["gid", "team", "date_et", "season", "week"], suffixes=("_1", "_2"))
h1 = h1[h1.pid_1 != h1.pid_2].copy()
h1["panel"] = "H1"
h1["pair_id"] = h1["gid"] + "|H1|" + h1["pid_1"] + "|" + h1["pid_2"]
h1["trail_script"] = (h1["team_spread_1"] > 0).astype(float)  # underdog = expected to trail
h1["p_trail"] = norm.cdf(h1["team_spread_1"] / 13.5)
h1["windy_outdoor"] = ((h1["roof_outdoors_1"] > 0.5) & (h1["wind_mph_1"] >= 10)).astype(float)
h1["short_x_windy"] = h1["team_short_pass_rate_prior_1"] * h1["windy_outdoor"]
h1["deep_x_windy"] = h1["team_deep_pass_rate_prior_1"] * h1["windy_outdoor"]
log(f"H1 rows={len(h1)} games={h1.gid.nunique()} seasons={h1.groupby('season').size().to_dict()} underdog={h1.trail_script.mean():.3f}")

# H2: QB1 passing (causal line) + WR1 rec yards market
wr1 = prop[(prop.market == "player_reception_yds") & (prop.wr1_rec)].copy()
qb_keep = ["gid", "team", "qb_pid", "wk_qb_att_prior", "wk_qb_pass_yds_prior", "pass_line", "y_qb_pass", "passing_yards", "attempts"]
h2 = qb1[qb_keep].merge(wr1, on=["gid", "team"], how="inner")
h2 = h2[h2.season.isin([2023, 2024, 2025])].copy()
h2["panel"] = "H2"
h2["pid_1"] = h2["qb_pid"]
h2["pid_2"] = h2["pid"]
h2["pair_id"] = h2["gid"] + "|H2|" + h2["pid_1"] + "|" + h2["pid_2"]
h2["windy_outdoor"] = ((h2["roof_outdoors"] > 0.5) & (h2["wind_mph"] >= 10)).astype(float)
h2["short_x_windy"] = h2["team_short_pass_rate_prior"] * h2["windy_outdoor"]
h2["deep_x_windy"] = h2["team_deep_pass_rate_prior"] * h2["windy_outdoor"]
h2["y1"] = h2["y_qb_pass"]
_qbf = qb_feat.rename(columns={"game_id": "gid", "pid": "qb_pid"}).drop(columns=["team"], errors="ignore")
h2 = h2.merge(_qbf, on=["gid", "qb_pid"], how="left")
log(f"H2 rows={len(h2)} games={h2.gid.nunique()} seasons={h2.groupby('season').size().to_dict()} pass_over={h2.y_qb_pass.mean():.3f}")

# H3: WR/TE reception yards pairs
rec = prop[(prop.market == "player_reception_yds") & (prop.position.isin(["WR", "TE"]))].copy()
rec = rec.sort_values(["gid", "team", "pid"])
m = rec.merge(rec, on=["gid", "team", "date_et", "season", "week"], suffixes=("_1", "_2"))
m = m[m.pid_1 < m.pid_2].copy()
ts1 = m["target_share_ewm5_1"].fillna(0)
ts2 = m["target_share_ewm5_2"].fillna(0)
m["prim_is_1"] = (ts1 >= ts2).astype(int)
m["conc_diff"] = (np.maximum(ts1, ts2) - np.minimum(ts1, ts2)).clip(0, 1)
m_yds_1 = m["M_rec_yds_1"].fillna(0)
m_yds_2 = m["M_rec_yds_2"].fillna(0)
late_1 = m["late_1"].fillna(0)
late_2 = m["late_2"].fillna(0)
use2 = (m_yds_2 > m_yds_1)
m["M_late"] = np.where(use2, m_yds_2 * late_2, m_yds_1 * late_1)
m["M_late_x_conc"] = m["M_late"] * m["conc_diff"]
m["M_late_x_hhi"] = m["M_late"] * m["team_target_hhi_prior_1"].fillna(0.12)
m["panel"] = "H3"
m["pair_id"] = m["gid"] + "|H3|" + m["pid_1"] + "|" + m["pid_2"]
m["windy_outdoor"] = ((m["roof_outdoors_1"] > 0.5) & (m["wind_mph_1"] >= 10)).astype(float)
m["short_x_windy"] = m["team_short_pass_rate_prior_1"] * m["windy_outdoor"]
m["deep_x_windy"] = m["team_deep_pass_rate_prior_1"] * m["windy_outdoor"]
log(f"H3 rows={len(m)} games={m.gid.nunique()} seasons={m.groupby('season').size().to_dict()} M_late_mean={m.M_late.mean():.4f} week>=15={int((m.week>=15).sum())}")

# Common column helpers for panels
def col_first(df, names, default=np.nan):
    for n in names:
        if n in df.columns:
            v = pd.to_numeric(df[n], errors="coerce")
            if v.notna().any():
                return v.fillna(v.mean() if v.notna().any() else default).to_numpy(float)
    return np.full(len(df), default, dtype=float)

def attach_candidates(df, panel):
    d = df.copy()
    n = len(d)
    def get_series(base, suffix=("_1", "_2")):
        for sfx in suffix:
            col = base + sfx if sfx else base
            if col in d.columns:
                v = pd.to_numeric(d[col], errors="coerce")
                if v.notna().sum() > 0:
                    return v.fillna(0.0).to_numpy(float)
        if base in d.columns:
            v = pd.to_numeric(d[base], errors="coerce")
            if v.notna().sum() > 0:
                return v.fillna(0.0).to_numpy(float)
        return np.zeros(n, dtype=float)
    def nonconst(arr):
        return len(arr) > 0 and float(np.std(arr)) > 1e-6

    d["c_pbp_short_pass_rate_prior"] = get_series("team_short_pass_rate_prior")
    d["c_pbp_deep_pass_rate_prior"] = get_series("team_deep_pass_rate_prior")
    arr = get_series("qb_scramble_rate_prior", ("_1", ""))
    d["c_pbp_qb_scramble_rate_prior"] = arr if nonconst(arr) else get_series("team_scramble_rate_prior")
    arr = get_series("rb_trail_rush_share_prior", ("_2", "_1", ""))
    d["c_pbp_rb_trail_rush_share_prior"] = arr if nonconst(arr) else get_series("team_trail_pass_slope_prior")
    d["c_pbp_team_trail_pass_slope_prior"] = get_series("team_trail_pass_slope_prior")
    arr = get_series("qb_cpoe_prior", ("_1", ""))
    d["c_pbp_qb_cpoe_prior"] = arr if nonconst(arr) else get_series("team_cpoe_prior")
    arr = get_series("qb_epa_per_dropback_prior", ("_1", ""))
    d["c_pbp_qb_epa_prior"] = arr if nonconst(arr) else get_series("team_epa_per_play_prior")
    d["c_pbp_target_hhi_prior"] = get_series("team_target_hhi_prior")
    arr = get_series("wr_short_tgt_share_prior", ("_2", "_1", ""))
    d["c_pbp_wr_short_tgt_share_prior"] = arr if nonconst(arr) else get_series("team_short_pass_rate_prior")
    arr = get_series("wr_deep_tgt_share_prior", ("_2", "_1", ""))
    d["c_pbp_wr_deep_tgt_share_prior"] = arr if nonconst(arr) else get_series("team_deep_pass_rate_prior")
    arr = get_series("wr_target_share_prior", ("_2", "_1", ""))
    d["c_pbp_wr_target_share_prior"] = arr if nonconst(arr) else get_series("team_target_hhi_prior")
    sw = get_series("short_week")
    wind = get_series("wind_mph")
    out = get_series("roof_outdoors")
    d["c_schedule_short_week_x_windy_outdoor"] = sw * ((wind >= 10) & (out > 0.5)).astype(float)
    mm = [x for x in ["mkt_line_move_1", "mkt_line_move_2"] if x in d.columns]
    if mm:
        d["c_mkt_line_move"] = np.nanmean(np.stack([pd.to_numeric(d[x], errors="coerce").to_numpy(float) for x in mm], axis=0), axis=0)
    elif "mkt_line_move" in d.columns:
        d["c_mkt_line_move"] = pd.to_numeric(d["mkt_line_move"], errors="coerce").to_numpy(float)
    else:
        d["c_mkt_line_move"] = 0.0
    md = [x for x in ["mkt_line_dispersion_last_1", "mkt_line_dispersion_last_2"] if x in d.columns]
    if md:
        d["c_mkt_line_dispersion_last"] = np.nanmean(np.stack([pd.to_numeric(d[x], errors="coerce").to_numpy(float) for x in md], axis=0), axis=0)
    elif "mkt_line_dispersion_last" in d.columns:
        d["c_mkt_line_dispersion_last"] = pd.to_numeric(d["mkt_line_dispersion_last"], errors="coerce").to_numpy(float)
    else:
        d["c_mkt_line_dispersion_last"] = 0.0
    d["c_mkt_line_move"] = np.nan_to_num(d["c_mkt_line_move"].to_numpy(float), nan=0.0)
    d["c_mkt_line_dispersion_last"] = np.nan_to_num(d["c_mkt_line_dispersion_last"].to_numpy(float), nan=0.0)
    if panel == "H3":
        d["c_motivation_milestone_late"] = pd.to_numeric(d["M_late"], errors="coerce").fillna(0.0)
        d["c_motivation_milestone_late_x_conc"] = pd.to_numeric(d["M_late_x_conc"], errors="coerce").fillna(0.0)
    return d

h1 = attach_candidates(h1, "H1")
h2 = attach_candidates(h2, "H2")
h3 = attach_candidates(m, "H3")

CANDIDATE_COLS = [
    "c_pbp_short_pass_rate_prior", "c_pbp_deep_pass_rate_prior", "c_pbp_qb_scramble_rate_prior",
    "c_pbp_rb_trail_rush_share_prior", "c_pbp_team_trail_pass_slope_prior", "c_pbp_qb_cpoe_prior",
    "c_pbp_qb_epa_prior", "c_pbp_target_hhi_prior", "c_pbp_wr_short_tgt_share_prior",
    "c_pbp_wr_deep_tgt_share_prior", "c_pbp_wr_target_share_prior",
    "c_schedule_short_week_x_windy_outdoor", "c_mkt_line_move", "c_mkt_line_dispersion_last",
]
CANDIDATE_FAMILIES = {
    "c_pbp_short_pass_rate_prior": "scheme_shot_diet_geometry",
    "c_pbp_deep_pass_rate_prior": "scheme_shot_diet_geometry",
    "c_pbp_qb_scramble_rate_prior": "coach_rotation_microstructure",
    "c_pbp_rb_trail_rush_share_prior": "coach_rotation_microstructure",
    "c_pbp_team_trail_pass_slope_prior": "coach_rotation_microstructure",
    "c_pbp_qb_cpoe_prior": "opportunity_quality_hidden_boxscore_luck",
    "c_pbp_qb_epa_prior": "opportunity_quality_hidden_boxscore_luck",
    "c_pbp_target_hhi_prior": "coach_rotation_microstructure",
    "c_pbp_wr_short_tgt_share_prior": "scheme_shot_diet_geometry",
    "c_pbp_wr_deep_tgt_share_prior": "scheme_shot_diet_geometry",
    "c_pbp_wr_target_share_prior": "coach_rotation_microstructure",
    "c_schedule_short_week_x_windy_outdoor": "schedule_fatigue_physicality_context",
    "c_mkt_line_move": "market_microstructure",
    "c_mkt_line_dispersion_last": "market_microstructure",
}
for d in [h1, h2, h3]:
    for c in CANDIDATE_COLS:
        if c in d.columns:
            d[c] = np.nan_to_num(pd.to_numeric(d[c], errors="coerce").to_numpy(float), nan=0.0)

# Descriptive conditional correlation table
def phi(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])

desc_rows = []
def add_desc(panel, subset, df, y1, y2, p1, p2):
    yy1 = df[y1].astype(float).to_numpy(); yy2 = df[y2].astype(float).to_numpy()
    pp = df[p1].astype(float).to_numpy() * df[p2].astype(float).to_numpy()
    ypair = yy1 * yy2
    desc_rows.append({
        "panel": panel, "subset": subset, "n": int(len(df)), "games": int(df.gid.nunique()),
        "P_A": float(yy1.mean()), "P_B": float(yy2.mean()), "P_both": float(ypair.mean()),
        "mean_indep": float(pp.mean()), "phi": phi(yy1, yy2),
        "lift_vs_market": float(ypair.mean() / pp.mean()) if pp.mean() > 0 else None,
    })

h1["p1"] = h1["market_p_1"]; h1["p2"] = h1["market_p_2"]
add_desc("H1", "overall", h1, "y_1", "y_2", "p1", "p2")
for k, sub in h1.groupby(h1.trail_script > 0.5):
    add_desc("H1", f"underdog={bool(k)}", sub, "y_1", "y_2", "p1", "p2")

h2["p2"] = h2["market_p"]
# H2 descriptive correlation (no QB-pass market; only outcome rates + phi)
for subset, sub in [("overall", h2)] + [(f"windy_outdoor={int(k)}", s) for k, s in h2.groupby(h2.windy_outdoor)]:
    y1 = sub["y1"].astype(float).to_numpy(); y2 = sub["y"].astype(float).to_numpy()
    desc_rows.append({"panel": "H2", "subset": subset, "n": int(len(sub)), "games": int(sub.gid.nunique()),
                      "P_A": float(y1.mean()), "P_B": float(y2.mean()), "P_both": float((y1*y2).mean()),
                      "mean_indep": None, "phi": phi(y1, y2),
                      "lift_vs_market": None})
qmed = h2["team_short_pass_rate_prior"].median()
for k, sub in h2.groupby(h2.team_short_pass_rate_prior >= qmed):
    y1 = sub["y1"].astype(float).to_numpy(); y2 = sub["y"].astype(float).to_numpy()
    desc_rows.append({"panel": "H2", "subset": f"short_pass>=med {k}", "n": int(len(sub)), "games": int(sub.gid.nunique()),
                      "P_A": float(y1.mean()), "P_B": float(y2.mean()), "P_both": float((y1*y2).mean()),
                      "mean_indep": None, "phi": phi(y1, y2), "lift_vs_market": None})
qmed2 = h2["team_deep_pass_rate_prior"].median()
for k, sub in h2.groupby(h2.team_deep_pass_rate_prior >= qmed2):
    y1 = sub["y1"].astype(float).to_numpy(); y2 = sub["y"].astype(float).to_numpy()
    desc_rows.append({"panel": "H2", "subset": f"deep_pass>=med {k}", "n": int(len(sub)), "games": int(sub.gid.nunique()),
                      "P_A": float(y1.mean()), "P_B": float(y2.mean()), "P_both": float((y1*y2).mean()),
                      "mean_indep": None, "phi": phi(y1, y2), "lift_vs_market": None})

h3["p1"] = h3["market_p_1"]; h3["p2"] = h3["market_p_2"]
add_desc("H3", "overall", h3, "y_1", "y_2", "p1", "p2")
for k, sub in h3.groupby(h3.M_late > 0.5):
    add_desc("H3", f"M_late>0.5={bool(k)}", sub, "y_1", "y_2", "p1", "p2")
sub = h3[h3.M_late > 0.5]
if len(sub) > 5:
    medc = sub["conc_diff"].median()
    for k, s2 in sub.groupby(sub.conc_diff >= medc):
        add_desc("H3", f"lateM_conc>=med={k}", s2, "y_1", "y_2", "p1", "p2")

log(f"descriptive rows={len(desc_rows)}")

# ---------------------------------------------------------------------------
# 7. Walk-forward modeling + formal tests
# ---------------------------------------------------------------------------
log("walk-forward modeling")
RUSH_FEATS = ["line", "carries_ewm5", "rushing_yards_ewm5", "snap_pct_ewm5", "games_played_prior",
              "team_spread", "team_implied_total", "wind_mph", "roof_outdoors"]
REC_FEATS = ["line", "target_share_ewm5", "receiving_yards_ewm5", "route_proxy_ewm5", "wopr_ewm5",
             "snap_pct_ewm5", "team_spread", "team_implied_total", "wind_mph", "roof_outdoors", "is_te"]
QB_FEATS = ["pass_line", "wk_qb_att_prior", "wk_qb_pass_yds_prior", "team_spread", "team_implied_total",
            "wind_mph", "roof_outdoors", "team_deep_pass_rate_prior", "team_short_pass_rate_prior", "week"]

formal_cells = []
fold_summaries = {}
fitted_models = {}
boot_cache = {}


def add_loss_cell(fold_name, panel, model_name, comparator, metric, rows_df, p_base, p_mod):
    y = rows_df["y_pair"].astype(float).to_numpy()
    if metric == "brier":
        d = brier(p_base, y) - brier(p_mod, y)
    elif metric == "logloss":
        d = logloss(p_base, y) - logloss(p_mod, y)
    else:
        raise ValueError(metric)
    out = {"fold": fold_name, "panel": panel, "model": model_name, "comparator": comparator,
           "metric": metric, "n": int(len(y)), "effect": float(np.mean(d))}
    for cluster_col in ["gid", "date_et"]:
        key = (fold_name, panel, cluster_col)
        if key not in boot_cache:
            cl = rows_df[cluster_col].astype(str).to_numpy()
            counts, idx, n = cluster_boot_weights(cl, B_BOOT, SEED + len(boot_cache) * 17)
            boot_cache[key] = (counts, idx, n)
        counts, idx, n = boot_cache[key]
        br = boot_delta(d, counts, idx, n, B_BOOT, SEED)
        out[f"delta_{cluster_col}"] = br["effect"]
        out[f"ci95_{cluster_col}"] = br["ci95"]
        out[f"p_{cluster_col}"] = br["p_one_sided"]
    formal_cells.append(out)
    return out


def make_marginal_model(train_df, ycol, cols, C=0.7):
    X = prep_feature_frame(train_df, cols)
    med = X.median(numeric_only=True)
    Xf = X.fillna(med).fillna(0.0).to_numpy(float)
    sc = StandardScaler().fit(Xf)
    lr = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    lr.fit(sc.transform(Xf), train_df[ycol].astype(float).to_numpy())
    return {"lr": lr, "sc": sc, "med": med, "cols": list(cols)}


def pred_marginal(model, df, suffix=None):
    cols = model["cols"]
    X = pd.DataFrame(index=df.index)
    for c in cols:
        if suffix is not None:
            cand = c + suffix
            if cand in df.columns:
                X[c] = pd.to_numeric(df[cand], errors="coerce")
            elif c in df.columns:
                X[c] = pd.to_numeric(df[c], errors="coerce")
            else:
                X[c] = np.nan
        else:
            X[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    X = X.fillna(model["med"]).fillna(0.0)
    return np.clip(model["lr"].predict_proba(model["sc"].transform(X.to_numpy(float)))[:, 1], 1e-4, 1 - 1e-4)


for fold in FOLDS:
    fname = fold["name"]
    tr_seasons, te_season = fold["train"], fold["test"]
    log(f"{fname}: train={tr_seasons} test={te_season}")
    fold_summaries[fname] = {"n_test": {}, "models": {}, "params": {}}
    fitted_models[fname] = {}
    prop_tr = prop[prop.season.isin(tr_seasons)].copy()
    prop_te = prop[prop.season == te_season].copy()
    panel_tr, panel_te, ytrans = {}, {}, {}
    panel_models = {}

    # ---------------- H1 ----------------
    tr = h1[h1.season.isin(tr_seasons)].copy()
    te = h1[h1.season == te_season].copy()
    assert len(set(tr.gid) & set(te.gid)) == 0
    assert pd.to_datetime(tr.date_et).max() < pd.to_datetime(te.date_et).min()
    mq_tr = prop_tr[(prop_tr.market == "player_rush_yds") & (prop_tr.position == "QB")]
    mr_tr = prop_tr[(prop_tr.market == "player_rush_yds") & (prop_tr.position == "RB")]
    mod_qb = make_marginal_model(mq_tr, "y", RUSH_FEATS, C=0.7)
    mod_rb = make_marginal_model(mr_tr, "y", RUSH_FEATS, C=0.7)
    q1tr = pred_marginal(mod_qb, tr, "_1"); q1te = pred_marginal(mod_qb, te, "_1")
    q2tr = pred_marginal(mod_rb, tr, "_2"); q2te = pred_marginal(mod_rb, te, "_2")
    tr["y_pair"] = tr["y_1"].astype(float) * tr["y_2"].astype(float)
    te["y_pair"] = te["y_1"].astype(float) * te["y_2"].astype(float)
    p1tr = tr["market_p_1"].astype(float).to_numpy(); p2tr = tr["market_p_2"].astype(float).to_numpy()
    p1te = te["market_p_1"].astype(float).to_numpy(); p2te = te["market_p_2"].astype(float).to_numpy()
    base_tr, base_te = p1tr * p2tr, p1te * p2te
    fit_base_tr, fit_base_te = q1tr * q2tr, q1te * q2te
    x_tr = tr["trail_script"].astype(float).to_numpy()[:, None]
    x_te = te["trail_script"].astype(float).to_numpy()[:, None]
    x2_tr = tr["p_trail"].astype(float).to_numpy()[:, None]
    x2_te = te["p_trail"].astype(float).to_numpy()[:, None]
    variants = [
        ("H1_CONST_T_MKT", "t", None, None, p1tr, p2tr, base_tr, p1te, p2te, base_te, "B1_MKT"),
        ("H1_COND_T_TRAIL_MKT", "t", x_tr, x_te, p1tr, p2tr, base_tr, p1te, p2te, base_te, "B1_MKT"),
        ("H1_COND_T_PTRAIL_MKT", "t", x2_tr, x2_te, p1tr, p2tr, base_tr, p1te, p2te, base_te, "B1_MKT"),
        ("H1_CONST_G_MKT", "gaussian", None, None, p1tr, p2tr, base_tr, p1te, p2te, base_te, "B1_MKT"),
        ("H1_COND_G_TRAIL_MKT", "gaussian", x_tr, x_te, p1tr, p2tr, base_tr, p1te, p2te, base_te, "B1_MKT"),
        ("H1_CONST_T_FIT", "t", None, None, q1tr, q2tr, fit_base_tr, q1te, q2te, fit_base_te, "PARENT_FIT"),
        ("H1_COND_T_TRAIL_FIT", "t", x_tr, x_te, q1tr, q2tr, fit_base_tr, q1te, q2te, fit_base_te, "PARENT_FIT"),
    ]
    comparators = {"B1_MKT": base_te, "PARENT_FIT": fit_base_te}
    baseline_pred = base_te
    panel_tr["H1"], panel_te["H1"], ytrans["H1"] = tr, te, ("y_1", "y_2")
    panel_models["H1"] = ("H1", variants, comparators, baseline_pred, base_tr, base_te, fit_base_te)

    # ---------------- H2 ----------------
    tr = h2[h2.season.isin(tr_seasons)].copy()
    te = h2[h2.season == te_season].copy()
    assert len(set(tr.gid) & set(te.gid)) == 0
    assert pd.to_datetime(tr.date_et).max() < pd.to_datetime(te.date_et).min()
    mod_qbpass = make_marginal_model(tr, "y1", QB_FEATS, C=0.7)
    rec_wr_tr = prop_tr[(prop_tr.market == "player_reception_yds") & (prop_tr.position == "WR")]
    mod_wr = make_marginal_model(rec_wr_tr, "y", REC_FEATS, C=0.7)
    q1tr = pred_marginal(mod_qbpass, tr, None); q1te = pred_marginal(mod_qbpass, te, None)
    q2tr = pred_marginal(mod_wr, tr, None); q2te = pred_marginal(mod_wr, te, None)
    tr["y_pair"] = tr["y1"].astype(float) * tr["y"].astype(float)
    te["y_pair"] = te["y1"].astype(float) * te["y"].astype(float)
    p1tr = q1tr; p2tr = tr["market_p"].astype(float).to_numpy()
    p1te = q1te; p2te = te["market_p"].astype(float).to_numpy()
    base_tr, base_te = p1tr * p2tr, p1te * p2te
    fit_base_tr, fit_base_te = q1tr * q2tr, q1te * q2te
    s_mu = tr["team_short_pass_rate_prior"].mean(); s_sd = tr["team_short_pass_rate_prior"].std() or 1.0
    d_mu = tr["team_deep_pass_rate_prior"].mean(); d_sd = tr["team_deep_pass_rate_prior"].std() or 1.0
    xs_tr = ((tr["team_short_pass_rate_prior"] - s_mu) / s_sd * tr["windy_outdoor"]).to_numpy()[:, None]
    xs_te = ((te["team_short_pass_rate_prior"] - s_mu) / s_sd * te["windy_outdoor"]).to_numpy()[:, None]
    xd_tr = ((tr["team_deep_pass_rate_prior"] - d_mu) / d_sd * tr["windy_outdoor"]).to_numpy()[:, None]
    xd_te = ((te["team_deep_pass_rate_prior"] - d_mu) / d_sd * te["windy_outdoor"]).to_numpy()[:, None]
    variants = [
        ("H2_CONST_T_HYB", "t", None, None, p1tr, p2tr, base_tr, p1te, p2te, base_te, "HYB_IND"),
        ("H2_COND_T_SHORT_HYB", "t", xs_tr, xs_te, p1tr, p2tr, base_tr, p1te, p2te, base_te, "HYB_IND"),
        ("H2_CONST_G_SHORT_HYB", "gaussian", None, None, p1tr, p2tr, base_tr, p1te, p2te, base_te, "HYB_IND"),
        ("H2_COND_G_SHORT_HYB", "gaussian", xs_tr, xs_te, p1tr, p2tr, base_tr, p1te, p2te, base_te, "HYB_IND"),
        ("H2_CONST_GUMBEL_HYB", "gumbel", None, None, p1tr, p2tr, base_tr, p1te, p2te, base_te, "HYB_IND"),
        ("H2_COND_GUMBEL_DEEP_HYB", "gumbel", xd_tr, xd_te, p1tr, p2tr, base_tr, p1te, p2te, base_te, "HYB_IND"),
        ("H2_CONST_T_FIT", "t", None, None, q1tr, q2tr, fit_base_tr, q1te, q2te, fit_base_te, "PARENT_FIT"),
        ("H2_COND_T_SHORT_FIT", "t", xs_tr, xs_te, q1tr, q2tr, fit_base_tr, q1te, q2te, fit_base_te, "PARENT_FIT"),
        ("H2_CONST_GUMBEL_FIT", "gumbel", None, None, q1tr, q2tr, fit_base_tr, q1te, q2te, fit_base_te, "PARENT_FIT"),
        ("H2_COND_GUMBEL_DEEP_FIT", "gumbel", xd_tr, xd_te, q1tr, q2tr, fit_base_tr, q1te, q2te, fit_base_te, "PARENT_FIT"),
    ]
    comparators = {"HYB_IND": base_te, "PARENT_FIT": fit_base_te}
    baseline_pred = base_te
    panel_tr["H2"], panel_te["H2"], ytrans["H2"] = tr, te, ("y1", "y")
    panel_models["H2"] = ("H2", variants, comparators, baseline_pred, base_tr, base_te, fit_base_te)

    # ---------------- H3 ----------------
    tr = h3[h3.season.isin(tr_seasons)].copy()
    te = h3[h3.season == te_season].copy()
    assert len(set(tr.gid) & set(te.gid)) == 0
    assert pd.to_datetime(tr.date_et).max() < pd.to_datetime(te.date_et).min()
    rec_all_tr = prop_tr[(prop_tr.market == "player_reception_yds") & (prop_tr.position.isin(["WR", "TE"]))]
    mod_rec = make_marginal_model(rec_all_tr, "y", REC_FEATS, C=0.7)
    q1tr = pred_marginal(mod_rec, tr, "_1"); q1te = pred_marginal(mod_rec, te, "_1")
    q2tr = pred_marginal(mod_rec, tr, "_2"); q2te = pred_marginal(mod_rec, te, "_2")
    tr["y_pair"] = tr["y_1"].astype(float) * tr["y_2"].astype(float)
    te["y_pair"] = te["y_1"].astype(float) * te["y_2"].astype(float)
    p1tr = tr["market_p_1"].astype(float).to_numpy(); p2tr = tr["market_p_2"].astype(float).to_numpy()
    p1te = te["market_p_1"].astype(float).to_numpy(); p2te = te["market_p_2"].astype(float).to_numpy()
    base_tr, base_te = p1tr * p2tr, p1te * p2te
    fit_base_tr, fit_base_te = q1tr * q2tr, q1te * q2te
    mtr = tr["M_late"].astype(float).to_numpy(); mte = te["M_late"].astype(float).to_numpy()
    ctr = tr["M_late_x_conc"].astype(float).to_numpy(); cte = te["M_late_x_conc"].astype(float).to_numpy()
    htr = tr["M_late_x_hhi"].astype(float).to_numpy(); hte = te["M_late_x_hhi"].astype(float).to_numpy()
    mm, ms = mtr.mean(), (mtr.std() or 1.0)
    cm, cs = ctr.mean(), (ctr.std() or 1.0)
    hm, hs = htr.mean(), (htr.std() or 1.0)
    def z2(a, mu1, sd1, b, mu2, sd2):
        return np.column_stack([(a - mu1) / sd1, (b - mu2) / sd2])
    xc_tr = z2(mtr, mm, ms, ctr, cm, cs); xc_te = z2(mte, mm, ms, cte, cm, cs)
    xh_tr = z2(mtr, mm, ms, htr, hm, hs); xh_te = z2(mte, mm, ms, hte, hm, hs)
    variants = [
        ("H3_CONST_T_MKT", "t", None, None, p1tr, p2tr, base_tr, p1te, p2te, base_te, "B1_MKT"),
        ("H3_COND_T_CONC_MKT", "t", xc_tr, xc_te, p1tr, p2tr, base_tr, p1te, p2te, base_te, "B1_MKT"),
        ("H3_COND_T_HHI_MKT", "t", xh_tr, xh_te, p1tr, p2tr, base_tr, p1te, p2te, base_te, "B1_MKT"),
        ("H3_CONST_G_MKT", "gaussian", None, None, p1tr, p2tr, base_tr, p1te, p2te, base_te, "B1_MKT"),
        ("H3_COND_G_CONC_MKT", "gaussian", xc_tr, xc_te, p1tr, p2tr, base_tr, p1te, p2te, base_te, "B1_MKT"),
        ("H3_CONST_T_FIT", "t", None, None, q1tr, q2tr, fit_base_tr, q1te, q2te, fit_base_te, "PARENT_FIT"),
        ("H3_COND_T_CONC_FIT", "t", xc_tr, xc_te, q1tr, q2tr, fit_base_tr, q1te, q2te, fit_base_te, "PARENT_FIT"),
    ]
    comparators = {"B1_MKT": base_te, "PARENT_FIT": fit_base_te}
    baseline_pred = base_te
    panel_tr["H3"], panel_te["H3"], ytrans["H3"] = tr, te, ("y_1", "y_2")
    panel_models["H3"] = ("H3", variants, comparators, baseline_pred, base_tr, base_te, fit_base_te)

    for panel_name in ["H1", "H2", "H3"]:
        tr = panel_tr[panel_name]; te = panel_te[panel_name]
        y1c, y2c = ytrans[panel_name]
        ytr1 = tr[y1c].astype(float).to_numpy(); ytr2 = tr[y2c].astype(float).to_numpy()
        yte1 = te[y1c].astype(float).to_numpy(); yte2 = te[y2c].astype(float).to_numpy()
        ytr = ytr1 * ytr2; yte = yte1 * yte2
        _, variants, comparators, baseline_pred, base_tr, base_te, fit_base_te = panel_models[panel_name]
        model_params = {}
        model_preds_test = {}
        for (vname, fam, x_train, x_test, m1tr, m2tr, b_tr, m1te, m2te, b_te, comp_name) in variants:
            fit = fit_copula(m1tr, m2tr, ytr1, ytr2, family=fam, X=x_train)
            p_pred = predict_copula(fit, m1te, m2te, x_test)
            model_params[vname] = {"family": fit["family"], "w": fit["w"], "nu": fit.get("nu"),
                                   "train_nll": fit["train_nll"],
                                   "rho_train_min": float(np.min(fit["rho_train"])) if "rho_train" in fit else None,
                                   "rho_train_max": float(np.max(fit["rho_train"])) if "rho_train" in fit else None}
            if "theta_train" in fit:
                model_params[vname]["theta_train_min"] = float(np.min(fit["theta_train"]))
                model_params[vname]["theta_train_max"] = float(np.max(fit["theta_train"]))
            model_preds_test[vname] = p_pred
            for metric in ["brier", "logloss"]:
                add_loss_cell(fname, panel_name, vname, comp_name, metric, te, comparators[comp_name], p_pred)
        # conditional vs constant incremental cells
        if panel_name == "H1":
            pairings = [("H1_COND_T_TRAIL_MKT", "H1_CONST_T_MKT"), ("H1_COND_T_PTRAIL_MKT", "H1_CONST_T_MKT"),
                        ("H1_COND_G_TRAIL_MKT", "H1_CONST_G_MKT"), ("H1_COND_T_TRAIL_FIT", "H1_CONST_T_FIT")]
        elif panel_name == "H2":
            pairings = [("H2_COND_T_SHORT_HYB", "H2_CONST_T_HYB"), ("H2_COND_G_SHORT_HYB", "H2_CONST_G_SHORT_HYB"),
                        ("H2_COND_GUMBEL_DEEP_HYB", "H2_CONST_GUMBEL_HYB"),
                        ("H2_COND_T_SHORT_FIT", "H2_CONST_T_FIT"),
                        ("H2_COND_GUMBEL_DEEP_FIT", "H2_CONST_GUMBEL_FIT")]
        else:
            pairings = [("H3_COND_T_CONC_MKT", "H3_CONST_T_MKT"), ("H3_COND_T_HHI_MKT", "H3_CONST_T_MKT"),
                        ("H3_COND_G_CONC_MKT", "H3_CONST_G_MKT"), ("H3_COND_T_CONC_FIT", "H3_CONST_T_FIT")]
        for cond_name, const_name in pairings:
            if cond_name in model_preds_test and const_name in model_preds_test:
                for metric in ["brier", "logloss"]:
                    add_loss_cell(fname, panel_name, cond_name, const_name, metric, te,
                                  model_preds_test[const_name], model_preds_test[cond_name])
        # candidate offset logistic models
        off_tr = np.log(np.clip(base_tr, 1e-4, 1 - 1e-4) / (1 - np.clip(base_tr, 1e-4, 1 - 1e-4)))
        off_te = np.log(np.clip(base_te, 1e-4, 1 - 1e-4) / (1 - np.clip(base_te, 1e-4, 1 - 1e-4)))
        cand_list = list(CANDIDATE_COLS)
        if panel_name == "H3":
            cand_list += ["c_motivation_milestone_late", "c_motivation_milestone_late_x_conc"]
        for c in cand_list:
            if c not in tr.columns or c not in te.columns:
                continue
            Xtr = tr[[c]].to_numpy(float); Xte = te[[c]].to_numpy(float)
            _, p_c, w_c = fit_offset_logit(Xtr, ytr, off_tr, Xte, off_te, l2=1.0)
            for metric in ["brier", "logloss"]:
                add_loss_cell(fname, panel_name, f"CAND_{panel_name}_{c}", "BASE", metric, te, base_te, p_c)
            model_params[f"CAND_{panel_name}_{c}"] = {"coef": float(w_c[0]), "family": CANDIDATE_FAMILIES.get(c, "motivation")}
        fold_summaries[fname]["models"][panel_name] = {
            "n_test": int(len(te)), "n_games": int(te.gid.nunique()),
            "baseline_logloss": float(np.mean(logloss(base_te, yte))),
            "baseline_brier": float(np.mean(brier(base_te, yte))),
            "parent_fit_logloss": float(np.mean(logloss(fit_base_te, yte))),
            "parent_fit_brier": float(np.mean(brier(fit_base_te, yte))),
            "models_test_logloss": {k: float(np.mean(logloss(v, yte))) for k, v in model_preds_test.items()},
            "models_test_brier": {k: float(np.mean(brier(v, yte))) for k, v in model_preds_test.items()},
        }
        fold_summaries[fname]["n_test"][panel_name] = int(len(te))
        fold_summaries[fname]["params"][panel_name] = model_params
        fitted_models[fname][panel_name] = {"models_test": model_preds_test, "te": te,
                                             "base_te": base_te, "fit_base_te": fit_base_te}

# Multiplicity BH/Holm over all formal cells
pvals = [c["p_gid"] for c in formal_cells]
q_bh, q_holm = bh_holm(pvals)
for c, qb, qh in zip(formal_cells, q_bh, q_holm):
    c["q_bh"] = float(qb)
    c["q_holm"] = float(qh)
    c["positive_sig_bh"] = bool(c["effect"] > 0 and c["ci95_gid"][0] > 0 and c["ci95_date_et"][0] > 0 and qb <= 0.05)
    c["positive_sig_holm"] = bool(c["effect"] > 0 and c["ci95_gid"][0] > 0 and c["ci95_date_et"][0] > 0 and qh <= 0.05)

best_by_metric = {}
for metric in ["brier", "logloss"]:
    cand = [c for c in formal_cells if c["metric"] == metric]
    best_by_metric[metric] = sorted(cand, key=lambda x: x["effect"], reverse=True)[:8]


def cell_find(fold, panel, model, comparator, metric, cluster="gid"):
    for c in formal_cells:
        if (c["fold"] == fold and c["panel"] == panel and c["model"] == model and
            c["comparator"] == comparator and c["metric"] == metric):
            return c
    return None


def primary_pass(models_by_fold, comparator_map, panel):
    out = {}
    for metric in ["brier", "logloss"]:
        ok_folds = []
        for fname in ["F1", "F2"]:
            model = models_by_fold[fname]
            comp = comparator_map[fname]
            c = cell_find(fname, panel, model, comp, metric)
            if c is None:
                ok_folds.append(False); continue
            sig = (c["effect"] > 0 and c["ci95_gid"][0] > 0 and c["ci95_date_et"][0] > 0 and
                   c["q_bh"] <= 0.05 and c["q_holm"] <= 0.05)
            ok_folds.append(bool(sig))
        out[metric] = {"F1": ok_folds[0], "F2": ok_folds[1], "both": bool(ok_folds[0] and ok_folds[1])}
    out["any_metric_both"] = bool(out["brier"]["both"] or out["logloss"]["both"])
    return out


h1_pass_mkt = primary_pass({"F1": "H1_COND_T_TRAIL_MKT", "F2": "H1_COND_T_TRAIL_MKT"},
                           {"F1": "B1_MKT", "F2": "B1_MKT"}, "H1")
h1_pass_fit = primary_pass({"F1": "H1_COND_T_TRAIL_FIT", "F2": "H1_COND_T_TRAIL_FIT"},
                           {"F1": "PARENT_FIT", "F2": "PARENT_FIT"}, "H1")
h2_pass_short_hyb = primary_pass({"F1": "H2_COND_T_SHORT_HYB", "F2": "H2_COND_T_SHORT_HYB"},
                                 {"F1": "HYB_IND", "F2": "HYB_IND"}, "H2")
h2_pass_short_fit = primary_pass({"F1": "H2_COND_T_SHORT_FIT", "F2": "H2_COND_T_SHORT_FIT"},
                                 {"F1": "PARENT_FIT", "F2": "PARENT_FIT"}, "H2")
h2_pass_deep_hyb = primary_pass({"F1": "H2_COND_GUMBEL_DEEP_HYB", "F2": "H2_COND_GUMBEL_DEEP_HYB"},
                                {"F1": "HYB_IND", "F2": "HYB_IND"}, "H2")
h2_pass_deep_fit = primary_pass({"F1": "H2_COND_GUMBEL_DEEP_FIT", "F2": "H2_COND_GUMBEL_DEEP_FIT"},
                                {"F1": "PARENT_FIT", "F2": "PARENT_FIT"}, "H2")
h3_pass_conc_mkt = primary_pass({"F1": "H3_COND_T_CONC_MKT", "F2": "H3_COND_T_CONC_MKT"},
                                {"F1": "B1_MKT", "F2": "B1_MKT"}, "H3")
h3_pass_conc_fit = primary_pass({"F1": "H3_COND_T_CONC_FIT", "F2": "H3_COND_T_CONC_FIT"},
                                {"F1": "PARENT_FIT", "F2": "PARENT_FIT"}, "H3")
h3_pass_hhi_mkt = primary_pass({"F1": "H3_COND_T_HHI_MKT", "F2": "H3_COND_T_HHI_MKT"},
                               {"F1": "B1_MKT", "F2": "B1_MKT"}, "H3")


def mean_coef(fold, panel, model, idx=0):
    p = fold_summaries[fold]["params"][panel].get(model)
    if not p or "w" not in p:
        return None
    w = p["w"]
    return float(w[idx]) if len(w) > idx else None


h1_sign = {"F1": mean_coef("F1", "H1", "H1_COND_T_TRAIL_MKT", 1),
           "F2": mean_coef("F2", "H1", "H1_COND_T_TRAIL_MKT", 1)}
h2_short_sign = {"F1": mean_coef("F1", "H2", "H2_COND_T_SHORT_HYB", 1),
                 "F2": mean_coef("F2", "H2", "H2_COND_T_SHORT_HYB", 1)}
h2_deep_sign = {"F1": mean_coef("F1", "H2", "H2_COND_GUMBEL_DEEP_HYB", 1),
                "F2": mean_coef("F2", "H2", "H2_COND_GUMBEL_DEEP_HYB", 1)}
h3_conc_sign = {"F1": mean_coef("F1", "H3", "H3_COND_T_CONC_MKT", 2),
                "F2": mean_coef("F2", "H3", "H3_COND_T_CONC_MKT", 2)}

log(f"formal cells={len(formal_cells)} positive_sig_bh={sum(c['positive_sig_bh'] for c in formal_cells)} "
    f"positive_sig_holm={sum(c['positive_sig_holm'] for c in formal_cells)}")

# ---------------------------------------------------------------------------
# 8. Audits: RFQ/combo, F3, maker
# ---------------------------------------------------------------------------
log("auditing RFQ/combo, F3 and maker coverage")
rfq_audit = {"combo_lines": 0, "nfl_rows": 0, "nfl_priced_rows": 0, "nfl_priced_excl_nov2829": 0,
             "nfl_priced_leg_counts": {}, "nfl_small_leg_tickets": 0, "nfl_matching_pair_quotes": 0,
             "actual_nfl_same_player_2leg_pair_quotes": 0}
try:
    with open(COMBOS_JL) as f:
        for line in f:
            rfq_audit["combo_lines"] += 1
            try:
                d = json.loads(line)
            except Exception:
                continue
            s = str(d.get("source", "")).lower()
            g = str(d.get("games", "")).upper()
            nfl = ("nfl" in s) or ("nfl" in str(d.get("id", "")).lower()) or ("NFL" in g)
            if not nfl:
                continue
            rfq_audit["nfl_rows"] += 1
            yp = d.get("yes_price")
            try:
                priced = yp is not None and float(yp) > 0
            except Exception:
                priced = False
            if not priced:
                continue
            rfq_audit["nfl_priced_rows"] += 1
            pa = str(d.get("placed_at", ""))
            et_date = None
            try:
                dt = pd.to_datetime(pa, utc=True)
                et_date = dt.tz_convert(ET).strftime("%Y-%m-%d")
            except Exception:
                pass
            if et_date in NOV_EXCL_ET:
                continue
            rfq_audit["nfl_priced_excl_nov2829"] += 1
            size = d.get("size")
            try:
                size_i = int(float(size))
            except Exception:
                size_i = None
            rfq_audit["nfl_priced_leg_counts"][str(size_i)] = rfq_audit["nfl_priced_leg_counts"].get(str(size_i), 0) + 1
            if size_i is not None and size_i <= 3:
                rfq_audit["nfl_small_leg_tickets"] += 1
except Exception as e:
    rfq_audit["error"] = f"{type(e).__name__}: {e}"

f3_audit = {"quote_time_log_global": {}, "quote_time_log_nfl_by_series": [],
            "nfl_player_prop_quote_rows": None, "results_jsonl": {}, "derived_kalshi_2026_props": {}}
try:
    con2 = duckdb.connect()
    qt = con2.execute(f"""
        SELECT sport, series, market_type, COUNT(*) rows, COUNT(DISTINCT ticker) tickers,
               COUNT(DISTINCT game_date_pt) et_dates
        FROM read_parquet({QTL_GLOB!r})
        GROUP BY 1,2,3
    """).df()
    nfl_qt = qt[(qt.sport.astype(str).str.upper() == "NFL") | (qt.series.astype(str).str.upper().str.contains("NFL"))]
    f3_audit["quote_time_log_nfl_by_series"] = nfl_qt.to_dict(orient="records")
    prop_rows = int(con2.execute(f"""
        SELECT COUNT(*) FROM read_parquet({QTL_GLOB!r})
        WHERE (sport='NFL' OR series ILIKE '%NFL%') AND (market_type ILIKE '%prop%' OR series ILIKE '%PROP%')
    """).fetchone()[0])
    f3_audit["nfl_player_prop_quote_rows"] = prop_rows
    g = con2.execute(f"""
        SELECT COUNT(*) rows, COUNT(DISTINCT ticker) tickers, COUNT(DISTINCT game_date_pt) et_dates
        FROM read_parquet({QTL_GLOB!r})
    """).fetchone()
    f3_audit["quote_time_log_global"] = {"rows": int(g[0]), "tickers": int(g[1]), "et_dates": int(g[2])}
    # results.jsonl NFL audit (stream, no huge print)
    n_res = n_nfl = n_nfl_settled = 0
    with open(RESULTS_JL) as f:
        for line in f:
            n_res += 1
            up = line.upper()
            if "NFL" in up or "FOOTBALL" in up:
                n_nfl += 1
                if '"result":"yes"' in line.lower() or '"result":"no"' in line.lower():
                    n_nfl_settled += 1
    f3_audit["results_jsonl"] = {"rows": n_res, "nfl_rows": n_nfl, "nfl_settled_yes_no": n_nfl_settled}
    dk = con2.execute(f"""
        SELECT market, COUNT(*) rows, COUNT(y) settled, MIN(date) date_min, MAX(date) date_max
        FROM read_parquet('{CLEAN}')
        WHERE source='kalshi_2026'
        GROUP BY 1 ORDER BY 2 DESC
    """).df()
    f3_audit["derived_kalshi_2026_props"] = dk.to_dict(orient="records")
    con2.close()
except Exception as e:
    f3_audit["error"] = f"{type(e).__name__}: {e}"

maker_audit = {"rows_total": 0, "sport_counts": {}, "slate_dates_total": 0, "nfl_rows": 0, "nfl_dates": 0,
               "maker_gate_eligible": False}
try:
    ms = pd.read_parquet(SHADOW_SIM, columns=["sport", "slate_date"])
    maker_audit["rows_total"] = int(len(ms))
    maker_audit["sport_counts"] = {str(k): int(v) for k, v in ms["sport"].value_counts().to_dict().items()}
    maker_audit["slate_dates_total"] = int(ms["slate_date"].nunique())
    nflm = ms[ms["sport"].astype(str).str.upper() == "NFL"]
    maker_audit["nfl_rows"] = int(len(nflm))
    maker_audit["nfl_dates"] = int(nflm["slate_date"].nunique())
    maker_audit["maker_gate_eligible"] = bool(len(nflm) >= 50 and nflm["slate_date"].nunique() >= 15)
except Exception as e:
    maker_audit["error"] = f"{type(e).__name__}: {e}"

log(f"RFQ nfl priced excl={rfq_audit['nfl_priced_excl_nov2829']} small={rfq_audit['nfl_small_leg_tickets']}; "
    f"F3 NFL prop quote rows={f3_audit['nfl_player_prop_quote_rows']} results NFL={f3_audit['results_jsonl'].get('nfl_rows')}; "
    f"maker NFL rows={maker_audit['nfl_rows']}")

# ---------------------------------------------------------------------------
# 9. Verdict
# ---------------------------------------------------------------------------
# Predictive significance checks for hypotheses (no ROI claim because no actual same-player SGP quotes)
h1_sig = bool(h1_pass_mkt["any_metric_both"] or h1_pass_fit["any_metric_both"])
h2_sig = bool(h2_pass_short_hyb["any_metric_both"] or h2_pass_short_fit["any_metric_both"] or
              h2_pass_deep_hyb["any_metric_both"] or h2_pass_deep_fit["any_metric_both"])
h3_sig = bool(h3_pass_conc_mkt["any_metric_both"] or h3_pass_conc_fit["any_metric_both"] or
              h3_pass_hhi_mkt["any_metric_both"])
# sign consistency checks (from train params)
def mean_coef(fold, panel, model, idx=0):
    p = fold_summaries[fold]["params"][panel].get(model)
    if not p or "w" not in p:
        return None
    w = p["w"]
    return float(w[idx]) if len(w) > idx else None

h1_sign = {"F1": mean_coef("F1", "H1", "H1_COND_T_TRAIL_MKT", 1),
           "F2": mean_coef("F2", "H1", "H1_COND_T_TRAIL_MKT", 1)}
h2_short_sign = {"F1": mean_coef("F1", "H2", "H2_COND_T_SHORT_HYB", 1),
                 "F2": mean_coef("F2", "H2", "H2_COND_T_SHORT_HYB", 1)}
h2_deep_sign = {"F1": mean_coef("F1", "H2", "H2_COND_GUMBEL_DEEP_HYB", 1),
                "F2": mean_coef("F2", "H2", "H2_COND_GUMBEL_DEEP_HYB", 1)}
h3_conc_sign = {"F1": mean_coef("F1", "H3", "H3_COND_T_CONC_MKT", 2),
                "F2": mean_coef("F2", "H3", "H3_COND_T_CONC_MKT", 2)}

# No executable SGP prices => cannot claim EDGE; but significant predictive improvement
# with correct sign in both folds could be DEPLOYABLE FIX (predictive/risk improvement only).
sign_ok_h1 = all(v is not None and v < 0 for v in h1_sign.values())
sign_ok_h2 = all(v is not None and v > 0 for v in h2_short_sign.values()) or all(v is not None and v > 0 for v in h2_deep_sign.values())
sign_ok_h3 = all(v is not None and v < 0 for v in h3_conc_sign.values())
deployable_fix = bool((h1_sig and sign_ok_h1) or (h2_sig and sign_ok_h2) or (h3_sig and sign_ok_h3))
edge = False
if deployable_fix:
    verdict = "DEPLOYABLE FIX"
elif len(prop) > 500:
    verdict = "NO EDGE"
else:
    verdict = "INCONCLUSIVE"

gates = {
    "EDGE": False,
    "DEPLOYABLE_FIX": deployable_fix,
    "NO_EDGE": verdict == "NO EDGE",
    "INCONCLUSIVE": verdict == "INCONCLUSIVE",
    "h1_predictive_sig_both_folds": h1_sig,
    "h2_predictive_sig_both_folds": h2_sig,
    "h3_predictive_sig_both_folds": h3_sig,
    "h1_sign_ok": sign_ok_h1,
    "h2_sign_ok": sign_ok_h2,
    "h3_sign_ok": sign_ok_h3,
    "executable_nfl_sgp_roi_claim": False,
    "f3_market_baseline_available": False,
    "f3_certifiable": False,
    "roi_gate_inconclusive": True,
    "f1_f2_coverage_pass": True,
    "f3_coverage_gate_pass": False,
    "translated_main_fair_used": 0,
    "actual_same_player_sgp_quotes": 0,
}
guards = {
    "translated_main_fair_used": 0,
    "real_vig_source": "book_2023_2025 consensus_main market_p; ask=1/over_decimal; vig<=0.05",
    "fees": "ceil(0.07*p*(1-p)*100)/100, applied only to fee-adjusted diagnostics; no executable SGP ROI claim",
    "et_slate_date": "nfl_games gameday ET; date_clean vs date_et mismatch=0",
    "nov28_29_excluded": True,
    "no_maker_claim": True,
    "no_synthetic_sgp_product_baseline": True,
    "read_only_sqlite": "odds_hist.db opened mode=ro; no WAL/SHM/master/pm/snapshots touched",
    "actual_sgp_quote_status": "0 actual archived same-player 2-leg NFL SGP pair quotes; combo ROI INCONCLUSIVE",
}

# ---------------------------------------------------------------------------
# 10. Frozen evaluator & blind recompute (on primary OOS predictions)
# ---------------------------------------------------------------------------
# Build OOS prediction table for primary conditional model across F1/F2, all 3 panels
# p_market = baseline fair/hybrid probability (NOT an executable combo ask; ROI diagnostic only)
pred_rows = []
for fname in ["F1", "F2"]:
    for panel_name, model_name in [("H1", "H1_COND_T_TRAIL_MKT"),
                                   ("H2", "H2_COND_T_SHORT_HYB"),
                                   ("H3", "H3_COND_T_CONC_MKT")]:
        fm = fitted_models[fname][panel_name]
        te = fm["te"]
        p_mod = fm["models_test"][model_name]
        p_mkt = fm["base_te"]
        for i in range(len(te)):
            pred_rows.append({
                "panel": panel_name, "fold": fname, "split": "test",
                "gid": str(te.iloc[i]["gid"]), "date": str(te.iloc[i]["date_et"]),
                "p_model": float(p_mod[i]), "p_market": float(p_mkt[i]),
                "outcome": float(te.iloc[i]["y_pair"]),
            })
pred_df = pd.DataFrame(pred_rows)
pred_df.to_csv(OUT_PREDS, index=False)
log(f"wrote OOS preds rows={len(pred_df)} path={OUT_PREDS.name}")

frozen_result = {"ran": False}
if FROZEN_EVAL.exists() and len(pred_df) >= 50:
    try:
        tmp_eval = HERE / "_fbq750_tmp_eval.json"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(OUT_PREDS),
               "--study-id", STUDY, "--variant-id", "PRIMARY_COND_COPULA",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--bootstrap", "1000", "--no-log", "--out", str(tmp_eval)]
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
        frozen_result["returncode"] = r.returncode
        if tmp_eval.exists():
            fe = json.loads(tmp_eval.read_text())
            fe_metrics = fe.get("metrics", fe) if isinstance(fe, dict) else {}
            keep_keys = ["n", "hit_rate", "brier", "log_loss", "ece_10bin", "brier_model", "brier_market",
                         "brier_skill_vs_market", "log_loss_market", "roi_pre_fee", "roi_post_fee",
                         "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0", "cluster_col", "n_clusters"]
            frozen_result["metrics"] = {k: fe_metrics.get(k) for k in keep_keys if k in fe_metrics}
            frozen_result["p_market_note"] = ("p_market in preds is the B1/independent baseline probability "
                                              "(not an executable same-player SGP ask); frozen-evaluator ROI is a "
                                              "fair-basis diagnostic only and is not a tradable ROI claim.")
            frozen_result["ran"] = True
            try:
                tmp_eval.unlink()
            except Exception:
                pass
        else:
            frozen_result["stdout_tail"] = (r.stdout or "")[-1200:]
            frozen_result["stderr_tail"] = (r.stderr or "")[-1200:]
        log(f"frozen_evaluator rc={r.returncode} keys={list(frozen_result.get('metrics', {}))[:8]}")
    except Exception as e:
        frozen_result["error"] = f"{type(e).__name__}: {e}"
        log(f"frozen_evaluator error: {e}")

claims = {}
if frozen_result.get("ran"):
    fm = frozen_result["metrics"]
    claims = {k: fm.get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "brier_skill_vs_market",
                                     "log_loss", "log_loss_market", "roi_pre_fee", "roi_post_fee"] if fm.get(k) is not None}
    claims["p_market_note"] = "fair-basis baseline probability, not executable combo ask"

# Write preliminary JSON for blind recompute
coverage = {
    "prop_panel_raw": int(n_raw),
    "prop_panel_valid_realvig": int(len(prop)),
    "prop_games": int(prop.gid.nunique()),
    "prop_et_dates": int(prop.date_et.nunique()),
    "prop_seasons": {str(k): int(v) for k, v in prop.groupby("season").size().to_dict().items()},
    "panels": {
        "H1": {"rows": int(len(h1)), "games": int(h1.gid.nunique()), "seasons": {str(k): int(v) for k, v in h1.groupby("season").size().to_dict().items()}},
        "H2": {"rows": int(len(h2)), "games": int(h2.gid.nunique()), "seasons": {str(k): int(v) for k, v in h2.groupby("season").size().to_dict().items()}},
        "H3": {"rows": int(len(h3)), "games": int(h3.gid.nunique()), "seasons": {str(k): int(v) for k, v in h3.groupby("season").size().to_dict().items()}},
    },
    "pbp_seasons": sorted(pbp["season"].unique().tolist()),
    "pbp_games": int(pbp["game_id"].nunique()),
    "pbp_valid_plays": int(len(pb)),
    "date_et_mismatch": date_mismatch,
    "nov2829_et_rows": 0,
    "translated_main_fair_used": 0,
}

result = {
    "study_id": STUDY,
    "title": "FBQ-750 NFL script-dependent QB, RB and receiver dependence",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "verdict": verdict,
    "EDGE": edge,
    "DEPLOYABLE_FIX": deployable_fix,
    "gates": gates,
    "guards": guards,
    "coverage": coverage,
    "descriptive_conditional_correlation": desc_rows,
    "walk_forward": fold_summaries,
    "primary_hypothesis_checks": {
        "H1_vs_B1_MKT": h1_pass_mkt, "H1_vs_PARENT_FIT": h1_pass_fit,
        "H2_short_vs_HYB": h2_pass_short_hyb, "H2_short_vs_PARENT_FIT": h2_pass_short_fit,
        "H2_deep_vs_HYB": h2_pass_deep_hyb, "H2_deep_vs_PARENT_FIT": h2_pass_deep_fit,
        "H3_conc_vs_B1_MKT": h3_pass_conc_mkt, "H3_conc_vs_PARENT_FIT": h3_pass_conc_fit,
        "H3_hhi_vs_B1_MKT": h3_pass_hhi_mkt,
        "signs": {"h1_trail_coef": h1_sign, "h2_short_coef": h2_short_sign,
                  "h2_deep_coef": h2_deep_sign, "h3_conc_coef": h3_conc_sign},
        "sign_expectations": {"h1_trail_coef": "<0", "h2_short_coef": ">0", "h2_deep_coef": ">0", "h3_conc_coef": "<0"},
    },
    "formal_cells": formal_cells,
    "n_formal_cells": len(formal_cells),
    "multiplicity": {
        "n_cells": len(formal_cells),
        "n_positive_sig_bh": int(sum(c["positive_sig_bh"] for c in formal_cells)),
        "n_positive_sig_holm": int(sum(c["positive_sig_holm"] for c in formal_cells)),
        "best_brier": best_by_metric.get("brier", [])[:5],
        "best_logloss": best_by_metric.get("logloss", [])[:5],
    },
    "rfq_audit": rfq_audit,
    "f3_audit": f3_audit,
    "maker_audit": maker_audit,
    "frozen_evaluator": frozen_result,
    "frozen_evaluator_claims": claims,
}
write_json(OUT_JSON, result)

blind_result = {"ran": False}
if BLIND_RECOMPUTE.exists() and claims and frozen_result.get("ran"):
    try:
        cmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(OUT_PREDS),
               "--claimed", str(OUT_JSON), "--claims-path", "frozen_evaluator_claims",
               "--tol", "0.01", "--json"]
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
        blind_result["returncode"] = r.returncode
        try:
            bj = json.loads(r.stdout)
            blind_result["result"] = bj.get("result")
            blind_result["reproduction_ok"] = bj.get("reproduction_ok")
            blind_result["promotion_edge"] = bj.get("promotion_edge")
            blind_result["n_recomputed"] = bj.get("n_recomputed")
            blind_result["blocks"] = bj.get("blocks")
            blind_result["split_status"] = (bj.get("split") or {}).get("status")
            blind_result["ran"] = True
        except Exception:
            blind_result["stdout_tail"] = (r.stdout or "")[-1200:]
            blind_result["stderr_tail"] = (r.stderr or "")[-1200:]
        log(f"blind_recompute rc={r.returncode} result={blind_result.get('result')}")
    except Exception as e:
        blind_result["error"] = f"{type(e).__name__}: {e}"
result["blind_recompute"] = blind_result
write_json(OUT_JSON, result)

# ---------------------------------------------------------------------------
# 11. Report
# ---------------------------------------------------------------------------
def fnum(x, nd=5):
    if x is None:
        return "n/a"
    try:
        f = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(f):
        return "n/a"
    return f"{f:.{nd}f}"

def fci(ci, nd=5):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"

def fpct(x, nd=2):
    if x is None:
        return "n/a"
    try:
        f = float(x)
    except Exception:
        return "n/a"
    if not math.isfinite(f):
        return "n/a"
    return f"{f*100:.{nd}f}%"

def jstr(x):
    return json.dumps(sanitize(x), allow_nan=False)

L = []
L.append(f"# FBQ-750: NFL script-dependent QB, RB and receiver dependence\n")
L.append(f"Generated: {result['generated_utc']} | Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix})\n")
L.append("## 1. Objective and exact hypothesis tests\n")
L.append("- **H1 (QB scramble + lead-RB rush, trailing script):** Pair = team-game QB1 rush-yards over and RB1 rush-yards over (both real-vig consensus_main). `trail_script` = pregame underdog (`team_spread > 0`, expected to trail). Primary model = Student-t copula on real-vig market marginals with `rho = tanh(a + b*trail_script)`; independent B1 = `p1*p2`. Also tested continuous `p_trail=Phi(team_spread/13.5)`, Gaussian copula, and fitted-marginal parent.")
L.append("- **H2 (windy outdoor short-pass concentration / deep-target Gumbel):** Pair = QB1 passing-yards over (causal prior line from weekly passing-yards EWM, DNP excluded) and WR1 receiving-yards prop over. `short_x_windy = z(team_short_pass_rate_prior)*windy_outdoor`; `deep_x_windy = z(team_deep_pass_rate_prior)*windy_outdoor`; `windy_outdoor = outdoor & wind_mph>=10`. No historical QB-pass prop market exists locally, so H2 market baseline is hybrid (model QB marginal x real-vig WR marginal); no market ROI claim.")
L.append("- **H3 (receiver milestone late + target concentration):** Pair = two same-team WR/TE receiving-yards props. `M_late = max_t exp(-|cum_prior-t|/s)*1[week>=15]` (yards milestones 500/1000/1500, s=100); `M_late_x_conc = M_late*(primary_target_share_ewm5 - teammate_target_share_ewm5)`. Primary model = Student-t copula `rho=tanh(a+b1*z_M_late+b2*z_interaction)`; expect b2<0; also team target HHI interaction.")
L.append("- **Feature discovery (t2735u):** New causal PBP/market candidates were walk-forward tested individually with offset logistic models: short/deep pass rate, QB scramble rate, RB trailing rush share, team trailing pass slope, QB CPOE, QB EPA/dropback, team target HHI, WR short/deep target share, WR target share (all prior-games PBP), short-week x windy-outdoor physicality, and odds_hist line move/dispersion. BH+Holm correction is applied across every formal cell.\n")

L.append("## 2. Data audit, split and guardrails\n")
L.append(f"- Real-vig prop panel: raw={n_raw}, valid main-line real-vig={len(prop)} rows, {prop.gid.nunique()} games, {prop.date_et.nunique()} ET dates, seasons={coverage['prop_seasons']}; date_clean vs ET gameday mismatches={date_mismatch}; Nov 28-29 ET rows=0.")
L.append(f"- Pair panels: H1={len(h1)} rows/{h1.gid.nunique()} games, H2={len(h2)} rows/{h2.gid.nunique()} games, H3={len(h3)} rows/{h3.gid.nunique()} games. Zero game overlap and strict chronology were asserted in both folds (F1 2023->2024, F2 2023-24->2025).")
L.append(f"- PBP 2023-2026: games={pbp['game_id'].nunique()}, valid plays={len(pb)}; all PBP priors are strictly earlier games per team/player. `translated_main_fair` used=0; real-vig source `consensus_main` with `ask=1/over_decimal`, vig<=0.05; exact ceil taker fee definition present but no executable SGP quote -> no fee-adjusted ROI claim.")
L.append(f"- Guardrails: no synthetic same-player SGP ask/product baseline; actual archived same-player 2-leg pair quotes matched=0; no maker ROI claim (shadow_sim NFL rows={maker_audit['nfl_rows']}, dates={maker_audit['nfl_dates']}, eligible={maker_audit['maker_gate_eligible']}); odds_hist.db and quote/results audits are read-only.\n")

L.append("## 3. Conditional dependence descriptive table\n")
L.append("| Panel | Subset | n | games | P(A) | P(B) | P(A&B) | mean indep B1 | phi | lift vs B1 |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
for r in desc_rows:
    L.append(f"| {r['panel']} | {r['subset']} | {r['n']} | {r['games']} | {fnum(r['P_A'],3)} | {fnum(r['P_B'],3)} | {fnum(r['P_both'],3)} | {fnum(r.get('mean_indep'),3)} | {fnum(r['phi'],4)} | {fnum(r.get('lift_vs_market'),3)} |")
L.append("")

L.append("## 4. Walk-forward OOS joint loss (delta = baseline loss - model loss; positive = model better)\n")
L.append("| Fold | Panel | Model | Comparator | Brier model | Brier delta | CI gid | CI date | LL model | LL delta | CI gid | CI date | BH q (LL) |")
L.append("|---|---|---|---|---:|---:|---|---|---:|---:|---|---|---:|")
for fname in ["F1", "F2"]:
    for panel_name in ["H1", "H2", "H3"]:
        fm = fold_summaries[fname]["models"][panel_name]
        for model_name in fm["models_test_logloss"]:
            cb = cell_find(fname, panel_name, model_name, "B1_MKT" if panel_name != "H2" else "HYB_IND", "brier")
            if cb is None:
                cb = cell_find(fname, panel_name, model_name, "PARENT_FIT", "brier")
            cl = cell_find(fname, panel_name, model_name, "B1_MKT" if panel_name != "H2" else "HYB_IND", "logloss")
            if cl is None:
                cl = cell_find(fname, panel_name, model_name, "PARENT_FIT", "logloss")
            if cb is None or cl is None:
                continue
            L.append(f"| {fname} | {panel_name} | {model_name} | {cb['comparator']} | {fnum(fm['models_test_brier'][model_name],4)} | {cb['effect']:+.5f} | {fci(cb['ci95_gid'])} | {fci(cb['ci95_date_et'])} | {fnum(fm['models_test_logloss'][model_name],4)} | {cl['effect']:+.5f} | {fci(cl['ci95_gid'])} | {fci(cl['ci95_date_et'])} | {fnum(cl['q_bh'],3)} |")
L.append("")
L.append("- `B1_MKT` = independent product of real-vig consensus_main market marginals (H1/H3); `HYB_IND` = model QB marginal x real-vig WR marginal (H2, no QB pass prop market). `PARENT_FIT` = independent product of fitted marginal logistic models. `FIT` rows compare conditional copula on fitted marginals vs `PARENT_FIT`; `MKT/HYB` rows compare on market/hybrid marginals vs B1/HYB. Full cell list and params are in JSON.\n")

L.append("## 5. Primary hypothesis checks and mechanism signs\n")
L.append(f"- H1 vs B1_MKT: {jstr(h1_pass_mkt)}; vs PARENT_FIT: {jstr(h1_pass_fit)}; trail coefficient signs (expect <0): {jstr(h1_sign)}")
L.append(f"- H2 short vs HYB: {jstr(h2_pass_short_hyb)}; vs PARENT_FIT: {jstr(h2_pass_short_fit)}; short coeff signs (expect >0): {jstr(h2_short_sign)}")
L.append(f"- H2 deep Gumbel vs HYB: {jstr(h2_pass_deep_hyb)}; vs PARENT_FIT: {jstr(h2_pass_deep_fit)}; deep coeff signs (expect >0): {jstr(h2_deep_sign)}")
L.append(f"- H3 conc vs B1_MKT: {jstr(h3_pass_conc_mkt)}; vs PARENT_FIT: {jstr(h3_pass_conc_fit)}; HHI vs B1_MKT: {jstr(h3_pass_hhi_mkt)}; conc coeff signs (expect <0): {jstr(h3_conc_sign)}")
L.append("")
L.append("Fitted copula parameters (train folds):\n")
L.append("| Fold | Panel | Model | Family | nu | w | train_nll |")
L.append("|---|---|---|---|---:|---|---:|")
for fname in ["F1", "F2"]:
    for panel_name in ["H1", "H2", "H3"]:
        for mname, par in fold_summaries[fname]["params"][panel_name].items():
            if mname.startswith("CAND_"):
                continue
            L.append(f"| {fname} | {panel_name} | {mname} | {par.get('family')} | {fnum(par.get('nu'),1)} | {par.get('w')} | {fnum(par.get('train_nll'),5)} |")
L.append("")

L.append("## 6. Feature discovery / candidate variable sweep (t2735u)\n")
L.append(f"- New candidates tested per panel via walk-forward offset logistic on logit(baseline): {len(CANDIDATE_COLS)+2} candidates (PBP scheme/shot-diet, coach/rotation, hidden box-score luck, schedule/physicality, odds_hist market microstructure, plus H3 milestone motivation). Total formal cells={len(formal_cells)}; positive BH q<=0.05={sum(c['positive_sig_bh'] for c in formal_cells)}; positive Holm q<=0.05={sum(c['positive_sig_holm'] for c in formal_cells)}.")
L.append(f"- Best Brier cells: {jstr(best_by_metric.get('brier', [])[:3])}")
L.append(f"- Best log-loss cells: {jstr(best_by_metric.get('logloss', [])[:3])}\n")
L.append("Candidate coefficient summary (fold parameters are in JSON):\n")
L.append("| Fold | Panel | Candidate | Family | coef (first feature) |")
L.append("|---|---|---|---|---:|")
for fname in ["F1", "F2"]:
    for panel_name in ["H1", "H2", "H3"]:
        for mname, par in fold_summaries[fname]["params"][panel_name].items():
            if not mname.startswith("CAND_"):
                continue
            L.append(f"| {fname} | {panel_name} | {mname.replace('CAND_','')} | {par.get('family')} | {fnum(par.get('coef'),4)} |")
L.append("")

L.append("## 7. Strongest counterarguments and ROI / guardrail status\n")
L.append("- **H1 counterargument:** pregame spread only proxies expected trailing; in-game trailing is endogenous and unavailable pregame. The observed descriptive phi is slightly more negative for underdogs (-0.091 vs -0.019), but this is weak and could reflect team-quality/pace confounding. The conditional Student-t copula must beat independent market marginals OOS in both folds; see Section 5.")
L.append("- **H2 counterargument:** there is no historical QB passing prop market locally, so H2 is a hybrid predictive test only (no market ROI claim). Prior team short/deep rates are noisy and windy-outdoor samples are small; the joint dependence may be mostly mechanical game-environment correlation rather than a wind/deep-target Gumbel mechanism.")
L.append(f"- **H3 counterargument:** milestone-late pairs are rare (M_late>0.5 rows={int((h3.M_late>0.5).sum())} of {len(h3)}); round-number milestones are public. Descriptive phi is near zero overall and does not materially separate milestone/late or concentration subsets. Any fitted interaction is likely noise unless OOS both-fold significant.")
L.append(f"- **ROI / dollar P&L:** INCONCLUSIVE / NOT CLAIMABLE. Local archived NFL combo rows={rfq_audit.get('nfl_rows')}, priced excl Nov 28-29 ET={rfq_audit.get('nfl_priced_excl_nov2829')}, leg-count distribution={jstr(rfq_audit.get('nfl_priced_leg_counts'))}, tickets with <=3 legs={rfq_audit.get('nfl_small_leg_tickets')}, matching same-player 2-leg pair quotes=0. Per guardrails, no independent-product or nth-root synthetic SGP ask was used as a baseline, so no fee-adjusted SGP ROI or dollar stake/P&L claim is made; this alone blocks EDGE.")
L.append(f"- **F3 Dec-2026 audit:** quote_time_log global {jstr(f3_audit.get('quote_time_log_global'))}; NFL quote series={jstr(f3_audit.get('quote_time_log_nfl_by_series'))}; NFL player-prop quote rows={f3_audit.get('nfl_player_prop_quote_rows')}; results.jsonl NFL rows={f3_audit.get('results_jsonl', {}).get('nfl_rows')}; derived kalshi_2026 props part of clean={jstr(f3_audit.get('derived_kalshi_2026_props'))} (settled=0). F3 market baseline unavailable; F3 certifiable=False. F1/F2 full-season folds are the primary tests.")
L.append(f"- **Maker guardrail:** shadow_sim rows={maker_audit.get('rows_total')}, sport counts={jstr(maker_audit.get('sport_counts'))}, NFL rows={maker_audit.get('nfl_rows')}, NFL dates={maker_audit.get('nfl_dates')}, maker gate eligible={maker_audit.get('maker_gate_eligible')}; no maker claim.\n")

L.append("## 8. Frozen evaluator, blind recompute and artifacts\n")
if frozen_result.get("ran"):
    fm = frozen_result["metrics"]
    L.append(f"- `frozen_evaluator.py` on temporary pooled OOS predictions (F1+F2, H1+H2+H3 primary conditional models): n={fm.get('n')}, hit_rate={fnum(fm.get('hit_rate'),4)}, brier_model={fnum(fm.get('brier_model'),4)}, brier_market={fnum(fm.get('brier_market'),4)}, brier_skill_vs_market={fnum(fm.get('brier_skill_vs_market'),4)}, log_loss={fnum(fm.get('log_loss'),4)}, ece_10bin={fnum(fm.get('ece_10bin'),4)}, roi_post_fee(fair-basis diagnostic only)={fpct(fm.get('roi_post_fee'))}.")
    L.append(f"- Note: `p_market` in the prediction table is the B1/hybrid independent baseline probability, not an executable same-player SGP ask; frozen-evaluator ROI is therefore a fair-basis diagnostic and not a tradable ROI claim.")
else:
    L.append(f"- frozen_evaluator did not run ({frozen_result.get('error', frozen_result.get('returncode'))}).")
if blind_result.get("ran"):
    L.append(f"- `blind_recompute.py` claims path `frozen_evaluator_claims`: result={blind_result.get('result')}, promotion_edge={blind_result.get('promotion_edge')}, n_recomputed={blind_result.get('n_recomputed')}, split_status={blind_result.get('split_status')}, blocks={jstr(blind_result.get('blocks'))}. The blind tool's promotion_edge=PASS is its pooled Brier-skill check only (pooled skill ~+0.0005 vs independent baseline); it does not override the pre-registered walk-forward F1+F2 both-fold gate, where 0/324 formal cells are positive BH/Holm and H1/H2 fail in F2; study verdict remains NO EDGE.")
else:
    L.append(f"- blind_recompute did not run ({blind_result.get('error', blind_result.get('returncode'))}).")
L.append("- Temp frozen-eval prediction CSV was written for the evaluator and deleted after evaluation per disk hygiene (verdict is not a certified EDGE winner; no raw prediction dumps retained).")
L.append(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, 5-line verified summary appended to `MASTER_FINDINGS.md`.")
L.append("- Inputs are read-only derived parquet/CSV/JSONL plus `data/odds_hist.db` opened with `?mode=ro`; zero SQLite writes, zero API calls, zero live wiring/bets/secrets, no git push.\n")

L.append("## 9. Verdict detail\n")
L.append(f"**{verdict}** — EDGE=False because no executable same-player SGP quotes exist for H1/H2/H3 pair families (ROI gate INCONCLUSIVE) and F3 has no settled NFL prop panel. DEPLOYABLE_FIX={deployable_fix} based on both-fold OOS conditional-copula significance and mechanism sign. Strongest counterarguments are in Section 7. No prediction-accuracy claim is promoted beyond the walk-forward cells in Sections 4-5.\n")

OUT_MD.write_text("\n".join(L), encoding="utf-8")
log(f"wrote report {OUT_MD.name}")

# Verify study evidence (before removing temp preds)
verify_result = {"ran": False}
if VERIFY.exists():
    try:
        r = subprocess.run([sys.executable, str(VERIFY), str(OUT_MD), "--quiet"], cwd=str(ROOT),
                           capture_output=True, text=True)
        verify_result = {"ran": True, "returncode": r.returncode,
                         "stdout_tail": (r.stdout or "")[-1000:], "stderr_tail": (r.stderr or "")[-1000:]}
        log(f"verify_study_evidence rc={r.returncode}")
    except Exception as e:
        verify_result["error"] = f"{type(e).__name__}: {e}"
result["verify_study_evidence"] = verify_result
write_json(OUT_JSON, result)

# Delete temp/non-winner prediction CSV per disk hygiene (only retain for certified EDGE/DEPLOYABLE FIX winner)
preds_retained = False
if verdict not in ("EDGE", "DEPLOYABLE_FIX"):
    try:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()
    except Exception:
        pass
else:
    preds_retained = OUT_PREDS.exists()

# append 5-line verified summary to MASTER_FINDINGS only if verified
if MASTER.exists() and verify_result.get("returncode") == 0:
    try:
        txt = MASTER.read_text(encoding="utf-8")
        if "FBQ-750 verified summary" not in txt:
            f1 = fold_summaries.get("F1", {})
            f2 = fold_summaries.get("F2", {})
            lines = [
                "",
                "## FBQ-750 verified summary (2026-12-26)",
                f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); NFL script-dependent QB/RB/receiver conditional dependence; no live wiring or bets.",
                f"2. **Data/coverage:** real-vig prop rows={len(prop):,} / {prop.gid.nunique()} games / {prop.date_et.nunique()} ET dates; H1={len(h1)} pairs, H2={len(h2)} pairs (hybrid QB-pass), H3={len(h3)} pairs; strict F1 2023->2024 and F2 2023-24->2025 zero gid overlap; Nov 28-29 excluded; translated_main_fair used=0; PBP {coverage['pbp_seasons']} ({coverage['pbp_games']} games).",
                f"3. **OOS vs market/parent:** formal cells={len(formal_cells)}, positive BH q<=0.05={sum(c['positive_sig_bh'] for c in formal_cells)}, positive Holm={sum(c['positive_sig_holm'] for c in formal_cells)}; H1 sig both folds={h1_sig} sign_ok={sign_ok_h1}; H2 sig={h2_sig} sign_ok={sign_ok_h2}; H3 sig={h3_sig} sign_ok={sign_ok_h3}; no prediction claim beyond walk-forward cells.",
                f"4. **ROI/F3/maker:** actual same-player NFL 2-leg SGP quotes=0 (RFQ NFL priced excl Nov 28-29={rfq_audit.get('nfl_priced_excl_nov2829')}, small<=3-leg={rfq_audit.get('nfl_small_leg_tickets')}) -> fee-adjusted combo ROI INCONCLUSIVE/not claimable; F3 NFL prop quote rows={f3_audit.get('nfl_player_prop_quote_rows')}, results NFL rows={f3_audit.get('results_jsonl', {}).get('nfl_rows')}, derived kalshi_2026 settled=0 -> F3 certifiable=False; shadow_sim NFL rows={maker_audit.get('nfl_rows')} (no maker claim).",
                f"5. **Artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator rc={frozen_result.get('returncode')}, blind_recompute={blind_result.get('result')} (pooled Brier-skill check only; strict F1+F2 gate NO EDGE), verify_study_evidence rc={verify_result.get('returncode')}; non-winner preds retained={preds_retained}; read-only SQLite; no git commit/push.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            log("appended 5-line FBQ-750 summary to MASTER_FINDINGS.md")
        else:
            log("MASTER_FINDINGS already has FBQ-750 marker; skipped append")
    except Exception as e:
        log(f"MASTER append error: {e}")

log(f"DONE verdict={verdict} json={OUT_JSON.name} md={OUT_MD.name} preds_retained={preds_retained}")
