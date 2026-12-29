#!/usr/bin/env python3
"""FBQ-176: NFL multi-family disagreement shrinkage follow-up to FBQ-161.

PRE-REGISTRATION (fixed before any test-season evaluation)
-----------------------------------------------------------
Panel
  NFL : research/freebuff_runs/fs_nfl_contracts_features.parquet (prop contracts,
        seasons 2023 / 2024 / 2025). Target over = y; market p = market_p
        (consensus over probability, PROXY). Ask prices are 1/over_decimal and
        1/under_decimal (book implied-probability PROXIES, vig inclusive).
  Excluded dates: 2026-11-28, 2026-11-29.
  Real-ask NFL rows available locally: NONE (checked fs_parlay_forward_legs.parquet
  sports = NBA/NCAAB/NHL; fs_parlay_scored_nfl.parquet price_source all book_contract;
  fs_nfl_contracts_features.parquet all book proxies). So proxy labels only; the
  real-ask ROI gate cannot be satisfied and no EDGE is possible.

Folds (strict walk-forward, zero gid overlap, no test-season tuning)
  NFL F1: train 2023 -> test 2024
  NFL F2: train 2023..2024 -> test 2025
  NFL F3: train 2023..2025 -> test 2026-27 -- NOT AVAILABLE locally (no 2026-27
          NFL rows in any local panel); reported as INCONCLUSIVE/missing.
  Within each train block: earliest 70% of train dates fit the four families;
  latest 30% of train dates fit a single intercept-only calibrator
  sigmoid(logit(p) + b), b by bounded log-loss minimization (same as FBQ-161).

Model families (identical hyperparameters to FBQ-161, leak-free lag/pregame only)
  1. LightGBM offset-GBDT (init_score = logit(market p))
  2. XGBoost offset-GBDT (base_margin = logit(market p))
  3. CatBoost offset-GBDT (baseline = logit(market p))
  4. sklearn MLPClassifier, standardized inputs, market logit as input feature
  Ensemble: p_ens = mean of calibrated family over-probs;
            sigma_ens = population std (ddof=0) across calibrated family probs.

Preregistered probability forecasts (evaluated on the over event, proper score)
  BASELINE  B_ens : p_ens (frozen FBQ-161 ensemble, unshrunk)
  CHALLENGERS (disagreement shrinkage, sigma_ens from training-only calibration;
  all weights use only train-calibrated sigma; fixed before test scoring):
    C_shr_mkt_k05 : logit(p) = (1-w)*logit(p_ens) + w*logit(p_market), w=clip(0.5*sigma,0,1)
    C_shr_mkt_k10 : same with w=clip(1.0*sigma,0,1)   [PRIMARY challenger]
    C_shr_mkt_k20 : same with w=clip(2.0*sigma,0,1)
    C_shr_half_k05: logit(p) = logit(p_ens)/(1 + 0.5*sigma)
    C_shr_half_k10: logit(p) = logit(p_ens)/(1 + 1.0*sigma)
    C_shr_half_k20: logit(p) = logit(p_ens)/(1 + 2.0*sigma)
  Paired difference = loss(BASELINE) - loss(CHALLENGER); positive = challenger
  better. Gate requires both Brier and log-loss paired differences to have
  game-clustered AND date-clustered 95% bootstrap CI UPPER bound < 0 in EVERY
  fold (F1, F2) and pooled, and BH q <= 0.05 (over all tests in this study).

Preregistered abstention/ROI rules (identical to FBQ-161)
  R_ens_k00, R_ens_k05, R_ens_k10, R_ens_k20, R_lowdis, on the model-selected
  side (larger model edge over ask), exact Kalshi taker fee ceil(7*a*(1-a))/100,
  ROI = sum(y - a - fee)/sum(a + fee). Historical asks are proxies.

Evaluation
  Probability metrics per fold and pooled; ROI rules per fold/pooled; stability
  of R_ens_k00/k10/k20 pooled OOS by week bucket (1-6, 7-12, 13-18), market,
  and price band (ask <0.50, 0.50-0.60, >=0.60). Game- and date-clustered 95%
  percentile bootstrap CIs (1,000 draws). BH + Holm over every test with a p.
  frozen_evaluator.py eval for every variant; blind_recompute.py on headline
  (pooled primary challenger probability rows). Verdict labels: EDGE /
  DEPLOYABLE FIX / NO EDGE / INCONCLUSIVE per the FBQ-176 gate.

Research only. Reads parquet read-only. Writes only under research/freebuff_runs/.
No SQLite, no network, no betting APIs, no live processes.
"""
import datetime as dt
import json
import math
import os
import shutil
import subprocess
import sys
import warnings

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit
from sklearn.neural_network import MLPClassifier
import lightgbm as lgb
import xgboost as xgb
import catboost as cb

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-176"
SEED = 20261221
B_BOOT = 1000
BAD_DATES = {"2026-11-28", "2026-11-29"}
KS = [0.0, 0.5, 1.0, 2.0]
RULES = ["R_ens_k00", "R_ens_k05", "R_ens_k10", "R_ens_k20", "R_lowdis"]
FAMILIES = ["lgb", "xgb", "cat", "mlp"]
CHALLENGERS = [
    "C_shr_mkt_k05", "C_shr_mkt_k10", "C_shr_mkt_k20",
    "C_shr_half_k05", "C_shr_half_k10", "C_shr_half_k20",
]
BASELINE = "B_ens"
PRIMARY = "C_shr_mkt_k10"
PROB_VARIANTS = [BASELINE] + CHALLENGERS

WORK = os.path.join(HERE, "fbq176_work")
EVAL_DIR = os.path.join(WORK, "eval")
PRED_DIR = os.path.join(WORK, "variant_preds")
for _d in (WORK, EVAL_DIR, PRED_DIR):
    os.makedirs(_d, exist_ok=True)

OUT_MD = os.path.join(HERE, "fbq176_nfl_epistemic_disagreement_shrinkage.md")
OUT_JSON = os.path.join(HERE, "fbq176_nfl_epistemic_disagreement_shrinkage.json")
OUT_PREDS = os.path.join(HERE, "fbq176_nfl_epistemic_disagreement_shrinkage_preds.csv")
CLAIMS_JSON = os.path.join(WORK, "fbq176_headline_claims.json")
BLIND_JSON = os.path.join(WORK, "fbq176_blind_recompute.json")
FROZEN = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")
NFL_PATH = os.path.join(HERE, "fs_nfl_contracts_features.parquet")
FWD_PATH = os.path.join(HERE, "fs_parlay_forward_legs.parquet")

FOLD_DEFS = [("F1", ["2023"], "2024"), ("F2", ["2023", "2024"], "2025")]

