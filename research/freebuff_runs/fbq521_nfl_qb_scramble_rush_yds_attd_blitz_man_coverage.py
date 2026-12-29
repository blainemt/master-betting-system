#!/usr/bin/env python3
"""FBQ-521: NFL QB Rushing Yards YES & QB ATTD Hidden Locks vs High-Blitz /
Man-Coverage Defenses (clean leak-free walk-forward).

Research only. Zero live wiring, zero bets/API calls, no credential reads,
zero SQLite opened (derived parquet/csv only). All new files stay inside
research/freebuff_runs/ and intermediate work files are deleted.

Design
------
Historical F1/F2 (expanding walk-forward, zero gid overlap):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  Panel: research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
  market=player_rush_yds, is_qb=1, real-vig book contract rows only
  (fair = de-vig consensus_main market_p; ask = 1/over_decimal; spread proxy
  ask-fair <= 0.05; actual/y valid). translated_main_fair rows used = 0.
  B1_market_close baseline = de-vig fair closing probability.
  Pre-registered bands (YES over ask 35-65c): all alt+main rows and main
  modal line only.
  Variants (all use logit(B1_market_close) offset + L2 logistic, fold-train
  only): QB, COV, SCRIPT, FULL, T2735U, FULL_T2735U.
  Formal tests: model vs B1_market_close delta Brier / log-loss, B=2000
  game- (gid) and ET-date-clustered bootstrap, BH + Holm across all formal
  tests (including creative t2735u univariate WF candidate variables).

QB ATTD YES:
  No real-vig historical ATTD market exists in the allowed derived panel
  (markets are reception_yds/reception/rush_yds/pass_yds) and quote_time_log /
  results.jsonl contain zero settled KXNFL rows. F1/F2 B1_market_close is
  therefore NOT computable for ATTD and ATTD cells are reported as non-gate
  outcome-only diagnostics vs train base rate. No ATTD EDGE/DEPLOYABLE claim.

F3 (Dec-2026 real Kalshi asks):
  Coverage audit on full quote_time_log (15+ ET slate dates, 23k+ legs) +
  forward_tracker results.jsonl, ET slate_date conversion, Nov 28-29 excluded.
  Local quote_time_log/results contain ZERO NFL player-prop series/settlements
  (only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL), so the Dec-2026 NFL QB rushing-yards
  real-ask panel is taken from derived 2026 Kalshi rows in the clean parquet
  (week-16 KXNFLRSHYDS, real yes/no bid/ask, spread<=0.05, ET dates Dec 24-28,
  16 games). Only 1 game (HOU-PHI) is settled at run time; 15 games ungraded.
  F3 taker ROI on 15+ ET dates is therefore NOT testable and the F3 ROI gate
  is False. Pricing and settled-subset diagnostics are reported, not claimed.

Maker (CoS-064 Guardrail 3):
  maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (10 ET dates < 15,
  zero NFL prop rows) is diagnostic only; no maker-ROI claim is made.

Outputs:
  fbq521_nfl_qb_scramble_rush_yds_attd_blitz_man_coverage.json
  fbq521_nfl_qb_scramble_rush_yds_attd_blitz_man_coverage.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize

T0 = time.time()
STUDY = "FBQ-521"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq521_nfl_qb_scramble_rush_yds_attd_blitz_man_coverage"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq521_work"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
PBP_RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
WEEK_TMPL = str(ROOT / "data/raw/nfl_week_{}.csv")
WEEK_2026 = ROOT / "data/raw/nfl_week_2026.csv"
GAMES_CSV = ROOT / "data/raw/nfl_games.csv"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5212026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 50
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": [2023], "test": [2024]},
    {"name": "F2", "train": [2023, 2024], "test": [2025]},
]
BANDS = [("all_35_65", 0.35, 0.65), ("modal_35_65", 0.35, 0.65)]
VARIANTS = ["QB", "COV", "SCRIPT", "FULL", "T2735U", "FULL_T2735U"]

# ------------------------------------------------------------------ feature sets
BASE_FEATS = ["line", "line_minus_ewm5", "log_line", "line_ratio_ewm5"]
CLEAN_QB = [
    "carries_last", "carries_ewm5", "carries_ewm10", "carries_ma3",
    "rushing_yards_last", "rushing_yards_ewm5", "rushing_yards_ewm10", "rushing_yards_ma3",
    "snap_pct_last", "snap_pct_ewm5", "snap_pct_ewm10", "snap_pct_ma3",
    "offense_snaps_ewm5", "offense_snaps_ma3",
    "rush_epa_per_carry_last", "rush_epa_per_carry_ewm5",
    "rush_epa_per_carry_ewm10", "rush_epa_per_carry_ma3",
    "rz_carries_last", "rz_carries_ewm5", "rz_carries_ewm10", "rz_carries_ma3",
    "inside5_carries_last", "inside5_carries_ewm5", "inside5_carries_ewm10", "inside5_carries_ma3",
    "th_nfl_lagged_carries_pg", "th_nfl_rush_yds_dud50_12",
    "th_nfl_l3_snap_min", "th_nfl_snap_mean10",
    "games_played_prior", "season_game_num",
]
CLEAN_SCRIPT = [
    "team_spread", "spread_line", "abs_spread", "team_implied_total", "total_line",
    "is_favorite", "team_pass_rate_ewm5", "team_pass_rate_pbp_ewm5",
    "team_pass_rate_week_ewm5", "team_pass_rate_week_last", "team_dropback_rate_ewm5",
]
CLEAN_COV = [
    "tb_nfl_opp_pressure_rate", "tb_nfl_opp_blitz_rate", "tb_nfl_opp_sack_rate",
    "tb_nfl_opp_stacked_box_rate", "tb_nfl_opp_avg_box",
    "tb_nfl_opp_adot_allowed", "tb_nfl_opp_deep_allowed_rate", "tb_nfl_opp_yac_allowed",
    "tb_nfl_p_ngs_8box_prior", "tb_nfl_p_ngs_ryoe_prior",
    "phys_nfl_opp_dl_pressure_rate_prior", "phys_nfl_opp_blitz_rate_prior",
    "phys_nfl_phys_rb_power_x_light_box", "phys_nfl_phys_trench_run_mismatch",
    "opp_def_pass_epa_per_play_ewm5", "opp_def_epa_per_play_ewm5",
]
CLEAN_CTX = [
    "home_flag", "dome", "wind_mph", "wind_ge15", "cold_le32", "div_game",
    "short_week", "long_rest", "player_rest_days", "team_rest",
]

PBP_QB = [
    "pbp_qb_scramble_rate_prior5", "pbp_qb_designed_rush_share_prior5",
    "pbp_qb_designed_rush_rate_prior5", "pbp_qb_rush_att_pg_prior5",
    "pbp_qb_rush_yds_pg_prior5", "pbp_qb_rush_ypc_prior5",
    "pbp_qb_rush_td_rate_prior5", "pbp_qb_rush_epa_per_att_prior5",
    "pbp_qb_scramble_yds_pg_prior5", "pbp_qb_designed_yds_pg_prior5",
    "pbp_qb_rush_fd_rate_prior5", "pbp_qb_dropbacks_pg_prior5",
    "pbp_qb_expected_rush_att_prior5",
]
PBP_COV = [
    "pbp_opp_man_rate_prior5", "pbp_opp_zone_rate_prior5",
    "pbp_opp_cover1_rate_prior5", "pbp_opp_cover3_rate_prior5", "pbp_opp_cover2_rate_prior5",
    "pbp_opp_blitz_rate_prior5", "pbp_opp_pressure_rate_prior5",
    "pbp_opp_avg_box_prior5", "pbp_opp_stacked_box_rate_prior5", "pbp_opp_light_box_rate_prior5",
    "pbp_opp_qb_rush_yds_allowed_prior5", "pbp_opp_qb_rush_att_allowed_prior5",
    "pbp_opp_qb_rush_ypc_allowed_prior5", "pbp_opp_qb_scramble_yds_allowed_prior5",
    "pbp_opp_qb_designed_yds_allowed_prior5", "pbp_opp_qb_rush_td_allowed_prior5",
]
PBP_TEAM = [
    "pbp_team_rush_att_pg_prior5", "pbp_team_rush_rate_prior5",
    "pbp_team_pass_rate_prior5", "pbp_team_qb_rush_share_prior5",
    "pbp_team_plays_prior5", "pbp_team_trail_pass_rate_prior5",
    "pbp_underdog_x_trailpass",
]
PBP_INTER = [
    "pbp_qb_scramble_x_opp_man", "pbp_qb_designed_x_opp_blitz",
    "pbp_qb_rush_x_opp_lightbox", "pbp_qb_scramble_x_opp_qbrushyds",
    "pbp_qb_mobile_x_implied", "pbp_qb_designed_x_spread",
    "pbp_qb_scramble_x_opp_pressure", "pbp_underdog_x_qbrush",
    "pbp_qb_designed_x_opp_man",
]
PBP_FEATS = PBP_QB + PBP_COV + PBP_TEAM + PBP_INTER

VARIANT_FEATS = {
    "QB": BASE_FEATS + CLEAN_QB + PBP_QB,
    "COV": BASE_FEATS + CLEAN_COV + PBP_COV + PBP_INTER,
    "SCRIPT": BASE_FEATS + CLEAN_SCRIPT + PBP_TEAM,
    "FULL": BASE_FEATS + CLEAN_QB + CLEAN_SCRIPT + CLEAN_COV + CLEAN_CTX,
    "T2735U": BASE_FEATS + PBP_FEATS,
    "FULL_T2735U": BASE_FEATS + CLEAN_QB + CLEAN_SCRIPT + CLEAN_COV + CLEAN_CTX + PBP_FEATS,
}
for _k in VARIANT_FEATS:
    VARIANT_FEATS[_k] = list(dict.fromkeys(VARIANT_FEATS[_k]))

TESTS = []
SEED_STATE = [0]


def next_seed():
    SEED_STATE[0] += 1
    return SEED + SEED_STATE[0]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(x, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    running = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, (m - i) * pv[idx])
        running = max(running, val)
        adj[idx] = running
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ bootstrap
def _cluster_sums(vals, codes, C):
    return np.bincount(codes, weights=vals, minlength=C).astype(float)


def cluster_boot_loss(y, p_model, p_market, clusters, B=B_BOOT, seed=0):
    """Model - market delta loss cluster bootstrap (negative = model better)."""
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_market, float), 1e-6, 1 - 1e-6)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(y) < 2:
        return {"brier": None, "logloss": None}
    eps = 1e-9
    br = (pm - y) ** 2 - (pk - y) ** 2
    ll = (-(y * np.log(pm + eps) + (1 - y) * np.log(1 - pm + eps))
          + (y * np.log(pk + eps) + (1 - y) * np.log(1 - pk + eps)))
    cnt = np.bincount(codes, minlength=C).astype(float)
    out = {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    den = np.maximum(cnt[idx].sum(1), 1.0)
    for name, dr in [("brier", br), ("logloss", ll)]:
        sm = _cluster_sums(dr, codes, C)
        draws = sm[idx].sum(1) / den
        point = float(dr.mean())
        lo, hi = np.percentile(draws, [2.5, 97.5])
        p_ge0 = (1.0 + float(np.sum(draws >= 0.0))) / (B + 1.0)
        out[name] = {
            "point": point,
            "ci": [float(lo), float(hi)],
            "p": float(p_ge0),
            "n_clusters": int(C),
        }
    return out


def cluster_boot_mean_resid(resid, clusters, B=B_BOOT, seed=0):
    r = np.asarray(resid, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(r) < 2:
        return None
    cnt = np.bincount(codes, minlength=C).astype(float)
    sm = _cluster_sums(r, codes, C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    den = np.maximum(cnt[idx].sum(1), 1.0)
    draws = sm[idx].sum(1) / den
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = (1.0 + float(np.sum(draws <= 0.0))) / (B + 1.0)
    return {"point": float(r.mean()), "ci": [float(lo), float(hi)], "p": float(p_le0)}


# ------------------------------------------------------------------ logistic
def fit_logit_offset(Xtr, ytr, off_tr, Xte, off_te, l2=2.0):
    Xtr = np.asarray(Xtr, dtype=float)
    Xte = np.asarray(Xte, dtype=float)
    ytr = np.asarray(ytr, dtype=float)
    off_tr = np.asarray(off_tr, dtype=float)
    off_te = np.asarray(off_te, dtype=float)
    if Xtr.ndim == 1:
        Xtr = Xtr.reshape(-1, 1)
    if Xte.ndim == 1:
        Xte = Xte.reshape(-1, 1)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr_f = np.where(np.isfinite(Xtr), Xtr, med)
    Xte_f = np.where(np.isfinite(Xte), Xte, med)
    mu = Xtr_f.mean(axis=0)
    sd = Xtr_f.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Ztr = np.clip((Xtr_f - mu) / sd, -6.0, 6.0)
    Zte = np.clip((Xte_f - mu) / sd, -6.0, 6.0)
    d = Ztr.shape[1]
    eps = 1e-9

    def nll(theta):
        b = theta[0]
        w = theta[1:]
        eta = off_tr + b + Ztr @ w
        p = sigmoid(eta)
        ll = -(ytr * np.log(p + eps) + (1.0 - ytr) * np.log(1.0 - p + eps)).sum()
        reg = 0.5 * l2 * float(w @ w)
        g_eta = p - ytr
        gb = float(g_eta.sum())
        gw = Ztr.T @ g_eta + l2 * w
        return ll + reg, np.r_[gb, gw]

    res = minimize(nll, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 300, "ftol": 1e-10})
    theta = res.x if np.all(np.isfinite(res.x)) else np.zeros(d + 1)
    p_te = sigmoid(off_te + theta[0] + Zte @ theta[1:])
    return np.clip(p_te, 0.005, 0.995), int(res.success)


def fit_logit_offset_cv(Xtr, ytr, off_tr, dates, Xte, off_te,
                        grid=(0.5, 2.0, 10.0, 50.0, 200.0, 1000.0, 5000.0)):
    """Choose L2 by train-only chronological last-20%-date validation log-loss."""
    Xtr = np.asarray(Xtr, dtype=float)
    Xte = np.asarray(Xte, dtype=float)
    ytr = np.asarray(ytr, dtype=float)
    off_tr = np.asarray(off_tr, dtype=float)
    off_te = np.asarray(off_te, dtype=float)
    dt = pd.to_datetime(pd.Series(dates), errors="coerce")
    uniq = np.sort(dt.dropna().unique())
    best_l2 = 200.0
    best_ll = None
    if len(uniq) >= 5:
        cut = uniq[max(1, int(len(uniq) * 0.8) - 1)]
        va = (dt > cut).to_numpy() & np.isfinite(off_tr)
        tr = (~va) & np.isfinite(off_tr)
        if va.sum() >= 100 and tr.sum() >= 100:
            for l2 in grid:
                p_va, _ = fit_logit_offset(Xtr[tr], ytr[tr], off_tr[tr],
                                           Xtr[va], off_tr[va], l2=l2)
                pv = np.clip(p_va, 1e-6, 1 - 1e-6)
                ll = float(-np.mean(ytr[va] * np.log(pv) + (1 - ytr[va]) * np.log(1 - pv)))
                if best_ll is None or ll < best_ll:
                    best_ll = ll
                    best_l2 = float(l2)
    p_te, ok = fit_logit_offset(Xtr, ytr, off_tr, Xte, off_te, l2=best_l2)
    return p_te, ok, best_l2, best_ll


# ------------------------------------------------------------------ PBP features
def _roll_prior(df, group_col, cols, window=5):
    df = df.sort_values(["season", "week", "game_id"]).copy()
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
        df[c] = df.groupby(group_col, sort=False)[c].transform(
            lambda s: s.shift(1).rolling(window, min_periods=1).mean())
    return df


def _tail_mean_2026(df, group_col, cols, season=2026, window=5):
    rows = []
    gcol = "game_id" if "game_id" in df.columns else "gid"
    d = df[df["season"] == season].sort_values(["week", gcol])
    for key, g in d.groupby(group_col, sort=False):
        g = g.tail(window)
        rec = {group_col: key}
        for c in cols:
            v = pd.to_numeric(g[c], errors="coerce")
            rec[c] = float(v.mean()) if v.notna().any() else np.nan
        rows.append(rec)
    return pd.DataFrame(rows)


def _latest_2025_def(df, group_col, cols, season=2025, window=5):
    rows = []
    gcol = "game_id" if "game_id" in df.columns else "gid"
    d = df[df["season"] == season].sort_values(["week", gcol])
    for key, g in d.groupby(group_col, sort=False):
        g = g.tail(window)
        rec = {group_col: key}
        for c in cols:
            v = pd.to_numeric(g[c], errors="coerce")
            rec[c] = float(v.mean()) if v.notna().any() else np.nan
        rows.append(rec)
    return pd.DataFrame(rows)


def build_pbp_features_qb(pid_pos):
    log("loading PBP play-by-play 2023-2026 + participation 2023-2025 ...")
    usecols = [
        "game_id", "play_id", "season", "week", "season_type", "posteam", "defteam",
        "play_type", "qb_dropback", "qb_scramble", "qb_kneel", "qb_spike",
        "rush_attempt", "pass_attempt", "rusher_player_id", "passer_player_id",
        "rushing_yards", "rush_touchdown", "first_down_rush", "epa", "score_differential",
    ]
    frames = []
    for yr in [2023, 2024, 2025, 2026]:
        p = pd.read_csv(PBP_RAW / f"play_by_play_{yr}.csv.gz", usecols=usecols,
                        low_memory=False)
        frames.append(p)
    B = pd.concat(frames, ignore_index=True)
    B = B[B["season_type"].astype(str) == "REG"].copy()
    for c in ["season", "week", "qb_dropback", "qb_scramble", "qb_kneel", "qb_spike",
              "rush_attempt", "rushing_yards", "rush_touchdown", "first_down_rush",
              "epa", "score_differential"]:
        B[c] = pd.to_numeric(B[c], errors="coerce")
    B["play_id"] = pd.to_numeric(B["play_id"], errors="coerce")
    B["qkp"] = (B["qb_kneel"] == 1) | (B["qb_spike"] == 1)
    B["scrm"] = (B["qb_scramble"] == 1)
    B["rush_att"] = (B["rush_attempt"] == 1)
    B["db"] = ((B["qb_dropback"] == 1) | (B["play_type"].astype(str) == "pass")).astype(float)
    B["scrim"] = B["play_type"].astype(str).isin(["pass", "run"]).astype(float)
    B["tr"] = (B["score_differential"] <= -7).astype(float)
    B["tr_db"] = B["tr"] * B["db"]
    B["tr_play"] = B["tr"] * B["scrim"]
    B["yards"] = pd.to_numeric(B["rushing_yards"], errors="coerce").fillna(0.0)
    B["rush_td"] = (pd.to_numeric(B["rush_touchdown"], errors="coerce") == 1).astype(float)
    B["rush_fd"] = (pd.to_numeric(B["first_down_rush"], errors="coerce") == 1).astype(float)
    B["rush_epa"] = pd.to_numeric(B["epa"], errors="coerce").fillna(0.0)

    qb_ids = {str(k) for k, v in pid_pos.items() if str(v).upper() == "QB"}
    rusher_id = B["rusher_player_id"].astype(str)
    passer_id = B["passer_player_id"].astype(str)
    B["qb_pid"] = B["passer_player_id"].where(B["passer_player_id"].notna(),
                                              B["rusher_player_id"])
    B["qb_pid"] = B["qb_pid"].astype(str)
    B["is_qb_rush"] = B["rush_att"] & rusher_id.isin(qb_ids)
    B["qb_rush_eff"] = B["is_qb_rush"] & (~B["qkp"])
    B["scramble_play"] = B["scrm"] & B["qb_rush_eff"]
    B["designed_play"] = B["qb_rush_eff"] & (~B["scrm"])
    B["yards_eff"] = np.where(B["qb_rush_eff"], B["yards"], 0.0)
    B["scramble_yards"] = np.where(B["scramble_play"], B["yards"], 0.0)
    B["designed_yards"] = np.where(B["designed_play"], B["yards"], 0.0)
    B["qb_td"] = np.where(B["qb_rush_eff"], B["rush_td"], 0.0)
    B["qb_fd"] = np.where(B["qb_rush_eff"], B["rush_fd"], 0.0)
    B["qb_epa"] = np.where(B["qb_rush_eff"], B["rush_epa"], 0.0)

    # ---- team offense game aggregates
    tg = B.groupby(["game_id", "season", "week", "posteam"], as_index=False).agg(
        defteam=("defteam", "first"),
        n_plays=("scrim", "sum"),
        dropbacks=("db", "sum"),
        rush_att=("rush_att", "sum"),
        qb_rush_att=("qb_rush_eff", "sum"),
        qb_scramble=("scramble_play", "sum"),
        qb_designed=("designed_play", "sum"),
        trail_plays=("tr_play", "sum"),
        trail_dropbacks=("tr_db", "sum"),
    )
    tg["pass_rate"] = tg["dropbacks"] / tg["n_plays"].clip(lower=1)
    tg["rush_rate"] = tg["rush_att"] / tg["n_plays"].clip(lower=1)
    tg["qb_rush_share"] = tg["qb_rush_att"] / tg["rush_att"].clip(lower=1)
    tg["trail_pass_rate"] = np.where(tg["trail_plays"] > 0,
                                     tg["trail_dropbacks"] / tg["trail_plays"].clip(lower=1),
                                     np.nan)
    tg["rush_att_pg"] = tg["rush_att"]
    team_game_raw = tg[["game_id", "posteam", "rush_att"]].copy().rename(
        columns={"rush_att": "team_rush_att"})
    team_cols = ["pass_rate", "rush_rate", "qb_rush_share", "trail_pass_rate",
                 "rush_att_pg", "n_plays"]
    tg = _roll_prior(tg, "posteam", team_cols, window=5)
    tg = tg.rename(columns={
        "game_id": "gid", "posteam": "team",
        "pass_rate": "pbp_team_pass_rate_prior5",
        "rush_rate": "pbp_team_rush_rate_prior5",
        "qb_rush_share": "pbp_team_qb_rush_share_prior5",
        "trail_pass_rate": "pbp_team_trail_pass_rate_prior5",
        "rush_att_pg": "pbp_team_rush_att_pg_prior5",
        "n_plays": "pbp_team_plays_prior5",
    })
    team_out = ["pbp_team_pass_rate_prior5", "pbp_team_rush_rate_prior5",
                "pbp_team_qb_rush_share_prior5", "pbp_team_trail_pass_rate_prior5",
                "pbp_team_rush_att_pg_prior5", "pbp_team_plays_prior5"]
    team_hist = tg[["gid", "team"] + team_out].copy()
    team_latest = _tail_mean_2026(tg, "team", team_out, season=2026, window=5)

    # ---- player QB game aggregates
    qbp = B[B["qb_pid"].isin(qb_ids)].copy()
    qbp["db_play"] = qbp["db"]
    pg = qbp.groupby(["game_id", "season", "week", "posteam", "qb_pid"], as_index=False).agg(
        dropbacks=("db_play", "sum"),
        scrambles=("scramble_play", "sum"),
        designed=("designed_play", "sum"),
        qb_rush_att=("qb_rush_eff", "sum"),
        qb_rush_yds=("yards_eff", "sum"),
        scramble_yds=("scramble_yards", "sum"),
        designed_yds=("designed_yards", "sum"),
        qb_rush_td=("qb_td", "sum"),
        qb_rush_fd=("qb_fd", "sum"),
        qb_rush_epa=("qb_epa", "sum"),
    ).rename(columns={"qb_pid": "pid"})
    pg = pg.merge(team_game_raw, on=["game_id", "posteam"], how="left")
    pg["scramble_rate_game"] = pg["scrambles"] / pg["dropbacks"].clip(lower=1)
    pg["designed_share_game"] = pg["designed"] / pg["team_rush_att"].clip(lower=1)
    pg["designed_rate_game"] = pg["designed"] / pg["dropbacks"].clip(lower=1)
    pg["rush_ypc_game"] = pg["qb_rush_yds"] / pg["qb_rush_att"].clip(lower=1)
    pg["rush_td_rate_game"] = pg["qb_rush_td"] / pg["qb_rush_att"].clip(lower=1)
    pg["rush_epa_per_att_game"] = pg["qb_rush_epa"] / pg["qb_rush_att"].clip(lower=1)
    pg["rush_fd_rate_game"] = pg["qb_rush_fd"] / pg["qb_rush_att"].clip(lower=1)
    pg["qb_dropbacks_pg_game"] = pg["dropbacks"]
    pg["expected_rush_att_game"] = pg["scrambles"] + pg["designed"]
    pcols_in = [
        "scramble_rate_game", "designed_share_game", "designed_rate_game",
        "qb_rush_att", "qb_rush_yds", "rush_ypc_game", "rush_td_rate_game",
        "rush_epa_per_att_game", "scramble_yds", "designed_yds",
        "rush_fd_rate_game", "qb_dropbacks_pg_game", "expected_rush_att_game",
    ]
    pg = _roll_prior(pg, "pid", pcols_in, window=5)
    pg = pg.rename(columns={
        "game_id": "gid",
        "scramble_rate_game": "pbp_qb_scramble_rate_prior5",
        "designed_share_game": "pbp_qb_designed_rush_share_prior5",
        "designed_rate_game": "pbp_qb_designed_rush_rate_prior5",
        "qb_rush_att": "pbp_qb_rush_att_pg_prior5",
        "qb_rush_yds": "pbp_qb_rush_yds_pg_prior5",
        "rush_ypc_game": "pbp_qb_rush_ypc_prior5",
        "rush_td_rate_game": "pbp_qb_rush_td_rate_prior5",
        "rush_epa_per_att_game": "pbp_qb_rush_epa_per_att_prior5",
        "scramble_yds": "pbp_qb_scramble_yds_pg_prior5",
        "designed_yds": "pbp_qb_designed_yds_pg_prior5",
        "rush_fd_rate_game": "pbp_qb_rush_fd_rate_prior5",
        "qb_dropbacks_pg_game": "pbp_qb_dropbacks_pg_prior5",
        "expected_rush_att_game": "pbp_qb_expected_rush_att_prior5",
    })
    player_hist = pg[["gid", "pid"] + PBP_QB].copy()
    player_latest = _tail_mean_2026(pg, "pid", PBP_QB, season=2026, window=5)

    # ---- defense coverage game aggregates from participation 2023-2025
    parts = []
    for yr in [2023, 2024, 2025]:
        pp = PBP_RAW / f"pbp_participation_{yr}.parquet"
        if pp.exists():
            d = pd.read_parquet(pp, columns=[
                "nflverse_game_id", "play_id", "defense_man_zone_type",
                "defense_coverage_type", "defenders_in_box", "number_of_pass_rushers",
                "was_pressure"])
            parts.append(d)
    part = pd.concat(parts, ignore_index=True)
    part = part.rename(columns={"nflverse_game_id": "game_id"})
    part["play_id"] = pd.to_numeric(part["play_id"], errors="coerce")
    Bsub = B[["game_id", "play_id", "season", "week", "defteam", "db"]].copy()
    Bsub["play_id"] = pd.to_numeric(Bsub["play_id"], errors="coerce")
    part = part.merge(Bsub, on=["game_id", "play_id"], how="inner")
    part["man"] = (part["defense_man_zone_type"].astype(str) == "MAN_COVERAGE")
    part["zone"] = (part["defense_man_zone_type"].astype(str) == "ZONE_COVERAGE")
    part["cov"] = part["man"] | part["zone"]
    part["cover1"] = (part["defense_coverage_type"].astype(str) == "COVER_1")
    part["cover3"] = (part["defense_coverage_type"].astype(str) == "COVER_3")
    part["cover2"] = (part["defense_coverage_type"].astype(str) == "COVER_2")
    prs = pd.to_numeric(part["number_of_pass_rushers"], errors="coerce")
    part["pr_pos"] = (prs > 0)
    part["blitz"] = (prs >= 5)
    box = pd.to_numeric(part["defenders_in_box"], errors="coerce")
    part["stacked"] = (box >= 8)
    part["light"] = (box <= 6)
    part["db1"] = (part["db"] == 1)
    part["press"] = pd.to_numeric(part["was_pressure"].astype(float), errors="coerce") * part["db1"]
    dg = part.groupby(["game_id", "season", "week", "defteam"], as_index=False).agg(
        n_cov=("cov", "sum"), n_man=("man", "sum"), n_zone=("zone", "sum"),
        n_c1=("cover1", "sum"), n_c3=("cover3", "sum"), n_c2=("cover2", "sum"),
        n_pr=("pr_pos", "sum"), n_blitz=("blitz", "sum"),
        avg_box=("defenders_in_box", "mean"),
        n_stacked=("stacked", "sum"), n_light=("light", "sum"),
        n_def=("cov", "size"), n_db=("db1", "sum"), press_sum=("press", "sum"),
    )
    dg["pressure_rate"] = dg["press_sum"] / dg["n_db"].clip(lower=1)
    dg["man_rate"] = dg["n_man"] / dg["n_cov"].clip(lower=1)
    dg["zone_rate"] = dg["n_zone"] / dg["n_cov"].clip(lower=1)
    dg["cover1_rate"] = dg["n_c1"] / dg["n_cov"].clip(lower=1)
    dg["cover3_rate"] = dg["n_c3"] / dg["n_cov"].clip(lower=1)
    dg["cover2_rate"] = dg["n_c2"] / dg["n_cov"].clip(lower=1)
    dg["blitz_rate"] = dg["n_blitz"] / dg["n_pr"].clip(lower=1)
    dg["stacked_box_rate"] = dg["n_stacked"] / dg["n_def"].clip(lower=1)
    dg["light_box_rate"] = dg["n_light"] / dg["n_def"].clip(lower=1)

    # opponent QB rushing yards allowed per defense game (PBP all plays)
    ra = B.groupby(["game_id", "season", "week", "defteam"], as_index=False).agg(
        opp_qb_rush_att=("qb_rush_eff", "sum"),
        opp_qb_rush_yds=("yards_eff", "sum"),
        opp_qb_scramble_att=("scramble_play", "sum"),
        opp_qb_scramble_yds=("scramble_yards", "sum"),
        opp_qb_designed_att=("designed_play", "sum"),
        opp_qb_designed_yds=("designed_yards", "sum"),
        opp_qb_rush_td=("qb_td", "sum"),
    )
    ra["opp_qb_rush_ypc"] = ra["opp_qb_rush_yds"] / ra["opp_qb_rush_att"].clip(lower=1)
    dg = dg.merge(ra, on=["game_id", "season", "week", "defteam"], how="outer")
    for c in ["man_rate", "zone_rate", "cover1_rate", "cover3_rate", "cover2_rate",
              "blitz_rate", "pressure_rate", "stacked_box_rate", "light_box_rate",
              "avg_box"]:
        dg[c] = pd.to_numeric(dg[c], errors="coerce")
    def_in = [
        "man_rate", "zone_rate", "cover1_rate", "cover3_rate", "cover2_rate",
        "blitz_rate", "pressure_rate", "avg_box", "stacked_box_rate", "light_box_rate",
        "opp_qb_rush_yds", "opp_qb_rush_att", "opp_qb_rush_ypc",
        "opp_qb_scramble_yds", "opp_qb_designed_yds", "opp_qb_rush_td",
    ]
    dg = _roll_prior(dg, "defteam", def_in, window=5)
    dg = dg.rename(columns={
        "game_id": "gid", "defteam": "opponent",
        "man_rate": "pbp_opp_man_rate_prior5",
        "zone_rate": "pbp_opp_zone_rate_prior5",
        "cover1_rate": "pbp_opp_cover1_rate_prior5",
        "cover3_rate": "pbp_opp_cover3_rate_prior5",
        "cover2_rate": "pbp_opp_cover2_rate_prior5",
        "blitz_rate": "pbp_opp_blitz_rate_prior5",
        "pressure_rate": "pbp_opp_pressure_rate_prior5",
        "avg_box": "pbp_opp_avg_box_prior5",
        "stacked_box_rate": "pbp_opp_stacked_box_rate_prior5",
        "light_box_rate": "pbp_opp_light_box_rate_prior5",
        "opp_qb_rush_yds": "pbp_opp_qb_rush_yds_allowed_prior5",
        "opp_qb_rush_att": "pbp_opp_qb_rush_att_allowed_prior5",
        "opp_qb_rush_ypc": "pbp_opp_qb_rush_ypc_allowed_prior5",
        "opp_qb_scramble_yds": "pbp_opp_qb_scramble_yds_allowed_prior5",
        "opp_qb_designed_yds": "pbp_opp_qb_designed_yds_allowed_prior5",
        "opp_qb_rush_td": "pbp_opp_qb_rush_td_allowed_prior5",
    })
    def_hist = dg[["gid", "opponent"] + PBP_COV].copy()
    def_latest_2025 = _latest_2025_def(dg, "opponent", PBP_COV, season=2025, window=5)
    log(f"PBP features built: team_hist={len(team_hist)} player_hist={len(player_hist)} "
        f"def_hist={len(def_hist)}")
    return dict(team_hist=team_hist, team_latest=team_latest,
                def_hist=def_hist, def_latest_2025=def_latest_2025,
                player_hist=player_hist, player_latest=player_latest)


def _num(d, c):
    if c in d.columns:
        return pd.to_numeric(d[c], errors="coerce")
    return pd.Series(np.nan, index=d.index, dtype=float)


def add_pbp_derived(df):
    d = df.copy()
    for c in PBP_FEATS:
        if c not in d.columns:
            d[c] = np.nan
    line = _num(d, "line")
    ry_ewm5 = _num(d, "rushing_yards_ewm5")
    d["line_minus_ewm5"] = np.where(np.isfinite(line) & np.isfinite(ry_ewm5),
                                    line - ry_ewm5, np.nan)
    d["log_line"] = np.where(np.isfinite(line), np.log1p(np.maximum(line, 0.0)), np.nan)
    denom = np.maximum(ry_ewm5.fillna(0.0), 1.0)
    d["line_ratio_ewm5"] = np.where(np.isfinite(line) & np.isfinite(ry_ewm5),
                                    line / denom, np.nan)
    scr = _num(d, "pbp_qb_scramble_rate_prior5")
    des = _num(d, "pbp_qb_designed_rush_share_prior5")
    desr = _num(d, "pbp_qb_designed_rush_rate_prior5")
    rsh = _num(d, "pbp_qb_rush_att_pg_prior5")
    oppman = _num(d, "pbp_opp_man_rate_prior5")
    oppblz = _num(d, "pbp_opp_blitz_rate_prior5")
    opplight = _num(d, "pbp_opp_light_box_rate_prior5")
    oppqby = _num(d, "pbp_opp_qb_rush_yds_allowed_prior5")
    opppress = _num(d, "pbp_opp_pressure_rate_prior5")
    spread = _num(d, "team_spread")
    implied = _num(d, "team_implied_total")
    trailp = _num(d, "pbp_team_trail_pass_rate_prior5")
    d["pbp_underdog_x_trailpass"] = (spread >= 4.5).astype(float) * trailp
    d["pbp_qb_scramble_x_opp_man"] = scr * oppman
    d["pbp_qb_designed_x_opp_blitz"] = des * oppblz
    d["pbp_qb_rush_x_opp_lightbox"] = rsh * opplight
    d["pbp_qb_scramble_x_opp_qbrushyds"] = scr * oppqby
    d["pbp_qb_mobile_x_implied"] = rsh * implied
    d["pbp_qb_designed_x_spread"] = des * spread
    d["pbp_qb_scramble_x_opp_pressure"] = scr * opppress
    d["pbp_underdog_x_qbrush"] = (spread >= 4.5).astype(float) * rsh
    d["pbp_qb_designed_x_opp_man"] = des * oppman
    # QA-only derived alias; not used in formal feature sets
    d["_qa_designed_rate"] = desr
    return d


def attach_hist_pbp(r, pbp_f):
    th = pbp_f["team_hist"].drop_duplicates(subset=["gid", "team"])
    r = r.merge(th, on=["gid", "team"], how="left")
    dh = pbp_f["def_hist"].drop_duplicates(subset=["gid", "opponent"])
    r = r.merge(dh, on=["gid", "opponent"], how="left")
    ph = pbp_f["player_hist"].drop_duplicates(subset=["gid", "pid"])
    r = r.merge(ph, on=["gid", "pid"], how="left")
    return add_pbp_derived(r)


def attach_2026_pbp(r, pbp_f):
    r = r.merge(pbp_f["team_latest"].drop_duplicates(subset=["team"]),
                on="team", how="left")
    r = r.merge(pbp_f["def_latest_2025"].drop_duplicates(subset=["opponent"]),
                on="opponent", how="left")
    r = r.merge(pbp_f["player_latest"].drop_duplicates(subset=["pid"]),
                on="pid", how="left")
    return add_pbp_derived(r)


def band_mask(df, bname):
    if bname == "all_35_65":
        return (pd.to_numeric(df["ask"], errors="coerce") >= 0.35) & \
               (pd.to_numeric(df["ask"], errors="coerce") <= 0.65)
    if bname == "modal_35_65":
        return ((pd.to_numeric(df["ask"], errors="coerce") >= 0.35) &
                (pd.to_numeric(df["ask"], errors="coerce") <= 0.65) &
                df["modal"].astype(bool))
    return pd.Series(False, index=df.index)


# ------------------------------------------------------------------ panels
def build_hist_panel(df, pbp_f):
    log("building historical 2023-2025 QB rushing-yards book panel ...")
    r = df[(df["market"] == "player_rush_yds")
           & (df["nfl_season"].isin([2023, 2024, 2025]))
           & (pd.to_numeric(df["is_qb"], errors="coerce") == 1)].copy()
    r["ask"] = 1.0 / pd.to_numeric(r["over_decimal"], errors="coerce")
    r["fair"] = pd.to_numeric(r["market_p"], errors="coerce")
    r["actual"] = pd.to_numeric(r["actual"], errors="coerce")
    r["line"] = pd.to_numeric(r["line"], errors="coerce")
    r["y"] = (r["actual"] > r["line"]).astype(float)
    r["spread_proxy"] = r["ask"] - r["fair"]
    n0 = len(r)
    raw_band = {name: int(band_mask(r, name).sum()) for name, _, _ in BANDS}
    ok = (r["actual"].notna() & r["y"].isin([0.0, 1.0])
          & r["ask"].notna() & (r["ask"] > 0) & (r["ask"] < 1)
          & r["fair"].notna() & (r["fair"] > 0) & (r["fair"] < 1)
          & (r["line"] > 0)
          & r["spread_proxy"].between(-1e-9, SPREAD_MAX + 1e-9))
    r = r[ok].copy()
    r["date"] = pd.to_datetime(r["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    r = r[r["date"].notna()].copy()
    r["gid"] = r["gid"].astype(str)
    r["team"] = r["team"].astype(str)
    r["opponent"] = r["opponent"].astype(str)
    r["pid"] = r["pid"].astype(str)
    r["modal"] = r["modal"].astype(bool)
    summary = {
        "rows_loaded": int(n0), "rows_after_realvig_filter": int(len(r)),
        "dropped_vig_or_invalid": int(n0 - len(r)),
        "seasons": {str(k): int(v) for k, v in r.groupby("nfl_season").size().items()},
        "games": int(r["gid"].nunique()), "dates": int(r["date"].nunique()),
        "players": int(r["pid"].nunique()),
        "modal_rows": int(r["modal"].sum()),
        "raw_band_ask_rows_before_spread_filter": raw_band,
        "bands": {},
    }
    for name, _, _ in BANDS:
        m = band_mask(r, name)
        summary["bands"][name] = {
            "n": int(m.sum()),
            "by_season": {str(k): int(v) for k, v in r[m].groupby("nfl_season").size().items()},
        }
    # extra coverage for the absent high-ask bands
    summary["high_band_65_80"] = int(((r["ask"] >= 0.65) & (r["ask"] <= 0.80)).sum())
    summary["high_band_75_89"] = int(((r["ask"] >= 0.75) & (r["ask"] <= 0.89)).sum())
    r = attach_hist_pbp(r, pbp_f)
    return r, summary


def build_attd_panel(df, pbp_f):
    """QB ATTD outcome panel (no real-vig ATTD market available in allowed inputs)."""
    log("building historical 2023-2025 QB ATTD outcome diagnostic panel ...")
    frames = []
    use = ["game_id", "season", "week", "season_type", "player_id",
           "player_display_name", "position", "team", "opponent_team",
           "attempts", "carries", "rushing_yards", "rushing_tds", "receiving_tds"]
    for yr in [2023, 2024, 2025]:
        w = pd.read_csv(WEEK_TMPL.format(yr), usecols=use, low_memory=False)
        w = w[(w["season_type"].astype(str) == "REG") &
              (w["position"].astype(str) == "QB")].copy()
        for c in ["attempts", "carries", "rushing_yards", "rushing_tds", "receiving_tds"]:
            w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
        w = w[(w["attempts"] + w["carries"]) > 0].copy()  # DNP excluded
        frames.append(w)
    w = pd.concat(frames, ignore_index=True)
    w["gid"] = w["game_id"].astype(str)
    w["pid"] = w["player_id"].astype(str)
    ag = w.groupby(["gid", "season", "week", "pid", "player_display_name", "team",
                    "opponent_team"], as_index=False).agg(
        attempts=("attempts", "sum"), carries=("carries", "sum"),
        rushing_yards=("rushing_yards", "sum"), rushing_tds=("rushing_tds", "sum"),
        receiving_tds=("receiving_tds", "sum"))
    ag = ag.rename(columns={"player_display_name": "player",
                            "opponent_team": "opponent"})
    ag["season"] = pd.to_numeric(ag["season"], errors="coerce").astype(int)
    ag["week"] = pd.to_numeric(ag["week"], errors="coerce").astype(int)
    ag["y_td"] = (ag["rushing_tds"] + ag["receiving_tds"] >= 1).astype(float)
    g = pd.read_csv(GAMES_CSV, usecols=[
        "game_id", "gameday", "spread_line", "total_line", "home_team",
        "away_team", "div_game", "roof", "temp", "wind"], low_memory=False)
    g["gid"] = g["game_id"].astype(str)
    g["date"] = pd.to_datetime(g["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    g["spread_line"] = pd.to_numeric(g["spread_line"], errors="coerce")
    g["total_line"] = pd.to_numeric(g["total_line"], errors="coerce")
    ag = ag.merge(g, on="gid", how="left")
    ag["home_flag"] = (ag["team"].astype(str) == ag["home_team"].astype(str)).astype(float)
    ag["team_spread"] = np.where(ag["home_flag"] == 1, ag["spread_line"], -ag["spread_line"])
    ag["team_implied_total"] = np.where(ag["total_line"].notna(),
                                        ag["total_line"] / 2.0 - ag["team_spread"] / 2.0,
                                        np.nan)
    ag["abs_spread"] = ag["team_spread"].abs()
    ag["is_favorite"] = (ag["team_spread"] < 0).astype(float)
    ag["dome"] = ag["roof"].astype(str).str.lower().isin(["dome", "closed"]).astype(float)
    ag["temp_f"] = pd.to_numeric(ag["temp"], errors="coerce")
    ag["wind_mph"] = pd.to_numeric(ag["wind"], errors="coerce")
    ag["div_game"] = pd.to_numeric(ag["div_game"], errors="coerce")
    ag["line"] = np.nan
    ag["ask"] = np.nan
    ag["fair"] = np.nan
    n0 = len(ag)
    r = attach_hist_pbp(ag, pbp_f)
    r["date"] = r["date"].astype(str)
    summary = {
        "rows_qb_played": int(n0),
        "rows_after_join": int(len(r)),
        "qb_games": int(r["gid"].nunique()),
        "qb_players": int(r["pid"].nunique()),
        "dates": int(r["date"].nunique()),
        "hit_rate_attd": float(r["y_td"].mean()) if len(r) else None,
        "by_season": {str(k): int(v) for k, v in r.groupby("season").size().items()},
        "market_available": False,
        "market_note": ("No historical real-vig ATTD market rows in allowed derived "
                        "parquet (markets: reception_yds/receptions/rush_yds/pass_yds) "
                        "and zero KXNFL settled/quote rows in quote_time_log and results.jsonl."),
    }
    return r, summary


def build_f3_panel(df, pbp_f):
    log("building Dec-2026 week-16 real Kalshi QB rushing-yards panel ...")
    d = df[(df["market"] == "player_rush_yds")
           & (df["nfl_season"] == 2026)
           & (pd.to_numeric(df["is_qb"], errors="coerce") == 1)].copy()
    d["ask"] = pd.to_numeric(d["yes_ask"], errors="coerce")
    d["bid"] = pd.to_numeric(d["yes_bid"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["spread"] = d["ask"] - d["bid"]
    n0 = len(d)
    ok = (d["ask"].notna() & (d["ask"] > 0) & (d["ask"] < 1)
          & d["bid"].notna() & (d["bid"] > 0)
          & (d["spread"] >= -1e-9) & (d["spread"] <= SPREAD_MAX + 1e-9))
    d = d[ok].copy()
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["team"] = d["team"].astype(str)
    d["opponent"] = d["opponent"].astype(str)
    d["modal"] = d["modal"].astype(bool)
    for c in list(d.columns):
        if c.startswith(("ta_", "tb_", "th_", "phys_")):
            d[c] = np.nan
    d = attach_2026_pbp(d, pbp_f)
    w = pd.read_csv(WEEK_2026, usecols=[
        "game_id", "season", "week", "season_type", "player_id", "position",
        "team", "rushing_yards", "rushing_tds"], low_memory=False)
    w = w[(w["season_type"].astype(str) == "REG") &
          (pd.to_numeric(w["week"], errors="coerce") == 16) &
          (w["position"].astype(str) == "QB")].copy()
    w["player_id"] = w["player_id"].astype(str)
    w16 = w.groupby("player_id")["rushing_yards"].max().rename("actual_w16").reset_index()
    d = d.merge(w16, left_on="pid", right_on="player_id", how="left")
    av = pd.to_numeric(d["actual_w16"], errors="coerce")
    settled = av.notna()
    d["y"] = np.where(settled & (av > d["line"]), 1.0,
                      np.where(settled, 0.0, np.nan))
    summary = {
        "rows_raw_2026_rush_qb": int(n0),
        "rows_spread_ok": int(len(d)),
        "games": int(d["gid"].nunique()),
        "et_dates": int(d["date"].nunique()),
        "date_min": str(d["date"].min()) if len(d) else None,
        "date_max": str(d["date"].max()) if len(d) else None,
        "players": int(d["player"].nunique()),
        "modal_rows": int(d["modal"].sum()),
        "settled_rows": int(settled.sum()),
        "settled_games": int(d.loc[settled, "gid"].nunique()),
        "settled_et_dates": int(d.loc[settled, "date"].nunique()),
        "settled_games_list": sorted(d.loc[settled, "gid"].unique().tolist()),
        "bands": {},
    }
    for name, _, _ in BANDS:
        m = band_mask(d, name)
        summary["bands"][name] = {
            "n": int(m.sum()), "games": int(d[m]["gid"].nunique()),
            "dates": int(d[m]["date"].nunique()),
            "settled_rows": int((m & settled).sum()),
        }
    return d, summary


# ------------------------------------------------------------------ coverage audit
def audit_f3_coverage():
    log("auditing full Dec-2026 quote_time_log + results.jsonl coverage ...")
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=4")
    rows = con.execute(f"""
        SELECT COUNT(*) AS rows,
               COUNT(DISTINCT ticker) AS unique_legs,
               COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
               MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_min,
               MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_max,
               SUM(CASE WHEN CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) IN (DATE '2026-11-28', DATE '2026-11-29') THEN 1 ELSE 0 END) AS nov28_29_rows,
               COUNT(DISTINCT CASE WHEN sport='NFL' THEN ticker END) AS nfl_legs,
               COUNT(DISTINCT CASE WHEN series IN ('KXNFLRSHYDS','KXNFLTD','KXNFLPASSYDS','KXNFLRECYDS','KXNFLREC') THEN ticker END) AS nfl_prop_legs
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
    """).fetchdf()
    nfl_series = con.execute(f"""
        SELECT series, COUNT(*) AS rows, COUNT(DISTINCT ticker) AS legs
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE sport='NFL' GROUP BY 1 ORDER BY 2 DESC
    """).fetchdf()
    con.close()
    n_rows = 0
    n_settled = 0
    tickers = set()
    nfl_settled = 0
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                n_settled += 1
                tk = str(o.get("ticker"))
                tickers.add(tk)
                if "KXNFL" in tk:
                    nfl_settled += 1
    r0 = rows.iloc[0].to_dict() if len(rows) else {}
    et_dates = int(r0.get("et_dates") or 0)
    unique_legs = int(r0.get("unique_legs") or 0)
    gate = bool(et_dates >= 15 and unique_legs >= 23000 and n_settled >= 20000)
    return {
        "quote_time_log": {
            "rows": int(r0.get("rows") or 0),
            "unique_legs": unique_legs,
            "et_dates": et_dates,
            "date_min": str(r0.get("date_min")),
            "date_max": str(r0.get("date_max")),
            "nov28_29_rows": int(r0.get("nov28_29_rows") or 0),
            "nfl_legs": int(r0.get("nfl_legs") or 0),
            "nfl_player_prop_legs": int(r0.get("nfl_prop_legs") or 0),
            "nfl_series_breakdown": nfl_series.to_dict(orient="records"),
        },
        "results_jsonl": {
            "n_rows": int(n_rows),
            "n_settled_binary": int(n_settled),
            "unique_settled_tickers": int(len(tickers)),
            "kxnfl_settled_rows": int(nfl_settled),
        },
        "full_f3_coverage_gate": gate,
        "nov28_29_excluded": True,
        "et_slate_date_join": "game_start_utc -> America/New_York ET date",
        "nfl_prop_quote_time_log_available": bool(int(r0.get("nfl_prop_legs") or 0) > 0),
    }


# ------------------------------------------------------------------ maker sim
def run_shadow_maker():
    out = {"ok": False}
    try:
        ms = load_module("fbq521_ms", MAKER_SIM)
        s = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_rows"] = int(len(s))
        out["shadow_dates"] = int(s["slate_date"].nunique())
        out["shadow_sports"] = {str(k): int(v) for k, v in s["sport"].value_counts().items()}
        out["shadow_nfl_rows"] = int((s["sport"].astype(str) == "NFL").sum())
        cells = {}
        base = s[(s["ask"] >= 0.35) & (s["ask"] <= 0.65)]
        for pol, Lc, Fc in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            st = ms.cell_stats(base, Lc, Fc, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is not None:
                pt = st["point"]
                cells[f"ALL_35_65_{pol}"] = {
                    "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                    "fill_rate": pt.get("fill_rate"),
                    "adverse_vs_all": pt.get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "n_dates": pt.get("n_dates"),
                    "ci_gid_roi": (st.get("ci_gid") or {}).get("roi_fill_ceil"),
                    "ci_date_roi": (st.get("ci_date") or {}).get("roi_fill_ceil"),
                }
        out["cells_diagnostic"] = cells
        out["diagnostic_only"] = bool(out["shadow_dates"] < 15 or out["shadow_nfl_rows"] == 0)
        out["maker_roi_pass"] = False
        out["maker_as_pass"] = False
        out["ok"] = True
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    log(f"shadow maker ok={out.get('ok')} rows={out.get('shadow_rows')} "
        f"dates={out.get('shadow_dates')} nfl_rows={out.get('shadow_nfl_rows')}")
    return out


# ------------------------------------------------------------------ frozen eval
def run_frozen_eval(pred_df, variant_id):
    out = {"variant_id": variant_id, "metrics": {}, "blind_result": "not_run"}
    if pred_df is None or len(pred_df) == 0:
        out["error"] = "empty predictions"
        return out
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds_F2.csv"
    outj = WORK / "tmp_eval_F2.json"
    cpath = WORK / "tmp_claims_F2.json"
    tmp = pd.DataFrame({
        "date": pred_df["date"].astype(str).to_numpy(),
        "gid": pred_df["gid"].astype(str).to_numpy(),
        "outcome": pred_df["y"].astype(int).to_numpy(),
        "p_market": pd.to_numeric(pred_df["fair"], errors="coerce").to_numpy(float),
        "p_model": np.asarray(pred_df["p_model"], dtype=float),
        "fee_type": "taker",
        "split": "test",
        "fold": "F2",
    })
    tmp = tmp[np.isfinite(tmp["p_market"]) & np.isfinite(tmp["p_model"])].reset_index(drop=True)
    tmp.to_csv(tmp_csv, index=False)
    try:
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant_id,
               "--family", "fbq521_nfl_qb_scramble_rush",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--bootstrap", str(B_BOOT),
               "--out", str(outj), "--no-log"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
            keep = ["n", "hit_rate", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "log_loss_market",
                    "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0"]
            out["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            out["raw_rc"] = 0
        else:
            out["raw_rc"] = int(r.returncode)
            out["raw_err"] = (r.stderr or r.stdout)[-500:]
        claimed = {k: out["metrics"].get(k) for k in
                   ["n", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "roi_post_fee", "roi_pre_fee", "hit_rate", "ece_10bin"]
                   if out["metrics"].get(k) is not None}
        json.dump({"frozen_eval_claim": claimed}, open(cpath, "w"))
        bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                "--claimed", str(cpath), "--claims-path", "frozen_eval_claim",
                "--tol", "0.01", "--min-n", "40", "--liquidity", "taker", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        out["blind_rc"] = int(br.returncode)
        try:
            bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {}
        except Exception:
            bj = {}
        out["blind_result"] = bj.get("result", (br.stdout or br.stderr)[-300:])
        if isinstance(bj, dict):
            out["blind_n_recomputed"] = bj.get("n_recomputed")
            out["blind_comparisons"] = bj.get("comparisons")
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    finally:
        for p in [tmp_csv, outj, cpath]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    log(f"frozen_eval rc={out.get('raw_rc')} brier={out['metrics'].get('brier_model')} "
        f"blind={out.get('blind_result')}")
    return out


# ------------------------------------------------------------------ main
def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{v*100:.2f}%"
    return f"{v:.{nd}f}"


def main():
    log(f"{STUDY} start")
    WORK.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(CLEAN)
    # player position map for PBP (clean parquet + weekly QBs)
    pos_tab = df.dropna(subset=["pid", "position"]).copy()
    pos_tab["pid"] = pos_tab["pid"].astype(str)
    pid_pos = pos_tab.groupby("pid")["position"].agg(
        lambda s: s.mode().iloc[0]).to_dict()
    for yr in [2023, 2024, 2025, 2026]:
        try:
            wq = pd.read_csv(WEEK_TMPL.format(yr), usecols=["player_id", "position"],
                             low_memory=False)
            wq = wq[wq["position"].astype(str) == "QB"]
            for k in wq["player_id"].dropna().astype(str).unique():
                pid_pos.setdefault(k, "QB")
        except Exception:
            pass
    pbp_f = build_pbp_features_qb(pid_pos)
    hist, hist_cov = build_hist_panel(df, pbp_f)
    attd, attd_cov = build_attd_panel(df, pbp_f)
    f3, f3_cov_panel = build_f3_panel(df, pbp_f)
    coverage = audit_f3_coverage()
    log(f"hist n={len(hist)} games={hist.gid.nunique()} seasons={hist_cov['seasons']}; "
        f"ATTD n={len(attd)}; F3 panel n={len(f3)} games={f3_cov_panel['games']} "
        f"settled={f3_cov_panel['settled_rows']}")

    # ---------------- F1/F2 walk-forward
    log("F1/F2 expanding walk-forward model fits + clustered bootstrap ...")
    hist_results = []
    creative_results = []
    fold_preds = {}
    model_tuning = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr = hist[hist["nfl_season"].isin(fold["train"])].copy()
        te = hist[hist["nfl_season"].isin(fold["test"])].copy()
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap train/test"
        assert pd.to_datetime(tr["date"]).max() < pd.to_datetime(te["date"]).min(), "date order"
        log(f"  {fname}: train={len(tr)} ({fold['train']}) test={len(te)} ({fold['test']})")
        off_tr = logit(tr["fair"].to_numpy(float))
        off_te = logit(te["fair"].to_numpy(float))
        ytr = tr["y"].to_numpy(float)
        yte = te["y"].to_numpy(float)
        for v in VARIANTS:
            feats = [c for c in VARIANT_FEATS[v] if c in tr.columns and c in te.columns]
            Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            Xte = te[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            p_te, ok, l2_sel, ll_va = fit_logit_offset_cv(
                Xtr, ytr, off_tr, tr["date"].to_numpy(), Xte, off_te)
            te[f"p_{v}"] = p_te
            model_tuning[f"{fname}|{v}"] = {
                "l2_selected": l2_sel, "val_logloss": ll_va, "n_features": len(feats),
                "n_rows_Xtr": int(len(tr)), "n_rows_Xte": int(len(te)),
            }
        fold_preds[fname] = te
        for v in VARIANTS:
            for bname, _, _ in BANDS:
                m = band_mask(te, bname).to_numpy()
                n = int(m.sum())
                if n < MIN_CELL_N:
                    hist_results.append({
                        "fold": fname, "variant": v, "band": bname, "n": n,
                        "status": "not_estimable_n_lt_50"})
                    continue
                ys = yte[m]
                pm = te[f"p_{v}"].to_numpy(float)[m]
                pk = te["fair"].to_numpy(float)[m]
                bg = cluster_boot_loss(ys, pm, pk, te["gid"].to_numpy()[m],
                                       B=B_BOOT, seed=next_seed())
                bd = cluster_boot_loss(ys, pm, pk, te["date"].to_numpy()[m],
                                       B=B_BOOT, seed=next_seed())
                for metric in ["brier", "logloss"]:
                    cg = (bg or {}).get(metric)
                    cd = (bd or {}).get(metric)
                    if cg is None or cd is None:
                        continue
                    delta = cg["point"]
                    p_cons = max(cg["p"], cd["p"])
                    rec = {
                        "family": "hist_score",
                        "test_id": f"HIST|{fname}|{v}|{bname}|{metric}",
                        "fold": fname, "variant": v, "band": bname, "metric": metric,
                        "n": n,
                        "n_games": int(pd.Series(te["gid"].to_numpy()[m].astype(str)).nunique()),
                        "n_gid": int(cg["n_clusters"]), "n_date": int(cd["n_clusters"]),
                        "delta": delta,
                        "ci_gid": cg["ci"], "p_gid": cg["p"],
                        "ci_date": cd["ci"], "p_date": cd["p"],
                        "p_cons": p_cons,
                        "pass_ci": bool(cg["ci"][1] < 0 and cd["ci"][1] < 0),
                    }
                    hist_results.append(rec)
                    TESTS.append(rec)
        # creative t2735u univariate WF tests (all_35_65 band, residual vs close)
        band_m = band_mask(te, "all_35_65").to_numpy()
        tr_band = tr[band_mask(tr, "all_35_65")].copy()
        for feat in PBP_FEATS:
            if feat not in tr.columns or feat not in te.columns:
                continue
            tv = pd.to_numeric(tr[feat], errors="coerce")
            fin = np.isfinite(tv.to_numpy(float))
            if fin.sum() < 100:
                continue
            cut = float(np.nanmedian(tv.to_numpy(float)[fin]))
            res_tr = (tr["y"].to_numpy(float) - tr["fair"].to_numpy(float))
            hi_tr = (tv.to_numpy(float) > cut) & np.isfinite(tv.to_numpy(float))
            lo_tr = (tv.to_numpy(float) <= cut) & np.isfinite(tv.to_numpy(float))
            if hi_tr.sum() < 30 or lo_tr.sum() < 30:
                continue
            direction = 1.0 if (res_tr[hi_tr].mean() - res_tr[lo_tr].mean()) > 0 else -1.0
            ev = pd.to_numeric(te[feat], errors="coerce").to_numpy(float)
            sel = ((ev > cut) if direction > 0 else (ev <= cut)) & np.isfinite(ev) & band_m
            if sel.sum() < MIN_CELL_N:
                continue
            ysel = te["y"].to_numpy(float)[sel]
            fair_sel = te["fair"].to_numpy(float)[sel]
            resid = ysel - fair_sel
            boot = cluster_boot_mean_resid(resid, te["gid"].to_numpy()[sel],
                                           B=B_BOOT, seed=next_seed())
            if boot is None:
                continue
            crec = {
                "family": "creative_t2735u",
                "test_id": f"CREATIVE|{fname}|{feat}",
                "fold": fname, "variant": "T2735U_UNIVARIATE", "band": "all_35_65",
                "feature": feat, "metric": "mean_resid_selected",
                "direction": direction, "cut_train": cut,
                "n": int(sel.sum()),
                "n_games": int(pd.Series(te["gid"].to_numpy()[sel]).nunique()),
                "delta": boot["point"], "ci_gid": boot["ci"], "p_gid": boot["p"],
                "ci_date": None, "p_date": None, "p_cons": boot["p"],
                "pass_ci": bool(boot["ci"][0] > 0 and boot["point"] > 0),
            }
            creative_results.append(crec)
            TESTS.append(crec)

    # ---------------- QB ATTD outcome-only diagnostic (no market baseline)
    log("full-history model -> Dec-2026 week-16 real Kalshi ask panel ...")
    attd_diag = {}
    try:
        # use PBP + context feature set (line features absent -> NaN, auto-dropped by imputer)
        attd_feats = list(dict.fromkeys([
            "team_spread", "team_implied_total", "abs_spread", "total_line",
            "home_flag", "div_game", "dome", "wind_mph", "temp_f",
        ] + PBP_FEATS))
        for fold in FOLDS:
            fname = fold["name"]
            tr = attd[attd["season"].isin(fold["train"])].copy()
            te = attd[attd["season"].isin(fold["test"])].copy()
            assert set(tr["gid"]).isdisjoint(set(te["gid"]))
            ytr = tr["y_td"].to_numpy(float)
            yte = te["y_td"].to_numpy(float)
            base = float(ytr.mean()) if len(ytr) else float("nan")
            feats = [c for c in attd_feats if c in tr.columns and c in te.columns]
            Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            Xte = te[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            # zero offset logistic on PBP/context features
            p_te, ok, l2_sel, ll_va = fit_logit_offset_cv(
                Xtr, ytr, np.zeros(len(tr)), tr["date"].to_numpy(), Xte,
                np.zeros(len(te)))
            p_base_te = np.full(len(te), base)
            bg = cluster_boot_loss(yte, p_te, p_base_te,
                                   te["gid"].to_numpy(), B=B_BOOT, seed=next_seed())
            bd = cluster_boot_loss(yte, p_te, p_base_te,
                                   te["date"].to_numpy(), B=B_BOOT, seed=next_seed())
            entry = {
                "fold": fname, "train_seasons": fold["train"], "test_seasons": fold["test"],
                "n": int(len(te)), "n_games": int(te["gid"].nunique()),
                "hit_rate": float(yte.mean()) if len(yte) else None,
                "train_base_rate": base,
                "base_brier": float(np.mean((p_base_te - yte) ** 2)) if len(yte) else None,
                "model_brier": float(np.mean((p_te - yte) ** 2)) if len(yte) else None,
                "delta_brier_model_minus_base": (bg or {}).get("brier", {}).get("point")
                if isinstance((bg or {}).get("brier"), dict) else None,
                "delta_brier_ci_gid": (bg or {}).get("brier", {}).get("ci")
                if isinstance((bg or {}).get("brier"), dict) else None,
                "delta_brier_ci_date": (bd or {}).get("brier", {}).get("ci")
                if isinstance((bd or {}).get("brier"), dict) else None,
                "delta_logloss_model_minus_base": (bg or {}).get("logloss", {}).get("point")
                if isinstance((bg or {}).get("logloss"), dict) else None,
                "delta_logloss_ci_gid": (bg or {}).get("logloss", {}).get("ci")
                if isinstance((bg or {}).get("logloss"), dict) else None,
                "l2_selected": l2_sel, "n_features": len(feats),
                "gate_eligible": False,
                "reason": "no real-vig/Kalshi ATTD market baseline (B1_market_close unavailable)",
            }
            attd_diag[fname] = entry
        attd_diag["note"] = (
            "QB ATTD outcome-only diagnostic vs train base rate; NOT a market-qualified "
            "EDGE/DEPLOYABLE cell because zero real-vig ATTD rows exist in allowed inputs.")
    except Exception as e:
        attd_diag["error"] = f"{type(e).__name__}: {e}"
        log(f"ATTD diagnostic error: {attd_diag['error']}")

    # ---------------- F3 model (all 2023-2025 history)
    log("full-history rush model -> Dec-2026 week-16 real Kalshi ask panel ...")
    feats = [c for c in VARIANT_FEATS["FULL_T2735U"] if c in hist.columns and c in f3.columns]
    Xh = hist[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xf3 = f3[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    yh = hist["y"].to_numpy(float)
    off_h = logit(hist["fair"].to_numpy(float))
    off_f3 = logit(np.clip(f3["ask"].to_numpy(float), 0.02, 0.98))
    p_f3, _, l2_f3, ll_f3 = fit_logit_offset_cv(
        Xh, yh, off_h, hist["date"].to_numpy(), Xf3, off_f3)
    model_tuning["F3|FULL_T2735U"] = {
        "l2_selected": l2_f3, "val_logloss": ll_f3, "n_features": len(feats),
        "n_rows_train": int(len(hist)), "n_rows_f3": int(len(f3)),
    }
    f3["p_model"] = p_f3
    f3["fee_taker"] = kalshi_fee(f3["ask"].to_numpy(float), TAKER)
    f3["ev_post"] = f3["p_model"] - f3["ask"] - f3["fee_taker"]
    f3["edge"] = f3["p_model"] - f3["ask"]
    f3_price = {}
    for bname, _, _ in BANDS:
        m = band_mask(f3, bname)
        x = f3[m]
        evp = x[x["ev_post"] > 0]
        f3_price[bname] = {
            "n": int(len(x)), "games": int(x["gid"].nunique()) if len(x) else 0,
            "et_dates": int(x["date"].nunique()) if len(x) else 0,
            "mean_ask": float(x["ask"].mean()) if len(x) else None,
            "mean_model_p": float(x["p_model"].mean()) if len(x) else None,
            "mean_edge": float(x["edge"].mean()) if len(x) else None,
            "mean_ev_post_fee": float(x["ev_post"].mean()) if len(x) else None,
            "n_ev_positive": int(len(evp)),
            "n_games_ev_positive": int(evp["gid"].nunique()) if len(evp) else 0,
            "n_dates_ev_positive": int(evp["date"].nunique()) if len(evp) else 0,
        }
    settled = f3[f3["y"].notna()].copy()
    f3_settled = {
        "n": int(len(settled)), "games": int(settled["gid"].nunique()) if len(settled) else 0,
        "et_dates": int(settled["date"].nunique()) if len(settled) else 0,
    }
    if len(settled) > 0:
        ys = settled["y"].to_numpy(float)
        pa = np.clip(settled["ask"].to_numpy(float), 1e-6, 1 - 1e-6)
        pm = np.clip(settled["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
        eps = 1e-9
        cost = settled["ask"].to_numpy(float) + settled["fee_taker"].to_numpy(float)
        f3_settled.update({
            "brier_model": float(np.mean((pm - ys) ** 2)),
            "brier_market_ask": float(np.mean((pa - ys) ** 2)),
            "log_loss_model": float(np.mean(-(ys * np.log(pm + eps) + (1 - ys) * np.log(1 - pm + eps)))),
            "log_loss_market_ask": float(np.mean(-(ys * np.log(pa + eps) + (1 - ys) * np.log(1 - pa + eps)))),
            "hit_rate": float(ys.mean()),
            "roi_post_fee_all_yes": float(np.mean((ys - cost) / np.maximum(cost, 1e-6))),
            "n_ev_positive": int((settled["ev_post"] > 0).sum()),
        })
        if (settled["ev_post"] > 0).any():
            es = settled[settled["ev_post"] > 0]
            ye = es["y"].to_numpy(float)
            ce = es["ask"].to_numpy(float) + es["fee_taker"].to_numpy(float)
            f3_settled["n_selected_ev_positive"] = int(len(es))
            f3_settled["roi_post_fee_selected"] = float(np.mean((ye - ce) / np.maximum(ce, 1e-6)))
    f3_taker_pass = False
    f3_taker_reason = (
        "quote_time_log and results.jsonl contain zero settled KXNFL player-prop legs "
        "(KXNFLRSHYDS/KXNFLTD) over 15+ ET dates; quote_time_log has only KXNFLSPREAD/"
        "KXNFLTOTAL/KXNFLGAME and results.jsonl has 0 settled KXNFL rows. Derived "
        "week-16 real-ask panel covers 16 games / 5 ET dates and only 1 settled game / "
        "1 ET date, below the 15-date ROI gate.")
    log(f"F3 pricing: {f3_price}; settled n={f3_settled.get('n')}")

    # ---------------- maker diagnostic
    shadow_maker = run_shadow_maker()

    # ---------------- multiplicity over all formal tests
    log("applying BH/Holm multiplicity over all formal tests ...")
    pvals = np.array([t.get("p_cons") if t.get("p_cons") is not None else np.nan
                      for t in TESTS], dtype=float)
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for i, t in enumerate(TESTS):
        t["q_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        t["q_holm"] = float(q_holm[i]) if np.isfinite(q_holm[i]) else None
    n_bh_pass = int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05))
    n_holm_pass = int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05))

    # hist score pass: both F1 & F2, both metrics, both cluster CI<0, BH q<=0.05
    hist_checks = {}
    for v in VARIANTS:
        for bname, _, _ in BANDS:
            checks = {}
            all_pass = True
            any_cell = False
            for fname in ["F1", "F2"]:
                for metric in ["brier", "logloss"]:
                    rec = next((t for t in hist_results
                                if t.get("family") == "hist_score"
                                and t.get("fold") == fname and t.get("variant") == v
                                and t.get("band") == bname and t.get("metric") == metric), None)
                    if rec is None:
                        checks[f"{fname}_{metric}"] = {"pass": False, "reason": "not_estimable"}
                        all_pass = False
                        continue
                    any_cell = True
                    ok = bool(rec.get("pass_ci") and rec.get("q_bh") is not None
                              and rec["q_bh"] <= 0.05 and rec["delta"] < 0)
                    checks[f"{fname}_{metric}"] = {
                        "n": rec["n"], "delta": rec["delta"],
                        "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                        "q_bh": rec["q_bh"], "pass": ok}
                    if not ok:
                        all_pass = False
            matched = bool(all_pass and any_cell)
            hist_checks[f"{v}|{bname}"] = {"matched": matched, "checks": checks}

    hist_score_pass = any(v["matched"] for v in hist_checks.values())
    maker_as_pass = False
    maker_roi_pass = False
    f3_roi_pass = bool(f3_taker_pass)
    edge = bool(hist_score_pass and (f3_roi_pass or maker_roi_pass))
    deployable_fix = bool(hist_score_pass or maker_as_pass)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    log(f"verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable_fix} "
        f"hist_pass={hist_score_pass} tests={len(TESTS)} BH={n_bh_pass} Holm={n_holm_pass}")

    # ---------------- frozen evaluator + blind recompute (F2 primary variant)
    log("frozen_evaluator + blind_recompute on F2 FULL_T2735U primary OOS ...")
    te2 = fold_preds.get("F2", pd.DataFrame())
    if len(te2):
        prim = te2[band_mask(te2, "all_35_65")].copy()
        prim["p_model"] = te2.loc[prim.index, "p_FULL_T2735U"]
        frozen_sum = run_frozen_eval(prim, "F2_FULL_T2735U_PRIMARY_35_65")
    else:
        frozen_sum = {"variant_id": "F2_FULL_T2735U_PRIMARY_35_65",
                      "metrics": {}, "blind_result": "not_run"}
    blind_result = frozen_sum.get("blind_result", "not_run")

    # ---------------- best hist cell summaries
    hist_valid = [t for t in hist_results if t.get("family") == "hist_score"]
    best_hist = None
    for t in hist_valid:
        if best_hist is None or t["delta"] < best_hist["delta"]:
            best_hist = t
    best_creative = None
    for t in creative_results:
        if best_creative is None or t["delta"] > best_creative["delta"]:
            best_creative = t

    # ---------------- assemble result JSON
    result = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": f"{STEM}.py",
        "bootstrap_B": B_BOOT,
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_main_only": True,
            "fs_parlay_legs_rows_used": 0,
            "et_slate_date_joins": True,
            "nov28_29_excluded": True,
            "f3_full_quote_time_log_results_gate": coverage["full_f3_coverage_gate"],
            "f3_nfl_prop_series_in_quote_time_log": coverage["quote_time_log"]["nfl_player_prop_legs"],
            "maker_claim_requires_fill_sim": True,
            "maker_fill_sim_run": True,
            "live_wiring": False,
            "attd_market_available": False,
            "attd_not_gate_eligible": True,
        },
        "coverage": {
            "historical": hist_cov,
            "attd_historical": attd_cov,
            "f3_panel": f3_cov_panel,
            "f3_quote_time_log_results": coverage,
            "f3_nfl_player_prop_real_ask_limit": (
                "quote_time_log has KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL only (0 NFL "
                "player-prop legs); results.jsonl has 0 settled KXNFL rows. Dec-2026 "
                "NFL QB rushing-yards real Kalshi asks come from derived week-16 rows "
                "(16 games, 5 ET dates, 1 settled). No Dec-2026 ATTD asks exist in "
                "the allowed derived inputs."),
        },
        "features": {
            "variants": {k: v for k, v in VARIANT_FEATS.items()},
            "pbp_creative_t2735u": PBP_FEATS,
            "pbp_man_zone_source": ("pbp_participation_2023_2025 defense_man_zone_type/"
                                    "defense_coverage_type/number_of_pass_rushers/was_pressure, "
                                    "strictly prior 5 team games"),
            "pbp_2026_defense_fallback": ("2025 late-season last-5 team defensive coverage/"
                                          "blitz rates (no participation file for 2026)"),
            "pbp_opp_qb_rush_allowed_source": ("PBP 2023-2026 opponent QB rushing yards/"
                                               "attempts/scrambles/designed rushes allowed, "
                                               "strictly prior 5 team games"),
        },
        "hist_results": hist_results,
        "creative_t2735u_results": creative_results,
        "model_tuning": model_tuning,
        "attd_diagnostic_not_gate_eligible": attd_diag,
        "f3_pricing_diagnostic": f3_price,
        "f3_settled_diagnostic": f3_settled,
        "f3_taker_pass": f3_taker_pass,
        "f3_taker_reason": f3_taker_reason,
        "shadow_maker": shadow_maker,
        "frozen_eval": frozen_sum,
        "frozen_eval_claim": {k: frozen_sum.get("metrics", {}).get(k) for k in
                              ["n", "brier_model", "brier_market", "brier_skill_vs_market",
                               "log_loss", "log_loss_market", "roi_post_fee", "roi_pre_fee",
                               "hit_rate", "ece_10bin"]
                              if frozen_sum.get("metrics", {}).get(k) is not None},
        "blind_recompute": {"result": blind_result,
                            "n_recomputed": frozen_sum.get("blind_n_recomputed")},
        "multiplicity": {
            "n_formal_tests": len(TESTS),
            "n_bh_q_le_05": n_bh_pass,
            "n_holm_q_le_05": n_holm_pass,
            "families": {f: int(sum(1 for t in TESTS if t.get("family") == f))
                         for f in sorted(set(t.get("family") for t in TESTS))},
        },
        "gates": {
            "hist_score_pass": hist_score_pass,
            "hist_checks": hist_checks,
            "f3_roi_pass": f3_roi_pass,
            "maker_roi_pass": maker_roi_pass,
            "maker_as_pass": maker_as_pass,
            "attd_gate_eligible": False,
            "attd_b1_market_available": False,
            "EDGE": edge,
            "DEPLOYABLE_FIX": deployable_fix,
            "best_hist_cell": best_hist,
        },
        "verdict": verdict,
    }

    # ---------------- markdown report
    L = []
    A = L.append
    A(f"# FBQ-521: NFL QB Rushing Yards YES & QB ATTD Hidden Locks vs High-Blitz / Man-Coverage Defenses")
    A("")
    A(f"Generated: {result['generated_utc']} (UTC). Research only. Zero live wiring, zero bets/API calls, zero SQLite opened.")
    A("")
    A("## Bottom line")
    A(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}).")
    A(f"- F1/F2 OOS beat B1_market_close (QB rushing yards YES) pass: {hist_score_pass}. "
      f"F3 real-ask taker ROI pass: {f3_roi_pass}. Maker ROI pass: {maker_roi_pass}; maker |Delta_AS| pass: {maker_as_pass}.")
    A(f"- QB ATTD YES: no real-vig or real Kalshi ATTD market exists in the allowed inputs; "
      f"ATTD is reported as an outcome-only diagnostic and is NOT gate-eligible "
      f"(attd_gate_eligible=False, attd_b1_market_available=False).")
    A(f"- Formal tests={len(TESTS)} (BH q<=0.05: {n_bh_pass}; Holm q<=0.05: {n_holm_pass}); "
      f"B={B_BOOT} game- and ET-date-clustered bootstrap; zero translated_main_fair rows used.")
    A("")
    A("## 1. Data, fixed split, and guardrails")
    A(f"- Historical QB rushing-yards panel: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`, "
      f"market=player_rush_yds, is_qb=1, real-vig book contract rows, 2023-2025. "
      f"Rows loaded={hist_cov['rows_loaded']:,}; after real-vig/invalid filter={hist_cov['rows_after_realvig_filter']:,} "
      f"(dropped={hist_cov['dropped_vig_or_invalid']:,}); games={hist_cov['games']}; ET dates={hist_cov['dates']}; "
      f"players={hist_cov['players']}; modal main-line rows={hist_cov['modal_rows']}.")
    A(f"- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; "
      f"spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0.")
    A(f"- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
      f"zero gid overlap; strict chronological date order asserted.")
    A(f"- Bands (YES over ask 35-65c): all alt+main rows (`all_35_65`: "
      f"{hist_cov['bands']['all_35_65']['n']:,} rows) and main modal line only "
      f"(`modal_35_65`: {hist_cov['bands']['modal_35_65']['n']:,} rows). "
      f"High bands are absent (65-80c n={hist_cov['high_band_65_80']}; 75-89c n={hist_cov['high_band_75_89']}).")
    A(f"- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): "
      f"quote_time_log rows={coverage['quote_time_log']['rows']:,}, unique legs={coverage['quote_time_log']['unique_legs']:,}, "
      f"ET dates={coverage['quote_time_log']['et_dates']} ({coverage['quote_time_log']['date_min']}..{coverage['quote_time_log']['date_max']}); "
      f"results.jsonl settled binary={coverage['results_jsonl']['n_settled_binary']:,}; Nov 28-29 excluded rows="
      f"{coverage['quote_time_log']['nov28_29_rows']}; full coverage gate={coverage['full_f3_coverage_gate']}.")
    A(f"- NFL prop limitation (honest): quote_time_log has 0 NFL player-prop legs "
      f"(series: {coverage['quote_time_log']['nfl_series_breakdown']}); results.jsonl has 0 settled KXNFL rows. "
      f"Dec-2026 NFL QB rushing-yards real Kalshi asks are therefore taken from derived 2026 week-16 rows "
      f"({f3_cov_panel['games']} games, {f3_cov_panel['et_dates']} ET dates, {f3_cov_panel['rows_spread_ok']} rows after spread<=0.05; "
      f"settled rows={f3_cov_panel['settled_rows']} in {f3_cov_panel['settled_games']} game(s)).")
    A(f"- QB ATTD limitation: historical ATTD outcome panel rows={attd_cov['rows_qb_played']} QB-games "
      f"(2023-2025 REG, DNP excluded, base rate={fmt(attd_cov['hit_rate_attd'],4)}); "
      f"real-vig ATTD market rows=0 in allowed derived panel and 0 settled/quote KXNFLTD rows in "
      f"quote_time_log and results.jsonl. B1_market_close is not computable for ATTD.")
    A("")
    A("## 2. Causal features and creative t2735u PBP variables")
    A("- Clean strictly-lagged features: QB carries/rushing yards/EPA (last/ewm5/ewm10/ma3), snap share, "
      "red-zone and inside-5 carries, team pass/dropback rates, opponent pressure/blitz/stacked-box/EPA, "
      "physicality trench/light-box matchups, spread/implied-total/weather/rest context.")
    A("- Creative PBP/DuckDB features (t2735u) built strictly pre-tip from local play-by-play 2023-2026 and "
      "participation 2023-2025 (prior-5 game rolling, shifted by game): QB scramble rate and scramble yards, "
      "QB designed-rush share/rate and designed yards, QB rush attempts/yards/ypc/TD/first-down/EPA, "
      "opponent man/zone/cover1/cover3/cover2 rates, opponent blitz/pressure rates from "
      "number_of_pass_rushers>=5 and was_pressure, opponent stacked/light box rates, opponent QB rushing "
      "yards/attempts/ypc/scramble/designed/TD allowed, team QB-rush share and trailing-script pass rate, "
      "and interactions (scramble x man, designed x blitz, rush x light box, scramble x QB-rush-allowed, "
      "mobile x implied total, designed x spread, scramble x pressure, underdog x QB rush, designed x man).")
    A(f"- Variants: {', '.join(VARIANTS)}. All use logit(B1_market_close) offset + L2 logistic "
      f"(train-only chronological last-20%-date CV for L2), fit fold-train only.")
    A("")
    A("## 3. F1/F2 OOS vs B1_market_close (real-vig closing/consensus_main), QB rushing yards YES")
    A("| fold | variant | band | metric | n | delta (model-market) | CI_gid | CI_date | q_BH | pass |")
    A("|---|---|---|---|---:|---:|---|---|---:|---|")
    def ci_s(ci):
        if not ci or len(ci) != 2:
            return "-"
        return f"[{fmt(ci[0],5)}, {fmt(ci[1],5)}]"
    for t in sorted(hist_results, key=lambda z: (z.get("fold", ""), z.get("variant", ""),
                                                 z.get("band", ""), z.get("metric", ""),
                                                 -z.get("n", 0))):
        if t.get("family") != "hist_score":
            continue
        A(f"| {t['fold']} | {t['variant']} | {t['band']} | {t['metric']} | {t['n']} | "
          f"{fmt(t['delta'],5)} | {ci_s(t.get('ci_gid'))} | {ci_s(t.get('ci_date'))} | "
          f"{fmt(t.get('q_bh'),3)} | {t.get('pass_ci') and (t.get('q_bh') or 1) <= 0.05} |")
    A("")
    A(f"- Best F1/F2 cell: {best_hist.get('test_id') if best_hist else '-'} "
      f"(n={best_hist.get('n') if best_hist else '-'}, delta={fmt(best_hist.get('delta') if best_hist else None,5)}, "
      f"q_BH={fmt(best_hist.get('q_bh') if best_hist else None,3)}).")
    A(f"- Hist score gate (both F1 & F2, Brier & log-loss, both clustered CIs < 0, BH q<=0.05): {hist_score_pass}.")
    A(f"- Creative t2735u univariate WF tests: {len(creative_results)} cells; best cell="
      f"{best_creative.get('test_id') if best_creative else '-'} "
      f"(n={best_creative.get('n') if best_creative else '-'}, mean_resid="
      f"{fmt(best_creative.get('delta') if best_creative else None,5)}, "
      f"q_BH={fmt(best_creative.get('q_bh') if best_creative else None,3)}).")
    A("")
    A("## 4. QB ATTD YES diagnostic (no market baseline available)")
    for fname in ["F1", "F2"]:
        e = attd_diag.get(fname, {})
        if not e:
            continue
        A(f"- {fname} outcome-only model vs train base rate: n={e.get('n')}, games={e.get('n_games')}, "
          f"hit_rate={fmt(e.get('hit_rate'))}, base_rate={fmt(e.get('train_base_rate'))}, "
          f"base_brier={fmt(e.get('base_brier'))}, model_brier={fmt(e.get('model_brier'))}, "
          f"delta_brier={fmt(e.get('delta_brier_model_minus_base'),5)} "
          f"CI_gid={ci_s(e.get('delta_brier_ci_gid'))} CI_date={ci_s(e.get('delta_brier_ci_date'))}; "
          f"delta_logloss={fmt(e.get('delta_logloss_model_minus_base'),5)} "
          f"CI_gid={ci_s(e.get('delta_logloss_ci_gid'))}.")
    if attd_diag.get("error"):
        A(f"- ATTD diagnostic error: {attd_diag['error']}.")
    A(f"- {attd_diag.get('note', '')}")
    A("")
    A("## 5. F3 Dec-2026 real Kalshi asks and gate")
    A(f"- Derived week-16 QB rushing-yards real-ask panel: games={f3_cov_panel['games']}, "
      f"ET dates={f3_cov_panel['et_dates']} ({f3_cov_panel['date_min']}..{f3_cov_panel['date_max']}), "
      f"rows_spread_ok={f3_cov_panel['rows_spread_ok']}, settled_rows={f3_cov_panel['settled_rows']}, "
      f"settled_games={f3_cov_panel['settled_games']}, settled_et_dates={f3_cov_panel['settled_et_dates']}.")
    for bname, _, _ in BANDS:
        pdg = f3_price.get(bname, {})
        A(f"- Pricing diagnostic {bname}: n={pdg.get('n')}, games={pdg.get('games')}, ET dates={pdg.get('et_dates')}, "
          f"mean_ask={fmt(pdg.get('mean_ask'))}, mean_model_p={fmt(pdg.get('mean_model_p'))}, "
          f"mean_edge={fmt(pdg.get('mean_edge'),5)}, mean_ev_post_fee={fmt(pdg.get('mean_ev_post_fee'),5)}, "
          f"n_ev_positive={pdg.get('n_ev_positive')} (games={pdg.get('n_games_ev_positive')}, dates={pdg.get('n_dates_ev_positive')}).")
    if f3_settled.get("n", 0) > 0:
        A(f"- Settled subset diagnostic (n={f3_settled.get('n')}, {f3_settled.get('games')} game, "
          f"{f3_settled.get('et_dates')} ET date): Brier model={fmt(f3_settled.get('brier_model'),5)} "
          f"vs real ask={fmt(f3_settled.get('brier_market_ask'),5)}, "
          f"log-loss model={fmt(f3_settled.get('log_loss_model'),5)} "
          f"vs ask={fmt(f3_settled.get('log_loss_market_ask'),5)}, "
          f"hit_rate={fmt(f3_settled.get('hit_rate'),4)}, "
          f"taker ROI post fee (all YES)={fmt(f3_settled.get('roi_post_fee_all_yes'),4,True)}.")
    A(f"- F3 real-ask taker ROI gate on 15+ ET dates: pass={f3_roi_pass} ({f3_taker_reason}) "
      f"EDGE cannot be certified without settled 15+ ET-date real asks.")
    A("")
    A("## 6. Maker fill-conditional simulation (CoS-064 Guardrail 3)")
    A(f"- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: rows={shadow_maker.get('shadow_rows')}, "
      f"ET dates={shadow_maker.get('shadow_dates')} (<15), sports={shadow_maker.get('shadow_sports')}, "
      f"NFL prop rows={shadow_maker.get('shadow_nfl_rows')}.")
    for k, v in (shadow_maker.get("cells_diagnostic") or {}).items():
        A(f"- Shadow diagnostic {k}: n={v.get('n')}, n_fill={v.get('n_fill')}, "
          f"fill_rate={fmt(v.get('fill_rate'))}, adverse_vs_all={fmt(v.get('adverse_vs_all'),5)}, "
          f"ROI_fill_ceil={fmt(v.get('roi_fill_ceil'),4,True)}.")
    A("- No maker-ROI claim: shadow sim covers 10 ET dates (<15) and 0 NFL prop rows; "
      "quote_time_log has no NFL prop quotes.")
    A("")
    A("## 7. Multiplicity, frozen evaluator, blind recompute")
    A(f"- Formal tests={len(TESTS)}; BH q<=0.05={n_bh_pass}; Holm q<=0.05={n_holm_pass}; "
      f"families={result['multiplicity']['families']}.")
    fm = frozen_sum.get("metrics", {})
    A(f"- frozen_evaluator on F2 FULL_T2735U primary 35-65c OOS: n={fm.get('n')}, "
      f"brier_model={fmt(fm.get('brier_model'),5)}, brier_market={fmt(fm.get('brier_market'),5)}, "
      f"brier_skill_vs_market={fmt(fm.get('brier_skill_vs_market'),5)}, "
      f"log_loss={fmt(fm.get('log_loss'),5)}, ece_10bin={fmt(fm.get('ece_10bin'),5)}, "
      f"roi_post_fee={fmt(fm.get('roi_post_fee'),4)}.")
    A(f"- blind_recompute result={blind_result} (n_recomputed={frozen_sum.get('blind_n_recomputed', '-')}); "
      f"temp prediction CSV/claims deleted after evaluation.")
    A("")
    A("## 8. Why it missed / Next hypothesis")
    A("- Why it missed: the real-vig closing/consensus main line already embeds QB mobility, "
      "designed rushing, game script and opponent coverage/blitz; the causal PBP scramble-rush "
      "and man/blitz features did not deliver a clustered out-of-sample Brier/log-loss improvement "
      "that survives BH q<=0.05 on both folds. High-ask YES bands are absent in historical QB "
      "rushing-yards book rows (65-80c n=10, 75-89c n=0), and Dec-2026 NFL QB rushing-yards real "
      "Kalshi asks cover only 5 ET dates with 1 settled game (well below the 15-date gate). "
      "QB ATTD has no real-vig or real Kalshi ATTD market in the allowed inputs, so it cannot be "
      "tested vs B1_market_close.")
    A("- Next hypothesis: add pregame official injury/roster and coordinator/personnel news "
      "(timestamped before kickoff) that changes QB designed-run usage vs man/blitz looks, and "
      "re-test only on settled multi-date real Kalshi NFL QB rush/ATTD asks once 15+ ET dates accumulate.")
    A("")
    A("## Guardrails & artifacts")
    A("- All inputs read-only derived parquet/csv only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.")
    A("- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, "
      "spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; temp prediction dumps deleted.")
    write_json(OUT_JSON, result)
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")

    # ---------------- verify + MASTER_FINDINGS append
    vrc = None
    try:
        vr = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON)],
                            capture_output=True, text=True)
        vrc = vr.returncode
        log(f"verify_study_evidence rc={vrc} {(vr.stdout or vr.stderr).strip()[-400:]}")
    except Exception as e:
        log(f"verify error: {e}")
    if vrc == 0 and blind_result == "PROMOTE_OK":
        lines = [
            f"## FBQ-521 verified summary (2026-12-25)",
            f"1. **FBQ-521 NFL QB rushing-yards YES & QB ATTD vs blitz/man coverage: verdict={verdict}** "
            f"(EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(TESTS)}, BH q<=0.05={n_bh_pass}, "
            f"Holm q<=0.05={n_holm_pass}; B={B_BOOT} gid/ET-date cluster bootstrap; F3 full coverage gate="
            f"{coverage['full_f3_coverage_gate']}).",
            f"2. **Coverage/guardrails:** historical QB rush-yards real-vig book rows={hist_cov['rows_after_realvig_filter']:,} "
            f"games={hist_cov['games']}, F1 2023->2024 and F2 2023-24->2025 zero gid overlap; QB ATTD outcome panel "
            f"rows={attd_cov['rows_qb_played']} but 0 real-vig/Kalshi ATTD market rows -> not gate-eligible; "
            f"translated_main_fair used=0; ET slate_date joins, Nov 28-29 excluded; quote_time_log legs="
            f"{coverage['quote_time_log']['unique_legs']:,} over {coverage['quote_time_log']['et_dates']} ET dates, "
            f"results.jsonl settled={coverage['results_jsonl']['n_settled_binary']:,}; quote_time_log has 0 NFL "
            f"player-prop legs and results.jsonl 0 settled KXNFL rows.",
            f"3. **F1/F2 OOS vs B1_market_close (real-vig consensus_main):** hist_score_pass={hist_score_pass}; "
            f"best cell={best_hist.get('test_id') if best_hist else '-'} n={best_hist.get('n') if best_hist else '-'} "
            f"delta={fmt(best_hist.get('delta') if best_hist else None,5)} q_BH={fmt(best_hist.get('q_bh') if best_hist else None,3)}; "
            f"creative t2735u PBP features built strictly prior-5 games (QB scramble rate, designed rush share, "
            f"opponent QB rush allowed, blitz/man/cover rates) gave {len(creative_results)} WF univariate cells.",
            f"4. **F3 Dec-2026 real Kalshi asks & maker:** derived week-16 QB rush panel rows={f3_cov_panel['rows_spread_ok']} / "
            f"{f3_cov_panel['games']} games / {f3_cov_panel['et_dates']} ET dates (settled rows={f3_cov_panel['settled_rows']}, "
            f"{f3_cov_panel['settled_games']} game); f3_roi_pass={f3_roi_pass}; QB ATTD F3 real-ask rows=0; "
            f"shadow maker diagnostic ok={shadow_maker.get('ok')} ET dates={shadow_maker.get('shadow_dates')} (<15) "
            f"NFL prop rows={shadow_maker.get('shadow_nfl_rows')} => no maker claim.",
            f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator+blind_recompute="
            f"{blind_result} (n={fm.get('n')}) with temp prediction dumps deleted; read-only derived parquet/csv only "
            f"(zero SQLite opened); no live wiring/API/secrets/bets/git commit/push.",
        ]
        text = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        pat = re.compile(r"\n?## FBQ-521 verified summary \(2026-12-25\)\n(?:[1-5]\.[^\n]*\n){5}")
        text = pat.sub("", text).rstrip() + "\n"
        tmp = str(MASTER) + ".fbq521.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text + "\n" + "\n".join(lines) + "\n")
        os.replace(tmp, MASTER)
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS append skipped (verify or blind_recompute did not pass)")

    # cleanup work dir (temp dumps only)
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log("done")


if __name__ == "__main__":
    main()
