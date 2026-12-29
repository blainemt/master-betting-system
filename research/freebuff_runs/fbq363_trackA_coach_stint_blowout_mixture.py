#!/usr/bin/env python3
"""FBQ-363: Coach Stint/Substitution Schedules & Blowout Garbage-Time Minutes Mixture Model (NBA).

Research only. Read-only sources:
  research/freebuff_runs/fs_nba_base.parquet
  data/nba_factors/player_features.pkl, team_games.pkl, summary_slim/*.json (PBP, 2025-26)
  data/raw/nba_box/*.json (2026-27 box scores 2026-11-19..2026-12-23)
  data/real_kalshi_combos.jsonl (read-only; Dec-2026 real Kalshi ask/bid/spread legs)
  research/freebuff_runs/fs_parlay_forward_legs.parquet (supplemental F3 panel)
No SQLite opened. No bets, no live APIs, no secrets, no git push.

Structural mechanism (NOT a tabular GBDT tweak, NOT FBQ-316):
  1. Strictly prior team (= coach proxy; no coach id field exists locally) / player rotation
     parameters are estimated from prior games: baseline stint duration, starter Q4 bench-pull
     threshold vs pregame spread, and backup garbage-time minutes elasticity.
  2. Q4 pull-time hazard is modeled as logistic functions of pregame |spread| and prior team
     blowout/OT rates; validated on 2025-26 PBP substitution events.
  3. A 3-component conditional minutes mixture (normal rotation / blowout pull-or-garbage / OT
     extension) is convolved numerically with NB2 (pts/reb/ast) / ZINB (tpm) per-minute stat
     distributions to produce full alt-rung CDF survival probabilities.
  4. Compared head-to-head against closing market B1 (no-vig consensus / rung implied probability)
     and a flat rolling-average minutes baseline (single normal component) on OOS Brier, log-loss,
     80-99% tail ECE, with game/date-clustered bootstrap (B=1000) and BH/Holm correction.
  5. Zero-refit Dec-2026 real Kalshi ceil-fee ask check on settled, non-DNP, spread<=0.05 legs.
"""
from __future__ import annotations

import glob
import json
import math
import os
import pickle
import re
import subprocess
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import betainc, expit

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
REPO = HERE.parent.parent
PF_PKL = REPO / "data/nba_factors/player_features.pkl"
TG_PKL = REPO / "data/nba_factors/team_games.pkl"
PBP_DIR = REPO / "data/nba_factors/summary_slim"
BOX_DIR = REPO / "data/raw/nba_box"
COMBO_JSONL = REPO / "data/real_kalshi_combos.jsonl"
FWD_LEGS = HERE / "fs_parlay_forward_legs.parquet"
BASE_PARQ = HERE / "fs_nba_base.parquet"
STUDY = "FBQ-363"
STEM = "fbq363_trackA_coach_stint_blowout_mixture"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq363_work"

