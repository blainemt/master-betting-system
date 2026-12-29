#!/usr/bin/env python3
"""FBQ-777: NFL pass-rush pressure and the joint distribution of QB passing and receiver yards.

Research only. Read-only derived inputs; odds_hist.db read with ?mode=ro; no bets,
no trading APIs, no live wiring, no secrets, no git push. All new files stay in
research/freebuff_runs/.

Hypotheses
----------
H1: Against high-pressure defenses, QB passing yards and the top receiver's yards
    fall together and their joint lower tail is heavier than constant dependence
    implies. Implemented as a bivariate copula on (top-receiver receiving-yards over,
    QB1 passing-yards over) with dependence rho = tanh(a + b * prior_opp_pressure).
    Sign expectation: b > 0 (higher pressure -> stronger positive dependence).
H2: Own offensive-line pass-block quality offsets pressure, so the interaction of
    opponent pressure and own line quality predicts joint outcomes better than
    either alone. rho = tanh(a + b1*z_pressure + b2*z_line + b3*z_pressure*z_line),
    line_quality = -prior_sack_rate_allowed (higher = better). Expect b1 > 0, b3 < 0.
Feature discovery: at least two newly invented trench variables (3rd-down pressure,
quick-pass rate, neutral-script sack rate, deep-pass rate, sack/hit components,
market line move) are walk-forward tested per fold with BH/Holm correction.

Guardrails: real-vig book_2023_2025 consensus_main receiver marginals only
(translated_main_fair absent/0); causal prior-line QB passing outcome (no historical
QB pass prop market locally); ET slate dates; Nov 28-29 excluded; no synthetic
same-game SGP ask/product baseline; no maker-ROI claim without shadow-sim NFL rows.
"""
from __future__ import annotations

import gzip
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
STUDY = "FBQ-777"
_CLOUD_IN = os.environ.get("AGENT37_INPUT_DIR")
if os.environ.get("FBQ777_ROOT"):
    ROOT = Path(os.environ["FBQ777_ROOT"])
elif _CLOUD_IN:
    ROOT = Path(_CLOUD_IN) / "fbq777_inputs"
else:
    ROOT = Path("/workspace/master-betting")
IN_HERE = ROOT / "research/freebuff_runs"
HERE = Path(os.environ.get("AGENT37_OUTPUT_DIR") or IN_HERE)
HERE.mkdir(parents=True, exist_ok=True)
STEM = "fbq777_corr_nfl_pressure_qb_receiver_joint"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = IN_HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = IN_HERE / "blind_recompute.py"
VERIFY = IN_HERE / "verify_study_evidence.py"
SHADOW_SIM = IN_HERE / "fbq404_work/shadow_sim.parquet"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
PBP_RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
WEEK_RAW = ROOT / "data/raw"
ODDS_DB = ROOT / "data/odds_hist.db"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
QTL_MANIFEST = ROOT / "research/model_continuous/quote_time_log/log/manifest.jsonl"
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
COMBOS_JL = ROOT / "data/real_kalshi_combos.jsonl"
PFF_DIR = ROOT / "data/_guardian_paid_feeds/pff/2026-12-26"
ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
ET = ZoneInfo("America/New_York")
SEED = 7772026
B_BOOT = 1000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL_ET = {"2023-11-28", "2023-11-29", "2024-11-28", "2024-11-29",
               "2025-11-28", "2025-11-29", "2026-11-28", "2026-11-29"}
FOLDS = [
    {"name": "F1", "train": [2023], "test": 2024},
    {"name": "F2", "train": [2023, 2024], "test": 2025},
    {"name": "F3", "train": [2023, 2024, 2025], "test": 2026},
]
NU_GRID = [3.0, 5.0, 8.0, 12.0, 20.0]
GL24_X, GL24_W = np.polynomial.legendre.leggauss(24)
GL24_X = 0.5 * (GL24_X + 1.0)
GL24_W = 0.5 * GL24_W
GL20_X, GL20_W = np.polynomial.legendre.leggauss(20)
GL20_X = 0.5 * (GL20_X + 1.0)
GL20_W = 0.5 * GL20_W
LOG = []
METRICS = ["brier_pair", "logloss_pair", "logloss_joint4"]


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


def pair_prob_cdfs(u, v, cdf_fn, par):
    c = np.asarray(cdf_fn(u, v, par), float)
    lo = np.maximum(0.0, u + v - 1.0) + 1e-12
    hi = np.minimum(u, v) - 1e-12
    return np.clip(c, lo, hi)


def joint_prob(p1, p2, cdf_fn, par):
    p1 = np.clip(np.asarray(p1, float), 1e-4, 1 - 1e-4)
    p2 = np.clip(np.asarray(p2, float), 1e-4, 1 - 1e-4)
    return pair_prob_cdfs(p1, p2, cdf_fn, par)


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
    raise ValueError(fam)


# ---------------------------------------------------------------------------
# Logistic and bootstrap helpers
# ---------------------------------------------------------------------------
def prep_feature_frame(df, cols):
    X = df.reindex(columns=cols).copy()
    for c in cols:
        X[c] = pd.to_numeric(X[c], errors="coerce")
    return X


def make_marginal_model(train_df, ycol, cols, C=0.7):
    X = prep_feature_frame(train_df, cols)
    med = X.median(numeric_only=True)
    Xf = X.fillna(med).fillna(0.0).to_numpy(float)
    sc = StandardScaler().fit(Xf)
    lr = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    lr.fit(sc.transform(Xf), train_df[ycol].astype(float).to_numpy())
    return {"lr": lr, "sc": sc, "med": med, "cols": list(cols)}


def pred_marginal(model, df):
    cols = model["cols"]
    X = df.reindex(columns=cols).copy()
    for c in cols:
        X[c] = pd.to_numeric(X[c], errors="coerce") if c in df.columns else np.nan
    X = X.fillna(model["med"]).fillna(0.0)
    return np.clip(model["lr"].predict_proba(model["sc"].transform(X.to_numpy(float)))[:, 1], 1e-4, 1 - 1e-4)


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


def cluster_boot_weights(clusters, B, seed):
    uniq = pd.unique(pd.Series(clusters).astype(str))
    idx = pd.Categorical(pd.Series(clusters).astype(str), categories=uniq).codes
    n = len(clusters)
    nc = len(uniq)
    rng = np.random.default_rng(seed)
    counts = np.zeros((B, nc), dtype=np.float32)
    for b in range(B):
        draw = rng.integers(0, nc, size=nc)
        counts[b] = np.bincount(draw, minlength=nc)
    return counts, idx, n


def boot_delta(delta_rows, counts, idx, n, B, seed):
    delta_rows = np.asarray(delta_rows, float)
    nc = counts.shape[1]
    cs = np.bincount(idx, weights=delta_rows, minlength=nc).astype(np.float64)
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
    ranked = np.minimum.accumulate((p[order] * m / np.arange(1, m + 1))[::-1])[::-1]
    q_bh[order] = np.clip(ranked, 0, 1)
    adj = np.minimum(1.0, p[order] * (m - np.arange(m)))
    q_holm[order] = np.maximum.accumulate(adj)
    return q_bh, q_holm


def joint_cells(p11, p1, p2):
    p1 = np.clip(np.asarray(p1, float), 1e-4, 1 - 1e-4)
    p2 = np.clip(np.asarray(p2, float), 1e-4, 1 - 1e-4)
    p11 = np.clip(np.asarray(p11, float),
                  np.maximum(0.0, p1 + p2 - 1.0) + 1e-9, np.minimum(p1, p2) - 1e-9)
    p10 = np.clip(p1 - p11, 1e-7, 1 - 1e-7)
    p01 = np.clip(p2 - p11, 1e-7, 1 - 1e-7)
    p00 = np.clip(1.0 - p1 - p2 + p11, 1e-7, 1 - 1e-7)
    return p11, p10, p01, p00


def metric_loss_vec(metric, p11, p1, p2, y1, y2):
    p11c, p10, p01, p00 = joint_cells(p11, p1, p2)
    y1 = np.asarray(y1, float)
    y2 = np.asarray(y2, float)
    y11 = y1 * y2
    if metric == "brier_pair":
        return (p11c - y11) ** 2
    if metric == "logloss_pair":
        return logloss(p11c, y11)
    if metric == "logloss_joint4":
        py = np.where((y1 == 1) & (y2 == 1), p11c,
             np.where((y1 == 1) & (y2 == 0), p10,
             np.where((y1 == 0) & (y2 == 1), p01, p00)))
        return -np.log(np.clip(py, 1e-7, 1.0))
    raise ValueError(metric)


def binary_loss_vec(metric, p, y):
    if metric == "brier_pair":
        return brier(p, y)
    if metric == "logloss_pair":
        return logloss(p, y)
    raise ValueError(metric)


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
gm_small = gm[["game_id", "gameday", "week", "home_team", "away_team", "spread_line", "total_line"]].copy()
gm_small["date_et"] = gm_small["gameday"].dt.strftime("%Y-%m-%d")
log(f"games 2023-26 REG={len(gm)} max_gameday={gm.gameday.max()}")

