#!/usr/bin/env python3
"""Batch 22 (batch22_v1): NBA Main-Line Player-Prop GPU Modeling on Data Lake.

Models:
  1. Walk-forward GPU Minutes Model (XGBoost CUDA + CatBoost GPU + Quantile p15/p85)
     trained on ALL NBA player box scores (seasons 2021-2025, strictly prior to target season).
  2. XGBoost CUDA (market-anchored residual + unanchored)
  3. CatBoost GPU (market-anchored residual + unanchored)
  4. PyTorch Temporal Transformer over player's last 20 prior game logs + tabular fusion
     (market-anchored residual + unanchored, with multi-task minutes/stat auxiliary loss)
  5. Out-of-fold validated Meta-Ensembles (residual ensemble + all-model ensemble)

Evaluation:
  - Exact match to commit 9fba8a5a7 (research/creative/nba_mainline/study.py):
    n10 >= 5, seasons 2025 & 2026 OOS (n = 47,869), holdout (>= 2026-12-28) untouched.
  - Per-season and pooled coverage tables at 5, 10, 15, 20, 25, 35, 50, 100%.
  - Wilson binomial 95% CIs + game-clustered bootstrap 95% CIs for accuracy and delta vs market favorite.
  - Success bar: beats market favorite by >= +3.0 pp at some coverage in 10-35% in >= 2 test seasons.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

VERSION = "batch22_v1"
COVERAGES = [0.05, 0.10, 0.15, 0.20, 0.25, 0.35, 0.50, 1.00]
SEQ_LEN = 20


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def wilson_ci(k: int, n: int, z: float = 1.959963984540054):
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def log_loss_clip(y, p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=np.float64)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def brier_score(y, p):
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    return float(np.mean((y - p) ** 2))


def game_clustered_bootstrap(df_sub: pd.DataFrame, hit_col: str, fav_sub_acc_by_game: pd.DataFrame,
                             n_boot: int = 800, seed: int = 42):
    """Game-clustered bootstrap 95% CI for model accuracy."""
    rng = np.random.default_rng(seed)
    g = df_sub.groupby("game_id", sort=False)[hit_col].agg(["sum", "count"])
    sums = g["sum"].to_numpy(dtype=np.float64)
    cnts = g["count"].to_numpy(dtype=np.float64)
    n_g = len(sums)
    if n_g < 2:
        p = float(sums.sum() / max(cnts.sum(), 1.0))
        return (p, p)
    idx = rng.integers(0, n_g, size=(n_boot, n_g))
    boot_p = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    lo, hi = np.quantile(boot_p, [0.025, 0.975])
    return (float(lo), float(hi))


def paired_game_cluster_delta_ci(df_all: pd.DataFrame, model_mask: np.ndarray, model_hit: np.ndarray,
                                 fav_mask: np.ndarray, fav_hit: np.ndarray,
                                 n_boot: int = 800, seed: int = 123):
    """Paired game-clustered bootstrap 95% CI for (model_acc - fav_acc) at the same coverage."""
    rng = np.random.default_rng(seed)
    tmp = pd.DataFrame({
        "game_id": df_all["game_id"].values,
        "m_hit": (model_mask * model_hit).astype(np.float64),
        "m_cnt": model_mask.astype(np.float64),
        "f_hit": (fav_mask * fav_hit).astype(np.float64),
        "f_cnt": fav_mask.astype(np.float64),
    })
    g = tmp.groupby("game_id", sort=False).sum()
    mh = g["m_hit"].to_numpy()
    mc = g["m_cnt"].to_numpy()
    fh = g["f_hit"].to_numpy()
    fc = g["f_cnt"].to_numpy()
    n_g = len(mh)
    if n_g < 2:
        return (0.0, 0.0, 1.0)
    idx = rng.integers(0, n_g, size=(n_boot, n_g))
    m_acc = mh[idx].sum(axis=1) / np.maximum(mc[idx].sum(axis=1), 1.0)
    f_acc = fh[idx].sum(axis=1) / np.maximum(fc[idx].sum(axis=1), 1.0)
    diff = m_acc - f_acc
    lo, hi = np.quantile(diff, [0.025, 0.975])
    # two-sided bootstrap p-value against 0
    p_val = float(2.0 * min(np.mean(diff <= 0.0), np.mean(diff >= 0.0)))
    return (float(lo), float(hi), min(1.0, p_val))


def train_walkforward_minutes_models(min_df: pd.DataFrame, prop_df: pd.DataFrame,
                                     use_gpu: bool, smoke: bool):
    """Train strictly out-of-sample walk-forward minutes models for seasons 2024, 2025, 2026."""
    import xgboost as xgb
    from catboost import CatBoostRegressor

    min_feats = [
        "is_home", "days_since_prev", "prev1_min", "prev2_min", "prev1_starter",
        "r_min3", "r_min5", "r_min10", "r_min20", "r_min_sd10", "r_min_floor5", "r_min_ceil5",
        "r_start5", "r_start20", "r_n20", "r_n_season",
        "r_usg_pm10", "r_fouls_pm10", "r_pm10", "r_fga10",
        "tf_rest_days", "tf_is_b2b", "tf_gp_prior",
        "own_l10_off", "own_l10_def", "own_l10_pace", "own_l10_margin",
        "opp_l10_off", "opp_l10_def", "opp_l10_pace", "opp_l10_margin",
        "opp_rest_days", "opp_is_b2b", "net_rtg_diff", "abs_net_rtg_diff",
    ]
    # Prepare matching columns on prop_df
    p_work = prop_df.copy()
    p_work["is_home"] = (p_work["home_away"].astype(str).str.lower() == "home").astype(np.float32)
    p_work["r_min3"] = pd.to_numeric(p_work["min3"], errors="coerce")
    p_work["r_min10"] = pd.to_numeric(p_work["min10"], errors="coerce")
    p_work["tf_rest_days"] = pd.to_numeric(p_work["rest_days"], errors="coerce")
    p_work["tf_is_b2b"] = pd.to_numeric(p_work["b2b"], errors="coerce")
    p_work["net_rtg_diff"] = (
        (pd.to_numeric(p_work["own_l10_off"], errors="coerce") - pd.to_numeric(p_work["own_l10_def"], errors="coerce"))
        - (pd.to_numeric(p_work["opp_l10_off"], errors="coerce") - pd.to_numeric(p_work["opp_l10_def"], errors="coerce"))
    )
    p_work["abs_net_rtg_diff"] = p_work["net_rtg_diff"].abs()

    for c in min_feats:
        min_df[c] = pd.to_numeric(min_df[c], errors="coerce").astype(np.float32)
        p_work[c] = pd.to_numeric(p_work[c], errors="coerce").astype(np.float32)

    out_cols = ["pred_min_xgb", "pred_min_cb", "pred_min", "pred_min_q15", "pred_min_q85"]
    for c in out_cols:
        prop_df[c] = np.nan

    metrics = {}
    n_est = 120 if smoke else 600
    for target_szn in [2024, 2025, 2026]:
        tr = min_df[min_df["season"] < target_szn]
        te_mask = (prop_df["season"] == target_szn).to_numpy()
        X_tr = tr[min_feats].to_numpy(dtype=np.float32)
        y_tr = tr["target_minutes"].to_numpy(dtype=np.float32)
        X_te = p_work.loc[te_mask, min_feats].to_numpy(dtype=np.float32)
        y_te = prop_df.loc[te_mask, "minutes"].to_numpy(dtype=np.float32)

        # Last 15% of training seasons chronologically as early-stopping val
        n_tr = len(X_tr)
        split = int(n_tr * 0.85)
        X_fit, y_fit = X_tr[:split], y_tr[:split]
        X_val, y_val = X_tr[split:], y_tr[split:]

        device = "cuda" if use_gpu else "cpu"
        xgb_m = xgb.XGBRegressor(
            n_estimators=n_est, learning_rate=0.03, max_depth=5,
            subsample=0.8, colsample_bytree=0.8, min_child_weight=30,
            reg_lambda=5.0, tree_method="hist", device=device,
            early_stopping_rounds=40, random_state=42 + target_szn,
        )
        xgb_m.fit(X_fit, y_fit, eval_set=[(X_val, y_val)], verbose=False)
        p_xgb = xgb_m.predict(X_te)

        # Quantile models for downside (q15) and upside (q85) minutes
        xgb_q15 = xgb.XGBRegressor(
            objective="reg:quantileerror", quantile_alpha=0.15,
            n_estimators=n_est // 2, learning_rate=0.04, max_depth=4,
            subsample=0.8, colsample_bytree=0.8, min_child_weight=40,
            reg_lambda=5.0, tree_method="hist", device=device,
            early_stopping_rounds=30, random_state=142 + target_szn,
        )
        xgb_q15.fit(X_fit, y_fit, eval_set=[(X_val, y_val)], verbose=False)
        p_q15 = xgb_q15.predict(X_te)

        xgb_q85 = xgb.XGBRegressor(
            objective="reg:quantileerror", quantile_alpha=0.85,
            n_estimators=n_est // 2, learning_rate=0.04, max_depth=4,
            subsample=0.8, colsample_bytree=0.8, min_child_weight=40,
            reg_lambda=5.0, tree_method="hist", device=device,
            early_stopping_rounds=30, random_state=242 + target_szn,
        )
        xgb_q85.fit(X_fit, y_fit, eval_set=[(X_val, y_val)], verbose=False)
        p_q85 = xgb_q85.predict(X_te)

        cb_m = CatBoostRegressor(
            iterations=n_est, learning_rate=0.04, depth=6, l2_leaf_reg=8.0,
            task_type="GPU" if use_gpu else "CPU",
            random_seed=42 + target_szn, verbose=0,
        )
        cb_m.fit(X_fit, y_fit, eval_set=(X_val, y_val), early_stopping_rounds=40, verbose=False)
        p_cb = cb_m.predict(X_te)

        p_ens = 0.5 * (p_xgb + p_cb)
        prop_df.loc[te_mask, "pred_min_xgb"] = p_xgb
        prop_df.loc[te_mask, "pred_min_cb"] = p_cb
        prop_df.loc[te_mask, "pred_min"] = p_ens
        prop_df.loc[te_mask, "pred_min_q15"] = np.minimum(p_q15, p_ens)
        prop_df.loc[te_mask, "pred_min_q85"] = np.maximum(p_q85, p_ens)

        rmse_ens = float(np.sqrt(np.mean((y_te - p_ens) ** 2)))
        mae_ens = float(np.mean(np.abs(y_te - p_ens)))
        rmse_base = float(np.sqrt(np.mean((y_te - np.nan_to_num(p_work.loc[te_mask, "r_min10"].to_numpy(), nan=28.0)) ** 2)))
        metrics[str(target_szn)] = {
            "train_rows": int(n_tr), "test_rows": int(te_mask.sum()),
            "rmse_ens": round(rmse_ens, 4), "mae_ens": round(mae_ens, 4),
            "rmse_min10_baseline": round(rmse_base, 4),
        }
        print(f"  [Minutes {target_szn}] train={n_tr:,} test={te_mask.sum():,} "
              f"RMSE={rmse_ens:.3f} (min10 baseline={rmse_base:.3f}) MAE={mae_ens:.3f}")

    return prop_df, metrics


def build_sequences_and_hit_rates(prop_df: pd.DataFrame, seq_df: pd.DataFrame):
    """Build strictly-prior [N, SEQ_LEN, 19] sequence tensors + prior hit-rates vs line."""
    t0 = time.time()
    seq_df = seq_df.sort_values(["athlete_id", "game_date", "game_id"]).reset_index(drop=True)
    seq_df["athlete_id"] = seq_df["athlete_id"].astype(str)
    seq_df["game_date_ord"] = pd.to_datetime(seq_df["game_date"]).to_numpy(dtype="datetime64[D]").astype(np.int64)

    base_cols = [
        "minutes", "points", "rebounds", "assists", "threes",
        "fga", "fg3a", "fta", "oreb", "dreb", "tov", "fouls", "plus_minus",
        "starter", "is_home", "own_pace", "opp_def",
    ]
    mat_all = seq_df[base_cols].fillna(0.0).to_numpy(dtype=np.float32)
    dates_all = seq_df["game_date_ord"].to_numpy(dtype=np.int64)
    aids = seq_df["athlete_id"].to_numpy()

    # Build index map athlete_id -> (start, end)
    boundaries = {}
    if len(aids) > 0:
        change = np.flatnonzero(aids[1:] != aids[:-1]) + 1
        starts = np.concatenate([[0], change])
        ends = np.concatenate([change, [len(aids)]])
        for s, e in zip(starts, ends):
            boundaries[aids[s]] = (int(s), int(e))

    market_to_col = {
        "player_points": 1,
        "player_rebounds": 2,
        "player_assists": 3,
        "player_threes": 4,
    }

    N = len(prop_df)
    X_seq = np.zeros((N, SEQ_LEN, 19), dtype=np.float32)
    seq_mask = np.ones((N, SEQ_LEN), dtype=np.bool_)  # True = padded/masked
    hit_rate_10 = np.full(N, np.nan, dtype=np.float32)
    hit_rate_20 = np.full(N, np.nan, dtype=np.float32)
    ewm_gap = np.full(N, np.nan, dtype=np.float32)

    p_aids = prop_df["athlete_id"].astype(str).to_numpy()
    p_dates = pd.to_datetime(prop_df["slate"]).to_numpy(dtype="datetime64[D]").astype(np.int64)
    p_mkts = prop_df["market"].astype(str).to_numpy()
    p_lines = prop_df["line"].to_numpy(dtype=np.float32)

    decay = np.exp(-np.arange(SEQ_LEN, dtype=np.float32) / 5.0)[::-1]

    for i in range(N):
        b = boundaries.get(p_aids[i])
        if b is None:
            continue
        s, e = b
        # Strictly prior games: game_date < slate
        d_slice = dates_all[s:e]
        pos = int(np.searchsorted(d_slice, p_dates[i], side="left"))
        if pos <= 0:
            continue
        take = min(pos, SEQ_LEN)
        sl_start = s + pos - take
        sl_end = s + pos
        sub = mat_all[sl_start:sl_end]  # [take, 17]
        d_diff = np.clip((p_dates[i] - dates_all[sl_start:sl_end]).astype(np.float32), 1.0, 180.0)
        mc = market_to_col.get(p_mkts[i], 1)
        stat_vals = sub[:, mc]
        stat_diff = stat_vals - p_lines[i]

        offset = SEQ_LEN - take
        X_seq[i, offset:, :17] = sub
        X_seq[i, offset:, 17] = stat_diff
        X_seq[i, offset:, 18] = np.log1p(d_diff)
        seq_mask[i, offset:] = False

        # Strictly prior hit rates vs current line
        k10 = min(take, 10)
        hit_rate_10[i] = float(np.mean(stat_vals[-k10:] > p_lines[i]))
        hit_rate_20[i] = float(np.mean(stat_vals > p_lines[i]))
        w = decay[offset:]
        ewm_gap[i] = float(np.sum(w * stat_diff) / np.sum(w))

    print(f"  Built sequences {X_seq.shape} in {time.time() - t0:.1f}s "
          f"(non-empty={(~seq_mask).any(axis=1).mean():.4f})")
    return X_seq, seq_mask, hit_rate_10, hit_rate_20, ewm_gap


def build_feature_matrix(df: pd.DataFrame):
    """Engineer full point-in-time tabular feature set."""
    d = df.copy()
    d["is_home"] = (d["home_away"].astype(str).str.lower() == "home").astype(np.float32)
    d["y_over"] = d["over_hit"].astype(np.int32)
    p_clip = d["p_over"].clip(0.02, 0.98).astype(np.float64)
    d["mkt_logit"] = logit(p_clip).astype(np.float32)
    d["form_gap"] = d["stat10"] - d["line"]
    d["form_gap_sd"] = d["form_gap"] / d["stat_sd"].replace(0, np.nan)
    d["min_trend"] = d["min3"] - d["min_ewm10"]
    d["pace_sum"] = d["t_pace"] + d["ot_pace"]

    # Market-specific rolling stat5/20/szn and per-min rates
    for suffix, cols in [
        ("stat5", ("r_pts5", "r_reb5", "r_ast5", "r_thr5")),
        ("stat20", ("r_pts20", "r_reb20", "r_ast20", "r_thr20")),
        ("stat_szn", ("r_pts_szn", "r_reb_szn", "r_ast_szn", "r_thr_szn")),
        ("pm10", ("r_pts_pm10", "r_reb_pm10", "r_ast_pm10", "r_thr_pm10")),
        ("pm20", ("r_pts_pm20", "r_reb_pm20", "r_ast_pm20", "r_thr_pm20")),
        ("dvp_tgt", ("dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm")),
    ]:
        d[suffix] = np.select(
            [d["market"] == "player_points", d["market"] == "player_rebounds",
             d["market"] == "player_assists", d["market"] == "player_threes"],
            [d[cols[0]], d[cols[1]], d[cols[2]], d[cols[3]]],
            default=np.nan,
        )

    d["stat5_minus_line"] = d["stat5"] - d["line"]
    d["stat20_minus_line"] = d["stat20"] - d["line"]
    d["stat_szn_minus_line"] = d["stat_szn"] - d["line"]
    d["stat_trend_5v20"] = d["stat5"] - d["stat20"]

    # Minutes-model derived features
    d["pred_min_iqr"] = d["pred_min_q85"] - d["pred_min_q15"]
    d["pred_min_delta"] = d["pred_min"] - d["min10"]
    d["pred_min_ratio"] = d["pred_min"] / d["min10"].clip(lower=5.0)
    d["proj_stat_10"] = d["pm10"] * d["pred_min"]
    d["proj_stat_20"] = d["pm20"] * d["pred_min"]
    sd_safe = d["stat_sd"].clip(lower=0.5)
    d["proj_gap_10"] = (d["proj_stat_10"] - d["line"]) / sd_safe
    d["proj_gap_20"] = (d["proj_stat_20"] - d["line"]) / sd_safe
    d["proj_gap_q15"] = (d["pm10"] * d["pred_min_q15"] - d["line"]) / sd_safe
    d["proj_gap_q85"] = (d["pm10"] * d["pred_min_q85"] - d["line"]) / sd_safe

    # Role / usage shifts
    d["start_shift"] = d["r_start5"] - d["r_start20"]
    d["usg_shift"] = d["r_usg_pm5"] - d["r_usg_pm10"]
    d["inj_any"] = d["inj_status"].notna().astype(np.float32)
    d["inj_quest"] = d["inj_status"].astype(str).str.lower().str.contains("quest|doubt", na=False).astype(np.float32)

    # Gold team matchup derived features
    d["own_l10_net"] = d["own_l10_off"] - d["own_l10_def"]
    d["opp_l10_net"] = d["opp_l10_off"] - d["opp_l10_def"]
    d["net_rtg_diff"] = d["own_l10_net"] - d["opp_l10_net"]
    d["abs_net_rtg_diff"] = d["net_rtg_diff"].abs()
    d["gold_pace_sum"] = d["own_l10_pace"] + d["opp_l10_pace"]
    d["expected_team_pts"] = (d["own_l10_off"] + d["opp_l10_def"]) * 0.5 * (d["gold_pace_sum"] / 200.0)
    d["blowout_x_star"] = d["abs_net_rtg_diff"] * d["star"].fillna(0.0)
    d["vacated_x_usg"] = d["vacated_min"].fillna(0.0) * d["r_usg_pm10"].fillna(0.0)

    for mk in ["player_points", "player_rebounds", "player_assists", "player_threes"]:
        d["mk_" + mk] = (d["market"] == mk).astype(np.float32)
    for pos in ["PG", "SG", "SF", "PF", "C", "G", "F"]:
        d["pos_" + pos] = (d["pos_abbr"].astype(str) == pos).astype(np.float32)

    feats = [
        # Market & microstructure
        "mkt_logit", "strength", "line", "nbooks", "line_move_down", "p_move",
        "p_over_std", "p_over_range", "p_over_skew", "line_std", "line_range", "n_distinct_lines",
        "avg_vig", "min_vig", "p_sharp_minus_soft", "p_fd_minus_dk", "p_bol_minus_mean",
        "p_move_mean", "p_move_max_abs", "n_snaps", "open_hours_before", "close_hours_before",
        # Walk-forward minutes model
        "pred_min", "pred_min_q15", "pred_min_q85", "pred_min_iqr", "pred_min_delta", "pred_min_ratio",
        "proj_stat_10", "proj_stat_20", "proj_gap_10", "proj_gap_20", "proj_gap_q15", "proj_gap_q85",
        # Player rolling form & sequences summary
        "form_gap", "form_gap_sd", "stat5_minus_line", "stat20_minus_line", "stat_szn_minus_line",
        "stat_trend_5v20", "hit_rate_10", "hit_rate_20", "ewm_gap", "stat_sd",
        "min_ewm10", "min_trend", "prev_min", "r_min5", "r_min20", "r_min_sd10", "r_min_floor5", "r_min_ceil5",
        "r_fga10", "r_fg3a10", "r_fta10", "r_oreb10", "r_dreb10", "r_tov10", "r_fouls10", "r_pm10",
        "r_usg_pm10", "r_usg_pm5", "usg_shift", "r_ts10", "r_fg3pct10", "r_fouls_pm10",
        "days_since_prev", "r_n20", "r_n_season",
        # Lineup, injury & role shifts
        "vacated_min", "opp_vacated_min", "own_miss", "opp_miss", "vacated_x_usg",
        "starter_now", "star", "first_back", "blowout_sens", "blowout_x_star",
        "r_start5", "r_start20", "start_shift", "inj_any", "inj_quest", "dvp_tgt",
        # Gold team/opponent context
        "is_home", "rest_days", "opp_rest_days", "b2b", "opp_is_b2b", "rest_adv",
        "travel_miles", "tz_shift", "crew_z", "tf_gp_prior",
        "t_pace", "ot_pace", "pace_sum", "t_net_rtg", "ot_net_rtg", "t_def_rtg", "ot_def_rtg",
        "own_l5_off", "own_l5_def", "own_l5_pace", "own_l5_efg", "own_l5_margin",
        "own_l10_off", "own_l10_def", "own_l10_pace", "own_l10_efg",
        "own_l10_fg3a_rate", "own_l10_tov_pct", "own_l10_orb_pct", "own_l10_ft_rate", "own_l10_pip", "own_l10_margin",
        "own_l20_off", "own_l20_def", "own_l20_pace",
        "opp_l5_off", "opp_l5_def", "opp_l5_pace", "opp_l5_efg", "opp_l5_margin",
        "opp_l10_off", "opp_l10_def", "opp_l10_pace", "opp_l10_efg",
        "opp_l10_fg3a_rate", "opp_l10_tov_pct", "opp_l10_orb_pct", "opp_l10_ft_rate", "opp_l10_pip", "opp_l10_margin",
        "opp_l20_off", "opp_l20_def", "opp_l20_pace",
        "own_l10_net", "opp_l10_net", "net_rtg_diff", "abs_net_rtg_diff", "gold_pace_sum", "expected_team_pts",
        # Categorical indicators
        "mk_player_points", "mk_player_rebounds", "mk_player_assists", "mk_player_threes",
        "pos_PG", "pos_SG", "pos_SF", "pos_PF", "pos_C", "pos_G", "pos_F",
    ]
    for c in feats:
        d[c] = pd.to_numeric(d[c], errors="coerce").astype(np.float32)
    return d, feats


def train_pytorch_transformer(X_tab_tr, X_seq_tr, mask_tr, y_tr, mkt_tr, aux_tr,
                              X_tab_va, X_seq_va, mask_va, y_va, mkt_va, aux_va,
                              X_tab_te, X_seq_te, mask_te, mkt_te,
                              anchored: bool, use_gpu: bool, smoke: bool, seeds=(42, 1042)):
    """PyTorch Temporal Transformer over last 20 player game logs + Tabular Fusion."""
    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, TensorDataset

    device = torch.device("cuda" if (use_gpu and torch.cuda.is_available()) else "cpu")

    # Standardize tabular & sequence features strictly on train split
    tab_med = np.nanmedian(X_tab_tr, axis=0)
    tab_med = np.where(np.isnan(tab_med), 0.0, tab_med)
    def clean_tab(A):
        out = np.where(np.isnan(A), tab_med, A)
        return out
    T_tr = clean_tab(X_tab_tr)
    T_va = clean_tab(X_tab_va)
    T_te = clean_tab(X_tab_te)
    t_mu = T_tr.mean(axis=0)
    t_sd = np.where(T_tr.std(axis=0) < 1e-6, 1.0, T_tr.std(axis=0))
    T_tr = np.clip((T_tr - t_mu) / t_sd, -8.0, 8.0).astype(np.float32)
    T_va = np.clip((T_va - t_mu) / t_sd, -8.0, 8.0).astype(np.float32)
    T_te = np.clip((T_te - t_mu) / t_sd, -8.0, 8.0).astype(np.float32)

    valid_steps = X_seq_tr[~mask_tr]
    s_mu = valid_steps.mean(axis=0) if len(valid_steps) > 0 else np.zeros(X_seq_tr.shape[-1], dtype=np.float32)
    s_sd = valid_steps.std(axis=0) if len(valid_steps) > 0 else np.ones(X_seq_tr.shape[-1], dtype=np.float32)
    s_sd = np.where(s_sd < 1e-6, 1.0, s_sd)

    def norm_seq(S, M):
        out = np.clip((S - s_mu) / s_sd, -8.0, 8.0).astype(np.float32)
        out[M] = 0.0
        return out

    S_tr = norm_seq(X_seq_tr, mask_tr)
    S_va = norm_seq(X_seq_va, mask_va)
    S_te = norm_seq(X_seq_te, mask_te)

    # Guard against all-masked rows (Transformer NaN if every token is masked)
    def safe_mask(M):
        M2 = M.copy()
        all_m = M2.all(axis=1)
        M2[all_m, -1] = False
        return M2

    M_tr, M_va, M_te = safe_mask(mask_tr), safe_mask(mask_va), safe_mask(mask_te)

    class PropTransformer(nn.Module):
        def __init__(self, seq_dim, tab_dim, d_model=64, nhead=4, nlayers=2, dropout=0.2):
            super().__init__()
            self.seq_in = nn.Linear(seq_dim, d_model)
            self.pos_emb = nn.Parameter(torch.randn(1, SEQ_LEN, d_model) * 0.02)
            enc_layer = nn.TransformerEncoderLayer(
                d_model=d_model, nhead=nhead, dim_feedforward=128,
                dropout=dropout, activation="gelu", batch_first=True, norm_first=True,
            )
            self.encoder = nn.TransformerEncoder(enc_layer, num_layers=nlayers)
            self.attn_pool = nn.Linear(d_model, 1)
            self.tab_net = nn.Sequential(
                nn.Linear(tab_dim, 128), nn.LayerNorm(128), nn.GELU(), nn.Dropout(dropout),
                nn.Linear(128, 64), nn.LayerNorm(64), nn.GELU(), nn.Dropout(dropout),
            )
            self.head = nn.Sequential(
                nn.Linear(d_model + 64, 64), nn.LayerNorm(64), nn.GELU(), nn.Dropout(dropout),
                nn.Linear(64, 1),
            )
            self.aux_head = nn.Linear(d_model + 64, 2)
            self.anchored = anchored
            if anchored:
                # Start near zero residual
                nn.init.zeros_(self.head[-1].weight)
                nn.init.zeros_(self.head[-1].bias)

        def forward(self, seq, mask, tab, mkt_l):
            h = self.seq_in(seq) + self.pos_emb
            h = self.encoder(h, src_key_padding_mask=mask)
            scores = self.attn_pool(h).squeeze(-1).masked_fill(mask, -1e9)
            w = torch.softmax(scores, dim=-1).unsqueeze(-1)
            seq_ctx = (h * w).sum(dim=1)
            tab_ctx = self.tab_net(tab)
            fused = torch.cat([seq_ctx, tab_ctx], dim=-1)
            delta = self.head(fused).squeeze(-1)
            aux = self.aux_head(fused)
            if self.anchored:
                out_logit = mkt_l + 1.5 * torch.tanh(delta)
            else:
                out_logit = delta
            return out_logit, aux

    va_preds_seeds = []
    te_preds_seeds = []
    epochs = 4 if smoke else 24
    batch_size = 512

    for sd in seeds:
        torch.manual_seed(sd)
        np.random.seed(sd)
        model = PropTransformer(S_tr.shape[-1], T_tr.shape[-1]).to(device)
        opt = torch.optim.AdamW(model.parameters(), lr=1.5e-3, weight_decay=2e-2)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
        bce = nn.BCEWithLogitsLoss()
        huber = nn.SmoothL1Loss()

        ds_tr = TensorDataset(
            torch.from_numpy(S_tr), torch.from_numpy(M_tr),
            torch.from_numpy(T_tr), torch.from_numpy(mkt_tr.astype(np.float32)),
            torch.from_numpy(y_tr.astype(np.float32)), torch.from_numpy(aux_tr.astype(np.float32)),
        )
        dl_tr = DataLoader(ds_tr, batch_size=batch_size, shuffle=True, drop_last=False)

        best_loss = 1e9
        best_va = None
        best_state = None
        patience = 5
        bad = 0

        S_va_t = torch.from_numpy(S_va).to(device)
        M_va_t = torch.from_numpy(M_va).to(device)
        T_va_t = torch.from_numpy(T_va).to(device)
        mkt_va_t = torch.from_numpy(mkt_va.astype(np.float32)).to(device)

        for ep in range(epochs):
            model.train()
            for bs, bm, bt, bmk, by, baux in dl_tr:
                bs, bm, bt, bmk, by, baux = (
                    bs.to(device), bm.to(device), bt.to(device),
                    bmk.to(device), by.to(device), baux.to(device),
                )
                opt.zero_grad()
                out_l, out_aux = model(bs, bm, bt, bmk)
                loss = bce(out_l, by) + 0.10 * huber(out_aux, baux)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
            sched.step()

            model.eval()
            with torch.no_grad():
                va_logits = []
                for k in range(0, len(S_va), 2048):
                    ol, _ = model(S_va_t[k:k+2048], M_va_t[k:k+2048], T_va_t[k:k+2048], mkt_va_t[k:k+2048])
                    va_logits.append(ol.cpu().numpy())
                va_p = expit(np.concatenate(va_logits))
                vl = log_loss_clip(y_va, va_p)
            if vl < best_loss - 1e-5:
                best_loss = vl
                best_va = va_p
                best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}
                bad = 0
            else:
                bad += 1
                if bad >= patience:
                    break

        model.load_state_dict(best_state)
        model.eval()
        S_te_t = torch.from_numpy(S_te).to(device)
        M_te_t = torch.from_numpy(M_te).to(device)
        T_te_t = torch.from_numpy(T_te).to(device)
        mkt_te_t = torch.from_numpy(mkt_te.astype(np.float32)).to(device)
        with torch.no_grad():
            te_logits = []
            for k in range(0, len(S_te), 2048):
                ol, _ = model(S_te_t[k:k+2048], M_te_t[k:k+2048], T_te_t[k:k+2048], mkt_te_t[k:k+2048])
                te_logits.append(ol.cpu().numpy())
            te_p = expit(np.concatenate(te_logits))
        va_preds_seeds.append(best_va)
        te_preds_seeds.append(te_p)

    return np.mean(va_preds_seeds, axis=0), np.mean(te_preds_seeds, axis=0)


def fit_fold_models(df_tr, X_seq_tr, mask_tr, df_te, X_seq_te, mask_te, feats,
                    use_gpu: bool, smoke: bool, test_season: int):
    """Train all 6 GPU models on df_tr with chronological val split, predict df_te."""
    import xgboost as xgb
    from catboost import CatBoostClassifier, Pool

    # Sort training strictly chronologically for clean validation split (last 20%)
    order = np.argsort(pd.to_datetime(df_tr["slate"]).to_numpy())
    df_tr = df_tr.iloc[order].reset_index(drop=True)
    X_seq_tr = X_seq_tr[order]
    mask_tr = mask_tr[order]

    n_tr = len(df_tr)
    split = int(n_tr * 0.80)

    X_all = df_tr[feats].to_numpy(dtype=np.float32)
    y_all = df_tr["y_over"].to_numpy(dtype=np.int32)
    mkt_all = df_tr["mkt_logit"].to_numpy(dtype=np.float32)
    aux_all = np.column_stack([
        np.nan_to_num(df_tr["minutes"].to_numpy(dtype=np.float32), nan=28.0) / 48.0,
        np.clip(np.nan_to_num((df_tr["actual"] - df_tr["line"]).to_numpy(dtype=np.float32), nan=0.0) / 10.0, -3.0, 3.0),
    ]).astype(np.float32)

    X_fit, y_fit, mkt_fit, aux_fit = X_all[:split], y_all[:split], mkt_all[:split], aux_all[:split]
    X_val, y_val, mkt_val, aux_val = X_all[split:], y_all[split:], mkt_all[split:], aux_all[split:]
    X_te = df_te[feats].to_numpy(dtype=np.float32)
    mkt_te = df_te["mkt_logit"].to_numpy(dtype=np.float32)

    device = "cuda" if use_gpu else "cpu"
    n_est = 150 if smoke else 1000
    va_preds = {}
    te_preds = {}
    feat_imp = {}

    # 1. XGBoost market-anchored residual
    m_xgb_res = xgb.XGBClassifier(
        n_estimators=n_est, learning_rate=0.015, max_depth=4,
        subsample=0.8, colsample_bytree=0.7, min_child_weight=60,
        reg_lambda=12.0, reg_alpha=1.5, tree_method="hist", device=device,
        eval_metric="logloss", early_stopping_rounds=50, random_state=42 + test_season,
    )
    m_xgb_res.fit(
        X_fit, y_fit, base_margin=mkt_fit,
        eval_set=[(X_val, y_val)], base_margin_eval_set=[mkt_val], verbose=False,
    )
    va_preds["xgb_res"] = m_xgb_res.predict_proba(X_val, base_margin=mkt_val)[:, 1]
    te_preds["xgb_res"] = m_xgb_res.predict_proba(X_te, base_margin=mkt_te)[:, 1]
    imp = m_xgb_res.feature_importances_
    top_idx = np.argsort(imp)[::-1][:15]
    feat_imp["xgb_res"] = [(feats[i], round(float(imp[i]), 5)) for i in top_idx]

    # 2. XGBoost unanchored
    m_xgb_free = xgb.XGBClassifier(
        n_estimators=n_est, learning_rate=0.015, max_depth=4,
        subsample=0.8, colsample_bytree=0.7, min_child_weight=60,
        reg_lambda=12.0, reg_alpha=1.5, tree_method="hist", device=device,
        eval_metric="logloss", early_stopping_rounds=50, random_state=142 + test_season,
    )
    m_xgb_free.fit(X_fit, y_fit, eval_set=[(X_val, y_val)], verbose=False)
    va_preds["xgb_free"] = m_xgb_free.predict_proba(X_val)[:, 1]
    te_preds["xgb_free"] = m_xgb_free.predict_proba(X_te)[:, 1]

    # 3. CatBoost market-anchored residual
    p_fit_res = Pool(X_fit, y_fit, baseline=mkt_fit)
    p_val_res = Pool(X_val, y_val, baseline=mkt_val)
    p_te_res = Pool(X_te, baseline=mkt_te)
    m_cb_res = CatBoostClassifier(
        iterations=n_est, learning_rate=0.02, depth=5, l2_leaf_reg=15.0,
        loss_function="Logloss", eval_metric="Logloss",
        task_type="GPU" if use_gpu else "CPU",
        random_seed=42 + test_season, verbose=0,
    )
    m_cb_res.fit(p_fit_res, eval_set=p_val_res, early_stopping_rounds=50, verbose=False)
    va_preds["cb_res"] = m_cb_res.predict_proba(p_val_res)[:, 1]
    te_preds["cb_res"] = m_cb_res.predict_proba(p_te_res)[:, 1]

    # 4. CatBoost unanchored
    m_cb_free = CatBoostClassifier(
        iterations=n_est, learning_rate=0.02, depth=5, l2_leaf_reg=15.0,
        loss_function="Logloss", eval_metric="Logloss",
        task_type="GPU" if use_gpu else "CPU",
        random_seed=142 + test_season, verbose=0,
    )
    m_cb_free.fit(X_fit, y_fit, eval_set=(X_val, y_val), early_stopping_rounds=50, verbose=False)
    va_preds["cb_free"] = m_cb_free.predict_proba(X_val)[:, 1]
    te_preds["cb_free"] = m_cb_free.predict_proba(X_te)[:, 1]

    # 5. PyTorch Temporal Transformer (market-anchored residual)
    seeds_res = (42,) if smoke else (42, 1042, 2042)
    va_preds["trans_res"], te_preds["trans_res"] = train_pytorch_transformer(
        X_fit, X_seq_tr[:split], mask_tr[:split], y_fit, mkt_fit, aux_fit,
        X_val, X_seq_tr[split:], mask_tr[split:], y_val, mkt_val, aux_val,
        X_te, X_seq_te, mask_te, mkt_te,
        anchored=True, use_gpu=use_gpu, smoke=smoke, seeds=seeds_res,
    )

    # 6. PyTorch Temporal Transformer (unanchored)
    seeds_free = (42,) if smoke else (42, 1042)
    va_preds["trans_free"], te_preds["trans_free"] = train_pytorch_transformer(
        X_fit, X_seq_tr[:split], mask_tr[:split], y_fit, mkt_fit, aux_fit,
        X_val, X_seq_tr[split:], mask_tr[split:], y_val, mkt_val, aux_val,
        X_te, X_seq_te, mask_te, mkt_te,
        anchored=False, use_gpu=use_gpu, smoke=smoke, seeds=seeds_free,
    )

    # Optimize convex logit-blend weights strictly on chronological val set (zero test leakage)
    def fit_blend(names):
        L_va = np.column_stack([logit(np.clip(va_preds[k], 1e-5, 1 - 1e-5)) for k in names])
        L_te = np.column_stack([logit(np.clip(te_preds[k], 1e-5, 1 - 1e-5)) for k in names])
        w0 = np.ones(len(names)) / len(names)
        def obj(w):
            w = np.maximum(w, 0.0)
            w = w / np.maximum(w.sum(), 1e-9)
            return log_loss_clip(y_val, expit(L_va @ w))
        res = minimize(obj, w0, method="SLSQP",
                       bounds=[(0.0, 1.0)] * len(names),
                       constraints={"type": "eq", "fun": lambda w: np.sum(w) - 1.0})
        w_opt = np.maximum(res.x, 0.0)
        w_opt = w_opt / w_opt.sum()
        return expit(L_te @ w_opt), {k: round(float(v), 4) for k, v in zip(names, w_opt)}

    te_preds["ens_res"], w_res = fit_blend(["xgb_res", "cb_res", "trans_res"])
    te_preds["ens_all"], w_all = fit_blend(["xgb_res", "xgb_free", "cb_res", "cb_free", "trans_res", "trans_free"])

    val_ll = {k: round(log_loss_clip(y_val, v), 5) for k, v in va_preds.items()}
    val_ll["market"] = round(log_loss_clip(y_val, expit(mkt_val)), 5)
    print(f"  [Fold {test_season}] Val log-loss: {val_ll}")
    print(f"  [Fold {test_season}] ens_res weights={w_res} | ens_all weights={w_all}")

    return te_preds, {"val_logloss": val_ll, "w_res": w_res, "w_all": w_all, "feat_imp": feat_imp}


def evaluate_coverage(oos: pd.DataFrame, model_cols: list, n_boot: int):
    """Evaluate per-season and pooled coverage tables with Wilson + game-clustered CIs."""
    oos = oos.copy()
    oos["hit_fav"] = oos["fav_hit"].astype(np.int32)
    oos["strength"] = (oos["p_over"] - 0.5).abs()

    # Precompute side hits & confidences
    for m in model_cols:
        pick_over = oos[f"p_{m}"] >= 0.5
        oos[f"hit_{m}"] = np.where(pick_over, oos["over_hit"], ~oos["over_hit"]).astype(np.int32)
        oos[f"conf_{m}"] = (oos[f"p_{m}"] - 0.5).abs()

    # Also agreement rule: ens_res agrees with market favorite
    oos["agree_ens_res"] = (oos["p_ens_res"] >= 0.5) == oos["fav_over"]

    # Helper to compute one coverage table for a given slice (either one season or pooled)
    def eval_slice(d: pd.DataFrame, scope_label: str):
        rows = []
        # Market favorite masks per coverage
        fav_pr = d["strength"].rank(ascending=False, pct=True).to_numpy()
        fav_hit_arr = d["hit_fav"].to_numpy()
        fav_stats = {}
        for cov in COVERAGES:
            fm = fav_pr <= cov
            n_f = int(fm.sum())
            k_f = int(fav_hit_arr[fm].sum())
            acc_f = k_f / max(n_f, 1)
            w_lo, w_hi = wilson_ci(k_f, n_f)
            c_lo, c_hi = game_clustered_bootstrap(d.loc[fm], "hit_fav", None, n_boot=n_boot, seed=42)
            fav_stats[cov] = (fm, acc_f, n_f)
            rows.append({
                "scope": scope_label, "model": "market_fav", "coverage": cov,
                "n": n_f, "n_games": int(d.loc[fm, "game_id"].nunique()),
                "acc": round(acc_f, 4), "fav_acc": round(acc_f, 4), "delta_pp": 0.0,
                "wilson_ci95": [round(w_lo, 4), round(w_hi, 4)],
                "cluster_ci95": [round(c_lo, 4), round(c_hi, 4)],
                "delta_cluster_ci95_pp": [0.0, 0.0], "delta_p_value": 1.0,
            })

        for m in model_cols:
            m_pr = d[f"conf_{m}"].rank(ascending=False, pct=True).to_numpy()
            m_hit_arr = d[f"hit_{m}"].to_numpy()
            for cov in COVERAGES:
                mm = m_pr <= cov
                n_m = int(mm.sum())
                k_m = int(m_hit_arr[mm].sum())
                acc_m = k_m / max(n_m, 1)
                fm, acc_f, _ = fav_stats[cov]
                delta_pp = (acc_m - acc_f) * 100.0
                w_lo, w_hi = wilson_ci(k_m, n_m)
                c_lo, c_hi = game_clustered_bootstrap(d.loc[mm], f"hit_{m}", None, n_boot=n_boot, seed=77)
                d_lo, d_hi, d_p = paired_game_cluster_delta_ci(
                    d, mm, m_hit_arr, fm, fav_hit_arr, n_boot=n_boot, seed=177
                )
                rows.append({
                    "scope": scope_label, "model": m, "coverage": cov,
                    "n": n_m, "n_games": int(d.loc[mm, "game_id"].nunique()),
                    "acc": round(acc_m, 4), "fav_acc": round(acc_f, 4),
                    "delta_pp": round(delta_pp, 3),
                    "wilson_ci95": [round(w_lo, 4), round(w_hi, 4)],
                    "cluster_ci95": [round(c_lo, 4), round(c_hi, 4)],
                    "delta_cluster_ci95_pp": [round(d_lo * 100.0, 3), round(d_hi * 100.0, 3)],
                    "delta_p_value": round(d_p, 4),
                })

        # Selective agreement rule (ranked among agreeing rows, evaluated at effective coverage of full slate)
        ag_mask_all = d["agree_ens_res"].to_numpy()
        conf_ag = np.where(ag_mask_all, d["conf_ens_res"].to_numpy(), -1.0)
        ag_pr = pd.Series(conf_ag).rank(ascending=False, pct=True).to_numpy()
        for cov in [0.05, 0.10, 0.15, 0.20, 0.25, 0.35, 0.50]:
            mm = (ag_pr <= cov) & ag_mask_all
            n_m = int(mm.sum())
            k_m = int(fav_hit_arr[mm].sum())
            acc_m = k_m / max(n_m, 1)
            fm, acc_f, _ = fav_stats[cov]
            delta_pp = (acc_m - acc_f) * 100.0
            w_lo, w_hi = wilson_ci(k_m, n_m)
            c_lo, c_hi = game_clustered_bootstrap(d.loc[mm], "hit_fav", None, n_boot=n_boot, seed=88)
            d_lo, d_hi, d_p = paired_game_cluster_delta_ci(
                d, mm, fav_hit_arr, fm, fav_hit_arr, n_boot=n_boot, seed=188
            )
            rows.append({
                "scope": scope_label, "model": "fav_agree_ens_res", "coverage": cov,
                "n": n_m, "n_games": int(d.loc[mm, "game_id"].nunique()),
                "acc": round(acc_m, 4), "fav_acc": round(acc_f, 4),
                "delta_pp": round(delta_pp, 3),
                "wilson_ci95": [round(w_lo, 4), round(w_hi, 4)],
                "cluster_ci95": [round(c_lo, 4), round(c_hi, 4)],
                "delta_cluster_ci95_pp": [round(d_lo * 100.0, 3), round(d_hi * 100.0, 3)],
                "delta_p_value": round(d_p, 4),
            })
        return rows

    all_rows = []
    for szn in [2025, 2026]:
        all_rows.extend(eval_slice(oos[oos["season"] == szn].reset_index(drop=True), str(szn)))
    all_rows.extend(eval_slice(oos.reset_index(drop=True), "pooled"))

    # Overall log-loss & Brier
    prob_metrics = {}
    for scope_label, d_sub in [("2025", oos[oos["season"] == 2025]),
                               ("2026", oos[oos["season"] == 2026]),
                               ("pooled", oos)]:
        y = d_sub["y_over"].to_numpy()
        pm = {"market": {"logloss": round(log_loss_clip(y, d_sub["p_over"]), 5),
                         "brier": round(brier_score(y, d_sub["p_over"]), 5)}}
        for m in model_cols:
            pm[m] = {"logloss": round(log_loss_clip(y, d_sub[f"p_{m}"]), 5),
                     "brier": round(brier_score(y, d_sub[f"p_{m}"]), 5)}
        prob_metrics[scope_label] = pm

    # Check success bar: beats market favorite by >= +3.0 pp at some coverage in [0.10, 0.35] in >= 2 test seasons
    cov_df = pd.DataFrame(all_rows)
    bar_hits = []
    for m in model_cols + ["fav_agree_ens_res"]:
        for cov in [0.10, 0.15, 0.20, 0.25, 0.35]:
            s25 = cov_df[(cov_df["scope"] == "2025") & (cov_df["model"] == m) & (cov_df["coverage"] == cov)]
            s26 = cov_df[(cov_df["scope"] == "2026") & (cov_df["model"] == m) & (cov_df["coverage"] == cov)]
            if len(s25) == 1 and len(s26) == 1:
                d25 = float(s25["delta_pp"].iloc[0])
                d26 = float(s26["delta_pp"].iloc[0])
                if d25 >= 3.0 and d26 >= 3.0:
                    bar_hits.append({"model": m, "coverage": cov, "delta_2025_pp": d25, "delta_2026_pp": d26})

    return all_rows, prob_metrics, bar_hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="research/runpod_gpu/batch22_build/data")
    ap.add_argument("--out-dir", default="research/runpod_gpu/batch22_out")
    ap.add_argument("--smoke", action="store_true", help="Fast GPU smoke test")
    ap.add_argument("--sanity", action="store_true", help="Fast (<10s) local data & assertion sanity check")
    ap.add_argument("--cpu", action="store_true", help="Force CPU mode")
    args = ap.parse_args()

    t_start = time.time()
    os.makedirs(args.out_dir, exist_ok=True)
    print(f"=== {VERSION} started at {datetime.now(timezone.utc).isoformat()} ===")

    prop_path = os.path.join(args.data_dir, "prop_dataset.parquet")
    min_path = os.path.join(args.data_dir, "minutes_train.parquet")
    seq_path = os.path.join(args.data_dir, "player_box_seq.parquet")

    prop_df = pd.read_parquet(prop_path)
    min_df = pd.read_parquet(min_path)
    seq_df = pd.read_parquet(seq_path)

    # Strict holdout assertions (Dec 28 2026 - Feb 25 2027 untouched)
    max_prop_date = str(pd.to_datetime(prop_df["slate"]).max().date())
    max_min_date = str(pd.to_datetime(min_df["game_date"]).max().date())
    max_seq_date = str(pd.to_datetime(seq_df["game_date"]).max().date())
    assert max_prop_date < "2026-12-28", f"Holdout leak in prop_dataset: {max_prop_date}"
    assert max_min_date < "2026-12-28", f"Holdout leak in minutes_train: {max_min_date}"
    assert max_seq_date < "2026-12-28", f"Holdout leak in player_box_seq: {max_seq_date}"
    print(f"Holdout assertion PASSED: prop_max={max_prop_date}, min_max={max_min_date}, seq_max={max_seq_date}")

    # Exact baseline filter from commit 9fba8a5a7: n10 >= 5
    prop_df = prop_df[prop_df["n10"].fillna(0) >= 5].reset_index(drop=True)
    print(f"Filtered prop_df (n10 >= 5): {len(prop_df):,} rows | seasons={prop_df['season'].value_counts().sort_index().to_dict()}")

    if args.sanity:
        oos_cnt = int(prop_df["season"].isin([2025, 2026]).sum())
        fav_acc = float(prop_df.loc[prop_df["season"].isin([2025, 2026]), "fav_hit"].mean())
        print(f"SANITY OK: OOS rows={oos_cnt:,} (expected 47,869), fav_acc={fav_acc:.4f} (expected 0.5514), elapsed={time.time()-t_start:.1f}s")
        return

    import torch
    use_gpu = (not args.cpu) and torch.cuda.is_available()
    gpu_name = torch.cuda.get_device_name(0) if use_gpu else "CPU"
    print(f"Device: {gpu_name} (use_gpu={use_gpu}, smoke={args.smoke})")

    if args.smoke:
        # Subsample for <30s smoke test on GPU
        min_df = min_df.sample(n=min(25000, len(min_df)), random_state=42).sort_values(["season", "game_date"]).reset_index(drop=True)
        prop_df = pd.concat([g.iloc[:2500] for _, g in prop_df.groupby("season", sort=True)], ignore_index=True)
        print(f"[SMOKE] Subsampled prop_df={len(prop_df):,}, min_df={len(min_df):,}")

    # Stage 1: Walk-forward GPU Minutes Model
    print("\n[Stage 1] Training walk-forward GPU Minutes Models...")
    prop_df, min_metrics = train_walkforward_minutes_models(min_df, prop_df, use_gpu=use_gpu, smoke=args.smoke)

    # Stage 2: Player game-log sequences + tabular feature engineering
    print("\n[Stage 2] Building player game-log sequences & feature matrix...")
    X_seq, seq_mask, hr10, hr20, ewm_g = build_sequences_and_hit_rates(prop_df, seq_df)
    prop_df["hit_rate_10"] = hr10
    prop_df["hit_rate_20"] = hr20
    prop_df["ewm_gap"] = ewm_g
    prop_df, feats = build_feature_matrix(prop_df)
    print(f"  Feature matrix: {len(feats)} tabular features + {X_seq.shape[1]}x{X_seq.shape[2]} sequence tensor")

    # Stage 3: Walk-forward prop models (2024 -> 2025; 2024+2025 -> 2026)
    print("\n[Stage 3] Walk-forward GPU Prop Modeling...")
    model_cols = ["xgb_res", "xgb_free", "cb_res", "cb_free", "trans_res", "trans_free", "ens_res", "ens_all"]
    oos_parts = []
    fold_meta = {}
    for test_szn, train_szns in [(2025, [2024]), (2026, [2024, 2025])]:
        tr_idx = prop_df["season"].isin(train_szns).to_numpy()
        te_idx = (prop_df["season"] == test_szn).to_numpy()
        df_tr = prop_df.loc[tr_idx].reset_index(drop=True)
        df_te = prop_df.loc[te_idx].reset_index(drop=True)
        print(f"\n--- Fold test={test_szn} (train={train_szns}, n_tr={len(df_tr):,}, n_te={len(df_te):,}) ---")
        te_preds, meta = fit_fold_models(
            df_tr, X_seq[tr_idx], seq_mask[tr_idx],
            df_te, X_seq[te_idx], seq_mask[te_idx],
            feats, use_gpu=use_gpu, smoke=args.smoke, test_season=test_szn,
        )
        for m in model_cols:
            df_te[f"p_{m}"] = te_preds[m]
        oos_parts.append(df_te)
        fold_meta[str(test_szn)] = meta

    oos = pd.concat(oos_parts, ignore_index=True)

    # Stage 4: Evaluation with Wilson + game-clustered CIs
    print("\n[Stage 4] Evaluating coverage tables & game-clustered bootstrap CIs...")
    n_boot = 200 if args.smoke else 1000
    cov_rows, prob_metrics, bar_hits = evaluate_coverage(oos, model_cols, n_boot=n_boot)

    # Market-level breakdown at 10%, 20%, 35%, 100% for best model vs market_fav
    pooled_ll = prob_metrics["pooled"]
    best_model = min(model_cols, key=lambda m: pooled_ll[m]["logloss"])
    cov_df = pd.DataFrame(cov_rows)
    best_cov_model = (
        cov_df[(cov_df["scope"] == "pooled") & (cov_df["coverage"].isin([0.10, 0.20, 0.35])) & (cov_df["model"] != "market_fav")]
        .groupby("model")["delta_pp"].mean().idxmax()
    )

    # Save predictions and summary JSON
    keep_cols = ["event_id", "game_id", "slate", "season", "market", "player", "line", "p_over", "over_hit", "fav_over", "fav_hit", "pred_min"] + [f"p_{m}" for m in model_cols]
    oos[keep_cols].to_parquet(os.path.join(args.out_dir, "oos_predictions.parquet"), index=False)

    summary = {
        "version": VERSION,
        "script_sha256": sha256_file(__file__),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "gpu_name": gpu_name,
        "smoke": bool(args.smoke),
        "elapsed_sec": round(time.time() - t_start, 2),
        "decision_time": "latest_pregame_snapshot (hours_before_commence >= 0, matching commit 9fba8a5a7 baseline)",
        "holdout_verified": {"max_prop_date": max_prop_date, "max_min_date": max_min_date, "max_seq_date": max_seq_date, "holdout_cutoff": "2026-12-28"},
        "n_oos": int(len(oos)),
        "oos_by_season": {str(int(k)): int(v) for k, v in oos["season"].value_counts().sort_index().items()},
        "n_features": len(feats),
        "features": feats,
        "seq_shape": [SEQ_LEN, int(X_seq.shape[2])],
        "minutes_model_metrics": min_metrics,
        "fold_meta": fold_meta,
        "prob_metrics": prob_metrics,
        "best_logloss_model": best_model,
        "best_coverage_model": best_cov_model,
        "success_bar_met": len(bar_hits) > 0,
        "success_bar_hits": bar_hits,
        "coverage_table": cov_rows,
    }
    with open(os.path.join(args.out_dir, "batch22_summary.json"), "w") as f:
        json.dump(summary, f, indent=2)

    print("\n=== SUMMARY (POOLED 2025+2026) ===")
    print("Prob metrics (pooled):", json.dumps(prob_metrics["pooled"], indent=2))
    print(f"Best log-loss model: {best_model} | Best 10-35% coverage model: {best_cov_model}")
    print(f"Success bar (>= +3.0 pp at 10-35% in both 2025 & 2026): {'MET' if bar_hits else 'NOT MET'} ({len(bar_hits)} hits)")
    sub_print = cov_df[(cov_df["scope"].isin(["2025", "2026", "pooled"])) &
                       (cov_df["coverage"].isin([0.10, 0.20, 0.35, 1.00])) &
                       (cov_df["model"].isin(["market_fav", "xgb_res", "cb_res", "trans_res", "ens_res", "ens_all", "fav_agree_ens_res"]))]
    print(sub_print[["scope", "model", "coverage", "n", "acc", "fav_acc", "delta_pp", "delta_cluster_ci95_pp"]].to_string(index=False))
    print(f"=== {VERSION} finished in {time.time() - t_start:.1f}s ===")


if __name__ == "__main__":
    main()
