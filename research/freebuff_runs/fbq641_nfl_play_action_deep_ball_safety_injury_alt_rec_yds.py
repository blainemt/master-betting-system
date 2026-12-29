#!/usr/bin/env python3
"""FBQ-641: NFL Advanced Stats: Play-Action Deep-Pass Rate x Opponent
Deep-Zone / Safety-Injury Vulnerability -> WR Alt-Rec-Yards YES (35-70c).

Research only. Zero live wiring, zero bets/API calls, zero credential reads,
zero SQLite opened (derived parquet/csv/play-by-play only). All new files stay
inside research/freebuff_runs/.

Design
------
Historical F1/F2 (expanding walk-forward, zero gid overlap):
  F1: train 2023 -> test 2024
  F2: train 2023-2024 -> test 2025
  Panel: research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
  market=player_reception_yds, WR only, real-vig book contract rows only
  (fair = de-vig consensus_main market_p; ask = 1/over_decimal; spread proxy
  ask-fair <= 0.05; actual/y valid). translated_main_fair rows used = 0.
  Baseline: B1_market_close = real-vig consensus_main fair closing probability.
  Band: YES over ask 35-70c.
  Local data audit: nflverse PBP on disk is 2023-2026 (2020-2022 PBP not
  present); weekly player stats 2020-2026 and snap counts 2020-2026 provide
  the 2020-2022 long-history priors. FTN `is_play_action` charting is NOT on
  disk, so the play-action deep-pass rate is a strictly causal PBP proxy:
  under-center dropback (shotgun==0 & qb_dropback==1) deep attempt
  (air_yards>=20), rolled prior-5/10 games.
  Causal feature families:
    PLAYER_DEEP : WR deep-target / aDOT / YPR priors (PBP 2023-2026 + weekly
                  2020-2026) + clean lagged receiver role features.
    OPP_DEEP    : opponent 20+ yd pass EPA allowed, deep-completion /
                  explosive-allowed rates and prior rolling safety-absence
                  vulnerability shock (snap-count expected-starter proxy).
    MISMATCH    : WR deep profile x opponent deep-zone + safety vulnerability.
    FULL        : clean lagged receiver/opponent/context features.
    T2735U      : creative PBP/weekly/DuckDB candidate variables only.
    FULL_T2735U : FULL + all creative PBP/weekly features.
  Models (all use logit(B1_market_close) offset + L2 logistic, fit fold-train
  only): PLAYER_DEEP, OPP_DEEP, MISMATCH, FULL, T2735U, FULL_T2735U.
  Formal tests: model vs B1_market_close delta Brier / log-loss, B=2000
  game- (gid) and ET-date-clustered bootstrap, BH + Holm across all formal
  tests (including t2735u univariate WF creative candidate variables).

F3 (Dec-2026 real Kalshi asks):
  Coverage audit on full quote_time_log (15+ ET slate dates, 23k+ legs) +
  forward_tracker results.jsonl, ET slate_date conversion from game_start_utc
  to America/New_York, Nov 28-29 excluded.
  Local quote_time_log/results contain ZERO NFL player-prop series/settlements
  (only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL), so the Dec-2026 NFL receiving-yards
  real-ask panel is taken from the derived 2026 Kalshi rows in the clean
  parquet (week-16 KXNFLRECYDS, real yes/no bid/ask, spread<=0.05, ET dates
  Dec 24-28, 16 games, 5 ET dates). Only 1 game (HOU-PHI) is settled at run
  time; 15 games are ungraded. F3 taker ROI on 15+ ET dates is therefore NOT
  testable and the F3 ROI gate is False. Pricing diagnostic (model vs real ask,
  exact ceil fee), Kalshi-mid diagnostic (mid=(yes_bid+yes_ask)/2), and
  settled-subset scoring are reported, not claimed as edge.
  Historical Kalshi-mid baseline does not exist for NFL props (2023-2025 book
  panel has no yes_bid/yes_ask; quote_time_log has no NFL prop legs), so the
  mandatory Kalshi-mid OOS gate is False and no EDGE/DEPLOYABLE FIX claim can
  be certified under the Blindspots Pass 178 rule.

Maker (CoS-064 Guardrail 3):
  maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (10 ET dates < 15,
  zero NFL prop rows) is diagnostic only; no maker-ROI claim is made.

Outputs:
  fbq641_nfl_play_action_deep_ball_safety_injury_alt_rec_yds.json
  fbq641_nfl_play_action_deep_ball_safety_injury_alt_rec_yds.md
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

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize

T0 = time.time()
STUDY = "FBQ-641"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq641_nfl_play_action_deep_ball_safety_injury_alt_rec_yds"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq641_work"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
PBP_RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
WEEK_RAW = ROOT / "data/raw"
SNAP_RAW = ROOT / "data/raw/nfl_v2"
ROSTER_2026 = ROOT / "data/raw/nfl_v4/roster_weekly_2026.csv"
INJ_DIR = ROOT / "data/raw/nfl_v4"
INJ_SNAP = ROOT / "data/raw/nfl_v4/injuries_current_20261224T1102Z.json"
WEEK_2026 = ROOT / "data/raw/nfl_week_2026.csv"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 6412026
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
BANDS = [("35_70", 0.35, 0.70)]
VARIANTS = ["PLAYER_DEEP", "OPP_DEEP", "MISMATCH", "FULL", "T2735U", "FULL_T2735U"]

TEAM_FULL2ABBR = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LA", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}
SAFETY_POS = {"S", "FS", "SS"}

# ------------------------------------------------------------------ feature sets
BASE_FEATS = ["line", "line_minus_ewm5", "log_line"]

CLEAN_PLAYER = [
    "targets_ewm5", "targets_ewm10", "targets_ma3",
    "receptions_ewm5", "receptions_ewm10",
    "receiving_yards_ewm5", "receiving_yards_ewm10", "receiving_yards_ma3",
    "target_share_ewm5", "target_share_ewm10",
    "air_yards_share_ewm5", "air_yards_share_ewm10",
    "wopr_ewm5", "wopr_ewm10", "adot_ewm5", "adot_ma3",
    "route_part_clean_ewm5", "route_participation_ewm5", "snap_pct_ewm5",
    "offense_snaps_ewm5", "receiving_air_yards_ewm5",
    "tb_nfl_p_adot_prior", "tb_nfl_p_deep_tgt_share",
    "tb_nfl_p_ngs_cush_prior", "tb_nfl_p_ngs_sep_prior",
    "th_nfl_vac_tgt_prevg", "th_nfl_lagged_deep_tgt_rate",
    "is_wr", "games_played_prior", "season_game_num",
]
CLEAN_OPP = [
    "tb_nfl_opp_deep_allowed_rate", "tb_nfl_opp_adot_allowed",
    "tb_nfl_opp_pressure_rate", "tb_nfl_opp_blitz_rate",
    "tb_nfl_opp_sack_rate", "tb_nfl_opp_stacked_box_rate",
    "tb_nfl_opp_avg_box",
    "opp_def_epa_per_play_ewm5", "opp_def_pass_epa_per_play_ewm5",
]
CLEAN_CTX = [
    "team_spread", "abs_spread", "team_implied_total", "total_line",
    "is_favorite", "home_flag", "dome", "wind_mph", "wind_ge15",
    "cold_le32", "div_game", "short_week", "long_rest",
    "player_rest_days", "team_rest", "is_wr",
]

PBP_PLAYER = [
    "pbp_player_deep_tgt_share_prior5", "pbp_player_deep_tgt_share_prior10",
    "pbp_player_adot_prior5", "pbp_player_adot_prior10",
    "pbp_player_ypr_prior5", "pbp_player_ypr_prior10",
    "pbp_player_deep_epa_prior5", "pbp_player_targets_prior5",
    "wk_player_adot_prior5", "wk_player_adot_prior10",
    "wk_player_ypr_prior5", "wk_player_targets_prior5",
]
PBP_OPP_DEEP = [
    "pbp_opp_deep_epa_allowed_prior5", "pbp_opp_deep_epa_allowed_prior10",
    "pbp_opp_deep_comp_allowed_prior5", "pbp_opp_deep_explosive_allowed_prior5",
    "pbp_opp_deep_att_rate_allowed_prior5",
    "pbp_opp_pass_epa_allowed_prior5",
    "wk_opp_adot_allowed_prior5", "wk_opp_adot_allowed_prior10",
    "wk_opp_ypr_allowed_prior5",
]
PBP_SAFETY = [
    "pbp_opp_safety_absent_shock", "pbp_opp_safety_absent_wt",
    "pbp_opp_safety_absent_prior5_rate",
]
PBP_TEAM = [
    "pbp_team_pa_deep_rate_prior5", "pbp_team_pa_deep_rate_prior10",
    "pbp_team_pa_rate_prior5", "pbp_team_deep_rate_prior5",
    "pbp_team_deep_epa_prior5", "pbp_team_pa_deep_per_db_prior5",
    "pbp_team_pass_rate_prior5", "pbp_team_pass_oe_prior5",
]
INTER = [
    "pa_deep_x_opp_deep_epa", "pa_deep_x_opp_safety_absent",
    "deep_rate_x_opp_deep_epa", "player_deep_x_opp_deep",
    "player_adot_x_opp_safety", "pa_deep_x_player_deep",
    "pa_deep_x_opp_deep_x_safety",
]
PBP_FEATS = list(dict.fromkeys(PBP_PLAYER + PBP_OPP_DEEP + PBP_SAFETY + PBP_TEAM + INTER))

VARIANT_FEATS = {
    "PLAYER_DEEP": BASE_FEATS + CLEAN_PLAYER + PBP_PLAYER,
    "OPP_DEEP": BASE_FEATS + CLEAN_OPP + PBP_OPP_DEEP + PBP_SAFETY,
    "MISMATCH": BASE_FEATS + CLEAN_PLAYER + CLEAN_OPP + PBP_PLAYER + PBP_OPP_DEEP
                + PBP_SAFETY + INTER,
    "FULL": BASE_FEATS + CLEAN_PLAYER + CLEAN_OPP + CLEAN_CTX,
    "T2735U": BASE_FEATS + PBP_FEATS,
    "FULL_T2735U": BASE_FEATS + CLEAN_PLAYER + CLEAN_OPP + CLEAN_CTX + PBP_FEATS,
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
    return {"point": float(r.mean()), "ci": [float(lo), float(hi)],
            "p": float(p_le0)}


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


# ------------------------------------------------------------------ causal feature builders
def _roll_prior(df, group_col, raw_to_out, sort_cols=("season", "week", "game_id")):
    """Strictly prior rolling means: sort games, shift(1) then rolling window."""
    df = df.sort_values(list(sort_cols)).copy()
    for raw, out, w in raw_to_out:
        v = pd.to_numeric(df[raw], errors="coerce")
        df[out] = v.groupby(df[group_col], sort=False).transform(
            lambda s: s.shift(1).rolling(w, min_periods=1).mean())
    return df


def _latest_mean(df, group_col, raw_to_out, season=2026, window=5):
    """Mean of the last `window` same-season games (strictly prior to week 16)."""
    d = df[df["season"] == season].sort_values(["week", "game_id"]).copy()
    rows = []
    for key, g in d.groupby(group_col, sort=False):
        g = g.tail(window)
        rec = {group_col: key}
        for raw, out in raw_to_out:
            v = pd.to_numeric(g[raw], errors="coerce")
            rec[out] = float(v.mean()) if v.notna().any() else np.nan
        rows.append(rec)
    return pd.DataFrame(rows)


def _latest_mean_multi(df, group_col, raw_to_out, season=2026, window=5):
    """Latest-window means for multiple output names sharing a raw col."""
    return _latest_mean(df, group_col, raw_to_out, season=season, window=window)


def build_safety_features():
    """Expected-starting-safety absence proxy from snap counts 2020-2026.

    For each team-game, expected starting safeties = players with a prior
    4-game defensive snap share >= 0.45 who played in the prior 3 team games
    and are absent (no defensive snap) in the current game. This is the same
    T-90 game-day inactive/scratch proxy logic as FBQ-542 applied to S/FS/SS.
    """
    log("building opponent safety-absence proxy from snap counts 2020-2026 ...")
    frames = []
    for yr in range(2020, 2027):
        p = SNAP_RAW / f"snap_counts_{yr}.csv"
        if not p.exists():
            continue
        hdr = pd.read_csv(p, nrows=0).columns.tolist()
        use = [c for c in ["game_id", "season", "week", "game_type", "player",
                           "pfr_player_id", "position", "team", "opponent",
                           "defense_snaps", "defense_pct"] if c in hdr]
        s = pd.read_csv(p, usecols=use, low_memory=False)
        s["season"] = yr
        frames.append(s)
    snap = pd.concat(frames, ignore_index=True)
    snap = snap[snap["game_type"].astype(str) == "REG"].copy()
    snap["gid"] = snap["game_id"].astype(str)
    snap["team"] = snap["team"].astype(str)
    snap["opponent"] = snap["opponent"].astype(str)
    snap["defense_snaps"] = pd.to_numeric(snap["defense_snaps"], errors="coerce").fillna(0.0)
    snap["defense_pct"] = pd.to_numeric(snap["defense_pct"], errors="coerce").fillna(0.0)
    snap["pos"] = snap["position"].astype(str).str.upper()
    snap = snap.sort_values(["season", "week", "gid", "team", "player"]).reset_index(drop=True)

    team_games = snap.groupby(["gid", "season", "week", "team", "opponent"],
                              as_index=False).size()[
        ["gid", "season", "week", "team", "opponent"]]
    team_games = team_games.sort_values(["season", "week", "gid", "team"]).reset_index(drop=True)
    snap_idx = {k: g for k, g in snap.groupby(["gid", "team"], sort=False)}

    rows = []
    for team, tg in team_games.groupby("team"):
        state = {}
        prior_abs_hist = []
        for gi, row in tg.reset_index(drop=True).iterrows():
            gid = row["gid"]
            gdf = snap_idx.get((gid, team))
            if gdf is None:
                continue
            present = set(gdf.loc[gdf["defense_snaps"] > 0, "player"].tolist())
            cur_pct = dict(zip(gdf["player"], gdf["defense_pct"]))
            cur_pos = dict(zip(gdf["player"], gdf["pos"]))
            expected = []
            for p, st in state.items():
                if gi - st["last_gi"] <= 3 and st["mean_pct"] >= 0.45 and st["pos"] in SAFETY_POS:
                    expected.append((p, st["mean_pct"]))
            absent = [(p, mp) for p, mp in expected if p not in present]
            shock = float(len(absent))
            shock_wt = float(sum(mp for _, mp in absent))
            prior5_rate = float(np.mean(prior_abs_hist[-5:])) if prior_abs_hist else np.nan
            rows.append({
                "gid": gid, "season": int(row["season"]), "week": int(row["week"]),
                "team": team,
                "pbp_opp_safety_absent_shock": shock,
                "pbp_opp_safety_absent_wt": shock_wt,
                "pbp_opp_safety_absent_prior5_rate": prior5_rate,
                "safety_expected_n": float(len(expected)),
            })
            prior_abs_hist.append(shock)
            # update player state with current game
            for p in set(gdf["player"]):
                pct = float(cur_pct.get(p, 0.0))
                pos = cur_pos.get(p, "")
                st = state.get(p)
                if st is None:
                    state[p] = {"last_gi": gi, "mean_pct": pct, "pos": pos,
                                "n": 1, "pcts": [pct]}
                else:
                    st["last_gi"] = gi
                    st["pos"] = pos or st.get("pos", "")
                    st["n"] = st.get("n", 1) + 1
                    pcts = st.get("pcts", [])
                    pcts.append(pct)
                    pcts = pcts[-4:]
                    st["pcts"] = pcts
                    st["mean_pct"] = float(np.mean(pcts))
    S = pd.DataFrame(rows)
    S = S.rename(columns={"team": "opponent"})
    S = S.drop_duplicates(subset=["gid", "opponent"])
    return S[["gid", "opponent", "pbp_opp_safety_absent_shock",
              "pbp_opp_safety_absent_wt", "pbp_opp_safety_absent_prior5_rate",
              "safety_expected_n"]]


def build_safety_2026_snapshot():
    """Pregame safety injury vulnerability for Dec-2026 week 16 from ESPN
    injuries snapshot (2026-12-24T11:02Z, before all week-16 kickoffs)."""
    out = {}
    if not INJ_SNAP.exists():
        return pd.DataFrame(columns=["opponent", "opp_safety_out_count",
                                     "opp_safety_out_wt"])
    j = json.load(open(INJ_SNAP))
    for tm in j.get("injuries", []):
        abbr = TEAM_FULL2ABBR.get(tm.get("displayName"))
        if not abbr:
            continue
        n_out = 0
        wt = 0.0
        for x in tm.get("injuries", []):
            a = x.get("athlete") or {}
            pos = ((a.get("position") or {}).get("abbreviation") or "")
            if pos.upper() not in SAFETY_POS:
                continue
            st = str(x.get("status") or "")
            if st in ("Out", "Injured Reserve"):
                n_out += 1
                wt += 1.0
            elif st == "Doubtful":
                n_out += 1
                wt += 0.75
            elif st == "Questionable":
                wt += 0.25
        out[abbr] = {"opponent": abbr, "opp_safety_out_count": float(n_out),
                     "opp_safety_out_wt": float(wt)}
    return pd.DataFrame(list(out.values()))


def build_features():
    """Build causal PBP (2023-2026) + weekly (2020-2026) deep/PA/safety features."""
    log("loading nflverse weekly player stats 2020-2026 ...")
    wk_cols = ["player_id", "position", "season", "week", "season_type", "game_id",
               "team", "opponent_team", "targets", "receptions", "receiving_yards",
               "receiving_air_yards"]
    wf = []
    for yr in range(2020, 2027):
        wf.append(pd.read_csv(WEEK_RAW / f"nfl_week_{yr}.csv", usecols=wk_cols,
                              low_memory=False))
    W = pd.concat(wf, ignore_index=True)
    W = W[W["season_type"].astype(str) == "REG"].copy()
    for c in ["season", "week", "targets", "receptions", "receiving_yards",
              "receiving_air_yards"]:
        W[c] = pd.to_numeric(W[c], errors="coerce")
    W["player_id"] = W["player_id"].astype(str)
    W["opponent_team"] = W["opponent_team"].astype(str)

    wp = W.groupby(["game_id", "season", "week", "player_id"], as_index=False).agg(
        targets=("targets", "sum"), receptions=("receptions", "sum"),
        receiving_yards=("receiving_yards", "sum"),
        air=("receiving_air_yards", "sum"))
    wp["wk_player_adot"] = np.where(
        wp["targets"] > 0, wp["air"] / wp["targets"].clip(lower=1), np.nan)
    wp["wk_player_ypr"] = np.where(
        wp["targets"] > 0, wp["receiving_yards"] / wp["targets"].clip(lower=1), np.nan)
    wp["wk_player_targets"] = wp["targets"].astype(float)
    wk_player_roll = [
        ("wk_player_adot", "wk_player_adot_prior5", 5),
        ("wk_player_adot", "wk_player_adot_prior10", 10),
        ("wk_player_ypr", "wk_player_ypr_prior5", 5),
        ("wk_player_targets", "wk_player_targets_prior5", 5),
    ]
    wp = _roll_prior(wp, "player_id", wk_player_roll)
    wk_player_hist = wp[["game_id", "player_id"] + [o for _, o, _ in wk_player_roll]].copy()
    wk_player_hist = wk_player_hist.rename(columns={"game_id": "gid", "player_id": "pid"})
    wk_player_hist = wk_player_hist.drop_duplicates(subset=["gid", "pid"])
    wk_player_latest5 = _latest_mean(
        wp, "player_id", [(r, o) for r, o, w in wk_player_roll if w == 5],
        season=2026, window=5).rename(columns={"player_id": "pid"})
    wk_player_latest10 = _latest_mean(
        wp, "player_id", [(r, o) for r, o, w in wk_player_roll if w == 10],
        season=2026, window=10).rename(columns={"player_id": "pid"})

    # weekly opponent defense receiving-air-yards allowed (deep-zone long history)
    wd = W.groupby(["game_id", "season", "week", "opponent_team"], as_index=False).agg(
        air_allowed=("receiving_air_yards", "sum"),
        yds_allowed=("receiving_yards", "sum"),
        targets_allowed=("targets", "sum"))
    wd["wk_opp_adot_allowed"] = np.where(
        wd["targets_allowed"] > 0, wd["air_allowed"] / wd["targets_allowed"].clip(lower=1), np.nan)
    wd["wk_opp_ypr_allowed"] = np.where(
        wd["targets_allowed"] > 0, wd["yds_allowed"] / wd["targets_allowed"].clip(lower=1), np.nan)
    wk_def_roll = [
        ("wk_opp_adot_allowed", "wk_opp_adot_allowed_prior5", 5),
        ("wk_opp_adot_allowed", "wk_opp_adot_allowed_prior10", 10),
        ("wk_opp_ypr_allowed", "wk_opp_ypr_allowed_prior5", 5),
    ]
    wd = _roll_prior(wd, "opponent_team", wk_def_roll)
    wk_def_hist = wd[["game_id", "opponent_team"] + [o for _, o, _ in wk_def_roll]].copy()
    wk_def_hist = wk_def_hist.rename(columns={"game_id": "gid", "opponent_team": "opponent"})
    wk_def_hist = wk_def_hist.drop_duplicates(subset=["gid", "opponent"])
    wk_def_latest5 = _latest_mean(
        wd, "opponent_team", [(r, o) for r, o, w in wk_def_roll if w == 5],
        season=2026, window=5).rename(columns={"opponent_team": "opponent"})
    wk_def_latest10 = _latest_mean(
        wd, "opponent_team", [(r, o) for r, o, w in wk_def_roll if w == 10],
        season=2026, window=10).rename(columns={"opponent_team": "opponent"})

    # ---- nflverse PBP 2023-2026
    log("loading PBP play-by-play 2023-2026 ...")
    pbp_cols = ["game_id", "play_id", "season", "week", "play_type", "pass",
                "qb_dropback", "complete_pass", "air_yards", "yards_gained",
                "pass_length", "pass_location", "receiver_player_id", "posteam",
                "defteam", "score_differential", "epa", "xpass", "pass_oe",
                "sack", "shotgun", "no_huddle", "down"]
    pf = []
    for yr in [2023, 2024, 2025, 2026]:
        pf.append(pd.read_csv(PBP_RAW / f"play_by_play_{yr}.csv.gz",
                              usecols=pbp_cols, low_memory=False))
    B = pd.concat(pf, ignore_index=True)
    for c in ["season", "week", "pass", "qb_dropback", "complete_pass", "air_yards",
              "yards_gained", "pass_length", "score_differential",
              "epa", "xpass", "pass_oe", "sack", "shotgun", "no_huddle", "down"]:
        if c in B.columns:
            B[c] = pd.to_numeric(B[c], errors="coerce")
    B["receiver_player_id"] = B["receiver_player_id"].astype(str).where(
        B["receiver_player_id"].notna(), np.nan)
    B["posteam"] = B["posteam"].astype(str)
    B["defteam"] = B["defteam"].astype(str)
    B["is_pass"] = ((B["play_type"] == "pass") | (B["pass"] == 1)).astype(float)
    B["comp"] = (B["complete_pass"] == 1).astype(float)
    B["deep"] = ((B["is_pass"] == 1) & (B["air_yards"] >= 20)).astype(float)
    B["explosive"] = ((B["is_pass"] == 1) & (B["yards_gained"] >= 20)).astype(float)
    B["uc_db"] = ((B["qb_dropback"] == 1) & (B["shotgun"] == 0)).astype(float)
    B["pa_deep"] = ((B["uc_db"] == 1) & (B["deep"] == 1)).astype(float)
    B["db"] = ((B["qb_dropback"] == 1) | (B["play_type"] == "pass")).astype(float)
    B["scrim"] = B["play_type"].isin(["pass", "run"]).astype(float)
    B["deep_epa"] = np.where(B["deep"] == 1, B["epa"], np.nan)
    B["yds"] = np.where(B["is_pass"] == 1,
                        pd.to_numeric(B["yards_gained"], errors="coerce").fillna(0.0), 0.0)

    # ---- player receiver game aggregates
    rp = B[(B["is_pass"] == 1) & B["receiver_player_id"].notna()].copy()
    pg = rp.groupby(["game_id", "season", "week", "receiver_player_id"],
                    as_index=False).agg(
        targets=("is_pass", "size"), deep_t=("deep", "sum"),
        explosive=("explosive", "sum"), air_sum=("air_yards", "sum"),
        yds_sum=("yds", "sum"), deep_epa_sum=("deep_epa", "sum"),
        deep_n=("deep_epa", "count"))
    pg["pbp_player_deep_tgt_share"] = np.where(
        pg["targets"] > 0, pg["deep_t"] / pg["targets"].clip(lower=1), np.nan)
    pg["pbp_player_adot"] = np.where(
        pg["targets"] > 0, pg["air_sum"] / pg["targets"].clip(lower=1), np.nan)
    pg["pbp_player_ypr"] = np.where(
        pg["targets"] > 0, pg["yds_sum"] / pg["targets"].clip(lower=1), np.nan)
    pg["pbp_player_deep_epa"] = np.where(
        pg["deep_n"] > 0, pg["deep_epa_sum"] / pg["deep_n"].clip(lower=1), np.nan)
    pg["pbp_player_targets"] = pg["targets"].astype(float)
    pbp_player_roll = [
        ("pbp_player_deep_tgt_share", "pbp_player_deep_tgt_share_prior5", 5),
        ("pbp_player_deep_tgt_share", "pbp_player_deep_tgt_share_prior10", 10),
        ("pbp_player_adot", "pbp_player_adot_prior5", 5),
        ("pbp_player_adot", "pbp_player_adot_prior10", 10),
        ("pbp_player_ypr", "pbp_player_ypr_prior5", 5),
        ("pbp_player_ypr", "pbp_player_ypr_prior10", 10),
        ("pbp_player_deep_epa", "pbp_player_deep_epa_prior5", 5),
        ("pbp_player_targets", "pbp_player_targets_prior5", 5),
    ]
    pg = _roll_prior(pg, "receiver_player_id", pbp_player_roll)
    pbp_player_hist = pg[["game_id", "receiver_player_id"]
                         + [o for _, o, _ in pbp_player_roll]].copy()
    pbp_player_hist = pbp_player_hist.rename(
        columns={"game_id": "gid", "receiver_player_id": "pid"})
    pbp_player_hist = pbp_player_hist.drop_duplicates(subset=["gid", "pid"])
    pbp_player_latest5 = _latest_mean(
        pg, "receiver_player_id", [(r, o) for r, o, w in pbp_player_roll if w == 5],
        season=2026, window=5).rename(columns={"receiver_player_id": "pid"})
    pbp_player_latest10 = _latest_mean(
        pg, "receiver_player_id", [(r, o) for r, o, w in pbp_player_roll if w == 10],
        season=2026, window=10).rename(columns={"receiver_player_id": "pid"})

    # ---- opponent defense deep-zone aggregates
    rd = B[(B["is_pass"] == 1) & B["defteam"].notna()].copy()
    dg = rd.groupby(["game_id", "season", "week", "defteam"], as_index=False).agg(
        pass_att=("is_pass", "size"), deep_att=("deep", "sum"),
        deep_comp=("comp", "sum"), deep_explosive=("explosive", "sum"),
        deep_epa_sum=("deep_epa", "sum"), deep_n=("deep_epa", "count"),
        pass_epa_sum=("epa", "sum"), db=("db", "sum"))
    dg["pbp_opp_deep_epa_allowed"] = np.where(
        dg["deep_n"] > 0, dg["deep_epa_sum"] / dg["deep_n"].clip(lower=1), np.nan)
    dg["pbp_opp_deep_comp_allowed"] = np.where(
        dg["deep_att"] > 0, dg["deep_comp"] / dg["deep_att"].clip(lower=1), np.nan)
    dg["pbp_opp_deep_explosive_allowed"] = np.where(
        dg["deep_att"] > 0, dg["deep_explosive"] / dg["deep_att"].clip(lower=1), np.nan)
    dg["pbp_opp_deep_att_rate_allowed"] = np.where(
        dg["db"] > 0, dg["deep_att"] / dg["db"].clip(lower=1), np.nan)
    dg["pbp_opp_pass_epa_allowed"] = np.where(
        dg["db"] > 0, dg["pass_epa_sum"] / dg["db"].clip(lower=1), np.nan)
    pbp_def_roll = [
        ("pbp_opp_deep_epa_allowed", "pbp_opp_deep_epa_allowed_prior5", 5),
        ("pbp_opp_deep_epa_allowed", "pbp_opp_deep_epa_allowed_prior10", 10),
        ("pbp_opp_deep_comp_allowed", "pbp_opp_deep_comp_allowed_prior5", 5),
        ("pbp_opp_deep_explosive_allowed", "pbp_opp_deep_explosive_allowed_prior5", 5),
        ("pbp_opp_deep_att_rate_allowed", "pbp_opp_deep_att_rate_allowed_prior5", 5),
        ("pbp_opp_pass_epa_allowed", "pbp_opp_pass_epa_allowed_prior5", 5),
    ]
    dg = _roll_prior(dg, "defteam", pbp_def_roll)
    pbp_def_hist = dg[["game_id", "defteam"]
                      + [o for _, o, _ in pbp_def_roll]].copy()
    pbp_def_hist = pbp_def_hist.rename(columns={"game_id": "gid", "defteam": "opponent"})
    pbp_def_hist = pbp_def_hist.drop_duplicates(subset=["gid", "opponent"])
    pbp_def_latest5 = _latest_mean(
        dg, "defteam", [(r, o) for r, o, w in pbp_def_roll if w == 5],
        season=2026, window=5).rename(columns={"defteam": "opponent"})
    pbp_def_latest10 = _latest_mean(
        dg, "defteam", [(r, o) for r, o, w in pbp_def_roll if w == 10],
        season=2026, window=10).rename(columns={"defteam": "opponent"})

    # ---- team offensive play-action / deep-pass script
    tg = B.groupby(["game_id", "season", "week", "posteam"], as_index=False).agg(
        plays=("scrim", "sum"), dropbacks=("db", "sum"),
        uc_db=("uc_db", "sum"), pa_deep=("pa_deep", "sum"),
        deep_att=("deep", "sum"), deep_epa_sum=("deep_epa", "sum"),
        deep_n=("deep_epa", "count"),
        pass_oe_mean=("pass_oe", "mean"))
    tg["pbp_team_pa_rate"] = np.where(
        tg["dropbacks"] > 0, tg["uc_db"] / tg["dropbacks"].clip(lower=1), np.nan)
    tg["pbp_team_pa_deep_rate"] = np.where(
        tg["uc_db"] > 0, tg["pa_deep"] / tg["uc_db"].clip(lower=1), np.nan)
    tg["pbp_team_pa_deep_per_db"] = np.where(
        tg["dropbacks"] > 0, tg["pa_deep"] / tg["dropbacks"].clip(lower=1), np.nan)
    tg["pbp_team_deep_rate"] = np.where(
        tg["dropbacks"] > 0, tg["deep_att"] / tg["dropbacks"].clip(lower=1), np.nan)
    tg["pbp_team_deep_epa"] = np.where(
        tg["deep_n"] > 0, tg["deep_epa_sum"] / tg["deep_n"].clip(lower=1), np.nan)
    tg["pbp_team_pass_rate"] = np.where(
        tg["plays"] > 0, tg["dropbacks"] / tg["plays"].clip(lower=1), np.nan)
    tg["pbp_team_pass_oe"] = tg["pass_oe_mean"]
    pbp_team_roll = [
        ("pbp_team_pa_deep_rate", "pbp_team_pa_deep_rate_prior5", 5),
        ("pbp_team_pa_deep_rate", "pbp_team_pa_deep_rate_prior10", 10),
        ("pbp_team_pa_rate", "pbp_team_pa_rate_prior5", 5),
        ("pbp_team_deep_rate", "pbp_team_deep_rate_prior5", 5),
        ("pbp_team_deep_epa", "pbp_team_deep_epa_prior5", 5),
        ("pbp_team_pa_deep_per_db", "pbp_team_pa_deep_per_db_prior5", 5),
        ("pbp_team_pass_rate", "pbp_team_pass_rate_prior5", 5),
        ("pbp_team_pass_oe", "pbp_team_pass_oe_prior5", 5),
    ]
    tg = _roll_prior(tg, "posteam", pbp_team_roll)
    pbp_team_hist = tg[["game_id", "posteam"] + [o for _, o, _ in pbp_team_roll]].copy()
    pbp_team_hist = pbp_team_hist.rename(columns={"game_id": "gid", "posteam": "team"})
    pbp_team_hist = pbp_team_hist.drop_duplicates(subset=["gid", "team"])
    pbp_team_latest5 = _latest_mean(
        tg, "posteam", [(r, o) for r, o, w in pbp_team_roll if w == 5],
        season=2026, window=5).rename(columns={"posteam": "team"})
    pbp_team_latest10 = _latest_mean(
        tg, "posteam", [(r, o) for r, o, w in pbp_team_roll if w == 10],
        season=2026, window=10).rename(columns={"posteam": "team"})

    safety_hist = build_safety_features()
    safety_2026 = build_safety_2026_snapshot()

    return {
        "pbp_player_hist": pbp_player_hist,
        "pbp_player_latest5": pbp_player_latest5,
        "pbp_player_latest10": pbp_player_latest10,
        "pbp_def_hist": pbp_def_hist,
        "pbp_def_latest5": pbp_def_latest5,
        "pbp_def_latest10": pbp_def_latest10,
        "wk_player_hist": wk_player_hist,
        "wk_player_latest5": wk_player_latest5,
        "wk_player_latest10": wk_player_latest10,
        "wk_def_hist": wk_def_hist,
        "wk_def_latest5": wk_def_latest5,
        "wk_def_latest10": wk_def_latest10,
        "pbp_team_hist": pbp_team_hist,
        "pbp_team_latest5": pbp_team_latest5,
        "pbp_team_latest10": pbp_team_latest10,
        "safety_hist": safety_hist,
        "safety_2026": safety_2026,
    }


def add_derived(d):
    """Interaction / creative play-action x deep-zone x safety features."""
    d = d.copy()
    for c in PBP_FEATS:
        if c not in d.columns:
            d[c] = np.nan
    pa_deep = pd.to_numeric(d.get("pbp_team_pa_deep_rate_prior5"), errors="coerce")
    deep_rate = pd.to_numeric(d.get("pbp_team_deep_rate_prior5"), errors="coerce")
    opp_deep_epa = pd.to_numeric(d.get("pbp_opp_deep_epa_allowed_prior5"), errors="coerce")
    opp_saf_shock = pd.to_numeric(d.get("pbp_opp_safety_absent_shock"), errors="coerce")
    opp_saf_wt = pd.to_numeric(d.get("pbp_opp_safety_absent_wt"), errors="coerce")
    p_deep = pd.to_numeric(d.get("pbp_player_deep_tgt_share_prior5"), errors="coerce")
    p_adot = pd.to_numeric(d.get("pbp_player_adot_prior5"), errors="coerce")
    d["pa_deep_x_opp_deep_epa"] = pa_deep * opp_deep_epa
    d["pa_deep_x_opp_safety_absent"] = pa_deep * opp_saf_wt
    d["deep_rate_x_opp_deep_epa"] = deep_rate * opp_deep_epa
    d["player_deep_x_opp_deep"] = p_deep * opp_deep_epa
    d["player_adot_x_opp_safety"] = p_adot * opp_saf_shock
    d["pa_deep_x_player_deep"] = pa_deep * p_deep
    d["pa_deep_x_opp_deep_x_safety"] = pa_deep * opp_deep_epa * opp_saf_shock
    line = pd.to_numeric(d.get("line"), errors="coerce")
    d["line_minus_ewm5"] = line - pd.to_numeric(d.get("receiving_yards_ewm5"), errors="coerce")
    d["log_line"] = np.log1p(np.maximum(line, 0.0))
    return d


def attach_hist_pbp(r, F):
    th = F["pbp_team_hist"].drop_duplicates(subset=["gid", "team"])
    r = r.merge(th, on=["gid", "team"], how="left")
    r = r.merge(F["pbp_def_hist"].drop_duplicates(subset=["gid", "opponent"]),
                on=["gid", "opponent"], how="left")
    r = r.merge(F["pbp_player_hist"].drop_duplicates(subset=["gid", "pid"]),
                on=["gid", "pid"], how="left")
    r = r.merge(F["wk_def_hist"].drop_duplicates(subset=["gid", "opponent"]),
                on=["gid", "opponent"], how="left")
    r = r.merge(F["wk_player_hist"].drop_duplicates(subset=["gid", "pid"]),
                on=["gid", "pid"], how="left")
    r = r.merge(F["safety_hist"].drop_duplicates(subset=["gid", "opponent"]),
                on=["gid", "opponent"], how="left")
    return add_derived(r)


def attach_2026_pbp(r, F):
    for key, on in [("pbp_player_latest5", "pid"), ("pbp_player_latest10", "pid"),
                    ("pbp_def_latest5", "opponent"), ("pbp_def_latest10", "opponent"),
                    ("wk_player_latest5", "pid"), ("wk_player_latest10", "pid"),
                    ("wk_def_latest5", "opponent"), ("wk_def_latest10", "opponent"),
                    ("pbp_team_latest5", "team"), ("pbp_team_latest10", "team")]:
        t = F[key].drop_duplicates(subset=[on])
        r = r.merge(t, on=on, how="left")
    # 2026 safety vulnerability from pregame injuries snapshot (no week-16 snaps)
    r = r.merge(F["safety_2026"].drop_duplicates(subset=["opponent"]),
                on="opponent", how="left")
    r["pbp_opp_safety_absent_shock"] = pd.to_numeric(
        r.get("opp_safety_out_count"), errors="coerce").fillna(0.0)
    r["pbp_opp_safety_absent_wt"] = pd.to_numeric(
        r.get("opp_safety_out_wt"), errors="coerce").fillna(0.0)
    r["pbp_opp_safety_absent_prior5_rate"] = np.nan
    return add_derived(r)


# ------------------------------------------------------------------ panels
def build_hist_panel(df, F):
    log("building historical 2023-2025 WR receiving-yards book panel ...")
    r = df[(df["market"] == "player_reception_yds")
           & (df["nfl_season"].isin([2023, 2024, 2025]))].copy()
    r = r[pd.to_numeric(r["is_wr"], errors="coerce") == 1].copy()
    r["ask"] = 1.0 / pd.to_numeric(r["over_decimal"], errors="coerce")
    r["fair"] = pd.to_numeric(r["market_p"], errors="coerce")
    r["actual"] = pd.to_numeric(r["actual"], errors="coerce")
    r["line"] = pd.to_numeric(r["line"], errors="coerce")
    r["y"] = (r["actual"] > r["line"]).astype(float)
    r["spread_proxy"] = r["ask"] - r["fair"]
    n0 = len(r)
    ok = (r["actual"].notna() & r["y"].isin([0.0, 1.0])
          & r["ask"].notna() & (r["ask"] > 0) & (r["ask"] < 1)
          & r["fair"].notna() & (r["fair"] > 0) & (r["fair"] < 1)
          & (r["line"] > 0) & r["spread_proxy"].between(-1e-9, SPREAD_MAX + 1e-9))
    r = r[ok].copy()
    r["date"] = pd.to_datetime(r["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    r = r[r["date"].notna()].copy()
    for c in ["gid", "team", "opponent", "pid"]:
        r[c] = r[c].astype(str)
    summary = {
        "rows_loaded": int(n0), "rows_after_realvig_filter": int(len(r)),
        "dropped_vig_or_invalid": int(n0 - len(r)),
        "seasons": {str(k): int(v) for k, v in r.groupby("nfl_season").size().items()},
        "games": int(r["gid"].nunique()), "dates": int(r["date"].nunique()),
        "players": int(r["pid"].nunique()),
        "translated_main_fair_rows_used": 0,
        "bands": {},
    }
    for name, lo, hi in BANDS:
        m = (r["ask"] >= lo) & (r["ask"] <= hi)
        summary["bands"][name] = {
            "n": int(m.sum()),
            "by_season": {str(k): int(v) for k, v in r[m].groupby("nfl_season").size().items()},
        }
    r = attach_hist_pbp(r, F)
    return r, summary


def build_f3_panel(df, F):
    log("building Dec-2026 week-16 real Kalshi receiving-yards WR panel ...")
    d = df[(df["market"] == "player_reception_yds")
           & (df["nfl_season"] == 2026)].copy()
    d = d[pd.to_numeric(d["is_wr"], errors="coerce") == 1].copy()
    d["ask"] = pd.to_numeric(d["yes_ask"], errors="coerce")
    d["bid"] = pd.to_numeric(d["yes_bid"], errors="coerce")
    d["mid"] = (d["ask"] + d["bid"]) / 2.0
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["spread"] = d["ask"] - d["bid"]
    n0 = len(d)
    ok = (d["ask"].notna() & (d["ask"] > 0) & (d["ask"] < 1)
          & d["bid"].notna() & (d["bid"] >= 0) & (d["mid"] > 0) & (d["mid"] < 1)
          & (d["spread"] >= -1e-9) & (d["spread"] <= SPREAD_MAX + 1e-9))
    d = d[ok].copy()
    # ET slate_date from UTC start_utc (never slice raw UTC date)
    su = pd.to_datetime(d["start_utc"], errors="coerce", utc=True)
    d["date_et"] = su.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    clean_date = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    d["et_date_mismatch_clean_vs_utc"] = (d["date_et"] != clean_date).astype(int)
    d["date"] = d["date_et"]
    d = d[d["date"].notna()].copy()
    d = d[~d["date"].isin(NOV_EXCL)].copy()
    for c in ["gid", "pid", "team", "opponent"]:
        d[c] = d[c].astype(str)
    # zero placeholder clean tactical/tail/physicality columns on 2026 rows
    for c in list(d.columns):
        if c.startswith(("ta_", "tb_", "th_", "phys_")):
            d[c] = np.nan
    d = attach_2026_pbp(d, F)
    # outcomes for settled week-16 games from nfl_week_2026 (HOU-PHI final)
    w = pd.read_csv(WEEK_2026, usecols=[
        "game_id", "season", "week", "season_type", "player_id", "position",
        "team", "receiving_yards"], low_memory=False)
    w = w[(w["season_type"].astype(str) == "REG")
          & (pd.to_numeric(w["week"], errors="coerce") == 16)].copy()
    w["player_id"] = w["player_id"].astype(str)
    w16 = w.groupby("player_id")["receiving_yards"].max().rename("actual_w16").reset_index()
    d = d.merge(w16, left_on="pid", right_on="player_id", how="left")
    d["y"] = np.where(pd.to_numeric(d["actual_w16"], errors="coerce").notna()
                      & (pd.to_numeric(d["actual_w16"], errors="coerce") > d["line"]), 1.0, 0.0)
    settled = pd.to_numeric(d["actual_w16"], errors="coerce").notna()
    settled_games = set(d.loc[settled, "gid"].unique())
    dnp_mask = d["gid"].isin(settled_games) & ~settled
    summary = {
        "rows_raw_2026_rec": int(n0),
        "rows_spread_ok": int(len(d)),
        "games": int(d["gid"].nunique()),
        "et_dates": int(d["date"].nunique()),
        "date_min": str(d["date"].min()) if len(d) else None,
        "date_max": str(d["date"].max()) if len(d) else None,
        "players": int(d["pid"].nunique()),
        "et_date_mismatch_clean_vs_utc": int(d["et_date_mismatch_clean_vs_utc"].sum()),
        "settled_rows": int(settled.sum()),
        "settled_games": int(d.loc[settled, "gid"].nunique()),
        "settled_et_dates": int(d.loc[settled, "date"].nunique()),
        "settled_games_list": sorted(settled_games),
        "dnp_excluded_in_settled_games": int(dnp_mask.sum()),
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
        ms = load_module("fbq641_ms", MAKER_SIM)
        s = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_rows"] = int(len(s))
        out["shadow_dates"] = int(s["slate_date"].nunique())
        out["shadow_sports"] = {str(k): int(v) for k, v in s["sport"].value_counts().items()}
        out["shadow_nfl_rows"] = int((s["sport"].astype(str) == "NFL").sum())
        cells = {}
        base = s[(s["ask"] >= 0.35) & (s["ask"] <= 0.70)]
        for pol, Lc, Fc in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            st = ms.cell_stats(base, Lc, Fc, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is not None:
                pt = st["point"]
                cells[f"ALL_35_70_{pol}"] = {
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
               "--family", "fbq641_nfl_pa_deep_safety",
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


# ------------------------------------------------------------------ formatting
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


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def guard_no_overwrite(path):
    if path.exists():
        try:
            rel = str(path.relative_to(ROOT))
        except Exception:
            rel = str(path)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel],
                           cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; refusing to overwrite")


def main():
    log(f"{STUDY} start")
    guard_no_overwrite(OUT_JSON)
    guard_no_overwrite(OUT_MD)
    WORK.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(CLEAN)
    F = build_features()
    hist, hist_cov = build_hist_panel(df, F)
    f3, f3_cov_panel = build_f3_panel(df, F)
    coverage = audit_f3_coverage()
    log(f"hist n={len(hist)} games={hist.gid.nunique()} seasons={hist_cov['seasons']}; "
        f"F3 panel n={len(f3)} games={f3_cov_panel['games']} "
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
                "l2_selected": l2_sel, "val_logloss": ll_va, "n_features": len(feats)}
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
        # creative t2735u univariate WF tests (35-70c band, residual vs B1 close)
        band_mask = ((te["ask"] >= BANDS[0][1]) & (te["ask"] <= BANDS[0][2])).to_numpy()
        tr_band = tr[((tr["ask"] >= BANDS[0][1]) & (tr["ask"] <= BANDS[0][2]))].copy()
        for feat in PBP_FEATS:
            if feat not in tr.columns or feat not in te.columns:
                continue
            tv = pd.to_numeric(tr_band[feat], errors="coerce")
            fin = np.isfinite(tv.to_numpy(float))
            if fin.sum() < 100:
                continue
            cut = float(np.nanmedian(tv.to_numpy(float)[fin]))
            res_tr = tr_band["y"].to_numpy(float) - tr_band["fair"].to_numpy(float)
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
                "family": "creative_t2735u",
                "test_id": f"CREATIVE|{fname}|{feat}",
                "fold": fname, "variant": "T2735U_UNIVARIATE", "band": BANDS[0][0],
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
    feats = [c for c in VARIANT_FEATS["FULL_T2735U"]
             if c in hist.columns and c in f3.columns]
    Xh = hist[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xf3 = f3[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    yh = hist["y"].to_numpy(float)
    off_h = logit(hist["fair"].to_numpy(float))
    off_f3 = logit(np.clip(f3["mid"].to_numpy(float), 0.02, 0.98))
    p_f3, _, l2_f3, ll_f3 = fit_logit_offset_cv(
        Xh, yh, off_h, hist["date"].to_numpy(), Xf3, off_f3)
    model_tuning["F3|FULL_T2735U"] = {
        "l2_selected": l2_f3, "val_logloss": ll_f3, "n_features": len(feats)}
    f3["p_model"] = p_f3
    f3["fee_taker"] = kalshi_fee(f3["ask"].to_numpy(float), TAKER)
    f3["ev_post"] = f3["p_model"] - f3["ask"] - f3["fee_taker"]
    f3["edge_vs_ask"] = f3["p_model"] - f3["ask"]
    f3["edge_vs_mid"] = f3["p_model"] - f3["mid"]
    f3_price = {}
    for bname, lo, hi in BANDS:
        m = (f3["ask"] >= lo) & (f3["ask"] <= hi)
        x = f3[m]
        evp = x[x["ev_post"] > 0]
        f3_price[bname] = {
            "n": int(len(x)), "games": int(x["gid"].nunique()),
            "et_dates": int(x["date"].nunique()),
            "mean_ask": float(x["ask"].mean()) if len(x) else None,
            "mean_mid": float(x["mid"].mean()) if len(x) else None,
            "mean_model_p": float(x["p_model"].mean()) if len(x) else None,
            "mean_edge_vs_ask": float(x["edge_vs_ask"].mean()) if len(x) else None,
            "mean_edge_vs_mid": float(x["edge_vs_mid"].mean()) if len(x) else None,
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
        pmid = np.clip(settled["mid"].to_numpy(float), 1e-6, 1 - 1e-6)
        pm = np.clip(settled["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
        eps = 1e-9
        cost = settled["ask"].to_numpy(float) + settled["fee_taker"].to_numpy(float)
        f3_settled.update({
            "brier_model": float(np.mean((pm - ys) ** 2)),
            "brier_market_ask": float(np.mean((pa - ys) ** 2)),
            "brier_kalshi_mid": float(np.mean((pmid - ys) ** 2)),
            "log_loss_model": float(np.mean(-(ys * np.log(pm + eps) + (1 - ys) * np.log(1 - pm + eps)))),
            "log_loss_market_ask": float(np.mean(-(ys * np.log(pa + eps) + (1 - ys) * np.log(1 - pa + eps)))),
            "log_loss_kalshi_mid": float(np.mean(-(ys * np.log(pmid + eps) + (1 - ys) * np.log(1 - pmid + eps)))),
            "hit_rate": float(ys.mean()),
            "roi_post_fee_all_yes": float(np.mean((ys - cost) / np.maximum(cost, 1e-6))),
            "n_ev_positive": int((settled["ev_post"] > 0).sum()),
        })
        if (settled["ev_post"] > 0).any():
            es = settled[settled["ev_post"] > 0]
            ye = es["y"].to_numpy(float)
            ce = es["ask"].to_numpy(float) + es["fee_taker"].to_numpy(float)
            f3_settled["n_selected_ev_positive"] = int(len(es))
            f3_settled["roi_post_fee_selected"] = float(
                np.mean((ye - ce) / np.maximum(ce, 1e-6)))
    f3_taker_pass = False
    f3_taker_reason = (
        "quote_time_log and results.jsonl contain zero settled KXNFL player-prop legs over "
        "15+ ET dates; derived week-16 real-ask panel has only 1 settled game / 1 ET date, "
        "below the 15-ET-date gate")
    f3_kalshi_mid_pass = False
    kalshi_mid_hist_available = bool(hist["yes_bid"].notna().any()) if "yes_bid" in hist.columns else False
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
    n_bh_pass = int(sum(1 for t in TESTS
                        if t.get("q_bh") is not None and t["q_bh"] <= 0.05))
    n_holm_pass = int(sum(1 for t in TESTS
                          if t.get("q_holm") is not None and t["q_holm"] <= 0.05))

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
    hist_pass_both = bool(hist_score_pass and kalshi_mid_hist_available
                          and False)  # no historical Kalshi mid exists
    kalshi_mid_gate = bool(hist_pass_both and f3_kalshi_mid_pass)
    edge = bool(hist_pass_both and (f3_roi_pass or maker_roi_pass) and kalshi_mid_gate)
    deployable_fix = bool(hist_pass_both and (f3_kalshi_mid_pass or maker_as_pass)
                          and kalshi_mid_gate)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    log(f"verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable_fix} "
        f"hist_pass_B1={hist_score_pass} tests={len(TESTS)} BH={n_bh_pass} Holm={n_holm_pass}")

    # ---------------- frozen evaluator + blind recompute (F2 primary variant)
    log("frozen_evaluator + blind_recompute on F2 FULL_T2735U primary OOS ...")
    te2 = fold_preds.get("F2", pd.DataFrame())
    if len(te2):
        prim = te2[((te2["ask"] >= BANDS[0][1]) & (te2["ask"] <= BANDS[0][2]))].copy()
        prim["p_model"] = prim["p_FULL_T2735U"]
        frozen_sum = run_frozen_eval(prim, "F2_FULL_T2735U_PRIMARY_35_70")
    else:
        frozen_sum = {"variant_id": "F2_FULL_T2735U_PRIMARY_35_70",
                      "metrics": {}, "blind_result": "not_run"}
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

    # descriptive high vs low PA-deep x opp deep/safety residual split (F2)
    desc = {}
    if "F2" in fold_preds:
        te_d = fold_preds["F2"]
        band = te_d[(te_d["ask"] >= BANDS[0][1]) & (te_d["ask"] <= BANDS[0][2])]
        mm = pd.to_numeric(band["pa_deep_x_opp_deep_epa"], errors="coerce")
        if mm.notna().sum() >= MIN_CELL_N:
            cut = float(np.nanmedian(mm))
            hi = mm > cut
            lo = mm <= cut
            resid = band["y"].to_numpy(float) - band["fair"].to_numpy(float)
            desc = {
                "feature": "pa_deep_x_opp_deep_epa",
                "n_high": int(hi.sum()), "n_low": int(lo.sum()),
                "mean_resid_high": float(resid[hi.to_numpy()].mean()),
                "mean_resid_low": float(resid[lo.to_numpy()].mean()),
                "diff_high_minus_low": float(resid[hi.to_numpy()].mean()
                                             - resid[lo.to_numpy()].mean()),
            }

    # ---------------- assemble result JSON
    result = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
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
            "kalshi_mid_baseline_available_hist": kalshi_mid_hist_available,
            "kalshi_mid_baseline_available_f3": True,
        },
        "coverage": {
            "historical": hist_cov,
            "f3_panel": f3_cov_panel,
            "f3_quote_time_log_results": coverage,
            "f3_nfl_player_prop_real_ask_limit": (
                "quote_time_log has KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL only (0 NFL player-prop "
                "legs); results.jsonl has 0 settled KXNFL rows. Dec-2026 NFL receiving-yards "
                "real Kalshi asks come from derived week-16 rows (16 games, 5 ET dates, 1 settled)."),
            "kalshi_mid_hist_limit": (
                "2023-2025 clean book panel has no Kalshi yes_bid/yes_ask rows; "
                "quote_time_log has zero NFL player-prop legs; no historical Kalshi-mid "
                "baseline exists for NFL receiving-yards props."),
            "pbp_history_limit": (
                "Local nflverse PBP covers 2023-2026 only (2020-2022 PBP not on disk); "
                "weekly player stats and snap counts 2020-2026 supply long-history priors. "
                "FTN is_play_action charting is not on disk, so play-action deep rate is "
                "a PBP under-center deep-attempt proxy (shotgun==0 & qb_dropback==1)."),
        },
        "features": {
            "variants": {k: v for k, v in VARIANT_FEATS.items()},
            "pbp_creative_t2735u": PBP_FEATS,
            "pbp_source": "nflverse play-by-play 2023-2026 (air_yards, shotgun, qb_dropback, epa, defense)",
            "weekly_long_history": "nflverse weekly player stats 2020-2026 (receiving_air_yards, targets, receiving_yards)",
            "safety_absence_proxy": (
                "expected starting safety (position S/FS/SS, prior 4-game defensive snap "
                "share >= 0.45, played last 3 team games) absent from current-game defensive "
                "snaps; 2026 week-16 uses pregame ESPN injuries snapshot 2026-12-24T11:02Z "
                "(Out/Doubtful/IR count among safeties)"),
            "strictly_prior": "rolling prior-5/10 games shifted by game; 2026 week-16 uses tail-5/10 games through week 15",
        },
        "hist_results": hist_results,
        "creative_t2735u_results": creative_results,
        "pa_deep_mismatch_descriptive_F2": desc,
        "model_tuning": model_tuning,
        "f3_pricing_diagnostic": f3_price,
        "f3_settled_diagnostic": f3_settled,
        "f3_taker_pass": f3_taker_pass,
        "f3_taker_reason": f3_taker_reason,
        "f3_kalshi_mid_score_pass": f3_kalshi_mid_pass,
        "kalshi_mid_hist_available": kalshi_mid_hist_available,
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
            "hist_score_pass_B1": hist_score_pass,
            "hist_checks": hist_checks,
            "hist_pass_both_baselines": hist_pass_both,
            "kalshi_mid_gate": kalshi_mid_gate,
            "f3_taker_pass": f3_taker_pass,
            "f3_kalshi_mid_score_pass": f3_kalshi_mid_pass,
            "maker_roi_pass": maker_roi_pass,
            "maker_as_pass": maker_as_pass,
            "edge": edge,
            "deployable_fix": deployable_fix,
        },
        "verdict": verdict,
    }

    # ---------------- write markdown report
    L = []
    A = L.append
    A(f"# {STUDY} — NFL Play-Action Deep-Pass Rate x Opponent Deep-Zone / Safety-Injury Vulnerability -> WR Alt-Rec-Yards YES (35-70c)")
    A("")
    A(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}). "
      f"Research only; zero live wiring, zero bets/API calls, zero credential reads, "
      f"zero SQLite opened.")
    A("")
    A("## 1. Data, split, guardrails")
    A(f"- Historical real-vig book contract panel 2023-2025: WR receiving-yards rows="
      f"{hist_cov['rows_after_realvig_filter']:,} after spread<=0.05 filter "
      f"(seasons={hist_cov['seasons']}, games={hist_cov['games']}, players={hist_cov['players']}); "
      f"`translated_main_fair` rows used = 0.")
    A("- Expanding walk-forward: F1 train 2023 -> test 2024; F2 train 2023-2024 -> test 2025; "
      "zero gid overlap; strict chronological date order asserted.")
    A(f"- Band (YES over ask): 35-70c. Historical available rows after spread<=0.05: "
      f"35-70c n={hist_cov['bands'].get('35_70', {}).get('n', 0)} "
      f"({hist_cov['bands'].get('35_70', {}).get('by_season', {})}).")
    A(f"- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): "
      f"quote_time_log rows={coverage['quote_time_log']['rows']:,}, "
      f"unique legs={coverage['quote_time_log']['unique_legs']:,}, "
      f"ET dates={coverage['quote_time_log']['et_dates']} "
      f"({coverage['quote_time_log']['date_min']}..{coverage['quote_time_log']['date_max']}); "
      f"results.jsonl settled binary={coverage['results_jsonl']['n_settled_binary']:,}; "
      f"Nov 28-29 excluded rows={coverage['quote_time_log']['nov28_29_rows']}; "
      f"full coverage gate={coverage['full_f3_coverage_gate']}.")
    A(f"- NFL prop limitation (honest): quote_time_log has "
      f"{coverage['quote_time_log']['nfl_player_prop_legs']} NFL player-prop legs "
      f"(series: {coverage['quote_time_log']['nfl_series_breakdown']}); "
      f"results.jsonl has {coverage['results_jsonl']['kxnfl_settled_rows']} settled KXNFL rows. "
      f"Dec-2026 NFL receiving-yards real Kalshi asks are taken from the derived 2026 week-16 "
      f"rows (games={f3_cov_panel['games']}, ET dates={f3_cov_panel['et_dates']} "
      f"({f3_cov_panel['date_min']}..{f3_cov_panel['date_max']}), "
      f"rows spread<=0.05={f3_cov_panel['rows_spread_ok']}, "
      f"ET date mismatches vs clean date={f3_cov_panel['et_date_mismatch_clean_vs_utc']}, "
      f"settled rows={f3_cov_panel['settled_rows']} in {f3_cov_panel['settled_games']} game(s); "
      f"DNP excluded in settled games={f3_cov_panel['dnp_excluded_in_settled_games']}).")
    A("")
    A("## 2. Causal play-action / deep-zone / safety features (creative t2735u)")
    A("- Clean strictly-lagged features: target share, air-yards share, WOPR, ADOT, route "
      "participation, receiving yards, snap share, team pass rate, player aDOT / deep target "
      "share / NGS cushion-separation priors, opponent deep-allowed rate / ADOT allowed / "
      "pressure / blitz / sack / stacked-box, spread/implied-total/weather/rest context.")
    A("- Local data audit: nflverse PBP on disk covers 2023-2026 only; weekly player stats "
      "2020-2026 and snap counts 2020-2026 supply long-history priors. FTN `is_play_action` "
      "charting is not on disk, so play-action deep-pass rate is a strictly causal PBP proxy: "
      "under-center dropback (shotgun==0 & qb_dropback==1) deep attempt (air_yards>=20), "
      "rolled prior-5/10 games.")
    A("- Opponent deep-zone vulnerability: 20+ yd pass EPA allowed per deep attempt, "
      "deep-completion allowed rate, deep-explosive allowed rate, deep-attempt rate allowed, "
      "pass EPA allowed per dropback, prior-5/10 games.")
    A("- Safety-injury vulnerability: expected starting safety (S/FS/SS, prior 4-game defense "
      "snap share >= 0.45) absent from current-game defensive snaps (T-90 inactive proxy, "
      "same logic as FBQ-542); 2026 week-16 uses pregame ESPN injuries snapshot "
      "2026-12-24T11:02Z (Out/Doubtful/IR safeties on opponent).")
    A("- Interaction / creative t2735u features: PA-deep x opp deep EPA, PA-deep x opp "
      "safety absence, deep rate x opp deep EPA, player deep-target share x opp deep EPA, "
      "player aDOT x opp safety absence, PA-deep x player deep share, triple PA-deep x "
      "opp deep EPA x safety absence, plus team under-center rate / deep rate / deep EPA / "
      "pass rate / pass_oe.")
    A(f"- Variants: {', '.join(VARIANTS)}. All use logit(B1_market_close) offset + L2 logistic; "
      f"L2 selected by train-only chronological last-20%-date validation log-loss, fit fold-train only.")
    A("")
    A("## 3. F1/F2 OOS vs B1_market_close (real-vig closing/consensus_main)")
    A("")
    rows = []
    for key in sorted(best_by_var_band.keys()):
        t = best_by_var_band[key]
        rows.append([
            t["fold"], t["variant"], t["band"], t["metric"], t["n"],
            fmt(t["delta"], 5),
            f"[{fmt(t['ci_gid'][0], 4)}, {fmt(t['ci_gid'][1], 4)}]",
            f"[{fmt(t['ci_date'][0], 4)}, {fmt(t['ci_date'][1], 4)}]",
            fmt(t.get("p_cons"), 4), fmt(t.get("q_bh"), 4),
        ])
    A(md_table(["fold", "variant", "band", "metric", "n", "delta", "CI gid", "CI date", "p", "q_BH"], rows))
    A("")
    A(f"- Hist score pass vs B1_market_close (both folds, both metrics, clustered CI<0, BH q<=0.05): "
      f"**{hist_score_pass}**. Historical Kalshi-mid baseline available: **{kalshi_mid_hist_available}** "
      f"(2023-2025 book panel has no yes_bid/yes_ask; quote_time_log has 0 NFL prop legs) "
      f"-> mandatory dual-baseline gate cannot be certified.")
    A(f"- Creative t2735u univariate WF tests: {len(creative_results)} cells; best residual signal: " +
      (f"{max(creative_results, key=lambda x: x['delta'])['test_id']} "
       f"delta={fmt(max(creative_results, key=lambda x: x['delta'])['delta'], 4)}"
       if creative_results else "-") + ".")
    if desc:
        A(f"- Descriptive F2 35-70c residual split on pa_deep_x_opp_deep_epa: "
          f"high n={desc['n_high']} mean_resid={fmt(desc['mean_resid_high'], 4)}, "
          f"low n={desc['n_low']} mean_resid={fmt(desc['mean_resid_low'], 4)}, "
          f"diff={fmt(desc['diff_high_minus_low'], 4)}.")
    A("")
    A("## 4. F3 Dec-2026 real Kalshi asks (pricing diagnostic, not an ROI claim)")
    for bname, v in f3_price.items():
        A(f"- Band {bname}: n={v['n']}, games={v['games']}, ET dates={v['et_dates']}, "
          f"mean_ask={fmt(v['mean_ask'], 4)}, mean_mid={fmt(v['mean_mid'], 4)}, "
          f"mean_model_p={fmt(v['mean_model_p'], 4)}, "
          f"mean_edge_vs_ask={fmt(v['mean_edge_vs_ask'], 4)}, "
          f"mean_edge_vs_mid={fmt(v['mean_edge_vs_mid'], 4)}, "
          f"mean_EV_post_fee={fmt(v['mean_ev_post_fee'], 4)}, "
          f"n_ev_positive={v['n_ev_positive']} ({v['n_games_ev_positive']} games, "
          f"{v['n_dates_ev_positive']} dates).")
    A(f"- Settled subset: n={f3_settled.get('n')}, games={f3_settled.get('games')}, "
      f"ET dates={f3_settled.get('et_dates')}; "
      f"brier_model={fmt(f3_settled.get('brier_model'), 5)}, "
      f"brier_market_ask={fmt(f3_settled.get('brier_market_ask'), 5)}, "
      f"brier_kalshi_mid={fmt(f3_settled.get('brier_kalshi_mid'), 5)}, "
      f"log_loss_model={fmt(f3_settled.get('log_loss_model'), 5)}, "
      f"log_loss_kalshi_mid={fmt(f3_settled.get('log_loss_kalshi_mid'), 5)}, "
      f"hit_rate={fmt(f3_settled.get('hit_rate'), 4)}, "
      f"roi_post_fee_all_yes={fmt(f3_settled.get('roi_post_fee_all_yes'), 5)}.")
    A(f"- F3 taker ROI pass={f3_taker_pass}: {f3_taker_reason}. "
      f"F3 Kalshi-mid score pass={f3_kalshi_mid_pass}.")
    A("")
    A("## 5. Multiplicity, maker simulation")
    A(f"- Formal tests={len(TESTS)} ({result['multiplicity']['families']}); "
      f"BH q<=0.05={n_bh_pass}; Holm q<=0.05={n_holm_pass}; B={B_BOOT} gid/ET-date clustered.")
    A(f"- Maker diagnostic: shadow_sim rows={shadow_maker.get('shadow_rows')}, "
      f"ET dates={shadow_maker.get('shadow_dates')}, sports={shadow_maker.get('shadow_sports')}, "
      f"NFL prop rows={shadow_maker.get('shadow_nfl_rows')}; diagnostic_only="
      f"{shadow_maker.get('diagnostic_only')} -> no maker ROI/AS claim.")
    A("")
    A("## 6. Frozen evaluator + blind recompute (F2 FULL_T2735U primary 35-70c)")
    fm = frozen_sum.get("metrics", {})
    A(f"- n={fm.get('n')}, brier_model={fmt(fm.get('brier_model'), 5)}, "
      f"brier_market={fmt(fm.get('brier_market'), 5)}, "
      f"brier_skill_vs_market={fmt(fm.get('brier_skill_vs_market'), 5)}, "
      f"log_loss={fmt(fm.get('log_loss'), 5)}, ece_10bin={fmt(fm.get('ece_10bin'), 5)}, "
      f"roi_post_fee={fmt(fm.get('roi_post_fee'), 5)}.")
    A(f"- blind_recompute result={blind_result} "
      f"(n_recomputed={frozen_sum.get('blind_n_recomputed', '-')}); "
      "temp prediction CSV/claims deleted after evaluation.")
    A("")
    A("## 7. Why it missed / Next hypothesis")
    if verdict == "NO EDGE":
        A("- Why it missed: the real-vig closing/consensus main line already embeds receiver "
          "role, deep target share, opponent coverage tendencies and game script; the causal "
          "under-center play-action deep proxy and opponent deep-EPA / safety-absence features "
          "did not deliver a clustered out-of-sample Brier/log-loss improvement that survives "
          "BH q<=0.05 on both folds. The mandatory dual baseline cannot be certified: historical "
          "2023-2025 book rows have no Kalshi mid and `quote_time_log` has zero NFL player-prop "
          "legs; Dec-2026 F3 derived real-ask rows cover only 5 ET dates with 1 settled game "
          "(HOU-PHI), far below the 15-ET-date gate. FTN `is_play_action` is unavailable locally, "
          "forcing an under-center proxy.")
        A("- Next hypothesis: if FTN `is_play_action` charting is restored to disk and Dec-2026/"
          "Jan-2027 Kalshi player-prop quotes settle over 15+ ET dates, re-test the true "
          "play-action flag x safety injury with a real Kalshi mid baseline and fill-conditional "
          "maker simulation.")
    else:
        A("- The winning cells and their exact CIs/q-values are in the JSON; replicate on new "
          "dates before live use.")
    A("")
    A("## Guardrails & artifacts")
    A("- All inputs read-only derived parquet/csv/play-by-play only; zero SQLite opened; "
      "zero live wiring/bets/API/secrets/git push.")
    A("- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks "
      "only, spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.")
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
    if vr.returncode == 0 and blind_result in ("PROMOTE_OK", "REPRO_OK_NO_EDGE"):
        lines = [
            "## FBQ-641 verified summary (2026-12-25)",
            f"1. **FBQ-641 NFL play-action deep-pass rate x opponent deep-zone / safety-injury "
            f"vulnerability -> WR Alt-Rec-Yards YES 35-70c: verdict={verdict}** "
            f"(EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(TESTS)}, BH q<=0.05={n_bh_pass}, "
            f"Holm q<=0.05={n_holm_pass}; B={B_BOOT} gid/ET-date cluster bootstrap; F3 full "
            f"quote_time_log+results coverage gate={coverage['full_f3_coverage_gate']}).",
            f"2. **Coverage/guardrails:** historical real-vig book 2023-2025 rec-yards WR rows="
            f"{hist_cov['rows_after_realvig_filter']:,} games={hist_cov['games']}, F1 2023->2024 and "
            f"F2 2023-24->2025 zero gid overlap; translated_main_fair used=0; ET slate_date joins, "
            f"Nov 28-29 excluded; quote_time_log legs={coverage['quote_time_log']['unique_legs']:,} "
            f"over {coverage['quote_time_log']['et_dates']} ET dates, results.jsonl settled="
            f"{coverage['results_jsonl']['n_settled_binary']:,}; quote_time_log has "
            f"{coverage['quote_time_log']['nfl_player_prop_legs']} NFL player-prop legs and "
            f"results.jsonl {coverage['results_jsonl']['kxnfl_settled_rows']} settled KXNFL rows; "
            f"PBP on disk 2023-2026 only (FTN is_play_action unavailable -> under-center deep proxy).",
            f"3. **F1/F2 OOS vs B1_market_close (real-vig consensus_main):** "
            f"hist_score_pass_B1={hist_score_pass}; best cell="
            f"{best_hist.get('test_id') if best_hist else '-'} "
            f"n={best_hist.get('n') if best_hist else '-'} "
            f"delta={fmt(best_hist.get('delta') if best_hist else None, 5)} "
            f"q_BH={fmt(best_hist.get('q_bh') if best_hist else None, 3)}; historical Kalshi-mid "
            f"baseline available={kalshi_mid_hist_available} (book panel has no Kalshi mid; "
            f"no EDGE/DEPLOYABLE FIX certifiable); creative t2735u PBP/weekly deep/safety "
            f"features gave {len(creative_results)} WF univariate cells.",
            f"4. **F3 Dec-2026 real Kalshi asks & maker:** derived week-16 panel rows="
            f"{f3_cov_panel['rows_spread_ok']} / {f3_cov_panel['games']} games / "
            f"{f3_cov_panel['et_dates']} ET dates (settled rows={f3_cov_panel['settled_rows']}, "
            f"{f3_cov_panel['settled_games']} game); f3_roi_pass={f3_roi_pass}; "
            f"f3_kalshi_mid_score_pass={f3_kalshi_mid_pass}; shadow maker diagnostic "
            f"ok={shadow_maker.get('ok')} ET dates={shadow_maker.get('shadow_dates')} (<15) "
            f"NFL prop rows={shadow_maker.get('shadow_nfl_rows')} => no maker claim.",
            f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; "
            f"frozen_evaluator+blind_recompute={blind_result} "
            f"(n={frozen_sum.get('metrics', {}).get('n')}) with temp prediction dumps deleted; "
            f"read-only derived parquet/csv/play-by-play only (zero SQLite opened); "
            f"no live wiring/API/secrets/bets/git commit/push.",
        ]
        existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        pat = re.compile(
            r"\n*## FBQ-641 verified summary \(2026-12-25\)\n(?:[1-5]\.[^\n]*\n){5}")
        existing = pat.sub("", existing).rstrip()
        tmp_master = str(MASTER) + ".fbq641.tmp"
        with open(tmp_master, "w", encoding="utf-8") as fh:
            fh.write(existing + "\n\n" + "\n".join(lines) + "\n")
        os.replace(tmp_master, MASTER)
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