SEED = 3632026
B = 1000
GRID = np.arange(0, 58, dtype=float)  # minutes grid 0..57
K_SHRINK_RATE = 250.0                 # EB pseudo-minutes for per-minute rate
KS_LEAGUE = 5.0                       # shrink normal-mean towards overall prior mean
PULL_SHRINK_K = 20.0
BAD_MMDD = ("11-28", "11-29")
TAKER = 0.07
SPREAD_MAX = 0.05
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
STATS = ("pts", "reb", "ast", "tpm")
PF_SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def safe(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    return x if math.isfinite(x) else None


def json_clean(o):
    if isinstance(o, dict):
        return {str(k): json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def kalshi_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(TAKER * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    toks = [t for t in re.sub(r"[^a-z ]", " ", s).split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def logistic_fit(X, y, l2=1e-2, max_iter=80):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    beta = np.zeros(X.shape[1])
    pen = l2 * np.eye(X.shape[1])
    pen[0, 0] = 0.0
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -30, 30)
        mu = expit(eta)
        w = np.clip(mu * (1 - mu), 1e-7, None)
        H = X.T @ (X * w[:, None]) + pen
        step = np.linalg.solve(H, X.T @ (y - mu) - pen @ beta)
        beta += step
        if np.max(np.abs(step)) < 1e-9:
            break
    return beta


def boot_mean_diff_cluster(vals, clusters, seed, Bn=B):
    """Cluster bootstrap of mean(vals); one-sided p P(mean>=0)."""
    vals = np.asarray(vals, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(vals) == 0:
        return {"estimate": None, "ci95": [None, None], "p_ge0": None, "n_clusters": 0}
    codes = np.asarray(codes, dtype=np.int64)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    den = counts @ cnts
    draws = (counts @ sums) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_ge0 = float((np.sum(draws >= 0) + 1) / (Bn + 1))
    return {"estimate": float(vals.mean()), "ci95": [float(lo), float(hi)],
            "p_ge0": p_ge0, "n_clusters": int(C)}


def boot_roi_cluster(hit, cost, trade, clusters, seed, Bn=B):
    hit = np.asarray(hit, float)[trade]
    cost = np.asarray(cost, float)[trade]
    n = len(hit)
    if n == 0:
        return {"n_traded": 0, "roi": None, "ci95": [None, None], "p_le0": None}
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str)[trade], sort=False)
    C = len(uniq)
    num = np.bincount(codes, weights=hit - cost, minlength=C)
    den = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    d = counts @ den
    draws = (counts @ num) / np.maximum(d, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (Bn + 1))
    roi = float((hit - cost).sum() / cost.sum()) if cost.sum() > 0 else None
    return {"n_traded": int(n), "roi": roi, "ci95": [float(lo), float(hi)],
            "p_le0": p_le0, "n_clusters": int(C)}


def bh_holm(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0, 1)) for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    ranked = p[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    q[order] = np.clip(ranked, 0, 1)
    h = np.empty(m)
    vals = p[order] * (m - np.arange(m))
    vals = np.maximum.accumulate(vals)
    h[order] = np.clip(vals, 0, 1)
    return h, q


# ---------------------------------------------------------------------------
# Causal player priors from a player-games table
# ---------------------------------------------------------------------------
def _roll_shift(df, pid_col, col, w=30, minp=5, kind="mean"):
    s = df.groupby(pid_col, sort=False)[col].shift(1)
    r = s.groupby(df[pid_col], sort=False).rolling(w, min_periods=minp)
    out = (r.mean() if kind == "mean" else r.std()).reset_index(level=0, drop=True)
    out.index = df.index
    return out


def _prior_ratio(df, pid_col, num_col, den_col, min_den=3.0):
    g = df.groupby(pid_col, sort=False)
    ns = g[num_col].cumsum() - df[num_col]
    ds = g[den_col].cumsum() - df[den_col]
    out = ns / ds.replace(0, np.nan)
    out[ds < min_den] = np.nan
    return out


def add_player_priors(pf, pid_col="pid"):
    """Strictly causal (shift-1) prior rotation + per-minute rate features."""
    d = pf.copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "starter", "margin"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["date"] = d["date"].astype(str).str.slice(0, 10)
    d["_blow"] = (d["margin"].abs() >= 12).astype(float)
    d["_norm"] = (d["margin"].abs() < 12).astype(float)
    d["_min_norm"] = d["min"] * d["_norm"]
    d["_min_blow"] = d["min"] * d["_blow"]
    d = d.sort_values([pid_col, "date", "gid"], kind="mergesort").reset_index(drop=True)
    d["prior_n"] = d.groupby(pid_col, sort=False).cumcount()
    d["prior_min_mean"] = _roll_shift(d, pid_col, "min", 30, 5, "mean")
    d["prior_min_sd"] = _roll_shift(d, pid_col, "min", 30, 5, "std")
    d["prior_starter_rate"] = _roll_shift(d, pid_col, "starter", 30, 5, "mean")
    d["prior_min_normal_mean"] = _prior_ratio(d, pid_col, "_min_norm", "_norm", 3)
    d["prior_min_blow_mean"] = _prior_ratio(d, pid_col, "_min_blow", "_blow", 3)
    d["prior_normal_count"] = d.groupby(pid_col, sort=False)["_norm"].cumsum() - d["_norm"]
    d["prior_sum_min"] = d.groupby(pid_col, sort=False)["min"].cumsum() - d["min"]
    for s in STATS:
        d[f"prior_sum_{s}"] = d.groupby(pid_col, sort=False)[s].cumsum() - d[s]
        d[f"prior_rate_{s}"] = d[f"prior_sum_{s}"] / d["prior_sum_min"].replace(0, np.nan)
    return d


# ---------------------------------------------------------------------------
# Causal team priors (coach proxy = franchise team; no coach id field locally)
# ---------------------------------------------------------------------------
def add_team_priors(tg):
    d = tg.copy()
    for c in ["margin", "periods", "starter_min", "bench_min"]:
        if c in d:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d["date"] = d["date"].astype(str).str.slice(0, 10)
    d["is_ot"] = (d["periods"] > 4).astype(float)
    d["is_blow"] = (d["margin"].abs() >= 12).astype(float)
    d = d.sort_values(["team", "date", "gid"], kind="mergesort").reset_index(drop=True)
    cnt = d.groupby("team", sort=False).cumcount()
    d["team_prior_n"] = cnt
    for col, out in [("is_ot", "prior_ot_rate"), ("is_blow", "prior_blow_rate"),
                     ("starter_min", "prior_starter_min"), ("margin", "prior_rating")]:
        cs = d.groupby("team", sort=False)[col].cumsum() - d[col]
        v = cs / cnt.replace(0, np.nan)
        v[cnt < 5] = np.nan
        d[out] = v
    return d


def load_structural_inputs():
    log("loading fs_nba_base, player_features, team_games")
    base = pd.read_parquet(BASE_PARQ)
    base["date"] = base["date_et"].astype(str).str.slice(0, 10)
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base = base[~base["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    pf = pickle.load(open(PF_PKL, "rb"))
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pf["date"].astype(str).str.slice(0, 10)
    pf["season"] = pf["season"].map(PF_SEASON_MAP).fillna(pf["season"].astype(str))
    pf["starter"] = pd.to_numeric(pf["starter"], errors="coerce").fillna(0)
    pf = pf[pf["date"].str.slice(5, 10) != "11-28"].copy()  # Nov 28-29 exclusion
    pf = pf[pf["date"].str.slice(5, 10) != "11-29"].copy()
    pf = add_player_priors(pf)
    tg = pickle.load(open(TG_PKL, "rb"))
    tg["gid"] = tg["gid"].astype(str)
    tg["date"] = tg["date"].astype(str).str.slice(0, 10)
    tg["season"] = tg["season"].map(PF_SEASON_MAP).fillna(tg["season"].astype(str))
    tg = tg[~tg["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    tg = add_team_priors(tg)
    return base, pf, tg


# ---------------------------------------------------------------------------
# Fit structural rotation / hazard / dispersion parameters on training seasons
# ---------------------------------------------------------------------------
def fit_dispersion(stats, lam, mins, grid):
    ok = np.isfinite(stats) & np.isfinite(lam) & np.isfinite(mins) & (mins > 0)
    y = np.asarray(stats, float)[ok]
    mu = np.asarray(lam, float)[ok] * np.asarray(mins, float)[ok]
    mu = np.clip(mu, 1e-3, 200)
    best_r, best_ll = None, -1e18
    for r in grid:
        from scipy.stats import nbinom
        p = r / (r + mu)
        ll = nbinom.logpmf(y, r, p).sum()
        if np.isfinite(ll) and ll > best_ll:
            best_ll, best_r = ll, r
    r = float(best_r)
    from scipy.stats import nbinom
    pred_zero = float(np.mean(nbinom.pmf(0, r, r / (r + mu))))
    obs_zero = float(np.mean(y == 0))
    pi = float(np.clip((obs_zero - pred_zero) / max(1e-6, 1 - pred_zero), 0.0, 0.5))
    return r, pi, int(ok.sum())


def fit_structure(train_seasons, base, pf, tg):
    log(f"fitting structural params on train seasons {train_seasons}")
    train_tg = tg[tg["season"].astype(str).isin(train_seasons)].copy()
    sp = base.drop_duplicates("gid")[["gid", "spread_proxy_home"]].copy()
    train_tg = train_tg.merge(sp, on="gid", how="inner")
    train_tg["abs_spread"] = train_tg["spread_proxy_home"].abs()
    train_tg["y_ot"] = (train_tg["periods"] > 4).astype(float)
    train_tg["y_blow"] = (train_tg["margin"].abs() >= 12).astype(float)
    # logistic hazard for OT and blowout as function of pregame spread + prior team rates
    def _fill_prior(col, default):
        v = train_tg[col].astype(float)
        return v.fillna(default).to_numpy()

    def _fit_logit(y, cols, defaults):
        X = [np.ones(len(train_tg))]
        for c, dflt in zip(cols, defaults):
            X.append(_fill_prior(c, dflt))
        X = np.column_stack(X)
        return logistic_fit(X, y, l2=0.05)

    beta_ot = _fit_logit(train_tg["y_ot"].to_numpy(), ["abs_spread", "prior_ot_rate"], [8.0, float(train_tg["y_ot"].mean())])
    beta_blow = _fit_logit(train_tg["y_blow"].to_numpy(), ["abs_spread", "prior_blow_rate"], [8.0, float(train_tg["y_blow"].mean())])

    # starter Q4 bench-pull threshold vs pregame spread: starter_min ~ a + b|spread|
    a_league = float(train_tg["starter_min"].mean())
    X = np.column_stack([np.ones(len(train_tg)), train_tg["abs_spread"].to_numpy()])
    yv = train_tg["starter_min"].to_numpy()
    coef, *_ = np.linalg.lstsq(X, yv, rcond=None)
    if coef[1] < -1e-6:
        s_star_league = float(np.clip(0.10 * coef[0] / (-coef[1]), 4.0, 20.0))
    else:
        s_star_league = 10.0
    # per-team shrunk threshold + baseline stint duration proxy (starter min / ~4.5 stints)
    team_pull = {}
    team_stint = {}
    for team, g in train_tg.groupby("team"):
        n = len(g)
        a_t = a_league
        s_t = s_star_league
        if n >= 12:
            Xt = np.column_stack([np.ones(n), g["abs_spread"].to_numpy()])
            ct, *_ = np.linalg.lstsq(Xt, g["starter_min"].to_numpy(), rcond=None)
            a_t = float(ct[0]) if np.isfinite(ct[0]) else a_league
            if ct[1] < -1e-6 and ct[0] > 0:
                s_raw = float(np.clip(0.10 * ct[0] / (-ct[1]), 4.0, 20.0))
            else:
                s_raw = s_star_league
            s_t = (n * s_raw + PULL_SHRINK_K * s_star_league) / (n + PULL_SHRINK_K)
        team_pull[str(team)] = float(s_t)
        team_stint[str(team)] = float(a_t / 4.5)
    # elasticities on training player-games
    pft = pf[pf["season"].astype(str).isin(train_seasons)].copy()
    pft = pft.merge(sp, on="gid", how="left")
    pft = pft[np.isfinite(pft["spread_proxy_home"]) & np.isfinite(pft["prior_min_mean"]) &
              np.isfinite(pft["prior_starter_rate"]) & np.isfinite(pft["min"])].copy()
    pft["abs_spread"] = pft["spread_proxy_home"].abs()
    pft["s_star_team"] = pft["team"].astype(str).map(team_pull).fillna(s_star_league)
    pft["z"] = np.maximum(0.0, pft["abs_spread"] - pft["s_star_team"])
    pft["resid"] = pft["min"] - pft["prior_min_mean"]
    pft["is_starter_role"] = (pft["prior_starter_rate"] >= 0.5).astype(int)
    c_start = 0.0
    c_bench = 0.0
    el_diag = {}
    for role, flag in (("starter", 1), ("bench", 0)):
        sub = pft[pft["is_starter_role"] == flag]
        z = sub["z"].to_numpy()
        r = sub["resid"].to_numpy()
        denom = float((z * z).sum()) + 1e-6
        c = float((z * r).sum() / denom)
        if role == "starter":
            c_start = min(0.0, c)
        else:
            c_bench = max(0.0, c)
        el_diag[role] = {"n": int(len(sub)), "c": safe(c), "mean_z": safe(float(z.mean())) if len(z) else None}

    # dispersion / zero-inflation per stat (training player-games with prior rates)
    r_grid = [0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 20.0, 30.0, 50.0, 100.0]
    disp = {}
    league_rate = {}
    for s in STATS:
        ok = pft[np.isfinite(pft[f"prior_rate_{s}"]) & (pft["min"] > 0)].copy()
        # league per-minute rate from training seasons
        lr = float(ok[s].sum() / max(ok["min"].sum(), 1.0))
        league_rate[s] = lr
        r, pi, nfit = fit_dispersion(ok[s].to_numpy(), ok[f"prior_rate_{s}"].to_numpy(),
                                     ok["min"].to_numpy(), r_grid)
        disp[s] = {"r": r, "pi": pi, "n_fit": nfit,
                   "apply_zinb": bool((s == "tpm") and pi > 0.02)}
    params = {
        "train_seasons": list(train_seasons),
        "beta_ot": beta_ot.tolist(),
        "beta_blow": beta_blow.tolist(),
        "prior_ot_default": float(train_tg["y_ot"].mean()),
        "prior_blow_default": float(train_tg["y_blow"].mean()),
        "starter_min_league": a_league,
        "s_star_league": s_star_league,
        "team_pull": team_pull,
        "team_stint_min": team_stint,
        "c_start": c_start,
        "c_bench": c_bench,
        "elasticity_diag": el_diag,
        "dispersion": disp,
        "league_rate": league_rate,
        "n_train_team_games": int(len(train_tg)),
        "n_train_player_games": int(len(pft)),
        "ot_rate_train": float(train_tg["y_ot"].mean()),
        "blow_rate_train": float(train_tg["y_blow"].mean()),
    }
    log(f"  fitted beta_ot={np.round(beta_ot,3)} beta_blow={np.round(beta_blow,3)} "
        f"s_star_league={s_star_league:.2f} c_start={c_start:.3f} c_bench={c_bench:.3f} "
        f"disp={ {k:v['r'] for k,v in disp.items()} } pi={ {k:round(v['pi'],3) for k,v in disp.items()} }")
    return params


# ---------------------------------------------------------------------------
# Build base feature frame for a set of prop rows (player-game-stat)
# ---------------------------------------------------------------------------
def enrich_base(base, pf, tg, params):
    """Attach strictly prior player and team features to base rows."""
    prior_cols = ["gid", "pid", "prior_n", "prior_min_mean", "prior_min_sd", "prior_starter_rate",
                  "prior_min_normal_mean", "prior_min_blow_mean", "prior_normal_count",
                  "prior_sum_min"] + [f"prior_sum_{s}" for s in STATS] + [f"prior_rate_{s}" for s in STATS]
    pcol = pf[prior_cols].drop_duplicates(["gid", "pid"]).copy()
    d = base.merge(pcol, on=["gid", "pid"], how="left", suffixes=("", "_pfprior"))
    tcols = ["gid", "team", "prior_ot_rate", "prior_blow_rate", "prior_starter_min", "prior_rating", "team_prior_n"]
    tcol = tg[tcols].drop_duplicates(["gid", "team"]).copy()
    d = d.merge(tcol, on=["gid", "team"], how="left", suffixes=("", "_tgprior"))
    # dedup collisions: base has no same names; ensure
    for c in ["prior_ot_rate", "prior_blow_rate", "prior_starter_min", "prior_rating"]:
        if c not in d.columns:
            d[c] = np.nan
    return d


def row_minutes_mixture(df, params, use_structure=True):
    """Return minutes pmf matrix (N, len(GRID)) plus per-row lambda/r/pi for stat."""
    N = len(df)
    abs_spread = df["spread_proxy_home"].abs().to_numpy(float)
    prior_ot = df["prior_ot_rate"].fillna(params["prior_ot_default"]).to_numpy(float)
    prior_blow = df["prior_blow_rate"].fillna(params["prior_blow_default"]).to_numpy(float)
    X_ot = np.column_stack([np.ones(N), abs_spread, prior_ot])
    X_blow = np.column_stack([np.ones(N), abs_spread, prior_blow])
    p_ot = expit(np.clip(X_ot @ np.asarray(params["beta_ot"]), -30, 30))
    p_blow = expit(np.clip(X_blow @ np.asarray(params["beta_blow"]), -30, 30))

    pmean = df["prior_min_mean"].to_numpy(float)
    psd = df["prior_min_sd"].to_numpy(float)
    psd = np.where(np.isfinite(psd) & (psd > 0.5), psd, 4.0)
    psd = np.clip(psd, 1.5, 12.0)
    pnorm = df["prior_min_normal_mean"].to_numpy(float)
    nnorm = df["prior_normal_count"].to_numpy(float)
    wnorm = np.where(np.isfinite(pnorm) & np.isfinite(nnorm), nnorm / (nnorm + KS_LEAGUE), 0.0)
    pnorm = np.where(np.isfinite(pnorm), pnorm, pmean)
    mu_N = wnorm * pnorm + (1 - wnorm) * pmean
    mu_N = np.clip(np.where(np.isfinite(mu_N), mu_N, 22.0), 2.0, 48.0)

    role_start = (df["prior_starter_rate"].fillna(0.5).to_numpy(float) >= 0.5)
    team = df["team"].astype(str).to_numpy()
    s_star = np.array([params["team_pull"].get(t, params["s_star_league"]) for t in team])
    z = np.maximum(0.0, abs_spread - s_star)
    c_role = np.where(role_start, params["c_start"], params["c_bench"])
    shift_B = c_role * z

    def normal_pmf(mu, sd):
        from scipy.stats import norm
        m = GRID[None, :]
        hi = norm.cdf((m + 0.5 - mu[:, None]) / sd[:, None])
        lo = norm.cdf((m - 0.5 - mu[:, None]) / sd[:, None])
        P = np.clip(hi - lo, 0.0, None)
        s = P.sum(axis=1, keepdims=True)
        return P / np.where(s > 0, s, 1.0)

    if not use_structure:
        P = normal_pmf(mu_N, psd)
        return P

    P_N = normal_pmf(mu_N, psd)
    mu_B = np.clip(mu_N + shift_B, 1.0, 50.0)
    P_B = normal_pmf(mu_B, psd * 1.05)
    mu_O = np.clip(mu_N + 5.0, 1.0, 55.0)
    P_O = normal_pmf(mu_O, psd)
    w_O = np.clip(p_ot, 0.0, 0.4)
    w_B = np.clip((1.0 - w_O) * p_blow, 0.0, 1.0)
    w_N = np.clip(1.0 - w_B - w_O, 0.0, 1.0)
    tot = w_N + w_B + w_O
    tot = np.where(tot > 0, tot, 1.0)
    w_N, w_B, w_O = w_N / tot, w_B / tot, w_O / tot
    P = w_N[:, None] * P_N + w_B[:, None] * P_B + w_O[:, None] * P_O
    # normalise rows
    P = P / np.maximum(P.sum(axis=1, keepdims=True), 1e-12)
    return P


def row_stat_params(df, params):
    stat = df["stat"].astype(str).to_numpy()
    r_arr = np.array([params["dispersion"][s]["r"] for s in STATS], float)
    pi_arr = np.array([params["dispersion"][s]["pi"] if params["dispersion"][s]["apply_zinb"] else 0.0 for s in STATS], float)
    lr_arr = np.array([params["league_rate"][s] for s in STATS], float)
    idx = np.array([STATS.index(s) if s in STATS else -1 for s in stat])
    r = r_arr[idx]
    pi = pi_arr[idx]
    lr = lr_arr[idx]
    psm = df["prior_sum_min"].fillna(0).to_numpy(float)
    lam = np.empty(len(df), float)
    for i, s in enumerate(STATS):
        m = (idx == i)
        if m.any():
            pss = df.loc[m, f"prior_sum_{s}"].fillna(0).to_numpy(float)
            lam[m] = (pss + K_SHRINK_RATE * params["league_rate"][s]) / (psm[m] + K_SHRINK_RATE)
    lam = np.clip(np.where(np.isfinite(lam) & (lam > 0), lam, 1e-3), 1e-4, 5.0)
    return lam, r, pi


def prob_no_rows(PM, lam, r, pi, T):
    """P(S <= T-1) for each row given its minutes pmf and threshold T (integer>=1)."""
    m = GRID[None, :]
    p_nb = r[:, None] / (r[:, None] + lam[:, None] * m)
    p_nb = np.clip(p_nb, 1e-9, 1 - 1e-9)
    Bmat = betainc(r[:, None], np.asarray(T, float)[:, None], p_nb)
    q_nb = (PM * Bmat).sum(axis=1)
    return pi + (1.0 - pi) * q_nb


# ---------------------------------------------------------------------------
# Build contract-level long table for historical base rows
# ---------------------------------------------------------------------------
def build_contracts(base_rows, base_cols):
    """Return long contract DataFrame from selected base rows (each row has _bidx)."""
    d = base_rows.reset_index(drop=True).copy()
    d["_bidx"] = np.arange(len(d))
    frames = []

    def add(ycol, pcol, linecol, side, rung_label, rung_idx, stat_from_row=True):
        if ycol not in d.columns or pcol not in d.columns or linecol not in d.columns:
            return
        y = pd.to_numeric(d[ycol], errors="coerce")
        p = pd.to_numeric(d[pcol], errors="coerce")
        L = pd.to_numeric(d[linecol], errors="coerce")
        ok = y.notna() & p.notna() & L.notna() & p.gt(0) & p.lt(1) & L.ge(0.5)
        if not ok.any():
            return
        x = d.loc[ok, ["_bidx", "gid", "pid", "date", "season", "team", "stat"]].copy()
        x["y"] = y[ok].astype(float).to_numpy()
        x["p_market"] = p[ok].astype(float).to_numpy()
        x["line"] = L[ok].astype(float).to_numpy()
        x["T"] = np.ceil(x["line"].to_numpy() - 1e-9).astype(int)
        x["side_yes"] = int(side)
        x["rung"] = rung_label
        x["rung_idx"] = int(rung_idx)
        frames.append(x)

    # main line both sides
    add("over", "nv_over", "line", 1, "main_yes", 0)
    if "nv_over" in d.columns:
        d["_under_y"] = 1 - pd.to_numeric(d["over"], errors="coerce")
        d["_under_p"] = 1 - pd.to_numeric(d["nv_over"], errors="coerce")
        add("_under_y", "_under_p", "line", 0, "main_no", 0)
    for k in range(1, 7):
        add(f"hit_yes_{k}", f"p_implied_yes_{k}", f"alt_line_yes_{k}", 1, f"yes_{k}", k)
    for k in range(1, 9):
        add(f"hit_no_{k}", f"p_implied_no_{k}", f"alt_line_no_{k}", 0, f"no_{k}", k)
    con = pd.concat(frames, ignore_index=True)
    return con


def predict_contracts(base_rows, contracts, params, use_structure=True):
    """Compute p_model for each contract row using its base row's mixture."""
    N = len(base_rows)
    PM = row_minutes_mixture(base_rows, params, use_structure=use_structure)
    lam, r, pi = row_stat_params(base_rows, params)
    bidx = contracts["_bidx"].to_numpy(int)
    T = contracts["T"].to_numpy(int)
    side_yes = contracts["side_yes"].to_numpy(int)
    # unique (bidx,T) pairs
    key = bidx.astype(np.int64) * 1000 + T.astype(np.int64)
    uniq_key, inv = np.unique(key, return_inverse=True)
    u_bidx = (uniq_key // 1000).astype(int)
    u_T = (uniq_key % 1000).astype(int)
    q_uniq = np.empty(len(uniq_key), float)
    step = 15000
    for a in range(0, len(uniq_key), step):
        b = min(a + step, len(uniq_key))
        ii = u_bidx[a:b]
        q_uniq[a:b] = prob_no_rows(PM[ii], lam[ii], r[ii], pi[ii], u_T[a:b])
    q = q_uniq[inv]
    p_model = np.where(side_yes == 1, 1.0 - q, q)
    p_model = np.clip(p_model, 1e-6, 1 - 1e-6)
    out = contracts.copy()
    out["p_model"] = p_model
    return out


# ---------------------------------------------------------------------------
# Metrics and cluster bootstrap
# ---------------------------------------------------------------------------
def eval_fold(contracts, fold, model_col="p_model", base_col="p_market", seed_off=0):
    y = contracts["y"].to_numpy(float)
    pm = np.clip(contracts[model_col].to_numpy(float), 1e-6, 1 - 1e-6)
    pb = np.clip(contracts[base_col].to_numpy(float), 1e-6, 1 - 1e-6)
    b_model = float(np.mean((pm - y) ** 2))
    b_base = float(np.mean((pb - y) ** 2))
    ll_model = float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm)))
    ll_base = float(-np.mean(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    db = (pm - y) ** 2 - (pb - y) ** 2
    dl = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) - (-(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    gid = contracts["gid"].astype(str).to_numpy()
    date = contracts["date"].astype(str).to_numpy()
    res = {
        "n": int(len(contracts)),
        "n_games": int(contracts["gid"].nunique()),
        "n_dates": int(contracts["date"].nunique()),
        "hit_rate": float(y.mean()),
        "brier_model": b_model, "brier_market": b_base,
        "brier_skill_vs_market": float(1 - b_model / b_base) if b_base > 0 else None,
        "log_loss_model": ll_model, "log_loss_market": ll_base,
        "dBrier": float(db.mean()), "dLogLoss": float(dl.mean()),
    }
    tests = []
    for tag, arr, cl in [("dBrier_gid", db, gid), ("dBrier_date", db, date),
                         ("dLogLoss_gid", dl, gid), ("dLogLoss_date", dl, date)]:
        r = boot_mean_diff_cluster(arr, cl, SEED + seed_off + len(fold) * 31 + len(tag) * 7)
        res[tag] = r
        tests.append((f"{fold}|market|{tag}", r["p_ge0"]))
    # tail ECE (80-99%) on market high-prob band
    tail_mask = (pb >= 0.80) & (pb <= 0.99)
    if tail_mask.sum() > 50:
        res["tail_n"] = int(tail_mask.sum())
        res["tail_ece_model"] = float(ece_10bin(pm[tail_mask], y[tail_mask]))
        res["tail_ece_market"] = float(ece_10bin(pb[tail_mask], y[tail_mask]))
        res["tail_brier_model"] = float(np.mean((pm[tail_mask] - y[tail_mask]) ** 2))
        res["tail_brier_market"] = float(np.mean((pb[tail_mask] - y[tail_mask]) ** 2))
        res["tail_log_loss_model"] = float(-np.mean(y[tail_mask] * np.log(pm[tail_mask]) + (1 - y[tail_mask]) * np.log(1 - pm[tail_mask])))
        res["tail_log_loss_market"] = float(-np.mean(y[tail_mask] * np.log(pb[tail_mask]) + (1 - y[tail_mask]) * np.log(1 - pb[tail_mask])))
    else:
        res["tail_n"] = int(tail_mask.sum())
        res["tail_ece_model"] = None
        res["tail_ece_market"] = None
    # by rung type
    by_rung = {}
    for rung in ["main", "alt"]:
        is_main = contracts["rung"].astype(str).str.startswith("main").to_numpy()
        m = is_main if rung == "main" else ~is_main
        if m.sum() > 0:
            by_rung[rung] = {
                "n": int(m.sum()),
                "brier_model": float(np.mean((pm[m] - y[m]) ** 2)),
                "brier_market": float(np.mean((pb[m] - y[m]) ** 2)),
                "log_loss_model": float(-np.mean(y[m] * np.log(pm[m]) + (1 - y[m]) * np.log(1 - pm[m]))),
                "log_loss_market": float(-np.mean(y[m] * np.log(pb[m]) + (1 - y[m]) * np.log(1 - pb[m]))),
            }
    res["by_rung"] = by_rung
    return res, tests


def ece_10bin(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    for b in range(bins):
        m = idx == b
        nb = int(m.sum())
        if nb == 0:
            continue
        tot += nb / len(p) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(tot)


# ---------------------------------------------------------------------------
# Dec-2026 real Kalshi panel from real_kalshi_combos + box scores
# ---------------------------------------------------------------------------
def _utc_to_et_date(raw_date):
    """Convert nba_box UTC ISO timestamp (e.g. 2026-12-16T00:30Z) to America/New_York ET game date."""
    s = str(raw_date or "").strip()
    if len(s) >= 16 and ("T" in s or " " in s):
        from datetime import datetime, timezone
        from zoneinfo import ZoneInfo
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        except Exception:
            pass
    return s[:10]


def parse_box_all():
    name_to_pid = {}
    rows = []
    team_rows = []
    for p in sorted(glob.glob(str(BOX_DIR / "*.json"))):
        d = json.load(open(p))
        date = _utc_to_et_date(d.get("date", ""))
        gid = str(d.get("id", ""))
        comps = d.get("competitors", [])
        home = away = None
        score = {}
        periods = 0
        for c in comps:
            abbr = c.get("abbr")
            score[abbr] = float(c.get("score", 0) or 0)
            if c.get("homeAway") == "home":
                home = abbr
            else:
                away = abbr
            periods = max(periods, len(c.get("linescores", []) or []))
        for tobj in d.get("players", []):
            team = tobj["team"]["abbreviation"]
            opp = away if team == home else home
            tmargin = score.get(team, 0) - score.get(opp, 0)
            team_rows.append({"gid": gid, "date": date, "team": team, "opp": opp,
                              "home": int(team == home), "margin": tmargin, "periods": periods,
                              "starter_min": np.nan, "bench_min": np.nan})
            for st in tobj.get("statistics", []):
                names = st.get("names", [])
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []):
                    ath = a.get("athlete", {})
                    nm = ath.get("displayName", "")
                    nk = norm_name(nm)
                    pid = str(ath.get("id", ""))
                    if pid and nk:
                        name_to_pid.setdefault(nk, pid)
                    vals = a.get("stats", [])

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            return float(x)
                        except Exception:
                            return np.nan

                    mins = num(gv("MIN", "minutes"))
                    pts = num(gv("PTS", "points"))
                    reb = num(gv("REB", "rebounds"))
                    ast = num(gv("AST", "assists"))
                    tp = gv("3PT")
                    tpm = np.nan
                    if tp is not None:
                        try:
                            tpm = float(str(tp).split("-")[0])
                        except Exception:
                            tpm = np.nan
                    dnp = bool(a.get("didNotPlay"))
                    rows.append({
                        "gid": gid, "date": date, "pid": pid, "name_norm": nk, "player": nm,
                        "team": team, "starter": int(bool(a.get("starter"))), "dnp": int(dnp),
                        "min": mins, "pts": pts, "reb": reb, "ast": ast, "tpm": tpm,
                        "margin": tmargin, "home": int(team == home), "opp": opp,
                    })
    box = pd.DataFrame(rows)
    box_team = pd.DataFrame(team_rows)
    # fill starter_min/bench_min per team-game from box
    if len(box):
        tmp = box.copy()
        tmp["is_starter"] = tmp["starter"]
        agg = tmp.groupby(["gid", "team"]).apply(
            lambda g: pd.Series({
                "starter_min": float(g.loc[g.is_starter == 1, "min"].sum()),
                "bench_min": float(g.loc[g.is_starter == 0, "min"].sum())})).reset_index()
        box_team = box_team.drop(columns=["starter_min", "bench_min"]).merge(agg, on=["gid", "team"], how="left")
    return box, box_team, name_to_pid


def build_f3_primary(box, box_team, name_to_pid):
    """Dec-2026 real Kalshi legs (real_kalshi_combos) settled by box scores."""
    raw = []
    with open(COMBO_JSONL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not str(d.get("placed_at", "")).startswith("2026-12"):
                continue
            slate = str(d.get("slate_date", ""))[:10]
            for lg in d.get("legs", []) or []:
                if not isinstance(lg, dict):
                    continue
                if str(lg.get("sport", "")).lower() != "nba":
                    continue
                raw.append((slate, d.get("slate_date"), lg))
    series_stat = {
        "KXNBAREB": "reb", "KXNBAREBPROT": "reb", "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
        "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm", "KXNBAAST": "ast", "KXNBAASTPROT": "ast",
    }
    box_key = {}
    for r in box.itertuples(index=False):
        box_key[(r.date, r.name_norm)] = r

    def parse_line(lg):
        if lg.get("line") is not None:
            try:
                return float(lg["line"])
            except Exception:
                pass
        m = re.search(r":\s*(\d+(?:\.\d+)?)\+", str(lg.get("title", "")))
        return float(m.group(1)) if m else None

    recs = []
    for slate, slate_raw, lg in raw:
        st = series_stat.get(str(lg.get("series", "")))
        line = parse_line(lg)
        if st is None or line is None:
            continue
        nk = norm_name(lg.get("player", ""))
        br = box_key.get((str(slate)[:10], nk))
        if br is None:
            continue
        # DNP scalar-settlement exclusion
        if int(br.dnp) == 1 or not np.isfinite(br.min) or br.min <= 0:
            continue
        actual = getattr(br, st)
        if not np.isfinite(actual):
            continue
        side = str(lg.get("side", "")).lower()
        if side not in ("yes", "no"):
            continue
        T = int(math.ceil(line - 1e-9))
        hit = (1 if actual >= T else 0) if side == "yes" else (1 if actual < T else 0)
        ask = float(lg.get("ask"))
        bid = lg.get("bid")
        spread = float(ask) - float(bid) if bid is not None else None
        recs.append({
            "date": str(slate)[:10], "gid": str(br.gid), "pid": str(br.pid),
            "player": lg.get("player"), "name_norm": nk, "team": br.team,
            "stat": st, "line": float(line), "T": T, "side_yes": int(side == "yes"),
            "y": int(hit), "ask": ask, "bid": None if bid is None else float(bid),
            "spread": spread, "live": bool(lg.get("live")) if lg.get("live") is not None else False,
            "actual": float(actual),
        })
    df = pd.DataFrame(recs)
    if len(df):
        df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
        df = df[(df["spread"].notna()) & (df["spread"] <= SPREAD_MAX + 1e-9)].copy()
        df = df[~df["live"]].copy()
    return df


# ---------------------------------------------------------------------------
# F3 (2026-27) prior features from combined historical + 2026-27 box
# ---------------------------------------------------------------------------
def build_f3_prior_table(pf, box, box_team, tg, base):
    """Combined player-games with causal priors, keyed by (date, name_norm)."""
    # public name for historical players: pid -> name from base
    pn = base[["pid", "player"]].drop_duplicates("pid").copy()
    pn["name_norm"] = pn["player"].map(norm_name)
    pid2name = dict(zip(pn["pid"].astype(str), pn["name_norm"]))
    name2pid = {}
    for nm, pid in zip(pn["name_norm"], pn["pid"].astype(str)):
        name2pid.setdefault(nm, pid)

    hist = pf[["gid", "pid", "date", "season", "team", "starter", "min", "pts", "reb", "ast", "tpm", "margin"]].copy()
    hist["name_norm"] = hist["pid"].map(pid2name)

    bx = box.copy()
    # resolve pid by name to align with historical where possible
    bx["pid"] = bx["name_norm"].map(lambda k: name2pid.get(k, "bx:" + k))
    bx2 = bx[["gid", "pid", "date", "name_norm", "team", "starter", "min", "pts", "reb", "ast", "tpm", "margin"]].copy()
    bx2["season"] = "2026-27"
    comb = pd.concat([hist, bx2], ignore_index=True)
    comb = comb[~comb["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    comb = add_player_priors(comb)
    return comb, pid2name, name2pid


def build_f3_team_prior(tg, box_team):
    bx = box_team[["gid", "date", "team", "margin", "periods", "starter_min", "bench_min"]].copy()
    bx["season"] = "2026-27"
    comb = pd.concat([tg[["gid", "date", "team", "margin", "periods", "starter_min", "bench_min", "season"]],
                      bx], ignore_index=True)
    comb = comb[~comb["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    comb = add_team_priors(comb)
    return comb


def predict_f3_panel(df, prior_table, team_prior_table, params, box_all_pid_team):
    """Attach priors and compute p_model for F3 legs (zero-refit)."""
    # prior row for (date, name_norm): current box row carries strictly-prior features
    pk = prior_table[["date", "name_norm", "prior_n", "prior_min_mean", "prior_min_sd",
                      "prior_starter_rate", "prior_min_normal_mean", "prior_min_blow_mean",
                      "prior_normal_count", "prior_sum_min"] +
                     [f"prior_sum_{s}" for s in STATS] + [f"prior_rate_{s}" for s in STATS]].copy()
    pk = pk.drop_duplicates(["date", "name_norm"])
    d = df.merge(pk, on=["date", "name_norm"], how="left")
    # team prior row for (date, team)
    tk = team_prior_table[["date", "team", "prior_ot_rate", "prior_blow_rate", "prior_starter_min",
                           "prior_rating", "team_prior_n", "margin", "periods"]].copy()
    tk = tk.drop_duplicates(["date", "team"])
    d = d.merge(tk, on=["date", "team"], how="left")
    # spread proxy from prior team ratings (home/away from box)
    # attach opponent prior rating and home indicator
    box_pid = box_all_pid_team.drop_duplicates(["date", "name_norm", "team"]).copy()
    # opponent: from box row opp
    br = box_all_pid_team[["date", "name_norm", "team", "opp", "home"]].drop_duplicates(["date", "name_norm"])
    d = d.merge(br[["date", "name_norm", "opp", "home"]], on=["date", "name_norm"], how="left", suffixes=("", "_bx"))
    # opponent prior rating as of date
    to = team_prior_table[["date", "team", "prior_rating"]].drop_duplicates(["date", "team"]).rename(
        columns={"team": "opp", "prior_rating": "opp_prior_rating"})
    d = d.merge(to, on=["date", "opp"], how="left")
    home_rating = np.where(d["home"].fillna(0).to_numpy() == 1, d["prior_rating"].to_numpy(float), d["opp_prior_rating"].to_numpy(float))
    away_rating = np.where(d["home"].fillna(0).to_numpy() == 1, d["opp_prior_rating"].to_numpy(float), d["prior_rating"].to_numpy(float))
    spread_home = (home_rating - away_rating) + 2.5
    d["spread_proxy_home"] = np.where(d["home"].fillna(0).to_numpy() == 1, spread_home, -spread_home)
    d["spread_proxy_home"] = np.nan_to_num(d["spread_proxy_home"], nan=2.5)

    # build pseudo base rows (one per leg) with needed columns
    d = d.reset_index(drop=True)
    d["_bidx"] = np.arange(len(d))
    PM = row_minutes_mixture(d, params, use_structure=True)
    lam, r, pi = row_stat_params(d, params)
    q = prob_no_rows(PM, lam, r, pi, d["T"].to_numpy(int))
    d["p_model"] = np.clip(np.where(d["side_yes"].to_numpy() == 1, 1 - q, q), 1e-6, 1 - 1e-6)
    # rolling-average baseline
    PM_ra = row_minutes_mixture(d, params, use_structure=False)
    q_ra = prob_no_rows(PM_ra, lam, r, pi, d["T"].to_numpy(int))
    d["p_ra"] = np.clip(np.where(d["side_yes"].to_numpy() == 1, 1 - q_ra, q_ra), 1e-6, 1 - 1e-6)
    return d


# ---------------------------------------------------------------------------
# PBP audit (2025-26 substitution/stint and Q4 pull-time coverage)
# ---------------------------------------------------------------------------
def pbp_audit(pf, base):
    log("PBP audit from summary_slim (2025-26 substitution events)")
    sp = base.drop_duplicates("gid")[["gid", "spread_proxy_home"]].copy()
    sp["abs_spread"] = sp["spread_proxy_home"].abs()
    spmap = dict(zip(sp["gid"], sp["abs_spread"]))
    st_map = {}
    pf25 = pf[pf["season"] == "2025-26"]
    for r in pf25[["gid", "pid", "team", "starter"]].itertuples(index=False):
        if int(r.starter) == 1:
            st_map.setdefault((str(r.gid), str(r.team)), set()).add(str(r.pid))
    n_games = 0
    n_subs = 0
    stint_secs = []
    pull_rows = []
    for p in sorted(glob.glob(str(PBP_DIR / "*.json"))):
        d = json.load(open(p))
        gid = str(d.get("id", ""))
        plays = d.get("plays", [])
        if not plays:
            continue
        n_games += 1
        tm_abbr = {}
        for c in d.get("competitors", []):
            tm_abbr[str(c.get("id"))] = c.get("abbr")
        # substitution events
        subs = [pl for pl in plays if pl.get("t") == "Substitution"]
        n_subs += len(subs)
        by_team = {}
        for pl in subs:
            tm = str(pl.get("tm"))
            abbr = tm_abbr.get(tm, tm)
            per = int(pl.get("p", 0) or 0)
            clk = str(pl.get("c", "12:00"))
            try:
                mm, ss = clk.split(":")
                rem = int(mm) * 60 + int(ss)
            except Exception:
                continue
            # chronological coordinate: elapsed seconds from start of regulation
            t_abs = (per - 1) * 720 + (720 - rem)
            ath = pl.get("ath", [])
            out_id = str(ath[1]) if len(ath) >= 2 else None
            by_team.setdefault(abbr, []).append((t_abs, per, rem, out_id, pl.get("h", 0), pl.get("a", 0)))
        for abbr, evs in by_team.items():
            evs.sort(key=lambda x: x[0])
            for i in range(1, len(evs)):
                dt = evs[i][0] - evs[i - 1][0]
                if 0 < dt < 1200:
                    stint_secs.append(dt)
            # Q4 last starter sub-out
            starters = st_map.get((gid, abbr), set())
            if not starters:
                continue
            q4 = [e for e in evs if e[1] == 4 and e[3] in starters]
            if q4:
                last = q4[-1]
                # team margin at that moment
                h, a = float(last[4]), float(last[5])
                # determine if team is home from competitor list
                # tm id mapping not stored per event; use max/min only: abs margin
                pull_rows.append({"gid": gid, "team": abbr, "q4_pull_rem": last[2],
                                  "abs_margin": abs(h - a),
                                  "abs_spread": spmap.get(gid, np.nan)})
    stint = np.array(stint_secs, float)
    audit = {
        "pbp_source": "data/nba_factors/summary_slim/*.json (2025-26 PBP; plus 2 games 2026-10)",
        "n_games_with_plays": int(n_games),
        "n_substitution_events": int(n_subs),
        "subs_per_game": safe(n_subs / max(n_games, 1)),
        "median_stint_interval_sec": safe(float(np.median(stint))) if len(stint) else None,
        "mean_stint_interval_sec": safe(float(np.mean(stint))) if len(stint) else None,
        "n_stint_intervals": int(len(stint)),
        "n_q4_starter_pull_events": int(len(pull_rows)),
    }
    if pull_rows:
        pr = pd.DataFrame(pull_rows)
        pr["blow"] = (pr["abs_margin"] >= 15).astype(int)
        audit["q4_last_starter_pull_median_rem_sec_by_margin"] = {
            "close_lt8": safe(float(pr.loc[pr.abs_margin < 8, "q4_pull_rem"].median())) if (pr.abs_margin < 8).any() else None,
            "mid_8_15": safe(float(pr.loc[(pr.abs_margin >= 8) & (pr.abs_margin < 15), "q4_pull_rem"].median())) if ((pr.abs_margin >= 8) & (pr.abs_margin < 15)).any() else None,
            "blow_ge15": safe(float(pr.loc[pr.abs_margin >= 15, "q4_pull_rem"].median())) if (pr.abs_margin >= 15).any() else None,
        }
        audit["n_q4_pull_by_margin"] = {
            "close_lt8": int((pr.abs_margin < 8).sum()),
            "mid_8_15": int(((pr.abs_margin >= 8) & (pr.abs_margin < 15)).sum()),
            "blow_ge15": int((pr.abs_margin >= 15).sum()),
        }
    return audit


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def write_report(out):
    L = []
    A = L.append
    A("# FBQ-363: Coach Stint/Substitution Schedules & Blowout Garbage-Time Minutes Mixture Model (NBA)\n")
    A(f"- **Verdict:** **{out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']})")
    A(f"- **Generated:** {out['generated_at']}")
    A(f"- **Mechanism:** team (= coach proxy) rotation/hazard parameters from prior games + 3-component minutes mixture (normal / blowout pull-or-garbage / OT) convolved with NB2/ZINB per-minute stat distributions; zero tabular GBDT, zero FBQ-316 recycling.\n")
    A("## 1. Data & coverage audit\n")
    da = out["data_audit"]
    A(f"- Historical panel: `fs_nba_base.parquet` rows={da['base_rows']}, seasons={da['base_seasons']}, "
      f"gids={da['base_gids']}; Nov 28-29 excluded.")
    A(f"- Player-games for priors: `data/nba_factors/player_features.pkl` rows={da['pf_rows']}; team-games: `data/nba_factors/team_games.pkl` rows={da['tg_rows']}.")
    A(f"- Coach identity: **no coach id field exists in local table schemas**; franchise team is used as the coach proxy "
      f"(30 teams), with per-team shrunk pull thresholds and prior team OT/blowout/Q4 rates.")
    A(f"- PBP (substitution events) coverage: {da['pbp']['n_games_with_plays']} games (2025-26), "
      f"{da['pbp']['n_substitution_events']} substitution events, median stint interval="
      f"{da['pbp']['median_stint_interval_sec']}s; Q4 starter-pull median seconds remaining "
      f"{da['pbp'].get('q4_last_starter_pull_median_rem_sec_by_margin')}.")
    A(f"- Dec-2026 real Kalshi panel: `data/real_kalshi_combos.jsonl` Dec-2026 NBA legs, settled from `data/raw/nba_box/`, "
      f"DNP excluded, live excluded, spread<=0.05 filter. Liquid settleable legs n={da['f3']['n_legs_liquid']}.")
    A("")
    A("## 2. Structural parameters (estimated on each fold's training seasons only)\n")
    for fn, p in out["fold_results"].items():
        sp = p["structural_params"]
        A(f"- **{fn}** train={sp['train_seasons']}: beta_ot={np.round(sp['beta_ot'],3).tolist()}, "
          f"beta_blow={np.round(sp['beta_blow'],3).tolist()}, s_star_league={sp['s_star_league']:.2f}, "
          f"c_start={sp['c_start']:.3f}, c_bench={sp['c_bench']:.3f}, "
          f"blow_rate_train={sp['blow_rate_train']:.3f}, ot_rate_train={sp['ot_rate_train']:.3f}; "
          f"dispersion={ {k: round(v['r'],2) for k,v in sp['dispersion'].items()} }, "
          f"pi={ {k: round(v['pi'],3) for k,v in sp['dispersion'].items()} }.")
    A("")
    A("## 3. Out-of-sample head-to-head vs closing market B1 and rolling-average baseline\n")
    A("| Fold | Model | n | Brier model | Brier market | LL model | LL market | dBrier | dBrier gid CI95 | dBrier date CI95 | dLL | dLL gid CI95 | dLL date CI95 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|")
    for fn, p in out["fold_results"].items():
        for tag, key in [("MIX (structural)", "mix_vs_market"), ("RA (rolling-avg)", "ra_vs_market")]:
            m = p[key]
            A(f"| {fn} | {tag} | {m['n']} | {m['brier_model']:.5f} | {m['brier_market']:.5f} | "
              f"{m['log_loss_model']:.5f} | {m['log_loss_market']:.5f} | {m['dBrier']:+.5f} | "
              f"[{m['dBrier_gid']['ci95'][0]:+.5f}, {m['dBrier_gid']['ci95'][1]:+.5f}] | "
              f"[{m['dBrier_date']['ci95'][0]:+.5f}, {m['dBrier_date']['ci95'][1]:+.5f}] | "
              f"{m['dLogLoss']:+.5f} | "
              f"[{m['dLogLoss_gid']['ci95'][0]:+.5f}, {m['dLogLoss_gid']['ci95'][1]:+.5f}] | "
              f"[{m['dLogLoss_date']['ci95'][0]:+.5f}, {m['dLogLoss_date']['ci95'][1]:+.5f}] |")
    A("")
    A("### Structural mixture vs rolling-average baseline (same NB2/ZINB convolution, single normal minutes component)\n")
    A("| Fold | MIX dBrier vs B1 | RA dBrier vs B1 | MIX dBrier - RA dBrier | MIX dLL - RA dLL |")
    A("|---|---:|---:|---:|---:|")
    for fn, p in out["fold_results"].items():
        mm = p["mix_vs_market"]
        rr = p["ra_vs_market"]
        A(f"| {fn} | {mm['dBrier']:+.5f} | {rr['dBrier']:+.5f} | {mm['dBrier']-rr['dBrier']:+.5f} | "
          f"{mm['dLogLoss']-rr['dLogLoss']:+.5f} |")
    A("")
    A("### Tail ECE (market-implied 80-99% band) and rung split\n")
    A("| Fold | tail n | tail ECE model | tail ECE market | tail Brier model | tail Brier market | main n | main dBrier | alt n | alt dBrier |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fn, p in out["fold_results"].items():
        m = p["mix_vs_market"]
        br = m.get("by_rung", {})
        mn = br.get("main", {})
        al = br.get("alt", {})
        A(f"| {fn} | {m.get('tail_n')} | {m.get('tail_ece_model')} | {m.get('tail_ece_market')} | "
          f"{m.get('tail_brier_model')} | {m.get('tail_brier_market')} | "
          f"{mn.get('n')} | {6.0 if mn.get('brier_model') is None else mn['brier_model']-mn['brier_market']:+.5f} | "
          f"{al.get('n')} | {6.0 if al.get('brier_model') is None else al['brier_model']-al['brier_market']:+.5f} |")
    A("")
    A("## 4. Multiplicity family (BH / Holm)\n")
    A(f"- Tests: {out['multiplicity']['family_size']}, BH q<=0.05: {out['multiplicity']['bh_q_le_05']}, "
      f"Holm q<=0.05: {out['multiplicity']['holm_q_le_05']}, min BH q={out['multiplicity']['min_bh_q']}.")
    A("| test | estimate | p | q_BH | p_Holm |")
    A("|---|---:|---:|---:|---:|")
    for t in out["multiplicity"]["tests"]:
        A(f"| {t['test']} | {t.get('estimate')} | {t.get('p')} | {t.get('q_bh')} | {t.get('p_holm')} |")
    A("")
    A("## 5. Zero-refit Dec-2026 real Kalshi ceil-fee ask check\n")
    f3 = out["f3"]
    A(f"- Primary strict panel (real_kalshi_combos Dec-2026 NBA single-stat, settled by box, DNP excluded, "
      f"spread<=0.05, non-live): n={f3['n_legs_liquid']}, legs with model edge (p_model>ask+fee)="
      f"{f3['n_model_selected']}.")
    A(f"- Primary model-selected ROI (exact taker fee ceil(0.07*p*(1-p)*100)/100): "
      f"ROI={f3['model_selected_roi']['roi']}, n_traded={f3['model_selected_roi'].get('n_traded')}, "
      f"n_dates_selected={f3['model_selected_roi'].get('n_dates_selected')}, "
      f"n_games_selected={f3['model_selected_roi'].get('n_games_selected')}, "
      f"date CI95={f3['model_selected_roi']['roi_ci_date']}, gid CI95={f3['model_selected_roi']['roi_ci_gid']}.")
    A(f"- Note: selected legs fall on {f3['model_selected_roi'].get('n_dates_selected')} date cluster(s); "
      f"the date bootstrap CI is degenerate when all selected legs share one date, so rely on the game-clustered CI.")
    A(f"- Primary all-liquid-legs descriptive ROI: {f3['all_liquid_roi']['roi']} "
      f"(n={f3['all_liquid_roi']['n']}, date CI95={f3['all_liquid_roi']['roi_ci_date']}, "
      f"gid CI95={f3['all_liquid_roi']['roi_ci_gid']}).")
    A(f"- Supplemental F3 panel (`fs_parlay_forward_legs.parquet`, Dec-2026 NBA kalshi_ask, ask==fair, "
      f"no spread column): n={f3['supplemental'].get('n')}, model Brier vs market Brier="
      f"{f3['supplemental'].get('brier_model')} vs {f3['supplemental'].get('brier_market')}, "
      f"model-selected ROI={f3['supplemental'].get('roi_model_selected')}.")
    A(f"- Note: the local Dec-2026 forward parquet has ask==fair and no bid/ask spread; the strict spread<=0.05 "
      f"filter is enforced only on the primary `data/real_kalshi_combos.jsonl` panel where bid/ask are stored.")
    A("")
    A("## 6. Pass/fail gate\n")
    A(f"- F1 beats market Brier & log-loss (both cluster CIs <0, BH/Holm q<=0.05): {out['gates']['F1_beat_market']}")
    A(f"- F2 beats market Brier & log-loss (both cluster CIs <0, BH/Holm q<=0.05): {out['gates']['F2_beat_market']}")
    A(f"- Dec-2026 real Kalshi ROI >0 with CI>0: {out['gates']['f3_positive_roi_ci']}")
    A(f"- **Verdict: {out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}).\n")
    A("## 7. Limitations\n")
    for lim in out["limitations"]:
        A(f"- {lim}")
    A("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))


def append_master(out):
    try:
        txt = open(MASTER).read() if os.path.exists(MASTER) else ""
    except Exception:
        txt = ""
    if "## FBQ-363 verified summary" in txt:
        log("MASTER_FINDINGS already contains FBQ-363 summary; skipping append")
        return
    f1 = out["fold_results"]["F1"]["mix_vs_market"]
    f2 = out["fold_results"]["F2"]["mix_vs_market"]
    f3 = out["f3"]
    lines = [
        "",
        "## FBQ-363 verified summary (2026-12-23)",
        f"1. **Verdict: {out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}); "
        "structural team/coach-proxy rotation hazard + 3-component minutes mixture (normal/blowout/OT) convolved "
        "with NB2/ZINB per-minute stat distributions; F1 test 2024-25, F2 test 2025-26, zero gid overlap, Nov 28-29 excluded, "
        f"B=1000 gid+date clustered bootstrap, full-family BH+Holm over {out['multiplicity']['family_size']} tests.",
        f"2. **OOS vs closing market B1:** F1 n={f1['n']} Brier {f1['brier_model']:.6f} vs {f1['brier_market']:.6f} "
        f"(dBrier {f1['dBrier']:+.6f}, gid CI {f1['dBrier_gid']['ci95']}, date CI {f1['dBrier_date']['ci95']}); "
        f"F2 n={f2['n']} Brier {f2['brier_model']:.6f} vs {f2['brier_market']:.6f} "
        f"(dBrier {f2['dBrier']:+.6f}, gid CI {f2['dBrier_gid']['ci95']}, date CI {f2['dBrier_date']['ci95']}); "
        f"dLogLoss F1 {f1['dLogLoss']:+.6f}, F2 {f2['dLogLoss']:+.6f}.",
        f"3. **Tail/baselines:** tail 80-99% n F1={f1.get('tail_n')}/F2={f2.get('tail_n')}, tail ECE model/market "
        f"F1={f1.get('tail_ece_model')}/{f1.get('tail_ece_market')}, F2={f2.get('tail_ece_model')}/{f2.get('tail_ece_market')}; "
        f"rolling-average baseline dBrier F1={out['fold_results']['F1']['ra_vs_market']['dBrier']:+.6f}, "
        f"F2={out['fold_results']['F2']['ra_vs_market']['dBrier']:+.6f}.",
        f"4. **Dec-2026 real Kalshi:** strict panel n_liquid={f3['n_legs_liquid']}, model-selected="
        f"{f3['n_model_selected']}, ROI={f3['model_selected_roi']['roi']} CI_date={f3['model_selected_roi']['roi_ci_date']} "
        f"CI_gid={f3['model_selected_roi']['roi_ci_gid']}; exact ceil fee 0.07, spread<=0.05, DNP excluded; "
        f"supplemental forward n={f3['supplemental'].get('n')} ROI_sel={f3['supplemental'].get('roi_model_selected')}.",
        f"5. **Artifacts:** `{STEM}.py/.md/.json` + `fbq363_work/` compact frozen-evaluator/blind-recompute JSONs; "
        "read-only inputs (no SQLite opened), no bets/APIs/secrets, no raw prediction dumps retained, no git push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")


def main():
    WORK.mkdir(exist_ok=True)
    base, pf, tg = load_structural_inputs()
    log(f"base rows={len(base)} seasons={base.season.value_counts().to_dict()} pf={len(pf)} tg={len(tg)}")

    # PBP audit
    pbp = pbp_audit(pf, base)

    # historical base rows for modeling: require priors
    base_use = base[base["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    base_use = base_use[base_use["n_prior"] >= 5].copy()

    fold_results = {}
    all_tests = []
    frozen_summary = {}
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        params = fit_structure(fold["train"], base, pf, tg)
        # enrich only test rows with our causal priors
        test_base = enrich_base(base_use[base_use["season"] == fold["test"]].copy(), pf, tg, params)
        test_base = test_base[np.isfinite(test_base["prior_min_mean"]) &
                              np.isfinite(test_base["prior_min_sd"]) &
                              np.isfinite(test_base["prior_starter_rate"]) &
                              np.isfinite(test_base["prior_sum_min"])].copy()
        test_base = test_base[test_base["stat"].isin(STATS)].reset_index(drop=True)
        log(f"{fn}: test base rows={len(test_base)}")
        con = build_contracts(test_base, base_use.columns)
        log(f"{fn}: contracts={len(con)}")
        pred = predict_contracts(test_base, con, params, use_structure=True)
        pred_ra = predict_contracts(test_base, con, params, use_structure=False)
        pred["p_ra"] = pred_ra["p_model"].to_numpy()
        # evaluate MIX vs market, RA vs market
        mix_res, tests_m = eval_fold(pred, fn, model_col="p_model", base_col="p_market", seed_off=fi * 1000)
        ra_res, tests_ra = eval_fold(pred, fn, model_col="p_ra", base_col="p_market", seed_off=fi * 1000 + 500)
        all_tests += tests_m + [(f"{fn}|RA|{t.split('|')[-1]}", p) for t, p in tests_ra]
        fold_results[fn] = {
            "structural_params": params,
            "mix_vs_market": mix_res,
            "ra_vs_market": ra_res,
            "mix_vs_ra": {
                "n": int(len(pred)),
                "dBrier": float(np.mean((pred.p_model.to_numpy(float) - pred.y.to_numpy(float)) ** 2 -
                                        (pred.p_ra.to_numpy(float) - pred.y.to_numpy(float)) ** 2)),
                "dLogLoss": float(np.mean(
                    (-(pred.y.to_numpy(float) * np.log(np.clip(pred.p_model.to_numpy(float), 1e-6, 1 - 1e-6)) +
                      (1 - pred.y.to_numpy(float)) * np.log(np.clip(1 - pred.p_model.to_numpy(float), 1e-6, 1 - 1e-6)))) -
                    (-(pred.y.to_numpy(float) * np.log(np.clip(pred.p_ra.to_numpy(float), 1e-6, 1 - 1e-6)) +
                      (1 - pred.y.to_numpy(float)) * np.log(np.clip(1 - pred.p_ra.to_numpy(float), 1e-6, 1 - 1e-6)))))),
            },
        }
        # frozen evaluator + blind recompute on primary model (keep compact JSONs only)
        tmp_pred = WORK / f"{STEM}_{fn}_preds.csv"
        tmp_cols = pd.DataFrame({
            "outcome": pred["y"].astype(int),
            "date": pred["date"].astype(str),
            "gid": pred["gid"].astype(str),
            "p_market": np.clip(pred["p_market"].astype(float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(pred["p_model"].astype(float), 1e-6, 1 - 1e-6),
            "split": "test",
        })
        tmp_cols.to_csv(tmp_pred, index=False)
        out_eval = WORK / f"{STEM}_{fn}_frozen_eval.json"
        cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval", "--preds", str(tmp_pred),
               "--study-id", STUDY, "--variant-id", f"{fn}_coach_stint_blowout_mixture",
               "--family", "fbq363_coach_stint_mixture", "--status", "discard",
               "--stake", "dollar", "--bootstrap", "1000", "--out", str(out_eval)]
        pe = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
        claim_path = WORK / f"{STEM}_{fn}_claim.json"
        claim = {
            "n": int(len(tmp_cols)), "hit_rate": float(tmp_cols["outcome"].mean()),
            "brier": float(np.mean((tmp_cols["p_model"].to_numpy() - tmp_cols["outcome"].to_numpy()) ** 2)),
            "log_loss": float(-np.mean(tmp_cols["outcome"] * np.log(tmp_cols["p_model"]) +
                                       (1 - tmp_cols["outcome"]) * np.log(1 - tmp_cols["p_model"]))),
        }
        claim_path.write_text(json.dumps(claim, indent=2))
        out_blind = WORK / f"{STEM}_{fn}_blind.json"
        pb = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(tmp_pred),
                             "--claimed", str(claim_path), "--tol", "0.005", "--min-n", "50",
                             "--stake", "dollar", "--json"],
                            cwd=HERE, capture_output=True, text=True)
        try:
            blind_json = json.loads(pb.stdout)
        except Exception:
            blind_json = {"raw_stdout": pb.stdout[:1000], "raw_stderr": pb.stderr[:500], "rc": pb.returncode}
        out_blind.write_text(json.dumps(json_clean(blind_json), indent=2))
        # disk hygiene: delete intermediate prediction dump
        try:
            tmp_pred.unlink()
        except Exception:
            pass
        frozen_summary[fn] = {
            "frozen_eval_rc": pe.returncode,
            "blind_rc": pb.returncode,
            "blind_result": blind_json.get("result"),
            "blind_blocks": blind_json.get("blocks"),
            "eval_json": f"fbq363_work/{out_eval.name}",
            "blind_json": f"fbq363_work/{out_blind.name}",
        }
        log(f"{fn}: frozen eval rc={pe.returncode} blind rc={pb.returncode} result={blind_json.get('result')} "
            f"blocks={blind_json.get('blocks')}")
        if pe.returncode != 0:
            log("  frozen stderr:", pe.stderr[:300])
        if pb.returncode != 0:
            log("  blind stdout:", pb.stdout[:400])

    # ---- F3 Dec-2026 zero-refit check ----
    params_all = fit_structure(["2023-24", "2024-25", "2025-26"], base, pf, tg)
    log("building F3 Dec-2026 panels")
    box, box_team, name_to_pid = parse_box_all()
    f3_primary = build_f3_primary(box, box_team, name_to_pid)
    log(f"F3 primary liquid settleable legs={len(f3_primary)}")
    prior_table, pid2name, name2pid = build_f3_prior_table(pf, box, box_team, tg, base)
    team_prior_table = build_f3_team_prior(tg, box_team)
    box_attach = box[["date", "name_norm", "team", "opp", "home"]].copy()
    f3_res = {"n_legs_liquid": int(len(f3_primary))}
    if len(f3_primary):
        f3p = predict_f3_panel(f3_primary, prior_table, team_prior_table, params_all, box_attach)
        f3p = f3p[np.isfinite(f3p["prior_min_mean"]) & np.isfinite(f3p["prior_sum_min"])].copy()
        f3p["fee"] = kalshi_fee(f3p["ask"].to_numpy(float))
        f3p["cost"] = f3p["ask"].to_numpy(float) + f3p["fee"].to_numpy(float)
        f3p["trade"] = f3p["p_model"].to_numpy(float) > f3p["cost"].to_numpy(float)
        d_r = boot_roi_cluster(f3p["y"].to_numpy(float), f3p["cost"].to_numpy(float),
                               f3p["trade"].to_numpy(bool), f3p["date"].astype(str).to_numpy(), SEED + 9001)
        g_r = boot_roi_cluster(f3p["y"].to_numpy(float), f3p["cost"].to_numpy(float),
                               f3p["trade"].to_numpy(bool), f3p["gid"].astype(str).to_numpy(), SEED + 9002)
        all_mask = np.ones(len(f3p), bool)
        ad = boot_roi_cluster(f3p["y"].to_numpy(float), f3p["cost"].to_numpy(float), all_mask,
                              f3p["date"].astype(str).to_numpy(), SEED + 9003)
        ag = boot_roi_cluster(f3p["y"].to_numpy(float), f3p["cost"].to_numpy(float), all_mask,
                              f3p["gid"].astype(str).to_numpy(), SEED + 9004)
        f3_res.update({
            "n_legs_predictable": int(len(f3p)),
            "n_model_selected": int(f3p["trade"].sum()),
            "model_selected_roi": {
                "roi": d_r["roi"], "roi_ci_date": d_r["ci95"], "roi_ci_gid": g_r["ci95"],
                "p_le0_date": d_r["p_le0"], "p_le0_gid": g_r["p_le0"],
                "n_traded": int(d_r["n_traded"]),
                "n_dates_selected": int(f3p.loc[f3p["trade"], "date"].nunique()),
                "n_games_selected": int(f3p.loc[f3p["trade"], "gid"].nunique()),
            },
            "all_liquid_roi": {
                "roi": ad["roi"], "roi_ci_date": ad["ci95"], "roi_ci_gid": ag["ci95"],
                "p_le0_date": ad["p_le0"], "p_le0_gid": ag["p_le0"],
                "n_dates": int(f3p["date"].nunique()), "n_games": int(f3p["gid"].nunique()),
                "n": int(len(f3p)), "hit_rate": float(f3p["y"].mean()),
                "mean_ask": float(f3p["ask"].mean()),
            },
            "model_calibration": {
                "brier_model": float(np.mean((f3p["p_model"] - f3p["y"]) ** 2)),
                "brier_market": float(np.mean((f3p["ask"] - f3p["y"]) ** 2)),
                "log_loss_model": float(-np.mean(f3p["y"] * np.log(f3p["p_model"]) + (1 - f3p["y"]) * np.log(1 - f3p["p_model"]))),
                "log_loss_market": float(-np.mean(f3p["y"] * np.log(f3p["ask"]) + (1 - f3p["y"]) * np.log(1 - f3p["ask"]))),
            },
        })
        all_tests.append(("F3|primary|roi_date", d_r["p_le0"]))
        all_tests.append(("F3|primary|roi_gid", g_r["p_le0"]))
        # Do not retain raw prediction dumps; only compact metrics
    else:
        f3_res.update({"n_legs_predictable": 0, "n_model_selected": 0,
                       "model_selected_roi": {"roi": None, "roi_ci_date": [None, None], "roi_ci_gid": [None, None],
                                              "p_le0_date": None, "p_le0_gid": None, "n_traded": 0},
                       "all_liquid_roi": {"roi": None, "roi_ci_date": [None, None], "roi_ci_gid": [None, None],
                                          "p_le0_date": None, "p_le0_gid": None, "n": 0},
                       "model_calibration": {}})

    # supplemental F3 panel: fs_parlay_forward_legs NBA Dec-2026 (ask==fair, no spread)
    supp = {}
    try:
        fw = pd.read_parquet(FWD_LEGS)
        fw = fw[(fw["sport"] == "NBA") & (fw["season"] == "2026-27-Dec")].copy()
        fw["date"] = fw["date"].astype(str)
        fw = fw[~fw["date"].str.slice(5, 10).isin(BAD_MMDD)]
        mkt_map = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
        fw = fw[fw["market"].isin(mkt_map)].copy()
        fw["stat"] = fw["market"].map(mkt_map)
        fw["name_norm"] = fw["entity"].map(norm_name)
        fw["line"] = pd.to_numeric(fw["line"], errors="coerce")
        fw = fw[fw["line"].notna() & fw["ask"].notna() & fw["hit"].notna()].copy()
        fw["side_yes"] = (fw["side"].astype(str).str.upper() == "YES").astype(int)
        fw["T"] = np.ceil(fw["line"].to_numpy(float) - 1e-9).astype(int)
        fw["y"] = fw["hit"].astype(float)
        fw["ask"] = fw["ask"].astype(float)
        fw["gid"] = fw["gid"].astype(str)
        # attach priors by name + date from combined prior table (prior row of that date/name)
        # for forward panel we don't have box row for every date; use most recent prior date < leg date
        pt = prior_table[["date", "name_norm", "prior_min_mean", "prior_min_sd", "prior_starter_rate",
                          "prior_min_normal_mean", "prior_min_blow_mean", "prior_normal_count",
                          "prior_sum_min"] + [f"prior_sum_{s}" for s in STATS]].copy()
        pt = pt.sort_values("date").reset_index(drop=True)
        # merge_asof on date per name
        fw_s = fw.sort_values("date").reset_index(drop=True)
        pt_s = pt.copy()
        # map date string to int for merge_asof
        fw_s["_d"] = pd.to_datetime(fw_s["date"]).values.astype("int64")
        pt_s["_d"] = pd.to_datetime(pt_s["date"]).values.astype("int64")
        pt_s = pt_s.drop(columns=["date"])
        merged = pd.merge_asof(fw_s.sort_values("_d"), pt_s.sort_values("_d"), on="_d",
                               by="name_norm", direction="backward")
        merged = merged.drop_duplicates(["gid", "name_norm", "stat", "side", "line"]).reset_index(drop=True)
        if len(merged):
            # team prior defaults for F3 (use league defaults where team unknown)
            merged["team"] = "UNK"
            merged["prior_ot_rate"] = np.nan
            merged["prior_blow_rate"] = np.nan
            merged["spread_proxy_home"] = 4.0
            merged = merged[np.isfinite(merged["prior_min_mean"]) & np.isfinite(merged["prior_sum_min"])].copy()
        if len(merged):
            PM = row_minutes_mixture(merged, params_all, use_structure=True)
            lam, r_, pi_ = row_stat_params(merged, params_all)
            q = prob_no_rows(PM, lam, r_, pi_, merged["T"].to_numpy(int))
            merged["p_model"] = np.clip(np.where(merged["side_yes"].to_numpy() == 1, 1 - q, q), 1e-6, 1 - 1e-6)
            yv = merged["y"].to_numpy(float)
            av = np.clip(merged["ask"].to_numpy(float), 1e-6, 1 - 1e-6)
            fee = kalshi_fee(av)
            cost = av + fee
            trade = merged["p_model"].to_numpy(float) > cost
            rd = boot_roi_cluster(yv, cost, trade, merged["date"].astype(str).to_numpy(), SEED + 9101)
            rg = boot_roi_cluster(yv, cost, trade, merged["gid"].astype(str).to_numpy(), SEED + 9102)
            supp = {
                "note": "fs_parlay_forward_legs.parquet NBA Dec-2026 kalshi_ask panel; ask==fair, no spread column, "
                        "DNP not excluded (no box coverage for all dates); supplemental only, not the strict gate.",
                "n": int(len(merged)),
                "n_traded": int(trade.sum()),
                "brier_model": float(np.mean((merged["p_model"] - yv) ** 2)),
                "brier_market": float(np.mean((av - yv) ** 2)),
                "log_loss_model": float(-np.mean(yv * np.log(merged["p_model"]) + (1 - yv) * np.log(1 - merged["p_model"]))),
                "log_loss_market": float(-np.mean(yv * np.log(av) + (1 - yv) * np.log(1 - av))),
                "roi_model_selected": rd["roi"],
                "roi_ci_date": rd["ci95"], "roi_ci_gid": rg["ci95"],
                "hit_rate": float(yv.mean()), "mean_ask": float(av.mean()),
            }
            all_tests.append(("F3|supplemental|roi_date", rd["p_le0"]))
            all_tests.append(("F3|supplemental|roi_gid", rg["p_le0"]))
    except Exception as e:
        supp = {"error": str(e)}
    f3_res["supplemental"] = supp
    f3_res["excluded_dates"] = list(BAD_MMDD)

    # ---- multiplicity ----
    labels = [t[0] for t in all_tests]
    pvals = [t[1] for t in all_tests]
    qh, qb = bh_holm(pvals)
    test_rows = []
    for i, (lab, p) in enumerate(all_tests):
        test_rows.append({"test": lab, "p": safe(p), "q_bh": safe(qb[i]), "p_holm": safe(qh[i]),
                          "estimate": None})
    # fill estimates from fold results
    est_map = {}
    for fn, fr in fold_results.items():
        for metric in ["dBrier", "dLogLoss"]:
            for tag in ["gid", "date"]:
                r = fr["mix_vs_market"][f"{metric}_{tag}"]
                est_map[f"{fn}|market|{metric}_{tag}"] = r["estimate"]
                r2 = fr["ra_vs_market"][f"{metric}_{tag}"]
                est_map[f"{fn}|RA|{metric}_{tag}"] = r2["estimate"]
    for t in test_rows:
        t["estimate"] = safe(est_map.get(t["test"]))
    n_bh = int(sum(1 for t in test_rows if t["q_bh"] is not None and t["q_bh"] <= 0.05))
    n_holm = int(sum(1 for t in test_rows if t["p_holm"] is not None and t["p_holm"] <= 0.05))
    min_bh = min([t["q_bh"] for t in test_rows if t["q_bh"] is not None], default=None)
    mult = {"family_size": len(test_rows), "bh_q_le_05": n_bh, "holm_q_le_05": n_holm,
            "min_bh_q": safe(min_bh), "tests": test_rows}
    # helper to look up q for a test
    qmap = {t["test"]: t for t in test_rows}

    def beat_market(fn):
        fr = fold_results[fn]["mix_vs_market"]
        ok = True
        for metric in ["dBrier", "dLogLoss"]:
            for tag in ["gid", "date"]:
                r = fr[f"{metric}_{tag}"]
                ci = r["ci95"]
                if None in ci or not (ci[1] < 0):
                    ok = False
                t = qmap.get(f"{fn}|market|{metric}_{tag}")
                if t is None or t["q_bh"] is None or t["q_bh"] > 0.05 or t["p_holm"] is None or t["p_holm"] > 0.05:
                    ok = False
        return ok

    beat_f1 = beat_market("F1")
    beat_f2 = beat_market("F2")
    deployable = bool(beat_f1 and beat_f2)
    ms = f3_res.get("model_selected_roi", {})
    cd = ms.get("roi_ci_date") or [None, None]
    cg = ms.get("roi_ci_gid") or [None, None]
    f3_roi_ok = bool(ms.get("roi") is not None and ms.get("roi") > 0 and
                     cd[0] is not None and cg[0] is not None and cd[0] > 0 and cg[0] > 0)
    edge = bool(deployable and f3_roi_ok)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    out = {
        "study": STUDY,
        "title": "Coach Stint/Substitution Schedules & Blowout Garbage-Time Minutes Mixture Model (NBA)",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": SEED, "B": B, "verdict": verdict, "edge": edge, "deployable_fix": deployable,
        "gates": {"F1_beat_market": beat_f1, "F2_beat_market": beat_f2,
                  "f3_positive_roi_ci": f3_roi_ok},
        "data_audit": {
            "base_rows": int(len(base)), "base_seasons": {str(k): int(v) for k, v in base.season.value_counts().items()},
            "base_gids": int(base.gid.nunique()),
            "pf_rows": int(len(pf)), "tg_rows": int(len(tg)),
            "excluded_dates": list(BAD_MMDD),
            "coach_proxy": "franchise team (no coach id field exists locally)",
            "pbp": pbp,
            "f3": {"n_legs_liquid": f3_res.get("n_legs_liquid"), "n_legs_predictable": f3_res.get("n_legs_predictable"),
                   "n_model_selected": f3_res.get("n_model_selected"),
                   "box_files": 228, "box_date_range": "2026-11-19..2026-12-23"},
        },
        "folds": FOLDS,
        "fold_results": fold_results,
        "frozen_evaluator_and_blind": frozen_summary,
        "f3": f3_res,
        "multiplicity": mult,
        "limitations": [
            "No coach identity column exists in local schemas; franchise team (30) is used as a coach proxy with shrunk per-team pull thresholds and prior team OT/blowout/Q4 rates.",
            "PBP substitution events (summary_slim) cover 2025-26 (1237 games) only; F1/F2 structural parameters are estimated from box-score/team_games rotation summaries in their training seasons, PBP is used as a coverage/validation audit and for F3 priors, not to fit F2 test-season predictions.",
            "Historical market B1 is the consensus no-vig / rung implied probability in fs_nba_base (not executable Kalshi order-book ask); historical ROI is not part of the gate.",
            "Dec-2026 strict Kalshi panel is limited to settled single-stat legs whose game box score exists in data/raw/nba_box (dates 2026-12-17 and 2026-12-21); spread<=0.05 is ask-bid from stored real Kalshi legs; DNP and live legs are excluded.",
            "The larger fs_parlay_forward_legs NBA Dec-2026 panel stores ask==fair and has no bid/ask spread; it is reported as supplemental only.",
            "Missed/uncaptured PBP for 2023-24/2024-25 means baseline stint duration is proxied by starter_min/4.5 from team box summaries (validated against 2025-26 PBP median stint interval).",
        ],
    }
    out = json_clean(out)
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n")
    write_report(out)
    log(f"VERDICT={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable} F1={beat_f1} F2={beat_f2} F3roi={f3_roi_ok}")
    log(f"F1 dBrier={fold_results['F1']['mix_vs_market']['dBrier']:+.6f} dLL={fold_results['F1']['mix_vs_market']['dLogLoss']:+.6f}")
    log(f"F2 dBrier={fold_results['F2']['mix_vs_market']['dBrier']:+.6f} dLL={fold_results['F2']['mix_vs_market']['dLogLoss']:+.6f}")
    log(f"F3 liquid={f3_res.get('n_legs_liquid')} sel={f3_res.get('n_model_selected')} roi={ms.get('roi')} ci={cd}/{cg}")

    # verify evidence before appending master summary
    pv = subprocess.run([sys.executable, str(HERE / "verify_study_evidence.py"), str(OUT_JSON)],
                        cwd=HERE, capture_output=True, text=True)
    log("verify_study_evidence rc=", pv.returncode, pv.stdout.strip()[:300])
    if pv.returncode == 0:
        append_master(out)
    else:
        log("WARNING: verify failed; not appending MASTER_FINDINGS:", pv.stdout[:500], pv.stderr[:300])
    log("done")


if __name__ == "__main__":
    main()
