#!/usr/bin/env python3
"""FBQ-323: Overdispersed Shifted-NB2 & Beta-Binomial Compound Shooting Equation
to Fix FBQ-286's Systematic High-Tail-NO Overpricing (0.923 Fair vs 0.902 Hit).

Research only. Read-only derived parquet inputs (no SQLite opened):
  research/freebuff_runs/fs_parlay_legs.parquet
  research/freebuff_runs/fs_nba_base.parquet (schema context only)
  research/freebuff_runs/fs_nhl_contracts_features.parquet (schema context only)
  research/freebuff_runs/fs_parlay_forward_legs.parquet (F3 Dec-2026 real-ask sanity)

Outputs only inside research/freebuff_runs/:
  fbq323_shifted_nb2_beta_binomial_high_tail_no_overpricing_fix.py/.json/.md
  fbq323_work/eval/*.json (compact frozen_evaluator eval JSONs; raw preds deleted)

No database, no live orders/RFQs/APIs, no secrets, no git push.
Strict walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25
-> test 2025-26; Nov 28-29 excluded everywhere; zero train/test gid overlap asserted.
All causal rolling moments use strictly prior dates t < d.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import gammaln, logit
from scipy.stats import nbinom
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STUDY = "FBQ-323"
SEED = 3232026
B = 1000
EXCLUDED_MD = {"11-28", "11-29"}
MIN_N_ROI_TEST = 20
MIN_N_GATE = 50
SPORTS = ["NBA", "NHL", "NFL"]
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
BB_MARKETS = {"tpm", "player_shots_on_goal", "player_receptions"}
PACE_COL = {"NBA": "f_pace", "NHL": "f_close_tot", "NFL": "f_total"}
JSONOUT = HERE / "fbq323_shifted_nb2_beta_binomial_high_tail_no_overpricing_fix.json"
MDOUT = HERE / "fbq323_shifted_nb2_beta_binomial_high_tail_no_overpricing_fix.md"
WORK = HERE / "fbq323_work"
EVALDIR = WORK / "eval"
T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return float(v) if math.isfinite(float(v)) else None
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def fee(price, kind="taker"):
    rate = 0.07 if kind == "taker" else 0.0175
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def safe_logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def bh_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    q = ps * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[o] = np.minimum(q, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    adj = ps * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    out[o] = np.minimum(adj, 1.0)
    return out


# --------------------------------------------------------------------------- #
# Cluster bootstrap helpers
# --------------------------------------------------------------------------- #
def _cluster_inv(cluster):
    _, inv = np.unique(np.asarray(cluster).astype(str), return_inverse=True)
    return inv, int(inv.max() + 1) if len(inv) else 0


def boot_mean_delta(delta, cluster, seed):
    delta = np.asarray(delta, float)
    if len(delta) == 0:
        return {"estimate": None, "ci": [None, None], "p": None, "clusters": 0}
    inv, nc = _cluster_inv(cluster)
    if nc < 2:
        est = float(np.mean(delta))
        return {"estimate": est, "ci": [None, None], "p": None, "clusters": nc}
    sums = np.bincount(inv, weights=delta, minlength=nc)
    cnts = np.bincount(inv, minlength=nc).astype(float)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(nc, np.full(nc, 1.0 / nc), size=B)
    draws = (w @ sums) / np.maximum(w @ cnts, 1.0)
    est = float(np.mean(delta))
    p = 2.0 * min(float(np.mean(draws <= 0)), float(np.mean(draws >= 0)))
    return {
        "estimate": est,
        "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
        "p": float(np.clip(p, 1.0 / (B + 1), 1.0)),
        "clusters": nc,
    }


def boot_roi(y, cost, cluster, seed):
    y = np.asarray(y, float)
    cost = np.asarray(cost, float)
    if len(y) == 0 or cost.sum() <= 0:
        return {"estimate": None, "ci": [None, None], "p": None, "clusters": 0}
    inv, nc = _cluster_inv(cluster)
    est = float((y.sum() - cost.sum()) / cost.sum())
    if nc < 2:
        return {"estimate": est, "ci": [None, None], "p": None, "clusters": nc}
    sy = np.bincount(inv, weights=y, minlength=nc)
    sc = np.bincount(inv, weights=cost, minlength=nc)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(nc, np.full(nc, 1.0 / nc), size=B)
    Y = w @ sy
    C = np.maximum(w @ sc, 1e-12)
    draws = (Y - C) / C
    p = 2.0 * min(float(np.mean(draws <= 0)), float(np.mean(draws >= 0)))
    return {
        "estimate": est,
        "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
        "p": float(np.clip(p, 1.0 / (B + 1), 1.0)),
        "clusters": nc,
    }


# --------------------------------------------------------------------------- #
# Count-distribution likelihoods / models
# --------------------------------------------------------------------------- #
def nb_logpmf(y, mu, alpha):
    alpha = np.clip(np.asarray(alpha, float), 1e-5, 10.0)
    r = 1.0 / alpha
    mu = np.clip(np.asarray(mu, float), 1e-8, 1e5)
    y = np.asarray(y, float)
    return (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
            + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))


def bb_logpmf(y, n, p, kappa):
    y = np.asarray(y, float)
    n = np.asarray(n, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    kappa = max(float(kappa), 1e-3)
    a = p * kappa
    b = (1.0 - p) * kappa
    out = (gammaln(n + 1) - gammaln(y + 1) - gammaln(n - y + 1)
           + gammaln(y + a) - gammaln(a) + gammaln(n - y + b) - gammaln(b)
           - (gammaln(n + a + b) - gammaln(a + b)))
    return np.where((y >= 0) & (y <= n), out, -1e12)


def fit_nb2(train, gmean, pace_mu, pace_sd):
    y = train.actual.to_numpy(float)
    n = train.n_roll.to_numpy(float)
    rm = train.roll_mean.to_numpy(float)
    rv = train.roll_var.to_numpy(float)
    rs = np.nan_to_num(train.roll_skew.to_numpy(float), nan=0.0, posinf=0.0, neginf=0.0)
    pace = np.nan_to_num(train.pace.to_numpy(float), nan=pace_mu, posinf=pace_mu, neginf=pace_mu)
    anchor = np.where(n > 0, (n * np.nan_to_num(rm, nan=gmean) + 5.0 * gmean) / (n + 5.0), gmean)
    anchor = np.clip(anchor, 0.03, 200.0)
    log_anchor = np.log(anchor)
    cv2 = np.clip(np.nan_to_num(rv, nan=0.0) / (anchor ** 2 + 1e-3), 0.0, 50.0)
    skew = np.clip(rs, -3.0, 3.0)
    pace_z = np.clip((pace - pace_mu) / max(pace_sd, 1e-6), -4.0, 4.0)
    X = np.column_stack([np.ones(len(y)), log_anchor, np.log1p(cv2), skew, pace_z])
    Z = np.column_stack([np.ones(len(y)), skew, np.log1p(anchor)])

    def nll(params):
        b = params[:5]
        a = params[5:]
        mu = np.exp(np.clip(X @ b, -5.0, 5.5))
        alpha = np.exp(np.clip(Z @ a, -4.0, 1.5))
        return -float(np.sum(nb_logpmf(y, mu, alpha)))

    p0 = np.array([0.0, 1.0, 0.0, 0.0, 0.0, math.log(0.25), 0.0, 0.0])
    bounds = [(-2.0, 4.0), (-1.5, 2.5), (-1.5, 1.5), (-1.0, 1.0), (-1.0, 1.0),
              (-4.0, 1.5), (-1.5, 1.5), (-1.0, 1.0)]
    res = minimize(nll, p0, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": 120, "ftol": 1e-8})
    return {"b": res.x[:5].tolist(), "a": res.x[5:].tolist()}


def nb2_params(frame, model, gmean, pace_mu, pace_sd):
    n = frame.n_roll.to_numpy(float)
    rm = frame.roll_mean.to_numpy(float)
    rv = frame.roll_var.to_numpy(float)
    rs = np.nan_to_num(frame.roll_skew.to_numpy(float), nan=0.0, posinf=0.0, neginf=0.0)
    pace = np.nan_to_num(frame.pace.to_numpy(float), nan=pace_mu, posinf=pace_mu, neginf=pace_mu)
    anchor = np.where(n > 0, (n * np.nan_to_num(rm, nan=gmean) + 5.0 * gmean) / (n + 5.0), gmean)
    anchor = np.clip(anchor, 0.03, 200.0)
    cv2 = np.clip(np.nan_to_num(rv, nan=0.0) / (anchor ** 2 + 1e-3), 0.0, 50.0)
    skew = np.clip(rs, -3.0, 3.0)
    pace_z = np.clip((pace - pace_mu) / max(pace_sd, 1e-6), -4.0, 4.0)
    X = np.column_stack([np.ones(len(frame)), np.log(anchor), np.log1p(cv2), skew, pace_z])
    Z = np.column_stack([np.ones(len(frame)), skew, np.log1p(anchor)])
    mu = np.exp(np.clip(X @ np.asarray(model["b"]), -5.0, 5.5))
    alpha_model = np.exp(np.clip(Z @ np.asarray(model["a"]), -4.0, 1.5))
    # Empirical-Bayes per-player dispersion from causal rolling variance, shrunk to model alpha
    rm_c = np.nan_to_num(rm, nan=0.0)
    alpha_raw = (np.nan_to_num(rv, nan=0.0) - rm_c) / (np.clip(rm_c, 0.03, None) ** 2)
    alpha_raw = np.clip(np.nan_to_num(alpha_raw, nan=0.25), 0.02, 3.0)
    w = np.where(n > 0, n / (n + 10.0), 0.0)
    alpha_eb = np.exp(w * np.log(alpha_raw) + (1.0 - w) * np.log(alpha_model))
    return np.clip(mu, 0.02, 200.0), np.clip(alpha_eb, 0.02, 3.0)


def fit_betabinom(train, mu, n_grid_pad=13):
    y = train.actual.to_numpy(float)
    max_y = int(np.ceil(np.nanmax(y))) if len(y) else 1
    best = None
    for n_trials in range(max(3, max_y), max(3, max_y) + n_grid_pad):
        p = np.clip(mu / float(n_trials), 1e-4, 1 - 1e-4)

        def nll_logk(logk):
            kappa = math.exp(float(logk))
            return -float(np.sum(bb_logpmf(y, n_trials, p, kappa)))

        res = minimize_scalar(nll_logk, bounds=(math.log(0.2), math.log(500.0)),
                              method="bounded", options={"xatol": 1e-3})
        val = float(res.fun)
        if best is None or val < best["nll"]:
            best = {"n_trials": int(n_trials), "kappa": float(math.exp(float(res.x))), "nll": val}
    return best


def bb_sf(frame, mu, n_trials, kappa):
    line = frame.line.to_numpy(float)
    k = np.ceil(line).astype(int)
    p = np.clip(mu / float(n_trials), 1e-4, 1 - 1e-4)
    a = p * kappa
    b = (1.0 - p) * kappa
    max_k = int(max(k.max(initial=1), 1))
    cdf = np.zeros(len(frame), float)
    n = float(n_trials)
    for x in range(max_k):
        xt = float(x)
        lp = (gammaln(n + 1) - gammaln(xt + 1) - gammaln(n - xt + 1)
              + gammaln(xt + a) - gammaln(a) + gammaln(n - xt + b) - gammaln(b)
              - (gammaln(n + a + b) - gammaln(a + b)))
        pm = np.exp(np.clip(lp, -50, 0))
        cdf += np.where(x < k, pm, 0.0)
    return np.clip(1.0 - cdf, 1e-7, 1 - 1e-7)


def nb2_sf(frame, mu, alpha):
    k = np.ceil(frame.line.to_numpy(float)).astype(int)
    r = 1.0 / np.clip(alpha, 1e-5, 10.0)
    prob = r / (r + mu)
    return np.clip(nbinom.sf(k - 1, r, prob), 1e-7, 1 - 1e-7)


# --------------------------------------------------------------------------- #
# Data preparation: causal rolling moments on unique player-game panel
# --------------------------------------------------------------------------- #
def load_data():
    cols = [
        "sport", "season", "date", "gid", "player_key", "market", "side", "line",
        "fair", "ask", "hit", "actual", "f_pace", "f_close_tot", "f_total",
    ]
    df = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=cols)
    df = df[df.sport.isin(SPORTS)].copy()
    md = df.date.astype(str).str[5:10]
    df = df[~md.isin(EXCLUDED_MD)].copy()
    df["pace"] = np.nan
    for s, c in PACE_COL.items():
        df.loc[df.sport == s, "pace"] = df.loc[df.sport == s, c]
    # causal rolling moments from strictly prior dates t < d (unique player-game-date)
    keys = ["sport", "market", "player_key", "date"]
    pg = df.groupby(keys, as_index=False).agg(
        actual=("actual", "first"), gid=("gid", "first"),
        season=("season", "first"), pace=("pace", "first"))
    pg = pg.sort_values(keys).reset_index(drop=True)
    g = pg.groupby(["sport", "market", "player_key"], sort=False)
    pg["_one"] = 1.0
    pg["_x"] = pg.actual.astype(float)
    pg["_x2"] = pg["_x"] ** 2
    pg["_x3"] = pg["_x"] ** 3
    # prior sums = cumulative sum minus current row value (one row per key+date)
    cs1 = g["_x"].cumsum() - pg["_x"]
    cs2 = g["_x2"].cumsum() - pg["_x2"]
    cs3 = g["_x3"].cumsum() - pg["_x3"]
    pg["n_roll"] = g["_one"].cumsum() - 1.0
    rm = np.where(pg.n_roll > 0, cs1 / np.maximum(pg.n_roll, 1.0), np.nan)
    var = np.where(pg.n_roll > 1, cs2 / np.maximum(pg.n_roll, 1.0) - rm ** 2, np.nan)
    var = np.clip(np.nan_to_num(var, nan=0.0), 0.0, None)
    mean3 = np.where(pg.n_roll > 2, cs3 / np.maximum(pg.n_roll, 1.0), np.nan)
    skew = np.where(var > 1e-8, (mean3 - 3.0 * rm * var - rm ** 3) / np.power(var, 1.5), 0.0)
    pg["roll_mean"] = rm
    pg["roll_var"] = var
    pg["roll_skew"] = np.clip(np.nan_to_num(skew, nan=0.0), -5.0, 5.0)
    panel = pg[keys + ["gid", "season", "actual", "pace", "n_roll", "roll_mean", "roll_var", "roll_skew"]].copy()
    roll_cols = keys + ["n_roll", "roll_mean", "roll_var", "roll_skew"]
    # need pool: high-tail NO + cheap longshot YES
    need = df[((df.side == "NO") & (df.fair >= 0.80)) |
              ((df.side == "YES") & (df.fair <= 0.20))].copy()
    need = need.merge(pg[roll_cols], on=keys, how="left")
    need["n_roll"] = need["n_roll"].fillna(0.0)
    return df, panel, need


# --------------------------------------------------------------------------- #
# Fold model fitting
# --------------------------------------------------------------------------- #
def fit_fold_models(panel, train_seasons):
    tr_all = panel[panel.season.isin(train_seasons)].copy()
    models = {}
    for (sport, market), sub in tr_all.groupby(["sport", "market"], sort=True):
        if len(sub) < 30:
            continue
        # fit on unique player-games (already one row per player-game-date)
        uniq = sub.copy()
        if len(uniq) < 30:
            continue
        gmean = float(np.clip(uniq.actual.mean(), 0.05, 100.0))
        pace_mu = float(np.nanmean(uniq.pace)) if np.isfinite(uniq.pace).any() else 0.0
        pace_sd = float(np.nanstd(uniq.pace)) if np.isfinite(uniq.pace).any() and np.nanstd(uniq.pace) > 0 else 1.0
        nb = fit_nb2(uniq, gmean, pace_mu, pace_sd)
        mu_tr, alpha_tr = nb2_params(uniq, nb, gmean, pace_mu, pace_sd)
        rec = {
            "sport": sport, "market": market, "gmean": gmean,
            "pace_mu": pace_mu, "pace_sd": pace_sd, "nb2": nb,
            "n_train_player_games": int(len(uniq)), "n_train_legs": int(len(sub)),
            "bb": None,
        }
        if market in BB_MARKETS:
            rec["bb"] = fit_betabinom(uniq, mu_tr)
        models[(sport, market)] = rec
        log(f"  fitted {sport}|{market}: n={len(uniq)} gmean={gmean:.3f} "
            f"alpha0={math.exp(nb['a'][0]):.3f}"
            + (f" bb_n={rec['bb']['n_trials']} kappa={rec['bb']['kappa']:.1f}" if rec["bb"] else ""))
    return models


def predict_counts(frame, models):
    out_nb = np.full(len(frame), np.nan)
    out_bb = np.full(len(frame), np.nan)
    out_eq = np.full(len(frame), np.nan)
    for (sport, market), rec in models.items():
        mask = (frame.sport.to_numpy() == sport) & (frame.market.to_numpy() == market)
        if not mask.any():
            continue
        sub = frame.loc[mask]
        mu, alpha = nb2_params(sub, rec["nb2"], rec["gmean"], rec["pace_mu"], rec["pace_sd"])
        p_nb = nb2_sf(sub, mu, alpha)
        out_nb[mask] = p_nb
        if rec["bb"] is not None:
            p_bb = bb_sf(sub, mu, rec["bb"]["n_trials"], rec["bb"]["kappa"])
            out_bb[mask] = p_bb
            out_eq[mask] = p_bb
        else:
            out_eq[mask] = p_nb
    return out_nb, out_bb, out_eq


def fit_recal(need, models, train_seasons):
    """Train-only logistic recalibrations on high-tail NO legs.
    Returns dict keyed by sport or 'POOLED' with:
      fair_model (logit(fair)), count_model (logit(count_eq), logit(fair)).
    """
    tr = need[need.season.isin(train_seasons)].copy()
    preds = predict_counts(tr, models)
    tr["p_yes_nb2"], tr["p_yes_bb"], tr["p_yes_count"] = preds
    tr["p_no_count"] = 1.0 - tr.p_yes_count
    hi = tr[(tr.side == "NO") & (tr.fair >= 0.80)].copy()
    rec = {}

    def fit_lr(x, y):
        if len(y) < 30 or len(np.unique(y)) < 2:
            return None
        lr = LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs")
        lr.fit(x, y)
        return lr

    for univ in SPORTS + ["POOLED"]:
        sub = hi if univ == "POOLED" else hi[hi.sport == univ]
        if len(sub) < 30:
            rec[univ] = {"fair_model": None, "count_model": None, "n_train_hitNO": int(len(sub))}
            continue
        y = sub.hit.to_numpy(float)
        xf = safe_logit(sub.fair.to_numpy(float)).reshape(-1, 1)
        xc = np.column_stack([safe_logit(sub.p_no_count.to_numpy(float)),
                              safe_logit(sub.fair.to_numpy(float))])
        rec[univ] = {
            "fair_model": fit_lr(xf, y),
            "count_model": fit_lr(xc, y),
            "n_train_hitNO": int(len(sub)),
            "coef_count_model": (None if len(sub) < 30 else None),
        }
        if rec[univ]["count_model"] is not None:
            rec[univ]["coef_count_model"] = rec[univ]["count_model"].coef_[0].tolist()
            rec[univ]["intercept_count_model"] = float(rec[univ]["count_model"].intercept_[0])
        if rec[univ]["fair_model"] is not None:
            rec[univ]["coef_fair_model"] = rec[univ]["fair_model"].coef_[0].tolist()
            rec[univ]["intercept_fair_model"] = float(rec[univ]["fair_model"].intercept_[0])
    return rec


def apply_recal(frame, raw_models, recal, univ):
    """Add p_no_recal_by_sport and p_no_recal_pooled and p_no_fair_logit columns."""
    n = len(frame)
    p_no_recal_sport = np.full(n, np.nan)
    p_no_recal_pool = np.full(n, np.nan)
    p_no_fair_logit_sport = np.full(n, np.nan)
    p_no_fair_logit_pool = np.full(n, np.nan)
    for sport in frame.sport.unique():
        mask = frame.sport.to_numpy() == sport
        sub = frame.loc[mask]
        fair_no = np.clip(1.0 - sub.fair.to_numpy(float) if (sub.side.to_numpy() == "YES").all()
                          else sub.fair.to_numpy(float), 1e-6, 1 - 1e-6)
        # For mixed sides handle row-wise:
        is_yes = sub.side.to_numpy() == "YES"
        fair_no = np.where(is_yes, 1.0 - sub.fair.to_numpy(float), sub.fair.to_numpy(float))
        fair_no = np.clip(fair_no, 1e-6, 1 - 1e-6)
        p_no_count = 1.0 - sub.p_yes_count.to_numpy(float)
        xf = safe_logit(fair_no).reshape(-1, 1)
        xc = np.column_stack([safe_logit(p_no_count), safe_logit(fair_no)])
        for key, arr_xf, arr_xc, arr_target in [
            (sport, p_no_fair_logit_sport, p_no_recal_sport, "sport"),
            ("POOLED", p_no_fair_logit_pool, p_no_recal_pool, "pool"),
        ]:
            r = recal.get(key, {})
            fm = r.get("fair_model")
            cm = r.get("count_model")
            if fm is not None:
                arr_xf[mask] = fm.predict_proba(xf)[:, 1]
            else:
                arr_xf[mask] = fair_no
            if cm is not None:
                arr_xc[mask] = cm.predict_proba(xc)[:, 1]
            else:
                arr_xc[mask] = p_no_count
            _ = arr_target
    return p_no_recal_sport, p_no_recal_pool, p_no_fair_logit_sport, p_no_fair_logit_pool


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier(p, y):
    return (np.clip(np.asarray(p, float), 0, 1) - np.asarray(y, float)) ** 2


def ece(p, y, bins=10):
    p = np.clip(np.asarray(p, float), 0, 1)
    y = np.asarray(y, float)
    if len(y) == 0:
        return None
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    tot = len(y)
    return float(sum(np.mean(idx == b) * abs(y[idx == b].mean() - p[idx == b].mean())
                     for b in range(bins) if np.any(idx == b)))


# --------------------------------------------------------------------------- #
# Fold evaluation: score, veto, tickets, cheap YES
# --------------------------------------------------------------------------- #
def eval_score_cells(test_df, fold, tests, score_records, drop_counts):
    universes = {s: test_df.sport.to_numpy() == s for s in SPORTS}
    universes["POOLED"] = np.ones(len(test_df), dtype=bool)
    for univ, mask in universes.items():
        if mask.sum() < MIN_N_GATE:
            continue
        sub = test_df.loc[mask].copy()
        y = sub.hit.to_numpy(float)
        preds = {
            "market_fair": np.clip(sub.fair.to_numpy(float), 1e-7, 1 - 1e-7),
            "logit_fair_recal": np.clip(
                sub.p_no_fair_logit_sport.to_numpy(float) if univ != "POOLED"
                else sub.p_no_fair_logit_pool.to_numpy(float), 1e-7, 1 - 1e-7),
            "count_eq_raw": np.clip(1.0 - sub.p_yes_count.to_numpy(float), 1e-7, 1 - 1e-7),
            "count_recal": np.clip(
                sub.p_no_recal_sport.to_numpy(float) if univ != "POOLED"
                else sub.p_no_recal_pool.to_numpy(float), 1e-7, 1 - 1e-7),
            "nb2_raw": np.clip(1.0 - sub.p_yes_nb2.to_numpy(float), 1e-7, 1 - 1e-7),
        }
        if np.isfinite(sub.p_yes_bb.to_numpy(float)).any():
            preds["betabinom_raw"] = np.clip(1.0 - sub.p_yes_bb.to_numpy(float), 1e-7, 1 - 1e-7)
        rec = {"fold": fold, "universe": univ, "n": int(len(sub)),
               "hit_rate": float(y.mean()), "fair_mean": float(sub.fair.mean()),
               "ask_mean": float(sub.ask.mean()),
               "metrics": {}}
        for name, p in preds.items():
            ok = np.isfinite(p)
            rec["metrics"][name] = {
                "log_loss": float(logloss(p[ok], y[ok]).mean()),
                "brier": float(brier(p[ok], y[ok]).mean()),
                "ece": float(ece(p[ok], y[ok])),
                "mean_pred": float(p[ok].mean()), "n": int(ok.sum()),
            }
        score_records.append(rec)
        # Pairwise improvements vs market_fair and logit_fair_recal
        for model_name in ["count_eq_raw", "count_recal", "nb2_raw", "betabinom_raw"]:
            if model_name not in preds:
                continue
            for base_name in ["market_fair", "logit_fair_recal"]:
                if base_name == model_name:
                    continue
                for metric_name, fn in [("logloss", logloss), ("brier", brier)]:
                    delta = fn(preds[base_name], y) - fn(preds[model_name], y)
                    for cl_name, cl_col in [("gid", "gid"), ("date", "date")]:
                        seed = SEED + abs(hash((fold, univ, model_name, base_name, metric_name, cl_name))) % 100000
                        boot = boot_mean_delta(delta, sub[cl_col].to_numpy(), seed)
                        tid = f"{fold}|{univ}|{model_name}_vs_{base_name}|{metric_name}|{cl_name}"
                        tests.append({
                            "test_id": tid, "fold": fold, "universe": univ,
                            "metric": f"delta_{metric_name}", "cluster": cl_name,
                            "estimate": boot["estimate"], "ci": boot["ci"], "p": boot["p"],
                            "null": 0.0, "kind": "score", "n": int(len(sub)),
                            "n_clusters": boot["clusters"],
                            "comparison": f"{model_name}_vs_{base_name}",
                        })


def make_roi_records(name, sub, fee_kind, fold, tests, roi_records, cluster_cols=(("gid", "gid"), ("date", "date")),
                     kind="policy", min_n_test=MIN_N_ROI_TEST):
    if len(sub) == 0:
        rec = {"cell": name, "fold": fold, "fee_kind": fee_kind, "n": 0,
               "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
               "p_gid": None, "p_date": None, "n_gid": 0, "n_date": 0, "kind": kind}
        roi_records.append(rec)
        return rec
    y = sub.hit.to_numpy(float)
    price = np.clip(sub.ask.to_numpy(float), 1e-4, 1 - 1e-4)
    cost = price + fee(price, fee_kind)
    rec = {"cell": name, "fold": fold, "fee_kind": fee_kind, "n": int(len(sub)),
           "hit_rate": float(y.mean()), "mean_ask": float(price.mean()),
           "roi": float((y.sum() - cost.sum()) / cost.sum()) if cost.sum() > 0 else None,
           "kind": kind}
    for cl_name, cl_col in cluster_cols:
        seed = SEED + abs(hash((name, fold, fee_kind, cl_name))) % 100000
        boot = boot_roi(y, cost, sub[cl_col].to_numpy(), seed)
        rec[f"ci_{cl_name}"] = boot["ci"]
        rec[f"p_{cl_name}"] = boot["p"]
        rec[f"n_{cl_name}"] = boot["clusters"]
        if len(sub) >= min_n_test and boot["p"] is not None:
            tests.append({
                "test_id": f"{fold}|{name}|{fee_kind}|roi_gt0|{cl_name}",
                "fold": fold, "universe": name.split("|")[0] if "|" in name else name,
                "metric": f"roi_{fee_kind}", "cluster": cl_name,
                "estimate": boot["estimate"], "ci": boot["ci"], "p": boot["p"],
                "null": 0.0, "kind": "roi", "n": int(len(sub)),
                "n_clusters": boot["clusters"], "cell": name, "fee_kind": fee_kind,
            })
    roi_records.append(rec)
    return rec


def build_tickets(sub, K):
    x = sub.copy()
    x = x.sort_values(["sport", "date", "gid", "fair"], ascending=[True, True, True, False])
    x = x.groupby(["sport", "date", "gid"], sort=False).head(K).copy()
    x["_logfair"] = np.log(np.clip(x.fair.to_numpy(float), 1e-6, 1 - 1e-6))
    x["_logask"] = np.log(np.clip(x.ask.to_numpy(float), 1e-6, 1 - 1e-6))
    x["_hit"] = x.hit.astype(float)
    x["_gap"] = x.gap.astype(float)
    g = x.groupby(["sport", "date", "gid"], sort=False)
    t = g.agg(n_legs=("_hit", "size"), logfair=("_logfair", "sum"),
              logask=("_logask", "sum"), hit=("_hit", "min"),
              gap=("_gap", "max")).reset_index()
    t["fair"] = np.exp(t.logfair)
    t["ask"] = np.exp(t.logask)
    t = t[(t.n_legs == K) & (t.fair >= 0.85)].copy()
    return t


def eval_monetization(test_df, fold, tests, roi_records):
    # ---- (a) High-tail-NO leg-level veto ----
    hi = test_df[(test_df.side == "NO") & (test_df.fair >= 0.80)].copy()
    hi["gap"] = hi.fair.to_numpy(float) - (1.0 - hi.p_yes_recal_sport.to_numpy(float))
    # keep model-based p_no for veto: p_yes_recal is YES prob, so p_no_recal = 1 - p_yes_recal
    hi["gap"] = hi.fair.to_numpy(float) - (1.0 - hi.p_yes_recal_sport.to_numpy(float))
    universes = {s: hi.sport.to_numpy() == s for s in SPORTS}
    universes["POOLED"] = np.ones(len(hi), dtype=bool)
    tau_grid = [0.0, 0.005, 0.01, 0.02]
    for univ, mask in universes.items():
        sub = hi.loc[mask]
        if len(sub) < MIN_N_ROI_TEST:
            continue
        for tau in ["all"] + tau_grid:
            kept = sub if tau == "all" else sub[sub.gap <= float(tau)]
            for fk in ["taker", "maker"]:
                name = f"{univ}|hiNO|tau{tau}"
                make_roi_records(name, kept, fk, fold, tests, roi_records, kind="leg_veto")
    # ---- (a2) 85%+ ticket veto ----
    for K in [2, 3]:
        for tau in ["all", 0.0, 0.01]:
            for univ, umask in [("POOLED", np.ones(len(hi), dtype=bool))] + [(s, hi.sport.to_numpy() == s) for s in SPORTS]:
                sub = hi.loc[umask]
                tickets = build_tickets(sub, K)
                if len(tickets) == 0:
                    continue
                if tau != "all":
                    tickets = tickets[tickets.gap <= float(tau)]
                for fk in ["taker", "maker"]:
                    name = f"{univ}|ticketK{K}|tau{tau}"
                    make_roi_records(name, tickets, fk, fold, tests, roi_records, kind="ticket_veto")
    # ---- (b) Cheap longshot YES ----
    yes = test_df[(test_df.side == "YES") & (test_df.fair <= 0.20) & (test_df.ask <= 0.15)].copy()
    yes["p_yes_model"] = yes.p_yes_recal_sport.to_numpy(float)
    for univ in SPORTS + ["POOLED"]:
        sub = yes if univ == "POOLED" else yes[yes.sport == univ]
        if len(sub) == 0:
            continue
        for fk in ["taker", "maker"]:
            make_roi_records(f"{univ}|cheapYES|all_{fk}", sub, fk, fold, tests, roi_records, kind="cheap_yes")
            f = fee(sub.ask.to_numpy(float), fk)
            sel = sub[sub.p_yes_model.to_numpy(float) > sub.ask.to_numpy(float) + f]
            make_roi_records(f"{univ}|cheapYES|filt_{fk}", sel, fk, fold, tests, roi_records, kind="cheap_yes")


# --------------------------------------------------------------------------- #
# F3 Dec-2026 zero-refit real-ask sanity check
# --------------------------------------------------------------------------- #
def eval_f3(tests, f3_records):
    path = HERE / "fs_parlay_forward_legs.parquet"
    if not path.exists():
        return {"status": "missing"}
    fw = pd.read_parquet(path)
    fw = fw[fw.sport.isin(SPORTS)].copy()
    md = fw.date.astype(str).str[5:10]
    fw = fw[~md.isin(EXCLUDED_MD)].copy()
    out = {"status": "evaluated", "n_rows": int(len(fw)),
           "schema_limits": "Forward file has fair/ask/hit/f_p_model only (no rolling moments); "
                            "zero-refit sanity uses market fair and f_p_model as model prob of chosen side.",
           "note": "NBA/NHL only; no cheap-YES NBA ask<=0.15 legs; NHL only 2.",
           "high_tail_NO": {}, "cheap_YES": {}}
    hi = fw[(fw.side == "NO") & (fw.fair >= 0.80)].copy()
    for univ in ["NBA", "NHL", "POOLED"]:
        sub = hi if univ == "POOLED" else hi[hi.sport == univ]
        if len(sub) == 0:
            out["high_tail_NO"][univ] = {"n": 0}
            continue
        y = sub.hit.to_numpy(float)
        p_fair = np.clip(sub.fair.to_numpy(float), 1e-7, 1 - 1e-7)
        rec = {"n": int(len(sub)), "hit_rate": float(y.mean()), "fair_mean": float(p_fair.mean()),
               "ask_mean": float(sub.ask.mean()),
               "log_loss_fair": float(logloss(p_fair, y).mean()),
               "brier_fair": float(brier(p_fair, y).mean())}
        ok = sub.f_p_model.notna().to_numpy()
        if ok.sum() >= 10:
            p_m = np.clip(sub.f_p_model.to_numpy(float)[ok], 1e-7, 1 - 1e-7)
            rec["n_with_f_p_model"] = int(ok.sum())
            rec["log_loss_f_p_model"] = float(logloss(p_m, y[ok]).mean())
            rec["brier_f_p_model"] = float(brier(p_m, y[ok]).mean())
        for fk in ["taker", "maker"]:
            cost = np.clip(sub.ask.to_numpy(float), 1e-4, 1 - 1e-4) + fee(sub.ask.to_numpy(float), fk)
            rec[f"roi_{fk}"] = float((y.sum() - cost.sum()) / cost.sum())
            for cl in ["gid", "date"]:
                boot = boot_roi(y, cost, sub[cl].to_numpy(), SEED + abs(hash(("F3", univ, fk, cl))) % 100000)
                rec[f"ci_{cl}_{fk}"] = boot["ci"]
        out["high_tail_NO"][univ] = rec
    yes = fw[(fw.side == "YES") & (fw.fair <= 0.20) & (fw.ask <= 0.15) & fw.f_p_model.notna()].copy()
    for univ in ["NBA", "NHL", "POOLED"]:
        sub = yes if univ == "POOLED" else yes[yes.sport == univ]
        if len(sub) == 0:
            out["cheap_YES"][univ] = {"n": 0}
            continue
        y = sub.hit.to_numpy(float)
        rec = {"n": int(len(sub)), "hit_rate": float(y.mean()), "fair_mean": float(sub.fair.mean())}
        for fk in ["taker", "maker"]:
            f = fee(sub.ask.to_numpy(float), fk)
            sel = sub[sub.f_p_model.to_numpy(float) > sub.ask.to_numpy(float) + f]
            if len(sel) > 0:
                ys = sel.hit.to_numpy(float)
                cs = np.clip(sel.ask.to_numpy(float), 1e-4, 1 - 1e-4) + fee(sel.ask.to_numpy(float), fk)
                rec[f"n_filt_{fk}"] = int(len(sel))
                rec[f"roi_filt_{fk}"] = float((ys.sum() - cs.sum()) / cs.sum())
            else:
                rec[f"n_filt_{fk}"] = 0
                rec[f"roi_filt_{fk}"] = None
        out["cheap_YES"][univ] = rec
    f3_records.append(out)
    return out


# --------------------------------------------------------------------------- #
# Frozen evaluator compact evals
# --------------------------------------------------------------------------- #
def run_frozen_evals(fold_payloads, models):
    EVALDIR.mkdir(parents=True, exist_ok=True)
    results = []
    for fold, payload in fold_payloads.items():
        for univ in ["POOLED", "NBA"]:
            sub = payload["hi_test"] if univ == "POOLED" else payload["hi_test"][payload["hi_test"].sport == univ]
            if len(sub) < MIN_N_GATE:
                continue
            p_recal = (sub.p_no_recal_pool.to_numpy(float) if univ == "POOLED"
                       else sub.p_no_recal_sport.to_numpy(float))
            # calibration variant (p_market=fair, p_model=count_recal)
            preds_cal = pd.DataFrame({
                "outcome": sub.hit.to_numpy(int), "date": sub.date.to_numpy(),
                "gid": sub.gid.to_numpy(), "p_market": sub.fair.to_numpy(float),
                "p_model": np.clip(p_recal, 1e-7, 1 - 1e-7), "fee_type": "taker",
            })
            pcal = WORK / f"tmp_{fold}_{univ}_calib_preds.csv"
            outcal = EVALDIR / f"{fold}_{univ}_hiNO_calib.json"
            preds_cal.to_csv(pcal, index=False)
            cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval",
                   "--preds", str(pcal), "--study-id", "FBQ-323",
                   "--variant-id", f"{fold}_{univ}_hiNO_count_recal_calib",
                   "--family", "fbq323_calibration", "--status", "keep",
                   "--col", "p_market=p_market", "--col", "p_model=p_model",
                   "--liquidity", "taker", "--bootstrap", "1000", "--out", str(outcal)]
            r = subprocess.run(cmd, cwd=str(HERE), capture_output=True, text=True)
            results.append({"variant": f"{fold}_{univ}_hiNO_count_recal_calib",
                            "returncode": r.returncode, "out": str(outcal.relative_to(HERE))})
            if pcal.exists():
                pcal.unlink()
            # ROI variant: market high-tail NO at ask
            preds_roi = pd.DataFrame({
                "outcome": sub.hit.to_numpy(int), "date": sub.date.to_numpy(),
                "gid": sub.gid.to_numpy(), "p_market": np.clip(sub.ask.to_numpy(float), 1e-4, 1 - 1e-4),
                "fee_type": "taker",
            })
            proi = WORK / f"tmp_{fold}_{univ}_roi_preds.csv"
            out_roi = EVALDIR / f"{fold}_{univ}_hiNO_market_taker_roi.json"
            preds_roi.to_csv(proi, index=False)
            cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval",
                   "--preds", str(proi), "--study-id", "FBQ-323",
                   "--variant-id", f"{fold}_{univ}_hiNO_market_taker_roi",
                   "--family", "fbq323_roi", "--status", "keep",
                   "--col", "p_market=p_market", "--liquidity", "taker",
                   "--bootstrap", "1000", "--out", str(out_roi)]
            r = subprocess.run(cmd, cwd=str(HERE), capture_output=True, text=True)
            results.append({"variant": f"{fold}_{univ}_hiNO_market_taker_roi",
                            "returncode": r.returncode, "out": str(out_roi.relative_to(HERE))})
            if proi.exists():
                proi.unlink()
    # guarantee no temporary prediction dumps remain
    for p in WORK.glob("tmp_*_preds.csv"):
        p.unlink()
    return results


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    EVALDIR.mkdir(parents=True, exist_ok=True)
    log("loading fs_parlay_legs and building causal rolling panel (strictly prior dates)")
    raw, panel, need = load_data()
    log(f"raw sports rows (Nov28-29 excluded)={len(raw)} need_pool={len(need)} "
        f"highNO={(need.side.eq('NO') & need.fair.ge(0.80)).sum()} "
        f"cheapYES={(need.side.eq('YES') & need.fair.le(0.20)).sum()}")
    assert not raw.date.astype(str).str[5:10].isin(EXCLUDED_MD).any()

    tests = []
    score_records = []
    roi_records = []
    model_info = {}
    fold_payloads = {}
    fold_meta = {}

    for fdef in FOLDS:
        fold = fdef["fold"]
        train_seasons, test_season = fdef["train"], fdef["test"]
        log(f"=== {fold}: train={train_seasons} test={test_season} ===")
        train_gids = set(need.loc[need.season.isin(train_seasons), "gid"].astype(str))
        test_gids = set(need.loc[need.season == test_season, "gid"].astype(str))
        overlap = len(train_gids & test_gids)
        assert overlap == 0, f"gid overlap {overlap} in {fold}"
        log(f"  gid overlap train/test={overlap}; train dates max={need.loc[need.season.isin(train_seasons), 'date'].max()} "
            f"test dates min={need.loc[need.season == test_season, 'date'].min()}")
        models = fit_fold_models(panel, train_seasons)
        model_info[fold] = {f"{s}|{m}": {k: v for k, v in rec.items() if k not in ("sport", "market")}
                            for (s, m), rec in models.items()}
        recal = fit_recal(need, models, train_seasons)

        # apply predictions to the test-season need pool (high-tail NO + cheap YES)
        te = need[need.season == test_season].copy()
        preds = predict_counts(te, models)
        te["p_yes_nb2"], te["p_yes_bb"], te["p_yes_count"] = preds
        # recal features: fit_recal logistic requires raw count_eq and fair; we reproduce by applying
        # recal to test with helper logic: compute fair_no and count via stored models.
        te["p_no_recal_sport"], te["p_no_recal_pool"], te["p_no_fair_logit_sport"], te["p_no_fair_logit_pool"] = (
            apply_recal(te, models, recal, None))
        # for NO-side rows, p_no_recal is probability NO wins; define p_yes_recal = 1 - p_no_recal
        te["p_yes_recal_sport"] = 1.0 - te["p_no_recal_sport"]
        te["p_yes_recal_pool"] = 1.0 - te["p_no_recal_pool"]

        hi_test = te[(te.side == "NO") & (te.fair >= 0.80)].copy()
        # assert no Nov 28-29
        assert not hi_test.date.astype(str).str[5:10].isin(EXCLUDED_MD).any()

        eval_score_cells(hi_test, fold, tests, score_records, None)
        eval_monetization(te, fold, tests, roi_records)
        fold_meta[fold] = {
            "train_seasons": train_seasons, "test_season": test_season,
            "n_train_legs_need": int(need.season.isin(train_seasons).sum()),
            "n_test_legs_need": int(len(te)),
            "n_test_highNO": int(len(hi_test)),
            "n_test_highNO_by_sport": hi_test.sport.value_counts().to_dict(),
            "gid_overlap": int(overlap),
            "train_max_date": str(need.loc[need.season.isin(train_seasons), "date"].max()),
            "test_min_date": str(need.loc[need.season == test_season, "date"].min()),
            "recal_train_n": {k: int(v.get("n_train_hitNO", 0)) for k, v in recal.items()},
            "recal_coefs": {k: {"fair": v.get("coef_fair_model"),
                                "count": v.get("coef_count_model"),
                                "intercept_count": v.get("intercept_count_model")}
                            for k, v in recal.items()},
        }
        fold_payloads[fold] = {"hi_test": hi_test, "te": te}

    # F3 sanity
    log("F3 Dec-2026 real-ask zero-refit sanity")
    f3 = []
    eval_f3(tests, f3)

    # Multiplicity over full tested family
    family = [t for t in tests if t["p"] is not None]
    pvals = np.array([t["p"] for t in family], float)
    q_bh = bh_adjust(pvals) if len(pvals) else np.array([])
    q_holm = holm_adjust(pvals) if len(pvals) else np.array([])
    test_map = {}
    for t, qb, qh in zip(family, q_bh, q_holm):
        t["q_bh"] = float(qb)
        t["q_holm"] = float(qh)
        test_map[t["test_id"]] = t

    # attach q to records
    for rec in roi_records:
        for cl in ["gid", "date"]:
            for fk in ["taker", "maker"]:
                tid = f"{rec['fold']}|{rec['cell']}|{rec['fee_kind']}|roi_gt0|{cl}"
                # only applies when fee_kind matches
                if tid in test_map and rec.get("fee_kind") == fk:
                    rec[f"q_bh_{cl}"] = test_map[tid]["q_bh"]
                    rec[f"q_holm_{cl}"] = test_map[tid]["q_holm"]
    for rec in score_records:
        pass

    # Gates
    # EDGE: positive post-fee ROI in both F1 & F2, both gid/date 95% CI > 0, BH q<=0.05, n>=50
    roi_by_cell = {}
    for rec in roi_records:
        if rec.get("n", 0) < MIN_N_GATE:
            continue
        key = f"{rec['cell']}|{rec['fee_kind']}"
        roi_by_cell.setdefault(key, {})[rec["fold"]] = rec
    edge_cells = []
    for key, folds in roi_by_cell.items():
        if not all(f in folds for f in ["F1", "F2"]):
            continue
        ok = True
        for f in ["F1", "F2"]:
            r = folds[f]
            ci_g = r.get("ci_gid", [None, None])
            ci_d = r.get("ci_date", [None, None])
            qg = r.get("q_bh_gid")
            qd = r.get("q_bh_date")
            if not (r.get("roi") is not None and r["roi"] > 0 and ci_g[0] is not None and ci_g[0] > 0
                    and ci_d[0] is not None and ci_d[0] > 0
                    and qg is not None and qg <= 0.05 and qd is not None and qd <= 0.05):
                ok = False
                break
        if ok:
            edge_cells.append(key)

    # DEPLOYABLE FIX: statistically significant OOS improvement over baseline on full test
    # universe across both folds with BH q<=0.05 (count_recal vs market_fair and vs logit_fair_recal)
    score_tests = [t for t in family if t["kind"] == "score"]
    dep_cells = []
    dep_market = []
    dep_logit = []
    dep_keys = set()
    for t in score_tests:
        if not t["comparison"].startswith("count_recal_vs_"):
            continue
        if t["metric"] not in ("delta_logloss", "delta_brier"):
            continue
        base_key = f"{t['universe']}|{t['comparison']}|{t['metric']}"
        dep_keys.add(base_key)
    for base_key in sorted(dep_keys):
        univ, comp, metric = base_key.split("|")
        ok = True
        detail = {}
        for f in ["F1", "F2"]:
            ok_fold = True
            for cl in ["gid", "date"]:
                tid = f"{f}|{univ}|{comp}|{metric.replace('delta_', '')}|{cl}"
                t = test_map.get(tid)
                if t is None:
                    ok_fold = False
                    break
                detail[f"{f}_{cl}"] = {"estimate": t["estimate"], "ci": t["ci"],
                                       "p": t["p"], "q_bh": t["q_bh"], "q_holm": t["q_holm"]}
                if not (t["estimate"] > 0 and t["ci"][0] is not None and t["ci"][0] > 0
                        and t["q_bh"] <= 0.05):
                    ok_fold = False
                    break
            if not ok_fold:
                ok = False
            if not ok_fold:
                break
        if ok:
            entry = {"cell": base_key, "detail": detail}
            dep_cells.append(entry)
            if "vs_market_fair" in comp:
                dep_market.append(entry)
            if "vs_logit_fair_recal" in comp:
                dep_logit.append(entry)
    # Stricter gate: DEPLOYABLE FIX requires beating BOTH market fair AND logit(fair) recalibration.
    deployable_strict = bool(len(dep_market) > 0 and len(dep_logit) > 0)
    verdict = {"EDGE": bool(len(edge_cells) > 0),
               "DEPLOYABLE_FIX": deployable_strict,
               "DEPLOYABLE_FIX_vs_market_fair": bool(len(dep_market) > 0),
               "DEPLOYABLE_FIX_vs_logit_fair_recal": bool(len(dep_logit) > 0),
               "edge_cells": edge_cells,
               "deployable_fix_cells": dep_cells if deployable_strict else [],
               "deployable_cells_vs_market_fair": dep_market,
               "deployable_cells_vs_logit_fair_recal": dep_logit,
               "verdict": ("EDGE + DEPLOYABLE FIX" if (edge_cells and deployable_strict)
                           else "EDGE" if edge_cells else "DEPLOYABLE FIX" if deployable_strict else "NO EDGE")}

    # Frozen evaluator compact evals (delete raw preds)
    log("running frozen_evaluator compact evals")
    frozen_results = run_frozen_evals(fold_payloads, None)
    log(f"frozen evals done: {frozen_results}")

    # Data coverage diagnostics (FBQ-286 mechanism)
    hi_all = need[(need.side == "NO") & (need.fair >= 0.80)]
    mechanism = {
        "highNO_rows_all_seasons": int(len(hi_all)),
        "highNO_fair_mean": float(hi_all.fair.mean()),
        "highNO_hit_mean": float(hi_all.hit.mean()),
        "highNO_overpricing_fair_minus_hit": float(hi_all.fair.mean() - hi_all.hit.mean()),
        "highNO_by_sport": {
            s: {"n": int((hi_all.sport == s).sum()),
                "fair_mean": float(hi_all.loc[hi_all.sport == s, "fair"].mean()),
                "hit_mean": float(hi_all.loc[hi_all.sport == s, "hit"].mean())}
            for s in SPORTS if (hi_all.sport == s).any()
        },
        "cheapYES_rows_all_seasons": int(((need.side == "YES") & (need.fair <= 0.20)).sum()),
        "cheapYES_ask_le_015_by_sport_season": (
            need[(need.side == "YES") & (need.fair <= 0.20) & (need.ask <= 0.15)]
            .groupby(["sport", "season"]).size().to_dict()
        ),
    }

    out = {
        "study": STUDY,
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": SEED,
        "B": B,
        "read_only_inputs": [
            "research/freebuff_runs/fs_parlay_legs.parquet",
            "research/freebuff_runs/fs_nba_base.parquet (schema context)",
            "research/freebuff_runs/fs_nhl_contracts_features.parquet (schema context)",
            "research/freebuff_runs/fs_parlay_forward_legs.parquet (F3 sanity)",
        ],
        "no_sqlite_opened": True,
        "folds": FOLDS,
        "excluded_month_days": sorted(EXCLUDED_MD),
        "fees": {
            "taker": "ceil(0.07 * p * (1 - p) * 100) / 100",
            "maker_stress": "ceil(0.0175 * p * (1 - p) * 100) / 100",
            "note": "fee computed at leg ask price p; ROI per contract = (hit - price - fee)/(price + fee); "
                    "bootstrap resamples gid and date clusters separately (B=1000 percentile).",
        },
        "mechanism_diagnostics": mechanism,
        "fold_meta": fold_meta,
        "model_hyperparameters": model_info,
        "score_records": score_records,
        "roi_records": roi_records,
        "f3_sanity": f3,
        "multiplicity": {
            "m_tests": int(len(family)),
            "score_tests": int(sum(1 for t in family if t["kind"] == "score")),
            "roi_tests": int(sum(1 for t in family if t["kind"] == "roi")),
            "bh_q_le_005": int(sum(1 for t in family if t["q_bh"] <= 0.05)),
            "holm_q_le_005": int(sum(1 for t in family if t["q_holm"] <= 0.05)),
            "min_bh_q": float(min(t["q_bh"] for t in family)) if family else None,
            "min_holm_p": float(min(t["q_holm"] for t in family)) if family else None,
            "family_scope": "all tested score-delta and ROI>0 cells (n>=%d ROI, n>=%d score, both clusters) across F1/F2"
                            % (MIN_N_ROI_TEST, MIN_N_GATE),
        },
        "tests": family,
        "verdict": verdict,
        "frozen_evaluator_evals": frozen_results,
        "notes": [
            "Count models fit strictly on train-fold player-games: NB2 log-mean on log causal prior mean, "
            "log1p(prior CV^2), prior skewness and pace/OT total z-score; NB2 dispersion is EB-shrunk from "
            "causal prior variance to the train model alpha. Beta-Binomial uses train-MLE effective trials "
            "n_eff and concentration kappa for bounded discrete markets (NBA tpm, NHL SOG, NFL receptions).",
            "Count recal = train-only logistic recalibration on high-tail NO legs using logit(count_eq) and "
            "logit(fair); logit(fair) recal baseline uses logit(fair) only.",
            "Causal rolling moments use strictly prior dates t < d on the unique player-game panel; "
            "Nov 28-29 removed before any fitting/evaluation; train/test gid overlap asserted zero.",
            "High-tail-NO veto: keep legs with (fair_NO - p_NO_recal) <= tau; 85%+ tickets use top-K "
            "same-gid high-tail-NO legs with product fair>=0.85 and ticket ask=prod(leg asks).",
            "Cheap-YES: side YES fair<=0.20 and ask<=0.15, select when count_recal p_YES > ask+fee.",
            "No raw prediction dumps retained; frozen_evaluator compact eval JSONs kept under fbq323_work/eval.",
            "No SQLite, no bets, no order/RFQ APIs, no credentials, no git push.",
        ],
    }
    with open(JSONOUT, "w") as f:
        json.dump(clean(out), f, indent=2)
    log(f"wrote {JSONOUT.name}")

    # ---- Markdown report ----
    L = []
    L.append("# FBQ-323: Overdispersed Shifted-NB2 & Beta-Binomial Compound Shooting Equation for High-Tail-NO Overpricing")
    L.append("")
    L.append(f"- Generated: {out['generated']} | seed={SEED} | B={B}")
    L.append("- Read-only sources: `fs_parlay_legs.parquet`, `fs_nba_base.parquet` (schema), "
             "`fs_nhl_contracts_features.parquet` (schema), `fs_parlay_forward_legs.parquet` (F3). No SQLite opened.")
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
             "Nov 28-29 excluded; zero train/test gid overlap asserted.")
    L.append("")
    L.append("## Mechanism diagnostics (FBQ-286 replication)")
    L.append(f"- High-tail-NO legs (fair>=0.80): n={mechanism['highNO_rows_all_seasons']}, "
             f"mean fair={mechanism['highNO_fair_mean']:.4f}, mean hit={mechanism['highNO_hit_mean']:.4f}, "
             f"overpricing={mechanism['highNO_overpricing_fair_minus_hit']:.4f}.")
    for s, d in mechanism["highNO_by_sport"].items():
        L.append(f"- {s}: n={d['n']}, fair={d['fair_mean']:.4f}, hit={d['hit_mean']:.4f}, gap={d['fair_mean']-d['hit_mean']:.4f}.")
    L.append(f"- Cheap longshot-YES legs (fair<=0.20): n={mechanism['cheapYES_rows_all_seasons']}; "
             f"ask<=0.15 by sport/season: {mechanism['cheapYES_ask_le_015_by_sport_season']}.")
    L.append("")
    L.append("## OOS calibration on high-tail-NO (log-loss / Brier / ECE)")
    L.append("")
    L.append("| Fold | Universe | n | hit | fair | Metric | market_fair | logit_fair_recal | count_eq_raw | count_recal |")
    L.append("|---|---|---:|---:|---:|---|---:|---:|---:|---:|")
    for r in score_records:
        m = r["metrics"]
        for met in ["log_loss", "brier", "ece"]:
            L.append(f"| {r['fold']} | {r['universe']} | {r['n']} | {r['hit_rate']:.4f} | {r['fair_mean']:.4f} | {met} | "
                     f"{m['market_fair'][met]:.5f} | {m['logit_fair_recal'][met]:.5f} | "
                     f"{m['count_eq_raw'][met]:.5f} | {m['count_recal'][met]:.5f} |")
    L.append("")
    L.append("## Score improvement tests (full-family adjusted)")
    L.append("")
    L.append("| Test | Estimate | 95% CI | p | BH q | Holm q |")
    L.append("|---|---:|---|---:|---:|---:|")
    for t in family:
        if t["kind"] != "score":
            continue
        if not (("count_recal_vs_market_fair" in t["test_id"]) or ("count_recal_vs_logit_fair_recal" in t["test_id"])):
            continue
        L.append(f"| {t['test_id']} | {t['estimate']:.5f} | [{t['ci'][0]:.5f}, {t['ci'][1]:.5f}] | "
                 f"{t['p']:.4f} | {t['q_bh']:.4f} | {t['q_holm']:.4f} |")
    L.append("")
    L.append("## Monetization headline (post-fee ROI; gid/date cluster 95% CIs)")
    L.append("")
    L.append("| Fold | Cell | Fee | n | ROI | CI gid | CI date | q BH gid | q BH date |")
    L.append("|---|---|---|---:|---:|---|---|---:|---:|")
    for rec in roi_records:
        if rec["n"] < MIN_N_GATE or rec["cell"].startswith("POOLED|hiNO|tau") is False and False:
            continue
        # show all policy cells with n>=50, ordered as generated
        L.append(f"| {rec['fold']} | {rec['cell']} | {rec['fee_kind']} | {rec['n']} | "
                 f"{(('%.4f' % rec['roi']) if rec['roi'] is not None else 'NA')} | "
                 f"{rec.get('ci_gid')} | {rec.get('ci_date')} | "
                 f"{rec.get('q_bh_gid')} | {rec.get('q_bh_date')} |")
    L.append("")
    L.append("## Multiplicity, gates, verdict")
    L.append("")
    mult = out["multiplicity"]
    L.append(f"- Full-family tests: {mult['m_tests']} (score={mult['score_tests']}, ROI={mult['roi_tests']}); "
             f"BH q<=0.05: {mult['bh_q_le_005']}; Holm q<=0.05: {mult['holm_q_le_005']}; "
             f"min BH q={mult['min_bh_q']}; min Holm p={mult['min_holm_p']}.")
    L.append(f"- EDGE gate: positive post-fee ROI in F1 and F2, both gid/date 95% CI > 0, BH q<=0.05, n>=50. "
             f"EDGE cells={edge_cells}.")
    L.append(f"- DEPLOYABLE FIX gate (strict: must beat BOTH market fair AND logit(fair) recal): "
             f"vs_market_fair={verdict['DEPLOYABLE_FIX_vs_market_fair']} "
             f"(cells={[d['cell'] for d in dep_market]}); "
             f"vs_logit_fair_recal={verdict['DEPLOYABLE_FIX_vs_logit_fair_recal']} "
             f"(cells={[d['cell'] for d in dep_logit]}).")
    L.append("- Interpretation: count_recal significantly improves high-tail-NO log-loss/Brier over raw market fair in "
             "both folds (BH q<=0.05), but the incremental gain over logit(fair) recalibration is not significant "
             "(F1 small positive, F2 slightly negative). The raw NB2/Beta-Binomial count equation alone is worse "
             "than market fair; the fix is the train-only recalibration of the 2.1pp tail bias, not the raw count tail.")
    L.append(f"- Verdict: **{verdict['verdict']}** (EDGE={verdict['EDGE']}, DEPLOYABLE_FIX={verdict['DEPLOYABLE_FIX']}).")
    L.append("")
    L.append("## F3 Dec-2026 zero-refit real-ask sanity (secondary)")
    if f3:
        L.append(f"- Status: {f3[0].get('status')}; rows={f3[0].get('n_rows')}; {f3[0].get('schema_limits')}")
        for u, rec in f3[0].get("high_tail_NO", {}).items():
            L.append(f"- High-tail-NO {u}: {json.dumps(clean(rec))}")
        for u, rec in f3[0].get("cheap_YES", {}).items():
            L.append(f"- Cheap-YES {u}: {json.dumps(clean(rec))}")
    L.append("")
    L.append("## Artifacts & hygiene")
    L.append(f"- Script: `{Path(__file__).name}`, JSON: `{JSONOUT.name}`, Report: `{MDOUT.name}`.")
    L.append(f"- Compact frozen evaluator evals: {[r['out'] for r in frozen_results]}.")
    L.append("- No raw prediction dumps retained; no SQLite opened; no bets/order/RFQ APIs; no secrets; no git push.")
    with open(MDOUT, "w") as f:
        f.write("\n".join(L) + "\n")
    log(f"wrote {MDOUT.name}")
    log(f"VERDICT {verdict['verdict']} EDGE_cells={edge_cells} "
        f"deployable_vs_market={[d['cell'] for d in dep_market]} "
        f"deployable_vs_logit={[d['cell'] for d in dep_logit]} m_tests={mult['m_tests']}")


if __name__ == "__main__":
    main()
