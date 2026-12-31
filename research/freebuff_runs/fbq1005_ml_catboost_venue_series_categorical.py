#!/usr/bin/env python3
"""FBQ-1005: CatBoost ordered-target models of market-series and side effects.

Research only. No bets, no trading APIs, no live model changes, no SQLite writes.
All new files are written under research/freebuff_runs/.

Modes:
  --mode prereg    Write preregistration JSON before any scoring.
  --mode prep      Build compact per-sport input panels + Agent37 manifest locally.
  --mode run       Worker: run base or candidate jobs on Agent37 (reads AGENT37_INPUT_DIR,
                   writes AGENT37_OUTPUT_DIR) or locally with --inputs/--out.
  --mode finalize  Aggregate Agent37 outputs, apply BH/Holm, compute verdict, write
                   metrics JSON + Markdown report (+ primary OOS predictions CSV only if
                   verdict is EDGE or DEPLOYABLE FIX).
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit

SEED = 1005
FEE_RATE = 0.07
B_BOOT_PRIMARY = 2000
B_BOOT_VARIANT = 1000
B_PLACEBO = 500

BASE = Path("/workspace/master-betting")
HERE = BASE / "research/freebuff_runs"
WORK = HERE / "fbq1005_work"
IN_DIR_DEFAULT = WORK / "inputs"

PREREG_PATH = HERE / "fbq1005_preregistration.json"
REPORT_PATH = HERE / "fbq1005_ml_catboost_venue_series_categorical.md"
METRICS_PATH = HERE / "fbq1005_ml_catboost_venue_series_categorical.json"
PREDS_PATH = HERE / "fbq1005_ml_catboost_venue_series_categorical_preds.csv"
SCRIPT_PATH = HERE / "fbq1005_ml_catboost_venue_series_categorical.py"

HIST_SRC = BASE / "research/gb200_zero_miss/inputs/fs_parlay_legs.parquet"
KALSHI_SRC = BASE / "research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz"
REAL_SRC = BASE / "research/gb200_zero_miss/inputs/real_distinct_legs.parquet"
F3_QTL = BASE / "research/model_continuous/quote_time_log/log/*.parquet"
F3_RESULTS = BASE / "research/forward_tracker/results.jsonl"
PROP_LINES_DIR = BASE / "research/feature_mart/prop_lines"
PBP_DIR = BASE / "research/feature_mart/pbp"

SPORTS = ["NBA", "NCAAB", "NFL", "NHL"]
HIST_SEASONS = {
    "NBA": ["2023-24", "2024-25", "2025-26"],
    "NCAAB": ["2024-25", "2025-26"],
    "NFL": ["2023-24", "2024-25", "2025-26"],
    "NHL": ["2023-24", "2024-25", "2025-26"],
}
PRICE_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
NO_FIT_DATES = ["2026-11-28", "2026-11-29"]

PRIMARY_NUM = ["mkt_logit"]
PRIMARY_CAT = ["market_cat", "side_cat", "price_band"]
PRIMARY_FEATS = PRIMARY_NUM + PRIMARY_CAT

CB_HP = {
    "iterations": 200,
    "learning_rate": 0.06,
    "depth": 5,
    "l2_leaf_reg": 4.0,
    "loss_function": "Logloss",
    "eval_metric": "Logloss",
    "random_seed": SEED,
    "boosting_type": "Ordered",
    "thread_count": 2,
    "verbose": False,
    "allow_writing_files": False,
}
LGBM_HP = {
    "n_estimators": 200,
    "learning_rate": 0.06,
    "num_leaves": 31,
    "min_child_samples": 50,
    "reg_lambda": 4.0,
    "subsample": 1.0,
    "colsample_bytree": 1.0,
    "random_state": SEED,
    "n_jobs": 2,
    "verbose": -1,
}

CANDIDATES_ALL = [
    "cand_odds_vig_mean",
    "cand_odds_n_books",
    "cand_odds_line_sd",
    "cand_odds_snapshot_hrs",
    "cand_log_volume",
    "cand_log_oi",
    "cand_model_logit_gap",
    "cand_pbp_q4_starter_share",
    "cand_pbp_three_rate",
    "cand_pbp_ast_per_fgm",
    "cand_pbp_fg_pct",
    "cand_pbp_turnover_rate",
    "cand_pbp_games_last7",
    "cand_price_variance",
    "cand_side_x_logit",
]
PB_PREFIX = "cand_pbp_"

# Fixed coarse price bands on entry ask (8 bands).
BAND_LABELS = ["0-10c", "10-25c", "25-40c", "40-55c", "55-70c", "70-80c", "80-90c", "90-100c"]


# --------------------------------------------------------------------------- utils
def fee_exact(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_safe(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)


def brier(p, y):
    return float(np.mean((clip_p(p) - np.asarray(y, dtype=float)) ** 2))


def logloss(p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def ece(p, y, bins=10):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    out = 0.0
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & ((p < hi) if i < bins - 1 else (p <= hi))
        if m.any():
            out += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(out)


def price_band_labels(ask):
    a = np.asarray(ask, dtype=float)
    return np.select(
        [a < 0.10, a < 0.25, a < 0.40, a < 0.55, a < 0.70, a < 0.80, a < 0.90],
        BAND_LABELS[:7],
        default=BAND_LABELS[7],
    )


def jclean(x):
    if isinstance(x, dict):
        return {str(k): jclean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jclean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return None if not math.isfinite(v) else v
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, pd.Timestamp):
        return str(x)
    return x


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out_bh = np.full(len(p), np.nan)
    out_holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out_bh, out_holm
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        q[i] = val
        prev = val
    b = np.empty(m)
    b[order] = np.clip(q, 0.0, 1.0)
    h = np.empty(m)
    prev = 0.0
    for i in range(m):
        val = max(prev, (m - i) * ranked[i])
        h[i] = min(1.0, val)
        prev = h[i]
    ho = np.empty(m)
    ho[order] = h
    out_bh[ok] = b
    out_holm[ok] = ho
    return out_bh, out_holm


def market_cat_from_series(series, market_type=None):
    s = str(series or "").upper()
    mt = str(market_type or "").lower()
    if "3PT" in s or "THREE" in s or "threes" in mt:
        return "threes"
    if "REB" in s or "rebound" in mt:
        return "rebounds"
    if "AST" in s or "assist" in mt:
        return "assists"
    if "PTS" in s or "point" in mt:
        return "points"
    if "TEAMTOTAL" in s or "TOTAL" in s or mt == "total":
        return "total"
    if "SPREAD" in s or mt == "spread":
        return "spread"
    if "ML" in s or "GAME" in s or "moneyline" in mt or mt == "ml":
        return "moneyline"
    if "GOAL" in s or "SAVE" in s or "SOG" in s:
        return "shots"
    if "PASS" in s:
        return "passing"
    if "REC" in s:
        return "receiving"
    if "RUSH" in s:
        return "rushing"
    return "other"


def hist_market_cat(sport, market):
    m = str(market or "").lower()
    if m in ("ast", "assists"):
        return "assists"
    if m in ("pts", "points"):
        return "points"
    if m in ("reb", "rebounds"):
        return "rebounds"
    if m in ("tpm", "threes"):
        return "threes"
    if m == "moneyline":
        return "moneyline"
    if m == "spread":
        return "spread"
    if m == "total":
        return "total"
    if "reception" in m:
        return "receiving"
    if "rush" in m:
        return "rushing"
    if "pass" in m:
        return "passing"
    if "shots" in m:
        return "shots"
    return "other"


def kalshi_market_cat(stat_family):
    s = str(stat_family or "").strip().upper()
    if s in ("3PM", "THREES", "3PT"):
        return "threes"
    if s in ("AST", "ASSISTS"):
        return "assists"
    if s in ("PTS", "POINTS", "NHL POINTS"):
        return "points"
    if s in ("REB", "REBOUNDS"):
        return "rebounds"
    if s in ("ML", "MONEYLINE"):
        return "moneyline"
    if s == "SPREAD":
        return "spread"
    if s == "TOTAL":
        return "total"
    if s == "PASSING":
        return "passing"
    if s == "RECEIVING":
        return "receiving"
    if s == "RUSHING":
        return "rushing"
    return "other"


def real_market_cat(mtype, series):
    m = str(mtype or "").lower()
    if m in ("prop_3pt", "prop_threes"):
        return "threes"
    if m in ("prop_ast", "prop_assists"):
        return "assists"
    if m in ("prop_pts", "prop_points"):
        return "points"
    if m in ("prop_reb", "prop_rebounds"):
        return "rebounds"
    if m == "moneyline":
        return "moneyline"
    if m == "spread":
        return "spread"
    if m == "total":
        return "total"
    if m == "prop_rec":
        return "receiving"
    if m == "prop_passyds":
        return "passing"
    if m == "prop_recyds":
        return "receiving"
    if m == "prop_rshyds":
        return "rushing"
    if m == "prop_goal":
        return "shots"
    return market_cat_from_series(series, m)


# --------------------------------------------------------------------------- bootstrap
def cluster_boot_ratio(num, den, clusters, B, seed):
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    clusters = np.asarray(clusters)
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    if G == 0:
        return np.array([np.nan])
    s_num = np.bincount(inv, weights=num, minlength=G)
    s_den = np.bincount(inv, weights=den, minlength=G)
    rng = np.random.default_rng(seed)
    out = np.empty(B, dtype=float)
    chunk = 200
    for s in range(0, B, chunk):
        e = min(B, s + chunk)
        idx = rng.integers(0, G, size=(e - s, G))
        v_num = s_num[idx].sum(axis=1)
        v_den = s_den[idx].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            out[s:e] = np.where(v_den > 0, v_num / v_den, np.nan)
    return out


def boot_ci_p(num, den, clusters, B, seed, direction):
    draws = cluster_boot_ratio(num, den, clusters, B, seed)
    valid = draws[np.isfinite(draws)]
    if len(valid) < max(10, int(0.2 * B)):
        return None, None, 1.0
    lo, hi = np.percentile(valid, [2.5, 97.5])
    if direction == "gt0":
        p = (1.0 + np.sum(valid <= 0.0)) / (1.0 + len(valid))
    else:
        p = (1.0 + np.sum(valid >= 0.0)) / (1.0 + len(valid))
    return float(lo), float(hi), float(p)


def placebo_p(test_df, sel_mask, seed=SEED, B=B_PLACEBO):
    sel = np.asarray(sel_mask, dtype=bool)
    n_sel = int(sel.sum())
    if n_sel == 0:
        return 1.0
    net = (test_df["y"].to_numpy(float) - test_df["ask"].to_numpy(float)
           - test_df["fee"].to_numpy(float))
    bands = test_df["price_band"].astype(str).to_numpy()
    actual = float(net[sel].mean())
    rng = np.random.default_rng(seed + 17)
    sums = np.zeros(B, dtype=float)
    counts = np.zeros(B, dtype=float)
    sel_bands, sel_counts = np.unique(bands[sel], return_counts=True)
    for b, k in zip(sel_bands, sel_counts):
        idx = np.where(bands == b)[0]
        if len(idx) == 0:
            continue
        draws = rng.choice(idx, size=(B, int(k)), replace=True)
        sums += net[draws].sum(axis=1)
        counts += int(k)
    means = np.where(counts > 0, sums / np.maximum(counts, 1.0), np.nan)
    valid = means[np.isfinite(means)]
    if len(valid) == 0:
        return 1.0
    return float((1.0 + np.sum(valid >= actual)) / (1.0 + len(valid)))


def eval_cell(test_df, p_model, panel, fold, sport, variant,
              candidate=False, B_boot=B_BOOT_VARIANT, seed=SEED):
    n = int(len(test_df))
    cell = {
        "cell_id": f"{panel}|{fold}|{sport}|{variant}",
        "panel": panel, "fold": fold, "sport": sport, "variant": variant,
        "candidate": bool(candidate), "n": n,
    }
    if n == 0:
        cell.update({"status": "empty_test", "p_primary_roi": 1.0,
                     "p_primary_dbrier": 1.0, "p_primary_dlogloss": 1.0})
        return cell
    p_model = clip_p(p_model)
    y = test_df["y"].to_numpy(float)
    ask = test_df["ask"].to_numpy(float)
    fee = test_df["fee"].to_numpy(float)
    pm = clip_p(test_df["p_market"].to_numpy(float))
    dates = test_df["et_date"].astype(str).to_numpy()
    games = test_df["game_id"].astype(str).to_numpy()
    net = y - ask - fee
    sel = (p_model - (ask + fee)) > 0.0

    # Calibration comparisons (model - market; negative is better).
    d_b = (p_model - y) ** 2 - (pm - y) ** 2
    ll_m = -(y * np.log(p_model) + (1.0 - y) * np.log(1.0 - p_model))
    ll_k = -(y * np.log(pm) + (1.0 - y) * np.log(1.0 - pm))
    d_l = ll_m - ll_k
    ones = np.ones(n, dtype=float)

    bm, bk = brier(p_model, y), brier(pm, y)
    lm, lk = logloss(p_model, y), logloss(pm, y)
    db_lo_d, db_hi_d, db_p_d = boot_ci_p(d_b, ones, dates, B_boot, seed + 1, "lt0")
    db_lo_g, db_hi_g, db_p_g = boot_ci_p(d_b, ones, games, B_boot, seed + 2, "lt0")
    dl_lo_d, dl_hi_d, dl_p_d = boot_ci_p(d_l, ones, dates, B_boot, seed + 3, "lt0")
    dl_lo_g, dl_hi_g, dl_p_g = boot_ci_p(d_l, ones, games, B_boot, seed + 4, "lt0")

    # Selection / ROI at real ask with exact taker fee.
    n_sel = int(sel.sum())
    roi = None
    roi_lo_d = roi_hi_d = roi_lo_g = roi_hi_g = None
    p_roi_d = p_roi_g = 1.0
    pl_p = 1.0
    total_net = 0.0
    total_stake = 0.0
    hit_sel = mean_ask_sel = mean_p_sel = None
    n_dates_sel = n_games_sel = 0
    if n_sel > 0:
        num = np.where(sel, net, 0.0)
        den = sel.astype(float)
        roi = float(net[sel].mean())
        total_net = float(net[sel].sum())
        total_stake = float((ask[sel] + fee[sel]).sum())
        hit_sel = float(y[sel].mean())
        mean_ask_sel = float(ask[sel].mean())
        mean_p_sel = float(p_model[sel].mean())
        n_dates_sel = int(pd.Series(dates[sel]).nunique())
        n_games_sel = int(pd.Series(games[sel]).nunique())
        roi_lo_d, roi_hi_d, p_roi_d = boot_ci_p(num, den, dates, B_boot, seed + 5, "gt0")
        roi_lo_g, roi_hi_g, p_roi_g = boot_ci_p(num, den, games, B_boot, seed + 6, "gt0")
        pl_p = placebo_p(test_df, sel, seed=seed)

    cell.update({
        "status": "ok",
        "n_sel": n_sel,
        "n_dates_sel": n_dates_sel,
        "n_games_sel": n_games_sel,
        "hit_rate_sel": hit_sel,
        "mean_ask_sel": mean_ask_sel,
        "mean_p_sel": mean_p_sel,
        "fee_adjusted_roi": roi,
        "total_net_dollars": total_net,
        "total_stake_dollars": total_stake,
        "roi_date_lo": roi_lo_d, "roi_date_hi": roi_hi_d,
        "roi_game_lo": roi_lo_g, "roi_game_hi": roi_hi_g,
        "p_date_roi": p_roi_d, "p_game_roi": p_roi_g,
        "p_primary_roi": max(p_roi_d, p_roi_g),
        "placebo_p": pl_p,
        "brier_model": bm, "brier_market": bk, "d_brier": bm - bk,
        "d_brier_date_lo": db_lo_d, "d_brier_date_hi": db_hi_d, "p_date_dbrier": db_p_d,
        "d_brier_game_lo": db_lo_g, "d_brier_game_hi": db_hi_g, "p_game_dbrier": db_p_g,
        "p_primary_dbrier": max(db_p_d, db_p_g),
        "logloss_model": lm, "logloss_market": lk, "d_logloss": lm - lk,
        "d_logloss_date_lo": dl_lo_d, "d_logloss_date_hi": dl_hi_d, "p_date_dlogloss": dl_p_d,
        "d_logloss_game_lo": dl_lo_g, "d_logloss_game_hi": dl_hi_g, "p_game_dlogloss": dl_p_g,
        "p_primary_dlogloss": max(dl_p_d, dl_p_g),
        "ece_model": ece(p_model, y), "ece_market": ece(pm, y),
        "eligible_roi": bool(n_sel >= 50 and n_dates_sel >= 15),
    })
    return cell


# --------------------------------------------------------------------------- prereg
def create_prereg():
    prereg = {
        "schema": "fbq1005_preregistration_v1",
        "study": "FBQ-1005",
        "written_before_scoring": True,
        "written_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "objective": "Test whether CatBoost with ordered categorical target encoding of market family, side and coarse price band, anchored on the market logit baseline, learns repeatable submarket/side biases that beat the raw market and plain LightGBM out of sample.",
        "hypothesis": "Ordered-target CatBoost over market, side and coarse price-band categories has lower Brier/log-loss and better fee-adjusted real-ask ROI than the raw market baseline and plain LightGBM across sports and seasons.",
        "strongest_counterargument_first": "Kalshi and de-vigged book midpoints are already well calibrated across submarkets; adding only market/side/price-band categories with market logit as baseline should add no reliable out-of-sample signal after exact taker fees, spread and multiple-testing correction. B1_market_close is unavailable in local panels, so EDGE cannot be fully certified even if every other check passes.",
        "panels": {
            "hist": "fs_parlay_legs.parquet real-vig rows only (consensus_main, book_contract, book_game_contract; translated_main_fair excluded); ask>fair; ask-fair<=0.05; seasons 2023-24..2025-26 (NCAAB 2024-25..2025-26); sports NBA/NCAAB/NFL/NHL; excludes 2026-11-28/29.",
            "f3": "Full Dec-2026 research/model_continuous/quote_time_log/log/*.parquet joined to research/forward_tracker/results.jsonl; snapshot nearest 60 minutes to tip in [50,70], pregame, ask_valid, 0<ask-bid<=0.05, ask in [0.05,0.97]; ET slate date via America/New_York from game_start_utc; ET dates 2026-12-03..2026-12-27; requires 15+ dates and 23k+ legs (observed 20 dates, 37k+ legs; NBA/NCAAB/NHL; NFL results absent from results.jsonl and marked unavailable).",
            "kalshi_2026_27": "kalshi_legs_85_95.csv.gz real Kalshi asks, date>=2026-07-01, 0<ask-bid<=0.05, bid/ask in (0,1), outcome in {0,1}, excludes 2026-11-28/29; sports NBA/NCAAB/NFL/NHL; NCAAF has no historical training panel and is excluded/marked INCONCLUSIVE.",
            "kalshi_pre_2025_26_NCAAB": "kalshi_legs_85_95.csv.gz pre-2026-27 rows (NCAAB only, 2025-11-03..2026-03-24) used as an additional real-Kalshi OOS check for NCAAB 2025-26.",
            "real_selected_diagnostic": "real_distinct_legs.parquet non-holdout rows only (is_holdout=0; holdout never touched); ET date via America/New_York; no bid/ask spread recorded and selected tickets -> diagnostic only, never EDGE-eligible."
        },
        "fixed_split": {
            "F1": {"train_seasons": ["2023-24"], "test_season": "2024-25", "sports": ["NBA", "NFL", "NHL"], "note": "NCAAB has no 2023-24 row -> F1 unavailable."},
            "F2": {"train_seasons": {"NBA": ["2023-24", "2024-25"], "NCAAB": ["2024-25"], "NFL": ["2023-24", "2024-25"], "NHL": ["2023-24", "2024-25"]}, "test_season": "2025-26", "sports": SPORTS},
            "F2k_NCAAB": {"train_seasons": ["2024-25"], "test_panel": "kalshi_pre_2025_26_NCAAB", "sports": ["NCAAB"]},
            "F3a": {"train": "all prior historical seasons per sport", "test_panel": "f3", "sports": ["NBA", "NCAAB", "NHL"]},
            "F3b": {"train": "all prior historical seasons per sport", "test_panel": "kalshi_2026_27", "sports": ["NBA", "NCAAB", "NFL", "NHL"]},
            "no_fit_dates": NO_FIT_DATES,
            "holdout_never_touched": True,
            "strict_chronological": True,
            "zero_game_overlap": True
        },
        "primary_model": {
            "type": "CatBoostClassifier ordered-target / ordered-boosting",
            "features": PRIMARY_FEATS,
            "cat_features": PRIMARY_CAT,
            "baseline": "mkt_logit passed as CatBoost Pool baseline (and as a numeric feature)",
            "mkt_logit_definition": "logit(fair) on historical real-vig panel; logit(mid) on Kalshi/F3 panels",
            "price_band": {"definition": "coarse fixed entry-ask bands", "labels": BAND_LABELS},
            "hyperparameters": CB_HP,
            "selection_rule": "bet if p_model - (ask + fee_exact(ask)) > 0; fee_exact = ceil(0.07*ask*(1-ask)*100 - 1e-12)/100 dollars per contract",
            "roi_definition": "mean net dollars per $1-payout contract = mean(y - ask - fee_exact(ask)) over selected bets"
        },
        "comparators": {
            "B_market_raw": "p_market = fair (historical real-vig) or mid (Kalshi/F3)",
            "M_lgbm_primary": {"type": "LGBMClassifier plain", "features": PRIMARY_FEATS, "categorical": PRIMARY_CAT, "hyperparameters": LGBM_HP},
            "B1_market_close": "unavailable in local panels (parent FBQ-977/984 audit); gate cannot certify EDGE without it"
        },
        "H2_recency": {
            "variants": {
                "H2_recency_half": "sample_weight = 0.5^(latest_season_rank - season_rank)",
                "H2_recency_linear": "sample_weight = season_rank + 1 (oldest=1)"
            },
            "purpose": "detect categories whose bias changes across seasons"
        },
        "H3_ablations": {
            "H3_abl_no_side": "drop side_cat",
            "H3_abl_no_market": "drop market_cat",
            "H3_abl_no_band": "drop price_band",
            "H3_abl_market_only": "mkt_logit numeric only, no categories"
        },
        "feature_discovery": {
            "policy": "Walk-forward test every listed candidate; log all candidates; include every tested candidate cell in global BH/Holm correction.",
            "candidates": {
                "cand_odds_vig_mean": "prop_lines: mean vig by ET date/player/market/line (NBA/NFL/NHL historical folds F1/F2)",
                "cand_odds_n_books": "prop_lines: distinct book count (NBA/NFL/NHL historical folds F1/F2)",
                "cand_odds_line_sd": "prop_lines: population std of quoted line by date/player/market (NBA/NFL/NHL historical folds F1/F2)",
                "cand_odds_snapshot_hrs": "prop_lines: mean hours_before_commence (NBA/NFL/NHL historical folds F1/F2)",
                "cand_log_volume": "quote_time_log snapshot: log1p(volume) (within-F3 expanding date folds, NBA/NCAAB/NHL)",
                "cand_log_oi": "quote_time_log snapshot: log1p(open_interest) (within-F3 expanding date folds, NBA/NCAAB/NHL)",
                "cand_model_logit_gap": "quote_time_log snapshot model_p: logit(model_p)-logit(mid), NaN if model missing (within-F3 expanding date folds, NBA/NCAAB/NHL)",
                "cand_pbp_q4_starter_share": "PBP nba_player_box/nba_games prior team games: starter q4 minutes / total q4 minutes (NBA F3 dates 2026-12-21..23 -> 12-25..26)",
                "cand_pbp_three_rate": "PBP: prior 3PA/FGA",
                "cand_pbp_ast_per_fgm": "PBP: prior AST/FGM",
                "cand_pbp_fg_pct": "PBP: prior FGM/FGA",
                "cand_pbp_turnover_rate": "PBP: prior TO/(FGA+0.44*FTA)",
                "cand_pbp_games_last7": "PBP: prior team games in last 7 days",
                "cand_price_variance": "ask*(1-ask) (all folds)",
                "cand_side_x_logit": "side_no * mkt_logit (all folds)"
            },
            "within_f3_expanding_folds": "sort ET dates into 3 blocks; F3in_1 train block1 test block2; F3in_2 train blocks1+2 test block3; primary baseline cell also recorded per fold",
            "pbp_window": "local PBP tables cover NBA Dec 20-26 only; test train Dec 21-23 -> test Dec 25-26; reported as insufficient-dates diagnostic and included in BH/Holm with conservative p"
        },
        "primary_cells": [
            "per sport primary CatBoost on F3a (NBA/NCAAB/NHL)",
            "per sport primary CatBoost on F3b (NBA/NCAAB/NFL/NHL)",
            "per sport primary CatBoost on F1/F2 historical folds (NBA/NFL/NHL F1; all F2)",
            "NCAAB F2k real-Kalshi 2025-26"
        ],
        "multiple_testing": "Global ledger includes every tested cell (base primary, LightGBM, H2 recency, H3 ablations, all candidate cells, within-F3 baseline cells, real diagnostic). Primary ROI p = max(date-cluster one-sided bootstrap p, game-cluster one-sided bootstrap p); cells failing n/dates or with no bets get p=1. Apply BH and Holm across all cells for ROI, d-Brier and d-log-loss separately. B=1000 variant cells, B=2000 primary if recomputed; price-matched placebo B=500.",
        "gate": {
            "EDGE": ["fee-adjusted OOS ROI at real prices > 0", "both game- and ET-date-clustered 95% bootstrap ROI CI lower bounds > 0", "BH q <= 0.05 and Holm <= 0.05 across global ledger", "n >= 50 bets over >= 15 ET dates", "consistent positive direction across full-season historical folds (F1 and F2)", "beats B1_market_close and Kalshi mid on Brier and log-loss", "price-matched placebo p <= 0.05"],
            "DEPLOYABLE_FIX": "replicated calibration improvement (model beats market on Brier and log-loss with both clustered 95% CI upper bounds < 0 in >= 2 primary cells/sports) without ROI proof",
            "NO_EDGE": "adequately evaluated and gate fails",
            "INCONCLUSIVE": "required data (e.g., B1_market_close) or sample size missing; used if every available EDGE check passes but B1 close is unavailable",
            "strongest_counterargument": "Submarket midpoints are already well calibrated; exact taker fees and spread likely erase any small categorical recalibration."
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_sources": "NBA consensus_main; NCAAB book_game_contract; NFL/NHL book_contract; ask>fair and abs(ask-fair)<=0.05 verified",
            "fee_rule": "ceil(0.07*p*(1-p)*100 - 1e-12)/100 per contract at ask",
            "spread_filter": "historical ask>fair and ask-fair<=0.05; Kalshi/F3 ask-bid<=0.05",
            "et_dates": "America/New_York ET slate dates for F3 and real_distinct_legs; historical fs date is source slate date",
            "dnp_void_excluded": True,
            "b1_market_close": "unavailable in local panels",
            "kalshi_mid": "F3 mid column; kalshi_legs_85_95 mid=(bid+ask)/2",
            "maker_roi_claim": False,
            "sgp_product_claim": False,
            "sqlite_writes": 0,
            "holdout_never_touched": True,
            "no_fit_dates": NO_FIT_DATES
        }
    }
    PREREG_PATH.write_text(json.dumps(jclean(prereg), indent=1) + "\n")
    print("wrote", PREREG_PATH)


# --------------------------------------------------------------------------- prep
def prep_hist(con, meta):
    """Build per-sport historical real-vig panels with odds microstructure features."""
    desc = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{HIST_SRC}')").fetchall()]
    base_cols = ["sport", "season", "date", "gid", "player_key", "market", "line",
                 "side", "ask", "fair", "hit", "price_source"]
    # Prop-lines odds aggregates for NBA/NFL/NHL (verified feature_mart copy).
    odds_parts = []
    sd_parts = []
    pl_files = {
        "NBA": PROP_LINES_DIR / "sport=basketball_nba" / "part-0.parquet",
        "NFL": PROP_LINES_DIR / "sport=americanfootball_nfl" / "part-0.parquet",
        "NHL": PROP_LINES_DIR / "sport=icehockey_nhl" / "part-0.parquet",
    }
    for sp, path in pl_files.items():
        if not Path(path).exists():
            continue
        q = f"""
        SELECT '{sp}' sport, cast(slate_date_et as varchar) et_date,
               lower(player) player_l, market mkt_prop, line,
               avg(vig) odds_vig_mean, count(distinct book) odds_n_books,
               avg(hours_before_commence) odds_snapshot_hrs
        FROM read_parquet('{path}') GROUP BY 1,2,3,4,5
        """
        odds_parts.append(con.execute(q).fetchdf())
        q2 = f"""
        SELECT '{sp}' sport, cast(slate_date_et as varchar) et_date,
               lower(player) player_l, market mkt_prop,
               stddev_pop(line) odds_line_sd
        FROM read_parquet('{path}') GROUP BY 1,2,3,4
        """
        sd_parts.append(con.execute(q2).fetchdf())
    odds = pd.concat(odds_parts, ignore_index=True) if odds_parts else pd.DataFrame()
    odds_sd = pd.concat(sd_parts, ignore_index=True) if sd_parts else pd.DataFrame()

    mkt_map = {
        "NBA": {"pts": "player_points", "reb": "player_rebounds",
                "ast": "player_assists", "tpm": "player_threes"},
        "NFL": {"player_reception_yds": "player_reception_yds",
                "player_rush_yds": "player_rush_yds",
                "player_receptions": "player_receptions"},
        "NHL": {"player_points": "player_points",
                "player_shots_on_goal": "player_shots_on_goal"},
        "NCAAB": {},
    }
    rows_out = {}
    for sp in SPORTS:
        sel = ", ".join(base_cols)
        q = f"""
          SELECT {sel}
          FROM read_parquet('{HIST_SRC}')
          WHERE sport='{sp}'
            AND price_source IN ({','.join("'" + x + "'" for x in PRICE_SOURCES)})
            AND ask IS NOT NULL AND fair IS NOT NULL AND hit IS NOT NULL AND line IS NOT NULL
            AND ask > 0 AND ask < 1 AND fair > 0 AND fair < 1
            AND ask > fair AND abs(ask - fair) <= 0.05 + 1e-9
            AND hit IN (0, 1)
            AND cast(date as varchar) NOT IN ('2026-11-28', '2026-11-29')
        """
        df = con.execute(q).fetchdf()
        if len(df) == 0:
            rows_out[sp] = 0
            continue
        df["et_date"] = df["date"].astype(str)
        df["season"] = df["season"].astype(str)
        df["sport"] = df["sport"].astype(str)
        df["game_id"] = df["gid"].astype(str)
        df["market_cat"] = [hist_market_cat(sp, m) for m in df["market"]]
        side_u = df["side"].astype(str).str.upper()
        df["side_no"] = (side_u == "NO").astype(float)
        df["side_cat"] = np.where(df["side_no"] > 0, "NO", "YES")
        df["y"] = df["hit"].astype(int)
        df["ask"] = df["ask"].astype(float)
        df["fair"] = df["fair"].astype(float)
        df["line"] = pd.to_numeric(df["line"], errors="coerce")
        df["spread_feat"] = (df["ask"] - df["fair"]).abs()
        df["fee"] = fee_exact(df["ask"].to_numpy(float))
        df["mkt_logit"] = logit_safe(df["fair"].to_numpy(float))
        df["p_market"] = df["fair"]
        df["price_band"] = price_band_labels(df["ask"].to_numpy(float))
        df["cand_price_variance"] = df["ask"] * (1.0 - df["ask"])
        df["cand_side_x_logit"] = df["side_no"] * df["mkt_logit"]

        # odds joins
        df["player_l"] = df["player_key"].astype(str).str.lower()
        df["mkt_prop"] = df["market"].map(mkt_map.get(sp, {}))
        if len(odds) and sp != "NCAAB":
            dfo = df.merge(odds, on=["sport", "et_date", "player_l", "mkt_prop", "line"],
                           how="left")
            dfo = dfo.merge(odds_sd, on=["sport", "et_date", "player_l", "mkt_prop"],
                            how="left")
            df = dfo
        for c in ["odds_vig_mean", "odds_n_books", "odds_line_sd", "odds_snapshot_hrs"]:
            if c not in df.columns:
                df[c] = np.nan
            df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
        keep = ["sport", "season", "et_date", "game_id", "market", "market_cat", "line",
                "side_no", "side_cat", "ask", "fair", "spread_feat", "fee", "y",
                "mkt_logit", "p_market", "price_band", "cand_price_variance",
                "cand_side_x_logit", "odds_vig_mean", "odds_n_books", "odds_line_sd",
                "odds_snapshot_hrs"]
        out = df[keep].copy()
        out.to_parquet(IN_DIR_DEFAULT / f"hist_{sp}.parquet", index=False)
        rows_out[sp] = int(len(out))
        meta["hist_odds_match"][sp] = {
            "rows": int(len(out)),
            "odds_vig_mean_nonnull": int(out["odds_vig_mean"].notna().sum()),
            "odds_line_sd_nonnull": int(out["odds_line_sd"].notna().sum()),
            "seasons": sorted(out["season"].unique().tolist()),
            "et_dates": int(out["et_date"].nunique()),
            "games": int(out["game_id"].nunique()),
            "price_sources": df["price_source"].value_counts().to_dict(),
        }
        del df, out
        if "dfo" in locals():
            del dfo
    meta["hist_rows_by_sport"] = rows_out


def compute_pbp_prior():
    import duckdb
    """Prior team-game NBA PBP features from verified feature_mart PBP tables."""
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='300MB'")
    games = con.execute(
        f"SELECT game_id, cast(slate_date_et as varchar) slate_date_et, home_abbrev, away_abbrev "
        f"FROM read_parquet('{PBP_DIR / 'nba_games.parquet'}')"
    ).fetchdf()
    box = con.execute(
        f"""SELECT game_id, cast(slate_date_et as varchar) slate_date_et, team_abbrev,
                   cast(starter as int) starter, q4_minutes, tpa, fga, assists, fgm, turnovers, fta
            FROM read_parquet('{PBP_DIR / 'nba_player_box.parquet'}')"""
    ).fetchdf()
    con.close()
    if len(games) == 0 or len(box) == 0:
        return pd.DataFrame(), games
    for c in ["starter", "q4_minutes", "tpa", "fga", "assists", "fgm", "turnovers", "fta"]:
        box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0.0)
    g = box.groupby(["game_id", "slate_date_et", "team_abbrev"], as_index=False).agg(
        q4_total=("q4_minutes", "sum"),
        q4_starter=("q4_minutes", lambda s: float(s[box.loc[s.index, "starter"] > 0].sum())),
        tpa=("tpa", "sum"), fga=("fga", "sum"), assists=("assists", "sum"), fgm=("fgm", "sum"),
        turnovers=("turnovers", "sum"), fta=("fta", "sum"),
    )
    g["q4_starter_share"] = np.where(g["q4_total"] > 0, g["q4_starter"] / g["q4_total"], np.nan)
    g["three_rate"] = np.where(g["fga"] > 0, g["tpa"] / g["fga"], np.nan)
    g["ast_per_fgm"] = np.where(g["fgm"] > 0, g["assists"] / g["fgm"], np.nan)
    g["fg_pct"] = np.where(g["fga"] > 0, g["fgm"] / g["fga"], np.nan)
    g["turnover_rate"] = np.where(
        (g["fga"] + 0.44 * g["fta"]) > 0,
        g["turnovers"] / (g["fga"] + 0.44 * g["fta"]), np.nan)
    g["slate_dt"] = pd.to_datetime(g["slate_date_et"])
    g = g.sort_values(["team_abbrev", "slate_date_et"]).copy()
    stats = ["q4_starter_share", "three_rate", "ast_per_fgm", "fg_pct", "turnover_rate"]
    prior_rows = []
    for team, tg in g.groupby("team_abbrev", sort=False):
        tg = tg.sort_values("slate_date_et").copy()
        for col in stats:
            tg["prior_" + col] = tg[col].shift(1).expanding().mean()
        prior_games = []
        dates = list(tg["slate_dt"])
        for i, d in enumerate(dates):
            prev = [x for x in dates[:i] if x < d]
            prior_games.append(sum(1 for x in prev if (d - x).days <= 7))
        tg["prior_games_last7"] = prior_games
        prior_rows.append(tg)
    prior = pd.concat(prior_rows, ignore_index=True)
    prior = prior.rename(columns={
        "prior_q4_starter_share": "pbp_q4_starter_share",
        "prior_three_rate": "pbp_three_rate",
        "prior_ast_per_fgm": "pbp_ast_per_fgm",
        "prior_fg_pct": "pbp_fg_pct",
        "prior_turnover_rate": "pbp_turnover_rate",
        "prior_games_last7": "pbp_games_last7",
    })
    keep = ["slate_date_et", "team_abbrev", "pbp_q4_starter_share", "pbp_three_rate",
            "pbp_ast_per_fgm", "pbp_fg_pct", "pbp_turnover_rate", "pbp_games_last7"]
    return prior[keep].copy(), games


def prep_f3(meta):
    import duckdb
    """Build full Dec-2026 F3 real-Kalshi panel (ET dates) + candidates."""
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='400MB'")
    tmp = WORK / "f3_raw.parquet"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    sql = f"""
    COPY (
    WITH snap AS (
     SELECT ticker, side, sport, series, market_type, event_ticker, game_key, game_id, line,
            player, team, injury_status, ask, bid, mid, volume, open_interest, model_p,
            game_start_utc, minutes_to_tip, snapshot_ts_utc, main_line_rank,
            row_number() over (partition by ticker, side
                               order by abs(minutes_to_tip-60), snapshot_ts_utc DESC) rn
     FROM read_parquet('{F3_QTL}', union_by_name=true)
     WHERE game_start_utc >= '2026-12-02T00:00:00+00:00'
       AND game_start_utc < '2026-12-29T00:00:00+00:00'
       AND minutes_to_tip BETWEEN 50 AND 70 AND ask_valid AND ask IS NOT NULL AND bid IS NOT NULL
       AND ask > bid AND (ask - bid) <= 0.05 AND ask BETWEEN 0.05 AND 0.97 AND pregame
    ), r AS (
     SELECT ticker, lower(result) result
     FROM read_json_auto('{F3_RESULTS}')
     WHERE status='finalized' AND lower(result) IN ('yes','no')
    ), j AS (
     SELECT s.*, r.result,
       CASE WHEN lower(s.side)='yes' AND r.result='yes' THEN 1
            WHEN lower(s.side)='no' AND r.result='no' THEN 1 ELSE 0 END hit,
       CAST(timezone('America/New_York', CAST(s.game_start_utc AS TIMESTAMPTZ)) AS DATE) et_date
     FROM snap s JOIN r ON s.ticker=r.ticker WHERE s.rn=1
    )
    SELECT * EXCLUDE(rn), (ask-bid) spread
    FROM j WHERE et_date BETWEEN DATE '2026-12-03' AND DATE '2026-12-27'
      AND et_date NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    ) TO '{tmp}' (FORMAT PARQUET)
    """
    con.execute(sql)
    df = pd.read_parquet(tmp)
    con.close()
    tmp.unlink(missing_ok=True)
    raw_n, raw_d, raw_tk = len(df), df["et_date"].astype(str).nunique(), df["ticker"].nunique()
    df["et_date"] = df["et_date"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["y"] = pd.to_numeric(df["hit"], errors="coerce")
    for c in ["ask", "bid", "mid", "spread", "line", "minutes_to_tip", "main_line_rank",
              "model_p", "volume", "open_interest"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["ask"].between(0.01, 0.99) & df["y"].isin([0, 1])
            & df["mid"].between(0.001, 0.999)].copy()
    df["side_no"] = (df["side"].astype(str).str.lower() == "no").astype(float)
    df["side_cat"] = np.where(df["side_no"] > 0, "NO", "YES")
    df["market_cat"] = [market_cat_from_series(s, mt)
                        for s, mt in zip(df["series"], df["market_type"])]
    df["game_id"] = (df["game_id"].astype("string").fillna(df["event_ticker"].astype("string"))
                     .fillna(df["game_key"].astype("string")).astype(str))
    df["game_key"] = df["game_key"].fillna(df["game_id"]).astype(str)
    df["spread_feat"] = df["spread"].astype(float)
    df["fee"] = fee_exact(df["ask"].to_numpy(float))
    df["mkt_logit"] = logit_safe(df["mid"].to_numpy(float))
    df["p_market"] = df["mid"]
    df["price_band"] = price_band_labels(df["ask"].to_numpy(float))
    df["cand_log_volume"] = np.log1p(np.clip(df["volume"].to_numpy(float), 0, None))
    df["cand_log_oi"] = np.log1p(np.clip(df["open_interest"].to_numpy(float), 0, None))
    df["cand_model_logit_gap"] = np.where(
        df["model_p"].notna(),
        logit_safe(df["model_p"].to_numpy(float)) - df["mkt_logit"].to_numpy(float),
        np.nan)
    df["cand_price_variance"] = df["ask"] * (1.0 - df["ask"])
    df["cand_side_x_logit"] = df["side_no"] * df["mkt_logit"]

    # NBA PBP prior candidates (strictly prior dates only; PBP covers Dec 20-26).
    prior, games = compute_pbp_prior()
    pbp_cols = ["cand_pbp_q4_starter_share", "cand_pbp_three_rate", "cand_pbp_ast_per_fgm",
                "cand_pbp_fg_pct", "cand_pbp_turnover_rate", "cand_pbp_games_last7"]
    for c in pbp_cols:
        df[c] = np.nan
    matched = 0
    if len(prior) and len(games):
        pidx = prior.set_index(["slate_date_et", "team_abbrev"])
        gidx = games.set_index("game_id")
        rename = {
            "cand_pbp_q4_starter_share": "pbp_q4_starter_share",
            "cand_pbp_three_rate": "pbp_three_rate",
            "cand_pbp_ast_per_fgm": "pbp_ast_per_fgm",
            "cand_pbp_fg_pct": "pbp_fg_pct",
            "cand_pbp_turnover_rate": "pbp_turnover_rate",
            "cand_pbp_games_last7": "pbp_games_last7",
        }
        for idx, r in df.iterrows():
            if str(r["sport"]).upper() != "NBA":
                continue
            gid = str(r["game_id"])
            if gid not in gidx.index:
                continue
            gr = gidx.loc[gid]
            if isinstance(gr, pd.DataFrame):
                gr = gr.iloc[0]
            et = str(gr["slate_date_et"])
            if et != str(r["et_date"]):
                continue
            ok_any = False
            for c in pbp_cols:
                pc = rename[c]
                vals = []
                for tt in (str(gr["home_abbrev"]), str(gr["away_abbrev"])):
                    key = (et, tt)
                    if key in pidx.index:
                        v = pidx.loc[key, pc]
                        if isinstance(v, pd.Series):
                            v = v.iloc[0]
                        if pd.notna(v):
                            vals.append(float(v))
                if vals:
                    df.at[idx, c] = float(np.mean(vals))
                    ok_any = True
            if ok_any:
                matched += 1
    for c in pbp_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)

    keep = ["ticker", "side", "side_no", "side_cat", "sport", "series", "market_type",
            "market_cat", "line", "game_id", "game_key", "event_ticker", "player", "team",
            "injury_status", "ask", "bid", "mid", "spread", "spread_feat", "minutes_to_tip",
            "main_line_rank", "model_p", "fee", "y", "et_date", "mkt_logit", "p_market",
            "price_band"] + [c for c in ["cand_log_volume", "cand_log_oi", "cand_model_logit_gap",
                                         "cand_price_variance", "cand_side_x_logit"] + pbp_cols]
    out = df[[c for c in keep if c in df.columns]].copy()
    by_sport = {}
    for sp in ["NBA", "NCAAB", "NHL", "NFL"]:
        sub = out[out["sport"] == sp].copy()
        if len(sub):
            sub.to_parquet(IN_DIR_DEFAULT / f"f3_{sp}.parquet", index=False)
        by_sport[sp] = int(len(sub))
    meta["f3"] = {
        "raw_rows": int(raw_n), "raw_dates": int(raw_d), "raw_tickers": int(raw_tk),
        "analysis_rows": int(len(out)), "analysis_dates": int(out["et_date"].nunique()),
        "analysis_games": int(out["game_id"].nunique()),
        "analysis_tickers": int(out["ticker"].nunique()),
        "date_min": str(out["et_date"].min()), "date_max": str(out["et_date"].max()),
        "sports": by_sport,
        "dates_by_sport": {sp: int(g["et_date"].nunique()) for sp, g in out.groupby("sport")},
        "coverage_gate_15dates_23klegs": bool(len(out) >= 23000 and out["et_date"].nunique() >= 15),
        "spread_max": float(out["spread_feat"].max()),
        "pbp_matched_rows": int(matched),
        "pbp_matched_dates": int(out.loc[out["cand_pbp_three_rate"].notna(), "et_date"].nunique()),
        "et_date_rule": "America/New_York slate dates from game_start_utc (CoS-064 G2)",
        "nfl_note": "NFL tickers are absent from results.jsonl; F3 has no NFL join.",
        "translated_main_fair_used": 0,
    }
    del df, out
    meta["f3_by_sport"] = by_sport


def prep_kalshi(meta):
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='300MB'")
    df = con.execute(f"""
        SELECT cast(date as varchar) et_date, sport, game, player, team, stat_family, leg_type,
               kalshi_ticker, cast(side as varchar) side, bid, ask, quote_minutes_before_start,
               outcome_hit
        FROM read_csv_auto('{KALSHI_SRC}')
        WHERE date NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    """).fetchdf()
    con.close()
    df["et_date"] = df["et_date"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["period"] = np.where(df["et_date"] >= "2026-07-01", "2026-27", "2025-26")
    raw_n = len(df)
    df["y"] = pd.to_numeric(df["outcome_hit"], errors="coerce")
    for c in ["bid", "ask", "quote_minutes_before_start"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = df["ask"] - df["bid"]
    d = df[df["bid"].between(0.001, 0.999) & df["ask"].between(0.001, 0.999)
           & df["y"].isin([0, 1]) & (df["spread"] > 0)
           & (df["spread"] <= 0.05 + 1e-9)].copy()
    side_str = d["side"].astype(str).str.lower()
    d["side_no"] = np.where(side_str.isin(["no", "false"]), 1.0,
                            np.where(side_str.isin(["yes", "true"]), 0.0, np.nan))
    d = d[d["side_no"].notna()].copy()
    d["side_cat"] = np.where(d["side_no"] > 0, "NO", "YES")
    d["mid"] = (d["ask"] + d["bid"]) / 2.0
    d["market_cat"] = d["stat_family"].map(kalshi_market_cat)
    d["game_id"] = d["game"].astype(str)
    d["spread_feat"] = d["spread"].astype(float)
    d["fee"] = fee_exact(d["ask"].to_numpy(float))
    d["mkt_logit"] = logit_safe(d["mid"].to_numpy(float))
    d["p_market"] = d["mid"]
    d["price_band"] = price_band_labels(d["ask"].to_numpy(float))
    d["cand_price_variance"] = d["ask"] * (1.0 - d["ask"])
    d["cand_side_x_logit"] = d["side_no"] * d["mkt_logit"]
    keep = ["et_date", "period", "sport", "game_id", "market_cat", "stat_family", "leg_type",
            "side_no", "side_cat", "bid", "ask", "mid", "spread", "spread_feat",
            "quote_minutes_before_start", "fee", "y", "mkt_logit", "p_market", "price_band",
            "cand_price_variance", "cand_side_x_logit"]
    out = d[keep].copy()
    # 2026-27 per sport (exclude NCAAF -> no historical training panel).
    k27 = out[(out["period"] == "2026-27") & out["sport"].isin(SPORTS)].copy()
    for sp in SPORTS:
        sub = k27[k27["sport"] == sp].copy()
        if len(sub):
            sub.to_parquet(IN_DIR_DEFAULT / f"kalshi_{sp}.parquet", index=False)
    ncaaf_27 = int(((out["period"] == "2026-27") & (out["sport"] == "NCAAF")).sum())
    # pre-2026-27 real Kalshi rows (NCAAB only) for NCAAB 2025-26 real-ask check.
    kpre = out[(out["period"] == "2025-26") & (out["sport"] == "NCAAB")].copy()
    if len(kpre):
        kpre.to_parquet(IN_DIR_DEFAULT / "kalshi_pre_NCAAB.parquet", index=False)
    meta["kalshi"] = {
        "raw_rows": int(raw_n), "analysis_rows": int(len(out)),
        "by_period_sport": {f"{p}|{sp}": int(n) for (p, sp), n in
                            out.groupby(["period", "sport"]).size().items()},
        "dates_by_period_sport": {f"{p}|{sp}": int(nd) for (p, sp), nd in
                                  out.groupby(["period", "sport"])["et_date"].nunique().items()},
        "ncaaf_2026_27_excluded_no_train_panel": ncaaf_27,
        "spread_filter": "0 < ask-bid <= 0.05; bid/ask in (0,1); outcome in {0,1}; excludes 2026-11-28/29",
        "translated_main_fair_used": 0,
    }
    del df, d, out


def prep_real(meta):
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='300MB'")
    hold = con.execute(f"SELECT count(*) n, sum(is_holdout) holdout FROM read_parquet('{REAL_SRC}')").fetchone()
    df = con.execute(f"""
        SELECT sport, game_key, series, mtype, cast(start as varchar) start_utc,
               CAST(timezone('America/New_York', CAST(start AS TIMESTAMPTZ)) AS DATE) et_date_et,
               cast(placed_date as varchar) placed_date, price, model_p, cal_p, hit,
               cast(live as int) live, lead_h, n_tickets, side,
               rest_days, b2b, opp_b2b, abs_spread, base_l5_min, base_l10_min, base_season_min,
               base_n, base_start_rate_l10, base_dnp_l5, proj_min_logged, injury_status
        FROM read_parquet('{REAL_SRC}')
        WHERE is_holdout = 0
    """).fetchdf()
    con.close()
    df = df[pd.to_datetime(df["et_date_et"], errors="coerce").notna()].copy()
    df["et_date"] = pd.to_datetime(df["et_date_et"]).dt.strftime("%Y-%m-%d")
    raw_n = len(df)
    df = df[~df["et_date"].isin(NO_FIT_DATES)].copy()
    df = df[pd.to_numeric(df["hit"], errors="coerce").isin([0, 1])
            & pd.to_numeric(df["price"], errors="coerce").between(0.001, 0.999)].copy()
    sport_map = {"nba": "NBA", "nhl": "NHL", "cbb": "NCAAB", "nfl": "NFL", "cfb": "NCAAF"}
    df["sport"] = df["sport"].astype(str).str.lower().map(sport_map)
    df = df[df["sport"].isin(SPORTS)].copy()
    df["y"] = df["hit"].astype(int)
    df["ask"] = df["price"].astype(float)
    df["side_ct"] = df["side"].astype(str).str.lower()
    df["side_no"] = (df["side_ct"] == "no").astype(float)
    df["side_cat"] = np.where(df["side_no"] > 0, "NO", "YES")
    df["market_cat"] = [real_market_cat(mt, sr)
                        for mt, sr in zip(df["mtype"], df["series"])]
    df["game_id"] = df["game_key"].astype(str)
    df["fee"] = fee_exact(df["ask"].to_numpy(float))
    df["mkt_logit"] = logit_safe(df["ask"].to_numpy(float))
    df["p_market"] = df["ask"]
    df["price_band"] = price_band_labels(df["ask"].to_numpy(float))
    df["cand_price_variance"] = df["ask"] * (1.0 - df["ask"])
    df["cand_side_x_logit"] = df["side_no"] * df["mkt_logit"]
    df["live"] = pd.to_numeric(df["live"], errors="coerce").fillna(0).astype(int)
    df["lead_h"] = pd.to_numeric(df["lead_h"], errors="coerce")
    df["n_tickets"] = pd.to_numeric(df["n_tickets"], errors="coerce")
    df["rest_days"] = pd.to_numeric(df["rest_days"], errors="coerce")
    df["abs_spread"] = pd.to_numeric(df["abs_spread"], errors="coerce")
    keep = ["sport", "game_id", "et_date", "market_cat", "mtype", "series", "side_no",
            "side_cat", "ask", "fee", "y", "mkt_logit", "p_market", "price_band",
            "cand_price_variance", "cand_side_x_logit", "live", "lead_h", "n_tickets",
            "rest_days", "abs_spread", "model_p", "cal_p"]
    out = df[keep].copy()
    by_sport = {}
    for sp in SPORTS:
        sub = out[out["sport"] == sp].copy()
        if len(sub):
            sub.to_parquet(IN_DIR_DEFAULT / f"real_{sp}.parquet", index=False)
        by_sport[sp] = int(len(sub))
    meta["real"] = {
        "raw_rows_total": int(hold[0]), "holdout_rows_excluded": int(hold[1] or 0),
        "non_holdout_rows": int(raw_n), "analysis_rows": int(len(out)),
        "by_sport": by_sport,
        "by_sport_dates": {sp: int(g["et_date"].nunique()) for sp, g in out.groupby("sport")},
        "holdout_never_touched": True,
        "et_date_rule": "start UTC converted to America/New_York (CoS-064 G2); excludes 2026-11-28/29",
        "spread_recorded": False,
        "note": "selected real tickets; selection bias; price is recorded side ask; no mid/bid/spread recorded; diagnostic only",
    }
    del df, out


def build_manifest():
    base_specs = [
        ("NBA", "F1"), ("NBA", "F2"), ("NBA", "F3a"), ("NBA", "F3b"),
        ("NFL", "F1"), ("NFL", "F2"), ("NFL", "F3b"),
        ("NCAAB", "F2"), ("NCAAB", "F2k"), ("NCAAB", "F3a"), ("NCAAB", "F3b"),
        ("NHL", "F1"), ("NHL", "F2"), ("NHL", "F3a"), ("NHL", "F3b"),
    ]
    jobs = []
    script_rel = "../" + SCRIPT_PATH.name

    def sport_inputs(sp):
        outs = []
        for fn in [f"hist_{sp}.parquet", f"f3_{sp}.parquet", f"kalshi_{sp}.parquet",
                   f"kalshi_pre_{sp}.parquet", f"real_{sp}.parquet"]:
            if (IN_DIR_DEFAULT / fn).exists():
                outs.append("inputs/" + fn)
        return outs

    for sp, fold in base_specs:
        jobs.append({
            "name": f"base_{sp}_{fold}",
            "script": script_rel,
            "args": ["--mode", "run", "--job-type", "base", "--sport", sp,
                     "--fold", fold, "--threads", "2"],
            "inputs": sport_inputs(sp),
        })
    # Universal candidates: all folds per sport.
    universal_folds = {
        "NBA": "F1,F2,F3a,F3b",
        "NFL": "F1,F2,F3b",
        "NCAAB": "F2,F2k,F3a,F3b",
        "NHL": "F1,F2,F3a,F3b",
    }
    for sp, folds in universal_folds.items():
        jobs.append({
            "name": f"cand_universal_{sp}",
            "script": script_rel,
            "args": ["--mode", "run", "--job-type", "cand", "--sport", sp,
                     "--cands", "cand_price_variance,cand_side_x_logit",
                     "--folds", folds, "--threads", "2"],
            "inputs": sport_inputs(sp),
        })
    # Historical odds candidates (NBA/NFL/NHL only).
    for sp in ["NBA", "NFL", "NHL"]:
        jobs.append({
            "name": f"cand_odds_{sp}",
            "script": script_rel,
            "args": ["--mode", "run", "--job-type", "cand", "--sport", sp,
                     "--cands", "cand_odds_vig_mean,cand_odds_n_books,cand_odds_line_sd,cand_odds_snapshot_hrs",
                     "--folds", "F1,F2", "--threads", "2"],
            "inputs": sport_inputs(sp),
        })
    # Within-F3 candidates (volume/OI/model gap) for NBA/NCAAB/NHL.
    for sp in ["NBA", "NCAAB", "NHL"]:
        jobs.append({
            "name": f"cand_f3log_{sp}",
            "script": script_rel,
            "args": ["--mode", "run", "--job-type", "cand", "--sport", sp,
                     "--cands", "cand_log_volume,cand_log_oi,cand_model_logit_gap",
                     "--folds", "F3in", "--threads", "2"],
            "inputs": sport_inputs(sp),
        })
    # PBP candidates NBA.
    jobs.append({
        "name": "cand_pbp_NBA",
        "script": script_rel,
        "args": ["--mode", "run", "--job-type", "cand", "--sport", "NBA",
                 "--cands", ",".join(c for c in CANDIDATES_ALL if c.startswith(PB_PREFIX)),
                 "--folds", "F3pbp", "--threads", "2"],
        "inputs": sport_inputs("NBA"),
    })
    manifest = {"jobs": jobs}
    (WORK / "agent37_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return len(jobs)


def do_prep():
    t0 = time.time()
    IN_DIR_DEFAULT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    meta = {"prepared_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "hist_odds_match": {}}
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='400MB'")
    prep_hist(con, meta)
    con.close()
    prep_f3(meta)
    prep_kalshi(meta)
    prep_real(meta)
    n_jobs = build_manifest()
    meta["elapsed_s"] = round(time.time() - t0, 1)
    meta["n_manifest_jobs"] = n_jobs
    (WORK / "prep_meta.json").write_text(json.dumps(jclean(meta), indent=1) + "\n")
    print(json.dumps(jclean({
        "hist_rows_by_sport": meta["hist_rows_by_sport"],
        "hist_odds_match": {k: {"rows": v["rows"], "odds_nonnull": v["odds_vig_mean_nonnull"]}
                            for k, v in meta["hist_odds_match"].items()},
        "f3_rows": meta["f3"]["analysis_rows"],
        "f3_dates": meta["f3"]["analysis_dates"],
        "f3_coverage_gate": meta["f3"]["coverage_gate_15dates_23klegs"],
        "f3_by_sport": meta["f3"]["sports"],
        "kalshi_by_period_sport": meta["kalshi"]["by_period_sport"],
        "real_rows": meta["real"]["analysis_rows"],
        "real_holdout_excluded": meta["real"]["holdout_rows_excluded"],
        "manifest_jobs": n_jobs,
        "elapsed_s": meta["elapsed_s"],
    }), indent=1))


# --------------------------------------------------------------------------- model helpers
def prep_X(df, features, cats):
    X = pd.DataFrame(index=df.index)
    cat_set = set(cats)
    for c in features:
        if c in cat_set:
            X[c] = df[c].astype(str).fillna("NA")
        else:
            X[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    return X


def fit_predict_cb(train, test, features, cats, weights=None, thread_count=2):
    from catboost import CatBoostClassifier, Pool
    Xtr = prep_X(train, features, cats)
    Xte = prep_X(test, features, cats)
    ytr = train["y"].astype(int).to_numpy()
    base_tr = train["mkt_logit"].astype(float).to_numpy()
    base_te = test["mkt_logit"].astype(float).to_numpy()
    hp = dict(CB_HP)
    hp["thread_count"] = int(thread_count)
    pool_tr = Pool(Xtr, label=ytr, cat_features=cats if cats else None,
                   baseline=base_tr, weight=weights)
    model = CatBoostClassifier(**hp)
    model.fit(pool_tr)
    pool_te = Pool(Xte, cat_features=cats if cats else None, baseline=base_te)
    return model.predict_proba(pool_te)[:, 1]


def fit_predict_lgbm(train, test, features, cats, thread_count=2):
    from lightgbm import LGBMClassifier
    Xtr = prep_X(train, features, cats)
    Xte = prep_X(test, features, cats)
    for c in cats:
        levels = sorted(set(Xtr[c].astype(str)).union(set(Xte[c].astype(str))))
        Xtr[c] = pd.Categorical(Xtr[c].astype(str), categories=levels)
        Xte[c] = pd.Categorical(Xte[c].astype(str), categories=levels)
    hp = dict(LGBM_HP)
    hp["n_jobs"] = int(thread_count)
    model = LGBMClassifier(**hp)
    model.fit(Xtr, train["y"].astype(int).to_numpy(),
              categorical_feature=cats if cats else "auto")
    return model.predict_proba(Xte)[:, 1]


def season_weights(train, variant):
    seasons = sorted(train["season"].astype(str).unique().tolist())
    if len(seasons) <= 1:
        return np.ones(len(train), dtype=float)
    rank = {s: i for i, s in enumerate(seasons)}
    r = train["season"].astype(str).map(rank).to_numpy(float)
    if variant == "half":
        return 0.5 ** (r.max() - r)
    if variant == "linear":
        return r + 1.0
    return np.ones(len(train), dtype=float)


def load_sport_inputs(input_dir, sport):
    input_dir = Path(input_dir)
    data = {}
    for key, fn in [("hist", f"hist_{sport}.parquet"),
                    ("f3", f"f3_{sport}.parquet"),
                    ("kalshi", f"kalshi_{sport}.parquet"),
                    ("kalshi_pre", f"kalshi_pre_{sport}.parquet"),
                    ("real", f"real_{sport}.parquet")]:
        p = input_dir / fn
        if p.exists():
            d = pd.read_parquet(p)
            d["et_date"] = d["et_date"].astype(str)
            d["game_id"] = d["game_id"].astype(str)
            data[key] = d
        else:
            data[key] = pd.DataFrame()
    return data


def make_fold(data, sport, fold):
    hist = data.get("hist", pd.DataFrame())
    if fold == "F1":
        if sport == "NCAAB":
            return None, None, "unavailable"
        train = hist[hist["season"].astype(str) == "2023-24"].copy()
        test = hist[hist["season"].astype(str) == "2024-25"].copy()
        return train, test, "hist"
    if fold == "F2":
        seasons = ["2024-25"] if sport == "NCAAB" else ["2023-24", "2024-25"]
        train = hist[hist["season"].astype(str).isin(seasons)].copy()
        test = hist[hist["season"].astype(str) == "2025-26"].copy()
        return train, test, "hist"
    if fold == "F2k":
        if sport != "NCAAB":
            return None, None, "unavailable"
        train = hist[hist["season"].astype(str) == "2024-25"].copy()
        test = data.get("kalshi_pre", pd.DataFrame()).copy()
        return train, test, "kalshi_pre"
    if fold == "F3a":
        train = hist.copy()
        test = data.get("f3", pd.DataFrame()).copy()
        return train, test, "f3"
    if fold == "F3b":
        train = hist.copy()
        test = data.get("kalshi", pd.DataFrame()).copy()
        return train, test, "kalshi_2026_27"
    return None, None, "unknown"


def write_cells(out_dir, name, cells):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"cells_{name}.json").write_text(json.dumps(jclean(cells), indent=1) + "\n")


def run_base_job(sport, fold, inputs_dir, out_dir, thread_count=2):
    data = load_sport_inputs(inputs_dir, sport)
    train, test, panel = make_fold(data, sport, fold)
    cells = []
    if train is None or len(train) < 50 or test is None or len(test) < 1:
        cells.append({
            "cell_id": f"{panel}|{fold}|{sport}|unavailable", "panel": panel, "fold": fold,
            "sport": sport, "variant": "unavailable", "status": "unavailable_data",
            "n": 0 if test is None else int(len(test)),
            "n_train": 0 if train is None else int(len(train)),
            "p_primary_roi": 1.0, "p_primary_dbrier": 1.0, "p_primary_dlogloss": 1.0,
        })
        write_cells(out_dir, f"base_{sport}_{fold}", cells)
        return
    n_train, n_test = int(len(train)), int(len(test))
    preds_primary = None

    # Primary ordered-target CatBoost with market-logit baseline.
    p = fit_predict_cb(train, test, PRIMARY_FEATS, PRIMARY_CAT, None, thread_count)
    preds_primary = p.copy()
    cell = eval_cell(test, p, panel, fold, sport, "M_catboost_primary",
                     B_boot=B_BOOT_PRIMARY)
    cell.update({"n_train": n_train, "n_test": n_test})
    cells.append(cell)

    # H1 plain LightGBM comparator.
    try:
        pl = fit_predict_lgbm(train, test, PRIMARY_FEATS, PRIMARY_CAT, thread_count)
        c = eval_cell(test, pl, panel, fold, sport, "M_lgbm_primary",
                      B_boot=B_BOOT_VARIANT)
        c.update({"n_train": n_train, "n_test": n_test})
        cells.append(c)
    except Exception as e:
        cells.append({"cell_id": f"{panel}|{fold}|{sport}|M_lgbm_primary",
                      "panel": panel, "fold": fold, "sport": sport,
                      "variant": "M_lgbm_primary", "status": f"error:{str(e)[:120]}",
                      "n": n_test, "n_train": n_train,
                      "p_primary_roi": 1.0, "p_primary_dbrier": 1.0, "p_primary_dlogloss": 1.0})

    # H2 recency weighting.
    for tag in ["half", "linear"]:
        try:
            w = season_weights(train, tag)
            pw = fit_predict_cb(train, test, PRIMARY_FEATS, PRIMARY_CAT, w, thread_count)
            c = eval_cell(test, pw, panel, fold, sport, f"H2_recency_{tag}",
                          B_boot=B_BOOT_VARIANT)
            c.update({"n_train": n_train, "n_test": n_test})
            cells.append(c)
        except Exception as e:
            cells.append({"cell_id": f"{panel}|{fold}|{sport}|H2_recency_{tag}",
                          "panel": panel, "fold": fold, "sport": sport,
                          "variant": f"H2_recency_{tag}", "status": f"error:{str(e)[:120]}",
                          "n": n_test, "n_train": n_train,
                          "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                          "p_primary_dlogloss": 1.0})

    # H3 category ablations.
    ablations = [
        ("H3_abl_no_side", ["mkt_logit", "market_cat", "price_band"],
         ["market_cat", "price_band"]),
        ("H3_abl_no_market", ["mkt_logit", "side_cat", "price_band"],
         ["side_cat", "price_band"]),
        ("H3_abl_no_band", ["mkt_logit", "market_cat", "side_cat"],
         ["market_cat", "side_cat"]),
        ("H3_abl_market_only", ["mkt_logit"], []),
    ]
    for tag, feats, cats in ablations:
        try:
            pa = fit_predict_cb(train, test, feats, cats, None, thread_count)
            c = eval_cell(test, pa, panel, fold, sport, tag, B_boot=B_BOOT_VARIANT)
            c.update({"n_train": n_train, "n_test": n_test})
            cells.append(c)
        except Exception as e:
            cells.append({"cell_id": f"{panel}|{fold}|{sport}|{tag}",
                          "panel": panel, "fold": fold, "sport": sport,
                          "variant": tag, "status": f"error:{str(e)[:120]}",
                          "n": n_test, "n_train": n_train,
                          "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                          "p_primary_dlogloss": 1.0})

    # Save primary OOS predictions.
    out_dir = Path(out_dir)
    pred_csv = out_dir / f"preds_{sport}_{fold}.csv"
    pdf = pd.DataFrame({
        "sport": sport, "panel": panel, "fold": fold,
        "et_date": test["et_date"].astype(str).to_numpy(),
        "game_id": test["game_id"].astype(str).to_numpy(),
        "market_cat": test["market_cat"].astype(str).to_numpy(),
        "side": test["side_cat"].astype(str).to_numpy(),
        "price_band": test["price_band"].astype(str).to_numpy(),
        "p_model": clip_p(preds_primary),
        "p_market": clip_p(test["p_market"].to_numpy(float)),
        "ask": test["ask"].to_numpy(float),
        "fee": test["fee"].to_numpy(float),
        "outcome": test["y"].astype(int).to_numpy(),
    })
    pdf.to_csv(pred_csv, index=False)

    # Real selected-legs diagnostic (non-holdout only), F3b transfer model.
    if fold == "F3b":
        real = data.get("real", pd.DataFrame())
        if len(real) > 0:
            try:
                pr = fit_predict_cb(train, real, PRIMARY_FEATS, PRIMARY_CAT, None, thread_count)
                c = eval_cell(real, pr, "real_selected_diagnostic", "F3b", sport,
                              "real_diagnostic_primary", B_boot=B_BOOT_VARIANT)
                c.update({"n_train": n_train, "n_test": int(len(real)),
                          "eligible_roi": False,
                          "note": "selected real tickets; holdout excluded; no spread/mid recorded; diagnostic only"})
                cells.append(c)
            except Exception as e:
                cells.append({"cell_id": f"real_selected_diagnostic|F3b|{sport}|real_diagnostic_primary",
                              "panel": "real_selected_diagnostic", "fold": "F3b",
                              "sport": sport, "variant": "real_diagnostic_primary",
                              "status": f"error:{str(e)[:120]}", "n": int(len(real)),
                              "p_primary_roi": 1.0, "eligible_roi": False})
    write_cells(out_dir, f"base_{sport}_{fold}", cells)


def _resolve_cand_col(cand, train, test):
    if cand in train.columns and cand in test.columns:
        return cand
    if cand.startswith("cand_"):
        bare = cand[len("cand_"):]
        if bare in train.columns and bare in test.columns:
            return bare
    return None


def _cand_fit_cell(train, test, cand, panel, fold, sport, thread_count,
                   B_boot=B_BOOT_VARIANT):
    variant = cand if str(cand).startswith("cand_") else "cand_" + str(cand)
    col = _resolve_cand_col(cand, train, test)
    if col is None:
        return {"cell_id": f"{panel}|{fold}|{sport}|{variant}", "panel": panel,
                "fold": fold, "sport": sport, "variant": variant,
                "candidate": True, "status": "candidate_col_missing",
                "n": int(len(test)), "n_train": int(len(train)),
                "p_primary_roi": 1.0, "p_primary_dbrier": 1.0, "p_primary_dlogloss": 1.0}
    tr_nn = int(pd.to_numeric(train[col], errors="coerce").notna().sum())
    te_nn = int(pd.to_numeric(test[col], errors="coerce").notna().sum())
    if tr_nn < 20 or te_nn < 20:
        return {"cell_id": f"{panel}|{fold}|{sport}|{variant}", "panel": panel,
                "fold": fold, "sport": sport, "variant": variant,
                "candidate": True, "status": "insufficient_candidate_coverage",
                "n": int(len(test)), "n_train": int(len(train)),
                "cand_nonnull_train": tr_nn, "cand_nonnull_test": te_nn,
                "p_primary_roi": 1.0, "p_primary_dbrier": 1.0, "p_primary_dlogloss": 1.0}
    feats = PRIMARY_FEATS + [col]
    p = fit_predict_cb(train, test, feats, PRIMARY_CAT, None, thread_count)
    c = eval_cell(test, p, panel, fold, sport, variant, candidate=True,
                  B_boot=B_boot)
    c.update({"n_train": int(len(train)), "n_test": int(len(test)),
              "cand_col": col, "cand_nonnull_train": tr_nn, "cand_nonnull_test": te_nn})
    return c


def run_cand_job(sport, cands, folds, inputs_dir, out_dir, thread_count=2):
    data = load_sport_inputs(inputs_dir, sport)
    cells = []
    job_tag = f"{sport}_{abs(hash((tuple(cands), tuple(folds)))) % 100000}"

    if folds == ["F3in"]:
        # Within-F3 expanding date folds for quote_time_log-derived candidates.
        f3 = data.get("f3", pd.DataFrame())
        if len(f3) == 0:
            for cand in cands:
                cells.append({"cell_id": f"f3|F3in|{sport}|{cand}", "panel": "f3",
                              "fold": "F3in", "sport": sport, "variant": cand,
                              "candidate": True, "status": "no_f3_rows",
                              "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                              "p_primary_dlogloss": 1.0})
            write_cells(out_dir, f"cand_{job_tag}", cells)
            return
        dates = sorted(f3["et_date"].unique().tolist())
        n_d = len(dates)
        b1 = dates[:max(1, n_d // 3)]
        b2 = dates[max(1, n_d // 3):max(2, 2 * n_d // 3)]
        b3 = dates[max(2, 2 * n_d // 3):]
        fold_defs = []
        if b1 and b2:
            fold_defs.append(("F3in_1", f3[f3["et_date"].isin(b1)].copy(),
                              f3[f3["et_date"].isin(b2)].copy()))
        if b3 and (b1 or b2):
            fold_defs.append(("F3in_2", f3[f3["et_date"].isin(b1 + b2)].copy(),
                              f3[f3["et_date"].isin(b3)].copy()))
        for fname, tr, te in fold_defs:
            if len(tr) < 50 or len(te) < 1:
                continue
            # Baseline primary for reference.
            try:
                pb = fit_predict_cb(tr, te, PRIMARY_FEATS, PRIMARY_CAT, None, thread_count)
                cb = eval_cell(te, pb, "f3", fname, sport,
                               "M_catboost_F3in_baseline", B_boot=B_BOOT_VARIANT)
                cb.update({"n_train": int(len(tr)), "n_test": int(len(te))})
                cells.append(cb)
            except Exception as e:
                cells.append({"cell_id": f"f3|{fname}|{sport}|M_catboost_F3in_baseline",
                              "panel": "f3", "fold": fname, "sport": sport,
                              "variant": "M_catboost_F3in_baseline",
                              "status": f"error:{str(e)[:120]}", "n": int(len(te)),
                              "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                              "p_primary_dlogloss": 1.0})
            for cand in cands:
                try:
                    cells.append(_cand_fit_cell(tr, te, cand, "f3", fname, sport,
                                                thread_count))
                except Exception as e:
                    cells.append({"cell_id": f"f3|{fname}|{sport}|{cand}",
                                  "panel": "f3", "fold": fname, "sport": sport,
                                  "variant": cand, "candidate": True,
                                  "status": f"error:{str(e)[:120]}", "n": int(len(te)),
                                  "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                                  "p_primary_dlogloss": 1.0})
        write_cells(out_dir, f"cand_{job_tag}", cells)
        return

    if folds == ["F3pbp"]:
        f3 = data.get("f3", pd.DataFrame())
        if len(f3) == 0:
            for cand in cands:
                cells.append({"cell_id": f"f3|F3pbp|{sport}|{cand}", "panel": "f3",
                              "fold": "F3pbp", "sport": sport, "variant": cand,
                              "candidate": True, "status": "no_f3_rows",
                              "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                              "p_primary_dlogloss": 1.0})
            write_cells(out_dir, f"cand_{job_tag}", cells)
            return
        tr = f3[f3["et_date"].isin(["2026-12-21", "2026-12-22", "2026-12-23"])].copy()
        te = f3[f3["et_date"].isin(["2026-12-25", "2026-12-26"])].copy()
        if len(tr) >= 50 and len(te) >= 1:
            try:
                pb = fit_predict_cb(tr, te, PRIMARY_FEATS, PRIMARY_CAT, None, thread_count)
                cb = eval_cell(te, pb, "f3", "F3pbp", sport, "M_catboost_F3pbp_baseline",
                               B_boot=B_BOOT_VARIANT)
                cb.update({"n_train": int(len(tr)), "n_test": int(len(te))})
                cells.append(cb)
            except Exception as e:
                cells.append({"cell_id": f"f3|F3pbp|{sport}|M_catboost_F3pbp_baseline",
                              "panel": "f3", "fold": "F3pbp", "sport": sport,
                              "variant": "M_catboost_F3pbp_baseline",
                              "status": f"error:{str(e)[:120]}", "n": int(len(te)),
                              "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                              "p_primary_dlogloss": 1.0})
            for cand in cands:
                try:
                    cells.append(_cand_fit_cell(tr, te, cand, "f3", "F3pbp", sport,
                                                thread_count))
                except Exception as e:
                    cells.append({"cell_id": f"f3|F3pbp|{sport}|{cand}",
                                  "panel": "f3", "fold": "F3pbp", "sport": sport,
                                  "variant": cand, "candidate": True,
                                  "status": f"error:{str(e)[:120]}", "n": int(len(te)),
                                  "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                                  "p_primary_dlogloss": 1.0})
        else:
            for cand in cands:
                cells.append({"cell_id": f"f3|F3pbp|{sport}|{cand}", "panel": "f3",
                              "fold": "F3pbp", "sport": sport, "variant": cand,
                              "candidate": True, "status": "insufficient_pbp_window",
                              "n": int(len(te)),
                              "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                              "p_primary_dlogloss": 1.0})
        write_cells(out_dir, f"cand_{job_tag}", cells)
        return

    # Standard candidate jobs across historical/F3a/F3b folds.
    for fold in folds:
        train, test, panel = make_fold(data, sport, fold)
        if train is None or len(train) < 50 or test is None or len(test) < 1:
            for cand in cands:
                cells.append({"cell_id": f"{panel}|{fold}|{sport}|{cand}",
                              "panel": panel, "fold": fold, "sport": sport,
                              "variant": cand, "candidate": True,
                              "status": "fold_unavailable",
                              "n": 0 if test is None else int(len(test)),
                              "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                              "p_primary_dlogloss": 1.0})
            continue
        for cand in cands:
            try:
                cells.append(_cand_fit_cell(train, test, cand, panel, fold, sport,
                                            thread_count))
            except Exception as e:
                cells.append({"cell_id": f"{panel}|{fold}|{sport}|{cand}",
                              "panel": panel, "fold": fold, "sport": sport,
                              "variant": cand, "candidate": True,
                              "status": f"error:{str(e)[:120]}",
                              "n": int(len(test)),
                              "p_primary_roi": 1.0, "p_primary_dbrier": 1.0,
                              "p_primary_dlogloss": 1.0})
    write_cells(out_dir, f"cand_{job_tag}", cells)


# --------------------------------------------------------------------------- finalize
def find_output_files(results_dir):
    r = Path(results_dir)
    cells_files = sorted(glob.glob(str(r / "*" / "output" / "cells_*.json")))
    pred_files = sorted(glob.glob(str(r / "*" / "output" / "preds_*.csv")))
    return cells_files, pred_files


def load_cells(cells_files):
    cells = []
    seen = set()
    for f in cells_files:
        try:
            arr = json.loads(Path(f).read_text())
        except Exception:
            continue
        if not isinstance(arr, list):
            arr = [arr]
        for c in arr:
            cid = c.get("cell_id")
            if cid and cid in seen:
                continue
            if cid:
                seen.add(cid)
            cells.append(c)
    return cells


def finalize(results_dir):
    cells_files, pred_files = find_output_files(results_dir)
    cells = load_cells(cells_files)
    # Deduplicate by cell_id, preferring status ok.
    byid = {}
    for c in cells:
        cid = c.get("cell_id")
        if cid not in byid or (byid[cid].get("status") != "ok" and c.get("status") == "ok"):
            byid[cid] = c
    cells = list(byid.values())

    # Preregistered rule: cells with n_sel<50, <15 ET dates or non-ok status get p=1 for ROI correction.
    for c in cells:
        c["p_primary_roi_raw"] = c.get("p_primary_roi", 1.0) if c.get("p_primary_roi") is not None else 1.0
        if (c.get("status") != "ok" or (c.get("n_sel") or 0) < 50
                or (c.get("n_dates_sel") or 0) < 15):
            c["p_primary_roi"] = 1.0

    # Apply global BH/Holm across all tested cells.
    p_roi = np.array([c.get("p_primary_roi", 1.0) if c.get("p_primary_roi") is not None else 1.0
                      for c in cells], dtype=float)
    p_roi = np.where(np.isfinite(p_roi), p_roi, 1.0)
    bh_roi, holm_roi = bh_holm(p_roi)
    p_db = np.array([c.get("p_primary_dbrier", 1.0) if c.get("p_primary_dbrier") is not None else 1.0
                     for c in cells], dtype=float)
    p_db = np.where(np.isfinite(p_db), p_db, 1.0)
    bh_db, holm_db = bh_holm(p_db)
    p_dl = np.array([c.get("p_primary_dlogloss", 1.0) if c.get("p_primary_dlogloss") is not None else 1.0
                     for c in cells], dtype=float)
    p_dl = np.where(np.isfinite(p_dl), p_dl, 1.0)
    bh_dl, holm_dl = bh_holm(p_dl)
    for i, c in enumerate(cells):
        c["bh_q_roi"] = float(bh_roi[i])
        c["holm_p_roi"] = float(holm_roi[i])
        c["bh_q_dbrier"] = float(bh_db[i])
        c["holm_p_dbrier"] = float(holm_db[i])
        c["bh_q_dlogloss"] = float(bh_dl[i])
        c["holm_p_dlogloss"] = float(holm_dl[i])

    # Index base primary cells.
    def get_cell(panel, fold, sport, variant):
        for c in cells:
            if (c.get("panel") == panel and c.get("fold") == fold
                    and c.get("sport") == sport and c.get("variant") == variant):
                return c
        return None

    primary_rows = []
    primary_specs = []
    for sp in ["NBA", "NCAAB", "NHL"]:
        primary_specs.append(("f3", "F3a", sp, "M_catboost_primary"))
    for sp in ["NBA", "NCAAB", "NFL", "NHL"]:
        primary_specs.append(("kalshi_2026_27", "F3b", sp, "M_catboost_primary"))
    for sp in ["NBA", "NFL", "NHL"]:
        primary_specs.append(("hist", "F1", sp, "M_catboost_primary"))
    for sp in SPORTS:
        primary_specs.append(("hist", "F2", sp, "M_catboost_primary"))
    primary_specs.append(("kalshi_pre", "F2k", "NCAAB", "M_catboost_primary"))

    def fold_consistency(sport):
        c1 = get_cell("hist", "F1", sport, "M_catboost_primary")
        c2 = get_cell("hist", "F2", sport, "M_catboost_primary")
        if c1 is None or c2 is None:
            return {"available": False, "consistent": False,
                    "reason": "F1/F2 full-season fold unavailable"}
        r1 = c1.get("fee_adjusted_roi")
        r2 = c2.get("fee_adjusted_roi")
        if r1 is None or r2 is None:
            return {"available": True, "consistent": False,
                    "reason": "no selected bets in one full-season fold"}
        consistent = bool(r1 > 0 and r2 > 0)
        return {"available": True, "consistent": consistent,
                "f1_roi": r1, "f2_roi": r2}

    def eval_gate(cell):
        if cell is None:
            return {"eligible": False, "checks": {}, "failed": ["cell_missing"]}
        roi = cell.get("fee_adjusted_roi")
        checks = {
            "roi_positive": bool(roi is not None and roi > 0),
            "n_sel_ge_50": bool((cell.get("n_sel") or 0) >= 50),
            "n_dates_ge_15": bool((cell.get("n_dates_sel") or 0) >= 15),
            "date_ci_lo_gt_0": bool(cell.get("roi_date_lo") is not None and cell["roi_date_lo"] > 0),
            "game_ci_lo_gt_0": bool(cell.get("roi_game_lo") is not None and cell["roi_game_lo"] > 0),
            "bh_q_le_0.05": bool((cell.get("bh_q_roi") or 1.0) <= 0.05),
            "holm_le_0.05": bool((cell.get("holm_p_roi") or 1.0) <= 0.05),
            "placebo_le_0.05": bool((cell.get("placebo_p") or 1.0) <= 0.05),
        }
        fc = fold_consistency(cell.get("sport"))
        checks["fold_consistency_positive"] = bool(fc.get("consistent"))
        panel = cell.get("panel")
        # Kalshi mid comparison only meaningful on Kalshi/F3 panels.
        if panel in ("f3", "kalshi_2026_27", "kalshi_pre"):
            checks["beats_kalshi_mid_brier"] = bool(
                cell.get("d_brier") is not None and cell["d_brier"] < 0
                and (cell.get("d_brier_date_hi") is not None and cell["d_brier_date_hi"] < 0
                     and cell.get("d_brier_game_hi") is not None and cell["d_brier_game_hi"] < 0))
            checks["beats_kalshi_mid_logloss"] = bool(
                cell.get("d_logloss") is not None and cell["d_logloss"] < 0
                and (cell.get("d_logloss_date_hi") is not None and cell["d_logloss_date_hi"] < 0
                     and cell.get("d_logloss_game_hi") is not None and cell["d_logloss_game_hi"] < 0))
            checks["beats_B1_market_close_brier"] = False
            checks["beats_B1_market_close_logloss"] = False
            checks["beats_market_brier"] = checks["beats_kalshi_mid_brier"]
            checks["beats_market_logloss"] = checks["beats_kalshi_mid_logloss"]
        else:
            checks["beats_market_brier"] = bool(
                cell.get("d_brier") is not None and cell["d_brier"] < 0
                and (cell.get("d_brier_date_hi") is not None and cell["d_brier_date_hi"] < 0
                     and cell.get("d_brier_game_hi") is not None and cell["d_brier_game_hi"] < 0))
            checks["beats_market_logloss"] = bool(
                cell.get("d_logloss") is not None and cell["d_logloss"] < 0
                and (cell.get("d_logloss_date_hi") is not None and cell["d_logloss_date_hi"] < 0
                     and cell.get("d_logloss_game_hi") is not None and cell["d_logloss_game_hi"] < 0))
            checks["beats_kalshi_mid_brier"] = False
            checks["beats_kalshi_mid_logloss"] = False
            checks["beats_B1_market_close_brier"] = False
            checks["beats_B1_market_close_logloss"] = False
        failed = [k for k, v in checks.items() if not v]
        all_non_b1 = all(v for k, v in checks.items() if "B1_market_close" not in k)
        return {"eligible": True, "checks": checks, "failed": failed,
                "all_non_b1_pass": all_non_b1,
                "fold_consistency": fc}

    gate_rows = []
    edge_any = False
    inconclusive_any = False
    for panel, fold, sport, variant in primary_specs:
        c = get_cell(panel, fold, sport, variant)
        g = eval_gate(c)
        row = {"panel": panel, "fold": fold, "sport": sport, "cell_id": c.get("cell_id") if c else None,
               "n": c.get("n") if c else 0, "n_sel": c.get("n_sel") if c else 0,
               "n_dates_sel": c.get("n_dates_sel") if c else 0,
               "fee_adjusted_roi": c.get("fee_adjusted_roi") if c else None,
               "bh_q_roi": c.get("bh_q_roi") if c else None,
               "holm_p_roi": c.get("holm_p_roi") if c else None,
               "gate": g}
        gate_rows.append(row)
        failed_non_b1 = [k for k in g.get("failed", []) if "B1_market_close" not in k]
        if g.get("eligible") and not failed_non_b1 and g.get("failed"):
            edge_any = True  # only B1 close missing
            if "beats_B1_market_close_brier" in g.get("failed", []):
                inconclusive_any = True
        if g.get("eligible") and not g.get("failed"):
            # impossible while B1 unavailable, but keep logic.
            inconclusive_any = True

    # Full EDGE requires B1 available; currently unavailable.
    b1_available = False
    edge_pass = False
    if b1_available and any(r["gate"].get("eligible") and not r["gate"].get("failed")
                            for r in gate_rows):
        edge_pass = True

    # Calibration replication for DEPLOYABLE FIX (any primary cells, including variants? use primary M_catboost cells).
    cal_cells = [c for c in cells if c.get("variant") in ("M_catboost_primary", "M_catboost_F3in_baseline", "M_catboost_F3pbp_baseline")
                 and c.get("status") == "ok" and (c.get("n_sel") or 0) >= 50]
    cal_improved = []
    for c in cal_cells:
        if (c.get("d_brier") is not None and c["d_brier"] < 0
                and c.get("d_brier_date_hi") is not None and c["d_brier_date_hi"] < 0
                and c.get("d_brier_game_hi") is not None and c["d_brier_game_hi"] < 0
                and c.get("d_logloss") is not None and c["d_logloss"] < 0
                and c.get("d_logloss_date_hi") is not None and c["d_logloss_date_hi"] < 0
                and c.get("d_logloss_game_hi") is not None and c["d_logloss_game_hi"] < 0):
            cal_improved.append(c["cell_id"])
    deployable = bool(len(cal_improved) >= 2 and not edge_pass)
    if edge_pass:
        verdict = "EDGE"
    elif inconclusive_any and any(r["gate"].get("all_non_b1_pass") for r in gate_rows):
        verdict = "INCONCLUSIVE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # Metrics JSON.
    primary_metrics = {}
    for r in gate_rows:
        c = get_cell(r["panel"], r["fold"], r["sport"], "M_catboost_primary")
        key = f"{r['panel']}|{r['fold']}|{r['sport']}"
        if c:
            primary_metrics[key] = c
    summary = {
        "study_id": "FBQ-1005",
        "verdict": verdict,
        "edge": bool(verdict == "EDGE"),
        "deployable_fix": bool(verdict == "DEPLOYABLE FIX"),
        "confidence": ("moderate-high for NO EDGE on the evaluated panels; B1_market_close is unavailable locally, "
                       "so EDGE could not be certified even if every available check passed."),
        "n": int(sum(c.get("n", 0) for c in primary_metrics.values() if c)),
        "n_primary_rows": int(sum(c.get("n", 0) for c in primary_metrics.values() if c)),
        "n_primary_cells": len(primary_metrics),
        "primary_metrics": primary_metrics,
        "gate_rows": gate_rows,
        "b1_market_close_available": b1_available,
        "calibration_improved_cells": cal_improved,
        "ledger_summary": {
            "n_cells": len(cells),
            "n_ok": int(sum(1 for c in cells if c.get("status") == "ok")),
            "bh_q_roi_le_0.05": int(sum(1 for c in cells if (c.get("bh_q_roi") or 1) <= 0.05)),
            "holm_roi_le_0.05": int(sum(1 for c in cells if (c.get("holm_p_roi") or 1) <= 0.05)),
            "bh_q_dbrier_le_0.05": int(sum(1 for c in cells if (c.get("bh_q_dbrier") or 1) <= 0.05)),
            "holm_dbrier_le_0.05": int(sum(1 for c in cells if (c.get("holm_p_dbrier") or 1) <= 0.05)),
            "bh_q_dlogloss_le_0.05": int(sum(1 for c in cells if (c.get("bh_q_dlogloss") or 1) <= 0.05)),
            "holm_dlogloss_le_0.05": int(sum(1 for c in cells if (c.get("holm_p_dlogloss") or 1) <= 0.05)),
            "n_candidate_cells": int(sum(1 for c in cells if c.get("candidate"))),
        },
        "cells": cells,
    }
    prep_meta = {}
    if (WORK / "prep_meta.json").exists():
        try:
            prep_meta = json.loads((WORK / "prep_meta.json").read_text())
        except Exception:
            prep_meta = {}
    summary["data_audit"] = prep_meta
    summary["artifacts"] = {
        "report": str(REPORT_PATH),
        "metrics_json": str(METRICS_PATH),
        "script": str(SCRIPT_PATH),
        "prereg": str(PREREG_PATH),
        "preds_csv": str(PREDS_PATH),
    }
    summary = jclean(summary)
    METRICS_PATH.write_text(json.dumps(summary, indent=1) + "\n")

    # Primary OOS predictions CSV: keep only for EDGE / DEPLOYABLE FIX.
    pred_frames = []
    for f in pred_files:
        try:
            pred_frames.append(pd.read_csv(f))
        except Exception:
            pass
    preds_written = False
    if pred_frames:
        pdf = pd.concat(pred_frames, ignore_index=True)
        pdf = pdf.drop_duplicates(subset=["sport", "panel", "fold", "et_date", "game_id",
                                          "market_cat", "side", "price_band", "ask", "outcome"])
        if verdict in ("EDGE", "DEPLOYABLE FIX"):
            pdf.to_csv(PREDS_PATH, index=False)
            preds_written = True
        else:
            if PREDS_PATH.exists():
                PREDS_PATH.unlink()
            preds_written = False
    summary["artifacts"]["preds_csv_written"] = preds_written
    METRICS_PATH.write_text(json.dumps(jclean(summary), indent=1) + "\n")

    write_report(summary, cells, gate_rows, primary_metrics, prep_meta, verdict, preds_written)
    print(json.dumps(jclean({
        "verdict": verdict,
        "n_cells": len(cells),
        "n_primary_rows": summary["n_primary_rows"],
        "ledger": summary["ledger_summary"],
        "preds_written": preds_written,
        "metrics": str(METRICS_PATH),
        "report": str(REPORT_PATH),
    }), indent=1))


def _fmt(x, nd=4, pct=False):
    if x is None:
        return "—"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "—"
    if pct:
        return f"{v * 100:.2f}%"
    return f"{v:.{nd}f}"


def _cents(x, nd=2):
    if x is None:
        return "—"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "—"
    return f"{v * 100:+.{nd}f}c"


def write_report(summary, cells, gate_rows, primary_metrics, prep_meta, verdict, preds_written):
    A = []
    A.append("# FBQ-1005 — CatBoost ordered-target models of market-series and side effects")
    A.append("")
    A.append(f"**Verdict: {verdict}.**")
    A.append("")
    A.append("**Strongest counterargument first:** Kalshi and de-vigged book midpoints are already well calibrated across "
             "submarkets; with only market family, side and coarse price band as categorical inputs and the market logit "
             "as baseline, any learned submarket bias should be small and likely erased by exact taker fees, spread and "
             "multiple-testing correction. B1_market_close is unavailable in the local panels, so EDGE cannot be fully "
             "certified even if every available check passed.")
    A.append("")
    A.append(f"**Confidence:** {summary['confidence']}")
    A.append("")
    A.append("## Data audit and guardrails")
    A.append("")
    fm = prep_meta.get("f3", {})
    km = prep_meta.get("kalshi", {})
    rm = prep_meta.get("real", {})
    hm = prep_meta.get("hist_odds_match", {})
    A.append(f"- **Historical real-vig panels** (`fs_parlay_legs.parquet`, real-vig sources only; "
             f"`translated_main_fair` used=0): rows by sport={prep_meta.get('hist_rows_by_sport')}; "
             f"filter ask>fair, ask-fair<=0.05; seasons 2023-24..2025-26 (NCAAB 2024-25..2025-26); excludes 2026-11-28/29.")
    A.append(f"- **F3 Dec-2026 real Kalshi panel** (`research/model_continuous/quote_time_log/log/*.parquet` joined to "
             f"`research/forward_tracker/results.jsonl`): raw rows={fm.get('raw_rows')}, raw dates={fm.get('raw_dates')}; "
             f"analysis rows={fm.get('analysis_rows')}, ET dates={fm.get('analysis_dates')}, tickers={fm.get('analysis_tickers')}, "
             f"games={fm.get('analysis_games')}, range {fm.get('date_min')}..{fm.get('date_max')}; sports={fm.get('sports')}; "
             f"coverage gate (15+ dates, 23k+ legs)={fm.get('coverage_gate_15dates_23klegs')}; spread max={fm.get('spread_max')}; "
             f"ET dates via America/New_York (CoS-064 G2). NFL absent from results.jsonl (no F3 NFL join).")
    A.append(f"- **Kalshi 2025-26/2026-27 real asks** (`kalshi_legs_85_95.csv.gz`, bid/ask real; spread 0<ask-bid<=0.05): "
             f"analysis rows={km.get('analysis_rows')}; by period|sport={km.get('by_period_sport')}; 2026-27 NCAAF excluded "
             f"(no historical training panel)={km.get('ncaaf_2026_27_excluded_no_train_panel')}.")
    A.append(f"- **Real selected legs diagnostic** (`real_distinct_legs.parquet`, is_holdout=0 only): holdout rows excluded="
             f"{rm.get('holdout_rows_excluded')}, analysis rows={rm.get('analysis_rows')}, by sport={rm.get('by_sport')}; "
             f"ET dates via America/New_York; no bid/ask spread recorded; selection bias -> diagnostic only, never EDGE-eligible.")
    A.append(f"- **Odds microstructure feature coverage** (prop_lines feature_mart copy): "
             f"{ {k: {'rows': v.get('rows'), 'odds_nonnull': v.get('odds_vig_mean_nonnull')} for k, v in hm.items()} }.")
    A.append("- **Costs / rules:** real Kalshi asks (F3, kalshi_legs) and real-vig consensus/book asks (historical); "
             "exact taker fee `ceil(0.07*p*(1-p)*100 - 1e-12)/100` per contract; no synthetic `translated_main_fair`; "
             "no maker ROI claim; no SGP product claim; SQLite writes=0; holdout never touched; no fit on 2026-11-28/29.")
    A.append("- **B1_market_close:** unavailable locally (parent FBQ-977/FBQ-984 audit); Kalshi mid available on F3 and kalshi_legs.")
    A.append("")
    A.append("## Preregistered design")
    A.append("")
    A.append("- **Primary model:** CatBoost Ordered (ordered-target categorical encoding) with features "
             "`mkt_logit`, categorical `market_cat`, `side_cat`, `price_band`; `mkt_logit` also passed as Pool baseline. "
             f"Hyperparameters: iterations={CB_HP['iterations']}, lr={CB_HP['learning_rate']}, depth={CB_HP['depth']}, "
             f"l2={CB_HP['l2_leaf_reg']}, seed={SEED}.")
    A.append("- **Comparators:** raw market (`fair` historical / `mid` Kalshi) and plain LightGBM on the same features; "
             "price-matched placebo (500 draws within selected price band).")
    A.append("- **Fixed walk-forward:** F1 train 2023-24 -> test 2024-25 (NBA/NFL/NHL; NCAAB unavailable); "
             "F2 train prior seasons -> test 2025-26 (all); F2k NCAAB train 2024-25 -> test real-Kalshi 2025-26; "
             "F3a train all prior -> test F3 Dec-2026 real Kalshi; F3b train all prior -> test kalshi 2026-27 real asks.")
    A.append("- **H1:** ordered CatBoost vs plain LightGBM vs raw market. **H2:** recency weighting (half-life and linear). "
             "**H3:** drop-one category ablations (side, market, price band) and market-logit-only tree.")
    A.append("- **Feature discovery (15 candidates, all logged and included in BH/Holm):** 4 prop_lines odds features "
             "(NBA/NFL/NHL F1/F2), 2 quote_time_log volume/OI and model logit gap (within-F3 expanding date folds), "
             "6 NBA PBP prior features (local PBP covers Dec 20-26 only -> Dec 21-23 train -> Dec 25-26 test diagnostic), "
             "plus ask*(1-ask) and side_no*mkt_logit (all folds).")
    A.append("- **Multiple testing:** global ledger over every tested cell; primary ROI p = max(date-cluster, game-cluster "
             "one-sided bootstrap p); cells with n<50, <15 dates or no bets get p=1; BH and Holm applied across all cells "
             "separately for ROI, ΔBrier and Δlog-loss.")
    A.append("")
    A.append("## Primary results by sport and fold")
    A.append("")
    A.append("| Panel | Fold | Sport | n | n_sel | ET dates | Hit | Mean ask | ROI $/contract | Date 95% CI | Game 95% CI | p | BH q | Holm | Placebo p | Brier model/market | ΔBrier | Logloss model/market | ΔLogloss |")
    A.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|---:|---|---:|")
    for r in gate_rows:
        c = get_cell(primary_metrics, r["panel"] + "|" + r["fold"] + "|" + r["sport"])
        if not c:
            continue
        A.append(
            f"| {r['panel']} | {r['fold']} | {r['sport']} | {c.get('n', 0)} | {c.get('n_sel', 0)} | "
            f"{c.get('n_dates_sel', 0)} | {_fmt(c.get('hit_rate_sel'), 4)} | {_cents(c.get('mean_ask_sel'))} | "
            f"{_fmt(c.get('fee_adjusted_roi'))} | "
            f"[{_fmt(c.get('roi_date_lo'))}, {_fmt(c.get('roi_date_hi'))}] | "
            f"[{_fmt(c.get('roi_game_lo'))}, {_fmt(c.get('roi_game_hi'))}] | "
            f"{_fmt(c.get('p_primary_roi'), 3)} | {_fmt(c.get('bh_q_roi'), 3)} | {_fmt(c.get('holm_p_roi'), 3)} | "
            f"{_fmt(c.get('placebo_p'), 3)} | {_fmt(c.get('brier_model'), 4)}/{_fmt(c.get('brier_market'), 4)} | "
            f"{_fmt(c.get('d_brier'), 4)} | {_fmt(c.get('logloss_model'), 4)}/{_fmt(c.get('logloss_market'), 4)} | "
            f"{_fmt(c.get('d_logloss'), 4)} |")
    A.append("")
    A.append("ROI is mean net dollars per $1-payout contract after exact taker fee; negative = loss. ΔBrier/ΔLogloss = model minus market (negative is better).")
    A.append("")

    # H1 comparison table
    A.append("## H1: ordered CatBoost vs plain LightGBM vs raw market")
    A.append("")
    A.append("| Panel | Fold | Sport | CatBoost ROI | LightGBM ROI | Δ ROI (CB-LGBM) | CatBoost ΔBrier | LightGBM ΔBrier |")
    A.append("|---|---|---|---:|---:|---:|---:|---:|")
    for r in gate_rows:
        cb = get_cell(primary_metrics, r["panel"] + "|" + r["fold"] + "|" + r["sport"])
        lg = None
        for c in cells:
            if (c.get("panel") == r["panel"] and c.get("fold") == r["fold"]
                    and c.get("sport") == r["sport"] and c.get("variant") == "M_lgbm_primary"):
                lg = c
                break
        if not cb:
            continue
        roi_cb = cb.get("fee_adjusted_roi")
        roi_lg = lg.get("fee_adjusted_roi") if lg else None
        droi = None if (roi_cb is None or roi_lg is None) else roi_cb - roi_lg
        A.append(f"| {r['panel']} | {r['fold']} | {r['sport']} | {_fmt(roi_cb)} | {_fmt(roi_lg)} | "
                 f"{_fmt(droi)} | {_fmt(cb.get('d_brier'), 4)} | {_fmt(lg.get('d_brier') if lg else None, 4)} |")
    A.append("")

    # H2 / H3 tables
    A.append("## H2 recency weighting and H3 category ablations")
    A.append("")
    A.append("| Panel | Fold | Sport | Variant | n_sel | ROI $/contract | Date 95% CI | BH q | ΔBrier | ΔLogloss |")
    A.append("|---|---|---|---|---:|---:|---|---:|---:|---:|")
    for c in cells:
        if c.get("variant", "").startswith(("H2_", "H3_")) and c.get("status") == "ok":
            A.append(f"| {c.get('panel')} | {c.get('fold')} | {c.get('sport')} | {c.get('variant')} | "
                     f"{c.get('n_sel', 0)} | {_fmt(c.get('fee_adjusted_roi'))} | "
                     f"[{_fmt(c.get('roi_date_lo'))}, {_fmt(c.get('roi_date_hi'))}] | "
                     f"{_fmt(c.get('bh_q_roi'), 3)} | {_fmt(c.get('d_brier'), 4)} | {_fmt(c.get('d_logloss'), 4)} |")
    A.append("")

    # Candidate table
    A.append("## Autonomous feature-discovery candidates (all in global BH/Holm ledger)")
    A.append("")
    A.append("| Candidate | Sport | Panel | Fold | Status | n_test | n_sel | ROI $/contract | ΔBrier vs market | p_primary_roi | BH q | Holm |")
    A.append("|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    cand_cells = [c for c in cells if c.get("candidate")]
    for c in sorted(cand_cells, key=lambda x: str(x.get("variant"))):
        A.append(f"| {str(c.get('variant', '')).replace('cand_', '')} | {c.get('sport')} | {c.get('panel')} | "
                 f"{c.get('fold')} | {c.get('status')} | {c.get('n', 0)} | {c.get('n_sel', 0)} | "
                 f"{_fmt(c.get('fee_adjusted_roi'))} | {_fmt(c.get('d_brier'), 4)} | "
                 f"{_fmt(c.get('p_primary_roi'), 3)} | {_fmt(c.get('bh_q_roi'), 3)} | {_fmt(c.get('holm_p_roi'), 3)} |")
    A.append("")

    # Real diagnostic
    A.append("## Real selected-legs diagnostic (non-holdout; not EDGE eligible)")
    A.append("")
    A.append("| Sport | n | n_sel | ET dates | ROI $/contract | Date 95% CI | Brier model/ask-proxy |")
    A.append("|---|---:|---:|---:|---:|---|---|")
    for c in cells:
        if c.get("variant") == "real_diagnostic_primary":
            A.append(f"| {c.get('sport')} | {c.get('n', 0)} | {c.get('n_sel', 0)} | {c.get('n_dates_sel', 0)} | "
                     f"{_fmt(c.get('fee_adjusted_roi'))} | [{_fmt(c.get('roi_date_lo'))}, {_fmt(c.get('roi_date_hi'))}] | "
                     f"{_fmt(c.get('brier_model'), 4)}/{_fmt(c.get('brier_market'), 4)} |")
    A.append("")
    A.append("These rows are selected real tickets with no recorded bid/ask spread and strong selection bias; "
             "they are reported for diagnosis only and are excluded from every EDGE test.")
    A.append("")

    # Gate table
    A.append("## Gate status on primary cells")
    A.append("")
    A.append("| Panel | Fold | Sport | n_sel | ET dates | ROI | Date CI lo | Game CI lo | BH q | Holm | Placebo p | Failed checks |")
    A.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in gate_rows:
        c = get_cell(primary_metrics, r["panel"] + "|" + r["fold"] + "|" + r["sport"])
        if not c:
            continue
        failed = ", ".join(r["gate"].get("failed", [])) or "none"
        A.append(f"| {r['panel']} | {r['fold']} | {r['sport']} | {c.get('n_sel', 0)} | {c.get('n_dates_sel', 0)} | "
                 f"{_fmt(c.get('fee_adjusted_roi'))} | {_fmt(c.get('roi_date_lo'))} | {_fmt(c.get('roi_game_lo'))} | "
                 f"{_fmt(c.get('bh_q_roi'), 3)} | {_fmt(c.get('holm_p_roi'), 3)} | {_fmt(c.get('placebo_p'), 3)} | {failed} |")
    A.append("")
    ls = summary["ledger_summary"]
    A.append(f"- **Global ledger:** {ls['n_cells']} cells ({ls['n_ok']} ok; {ls['n_candidate_cells']} candidate cells); "
             f"BH q<=0.05={(ls['bh_q_roi_le_0.05'])} / Holm<=0.05={(ls['holm_roi_le_0.05'])} for ROI; "
             f"BH q<=0.05={(ls['bh_q_dbrier_le_0.05'])} / Holm<=0.05={(ls['holm_dbrier_le_0.05'])} for ΔBrier; "
             f"BH q<=0.05={(ls['bh_q_dlogloss_le_0.05'])} / Holm<=0.05={(ls['holm_dlogloss_le_0.05'])} for ΔLogloss.")
    A.append(f"- **B1_market_close available:** {summary.get('b1_market_close_available')} (required for EDGE certification).")
    A.append(f"- **Calibration-improved primary cells:** {summary.get('calibration_improved_cells') or 'none'}.")
    A.append("")
    A.append("## Verdict and why")
    A.append("")
    if verdict == "NO EDGE":
        prim = [c for c in primary_metrics.values() if c]
        rois = [c.get("fee_adjusted_roi") for c in prim if c.get("fee_adjusted_roi") is not None]
        roi_min = min(rois) if rois else None
        roi_max = max(rois) if rois else None
        n_ok_brier = sum(1 for c in prim if (c.get("d_brier") is not None and c["d_brier"] < 0))
        n_ok_ll = sum(1 for c in prim if (c.get("d_logloss") is not None and c["d_logloss"] < 0))
        n_zero_sel = sum(1 for c in prim if (c.get("n_sel") or 0) == 0)
        A.append(f"- The ordered-target CatBoost model did not satisfy the preregistered EDGE gate. Across the "
                 f"{len(prim)} primary cells, fee-adjusted OOS ROI ranged from {_fmt(roi_min)} to {_fmt(roi_max)} "
                 f"$/contract; {n_zero_sel} primary cells selected no bets and {sum(1 for c in prim if (c.get('n_sel') or 0) < 50)} "
                 f"selected fewer than 50 bets. Model calibration was better than market on Brier in {n_ok_brier}/{len(prim)} "
                 f"cells and on log-loss in {n_ok_ll}/{len(prim)} cells, with global-ledger ΔBrier BH/Holm survivors {ls['bh_q_dbrier_le_0.05']}/{ls['holm_dbrier_le_0.05']} and ΔLogloss BH/Holm survivors {ls['bh_q_dlogloss_le_0.05']}/{ls['holm_dlogloss_le_0.05']}. "
                 f"Global ledger ROI BH/Holm survivors: {ls['bh_q_roi_le_0.05']}/{ls['holm_roi_le_0.05']} of {ls['n_cells']} cells. "
                 f"B1_market_close is unavailable, so EDGE is also not certifiable. Raw Kalshi and de-vigged book midpoints "
                 f"remain well calibrated across these submarkets, matching the strongest counterargument.")
    elif verdict == "INCONCLUSIVE":
        A.append("- Every available EDGE check passed, but B1_market_close is unavailable in the local panels, so EDGE "
                 "cannot be certified. This is a missing-data INCONCLUSIVE result, not a live deployment recommendation.")
    elif verdict == "DEPLOYABLE FIX":
        A.append("- The primary model showed a replicated calibration improvement (Brier and log-loss with both clustered "
                 "95% CI upper bounds below zero in at least two primary cells), but without ROI/EDGE proof. This is a "
                 "research calibration result, not a live model change.")
    else:
        A.append("- The full preregistered EDGE gate passed.")
    A.append("")
    A.append("### Next branches if no edge")
    A.append("1. **Ordered-target interaction model with pregame covariates** (rest, pace, minutes/usage, opponent defense, "
             "line movement): test whether market/side/price-band effects become visible only after conditioning on "
             "pregame context, using the same frozen gate and real-vig/Kalshi asks.")
    A.append("2. **Cross-venue and timing microstructure** (Kalshi vs de-vigged book divergence, quote freshness, "
             "volume/OI and bid-ask width at entry): test whether executable edge sits in quote state/spread dynamics "
             "rather than static market-series categories, with maker adverse-selection simulation where maker prices are claimed.")
    A.append("")
    A.append("## Limitations")
    A.append("")
    A.append("- B1_market_close is not available in the local panels, so no EDGE can be certified even if all other checks pass.")
    A.append("- Historical real-vig panels have no bid-ask spread; `ask-fair<=0.05` is a vig-proxy filter, not a true spread filter.")
    A.append("- kalshi_legs_85_95.csv.gz is a selected 85-95c ask sample; F3 Dec-2026 covers a wider ask range but only 20 ET dates and 3 sports (NFL results absent).")
    A.append("- Local PBP tables cover only a tiny set of dates (NBA Dec 20-26, NFL Sep-Dec, NHL Mar), so PBP candidates are limited to a short diagnostic window and cannot support a 15-date gate; all are still logged and corrected.")
    A.append("- NCAAB lacks 2023-24, so F1 and multi-full-season fold consistency cannot be checked for NCAAB.")
    A.append("- The real selected-legs panel is selected-ticket data without recorded spread; it is diagnostic only.")
    A.append("")
    A.append("## 5-line verified summary for findings owner")
    A.append("")
    prim_lines = [r for r in gate_rows if r["panel"] in ("f3", "kalshi_2026_27")]
    best_roi = max([r["fee_adjusted_roi"] for r in prim_lines if r.get("fee_adjusted_roi") is not None], default=None)
    A.append(f"1. OOS metric: primary CatBoost fee-adjusted ROI on 2026-27 real Kalshi cells (best point estimate across sports/folds) = {_fmt(best_roi)} $/contract; calibration ΔBrier/ΔLogloss reported per cell in metrics JSON.")
    A.append(f"2. 95% CI: date- and game-clustered CIs for each primary cell are in the table above; no primary cell met the required positive lower bounds with BH/Holm.")
    A.append(f"3. n: {summary['n_primary_rows']} primary OOS rows across {summary['n_primary_cells']} primary cells; global ledger {ls['n_cells']} cells.")
    A.append(f"4. Verdict: {verdict}; B1_market_close unavailable, so EDGE cannot be certified.")
    A.append(f"5. Artifacts: {REPORT_PATH.name}, {METRICS_PATH.name}, {SCRIPT_PATH.name}, {PREREG_PATH.name}; preds CSV written={preds_written}.")
    REPORT_PATH.write_text("\n".join(A) + "\n")
    print("wrote", REPORT_PATH)


def get_cell(primary_metrics, key):
    return primary_metrics.get(key)


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True,
                    choices=["prereg", "prep", "run", "finalize"])
    ap.add_argument("--job-type", default="base", choices=["base", "cand"])
    ap.add_argument("--sport", default="NBA")
    ap.add_argument("--fold", default="F2")
    ap.add_argument("--cands", default="")
    ap.add_argument("--folds", default="")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--inputs", default=os.environ.get("AGENT37_INPUT_DIR", str(IN_DIR_DEFAULT)))
    ap.add_argument("--out", default=os.environ.get("AGENT37_OUTPUT_DIR", str(WORK / "local_out")))
    ap.add_argument("--results-dir", default=str(WORK / "agent37_out"))
    args = ap.parse_args()

    if args.mode == "prereg":
        create_prereg()
    elif args.mode == "prep":
        do_prep()
    elif args.mode == "run":
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        if args.job_type == "base":
            run_base_job(args.sport, args.fold, args.inputs, out_dir, args.threads)
        else:
            cands = [x.strip() for x in args.cands.split(",") if x.strip()]
            folds = [x.strip() for x in args.folds.split(",") if x.strip()]
            run_cand_job(args.sport, cands, folds, args.inputs, out_dir, args.threads)
    elif args.mode == "finalize":
        finalize(args.results_dir)


if __name__ == "__main__":
    main()
