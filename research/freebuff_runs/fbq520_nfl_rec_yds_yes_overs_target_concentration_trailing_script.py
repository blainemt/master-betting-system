#!/usr/bin/env python3
"""FBQ-520: NFL Receiving Yards YES Overs: WR/TE Target-Share Concentration x
Trailing-Script Pass Volume x Man-vs-Zone Coverage.

Research only. Zero live wiring, zero bets/API calls, no credential reads,
zero SQLite opened (derived parquet/csv only). All new files stay inside
research/freebuff_runs/.

Design
------
Historical F1/F2 (expanding walk-forward, full multi-season, zero gid overlap):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  Panel: research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
  market=player_reception_yds, WR/TE, real-vig book contract rows only
  (fair = de-vig consensus_main market_p; ask = 1/over_decimal; spread proxy
  ask-fair <= 0.05; actual/y valid). translated_main_fair rows used = 0.
  B1_market_close baseline = de-vig fair closing probability.
  Bands: YES over ask 35-65c and 75-89c.
  Models (all use logit(market close) offset + L2 logistic, fold-train only):
    TC, SCRIPT, COV, FULL, T2735U (creative PBP), FULL_T2735U.
  Formal tests: model vs B1_market_close delta Brier / log-loss, B=2000
  game- (gid) and ET-date-clustered bootstrap, BH + Holm across all formal
  tests (including t2735u univariate WF creative candidate variables).

F3 (Dec-2026 real Kalshi asks):
  Coverage audit on full quote_time_log (15+ ET slate dates, 23k+ legs) +
  forward_tracker results.jsonl, ET slate_date conversion, Nov 28-29 excluded.
  Local quote_time_log/results contain ZERO NFL player-prop series/settlements
  (only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL), so the Dec-2026 NFL receiving-yards
  real-ask panel is taken from the derived 2026 Kalshi rows in the clean
  parquet (week-16 KXNFLRECYDS, real yes/no bid/ask, spread<=0.05, ET dates
  Dec 24-28, 16 games). Only 1 game (HOU-PHI) is settled at run time; 15 games
  are ungraded. F3 taker ROI on 15+ ET dates is therefore NOT testable and the
  F3 ROI gate is False. Pricing diagnostic (model vs real ask, exact ceil fee)
  and settled-subset scoring are reported, not claimed as edge.

Maker (CoS-064 Guardrail 3):
  maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (10 ET dates < 15,
  zero NFL prop rows) is diagnostic only; no maker-ROI claim is made.

Outputs:
  fbq520_nfl_rec_yds_yes_overs_target_concentration_trailing_script.json
  fbq520_nfl_rec_yds_yes_overs_target_concentration_trailing_script.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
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

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize

T0 = time.time()
STUDY = "FBQ-520"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq520_nfl_rec_yds_yes_overs_target_concentration_trailing_script"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq520_work"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
PBP_RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
WEEK_2026 = ROOT / "data/raw/nfl_week_2026.csv"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5202026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 50
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": [2023], "test": [2024]},
    {"name": "F2", "train": [2023, 2024], "test": [2025]},
]
BANDS = [("35_65", 0.35, 0.65), ("75_89", 0.75, 0.89)]
VARIANTS = ["TC", "SCRIPT", "COV", "FULL", "T2735U", "FULL_T2735U"]

# ------------------------------------------------------------------ feature sets
BASE_FEATS = ["line", "line_minus_ewm5", "log_line"]
CLEAN_TC = [
    "targets_ewm5", "targets_ewm10", "targets_ma3", "targets_last",
    "target_share_ewm5", "target_share_ewm10", "target_share_ma3", "target_share_last",
    "air_yards_share_ewm5", "air_yards_share_ewm10", "air_yards_share_ma3",
    "wopr_ewm5", "wopr_ewm10", "wopr_ma3",
    "route_part_clean_ewm5", "route_part_clean_ewm10", "route_part_clean_ma3",
    "route_participation_ewm5", "route_participation_ewm10",
    "snap_pct_ewm5", "offense_snaps_ewm5",
    "receiving_yards_ewm5", "receiving_yards_ewm10", "receiving_yards_ma3",
    "receptions_ewm5", "adot_ewm5", "adot_ewm10", "adot_ma3",
    "receiving_air_yards_ewm5", "receiving_air_yards_ma3",
    "tb_nfl_p_deep_tgt_share", "tb_nfl_p_short_tgt_share", "tb_nfl_p_contested_rate",
    "tb_nfl_p_yac_per_rec_prior", "tb_nfl_p_adot_prior",
    "ta_nfl_p_3rd4th_tgt_share", "ta_nfl_p_tgt_share_neutral",
    "ta_nfl_p_tgt_share_lead7", "ta_nfl_p_tgt_share_trail7", "ta_nfl_team_proe_prior6",
    "th_nfl_vac_tgt_prevg", "th_nfl_wr1_out_prevg", "th_nfl_vac_tgt_prevg_guarded",
    "th_nfl_lagged_targets_pg", "th_nfl_lagged_deep_tgt_rate", "th_nfl_lagged_adot",
    "th_nfl_lagged_rec25_rate", "th_nfl_rec_dud50_12", "th_nfl_rec_zero_rate12",
    "games_played_prior", "season_game_num",
]
CLEAN_SCRIPT = [
    "team_spread", "spread_line", "abs_spread", "team_implied_total", "total_line",
    "is_favorite", "team_pass_rate_ewm5", "team_pass_rate_ewm10",
    "team_pass_rate_pbp_ewm5", "team_pass_rate_week_ewm5", "team_pass_rate_week_last",
    "ta_nfl_team_proe_prior6", "th_nfl_team_pace_prior6", "th_nfl_opp_pace_prior6",
    "ta_nfl_p_tgt_share_trail7", "ta_nfl_p_tgt_share_lead7",
]
CLEAN_COV = [
    "tb_nfl_opp_pressure_rate", "tb_nfl_opp_blitz_rate", "tb_nfl_opp_sack_rate",
    "tb_nfl_opp_stacked_box_rate", "tb_nfl_opp_adot_allowed",
    "tb_nfl_opp_deep_allowed_rate", "tb_nfl_opp_yac_allowed", "tb_nfl_opp_avg_box",
    "tb_nfl_p_ngs_8box_prior", "tb_nfl_p_ngs_cush_prior", "tb_nfl_p_ngs_sep_prior",
    "phys_nfl_phys_wr_size_vs_opp_cb", "phys_nfl_phys_wr_vs_grabby_secondary",
    "phys_nfl_opp_dl_pressure_rate_prior", "phys_nfl_opp_blitz_rate_prior",
    "opp_def_pass_epa_per_play_ewm5", "opp_def_epa_per_play_ewm5",
]
CLEAN_CTX = [
    "home_flag", "dome", "wind_mph", "wind_ge15", "cold_le32", "div_game",
    "short_week", "long_rest", "player_rest_days", "team_rest", "is_wr", "is_te",
]
PBP_CONC = [
    "pbp_player_tgt_share_prior5", "pbp_player_tgt_conc_prior5",
    "pbp_player_adot_prior5", "pbp_player_deep_tgt_share_prior5",
    "pbp_player_yac_per_rec_prior5", "pbp_player_yprr_proxy_prior5",
    "pbp_team_top2_tgt_share_prior5", "pbp_team_tgt_hhi_prior5",
    "pbp_wr1_share_prior5", "pbp_teammate_out_boost",
]
PBP_SCRIPT = [
    "pbp_team_trail_pass_rate_prior5", "pbp_team_pass_rate_prior5",
    "pbp_team_plays_prior5", "pbp_underdog_x_trailpass",
]
PBP_COV = [
    "pbp_opp_man_rate_prior5", "pbp_opp_zone_rate_prior5",
    "pbp_opp_cover1_rate_prior5", "pbp_opp_cover3_rate_prior5",
    "pbp_opp_man_yds_per_pass_prior5", "pbp_opp_zone_yds_per_pass_prior5",
    "pbp_opp_deep_allowed_man_prior5", "pbp_opp_man_x_adot", "pbp_opp_zone_x_yprr",
]
PBP_FEATS = PBP_CONC + PBP_SCRIPT + PBP_COV

VARIANT_FEATS = {
    "TC": BASE_FEATS + CLEAN_TC + PBP_CONC,
    "SCRIPT": BASE_FEATS + CLEAN_SCRIPT + PBP_SCRIPT,
    "COV": BASE_FEATS + CLEAN_COV + PBP_COV,
    "FULL": BASE_FEATS + CLEAN_TC + CLEAN_SCRIPT + CLEAN_COV + CLEAN_CTX,
    "T2735U": BASE_FEATS + PBP_FEATS,
    "FULL_T2735U": BASE_FEATS + CLEAN_TC + CLEAN_SCRIPT + CLEAN_COV + CLEAN_CTX + PBP_FEATS,
}
for k in VARIANT_FEATS:
    VARIANT_FEATS[k] = list(dict.fromkeys(VARIANT_FEATS[k]))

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
    out[ok] = adj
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
    den = cnt[idx].sum(1)
    den = np.maximum(den, 1.0)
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


def build_pbp_features(pid_pos):
    log("loading PBP play-by-play 2023-2026 + participation 2023-2025 ...")
    usecols = ["game_id", "play_id", "season", "week", "play_type", "pass", "qb_dropback",
               "air_yards", "yards_gained", "complete_pass", "receiver_id",
               "score_differential", "epa", "sack", "no_huddle", "xpass",
               "pass_oe", "posteam", "defteam"]
    frames = []
    for yr in [2023, 2024, 2025, 2026]:
        p = pd.read_csv(PBP_RAW / f"play_by_play_{yr}.csv.gz", usecols=usecols,
                        low_memory=False)
        frames.append(p)
    B = pd.concat(frames, ignore_index=True)
    B["receiver_id"] = B["receiver_id"].astype(str).where(B["receiver_id"].notna(), np.nan)
    B["air_yards"] = pd.to_numeric(B["air_yards"], errors="coerce")
    B["yards_gained"] = pd.to_numeric(B["yards_gained"], errors="coerce").fillna(0.0)
    B["score_differential"] = pd.to_numeric(B["score_differential"], errors="coerce")
    B["scrim"] = B["play_type"].isin(["pass", "run"]).astype(float)
    B["db"] = ((pd.to_numeric(B["qb_dropback"], errors="coerce") == 1)
               | (B["play_type"] == "pass")).astype(float)
    B["tr"] = (B["score_differential"] <= -7).astype(float)
    B["tr_play"] = B["tr"] * B["scrim"]
    B["tr_db"] = B["tr"] * B["db"]
    B["is_pass"] = (pd.to_numeric(B["pass"], errors="coerce") == 1).astype(float)
    B["deep"] = ((B["is_pass"] == 1) & (B["air_yards"] >= 20)).astype(float)
    B["no_hud"] = (pd.to_numeric(B["no_huddle"], errors="coerce") == 1).astype(float)
    B["epa"] = pd.to_numeric(B["epa"], errors="coerce")

    # ---- team offense game aggregates
    tg = B.groupby(["game_id", "season", "week", "posteam"], as_index=False).agg(
        defteam=("defteam", "first"),
        n_plays=("scrim", "sum"), dropbacks=("db", "sum"),
        trail_plays=("tr_play", "sum"), trail_dropbacks=("tr_db", "sum"),
        pass_att=("is_pass", "sum"), deep_att=("deep", "sum"),
        no_hud=("no_hud", "sum"), xpass_mean=("xpass", "mean"),
        pass_oe_mean=("pass_oe", "mean"), epa_sum=("epa", "sum"),
    )
    tg["pass_rate"] = tg["dropbacks"] / tg["n_plays"].clip(lower=1)
    tg["trail_pass_rate"] = np.where(tg["trail_plays"] > 0,
                                     tg["trail_dropbacks"] / tg["trail_plays"].clip(lower=1),
                                     np.nan)
    tg["deep_rate"] = tg["deep_att"] / tg["dropbacks"].clip(lower=1)
    tg["no_huddle_rate"] = tg["no_hud"] / tg["n_plays"].clip(lower=1)
    tg["plays"] = tg["n_plays"]
    team_cols_in = ["trail_pass_rate", "pass_rate", "plays", "deep_rate",
                    "no_huddle_rate", "xpass_mean", "pass_oe_mean"]
    tg = _roll_prior(tg, "posteam", team_cols_in, window=5)
    team_dropbacks = tg[["game_id", "posteam", "dropbacks"]].copy()
    team_game_base = tg[["game_id", "season", "week", "posteam"]].copy()
    tg = tg.rename(columns={
        "game_id": "gid", "posteam": "team",
        "trail_pass_rate": "pbp_team_trail_pass_rate_prior5",
        "pass_rate": "pbp_team_pass_rate_prior5",
        "plays": "pbp_team_plays_prior5",
        "deep_rate": "pbp_team_deep_rate_prior5",
        "no_huddle_rate": "pbp_team_nohuddle_rate_prior5",
    })
    team_hist = tg[["gid", "team", "pbp_team_trail_pass_rate_prior5",
                    "pbp_team_pass_rate_prior5", "pbp_team_plays_prior5",
                    "pbp_team_deep_rate_prior5", "pbp_team_nohuddle_rate_prior5"]].copy()
    team_latest = _tail_mean_2026(tg, "team", [
        "pbp_team_trail_pass_rate_prior5", "pbp_team_pass_rate_prior5",
        "pbp_team_plays_prior5", "pbp_team_deep_rate_prior5",
        "pbp_team_nohuddle_rate_prior5"], season=2026, window=5)

    # ---- defense coverage game aggregates from participation 2023-2025
    parts = []
    for yr in [2023, 2024, 2025]:
        pp = PBP_RAW / f"pbp_participation_{yr}.parquet"
        if pp.exists():
            d = pd.read_parquet(pp, columns=[
                "nflverse_game_id", "play_id", "defense_man_zone_type",
                "defense_coverage_type", "defenders_in_box", "number_of_pass_rushers"])
            parts.append(d)
    part = pd.concat(parts, ignore_index=True)
    part = part.rename(columns={"nflverse_game_id": "game_id"})
    part["play_id"] = pd.to_numeric(part["play_id"], errors="coerce")
    Bsub = B[["game_id", "play_id", "season", "week", "defteam", "is_pass",
              "air_yards", "yards_gained", "complete_pass", "receiver_id",
              "qb_dropback"]].copy()
    Bsub["play_id"] = pd.to_numeric(Bsub["play_id"], errors="coerce")
    part = part.merge(Bsub, on=["game_id", "play_id"], how="inner")
    part["man"] = (part["defense_man_zone_type"].astype(str) == "MAN_COVERAGE")
    part["zone"] = (part["defense_man_zone_type"].astype(str) == "ZONE_COVERAGE")
    part["cov"] = part["man"] | part["zone"]
    cov = part[part["cov"]].copy()
    cov["cover1"] = (cov["defense_coverage_type"].astype(str) == "COVER_1")
    cov["cover3"] = (cov["defense_coverage_type"].astype(str) == "COVER_3")
    cov["cover2"] = (cov["defense_coverage_type"].astype(str) == "COVER_2")
    dg = cov.groupby(["game_id", "season", "week", "defteam"], as_index=False).agg(
        n_cov=("cov", "sum"), n_man=("man", "sum"), n_zone=("zone", "sum"),
        n_c1=("cover1", "sum"), n_c3=("cover3", "sum"), n_c2=("cover2", "sum"),
        avg_box=("defenders_in_box", "mean"),
        avg_rushers=("number_of_pass_rushers", "mean"))
    # allowed receiving vs man/zone on pass attempts with a receiver
    pa = cov[(cov["is_pass"] == 1) & (cov["receiver_id"].notna())].copy()
    pa["yds"] = pd.to_numeric(pa["yards_gained"], errors="coerce").fillna(0.0)
    pa["deep"] = (pd.to_numeric(pa["air_yards"], errors="coerce") >= 20).astype(float)
    pa["yac"] = np.where(pd.to_numeric(pa["complete_pass"], errors="coerce").fillna(0) == 1,
                         np.maximum(pa["yds"] - pd.to_numeric(pa["air_yards"], errors="coerce").fillna(0), 0),
                         0.0)
    for tag, mask in [("man", pa["man"]), ("zone", pa["zone"])]:
        x = pa[mask & pd.to_numeric(pa["complete_pass"], errors="coerce").notna()]
        if len(x) == 0:
            continue
        sh = x.groupby(["game_id", "defteam"], as_index=False).agg(
            **{f"{tag}_yds_sum": ("yds", "sum"), f"{tag}_n": ("yds", "size"),
               f"{tag}_deep_sum": ("deep", "sum"), f"{tag}_yac_sum": ("yac", "sum")})
        dg = dg.merge(sh, on=["game_id", "defteam"], how="left")
    for tag in ["man", "zone"]:
        if f"{tag}_n" in dg.columns:
            dg[f"yds_per_pass_{tag}"] = dg[f"{tag}_yds_sum"] / dg[f"{tag}_n"].clip(lower=1)
            dg[f"deep_rate_{tag}"] = dg[f"{tag}_deep_sum"] / dg[f"{tag}_n"].clip(lower=1)
            dg[f"yac_per_{tag}"] = dg[f"{tag}_yac_sum"] / dg[f"{tag}_n"].clip(lower=1)
        else:
            dg[f"yds_per_pass_{tag}"] = np.nan
            dg[f"deep_rate_{tag}"] = np.nan
            dg[f"yac_per_{tag}"] = np.nan
    dg["man_rate"] = dg["n_man"] / dg["n_cov"].clip(lower=1)
    dg["zone_rate"] = dg["n_zone"] / dg["n_cov"].clip(lower=1)
    dg["cover1_rate"] = dg["n_c1"] / dg["n_cov"].clip(lower=1)
    dg["cover3_rate"] = dg["n_c3"] / dg["n_cov"].clip(lower=1)
    dg["cover2_rate"] = dg["n_c2"] / dg["n_cov"].clip(lower=1)
    def_in = ["man_rate", "zone_rate", "cover1_rate", "cover3_rate", "cover2_rate",
              "yds_per_pass_man", "yds_per_pass_zone", "deep_rate_man", "yac_per_zone",
              "avg_box", "avg_rushers"]
    dg = _roll_prior(dg, "defteam", def_in, window=5)
    dg = dg.rename(columns={
        "game_id": "gid", "defteam": "opponent",
        "man_rate": "pbp_opp_man_rate_prior5",
        "zone_rate": "pbp_opp_zone_rate_prior5",
        "cover1_rate": "pbp_opp_cover1_rate_prior5",
        "cover3_rate": "pbp_opp_cover3_rate_prior5",
        "cover2_rate": "pbp_opp_cover2_rate_prior5",
        "yds_per_pass_man": "pbp_opp_man_yds_per_pass_prior5",
        "yds_per_pass_zone": "pbp_opp_zone_yds_per_pass_prior5",
        "deep_rate_man": "pbp_opp_deep_allowed_man_prior5",
        "yac_per_zone": "pbp_opp_yac_allowed_zone_prior5",
        "avg_box": "pbp_opp_avg_box_prior5",
        "avg_rushers": "pbp_opp_avg_rushers_prior5",
    })
    def_keep = ["gid", "opponent", "pbp_opp_man_rate_prior5", "pbp_opp_zone_rate_prior5",
                "pbp_opp_cover1_rate_prior5", "pbp_opp_cover3_rate_prior5",
                "pbp_opp_cover2_rate_prior5", "pbp_opp_man_yds_per_pass_prior5",
                "pbp_opp_zone_yds_per_pass_prior5", "pbp_opp_deep_allowed_man_prior5",
                "pbp_opp_yac_allowed_zone_prior5", "pbp_opp_avg_box_prior5",
                "pbp_opp_avg_rushers_prior5"]
    def_hist = dg[def_keep].copy()
    def_latest_2025 = _latest_2025_def(dg, "opponent", [
        "pbp_opp_man_rate_prior5", "pbp_opp_zone_rate_prior5",
        "pbp_opp_cover1_rate_prior5", "pbp_opp_cover3_rate_prior5",
        "pbp_opp_cover2_rate_prior5", "pbp_opp_man_yds_per_pass_prior5",
        "pbp_opp_zone_yds_per_pass_prior5", "pbp_opp_deep_allowed_man_prior5",
        "pbp_opp_yac_allowed_zone_prior5", "pbp_opp_avg_box_prior5",
        "pbp_opp_avg_rushers_prior5"], season=2025, window=5)

    # ---- player receiver game aggregates
    rec = B[(B["is_pass"] == 1) & (B["receiver_id"].notna())].copy()
    rec["air"] = pd.to_numeric(rec["air_yards"], errors="coerce")
    rec["yds"] = pd.to_numeric(rec["yards_gained"], errors="coerce").fillna(0.0)
    rec["comp"] = pd.to_numeric(rec["complete_pass"], errors="coerce").fillna(0.0)
    rec["deep_t"] = (rec["air"] >= 20).astype(float)
    rec["yac"] = np.where(rec["comp"] == 1,
                          np.maximum(rec["yds"] - rec["air"].fillna(0), 0.0), 0.0)
    pg = rec.groupby(["game_id", "season", "week", "posteam", "receiver_id"],
                     as_index=False).agg(
        targets=("comp", "size"), air_sum=("air", "sum"), air_n=("air", "count"),
        deep_t=("deep_t", "sum"), recs=("comp", "sum"), yds_sum=("yds", "sum"),
        yac_sum=("yac", "sum"))
    pg = pg.merge(team_dropbacks, on=["game_id", "posteam"], how="left")
    # team WR/TE target totals per game
    rec["pos"] = rec["receiver_id"].map(pid_pos)
    wrte = rec[rec["pos"].isin(["WR", "TE"])]
    wrte_tot = wrte.groupby(["game_id", "posteam"]).size().rename("wrte_targets").reset_index()
    pg = pg.merge(wrte_tot, on=["game_id", "posteam"], how="left")
    pg["tgt_share_game"] = pg["targets"] / pg["dropbacks"].clip(lower=1)
    pg["tgt_conc_game"] = pg["targets"] / pg["wrte_targets"].clip(lower=1)
    pg["adot_game"] = np.where(pg["air_n"] > 0, pg["air_sum"] / pg["air_n"].clip(lower=1), np.nan)
    pg["deep_share_game"] = pg["deep_t"] / pg["targets"].clip(lower=1)
    pg["yac_per_rec_game"] = np.where(pg["recs"] > 0, pg["yac_sum"] / pg["recs"].clip(lower=1), np.nan)
    pg["ypr_game"] = pg["yds_sum"] / pg["targets"].clip(lower=1)
    pcols_in = ["tgt_share_game", "tgt_conc_game", "adot_game", "deep_share_game",
                "yac_per_rec_game", "ypr_game", "targets", "yds_sum"]
    pg = _roll_prior(pg, "receiver_id", pcols_in, window=5)
    pg = pg.rename(columns={
        "receiver_id": "pid",
        "tgt_share_game": "pbp_player_tgt_share_prior5",
        "tgt_conc_game": "pbp_player_tgt_conc_prior5",
        "adot_game": "pbp_player_adot_prior5",
        "deep_share_game": "pbp_player_deep_tgt_share_prior5",
        "yac_per_rec_game": "pbp_player_yac_per_rec_prior5",
        "ypr_game": "pbp_player_yards_per_target_prior5",
    })
    player_hist = pg[["game_id", "pid", "pbp_player_tgt_share_prior5",
                      "pbp_player_tgt_conc_prior5", "pbp_player_adot_prior5",
                      "pbp_player_deep_tgt_share_prior5",
                      "pbp_player_yac_per_rec_prior5"]].rename(
        columns={"game_id": "gid"}).copy()
    player_latest = _tail_mean_2026(pg, "pid", [
        "pbp_player_tgt_share_prior5", "pbp_player_tgt_conc_prior5",
        "pbp_player_adot_prior5", "pbp_player_deep_tgt_share_prior5",
        "pbp_player_yac_per_rec_prior5"], season=2026, window=5)

    # ---- team target concentration (prior 5 team games) + WR1/WR2 OUT proxy
    log("building team target concentration / WR1-WR2 out proxy ...")
    rec_w = rec[rec["pos"].isin(["WR", "TE"])].copy()
    tgc = rec_w.groupby(["game_id", "season", "week", "posteam", "receiver_id"],
                        as_index=False).size().rename(columns={"size": "targets"})
    team_games = team_game_base.sort_values(
        ["season", "week", "game_id", "posteam"]).drop_duplicates()
    team_conc_rows = []
    player_conc_rows = []
    team_latest_rows = []
    for team, gt in team_games.groupby("posteam", sort=False):
        gt = gt.sort_values(["season", "week", "game_id"])
        tgt_sub = tgc[tgc["posteam"] == team]
        game_targets = {gid: dict(zip(sub["receiver_id"], sub["targets"].astype(float)))
                        for gid, sub in tgt_sub.groupby("game_id")}
        histories = []
        last_targets = {}
        for r in gt.itertuples(index=False):
            gid = r.game_id
            cur = game_targets.get(gid, {})
            if histories:
                agg = {}
                for h in histories[-5:]:
                    for pid, t in h.items():
                        agg[pid] = agg.get(pid, 0.0) + t
                tot = sum(agg.values())
                if tot > 0:
                    shares = sorted([t / tot for t in agg.values()], reverse=True)
                    top1 = shares[0]
                    top2 = sum(shares[:2])
                    hhi = sum(s * s for s in shares)
                else:
                    top1 = top2 = hhi = np.nan
                top2_pids = sorted(agg.items(), key=lambda kv: -kv[1])[:2]
                top1_pid = top2_pids[0][0] if top2_pids else None
            else:
                agg = {}
                tot = 0.0
                top1 = top2 = hhi = np.nan
                top2_pids = []
                top1_pid = None
            team_conc_rows.append(dict(
                gid=gid, team=team,
                pbp_team_top2_tgt_share_prior5=top2,
                pbp_team_tgt_hhi_prior5=hhi))
            for pid, t in cur.items():
                share = (agg.get(pid, 0.0) / tot) if (histories and tot > 0) else np.nan
                wr1_share = share if (top1_pid is not None and pid == top1_pid) else 0.0
                other_zero = 0.0
                if top2_pids:
                    others = [p for p, _ in top2_pids if p != pid]
                    if others and all(last_targets.get(o, 0.0) == 0.0 for o in others):
                        other_zero = 1.0
                player_conc_rows.append(dict(
                    gid=gid, pid=pid,
                    pbp_wr1_share_prior5=wr1_share,
                    pbp_teammate_out_boost=other_zero))
            histories.append(cur)
            last_targets = cur
        if team_latest_rows is not None:
            # next-game values for 2026 week 16: use last 5 team games in 2026
            g26 = gt[gt["season"] == 2026].tail(5)
            agg = {}
            for gid in g26["game_id"].tolist():
                for pid, t in game_targets.get(gid, {}).items():
                    agg[pid] = agg.get(pid, 0.0) + t
            tot = sum(agg.values())
            if tot > 0:
                shares = sorted([t / tot for t in agg.values()], reverse=True)
                team_latest_rows.append(dict(
                    team=team,
                    pbp_team_top2_tgt_share_prior5=sum(shares[:2]),
                    pbp_team_tgt_hhi_prior5=sum(s * s for s in shares)))
            else:
                team_latest_rows.append(dict(team=team,
                                             pbp_team_top2_tgt_share_prior5=np.nan,
                                             pbp_team_tgt_hhi_prior5=np.nan))
    team_conc = pd.DataFrame(team_conc_rows)
    player_conc = pd.DataFrame(player_conc_rows)
    team_conc_latest = pd.DataFrame(team_latest_rows)

    return dict(
        team_hist=team_hist, team_latest=team_latest,
        def_hist=def_hist, def_latest_2025=def_latest_2025,
        player_hist=player_hist, player_latest=player_latest,
        team_conc=team_conc, player_conc=player_conc,
        team_conc_latest=team_conc_latest,
    )


def add_pbp_derived(df):
    """Compute interaction / derived creative features; df has clean + PBP cols."""
    d = df.copy()
    for c in PBP_FEATS:
        if c not in d.columns:
            d[c] = np.nan
    # yard-per-route-run proxy (prior routes proxy * prior team dropbacks per game)
    yd = pd.to_numeric(d.get("receiving_yards_ewm5"), errors="coerce")
    rp = pd.to_numeric(d.get("route_part_clean_ewm5"), errors="coerce")
    tp = pd.to_numeric(d.get("pbp_team_plays_prior5"), errors="coerce")
    pr = pd.to_numeric(d.get("pbp_team_pass_rate_prior5"), errors="coerce")
    routes = np.maximum(rp * tp * pr, 1.0)
    d["pbp_player_yprr_proxy_prior5"] = np.where(routes > 0, yd / routes, np.nan)
    d["pbp_underdog_x_trailpass"] = (
        (pd.to_numeric(d.get("team_spread"), errors="coerce") >= 4.5).astype(float)
        * pd.to_numeric(d.get("pbp_team_trail_pass_rate_prior5"), errors="coerce"))
    d["pbp_opp_man_x_adot"] = (
        pd.to_numeric(d.get("pbp_opp_man_rate_prior5"), errors="coerce")
        * pd.to_numeric(d.get("adot_ewm5"), errors="coerce"))
    d["pbp_opp_zone_x_yprr"] = (
        pd.to_numeric(d.get("pbp_opp_zone_rate_prior5"), errors="coerce")
        * pd.to_numeric(d.get("pbp_player_yprr_proxy_prior5"), errors="coerce"))
    # base derived line features
    line = pd.to_numeric(d.get("line"), errors="coerce")
    d["line_minus_ewm5"] = line - pd.to_numeric(d.get("receiving_yards_ewm5"), errors="coerce")
    d["log_line"] = np.log1p(np.maximum(line, 0.0))
    return d


def attach_hist_pbp(r, pbp_f):
    t = pbp_f["team_hist"].drop(columns=["team"], errors="ignore")
    # keep team key after rename
    th = pbp_f["team_hist"].rename(columns={"team": "team"}) \
        .drop_duplicates(subset=["gid", "team"])
    r = r.merge(th, on=["gid", "team"], how="left")
    r = r.merge(pbp_f["team_conc"].drop_duplicates(subset=["gid", "team"]),
                on=["gid", "team"], how="left")
    r = r.merge(pbp_f["def_hist"].drop_duplicates(subset=["gid", "opponent"]),
                on=["gid", "opponent"], how="left")
    ph = pbp_f["player_hist"].drop_duplicates(subset=["gid", "pid"])
    r = r.merge(ph, on=["gid", "pid"], how="left")
    pc = pbp_f["player_conc"].drop_duplicates(subset=["gid", "pid"])
    r = r.merge(pc, on=["gid", "pid"], how="left")
    return add_pbp_derived(r)


def attach_2026_pbp(r, pbp_f):
    th = pbp_f["team_latest"].copy().rename(columns={"team": "team"})
    tc = pbp_f["team_conc_latest"].copy()
    th = th.merge(tc, on="team", how="outer")
    r = r.merge(th, on=["team"], how="left")
    r = r.merge(pbp_f["def_latest_2025"].copy(),
                left_on=["opponent"], right_on=["opponent"], how="left")
    pl = pbp_f["player_latest"].copy()
    r = r.merge(pl, left_on=["pid"], right_on=["pid"], how="left")
    # WR1 share / teammate out for week 16: use last-game/last-5 team receivers
    # derived causal proxy from player latest target shares if available
    if "pbp_wr1_share_prior5" not in r.columns:
        r["pbp_wr1_share_prior5"] = r.get("pbp_player_tgt_conc_prior5")
    if "pbp_teammate_out_boost" not in r.columns:
        r["pbp_teammate_out_boost"] = 0.0
    return add_pbp_derived(r)


# ------------------------------------------------------------------ panels
def build_hist_panel(df, pbp_f):
    log("building historical 2023-2025 WR/TE receiving-yards book panel ...")
    r = df[(df["market"] == "player_reception_yds")
           & (df["nfl_season"].isin([2023, 2024, 2025]))].copy()
    r = r[((pd.to_numeric(r["is_wr"], errors="coerce") == 1)
           | (pd.to_numeric(r["is_te"], errors="coerce") == 1))].copy()
    r["ask"] = 1.0 / pd.to_numeric(r["over_decimal"], errors="coerce")
    r["fair"] = pd.to_numeric(r["market_p"], errors="coerce")
    r["actual"] = pd.to_numeric(r["actual"], errors="coerce")
    r["line"] = pd.to_numeric(r["line"], errors="coerce")
    r["y"] = (r["actual"] > r["line"]).astype(float)
    r["spread_proxy"] = r["ask"] - r["fair"]
    n0 = len(r)
    raw_band = {}
    for name, lo, hi in BANDS:
        raw_band[name] = int(((r["ask"] >= lo) & (r["ask"] <= hi)).sum())
    ok = (r["actual"].notna() & r["y"].isin([0.0, 1.0])
          & r["ask"].notna() & (r["ask"] > 0) & (r["ask"] < 1)
          & r["fair"].notna() & (r["fair"] > 0) & (r["fair"] < 1)
          & (r["line"] > 0) & r["spread_proxy"].between(-1e-9, SPREAD_MAX + 1e-9))
    r = r[ok].copy()
    r["date"] = pd.to_datetime(r["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    r = r[r["date"].notna()].copy()
    r["gid"] = r["gid"].astype(str)
    r["team"] = r["team"].astype(str)
    r["opponent"] = r["opponent"].astype(str)
    r["pid"] = r["pid"].astype(str)
    summary = {
        "rows_loaded": int(n0), "rows_after_realvig_filter": int(len(r)),
        "dropped_vig_or_invalid": int(n0 - len(r)),
        "seasons": {str(k): int(v) for k, v in r.groupby("nfl_season").size().items()},
        "games": int(r["gid"].nunique()), "dates": int(r["date"].nunique()),
        "players": int(r["pid"].nunique()),
        "raw_band_ask_rows_before_spread_filter": raw_band,
        "bands": {},
    }
    for name, lo, hi in BANDS:
        m = (r["ask"] >= lo) & (r["ask"] <= hi)
        summary["bands"][name] = {
            "n": int(m.sum()),
            "by_season": {str(k): int(v) for k, v in r[m].groupby("nfl_season").size().items()},
        }
    r = attach_hist_pbp(r, pbp_f)
    return r, summary


def build_f3_panel(df, pbp_f):
    log("building Dec-2026 week-16 real Kalshi receiving-yards panel ...")
    d = df[(df["market"] == "player_reception_yds")
           & (df["nfl_season"] == 2026)].copy()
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
    # zero placeholder tactical/tail/physicality columns in the 2026 clean rows
    for c in list(d.columns):
        if c.startswith(("ta_", "tb_", "th_", "phys_")):
            d[c] = np.nan
    d = attach_2026_pbp(d, pbp_f)
    # outcomes for settled week-16 games from nfl_week_2026 (only HOU-PHI final)
    w = pd.read_csv(WEEK_2026, usecols=[
        "game_id", "season", "week", "season_type", "player_id", "position",
        "team", "receiving_yards"], low_memory=False)
    w = w[(w["season_type"].astype(str) == "REG") & (pd.to_numeric(w["week"], errors="coerce") == 16)].copy()
    w["player_id"] = w["player_id"].astype(str)
    w16 = w.groupby("player_id")["receiving_yards"].max().rename("actual_w16").reset_index()
    d = d.merge(w16, left_on="pid", right_on="player_id", how="left")
    d["y"] = np.where(pd.to_numeric(d["actual_w16"], errors="coerce").notna()
                      & (pd.to_numeric(d["actual_w16"], errors="coerce") > d["line"]), 1.0, 0.0)
    settled = pd.to_numeric(d["actual_w16"], errors="coerce").notna()
    summary = {
        "rows_raw_2026_rec": int(n0),
        "rows_spread_ok": int(len(d)),
        "games": int(d["gid"].nunique()),
        "et_dates": int(d["date"].nunique()),
        "date_min": str(d["date"].min()) if len(d) else None,
        "date_max": str(d["date"].max()) if len(d) else None,
        "players": int(d["player"].nunique()),
        "settled_rows": int(settled.sum()),
        "settled_games": int(d.loc[settled, "gid"].nunique()),
        "settled_et_dates": int(d.loc[settled, "date"].nunique()),
        "settled_games_list": sorted(d.loc[settled, "gid"].unique().tolist()),
        "bands": {},
    }
    for name, lo, hi in BANDS:
        m = (d["ask"] >= lo) & (d["ask"] <= hi)
        summary["bands"][name] = {
            "n": int(m.sum()), "games": int(d[m]["gid"].nunique()),
            "dates": int(d[m]["date"].nunique()),
            "settled_rows": int((m & settled).sum()),
        }
    return d, summary


# ------------------------------------------------------------------ coverage audit
def audit_f3_coverage():
    log("auditing full Dec-2026 quote_time_log + results.jsonl coverage ...")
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
               COUNT(DISTINCT CASE WHEN series IN ('KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS','KXNFLREC') THEN ticker END) AS nfl_prop_legs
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
        ms = load_module("fbq520_ms", MAKER_SIM)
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
                    "ci_gid_roi": (st.get("ci_gid") or {}).get("roi_fill_ceil") if st else None,
                    "ci_date_roi": (st.get("ci_date") or {}).get("roi_fill_ceil") if st else None,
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
               "--family", "fbq520_nfl_rec_target_concentration",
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
    # player position map for PBP receiver targets
    pos_tab = df.dropna(subset=["pid", "position"]).copy()
    pos_tab["pid"] = pos_tab["pid"].astype(str)
    pid_pos = pos_tab.groupby("pid")["position"].agg(lambda s: s.mode().iloc[0]).to_dict()
    pbp_f = build_pbp_features(pid_pos)
    hist, hist_cov = build_hist_panel(df, pbp_f)
    f3, f3_cov_panel = build_f3_panel(df, pbp_f)
    coverage = audit_f3_coverage()
    log(f"hist n={len(hist)} games={hist.gid.nunique()} seasons={hist_cov['seasons']}; "
        f"F3 panel n={len(f3)} games={f3_cov_panel['games']} settled={f3_cov_panel['settled_rows']}")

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
            model_tuning[f"{fname}|{v}"] = {"l2_selected": l2_sel,
                                             "val_logloss": ll_va,
                                             "n_features": len(feats)}
        fold_preds[fname] = te
        for v in VARIANTS:
            for bname, lo, hi in BANDS:
                m = ((te["ask"] >= lo) & (te["ask"] <= hi)).to_numpy()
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
                        "family": "hist_score", "test_id": f"HIST|{fname}|{v}|{bname}|{metric}",
                        "fold": fname, "variant": v, "band": bname, "metric": metric,
                        "n": n, "n_games": int(pd.Series(te["gid"].to_numpy()[m].astype(str)).nunique()),
                        "n_gid": int(cg["n_clusters"]), "n_date": int(cd["n_clusters"]),
                        "delta": delta,
                        "ci_gid": cg["ci"], "p_gid": cg["p"],
                        "ci_date": cd["ci"], "p_date": cd["p"],
                        "p_cons": p_cons,
                        "pass_ci": bool(cg["ci"][1] < 0 and cd["ci"][1] < 0),
                    }
                    hist_results.append(rec)
                    TESTS.append(rec)
        # creative t2735u univariate WF tests (35-65c band, residual vs close)
        band_mask = ((te["ask"] >= 0.35) & (te["ask"] <= 0.65)).to_numpy()
        tr_band = tr[((tr["ask"] >= 0.35) & (tr["ask"] <= 0.65))].copy()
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
            sel = ((ev > cut) if direction > 0 else (ev <= cut)) & np.isfinite(ev) & band_mask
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
                "family": "creative_t2735u", "test_id": f"CREATIVE|{fname}|{feat}",
                "fold": fname, "variant": "T2735U_UNIVARIATE", "band": "35_65",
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

    # ---------------- F3 model (all 2023-2025 history)
    log("full-history model -> Dec-2026 week-16 real Kalshi ask panel ...")
    feats = [c for c in VARIANT_FEATS["FULL_T2735U"] if c in hist.columns and c in f3.columns]
    Xh = hist[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xf3 = f3[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    yh = hist["y"].to_numpy(float)
    off_h = logit(hist["fair"].to_numpy(float))
    off_f3 = logit(np.clip(f3["ask"].to_numpy(float), 0.02, 0.98))
    p_f3, _, l2_f3, ll_f3 = fit_logit_offset_cv(
        Xh, yh, off_h, hist["date"].to_numpy(), Xf3, off_f3)
    model_tuning["F3|FULL_T2735U"] = {"l2_selected": l2_f3, "val_logloss": ll_f3,
                                     "n_features": len(feats)}
    f3["p_model"] = p_f3
    f3["fee_taker"] = kalshi_fee(f3["ask"].to_numpy(float), TAKER)
    f3["ev_post"] = f3["p_model"] - f3["ask"] - f3["fee_taker"]
    f3["edge"] = f3["p_model"] - f3["ask"]
    f3_price = {}
    for bname, lo, hi in BANDS:
        m = (f3["ask"] >= lo) & (f3["ask"] <= hi)
        x = f3[m]
        evp = x[x["ev_post"] > 0]
        f3_price[bname] = {
            "n": int(len(x)), "games": int(x["gid"].nunique()),
            "et_dates": int(x["date"].nunique()),
            "mean_ask": float(x["ask"].mean()) if len(x) else None,
            "mean_model_p": float(x["p_model"].mean()) if len(x) else None,
            "mean_edge": float(x["edge"].mean()) if len(x) else None,
            "mean_ev_post_fee": float(x["ev_post"].mean()) if len(x) else None,
            "n_ev_positive": int(len(evp)),
            "n_games_ev_positive": int(evp["gid"].nunique()) if len(evp) else 0,
            "n_dates_ev_positive": int(evp["date"].nunique()) if len(evp) else 0,
        }
    settled = f3[f3["actual_w16"].notna()].copy()
    f3_settled = {"n": int(len(settled)), "games": int(settled["gid"].nunique()),
                  "et_dates": int(settled["date"].nunique())}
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
    f3_taker_reason = ("quote_time_log and results.jsonl contain zero settled KXNFL player-prop "
                       "legs over 15+ ET dates; derived week-16 real-ask panel has only 1 "
                       "settled game / 1 ET date, below the 15-date gate")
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
        prim = te2[((te2["ask"] >= 0.35) & (te2["ask"] <= 0.65))].copy()
        prim["p_model"] = te2.loc[prim.index, "p_FULL_T2735U"] if "p_FULL_T2735U" in te2.columns else prim.get("p_FULL_T2735U")
        frozen_sum = run_frozen_eval(prim, "F2_FULL_T2735U_PRIMARY_35_65")
    else:
        frozen_sum = {"variant_id": "F2_FULL_T2735U_PRIMARY_35_65", "metrics": {}, "blind_result": "not_run"}
    blind_result = frozen_sum.get("blind_result", "not_run")

    # ---------------- best hist cell summaries
    hist_valid = [t for t in hist_results if t.get("family") == "hist_score"]
    best_hist = None
    for t in hist_valid:
        if best_hist is None or t["delta"] < best_hist["delta"]:
            best_hist = t
    best_by_var_band = {}
    for t in hist_valid:
        key = f"{t['variant']}|{t['band']}|{t['fold']}|{t['metric']}"
        if key not in best_by_var_band:
            best_by_var_band[key] = t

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
        },
        "coverage": {
            "historical": hist_cov,
            "f3_panel": f3_cov_panel,
            "f3_quote_time_log_results": coverage,
            "f3_nfl_player_prop_real_ask_limit": (
                "quote_time_log has KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL only (0 NFL player-prop "
                "legs); results.jsonl has 0 settled KXNFL rows. Dec-2026 NFL receiving-yards "
                "real Kalshi asks come from derived week-16 rows (16 games, 5 ET dates, 1 settled)."),
        },
        "features": {
            "variants": {k: v for k, v in VARIANT_FEATS.items()},
            "pbp_creative_t2735u": PBP_FEATS,
            "pbp_man_zone_source": "pbp_participation_2023_2025 defense_man_zone_type/defense_coverage_type, strictly prior 5 team games",
            "pbp_2026_defense_fallback": "2025 late-season last-5 team defensive coverage rates (no participation file for 2026)",
        },
        "hist_results": hist_results,
        "creative_t2735u_results": creative_results,
        "model_tuning": model_tuning,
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
            "EDGE": edge,
            "DEPLOYABLE_FIX": deployable_fix,
            "best_hist_cell": best_hist,
        },
        "verdict": verdict,
    }

    # ---------------- markdown report
    L = []
    A = L.append
    A(f"# FBQ-520: NFL Receiving Yards YES Overs — Target-Share Concentration × Trailing-Script Pass Volume × Man-vs-Zone Coverage")
    A("")
    A(f"Generated: {result['generated_utc']} (UTC). Research only. Zero live wiring, zero bets/API calls, zero SQLite opened.")
    A("")
    A("## Bottom line")
    A(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}).")
    A(f"- F1/F2 OOS beat B1_market_close pass: {hist_score_pass}. F3 real-ask taker ROI pass: {f3_roi_pass}. "
      f"Maker ROI pass: {maker_roi_pass}; maker |Delta_AS| pass: {maker_as_pass}.")
    A(f"- Formal tests={len(TESTS)} (BH q<=0.05: {n_bh_pass}; Holm q<=0.05: {n_holm_pass}); "
      f"B={B_BOOT} game- and ET-date-clustered bootstrap; zero translated_main_fair rows used.")
    A("")
    A("## 1. Data, fixed split, and guardrails")
    A(f"- Historical panel: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`, "
      f"market=player_reception_yds, WR/TE, real-vig book contract rows, 2023-2025. "
      f"Rows loaded={hist_cov['rows_loaded']:,}; after real-vig/invalid filter={hist_cov['rows_after_realvig_filter']:,} "
      f"(dropped={hist_cov['dropped_vig_or_invalid']:,}); games={hist_cov['games']}; ET dates={hist_cov['dates']}; players={hist_cov['players']}.")
    A(f"- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; "
      f"spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0.")
    A(f"- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
      f"zero gid overlap; strict chronological date order asserted.")
    A(f"- Bands (YES over ask): 35-65c and 75-89c. Historical available rows after spread<=0.05: "
      f"35-65c n={hist_cov['bands'].get('35_65', {}).get('n', 0)} ({hist_cov['bands'].get('35_65', {}).get('by_season', {})}); "
      f"75-89c n={hist_cov['bands'].get('75_89', {}).get('n', 0)} "
      f"(raw WR/TE book rows in 75-89c before spread filter={hist_cov['raw_band_ask_rows_before_spread_filter'].get('75_89', 0)}; "
      f"alt-line vig proxy >0.05 excludes them), so 75-89c is not estimable in F1/F2.")
    A(f"- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): "
      f"quote_time_log rows={coverage['quote_time_log']['rows']:,}, unique legs={coverage['quote_time_log']['unique_legs']:,}, "
      f"ET dates={coverage['quote_time_log']['et_dates']} ({coverage['quote_time_log']['date_min']}..{coverage['quote_time_log']['date_max']}); "
      f"results.jsonl settled binary={coverage['results_jsonl']['n_settled_binary']:,}; "
      f"Nov 28-29 excluded rows={coverage['quote_time_log']['nov28_29_rows']}; full coverage gate={coverage['full_f3_coverage_gate']}.")
    A(f"- NFL prop limitation (honest): quote_time_log has {coverage['quote_time_log']['nfl_player_prop_legs']} "
      f"NFL player-prop legs (series: {coverage['quote_time_log']['nfl_series_breakdown']}); "
      f"results.jsonl has {coverage['results_jsonl']['kxnfl_settled_rows']} settled KXNFL rows. "
      f"Dec-2026 NFL receiving-yards real Kalshi asks are therefore taken from the derived 2026 week-16 rows "
      f"(16 games, {f3_cov_panel['et_dates']} ET dates, {f3_cov_panel['rows_spread_ok']} rows after spread<=0.05; "
      f"settled rows={f3_cov_panel['settled_rows']} in {f3_cov_panel['settled_games']} game(s)).")
    A("")
    A("## 2. Causal features and creative t2735u PBP variables")
    A("- Clean strictly-lagged features: target share, air-yards share, WOPR, ADOT, route participation, "
      "receiving yards, snap share, team pass rate, red-zone/neutral target shares, vacated target share, "
      "WR1-out prior game, deep/contested/YAC rates, opponent pressure/blitz/stacked-box/ADOT-allowed/deep-allowed/YAC-allowed, "
      "physicality WR-vs-CB / grabby-secondary, spread/implied-total/weather/rest context.")
    A("- Creative PBP/DuckDB features (t2735u) built strictly pre-tip from local play-by-play 2023-2026 and "
      "participation 2023-2025 (prior-5 game rolling, shifted by game): "
      "player target share/concentration, ADOT, deep-target share, YAC per reception, yards-per-route-run proxy; "
      "team top-2 WR/TE target share, target HHI, WR1 share, teammate-out cascade proxy; "
      "team trailing-script (score diff <= -7) pass rate, pass rate, plays; underdog(spread>=+4.5) x trailing pass rate; "
      "opponent man/zone/cover1/cover3 rates, yards per pass allowed vs man/zone, deep allowed vs man, "
      "opponent-man x ADOT and opponent-zone x YPRR interactions.")
    A(f"- Variants: {', '.join(VARIANTS)}. All use logit(B1_market_close) offset + L2 logistic; "
      f"L2 selected by train-only chronological last-20%-date validation log-loss over "
      f"{sorted(set(v['l2_selected'] for v in model_tuning.values()))}, fit fold-train only.")
    A("")
    A("## 3. F1/F2 OOS vs B1_market_close (real-vig closing/consensus_main)")
    A("| fold | variant | band | metric | n | delta (model-market) | CI_gid | CI_date | q_BH | pass |")
    A("|---|---|---|---|---:|---:|---|---|---:|---|")
    for key in sorted(best_by_var_band.keys()):
        t = best_by_var_band[key]
        A(f"| {t['fold']} | {t['variant']} | {t['band']} | {t['metric']} | {t['n']} | "
          f"{fmt(t['delta'],5)} | [{fmt(t['ci_gid'][0],5)}, {fmt(t['ci_gid'][1],5)}] | "
          f"[{fmt(t['ci_date'][0],5)}, {fmt(t['ci_date'][1],5)}] | {fmt(t.get('q_bh'),3)} | {t.get('pass_ci') and (t.get('q_bh') or 1)<=0.05} |")
    A("")
    if best_hist is not None:
        A(f"- Best F1/F2 delta cell: {best_hist['test_id']} n={best_hist['n']}, delta={fmt(best_hist['delta'],5)}, "
          f"q_BH={fmt(best_hist.get('q_bh'),3)}.")
    A(f"- Hist score pass (both F1 & F2, Brier and log-loss, both clustered CIs < 0, BH q<=0.05): {hist_score_pass}.")
    A(f"- Creative t2735u univariate WF tests: {len(creative_results)} cells; best residual signal: " +
      (f"{max(creative_results, key=lambda x: x['delta'])['test_id']} delta={fmt(max(creative_results, key=lambda x: x['delta'])['delta'],4)}"
       if creative_results else "-") + ".")
    A("")
    A("## 4. F3 Dec-2026 real Kalshi asks and gate")
    A(f"- Derived week-16 real-ask panel: games={f3_cov_panel['games']}, ET dates={f3_cov_panel['et_dates']} "
      f"({f3_cov_panel['date_min']}..{f3_cov_panel['date_max']}), rows spread<=0.05={f3_cov_panel['rows_spread_ok']}, "
      f"settled rows={f3_cov_panel['settled_rows']} ({f3_cov_panel['settled_games_list']}).")
    for bname, v in f3_price.items():
        A(f"- Pricing {bname}: n={v['n']}, games={v['games']}, dates={v['et_dates']}, mean_ask={fmt(v['mean_ask'],4)}, "
          f"mean_model_p={fmt(v['mean_model_p'],4)}, mean_edge={fmt(v['mean_edge'],4)}, mean_EV_post_fee={fmt(v['mean_ev_post_fee'],4)}, "
          f"EV>0 rows={v['n_ev_positive']} across {v['n_games_ev_positive']} games/{v['n_dates_ev_positive']} dates.")
    if f3_settled.get("n", 0) > 0:
        A(f"- Settled subset diagnostic (n={f3_settled['n']}, {f3_settled['games']} game, {f3_settled['et_dates']} ET date): "
          f"Brier model={fmt(f3_settled.get('brier_model'),5)} vs real ask={fmt(f3_settled.get('brier_market_ask'),5)}, "
          f"log-loss model={fmt(f3_settled.get('log_loss_model'),5)} vs ask={fmt(f3_settled.get('log_loss_market_ask'),5)}, "
          f"hit rate={fmt(f3_settled.get('hit_rate'),4)}, taker ROI post fee (all YES)={fmt(f3_settled.get('roi_post_fee_all_yes'),4,pct=True)}.")
    A(f"- F3 real-ask taker ROI gate on 15+ ET dates: pass={f3_roi_pass} ({f3_taker_reason}). "
      f"EDGE cannot be certified without settled 15+ ET-date real asks.")
    A("")
    A("## 5. Maker fill-conditional simulation (CoS-064 Guardrail 3)")
    if shadow_maker.get("ok"):
        A(f"- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: rows={shadow_maker['shadow_rows']}, "
          f"ET dates={shadow_maker['shadow_dates']} (<15), sports={shadow_maker['shadow_sports']}, "
          f"NFL prop rows={shadow_maker['shadow_nfl_rows']}.")
        for k, v in shadow_maker.get("cells_diagnostic", {}).items():
            A(f"- Shadow diagnostic {k}: n={v.get('n')}, n_fill={v.get('n_fill')}, fill_rate={fmt(v.get('fill_rate'),4)}, "
              f"adverse_vs_all={fmt(v.get('adverse_vs_all'),4)}, ROI_fill_ceil={fmt(v.get('roi_fill_ceil'),4,pct=True)}.")
        A("- No maker-ROI claim: shadow sim covers 10 ET dates (<15) and 0 NFL prop rows; quote_time_log has no NFL prop quotes.")
    else:
        A(f"- Shadow maker diagnostic unavailable: {shadow_maker.get('error')}.")
    A("")
    A("## 6. Multiplicity, frozen evaluator, blind recompute")
    A(f"- Formal tests={len(TESTS)}; BH q<=0.05={n_bh_pass}; Holm q<=0.05={n_holm_pass}; "
      f"families={result['multiplicity']['families']}.")
    fm = frozen_sum.get("metrics", {})
    A(f"- frozen_evaluator on F2 FULL_T2735U primary 35-65c OOS: n={fm.get('n')}, "
      f"brier_model={fmt(fm.get('brier_model'),5)}, brier_market={fmt(fm.get('brier_market'),5)}, "
      f"brier_skill_vs_market={fmt(fm.get('brier_skill_vs_market'),5)}, log_loss={fmt(fm.get('log_loss'),5)}, "
      f"ece_10bin={fmt(fm.get('ece_10bin'),5)}, roi_post_fee={fmt(fm.get('roi_post_fee'),5)}.")
    A(f"- blind_recompute result={blind_result} (n_recomputed={frozen_sum.get('blind_n_recomputed', '-')}); "
      f"temp prediction CSV/claims deleted after evaluation.")
    A("")
    A("## 7. Why it missed / Next hypothesis")
    if verdict == "NO EDGE":
        A("- Why it missed: the real-vig closing/consensus main line already embeds target share, role, "
          "game script and opponent coverage; the causal PBP concentration/script/man-zone features did not "
          "deliver a clustered out-of-sample Brier/log-loss improvement that survives BH q<=0.05 on both folds. "
          "The targeted 75-89c band has 0 rows after the real-vig spread<=0.05 filter across 2023-2025 "
          f"({hist_cov['raw_band_ask_rows_before_spread_filter'].get('75_89', 0)} raw WR/TE rows before the filter), "
          "and Dec-2026 NFL receiving-yards real Kalshi prop quotes are unavailable in quote_time_log and results.jsonl "
          "with only 1 settled week-16 game, so the F3 15-ET-date ROI gate is structurally untestable here.")
        A("- Next hypothesis: build a pregame injury-report/active-roster cascade feed (official WR1/WR2 OUT status "
          "before kickoff) and test it only on settled multi-date real Kalshi NFL prop asks once 15+ ET dates accumulate; "
          "meanwhile focus on alt-ladder relative pricing vs Kalshi main line rather than beating consensus closing main lines.")
    else:
        A("- The winning cells and their exact CIs/q-values are in the JSON; replicate on new dates before live use.")
    A("")
    A("## Guardrails & artifacts")
    A("- All inputs read-only derived parquet/csv only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.")
    A(f"- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, "
      f"spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; temp prediction dumps deleted.")
    md_text = "\n".join(L).rstrip() + "\n"

    # ---------------- write artifacts + verify + append master
    write_json(OUT_JSON, result)
    OUT_MD.write_text(md_text, encoding="utf-8")
    log("running verify_study_evidence.py ...")
    vr = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--json"],
                        capture_output=True, text=True)
    try:
        vj = json.loads(vr.stdout)
    except Exception:
        vj = {"result": "UNPARSED", "stdout": vr.stdout[-500:], "stderr": vr.stderr[-500:]}
    log(f"verify rc={vr.returncode} result={vj.get('result')} fails={vj.get('failures')}")
    if vr.returncode == 0 and blind_result == "PROMOTE_OK":
        lines = [
            f"## FBQ-520 verified summary (2026-12-25)",
            f"1. **FBQ-520 NFL receiving-yards YES overs (WR/TE target-share concentration x trailing-script pass volume x man-vs-zone coverage): verdict={verdict}** "
            f"(EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(TESTS)}, BH q<=0.05={n_bh_pass}, Holm q<=0.05={n_holm_pass}; "
            f"B={B_BOOT} gid/ET-date cluster bootstrap; F3 full quote_time_log+results coverage gate={coverage['full_f3_coverage_gate']}).",
            f"2. **Coverage/guardrails:** historical real-vig book 2023-2025 rec-yards WR/TE rows={hist_cov['rows_after_realvig_filter']:,} "
            f"games={hist_cov['games']}, F1 2023->2024 and F2 2023-24->2025 zero gid overlap; "
            f"translated_main_fair used=0; ET slate_date joins, Nov 28-29 excluded; quote_time_log legs={coverage['quote_time_log']['unique_legs']:,} over "
            f"{coverage['quote_time_log']['et_dates']} ET dates, results.jsonl settled={coverage['results_jsonl']['n_settled_binary']:,}; "
            f"quote_time_log has {coverage['quote_time_log']['nfl_player_prop_legs']} NFL player-prop legs and results.jsonl {coverage['results_jsonl']['kxnfl_settled_rows']} settled KXNFL rows.",
            f"3. **F1/F2 OOS vs B1_market_close (real-vig consensus_main):** hist_score_pass={hist_score_pass}; "
            f"best cell={best_hist.get('test_id') if best_hist else '-'} n={best_hist.get('n') if best_hist else '-'} "
            f"delta={fmt(best_hist.get('delta') if best_hist else None,5)} q_BH={fmt(best_hist.get('q_bh') if best_hist else None,3)}; "
            f"creative t2735u PBP features built strictly prior-5 games (target concentration, trailing pass rate, opponent man/zone coverage) gave {len(creative_results)} WF univariate cells.",
            f"4. **F3 Dec-2026 real Kalshi asks & maker:** derived week-16 panel rows={f3_cov_panel['rows_spread_ok']} / {f3_cov_panel['games']} games / {f3_cov_panel['et_dates']} ET dates "
            f"(settled rows={f3_cov_panel['settled_rows']}, {f3_cov_panel['settled_games']} game); f3_roi_pass={f3_roi_pass}; "
            f"shadow maker diagnostic ok={shadow_maker.get('ok')} ET dates={shadow_maker.get('shadow_dates')} (<15) NFL prop rows={shadow_maker.get('shadow_nfl_rows')} => no maker claim.",
            f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator+blind_recompute={blind_result} "
            f"(n={frozen_sum.get('metrics', {}).get('n')}) with temp prediction dumps deleted; read-only derived parquet/csv only (zero SQLite opened); "
            f"no live wiring/API/secrets/bets/git commit/push.",
        ]
        text = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        pat = re.compile(r"\n?## FBQ-520 verified summary \(2026-12-25\)\n(?:[1-5]\.[^\n]*\n){5}")
        text = pat.sub("", text).rstrip() + "\n"
        tmp = str(MASTER) + ".fbq520.tmp"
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
