#!/usr/bin/env python3
"""FBQ-271: Hybrid Proper-Scoring + Decision-Boundary Focal Weighting
across LightGBM, CatBoost, and Residual-over-Market-Logit MLP.

Research only. Read-only derived parquet inputs:
  - research/freebuff_runs/fs_nba_base.parquet            (NBA alt rungs yes_1..6)
  - research/freebuff_runs/fs_nfl_contracts_features.parquet (NFL alt_dir high/low)
No SQLite is opened. No live APIs, no bets, no secrets.
All writes stay inside /workspace/master-betting/research/freebuff_runs/.

Hypothesis
----------
Replacing pure direct-EV loss with a Hybrid Boundary-Weighted Proper Scoring
Rule -- global binary cross-entropy weighted by
    w_i = 1 + alpha * exp(-fee_i / delta),   fee_i = taker_fee(p_mkt_i)
(fee-adjusted decision boundary c_i = p_mkt_i + fee_i, so |p_mkt_i - c_i| = fee_i)
-- beats both unweighted two-stage log-loss and FBQ-235 direct-EV loss on
executable post-fee ROI, while holding boundary Brier/ECE non-degraded, in BOTH
F1 (2024-25) and F2 (2025-26).

Objectives
----------
(a) unweighted_bce        : plain log-loss (2-stage baseline)
(b) direct_ev             : FBQ-235 smooth fee-adjusted EV surrogate (beta=40)
(c) boundary_bce          : w_i * BCE, alpha in {0.5,1.0,2.0}, delta in {0.03,0.05}
(d) focal_boundary        : w_i * focal-BCE(gamma=2), asymmetric focal-boundary

Model families: LightGBM, CatBoost, residual-over-market-logit PyTorch MLP.
CatBoost exposes per-row cost only for (a)/(c) via sample_weight in this build;
(b)/(d) are run for LightGBM and the MLP.

Evaluation: global Brier/log-loss, boundary ECE/Brier, executable post-fee
taker & maker ROI with exact Kalshi fee formula
  taker: ceil(0.07 * p * (1-p) * 100)/100
  maker: ceil(0.0175 * p * (1-p) * 100)/100
Paired date- and gid-clustered 95% bootstrap CIs (B=1000); BH + Holm correction.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit

import lightgbm as lgb
from catboost import CatBoostClassifier, Pool
import torch
import torch.nn as nn

warnings.filterwarnings("ignore")
torch.set_num_threads(4)

HERE = Path("/workspace/master-betting/research/freebuff_runs")
WORK = HERE / "fbq271_work"
EVALDIR = WORK / "eval"
WORK.mkdir(exist_ok=True)
EVALDIR.mkdir(exist_ok=True)

T0 = time.time()
STUDY = "FBQ-271"
SEED = 20261227
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
TAKER_FEE_RATE = 0.07
MAKER_FEE_RATE = 0.0175

THRESH_MARGINS = [0.0, 0.005, 0.01, 0.02, 0.03, 0.05]
MIN_BETS_FRAC = 0.005

ALPHA_GRID = [0.5, 1.0, 2.0]
DELTA_GRID = [0.03, 0.05]
FOCAL_GAMMA = 2.0
DIRECT_EV_BETA = 40.0

OUT_JSON = HERE / "fbq271_hybrid_proper_scoring_boundary_focal_loss.json"
OUT_MD = HERE / "fbq271_hybrid_proper_scoring_boundary_focal_loss.md"
MASTER = HERE / "MASTER_FINDINGS.md"

# -----------------------------------------------------------------------------
# Fees (exact Kalshi formula, mirrored from FBQ-235)
# -----------------------------------------------------------------------------
def taker_fee(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(TAKER_FEE_RATE * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0

def maker_fee(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(MAKER_FEE_RATE * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0

def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)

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
        return round(v, 6) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)

# -----------------------------------------------------------------------------
# Panel construction (mirrors FBQ-235 exactly)
# -----------------------------------------------------------------------------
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
    d = pd.read_parquet(HERE / "fs_nba_base.parquet").copy()
    d["date"] = d["date_et"].astype(str).str[:10]
    d["season_code"] = d["season"].astype(str)
    frames = []
    for k in range(1, 7):
        sub = d.loc[
            d[f"alt_line_yes_{k}"].notna()
            & d[f"hit_yes_{k}"].notna()
            & d[f"p_implied_yes_{k}"].notna()
        ].copy()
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
    return pd.concat(frames, ignore_index=True)

def build_nfl_panel():
    c = pd.read_parquet(HERE / "fs_nfl_contracts_features.parquet").copy()
    c["date"] = pd.to_datetime(c["date"]).astype(str).str[:10]
    c["season_code"] = c["season"].map(lambda s: f"{int(s)}-{str(int(s)+1)[-2:]}")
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
    for nm, src in [("pos_qb", "is_qb"), ("pos_rb", "is_rb"), ("pos_wr", "is_wr"), ("pos_te", "is_te")]:
        out[nm] = pd.to_numeric(sub.get(src, 0), errors="coerce").fillna(0).values if src in sub.columns else 0.0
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
    p = p[(p["y"].isin([0.0, 1.0])) & (p["p_market"] > 1e-4) & (p["p_market"] < 1 - 1e-4)].copy()
    p["y"] = p["y"].astype(int)
    p["market_logit"] = logit(p["p_market"].to_numpy(float))
    p["fee"] = taker_fee(p["p_market"].to_numpy(float))
    p["cost"] = p["p_market"].to_numpy(float) + p["fee"].to_numpy(float)
    p["cost_maker"] = p["p_market"].to_numpy(float) + maker_fee(p["p_market"].to_numpy(float))
    base_feats = ["market_logit", "line", "line_diff", "abs_line_diff", "side_high", "rung",
                  "prior_hit", "z_alt"]
    feat_cols = list(dict.fromkeys(
        base_feats + NBA_CONTEXT + NFL_CONTEXT +
        ["stat_pts", "stat_reb", "stat_ast", "stat_tpm",
         "market_player_reception_yds", "market_player_rush_yds", "market_player_receptions",
         "pos_rb", "pos_wr", "pos_te", "pos_qb"]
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
    cols = [c for c in feat_cols if c in train.columns] + extra
    med = train[cols].median(numeric_only=True)
    Xtr = train[cols].fillna(med).to_numpy(float)
    Xte = test[cols].fillna(med).to_numpy(float)
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    keep = sd > 1e-8
    Xtr = (Xtr[:, keep] - mu[keep]) / sd[keep]
    Xte = (Xte[:, keep] - mu[keep]) / sd[keep]
    Xtr = np.clip(Xtr, -10, 10)
    Xte = np.clip(Xte, -10, 10)
    kept_cols = [cols[i] for i in range(len(cols)) if keep[i]]
    return train, test, Xtr, Xte, kept_cols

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

# -----------------------------------------------------------------------------
# Boundary weight (proper-scoring hybrid)
# -----------------------------------------------------------------------------
def boundary_weight(p_market, cost, alpha, delta):
    fee = cost - p_market
    return 1.0 + alpha * np.exp(-np.abs(p_market - cost) / delta)

# -----------------------------------------------------------------------------
# Models
# -----------------------------------------------------------------------------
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

def mlp_train(Xtr, mtr, ytr, costtr, wtr, obj_kind, steps, lr, lam, beta, seed):
    torch.manual_seed(seed)
    d = Xtr.shape[1]
    model = MLPResid(d, h=8)
    xt = torch.tensor(Xtr, dtype=torch.float32)
    mt = torch.tensor(mtr, dtype=torch.float32)
    yt = torch.tensor(ytr, dtype=torch.float32)
    ct = torch.tensor(costtr, dtype=torch.float32)
    wt = torch.tensor(wtr, dtype=torch.float32)
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=lam)
    for _ in range(steps):
        opt.zero_grad()
        f = model(xt)
        p = torch.clamp(torch.sigmoid(mt + f), 1e-6, 1 - 1e-6)
        if obj_kind == "unweighted_bce":
            loss = -(yt * torch.log(p) + (1 - yt) * torch.log(1 - p)).mean()
        elif obj_kind == "boundary_bce":
            loss = (wt * (-(yt * torch.log(p) + (1 - yt) * torch.log(1 - p)))).mean()
        elif obj_kind == "direct_ev":
            s = p - ct
            u = torch.sigmoid(DIRECT_EV_BETA * s)
            loss = -(u * (yt - ct)).mean()
        elif obj_kind == "focal_boundary":
            g = FOCAL_GAMMA
            bce_pos = -(yt * torch.log(p))
            bce_neg = -((1 - yt) * torch.log(1 - p))
            focal = yt * ((1 - p) ** g) * bce_pos + (1 - yt) * (p ** g) * bce_neg
            loss = (wt * focal).mean()
        else:
            raise ValueError(obj_kind)
        reg = sum((pp * pp).sum() for pp in model.parameters())
        loss = loss + 0.5 * lam * reg
        loss.backward()
        opt.step()
    model.eval()
    return model

def mlp_predict(model, Xte, mte):
    with torch.no_grad():
        xte = torch.tensor(Xte, dtype=torch.float32)
        mtt = torch.tensor(mte, dtype=torch.float32)
        f = model(xte)
        p = torch.sigmoid(mtt + f).numpy().astype(float)
    return np.clip(p, 1e-6, 1 - 1e-6)

def lgb_train(Xtr, mtr, ytr, costtr, wtr, obj_kind, num_round, beta, lam, seed):
    dtrain = lgb.Dataset(Xtr, label=ytr, init_score=mtr, weight=wtr)
    params = {
        "objective": "binary", "init_score": mtr.tolist(),
        "max_depth": 3, "learning_rate": 0.05, "subsample": 0.8,
        "colsample_bytree": 0.8, "min_child_weight": 50,
        "reg_lambda": 1.0, "nthread": 2, "seed": seed, "verbosity": -1,
    }
    if obj_kind == "unweighted_bce":
        params["objective"] = "binary"
        fobj = None
    elif obj_kind == "boundary_bce":
        params["objective"] = "binary"
        fobj = None
    elif obj_kind == "direct_ev":
        def fobj(preds, dtrain_):
            y = dtrain_.get_label()
            p = expit(np.clip(preds, -40, 40))
            s = p - costtr
            u = expit(np.clip(DIRECT_EV_BETA * s, -30, 30))
            grad = -(y - costtr) * DIRECT_EV_BETA * u * (1 - u) * p * (1 - p) + lam * (preds - mtr)
            hess = np.maximum(p * (1 - p), 1e-4) + lam
            return grad, hess
        params["objective"] = fobj
    elif obj_kind == "focal_boundary":
        def fobj(preds, dtrain_):
            y = dtrain_.get_label()
            p = expit(np.clip(preds, -40, 40))
            g = FOCAL_GAMMA
            dFL_dp = (y * (g * (1 - p) ** (g - 1) * np.log(np.clip(p, 1e-12, 1 - 1e-12))
                        - (1 - p) ** g / np.clip(p, 1e-12, 1))
                      + (1 - y) * (-g * p ** (g - 1) * np.log(np.clip(1 - p, 1e-12, 1 - 1e-12))
                                   + p ** g / np.clip(1 - p, 1e-12, 1)))
            grad = wtr * dFL_dp * p * (1 - p)
            hess = np.maximum(wtr * p * (1 - p), 1e-6)
            return grad, hess
        params["objective"] = fobj
    else:
        raise ValueError(obj_kind)
    bst = lgb.train(params, dtrain, num_boost_round=num_round)
    return bst

def lgb_predict(bst, Xte, mte):
    raw = bst.predict(Xte, raw_score=True)
    return np.clip(expit(mte + raw), 1e-6, 1 - 1e-6)

class CBFocalObj:
    """CatBoost custom objective for focal_boundary (weight w passed via sample_weight)."""
    def __init__(self, gamma=FOCAL_GAMMA):
        self.gamma = gamma
    def calc_ders_multi(self, approxes, targets, weights):
        # approxes[0] is a 1-D array of raw margins (baseline + resid) incl. baseline
        a = np.asarray(approxes[0], dtype=float)
        t = np.asarray(targets[0], dtype=float)
        w = np.asarray(weights[0], dtype=float)
        p = expit(np.clip(a, -40, 40))
        g = self.gamma
        lp = np.log(np.clip(p, 1e-12, 1 - 1e-12))
        lm1 = np.log(np.clip(1 - p, 1e-12, 1 - 1e-12))
        dFL_dp = (t * (g * (1 - p) ** (g - 1) * lp - (1 - p) ** g / np.clip(p, 1e-12, 1))
                  + (1 - t) * (-g * p ** (g - 1) * lm1 + p ** g / np.clip(1 - p, 1e-12, 1)))
        grad = w * dFL_dp * p * (1 - p)
        hess = np.maximum(w * p * (1 - p), 1e-6)
        return [grad.tolist()], [hess.tolist()]

def cb_train(Xtr, mtr, ytr, costtr, wtr, obj_kind, iterations, seed):
    tr = Pool(Xtr, label=ytr, baseline=mtr, weight=wtr)
    if obj_kind == "unweighted_bce":
        model = CatBoostClassifier(iterations=iterations, learning_rate=0.05, depth=3,
                                   loss_function="Logloss", l2_leaf_reg=1.0,
                                   verbose=False, random_seed=seed, thread_count=2)
        model.fit(tr)
        return model
    if obj_kind == "boundary_bce":
        model = CatBoostClassifier(iterations=iterations, learning_rate=0.05, depth=3,
                                   loss_function="Logloss", l2_leaf_reg=1.0,
                                   verbose=False, random_seed=seed, thread_count=2)
        model.fit(tr)
        return model
    if obj_kind == "focal_boundary":
        model = CatBoostClassifier(iterations=iterations, learning_rate=0.05, depth=3,
                                   loss_function=CBFocalObj(), l2_leaf_reg=1.0,
                                   verbose=False, random_seed=seed, thread_count=2,
                                   eval_metric="Logloss")
        model.fit(tr)
        return model
    raise ValueError(f"CatBoost does not support {obj_kind} in this build (needs per-row cost)")

def cb_predict(model, Xte, mte):
    te = Pool(Xte, baseline=mte)
    return np.clip(model.predict_proba(te)[:, 1].astype(float), 1e-6, 1 - 1e-6)

# -----------------------------------------------------------------------------
# Margin tuning (maximize inner-val post-fee ROI)
# -----------------------------------------------------------------------------
def tune_margin(p_val, y_val, cost_val):
    edge = p_val - cost_val
    best = (0.0, -1e9, 0)
    min_bets = max(20, int(MIN_BETS_FRAC * len(y_val)))
    for m in THRESH_MARGINS:
        sel = edge > m
        n = int(sel.sum())
        if n < min_bets:
            continue
        denom = float(cost_val[sel].sum())
        roi = float((y_val[sel] - cost_val[sel]).sum() / denom) if denom > 0 else -1e9
        if roi > best[1]:
            best = (m, roi, n)
    if best[1] < -1e8:
        for m in THRESH_MARGINS:
            sel = edge > m
            if sel.sum() > 0:
                denom = float(cost_val[sel].sum())
                return float(m), float((y_val[sel] - cost_val[sel]).sum() / denom) if denom > 0 else None, int(sel.sum())
        return 0.0, None, 0
    return float(best[0]), best[1], int(best[2])

# -----------------------------------------------------------------------------
# Metrics
# -----------------------------------------------------------------------------
def brier(p, y):
    return float(np.mean((p - y) ** 2))

def logloss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def ece(p, y, n_bins=10):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    bins = np.linspace(0, 1, n_bins + 1)
    ecev = 0.0
    for b in range(n_bins):
        lo, hi = bins[b], bins[b + 1]
        m = (p >= lo) & (p < hi if b < n_bins - 1 else p <= hi)
        if not m.any():
            continue
        ecev += m.mean() * abs(float(p[m].mean()) - float(y[m].mean()))
    return float(ecev)

def boundary_mask(p, cost, band=0.05):
    return np.abs(p - cost) <= band

# -----------------------------------------------------------------------------
# Bootstrap (clustered)
# -----------------------------------------------------------------------------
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
    return {"ci": [float(np.percentile(roib, 2.5)), float(np.percentile(roib, 97.5))],
            "p_le0": float((np.sum(roib <= 0) + 1) / (n_boot + 1)),
            "n_clusters": int(C)}

def roi_delta_boot(profA, costA, profB, costB, clusters, n_boot=B, seed=SEED + 1):
    df = pd.DataFrame({"c": np.asarray(clusters), "pA": profA, "kA": costA,
                       "pB": profB, "kB": costB})
    g = df.groupby("c", sort=True).sum()
    PA, KA = g["pA"].to_numpy(float), g["kA"].to_numpy(float)
    PB, KB = g["pB"].to_numpy(float), g["kB"].to_numpy(float)
    C = len(g)
    if C == 0:
        return {"ci": [None, None], "p_le0": 1.0, "n_clusters": 0}
    rng = np.random.default_rng(seed)
    w = rng.multinomial(C, np.full(C, 1.0 / C), size=n_boot)
    rA = (w @ PA) / np.maximum(w @ KA, 1e-12)
    rB = (w @ PB) / np.maximum(w @ KB, 1e-12)
    d = rA - rB
    return {"ci": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
            "p_le0": float((np.sum(d <= 0) + 1) / (n_boot + 1)),
            "n_clusters": int(C)}

def brier_delta_boot(pA, pB, y, clusters, n_boot=B, seed=SEED + 4):
    d = (pA - y) ** 2 - (pB - y) ** 2
    df = pd.DataFrame({"c": np.asarray(clusters), "d": d, "n": 1.0})
    g = df.groupby("c", sort=True).sum()
    D = g["d"].to_numpy(float)
    N = g["n"].to_numpy(float)
    C = len(D)
    if C == 0:
        return {"ci": [None, None], "p_ge0": 1.0, "n_clusters": 0}
    rng = np.random.default_rng(seed)
    w = rng.multinomial(C, np.full(C, 1.0 / C), size=n_boot)
    db = (w @ D) / np.maximum(w @ N, 1e-12)
    return {"ci": [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))],
            "p_ge0": float((np.sum(db >= 0) + 1) / (n_boot + 1)),
            "n_clusters": int(C)}

# -----------------------------------------------------------------------------
# BH / Holm
# -----------------------------------------------------------------------------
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

# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------
def main():
    panel, feat_cols = build_panel()
    data_info = {
        "rows_panel": int(len(panel)),
        "by_sport": {k: int(v) for k, v in panel["sport"].value_counts().items()},
        "by_season": {str(k): int(v) for k, v in panel["season_code"].value_counts().items()},
        "date_min": str(panel["date"].min()),
        "date_max": str(panel["date"].max()),
        "excluded_dates": sorted(EXCLUDED_MMDD),
    }
    log(f"panel rows={len(panel)} sports={data_info['by_sport']} seasons={data_info['by_season']}")
    log(f"features={len(feat_cols)}")

    variant_defs = []
    for family in ["lightgbm", "catboost", "mlp"]:
        variant_defs.append((family, "unweighted_bce", None, None))
        for a in ALPHA_GRID:
            for d in DELTA_GRID:
                variant_defs.append((family, "boundary_bce", float(a), float(d)))
        variant_defs.append((family, "direct_ev", None, None))
        if family in ("lightgbm", "mlp"):
            variant_defs.append((family, "focal_boundary", None, None))

    fold_eval_frames = {}
    hyperparams = {}
    fold_meta = {}
    metric_rows = []
    tests = []

    for fold in FOLDS:
        fname = fold["name"]
        log(f"=== Fold {fname}: train {fold['train']} -> test {fold['test']} ===")
        scope_dfs = {}
        for sport in ["NBA", "NFL"]:
            train, test, Xtr_full, Xte_full, kept_cols = prep_scope_fold(panel, feat_cols, sport, fold)
            overlap = len(set(train["gid"]) & set(test["gid"]))
            assert overlap == 0, f"{sport} {fname} gid overlap {overlap}"
            assert str(train["date"].max()) < str(test["date"].min()), f"{sport} {fname} chronology"
            log(f"  {sport}: train={len(train)} test={len(test)} feats={len(kept_cols)} "
                f"dates {test['date'].min()}..{test['date'].max()}")
            m_fit, m_val = inner_split(train)
            y_all = train["y"].to_numpy(int)
            m_all = train["market_logit"].to_numpy(float)
            cost_all = train["cost"].to_numpy(float)
            p_mkt_all = train["p_market"].to_numpy(float)
            y_te = test["y"].to_numpy(int)
            m_te = test["market_logit"].to_numpy(float)
            cost_te = test["cost"].to_numpy(float)
            cost_maker_te = test["cost_maker"].to_numpy(float)
            p_mkt_te = test["p_market"].to_numpy(float)

            test_out = test[["date", "gid", "season_code", "sport", "y", "p_market",
                             "cost", "cost_maker"]].copy()
            hp_scope = {"kept_features": len(kept_cols), "n_train": int(len(train)),
                        "n_test": int(len(test)),
                        "train_date_min": str(train["date"].min()),
                        "train_date_max": str(train["date"].max()),
                        "test_date_min": str(test["date"].min()),
                        "test_date_max": str(test["date"].max()),
                        "gid_overlap": int(overlap),
                        "inner_fit_n": int(m_fit.sum()), "inner_val_n": int(m_val.sum()),
                        "variants": {}}

            num_round = 250
            cb_iter = 250
            mlp_steps_tune = 90
            mlp_steps_final = 120

            for (family, obj_kind, alpha, delta) in variant_defs:
                # CatBoost custom-objective API does not expose per-row cost in
                # this build, so direct_ev (and focal_boundary, not defined for
                # CatBoost) are skipped for CatBoost.
                if family == "catboost" and obj_kind in ("direct_ev", "focal_boundary"):
                    continue
                vname = f"{family}_{obj_kind}" + (f"_a{alpha}_d{delta}" if obj_kind == "boundary_bce" else "")
                # boundary weight for training (only used for boundary/focal)
                if obj_kind == "boundary_bce":
                    wtr_v = boundary_weight(p_mkt_all, cost_all, alpha, delta)
                    wtr_v = np.where(np.isfinite(wtr_v), wtr_v, 1.0)
                elif obj_kind == "focal_boundary":
                    wtr_v = boundary_weight(p_mkt_all, cost_all, 1.0, 0.05)
                    wtr_v = np.where(np.isfinite(wtr_v), wtr_v, 1.0)
                else:
                    wtr_v = np.ones_like(cost_all)

                # ---- inner fit for margin tuning ----
                if family == "lightgbm":
                    p_val = lgb_predict(
                        lgb_train(Xtr_full[m_fit], m_all[m_fit], y_all[m_fit], cost_all[m_fit],
                                  wtr_v[m_fit], obj_kind, num_round, DIRECT_EV_BETA, 0.05, SEED),
                        Xtr_full[m_val], m_all[m_val])
                elif family == "catboost":
                    p_val = cb_predict(
                        cb_train(Xtr_full[m_fit], m_all[m_fit], y_all[m_fit], cost_all[m_fit],
                                 wtr_v[m_fit], obj_kind, cb_iter, SEED),
                        Xtr_full[m_val], m_all[m_val])
                else:  # mlp
                    model = mlp_train(Xtr_full[m_fit], m_all[m_fit], y_all[m_fit], cost_all[m_fit],
                                      wtr_v[m_fit], obj_kind, mlp_steps_tune, 0.05, 0.05,
                                      DIRECT_EV_BETA, SEED)
                    p_val = mlp_predict(model, Xtr_full[m_val], m_all[m_val])

                margin, v_roi, v_n = tune_margin(p_val, y_all[m_val], cost_all[m_val])

                # ---- final fit on full train ----
                if family == "lightgbm":
                    pte = lgb_predict(
                        lgb_train(Xtr_full, m_all, y_all, cost_all, wtr_v, obj_kind,
                                  num_round, DIRECT_EV_BETA, 0.05, SEED),
                        Xte_full, m_te)
                elif family == "catboost":
                    pte = cb_predict(
                        cb_train(Xtr_full, m_all, y_all, cost_all, wtr_v, obj_kind,
                                 cb_iter, SEED),
                        Xte_full, m_te)
                else:
                    model = mlp_train(Xtr_full, m_all, y_all, cost_all, wtr_v, obj_kind,
                                      mlp_steps_final, 0.05, 0.05, DIRECT_EV_BETA, SEED)
                    pte = mlp_predict(model, Xte_full, m_te)

                edge_te = pte - cost_te
                sel = edge_te > margin
                test_out[f"p__{vname}"] = pte
                test_out[f"sel__{vname}"] = sel
                hp_scope["variants"][vname] = {
                    "objective": obj_kind, "alpha": alpha, "delta": delta,
                    "margin": float(margin), "val_roi": (None if v_roi is None else float(v_roi)),
                    "val_n": int(v_n),
                }
                log(f"    {vname}: margin={margin:.4f} val_roi={v_roi} val_n={v_n} test_sel={int(sel.sum())}")

            scope_dfs[sport] = test_out
            hyperparams[f"{fname}|{sport}"] = hp_scope

        pooled = pd.concat([scope_dfs["NBA"], scope_dfs["NFL"]], ignore_index=True)
        scope_dfs["POOLED"] = pooled
        fold_meta[fname] = {
            "train_seasons": fold["train"], "test_season": fold["test"],
            "test_min_date": str(pooled["date"].min()), "test_max_date": str(pooled["date"].max()),
            "gid_overlap_train_test": 0,
        }
        fold_eval_frames[fname] = scope_dfs

    # ---------------------------------------------------------------------------
    # Evaluate all fold/scope/variant cells
    # ---------------------------------------------------------------------------
    log("Evaluating OOS metrics and clustered bootstrap CIs...")
    PRIMARY = "unweighted_bce"

    for fold in FOLDS:
        fname = fold["name"]
        for scope in ["NBA", "NFL", "POOLED"]:
            df = fold_eval_frames[fname][scope].copy()
            dates_all = df["date"].to_numpy()
            gids_all = df["gid"].to_numpy()
            y_all = df["y"].to_numpy(float)
            pm_all = df["p_market"].to_numpy(float)
            cost_all = df["cost"].to_numpy(float)
            cost_maker_all = df["cost_maker"].to_numpy(float)
            prof_all = y_all - cost_all
            prof_maker_all = y_all - cost_maker_all

            all_dates, _, _ = daily_grid(dates_all, prof_all, np.ones_like(prof_all))

            variant_cache = {}
            # identify unweighted variant per family for pairing
            for family in ["lightgbm", "catboost", "mlp"]:
                base_v = f"{family}_{PRIMARY}"
                base_p = df[f"p__{base_v}"].to_numpy(float)
                base_sel = df[f"sel__{base_v}"].to_numpy(bool)
                base_profit_sel = np.where(base_sel, prof_all, 0.0)
                base_cost_sel = np.where(base_sel, cost_all, 0.0)

                for (fam2, obj_kind, alpha, delta) in variant_defs:
                    if fam2 != family:
                        continue
                    if family == "catboost" and obj_kind in ("direct_ev", "focal_boundary"):
                        continue
                    vname = f"{family}_{obj_kind}" + (f"_a{alpha}_d{delta}" if obj_kind == "boundary_bce" else "")
                    p = df[f"p__{vname}"].to_numpy(float)
                    sel = df[f"sel__{vname}"].to_numpy(bool)
                    prof_sel = np.where(sel, prof_all, 0.0)
                    cost_sel = np.where(sel, cost_all, 0.0)
                    prof_maker_sel = np.where(sel, prof_maker_all, 0.0)
                    cost_maker_sel = np.where(sel, cost_maker_all, 0.0)
                    n_sel = int(sel.sum())
                    denom = float(cost_sel.sum())
                    roi = float(prof_sel.sum() / denom) if denom > 0 else None
                    roi_pre = None
                    denom_pre = float((cost_all[sel]).sum()) if sel.any() else 0.0
                    if sel.any() and denom_pre > 0:
                        roi_pre = float((y_all[sel] - pm_all[sel]).sum() / denom_pre)
                    roi_maker = None
                    denom_maker = float(cost_maker_sel.sum())
                    if n_sel and denom_maker > 0:
                        roi_maker = float(prof_maker_sel.sum() / denom_maker)
                    hit = float(y_all[sel].mean()) if n_sel else None
                    brier_all = float(np.mean((p - y_all) ** 2))
                    ll_all = logloss(p, y_all)
                    brier_mkt = float(np.mean((pm_all - y_all) ** 2))
                    bm = boundary_mask(p, cost_all, 0.05)
                    bm_mkt = boundary_mask(pm_all, cost_all, 0.05)
                    brier_bdy = float(np.mean((p[bm] - y_all[bm]) ** 2)) if bm.any() else None
                    brier_bdy_mkt = float(np.mean((pm_all[bm] - y_all[bm]) ** 2)) if bm.any() else None
                    ece_all = ece(p, y_all)
                    ece_bdy = float(ece(p[bm], y_all[bm])) if bm.any() and bm.sum() >= 10 else None
                    ece_mkt = ece(pm_all, y_all)
                    # daily returns for sharpe (date-clustered)
                    d_idx, r_series, _kk = daily_returns(dates_all, prof_sel, cost_sel)
                    dmap = pd.Series(r_series, index=d_idx)
                    r_aligned = dmap.reindex(all_dates, fill_value=0.0).to_numpy(float)
                    sh = sharpe_point(r_aligned)

                    # bootstraps
                    rb_taker_d = roi_boot(prof_sel, cost_sel, dates_all, seed=SEED + 11)
                    rb_taker_g = roi_boot(prof_sel, cost_sel, gids_all, seed=SEED + 12)
                    rb_maker = roi_boot(prof_maker_sel, cost_maker_sel, dates_all, seed=SEED + 21)
                    # paired delta vs unweighted baseline (same family)
                    d_roi_d = roi_delta_boot(prof_sel, cost_sel, base_profit_sel, base_cost_sel,
                                             dates_all, seed=SEED + 13)
                    d_roi_g = roi_delta_boot(prof_sel, cost_sel, base_profit_sel, base_cost_sel,
                                             gids_all, seed=SEED + 14)
                    bd_brier = brier_delta_boot(p, base_p, y_all, dates_all, seed=SEED + 15)
                    bd_brier_g = brier_delta_boot(p, base_p, y_all, gids_all, seed=SEED + 16)
                    bd_ece_boot = None  # ECE diff not bootstrapped (pointwise)

                    rec = {
                        "fold": fname, "scope": scope, "family": family, "variant": vname,
                        "objective": obj_kind, "alpha": alpha, "delta": delta,
                        "n_test": int(len(df)), "n_selected": n_sel,
                        "selected_frac": float(n_sel / len(df)) if len(df) else None,
                        "hit_rate_selected": hit,
                        "roi_post_fee_taker": roi,
                        "roi_post_fee_taker_pre": roi_pre,
                        "roi_post_fee_maker": roi_maker,
                        "roi_ci_taker_date": rb_taker_d["ci"],
                        "roi_ci_taker_gid": rb_taker_g["ci"],
                        "p_roi_taker_le0_date": rb_taker_d["p_le0"],
                        "p_roi_taker_le0_gid": rb_taker_g["p_le0"],
                        "roi_ci_maker_date": rb_maker["ci"],
                        "sharpe": sh,
                        "brier_all": brier_all, "log_loss_all": ll_all,
                        "brier_market": brier_mkt, "log_loss_market": logloss(pm_all, y_all),
                        "brier_boundary": brier_bdy, "brier_boundary_market": brier_bdy_mkt,
                        "ece_all": ece_all, "ece_boundary": ece_bdy, "ece_market": ece_mkt,
                        "delta_roi_vs_unweighted_date": d_roi_d["ci"],
                        "delta_roi_vs_unweighted_gid": d_roi_g["ci"],
                        "p_delta_roi_vs_unweighted_date": d_roi_d["p_le0"],
                        "p_delta_roi_vs_unweighted_gid": d_roi_g["p_le0"],
                        "delta_brier_vs_unweighted_date": bd_brier["ci"],
                        "p_delta_brier_vs_unweighted_ge0_date": bd_brier["p_ge0"],
                        "delta_brier_vs_unweighted_gid": bd_brier_g["ci"],
                        "n_clusters_date": d_roi_d["n_clusters"],
                        "n_clusters_gid": d_roi_g["n_clusters"],
                    }
                    metric_rows.append(rec)
                    variant_cache[vname] = rec

                    tests.append({"id": f"{fname}|{scope}|{vname}|roi_taker_gt0",
                                  "fold": fname, "scope": scope, "family": family, "variant": vname,
                                  "metric": "roi_taker_gt0", "p": rb_taker_d["p_le0"]})
                    if obj_kind != PRIMARY:
                        tests.append({"id": f"{fname}|{scope}|{vname}|delta_roi_vs_unweighted",
                                      "fold": fname, "scope": scope, "family": family, "variant": vname,
                                      "metric": "delta_roi_vs_unweighted", "p": d_roi_d["p_le0"]})
                        tests.append({"id": f"{fname}|{scope}|{vname}|delta_brier_vs_unweighted",
                                      "fold": fname, "scope": scope, "family": family, "variant": vname,
                                      "metric": "delta_brier_vs_unweighted", "p": bd_brier["p_ge0"]})

    # multiplicity correction
    pvals = [t["p"] for t in tests]
    q_bh = bh_q(pvals)
    q_holm = holm_q(pvals)
    for t, qb, qh in zip(tests, q_bh, q_holm):
        t["q_bh"] = None if qb is None or (isinstance(qb, float) and math.isnan(qb)) else float(qb)
        t["q_holm"] = None if qh is None or (isinstance(qh, float) and math.isnan(qh)) else float(qh)

    # gate: boundary_bce vs unweighted_bce, post-fee taker ROI, paired date-clustered CI > 0,
    # BH q <= 0.05, boundary Brier/ECE non-degraded, in BOTH F1 and F2.
    gate = evaluate_gate(metric_rows, tests)
    log(f"GATE: deployable_fix={gate['deployable_fix']} verdict={gate['verdict']}")

    result = {
        "study": STUDY, "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "json_path": OUT_JSON.name,
        "data_info": data_info, "fold_meta": fold_meta,
        "fee_formula": {"taker": "ceil(0.07 * p * (1-p) * 100)/100",
                        "maker": "ceil(0.0175 * p * (1-p) * 100)/100"},
        "folds": FOLDS, "seed": SEED, "bootstrap_B": B,
        "objectives": {"a_unweighted_bce": "plain log-loss",
                       "b_direct_ev": f"direct fee-adjusted EV (beta={DIRECT_EV_BETA})",
                       "c_boundary_bce": f"w_i*BCE, w_i=1+alpha*exp(-fee_i/delta), alpha={ALPHA_GRID}, delta={DELTA_GRID}",
                       "d_focal_boundary": f"w_i*focal-BCE(gamma={FOCAL_GAMMA})"},
        "families": ["lightgbm", "catboost", "mlp"],
        "scopes": ["NBA", "NFL", "POOLED"],
        "threshold_margins": THRESH_MARGINS,
        "hyperparams": hyperparams,
        "results": metric_rows,
        "tests": tests,
        "multiplicity": {"n_tests": len(tests),
                         "n_bh_le_0.05": int(np.sum([1 for t in tests if t["q_bh"] is not None and t["q_bh"] <= 0.05])),
                         "n_holm_le_0.05": int(np.sum([1 for t in tests if t["q_holm"] is not None and t["q_holm"] <= 0.05])),
                         "min_p": float(np.min(pvals)) if pvals else None,
                         "min_q_bh": float(np.min(q_bh[np.isfinite(q_bh)])) if len(q_bh[np.isfinite(q_bh)]) else None,
                         "min_q_holm": float(np.min(q_holm[np.isfinite(q_holm)])) if len(q_holm[np.isfinite(q_holm)]) else None},
        "gate": gate,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(sanitize(result), f, indent=2)
    log(f"wrote {OUT_JSON}")

    write_md(result)
    n_bh = int(result["multiplicity"]["n_bh_le_0.05"])
    append_master(gate, n_bh, OUT_JSON.name, OUT_MD.name)
    log("done")

def daily_grid(dates, prof, cost):
    df = pd.DataFrame({"d": np.asarray(dates), "p": prof, "k": cost})
    g = df.groupby("d", sort=True).sum()
    return g.index.to_numpy(), (g["p"] / np.maximum(g["k"], 1e-12)).to_numpy(float), g["k"].to_numpy(float)

def daily_returns(dates, prof, cost):
    return daily_grid(dates, prof, cost)

def sharpe_point(r):
    if len(r) < 2:
        return None
    s = np.std(r, ddof=1)
    if s <= 1e-12:
        return None
    return float(np.sqrt(252.0) * np.mean(r) / s)

def evaluate_gate(metric_rows, tests):
    """DEPLOYABLE FIX: a boundary_bce variant beats unweighted_bce on taker ROI
    (paired date-clustered 95% CI lower > 0 AND BH q <= 0.05) with non-degraded
    boundary Brier/ECE, in BOTH F1 and F2."""
    by = {}
    for r in metric_rows:
        key = (r["fold"], r["scope"], r["family"])
        by.setdefault(key, {})[r["objective"]] = r

    by2 = {}
    for r in metric_rows:
        key = (r["fold"], r["scope"], r["family"], r["alpha"], r["delta"])
        by2.setdefault(key, []).append(r)

    passing = []
    details = []
    for (fold, scope, family, alpha, delta), cells in by2.items():
        if alpha is None or delta is None:
            continue  # boundary variants only
        # unweighted base for same fold/scope/family (alpha=None)
        base_key = (fold, scope, family, None, None)
        bases = by2.get(base_key, [])
        if not bases:
            continue
        base = bases[0]
        cand = None
        for c in cells:
            if c["objective"] == "boundary_bce" and c["alpha"] == alpha and c["delta"] == delta:
                cand = c
                break
        if cand is None:
            continue
        # paired delta vs unweighted (date-clustered)
        p = cand["p_delta_roi_vs_unweighted_date"]
        ci = cand["delta_roi_vs_unweighted_date"]
        ci_lo = ci[0] if ci and ci[0] is not None else None
        # find q_bh for this test
        q = None
        for t in tests:
            if (t["fold"] == fold and t["scope"] == scope and t["family"] == family
                    and t["variant"] == cand["variant"] and t["metric"] == "delta_roi_vs_unweighted"):
                q = t["q_bh"]
                break
        brier_nd = (cand["brier_boundary"] is not None and base["brier_boundary"] is not None
                    and cand["brier_boundary"] <= base["brier_boundary"])
        ece_nd = (cand["ece_boundary"] is not None and base["ece_boundary"] is not None
                  and cand["ece_boundary"] <= base["ece_boundary"])
        ci_pos = ci_lo is not None and ci_lo > 0
        sig = q is not None and q <= 0.05
        base_nondeg = (base["roi_post_fee_taker"] is not None
                       and int(float(base["n_selected"])) > 0)
        ok = base_nondeg and ci_pos and sig and brier_nd and ece_nd
        details.append({
            "fold": fold, "scope": scope, "family": family, "alpha": alpha, "delta": delta,
            "variant": cand["variant"], "roi_base": base["roi_post_fee_taker"],
            "roi_cand": cand["roi_post_fee_taker"],
            "delta_roi_ci_date": ci, "p_delta": p, "q_bh": q,
            "ci_lower_gt0": ci_pos, "bh_q_le_0.05": sig,
            "boundary_brier_base": base["brier_boundary"], "boundary_brier_cand": cand["brier_boundary"],
            "boundary_brier_non_degraded": brier_nd,
            "boundary_ece_base": base["ece_boundary"], "boundary_ece_cand": cand["ece_boundary"],
            "boundary_ece_non_degraded": ece_nd, "passes": bool(ok),
        })
        if ok:
            passing.append(details[-1])

    # require passing in BOTH folds (F1 and F2), for at least one variant, any scope/family
    folds_passing = set(d["fold"] for d in passing)
    deployable = ("F1" in folds_passing) and ("F2" in folds_passing) and len(passing) > 0
    verdict = "DEPLOYABLE FIX" if deployable else "NO EDGE"
    return {"deployable_fix": bool(deployable), "verdict": verdict,
            "passing_variants": passing, "all_candidates": details,
            "requirement": "paired date-clustered 95% CI lower>0 AND BH q<=0.05 AND boundary Brier/ECE non-degraded, in both F1 and F2"}

def fmt(x, nd=6):
    if x is None:
        return "None"
    return f"{float(x):.{nd}f}"

def ci_str(ci):
    if ci is None or ci[0] is None or ci[1] is None:
        return "[None, None]"
    return f"[{fmt(ci[0])}, {fmt(ci[1])}]"

def write_md(result):
    lines = []
    lines.append("# FBQ-271: Hybrid Proper-Scoring + Decision-Boundary Focal Weighting")
    lines.append("")
    lines.append(f"- Study: {result['study']}")
    lines.append(f"- Generated: {result['generated_at']}")
    lines.append(f"- Seed: {result['seed']}  Bootstrap B: {result['bootstrap_B']}")
    lines.append("")
    lines.append("## Data & fixed split")
    lines.append(f"- Panel rows: {result['data_info']['rows_panel']}  "
                 f"sports: {result['data_info']['by_sport']}")
    lines.append(f"- Seasons: {result['data_info']['by_season']}")
    lines.append(f"- Excluded dates: {result['data_info']['excluded_dates']}")
    lines.append("- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; zero gid overlap")
    lines.append("")
    lines.append("## Objectives")
    for k, v in result["objectives"].items():
        lines.append(f"- {k}: {v}")
    lines.append("- Families: LightGBM, CatBoost, residual-over-market-logit PyTorch MLP")
    lines.append("- Scopes: NBA, NFL, POOLED")
    lines.append("")
    lines.append("## Fee formula (exact Kalshi)")
    lines.append(f"- Taker: {result['fee_formula']['taker']}")
    lines.append(f"- Maker (stress): {result['fee_formula']['maker']}")
    lines.append("")
    lines.append("## Pass / Fail gate")
    g = result["gate"]
    lines.append(f"- Deployable fix: {g['deployable_fix']}")
    lines.append(f"- Verdict: **{g['verdict']}**")
    lines.append(f"- Requirement: {g['requirement']}")
    lines.append("")
    lines.append("### Boundary-weighted (c) vs unweighted (a) candidates")
    lines.append("| fold | scope | family | alpha | delta | ROI base | ROI cand | delta CI (date) | p_delta | q_bh | CI>0 | brier_bdy base | brier_bdy cand | brier_ND | ece_bdy base | ece_bdy cand | ece_ND | passes |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for d in g["all_candidates"]:
        lines.append("| " + " | ".join([
            d["fold"], d["scope"], d["family"], fmt(d["alpha"],2), fmt(d["delta"],3),
            fmt(d["roi_base"]), fmt(d["roi_cand"]), ci_str(d["delta_roi_ci_date"]),
            fmt(d["p_delta"]), fmt(d["q_bh"]), str(d["ci_lower_gt0"]),
            fmt(d["boundary_brier_base"]), fmt(d["boundary_brier_cand"]), str(d["boundary_brier_non_degraded"]),
            fmt(d["boundary_ece_base"]), fmt(d["boundary_ece_cand"]), str(d["boundary_ece_non_degraded"]),
            str(d["passes"]),
        ]))
    lines.append("")
    lines.append("## Multiplicity")
    m = result["multiplicity"]
    lines.append(f"- n_tests: {m['n_tests']}")
    lines.append(f"- BH q<=0.05: {m['n_bh_le_0.05']}  Holm q<=0.05: {m['n_holm_le_0.05']}")
    lines.append(f"- min_p: {fmt(m['min_p'])}  min_q_bh: {fmt(m['min_q_bh'])}  min_q_holm: {fmt(m['min_q_holm'])}")
    lines.append("")
    lines.append("## Top cells by post-fee taker ROI (pooled)")
    top = sorted([r for r in result["results"] if r["scope"] == "POOLED"],
                 key=lambda r: (r["roi_post_fee_taker"] is None, -(r["roi_post_fee_taker"] or -9)))
    lines.append("| fold | scope | family | variant | n_test | n_sel | ROI taker | ROI CI date | Brier | logLoss | ECE bdy |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in top[:15]:
        lines.append("| " + " | ".join([
            r["fold"], r["scope"], r["family"], r["variant"], str(r["n_test"]), str(r["n_selected"]),
            fmt(r["roi_post_fee_taker"]), ci_str(r["roi_ci_taker_date"]),
            fmt(r["brier_all"]), fmt(r["log_loss_all"]), fmt(r["ece_boundary"]),
        ]))
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- {result.get('json_path', OUT_JSON.name)}")
    lines.append(f"- {OUT_MD.name}")
    lines.append("- No SQLite opened, no prediction dumps retained, no bets/APIs/secrets/commits.")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    log(f"wrote {OUT_MD}")

def append_master(gate, n_bh, json_name, md_name):
    block = [
        "",
        f"## FBQ-271 - Hybrid proper-scoring + decision-boundary focal weighting (5-line summary)",
        "1. OOS metric: LightGBM / CatBoost / residual-over-market-logit MLP trained under 4 objectives "
        "(unweighted log-loss, FBQ-235 direct-EV, boundary-weighted log-loss alpha x delta grid, asymmetric focal-boundary) "
        "on the FBQ-235 NBA+NFL alt-rung panel, F1 (2023-24->2024-25) and F2 (2023-24..2024-25->2025-26), zero gid overlap, Nov 28-29 excluded.",
        "2. 95% CI / multiplicity: paired date- and gid-clustered bootstrap (B=1000) of post-fee taker ROI vs unweighted baseline; "
        f"BH q<=0.05 on {n_bh} tests; boundary Brier/ECE checked for non-degradation.",
        "3. Mechanism: boundary weight w_i=1+alpha*exp(-fee_i/delta) keeps global log-loss on all rows while adding capacity near the fee-adjusted decision boundary.",
        f"4. Verdict: **{gate['verdict']}**; deployable_fix={gate['deployable_fix']}.",
        f"5. Artifacts: `{json_name}`, `{md_name}` (no raw prediction dumps retained; no SQLite, bets, APIs, secrets, or commits).",
    ]
    with open(MASTER, "a") as f:
        f.write("\n".join(block) + "\n")
    log(f"appended summary to {MASTER}")

if __name__ == "__main__":
    main()
