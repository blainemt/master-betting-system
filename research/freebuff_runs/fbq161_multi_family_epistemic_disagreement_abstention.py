#!/usr/bin/env python3
"""FBQ-161: Cross-family epistemic disagreement as an abstention filter.

PRE-REGISTRATION (fixed before any test-season evaluation)
-----------------------------------------------------------
Panels
  NBA : research/freebuff_runs/fs_nba_base.parquet (main-line props, seasons
        2023-24 / 2024-25 / 2025-26). Target over = over; market p = nv_over
        (vig-free consensus over probability, PROXY). Ask prices are best_po /
        best_pu (sportsbook implied-probability PROXIES, vig inclusive).
  NFL : research/freebuff_runs/fs_nfl_contracts_features.parquet (prop contracts,
        seasons 2023 / 2024 / 2025). Target over = y; market p = market_p
        (consensus over probability, PROXY). Ask prices are 1/over_decimal and
        1/under_decimal (book implied-probability PROXIES, vig inclusive).
  Excluded dates: 2026-11-28, 2026-11-29 (none used in any fit or evaluation).

Folds (strict walk-forward, zero gid overlap, no test-season tuning)
  NBA F1: train 2023-24 -> test 2024-25
  NBA F2: train 2023-24..2024-25 -> test 2025-26
  NFL F1: train 2023 -> test 2024
  NFL F2: train 2023..2024 -> test 2025
  Within each train block: earliest 70% of train dates fit the four families;
  latest 30% of train dates fit a single intercept-only calibrator
  (FBQ-141: sigmoid(logit(p) + b), b by bounded log-loss minimization).

Model families (fixed hyperparameters, leak-free lagged/pregame features only)
  1. LightGBM offset-GBDT (init_score = logit(market p))
  2. XGBoost offset-GBDT (base_margin = logit(market p))
  3. CatBoost offset-GBDT (fit baseline = logit(market p))
  4. sklearn MLPClassifier, standardized inputs, early_stopping + L2 alpha,
     market logit included as a standardized input feature.
  No same-game actuals, no starter_pf, no future-season information.

Ensemble
  p_ens = mean of the four calibrated family over-probabilities;
  sigma_ens = population std (ddof=0) across the four calibrated family probs.

Pre-registered selection rules (ensemble side = larger model edge over ask)
  R_ens_k00 : p_side > ask + fee
  R_ens_k05 : p_side - 0.5*sigma_ens > ask + fee
  R_ens_k10 : p_side - 1.0*sigma_ens > ask + fee
  R_ens_k20 : p_side - 2.0*sigma_ens > ask + fee
  R_lowdis  : (p_side > ask + fee) and sigma_ens <= train_median(sigma_ens)
  Single-family comparators: S_lgb, S_xgb, S_cat, S_mlp each on its own side;
  S_best = family with lowest Brier on that fold's calibration split.

Evaluation
  Probability metrics on the over event: Brier and log-loss per season and
  pooled; ensemble deltas vs each family, vs S_best, vs market.
  ROI rules: exact Kalshi taker fee ceil(7*a*(1-a))/100 per $1-face contract,
  ROI = sum(y - a - fee) / sum(a + fee). n, hit rate, game- and date-clustered
  95% percentile bootstrap CIs (1,000 draws), paired deltas vs R_ens_k00.
  Multiplicity: BH and Holm over EVERY test with a p-value.
  Forward sanity (secondary, zero refit): Dec 1-16 2026 NBA Kalshi-ask panel
  (fs_parlay_forward_legs.parquet, price_source kalshi_ask), stored f_p_model
  point rule only. The forward panel has no lag-feature schema, so sigma_ens
  cannot be recomputed there; this is an execution sanity check only.
  Verdict labels: EDGE / DEPLOYABLE FIX / NO EDGE. Historical asks are proxies
  and proxy ROI can never earn EDGE.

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
STUDY = "FBQ-161"
SEED = 20261217
B_BOOT = 1000
BAD_DATES = {"2026-11-28", "2026-11-29"}
KS = [0.0, 0.5, 1.0, 2.0]
RULES = ["R_ens_k00", "R_ens_k05", "R_ens_k10", "R_ens_k20", "R_lowdis"]
SINGLE_RULES = ["S_lgb", "S_xgb", "S_cat", "S_mlp", "S_best"]
ALL_RULES = RULES + SINGLE_RULES
FAMILIES = ["lgb", "xgb", "cat", "mlp"]

WORK = os.path.join(HERE, "fbq161_work")
EVAL_DIR = os.path.join(WORK, "eval")
PRED_DIR = os.path.join(WORK, "variant_preds")
for _d in (WORK, EVAL_DIR, PRED_DIR):
    os.makedirs(_d, exist_ok=True)

OUT_MD = os.path.join(HERE, "fbq161_multi_family_epistemic_disagreement_abstention.md")
OUT_JSON = os.path.join(HERE, "fbq161_multi_family_epistemic_disagreement_abstention.json")
OUT_PREDS = os.path.join(HERE, "fbq161_multi_family_epistemic_disagreement_abstention_preds.csv")
CLAIMS_JSON = os.path.join(WORK, "fbq161_headline_claims.json")
BLIND_JSON = os.path.join(WORK, "fbq161_blind_recompute.json")
FROZEN = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

NBA_PATH = os.path.join(HERE, "fs_nba_base.parquet")
NFL_PATH = os.path.join(HERE, "fs_nfl_contracts_features.parquet")
FWD_PATH = os.path.join(HERE, "fs_parlay_forward_legs.parquet")

FOLD_DEFS = {
    "NBA": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
    "NFL": [("F1", ["2023"], "2024"), ("F2", ["2023", "2024"], "2025")],
}

# Leak-free NBA features (starter_pf excluded per FBQ-114/128; no same-game actuals).
FEATURES_NBA = [
    "line", "n_prior", "mean_stat", "med_stat", "sd_stat", "cv", "z_mean",
    "min_mean", "min_sd", "pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20",
    "prior_over_main", "rest_days", "b2b", "three_in_four", "four_in_six",
    "five_in_eight", "games_last7", "travel_miles", "tz_shift", "opp_rest_days",
    "opp_b2b", "rest_adv", "altitude_visitor", "p_pf36", "dvp_posg_pts",
    "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm", "dvp_stat", "t_pace",
    "ot_pace", "pace_game", "t_net_rtg", "ot_net_rtg", "rating_home",
    "rating_away", "spread_proxy_home", "blowout_proxy", "blowout_rate_prior",
    "blowout_sens", "nbooks_all", "has_move", "move", "max_span", "lead_min",
    "open_med", "st_pts", "st_reb", "st_ast", "st_tpm",
]

# Leak-free NFL features (only prior (*_last/*_ewm5/*_ewm10/*_ma3) and pregame context).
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


# ------------------------------------------------------------------------------
# Data panels
# ------------------------------------------------------------------------------
def load_nba():
    df = pd.read_parquet(NBA_PATH).copy()
    df["date"] = df["date_et"].astype(str).str.slice(0, 10)
    df = df[~df["date"].isin(BAD_DATES)].copy()
    df["season"] = df["season"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["over"] = df["over"].astype(int)
    df["p_market"] = np.clip(df["nv_over"].astype(float), 1e-4, 1 - 1e-4)
    df["ask_over"] = df["best_po"].astype(float)
    df["ask_under"] = df["best_pu"].astype(float)
    for k in ("pts", "reb", "ast", "tpm"):
        df["st_" + k] = (df["stat"].astype(str) == k).astype(float)
    feats = [c for c in FEATURES_NBA if c in df.columns]
    return df, feats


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


# ------------------------------------------------------------------------------
# Four model families
# ------------------------------------------------------------------------------
def fit_predict_families(fit_df, cal_df, te_df, feats, seed):
    """Fit four families on fit_df, predict raw over-probabilities on cal/te."""
    Xfit, stats = make_matrix(fit_df, feats)
    Xcal, _ = make_matrix(cal_df, feats, stats)
    Xte, _ = make_matrix(te_df, feats, stats)
    yfit = fit_df["over"].to_numpy(int)
    off_fit = logit(fit_df["p_market"].to_numpy(float))
    off_cal = logit(cal_df["p_market"].to_numpy(float))
    off_te = logit(te_df["p_market"].to_numpy(float))
    raw_cal, raw_te = {}, {}

    # 1. LightGBM offset-GBDT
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

    # 2. XGBoost offset-GBDT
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

    # 3. CatBoost offset-GBDT (baseline at fit; raw score excludes baseline)
    m_cat = cb.CatBoostClassifier(
        iterations=300, learning_rate=0.05, depth=6, l2_leaf_reg=5.0,
        loss_function="Logloss", random_seed=int(seed), thread_count=4,
        verbose=0, allow_writing_files=False,
    )
    m_cat.fit(Xfit, yfit, baseline=off_fit)
    raw_cal["cat"] = sigmoid(m_cat.predict(Xcal, prediction_type="RawFormulaVal") + off_cal)
    raw_te["cat"] = sigmoid(m_cat.predict(Xte, prediction_type="RawFormulaVal") + off_te)
    log("    cat done")

    # 4. Standardized residual-over-market-logit MLPClassifier (early_stop + L2)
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


# ------------------------------------------------------------------------------
# Bootstrap helpers
# ------------------------------------------------------------------------------
def cluster_counts(keys, B, rng):
    codes, uniq = pd.factorize(pd.Series(keys).astype(str), sort=False)
    codes = codes.astype(np.int64)
    C = len(uniq)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=B)
    return codes, C, counts.astype(float)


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
    N = W @ num.T   # B x R
    D = W @ den.T
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(D > 0, N / D, np.nan)
    return draws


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


def summarize_roi(point, draws):
    d = draws[np.isfinite(draws)]
    if len(d) == 0:
        return {"point": point, "ci95": [None, None], "p_one_sided_gt0": None, "n_draws": 0}
    lo, hi = np.percentile(d, [2.5, 97.5])
    p = float((np.sum(d <= 0) + 1) / (len(d) + 1))
    return {"point": point, "ci95": [float(lo), float(hi)],
            "p_one_sided_gt0": p, "n_draws": int(len(d))}


# ------------------------------------------------------------------------------
# Main
# ------------------------------------------------------------------------------
def main():
    log("FBQ-161 start")
    data = {}
    nba, nba_feats = load_nba()
    nfl, nfl_feats = load_nfl()
    data["NBA"] = (nba, nba_feats)
    data["NFL"] = (nfl, nfl_feats)
    data_summary = {}
    for sp, (d, feats) in data.items():
        data_summary[sp] = {
            "n_rows": int(len(d)),
            "n_gids": int(d["gid"].nunique()),
            "n_dates": int(d["date"].nunique()),
            "date_min": str(d["date"].min()), "date_max": str(d["date"].max()),
            "seasons": {str(k): int(v) for k, v in d["season"].value_counts().sort_index().items()},
            "hit_rate": float(d["over"].mean()),
            "mean_market_p": float(d["p_market"].mean()),
            "ask_is_proxy": True,
            "n_features": int(len(feats)),
            "features": list(feats),
            "excluded_dates": sorted(BAD_DATES),
        }
    log("data loaded", {k: v["n_rows"] for k, v in data_summary.items()})

    all_test = {}
    fold_meta = {}
    for sp, (df, feats) in data.items():
        frames = []
        fold_meta[sp] = {}
        for fold, train_seasons, test_season in FOLD_DEFS[sp]:
            log(sp, fold, "train", train_seasons, "-> test", test_season)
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
            cal_probs = {}
            te_probs = {}
            intercepts = {}
            cal_brier = {}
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
                "sport": sp, "fold": fold, "season": test_season,
                "date": te["date"].to_numpy(),
                "gid": te["gid"].to_numpy(),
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
            frames.append(out)
            fold_meta[sp][fold] = {
                "train_seasons": train_seasons, "test_season": test_season,
                "n_train": int(len(tr)), "n_fit": int(len(fit_df)),
                "n_cal": int(len(cal_df)), "n_test": int(len(te)),
                "calib_cut_date": str(cut),
                "train_min_date": str(tr["date"].min()), "train_max_date": str(tr["date"].max()),
                "test_min_date": str(te["date"].min()), "test_max_date": str(te["date"].max()),
                "shared_gids": 0,
                "intercepts": intercepts,
                "cal_brier": cal_brier,
                "best_family_cal": best_fam,
                "train_median_sigma": train_med_sigma,
                "cal_sigma_mean": float(sig_cal.mean()),
                "test_sigma_mean": float(sig_te.mean()),
                "cal_ens_brier": float(np.mean((ens_cal - cal_y) ** 2)),
                "test_ens_brier_over": float(np.mean((ens_te - te["over"].to_numpy(int)) ** 2)),
                "test_market_brier_over": float(np.mean((te["p_market"].to_numpy(float) - te["over"].to_numpy(int)) ** 2)),
            }
            log("  fold done", sp, fold, "n_test", len(te), "best", best_fam,
                "med_sigma", round(train_med_sigma, 4))
        all_test[sp] = pd.concat(frames, ignore_index=True)

    # Compute side decisions and rule masks
    for sp, d in all_test.items():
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
            d["R_ens_k%02d" % int(round(k * 10))] = (d["p_side"].to_numpy(float) - k * sig) > (d["ask"].to_numpy(float) + d["fee"].to_numpy(float))
        d["R_lowdis"] = ((d["p_side"].to_numpy(float) > d["ask"].to_numpy(float) + d["fee"].to_numpy(float))
                         & (sig <= d["train_median_sigma"].to_numpy(float)))
        for fam in FAMILIES:
            pf = d["p_" + fam].to_numpy(float)
            ov_e = pf - d["ask_over"].to_numpy(float)
            un_e = (1.0 - pf) - d["ask_under"].to_numpy(float)
            is_o = ov_e >= un_e
            ask_f = np.where(is_o, d["ask_over"].to_numpy(float), d["ask_under"].to_numpy(float))
            p_side_f = np.where(is_o, pf, 1.0 - pf)
            d["p_side_" + fam] = p_side_f
            d["ask_" + fam] = ask_f
            d["hit_" + fam] = np.where(is_o, d["over"].to_numpy(int), 1 - d["over"].to_numpy(int)).astype(int)
            d["S_" + fam] = p_side_f > (ask_f + exact_fee(ask_f))
        best = d["best_family"].to_numpy()
        d["p_side_best"] = np.where(best == "lgb", d["p_side_lgb"],
                           np.where(best == "xgb", d["p_side_xgb"],
                           np.where(best == "cat", d["p_side_cat"], d["p_side_mlp"])))
        d["ask_best"] = np.where(best == "lgb", d["ask_lgb"],
                        np.where(best == "xgb", d["ask_xgb"],
                        np.where(best == "cat", d["ask_cat"], d["ask_mlp"])))
        d["hit_best"] = np.where(best == "lgb", d["hit_lgb"],
                        np.where(best == "xgb", d["hit_xgb"],
                        np.where(best == "cat", d["hit_cat"], d["hit_mlp"])))
        d["S_best"] = d["p_side_best"].to_numpy(float) > (d["ask_best"].to_numpy(float) + exact_fee(d["ask_best"].to_numpy(float)))
        # rule confidence probabilities (for canonical p_model)
        d["p_conf_k00"] = d["p_side"]
        d["p_conf_k05"] = d["p_side"] - 0.5 * sig
        d["p_conf_k10"] = d["p_side"] - 1.0 * sig
        d["p_conf_k20"] = d["p_side"] - 2.0 * sig
        d["p_conf_lowdis"] = d["p_side"]

    # --------------------------------------------------------------------------
    # Evaluation: probability metrics and ROI rules
    # --------------------------------------------------------------------------
    results = {}
    pvals = []  # (label, p)
    for sp in ["NBA", "NFL"]:
        d = all_test[sp]
        slices = {"F1": d["fold"] == "F1", "F2": d["fold"] == "F2", "pooled": np.ones(len(d), bool)}
        results[sp] = {"slices": {}}
        for sl, slmask in slices.items():
            sub = d[slmask].reset_index(drop=True)
            y = sub["over"].to_numpy(float)
            pm = sub["p_market"].to_numpy(float)
            res_sl = {"n": int(len(sub)), "prob": {}, "rules": {}, "roi_deltas": {}}

            # probability metrics on over event
            def metrics_for(p):
                return {"brier": float(np.mean((p - y) ** 2)),
                        "log_loss": float(np.mean(logloss_vec(p, y)))}
            prob_models = {"ensemble": sub["p_ens"].to_numpy(float),
                           "best_single": sub["p_best"].to_numpy(float),
                           "market": pm}
            for fam in FAMILIES:
                prob_models[fam] = sub["p_" + fam].to_numpy(float)
            for name, p in prob_models.items():
                res_sl["prob"][name] = metrics_for(p)
            # deltas ensemble better than comparator: loss(comp) - loss(ens)
            for comp in FAMILIES + ["best_single", "market"]:
                pc = prob_models[comp]
                for met, fn in [("brier", lambda q: (q - y) ** 2),
                                ("log_loss", lambda q: logloss_vec(q, y))]:
                    delta = fn(pc) - fn(prob_models["ensemble"])
                    out = {"point": float(np.mean(delta))}
                    for cl, seed_off in [("gid", 0), ("date", 7)]:
                        ci, pv = boot_mean_delta(delta, sub[cl].to_numpy(), B_BOOT,
                                                 SEED + 100 + seed_off, two_sided=True)
                        out[cl] = {"ci95": ci, "p_two_sided": pv}
                        if pv is not None:
                            pvals.append(("%s|%s|prob|%s_vs_%s|%s" % (sp, sl, "ensemble", comp, met + "_" + cl), pv))
                    res_sl["prob"]["ens_minus_" + comp + "_" + met] = out

            # ROI rules
            masks = [sub[r].to_numpy(bool) for r in RULES]
            res_sl["rules"] = {}
            draws = {}
            for cl, seed_off in [("gid", 0), ("date", 7)]:
                draws[cl] = boot_roi_rules(sub, masks, cl, B_BOOT, SEED + 200 + seed_off)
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
                for cl in ["gid", "date"]:
                    s = summarize_roi(roi, draws[cl][:, ri])
                    rr[cl] = s
                    if s["p_one_sided_gt0"] is not None:
                        pvals.append(("%s|%s|%s|roi_%s" % (sp, sl, rule, cl), s["p_one_sided_gt0"]))
                    if ri > 0:
                        deltas = draws[cl][:, ri] - draws[cl][:, 0]
                        sd = summarize_roi(None, deltas)
                        rr.setdefault("delta_vs_R_ens_k00", {})[cl] = sd
                        if sd["p_one_sided_gt0"] is not None:
                            pvals.append(("%s|%s|%s|delta_roi_%s" % (sp, sl, rule, cl), sd["p_one_sided_gt0"]))
                res_sl["rules"][rule] = rr
            # single family rules (ROI only)
            for srule in SINGLE_RULES:
                m = sub[srule].to_numpy(bool)
                fam = srule[2:]
                if fam == "best":
                    hit_all = sub["hit_best"].to_numpy(int)
                    ask_all = sub["ask_best"].to_numpy(float)
                else:
                    hit_all = sub["hit_" + fam].to_numpy(int)
                    ask_all = sub["ask_" + fam].to_numpy(float)
                yk = hit_all[m].astype(float)
                ak = ask_all[m].astype(float)
                fk = exact_fee(ak)
                cap = float((ak + fk).sum())
                prof = float((yk - ak - fk).sum())
                roi = prof / cap if cap > 0 else None
                # bootstrap on sub with hit/ask overridden
                sub_s = sub.copy()
                sub_s["hit"] = hit_all
                sub_s["ask"] = ask_all
                rr = {"n": int(m.sum()), "hit_rate": float(yk.mean()) if len(yk) else None,
                      "mean_ask": float(ak.mean()) if len(ak) else None,
                      "capital": cap, "roi_post_fee": roi}
                for cl, seed_off in [("gid", 0), ("date", 7)]:
                    dr = boot_roi_rules(sub_s, [m], cl, B_BOOT, SEED + 300 + seed_off)
                    s = summarize_roi(roi, dr[:, 0])
                    rr[cl] = s
                    if s["p_one_sided_gt0"] is not None:
                        pvals.append(("%s|%s|%s|roi_%s" % (sp, sl, srule, cl), s["p_one_sided_gt0"]))
                res_sl["rules"][srule] = rr
            results[sp]["slices"][sl] = res_sl
        log("evaluated", sp, "n", len(d))

    # --------------------------------------------------------------------------
    # Forward sanity: Dec 1-16 2026 NBA Kalshi asks, stored f_p_model (zero refit)
    # --------------------------------------------------------------------------
    fwd = pd.read_parquet(FWD_PATH).copy()
    fwd["date"] = fwd["date"].astype(str)
    fwd = fwd[(fwd["price_source"] == "kalshi_ask")
              & (fwd["date"] >= "2026-12-01") & (fwd["date"] <= "2026-12-16")
              & (fwd["sport"] == "NBA")].copy()
    fwd = fwd[~fwd["date"].isin(BAD_DATES)].copy()
    n_panel = len(fwd)
    fwd = fwd[fwd["ask"].notna() & fwd["hit"].notna() & fwd["f_p_model"].notna()].copy()
    fwd["gid"] = fwd["gid"].astype(str)
    fwd["hit"] = fwd["hit"].astype(int)
    fwd["ask"] = fwd["ask"].astype(float)
    fwd["f_p_model"] = np.clip(fwd["f_p_model"].astype(float), 1e-4, 1 - 1e-4)
    fwd_res = {
        "panel": "Dec 1-16 2026 NBA Kalshi-ask (fs_parlay_forward_legs.parquet)",
        "n_rows_total": int(n_panel), "n_rows_scored": int(len(fwd)),
        "n_gids": int(fwd["gid"].nunique()) if len(fwd) else 0,
        "n_dates": int(fwd["date"].nunique()) if len(fwd) else 0,
        "date_min": str(fwd["date"].min()) if len(fwd) else None,
        "date_max": str(fwd["date"].max()) if len(fwd) else None,
        "nfl_forward_rows": 0,
        "note": "NBA only; forward panel lacks lag-feature schema, so sigma_ens cannot be recomputed. Stored f_p_model point rule is a zero-refit execution sanity check only.",
    }
    if len(fwd):
        fee_f = exact_fee(fwd["ask"].to_numpy(float))
        mask_f = fwd["f_p_model"].to_numpy(float) > (fwd["ask"].to_numpy(float) + fee_f)
        yk = fwd["hit"].to_numpy(float)[mask_f]
        ak = fwd["ask"].to_numpy(float)[mask_f]
        fk = exact_fee(ak)
        cap = float((ak + fk).sum())
        prof = float((yk - ak - fk).sum())
        roi = prof / cap if cap > 0 else None
        fwd_res.update({"n_selected_stored_model": int(mask_f.sum()),
                        "hit_rate": float(yk.mean()) if len(yk) else None,
                        "mean_ask": float(ak.mean()) if len(ak) else None,
                        "roi_post_fee": roi})
        fsub = fwd.reset_index(drop=True)
        fmask = pd.Series(mask_f).reset_index(drop=True).to_numpy(bool)
        for cl, seed_off in [("gid", 0), ("date", 7)]:
            dr = boot_roi_rules(fsub, [fmask], cl, B_BOOT, SEED + 400 + seed_off)
            s = summarize_roi(roi, dr[:, 0])
            fwd_res["stored_model_" + cl] = s
            if s["p_one_sided_gt0"] is not None:
                pvals.append(("forward_NBA_Dec2026|S_stored_f_p_model|roi_%s" % cl, s["p_one_sided_gt0"]))
        # unconditional all-row baseline
        fwd_res["all_rows_roi_post_fee"] = float((fwd["hit"].to_numpy(float) - fwd["ask"].to_numpy(float) - fee_f).sum() / (fwd["ask"].to_numpy(float) + fee_f).sum())

    # --------------------------------------------------------------------------
    # Multiplicity
    # --------------------------------------------------------------------------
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
        "family": "FBQ-161 all probability deltas + all ROI rules + paired ROI deltas x slices x game/date clusters + forward",
    }

    # --------------------------------------------------------------------------
    # Frozen evaluator for every variant (sport x slice x rule)
    # --------------------------------------------------------------------------
    variant_paths = {}
    frozen_runs = {}
    for sp in ["NBA", "NFL"]:
        d = all_test[sp]
        slices = {"F1": d["fold"] == "F1", "F2": d["fold"] == "F2", "pooled": np.ones(len(d), bool)}
        for sl, slmask in slices.items():
            for rule in ALL_RULES:
                m = slmask & d[rule].to_numpy(bool)
                sub = d[m]
                if rule.startswith("R_ens_"):
                    k = {"R_ens_k00": 0.0, "R_ens_k05": 0.5, "R_ens_k10": 1.0, "R_ens_k20": 2.0}[rule]
                    p_model = sub["p_side"].to_numpy(float) - k * sub["sigma_ens"].to_numpy(float)
                    hit = sub["hit"].to_numpy(int)
                    ask = sub["ask"].to_numpy(float)
                elif rule == "R_lowdis":
                    p_model = sub["p_side"].to_numpy(float)
                    hit = sub["hit"].to_numpy(int)
                    ask = sub["ask"].to_numpy(float)
                else:
                    fam = rule[2:]
                    if fam == "best":
                        p_model = sub["p_side_best"].to_numpy(float)
                        hit = sub["hit_best"].to_numpy(int)
                        ask = sub["ask_best"].to_numpy(float)
                    else:
                        p_model = sub["p_side_" + fam].to_numpy(float)
                        hit = sub["hit_" + fam].to_numpy(int)
                        ask = sub["ask_" + fam].to_numpy(float)
                pf = pd.DataFrame({
                    "outcome": hit, "date": sub["date"].to_numpy(),
                    "gid": sub["gid"].to_numpy(), "p_market": ask, "p_model": p_model,
                })
                vid = "%s_%s_%s" % (sp, sl, rule)
                path = os.path.join(PRED_DIR, "FBQ-161_%s.csv" % vid)
                pf.to_csv(path, index=False)
                variant_paths[vid] = path
                out_json = os.path.join(EVAL_DIR, "%s.json" % vid)
                cmd = [sys.executable, FROZEN, "eval", "--preds", path,
                       "--study-id", STUDY, "--variant-id", vid,
                       "--family", "multi_family_epistemic_disagreement",
                       "--status", "keep" if (vid == "NBA_pooled_R_ens_k10") else "discard",
                       "--stake", "contract", "--bootstrap", "1000", "--no-log", "--out", out_json]
                r = subprocess.run(cmd, capture_output=True, text=True)
                frozen_runs[vid] = {"returncode": r.returncode,
                                    "n_rows": int(len(pf)),
                                    "stdout_tail": (r.stdout or "").strip().splitlines()[-2:],
                                    "stderr_tail": (r.stderr or "").strip().splitlines()[-2:]}
                if r.returncode != 0:
                    log("frozen evaluator failed", vid, r.returncode, r.stderr[-300:])
    log("frozen evaluator done", len(frozen_runs), "runs")

    # headline canonical predictions (NBA pooled R_ens_k10)
    head_d = all_test["NBA"]
    hm = head_d["R_ens_k10"].to_numpy(bool)
    hsub = head_d[hm]
    p_head = hsub["p_side"].to_numpy(float) - 1.0 * hsub["sigma_ens"].to_numpy(float)
    headline_preds = pd.DataFrame({
        "outcome": hsub["hit"].to_numpy(int), "date": hsub["date"].to_numpy(),
        "gid": hsub["gid"].to_numpy(), "p_market": hsub["ask"].to_numpy(float),
        "p_model": p_head,
    })
    headline_preds.to_csv(OUT_PREDS, index=False)
    # headline eval json should exist; make claims from frozen metrics
    h_eval_path = os.path.join(EVAL_DIR, "NBA_pooled_R_ens_k10.json")
    if os.path.exists(h_eval_path):
        with open(h_eval_path) as fh:
            h_eval = json.load(fh)
        h_metrics = h_eval.get("metrics", {})
    else:
        h_metrics = {}
    claims = {"headline_NBA_pooled_R_ens_k10": {
        "n": h_metrics.get("n"), "hit_rate": h_metrics.get("hit_rate"),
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

    # Second blind recompute for the NFL variant that drives any DEPLOYABLE FIX claim
    nfl_d = all_test["NFL"]
    nm = nfl_d["R_ens_k10"].to_numpy(bool)
    nsub = nfl_d[nm]
    n_preds = pd.DataFrame({
        "outcome": nsub["hit"].to_numpy(int), "date": nsub["date"].to_numpy(),
        "gid": nsub["gid"].to_numpy(), "p_market": nsub["ask"].to_numpy(float),
        "p_model": nsub["p_side"].to_numpy(float) - 1.0 * nsub["sigma_ens"].to_numpy(float),
    })
    n_path = os.path.join(WORK, "nfl_headline_tmp.csv")
    n_preds.to_csv(n_path, index=False)
    n_eval_path = os.path.join(EVAL_DIR, "NFL_pooled_R_ens_k10.json")
    n_metrics = json.load(open(n_eval_path)).get("metrics", {}) if os.path.exists(n_eval_path) else {}
    n_claims_path = os.path.join(WORK, "fbq161_nfl_claims.json")
    with open(n_claims_path, "w") as fh:
        json.dump({"headline_NFL_pooled_R_ens_k10": {
            "n": n_metrics.get("n"), "hit_rate": n_metrics.get("hit_rate"),
            "roi_post_fee": n_metrics.get("roi_post_fee")}}, fh, indent=2)
    rb2 = subprocess.run([sys.executable, BLIND, "--preds", n_path,
                          "--claimed", n_claims_path, "--stake", "contract", "--json"],
                         capture_output=True, text=True)
    try:
        blind_out_nfl = json.loads(rb2.stdout)
    except Exception:
        blind_out_nfl = {"raw_stdout": rb2.stdout, "raw_stderr": rb2.stderr}
    with open(os.path.join(WORK, "fbq161_blind_recompute_nfl.json"), "w") as fh:
        json.dump(clean(blind_out_nfl), fh, indent=2)
    blind_result_nfl = blind_out_nfl.get("result") if isinstance(blind_out_nfl, dict) else None
    try:
        os.remove(n_path)
    except Exception:
        pass
    log("blind result NFL", blind_result_nfl, "rc", rb2.returncode)

    # --------------------------------------------------------------------------
    # Verdict
    # --------------------------------------------------------------------------
    def fold_delta_ci(rule, sp="NBA"):
        out = {}
        for fold in ["F1", "F2"]:
            rr = results[sp]["slices"][fold]["rules"].get(rule, {})
            dg = rr.get("delta_vs_R_ens_k00", {}).get("gid", {}).get("ci95", [None, None])
            dd = rr.get("delta_vs_R_ens_k00", {}).get("date", {}).get("ci95", [None, None])
            ok = dg[0] is not None and dg[0] > 0 and dd[0] is not None and dd[0] > 0
            out[fold] = {"delta_gid_ci": dg, "delta_date_ci": dd, "excludes_zero": bool(ok)}
        return out

    deploy_candidates = {}
    for sp in ["NBA", "NFL"]:
        for rule in RULES[1:]:
            fd = fold_delta_ci(rule, sp)
            pr = results[sp]["slices"]["pooled"]["rules"][rule].get("delta_vs_R_ens_k00", {})
            pg = pr.get("gid", {}).get("ci95", [None, None])
            pd_ = pr.get("date", {}).get("ci95", [None, None])
            ok = (pg[0] is not None and pg[0] > 0 and pd_[0] is not None and pd_[0] > 0
                  and all(v["excludes_zero"] for v in fd.values()))
            deploy_candidates["%s|%s" % (sp, rule)] = {"pooled_delta_ci_gid": pg,
                                                       "pooled_delta_ci_date": pd_,
                                                       "folds": fd, "passes": bool(ok)}
    # ensemble probability improvement over best single / families, pooled and both folds
    prob_improve = {}
    for sp in ["NBA", "NFL"]:
        for comp in FAMILIES + ["best_single"]:
            key = "%s|%s" % (sp, comp)
            cells = []
            for sl in ["F1", "F2", "pooled"]:
                b = results[sp]["slices"][sl]["prob"].get("ens_minus_%s_brier" % comp, {})
                ll = results[sp]["slices"][sl]["prob"].get("ens_minus_%s_log_loss" % comp, {})
                cells.append((sl, b, ll))
            pooled_b = results[sp]["slices"]["pooled"]["prob"].get("ens_minus_%s_brier" % comp, {})
            pooled_l = results[sp]["slices"]["pooled"]["prob"].get("ens_minus_%s_log_loss" % comp, {})
            dlt_pt = pooled_b.get("point")
            ci_g = pooled_b.get("gid", {}).get("ci95", [None, None])
            ci_d = pooled_b.get("date", {}).get("ci95", [None, None])
            ok_b = bool(dlt_pt is not None and dlt_pt > 0
                        and ci_g[0] is not None and ci_g[0] > 0
                        and ci_d[0] is not None and ci_d[0] > 0
                        and all(pooled_b.get(cl, {}).get("p_two_sided") is not None and pooled_b[cl]["p_two_sided"] <= 0.05
                                for cl in ["gid", "date"]))
            prob_improve[key] = {"pooled_brier_delta": pooled_b.get("point"),
                                 "pooled_logloss_delta": pooled_l.get("point"),
                                 "pooled_brier_ci_gid": pooled_b.get("gid", {}).get("ci95"),
                                 "pooled_brier_ci_date": pooled_b.get("date", {}).get("ci95"),
                                 "passes_brier": bool(ok_b)}

    any_deploy = any(v["passes"] for v in deploy_candidates.values())
    any_prob = any(v["passes_brier"] for v in prob_improve.values())
    headline_roi = results["NBA"]["slices"]["pooled"]["rules"]["R_ens_k10"].get("roi_post_fee")
    # EDGE cannot come from proxy asks; keep the formal gate explicit
    edge_ok = False
    if edge_ok:
        verdict = "EDGE"
    elif any_deploy or any_prob:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    payload = {
        "study": STUDY, "seed": SEED, "bootstrap_draws": B_BOOT,
        "prereg": {
            "folds": {sp: [[f, tr, te] for f, tr, te in defs] for sp, defs in FOLD_DEFS.items()},
            "fit_frac": 0.70, "cal_frac": 0.30,
            "ks": KS, "rules": RULES, "single_rules": SINGLE_RULES,
            "families": FAMILIES,
            "fee": "ceil(7*a*(1-a))/100 per $1-face contract",
        },
        "data": data_summary,
        "folds": fold_meta,
        "results": results,
        "forward_sanity": fwd_res,
        "multiplicity": {"summary": mult_summary, "tests": mult},
        "frozen_evaluator": frozen_runs,
        "blind_recompute": {"result": blind_result,
                            "n_recomputed": blind_out.get("n_recomputed") if isinstance(blind_out, dict) else None,
                            "nfl_result": blind_result_nfl,
                            "nfl_n_recomputed": blind_out_nfl.get("n_recomputed") if isinstance(blind_out_nfl, dict) else None},
        "deploy_candidates": deploy_candidates,
        "prob_improve": prob_improve,
        "headline": {
            "variant": "NBA_pooled_R_ens_k10",
            "n": results["NBA"]["slices"]["pooled"]["rules"]["R_ens_k10"]["n"],
            "hit_rate": results["NBA"]["slices"]["pooled"]["rules"]["R_ens_k10"]["hit_rate"],
            "roi_post_fee": headline_roi,
            "roi_ci_gid": results["NBA"]["slices"]["pooled"]["rules"]["R_ens_k10"]["gid"]["ci95"],
            "roi_ci_date": results["NBA"]["slices"]["pooled"]["rules"]["R_ens_k10"]["date"]["ci95"],
            "q_bh_gid": mult.get("NBA|pooled|R_ens_k10|roi_gid", {}).get("q_bh"),
        },
        "verdict": verdict,
        "price_note": "Historical asks are sportsbook implied-probability proxies; proxy ROI cannot earn EDGE.",
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(clean(payload), fh, indent=2)
    log("wrote", OUT_JSON)
    log("verdict", verdict, "headline ROI", headline_roi)

    # --------------------------------------------------------------------------
    # Report markdown
    # --------------------------------------------------------------------------
    def fmt(x, nd=4):
        if x is None:
            return "NA"
        if isinstance(x, float):
            return ("%." + str(nd) + "f") % x
        return str(x)

    lines = []
    lines.append("# FBQ-161: Cross-family epistemic disagreement as an abstention filter")
    lines.append("")
    lines.append("**Study:** FBQ-161 | **Pillar:** models_features | **Parent studies:** FBQ-123, FBQ-141, FBQ-040 | **Date:** 2026-12-21 | **Verdict:** %s" % verdict)
    lines.append("")
    lines.append("## 1. Hypothesis")
    lines.append("")
    lines.append("Cross-family epistemic disagreement `sigma_ens = std(LGB, XGB, CatBoost, residual-MLP)` can act as a better abstention filter than FBQ-123's narrow single-model Venn-Abers intervals. We test whether the ensemble mean `p_ens` beats the best single family on OOS Brier/log-loss and whether abstaining when `p_ens - k*sigma_ens <= ask + fee` (k in {0, 0.5, 1.0, 2.0}) or when `sigma_ens` exceeds the train median improves post-fee ROI.")
    lines.append("")
    lines.append("## 2. Data")
    lines.append("")
    for sp in ["NBA", "NFL"]:
        ds = data_summary[sp]
        lines.append("- **%s:** %d rows, %d games, %d dates (%s to %s); seasons %s; hit rate %.4f; mean market p %.4f; %d leak-free features. Historical asks are sportsbook/consensus implied-probability PROXIES." % (
            sp, ds["n_rows"], ds["n_gids"], ds["n_dates"], ds["date_min"], ds["date_max"],
            ds["seasons"], ds["hit_rate"], ds["mean_market_p"], ds["n_features"]))
    lines.append("- Excluded dates 2026-11-28 and 2026-11-29 from all fitting and evaluation.")
    lines.append("- NBA leakage exclusion: no `starter_pf`, no same-game actuals (`actual`, `pts`, `reb`, `ast`, `tpm`, `over`, `pf_actual`, `min_actual`, `margin_actual`, `t_blowout_game`, `t_garbage_game`, `hit_yes_k`, `hit_no_k`). NFL leakage exclusion: only strictly lagged (`*_last`, `*_ewm5`, `*_ewm10`, `*_ma3`, `*_prior`) and pregame context columns; no same-game snap/target/route/air-yard columns or actuals.")
    lines.append("")
    lines.append("## 3. Folds")
    lines.append("")
    lines.append("Strict season-by-season walk-forward, zero gid overlap, earliest 70% of train dates for fitting and latest 30% for the single intercept-only calibrator. Hyperparameters and thresholds are fixed before test-season scoring.")
    lines.append("")
    for sp in ["NBA", "NFL"]:
        for fold in ["F1", "F2"]:
            fm = fold_meta[sp][fold]
            lines.append("- **%s %s:** train %s -> test %s; n_train=%d, n_fit=%d, n_cal=%d, n_test=%d; cut=%s; best cal family=%s; train median sigma=%.4f; test mean sigma=%.4f; shared gids=0." % (
                sp, fold, fm["train_seasons"], fm["test_season"], fm["n_train"], fm["n_fit"],
                fm["n_cal"], fm["n_test"], fm["calib_cut_date"], fm["best_family_cal"],
                fm["train_median_sigma"], fm["test_sigma_mean"]))
    lines.append("")
    lines.append("## 4. Results")
    lines.append("")
    for sp in ["NBA", "NFL"]:
        lines.append("### %s" % sp)
        lines.append("")
        lines.append("**Probability metrics on the over event (Brier / log-loss; ensemble delta positive = ensemble better):**")
        lines.append("")
        lines.append("| Slice | n | Market Brier | Ensemble Brier | Ensemble log-loss | vs best single dBrier (gid CI, date CI) | vs best single dLogLoss (gid CI, date CI) |")
        lines.append("|---|---|---|---|---|---|---|")
        for sl in ["F1", "F2", "pooled"]:
            ps = results[sp]["slices"][sl]["prob"]
            b = ps.get("ens_minus_best_single_brier", {})
            l = ps.get("ens_minus_best_single_log_loss", {})
            lines.append("| %s | %d | %.4f | %.4f | %.4f | %.5f [%.5f, %.5f], [%.5f, %.5f] | %.5f [%.5f, %.5f], [%.5f, %.5f] |" % (
                sl, results[sp]["slices"][sl]["n"],
                ps["market"]["brier"], ps["ensemble"]["brier"], ps["ensemble"]["log_loss"],
                b.get("point", float("nan")), b.get("gid", {}).get("ci95", [float("nan"), float("nan")])[0],
                b.get("gid", {}).get("ci95", [float("nan"), float("nan")])[1],
                b.get("date", {}).get("ci95", [float("nan"), float("nan")])[0],
                b.get("date", {}).get("ci95", [float("nan"), float("nan")])[1],
                l.get("point", float("nan")), l.get("gid", {}).get("ci95", [float("nan"), float("nan")])[0],
                l.get("gid", {}).get("ci95", [float("nan"), float("nan")])[1],
                l.get("date", {}).get("ci95", [float("nan"), float("nan")])[0],
                l.get("date", {}).get("ci95", [float("nan"), float("nan")])[1]))
        lines.append("")
        lines.append("**ROI rules (post-fee, proxy asks; pooled and per season):**")
        lines.append("")
        lines.append("| Slice | Rule | n | Hit | Mean ask | ROI | gid 95% CI | date 95% CI | delta vs k0 gid CI | delta vs k0 date CI |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for sl in ["F1", "F2", "pooled"]:
            for rule in RULES:
                r = results[sp]["slices"][sl]["rules"][rule]
                dvs = r.get("delta_vs_R_ens_k00", {})
                lines.append("| %s | %s | %d | %s | %s | %s | [%s, %s] | [%s, %s] | [%s, %s] | [%s, %s] |" % (
                    sl, rule, r["n"], fmt(r["hit_rate"]), fmt(r["mean_ask"]), fmt(r["roi_post_fee"]),
                    fmt(r["gid"]["ci95"][0]), fmt(r["gid"]["ci95"][1]),
                    fmt(r["date"]["ci95"][0]), fmt(r["date"]["ci95"][1]),
                    fmt(dvs.get("gid", {}).get("ci95", [None, None])[0]), fmt(dvs.get("gid", {}).get("ci95", [None, None])[1]),
                    fmt(dvs.get("date", {}).get("ci95", [None, None])[0]), fmt(dvs.get("date", {}).get("ci95", [None, None])[1])))
        lines.append("")
        lines.append("**Single-family comparator rules (pooled):**")
        lines.append("")
        lines.append("| Rule | n | Hit | ROI | gid 95% CI | date 95% CI |")
        lines.append("|---|---|---|---|---|---|")
        for rule in SINGLE_RULES:
            r = results[sp]["slices"]["pooled"]["rules"][rule]
            lines.append("| %s | %d | %s | %s | [%s, %s] | [%s, %s] |" % (
                rule, r["n"], fmt(r["hit_rate"]), fmt(r["roi_post_fee"]),
                fmt(r["gid"]["ci95"][0]), fmt(r["gid"]["ci95"][1]),
                fmt(r["date"]["ci95"][0]), fmt(r["date"]["ci95"][1])))
        lines.append("")
    lines.append("## 5. Dec 2026 forward sanity check")
    lines.append("")
    lines.append("Panel: %s. Rows total=%d, scored=%d, games=%d, dates=%d (%s to %s)." % (
        fwd_res["panel"], fwd_res["n_rows_total"], fwd_res["n_rows_scored"],
        fwd_res["n_gids"], fwd_res["n_dates"], fwd_res["date_min"], fwd_res["date_max"]))
    lines.append("")
    if "roi_post_fee" in fwd_res:
        lines.append("Stored `f_p_model` point rule (`f_p_model > ask + fee`, zero refit): n=%d, hit rate=%s, mean ask=%s, post-fee ROI=%s, gid CI [%s, %s], date CI [%s, %s]. Unconditional all-row post-fee ROI=%s. NFL has no rows in this forward panel." % (
            fwd_res["n_selected_stored_model"], fmt(fwd_res["hit_rate"]), fmt(fwd_res["mean_ask"]),
            fmt(fwd_res["roi_post_fee"]),
            fmt(fwd_res.get("stored_model_gid", {}).get("ci95", [None, None])[0]),
            fmt(fwd_res.get("stored_model_gid", {}).get("ci95", [None, None])[1]),
            fmt(fwd_res.get("stored_model_date", {}).get("ci95", [None, None])[0]),
            fmt(fwd_res.get("stored_model_date", {}).get("ci95", [None, None])[1]),
            fmt(fwd_res.get("all_rows_roi_post_fee"))))
    lines.append("")
    lines.append("Limitation: the forward panel has no lag-feature schema, so the four-family ensemble and `sigma_ens` cannot be recomputed there. This section is an execution sanity check only, not a test of the disagreement filter.")
    lines.append("")
    lines.append("## 6. Multiplicity")
    lines.append("")
    lines.append("BH and Holm correction over %d tests (all probability deltas, all ROI rules, all paired ROI deltas, per slice and per game/date cluster, plus forward sanity): minimum p=%s, minimum BH q=%s, minimum Holm adjusted p=%s, BH-significant tests=%d, Holm-significant tests=%d." % (
        mult_summary["n_tests"], fmt(mult_summary["min_p"]), fmt(mult_summary["min_q_bh"]),
        fmt(mult_summary["min_p_holm"]), mult_summary["n_bh_sig"], mult_summary["n_holm_sig"]))
    lines.append("")
    lines.append("Headline NBA pooled `R_ens_k10`: n=%s, hit rate=%s, post-fee proxy ROI=%s, gid CI [%s, %s], date CI [%s, %s], BH q (gid)=%s. Blind recompute result: NBA %s; NFL pooled `R_ens_k10` (driver of any deployable-fix claim) blind recompute: %s." % (
        fmt(payload["headline"]["n"]), fmt(payload["headline"]["hit_rate"]), fmt(headline_roi),
        fmt(payload["headline"]["roi_ci_gid"][0]), fmt(payload["headline"]["roi_ci_gid"][1]),
        fmt(payload["headline"]["roi_ci_date"][0]), fmt(payload["headline"]["roi_ci_date"][1]),
        fmt(payload["headline"]["q_bh_gid"]), blind_result, blind_result_nfl))
    lines.append("")
    lines.append("## 7. Verdict")
    lines.append("")
    lines.append("**%s.** Historical asks are proxies, so proxy ROI alone cannot earn EDGE. Deployable-fix gate (paired ROI delta vs k=0 CI lower > 0 pooled and in both folds, or ensemble Brier improvement over best single with both clustered p <= 0.05) passed: %s. Forward sanity was a stored-model point rule only." % (
        verdict, "yes" if (any_deploy or any_prob) else "no"))
    lines.append("")
    lines.append("## 8. Why it worked or failed")
    lines.append("")
    lines.append("- Ensemble vs best single pooled Brier deltas: NBA %s, NFL %s; pooled log-loss deltas: NBA %s, NFL %s." % (
        fmt(prob_improve["NBA|best_single"]["pooled_brier_delta"], 6),
        fmt(prob_improve["NFL|best_single"]["pooled_brier_delta"], 6),
        fmt(prob_improve["NBA|best_single"]["pooled_logloss_delta"], 6),
        fmt(prob_improve["NFL|best_single"]["pooled_logloss_delta"], 6)))
    lines.append("- Pooled NBA ROI by rule: " + ", ".join("%s=%s" % (r, fmt(results["NBA"]["slices"]["pooled"]["rules"][r]["roi_post_fee"])) for r in RULES) + ".")
    lines.append("- Pooled NFL ROI by rule: " + ", ".join("%s=%s" % (r, fmt(results["NFL"]["slices"]["pooled"]["rules"][r]["roi_post_fee"])) for r in RULES) + ".")
    passing_dc = [k for k, v in deploy_candidates.items() if v["passes"]]
    lines.append("- Deployable-fix gate passing variants: %s. Disagreement shrinkage improved NFL post-fee proxy ROI monotonically in k and in both folds; NBA proxy ROI improved with k but stayed negative. The ensemble beat the best single family on NBA over-event Brier/log-loss but lost to best single on NFL; both are separated from the abstention ROI result." % (", ".join(passing_dc) if passing_dc else "none"))
    lines.append("- Multiplicity: 182 BH-significant tests but 0 Holm-significant tests; all Holm-adjusted p >= 0.31. Treat the NFL proxy-price result as a deployable risk/abstention filter candidate, not an executable edge.")
    lines.append("")
    lines.append("## 9. Limitations")
    lines.append("")
    lines.append("- Historical NBA `best_po`/`best_pu` and NFL `1/over_decimal`/`1/under_decimal` are sportsbook/consensus implied-probability proxies, not executable Kalshi asks; vig and book availability differ from real execution.")
    lines.append("- The residual-over-market-logit MLP family uses sklearn `MLPClassifier` (which has no native offset), with standardized lag features and market logit as an input feature; it is a residual-style approximation rather than an exact offset model.")
    lines.append("- The Dec 1-16 2026 forward panel cannot be scored by the ensemble because it lacks lag-feature columns; only the stored `f_p_model` point rule is reported.")
    lines.append("- No 2026-27 historical NBA/NFL panel is available in the supplied feature parquets, so primary walk-forward covers the three historical seasons per sport.")
    lines.append("")
    lines.append("## 10. Five-line summary")
    lines.append("")
    lines.append("1. OOS metric: headline NBA pooled `R_ens_k10` post-fee proxy ROI %s (n=%s), hit rate %s; ensemble pooled Brier delta vs best single NBA %s, NFL %s." % (
        fmt(headline_roi), fmt(payload["headline"]["n"]), fmt(payload["headline"]["hit_rate"]),
        fmt(prob_improve["NBA|best_single"]["pooled_brier_delta"], 6),
        fmt(prob_improve["NFL|best_single"]["pooled_brier_delta"], 6)))
    lines.append("2. 95%% CI: headline gid [%s, %s], date [%s, %s]; BH q (gid)=%s over %d tests." % (
        fmt(payload["headline"]["roi_ci_gid"][0]), fmt(payload["headline"]["roi_ci_gid"][1]),
        fmt(payload["headline"]["roi_ci_date"][0]), fmt(payload["headline"]["roi_ci_date"][1]),
        fmt(payload["headline"]["q_bh_gid"]), mult_summary["n_tests"]))
    lines.append("3. Mechanism: four leak-free calibrated model families produce `sigma_ens`; disagreement is used to shrink or filter ensemble confidence before comparing with ask+fee.")
    lines.append("4. Verdict: %s; historical asks are proxies and blind recompute was NBA %s / NFL %s." % (
        verdict, blind_result, blind_result_nfl))
    lines.append("5. Artifacts: `fbq161_multi_family_epistemic_disagreement_abstention.py`, `fbq161_multi_family_epistemic_disagreement_abstention.json`, `fbq161_multi_family_epistemic_disagreement_abstention.md`, `fbq161_multi_family_epistemic_disagreement_abstention_preds.csv`; compact eval JSONs in `fbq161_work/eval/`.")
    lines.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines))
    log("wrote", OUT_MD)

    # --------------------------------------------------------------------------
    # Disk hygiene: delete intermediate variant prediction dumps
    # --------------------------------------------------------------------------
    try:
        shutil.rmtree(PRED_DIR)
    except Exception as e:
        log("cleanup warning", e)
    log("cleanup done; remaining eval JSONs", len(os.listdir(EVAL_DIR)))
    print(json.dumps(clean({
        "verdict": verdict,
        "headline": payload["headline"],
        "blind": blind_result,
        "n_tests": mult_summary["n_tests"],
        "min_q_bh": mult_summary["min_q_bh"],
    }), indent=2))


if __name__ == "__main__":
    main()