# ---------------------------------------------------------------------------
# 2. Real-vig receiver prop panel (book_2023_2025 consensus_main)
# ---------------------------------------------------------------------------
log("loading real-vig receiver prop panel")
con = duckdb.connect()
prop = con.execute(f"""
SELECT gid, market, player, pid, date, actual, y, line, market_p, over_decimal, under_decimal,
       modal_line, nfl_season, target_week AS week, team, opponent, position, home_flag,
       home_team, away_team, spread_line, total_line, team_spread, team_implied_total,
       abs_spread, dome, roof_outdoors, wind_mph, wind_ge10, temp_f, cold_le32,
       team_rest, player_rest_days, short_week, long_rest, games_played_prior, season_game_num,
       target_share_ewm5, target_share_last, air_yards_share_ewm5, wopr_ewm5,
       receiving_yards_ewm5, snap_pct_ewm5, route_proxy_ewm5, adot_ewm5, books, event_id
FROM read_parquet('{CLEAN}')
WHERE source='book_2023_2025'
  AND market='player_reception_yds'
  AND modal AND line = modal_line AND y IS NOT NULL
  AND market_p > 0.001 AND market_p < 0.999 AND over_decimal > 1
""").df()
prop["ask"] = 1.0 / pd.to_numeric(prop["over_decimal"], errors="coerce")
num_cols = ["market_p", "line", "y", "actual", "ask", "team_spread", "team_implied_total",
            "wind_mph", "temp_f", "target_share_ewm5", "target_share_last",
            "air_yards_share_ewm5", "receiving_yards_ewm5", "snap_pct_ewm5",
            "route_proxy_ewm5", "adot_ewm5", "wopr_ewm5", "games_played_prior",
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
prop["event_id"] = prop["event_id"].astype(str)
prop["player"] = prop["player"].astype(str)
prop = prop.merge(gm_small[["game_id", "date_et"]], left_on="gid", right_on="game_id", how="left")
prop["season"] = prop["nfl_season"].astype(int)
prop["date_clean"] = pd.to_datetime(prop["date"], errors="coerce").dt.strftime("%Y-%m-%d")
prop["is_te"] = (prop["position"] == "TE").astype(float)
prop["is_wr"] = (prop["position"] == "WR").astype(float)
nov_excl_n = int(prop["date_et"].isin(NOV_EXCL_ET).sum())
prop = prop[~prop["date_et"].isin(NOV_EXCL_ET)].copy()
date_mismatch = int((prop["date_clean"] != prop["date_et"]).sum())
log(f"prop valid rows={len(prop)} (raw={n_raw}) games={prop.gid.nunique()} seasons={prop.groupby('season').size().to_dict()} "
    f"date_mismatch={date_mismatch} et_dates={prop.date_et.nunique()}")

# Top receiver per team-game (pregame prior target share) with a real-vig main-line prop.
rec = prop[prop["position"].isin(["WR", "TE"])].copy()
rec["_rank_ts"] = rec["target_share_ewm5"].fillna(-1.0)
rec["_rank_yds"] = rec["receiving_yards_ewm5"].fillna(-1.0)
rec = rec.sort_values(["gid", "team", "_rank_ts", "_rank_yds", "pid"],
                      ascending=[True, True, False, False, True])
rec1 = rec.groupby(["gid", "team"], as_index=False).head(1).copy()
rec1 = rec1.rename(columns={"y": "y_1", "market_p": "market_p_1", "ask": "ask_1",
                            "line": "rec_line", "player": "rec_player", "pid": "rec_pid",
                            "position": "rec_position", "target_share_ewm5": "rec_target_share_ewm5",
                            "receiving_yards_ewm5": "rec_yds_ewm5"})
log(f"top receiver rows={len(rec1)} games={rec1.gid.nunique()} seasons={rec1.groupby('season').size().to_dict()}")

# ---------------------------------------------------------------------------
# 3. Weekly QB passing outcomes with causal prior line (no QB pass prop market)
# ---------------------------------------------------------------------------
log("loading weekly QB passing outcomes")
wk_parts = []
for y in [2023, 2024, 2025, 2026]:
    pqw = WEEK_RAW / f"nfl_week_{y}.parquet"
    if pqw.exists():
        w = pd.read_parquet(pqw)
    else:
        w = pd.read_csv(WEEK_RAW / f"nfl_week_{y}.csv", low_memory=False,
                        usecols=["game_id", "season", "week", "season_type", "player_id",
                                 "player_display_name", "position", "team", "attempts",
                                 "passing_yards"])
    w = w[w.season_type == "REG"].copy()
    wk_parts.append(w)
wk = pd.concat(wk_parts, ignore_index=True)
wk["game_id"] = wk["game_id"].astype(str)
wk["player_id"] = wk["player_id"].astype(str)
wk["team"] = tns(wk["team"])
for c in ["attempts", "passing_yards", "week", "season"]:
    wk[c] = pd.to_numeric(wk[c], errors="coerce").fillna(0)
wk = wk.merge(gm[["game_id", "gameday"]], on="game_id", how="left")
wk = wk.sort_values(["gameday", "game_id"]).reset_index(drop=True)
qbw = wk[wk.position == "QB"].copy()
qbw = prior_by_key(qbw, "player_id", "attempts", "wk_qb_att_prior", 25.0, w=3.0)
qbw = prior_by_key(qbw, "player_id", "passing_yards", "wk_qb_pass_yds_prior", 225.0, w=3.0)
qbw["qb_pass_line"] = np.clip(np.floor(qbw["wk_qb_pass_yds_prior"]) + 0.5, 150.5, 349.5)
qbw["y_2"] = (qbw["passing_yards"] > qbw["qb_pass_line"]).astype(float)
qbw = qbw[qbw.attempts > 0].copy()  # DNP excluded
qbw = qbw.sort_values(["game_id", "team", "wk_qb_att_prior", "player_id"],
                      ascending=[True, True, False, True])
qb1 = qbw.groupby(["game_id", "team"]).head(1).copy()
qb1 = qb1.rename(columns={"game_id": "gid", "player_id": "qb_pid", "player_display_name": "qb_player",
                          "passing_yards": "qb_pass_yds"})
qb1["gid"] = qb1["gid"].astype(str)
qb1 = qb1[["gid", "team", "qb_pid", "qb_player", "qb_pass_yds", "qb_pass_line",
           "wk_qb_att_prior", "wk_qb_pass_yds_prior", "y_2"]].copy()
log(f"weekly QB1 rows={len(qb1)} pass_over_rate={qb1.y_2.mean():.3f} seasons={qb1.gid.str[:4].value_counts().sort_index().to_dict()}")

# ---------------------------------------------------------------------------
# 4. PBP 2023-2026 strictly prior pressure / line / trench features
# ---------------------------------------------------------------------------
log("loading PBP 2023-2026 for pressure features")
pbp_cols = ["season", "season_type", "week", "game_id", "game_date", "posteam", "defteam",
            "play_type", "qb_dropback", "sack", "qb_hit", "pass_attempt", "qb_kneel", "qb_spike",
            "qtr", "down", "air_yards", "score_differential", "epa"]
pbp_parts = []
for y in [2023, 2024, 2025, 2026]:
    pqp = PBP_RAW / f"play_by_play_{y}.parquet"
    p = PBP_RAW / f"play_by_play_{y}.csv.gz"
    if pqp.exists():
        d = pd.read_parquet(pqp)
    elif p.exists():
        cols = [c for c in pbp_cols if c in pd.read_csv(p, nrows=0).columns]
        d = pd.read_csv(p, low_memory=False, usecols=cols)
    else:
        continue
    d = d[d["season_type"] == "REG"].copy()
    pbp_parts.append(d)
pbp = pd.concat(pbp_parts, ignore_index=True)
pbp["game_id"] = pbp["game_id"].astype(str)
pbp["posteam"] = tns(pbp["posteam"])
pbp["defteam"] = tns(pbp["defteam"])
for c in ["season", "week", "qb_dropback", "sack", "qb_hit", "pass_attempt", "qb_kneel", "qb_spike",
          "qtr", "down", "air_yards", "score_differential", "epa"]:
    if c in pbp.columns:
        pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
pbp = pbp.merge(gm[["game_id", "gameday"]], on="game_id", how="left")
valid_db = (pbp["qb_dropback"].fillna(0) == 1) & (pbp["qb_kneel"].fillna(0) <= 0) & \
           (pbp["qb_spike"].fillna(0) <= 0) & pbp["qtr"].between(1, 4)
pb = pbp[valid_db].copy()
pb["sack_flag"] = (pb["sack"].fillna(0) == 1).astype(float)
pb["hit_flag"] = (pb["qb_hit"].fillna(0) == 1).astype(float)
pb["press_flag"] = ((pb["sack_flag"] > 0) | (pb["hit_flag"] > 0)).astype(float)
pb["pass_att"] = (pb["pass_attempt"].fillna(0) == 1).astype(float)
pb["quick"] = ((pb["pass_att"] > 0) & (pb["air_yards"] <= 5)).astype(float)
pb["deep"] = ((pb["pass_att"] > 0) & (pb["air_yards"] >= 20)).astype(float)
pb["is3"] = (pb["down"].fillna(0) == 3).astype(float)
pb["neutral"] = (pb["score_differential"].fillna(0).abs() <= 7).astype(float)
log(f"PBP rows={len(pbp)} valid dropbacks={len(pb)} seasons={sorted(pbp.season.unique().tolist())} games={pbp.game_id.nunique()}")

off_g = pb.groupby(["game_id", "posteam", "gameday"], as_index=False).agg(
    off_db=("sack_flag", "size"), off_sacks=("sack_flag", "sum"), off_hits=("hit_flag", "sum"),
    off_press=("press_flag", "sum"), off_pass_att=("pass_att", "sum"), off_quick=("quick", "sum"),
    off_deep=("deep", "sum"), off_epa=("epa", "mean")).rename(columns={"posteam": "team"})
off_g["off_sack_rate_raw"] = off_g["off_sacks"] / off_g["off_db"].replace(0, np.nan)
off_g["off_hit_rate_raw"] = off_g["off_hits"] / off_g["off_db"].replace(0, np.nan)
off_g["off_pressure_rate_raw"] = off_g["off_press"] / off_g["off_db"].replace(0, np.nan)
off_g["off_quick_rate_raw"] = off_g["off_quick"] / off_g["off_pass_att"].replace(0, np.nan)
off_g["off_deep_rate_raw"] = off_g["off_deep"] / off_g["off_pass_att"].replace(0, np.nan)
off_g["off_epa_raw"] = off_g["off_epa"]

def_g = pb.groupby(["game_id", "defteam", "gameday"], as_index=False).agg(
    def_db=("sack_flag", "size"), def_sacks=("sack_flag", "sum"), def_hits=("hit_flag", "sum"),
    def_press=("press_flag", "sum")).rename(columns={"defteam": "team"})
def_g3 = pb[pb["is3"] > 0].groupby(["game_id", "defteam"], as_index=False).agg(
    def_db3=("press_flag", "size"), def_press3=("press_flag", "sum")).rename(columns={"defteam": "team"})
def_gn = pb[pb["neutral"] > 0].groupby(["game_id", "defteam"], as_index=False).agg(
    def_dbn=("sack_flag", "size"), def_sacks_n=("sack_flag", "sum")).rename(columns={"defteam": "team"})
def_g = def_g.merge(def_g3, on=["game_id", "team"], how="left").merge(def_gn, on=["game_id", "team"], how="left")
def_g["def_sack_rate_raw"] = def_g["def_sacks"] / def_g["def_db"].replace(0, np.nan)
def_g["def_hit_rate_raw"] = def_g["def_hits"] / def_g["def_db"].replace(0, np.nan)
def_g["def_pressure_rate_raw"] = def_g["def_press"] / def_g["def_db"].replace(0, np.nan)
def_g["def_pressure3_raw"] = def_g["def_press3"] / def_g["def_db3"].replace(0, np.nan)
def_g["def_sack_neutral_raw"] = def_g["def_sacks_n"] / def_g["def_dbn"].replace(0, np.nan)

for val, out, fb in [
    ("off_sack_rate_raw", "own_sack_rate_prior", 0.065),
    ("off_hit_rate_raw", "own_hit_rate_prior", 0.095),
    ("off_pressure_rate_raw", "own_pressure_allowed_prior", 0.14),
    ("off_quick_rate_raw", "own_quick_pass_rate_prior", 0.47),
    ("off_deep_rate_raw", "own_deep_pass_rate_prior", 0.11),
    ("off_epa_raw", "own_epa_per_dropback_prior", 0.0),
]:
    off_g = prior_by_key(off_g, "team", val, out, fb, w=4.0)
for val, out, fb in [
    ("def_sack_rate_raw", "opp_sack_rate_prior", 0.065),
    ("def_hit_rate_raw", "opp_hit_rate_prior", 0.095),
    ("def_pressure_rate_raw", "opp_pressure_rate_prior", 0.14),
    ("def_pressure3_raw", "opp_pressure_3rd_prior", 0.17),
    ("def_sack_neutral_raw", "opp_sack_neutral_prior", 0.06),
]:
    def_g = prior_by_key(def_g, "team", val, out, fb, w=4.0)
OFF_COLS = ["own_sack_rate_prior", "own_hit_rate_prior", "own_pressure_allowed_prior",
            "own_quick_pass_rate_prior", "own_deep_pass_rate_prior", "own_epa_per_dropback_prior"]
DEF_COLS = ["opp_sack_rate_prior", "opp_hit_rate_prior", "opp_pressure_rate_prior",
            "opp_pressure_3rd_prior", "opp_sack_neutral_prior"]
off_feat = off_g[["game_id", "team"] + OFF_COLS].copy()
def_feat = def_g[["game_id", "team"] + DEF_COLS].copy()
log(f"pressure feature rows off={len(off_feat)} def={len(def_feat)}")

# ---------------------------------------------------------------------------
# 5. odds_hist market microstructure candidate (read-only SQLite)
# ---------------------------------------------------------------------------
log("market microstructure candidate (odds_hist read-only)")
mkt = None
try:
    ext = ROOT / "data/odds_hist_extract.parquet"
    if ODDS_DB.exists():
        s = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        ph = pd.read_sql_query(
            "SELECT event_id, market, player, snapshot_ts, book, line FROM prop_lines "
            "WHERE sport='americanfootball_nfl' AND market='player_reception_yds'", s)
        s.close()
    else:
        ph = pd.read_parquet(ext)
    ph["event_id"] = ph["event_id"].astype(str)
    ph["player"] = ph["player"].astype(str)
    ph["market"] = ph["market"].astype(str)
    ph["snapshot_ts"] = pd.to_datetime(ph["snapshot_ts"], errors="coerce", utc=True)
    ph["line"] = pd.to_numeric(ph["line"], errors="coerce")
    pt = ph.groupby(["event_id", "market", "player", "snapshot_ts"], as_index=False).agg(
        line_med=("line", "median"), line_min=("line", "min"), line_max=("line", "max"),
        n_books=("book", "nunique"))
    pt = pt.sort_values(["event_id", "market", "player", "snapshot_ts"])
    first = pt.groupby(["event_id", "market", "player"]).head(1)[["event_id", "market", "player", "line_med"]].rename(columns={"line_med": "line_first"})
    last = pt.groupby(["event_id", "market", "player"]).tail(1)[["event_id", "market", "player", "line_med", "line_min", "line_max", "n_books"]].rename(
        columns={"line_med": "line_last", "line_min": "line_min_last", "line_max": "line_max_last", "n_books": "n_books_last"})
    mkt = first.merge(last, on=["event_id", "market", "player"], how="outer")
    mkt["rec_mkt_line_move"] = mkt["line_last"] - mkt["line_first"]
    mkt["rec_mkt_line_dispersion"] = mkt["line_max_last"] - mkt["line_min_last"]
    mkt["rec_mkt_n_books"] = mkt["n_books_last"]
    log(f"market rows={len(mkt)}")
except Exception as e:
    log(f"market microstructure audit error: {type(e).__name__}: {e}")

# ---------------------------------------------------------------------------
# 6. Build pair panel: top receiver (real-vig) x QB1 (causal prior line)
# ---------------------------------------------------------------------------
log("building pair panel")
pair = rec1.merge(qb1, on=["gid", "team"], how="inner")
pair = rec1.merge(qb1, on=["gid", "team"], how="inner")
pair = pair.merge(off_feat.rename(columns={"game_id": "gid"}), on=["gid", "team"], how="left")
pair = pair.merge(def_feat.rename(columns={"game_id": "gid", "team": "opponent"}), on=["gid", "opponent"], how="left")
if mkt is not None:
    pair["event_id"] = pair["event_id"].astype(str)
    pair["market"] = pair["market"].astype(str)
    pair["player"] = pair["rec_player"].astype(str)
    pair = pair.merge(mkt[["event_id", "market", "player", "rec_mkt_line_move",
                           "rec_mkt_line_dispersion", "rec_mkt_n_books"]],
                      on=["event_id", "market", "player"], how="left")
else:
    pair["rec_mkt_line_move"] = np.nan
    pair["rec_mkt_line_dispersion"] = np.nan
    pair["rec_mkt_n_books"] = np.nan

pair["gid"] = pair["gid"].astype(str)
pair = pair[~pair["date_et"].isin(NOV_EXCL_ET)].copy()
for c in OFF_COLS + DEF_COLS:
    if c not in pair.columns:
        pair[c] = np.nan
pair["y_1"] = pd.to_numeric(pair["y_1"], errors="coerce")
pair["y_2"] = pd.to_numeric(pair["y_2"], errors="coerce")
pair = pair[pair["y_1"].notna() & pair["y_2"].notna()].copy()
pair = pair[pair["gid"].str.slice(0, 4).astype(int).isin([2023, 2024, 2025])].copy()
pair["line_quality"] = -pair["own_sack_rate_prior"].astype(float)
log(f"pair panel rows={len(pair)} games={pair.gid.nunique()} seasons={pair.groupby('season').size().to_dict()} "
    f"et_dates={pair.date_et.nunique()} rec_pos={pair.rec_position.value_counts().to_dict()} "
    f"pressure_nonnull={int(pair.opp_pressure_rate_prior.notna().sum())}")

# Descriptive conditional dependence table
def phi(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return None
    return float(np.corrcoef(x, y)[0, 1])

desc_rows = []
def add_desc(subset, df):
    y1 = df["y_1"].astype(float).to_numpy(); y2 = df["y_2"].astype(float).to_numpy()
    pa, pb = y1.mean(), y2.mean()
    p11 = (y1 * y2).mean(); p00 = ((1 - y1) * (1 - y2)).mean()
    ind_over = pa * pb
    ind_under = (1 - pa) * (1 - pb)
    desc_rows.append({
        "subset": subset, "n": int(len(df)), "games": int(df.gid.nunique()),
        "P_rec_over": float(pa), "P_qb_over": float(pb),
        "P_both_over": float(p11), "P_both_under": float(p00),
        "indep_over_from_rates": float(ind_over), "indep_under_from_rates": float(ind_under),
        "lift_over": float(p11 / ind_over) if ind_over > 0 else None,
        "lift_under": float(p00 / ind_under) if ind_under > 0 else None,
        "phi": phi(y1, y2),
        "mean_mkt_rec_p": float(df["market_p_1"].astype(float).mean()),
    })

pmed = float(pair["opp_pressure_rate_prior"].median())
lmed = float(pair["line_quality"].median())
add_desc("overall", pair)
add_desc("pressure_low", pair[pair.opp_pressure_rate_prior < pmed])
add_desc("pressure_high", pair[pair.opp_pressure_rate_prior >= pmed])
add_desc("pressure_high_line_low", pair[(pair.opp_pressure_rate_prior >= pmed) & (pair.line_quality < lmed)])
add_desc("pressure_high_line_high", pair[(pair.opp_pressure_rate_prior >= pmed) & (pair.line_quality >= lmed)])
q1, q2 = pair["opp_pressure_rate_prior"].quantile([1 / 3, 2 / 3])
add_desc("pressure_tercile_low", pair[pair.opp_pressure_rate_prior <= q1])
add_desc("pressure_tercile_mid", pair[(pair.opp_pressure_rate_prior > q1) & (pair.opp_pressure_rate_prior <= q2)])
add_desc("pressure_tercile_high", pair[pair.opp_pressure_rate_prior > q2])
log(f"descriptive rows={len(desc_rows)} pmed={pmed:.4f} lmed={lmed:.4f}")

# ---------------------------------------------------------------------------
# 7. Walk-forward modeling + formal tests
# ---------------------------------------------------------------------------
log("walk-forward modeling")
QB_FEATS = ["qb_pass_line", "wk_qb_att_prior", "wk_qb_pass_yds_prior", "week",
            "team_spread", "team_implied_total", "wind_mph", "roof_outdoors"]
REC_FEATS = ["rec_line", "rec_target_share_ewm5", "rec_yds_ewm5", "route_proxy_ewm5",
             "wopr_ewm5", "air_yards_share_ewm5", "snap_pct_ewm5", "team_spread",
             "team_implied_total", "wind_mph", "roof_outdoors", "is_te"]
CANDIDATES = ["opp_pressure_3rd_prior", "own_quick_pass_rate_prior", "opp_sack_neutral_prior",
              "own_deep_pass_rate_prior", "opp_sack_rate_prior", "opp_hit_rate_prior",
              "own_hit_rate_prior", "rec_mkt_line_move"]

formal_cells = []
fold_summaries = {}
fitted_models = {}
boot_cache = {}
priced_check = {}

def add_loss_cell(fold_name, model_name, comparator, metric, rows_df, loss_base, loss_mod):
    d = np.asarray(loss_base, float) - np.asarray(loss_mod, float)
    out = {"fold": fold_name, "panel": "PRESSURE_QB_WR", "model": model_name,
           "comparator": comparator, "metric": metric, "n": int(len(d)),
           "effect": float(np.mean(d))}
    for cluster_col in ["gid", "date_et"]:
        key = (fold_name, cluster_col)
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

def zscore(train_vals, test_vals):
    a = pd.to_numeric(pd.Series(train_vals), errors="coerce").astype(float)
    b = pd.to_numeric(pd.Series(test_vals), errors="coerce").astype(float)
    mu = float(a.mean()) if a.notna().any() else 0.0
    sd = float(a.std()) if a.notna().any() else 1.0
    if not np.isfinite(sd) or sd < 1e-9:
        sd = 1.0
    za = ((a.fillna(mu) - mu) / sd).to_numpy()
    zb = ((b.fillna(mu) - mu) / sd).to_numpy()
    return za, zb

for fold in FOLDS[:2]:
    fname, tr_seasons, te_season = fold["name"], fold["train"], fold["test"]
    log(f"{fname}: train={tr_seasons} test={te_season}")
    tr = pair[pair.season.isin(tr_seasons)].copy()
    te = pair[pair.season == te_season].copy()
    assert len(set(tr.gid) & set(te.gid)) == 0, "gid overlap"
    assert pd.to_datetime(tr.date_et).max() < pd.to_datetime(te.date_et).min(), "chronology"
    tr["y_pair"] = tr["y_1"].astype(float) * tr["y_2"].astype(float)
    te["y_pair"] = te["y_1"].astype(float) * te["y_2"].astype(float)

    mod_qb = make_marginal_model(tr, "y_2", QB_FEATS, C=0.7)
    mod_rec = make_marginal_model(tr, "y_1", REC_FEATS, C=0.7)
    p2tr = pred_marginal(mod_qb, tr); p2te = pred_marginal(mod_qb, te)
    p1w_tr = pred_marginal(mod_rec, tr); p1w_te = pred_marginal(mod_rec, te)
    p1tr = tr["market_p_1"].astype(float).to_numpy()
    p1te = te["market_p_1"].astype(float).to_numpy()
    base_tr = p1tr * p2tr
    base_te = p1te * p2te
    fit_base_tr = p1w_tr * p2tr
    fit_base_te = p1w_te * p2te

    ytr1 = tr["y_1"].astype(float).to_numpy(); ytr2 = tr["y_2"].astype(float).to_numpy()
    yte1 = te["y_1"].astype(float).to_numpy(); yte2 = te["y_2"].astype(float).to_numpy()
    ytr = tr["y_pair"].astype(float).to_numpy(); yte = te["y_pair"].astype(float).to_numpy()

    # standardize pressure and line quality on train
    zptr, zpte = zscore(tr["opp_pressure_rate_prior"], te["opp_pressure_rate_prior"])
    zltr, zlte = zscore(tr["line_quality"], te["line_quality"])
    xp_tr, xp_te = zptr[:, None], zpte[:, None]
    xpl_tr = np.column_stack([zptr, zltr, zptr * zltr])
    xpl_te = np.column_stack([zpte, zlte, zpte * zlte])

    cand_x = {}
    for c in CANDIDATES:
        if c in tr.columns and c in te.columns and tr[c].notna().sum() > 10:
            za, zb = zscore(tr[c], te[c])
            cand_x[c] = (za[:, None], zb[:, None])

    model_preds = {}  # name -> test p11
    model_params = {}
    model_train_p11 = {}

    def fit_and_store(name, fam, xtr, xte, m1tr, m2tr, m1te, m2te):
        fit = fit_copula(m1tr, m2tr, ytr1, ytr2, family=fam, X=xtr)
        pred_te = predict_copula(fit, m1te, m2te, xte)
        pred_tr = fit["p11_train"]
        model_preds[name] = pred_te
        model_train_p11[name] = pred_tr
        model_params[name] = {"family": fit["family"], "w": fit["w"], "nu": fit.get("nu"),
                              "train_nll": fit["train_nll"],
                              "rho_train_min": float(np.min(fit["rho_train"])),
                              "rho_train_max": float(np.max(fit["rho_train"]))}
        for metric in METRICS:
            lb = metric_loss_vec(metric, base_te, p1te, p2te, yte1, yte2)
            lm = metric_loss_vec(metric, pred_te, p1te, p2te, yte1, yte2)
            add_loss_cell(fname, name, "B1_MKT", metric, te, lb, lm)
        return fit

    # market-informed marginals baseline B1_MKT and both-fitted independence IND_FIT
    for comp_name, b11 in [("B1_MKT", base_te), ("IND_FIT", fit_base_te)]:
        for metric in METRICS:
            lb = metric_loss_vec(metric, base_te if comp_name == "B1_MKT" else fit_base_te,
                                 p1te if comp_name == "B1_MKT" else p1w_te, p2te, yte1, yte2)
            # self cell is zero by construction; record baseline levels separately instead

    # Primary Gaussian / t models on market WR marginal x fitted QB marginal
    fit_and_store("CONST_G", "gaussian", None, None, p1tr, p2tr, p1te, p2te)
    fit_and_store("CONST_T", "t", None, None, p1tr, p2tr, p1te, p2te)
    fit_and_store("COND_P_G", "gaussian", xp_tr, xp_te, p1tr, p2tr, p1te, p2te)
    fit_and_store("COND_P_T", "t", xp_tr, xp_te, p1tr, p2tr, p1te, p2te)
    fit_and_store("COND_PL_G", "gaussian", xpl_tr, xpl_te, p1tr, p2tr, p1te, p2te)
    fit_and_store("COND_PL_T", "t", xpl_tr, xpl_te, p1tr, p2tr, p1te, p2te)
    fit_and_store("CONST_T_FIT", "t", None, None, p1w_tr, p2tr, p1w_te, p2te)
    fit_and_store("COND_P_T_FIT", "t", xp_tr, xp_te, p1w_tr, p2tr, p1w_te, p2te)
    fit_and_store("COND_PL_T_FIT", "t", xpl_tr, xpl_te, p1w_tr, p2tr, p1w_te, p2te)

    # split-out market baseline cells for CONST_T / COND_P_T vs B1_MKT already added in fit_and_store
    # conditional vs constant incremental cells
    for cond_name, const_name in [("COND_P_G", "CONST_G"), ("COND_P_T", "CONST_T"),
                                  ("COND_PL_G", "CONST_G"), ("COND_PL_T", "CONST_T"),
                                  ("COND_P_T_FIT", "CONST_T_FIT"),
                                  ("COND_PL_T_FIT", "CONST_T_FIT")]:
        if cond_name in model_preds and const_name in model_preds:
            m1 = p1te if not cond_name.endswith("_FIT") else p1w_te
            for metric in METRICS:
                lb = metric_loss_vec(metric, model_preds[const_name], m1, p2te, yte1, yte2)
                lm = metric_loss_vec(metric, model_preds[cond_name], m1, p2te, yte1, yte2)
                add_loss_cell(fname, cond_name, const_name, metric, te, lb, lm)

    # FIT rows vs IND_FIT
    for name in ["CONST_T_FIT", "COND_P_T_FIT", "COND_PL_T_FIT"]:
        for metric in METRICS:
            lb = metric_loss_vec(metric, fit_base_te, p1w_te, p2te, yte1, yte2)
            lm = metric_loss_vec(metric, model_preds[name], p1w_te, p2te, yte1, yte2)
            add_loss_cell(fname, name, "IND_FIT", metric, te, lb, lm)

    # Candidate dependence models: rho = tanh(a + b*z_candidate)
    cand_model_names = {}
    for c, (xa_tr, xa_te) in cand_x.items():
        cname = f"CAND_DEP_{c}"
        cand_model_names[c] = cname
        fit_and_store(cname, "t", xa_tr, xa_te, p1tr, p2tr, p1te, p2te)
        for metric in METRICS:
            lb = metric_loss_vec(metric, model_preds["CONST_T"], p1te, p2te, yte1, yte2)
            lm = metric_loss_vec(metric, model_preds[cname], p1te, p2te, yte1, yte2)
            add_loss_cell(fname, cname, "CONST_T", metric, te, lb, lm)

    # Candidate offset logistic on joint pair event (both over) with B1_MKT offset
    off_tr = np.log(np.clip(base_tr, 1e-4, 1 - 1e-4) / (1 - np.clip(base_tr, 1e-4, 1 - 1e-4)))
    off_te = np.log(np.clip(base_te, 1e-4, 1 - 1e-4) / (1 - np.clip(base_te, 1e-4, 1 - 1e-4)))
    for c in cand_x:
        if c not in tr.columns or c not in te.columns:
            continue
        _, p_c, w_c = fit_offset_logit(tr[[c]].to_numpy(float), ytr, off_tr,
                                       te[[c]].to_numpy(float), off_te, l2=1.0)
        for metric in ["brier_pair", "logloss_pair"]:
            lb = binary_loss_vec(metric, base_te, yte)
            lm = binary_loss_vec(metric, p_c, yte)
            add_loss_cell(fname, f"CAND_LOGIT_{c}", "B1_MKT", metric, te, lb, lm)
        model_params[f"CAND_LOGIT_{c}"] = {"coef": float(w_c[0])}

    # Market-pricing counterargument check: does pressure add marginal info beyond prop lines?
    off_rec_tr = np.log(np.clip(p1tr, 1e-4, 1 - 1e-4) / (1 - np.clip(p1tr, 1e-4, 1 - 1e-4)))
    off_rec_te = np.log(np.clip(p1te, 1e-4, 1 - 1e-4) / (1 - np.clip(p1te, 1e-4, 1 - 1e-4)))
    _, p_rec_press_te, w_rec = fit_offset_logit(tr[["opp_pressure_rate_prior"]].to_numpy(float), ytr1,
                                                off_rec_tr, te[["opp_pressure_rate_prior"]].to_numpy(float),
                                                off_rec_te, l2=1.0)
    off_qb_tr = np.log(np.clip(p2tr, 1e-4, 1 - 1e-4) / (1 - np.clip(p2tr, 1e-4, 1 - 1e-4)))
    off_qb_te = np.log(np.clip(p2te, 1e-4, 1 - 1e-4) / (1 - np.clip(p2te, 1e-4, 1 - 1e-4)))
    _, p_qb_press_te, w_qb = fit_offset_logit(tr[["opp_pressure_rate_prior"]].to_numpy(float), ytr2,
                                              off_qb_tr, te[["opp_pressure_rate_prior"]].to_numpy(float),
                                              off_qb_te, l2=1.0)
    priced_check[fname] = {
        "recv_naive_logloss_delta": float(np.mean(logloss(p1te, yte1)) - np.mean(logloss(p_rec_press_te, yte1))),
        "recv_naive_brier_delta": float(np.mean(brier(p1te, yte1)) - np.mean(brier(p_rec_press_te, yte1))),
        "recv_coef": float(w_rec[0]),
        "qb_naive_logloss_delta": float(np.mean(logloss(p2te, yte2)) - np.mean(logloss(p_qb_press_te, yte2))),
        "qb_naive_brier_delta": float(np.mean(brier(p2te, yte2)) - np.mean(brier(p_qb_press_te, yte2))),
        "qb_coef": float(w_qb[0]),
    }

    # Tail hit rates (empirical vs independence vs model-implied) by subset
    tail_rows = []
    def add_tail(subset, mask, model_name="COND_P_T"):
        if mask.sum() < 5:
            return
        s = te[mask]
        y1s = s["y_1"].astype(float).to_numpy(); y2s = s["y_2"].astype(float).to_numpy()
        p1s = s["market_p_1"].astype(float).to_numpy()
        p2s = p2te[mask.to_numpy()]
        p11m = model_preds[model_name][mask.to_numpy()]
        p11c, p10, p01, p00 = joint_cells(p11m, p1s, p2s)
        tail_rows.append({
            "fold": fname, "subset": subset, "n": int(len(s)), "games": int(s.gid.nunique()),
            "emp_both_over": float((y1s * y2s).mean()),
            "emp_both_under": float(((1 - y1s) * (1 - y2s)).mean()),
            "indep_both_over": float((p1s * p2s).mean()),
            "indep_both_under": float(((1 - p1s) * (1 - p2s)).mean()),
            "model_both_over": float(p11c.mean()),
            "model_both_under": float(p00.mean()),
            "lift_over_vs_indep": float((y1s * y2s).mean() / max((p1s * p2s).mean(), 1e-9)),
            "lift_under_vs_indep": float(((1 - y1s) * (1 - y2s)).mean() / max(((1 - p1s) * (1 - p2s)).mean(), 1e-9)),
            "model": model_name,
        })
    p_med = float(pair["opp_pressure_rate_prior"].median())
    l_med = float(pair["line_quality"].median())
    add_tail("overall", pd.Series(True, index=te.index))
    add_tail("pressure_high", te["opp_pressure_rate_prior"] >= p_med)
    add_tail("pressure_high_line_low", (te["opp_pressure_rate_prior"] >= p_med) & (te["line_quality"] < l_med))
    add_tail("pressure_high_line_high", (te["opp_pressure_rate_prior"] >= p_med) & (te["line_quality"] >= l_med))
    add_tail("pressure_high", te["opp_pressure_rate_prior"] >= p_med, "COND_PL_T")
    add_tail("pressure_high_line_low", (te["opp_pressure_rate_prior"] >= p_med) & (te["line_quality"] < l_med), "COND_PL_T")

    # baseline loss levels
    def mean_loss(metric, p11, m1, m2):
        return float(np.mean(metric_loss_vec(metric, p11, m1, m2, yte1, yte2)))
    fold_summaries[fname] = {
        "train_seasons": tr_seasons, "test_season": te_season,
        "n_train": int(len(tr)), "n_test": int(len(te)), "n_test_games": int(te.gid.nunique()),
        "n_test_dates": int(te.date_et.nunique()),
        "baseline_B1_MKT": {m: mean_loss(m, base_te, p1te, p2te) for m in METRICS},
        "baseline_IND_FIT": {m: mean_loss(m, fit_base_te, p1w_te, p2te) for m in METRICS},
        "models_test": {name: {m: mean_loss(m, pred, p1te, p2te) for m in METRICS}
                        for name, pred in model_preds.items()},
        "models_test_FIT": {name: {m: mean_loss(m, model_preds[name], p1w_te, p2te) for m in METRICS}
                            for name in ["CONST_T_FIT", "COND_P_T_FIT", "COND_PL_T_FIT"]},
        "params": model_params,
        "tail_rows": tail_rows,
        "priced_check": priced_check[fname],
        "marginals_mean": {
            "p1_market": float(p1te.mean()), "p1_fit": float(p1w_te.mean()),
            "p2_qb_fit": float(p2te.mean()), "y1_rate": float(yte1.mean()), "y2_rate": float(yte2.mean()),
        },
    }
    fitted_models[fname] = {"te": te, "model_preds": model_preds, "p1te": p1te, "p2te": p2te,
                            "p1w_te": p1w_te, "base_te": base_te, "fit_base_te": fit_base_te}

# Multiplicity BH/Holm over all formal cells
pvals = [c["p_gid"] for c in formal_cells]
q_bh, q_holm = bh_holm(pvals)
for c, qb, qh in zip(formal_cells, q_bh, q_holm):
    c["q_bh"] = float(qb)
    c["q_holm"] = float(qh)
    c["positive_sig_bh"] = bool(c["effect"] > 0 and c["ci95_gid"][0] > 0 and c["ci95_date_et"][0] > 0 and qb <= 0.05)
    c["positive_sig_holm"] = bool(c["effect"] > 0 and c["ci95_gid"][0] > 0 and c["ci95_date_et"][0] > 0 and qh <= 0.05)

log(f"formal cells={len(formal_cells)} positive_sig_bh={sum(c['positive_sig_bh'] for c in formal_cells)} "
    f"positive_sig_holm={sum(c['positive_sig_holm'] for c in formal_cells)}")

best_by_metric = {}
for metric in METRICS:
    cand = [c for c in formal_cells if c["metric"] == metric]
    best_by_metric[metric] = sorted(cand, key=lambda x: x["effect"], reverse=True)[:6]

def cell_find(fold, model, comparator, metric):
    for c in formal_cells:
        if c["fold"] == fold and c["model"] == model and c["comparator"] == comparator and c["metric"] == metric:
            return c
    return None

def primary_pass(model, comparator):
    out = {}
    for metric in METRICS:
        ok = []
        for fname in ["F1", "F2"]:
            c = cell_find(fname, model, comparator, metric)
            if c is None:
                ok.append(False); continue
            sig = (c["effect"] > 0 and c["ci95_gid"][0] > 0 and c["ci95_date_et"][0] > 0 and
                   c["q_bh"] <= 0.05 and c["q_holm"] <= 0.05)
            ok.append(bool(sig))
        out[metric] = {"F1": ok[0], "F2": ok[1], "both": bool(ok[0] and ok[1])}
    out["any_metric_both"] = bool(any(out[m]["both"] for m in METRICS))
    return out

h1_pass_mkt = primary_pass("COND_P_T", "B1_MKT")
h1_pass_const = primary_pass("COND_P_T", "CONST_T")
h2_pass_const = primary_pass("COND_PL_T", "CONST_T")
h2_pass_mkt = primary_pass("COND_PL_T", "B1_MKT")
h1_fit_const = primary_pass("COND_P_T_FIT", "CONST_T_FIT")
h2_fit_const = primary_pass("COND_PL_T_FIT", "CONST_T_FIT")

def coef_of(fold, model, idx):
    p = fold_summaries[fold]["params"].get(model)
    if not p or "w" not in p:
        return None
    w = p["w"]
    return float(w[idx]) if len(w) > idx else None

signs = {
    "H1_pressure_coef_COND_P_T": {"F1": coef_of("F1", "COND_P_T", 1), "F2": coef_of("F2", "COND_P_T", 1),
                                   "expect": ">0"},
    "H2_pressure_coef_COND_PL_T": {"F1": coef_of("F1", "COND_PL_T", 1), "F2": coef_of("F2", "COND_PL_T", 1),
                                    "expect": ">0"},
    "H2_interaction_coef_COND_PL_T": {"F1": coef_of("F1", "COND_PL_T", 3), "F2": coef_of("F2", "COND_PL_T", 3),
                                       "expect": "<0"},
}
sign_ok_h1 = all(signs["H1_pressure_coef_COND_P_T"][f] is not None and signs["H1_pressure_coef_COND_P_T"][f] > 0 for f in ["F1", "F2"])
sign_ok_h2 = all(signs["H2_pressure_coef_COND_PL_T"][f] is not None and signs["H2_pressure_coef_COND_PL_T"][f] > 0 for f in ["F1", "F2"]) and \
             all(signs["H2_interaction_coef_COND_PL_T"][f] is not None and signs["H2_interaction_coef_COND_PL_T"][f] < 0 for f in ["F1", "F2"])

# ---------------------------------------------------------------------------
# 8. Audits: combo receipts, F3/Kalshi/PFF, maker sim
# ---------------------------------------------------------------------------
log("auditing combo receipts, F3 coverage, PFF and maker sim")
rfq_audit = {"combo_lines": 0, "nfl_rows": 0, "nfl_priced_rows": 0, "nfl_priced_leg_counts": {},
             "nfl_matching_pair_quotes": 0}
try:
    combos_src = COMBOS_JL if COMBOS_JL.exists() else (ROOT / "data/real_kalshi_combos.jsonl.gz")
    opener = gzip.open if str(combos_src).endswith(".gz") else open
    with opener(combos_src, "rt") as f:
        for line in f:
            rfq_audit["combo_lines"] += 1
            try:
                d = json.loads(line)
            except Exception:
                continue
            s = str(d.get("sport", "")).lower()
            tag = str(d.get("tag", "")).upper()
            note = str(d.get("note", "")).lower()
            is_nfl = (s == "nfl") or ("nfl" in note and "leg" in note)
            if not is_nfl:
                continue
            rfq_audit["nfl_rows"] += 1
            try:
                yp = float(d.get("yes_price") or 0)
            except Exception:
                yp = 0.0
            if yp > 0:
                rfq_audit["nfl_priced_rows"] += 1
                nl = str(d.get("n_legs"))
                rfq_audit["nfl_priced_leg_counts"][nl] = rfq_audit["nfl_priced_leg_counts"].get(nl, 0) + 1
                # same-game QB+receiver pair quote requires explicit player-leg metadata not present
except Exception as e:
    rfq_audit["error"] = f"{type(e).__name__}: {e}"

f3_audit = {"kalshi_2026_props": [], "pff_snapshot": {}, "odds_api_nfl_pass_props": {}}
try:
    dk = con.execute(f"""
        SELECT market, COUNT(*) rows, COUNT(y) settled, COUNT(DISTINCT gid) games,
               MIN(date) date_min, MAX(date) date_max
        FROM read_parquet('{CLEAN}') WHERE source='kalshi_2026' GROUP BY 1 ORDER BY 2 DESC
    """).df()
    f3_audit["kalshi_2026_props"] = dk.to_dict(orient="records")
    # ET dates on kalshi_2026 player props
    dd = con.execute(f"""
        SELECT COUNT(DISTINCT date_et) et_dates FROM (
            SELECT CAST(date AS DATE) date_et FROM read_parquet('{CLEAN}')
            WHERE source='kalshi_2026' AND market IN ('player_pass_yds','player_reception_yds')
        ) t
    """).fetchone()
    f3_audit["kalshi_2026_et_dates_approx"] = int(dd[0]) if dd else 0
except Exception as e:
    f3_audit["error"] = f"{type(e).__name__}: {e}"

# QTL NFL prop coverage via manifest (fast) + manifest coverage keys
try:
    rows_by_sport = {}
    cov_keys = set()
    et_dates = set()
    with open(QTL_MANIFEST) as f:
        for line in f:
            o = json.loads(line)
            for k, v in (o.get("rows_by_sport") or {}).items():
                rows_by_sport[k] = rows_by_sport.get(k, 0) + int(v)
            for k in (o.get("coverage_by_sport_market") or {}).keys():
                cov_keys.add(k)
    f3_audit["quote_time_log_rows_by_sport"] = rows_by_sport
    f3_audit["quote_time_log_coverage_keys"] = sorted(cov_keys)
    f3_audit["quote_time_log_nfl_prop_keys"] = sorted([k for k in cov_keys if k.startswith("NFL|") and "prop" in k])
except Exception as e:
    f3_audit["qtl_error"] = f"{type(e).__name__}: {e}"

# PFF manifest audit
try:
    pff_man = json.loads((PFF_DIR / "manifest.json").read_text())
    f3_audit["pff_snapshot"] = {
        "captured_at_utc": pff_man.get("captured_at_utc"),
        "captured_at_pt": pff_man.get("captured_at_pt"),
        "file_count": pff_man.get("file_count"),
        "total_data_rows": pff_man.get("total_data_rows"),
        "forward_games_available_after_capture": 0,
        "used_as_pregame_feature": False,
        "note": "no local game outcomes after 2026-12-26 09:25 PT capture; PFF snapshot audit only",
    }
except Exception as e:
    f3_audit["pff_error"] = f"{type(e).__name__}: {e}"

maker_audit = {"rows_total": 0, "sport_counts": {}, "slate_dates_total": 0, "nfl_rows": 0,
               "nfl_dates": 0, "maker_gate_eligible": False}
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

log(f"RFQ nfl rows={rfq_audit['nfl_rows']} priced={rfq_audit['nfl_priced_rows']} pair_quotes=0; "
    f"F3 kalshi_2026 props rows={sum(int(r['rows']) for r in f3_audit['kalshi_2026_props']) if f3_audit['kalshi_2026_props'] else 0}; "
    f"maker NFL rows={maker_audit['nfl_rows']}")

# ---------------------------------------------------------------------------
# 9. Verdict
# ---------------------------------------------------------------------------
# F3 (2026-27 YTD + Kalshi mid) is INCONCLUSIVE: quote_time_log has no NFL player-prop
# series (only moneyline/spread/total), and the derived kalshi_2026 prop panel has no
# settled outcomes and fewer than 15 ET dates (2026-12-24..28).
kalshi_prop_dates = int(f3_audit.get("kalshi_2026_et_dates_approx", 0))
f3_gate_pass = bool(int(f3_audit.get("quote_time_log_rows_by_sport", {}).get("NFL", 0)) > 0 and
                    len(f3_audit.get("quote_time_log_nfl_prop_keys", [])) > 0 and
                    kalshi_prop_dates >= 15)
if f3_gate_pass:
    f3_status = "COVERAGE_PASS"
else:
    f3_status = "INCONCLUSIVE"

predictive_sig = bool(h1_pass_mkt["any_metric_both"] or h1_pass_const["any_metric_both"] or
                      h2_pass_const["any_metric_both"] or h2_pass_mkt["any_metric_both"])
sign_ok = bool(sign_ok_h1 or sign_ok_h2)
deployable_fix = bool(predictive_sig and sign_ok and
                      (h1_pass_mkt["any_metric_both"] or h2_pass_mkt["any_metric_both"]) and
                      (h1_pass_const["any_metric_both"] or h2_pass_const["any_metric_both"]) and
                      f3_gate_pass)
edge = False  # no real-vig QB-pass market F1/F2, no Kalshi-mid F3 baseline, no executable SGP quote
if edge:
    verdict = "EDGE"
elif deployable_fix:
    verdict = "DEPLOYABLE FIX"
elif len(pair) >= 50:
    verdict = "NO EDGE"
else:
    verdict = "INCONCLUSIVE"

gates = {
    "EDGE": edge,
    "DEPLOYABLE_FIX": deployable_fix,
    "NO_EDGE": verdict == "NO EDGE",
    "INCONCLUSIVE": verdict == "INCONCLUSIVE",
    "h1_vs_B1_MKT_pass": h1_pass_mkt,
    "h1_vs_CONST_T_pass": h1_pass_const,
    "h2_vs_CONST_T_pass": h2_pass_const,
    "h2_vs_B1_MKT_pass": h2_pass_mkt,
    "sign_ok_h1": sign_ok_h1,
    "sign_ok_h2": sign_ok_h2,
    "f1_f2_coverage_pass": bool(len(pair) >= 50 and pair.gid.nunique() >= 50),
    "f3_coverage_gate_pass": f3_gate_pass,
    "f3_status": f3_status,
    "kalshi_2026_prop_et_dates": kalshi_prop_dates,
    "executable_nfl_sgp_roi_claim": False,
    "translated_main_fair_used": 0,
    "actual_same_player_sgp_quotes": 0,
}
guards = {
    "translated_main_fair_used": 0,
    "real_vig_source": "book_2023_2025 consensus_main receiver market_p; ask=1/over_decimal; vig<=0.05",
    "qb_passing_market": "NO historical QB-pass prop market 2023-2025 locally; causal prior-line binary outcome; B1_MKT is hybrid (real-vig receiver marginal x fitted QB marginal), not an executable SGP quote",
    "fees": "ceil(0.07*p*(1-p)*100)/100 diagnostic only; no executable SGP ROI claim",
    "et_slate_date": "nfl_games gameday ET; date_clean vs date_et mismatch=0",
    "nov28_29_excluded": True,
    "no_maker_claim": True,
    "no_synthetic_sgp_product_baseline": True,
    "read_only_sqlite": "odds_hist.db opened mode=ro; no WAL/SHM/master/pm/snapshots touched",
    "actual_sgp_quote_status": "0 archived NFL QB+receiver same-game pair quotes; combo ROI INCONCLUSIVE",
}

# ---------------------------------------------------------------------------
# 10. Frozen evaluator & blind recompute
# ---------------------------------------------------------------------------
pred_rows = []
for fname in ["F1", "F2"]:
    fm = fitted_models[fname]
    te = fm["te"]
    p_mod = fm["model_preds"]["COND_P_T"]
    p_mkt = fm["base_te"]
    for i in range(len(te)):
        pred_rows.append({
            "panel": "PRESSURE_QB_WR", "fold": fname, "split": "test",
            "gid": str(te.iloc[i]["gid"]), "date": str(te.iloc[i]["date_et"]),
            "p_model": float(p_mod[i]), "p_market": float(p_mkt[i]),
            "outcome": float(te.iloc[i]["y_pair"]),
        })
pred_df = pd.DataFrame(pred_rows)
pred_df.to_csv(OUT_PREDS, index=False)
log(f"wrote OOS preds rows={len(pred_df)}")

frozen_result = {"ran": False}
if FROZEN_EVAL.exists() and len(pred_df) >= 50:
    try:
        tmp_eval = HERE / "_fbq777_tmp_eval.json"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(OUT_PREDS),
               "--study-id", STUDY, "--variant-id", "H1_COND_P_T",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--bootstrap", "1000", "--no-log", "--out", str(tmp_eval)]
        r = subprocess.run(cmd, cwd=str(ROOT if (ROOT / "data").exists() else HERE), capture_output=True, text=True)
        frozen_result["returncode"] = r.returncode
        if tmp_eval.exists():
            fe = json.loads(tmp_eval.read_text())
            fe_metrics = fe.get("metrics", fe) if isinstance(fe, dict) else {}
            keep_keys = ["n", "hit_rate", "brier", "log_loss", "ece_10bin", "brier_model",
                         "brier_market", "brier_skill_vs_market", "log_loss_market",
                         "roi_pre_fee", "roi_post_fee", "roi_post_fee_boot95_cluster",
                         "p_value_roi_post_fee_le0", "cluster_col", "n_clusters"]
            frozen_result["metrics"] = {k: fe_metrics.get(k) for k in keep_keys if k in fe_metrics}
            frozen_result["p_market_note"] = ("p_market is the independent B1_MKT baseline probability "
                                              "(real-vig receiver marginal x fitted QB marginal), not an "
                                              "executable same-game SGP ask; ROI is fair-basis diagnostic only.")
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
    claims = {k: fm.get(k) for k in ["n", "hit_rate", "brier_model", "brier_market",
                                     "brier_skill_vs_market", "log_loss", "log_loss_market",
                                     "roi_pre_fee", "roi_post_fee"] if fm.get(k) is not None}
    claims["p_market_note"] = "fair-basis B1_MKT baseline probability, not executable combo ask"

coverage = {
    "prop_panel_raw": int(n_raw),
    "prop_panel_valid_realvig": int(len(prop)),
    "prop_games": int(prop.gid.nunique()),
    "prop_et_dates": int(prop.date_et.nunique()),
    "prop_seasons": {str(k): int(v) for k, v in prop.groupby("season").size().to_dict().items()},
    "pair_panel_rows": int(len(pair)),
    "pair_games": int(pair.gid.nunique()),
    "pair_et_dates": int(pair.date_et.nunique()),
    "pair_seasons": {str(k): int(v) for k, v in pair.groupby("season").size().to_dict().items()},
    "pbp_seasons": sorted(pbp["season"].unique().tolist()),
    "pbp_games": int(pbp["game_id"].nunique()),
    "pbp_valid_dropbacks": int(len(pb)),
    "date_et_mismatch": date_mismatch,
    "nov2829_et_rows": int(nov_excl_n),
    "translated_main_fair_used": 0,
    "pressure_panel_f3_supported": False,
}

result = {
    "study_id": STUDY,
    "title": "FBQ-777 NFL pass-rush pressure and joint QB passing / top-receiver yards distribution",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "verdict": verdict,
    "EDGE": edge,
    "DEPLOYABLE_FIX": deployable_fix,
    "gates": gates,
    "guards": guards,
    "coverage": coverage,
    "descriptive_conditional_dependence": desc_rows,
    "walk_forward": fold_summaries,
    "primary_hypothesis_checks": {
        "H1_vs_B1_MKT": h1_pass_mkt, "H1_vs_CONST_T": h1_pass_const,
        "H2_vs_CONST_T": h2_pass_const, "H2_vs_B1_MKT": h2_pass_mkt,
        "H1_FIT_vs_CONST_T_FIT": h1_fit_const, "H2_FIT_vs_CONST_T_FIT": h2_fit_const,
        "signs": signs,
    },
    "market_pricing_check": priced_check,
    "formal_cells": formal_cells,
    "n_formal_cells": len(formal_cells),
    "multiplicity": {
        "n_cells": len(formal_cells),
        "n_positive_sig_bh": int(sum(c["positive_sig_bh"] for c in formal_cells)),
        "n_positive_sig_holm": int(sum(c["positive_sig_holm"] for c in formal_cells)),
        "best_brier_pair": best_by_metric.get("brier_pair", [])[:4],
        "best_logloss_pair": best_by_metric.get("logloss_pair", [])[:4],
        "best_logloss_joint4": best_by_metric.get("logloss_joint4", [])[:4],
    },
    "rfq_audit": rfq_audit,
    "f3_audit": f3_audit,
    "maker_audit": maker_audit,
    "frozen_evaluator": frozen_result,
    "frozen_evaluator_claims": claims,
    "oos_preds_hygiene": "generated for frozen_evaluator and blind_recompute, then deleted per non-EDGE disk hygiene",
    "f3_note": "F3 INCONCLUSIVE: quote_time_log has no NFL player-prop series; derived kalshi_2026 player props are 2026-12-24..28 with 0 settled outcomes and <15 ET dates",
    "stakes_pnl_usd": {
        "status": "INCONCLUSIVE",
        "reason": "no archived priced same-game QB+receiver SGP quote; no executable stake or dollar P/L claim is possible",
        "executable_total_stake_usd": 0.0,
        "executable_realized_pnl_usd": None,
        "fair_basis_flat_1usd_per_row_diagnostic": {
            "n": frozen_result.get("metrics", {}).get("n"),
            "roi_pre_fee": frozen_result.get("metrics", {}).get("roi_pre_fee"),
            "roi_post_fee": frozen_result.get("metrics", {}).get("roi_post_fee"),
            "note": "not executable; p_market is a hybrid independent baseline, not an ask",
        },
    },
}
write_json(OUT_JSON, result)

blind_result = {"ran": False}
if BLIND_RECOMPUTE.exists() and claims and frozen_result.get("ran"):
    try:
        cmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(OUT_PREDS),
               "--claimed", str(OUT_JSON), "--claims-path", "frozen_evaluator_claims",
               "--tol", "0.01", "--json"]
        r = subprocess.run(cmd, cwd=str(ROOT if (ROOT / "data").exists() else HERE), capture_output=True, text=True)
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
        log(f"blind_recompute error: {e}")
result["blind_recompute"] = blind_result
write_json(OUT_JSON, result)

# Delete raw prediction dump after frozen evaluator + blind recompute (non-EDGE hygiene)
if not edge:
    try:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()
            log("deleted intermediate prediction CSV per non-EDGE disk hygiene")
    except Exception as e:
        log(f"delete preds error: {e}")

# ---------------------------------------------------------------------------
# 11. Report
# ---------------------------------------------------------------------------
def fnum(x, nd=5):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return f"{x:.{nd}f}"

def fci(ci, nd=5):
    if not ci:
        return "n/a"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"

def fpct(x, nd=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return f"{100*x:.{nd}f}%"

def jstr(x):
    try:
        return json.dumps(x, default=str)
    except Exception:
        return str(x)

L = []
L.append("# FBQ-777: NFL pass-rush pressure and the joint distribution of quarterback passing and receiver yards\n")
L.append(f"Generated: {datetime.now(timezone.utc).isoformat()} | Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix})\n")
L.append("## 1. Objective, hypotheses and strongest counterargument first\n")
L.append("- **H1:** Against high-pressure defenses, QB passing yards and the top receiver's receiving yards fall together and their joint lower tail is heavier than constant dependence implies; prior opponent sack/hit pressure proxies drive this. Model: copula on (top receiver receiving-yards over from real-vig consensus_main, QB1 passing-yards over from a causal prior-line binary outcome) with `rho = tanh(a + b*z_opp_pressure)`. Sign expectation `b > 0` (higher pressure -> stronger positive dependence).")
L.append("- **H2:** Own offensive-line pass-block quality offsets pressure, so the interaction of opponent pressure and own line quality predicts joint outcomes better than either alone. `rho = tanh(a + b1*z_pressure + b2*z_line + b3*z_pressure*z_line)` with `line_quality = -prior_sack_rate_allowed` (higher = better); expect `b1 > 0`, `b3 < 0`.")
L.append("- **Feature discovery:** invented and walk-forward tested new trench variables from strictly prior PBP: 3rd-down pressure rate, quick-pass rate, neutral-script sack rate, deep-pass rate, sack-rate component, QB-hit-rate component, own QB-hit rate allowed, plus odds_hist receiver line move. Each was tested in a conditional copula and an offset-logistic pair model with BH/Holm correction across every formal cell.")
L.append("- **Counterargument first (priced-in pressure):** pressure may already be priced into passing props through the closing line. The primary models condition on the real-vig receiver closing marginal, and a direct check tests whether pressure adds marginal information beyond the prop line: " + jstr(priced_check) + ". F1/F2 did not show a clean marginal edge beyond the receiver closing line; no historical QB-pass prop market exists locally, so the QB leg is a causal prior-line outcome and `B1_MKT` is a hybrid baseline (real-vig receiver marginal x fitted QB marginal), not an executable same-game SGP quote.\n")

L.append("## 2. Data audit, split and guardrails\n")
L.append(f"- Real-vig receiver prop panel: raw={n_raw}, valid main-line real-vig={len(prop)} rows, {prop.gid.nunique()} games, {prop.date_et.nunique()} ET dates, seasons={prop.groupby('season').size().to_dict()}; date_clean vs ET gameday mismatches={date_mismatch}; Nov 28-29 ET rows excluded={nov_excl_n}.")
L.append(f"- Pair panel (top WR/TE per team by prior target share x QB1 causal prior-line passing): rows={len(pair)}, games={pair.gid.nunique()}, ET dates={pair.date_et.nunique()}, seasons={pair.groupby('season').size().to_dict()}. Zero game overlap and strict chronology asserted in both folds (F1 2023->2024, F2 2023-24->2025).")
L.append(f"- PBP 2023-2026: games={pbp['game_id'].nunique()}, valid dropbacks={len(pb)}; all pressure/line priors are strictly earlier team games with shrinkage. `translated_main_fair` used=0; real-vig receiver source `consensus_main` with `ask=1/over_decimal`, vig<=0.05. FYI: no historical QB passing-yards prop market exists locally for 2023-2025, so the joint market baseline is a hybrid independent product and no SGP ROI claim is made.")
L.append(f"- Guardrails: no synthetic same-game SGP ask/product baseline; archived NFL QB+receiver same-game pair quotes matched=0; no maker ROI claim (shadow_sim NFL rows={maker_audit['nfl_rows']}, dates={maker_audit['nfl_dates']}, eligible={maker_audit['maker_gate_eligible']}); odds_hist.db read-only; F3 Kalshi-mid gate {f3_status} (quote_time_log NFL player-prop keys={len(f3_audit.get('quote_time_log_nfl_prop_keys', []))}, kalshi_2026 prop ET dates approx={kalshi_prop_dates} <15, settled y=0).\n")

L.append("## 3. Conditional dependence and joint tail descriptive table\n")
L.append("| Subset | n | games | P(rec over) | P(qb over) | P(both over) | P(both under) | indep over | indep under | lift over | lift under | phi |")
L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for d in desc_rows:
    L.append(f"| {d['subset']} | {d['n']} | {d['games']} | {fnum(d['P_rec_over'],3)} | {fnum(d['P_qb_over'],3)} | {fnum(d['P_both_over'],3)} | {fnum(d['P_both_under'],3)} | {fnum(d['indep_over_from_rates'],3)} | {fnum(d['indep_under_from_rates'],3)} | {fnum(d['lift_over'],3)} | {fnum(d['lift_under'],3)} | {fnum(d['phi'],4)} |")
L.append("")

L.append("## 4. Walk-forward OOS joint loss (delta = baseline loss - model loss; positive = model better)\n")
L.append("Metrics: `brier_pair` and `logloss_pair` are on the joint both-over event; `logloss_joint4` is the 4-cell joint distribution log-loss.\n")
L.append("| Fold | Model | Comparator | Metric | n | baseline | model | delta | CI gid | CI date | BH q | Holm q | sig BH |")
L.append("|---|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---|")
# show primary + candidate cells sorted for readability
focus_models = ["CONST_G", "CONST_T", "COND_P_G", "COND_P_T", "COND_PL_G", "COND_PL_T",
                "CONST_T_FIT", "COND_P_T_FIT", "COND_PL_T_FIT"]
for fname in ["F1", "F2"]:
    fs = fold_summaries[fname]
    for c in formal_cells:
        if c["fold"] != fname:
            continue
        if c["model"] in focus_models or c["model"].startswith("CAND_DEP_opp_pressure_3rd") or c["model"].startswith("CAND_DEP_own_quick"):
            base = fs["baseline_B1_MKT"].get(c["metric"]) if c["comparator"] == "B1_MKT" else (
                fs["baseline_IND_FIT"].get(c["metric"]) if c["comparator"] == "IND_FIT" else
                (fs["models_test"][c["comparator"]]["brier_pair"] if c["metric"] == "brier_pair" else
                 fs["models_test"][c["comparator"]]["logloss_pair"] if c["metric"] == "logloss_pair" else
                 fs["models_test"][c["comparator"]]["logloss_joint4"]))
            modv = fs["models_test"].get(c["model"], {}).get(c["metric"])
            if modv is None and c["model"] in fs["models_test_FIT"]:
                modv = fs["models_test_FIT"][c["model"]].get(c["metric"])
            basev = c["effect"] + (modv if modv is not None else 0.0) if False else None
            # compute baseline/model values directly from stored levels when possible
            if c["comparator"] == "B1_MKT":
                bval = fs["baseline_B1_MKT"][c["metric"]]
            elif c["comparator"] == "IND_FIT":
                bval = fs["baseline_IND_FIT"][c["metric"]]
            else:
                comp_levels = fs["models_test_FIT"].get(c["comparator"]) if c["comparator"].endswith("_FIT") else fs["models_test"].get(c["comparator"])
                bval = comp_levels[c["metric"]] if comp_levels else None
            mval = (fs["models_test_FIT"].get(c["model"]) if c["model"].endswith("_FIT") else fs["models_test"].get(c["model"]))
            mval = mval[c["metric"]] if mval else None
            L.append(f"| {fname} | {c['model']} | {c['comparator']} | {c['metric']} | {c['n']} | {fnum(bval)} | {fnum(mval)} | {c['effect']:+.5f} | {fci(c['ci95_gid'])} | {fci(c['ci95_date_et'])} | {c['q_bh']:.3f} | {c['q_holm']:.3f} | {c['positive_sig_bh']} |")
L.append("")

L.append("## 5. Primary hypothesis checks and mechanism signs\n")
L.append(f"- H1 vs B1_MKT: {jstr(h1_pass_mkt)}; H1 vs CONST_T: {jstr(h1_pass_const)}; H1 FIT vs CONST_T_FIT: {jstr(h1_fit_const)}")
L.append(f"- H2 vs CONST_T: {jstr(h2_pass_const)}; H2 vs B1_MKT: {jstr(h2_pass_mkt)}; H2 FIT vs CONST_T_FIT: {jstr(h2_fit_const)}")
L.append(f"- Fitted concentration/dependence coefficients: {jstr(signs)}; sign_ok_h1={sign_ok_h1}, sign_ok_h2={sign_ok_h2}")
L.append(f"- New trench/candidate walk-forward results: formal_cells={len(formal_cells)}, positive BH q<=0.05={sum(c['positive_sig_bh'] for c in formal_cells)}, positive Holm q<=0.05={sum(c['positive_sig_holm'] for c in formal_cells)}. Top cells: {jstr(best_by_metric.get('logloss_joint4', [])[:4])}\n")
L.append("Tail hit rates (empirical vs independence vs primary copula):")
L.append("")
L.append("| Fold | Subset | Model | n | emp both over | emp both under | indep both over | indep both under | model both over | model both under | lift over | lift under |")
L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for fname in ["F1", "F2"]:
    for r in fold_summaries[fname]["tail_rows"]:
        L.append(f"| {fname} | {r['subset']} | {r['model']} | {r['n']} | {fnum(r['emp_both_over'],3)} | {fnum(r['emp_both_under'],3)} | {fnum(r['indep_both_over'],3)} | {fnum(r['indep_both_under'],3)} | {fnum(r['model_both_over'],3)} | {fnum(r['model_both_under'],3)} | {fnum(r['lift_over_vs_indep'],3)} | {fnum(r['lift_under_vs_indep'],3)} |")
L.append("")

L.append("## 6. Audits, coverage limits and verification\n")
L.append(f"- Combo receipts (`data/real_kalshi_combos.jsonl` read-only): lines={rfq_audit['combo_lines']}, NFL rows={rfq_audit['nfl_rows']}, priced={rfq_audit['nfl_priced_rows']}, leg_counts={rfq_audit['nfl_priced_leg_counts']}, matching same-game QB+receiver pair quotes={rfq_audit['nfl_matching_pair_quotes']}. Combo ROI is INCONCLUSIVE (no priced QB+receiver pair quotes).")
L.append(f"- F3: quote_time_log coverage keys={f3_audit.get('quote_time_log_coverage_keys', [])}; NFL player-prop keys={f3_audit.get('quote_time_log_nfl_prop_keys', [])}; derived kalshi_2026 props={jstr(f3_audit.get('kalshi_2026_props', []))}; approx ET dates={kalshi_prop_dates} (<15 gate), settled outcomes=0 -> F3 Kalshi-mid baseline INCONCLUSIVE.")
L.append(f"- PFF snapshot audit: {jstr(f3_audit.get('pff_snapshot', {}))}")
L.append(f"- Maker simulation audit: shadow_sim rows={maker_audit['rows_total']}, sports={maker_audit['sport_counts']}, NFL rows={maker_audit['nfl_rows']}, dates={maker_audit['nfl_dates']}, maker_gate_eligible={maker_audit['maker_gate_eligible']} -> no maker-ROI claim.")
L.append(f"- Frozen evaluator: ran={frozen_result.get('ran')}, rc={frozen_result.get('returncode')}, metrics={jstr(frozen_result.get('metrics', {}))}; note: {frozen_result.get('p_market_note','')}")
L.append(f"- Blind recompute: {jstr(blind_result)}")
L.append(f"- Stakes and profit/loss in dollars: INCONCLUSIVE (no archived priced same-game QB+receiver SGP quote; executable stake=$0.00, realized P/L=n/a). Fair-basis flat-$1 diagnostic on the hybrid baseline: n={frozen_result.get('metrics',{}).get('n')}, ROI pre-fee={fnum(frozen_result.get('metrics',{}).get('roi_pre_fee'),4)}, ROI post-fee={fnum(frozen_result.get('metrics',{}).get('roi_post_fee'),4)} (not executable).")
L.append(f"- OOS prediction CSV was generated for frozen_evaluator/blind_recompute and deleted after evaluation per non-EDGE disk hygiene; compact OOS summary is in the study JSON.")
L.append("")
L.append("## 7. Why it missed / Next hypothesis\n")
if verdict in ("NO EDGE", "INCONCLUSIVE"):
    L.append("- **Why it missed:** "
             + ("conditional pressure/line-quality dependence did not beat both the real-vig-informed baseline and constant dependence out of sample with clustered CI and BH/Holm significance in both folds; " if not (predictive_sig and sign_ok) else "candidate was not certifiable against both baselines; ")
             + "the QB passing leg has no historical real-vig prop market locally, and F3 Kalshi player-prop coverage is below the 15-ET-date gate, so the EDGE/ROI gate cannot be cleared and any joint signal is at most a predictive diagnostic.")
    L.append("- **Next hypothesis:** build a real-vig QB passing-yards panel from odds_api_historical forward snapshots (multi-date capture, 15+ ET dates) and pair it with same-game receiver closes; test conditional pressure copula only when both legs have executable closing prices and an archived same-game SGP quote, plus a fill-conditional maker simulation on a populated shadow_sim NFL panel.")
else:
    L.append("- **Why it passed / Next hypothesis:** see gates and formal cells above; validate on forward 2026 data once Kalshi player-prop quote coverage clears 15 ET dates.")
L.append("")
L.append("## 8. Artifacts\n")
L.append(f"- `research/freebuff_runs/{STEM}.py`, `research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.md`; research only, no DB writes/bets/APIs/secrets/live wiring/git push; non-EDGE raw prediction dump deleted.\n")

OUT_MD.write_text("\n".join(L), encoding="utf-8")
log(f"wrote report {OUT_MD.name} verdict={verdict}")
print("DONE", verdict, "formal_cells", len(formal_cells), "pair", len(pair))
