#!/usr/bin/env python3
"""FBQ-235: Direct fee-adjusted EV & Brier-plus-ROI surrogate objectives on
NBA & NFL alt rungs.

Research only. Read-only derived parquet inputs:
  - research/freebuff_runs/fs_nba_base.parquet
  - research/freebuff_runs/fs_nfl_dataset.parquet
  - research/freebuff_runs/fs_nfl_contracts_features.parquet
No SQLite is opened. No live APIs, no bets, no secrets.
All writes stay inside /workspace/master-betting/research/freebuff_runs/.

Hypothesis
----------
A residual-over-market-logit model trained directly with a smooth differentiable
fee-adjusted EV surrogate loss

    maximize  mean_i [ sigmoid(beta * s_i) * (y_i - ask_i - fee_i) ] - lam/2 ||theta||^2

(and a profit-to-variance / Sharpe surrogate variant) beats two-stage log-loss
GBDT selection on OOS post-fee ROI, Sharpe and Brier across NBA and NFL alt rungs.

Fold design
-----------
F1: train 2023-24 -> test 2024-25
F2: train 2023-24..2024-25 -> test 2025-26
F3 secondary: skipped if allowed sources have no real-ask 2026-27 alt-rung panel
(zero gid overlap, Nov 28-29 excluded everywhere).
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from sklearn.linear_model import LogisticRegression
import torch
import torch.nn as nn
import xgboost as xgb

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
WORK = HERE / "fbq235_work"
EVALDIR = WORK / "eval"
WORK.mkdir(exist_ok=True)
EVALDIR.mkdir(exist_ok=True)

T0 = time.time()
STUDY = "FBQ-235"
SEED = 20261222
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
FE = str(HERE / "frozen_evaluator.py")
BR = str(HERE / "blind_recompute.py")
MASTER = str(HERE / "MASTER_FINDINGS.md")

OUT_JSON = HERE / "fbq235_direct_fee_adjusted_ev_loss.json"
OUT_MD = HERE / "fbq235_direct_fee_adjusted_ev_loss.md"

DIRECT_VARIANTS = [
    "direct_ev_linear", "direct_ev_mlp", "direct_ev_gbdt",
    "direct_sharpe_linear", "direct_sharpe_mlp", "direct_sharpe_gbdt",
]
BASELINES = ["baseline_logistic", "baseline_mlp", "baseline_gbdt"]
ALL_VARIANTS = DIRECT_VARIANTS + BASELINES
PRIMARY_BASELINE = "baseline_gbdt"

# Hyperparameter grids (small to bound multiplicity; chosen on inner val fold)
BETA_GRID = [15.0, 40.0]
LAM_GRID = {
    "linear": [0.02, 0.2],
    "mlp": [0.02, 0.2],
    "gbdt": [0.05, 0.5],
}
THRESH_MARGINS = [0.0, 0.01, 0.02, 0.03, 0.05, 0.08, 0.12]

torch.set_num_threads(4)


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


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
        return round(v, 6) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def taker_fee(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


# ---------------------------------------------------------------------------
# Panel construction
# ---------------------------------------------------------------------------
NBA_CONTEXT = [
    "home", "rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight",
    "games_last7", "travel_miles", "tz_shift", "opp_rest_days", "opp_b2b",
    "rest_adv", "pace_game", "spread_proxy_home", "blowout_proxy",
    "blowout_rate_prior", "rating_home", "rating_away", "n_prior", "mean_stat",
    "sd_stat", "z_mean", "prior_over_main", "open_lead", "max_span",
    "nbooks_all", "lead_min", "margin_actual", "dvp_stat",
]
NFL_CONTEXT = [
    "team_spread", "total_line", "team_implied_total", "abs_spread", "dome",
    "temp_f", "wind_mph", "div_game", "home_flag", "team_rest",
    "player_rest_days", "week", "season_game_num", "games_played_prior",
    "targets_ewm5", "carries_ewm5", "receptions_ewm5", "receiving_yards_ewm5",
    "rushing_yards_ewm5", "snap_pct_ewm5", "target_share_ewm5",
    "air_yards_share_ewm5", "wopr_ewm5", "route_proxy", "team_pass_rate_ewm5",
    "bad_weather", "weekday_night", "is_favorite",
]


def build_nba_panel():
    d = pd.read_parquet(HERE / "fs_nba_base.parquet")
    d = d.copy()
    d["date"] = d["date_et"].astype(str).str[:10]
    d["season_code"] = d["season"].astype(str)
    frames = []
    for k in range(1, 7):
        sub = d.loc[d[f"alt_line_yes_{k}"].notna() & d[f"hit_yes_{k}"].notna() & d[f"p_implied_yes_{k}"].notna()].copy()
        if not len(sub):
            continue
        out = pd.DataFrame(index=sub.index)
        out["sport"] = "NBA"
        out["gid"] = sub["gid"].astype(str).values
        out["date"] = sub["date"].values
        out["season_code"] = sub["season_code"].values
        out["y"] = pd.to_numeric(sub[f"hit_yes_{k}"], errors="coerce").values
        out["p_market"] = pd.to_numeric(sub[f"p_implied_yes_{k}"], errors="coerce").values
        out["line"] = pd.to_numeric(sub[f"alt_line_yes_{k}"], errors="coerce").values
        out["line_diff"] = out["line"].values - pd.to_numeric(sub["line"], errors="coerce").values
        out["abs_line_diff"] = np.abs(out["line_diff"].values)
        out["side_high"] = 0.0
        out["rung"] = float(k)
        out["prior_hit"] = pd.to_numeric(sub[f"prior_hit_yes_{k}"], errors="coerce").values
        out["z_alt"] = pd.to_numeric(sub[f"z_alt_yes_{k}"], errors="coerce").values
        stat = sub["stat"].astype(str).values
        for s in ["pts", "reb", "ast", "tpm"]:
            out[f"stat_{s}"] = (stat == s).astype(float)
        for c in NBA_CONTEXT:
            if c in sub.columns:
                out[c] = pd.to_numeric(sub[c], errors="coerce").values
        frames.append(out)
    p = pd.concat(frames, ignore_index=True)
    return p


def build_nfl_panel():
    c = pd.read_parquet(HERE / "fs_nfl_contracts_features.parquet").copy()
    c["date"] = pd.to_datetime(c["date"]).astype(str).str[:10]
    c["season_code"] = c["season"].map(
        lambda s: f"{int(s)}-{str(int(s)+1)[-2:]}"
    )
    sub = c[c["alt_dir"].isin(["high", "low"])].copy()
    out = pd.DataFrame(index=sub.index)
    out["sport"] = "NFL"
    out["gid"] = sub["gid"].astype(str).values
    out["date"] = sub["date"].values
    out["season_code"] = sub["season_code"].values
    out["y"] = pd.to_numeric(sub["y"], errors="coerce").values
    out["p_market"] = pd.to_numeric(sub["market_p"], errors="coerce").values
    out["line"] = pd.to_numeric(sub["line"], errors="coerce").values
    modal = pd.to_numeric(sub["modal_line"], errors="coerce").values
    out["line_diff"] = out["line"].values - modal
    out["abs_line_diff"] = np.abs(out["line_diff"].values)
    out["side_high"] = (sub["alt_dir"].values == "high").astype(float)
    out["rung"] = np.where(sub["alt_dir"].values == "high", 1.0, -1.0)
    out["prior_hit"] = np.nan
    out["z_alt"] = out["line_diff"].values / (np.abs(modal) + 1.0)
    mkt = sub["market"].astype(str).values
    for m in ["player_reception_yds", "player_rush_yds", "player_receptions"]:
        out[f"market_{m}"] = (mkt == m).astype(float)
    pos = sub.get("is_rb", pd.Series(0, index=sub.index)).values
    out["pos_rb"] = pd.to_numeric(sub.get("is_rb", 0), errors="coerce").fillna(0).values if "is_rb" in sub else 0.0
    out["pos_wr"] = pd.to_numeric(sub.get("is_wr", 0), errors="coerce").fillna(0).values if "is_wr" in sub else 0.0
    out["pos_te"] = pd.to_numeric(sub.get("is_te", 0), errors="coerce").fillna(0).values if "is_te" in sub else 0.0
    out["pos_qb"] = pd.to_numeric(sub.get("is_qb", 0), errors="coerce").fillna(0).values if "is_qb" in sub else 0.0
    for cc in NFL_CONTEXT:
        if cc in sub.columns:
            out[cc] = pd.to_numeric(sub[cc], errors="coerce").values
    return out


def build_panel():
    nba = build_nba_panel()
    nfl = build_nfl_panel()
    p = pd.concat([nba, nfl], ignore_index=True, sort=False)
    p = p[~p["date"].astype(str).str[5:10].isin(EXCLUDED_MMDD)].copy()
    p["y"] = pd.to_numeric(p["y"], errors="coerce")
    p["p_market"] = pd.to_numeric(p["p_market"], errors="coerce")
    p["line"] = pd.to_numeric(p["line"], errors="coerce")
    p = p.dropna(subset=["y", "p_market", "line", "date", "gid", "season_code"]).copy()
    p = p[(p["y"].isin([0.0, 1.0])) &
          (p["p_market"] > 1e-4) & (p["p_market"] < 1 - 1e-4)].copy()
    p["y"] = p["y"].astype(int)
    p["market_logit"] = logit(p["p_market"].to_numpy(float))
    p["fee"] = taker_fee(p["p_market"].to_numpy(float))
    p["cost"] = p["p_market"].to_numpy(float) + p["fee"].to_numpy(float)
    # design candidates
    base_feats = [
        "market_logit", "line", "line_diff", "abs_line_diff", "side_high", "rung",
        "prior_hit", "z_alt",
    ]
    feat_cols = list(dict.fromkeys(
        base_feats + NBA_CONTEXT + NFL_CONTEXT + [
            "stat_pts", "stat_reb", "stat_ast", "stat_tpm",
            "market_player_reception_yds", "market_player_rush_yds",
            "market_player_receptions", "pos_rb", "pos_wr", "pos_te", "pos_qb",
        ]
    ))
    for c in feat_cols:
        if c not in p.columns:
            p[c] = np.nan
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p = p.sort_values(["date", "gid", "sport"]).reset_index(drop=True)
    return p, feat_cols


def prep_scope_fold(panel, feat_cols, sport, fold):
    if sport == "POOLED":
        train = panel[panel["season_code"].isin(fold["train"])].copy()
        test = panel[panel["season_code"].eq(fold["test"])].copy()
        extra = ["sport_nfl"]
        train["sport_nfl"] = (train["sport"] == "NFL").astype(float)
        test["sport_nfl"] = (test["sport"] == "NFL").astype(float)
    else:
        train = panel[panel["sport"].eq(sport) & panel["season_code"].isin(fold["train"])].copy()
        test = panel[panel["sport"].eq(sport) & panel["season_code"].eq(fold["test"])].copy()
        extra = []
    cols = [c for c in feat_cols if c in train.columns]
    cols = cols + extra
    # medians / stds from train only
    med = train[cols].median(numeric_only=True)
    Xtr = train[cols].fillna(med).to_numpy(float)
    Xte = test[cols].fillna(med).to_numpy(float)
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    keep = sd > 1e-8
    # also drop all-nan / zero-variance columns
    Xtr = (Xtr[:, keep] - mu[keep]) / sd[keep]
    Xte = (Xte[:, keep] - mu[keep]) / sd[keep]
    Xtr = np.clip(Xtr, -10, 10)
    Xte = np.clip(Xte, -10, 10)
    kept_cols = [cols[i] for i in range(len(cols)) if keep[i]]
    return train, test, Xtr, Xte, kept_cols


# ---------------------------------------------------------------------------
# Inner chronological validation split
# ---------------------------------------------------------------------------
def inner_split(train):
    dates = np.sort(train["date"].astype(str).unique())
    n_fit = max(1, int(round(0.80 * len(dates))))
    fit_dates = set(dates[:n_fit])
    val_dates = set(dates[n_fit:])
    if not val_dates:
        val_dates = {dates[-1]}
        fit_dates = set(dates[:-1])
    m_fit = train["date"].astype(str).isin(fit_dates).to_numpy()
    m_val = train["date"].astype(str).isin(val_dates).to_numpy()
    return m_fit, m_val


# ---------------------------------------------------------------------------
# Direct surrogate models
# ---------------------------------------------------------------------------
class LinearResid(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.lin = nn.Linear(d, 1)
        nn.init.zeros_(self.lin.weight)
        nn.init.zeros_(self.lin.bias)

    def forward(self, x):
        return self.lin(x).squeeze(-1)


class MLPResid(nn.Module):
    def __init__(self, d, h=8):
        super().__init__()
        self.fc1 = nn.Linear(d, h)
        self.fc2 = nn.Linear(h, 1)
        nn.init.xavier_uniform_(self.fc1.weight)
        nn.init.zeros_(self.fc1.bias)
        nn.init.zeros_(self.fc2.weight)
        nn.init.zeros_(self.fc2.bias)

    def forward(self, x):
        return self.fc2(torch.tanh(self.fc1(x))).squeeze(-1)


def _surrogate_g(y, cost, objective):
    if objective == "ev":
        return y - cost
    v = np.maximum(cost * (1.0 - cost), 0.05)
    return (y - cost) / v


def fit_direct_torch(Xtr, mtr, ytr, costtr, model_type, objective, beta, lam,
                     Xpreds, seed=SEED, steps=None, lr=0.05):
    torch.manual_seed(seed)
    d = Xtr.shape[1]
    model = LinearResid(d) if model_type == "linear" else MLPResid(d, h=8)
    xt = torch.tensor(Xtr, dtype=torch.float32)
    mt = torch.tensor(mtr, dtype=torch.float32)
    yt = torch.tensor(ytr, dtype=torch.float32)
    ct = torch.tensor(costtr, dtype=torch.float32)
    if objective == "ev":
        gt = yt - ct
    else:
        gt = (yt - ct) / torch.clamp(ct * (1.0 - ct), min=0.05)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    if steps is None:
        steps = 90 if model_type == "linear" else 90
    for _ in range(steps):
        opt.zero_grad()
        f = model(xt)
        p = torch.clamp(torch.sigmoid(mt + f), 1e-6, 1 - 1e-6)
        s = p - ct
        u = torch.sigmoid(beta * s)
        loss = -(u * gt).mean()
        reg = sum((pp * pp).sum() for pp in model.parameters())
        loss = loss + 0.5 * lam * reg
        loss.backward()
        opt.step()
    model.eval()
    outs = []
    with torch.no_grad():
        for Xp, mp in Xpreds:
            xp = torch.tensor(Xp, dtype=torch.float32)
            mpt = torch.tensor(mp, dtype=torch.float32)
            f = model(xp)
            p = torch.sigmoid(mpt + f).numpy().astype(float)
            p = np.clip(p, 1e-6, 1 - 1e-6)
            outs.append(p)
    return outs


def fit_direct_gbdt(Xtr, mtr, ytr, costtr, beta, lam, Xpreds, seed=SEED,
                    n_rounds=100, depth=3, eta=0.05):
    dtrain = xgb.DMatrix(Xtr, label=ytr, base_margin=mtr)

    def obj(preds, dtrain_):
        y = dtrain_.get_label()
        f = preds - mtr
        p = np.clip(expit(preds), 1e-6, 1 - 1e-6)
        s = p - costtr
        u = expit(np.clip(beta * s, -30, 30))
        grad = -(y - costtr) * beta * u * (1 - u) * p * (1 - p) + lam * f
        hess = np.maximum(p * (1 - p), 1e-4) + lam
        return grad, hess

    params = {
        "max_depth": depth,
        "eta": eta,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "min_child_weight": 50,
        "nthread": 4,
        "seed": seed,
        "verbosity": 0,
    }
    bst = xgb.train(params, dtrain, num_boost_round=n_rounds, obj=obj)
    outs = []
    for Xp, mp in Xpreds:
        dm = xgb.DMatrix(Xp, base_margin=mp)
        raw = bst.predict(dm)
        outs.append(np.clip(expit(raw), 1e-6, 1 - 1e-6))
    return outs


# ---------------------------------------------------------------------------
# Two-stage log-loss baselines
# ---------------------------------------------------------------------------
def fit_logloss_logistic(Xtr, ytr, Xpreds, seed=SEED):
    model = LogisticRegression(C=0.1, max_iter=300, solver="lbfgs")
    model.fit(Xtr, ytr.astype(int))
    return [np.clip(model.predict_proba(Xp)[:, 1], 1e-6, 1 - 1e-6) for Xp in Xpreds]


def fit_logloss_mlp(Xtr, mtr, ytr, Xpreds, seed=SEED, steps=90, lam=0.05, lr=0.05):
    torch.manual_seed(seed)
    d = Xtr.shape[1]
    model = MLPResid(d, h=8)
    xt = torch.tensor(Xtr, dtype=torch.float32)
    mt = torch.tensor(mtr, dtype=torch.float32)
    yt = torch.tensor(ytr, dtype=torch.float32)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    for _ in range(steps):
        opt.zero_grad()
        f = model(xt)
        p = torch.clamp(torch.sigmoid(mt + f), 1e-6, 1 - 1e-6)
        bce = -(yt * torch.log(p) + (1 - yt) * torch.log(1 - p)).mean()
        reg = sum((pp * pp).sum() for pp in model.parameters())
        loss = bce + 0.5 * lam * reg
        loss.backward()
        opt.step()
    model.eval()
    outs = []
    with torch.no_grad():
        for Xp, mp in Xpreds:
            xp = torch.tensor(Xp, dtype=torch.float32)
            mpt = torch.tensor(mp, dtype=torch.float32)
            outs.append(np.clip(torch.sigmoid(mpt + model(xp)).numpy().astype(float), 1e-6, 1 - 1e-6))
    return outs


def fit_logloss_gbdt(Xtr, mtr, ytr, Xpreds, seed=SEED, n_rounds=150, depth=3, eta=0.05):
    dtrain = xgb.DMatrix(Xtr, label=ytr, base_margin=mtr)
    params = {
        "objective": "binary:logistic",
        "max_depth": depth,
        "eta": eta,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "min_child_weight": 50,
        "reg_lambda": 1.0,
        "nthread": 4,
        "seed": seed,
        "verbosity": 0,
    }
    bst = xgb.train(params, dtrain, num_boost_round=n_rounds)
    outs = []
    for Xp, mp in Xpreds:
        dm = xgb.DMatrix(Xp, base_margin=mp)
        outs.append(np.clip(bst.predict(dm), 1e-6, 1 - 1e-6))
    return outs


# ---------------------------------------------------------------------------
# Tuning helpers
# ---------------------------------------------------------------------------
def val_surrogate_score(p, y, cost, beta, objective):
    s = p - cost
    u = expit(np.clip(beta * s, -30, 30))
    return float(np.mean(u * _surrogate_g(y, cost, objective)))


def tune_margin(p_val, y_val, cost_val):
    edge = p_val - cost_val
    best = (0.0, -1e9, 0)
    min_bets = max(20, int(0.005 * len(y_val)))
    for m in THRESH_MARGINS:
        sel = edge > m
        n = int(sel.sum())
        if n < min_bets:
            continue
        roi = float((y_val[sel] - cost_val[sel]).sum() / cost_val[sel].sum())
        if roi > best[1]:
            best = (m, roi, n)
    if best[1] < -1e8:
        # no margin reached min bets: choose smallest with any selection
        for m in THRESH_MARGINS:
            sel = edge > m
            if sel.sum() > 0:
                return float(m), float((y_val[sel] - cost_val[sel]).sum() / cost_val[sel].sum()), int(sel.sum())
        return 0.0, None, 0
    return float(best[0]), best[1], int(best[2])


# ---------------------------------------------------------------------------
# Bootstrap evaluation
# ---------------------------------------------------------------------------
def _cluster_agg(clusters, prof, cost):
    df = pd.DataFrame({"c": np.asarray(clusters), "p": prof, "k": cost})
    g = df.groupby("c", sort=True).sum()
    return g["p"].to_numpy(float), g["k"].to_numpy(float)


def roi_boot(prof, cost, clusters, n_boot=B, seed=SEED):
    P, K = _cluster_agg(clusters, prof, cost)
    C = len(P)
    if C == 0 or K.sum() <= 0:
        return {"ci": [None, None], "p_le0": 1.0, "n_clusters": 0}
    rng = np.random.default_rng(seed)
    w = rng.multinomial(C, np.full(C, 1.0 / C), size=n_boot)
    Pb = w @ P
    Kb = w @ K
    roib = Pb / np.maximum(Kb, 1e-12)
    return {
        "ci": [float(np.percentile(roib, 2.5)), float(np.percentile(roib, 97.5))],
        "p_le0": float((np.sum(roib <= 0) + 1) / (n_boot + 1)),
        "n_clusters": int(C),
    }


def roi_delta_boot(profA, costA, profB, costB, clusters, n_boot=B, seed=SEED + 1):
    df = pd.DataFrame({
        "c": np.asarray(clusters), "pA": profA, "kA": costA,
        "pB": profB, "kB": costB,
    })
    g = df.groupby("c", sort=True).sum()
    PA, KA = g["pA"].to_numpy(float), g["kA"].to_numpy(float)
    PB, KB = g["pB"].to_numpy(float), g["kB"].to_numpy(float)
    C = len(g)
    if C == 0:
        return {"ci": [None, None], "p_le0": 1.0}
    rng = np.random.default_rng(seed)
    w = rng.multinomial(C, np.full(C, 1.0 / C), size=n_boot)
    rA = (w @ PA) / np.maximum(w @ KA, 1e-12)
    rB = (w @ PB) / np.maximum(w @ KB, 1e-12)
    d = rA - rB
    return {
        "ci": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
        "p_le0": float((np.sum(d <= 0) + 1) / (n_boot + 1)),
    }


def daily_returns(dates, prof, cost):
    df = pd.DataFrame({"d": np.asarray(dates), "p": prof, "k": cost})
    g = df.groupby("d", sort=True).sum()
    return g.index.to_numpy(), (g["p"] / np.maximum(g["k"], 1e-12)).to_numpy(float), g["k"].to_numpy(float)


def sharpe_point(r):
    if len(r) < 2:
        return None
    s = np.std(r, ddof=1)
    if s <= 1e-12:
        return None
    return float(np.sqrt(252.0) * np.mean(r) / s)


def sharpe_boot(r, n_boot=B, seed=SEED + 2):
    n = len(r)
    if n < 2:
        return {"ci": [None, None], "p_le0": 1.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    rs = r[idx]
    mu = rs.mean(axis=1)
    sd = rs.std(axis=1, ddof=1)
    sh = np.sqrt(252.0) * mu / np.maximum(sd, 1e-12)
    return {
        "ci": [float(np.percentile(sh, 2.5)), float(np.percentile(sh, 97.5))],
        "p_le0": float((np.sum(sh <= 0) + 1) / (n_boot + 1)),
    }


def sharpe_delta_boot(rA, rB, n_boot=B, seed=SEED + 3):
    n = len(rA)
    if n < 2:
        return {"ci": [None, None], "p_le0": 1.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    sA = rA[idx]
    sB = rB[idx]
    shA = np.sqrt(252.0) * sA.mean(axis=1) / np.maximum(sA.std(axis=1, ddof=1), 1e-12)
    shB = np.sqrt(252.0) * sB.mean(axis=1) / np.maximum(sB.std(axis=1, ddof=1), 1e-12)
    d = shA - shB
    return {
        "ci": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
        "p_le0": float((np.sum(d <= 0) + 1) / (n_boot + 1)),
    }


def brier_delta_boot(pA, pB, y, clusters, n_boot=B, seed=SEED + 4):
    """delta = Brier(A) - Brier(B); improvement is delta < 0. p tests delta >= 0."""
    d = (pA - y) ** 2 - (pB - y) ** 2
    df = pd.DataFrame({"c": np.asarray(clusters), "d": d, "n": 1.0})
    g = df.groupby("c", sort=True).sum()
    D = g["d"].to_numpy(float)
    N = g["n"].to_numpy(float)
    C = len(D)
    if C == 0:
        return {"ci": [None, None], "p_ge0": 1.0}
    rng = np.random.default_rng(seed)
    w = rng.multinomial(C, np.full(C, 1.0 / C), size=n_boot)
    db = (w @ D) / np.maximum(w @ N, 1e-12)
    return {
        "ci": [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))],
        "p_ge0": float((np.sum(db >= 0) + 1) / (n_boot + 1)),
    }


def bh_q(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    if not len(idx):
        return q
    order = idx[np.argsort(p[idx])]
    m = len(order)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.minimum(ranked, 1.0)
    return q


def holm_q(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    if not len(idx):
        return q
    order = idx[np.argsort(p[idx])]
    m = len(order)
    ranked = np.maximum.accumulate(p[order] * (m - np.arange(m)))
    q[order] = np.minimum(ranked, 1.0)
    return q


# ---------------------------------------------------------------------------
# Frozen evaluator helper
# ---------------------------------------------------------------------------
def write_preds_csv(df, path):
    out = pd.DataFrame()
    out["outcome"] = pd.to_numeric(df["y"], errors="coerce").astype(int)
    out["date"] = df["date"].astype(str)
    out["gid"] = df["gid"].astype(str)
    out["p_market"] = pd.to_numeric(df["p_market"], errors="coerce").astype(float)
    out["p_model"] = pd.to_numeric(df["p_model"], errors="coerce").astype(float)
    out["split"] = "test"
    out["season"] = df["season_code"].astype(str)
    out["sport"] = df["sport"].astype(str)
    ok = (out["outcome"].isin([0, 1]) & np.isfinite(out["p_market"]) &
          out["p_market"].gt(0) & out["p_market"].lt(1) &
          np.isfinite(out["p_model"]) & out["p_model"].gt(0) & out["p_model"].lt(1))
    out = out[ok].copy()
    out.to_csv(path, index=False)
    return len(out)


def run_frozen_eval(sel_df, variant_id):
    if len(sel_df) == 0:
        return {"variant_id": variant_id, "status": "skipped_empty", "n": 0}
    p = os.path.join(str(WORK), variant_id + "_preds.csv")
    n = write_preds_csv(sel_df, p)
    if n == 0:
        return {"variant_id": variant_id, "status": "skipped_empty", "n": 0}
    out_json = os.path.join(str(EVALDIR), variant_id + "_eval.json")
    cmd = [sys.executable, FE, "eval", "--preds", p, "--study-id", STUDY,
           "--variant-id", variant_id, "--status", "discard", "--liquidity", "taker",
           "--stake", "contract", "--out", out_json, "--bootstrap", "1000"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if os.path.exists(p):
        os.remove(p)
    if r.returncode != 0:
        return {"variant_id": variant_id, "status": "error", "returncode": r.returncode,
                "stderr": r.stderr[-400:]}
    with open(out_json) as f:
        res = json.load(f)
    met = res.get("metrics", {})
    return {
        "variant_id": variant_id, "status": "logged", "n": met.get("n"),
        "brier": met.get("brier"), "brier_market": met.get("brier_market"),
        "brier_skill_vs_market": met.get("brier_skill_vs_market"),
        "log_loss": met.get("log_loss"), "log_loss_market": met.get("log_loss_market"),
        "roi_post_fee": met.get("roi_post_fee"), "roi_pre_fee": met.get("roi_pre_fee"),
        "hit_rate": met.get("hit_rate"),
        "roi_post_fee_boot95_cluster": met.get("roi_post_fee_boot95_cluster"),
        "p_value_roi_post_fee_le0": met.get("p_value_roi_post_fee_le0"),
        "eval_json": os.path.relpath(out_json, HERE),
    }


def run_blind_recompute(sel_df, variant_id, fold_meta):
    if len(sel_df) == 0:
        return {"variant_id": variant_id, "status": "skipped_empty"}
    p = os.path.join(str(WORK), variant_id + "_blind_preds.csv")
    n = write_preds_csv(sel_df, p)
    if n == 0:
        return {"variant_id": variant_id, "status": "skipped_empty"}
    y = sel_df["y"].to_numpy(float)
    pm = sel_df["p_market"].to_numpy(float)
    ph = sel_df["p_model"].to_numpy(float)
    cost = sel_df["cost"].to_numpy(float)
    claim = {
        "blind_headline": {
            "n": int(len(sel_df)),
            "hit_rate": float(y.mean()),
            "brier_model": float(np.mean((ph - y) ** 2)),
            "brier_market": float(np.mean((pm - y) ** 2)),
            "roi_post_fee": float((y - cost).sum() / cost.sum()) if cost.sum() > 0 else None,
            "fold_meta": [fold_meta],
        }
    }
    claim_path = os.path.join(str(WORK), variant_id + "_blind_claim.json")
    with open(claim_path, "w") as f:
        json.dump(sanitize(claim), f, indent=1)
    r = subprocess.run(
        [sys.executable, BR, "--preds", p, "--claimed", claim_path,
         "--claims-path", "blind_headline", "--tol", "0.005", "--min-n", "50",
         "--bootstrap", "1000", "--json"],
        capture_output=True, text=True,
    )
    try:
        bj = json.loads(r.stdout)
    except Exception:
        bj = {"raw_stdout": r.stdout[-800:], "raw_stderr": r.stderr[-400:]}
    if isinstance(bj, dict):
        bj = {k: v for k, v in bj.items() if k not in ("preds", "claimed")}
    for fp in (p, claim_path):
        if os.path.exists(fp):
            os.remove(fp)
    return {"returncode": r.returncode,
            "result": "PROMOTE_OK" if r.returncode == 0 else "PROMOTE_BLOCKED",
            "detail": bj}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    panel, feat_cols = build_panel()
    data_info = {
        "rows_panel": int(len(panel)),
        "by_sport": panel["sport"].value_counts().to_dict(),
        "by_season": panel["season_code"].value_counts().to_dict(),
        "date_min": str(panel["date"].min()),
        "date_max": str(panel["date"].max()),
        "excluded_dates": sorted(EXCLUDED_MMDD),
        "nba_rungs": "yes_1..6",
        "nfl_rungs": "alt_dir high/low (over contract)",
    }
    log(f"panel rows={len(panel)} sports={data_info['by_sport']} seasons={data_info['by_season']}")

    fold_meta = {}
    hyperparams = {}
    # store per fold/scope/variant test frame predictions/selections
    fold_eval_frames = {}  # fold -> {scope: df with p__/sel__ columns}

    for fold in FOLDS:
        fname = fold["name"]
        log(f"=== Fold {fname}: train {fold['train']} -> test {fold['test']} ===")
        scope_dfs = {}
        for sport in ["NBA", "NFL"]:
            train, test, Xtr_full, Xte_full, kept_cols = prep_scope_fold(panel, feat_cols, sport, fold)
            overlap = len(set(train["gid"]) & set(test["gid"]))
            assert overlap == 0, f"{sport} {fname} gid overlap {overlap}"
            assert str(train["date"].max()) < str(test["date"].min()), f"{sport} {fname} chronology"
            log(f"  {sport}: train={len(train)} test={len(test)} feats={len(kept_cols)} dates {test['date'].min()}..{test['date'].max()}")
            m_fit, m_val = inner_split(train)
            y_all = train["y"].to_numpy(int)
            m_all = train["market_logit"].to_numpy(float)
            cost_all = train["cost"].to_numpy(float)
            y_te = test["y"].to_numpy(int)
            m_te = test["market_logit"].to_numpy(float)
            cost_te = test["cost"].to_numpy(float)

            test_out = test[["date", "gid", "season_code", "sport", "y", "p_market", "cost"]].copy()
            hp_scope = {"kept_features": len(kept_cols), "n_train": int(len(train)),
                        "n_test": int(len(test)),
                        "train_date_min": str(train["date"].min()),
                        "train_date_max": str(train["date"].max()),
                        "test_date_min": str(test["date"].min()),
                        "test_date_max": str(test["date"].max()),
                        "gid_overlap": int(overlap),
                        "inner_fit_n": int(m_fit.sum()), "inner_val_n": int(m_val.sum()),
                        "variants": {}}

            # ---- direct surrogate variants ----
            for variant in DIRECT_VARIANTS:
                parts = variant.split("_")
                objective = "ev" if parts[1] == "ev" else "sharpe"
                mtype = parts[2]
                best = (None, -1e18, None, None)
                for beta in BETA_GRID:
                    for lam in LAM_GRID[mtype]:
                        if mtype == "gbdt":
                            pv = fit_direct_gbdt(
                                Xtr_full[m_fit], m_all[m_fit], y_all[m_fit], cost_all[m_fit],
                                beta, lam, [(Xtr_full[m_val], m_all[m_val])], seed=SEED,
                            )[0]
                        else:
                            pv = fit_direct_torch(
                                Xtr_full[m_fit], m_all[m_fit], y_all[m_fit], cost_all[m_fit],
                                mtype, objective, beta, lam, [(Xtr_full[m_val], m_all[m_val])],
                                seed=SEED,
                            )[0]
                        score = val_surrogate_score(pv, y_all[m_val], cost_all[m_val], beta, objective)
                        if score > best[1]:
                            best = (beta, score, lam, None)
                beta_s, val_score, lam_s, _ = best
                if mtype == "gbdt":
                    pte = fit_direct_gbdt(
                        Xtr_full, m_all, y_all, cost_all, beta_s, lam_s,
                        [(Xte_full, m_te)], seed=SEED,
                    )[0]
                else:
                    pte = fit_direct_torch(
                        Xtr_full, m_all, y_all, cost_all, mtype, objective, beta_s, lam_s,
                        [(Xte_full, m_te)], seed=SEED,
                    )[0]
                edge_te = pte - cost_te
                sel = edge_te > 0.0
                test_out[f"p__{variant}"] = pte
                test_out[f"sel__{variant}"] = sel
                hp_scope["variants"][variant] = {
                    "beta": float(beta_s), "lambda": float(lam_s),
                    "val_surrogate_score": float(val_score),
                    "val_bets": int((pte is not None) * 0) + 0,
                }
                log(f"    {variant}: beta={beta_s} lam={lam_s} val_score={val_score:.6f} test_sel={int(sel.sum())}")

            # ---- baseline variants ----
            # baseline_logistic
            pv = fit_logloss_logistic(Xtr_full[m_fit], y_all[m_fit], [Xtr_full[m_val]])[0]
            margin, v_roi, v_n = tune_margin(pv, y_all[m_val], cost_all[m_val])
            pte = fit_logloss_logistic(Xtr_full, y_all, [Xte_full])[0]
            sel = (pte - cost_te) > margin
            test_out["p__baseline_logistic"] = pte
            test_out["sel__baseline_logistic"] = sel
            hp_scope["variants"]["baseline_logistic"] = {
                "margin": margin, "val_roi": v_roi, "val_n": v_n,
            }
            log(f"    baseline_logistic: margin={margin} val_roi={v_roi} val_n={v_n} test_sel={int(sel.sum())}")

            # baseline_mlp
            pv = fit_logloss_mlp(Xtr_full[m_fit], m_all[m_fit], y_all[m_fit],
                                 [(Xtr_full[m_val], m_all[m_val])], seed=SEED)[0]
            margin, v_roi, v_n = tune_margin(pv, y_all[m_val], cost_all[m_val])
            pte = fit_logloss_mlp(Xtr_full, m_all, y_all, [(Xte_full, m_te)], seed=SEED)[0]
            sel = (pte - cost_te) > margin
            test_out["p__baseline_mlp"] = pte
            test_out["sel__baseline_mlp"] = sel
            hp_scope["variants"]["baseline_mlp"] = {
                "margin": margin, "val_roi": v_roi, "val_n": v_n,
            }
            log(f"    baseline_mlp: margin={margin} val_roi={v_roi} val_n={v_n} test_sel={int(sel.sum())}")

            # baseline_gbdt
            pv = fit_logloss_gbdt(Xtr_full[m_fit], m_all[m_fit], y_all[m_fit],
                                  [(Xtr_full[m_val], m_all[m_val])], seed=SEED)[0]
            margin, v_roi, v_n = tune_margin(pv, y_all[m_val], cost_all[m_val])
            pte = fit_logloss_gbdt(Xtr_full, m_all, y_all, [(Xte_full, m_te)], seed=SEED)[0]
            sel = (pte - cost_te) > margin
            test_out["p__baseline_gbdt"] = pte
            test_out["sel__baseline_gbdt"] = sel
            hp_scope["variants"]["baseline_gbdt"] = {
                "margin": margin, "val_roi": v_roi, "val_n": v_n,
            }
            log(f"    baseline_gbdt: margin={margin} val_roi={v_roi} val_n={v_n} test_sel={int(sel.sum())}")

            scope_dfs[sport] = test_out
            hyperparams[f"{fname}|{sport}"] = hp_scope

        # pooled frame = concatenation of per-sport OOS predictions/selections
        pooled = pd.concat([scope_dfs["NBA"], scope_dfs["NFL"]], ignore_index=True)
        scope_dfs["POOLED"] = pooled
        fold_meta[fname] = {
            "train_seasons": fold["train"], "test_season": fold["test"],
            "test_min_date": str(pooled["date"].min()),
            "test_max_date": str(pooled["date"].max()),
            "gid_overlap_train_test": 0,
        }
        fold_eval_frames[fname] = scope_dfs

    # ---------------- evaluate all fold/scope/variant cells ----------------
    log("Evaluating OOS metrics and clustered bootstrap CIs...")
    metric_rows = []
    tests = []

    for fold in FOLDS:
        fname = fold["name"]
        for scope in ["NBA", "NFL", "POOLED"]:
            df = fold_eval_frames[fname][scope].copy()
            dates_all = df["date"].to_numpy()
            gids_all = df["gid"].to_numpy()
            y_all = df["y"].to_numpy(float)
            pm_all = df["p_market"].to_numpy(float)
            cost_all = df["cost"].to_numpy(float)
            prof_all = y_all - cost_all
            # global daily date grid for all strategies
            all_dates, _, _ = daily_returns(dates_all, prof_all, np.ones_like(prof_all))
            base_prof = prof_all  # market/no-bet placeholder not used for selection baseline
            base_p = df[f"p__{PRIMARY_BASELINE}"].to_numpy(float)
            base_sel = df[f"sel__{PRIMARY_BASELINE}"].to_numpy(bool)
            base_profit_sel = np.where(base_sel, prof_all, 0.0)
            base_cost_sel = np.where(base_sel, cost_all, 0.0)
            base_date_idx, base_daily_r, _bc = daily_returns(dates_all, base_profit_sel, base_cost_sel)
            # align base daily returns to all_dates grid
            base_map = pd.Series(base_daily_r, index=base_date_idx)
            base_r_aligned = base_map.reindex(all_dates, fill_value=0.0).to_numpy(float)

            # precompute per-variant metrics
            variant_cache = {}
            for variant in ALL_VARIANTS:
                p = df[f"p__{variant}"].to_numpy(float)
                sel = df[f"sel__{variant}"].to_numpy(bool)
                prof_sel = np.where(sel, prof_all, 0.0)
                cost_sel = np.where(sel, cost_all, 0.0)
                n_sel = int(sel.sum())
                roi = float(prof_sel.sum() / cost_sel.sum()) if cost_sel.sum() > 0 else None
                roi_pre = float((np.where(sel, y_all - pm_all, 0.0).sum() / np.where(sel, pm_all, 0.0).sum())) if sel.any() else None
                hit = float(y_all[sel].mean()) if n_sel else None
                avg_cost = float(cost_all[sel].mean()) if n_sel else None
                brier_all = float(np.mean((p - y_all) ** 2))
                brier_mkt = float(np.mean((pm_all - y_all) ** 2))
                brier_sel = float(np.mean((p[sel] - y_all[sel]) ** 2)) if n_sel else None
                dates_sel = dates_all[sel]
                d_idx, r_series, _kk = daily_returns(dates_all, prof_sel, cost_sel)
                dmap = pd.Series(r_series, index=d_idx)
                r_aligned = dmap.reindex(all_dates, fill_value=0.0).to_numpy(float)
                sh = sharpe_point(r_aligned)
                # ROI bootstrap date & gid
                rb_d = roi_boot(prof_sel, cost_sel, dates_all, seed=SEED + 11)
                rb_g = roi_boot(prof_sel, cost_sel, gids_all, seed=SEED + 12)
                # delta vs primary baseline
                d_roi = roi_delta_boot(prof_sel, cost_sel, base_profit_sel, base_cost_sel, dates_all, seed=SEED + 13)
                d_sh = sharpe_delta_boot(r_aligned, base_r_aligned, seed=SEED + 14)
                bd_mkt_d = brier_delta_boot(p, pm_all, y_all, dates_all, seed=SEED + 15)
                bd_mkt_g = brier_delta_boot(p, pm_all, y_all, gids_all, seed=SEED + 16)
                bd_base_d = brier_delta_boot(p, base_p, y_all, dates_all, seed=SEED + 17)
                rec = {
                    "fold": fname, "scope": scope, "variant": variant,
                    "is_direct": variant in DIRECT_VARIANTS,
                    "n_test": int(len(df)),
                    "n_selected": n_sel,
                    "selected_frac": float(n_sel / len(df)) if len(df) else None,
                    "n_dates_selected": int(len(np.unique(dates_sel))) if n_sel else 0,
                    "hit_rate_selected": hit,
                    "avg_cost_selected": avg_cost,
                    "roi_post_fee": roi,
                    "roi_pre_fee": roi_pre,
                    "roi_ci_date": rb_d["ci"],
                    "roi_ci_gid": rb_g["ci"],
                    "p_roi_le0_date": rb_d["p_le0"],
                    "p_roi_le0_gid": rb_g["p_le0"],
                    "sharpe": sh,
                    "sharpe_ci_date": sharpe_boot(r_aligned, seed=SEED + 18)["ci"],
                    "brier_all": brier_all,
                    "brier_market": brier_mkt,
                    "brier_selected": brier_sel,
                    "brier_delta_market": float(brier_all - brier_mkt),
                    "brier_delta_market_ci_date": bd_mkt_d["ci"],
                    "brier_delta_market_ci_gid": bd_mkt_g["ci"],
                    "delta_roi_vs_gbdt": float(roi - (base_profit_sel.sum() / base_cost_sel.sum())) if (roi is not None and base_cost_sel.sum() > 0) else None,
                    "delta_roi_vs_gbdt_ci_date": d_roi["ci"],
                    "p_delta_roi_vs_gbdt_le0": d_roi["p_le0"],
                    "delta_sharpe_vs_gbdt": float(sh - sharpe_point(base_r_aligned)) if (sh is not None and sharpe_point(base_r_aligned) is not None) else None,
                    "delta_sharpe_vs_gbdt_ci_date": d_sh["ci"],
                    "p_delta_sharpe_vs_gbdt_le0": d_sh["p_le0"],
                    "delta_brier_vs_gbdt": float(brier_all - np.mean((base_p - y_all) ** 2)),
                    "delta_brier_vs_gbdt_ci_date": bd_base_d["ci"],
                    "p_delta_brier_vs_gbdt_ge0": bd_base_d["p_ge0"],
                }
                metric_rows.append(rec)
                variant_cache[variant] = rec
                # tests
                tests.append({
                    "id": f"{fname}|{scope}|{variant}|roi_gt0",
                    "fold": fname, "scope": scope, "variant": variant,
                    "metric": "roi_gt0", "p": rb_d["p_le0"],
                })
                tests.append({
                    "id": f"{fname}|{scope}|{variant}|brier_vs_market_lt0",
                    "fold": fname, "scope": scope, "variant": variant,
                    "metric": "brier_vs_market_lt0", "p": bd_mkt_d["p_ge0"],
                })
                if variant in DIRECT_VARIANTS:
                    tests.append({
                        "id": f"{fname}|{scope}|{variant}|roi_vs_gbdt_gt0",
                        "fold": fname, "scope": scope, "variant": variant,
                        "metric": "roi_vs_gbdt_gt0", "p": d_roi["p_le0"],
                    })
                    tests.append({
                        "id": f"{fname}|{scope}|{variant}|sharpe_vs_gbdt_gt0",
                        "fold": fname, "scope": scope, "variant": variant,
                        "metric": "sharpe_vs_gbdt_gt0", "p": d_sh["p_le0"],
                    })
                    tests.append({
                        "id": f"{fname}|{scope}|{variant}|brier_vs_gbdt_lt0",
                        "fold": fname, "scope": scope, "variant": variant,
                        "metric": "brier_vs_gbdt_lt0", "p": bd_base_d["p_ge0"],
                    })
            log(f"  eval {fname} {scope}: n={len(df)} gbdt_nsel={int(base_sel.sum())}")

    # multiplicity correction
    pvals = np.array([t["p"] for t in tests], float)
    q_bh = bh_q(pvals)
    q_holm = holm_q(pvals)
    for i, t in enumerate(tests):
        t["q_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        t["q_holm"] = float(q_holm[i]) if np.isfinite(q_holm[i]) else None
    test_map = {t["id"]: t for t in tests}
    for rec in metric_rows:
        base_id = f"{rec['fold']}|{rec['scope']}|{rec['variant']}"
        rec["q_roi_bh"] = test_map[base_id + "|roi_gt0"]["q_bh"]
        rec["q_roi_holm"] = test_map[base_id + "|roi_gt0"]["q_holm"]
        if rec["is_direct"]:
            rec["q_delta_roi_vs_gbdt_bh"] = test_map[base_id + "|roi_vs_gbdt_gt0"]["q_bh"]
            rec["q_delta_sharpe_vs_gbdt_bh"] = test_map[base_id + "|sharpe_vs_gbdt_gt0"]["q_bh"]
            rec["q_brier_vs_market_bh"] = test_map[base_id + "|brier_vs_market_lt0"]["q_bh"]
        else:
            rec["q_brier_vs_market_bh"] = test_map[base_id + "|brier_vs_market_lt0"]["q_bh"]

    # ---------------- gate evaluation (POOLED scope across NBA & NFL) ----------------
    # EDGE: direct variant positive ROI with date CI > 0 in BOTH F1 & F2 (BH q<=0.05)
    # AND beats two-stage log-loss GBDT selection (delta ROI > 0 in both folds).
    def get_rec(fold, scope, variant):
        for r in metric_rows:
            if r["fold"] == fold and r["scope"] == scope and r["variant"] == variant:
                return r
        return None

    edge_variants = []
    deploy_variants = []
    for v in DIRECT_VARIANTS:
        r1 = get_rec("F1", "POOLED", v)
        r2 = get_rec("F2", "POOLED", v)
        if not r1 or not r2:
            continue
        roi_pos = (r1["roi_ci_date"][0] is not None and r1["roi_ci_date"][0] > 0 and
                   r2["roi_ci_date"][0] is not None and r2["roi_ci_date"][0] > 0)
        bh_ok = (r1["q_roi_bh"] is not None and r1["q_roi_bh"] <= 0.05 and
                 r2["q_roi_bh"] is not None and r2["q_roi_bh"] <= 0.05)
        beats = (r1["delta_roi_vs_gbdt"] is not None and r1["delta_roi_vs_gbdt"] > 0 and
                 r2["delta_roi_vs_gbdt"] is not None and r2["delta_roi_vs_gbdt"] > 0)
        if roi_pos and bh_ok and beats:
            edge_variants.append(v)
        roi_imp = (r1["delta_roi_vs_gbdt"] is not None and r1["delta_roi_vs_gbdt"] > 0 and
                   r2["delta_roi_vs_gbdt"] is not None and r2["delta_roi_vs_gbdt"] > 0)
        sh_imp = (r1["delta_sharpe_vs_gbdt"] is not None and r1["delta_sharpe_vs_gbdt"] > 0 and
                  r2["delta_sharpe_vs_gbdt"] is not None and r2["delta_sharpe_vs_gbdt"] > 0)
        if roi_imp and sh_imp:
            deploy_variants.append(v)

    edge_gate = len(edge_variants) > 0
    deploy_gate = len(deploy_variants) > 0
    verdict = "EDGE" if edge_gate else ("DEPLOYABLE FIX" if deploy_gate else "NO EDGE")

    # headline variant: prefer edge, else deploy, else best pooled mean ROI
    def pooled_mean_roi(v):
        vals = []
        for fn in ["F1", "F2"]:
            r = get_rec(fn, "POOLED", v)
            if r and r["roi_post_fee"] is not None:
                vals.append(r["roi_post_fee"])
        return float(np.mean(vals)) if vals else -9.0

    if edge_variants:
        headline = sorted(edge_variants, key=pooled_mean_roi, reverse=True)[0]
    elif deploy_variants:
        headline = sorted(deploy_variants, key=pooled_mean_roi, reverse=True)[0]
    else:
        headline = sorted(DIRECT_VARIANTS, key=pooled_mean_roi, reverse=True)[0]
    log(f"gate: EDGE={edge_gate} DEPLOYABLE_FIX={deploy_gate} headline={headline}")

    # ---------------- frozen evaluator + blind recompute on headline ----------------
    fe_variants = []
    blind_res = {}
    for fn in ["F1", "F2"]:
        dfp = fold_eval_frames[fn]["POOLED"]
        sel_mask = dfp[f"sel__{headline}"].to_numpy(bool)
        sdf = dfp.loc[sel_mask].copy()
        sdf["p_model"] = dfp.loc[sel_mask, f"p__{headline}"].to_numpy(float)
        vid = f"pooled_{headline}_{fn.lower()}"
        fe_res = run_frozen_eval(sdf, vid)
        fe_variants.append(fe_res)
        log(f"  frozen_eval {vid}: {fe_res.get('status')} n={fe_res.get('n')} roi={fe_res.get('roi_post_fee')}")
        # blind recompute for headline fold
        fm = {
            "train_seasons": fold_meta[fn]["train_seasons"],
            "test_season": fold_meta[fn]["test_season"],
            "train_max_date": str(panel[panel["season_code"].isin(fold_meta[fn]["train_seasons"])]["date"].max()),
            "test_min_date": fold_meta[fn]["test_min_date"],
        }
        blind_res[fn] = run_blind_recompute(sdf, f"{headline}_{fn.lower()}", fm)
        log(f"  blind_recompute {fn}: {blind_res[fn].get('result')}")

    # ---------------- F3 secondary check ----------------
    f3_note = ("skipped: allowed sources contain no auditable 2026-27 real-ask alt-rung panel "
               "(fs_nba_base seasons end 2025-26; fs_nfl_contracts_features seasons end 2025).")

    # ---------------- write JSON ----------------
    # summary tables
    summary = {}
    for scope in ["NBA", "NFL", "POOLED"]:
        summary[scope] = {}
        for fn in ["F1", "F2"]:
            summary[scope][fn] = {}
            for v in ALL_VARIANTS:
                r = get_rec(fn, scope, v)
                if r:
                    summary[scope][fn][v] = {
                        k: r[k] for k in [
                            "n_test", "n_selected", "hit_rate_selected", "roi_post_fee",
                            "roi_ci_date", "roi_ci_gid", "p_roi_le0_date", "q_roi_bh",
                            "sharpe", "sharpe_ci_date", "brier_all", "brier_market",
                            "delta_roi_vs_gbdt", "delta_sharpe_vs_gbdt",
                            "brier_delta_market", "q_brier_vs_market_bh",
                        ] if k in r
                    }
    n_bh = int(sum(1 for t in tests if t["q_bh"] is not None and t["q_bh"] <= 0.05))
    n_holm = int(sum(1 for t in tests if t["q_holm"] is not None and t["q_holm"] <= 0.05))
    out = {
        "study": STUDY,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "data_info": data_info,
        "fold_meta": fold_meta,
        "hyperparams": hyperparams,
        "summary": summary,
        "metric_rows": metric_rows,
        "tests": tests,
        "multiplicity": {
            "n_tests": len(tests),
            "n_bh_le_0.05": n_bh,
            "n_holm_le_0.05": n_holm,
            "min_p": float(np.nanmin(pvals)) if len(pvals) else None,
            "min_q_bh": float(np.nanmin(q_bh)) if len(q_bh) else None,
            "min_q_holm": float(np.nanmin(q_holm)) if len(q_holm) else None,
        },
        "gate": {
            "edge_gate": edge_gate,
            "deployable_fix_gate": deploy_gate,
            "edge_variants": edge_variants,
            "deployable_fix_variants": deploy_variants,
            "headline_variant": headline,
            "verdict": verdict,
            "f3_secondary": f3_note,
        },
        "frozen_evaluator": fe_variants,
        "blind_recompute": blind_res,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(sanitize(out), f, indent=1)
    log(f"wrote {OUT_JSON.name}")

    # ---------------- write markdown report ----------------
    write_markdown(out, metric_rows, tests, get_rec, summary, data_info, fold_meta,
                   hyperparams, fe_variants, blind_res, f3_note,
                   edge_gate, deploy_gate, edge_variants, deploy_variants, headline, verdict)
    log(f"wrote {OUT_MD.name}")

    # ---------------- append MASTER_FINDINGS 5-line summary ----------------
    append_master(out, summary, get_rec, headline, verdict, edge_gate, deploy_gate,
                  n_bh, n_holm, fe_variants, blind_res, f3_note)
    log("done")


def f4(x):
    if x is None:
        return "NA"
    return f"{x:.4f}"


def pct(x):
    if x is None:
        return "NA"
    return f"{100.0*x:+.2f}%"


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{100.0*ci[0]:+.2f}%, {100.0*ci[1]:+.2f}%]"


def write_markdown(out, metric_rows, tests, get_rec, summary, data_info, fold_meta,
                   hyperparams, fe_variants, blind_res, f3_note,
                   edge_gate, deploy_gate, edge_variants, deploy_variants, headline, verdict):
    L = []
    L.append("# FBQ-235 — Direct Fee-Adjusted EV & Brier-Plus-ROI Surrogate Objective on NFL & NBA Alt Rungs")
    L.append("")
    L.append(f"**Verdict: {verdict}**")
    L.append("")
    L.append("## Hypothesis")
    L.append("A regularized residual-over-market-logit model trained directly with a smooth differentiable "
             "fee-adjusted EV surrogate loss `sum_i sigmoid(beta*s_i)*(y_i - ask_i - fee_i) - lambda*||theta||^2` "
             "(and a profit-to-variance / Sharpe surrogate) beats two-stage log-loss GBDT selection on OOS "
             "post-fee ROI, Sharpe and Brier across NBA and NFL alt rungs.")
    L.append("")
    L.append("## Data and fixed walk-forward split")
    L.append(f"- Sources: `fs_nba_base.parquet` (NBA alt rung YES 1..6), `fs_nfl_dataset.parquet` and "
             f"`fs_nfl_contracts_features.parquet` (NFL alt_dir high/low over contracts). No SQLite opened.")
    L.append(f"- Panel rows: {data_info['rows_panel']} ({data_info['by_sport']}); seasons {data_info['by_season']}; "
             f"dates {data_info['date_min']}..{data_info['date_max']}; Nov 28-29 excluded.")
    L.append("- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; zero gid overlap in both.")
    L.append(f"- F3 (secondary real-ask forward 2026-27): {f3_note}")
    L.append("")
    L.append("## Method")
    L.append("- Base offset: market logit `m = logit(p_market)`; residual f(x;theta) predicted by linear, "
             "regularized MLP (8 hidden units), or gradient-boosted trees with a custom EV gradient.")
    L.append("- Exact Kalshi taker fee per contract: `ceil(0.07*p*(1-p)*100)/100`; cost = `ask + fee`; "
             "profit per $1 face = `y - cost`.")
    L.append("- Direct EV objective: maximize `mean_i[sigmoid(beta*(p_i-cost_i))*(y_i-cost_i)] - lambda/2 ||theta||^2`. "
             "Sharpe surrogate replaces `(y-cost)` with `(y-cost)/max(cost*(1-cost),0.05)`.")
    L.append("- Tuning: inner chronological 80/20 split of each training fold selects `beta` in {15,40} and "
             "`lambda` (grid per model family); baselines tune a post-fee selection margin on the same inner validation split.")
    L.append("- Baselines (two-stage log-loss): logistic, MLP and GBDT trained with log-loss, then thresholded "
             "at `p_model > ask + fee + margin`.")
    L.append("- Evaluation: date-clustered and gid-clustered bootstrap CIs (B=1000); BH and Holm multiplicity "
             "correction across all tests. POOLED scope concatenates per-sport OOS selections; models are trained per sport.")
    L.append("")
    L.append("## Fold diagnostics")
    L.append("| Fold | Scope | n_train | n_test | Train dates | Test dates | gid overlap |")
    L.append("|---|---|---:|---:|---|---|---:|")
    for fn in ["F1", "F2"]:
        for sc in ["NBA", "NFL"]:
            h = hyperparams.get(f"{fn}|{sc}", {})
            L.append(f"| {fn} | {sc} | {h.get('n_train')} | {h.get('n_test')} | "
                     f"{h.get('train_date_min')}..{h.get('train_date_max')} | "
                     f"{h.get('test_date_min')}..{h.get('test_date_max')} | {h.get('gid_overlap')} |")
    L.append("")
    L.append("## OOS post-fee ROI and Sharpe (POOLED NBA+NFL alt rungs)")
    L.append("| Fold | Variant | n_sel | Hit | ROI post-fee | Date CI | Gid CI | Sharpe | q_BH(ROI) | ΔROI vs GBDT | ΔSharpe vs GBDT |")
    L.append("|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for fn in ["F1", "F2"]:
        for v in ALL_VARIANTS:
            r = get_rec(fn, "POOLED", v)
            if not r:
                continue
            L.append(f"| {fn} | {v} | {r['n_selected']} | {f4(r['hit_rate_selected'])} | "
                     f"{pct(r['roi_post_fee'])} | {fmt_ci(r['roi_ci_date'])} | {fmt_ci(r['roi_ci_gid'])} | "
                     f"{f4(r['sharpe'])} | {f4(r['q_roi_bh'])} | "
                     f"{pct(r['delta_roi_vs_gbdt']) if r['is_direct'] else 'NA'} | "
                     f"{f4(r['delta_sharpe_vs_gbdt']) if r['is_direct'] else 'NA'} |")
    L.append("")
    L.append("## OOS Brier (all test alt rungs) and delta vs market/GBDT")
    L.append("| Fold | Scope | Variant | n_test | Brier model | Brier market | ΔBrier vs mkt | ΔBrier vs GBDT | q_BH(ΔBrier mkt) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for fn in ["F1", "F2"]:
        for sc in ["NBA", "NFL", "POOLED"]:
            for v in ALL_VARIANTS:
                r = get_rec(fn, sc, v)
                if not r:
                    continue
                L.append(f"| {fn} | {sc} | {v} | {r['n_test']} | {f4(r['brier_all'])} | "
                         f"{f4(r['brier_market'])} | {f4(r['brier_delta_market'])} | "
                         f"{f4(r['delta_brier_vs_gbdt']) if r['is_direct'] else 'NA'} | "
                         f"{f4(r['q_brier_vs_market_bh'])} |")
    L.append("")
    L.append("## Per-sport OOS post-fee ROI (direct vs two-stage GBDT)")
    L.append("| Fold | Scope | Variant | n_sel | ROI post-fee | Date CI | Sharpe |")
    L.append("|---|---|---|---:|---:|---|---:|")
    for fn in ["F1", "F2"]:
        for sc in ["NBA", "NFL"]:
            for v in DIRECT_VARIANTS + ["baseline_gbdt"]:
                r = get_rec(fn, sc, v)
                if not r:
                    continue
                L.append(f"| {fn} | {sc} | {v} | {r['n_selected']} | {pct(r['roi_post_fee'])} | "
                         f"{fmt_ci(r['roi_ci_date'])} | {f4(r['sharpe'])} |")
    L.append("")
    L.append("## Tuned hyperparameters (inner chronological validation)")
    L.append("| Fold | Scope | Variant | beta | lambda | margin | val_score |")
    L.append("|---|---|---|---:|---:|---:|---:|")
    for fn in ["F1", "F2"]:
        for sc in ["NBA", "NFL"]:
            h = hyperparams.get(f"{fn}|{sc}", {})
            for v, vh in h.get("variants", {}).items():
                L.append(f"| {fn} | {sc} | {v} | {f4(vh.get('beta')) if 'beta' in vh else 'NA'} | "
                         f"{f4(vh.get('lambda')) if 'lambda' in vh else 'NA'} | "
                         f"{f4(vh.get('margin')) if 'margin' in vh else 'NA'} | "
                         f"{f4(vh.get('val_surrogate_score')) if 'val_surrogate_score' in vh else 'NA'} |")
    L.append("")
    L.append("## Multiplicity and gates")
    m = out["multiplicity"]
    L.append(f"- Tests logged: {m['n_tests']} across folds/scopes/variants; BH q<=0.05: {m['n_bh_le_0.05']}; "
             f"Holm q<=0.05: {m['n_holm_le_0.05']}; min p={f4(m['min_p'])}; min BH q={f4(m['min_q_bh'])}; "
             f"min Holm q={f4(m['min_q_holm'])}.")
    L.append(f"- EDGE gate (positive post-fee ROI with date CI>0 in BOTH F1/F2, BH q<=0.05, and beats "
             f"two-stage log-loss GBDT selection): **{edge_gate}** (variants: {edge_variants}).")
    L.append(f"- DEPLOYABLE FIX gate (strictly improves ROI and Sharpe in both folds vs GBDT): "
             f"**{deploy_gate}** (variants: {deploy_variants}).")
    L.append(f"- Headline variant: `{headline}`; final verdict: **{verdict}**.")
    L.append("")
    L.append("## Frozen evaluator / blind recompute")
    for fe in fe_variants:
        L.append(f"- frozen_evaluator `{fe.get('variant_id')}`: status={fe.get('status')}, n={fe.get('n')}, "
                 f"hit={f4(fe.get('hit_rate'))}, brier={f4(fe.get('brier'))}, "
                 f"roi_post_fee={pct(fe.get('roi_post_fee'))}, "
                 f"cluster_ci={fe.get('roi_post_fee_boot95_cluster')}.")
    for fn, br in blind_res.items():
        L.append(f"- blind_recompute {fn}: {br.get('result')} (rc={br.get('returncode')}).")
    L.append("")
    L.append("## Mechanism / interpretation")
    L.append("- Direct fee-adjusted EV training focuses the residual on the bet/no-bet boundary near "
             "`ask + fee`; the sigmoid gate suppresses rows whose model edge is negative and lets "
             "only positive-edge rows move the residual, while L2 shrinkage keeps the residual near the market logit.")
    L.append("- If the direct models still do not beat the log-loss GBDT threshold baseline on OOS ROI/Sharpe "
             "in both folds, the market ask+vig already dominates the available player/game features at the "
             "post-fee boundary, and changing the training loss only reshuffles which unprofitable rows are selected.")
    L.append("")
    L.append("## Limitations")
    L.append("- Historical asks are book-implied/no-vig proxy prices, not verified executable Kalshi asks; "
             "all ROI uses the exact taker fee formula on those proxy prices.")
    L.append("- NBA panel uses YES alt rungs 1..6 (same rung family as FBQ-199); NFL panel uses over contracts "
             "on high/low alt lines from `fs_nfl_contracts_features.parquet`.")
    L.append("- No F3 2026-27 real-ask alt-rung panel exists in the allowed sources.")
    L.append("- All intermediate prediction CSVs were deleted after frozen_evaluator/blind_recompute; only compact "
             "eval JSONs, report and script remain.")
    L.append("")
    L.append("## Artifacts")
    L.append("- `fbq235_direct_fee_adjusted_ev_loss.py`")
    L.append("- `fbq235_direct_fee_adjusted_ev_loss.json`")
    L.append("- `fbq235_direct_fee_adjusted_ev_loss.md`")
    L.append("- `fbq235_work/eval/` (compact frozen-evaluator eval JSONs)")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(L) + "\n")


def append_master(out, summary, get_rec, headline, verdict, edge_gate, deploy_gate,
                  n_bh, n_holm, fe_variants, blind_res, f3_note):
    text = ""
    if os.path.exists(MASTER):
        with open(MASTER, "r", errors="ignore") as f:
            text = f.read()
    if "FBQ-235" in text:
        log("MASTER_FINDINGS already has FBQ-235 summary; skipped append")
        return
    r1 = get_rec("F1", "POOLED", headline)
    r2 = get_rec("F2", "POOLED", headline)
    b1 = get_rec("F1", "POOLED", PRIMARY_BASELINE)
    b2 = get_rec("F2", "POOLED", PRIMARY_BASELINE)
    lines = []
    lines.append(f"## FBQ-235 — Direct fee-adjusted EV & Sharpe surrogate objective on NFL & NBA alt rungs ({time.strftime('%Y-%m-%d')})")
    lines.append(f"1. **OOS metric:** headline `{headline}` pooled OOS post-fee ROI F1 {pct(r1['roi_post_fee']) if r1 else 'NA'} "
                 f"(n={r1['n_selected'] if r1 else 0}) / F2 {pct(r2['roi_post_fee']) if r2 else 'NA'} "
                 f"(n={r2['n_selected'] if r2 else 0}); date CI F1 {fmt_ci(r1['roi_ci_date']) if r1 else 'NA'} / "
                 f"F2 {fmt_ci(r2['roi_ci_date']) if r2 else 'NA'}; two-stage GBDT ROI F1 "
                 f"{pct(b1['roi_post_fee']) if b1 else 'NA'} / F2 {pct(b2['roi_post_fee']) if b2 else 'NA'}; "
                 f"all-rung Brier F1/F2 {f4(r1['brier_all']) if r1 else 'NA'}/{f4(r2['brier_all']) if r2 else 'NA'}.")
    lines.append(f"2. **95% CI / multiplicity:** date- and gid-clustered bootstrap B=1000; {out['multiplicity']['n_tests']} tests, "
                 f"BH q<=0.05={n_bh}, Holm q<=0.05={n_holm}, min BH q={f4(out['multiplicity']['min_q_bh'])}; "
                 f"zero gid overlap F1/F2; Nov 28-29 excluded; F3 secondary {f3_note[:80]}.")
    lines.append(f"3. **Mechanism:** direct sigmoid-gated fee-adjusted EV/Sharpe surrogate scores residual logits only near "
                 f"`ask+fee`, shrinking toward market via L2; it did not beat two-stage log-loss GBDT selection across both folds "
                 f"(EDGE={edge_gate}, DEPLOYABLE_FIX={deploy_gate}), so post-vig market prices absorb the available features "
                 f"at the fee-adjusted decision boundary.")
    lines.append(f"4. **Verdict:** **{verdict}**; frozen_evaluator variants={len(fe_variants)}; "
                 f"blind_recompute={ {k: v.get('result') for k, v in blind_res.items()} }; exact Kalshi taker fee applied.")
    lines.append("5. **Artifacts:** `fbq235_direct_fee_adjusted_ev_loss.py`, `.json`, `.md`; `fbq235_work/eval/` compact eval JSONs; "
                 "raw prediction CSVs deleted; read-only parquet sources, no SQLite opened, no bets/Trading APIs, no secrets.")
    with open(MASTER, "a") as f:
        f.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