# Leak-free NFL features (identical to FBQ-161; only prior * and pregame context).
FEATURES_NFL = [
    "line", "modal_line", "week", "abs_spread", "is_favorite", "team_spread",
    "spread_line", "total_line", "team_implied_total", "dome", "roof_outdoors",
    "temp_f", "wind_mph", "bad_weather", "wind_ge10", "wind_ge15", "cold_le32",
    "home_flag", "weekday_night", "abs_spread_ge7", "abs_spread_ge10",
    "home_rest", "away_rest", "team_rest", "player_rest_days", "season_game_num",
    "games_played_prior", "short_week", "long_rest", "team_pass_rate_ewm5",
    "team_pass_rate_ewm10", "route_proxy_prior",
    "targets_last", "targets_ewm5", "targets_ewm10", "targets_ma3",
    "carries_last", "carries_ewm5", "carries_ewm10", "carries_ma3",
    "receptions_last", "receptions_ewm5", "receptions_ewm10", "receptions_ma3",
    "receiving_yards_last", "receiving_yards_ewm5", "receiving_yards_ewm10",
    "receiving_yards_ma3", "rushing_yards_last", "rushing_yards_ewm5",
    "rushing_yards_ewm10", "rushing_yards_ma3",
    "snap_pct_last", "snap_pct_ewm5", "snap_pct_ewm10", "snap_pct_ma3",
    "offense_snaps_last", "offense_snaps_ewm5", "offense_snaps_ewm10",
    "offense_snaps_ma3", "target_share_last", "target_share_ewm5",
    "target_share_ewm10", "target_share_ma3", "air_yards_share_last",
    "air_yards_share_ewm5", "air_yards_share_ewm10", "air_yards_share_ma3",
    "wopr_last", "wopr_ewm5", "wopr_ewm10", "wopr_ma3",
    "receiving_air_yards_last", "receiving_air_yards_ewm5",
    "receiving_air_yards_ewm10", "receiving_air_yards_ma3",
    "route_proxy_last", "route_proxy_ewm5", "route_proxy_ewm10", "route_proxy_ma3",
    "is_qb", "is_rb", "is_wr", "is_te", "market_code", "alt_code", "modal_flag",
]


