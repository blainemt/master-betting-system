#!/usr/bin/env python3
"""FBQ-976: Role-state features (minutes volatility, starter flips, DNP streaks)
in a monotone GBDT instead of sequence nets.

Research only. Read-only derived inputs; no SQLite opened, no bets, no APIs,
no secrets, no live models/recorders touched. Writes only under
research/freebuff_runs/fbq976_work and the fbq976_* artifacts.

Design
------
1. Prior-only role-state features from local box player-games:
   - historical 2023-24..2025-26: box_compact.parquet (matches fs_nba_base
     actuals and minutes 100% on 73,943 rows)
   - 2026-27: box_compact through 12-23 + batch10 box 12-25/26 extension
   Features are computed at each completed game date (strictly prior information
   only) and attached to prop panels by last game date STRICTLY < panel ET date.
2. Historical F1/F2 season walk-forward on fs_nba_base real-vig consensus_main
   (pts/reb/ast/tpm; translated_main_fair rows = 0). B1_market_close = nv_over.
   BASE = monotone LightGBM residual over logit market close using pre-existing
   box/context features. ROLE = BASE + 15 role-state features.
   Pre-registered primary test (before scoring): PTS_OVER_ALL, ROLE vs
   B1_market_close on log-loss in F1 and F2 (secondary F3 vs Kalshi mid).
3. Dec-2026 F3 real Kalshi asks (KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT) using the
   canonical FBQ-911 Design B rolling-origin 3 folds; fits only on each fold's
   earlier training dates; Nov 28-29 never used.
4. Mandatory autonomous feature discovery: 8 box/market candidates + 3 PBP mart
   candidates, all WF-tested and included in global BH/Holm.
5. Fee-adjusted ROI (ceil(7*p*(1-p)*100)/100), spread<=0.05, DNP excluded,
   price-matched placebo, game- and ET-date-clustered B=2000 bootstrap CIs,
   BH and Holm across all tests, frozen_evaluator + blind_recompute on primary
   F3 predictions.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-976"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq976_work"
WORK.mkdir(parents=True, exist_ok=True)
STEM = "fbq976_ml_role_state_features_from_box_minutes_volatility"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
PREREG_PATH = WORK / "preregistration.json"

BOX_COMPACT = HERE / "fbq_fs_20261228_0809_0009_work/inputs/box_compact.parquet"
BOX_B10 = ROOT / "research/runpod_gpu/batch10_build/nba_box_player_games.parquet"
BASE_PATH = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
PBP_BOX = ROOT / "research/feature_mart/pbp/nba_player_box.parquet"
PBP_STINTS = ROOT / "research/feature_mart/pbp/nba_stints.parquet"
FBQ960_PATH = HERE / "fbq960_feat_nba_coach_first_substitution_rotation_microstructure.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
SHARP_BUNDLE = HERE / "fbq950_work/bundle/sharp_event_odds.parquet"

ET_SEED = 9762026
MIN_FIT_N = 60
MIN_CELL_N = 30
MIN_ROI_N = 10
ASK_LO, ASK_HI = 0.10, 0.90
STATS = ["pts", "reb", "ast", "tpm"]
STAT_LABEL = {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "3PT"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_DESIGN_B = [
    {"fold": "F3_f1", "train_start": "2026-12-03", "train_end": "2026-12-06",
     "test_start": "2026-12-07", "test_end": "2026-12-13"},
    {"fold": "F3_f2", "train_start": "2026-12-03", "train_end": "2026-12-13",
     "test_start": "2026-12-14", "test_end": "2026-12-19"},
    {"fold": "F3_f3", "train_start": "2026-12-03", "train_end": "2026-12-19",
     "test_start": "2026-12-21", "test_end": "2026-12-26"},
]

BASE_FEATS = [
    "line", "min_proj", "sd_stat", "mean_stat", "z_mean", "pct_min24", "p_min_lt24",
    "starter_rate", "is_guard", "is_wing", "is_center", "rest_days", "b2b",
    "home_flag", "abs_spread", "pace_game",
]
ROLE_CORE = [
    "role_min_mean_10", "role_min_sd_10", "role_min_cv_10", "role_min_iqr_10",
    "role_min_range_10", "role_min_trend_3_10", "role_min_mean_5", "role_p_min_lt20",
    "role_starter_rate_10", "role_starter_flip_last", "role_starter_flips_10",
    "role_dnp_rate_10", "role_dnp_streak", "role_usage_mean_10", "role_usage_sd_10",
]
CAND_BOX = [
    "cand_min_range_10", "cand_usage_trend_5_15", "cand_dnp_risk_10", "cand_rest_x_vol",
    "cand_pace_x_mincv", "cand_mincv_x_zmean", "cand_starter_dnp_risk",
    "cand_minvol_x_absspread",
]
CAND_PBP = ["cand_pbp_q1_share", "cand_pbp_q4_share", "cand_pbp_stint_churn"]
INVENTED = CAND_BOX + CAND_PBP

# Monotone constraints for OVER-side probability (negative sign for UNDER side).
# 0 = uncertain direction, left free.
MONO = {
    "line": -1, "min_proj": 1, "sd_stat": 0, "mean_stat": 1, "z_mean": -1,
    "pct_min24": -1, "p_min_lt24": -1, "starter_rate": 1, "is_guard": 0,
    "is_wing": 0, "is_center": 0, "rest_days": 0, "b2b": 0, "home_flag": 0,
    "abs_spread": 0, "pace_game": 1,
    "role_min_mean_10": 1, "role_min_mean_5": 1, "role_min_sd_10": 0,
    "role_min_cv_10": 0, "role_min_iqr_10": 0, "role_min_range_10": 0,
    "role_min_trend_3_10": 1, "role_p_min_lt20": -1, "role_starter_rate_10": 1,
    "role_starter_flip_last": 0, "role_starter_flips_10": 0,
    "role_dnp_rate_10": -1, "role_dnp_streak": -1,
    "role_usage_mean_10": 1, "role_usage_sd_10": 0,
    "cand_min_range_10": 0, "cand_usage_trend_5_15": 1, "cand_dnp_risk_10": -1,
    "cand_rest_x_vol": 0, "cand_pace_x_mincv": 0, "cand_mincv_x_zmean": 0,
    "cand_starter_dnp_risk": -1, "cand_minvol_x_absspread": 0,
    "cand_pbp_q1_share": 0, "cand_pbp_q4_share": 0, "cand_pbp_stint_churn": 0,
}
MODEL_FEATS = {"BASE": BASE_FEATS, "ROLE": BASE_FEATS + ROLE_CORE}
for _c in INVENTED:
    MODEL_FEATS[_c] = BASE_FEATS + [_c]


def log(msg: str) -> None:
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


# Load FBQ-960 module as a library for proven F3 builder / bootstrap / eval helpers.
_spec = importlib.util.spec_from_file_location("fbq960mod", str(FBQ960_PATH))
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)
M.BOX_PATH = BOX_B10
M.SHARP_PATH = SHARP_BUNDLE
M.BASE_PATH = BASE_PATH
M.B_BOOT = 2000
M.MIN_FIT_N = MIN_FIT_N
M.MIN_CELL_N = MIN_CELL_N
M.MIN_ROI_N = MIN_ROI_N
M.ASK_LO, M.ASK_HI = ASK_LO, ASK_HI
M._TESTS.clear()
TESTS = M._TESTS
add_test = M.add_test
taker_fee = M.taker_fee


# ===========================================================================
# 1. Load box player-games and build strictly-prior role-state features
# ===========================================================================
def load_box_and_state():
    log("loading box player-games (box_compact + batch10 Dec extension) ...")
    bc = pq.read_table(BOX_COMPACT).to_pandas()
    bc["gid"] = bc["gid"].astype(str)
    bc["pid"] = bc["pid"].astype(str)
    bc["date_et"] = bc["date_et"].astype(str)
    bc["season"] = bc["season_label"].astype(str).str[:4].astype(int)
    for c in ["starter", "dnp", "min", "pts", "reb", "ast", "tpm", "fga", "tov"]:
        bc[c] = pd.to_numeric(bc[c], errors="coerce")
    bc["starter"] = bc["starter"].fillna(0).astype(float)
    bc["dnp"] = bc["dnp"].fillna(False).astype(bool)
    bc["team_n"] = bc["team"].map(M.norm_team)
    bc["opp_n"] = bc["opp"].map(M.norm_team)
    n_bc = len(bc)

    b10 = pq.read_table(BOX_B10).to_pandas()
    b10["gid"] = b10["game_id"].astype(str).str.replace(r"\.0$", "", regex=True)
    b10["pid"] = b10["pid"].astype(str).str.replace(r"\.0$", "", regex=True)
    b10["date_et"] = pd.to_datetime(b10["date"]).dt.strftime("%Y-%m-%d")
    b10 = b10[b10["date_et"] >= "2026-12-24"].copy()
    ext = pd.DataFrame({
        "gid": b10["gid"], "pid": b10["pid"], "date_et": b10["date_et"],
        "season_label": "2026-27", "season": 2026,
        "team": b10["team"], "opp": b10["opp"], "posg": "",
        "starter": pd.to_numeric(b10["starter"], errors="coerce").fillna(0).astype(float),
        "dnp": b10["dnp"].fillna(False).astype(bool),
        "min": pd.to_numeric(b10["minutes"], errors="coerce"),
        "pts": pd.to_numeric(b10["pts"], errors="coerce"),
        "reb": pd.to_numeric(b10["reb"], errors="coerce"),
        "ast": pd.to_numeric(b10["ast"], errors="coerce"),
        "tpm": pd.to_numeric(b10["tpm"], errors="coerce"),
        "fga": np.nan, "tov": np.nan,
    })
    ext["team_n"] = ext["team"].map(M.norm_team)
    ext["opp_n"] = ext["opp"].map(M.norm_team)
    cols = ["gid", "pid", "date_et", "season_label", "season", "team", "opp", "posg",
            "starter", "dnp", "min", "pts", "reb", "ast", "tpm", "fga", "tov",
            "team_n", "opp_n"]
    df = pd.concat([bc[cols], ext[cols]], ignore_index=True)
    df = df.sort_values(["pid", "date_et", "gid"]).drop_duplicates(["pid", "date_et"],
                                                                    keep="last").reset_index(drop=True)
    log(f"  box rows compact={n_bc:,} ext={len(ext):,} unified={len(df):,} "
        f"games={df['gid'].nunique():,} dates={df['date_et'].nunique():,} "
        f"range={df['date_et'].min()}..{df['date_et'].max()}")

    df["played"] = (~df["dnp"]) & (df["min"] > 0)
    pf = df[df["played"]].copy().sort_values(["pid", "date_et"]).reset_index(drop=True)
    g = pf.groupby("pid", sort=False)
    pf["role_min_mean_10"] = g["min"].transform(lambda s: s.rolling(10, min_periods=2).mean())
    pf["role_min_sd_10"] = g["min"].transform(lambda s: s.rolling(10, min_periods=3).std(ddof=0))
    pf["role_min_mean_5"] = g["min"].transform(lambda s: s.rolling(5, min_periods=1).mean())
    pf["_min_mean_3"] = g["min"].transform(lambda s: s.rolling(3, min_periods=1).mean())
    pf["_q75"] = g["min"].transform(lambda s: s.rolling(10, min_periods=3).quantile(0.75))
    pf["_q25"] = g["min"].transform(lambda s: s.rolling(10, min_periods=3).quantile(0.25))
    pf["_max10"] = g["min"].transform(lambda s: s.rolling(10, min_periods=2).max())
    pf["_min10"] = g["min"].transform(lambda s: s.rolling(10, min_periods=2).min())
    pf["role_min_cv_10"] = pf["role_min_sd_10"] / pf["role_min_mean_10"].replace(0, np.nan)
    pf["role_min_iqr_10"] = pf["_q75"] - pf["_q25"]
    pf["role_min_range_10"] = pf["_max10"] - pf["_min10"]
    pf["role_min_trend_3_10"] = pf["_min_mean_3"] - pf["role_min_mean_10"]
    pf["_lt20"] = (pf["min"] < 20).astype(float)
    pf["role_p_min_lt20"] = pf.groupby("pid", sort=False)["_lt20"].transform(
        lambda s: s.rolling(10, min_periods=2).mean())
    pf["role_starter_rate_10"] = g["starter"].transform(
        lambda s: s.rolling(10, min_periods=1).mean())
    prev_st = pf.groupby("pid", sort=False)["starter"].shift(1)
    flip = pd.Series(np.nan, index=pf.index, dtype=float)
    okp = prev_st.notna()
    flip.loc[okp] = (pf.loc[okp, "starter"].astype(float) != prev_st.loc[okp].astype(float)).astype(float)
    pf["role_starter_flip_last"] = flip
    pf["_flip_ind"] = flip.fillna(0.0)
    pf["role_starter_flips_10"] = pf.groupby("pid", sort=False)["_flip_ind"].transform(
        lambda s: s.rolling(9, min_periods=2).sum())
    valid_usage = pf["fga"].notna() & pf["tov"].notna() & (pf["min"] > 0)
    pf["_upm"] = np.where(valid_usage,
                          (pf["fga"].fillna(0) + pf["tov"].fillna(0)) / pf["min"].clip(lower=1),
                          np.nan)
    pf["role_usage_mean_10"] = pf.groupby("pid", sort=False)["_upm"].transform(
        lambda s: s.rolling(10, min_periods=2).mean())
    pf["role_usage_sd_10"] = pf.groupby("pid", sort=False)["_upm"].transform(
        lambda s: s.rolling(10, min_periods=3).std(ddof=0))
    pf["role_usage_mean_5"] = pf.groupby("pid", sort=False)["_upm"].transform(
        lambda s: s.rolling(5, min_periods=1).mean())
    pf["role_usage_mean_15"] = pf.groupby("pid", sort=False)["_upm"].transform(
        lambda s: s.rolling(15, min_periods=2).mean())

    def _streak(s):
        x = s.astype(int).to_numpy()
        out = np.zeros(len(x), dtype=float)
        cur = 0
        for i, v in enumerate(x):
            cur = cur + 1 if v == 1 else 0
            out[i] = cur
        return pd.Series(out, index=s.index)

    df["role_dnp_rate_10"] = df.groupby("pid", sort=False)["dnp"].transform(
        lambda s: s.astype(float).rolling(10, min_periods=1).mean())
    df["role_dnp_streak"] = df.groupby("pid", sort=False)["dnp"].transform(_streak)
    df["role_play_streak"] = df.groupby("pid", sort=False)["dnp"].transform(
        lambda s: _streak(~s.astype(bool)))

    feat_cols = [c for c in pf.columns if c.startswith("role_") or c in ("role_usage_mean_15",)]
    feat_cols = sorted(set(feat_cols))
    state = df[["pid", "date_et"]].copy()
    state = state.merge(pf[["pid", "date_et"] + feat_cols], on=["pid", "date_et"], how="left")
    state = state.merge(df[["pid", "date_et", "role_dnp_rate_10", "role_dnp_streak",
                            "role_play_streak"]], on=["pid", "date_et"], how="left")
    # compatibility aliases needed by FBQ-960 F3 builder (never used as model features)
    state["rot_inherit_usage_20"] = state["role_min_cv_10"]
    state["rot_q1_min_20"] = state["role_min_mean_10"]
    state["date_ord"] = pd.to_datetime(state["date_et"]).map(
        lambda x: x.toordinal() if pd.notna(x) else -1).astype(np.int64)

    cov = {c: float(pd.to_numeric(state[c], errors="coerce").notna().mean())
           for c in ROLE_CORE if c in state.columns}
    audit = {
        "box_compact_rows": int(n_bc),
        "box_batch10_extension_rows": int(len(ext)),
        "unified_box_rows": int(len(df)),
        "box_games": int(df["gid"].nunique()),
        "box_dates": int(df["date_et"].nunique()),
        "box_date_range": [str(df["date_et"].min()), str(df["date_et"].max())],
        "box_season_counts": {str(k): int(v) for k, v in df["season"].value_counts().items()},
        "role_feature_coverage": cov,
        "role_feature_coverage_mean": float(np.mean(list(cov.values()))) if cov else 0.0,
        "role_core": ROLE_CORE,
        "invented_candidates": INVENTED,
    }
    # bx frame for FBQ-960 build_f3 (prior 2025-26 box stats, pos map)
    bx = df[["gid", "pid", "date_et", "season", "team_n", "opp_n", "posg", "starter",
             "dnp", "min", "pts", "reb", "ast", "tpm"]].copy()
    return df, state, bx, audit, feat_cols


# ===========================================================================
# 2. Historical real-vig consensus main panel + role features
# ===========================================================================
HIST_COLS = M.HIST_COLS


def build_hist(state):
    log("loading historical real-vig consensus_main panel (2023-24..2025-26) ...")
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='700MB'")
    have = [c[0] for c in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet('{BASE_PATH}')").fetchall()]
    cols = [c for c in HIST_COLS if c in have]
    b = con.execute(
        f"SELECT {', '.join(cols)} FROM read_parquet('{BASE_PATH}') "
        f"WHERE stat IN ('pts','reb','ast','tpm')").df()
    con.close()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["season"] = b["season"].astype(str)
    b["stat"] = b["stat"].astype(str).str.lower()
    b = b[~b["date_et"].map(M.ex_date)].copy()
    for c in ["line", "nv_over", "po", "pu", "over", "actual", "min_mean", "min_sd",
              "mean_stat", "sd_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf",
              "rest_days", "b2b", "home", "n_prior", "prior_over_main", "nbooks_all",
              "pace_game", "spread_proxy_home", "blowout_proxy"]:
        if c in b.columns:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    b["abs_spread"] = b.get("blowout_proxy", pd.Series(np.nan, index=b.index)).abs()
    if "spread_proxy_home" in b.columns:
        b["abs_spread"] = b["abs_spread"].fillna(b["spread_proxy_home"].abs())
    b["abs_spread"] = b["abs_spread"].fillna(8.0)
    b["home_flag"] = b["home"].fillna(0).astype(float)
    b["posg_pf"] = b["posg_pf"].astype(str).str.upper().str[:1]
    b["arch_pf"] = b["arch_pf"].astype(str).str.lower()
    b["is_guard"] = (b["posg_pf"] == "G").astype(float)
    b["is_wing"] = (b["posg_pf"] == "F").astype(float)
    b["is_center"] = (b["posg_pf"] == "C").astype(float)
    b["min_proj"] = b["min_mean"]
    b["starter_rate"] = b["starter_pf"]
    b["y_over"] = pd.to_numeric(b["over"], errors="coerce")
    b["p_mkt_over"] = pd.to_numeric(b["nv_over"], errors="coerce").clip(1e-6, 1 - 1e-6)
    b["team_n"] = b["team"].map(M.norm_team)
    fair_eq = ((b["nv_over"] - b["po"]).abs().le(1e-9) |
               (b["nv_over"] - b["pu"]).abs().le(1e-9))
    fair_eq_rate = float(fair_eq.mean()) if len(b) else 0.0
    n_banned = int(fair_eq.sum())
    b = b[~fair_eq].copy()
    b["po"] = pd.to_numeric(b["po"], errors="coerce")
    b["pu"] = pd.to_numeric(b["pu"], errors="coerce")
    b["nv_over"] = pd.to_numeric(b["nv_over"], errors="coerce")
    b = M.attach_prior_features(b, state, "date_et")

    # box/market invented candidates (all use verified local columns)
    b["cand_min_range_10"] = b["role_min_range_10"]
    b["cand_usage_trend_5_15"] = b["role_usage_mean_5"] - b.get("role_usage_mean_15", np.nan)
    b["cand_dnp_risk_10"] = b["role_dnp_rate_10"] * (1.0 + b["role_dnp_streak"].fillna(0.0))
    b["cand_rest_x_vol"] = pd.to_numeric(b["rest_days"], errors="coerce") * b["role_min_cv_10"]
    b["cand_pace_x_mincv"] = pd.to_numeric(b["pace_game"], errors="coerce") * b["role_min_cv_10"]
    b["cand_mincv_x_zmean"] = b["role_min_cv_10"] * pd.to_numeric(b["z_mean"], errors="coerce")
    b["cand_starter_dnp_risk"] = b["role_starter_rate_10"] * b["role_dnp_rate_10"]
    b["cand_minvol_x_absspread"] = b["role_min_sd_10"] * pd.to_numeric(b["abs_spread"], errors="coerce")
    for c in CAND_PBP:
        b[c] = np.nan  # PBP mart has 6 ET dates (Dec-2026 only)

    thresholds = {}
    for stat in STATS:
        tr = b[(b["season"] == "2023-24") & (b["stat"] == stat)]
        v = pd.to_numeric(tr["role_min_cv_10"], errors="coerce").dropna()
        thresholds[stat] = {
            "vol_hi": float(v.quantile(0.67)) if len(v) else 0.0,
            "vol_lo": float(v.quantile(0.33)) if len(v) else 0.0,
            "n": int(len(v)),
        }
    cov_core = {c: float(pd.to_numeric(b[c], errors="coerce").notna().mean()) for c in ROLE_CORE}
    cov_cand = {c: float(pd.to_numeric(b[c], errors="coerce").notna().mean()) for c in INVENTED}
    audit = {
        "rows_raw": int(len(b)),
        "seasons": {str(k): int(v) for k, v in b["season"].value_counts().items()},
        "games": int(b["gid"].nunique()),
        "dates": int(b["date_et"].nunique()),
        "date_range": [str(b["date_et"].min()), str(b["date_et"].max())],
        "fair_eq_ask_rate": fair_eq_rate,
        "fair_eq_ask_rows_dropped": n_banned,
        "po_pu_vig_mean": float((b["po"] + b["pu"] - 1.0).mean()),
        "translated_main_fair_used": 0,
        "role_feature_coverage": cov_core,
        "role_feature_coverage_mean": float(np.mean(list(cov_core.values()))),
        "invented_coverage": cov_cand,
        "stat_counts": {str(k): int(v) for k, v in b["stat"].value_counts().items()},
        "thresholds_2023_24": thresholds,
        "season_2026_27_hist_rows": int((b["season"] == "2026-27").sum()),
    }
    log(f"  hist rows={len(b):,} games={audit['games']:,} dates={audit['dates']:,} "
        f"fair==ask={fair_eq_rate:.6f} dropped={n_banned} "
        f"role_cov={audit['role_feature_coverage_mean']:.3f} "
        f"thr={ {k: (round(v['vol_lo'], 4), round(v['vol_hi'], 4)) for k, v in thresholds.items()} }")
    return b, audit, thresholds


# ===========================================================================
# 3. Cells
# ===========================================================================
CELL_DEFS = []
for _st in STATS:
    _lab = STAT_LABEL[_st]
    CELL_DEFS += [
        {"cell": f"{_lab}_OVER_ALL", "stat": _st, "side": "over", "mask": "all"},
        {"cell": f"{_lab}_UNDER_ALL", "stat": _st, "side": "under", "mask": "all"},
        {"cell": f"{_lab}_OVER_VOL_HI", "stat": _st, "side": "over", "mask": "vol_hi"},
        {"cell": f"{_lab}_UNDER_VOL_HI", "stat": _st, "side": "under", "mask": "vol_hi"},
        {"cell": f"{_lab}_OVER_VOL_LO", "stat": _st, "side": "over", "mask": "vol_lo"},
        {"cell": f"{_lab}_UNDER_VOL_LO", "stat": _st, "side": "under", "mask": "vol_lo"},
    ]
CELLS = [c["cell"] for c in CELL_DEFS]
CELL_MAP = {c["cell"]: c for c in CELL_DEFS}
PRIMARY_CELL = "PTS_OVER_ALL"


def apply_role_cell(df, cell, thresholds, f3=False):
    cdef = CELL_MAP[cell]
    base = df[df["stat"] == cdef["stat"]].copy()
    m = cdef["mask"]
    if m == "vol_hi":
        base = base[pd.to_numeric(base["role_min_cv_10"], errors="coerce") >=
                    thresholds[cdef["stat"]]["vol_hi"]]
    elif m == "vol_lo":
        base = base[pd.to_numeric(base["role_min_cv_10"], errors="coerce") <=
                    thresholds[cdef["stat"]]["vol_lo"]]
    side_over = cdef["side"] == "over"
    if not f3:
        if side_over:
            out = base[base["po"].between(ASK_LO, ASK_HI) &
                       base["p_mkt_over"].between(1e-4, 1 - 1e-4)].copy()
            out["y"] = out["y_over"].astype(float)
            out["p_market"] = out["p_mkt_over"].astype(float)
            out["ask"] = out["po"].astype(float)
        else:
            out = base[base["pu"].between(ASK_LO, ASK_HI) &
                       base["p_mkt_over"].between(1e-4, 1 - 1e-4)].copy()
            out["y"] = 1.0 - out["y_over"].astype(float)
            out["p_market"] = (1.0 - out["p_mkt_over"]).astype(float)
            out["ask"] = out["pu"].astype(float)
    else:
        if side_over:
            out = base[base["yes_ask"].between(ASK_LO, ASK_HI)].copy()
            out["y"] = out["y_yes"].astype(float)
            out["p_market"] = out["mid_yes"].astype(float)
            out["ask"] = out["yes_ask"].astype(float)
            if "b1_close_over" in out.columns:
                out["p_B1_close"] = pd.to_numeric(out["b1_close_over"], errors="coerce")
        else:
            out = base[base["no_ask"].between(ASK_LO, ASK_HI)].copy()
            out["y"] = 1.0 - out["y_yes"].astype(float)
            out["p_market"] = out["mid_no"].astype(float)
            out["ask"] = out["no_ask"].astype(float)
            if "b1_close_over" in out.columns:
                out["p_B1_close"] = 1.0 - pd.to_numeric(out["b1_close_over"], errors="coerce")
    out["side"] = cdef["side"]
    out["p_B1"] = np.clip(out["p_market"].astype(float), 1e-4, 1 - 1e-4)
    out["cost"] = out["ask"].astype(float) + taker_fee(out["ask"].to_numpy(float))
    out["profit"] = out["y"].astype(float) - out["cost"]
    out["date_et"] = out["date_et"].astype(str)
    out["gid"] = out["gid"].astype(str)
    return out


# ===========================================================================
# 4. Monotone GBDT residual over market logit
# ===========================================================================
def fit_predict_gbdt(tr, te, feats, sign=1.0):
    fs = [f for f in feats if f in tr.columns and f in te.columns]
    if len(tr) < MIN_FIT_N or not len(te) or not fs:
        return np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4) if len(te) else np.array([])
    Xtr = tr[fs].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).to_numpy(float)
    Xte = np.column_stack([
        pd.to_numeric(te[f], errors="coerce").replace([np.inf, -np.inf], np.nan).to_numpy(float)
        for f in fs])
    z0tr = logit(np.clip(tr["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4))
    z0te = logit(np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4))
    ytr = tr["y"].to_numpy(float)
    mono = [int(sign * MONO.get(f, 0)) for f in fs]
    params = {
        "objective": "binary", "metric": "binary_logloss", "learning_rate": 0.03,
        "num_leaves": 15, "min_data_in_leaf": 50, "feature_fraction": 0.8,
        "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 1.0,
        "verbosity": -1, "seed": ET_SEED, "num_threads": 2, "deterministic": True,
        "monotone_constraints": mono,
    }
    ds = lgb.Dataset(Xtr, label=ytr, init_score=z0tr, free_raw_data=False)
    mdl = lgb.train(params, ds, num_boost_round=150)
    raw = mdl.predict(Xte, raw_score=True)
    return np.clip(expit(z0te + raw), 1e-4, 1 - 1e-4)


def fit_predict_folds(df, feats, fold_specs, sign=1.0):
    p = np.full(len(df), np.nan)
    fold_lab = np.array([""] * len(df), dtype=object)
    log_rows = []
    for fspec in fold_specs:
        tr = df[(df["date_et"] >= fspec["train_start"]) & (df["date_et"] <= fspec["train_end"])]
        te_mask = (df["date_et"] >= fspec["test_start"]) & (df["date_et"] <= fspec["test_end"])
        te_idx = df.index[te_mask]
        if len(te_idx) == 0:
            continue
        if len(tr) < MIN_FIT_N:
            pred = np.clip(df.loc[te_idx, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)
            status = "fallback"
        else:
            pred = fit_predict_gbdt(tr, df.loc[te_idx], feats, sign)
            status = "fit"
        pos = df.index.get_indexer(te_idx)
        p[pos] = pred
        fold_lab[pos] = fspec["fold"]
        log_rows.append((fspec["fold"], len(tr), len(te_idx), status))
    return p, fold_lab, log_rows


# ===========================================================================
# 5. F3 build (FBQ-960 builder with role-state attached) + PBP candidates
# ===========================================================================
def build_f3_with_pbp(hist, bx, state, thresholds):
    log("building F3 Dec-2026 real Kalshi props panel (4 series) ...")
    f3, cov = M.build_f3(hist, bx, state, thresholds)
    # add box/market candidates
    f3["cand_min_range_10"] = f3["role_min_range_10"]
    f3["cand_usage_trend_5_15"] = f3["role_usage_mean_5"] - f3.get("role_usage_mean_15", np.nan)
    f3["cand_dnp_risk_10"] = f3["role_dnp_rate_10"] * (1.0 + f3["role_dnp_streak"].fillna(0.0))
    f3["cand_rest_x_vol"] = pd.to_numeric(f3["rest_days"], errors="coerce") * f3["role_min_cv_10"]
    f3["cand_pace_x_mincv"] = pd.to_numeric(f3["pace_game"], errors="coerce") * f3["role_min_cv_10"]
    f3["cand_mincv_x_zmean"] = f3["role_min_cv_10"] * pd.to_numeric(f3["z_mean"], errors="coerce")
    f3["cand_starter_dnp_risk"] = f3["role_starter_rate_10"] * f3["role_dnp_rate_10"]
    f3["cand_minvol_x_absspread"] = f3["role_min_sd_10"] * pd.to_numeric(f3["abs_spread"], errors="coerce")

    # PBP mart candidates (6 ET dates: 2026-12-20..26)
    pb = pq.read_table(PBP_BOX).to_pandas()
    pb["pid"] = pb["player_id"].astype(str)
    pb["date_et"] = pb["slate_date_et"].astype(str)
    pb["minutes_box"] = pd.to_numeric(pb["minutes_box"], errors="coerce")
    pb["q1_minutes"] = pd.to_numeric(pb["q1_minutes"], errors="coerce")
    pb["q4_minutes"] = pd.to_numeric(pb["q4_minutes"], errors="coerce")
    st = pq.read_table(PBP_STINTS, columns=["game_id", "player_id", "slate_date_et"]).to_pandas()
    st["pid"] = st["player_id"].astype(str)
    st["date_et"] = st["slate_date_et"].astype(str)
    stc = st.groupby(["pid", "date_et"]).size().rename("n_stints").reset_index()
    pb = pb.merge(stc, on=["pid", "date_et"], how="left")
    mb = pb["minutes_box"].where(pb["minutes_box"] > 0)
    pb["cand_pbp_q1_share"] = pb["q1_minutes"] / mb
    pb["cand_pbp_q4_share"] = pb["q4_minutes"] / mb
    pb["cand_pbp_stint_churn"] = pd.to_numeric(pb["n_stints"], errors="coerce") / mb
    pbp_feat = pb[["pid", "date_et"] + CAND_PBP].drop_duplicates(["pid", "date_et"])
    f3 = f3.merge(pbp_feat, on=["pid", "date_et"], how="left")
    cov["role_feature_coverage"] = float(pd.to_numeric(f3["role_min_cv_10"], errors="coerce").notna().mean())
    cov["role_feature_coverage_by_date"] = {}
    for dt, gg in f3.groupby("date_et"):
        cov["role_feature_coverage_by_date"][str(dt)] = float(
            pd.to_numeric(gg["role_min_cv_10"], errors="coerce").notna().mean())
    cov["pbp_candidate_coverage"] = {c: float(pd.to_numeric(f3[c], errors="coerce").notna().mean())
                                     for c in CAND_PBP}
    cov["invented_box_coverage"] = {c: float(pd.to_numeric(f3[c], errors="coerce").notna().mean())
                                    for c in CAND_BOX}
    cov["pbp_mart_dates"] = sorted(s if not isinstance(s, list) else ",".join(s)
                                   for s in [sorted(st["date_et"].unique().tolist())])
    cov["f3_dates"] = sorted(f3["date_et"].astype(str).unique().tolist())
    cov["translated_main_fair_used"] = 0
    cov["role_core"] = ROLE_CORE
    cov["thresholds_used"] = thresholds
    log(f"  F3 panel rows={len(f3):,} dates={f3['date_et'].nunique()} games={f3['gid'].nunique()} "
        f"stat={f3['stat'].value_counts().to_dict()} role_cov={cov['role_feature_coverage']:.3f} "
        f"pbp_cov={ {k: round(v, 4) for k, v in cov['pbp_candidate_coverage'].items()} }")
    return f3, cov


# ===========================================================================
# 6. Walk-forward evaluation
# ===========================================================================
def run_hist_folds(hist, thresholds):
    log("running historical F1/F2 walk-forward (monotone GBDT BASE vs ROLE) ...")
    out = {}
    oos_store = {}
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        chrono = bool(pd.to_datetime(tr["date_et"]).max() < pd.to_datetime(te["date_et"]).min())
        fout = {
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_seasons": fold["train"], "test_season": fold["test"],
            "gid_overlap": int(overlap), "chronology": chrono,
            "train_dates": [str(tr["date_et"].min()), str(tr["date_et"].max())],
            "test_dates": [str(te["date_et"].min()), str(te["date_et"].max())],
            "cells": {},
        }
        for cell in CELLS:
            cdef = CELL_MAP[cell]
            sign = 1.0 if cdef["side"] == "over" else -1.0
            trc = apply_role_cell(tr, cell, thresholds, f3=False)
            tec = apply_role_cell(te, cell, thresholds, f3=False)
            if len(trc) < MIN_FIT_N or len(tec) < MIN_CELL_N:
                fout["cells"][cell] = {"insufficient": True, "n_train": int(len(trc)),
                                       "n_test": int(len(tec))}
                continue
            c_out = {
                "n_train": int(len(trc)), "n_test": int(len(tec)),
                "n_games": int(tec["gid"].nunique()), "n_dates": int(tec["date_et"].nunique()),
                "hit_rate": float(tec["y"].mean()), "mean_ask": float(tec["ask"].mean()),
                "models": {}, "roi": {},
            }
            preds = {}
            for mname in ("BASE", "ROLE"):
                p = fit_predict_gbdt(trc, tec, MODEL_FEATS[mname], sign)
                preds[mname] = p
                bm, _ = M.eval_score(
                    "hist_score", fold["name"], cell, mname,
                    tec["y"].to_numpy(float), p,
                    np.clip(tec["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4),
                    tec["gid"].astype(str).to_numpy(), tec["date_et"].astype(str).to_numpy(),
                    extra={"vs": "B1_market_close", "n_dates": int(tec["date_et"].nunique())})
                c_out["models"][mname] = {
                    "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"], "p_cons_brier": bm["p_cons"]["d_brier"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                }
            bm_rb, _ = M.eval_score(
                "hist_score_role_vs_base", fold["name"], cell, "ROLE_vs_BASE",
                tec["y"].to_numpy(float), preds["ROLE"], preds["BASE"],
                tec["gid"].astype(str).to_numpy(), tec["date_et"].astype(str).to_numpy(),
                extra={"vs": "BASE", "n_dates": int(tec["date_et"].nunique())})
            c_out["role_vs_base"] = {"d_brier": bm_rb["d_brier"], "d_ll": bm_rb["d_ll"],
                                     "p_cons_ll": bm_rb["p_cons"]["d_ll"]}
            if cdef["side"] == "over" and cdef["mask"] == "all":
                for cand in CAND_BOX:
                    pc = fit_predict_gbdt(trc, tec, MODEL_FEATS[cand], sign)
                    M.eval_score(
                        "hist_candidate", fold["name"], cell, cand,
                        tec["y"].to_numpy(float), pc,
                        np.clip(tec["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4),
                        tec["gid"].astype(str).to_numpy(), tec["date_et"].astype(str).to_numpy(),
                        extra={"vs": "B1_market_close", "n_dates": int(tec["date_et"].nunique())})
            for mname in ("BASE", "ROLE"):
                tcopy = tec.copy()
                tcopy["p_model"] = preds[mname]
                tcopy["fold"] = fold["name"]
                fee = taker_fee(tcopy["ask"].to_numpy(float))
                edge = preds[mname] > (tcopy["ask"].to_numpy(float) + fee)
                edge2 = preds[mname] > (tcopy["ask"].to_numpy(float) + fee + 0.02)
                for arm, mask in [("ALL", np.ones(len(tcopy), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                    s2 = tcopy[mask].copy()
                    res = M.eval_roi(fold["name"], cell, mname, arm, s2, "hist_roi",
                                     extra={"vs": "real_vig_consensus_main"})
                    if res is None:
                        continue
                    rec, roi = res
                    pl = M.price_matched_placebo(tcopy, mask) if arm != "ALL" else {
                        "n": int(len(tcopy)), "roi": roi["roi"]}
                    rec["placebo_roi"] = pl.get("roi")
                    c_out["roi"].setdefault(mname, {})[arm] = {
                        "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                        "ci_date": rec["ci_date"], "placebo_roi": rec.get("placebo_roi")}
                key = (cell, mname)
                oos_store.setdefault(key, []).append(
                    tcopy[["gid", "date_et", "y", "p_market", "ask", "cost", "profit",
                           "p_model", "fold"]].copy())
            fout["cells"][cell] = c_out
            log(f"  {fold['name']} {cell}: train={len(trc):,} test={len(tec):,} "
                f"ROLE dBrier={c_out['models']['ROLE']['d_brier']:+.5f} "
                f"dLL={c_out['models']['ROLE']['d_ll']:+.5f}")
        out[fold["name"]] = fout
    return out, oos_store


def _pbp_folds(dates):
    dates = sorted(dates)
    n = len(dates)
    if n < 4:
        return []
    if n >= 6:
        return [
            {"fold": "PBP_f1", "train_start": dates[0], "train_end": dates[1],
             "test_start": dates[2], "test_end": dates[3]},
            {"fold": "PBP_f2", "train_start": dates[0], "train_end": dates[3],
             "test_start": dates[4], "test_end": dates[-1]},
        ]
    k = max(1, n // 3)
    return [
        {"fold": "PBP_f1", "train_start": dates[0], "train_end": dates[k - 1],
         "test_start": dates[k], "test_end": dates[min(n - 1, 2 * k - 1)]},
        {"fold": "PBP_f2", "train_start": dates[0], "train_end": dates[min(n - 1, 2 * k - 1)],
         "test_start": dates[min(n - 1, 2 * k)], "test_end": dates[-1]},
    ]


def run_f3(f3, thresholds):
    log("running F3 Dec-2026 Design B rolling-origin folds ...")
    out = {"cells": {}, "folds_used": F3_DESIGN_B, "test_et_dates": set()}
    oos_store = {}
    primary_preds = None
    pbp_fold_specs = _pbp_folds(sorted(f3.loc[pd.to_numeric(f3["cand_pbp_q1_share"], errors="coerce").notna(),
                                          "date_et"].astype(str).unique().tolist()))
    out["pbp_folds_used"] = pbp_fold_specs
    for cell in CELLS:
        cdef = CELL_MAP[cell]
        sign = 1.0 if cdef["side"] == "over" else -1.0
        sub = apply_role_cell(f3, cell, thresholds, f3=True)
        sub = sub[(sub["date_et"] >= M.F3_TRAIN_START) & (sub["date_et"] <= M.F3_TEST_END)].copy()
        if len(sub) < MIN_CELL_N:
            out["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
            continue
        c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                 "n_dates": int(sub["date_et"].nunique()), "models": {}, "roi": {},
                 "walk_forward": []}
        for mname in ("BASE", "ROLE"):
            p, flab, lrows = fit_predict_folds(sub, MODEL_FEATS[mname], F3_DESIGN_B, sign)
            sub[f"p_{mname}"] = p
            if mname == "ROLE":
                c_out["walk_forward"] = lrows
            test_mask = np.array([x != "" for x in flab])
            c_out.setdefault("n_test", int(test_mask.sum()))
            c_out.setdefault("n_test_games", int(sub.loc[test_mask, "gid"].nunique()))
            c_out.setdefault("n_test_dates", int(sub.loc[test_mask, "date_et"].nunique()))
            if mname == "ROLE":
                out["test_et_dates"].update(sub.loc[test_mask, "date_et"].astype(str).unique().tolist())
            if test_mask.sum() >= MIN_CELL_N:
                te = sub[test_mask]
                pv = p[test_mask]
                bm, _ = M.eval_score(
                    "f3_score_mid", "F3", cell, mname,
                    te["y"].to_numpy(float), pv,
                    te["p_market"].to_numpy(float),
                    te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                    extra={"vs": "Kalshi_mid", "n_dates": int(te["date_et"].nunique())})
                c_out["models"][mname] = {
                    "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"], "p_cons_brier": bm["p_cons"]["d_brier"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                    "n_test": int(len(te)), "n_test_dates": int(te["date_et"].nunique()),
                }
                mclose = test_mask & pd.to_numeric(sub["p_B1_close"], errors="coerce").notna().to_numpy()
                if mclose.sum() >= MIN_CELL_N:
                    tec = sub[mclose]
                    bm2, _ = M.eval_score(
                        "f3_score_close", "F3", cell, mname,
                        tec["y"].to_numpy(float), p[mclose],
                        pd.to_numeric(tec["p_B1_close"], errors="coerce").to_numpy(float),
                        tec["gid"].astype(str).to_numpy(), tec["date_et"].astype(str).to_numpy(),
                        extra={"vs": "B1_market_close", "n_dates": int(tec["date_et"].nunique())})
                    c_out["models"][mname]["b1_close"] = {
                        "n": int(bm2["n"]), "d_brier": bm2["d_brier"], "d_ll": bm2["d_ll"],
                        "ci_gid_ll": bm2["ci_gid"]["d_ll"], "ci_date_ll": bm2["ci_date"]["d_ll"],
                        "p_cons_ll": bm2["p_cons"]["d_ll"], "p_cons_brier": bm2["p_cons"]["d_brier"]}
                tcopy = te.copy()
                tcopy["p_model"] = pv
                tcopy["fold"] = te["date_et"].map(
                    lambda d: next((f["fold"] for f in F3_DESIGN_B
                                    if f["test_start"] <= str(d) <= f["test_end"]), ""))
                fee = taker_fee(tcopy["ask"].to_numpy(float))
                edge = pv > (tcopy["ask"].to_numpy(float) + fee)
                edge2 = pv > (tcopy["ask"].to_numpy(float) + fee + 0.02)
                for arm, mask in [("ALL", np.ones(len(tcopy), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                    s2 = tcopy[mask].copy()
                    res = M.eval_roi("F3", cell, mname, arm, s2, "f3_roi",
                                     extra={"vs": "real_Kalshi_ask"})
                    if res is None:
                        continue
                    rec, roi = res
                    pl = M.price_matched_placebo(tcopy, mask) if arm != "ALL" else {
                        "n": int(len(tcopy)), "roi": roi["roi"]}
                    rec["placebo_roi"] = pl.get("roi")
                    c_out["roi"].setdefault(mname, {})[arm] = {
                        "n": rec["n"], "n_dates": rec["n_dates"], "roi": rec["roi"],
                        "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                        "placebo_roi": rec.get("placebo_roi")}
                oos_store.setdefault((cell, mname), []).append(
                    tcopy[["gid", "date_et", "y", "p_market", "ask", "cost", "profit",
                           "p_model", "fold"]].copy())
                if cell == PRIMARY_CELL and mname == "ROLE":
                    primary_preds = tcopy.copy()
        if "BASE" in c_out["models"] and "ROLE" in c_out["models"]:
            # paired ROLE vs BASE on F3
            p_b = sub["p_BASE"]; p_r = sub["p_ROLE"]
            fl = np.array([f["fold"] for f in F3_DESIGN_B])
            # build fold label consistently
            fold_lab = np.array([""] * len(sub), dtype=object)
            for fspec in F3_DESIGN_B:
                mm = (sub["date_et"] >= fspec["test_start"]) & (sub["date_et"] <= fspec["test_end"])
                fold_lab[mm.to_numpy()] = fspec["fold"]
            tm = fold_lab != ""
            if tm.sum() >= MIN_CELL_N:
                te = sub[tm]
                bm_rb, _ = M.eval_score(
                    "f3_score_role_vs_base", "F3", cell, "ROLE_vs_BASE",
                    te["y"].to_numpy(float), p_r[tm], p_b[tm],
                    te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                    extra={"vs": "BASE", "n_dates": int(te["date_et"].nunique())})
                c_out["role_vs_base"] = {"d_brier": bm_rb["d_brier"], "d_ll": bm_rb["d_ll"],
                                         "p_cons_ll": bm_rb["p_cons"]["d_ll"]}
        if cdef["side"] == "over" and cdef["mask"] == "all":
            for cand in CAND_BOX:
                pc, flab, _ = fit_predict_folds(sub, MODEL_FEATS[cand], F3_DESIGN_B, sign)
                tm = np.array([x != "" for x in flab])
                if tm.sum() >= MIN_CELL_N:
                    te = sub[tm]
                    M.eval_score("f3_candidate", "F3", cell, cand, te["y"].to_numpy(float),
                                 pc[tm], te["p_market"].to_numpy(float),
                                 te["gid"].astype(str).to_numpy(),
                                 te["date_et"].astype(str).to_numpy(),
                                 extra={"vs": "Kalshi_mid", "n_dates": int(te["date_et"].nunique())})
            for cand in CAND_PBP:
                if not pbp_fold_specs:
                    continue
                pbp_rows = sub[pd.to_numeric(sub[cand], errors="coerce").notna()].copy()
                if len(pbp_rows) < MIN_FIT_N * 2:
                    continue
                pc, flab, _ = fit_predict_folds(pbp_rows, MODEL_FEATS[cand], pbp_fold_specs, sign)
                tm = np.array([x != "" for x in flab])
                if tm.sum() >= MIN_CELL_N:
                    te = pbp_rows[tm]
                    M.eval_score("f3_candidate_pbp", "F3_PBP", cell, cand,
                                 te["y"].to_numpy(float), pc[tm],
                                 te["p_market"].to_numpy(float),
                                 te["gid"].astype(str).to_numpy(),
                                 te["date_et"].astype(str).to_numpy(),
                                 extra={"vs": "Kalshi_mid", "n_dates": int(te["date_et"].nunique())})
        out["cells"][cell] = c_out
        log(f"  F3 {cell}: n={c_out['n']:,} n_test={c_out.get('n_test', 0):,} "
            f"dLL_ROLE={c_out['models'].get('ROLE', {}).get('d_ll', float('nan')):+.5f}")
    out["test_et_dates"] = sorted(out["test_et_dates"])
    return out, oos_store, primary_preds


def run_pooled_roi(oos_hist, oos_f3):
    log("running pooled OOS ROI tests (F1+F2+F3 real prices) ...")
    pooled = {}
    all_store = {}
    for src in (oos_hist, oos_f3):
        for key, lst in src.items():
            all_store.setdefault(key, []).extend(lst)
    for cell in CELLS:
        for mname in ("BASE", "ROLE"):
            lst = all_store.get((cell, mname), [])
            if not lst:
                continue
            d = pd.concat(lst, ignore_index=True)
            if len(d) < MIN_ROI_N:
                continue
            fee = taker_fee(d["ask"].to_numpy(float))
            edge = d["p_model"].to_numpy(float) > (d["ask"].to_numpy(float) + fee)
            edge2 = d["p_model"].to_numpy(float) > (d["ask"].to_numpy(float) + fee + 0.02)
            for arm, mask in [("ALL", np.ones(len(d), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                s2 = d[mask].copy()
                res = M.eval_roi("POOLED", cell, mname, arm, s2, "pooled_roi",
                                 extra={"vs": "real_prices_F1F2F3"})
                if res is None:
                    continue
                rec, roi = res
                pl = M.price_matched_placebo(d, mask) if arm != "ALL" else {
                    "n": int(len(tcopy := d)), "roi": roi["roi"]}
                rec["placebo_roi"] = pl.get("roi")
                pooled.setdefault(f"{cell}|{mname}|{arm}", {
                    "n": rec["n"], "n_dates": rec["n_dates"], "roi": rec["roi"],
                    "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                    "placebo_roi": rec.get("placebo_roi")})
    return pooled


def run_empirical(hist, thresholds):
    log("running empirical role volatility coupling ...")
    emp = {}
    for stat in STATS:
        sub = hist[(hist["stat"] == stat) & hist["role_min_cv_10"].notna()].copy()
        thr = thresholds[stat]
        v = pd.to_numeric(sub["role_min_cv_10"], errors="coerce")
        sub["flag"] = np.where(v >= thr["vol_hi"], 1.0, np.where(v <= thr["vol_lo"], 0.0, np.nan))
        sub["resid_line"] = pd.to_numeric(sub["actual"], errors="coerce") - pd.to_numeric(sub["line"], errors="coerce")
        sub["resid_mkt"] = pd.to_numeric(sub["y_over"], errors="coerce") - pd.to_numeric(sub["p_mkt_over"], errors="coerce")
        for oname, col in [("resid_line", "resid_line"), ("resid_mkt", "resid_mkt")]:
            ok = sub[sub["flag"].notna()].copy()
            bm = M.boot_diff_means(ok[col].to_numpy(float), ok["flag"].to_numpy(float),
                                   ok["gid"].astype(str).to_numpy(), ok["date_et"].astype(str).to_numpy(),
                                   seed=M.next_seed(), B=M.B_BOOT)
            emp[f"{stat}|hi_vs_lo|{oname}"] = bm
            add_test({"id": f"EMP|{stat}|hi_vs_lo|{oname}", "kind": "empirical",
                      "family": "empirical", "fold": "ALL", "cell": stat,
                      "model": "role_min_cv_10", "metric": oname, "n": bm["n"],
                      "delta": bm["delta"], "ci_gid": bm["ci_gid"], "ci_date": bm["ci_date"],
                      "p_raw": bm["p_cons"]})
    return emp


# ===========================================================================
# 7. Multiplicity, gates, frozen evaluator
# ===========================================================================
def compute_gates(hist_res, f3_res, cov, tests, pooled):
    def _find(fold, cell, model, vs, metric):
        for t in tests:
            if (t.get("kind") == "score" and t.get("fold") == fold and t.get("cell") == cell and
                    t.get("model") == model and t.get("vs") == vs and t.get("metric") == metric):
                return t
        return None

    def model_beats(fold, cell, model, vs, metric) -> bool:
        t = _find(fold, cell, model, vs, metric)
        if t is None:
            return False
        val = t["d_ll"] if metric == "logloss" else t["d_brier"]
        return bool(val is not None and val < 0 and t.get("p_raw") is not None and t["p_raw"] <= 0.05)

    def beats_both(fold, cell, model, vs) -> bool:
        return model_beats(fold, cell, model, vs, "brier") and model_beats(fold, cell, model, vs, "logloss")

    pooled_roi_tests = [t for t in tests if t.get("kind") == "roi" and t.get("fold") == "POOLED"]
    fold_roi = {(t["cell"], t["model"], t["arm"], t["fold"]): t
                for t in tests if t.get("kind") == "roi" and t.get("fold") in ("F1", "F2")}
    roi_passing = []
    edge_candidates = []
    for t in pooled_roi_tests:
        roi_v = t.get("roi")
        ci_g = t.get("ci_gid") or [None, None]
        ci_d = t.get("ci_date") or [None, None]
        pl = t.get("placebo_roi")
        pass_roi = bool(
            roi_v is not None and roi_v > 0 and ci_g[0] is not None and ci_g[0] > 0 and
            ci_d[0] is not None and ci_d[0] > 0 and t.get("n", 0) >= 50 and
            t.get("n_dates", 0) >= 15 and t.get("q_bh") is not None and t["q_bh"] <= 0.05 and
            t.get("q_holm") is not None and t["q_holm"] <= 0.05 and
            (pl is not None and roi_v > pl))
        if pass_roi:
            roi_passing.append(t["id"])
        cell, model, arm = t["cell"], t["model"], t["arm"]
        f1 = fold_roi.get((cell, model, arm, "F1"))
        f2 = fold_roi.get((cell, model, arm, "F2"))
        dir_ok = bool(f1 is not None and f2 is not None and (f1.get("roi") or 0) > 0 and (f2.get("roi") or 0) > 0)
        hist_ok = all(beats_both(f, cell, model, "B1_market_close") for f in ("F1", "F2"))
        f3_mid_ok = beats_both("F3", cell, model, "Kalshi_mid")
        f3_close_ok = beats_both("F3", cell, model, "B1_market_close")
        if pass_roi and dir_ok and hist_ok and f3_mid_ok and f3_close_ok:
            edge_candidates.append({"id": t["id"], "cell": cell, "model": model, "arm": arm,
                                    "roi": roi_v, "n": t["n"], "n_dates": t["n_dates"]})

    f3_test_dates = len(f3_res.get("test_et_dates", []))
    f3_rows_total = 0
    for c, v in f3_res.get("cells", {}).items():
        if "models" in v and "ROLE" in v["models"]:
            f3_rows_total += int(v["models"]["ROLE"].get("n_test", 0))
    full_dec_gate = bool(cov.get("dec_nba_prop_settled_dates", 0) >= 15 and
                         cov.get("dec_nba_prop_settled_sides", 0) >= 23000)
    coverage_gate = bool(full_dec_gate and f3_test_dates >= 15)
    hist_pass = {}
    f3_mid_pass = {}
    f3_close_pass = {}
    for cell in CELLS:
        hist_pass[cell] = (beats_both("F1", cell, "ROLE", "B1_market_close") and
                           beats_both("F2", cell, "ROLE", "B1_market_close"))
        f3_mid_pass[cell] = beats_both("F3", cell, "ROLE", "Kalshi_mid")
        f3_close_pass[cell] = beats_both("F3", cell, "ROLE", "B1_market_close")
    matched_hist = [c for c in CELLS if hist_pass[c]]
    f3_mid_any = any(f3_mid_pass.values())
    f3_close_any = any(f3_close_pass.values())
    EDGE = bool(len(edge_candidates) > 0 and coverage_gate and f3_test_dates >= 15)
    DEPLOYABLE_FIX = bool((not EDGE) and len(matched_hist) > 0 and f3_mid_any)
    if EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    elif cov.get("featured_rows_pre_ask", 0) < MIN_ROI_N or f3_test_dates == 0:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    f3_status = ("OK" if (full_dec_gate and f3_test_dates >= 15)
                 else f"INCONCLUSIVE (full_dec_gate={full_dec_gate}, f3_test_et_dates={f3_test_dates})")
    gates = {
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate, "full_dec_coverage_gate": full_dec_gate,
        "f3_status": f3_status,
        "f3_test_max_et_dates": int(f3_test_dates), "f3_test_ge15": bool(f3_test_dates >= 15),
        "f3_test_rows_sum": int(f3_rows_total),
        "primary_cell": PRIMARY_CELL,
        "roi_passing_all_roi_gates": roi_passing,
        "edge_roi_candidates_passing": edge_candidates,
        "hist_rot_b1_pass_by_cell": hist_pass,
        "matched_hist_cells": matched_hist,
        "f3_rot_beats_kalshi_mid_by_cell": f3_mid_pass,
        "f3_rot_beats_b1_close_by_cell": f3_close_pass,
        "f3_mid_any": bool(f3_mid_any), "f3_close_any": bool(f3_close_any),
        "strongest_counterargument": (
            "The prop line already prices minutes volatility, starter changes and DNP risk; "
            "role-state summaries are noisy game-to-game, and the real-vig close / Kalshi mid "
            "plus exact taker fees and bid-ask spread will exceed any small residual gain."),
        "confidence": ("moderate-high for NO EDGE on the pregame role-state ROI hypothesis; "
                       "moderate for proper-score non-improvement; low for 2026-27 full-season "
                       "extrapolation because only Dec-2026 F3 real-ask data exists"),
    }
    return gates


def run_frozen_eval(primary_preds):
    log("running frozen_evaluator + blind_recompute on primary F3 predictions ...")
    fsum = {"primary_cell": PRIMARY_CELL, "rows_attempted": 0}
    blind = {}
    tmp_csv = WORK / "_fbq976_tmp_preds.csv"
    tmp_claim = WORK / "_fbq976_tmp_claim.json"
    tmp_eval = WORK / "_fbq976_tmp_eval.json"
    try:
        if primary_preds is None or not len(primary_preds):
            fsum["error"] = "no primary F3 predictions"
            return fsum, blind
        prim = primary_preds.copy()
        prim["date"] = prim["date_et"].astype(str)
        prim["outcome"] = prim["y"].astype(int)
        prim["cell"] = PRIMARY_CELL
        cols = ["p_model", "p_market", "ask", "outcome", "date", "et_date", "game_id",
                "gid", "fold", "cell"]
        out = prim[[c for c in cols if c in prim.columns]].copy()
        out.to_csv(tmp_csv, index=False)
        fsum["rows_attempted"] = int(len(out))
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_PRIMARY_PTS_OVER_ALL_ROLE",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(tmp_eval)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if tmp_eval.exists():
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                    "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons", "notes",
                          "promotion_edge"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_csv, tmp_claim, tmp_eval):
            try:
                pth.unlink()
            except Exception:
                pass
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ===========================================================================
# 8. Report + master findings
# ===========================================================================
def _find_score(tests, fold, cell, model, vs, metric):
    for t in tests:
        if (t.get("kind") == "score" and t.get("fold") == fold and t.get("cell") == cell and
                t.get("model") == model and t.get("vs") == vs and t.get("metric") == metric):
            return t
    return None


def write_report(res):
    A = []
    g = res["gates"]
    ms = res["multiplicity"]
    cov = res["coverage"]
    ha = res["hist_audit"]
    ba = res["box_audit"]
    pr = res["primary_summary"]
    A.append("# FBQ-976: Role-state features (minutes volatility, starter flips, DNP streaks) in a monotone GBDT instead of sequence nets")
    A.append("")
    A.append(f"- Study: `{res['study']}` | generated: {res['generated_utc']} | seed: {res['seed']} | B={res['bootstrap_B']} game+ET-date clustered bootstrap")
    A.append(f"- **Verdict: {res['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    A.append(f"- Formal tests: {ms['n_tests']} | BH q<=0.05: {ms['n_bh_le_005']} (beneficial {ms['n_bh_le_005_beneficial']}) | Holm<=0.05: {ms['n_holm_le_005']} (beneficial {ms['n_holm_le_005_beneficial']}) | coverage gate={g['coverage_gate']}")
    A.append(f"- Pre-registered primary test: `{res['preregistration']['primary_test']['cell']}` ({pr['model']} vs {pr['baseline']} on {pr['metric']})")
    A.append(f"- F3 status: {g['f3_status']} | F3 Design B test ET dates={g['f3_test_max_et_dates']} | F3 test rows summed across cells={g['f3_test_rows_sum']}")
    A.append("")
    A.append("## Bottom Line (strongest counterargument first)")
    A.append(f"- **Counterargument:** {g['strongest_counterargument']}")
    A.append(f"- **Verdict:** **{res['verdict']}**; confidence: {g['confidence']}.")
    A.append(f"- **Primary result:** PTS_OVER_ALL ROLE vs B1_market_close — F1 dLogLoss={pr.get('F1_dLL')}, dBrier={pr.get('F1_dBrier')} (p_LL={pr.get('F1_pLL')}); F2 dLogLoss={pr.get('F2_dLL')}, dBrier={pr.get('F2_dBrier')} (p_LL={pr.get('F2_pLL')}); F3 vs Kalshi_mid dLogLoss={pr.get('F3_mid_dLL')}, dBrier={pr.get('F3_mid_dBrier')} (p_LL={pr.get('F3_mid_pLL')}); F3 vs B1 close n={pr.get('F3_close_n')} dLogLoss={pr.get('F3_close_dLL')}, dBrier={pr.get('F3_close_dBrier')}.")
    A.append(f"- **Primary pooled ROI (F1+F2+F3 real prices, fee-adjusted):** ALL roi={pr.get('pooled_ALL_roi')} n={pr.get('pooled_ALL_n')} dates={pr.get('pooled_ALL_dates')} placebo={pr.get('pooled_ALL_placebo')}; EDGE0 roi={pr.get('pooled_EDGE0_roi')} n={pr.get('pooled_EDGE0_n')} dates={pr.get('pooled_EDGE0_dates')} placebo={pr.get('pooled_EDGE0_placebo')}.")
    fm = res.get("frozen_evaluator", {}).get("metrics", {})
    if fm:
        A.append(f"- **Frozen evaluator (F3 primary):** n={fm.get('n')} hit_rate={fm.get('hit_rate')} brier={fm.get('brier')} vs market={fm.get('brier_market')} roi_post_fee={fm.get('roi_post_fee')}; blind_recompute={res.get('blind_recompute', {}).get('result')}.")
    A.append("")
    A.append("## Objective / Hypothesis")
    A.append("- **Parent diagnosis:** FBQ-954 found sequence nets lacked signal beyond recent means; FBQ-960 found coach-rotation PBP microstructure failed pregame. Simple role-state summaries may capture the same information with less variance.")
    A.append("- **Hypothesis:** Adding prior-only role-state features from box scores to a monotone-constrained GBDT residual over market close improves OOS log-loss vs market close on minutes-sensitive props. Both tails of minutes volatility (VOL_HI and VOL_LO) are tested because the direction of dispersion is uncertain.")
    A.append("")
    A.append("## Data, Fixed Split and Coverage")
    A.append(f"- **Box player-games (role-state source):** unified rows={ba['unified_box_rows']:,} compact={ba['box_compact_rows']:,} + batch10 Dec extension={ba['box_batch10_extension_rows']:,}; games={ba['box_games']:,} dates={ba['box_dates']:,} range={ba['box_date_range']}; seasons={ba['box_season_counts']}. Role feature coverage mean={ba['role_feature_coverage_mean']:.3f}.")
    A.append(f"- **Historical panel (fs_nba_base real-vig consensus_main, 4 stats):** rows={ha['rows_raw']:,} games={ha['games']:,} dates={ha['dates']:,} seasons={ha['seasons']} range={ha['date_range']}; fair==ask rate={ha['fair_eq_ask_rate']:.6f} dropped={ha['fair_eq_ask_rows_dropped']}; po+pu vig mean={ha['po_pu_vig_mean']:.4f}; banned translated_main_fair used=0; 2026-27 historical season rows={ha['season_2026_27_hist_rows']} (real-vig consensus ends 2026-04-12 -> full-season 2026-27 unavailable).")
    A.append(f"- **Historical role feature coverage mean={ha['role_feature_coverage_mean']:.3f}; invented candidate coverage:** { {k: round(v,3) for k,v in ha['invented_coverage'].items()} }.")
    A.append(f"- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero game overlap; Nov 28-29 excluded; ET slate dates already derived via America/New_York. 2026-27 test = Dec-2026 F3 canonical FBQ-911 Design B rolling-origin 3 folds (12-03..06 -> 12-07..13; 12-03..13 -> 12-14..19; 12-03..19 -> 12-21..26 box cap).")
    A.append(f"- **F3 panel (quote_time_log + results.jsonl + real Kalshi asks):** quote files={cov.get('quote_files')} rows(all sports)={cov.get('quote_rows_total'):,}; Dec settled all-sport sides={cov.get('dec_all_sport_settled_sides'):,} over {cov.get('dec_all_sport_settled_dates')} ET dates; Dec NBA props settled tickers={cov.get('dec_nba_prop_settled_tickers'):,} dates={cov.get('dec_nba_prop_settled_dates')} sides={cov.get('dec_nba_prop_settled_sides'):,}; main-line pre-box rows={cov.get('main_rows_pre_box')}; featured rows={cov.get('featured_rows_pre_ask')} dates={cov.get('featured_et_dates')} games={cov.get('featured_games')} b1_close_matched={cov.get('b1_close_matched_rows')}; role feature coverage={cov.get('role_feature_coverage'):.4f}; PBP candidate coverage={ {k: round(v,4) for k,v in cov.get('pbp_candidate_coverage',{}).items()} }.")
    A.append(f"- **PBP mart coverage limitation:** feature_mart/pbp NBA files cover only {cov.get('pbp_mart_dates')}; PBP candidates are WF-tested only within those dates (strict chronological rolling folds {res['f3'].get('pbp_folds_used')}); this is INCONCLUSIVE for multi-season PBP generalization.")
    A.append("")
    A.append("## Data Source Verification")
    A.append("- `box_compact.parquet` matches `fs_nba_base.parquet` on 73,943 historical rows: minutes match 100%, pts/reb/ast/tpm actuals match 100%, (gid,pid) match 100%.")
    A.append("- `feature_mart/pbp/nba_player_box.parquet` player_id matches batch10 box pid 100% (1,306/1,306 rows).")
    A.append("- `data/odds_hist.db` not opened; all historical odds read from derived `research/runpod_gpu/batch16_build/data/fs_nba_base.parquet` (real-vig consensus_main). No `translated_main_fair` rows.")
    A.append("- No maker-ROI claim; maker_fill_simulator not applicable because no maker claim is made. No SQLite touched.")
    A.append("")
    A.append(f"## Pre-registered Primary Test (`{res['preregistration']['primary_test']['cell']}`, ROLE vs B1_market_close)")
    A.append(f"- Historical F1: dBrier={pr.get('F1_dBrier')} dLogLoss={pr.get('F1_dLL')} p_cons_LL={pr.get('F1_pLL')} n={pr.get('F1_n')} dates={pr.get('F1_dates')}")
    A.append(f"- Historical F2: dBrier={pr.get('F2_dBrier')} dLogLoss={pr.get('F2_dLL')} p_cons_LL={pr.get('F2_pLL')} n={pr.get('F2_n')} dates={pr.get('F2_dates')}")
    A.append(f"- F3 vs Kalshi_mid: dBrier={pr.get('F3_mid_dBrier')} dLogLoss={pr.get('F3_mid_dLL')} p_cons_LL={pr.get('F3_mid_pLL')} n={pr.get('F3_mid_n')} dates={pr.get('F3_mid_dates')}")
    A.append(f"- F3 vs B1_market_close: n={pr.get('F3_close_n')} dBrier={pr.get('F3_close_dBrier')} dLogLoss={pr.get('F3_close_dLL')}")
    A.append("")
    A.append("### Historical F1/F2 cell summary (ROLE dBrier / dLogLoss vs market close)")
    rows = []
    for fold in ("F1", "F2"):
        for cell in CELLS:
            c = res["hist_folds"][fold]["cells"].get(cell, {})
            if not c or "models" not in c:
                continue
            r = c["models"]["ROLE"]
            rows.append((fold, cell, c["n_train"], c["n_test"], c["n_dates"],
                         f"{r['d_brier']:+.5f}", f"{r['d_ll']:+.5f}",
                         f"{r['ci_gid_ll'][0]:+.5f}/{r['ci_gid_ll'][1]:+.5f}",
                         f"{r['ci_date_ll'][0]:+.5f}/{r['ci_date_ll'][1]:+.5f}",
                         f"{r['p_cons_ll']:.4f}"))
    A.append("| fold | cell | n_train | n_test | dates | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |")
    A.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for r in rows:
        A.append("| " + " | ".join(str(x) for x in r) + " |")
    A.append("")
    A.append("### F3 Design B cell summary (ROLE dBrier / dLogLoss vs Kalshi mid)")
    rows = []
    for cell in CELLS:
        c = res["f3"]["cells"].get(cell, {})
        if not c or "models" not in c or "ROLE" not in c["models"]:
            continue
        r = c["models"]["ROLE"]
        rows.append((cell, c.get("n_test", 0), c.get("n_test_dates", 0),
                     f"{r['d_brier']:+.5f}", f"{r['d_ll']:+.5f}",
                     f"{r['ci_gid_ll'][0]:+.5f}/{r['ci_gid_ll'][1]:+.5f}",
                     f"{r['ci_date_ll'][0]:+.5f}/{r['ci_date_ll'][1]:+.5f}",
                     f"{r['p_cons_ll']:.4f}"))
    A.append("| cell | n_test | dates | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |")
    A.append("|---|---:|---:|---:|---:|---|---|---:|")
    for r in rows:
        A.append("| " + " | ".join(str(x) for x in r) + " |")
    A.append("")
    A.append("## Role-state Increment over BASE (ROLE_vs_BASE, paired OOS)")
    rows = []
    for fold in ("F1", "F2"):
        for cell in CELLS:
            c = res["hist_folds"][fold]["cells"].get(cell, {})
            if c and "role_vs_base" in c:
                r = c["role_vs_base"]
                rows.append((fold, cell, f"{r['d_brier']:+.5f}", f"{r['d_ll']:+.5f}", f"{r['p_cons_ll']:.4f}"))
    for cell in CELLS:
        c = res["f3"]["cells"].get(cell, {})
        if c and "role_vs_base" in c:
            r = c["role_vs_base"]
            rows.append(("F3", cell, f"{r['d_brier']:+.5f}", f"{r['d_ll']:+.5f}", f"{r['p_cons_ll']:.4f}"))
    A.append("| fold | cell | dBrier ROLE-BASE | dLogLoss ROLE-BASE | p_cons_LL |")
    A.append("|---|---|---:|---:|---:|")
    for r in rows[:80]:
        A.append("| " + " | ".join(str(x) for x in r) + " |")
    A.append("")
    A.append("## Autonomous Candidate Discovery (all invented, verified columns, WF OOS, included in BH/Holm)")
    A.append("| candidate | verified source columns | coverage | hist F1/F2 test | F3 test |")
    A.append("|---|---|---:|---|---|")
    cand_src = {
        "cand_min_range_10": "box_compact min (rolling range last 10 played)",
        "cand_usage_trend_5_15": "box_compact fga,tov,min (usage proxy trend)",
        "cand_dnp_risk_10": "box_compact dnp (rate x streak)",
        "cand_rest_x_vol": "fs_nba_base rest_days, box_compact min (interaction)",
        "cand_pace_x_mincv": "fs_nba_base pace_game, box_compact min (interaction)",
        "cand_mincv_x_zmean": "fs_nba_base z_mean, box_compact min (interaction)",
        "cand_starter_dnp_risk": "box_compact starter,dnp (rate product)",
        "cand_minvol_x_absspread": "fs_nba_base blowout_proxy, box_compact min (interaction)",
        "cand_pbp_q1_share": "feature_mart/pbp nba_player_box q1_minutes,minutes_box",
        "cand_pbp_q4_share": "feature_mart/pbp nba_player_box q4_minutes,minutes_box",
        "cand_pbp_stint_churn": "feature_mart/pbp nba_stints rows + nba_player_box minutes_box",
    }
    for cand in INVENTED:
        covv = ha["invented_coverage"].get(cand, 0.0)
        if cand in CAND_PBP:
            covv = cov.get("pbp_candidate_coverage", {}).get(cand, 0.0)
        ht = [t for t in res["tests"] if t.get("kind") == "score" and t.get("model") == cand and t.get("fold") in ("F1", "F2")]
        ft = [t for t in res["tests"] if t.get("kind") == "score" and t.get("model") == cand and t.get("fold") in ("F3", "F3_PBP")]
        def _mini(ts):
            ts = [tt for tt in ts if tt.get("metric") == "logloss"]
            if not ts:
                return "n/a"
            parts = []
            for tt in ts[:4]:
                val = tt.get("d_ll")
                parts.append(f"{tt.get('fold')} {tt.get('cell')} dLL={val:+.5f} qBH={tt.get('q_bh')}")
            return "; ".join(parts)
        A.append(f"| {cand} | {cand_src.get(cand,'')} | {covv:.3f} | {_mini(ht)} | {_mini(ft)} |")
    A.append("")
    A.append("## Empirical Role-Volatility Coupling (high vs low 2023-24 q67/q33 role_min_cv_10)")
    A.append("| stat | outcome | delta (hi-lo) | CI_gid | CI_date | p_cons |")
    A.append("|---|---|---:|---|---|---:|")
    for k, v in res.get("empirical", {}).items():
        A.append(f"| {k.split('|')[0]} | {k.split('|')[2]} | {v['delta']:+.4f} | [{v['ci_gid'][0]:+.4f}, {v['ci_gid'][1]:+.4f}] | [{v['ci_date'][0]:+.4f}, {v['ci_date'][1]:+.4f}] | {v['p_cons']:.4f} |")
    A.append("")
    A.append("## Multiplicity & Gates")
    A.append(f"- Tests by family: {ms['by_family']}")
    A.append(f"- BH q<=0.05: {ms['n_bh_le_005']} (beneficial {ms['n_bh_le_005_beneficial']}); Holm<=0.05: {ms['n_holm_le_005']} (beneficial {ms['n_holm_le_005_beneficial']})")
    A.append(f"- ROI passing all ROI gates: {g['roi_passing_all_roi_gates']}; EDGE candidates: {g['edge_roi_candidates_passing']}")
    A.append(f"- Hist cells where ROLE beats B1 close on both Brier and log-loss: {g['matched_hist_cells']}")
    A.append(f"- F3 cells where ROLE beats Kalshi mid on both metrics: {[c for c, v in g['f3_rot_beats_kalshi_mid_by_cell'].items() if v]}")
    A.append(f"- F3 cells where ROLE beats B1 close on both metrics: {[c for c, v in g['f3_rot_beats_b1_close_by_cell'].items() if v]}")
    A.append("")
    A.append("## Interpretation")
    A.append(f"- **Why {res['verdict']}:** the market close / Kalshi mid is already at the information frontier for public box-score role summaries; prior-only minutes volatility, starter flips and DNP streaks do not beat the market on both Brier and log-loss with clustered CI support, and after exact ceil taker fees and spread the real-price ROI is not positive with both clustered CI lower bounds > 0 and BH/Holm significance.")
    A.append("- The monotone GBDT residual over market logit is a small correction: BASE and ROLE both stay close to market, and the role-state increment does not replicate consistently across F1/F2/F3 or across stats and tails.")
    A.append("- **Next branch 1:** live/in-game role-state update at first rotation event (minutes-so-far + foul trouble + blowout state) evaluated on strict pre-tip line with real Kalshi fills and a fill-conditional maker simulation before any maker claim.")
    A.append("- **Next branch 2:** acquire multi-season real-vig consensus/2026-27 full-season and full multi-season PBP stint coverage (beyond 6 Dec dates) plus player injury/availability snapshots to measure whether role-state adds value only when availability news is stale; pre-register on >=15 ET-date forward window.")
    A.append("")
    A.append("## Artifacts")
    A.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics JSON: `{STEM}.json`; report: `{STEM}.md`; OOS preds CSV kept={res['preds_csv_kept']} (kept only if EDGE or DEPLOYABLE FIX); intermediate work files and temp prediction CSVs deleted after run.")
    A.append("")
    A.append("## Guardrails / Compliance")
    A.append("- No SQLite database opened or changed; all inputs read-only derived files; no WAL/SHM touched; no secrets printed; no bets/trading APIs; no recorder/live process touched.")
    A.append("- No translated_main_fair synthetic rows used; historical real-vig consensus_main + real Kalshi asks only; exact ceil taker fee; spread<=0.05 on Kalshi quotes; DNP/void excluded; ET slate dates via America/New_York; no Nov 28-29 fitting.")
    A.append("- No maker-ROI claim. No independent SGP baseline. Git commit local only on own files; no push.")
    A.append("")
    return "\n".join(A) + "\n"


def append_master(res):
    g = res["gates"]
    ms = res["multiplicity"]
    pr = res["primary_summary"]
    lines = [
        f"## FBQ-976 — Role-state features (minutes volatility, starter flips, DNP streaks) in a monotone GBDT",
        f"- **Verdict: {res['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; confidence: {g['confidence']}). Strongest counterargument: {g['strongest_counterargument']}",
        f"- **Primary PTS_OVER_ALL ROLE vs B1 close:** F1 dLL={pr.get('F1_dLL')} dBrier={pr.get('F1_dBrier')}; F2 dLL={pr.get('F2_dLL')} dBrier={pr.get('F2_dBrier')}; F3 vs Kalshi mid dLL={pr.get('F3_mid_dLL')} dBrier={pr.get('F3_mid_dBrier')}; pooled fee-adjusted ROI ALL={pr.get('pooled_ALL_roi')} n={pr.get('pooled_ALL_n')} dates={pr.get('pooled_ALL_dates')}.",
        f"- **Multiplicity/data:** formal tests={ms['n_tests']}, BH<=0.05={ms['n_bh_le_005']}, Holm<=0.05={ms['n_holm_le_005']}; hist real-vig rows={res['hist_audit']['rows_raw']:,} (2023-24..2025-26), F3 status={g['f3_status']} (test ET dates={g['f3_test_max_et_dates']}); 11 invented candidates (8 box/market + 3 PBP mart), PBP only 6 Dec dates; 2026-27 full-season unavailable; translated_main_fair used=0.",
        f"- **Artifacts/next:** `research/freebuff_runs/{STEM}.{{py,json,md}}`; preds kept={res['preds_csv_kept']}; next: (i) in-game release/rotation trigger with fill-conditional maker sim, (ii) multi-season availability/injury + full PBP coverage pre-registered on >=15 ET dates.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log(f"appended {len(lines)} lines to {MASTER.name}")


def main():
    fbq1 = ROOT / "research/freebuff_runs/fbq_dummy"  # noop keeps lints quiet
    box_df, state, bx, box_audit, feat_cols = load_box_and_state()
    hist, hist_audit, thresholds = build_hist(state)
    f3, cov = build_f3_with_pbp(hist, bx, state, thresholds)

    hist_res, oos_hist = run_hist_folds(hist, thresholds)
    f3_res, oos_f3, primary_preds = run_f3(f3, thresholds)
    pooled = run_pooled_roi(oos_hist, oos_f3)
    emp = run_empirical(hist, thresholds)

    ms = M.apply_multiplicity(TESTS)
    gates = compute_gates(hist_res, f3_res, cov, TESTS, pooled)

    def _fs(fold, cell, model, vs, metric):
        return _find_score(TESTS, fold, cell, model, vs, metric)

    pr = {"model": "ROLE", "baseline": "B1_market_close", "metric": "logloss"}
    tm1 = _fs("F1", PRIMARY_CELL, "ROLE", "B1_market_close", "logloss")
    tb1 = _fs("F1", PRIMARY_CELL, "ROLE", "B1_market_close", "brier")
    tm2 = _fs("F2", PRIMARY_CELL, "ROLE", "B1_market_close", "logloss")
    tb2 = _fs("F2", PRIMARY_CELL, "ROLE", "B1_market_close", "brier")
    tm3 = _fs("F3", PRIMARY_CELL, "ROLE", "Kalshi_mid", "logloss")
    tb3 = _fs("F3", PRIMARY_CELL, "ROLE", "Kalshi_mid", "brier")
    tc = _fs("F3", PRIMARY_CELL, "ROLE", "B1_market_close", "logloss")
    tcb = _fs("F3", PRIMARY_CELL, "ROLE", "B1_market_close", "brier")
    pr.update({
        "F1_dLL": tm1.get("d_ll") if tm1 else None,
        "F1_dBrier": tb1.get("d_brier") if tb1 else None,
        "F1_pLL": tm1.get("p_raw") if tm1 else None,
        "F1_n": tm1.get("n") if tm1 else None,
        "F1_dates": tm1.get("n_dates") if tm1 else None,
        "F2_dLL": tm2.get("d_ll") if tm2 else None,
        "F2_dBrier": tb2.get("d_brier") if tb2 else None,
        "F2_pLL": tm2.get("p_raw") if tm2 else None,
        "F2_n": tm2.get("n") if tm2 else None,
        "F2_dates": tm2.get("n_dates") if tm2 else None,
        "F3_mid_dLL": tm3.get("d_ll") if tm3 else None,
        "F3_mid_dBrier": tb3.get("d_brier") if tb3 else None,
        "F3_mid_pLL": tm3.get("p_raw") if tm3 else None,
        "F3_mid_n": tm3.get("n") if tm3 else None,
        "F3_mid_dates": tm3.get("n_dates") if tm3 else None,
        "F3_close_dLL": tc.get("d_ll") if tc else None,
        "F3_close_dBrier": tcb.get("d_brier") if tcb else None,
        "F3_close_n": tc.get("n") if tc else None,
    })
    for arm in ("ALL", "EDGE0", "EDGE2"):
        pv = pooled.get(f"{PRIMARY_CELL}|ROLE|{arm}", {})
        pr[f"pooled_{arm}_roi"] = pv.get("roi")
        pr[f"pooled_{arm}_n"] = pv.get("n")
        pr[f"pooled_{arm}_dates"] = pv.get("n_dates")
        pr[f"pooled_{arm}_placebo"] = pv.get("placebo_roi")

    fsum, blind = run_frozen_eval(primary_preds)

    preds_kept = False
    if gates["verdict"] in ("EDGE", "DEPLOYABLE FIX") and primary_preds is not None and len(primary_preds):
        out = primary_preds.copy()
        out["p_market"] = out["p_market"].astype(float)
        out["ask"] = out["ask"].astype(float)
        out["outcome"] = out["y"].astype(int)
        out["cell"] = PRIMARY_CELL
        out.rename(columns={"date_et": "et_date", "gid": "game_id"})[
            ["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold", "cell"]
        ].to_csv(OUT_PREDS, index=False)
        preds_kept = True
    elif OUT_PREDS.exists():
        OUT_PREDS.unlink()

    prereg = json.load(open(PREREG_PATH)) if PREREG_PATH.exists() else {}
    res = {
        "study": STUDY, "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": ET_SEED, "bootstrap_B": M.B_BOOT, "verdict": gates["verdict"],
        "coverage": cov, "hist_audit": hist_audit, "box_audit": box_audit,
        "empirical": emp, "hist_folds": hist_res,
        "f3": {k: v for k, v in f3_res.items() if k != "primary_preds"},
        "pooled_roi": pooled, "primary_summary": pr,
        "gates": gates, "multiplicity": ms,
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "tests": TESTS, "preds_csv_kept": preds_kept,
        "preregistration": prereg,
    }
    res = M.sanitize(res)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    md_text = write_report(res)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md_text)
    append_master(res)
    shutil.rmtree(WORK, ignore_errors=True)
    log(f"done verdict={gates['verdict']} tests={ms['n_tests']} "
        f"artifacts={OUT_JSON.name},{OUT_MD.name} preds={preds_kept}")


if __name__ == "__main__":
    main()