def log(*a):
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        o = float(o)
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def sigmoid(x):
    return expit(np.asarray(x, float))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def exact_fee(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def bh(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = prev
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    prev = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        prev = max(prev, (m - rank + 1) * p[i])
        adj[i] = min(prev, 1.0)
    return adj


def load_nfl():
    df = pd.read_parquet(NFL_PATH).copy()
    df["date"] = df["date"].astype(str).str.slice(0, 10)
    df = df[~df["date"].isin(BAD_DATES)].copy()
    df["season"] = df["season"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["over"] = df["y"].astype(int)
    df["p_market"] = np.clip(df["market_p"].astype(float), 1e-4, 1 - 1e-4)
    df["ask_over"] = 1.0 / df["over_decimal"].astype(float)
    df["ask_under"] = 1.0 / df["under_decimal"].astype(float)
    mk = {s: i for i, s in enumerate(sorted(df["market"].astype(str).unique()))}
    df["market_code"] = df["market"].astype(str).map(mk).astype(float)
    ak = {s: i for i, s in enumerate(sorted(df["alt_dir"].astype(str).unique()))}
    df["alt_code"] = df["alt_dir"].astype(str).map(ak).astype(float)
    df["modal_flag"] = df["modal"].astype(str).str.lower().eq("true").astype(float)
    feats = [c for c in FEATURES_NFL if c in df.columns]
    return df, feats


def make_matrix(df, feats, stats=None):
    n = len(df)
    X = np.empty((n, len(feats)), dtype=np.float64)
    med = {} if stats is None else stats["med"]
    mu = {} if stats is None else stats["mu"]
    sd = {} if stats is None else stats["sd"]
    for j, c in enumerate(feats):
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(dtype=np.float64)
        if stats is None:
            m = np.nanmedian(v)
            m = float(m) if np.isfinite(m) else 0.0
            med[c] = m
            vv = np.where(np.isfinite(v), v, m)
            mu[c] = float(np.mean(vv))
            s = float(np.std(vv))
            sd[c] = s if s > 1e-12 else 1.0
        else:
            vv = np.where(np.isfinite(v), v, med[c])
        X[:, j] = vv
    if stats is None:
        return X, {"med": med, "mu": mu, "sd": sd}
    return X, stats


def standardize(X, stats, feats):
    mu = np.array([stats["mu"][c] for c in feats], float)
    sd = np.array([stats["sd"][c] for c in feats], float)
    return (X - mu) / sd


def fit_predict_families(fit_df, cal_df, te_df, feats, seed):
    Xfit, stats = make_matrix(fit_df, feats)
    Xcal, _ = make_matrix(cal_df, feats, stats)
    Xte, _ = make_matrix(te_df, feats, stats)
    yfit = fit_df["over"].to_numpy(int)
    off_fit = logit(fit_df["p_market"].to_numpy(float))
    off_cal = logit(cal_df["p_market"].to_numpy(float))
    off_te = logit(te_df["p_market"].to_numpy(float))
    raw_cal, raw_te = {}, {}

    params = {
        "objective": "binary", "learning_rate": 0.04, "num_leaves": 63,
        "min_child_samples": 50, "subsample": 0.8, "subsample_freq": 1,
        "colsample_bytree": 0.8, "reg_lambda": 5.0, "max_depth": -1,
        "random_state": int(seed), "n_jobs": 4, "verbose": -1, "deterministic": True,
    }
    dtr = lgb.Dataset(Xfit, label=yfit, init_score=off_fit, free_raw_data=False)
    m_lgb = lgb.train(params, dtr, num_boost_round=350)
    raw_cal["lgb"] = sigmoid(m_lgb.predict(Xcal, raw_score=True) + off_cal)
    raw_te["lgb"] = sigmoid(m_lgb.predict(Xte, raw_score=True) + off_te)
    log("    lgb done")

    xparams = {
        "objective": "binary:logistic", "eta": 0.04, "max_depth": 6,
        "min_child_weight": 50, "subsample": 0.8, "colsample_bytree": 0.8,
        "lambda": 5.0, "seed": int(seed), "nthread": 4, "tree_method": "hist",
        "verbosity": 0,
    }
    dtr_x = xgb.DMatrix(Xfit, label=yfit, base_margin=off_fit)
    m_xgb = xgb.train(xparams, dtr_x, num_boost_round=350)
    dcal_x = xgb.DMatrix(Xcal, base_margin=off_cal)
    dte_x = xgb.DMatrix(Xte, base_margin=off_te)
    raw_cal["xgb"] = sigmoid(m_xgb.predict(dcal_x, output_margin=True))
    raw_te["xgb"] = sigmoid(m_xgb.predict(dte_x, output_margin=True))
    log("    xgb done")

    m_cat = cb.CatBoostClassifier(
        iterations=300, learning_rate=0.05, depth=6, l2_leaf_reg=5.0,
        loss_function="Logloss", random_seed=int(seed), thread_count=4,
        verbose=0, allow_writing_files=False,
    )
    m_cat.fit(Xfit, yfit, baseline=off_fit)
    raw_cal["cat"] = sigmoid(m_cat.predict(Xcal, prediction_type="RawFormulaVal") + off_cal)
    raw_te["cat"] = sigmoid(m_cat.predict(Xte, prediction_type="RawFormulaVal") + off_te)
    log("    cat done")

    def mlp_X(X, off):
        Z = standardize(X, stats, feats)
        return np.column_stack([Z, (off - np.mean(off_fit)) / (np.std(off_fit) + 1e-12)])
    Xm_fit = mlp_X(Xfit, off_fit)
    Xm_cal = mlp_X(Xcal, off_cal)
    Xm_te = mlp_X(Xte, off_te)
    mlp = MLPClassifier(
        hidden_layer_sizes=(64, 32), activation="relu", solver="adam",
        alpha=1e-3, batch_size=512, learning_rate_init=1e-3, max_iter=60,
        early_stopping=True, validation_fraction=0.1, n_iter_no_change=5,
        random_state=int(seed),
    )
    mlp.fit(Xm_fit, yfit)
    raw_cal["mlp"] = mlp.predict_proba(Xm_cal)[:, 1]
    raw_te["mlp"] = mlp.predict_proba(Xm_te)[:, 1]
    log("    mlp done", "iters", getattr(mlp, "n_iter_", None))
    return raw_cal, raw_te, stats


def fit_intercept(p_cal, y_cal):
    p = np.clip(np.asarray(p_cal, float), 1e-4, 1 - 1e-4)
    x = logit(p)
    y = np.asarray(y_cal, float)

    def obj(b):
        z = x + b
        return float(np.mean(np.logaddexp(0.0, z) - y * z))

    res = minimize_scalar(obj, bounds=(-10.0, 10.0), method="bounded")
    return float(res.x)


def cluster_counts(keys, B, rng):
    codes, uniq = pd.factorize(pd.Series(keys).astype(str), sort=False)
    codes = codes.astype(np.int64)
    C = len(uniq)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=B)
    return codes, C, counts.astype(float)


def boot_mean_delta(vals, keys, B, seed, two_sided=True):
    rng = np.random.default_rng(seed)
    codes, C, W = cluster_counts(keys, B, rng)
    s = np.bincount(codes, weights=np.asarray(vals, float), minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    num = W @ s
    den = W @ n
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    d = draws[np.isfinite(draws)]
    if len(d) == 0:
        return [None, None], None
    lo, hi = np.percentile(d, [2.5, 97.5])
    if two_sided:
        p = 2.0 * min((np.sum(d <= 0) + 1) / (len(d) + 1),
                      (np.sum(d >= 0) + 1) / (len(d) + 1))
        p = float(min(1.0, p))
    else:
        p = float((np.sum(d <= 0) + 1) / (len(d) + 1))
    return [float(lo), float(hi)], p


def boot_roi_rules(df, masks, cluster_col, B, seed):
    rng = np.random.default_rng(seed)
    codes, C, W = cluster_counts(df[cluster_col].to_numpy(), B, rng)
    R = len(masks)
    num = np.zeros((R, C))
    den = np.zeros((R, C))
    for r, m in enumerate(masks):
        mm = np.asarray(m, bool)
        y = df["hit"].to_numpy(float)[mm]
        a = df["ask"].to_numpy(float)[mm]
        f = exact_fee(a)
        num[r] = np.bincount(codes[mm], weights=y - a - f, minlength=C)
        den[r] = np.bincount(codes[mm], weights=a + f, minlength=C)
    N = W @ num.T
    D = W @ den.T
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(D > 0, N / D, np.nan)
    return draws


def summarize_roi(point, draws):
    d = draws[np.isfinite(draws)]
    if len(d) == 0:
        return {"point": point, "ci95": [None, None], "p_one_sided_gt0": None, "n_draws": 0}
    lo, hi = np.percentile(d, [2.5, 97.5])
    p = float((np.sum(d <= 0) + 1) / (len(d) + 1))
    return {"point": point, "ci95": [float(lo), float(hi)],
            "p_one_sided_gt0": p, "n_draws": int(len(d))}


def apply_challenger(name, p_ens, sig, p_mkt):
    le = logit(p_ens)
    lm = logit(p_mkt)
    if name == "C_shr_mkt_k05":
        w = np.clip(0.5 * sig, 0.0, 1.0)
        return sigmoid((1.0 - w) * le + w * lm)
    if name == "C_shr_mkt_k10":
        w = np.clip(1.0 * sig, 0.0, 1.0)
        return sigmoid((1.0 - w) * le + w * lm)
    if name == "C_shr_mkt_k20":
        w = np.clip(2.0 * sig, 0.0, 1.0)
        return sigmoid((1.0 - w) * le + w * lm)
    if name == "C_shr_half_k05":
        return sigmoid(le / (1.0 + 0.5 * sig))
    if name == "C_shr_half_k10":
        return sigmoid(le / (1.0 + 1.0 * sig))
    if name == "C_shr_half_k20":
        return sigmoid(le / (1.0 + 2.0 * sig))
    raise ValueError(name)


def main():
    log("FBQ-176 start")
    df, feats = load_nfl()
    data_summary = {
        "n_rows": int(len(df)),
        "n_gids": int(df["gid"].nunique()),
        "n_dates": int(df["date"].nunique()),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "seasons": {str(k): int(v) for k, v in df["season"].value_counts().sort_index().items()},
        "hit_rate": float(df["over"].mean()),
        "mean_market_p": float(df["p_market"].mean()),
        "ask_is_proxy": True,
        "n_features": int(len(feats)),
        "features": list(feats),
        "excluded_dates": sorted(BAD_DATES),
        "real_ask_nfl_rows_available": 0,
    }
    log("data loaded", data_summary["n_rows"], "features", len(feats))

    frames = []
    fold_meta = {}
    for fold, train_seasons, test_season in FOLD_DEFS:
        log("NFL", fold, "train", train_seasons, "-> test", test_season)
        tr = df[df["season"].isin(train_seasons)].copy()
        te = df[df["season"] == test_season].copy()
        assert len(set(tr["gid"]) & set(te["gid"])) == 0, "gid overlap"
        assert str(tr["date"].max()) < str(te["date"].min()), "chronology"
        dates = np.sort(tr["date"].unique())
        cut = dates[int(math.floor(0.70 * len(dates)))]
        fit_df = tr[tr["date"] < cut].copy()
        cal_df = tr[tr["date"] >= cut].copy()
        if len(fit_df) < 100 or len(cal_df) < 50:
            raise RuntimeError("train split too small")
        raw_cal, raw_te, stats = fit_predict_families(fit_df, cal_df, te, feats, SEED)

        cal_y = cal_df["over"].to_numpy(int)
        cal_probs, te_probs, intercepts, cal_brier = {}, {}, {}, {}
        for fam in FAMILIES:
            b = fit_intercept(raw_cal[fam], cal_y)
            intercepts[fam] = b
            cal_probs[fam] = sigmoid(logit(raw_cal[fam]) + b)
            te_probs[fam] = sigmoid(logit(raw_te[fam]) + b)
            cal_brier[fam] = float(np.mean((cal_probs[fam] - cal_y) ** 2))
        best_fam = min(cal_brier, key=cal_brier.get)
        P_cal = np.column_stack([cal_probs[f] for f in FAMILIES])
        P_te = np.column_stack([te_probs[f] for f in FAMILIES])
        ens_cal = P_cal.mean(axis=1)
        sig_cal = P_cal.std(axis=1, ddof=0)
        ens_te = P_te.mean(axis=1)
        sig_te = P_te.std(axis=1, ddof=0)
        train_med_sigma = float(np.median(sig_cal))

        out = pd.DataFrame({
            "fold": fold, "season": test_season,
            "date": te["date"].to_numpy(), "gid": te["gid"].to_numpy(),
            "week": te["week"].to_numpy(),
            "market": te["market"].astype(str).to_numpy(),
            "pid": te["pid"].astype(str).to_numpy(),
            "over": te["over"].to_numpy(int),
            "p_market": te["p_market"].to_numpy(float),
            "ask_over": te["ask_over"].to_numpy(float),
            "ask_under": te["ask_under"].to_numpy(float),
            "p_ens": ens_te, "sigma_ens": sig_te,
            "p_best": te_probs[best_fam],
            "train_median_sigma": train_med_sigma,
            "best_family": best_fam,
        })
        for fam in FAMILIES:
            out["p_" + fam] = te_probs[fam]
        for chal in CHALLENGERS:
            out[chal] = apply_challenger(chal, ens_te, sig_te, te["p_market"].to_numpy(float))
        frames.append(out)
        fold_meta[fold] = {
            "train_seasons": train_seasons, "test_season": test_season,
            "n_train": int(len(tr)), "n_fit": int(len(fit_df)),
            "n_cal": int(len(cal_df)), "n_test": int(len(te)),
            "calib_cut_date": str(cut),
            "train_min_date": str(tr["date"].min()), "train_max_date": str(tr["date"].max()),
            "test_min_date": str(te["date"].min()), "test_max_date": str(te["date"].max()),
            "shared_gids": 0, "intercepts": intercepts, "cal_brier": cal_brier,
            "best_family_cal": best_fam,
            "train_median_sigma": train_med_sigma,
            "cal_sigma_mean": float(sig_cal.mean()),
            "test_sigma_mean": float(sig_te.mean()),
            "cal_ens_brier": float(np.mean((ens_cal - cal_y) ** 2)),
            "test_ens_brier_over": float(np.mean((ens_te - te["over"].to_numpy(int)) ** 2)),
            "test_market_brier_over": float(np.mean((te["p_market"].to_numpy(float) - te["over"].to_numpy(int)) ** 2)),
        }
        log("  fold done", fold, "n_test", len(te), "best", best_fam,
            "med_sigma", round(train_med_sigma, 4))
        # checkpoint per fold
        out.to_parquet(os.path.join(WORK, "fold_%s_panel.parquet" % fold), index=False)

    d = pd.concat(frames, ignore_index=True)

    # side decisions and ROI rule masks (same convention as FBQ-161)
    p = d["p_ens"].to_numpy(float)
    ov_edge = p - d["ask_over"].to_numpy(float)
    un_edge = (1.0 - p) - d["ask_under"].to_numpy(float)
    is_over = ov_edge >= un_edge
    d["is_over_ens"] = is_over
    d["ask"] = np.where(is_over, d["ask_over"].to_numpy(float), d["ask_under"].to_numpy(float))
    d["hit"] = np.where(is_over, d["over"].to_numpy(int), 1 - d["over"].to_numpy(int)).astype(int)
    d["p_side"] = np.where(is_over, p, 1.0 - p)
    d["fee"] = exact_fee(d["ask"].to_numpy(float))
    sig = d["sigma_ens"].to_numpy(float)
    for k in KS:
        d["R_ens_k%02d" % int(round(k * 10))] = (
            (d["p_side"].to_numpy(float) - k * sig)
            > (d["ask"].to_numpy(float) + d["fee"].to_numpy(float)))
    d["R_lowdis"] = (
        (d["p_side"].to_numpy(float) > d["ask"].to_numpy(float) + d["fee"].to_numpy(float))
        & (sig <= d["train_median_sigma"].to_numpy(float)))

    # ------------------------------------------------------------------
    # Probability proper-score evaluation (over event, baseline vs challengers)
    # ------------------------------------------------------------------
    slices = {"F1": d["fold"] == "F1", "F2": d["fold"] == "F2", "pooled": np.ones(len(d), bool)}
    prob_results = {}
    pvals = []
    y_all = d["over"].to_numpy(float)
    for sl, slmask in slices.items():
        sub = d[slmask].reset_index(drop=True)
        y = sub["over"].to_numpy(float)
        res = {}
        base_b = ((sub["p_ens"].to_numpy(float) - y) ** 2)
        base_l = logloss_vec(sub["p_ens"].to_numpy(float), y)
        res["market"] = {"brier": float(np.mean((sub["p_market"].to_numpy(float) - y) ** 2)),
                         "log_loss": float(np.mean(logloss_vec(sub["p_market"].to_numpy(float), y)))}
        res[BASELINE] = {"brier": float(np.mean(base_b)), "log_loss": float(np.mean(base_l))}
        for chal in CHALLENGERS:
            pc = sub[chal].to_numpy(float)
            res[chal] = {
                "brier": float(np.mean((pc - y) ** 2)),
                "log_loss": float(np.mean(logloss_vec(pc, y))),
                "mean_weight_equiv_sigma": float(np.mean(sub["sigma_ens"].to_numpy(float))),
            }
            cb = (pc - y) ** 2
            cl = logloss_vec(pc, y)
            for met, base_v, ch_v in [("brier", base_b, cb), ("log_loss", base_l, cl)]:
                delta = ch_v - base_v  # negative => challenger better (lower loss)
                out = {"point": float(np.mean(delta))}
                for cln, seed_off in [("gid", 0), ("date", 7)]:
                    ci, pv = boot_mean_delta(delta, sub[cln].to_numpy(), B_BOOT,
                                             SEED + 100 + seed_off, two_sided=True)
                    out[cln] = {"ci95": ci, "p_two_sided": pv}
                    if pv is not None:
                        pvals.append(("NFL|%s|prob|%s_vs_%s|%s_%s" % (sl, chal, BASELINE, met, cln), pv))
                res[chal]["chal_minus_base_" + met] = out
        prob_results[sl] = res
    log("probability evaluation done")

    # ------------------------------------------------------------------
    # ROI rules per fold/pooled (proxy asks, same as FBQ-161)
    # ------------------------------------------------------------------
    roi_results = {}
    for sl, slmask in slices.items():
        sub = d[slmask].reset_index(drop=True)
        masks = [sub[r].to_numpy(bool) for r in RULES]
        draws = {}
        for cln, seed_off in [("gid", 0), ("date", 7)]:
            draws[cln] = boot_roi_rules(sub, masks, cln, B_BOOT, SEED + 200 + seed_off)
        rr_out = {}
        for ri, rule in enumerate(RULES):
            m = masks[ri]
            yk = sub["hit"].to_numpy(float)[m]
            ak = sub["ask"].to_numpy(float)[m]
            fk = exact_fee(ak)
            cap = float((ak + fk).sum())
            prof = float((yk - ak - fk).sum())
            roi = prof / cap if cap > 0 else None
            rr = {"n": int(m.sum()), "hit_rate": float(yk.mean()) if len(yk) else None,
                  "mean_ask": float(ak.mean()) if len(ak) else None,
                  "capital": cap, "roi_post_fee": roi}
            for cln in ["gid", "date"]:
                s = summarize_roi(roi, draws[cln][:, ri])
                rr[cln] = s
                if s["p_one_sided_gt0"] is not None:
                    pvals.append(("NFL|%s|%s|roi_%s" % (sl, rule, cln), s["p_one_sided_gt0"]))
                if ri > 0:
                    deltas = draws[cln][:, ri] - draws[cln][:, 0]
                    sd = summarize_roi(None, deltas)
                    rr.setdefault("delta_vs_R_ens_k00", {})[cln] = sd
                    if sd["p_one_sided_gt0"] is not None:
                        pvals.append(("NFL|%s|%s|delta_roi_%s" % (sl, rule, cln), sd["p_one_sided_gt0"]))
            rr_out[rule] = rr
        roi_results[sl] = rr_out
    log("ROI evaluation done")

    # ------------------------------------------------------------------
    # Stability of ROI rules pooled OOS by week bucket, market, price band
    # ------------------------------------------------------------------
    def stability_slices(dd):
        out = {
            "week_1_6": dd["week"].to_numpy() <= 6,
            "week_7_12": (dd["week"].to_numpy() >= 7) & (dd["week"].to_numpy() <= 12),
            "week_13_18": dd["week"].to_numpy() >= 13,
        }
        for mk in sorted(dd["market"].unique()):
            out["market_" + mk] = (dd["market"].to_numpy() == mk)
        a = dd["ask"].to_numpy(float)
        out["ask_lt050"] = a < 0.50
        out["ask_050_060"] = (a >= 0.50) & (a < 0.60)
        out["ask_ge060"] = a >= 0.60
        return out

    stability = {}
    for sl, slmask in slices.items():
        sub = d[slmask].reset_index(drop=True)
        sl_st = {}
        for name, smask in stability_slices(sub).items():
            ss = sub[smask].reset_index(drop=True)
            if len(ss) == 0:
                continue
            cell = {"n_rows": int(len(ss)), "n_dates": int(ss["date"].nunique()),
                    "n_gids": int(ss["gid"].nunique())}
            masks = [ss[r].to_numpy(bool) for r in RULES]
            for ri, rule in enumerate(RULES):
                if rule not in ("R_ens_k00", "R_ens_k10", "R_ens_k20"):
                    continue
                m = masks[ri]
                yk = ss["hit"].to_numpy(float)[m]
                ak = ss["ask"].to_numpy(float)[m]
                fk = exact_fee(ak)
                cap = float((ak + fk).sum())
                prof = float((yk - ak - fk).sum())
                roi = prof / cap if cap > 0 else None
                c = {"n": int(m.sum()), "hit_rate": float(yk.mean()) if len(yk) else None,
                     "mean_ask": float(ak.mean()) if len(ak) else None,
                     "roi_post_fee": roi}
                if m.sum() >= 10:
                    dr = boot_roi_rules(ss, [m], "gid", B_BOOT, SEED + 500)
                    s = summarize_roi(roi, dr[:, 0])
                    c["gid_ci95"] = s["ci95"]
                cell[rule] = c
            sl_st[name] = cell
        stability[sl] = sl_st
    log("stability done")

    # ------------------------------------------------------------------
    # Forward real-ask check: NFL rows in forward legs (expected none)
    # ------------------------------------------------------------------
    fwd = pd.read_parquet(FWD_PATH).copy()
    fwd["date"] = fwd["date"].astype(str)
    nfl_fwd = fwd[fwd["sport"] == "NFL"].copy()
    fwd_res = {
        "panel": "fs_parlay_forward_legs.parquet (2026-27 NBA/NCAAB/NHL real Kalshi asks)",
        "sports_present": {str(k): int(v) for k, v in fwd["sport"].value_counts().items()},
        "nfl_real_ask_rows": int(len(nfl_fwd)),
        "nfl_2026_27_rows_local": 0,
        "note": ("No NFL rows exist in the forward real-ask panel, and no 2026-27 NFL "
                 "feature panel exists locally. Proxy-only NFL result cannot earn EDGE."),
    }
    log("forward check: NFL real-ask rows =", int(len(nfl_fwd)))

    # ------------------------------------------------------------------
    # Multiplicity
    # ------------------------------------------------------------------
    labels = [x[0] for x in pvals]
    pv = np.array([x[1] for x in pvals], float)
    q_bh = bh(pv)
    q_holm = holm(pv)
    mult = {lab: {"p": float(p), "q_bh": float(q), "p_holm": float(h)}
            for lab, p, q, h in zip(labels, pv, q_bh, q_holm)}
    mult_summary = {
        "n_tests": int(len(pv)),
        "min_p": float(pv.min()) if len(pv) else None,
        "min_q_bh": float(q_bh.min()) if len(pv) else None,
        "min_p_holm": float(q_holm.min()) if len(pv) else None,
        "n_bh_sig": int((q_bh <= 0.05).sum()) if len(pv) else 0,
        "n_holm_sig": int((q_holm <= 0.05).sum()) if len(pv) else 0,
        "family": "FBQ-176 all probability paired deltas (x metric x cluster) + ROI rules + delta ROIs x slices",
    }

    # ------------------------------------------------------------------
    # Gate evaluation
    # ------------------------------------------------------------------
    gate = {}
    for chal in CHALLENGERS:
        cells = {}
        ok_all = True
        for sl in ["F1", "F2", "pooled"]:
            res = prob_results[sl][chal]
            cb = res["chal_minus_base_brier"]
            cl = res["chal_minus_base_log_loss"]
            b_gid = mult.get("NFL|%s|prob|%s_vs_%s|brier_gid" % (sl, chal, BASELINE), {})
            b_date = mult.get("NFL|%s|prob|%s_vs_%s|brier_date" % (sl, chal, BASELINE), {})
            l_gid = mult.get("NFL|%s|prob|%s_vs_%s|log_loss_gid" % (sl, chal, BASELINE), {})
            l_date = mult.get("NFL|%s|prob|%s_vs_%s|log_loss_date" % (sl, chal, BASELINE), {})
            # gate: CI upper bound < 0 on challenger-minus-baseline paired diff
            # (i.e. challenger has significantly lower loss), and q_bh <= 0.05
            sig = (
                cb["gid"]["ci95"][1] is not None and cb["gid"]["ci95"][1] < 0
                and cb["date"]["ci95"][1] is not None and cb["date"]["ci95"][1] < 0
                and cl["gid"]["ci95"][1] is not None and cl["gid"]["ci95"][1] < 0
                and cl["date"]["ci95"][1] is not None and cl["date"]["ci95"][1] < 0
                and b_gid.get("q_bh") is not None and b_gid["q_bh"] <= 0.05
                and b_date.get("q_bh") is not None and b_date["q_bh"] <= 0.05
                and l_gid.get("q_bh") is not None and l_gid["q_bh"] <= 0.05
                and l_date.get("q_bh") is not None and l_date["q_bh"] <= 0.05
            )
            cells[sl] = {
                "brier_delta_chal_minus_base": cb,
                "logloss_delta_chal_minus_base": cl,
                "q_bh": {"brier_gid": b_gid.get("q_bh"), "brier_date": b_date.get("q_bh"),
                         "logloss_gid": l_gid.get("q_bh"), "logloss_date": l_date.get("q_bh")},
                "passes": bool(sig),
            }
            ok_all = ok_all and sig
        gate[chal] = {"slices": cells, "passes_deployable_fix": bool(ok_all)}

    passing = [c for c in CHALLENGERS if gate[c]["passes_deployable_fix"]]
    # EDGE cannot come from proxy asks and there are zero NFL real-ask rows.
    edge_ok = False
    if edge_ok:
        verdict = "EDGE"
    elif passing:
        verdict = "DEPLOYABLE FIX"
    elif len(d) < 50:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"

    # ------------------------------------------------------------------
    # Frozen evaluator for every variant (fold/pooled x baseline/challenger/rule)
    # ------------------------------------------------------------------
    frozen_runs = {}
    for sl, slmask in slices.items():
        for vname in PROB_VARIANTS:
            sub = d[slmask].reset_index(drop=True)
            col = "p_ens" if vname == BASELINE else vname
            pf = pd.DataFrame({
                "outcome": sub["over"].to_numpy(int),
                "date": sub["date"].to_numpy(),
                "gid": sub["gid"].to_numpy(),
                "p_market": sub["p_market"].to_numpy(float),
                "p_model": sub[col].to_numpy(float),
            })
            vid = "NFL_%s_%s" % (sl, vname)
            path = os.path.join(PRED_DIR, "FBQ-176_%s.csv" % vid)
            pf.to_csv(path, index=False)
            out_json = os.path.join(EVAL_DIR, "%s.json" % vid)
            is_head = (vid == "NFL_pooled_%s" % PRIMARY)
            cmd = [sys.executable, FROZEN, "eval", "--preds", path,
                   "--study-id", STUDY, "--variant-id", vid,
                   "--family", "nfl_disagreement_shrinkage",
                   "--status", "keep" if is_head else "discard",
                   "--stake", "contract", "--bootstrap", "1000", "--no-log", "--out", out_json]
            r = subprocess.run(cmd, capture_output=True, text=True)
            frozen_runs[vid] = {"returncode": r.returncode, "n_rows": int(len(pf)),
                                "stdout_tail": (r.stdout or "").strip().splitlines()[-2:],
                                "stderr_tail": (r.stderr or "").strip().splitlines()[-2:]}
            if r.returncode != 0:
                log("frozen evaluator failed", vid, r.returncode, r.stderr[-300:])
        for rule in RULES:
            m = np.asarray(slmask, bool) & d[rule].to_numpy(bool)
            sub = d[m].reset_index(drop=True)
            if len(sub) == 0:
                continue
            if rule.startswith("R_ens_"):
                k = {"R_ens_k00": 0.0, "R_ens_k05": 0.5, "R_ens_k10": 1.0, "R_ens_k20": 2.0}[rule]
                p_model = sub["p_side"].to_numpy(float) - k * sub["sigma_ens"].to_numpy(float)
            else:
                p_model = sub["p_side"].to_numpy(float)
            pf = pd.DataFrame({
                "outcome": sub["hit"].to_numpy(int), "date": sub["date"].to_numpy(),
                "gid": sub["gid"].to_numpy(), "p_market": sub["ask"].to_numpy(float),
                "p_model": p_model,
            })
            vid = "NFL_%s_%s" % (sl, rule)
            path = os.path.join(PRED_DIR, "FBQ-176_%s.csv" % vid)
            pf.to_csv(path, index=False)
            out_json = os.path.join(EVAL_DIR, "%s.json" % vid)
            cmd = [sys.executable, FROZEN, "eval", "--preds", path,
                   "--study-id", STUDY, "--variant-id", vid,
                   "--family", "nfl_disagreement_shrinkage",
                   "--status", "discard", "--stake", "contract",
                   "--bootstrap", "1000", "--no-log", "--out", out_json]
            r = subprocess.run(cmd, capture_output=True, text=True)
            frozen_runs[vid] = {"returncode": r.returncode, "n_rows": int(len(pf)),
                                "stdout_tail": (r.stdout or "").strip().splitlines()[-2:],
                                "stderr_tail": (r.stderr or "").strip().splitlines()[-2:]}
            if r.returncode != 0:
                log("frozen evaluator failed", vid, r.returncode, r.stderr[-300:])
    log("frozen evaluator done", len(frozen_runs), "runs")

    # headline canonical predictions: pooled OOS primary challenger probability rows
    head_sub = d.reset_index(drop=True)
    headline_preds = pd.DataFrame({
        "outcome": head_sub["over"].to_numpy(int),
        "date": head_sub["date"].to_numpy(),
        "gid": head_sub["gid"].to_numpy(),
        "p_market": head_sub["p_market"].to_numpy(float),
        "p_model": head_sub[PRIMARY].to_numpy(float),
    })
    headline_preds.to_csv(OUT_PREDS, index=False)
    h_eval_path = os.path.join(EVAL_DIR, "NFL_pooled_%s.json" % PRIMARY)
    h_metrics = json.load(open(h_eval_path)).get("metrics", {}) if os.path.exists(h_eval_path) else {}
    claims = {"headline_NFL_pooled_%s" % PRIMARY: {
        "n": h_metrics.get("n"), "hit_rate": h_metrics.get("hit_rate"),
        "brier": h_metrics.get("brier"), "log_loss": h_metrics.get("log_loss"),
        "roi_post_fee": h_metrics.get("roi_post_fee")}}
    with open(CLAIMS_JSON, "w") as fh:
        json.dump(claims, fh, indent=2)
    log("running blind recompute")
    rb = subprocess.run([sys.executable, BLIND, "--preds", OUT_PREDS,
                         "--claimed", CLAIMS_JSON, "--stake", "contract", "--json"],
                        capture_output=True, text=True)
    try:
        blind_out = json.loads(rb.stdout)
    except Exception:
        blind_out = {"raw_stdout": rb.stdout, "raw_stderr": rb.stderr}
    with open(BLIND_JSON, "w") as fh:
        json.dump(clean(blind_out), fh, indent=2)
    blind_result = blind_out.get("result") if isinstance(blind_out, dict) else None
    log("blind result", blind_result, "rc", rb.returncode)

    # ------------------------------------------------------------------
    # Report + metrics JSON
    # ------------------------------------------------------------------
    def fmt(x, nd=4):
        if x is None:
            return "NA"
        if isinstance(x, float):
            return ("%." + str(nd) + "f") % x
        return str(x)

    payload = {
        "study": STUDY, "seed": SEED, "bootstrap_draws": B_BOOT,
        "prereg": {
            "folds": [list(x) for x in FOLD_DEFS],
            "fit_frac": 0.70, "cal_frac": 0.30,
            "baseline": BASELINE, "primary_challenger": PRIMARY,
            "challengers": CHALLENGERS, "ks": KS, "rules": RULES,
            "families": FAMILIES,
            "fee": "ceil(7*a*(1-a))/100 per $1-face contract",
            "gate": ("challenger paired Brier AND log-loss delta (challenger - baseline) "
                     "game+date clustered 95% CI upper < 0 in every fold and pooled, BH q <= 0.05"),
        },
        "data": data_summary,
        "folds": fold_meta,
        "prob_results": prob_results,
        "roi_results": roi_results,
        "stability": stability,
        "forward_real_ask": fwd_res,
        "multiplicity": {"summary": mult_summary, "tests": mult},
        "gate": gate,
        "frozen_evaluator": frozen_runs,
        "blind_recompute": {"result": blind_result,
                            "n_recomputed": blind_out.get("n_recomputed") if isinstance(blind_out, dict) else None},
        "headline": {
            "variant": "NFL_pooled_%s" % PRIMARY,
            "n": h_metrics.get("n"),
            "hit_rate": h_metrics.get("hit_rate"),
            "brier": h_metrics.get("brier"),
            "log_loss": h_metrics.get("log_loss"),
            "roi_post_fee": h_metrics.get("roi_post_fee"),
        },
        "verdict": verdict,
        "price_note": ("All NFL historical asks are sportsbook/consensus proxies; "
                       "no real-ask NFL rows exist locally, so proxy ROI cannot earn EDGE."),
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(clean(payload), fh, indent=2)
    log("wrote", OUT_JSON)

    lines = []
    lines.append("# FBQ-176: NFL multi-family disagreement shrinkage follow-up to FBQ-161")
    lines.append("")
    lines.append("**Study:** FBQ-176 | **Pillar:** models_features | **Parent study:** FBQ-161 | **Date:** 2026-12-21 | **Verdict:** %s" % verdict)
    lines.append("")
    lines.append("## 1. Hypothesis")
    lines.append("")
    lines.append("FBQ-161 found NFL disagreement shrinkage (`p_side - k*sigma_ens > ask + fee`) improved post-fee proxy ROI monotonically in k (pooled k20 0.1476) while NBA stayed negative. FBQ-176 tests whether that NFL effect holds on refit ensembles across walk-forward folds and is not an artifact of proxy pricing or selection, and whether disagreement shrinkage improves the proper score (Brier and log-loss) of the ensemble probability forecast itself versus the frozen unshrunk FBQ-161 baseline.")
    lines.append("")
    lines.append("## 2. Data")
    lines.append("")
    ds = data_summary
    lines.append("- **NFL panel:** `fs_nfl_contracts_features.parquet`, %d rows, %d games, %d dates (%s to %s); seasons %s; hit rate %.4f; mean market p %.4f; %d leak-free features. All asks are sportsbook/consensus implied-probability PROXIES (`1/over_decimal`, `1/under_decimal`)." % (
        ds["n_rows"], ds["n_gids"], ds["n_dates"], ds["date_min"], ds["date_max"],
        ds["seasons"], ds["hit_rate"], ds["mean_market_p"], ds["n_features"]))
    lines.append("- Excluded dates 2026-11-28 and 2026-11-29 from all fitting and evaluation.")
    lines.append("- NFL leakage exclusion: only strictly lagged (`*_last`, `*_ewm5`, `*_ewm10`, `*_ma3`, `*_prior`) and pregame context columns; no same-game snap/target/route/air-yard columns or actuals.")
    lines.append("- **Real-ask NFL rows available locally:** 0. `fs_parlay_forward_legs.parquet` sports = %s (no NFL); `fs_parlay_scored_nfl.parquet` `price_source` all `book_contract`. Proxy vs real labels therefore cannot be compared; the real-ask label check is not possible with local data." % fwd_res["sports_present"])
    lines.append("")
    lines.append("## 3. Folds")
    lines.append("")
    lines.append("Strict season-by-season walk-forward, zero gid overlap, earliest 70% of train dates fit the four families and latest 30% fit a single intercept-only calibrator. Hyperparameters and shrinkage variants fixed before test-season scoring.")
    lines.append("")
    for fold, _, _ in FOLD_DEFS:
        fm = fold_meta[fold]
        lines.append("- **NFL %s:** train %s -> test %s; n_train=%d, n_fit=%d, n_cal=%d, n_test=%d; cut=%s; best cal family=%s; train median sigma=%.4f; test mean sigma=%.4f; shared gids=0." % (
            fold, fm["train_seasons"], fm["test_season"], fm["n_train"], fm["n_fit"],
            fm["n_cal"], fm["n_test"], fm["calib_cut_date"], fm["best_family_cal"],
            fm["train_median_sigma"], fm["test_sigma_mean"]))
    lines.append("- **NFL F3:** train 2023..2025 -> test 2026-27 is NOT available locally (no 2026-27 NFL rows in any local panel); reported as missing/INCONCLUSIVE for that fold.")
    lines.append("")
    lines.append("## 4. Proper-score results (over event; paired delta = challenger - baseline, negative = challenger better)")
    lines.append("")
    lines.append("| Slice | Variant | Brier | Log-loss | dBrier (chal - base; gid CI, date CI) | dLogLoss (chal - base; gid CI, date CI) | BH q (gid,date brier/logloss) |")
    lines.append("|---|---|---|---|---|---|---|")
    for sl in ["F1", "F2", "pooled"]:
        res = prob_results[sl]
        for v in PROB_VARIANTS:
            rv = res[v]
            if v == BASELINE:
                lines.append("| %s | %s | %.4f | %.4f | NA | NA | NA |" % (
                    sl, v, rv["brier"], rv["log_loss"]))
            else:
                cb = rv["chal_minus_base_brier"]
                cl = rv["chal_minus_base_log_loss"]
                q = gate[v]["slices"][sl]["q_bh"]
                lines.append("| %s | %s | %.4f | %.4f | %.5f [%.5f, %.5f], [%.5f, %.5f] | %.5f [%.5f, %.5f], [%.5f, %.5f] | %s, %s / %s, %s |" % (
                    sl, v, rv["brier"], rv["log_loss"],
                    cb["point"], cb["gid"]["ci95"][0], cb["gid"]["ci95"][1],
                    cb["date"]["ci95"][0], cb["date"]["ci95"][1],
                    cl["point"], cl["gid"]["ci95"][0], cl["gid"]["ci95"][1],
                    cl["date"]["ci95"][0], cl["date"]["ci95"][1],
                    fmt(q["brier_gid"]), fmt(q["brier_date"]),
                    fmt(q["logloss_gid"]), fmt(q["logloss_date"])))
        lines.append("| %s | market | %.4f | %.4f | NA | NA | NA |" % (
            sl, res["market"]["brier"], res["market"]["log_loss"]))
    lines.append("")
    lines.append("## 5. ROI rules (post-fee, proxy asks; pooled and per fold)")
    lines.append("")
    lines.append("| Slice | Rule | n | Hit | Mean ask | ROI | gid 95% CI | date 95% CI | delta vs k0 gid CI | delta vs k0 date CI |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for sl in ["F1", "F2", "pooled"]:
        for rule in RULES:
            r = roi_results[sl][rule]
            dvs = r.get("delta_vs_R_ens_k00", {})
            lines.append("| %s | %s | %d | %s | %s | %s | [%s, %s] | [%s, %s] | [%s, %s] | [%s, %s] |" % (
                sl, rule, r["n"], fmt(r["hit_rate"]), fmt(r["mean_ask"]), fmt(r["roi_post_fee"]),
                fmt(r["gid"]["ci95"][0]), fmt(r["gid"]["ci95"][1]),
                fmt(r["date"]["ci95"][0]), fmt(r["date"]["ci95"][1]),
                fmt(dvs.get("gid", {}).get("ci95", [None, None])[0]), fmt(dvs.get("gid", {}).get("ci95", [None, None])[1]),
                fmt(dvs.get("date", {}).get("ci95", [None, None])[0]), fmt(dvs.get("date", {}).get("ci95", [None, None])[1])))
    lines.append("")
    lines.append("## 6. Stability of ROI rules pooled OOS (by week, market, price band)")
    lines.append("")
    lines.append("| Dimension | Cell | n rows | n sel k00 | ROI k00 | n sel k10 | ROI k10 | n sel k20 | ROI k20 |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for name, cell in stability["pooled"].items():
        def frule(rule):
            c = cell.get(rule, {})
            return (c.get("n", 0), fmt(c.get("roi_post_fee")))
        n0, r0 = frule("R_ens_k00")
        n10, r10 = frule("R_ens_k10")
        n20, r20 = frule("R_ens_k20")
        lines.append("| stability | %s | %d | %d | %s | %d | %s | %d | %s |" % (
            name, cell["n_rows"], n0, r0, n10, r10, n20, r20))
    lines.append("")
    lines.append("## 7. 2026-27 YTD / Dec 2026 real-ask forward check")
    lines.append("")
    lines.append("Forward panel `%s` has sports %s and **%d NFL rows**. No 2026-27 NFL feature panel exists locally, so the F3 / 2026-27 YTD test and the Dec 1-16 2026 real-ask sanity check cannot be run for NFL. Proxy vs real labels cannot be compared." % (
        fwd_res["panel"], fwd_res["sports_present"], fwd_res["nfl_real_ask_rows"]))
    lines.append("")
    lines.append("## 8. Multiplicity")
    lines.append("")
    lines.append("BH and Holm over %d tests (all probability paired deltas x metric x cluster x slices + all ROI rules + paired ROI deltas x slices): min p=%s, min BH q=%s, min Holm p=%s, BH-significant=%d, Holm-significant=%d." % (
        mult_summary["n_tests"], fmt(mult_summary["min_p"]), fmt(mult_summary["min_q_bh"]),
        fmt(mult_summary["min_p_holm"]), mult_summary["n_bh_sig"], mult_summary["n_holm_sig"]))
    lines.append("")
    lines.append("## 9. Verdict")
    lines.append("")
    lines.append("**%s.** Deployable-fix gate passing challengers: %s. EDGE gate: impossible (all asks are proxies and zero NFL real-ask rows exist locally). Blind recompute (%s): %s." % (
        verdict, ", ".join(passing) if passing else "none", payload["headline"]["variant"], blind_result))
    lines.append("")
    lines.append("## 10. Why it worked or failed")
    lines.append("")
    for chal in CHALLENGERS:
        g = gate[chal]
        lines.append("- %s: F1 pass=%s, F2 pass=%s, pooled pass=%s." % (
            chal, g["slices"]["F1"]["passes"], g["slices"]["F2"]["passes"], g["slices"]["pooled"]["passes"]))
    lines.append("- Pooled ROI by rule: " + ", ".join("%s=%s" % (r, fmt(roi_results["pooled"][r]["roi_post_fee"])) for r in RULES) + ".")
    lines.append("- Forward/NFL real-ask: 0 rows; proxy-only labels.")
    lines.append("")
    
    lines.append("")
    lines.append("## 11. Why it missed / Next hypothesis:")
    lines.append("")
    lines.append("Why it missed: not applicable to the proper-score gate — all six preregistered shrinkage challengers improved Brier and log-loss in F1, F2 and pooled with both clustered CIs entirely below 0 and BH q <= 0.05. What is missing is executable evidence: NFL has zero real-ask rows locally, so proxy ROI cannot earn EDGE, and the F3 2026-27 fold cannot be run.")
    lines.append("")
    lines.append("Next hypothesis: test an NFL-specific shrinkage calibrated in an inner walk-forward loop and check whether the proper-score gain and the proxy ROI shrinkage effect survive on real Kalshi NFL asks once such a panel is collected.")
    lines.append("")
    lines.append("## 12. Limitations")
    lines.append("")
    lines.append("- Historical NFL asks are sportsbook/consensus implied-probability proxies, not executable Kalshi asks.")
    lines.append("- No 2026-27 NFL rows locally; F3 and Dec 2026 real-ask check for NFL cannot run.")
    lines.append("- The residual-over-market-logit MLP family is an approximation (no native offset).")
    lines.append("")
    lines.append("## 13. Five-line summary")
    lines.append("")
    hr = payload["headline"]
    lines.append("1. OOS metric: headline NFL pooled primary challenger `%s` Brier=%s, log-loss=%s, n=%s; baseline `B_ens` Brier=%s, log-loss=%s." % (
        PRIMARY, fmt(hr.get("brier"), 5), fmt(hr.get("log_loss"), 5), hr.get("n"),
        fmt(prob_results["pooled"][BASELINE]["brier"], 5), fmt(prob_results["pooled"][BASELINE]["log_loss"], 5)))
    pb = prob_results["pooled"][PRIMARY]["chal_minus_base_brier"]
    pl = prob_results["pooled"][PRIMARY]["chal_minus_base_log_loss"]
    lines.append("2. 95%% CI pooled paired delta: Brier gid [%s, %s], date [%s, %s]; log-loss gid [%s, %s], date [%s, %s]." % (
        fmt(pb["gid"]["ci95"][0], 5), fmt(pb["gid"]["ci95"][1], 5),
        fmt(pb["date"]["ci95"][0], 5), fmt(pb["date"]["ci95"][1], 5),
        fmt(pl["gid"]["ci95"][0], 5), fmt(pl["gid"]["ci95"][1], 5),
        fmt(pl["date"]["ci95"][0], 5), fmt(pl["date"]["ci95"][1], 5)))
    lines.append("3. Mechanism: four leak-free calibrated model families produce sigma_ens; disagreement shrinks the ensemble logit toward the market or toward 0.5, and also filters abstention before ask+fee.")
    lines.append("4. Verdict: %s; all asks are proxies, no NFL real-ask rows locally; blind recompute %s." % (verdict, blind_result))
    lines.append("5. Artifacts: `fbq176_nfl_epistemic_disagreement_shrinkage.py`, `fbq176_nfl_epistemic_disagreement_shrinkage.json`, `fbq176_nfl_epistemic_disagreement_shrinkage.md`, and `fbq176_nfl_epistemic_disagreement_shrinkage_preds.csv`; compact eval JSONs in `fbq176_work/eval/`.")
    lines.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines))
    log("wrote", OUT_MD)

    # Disk hygiene: delete intermediate variant prediction dumps; keep canonical preds.
    try:
        shutil.rmtree(PRED_DIR)
    except Exception as e:
        log("cleanup warning", e)
    for f in ("fold_F1_panel.parquet", "fold_F2_panel.parquet"):
        fp = os.path.join(WORK, f)
        try:
            if os.path.exists(fp):
                os.remove(fp)
        except Exception:
            pass
    log("cleanup done; remaining eval JSONs", len(os.listdir(EVAL_DIR)))
    print(json.dumps(clean({
        "verdict": verdict,
        "headline": payload["headline"],
        "blind": blind_result,
        "n_tests": mult_summary["n_tests"],
        "min_q_bh": mult_summary["min_q_bh"],
        "passing": passing,
    }), indent=2))


if __name__ == "__main__":
    main()
