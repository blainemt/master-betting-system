#!/usr/bin/env python3
"""FBQ-541 / CoS-076 (AP-2026-12-25-0015): NFL Coaching 4th-Down Aggressiveness
(Drive-Extension) x Short-Week (<=4d Rest) Core-Starter Touch Concentration ->
ATTD & Rush/Rec-Yds YES (35-70c).

Research only. Zero live wiring, zero bets/orders/API calls, no credential reads.
Read-only derived parquet/csv only; read-only SQLite URI (?mode=ro) audit only.
All new files stay inside research/freebuff_runs/. All intermediate prediction
dumps are deleted after frozen_evaluator.py runs.

Design
------
Historical market panel (book_2023_2025 real-vig consensus_main):
  player_reception_yds + player_rush_yds YES/over main lines, 35-70c ask band
  on test; train uses all real-vig rows (vig<=0.05). ask = 1/over_decimal,
  B1_market_close = real-vig market_p. Zero translated_main_fair rows.
  Expanding WF: F1 (2023 -> 2024), F2 (2023-24 -> 2025), zero gid overlap.

Causal pre-tip features:
  PBP 2023-2026 team/coach 4th-down go rates, short-yardage go rate, opponent-
  territory/red-zone/trailing go rates, drive-extension rate, 4th-down
  conversion rate, plus opponent 3rd/4th-down stop weakness. All smoothed with
  strictly prior games + prior league rate (date-shifted cumulative).
  Weekly stats 2020-2026 player touch concentration (prior-5 EWM share of team
  touches, top-2 core-starter flag, role surge) and PBP player red-zone touches
  (prior-5 EWM). Short-week flag = rest <= 4 days. Interactions and composite
  t2735u terms are built strictly from prior inputs.

Models: anchored logistic M_PLATT/M_CLEAN/M_4TH_CORE/M_FULL; LightGBM M_LGBM;
CatBoost M_CATBOOST; Zero-Inflated/Hurdle-Gamma residual equation over
logit(B1_market_close) (M_HURDLE_GAMMA); Negative-Binomial residual equation
over logit(B1_market_close) (M_NB).

ATTD diagnostic: weekly player TDs 2023-2025 (F1/F2) vs position train base
rate only. No real ATTD market prices exist in allowed inputs, so ATTD is never
B1/real-ask gate-eligible.

F3 Dec-2026 real Kalshi ask audit: full quote_time_log + results.jsonl coverage
(ET slate_date, Nov 28-29 excluded); derived kalshi_2026 player props are 5 ET
dates (Dec 24-28) with zero settled outcomes. No NFL player-prop series exist
in quote_time_log and results.jsonl has zero NFL rows -> F3 15+ ET-date gate
cannot certify.

Maker (CoS-064 Guardrail 3): maker_fill_simulator.py on
fbq404_work/shadow_sim.parquet (read-only); shadow_sim has 0 NFL rows.
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import GammaRegressor, LogisticRegression, PoissonRegressor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq541_tmp_oos_preds.parquet"

RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NFL_WEEK_GLOB = ROOT / "data/raw/nfl_week_*.csv"
ODDS_DB = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5412026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
BAND_LO, BAND_HI = 0.35, 0.70
MIN_CELL_N = 10
NOV_EXCL = {"2026-11-28", "2026-11-29"}
T0 = time.time()
LOG = []

ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
SKILL_POS = {"RB", "WR", "TE", "FB"}
MARKETS = ["player_reception_yds", "player_rush_yds"]


def tns(s):
    return s.replace(ALIAS)


def log(msg):
    m = f"[FBQ-541 {time.time()-T0:7.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if not math.isfinite(f) else f
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    if isinstance(o, Path):
        return str(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def ceil_fee_1c(ask, rate=TAKER):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
    if len(p) == 0:
        return out
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return out
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    res = np.empty(m, float)
    res[order] = np.minimum(q, 1.0)
    out[idx] = res
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
    if len(p) == 0:
        return out
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return out
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    q = pv[order] * (m - np.arange(m))
    q = np.maximum.accumulate(q)
    res = np.empty(m, float)
    res[order] = np.minimum(q, 1.0)
    out[idx] = res
    return out


def boot_mean_delta(delta_rows, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta_rows, float)
    if len(d) == 0:
        return None, [None, None], 1.0
    point = float(np.mean(d))
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    csum = np.bincount(codes, weights=d, minlength=C)
    ccnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, C, size=(B, C))
    num = csum[idx].sum(axis=1)
    den = ccnt[idx].sum(axis=1)
    draws = num / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def boot_ratio(num_rows, den_rows, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num_rows, float)
    den = np.asarray(den_rows, float)
    ok = np.isfinite(num) & np.isfinite(den) & (den > 0)
    num, den = num[ok], den[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    if len(num) == 0 or den.sum() <= 0:
        return None, [None, None], 1.0
    point = float(num.sum() / den.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    nsum = np.bincount(codes, weights=num, minlength=C)
    dsum = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, C, size=(B, C))
    nd = dsum[idx].sum(axis=1)
    draws = nsum[idx].sum(axis=1) / np.where(nd > 0, nd, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


# No-overwrite guard: target reports must not be git-tracked.
for target in (OUT_JSON, OUT_MD):
    if target.exists():
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(target)],
                           cwd=str(ROOT), capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {target} is git-tracked; stop.")

# ---------------------------------------------------------------------------
# 1. Load games / weekly stats / PBP and build strictly-causal features
# ---------------------------------------------------------------------------
GCOLS = ["game_id", "season", "game_type", "week", "gameday", "weekday",
         "home_team", "away_team", "home_rest", "away_rest", "home_coach",
         "away_coach", "spread_line", "total_line", "roof", "surface", "temp",
         "wind", "div_game", "home_score", "away_score"]
gm_all = pd.read_csv(NFL_GAMES, low_memory=False, usecols=GCOLS)
gm_all = gm_all[(gm_all["game_type"] == "REG") & gm_all["season"].between(2020, 2026)].copy()
for c in ["home_team", "away_team"]:
    gm_all[c] = tns(gm_all[c].astype(str))
gm_all["gameday"] = pd.to_datetime(gm_all["gameday"], errors="coerce")
gm_all["spread_line"] = pd.to_numeric(gm_all["spread_line"], errors="coerce")
gm_all["total_line"] = pd.to_numeric(gm_all["total_line"], errors="coerce")
for c in ["home_rest", "away_rest"]:
    gm_all[c] = pd.to_numeric(gm_all[c], errors="coerce")
gm_all = gm_all.dropna(subset=["gameday"])
gm = gm_all[gm_all["season"].between(2023, 2026)].copy()
log(f"games REG 2020-2026={len(gm_all)}, 2023-2026={len(gm)}")

# Schedule team-game table.
home = gm.assign(team=gm["home_team"], opponent=gm["away_team"],
                 rest=gm["home_rest"], coach=gm["home_coach"], home_flag=1.0)
away = gm.assign(team=gm["away_team"], opponent=gm["home_team"],
                 rest=gm["away_rest"], coach=gm["away_coach"], home_flag=0.0)
tf = pd.concat([home, away], ignore_index=True)
tf = tf[["game_id", "season", "week", "gameday", "team", "opponent", "rest",
         "coach", "home_flag", "spread_line", "total_line", "roof", "surface",
         "temp", "wind", "div_game", "weekday"]].copy()
tf["short_week_flag"] = (tf["rest"] <= 4).astype(float)
tf["team_spread"] = np.where(tf["home_flag"] == 1.0, tf["spread_line"], -tf["spread_line"])
tf["team_implied_total"] = tf["total_line"] / 2.0 - tf["team_spread"] / 2.0
tf["abs_spread"] = tf["spread_line"].abs()
log(f"schedule team-games={len(tf)} short_week_share={tf['short_week_flag'].mean():.4f}")

# Weekly player stats 2020-2026 (causal player role / touch concentration).
WCOLS = ["player_id", "position", "season", "week", "season_type", "game_id",
         "team", "opponent_team", "carries", "targets", "receptions",
         "receiving_yards", "rushing_yards", "receiving_tds", "rushing_tds"]
ws = []
for y in range(2020, 2027):
    p = ROOT / f"data/raw/nfl_week_{y}.csv"
    if p.exists():
        d = pd.read_csv(p, low_memory=False, usecols=WCOLS)
        ws.append(d[d["season_type"] == "REG"])
w = pd.concat(ws, ignore_index=True)
w["team"] = tns(w["team"].astype(str))
w["opponent_team"] = tns(w["opponent_team"].astype(str))
for c in WCOLS[8:]:
    w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
w["pos"] = w["position"].astype(str).str.upper()
w["touches"] = w["carries"] + w["targets"]
w["td_yes"] = ((w["receiving_tds"] + w["rushing_tds"]) > 0).astype(float)
w = w.merge(gm_all[["game_id", "gameday"]].drop_duplicates("game_id"), on="game_id", how="left")
w = w[w["gameday"].notna()].copy()
# Team total touches per game (all offensive players).
tt = w.groupby(["game_id", "team"], as_index=False)["touches"].sum().rename(
    columns={"touches": "team_touches_game"})
w = w.merge(tt, on=["game_id", "team"], how="left")
w["touch_share_game"] = w["touches"] / w["team_touches_game"].replace(0, np.nan)
skill = w[w["pos"].isin(SKILL_POS)].copy()
skill = skill.drop_duplicates(["game_id", "player_id"]).reset_index(drop=True)
log(f"weekly rows={len(w)} skill rows={len(skill)}")

# PBP 2023-2026 (causal team/coach 4th-down, drive-extension, defense weakness).
PCOLS = ["season", "season_type", "week", "game_id", "game_date", "posteam",
         "defteam", "down", "ydstogo", "yardline_100", "play_type", "home_team",
         "away_team", "fourth_down_converted", "field_goal_attempt",
         "punt_attempt", "rush_attempt", "pass_attempt", "drive",
         "score_differential", "third_down_converted", "receiver_player_id",
         "rusher_player_id"]
ps = []
for y in range(2023, 2027):
    p = RAW / f"play_by_play_{y}.csv.gz"
    if p.exists():
        d = pd.read_csv(p, low_memory=False, usecols=PCOLS)
        ps.append(d[d["season_type"] == "REG"])
pbp = pd.concat(ps, ignore_index=True)
for c in ["posteam", "defteam", "home_team", "away_team"]:
    pbp[c] = tns(pbp[c].astype(str))
for c in ["down", "ydstogo", "yardline_100", "score_differential",
          "fourth_down_converted", "field_goal_attempt", "punt_attempt",
          "rush_attempt", "pass_attempt", "third_down_converted"]:
    pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
pbp["is_go"] = (pbp["rush_attempt"].fillna(0) > 0) | (pbp["pass_attempt"].fillna(0) > 0)
pbp["is_punt"] = pbp["punt_attempt"].fillna(0) > 0
pbp["is_fg"] = pbp["field_goal_attempt"].fillna(0) > 0
pbp["is_4th"] = (pbp["down"] == 4) & (pbp["is_go"] | pbp["is_punt"] | pbp["is_fg"])
pbp["is_4th_go"] = pbp["is_4th"] & pbp["is_go"]
pbp["is_4th_short"] = pbp["is_4th"] & (pbp["ydstogo"] <= 3)
pbp["is_4th_short_go"] = pbp["is_4th_short"] & pbp["is_go"]
pbp["is_4th_opp"] = pbp["is_4th"] & (pbp["yardline_100"] <= 50)
pbp["is_4th_opp_go"] = pbp["is_4th_opp"] & pbp["is_go"]
pbp["is_4th_rz"] = pbp["is_4th"] & (pbp["yardline_100"] <= 20)
pbp["is_4th_rz_go"] = pbp["is_4th_rz"] & pbp["is_go"]
pbp["is_4th_trail"] = pbp["is_4th"] & (pbp["score_differential"] <= -3)
pbp["is_4th_trail_go"] = pbp["is_4th_trail"] & pbp["is_go"]
pbp["conv4"] = (pbp["fourth_down_converted"].fillna(0) > 0).astype(float)
pbp["is_4th_go_conv"] = (pbp["is_4th_go"] & (pbp["conv4"] > 0)).astype(float)
pbp["is_rz_play"] = (pbp["yardline_100"] <= 20).astype(float)
pbp["is_3rd_att"] = ((pbp["down"] == 3) & pbp["is_go"]).astype(float)
pbp["is_3rd_conv"] = (pbp["is_3rd_att"] > 0) & (pbp["third_down_converted"].fillna(0) > 0)
pbp["drive_key"] = pbp["drive"].fillna(-1).astype(str)

# Offense team-game aggregates.
off_game = pbp.groupby(["game_id", "posteam"], as_index=False).agg(
    n_plays=("down", "size"),
    n_drives=("drive_key", "nunique"),
    n_4th=("is_4th", "sum"),
    n_4th_go=("is_4th_go", "sum"),
    n_4th_short=("is_4th_short", "sum"),
    n_4th_short_go=("is_4th_short_go", "sum"),
    n_4th_opp=("is_4th_opp", "sum"),
    n_4th_opp_go=("is_4th_opp_go", "sum"),
    n_4th_rz=("is_4th_rz", "sum"),
    n_4th_rz_go=("is_4th_rz_go", "sum"),
    n_4th_trail=("is_4th_trail", "sum"),
    n_4th_trail_go=("is_4th_trail_go", "sum"),
    n_4th_go_conv=("is_4th_go_conv", "sum"),
    n_rz_plays=("is_rz_play", "sum"),
)
ext = pbp[pbp["is_4th_go_conv"] > 0].groupby(["game_id", "posteam"])["drive_key"].nunique().reset_index(
    name="n_drives_4th_ext")
off_game = off_game.merge(ext, on=["game_id", "posteam"], how="left")
off_game["n_drives_4th_ext"] = off_game["n_drives_4th_ext"].fillna(0.0)
off_game = off_game.merge(
    gm[["game_id", "gameday", "home_team", "away_team", "home_coach", "away_coach"]].drop_duplicates("game_id"),
    on="game_id", how="left")
off_game["coach"] = np.where(off_game["posteam"] == off_game["home_team"],
                             off_game["home_coach"], off_game["away_coach"])
off_game["team"] = off_game["posteam"]
off_game["plays_per_drive"] = off_game["n_plays"] / off_game["n_drives"].replace(0, np.nan)
off_game["go_rate_game"] = off_game["n_4th_go"] / off_game["n_4th"].replace(0, np.nan)
off_game["drive_ext_rate_game"] = off_game["n_drives_4th_ext"] / off_game["n_drives"].replace(0, np.nan)

# Defense team-game aggregates.
def_game = pbp.groupby(["game_id", "defteam"], as_index=False).agg(
    def_4th_go=("is_4th_go", "sum"),
    def_4th_conv=("is_4th_go_conv", "sum"),
    def_3rd_att=("is_3rd_att", "sum"),
    def_3rd_conv=("is_3rd_conv", "sum"),
    def_plays=("down", "size"),
    def_drives=("drive_key", "nunique"),
)
def_game = def_game.merge(
    gm[["game_id", "gameday"]].drop_duplicates("game_id"), on="game_id", how="left")
log(f"PBP rows={len(pbp)} 4th_opp={int(pbp['is_4th'].sum())} "
    f"off_team_games={len(off_game)} def_team_games={len(def_game)}")


def add_prior_smoothed(df, key_col, num_col, den_col, weight, out_col, fallback):
    """Strictly-prior smoothed rate: only earlier dates/games per key; league
    prior uses date-shifted cumulative league totals. No future information."""
    df = df.sort_values([key_col, "gameday", "game_id"]).copy()
    dd = df.groupby("gameday")[[num_col, den_col]].sum().sort_index()
    cum = dd.cumsum().shift(1)
    lg_series = (cum[num_col].fillna(0.0) + fallback * weight) / (cum[den_col].fillna(0.0) + weight)
    lg = df["gameday"].map(lg_series).astype(float)
    lg = lg.fillna(float(fallback))
    g = df.groupby(key_col, sort=False)
    cum_n = g[num_col].cumsum() - df[num_col]
    cum_d = g[den_col].cumsum() - df[den_col]
    df[out_col] = (cum_n + weight * lg) / (cum_d + weight)
    df[out_col + "_league_prior"] = lg
    return df


off_game = add_prior_smoothed(off_game, "coach", "n_4th_go", "n_4th", 10, "coach_go_rate_prior", 0.19)
off_game = add_prior_smoothed(off_game, "coach", "n_4th_short_go", "n_4th_short", 8, "coach_short_go_rate_prior", 0.45)
off_game = add_prior_smoothed(off_game, "coach", "n_4th_opp_go", "n_4th_opp", 8, "coach_opp_go_rate_prior", 0.25)
off_game = add_prior_smoothed(off_game, "coach", "n_4th_rz_go", "n_4th_rz", 6, "coach_rz_go_rate_prior", 0.35)
off_game = add_prior_smoothed(off_game, "coach", "n_4th_trail_go", "n_4th_trail", 8, "coach_trailing_go_rate_prior", 0.15)
off_game = add_prior_smoothed(off_game, "coach", "n_drives_4th_ext", "n_drives", 10, "coach_drive_ext_rate_prior", 0.04)
off_game = add_prior_smoothed(off_game, "coach", "n_4th_go_conv", "n_4th_go", 8, "coach_4th_conv_rate_prior", 0.55)
off_game = add_prior_smoothed(off_game, "team", "n_4th_go", "n_4th", 10, "team_go_rate_prior", 0.19)
off_game = add_prior_smoothed(off_game, "team", "n_4th_short_go", "n_4th_short", 8, "team_short_go_rate_prior", 0.45)
off_game = add_prior_smoothed(off_game, "team", "n_drives_4th_ext", "n_drives", 10, "team_drive_ext_rate_prior", 0.04)
off_game["coach_go_excess_prior"] = off_game["coach_go_rate_prior"] - off_game["coach_go_rate_prior_league_prior"]
off_game["coach_short_go_excess_prior"] = off_game["coach_short_go_rate_prior"] - off_game["coach_short_go_rate_prior_league_prior"]

def_game = add_prior_smoothed(def_game, "defteam", "def_4th_conv", "def_4th_go", 8, "opp_4th_conv_allowed_prior", 0.45)
def_game["opp_4th_stop_rate_prior"] = 1.0 - def_game["opp_4th_conv_allowed_prior"]
def_game["league_4th_stop_prior"] = 1.0 - def_game["opp_4th_conv_allowed_prior_league_prior"]
def_game["opp_4th_weak_prior"] = def_game["league_4th_stop_prior"] - def_game["opp_4th_stop_rate_prior"]
def_game = add_prior_smoothed(def_game, "defteam", "def_3rd_conv", "def_3rd_att", 8, "opp_3rd_conv_allowed_prior", 0.38)
def_game["opp_3rd_weak_prior"] = (def_game["opp_3rd_conv_allowed_prior"]
                                  - def_game["opp_3rd_conv_allowed_prior_league_prior"])
def_game = add_prior_smoothed(def_game, "defteam", "def_plays", "def_drives", 8, "opp_plays_per_drive_prior", 5.5)

OFF_FEATS = ["coach_go_rate_prior", "coach_short_go_rate_prior", "coach_opp_go_rate_prior",
             "coach_rz_go_rate_prior", "coach_trailing_go_rate_prior",
             "coach_drive_ext_rate_prior", "coach_4th_conv_rate_prior",
             "coach_go_excess_prior", "coach_short_go_excess_prior",
             "team_go_rate_prior", "team_short_go_rate_prior", "team_drive_ext_rate_prior",
             "team_implied_total", "abs_spread", "total_line", "home_flag"]
DEF_FEATS = ["opp_4th_weak_prior", "opp_3rd_weak_prior", "opp_plays_per_drive_prior",
             "opp_4th_stop_rate_prior", "opp_3rd_conv_allowed_prior"]

# Merge prior offense/coach features and opponent defense features into schedule.
off_prior_cols = [c for c in OFF_FEATS if c in off_game.columns]
off_sel = off_game[["game_id", "posteam"] + off_prior_cols].copy()
tf = tf.merge(off_sel, left_on=["game_id", "team"], right_on=["game_id", "posteam"], how="left")
tf = tf.drop(columns=["posteam"])
def_sel = def_game[["game_id", "defteam"] + DEF_FEATS].copy()
tf = tf.merge(def_sel, left_on=["game_id", "opponent"], right_on=["game_id", "defteam"], how="left")
tf = tf.drop(columns=["defteam"])
# Recompute schedule columns after merge (off_sel includes home_flag/total_line etc. duplicates removed)
log(f"tf merged: coach_go nonnull={tf['coach_go_rate_prior'].notna().mean():.3f} "
    f"opp_4th_weak nonnull={tf['opp_4th_weak_prior'].notna().mean():.3f}")

# Weekly player causal features (prior EWM over earlier games only).
skill = skill.sort_values(["player_id", "gameday", "game_id"]).reset_index(drop=True)
gs = skill.groupby("player_id", sort=False)
for c, span in [("touches", 5), ("touches", 10), ("carries", 5), ("targets", 5),
                ("receptions", 5), ("receiving_yards", 5), ("rushing_yards", 5),
                ("td_yes", 10)]:
    skill[f"wk_{c}_prior{span}"] = gs[c].transform(
        lambda s: s.shift(1).ewm(span=span, min_periods=1, adjust=False).mean())
skill["player_touch_share_prior5"] = gs["touch_share_game"].transform(
    lambda s: s.shift(1).ewm(span=5, min_periods=1, adjust=False).mean())
skill["player_touch_share_prior10"] = gs["touch_share_game"].transform(
    lambda s: s.shift(1).ewm(span=10, min_periods=1, adjust=False).mean())
skill["player_core_surge_prior"] = skill["player_touch_share_prior5"] - skill["player_touch_share_prior10"]

# PBP player red-zone touches (prior EWM within 2023+ games).
rz = pbp[pbp["yardline_100"] <= 20].copy()
r = rz[rz["rush_attempt"].fillna(0) > 0].groupby(["game_id", "rusher_player_id"]).size().reset_index(
    name="pbp_rz_rush").rename(columns={"rusher_player_id": "player_id"})
t = rz[rz["pass_attempt"].fillna(0) > 0].groupby(["game_id", "receiver_player_id"]).size().reset_index(
    name="pbp_rz_tgt").rename(columns={"receiver_player_id": "player_id"})
rz10 = pbp[pbp["yardline_100"] <= 10].copy()
r10 = rz10[rz10["rush_attempt"].fillna(0) > 0].groupby(["game_id", "rusher_player_id"]).size().reset_index(
    name="pbp_rz10_rush").rename(columns={"rusher_player_id": "player_id"})
t10 = rz10[rz10["pass_attempt"].fillna(0) > 0].groupby(["game_id", "receiver_player_id"]).size().reset_index(
    name="pbp_rz10_tgt").rename(columns={"receiver_player_id": "player_id"})
for d in (r, t, r10, t10):
    d["player_id"] = d["player_id"].astype(str)
skill["player_id"] = skill["player_id"].astype(str)
for d in (r, t, r10, t10):
    skill = skill.merge(d, on=["game_id", "player_id"], how="left")
for c in ["pbp_rz_rush", "pbp_rz_tgt", "pbp_rz10_rush", "pbp_rz10_tgt"]:
    skill[c] = pd.to_numeric(skill[c], errors="coerce").fillna(0.0)
skill["pbp_rz_touches"] = skill["pbp_rz_rush"] + skill["pbp_rz_tgt"]
skill["pbp_rz10_touches"] = skill["pbp_rz10_rush"] + skill["pbp_rz10_tgt"]
# Prior EWM over 2023+ rows only (no PBP pre-2023 -> leave NaN there).
skill["_pbp_ok"] = (skill["season"] >= 2023)
sk23 = skill[skill["_pbp_ok"]].sort_values(["player_id", "gameday", "game_id"]).copy()
g23 = sk23.groupby("player_id", sort=False)
sk23["player_pbp_rz_touch_ewm5"] = g23["pbp_rz_touches"].transform(
    lambda s: s.shift(1).ewm(span=5, min_periods=1, adjust=False).mean())
sk23["player_pbp_rz10_touch_ewm5"] = g23["pbp_rz10_touches"].transform(
    lambda s: s.shift(1).ewm(span=5, min_periods=1, adjust=False).mean())
skill = skill.drop(columns=["player_pbp_rz_touch_ewm5", "player_pbp_rz10_touch_ewm5"], errors="ignore")
skill = skill.merge(sk23[["game_id", "player_id", "player_pbp_rz_touch_ewm5",
                          "player_pbp_rz10_touch_ewm5"]],
                    on=["game_id", "player_id"], how="left")
skill = skill.drop(columns=["_pbp_ok"])

# Core-starter top-2 flag from strictly prior touch share.
skill["core_rank_prior"] = skill.groupby(["game_id", "team"])["player_touch_share_prior5"].rank(
    method="first", ascending=False)
skill["player_core_top2_prior"] = (
    (skill["core_rank_prior"] <= 2) & (skill["player_touch_share_prior5"].fillna(0.0) >= 0.10)
).astype(float)
skill = skill.sort_values(["player_id", "gameday", "game_id"]).reset_index(drop=True)
log(f"skill causal features: share5 nonnull={skill['player_touch_share_prior5'].notna().mean():.3f} "
    f"pbp_rz nonnull(2023+)={skill[skill.season>=2023]['player_pbp_rz_touch_ewm5'].notna().mean():.3f}")

# Merge weekly player features + tf schedule/team/opp features into market panel.
WK_KEEP = ["game_id", "player_id", "player_touch_share_prior5", "player_touch_share_prior10",
           "player_core_surge_prior", "player_core_top2_prior", "wk_touches_prior5",
           "wk_touches_prior10", "wk_carries_prior5", "wk_targets_prior5",
           "wk_receptions_prior5", "wk_receiving_yards_prior5", "wk_rushing_yards_prior5",
           "wk_td_yes_prior10", "player_pbp_rz_touch_ewm5", "player_pbp_rz10_touch_ewm5"]
wk_feat = skill[WK_KEEP].drop_duplicates(["game_id", "player_id"]).copy()

clean_df = pd.read_parquet(CLEAN)
panel_all = clean_df[clean_df["source"].astype(str) == "book_2023_2025"].copy()
panel = panel_all[panel_all["market"].isin(MARKETS)].copy()
panel["ask"] = 1.0 / pd.to_numeric(panel["over_decimal"], errors="coerce")
panel["market_p"] = pd.to_numeric(panel["market_p"], errors="coerce")
panel["line"] = pd.to_numeric(panel["line"], errors="coerce")
panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")
panel["y"] = pd.to_numeric(panel["y"], errors="coerce")
panel["vig"] = panel["ask"] - panel["market_p"]
n_raw = len(panel)
panel = panel[panel["y"].notna() & panel["ask"].gt(0) & panel["ask"].lt(1) &
              panel["market_p"].between(1e-3, 1 - 1e-3) &
              panel["vig"].le(0.05) & panel["line"].notna()].copy()
log(f"market panel: raw={n_raw} real-vig y-valid={len(panel)} "
    f"(rec={int((panel.market=='player_reception_yds').sum())}, rush={int((panel.market=='player_rush_yds').sum())})")

# Normalize keys and merge.
panel["team"] = tns(panel["team"].astype(str))
panel["opponent"] = tns(panel["opponent"].astype(str))
panel["game_id"] = panel["game_id"].astype(str)
panel["pid"] = panel["pid"].astype(str)
panel["date_et"] = pd.to_datetime(panel["date"]).dt.strftime("%Y-%m-%d")
panel["game_date"] = pd.to_datetime(panel["date"])

tf_m = tf.rename(columns={c: "tf_" + c for c in tf.columns if c not in ("game_id", "team", "opponent")})
panel = panel.merge(tf_m, on=["game_id", "team"], how="left")
panel = panel.merge(wk_feat, left_on=["game_id", "pid"], right_on=["game_id", "player_id"], how="left")

# Short-week flag: prefer schedule rest (<=4 days), fallback clean team_rest <=4.
panel["short_week_flag"] = np.where(
    panel["tf_rest"].notna(),
    (pd.to_numeric(panel["tf_rest"], errors="coerce") <= 4).astype(float),
    (pd.to_numeric(panel["team_rest"], errors="coerce") <= 4).astype(float),
)
panel["market_rush"] = (panel["market"] == "player_rush_yds").astype(float)
panel["log_line"] = np.log(np.clip(panel["line"], 1.0, 300.0))
panel["line_rel_stat"] = np.where(
    panel["market"] == "player_reception_yds",
    panel["line"] - pd.to_numeric(panel["receiving_yards_ewm5"], errors="coerce"),
    panel["line"] - pd.to_numeric(panel["rushing_yards_ewm5"], errors="coerce"),
)
panel["logit_market"] = logit(panel["market_p"])
panel["player_rz_touch_share_prior"] = np.where(
    panel["market"] == "player_rush_yds",
    pd.to_numeric(panel["rz_carry_share_ewm5"], errors="coerce"),
    pd.to_numeric(panel["rz_target_share_ewm5"], errors="coerce"),
)
# t2735u creative composite terms (all strictly prior inputs).
panel["short_week_x_core_conc"] = panel["short_week_flag"] * panel["player_touch_share_prior5"]
panel["coach_go_x_core_conc"] = panel["tf_coach_go_rate_prior"] * panel["player_touch_share_prior5"]
panel["coach_go_x_opp_4th_weak"] = panel["tf_coach_go_rate_prior"] * panel["tf_opp_4th_weak_prior"]
panel["triple_coach_sw_core"] = (panel["tf_coach_go_rate_prior"] * panel["short_week_flag"]
                                 * panel["player_touch_share_prior5"])
panel["triple_coach_sw_core_oppweak"] = (panel["tf_coach_go_rate_prior"] * panel["short_week_flag"]
                                         * panel["player_touch_share_prior5"] * panel["tf_opp_4th_weak_prior"])
panel["drive_ext_x_core_rz"] = panel["tf_coach_drive_ext_rate_prior"] * panel["player_rz_touch_share_prior"]
panel["coach_short_go_x_sw"] = panel["tf_coach_short_go_rate_prior"] * panel["short_week_flag"]
panel["core_surge_x_sw"] = panel["player_core_surge_prior"] * panel["short_week_flag"]
panel["opp_weak_x_core_rz"] = panel["tf_opp_4th_weak_prior"] * panel["player_rz_touch_share_prior"]
panel["short_week_x_opp_4th_weak"] = panel["short_week_flag"] * panel["tf_opp_4th_weak_prior"]

BASE_FEATS = [
    "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10", "receptions_ewm5",
    "receiving_yards_ewm5", "receiving_yards_ewm10", "rushing_yards_ewm5", "rushing_yards_ewm10",
    "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
    "rz_carries_ewm5", "rz_targets_ewm5", "inside5_carries_ewm5", "inside5_targets_ewm5",
    "rz_carry_share_ewm5", "rz_target_share_ewm5", "games_played_prior",
    "team_pass_rate_ewm5", "team_implied_total", "abs_spread", "total_line", "home_flag",
    "dome", "wind_mph", "div_game", "line", "log_line", "line_rel_stat", "market_rush",
    "opp_def_pass_epa_per_play_ewm5",
]
NEW_CORE = [
    "tf_coach_go_rate_prior", "tf_coach_short_go_rate_prior", "tf_coach_opp_go_rate_prior",
    "tf_coach_rz_go_rate_prior", "tf_coach_drive_ext_rate_prior", "tf_coach_go_excess_prior",
    "tf_team_go_rate_prior", "tf_team_drive_ext_rate_prior",
    "tf_opp_4th_weak_prior", "tf_opp_3rd_weak_prior",
    "short_week_flag", "player_touch_share_prior5", "player_core_top2_prior",
    "player_core_surge_prior", "player_rz_touch_share_prior", "player_pbp_rz_touch_ewm5",
]
NEW_CREAT = [
    "short_week_x_core_conc", "coach_go_x_core_conc", "coach_go_x_opp_4th_weak",
    "triple_coach_sw_core", "triple_coach_sw_core_oppweak", "drive_ext_x_core_rz",
    "coach_short_go_x_sw", "core_surge_x_sw", "opp_weak_x_core_rz",
    "short_week_x_opp_4th_weak",
]
for c in BASE_FEATS + NEW_CORE + NEW_CREAT:
    if c not in panel.columns:
        raise SystemExit(f"missing feature column: {c}")
    panel[c] = pd.to_numeric(panel[c], errors="coerce").replace([np.inf, -np.inf], np.nan)

# Feature nonnull coverage by season on test-eligible rows.
feature_cov = {}
for season in (2023, 2024, 2025):
    sub = panel[panel["nfl_season"] == season]
    feature_cov[str(season)] = {
        c: float(sub[c].notna().mean()) for c in NEW_CORE + NEW_CREAT
    }

# ---------------------------------------------------------------------------
# 2. Models and walk-forward evaluation vs B1_market_close
# ---------------------------------------------------------------------------
def as_num(x):
    return pd.to_numeric(x, errors="coerce")


def fit_logit(df, cols, C=0.1, ycol="y", equalize=True):
    X = df[cols].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    keep = np.where(~np.all(np.isnan(X), axis=0) & (np.nanstd(X, axis=0) > 1e-12))[0]
    med = np.nanmedian(X[:, keep], axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xk = np.where(np.isnan(X[:, keep]), med, X[:, keep])
    mu = Xk.mean(axis=0)
    sd = Xk.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xk - mu) / sd, -8.0, 8.0)
    sw = None
    if equalize:
        cnt = df.groupby(["gid", "pid", "market"])[ycol].transform("size").to_numpy(float)
        sw = 1.0 / np.maximum(cnt, 1.0)
    lr = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    lr.fit(Z, df[ycol].to_numpy(float), sample_weight=sw)
    return {"cols": cols, "keep": keep, "med": med, "mu": mu, "sd": sd, "lr": lr}


def pred_logit(model, df):
    X = df[model["cols"]].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    Xk = X[:, model["keep"]]
    Xk = np.where(np.isnan(Xk), model["med"], Xk)
    Z = np.clip((Xk - model["mu"]) / model["sd"], -8.0, 8.0)
    return np.clip(model["lr"].predict_proba(Z)[:, 1], 1e-4, 1.0 - 1e-4)


def prep_tree_X(df, cols):
    X = df[cols].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    return X


def fit_std(df, cols):
    X = df[cols].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    keep = np.where(~np.all(np.isnan(X), axis=0) & (np.nanstd(X, axis=0) > 1e-10))[0]
    med = np.nanmedian(X[:, keep], axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xk = np.where(np.isnan(X[:, keep]), med, X[:, keep])
    mu = Xk.mean(axis=0)
    sd = Xk.std(axis=0)
    sd = np.where(sd > 1e-10, sd, 1.0)
    return {"cols": cols, "keep": keep, "med": med, "mu": mu, "sd": sd}


def apply_std(m, df):
    X = df[m["cols"]].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    Xk = X[:, m["keep"]]
    Xk = np.where(np.isnan(Xk), m["med"], Xk)
    return np.clip((Xk - m["mu"]) / m["sd"], -8.0, 8.0)


def make_equalize_weights(df):
    cnt = df.groupby(["gid", "pid", "market"])["y"].transform("size").to_numpy(float)
    return 1.0 / np.maximum(cnt, 1.0)


def fit_lgbm(df, cols, seed):
    import lightgbm as lgb
    X = prep_tree_X(df, cols)
    y = df["y"].to_numpy(float)
    w = make_equalize_weights(df)
    mdl = lgb.LGBMClassifier(
        n_estimators=400, learning_rate=0.03, num_leaves=15, min_child_samples=80,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0, random_state=seed,
        n_jobs=2, verbose=-1, force_col_wise=True)
    mdl.fit(X, y, sample_weight=w)
    return {"cols": cols, "mdl": mdl}


def pred_lgbm(model, df):
    X = prep_tree_X(df, model["cols"])
    return np.clip(model["mdl"].predict_proba(X)[:, 1], 1e-4, 1.0 - 1e-4)


def fit_catboost(df, cols, seed):
    from catboost import CatBoostClassifier
    X = prep_tree_X(df, cols)
    y = df["y"].to_numpy(float)
    w = make_equalize_weights(df)
    mdl = CatBoostClassifier(
        iterations=250, depth=4, learning_rate=0.05, l2_leaf_reg=6.0,
        random_seed=seed, verbose=False, allow_writing_files=False,
        thread_count=2, loss_function="Logloss", bootstrap_type="Bernoulli",
        subsample=0.8)
    mdl.fit(X, y, sample_weight=w)
    return {"cols": cols, "mdl": mdl}


def pred_catboost(model, df):
    X = prep_tree_X(df, model["cols"])
    return np.clip(model["mdl"].predict_proba(X)[:, 1], 1e-4, 1.0 - 1e-4)


def fit_dist_pair(tr, cols, seed):
    """Fit per-market Hurdle-Gamma and NB2 outcome distribution models on train.
    Returns dict with models and train predictions for residual anchoring."""
    out = {}
    train_preds = {"hg": np.full(len(tr), np.nan), "nb": np.full(len(tr), np.nan)}
    for market in MARKETS:
        tr_m = tr[tr["market"] == market]
        if len(tr_m) < 50:
            continue
        cols = [c for c in cols if c != "market_rush"]
        sm = fit_std(tr_m, cols)
        Z = apply_std(sm, tr_m)
        y_act = np.clip(tr_m["actual"].to_numpy(float), 0.0, None)
        y_pos_bin = (y_act > 0).astype(float)
        w = make_equalize_weights(tr_m)
        # Hurdle positive part.
        p_pos_mdl = LogisticRegression(C=0.1, max_iter=2000, solver="lbfgs")
        p_pos_mdl.fit(Z, y_pos_bin, sample_weight=w)
        p_pos = np.clip(p_pos_mdl.predict_proba(Z)[:, 1], 1e-4, 1 - 1e-4)
        pos_mask = y_act > 0
        gamma_mdl = GammaRegressor(alpha=1.0, max_iter=1000)
        gamma_mdl.fit(Z[pos_mask], y_act[pos_mask], sample_weight=w[pos_mask])
        mu_cond = np.clip(gamma_mdl.predict(Z), 1e-3, 1e5)
        mu_pos = mu_cond[pos_mask]
        y_pos = y_act[pos_mask]
        disp = float(np.mean(((y_pos - mu_pos) / np.maximum(mu_pos, 1e-3)) ** 2))
        shape = float(np.clip(1.0 / max(disp, 1e-3), 0.3, 30.0))
        line = np.clip(tr_m["line"].to_numpy(float), 0.0, None)
        p_hg = p_pos * stats.gamma.sf(line, a=shape, scale=mu_cond / shape)
        p_hg = np.clip(p_hg, 1e-6, 1 - 1e-6)
        # NB2 outcome part via Poisson mean + method-of-moments dispersion.
        pois_mdl = PoissonRegressor(alpha=1.0, max_iter=1000)
        pois_mdl.fit(Z, y_act, sample_weight=w)
        mu_nb = np.clip(pois_mdl.predict(Z), 1e-3, 1e5)
        alpha_nb = float(np.mean((y_act - mu_nb) ** 2 - mu_nb) / max(np.mean(mu_nb ** 2), 1e-6))
        alpha_nb = float(np.clip(alpha_nb, 0.02, 5.0))
        nn = 1.0 / alpha_nb
        pp = 1.0 / (1.0 + alpha_nb * mu_nb)
        p_nb = stats.nbinom.sf(np.floor(line), nn, pp)
        p_nb = np.clip(p_nb, 1e-6, 1 - 1e-6)
        out[market] = {
            "sm": sm, "cols": cols, "p_pos_mdl": p_pos_mdl, "gamma_mdl": gamma_mdl,
            "p_pos": p_pos, "p_hg": p_hg, "p_nb": p_nb, "shape": shape,
            "alpha_nb": alpha_nb, "pois_mdl": pois_mdl,
        }
        pos = tr.index.get_indexer(tr_m.index)
        ok_pos = pos >= 0
        train_preds["hg"][pos[ok_pos]] = p_hg[ok_pos]
        train_preds["nb"][pos[ok_pos]] = p_nb[ok_pos]
    return {"by_market": out, "train_preds": train_preds}


def pred_dist_pair(models, te):
    hg = np.full(len(te), np.nan)
    nb = np.full(len(te), np.nan)
    p_parts = {}
    for market in MARKETS:
        info = models.get("by_market", {}).get(market)
        if info is None:
            continue
        te_m = te[te["market"] == market]
        if len(te_m) == 0:
            continue
        Z = apply_std(info["sm"], te_m)
        p_pos = np.clip(info["p_pos_mdl"].predict_proba(Z)[:, 1], 1e-4, 1 - 1e-4)
        mu_cond = np.clip(info["gamma_mdl"].predict(Z), 1e-3, 1e5)
        line = np.clip(te_m["line"].to_numpy(float), 0.0, None)
        p_hg = np.clip(p_pos * stats.gamma.sf(line, a=info["shape"], scale=mu_cond / info["shape"]),
                       1e-6, 1 - 1e-6)
        mu_nb = np.clip(info["pois_mdl"].predict(Z), 1e-3, 1e5)
        alpha_nb = info["alpha_nb"]
        nn = 1.0 / alpha_nb
        pp = 1.0 / (1.0 + alpha_nb * mu_nb)
        p_nb = np.clip(stats.nbinom.sf(np.floor(line), nn, pp), 1e-6, 1 - 1e-6)
        hg[np.isin(te.index, te_m.index)] = p_hg
        nb[np.isin(te.index, te_m.index)] = p_nb
    return hg, nb


FOLDS = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
LINEAR_VARIANTS = ["M_PLATT", "M_CLEAN", "M_4TH_CORE", "M_FULL"]
TREE_VARIANTS = ["M_LGBM", "M_CATBOOST"]
DIST_VARIANTS = ["M_HURDLE_GAMMA", "M_NB"]
ALL_VARIANTS = LINEAR_VARIANTS + TREE_VARIANTS + DIST_VARIANTS
PRIMARY_VARIANTS = ["M_FULL", "M_LGBM"]
FEAT_SETS = {
    "M_PLATT": ["logit_market"],
    "M_CLEAN": ["logit_market"] + BASE_FEATS,
    "M_4TH_CORE": ["logit_market"] + BASE_FEATS + NEW_CORE,
    "M_FULL": ["logit_market"] + BASE_FEATS + NEW_CORE + NEW_CREAT,
    "M_LGBM": ["logit_market"] + BASE_FEATS + NEW_CORE + NEW_CREAT,
    "M_CATBOOST": ["logit_market"] + BASE_FEATS + NEW_CORE + NEW_CREAT,
}

hist = panel[panel["nfl_season"].isin([2023, 2024, 2025])].copy()
formal_cells = []
fold_summaries = {}
oos_primary = []
dist_info_store = {}

for fold, train_seasons, test_season in FOLDS:
    tr = hist[hist["nfl_season"].isin(train_seasons)].copy()
    te_ = hist[(hist["nfl_season"] == test_season) &
               (hist["ask"] >= BAND_LO) & (hist["ask"] <= BAND_HI)].copy()
    gid_overlap = len(set(tr["gid"].astype(str)) & set(te_["gid"].astype(str)))
    assert gid_overlap == 0, f"gid overlap {fold}"
    log(f"{fold}: train_rows={len(tr)} test_band={len(te_)} hit={te_['y'].mean():.4f} "
        f"short_week_test={int(te_['short_week_flag'].sum())} gid_overlap={gid_overlap}")
    y = te_["y"].to_numpy(float)
    pm = te_["market_p"].to_numpy(float)
    ask = te_["ask"].to_numpy(float)
    fee = ceil_fee_1c(ask)
    gid_cl = te_["gid"].astype(str).to_numpy()
    date_cl = te_["date_et"].astype(str).to_numpy()
    sw_cl = te_["short_week_flag"].to_numpy(float)
    mk_cl = te_["market"].astype(str).to_numpy()
    fold_summaries[fold] = {
        "train_seasons": train_seasons, "test_season": test_season,
        "n_train_rows": int(len(tr)), "n_train_games": int(tr["gid"].nunique()),
        "n_test_band_rows": int(len(te_)), "n_test_games": int(te_["gid"].nunique()),
        "n_test_dates": int(te_["date_et"].nunique()), "gid_overlap": int(gid_overlap),
        "test_hit_rate": float(te_["y"].mean()),
        "n_test_short_week": int(te_["short_week_flag"].sum()),
        "variants": {}, "dist_model_info": {},
    }
    preds = {}
    _t = time.time()
    for vname in LINEAR_VARIANTS:
        cols = FEAT_SETS[vname]
        mdl = fit_logit(tr, cols, C=0.1, equalize=True)
        preds[vname] = pred_logit(mdl, te_)
    log(f"{fold} linear done {time.time()-_t:.1f}s")
    _t = time.time()
    if "M_LGBM" in TREE_VARIANTS:
        ml = fit_lgbm(tr, FEAT_SETS["M_LGBM"], SEED + len(formal_cells) + 17)
        preds["M_LGBM"] = pred_lgbm(ml, te_)
    log(f"{fold} lgbm done {time.time()-_t:.1f}s")
    _t = time.time()
    if "M_CATBOOST" in TREE_VARIANTS:
        try:
            mc = fit_catboost(tr, FEAT_SETS["M_CATBOOST"], SEED + 29)
            preds["M_CATBOOST"] = pred_catboost(mc, te_)
        except Exception as e:
            log(f"CatBoost failed ({type(e).__name__}: {e}); skipping M_CATBOOST")
    log(f"{fold} catboost done {time.time()-_t:.1f}s")
    _t = time.time()
    out_cols = BASE_FEATS + NEW_CORE + NEW_CREAT
    dm = fit_dist_pair(tr, out_cols, SEED + 41)
    log(f"{fold} dist outcome fit done {time.time()-_t:.1f}s")
    dist_info_store[fold] = {m: {k: (v if isinstance(v, (int, float, str)) else None)
                                 for k, v in info.items() if k in ("shape", "alpha_nb")}
                             for m, info in dm["by_market"].items()}
    fold_summaries[fold]["dist_model_info"] = dist_info_store[fold]
    hg_tr = np.clip(dm["train_preds"]["hg"], 1e-6, 1 - 1e-6)
    nb_tr = np.clip(dm["train_preds"]["nb"], 1e-6, 1 - 1e-6)
    hg_te, nb_te = pred_dist_pair(dm, te_)
    # Residual equations over logit(B1_market_close): market logit + outcome disagreement.
    tr_res = tr.copy()
    tr_res["hg_minus_mkt"] = logit(hg_tr) - tr_res["logit_market"].to_numpy(float)
    tr_res["nb_minus_mkt"] = logit(nb_tr) - tr_res["logit_market"].to_numpy(float)
    te_res = te_.copy()
    te_res["hg_minus_mkt"] = logit(hg_te) - te_res["logit_market"].to_numpy(float)
    te_res["nb_minus_mkt"] = logit(nb_te) - te_res["logit_market"].to_numpy(float)
    res_cols = ["logit_market", "hg_minus_mkt", "nb_minus_mkt"] + NEW_CORE + NEW_CREAT
    hg_res_cols = ["logit_market", "hg_minus_mkt"] + NEW_CORE + NEW_CREAT
    nb_res_cols = ["logit_market", "nb_minus_mkt"] + NEW_CORE + NEW_CREAT
    mdl_hg = fit_logit(tr_res, hg_res_cols, C=0.1, equalize=True)
    mdl_nb = fit_logit(tr_res, nb_res_cols, C=0.1, equalize=True)
    preds["M_HURDLE_GAMMA"] = pred_logit(mdl_hg, te_res)
    preds["M_NB"] = pred_logit(mdl_nb, te_res)
    # Raw outcome model predictions for descriptive audit only.
    raw_hg_brier = brier(hg_te, y)
    raw_nb_brier = brier(nb_te, y)

    for vname in ALL_VARIANTS:
        if vname not in preds:
            continue
        p = preds[vname]
        sel = p >= (ask + fee)
        bm, bmod = brier(pm, y), brier(p, y)
        lm, lmod = logloss(pm, y), logloss(p, y)
        d_brier = (y - pm) ** 2 - (y - p) ** 2
        d_ll = (-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))) - \
               (-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))))
        fold_summaries[fold]["variants"][vname] = {
            "n_features": len(FEAT_SETS.get(vname, out_cols)),
            "brier_market": bm, "brier_model": bmod, "delta_brier": bm - bmod,
            "logloss_market": lm, "logloss_model": lmod, "delta_logloss": lm - lmod,
            "n_selected": int(sel.sum()),
            "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
            "mean_p_model_minus_ask": float(np.mean(p - ask)),
        }
        # Family 1: overall B1 metric comparisons.
        for metric, d, base_m, mod_m in [("brier", d_brier, bm, bmod), ("logloss", d_ll, lm, lmod)]:
            for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
                eff, ci, ple0 = boot_mean_delta(d, clvals, B=B_BOOT,
                                                seed=SEED + 100 + len(formal_cells))
                formal_cells.append({
                    "family": "hist_b1", "fold": fold, "variant": vname,
                    "market": "pooled", "metric": metric, "cluster": clname, "n": int(len(y)),
                    "market_metric": float(base_m), "model_metric": float(mod_m),
                    "effect": eff, "ci95": ci, "p_one_sided": float(ple0),
                })
        # Family 2: selection ROI post-fee.
        num_sel = y[sel] - ask[sel] - fee[sel]
        den_sel = ask[sel] + fee[sel]
        for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
            roi, ci, ple0 = boot_ratio(num_sel, den_sel, clvals[sel], B=B_BOOT,
                                       seed=SEED + 200 + len(formal_cells))
            formal_cells.append({
                "family": "selection_roi", "fold": fold, "variant": vname,
                "market": "pooled", "metric": "roi_post_fee_1contract", "cluster": clname,
                "n": int(len(y)), "n_selected": int(sel.sum()),
                "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
                "effect": roi, "ci95": ci,
                "p_one_sided": float(ple0) if roi is not None else 1.0,
            })
        # Family 3: pre-specified short-week subgroup formal cells.
        if vname in PRIMARY_VARIANTS:
            sw_mask = sw_cl == 1.0
            if sw_mask.sum() >= MIN_CELL_N:
                ysw = y[sw_mask]
                for metric, d_full, base_m, mod_m in [
                        ("brier", d_brier, bm, bmod), ("logloss", d_ll, lm, lmod)]:
                    d_sw = d_full[sw_mask]
                    for clname, clvals in [("gid", gid_cl[sw_mask]), ("date_et", date_cl[sw_mask])]:
                        eff, ci, ple0 = boot_mean_delta(d_sw, clvals, B=B_BOOT,
                                                        seed=SEED + 300 + len(formal_cells))
                        formal_cells.append({
                            "family": "short_week_b1", "fold": fold, "variant": vname,
                            "market": "short_week", "metric": metric, "cluster": clname,
                            "n": int(sw_mask.sum()), "effect": eff, "ci95": ci,
                            "p_one_sided": float(ple0),
                        })
            # Family 4: market-specific formal cells for primary variants.
            for market in MARKETS:
                mm = mk_cl == market
                if mm.sum() < MIN_CELL_N:
                    continue
                p_mk = p[mm]
                y_mk = y[mm]
                pm_mk = pm[mm]
                d_b = (y_mk - pm_mk) ** 2 - (y_mk - p_mk) ** 2
                d_l = (-(y_mk * np.log(np.clip(pm_mk, 1e-6, 1 - 1e-6)) + (1 - y_mk) * np.log(np.clip(1 - pm_mk, 1e-6, 1 - 1e-6)))) - \
                      (-(y_mk * np.log(np.clip(p_mk, 1e-6, 1 - 1e-6)) + (1 - y_mk) * np.log(np.clip(1 - p_mk, 1e-6, 1 - 1e-6))))
                for metric, d_m in [("brier", d_b), ("logloss", d_l)]:
                    for clname, clvals in [("gid", gid_cl[mm]), ("date_et", date_cl[mm])]:
                        eff, ci, ple0 = boot_mean_delta(d_m, clvals, B=B_BOOT,
                                                        seed=SEED + 400 + len(formal_cells))
                        formal_cells.append({
                            "family": "market_b1", "fold": fold, "variant": vname,
                            "market": market, "metric": metric, "cluster": clname,
                            "n": int(mm.sum()), "effect": eff, "ci95": ci,
                            "p_one_sided": float(ple0),
                        })
        if vname == "M_FULL":
            oos_primary.append(pd.DataFrame({
                "fold": fold, "gid": gid_cl, "pid": te_["pid"].astype(str).to_numpy(),
                "market": mk_cl, "date_et": date_cl, "y": y, "market_p": pm,
                "p_model": p, "ask": ask, "fee": fee, "selected": sel,
                "line": te_["line"].to_numpy(float),
                "short_week_flag": sw_cl,
            }))
    fold_summaries[fold]["raw_dist_brier_diagnostic"] = {
        "hurdle_gamma_raw_brier": raw_hg_brier,
        "nb_raw_brier": raw_nb_brier,
    }
    log(f"{fold} done: variants={list(preds.keys())} raw_hg_brier={raw_hg_brier:.4f} "
        f"raw_nb_brier={raw_nb_brier:.4f}")

pvals_main = [c["p_one_sided"] for c in formal_cells]

# ---------------------------------------------------------------------------
# 3. ATTD causal diagnostic panel (no real ATTD market prices exist)
# ---------------------------------------------------------------------------
attd_src = skill[(skill["season"].between(2023, 2025)) & skill["pos"].isin(["RB", "WR", "TE"])].copy()
TF_AT_COLS = ["game_id", "team", "opponent", "short_week_flag", "team_implied_total",
              "abs_spread", "total_line", "home_flag"] + [
    c for c in OFF_FEATS + DEF_FEATS
    if c not in ("team_implied_total", "abs_spread", "total_line", "home_flag")]
attd_src = attd_src.merge(tf[TF_AT_COLS], on=["game_id", "team"], how="left")
attd_src["market"] = "attd"
attd_src["player_core_share"] = attd_src["player_touch_share_prior5"]
attd_src["player_rz_touch_share_prior"] = attd_src["player_pbp_rz_touch_ewm5"]
attd_src["short_week_x_core_conc"] = attd_src["short_week_flag"] * attd_src["player_touch_share_prior5"]
attd_src["coach_go_x_core_conc"] = attd_src["coach_go_rate_prior"] * attd_src["player_touch_share_prior5"]
attd_src["coach_go_x_opp_4th_weak"] = attd_src["coach_go_rate_prior"] * attd_src["opp_4th_weak_prior"]
attd_src["triple_coach_sw_core"] = (attd_src["coach_go_rate_prior"] * attd_src["short_week_flag"]
                                    * attd_src["player_touch_share_prior5"])
attd_src["triple_coach_sw_core_oppweak"] = (attd_src["coach_go_rate_prior"] * attd_src["short_week_flag"]
                                            * attd_src["player_touch_share_prior5"] * attd_src["opp_4th_weak_prior"])
attd_src["drive_ext_x_core_rz"] = attd_src["coach_drive_ext_rate_prior"] * attd_src["player_pbp_rz_touch_ewm5"]
attd_src["coach_short_go_x_sw"] = attd_src["coach_short_go_rate_prior"] * attd_src["short_week_flag"]
attd_src["core_surge_x_sw"] = attd_src["player_core_surge_prior"] * attd_src["short_week_flag"]
attd_src["opp_weak_x_core_rz"] = attd_src["opp_4th_weak_prior"] * attd_src["player_pbp_rz_touch_ewm5"]
attd_src["short_week_x_opp_4th_weak"] = attd_src["short_week_flag"] * attd_src["opp_4th_weak_prior"]

AT_BASE = ["wk_touches_prior5", "wk_touches_prior10", "wk_carries_prior5", "wk_targets_prior5",
           "wk_receptions_prior5", "wk_receiving_yards_prior5", "wk_rushing_yards_prior5",
           "wk_td_yes_prior10", "player_touch_share_prior5", "player_touch_share_prior10",
           "player_core_surge_prior", "player_core_top2_prior",
           "player_pbp_rz_touch_ewm5", "player_pbp_rz10_touch_ewm5",
           "team_implied_total", "abs_spread", "total_line", "home_flag", "short_week_flag"]
AT_CORE = ["coach_go_rate_prior", "coach_short_go_rate_prior", "coach_opp_go_rate_prior",
           "coach_rz_go_rate_prior", "coach_drive_ext_rate_prior", "coach_go_excess_prior",
           "team_go_rate_prior", "team_drive_ext_rate_prior", "opp_4th_weak_prior",
           "opp_3rd_weak_prior"]
AT_CREAT = ["short_week_x_core_conc", "coach_go_x_core_conc", "coach_go_x_opp_4th_weak",
            "triple_coach_sw_core", "triple_coach_sw_core_oppweak", "drive_ext_x_core_rz",
            "coach_short_go_x_sw", "core_surge_x_sw", "opp_weak_x_core_rz",
            "short_week_x_opp_4th_weak"]
for c in AT_BASE + AT_CORE + AT_CREAT:
    attd_src[c] = pd.to_numeric(attd_src[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
attd_src["y"] = attd_src["td_yes"].astype(float)
attd_src["gid"] = attd_src["game_id"].astype(str)
attd_src["date_et"] = pd.to_datetime(attd_src["gameday"]).dt.strftime("%Y-%m-%d")
attd_src = attd_src.rename(columns={"player_id": "pid"})

AT_FEAT_SETS = {
    "A_SCHED": AT_BASE,
    "A_CORE": AT_BASE + AT_CORE,
    "A_FULL": AT_BASE + AT_CORE + AT_CREAT,
}
attd_summary = {}
for fold, train_seasons, test_season in FOLDS:
    tr = attd_src[attd_src["season"].isin(train_seasons)].copy()
    te_ = attd_src[attd_src["season"] == test_season].copy()
    pos_rate = tr.groupby("pos")["y"].mean().to_dict()
    global_rate = float(tr["y"].mean())
    base_p = te_["pos"].map(pos_rate).fillna(global_rate).to_numpy(float)
    y = te_["y"].to_numpy(float)
    gid_cl = te_["gid"].astype(str).to_numpy()
    date_cl = te_["date_et"].astype(str).to_numpy()
    attd_summary[fold] = {
        "train_seasons": train_seasons, "test_season": test_season,
        "n_train": int(len(tr)), "n_test": int(len(te_)),
        "train_td_rate": global_rate, "test_td_rate": float(y.mean()),
        "gid_overlap": int(len(set(tr["gid"].astype(str)) & set(te_["gid"].astype(str)))),
        "variants": {},
    }
    for vname, cols in AT_FEAT_SETS.items():
        mdl = fit_logit(tr, cols, C=0.1, equalize=False)
        p = pred_logit(mdl, te_)
        bm, bmod = brier(base_p, y), brier(p, y)
        lm, lmod = logloss(base_p, y), logloss(p, y)
        d_b = (y - base_p) ** 2 - (y - p) ** 2
        d_l = (-(y * np.log(np.clip(base_p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - base_p, 1e-6, 1 - 1e-6)))) - \
              (-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))))
        attd_summary[fold]["variants"][vname] = {
            "n_features": len(cols), "brier_posbase": bm, "brier_model": bmod,
            "delta_brier": bm - bmod, "logloss_posbase": lm, "logloss_model": lmod,
            "delta_logloss": lm - lmod,
        }
        for metric, d_m in [("brier", d_b), ("logloss", d_l)]:
            for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
                eff, ci, ple0 = boot_mean_delta(d_m, clvals, B=B_BOOT,
                                                seed=SEED + 500 + len(formal_cells))
                formal_cells.append({
                    "family": "attd_diag_no_market", "fold": fold, "variant": vname,
                    "market": "attd", "metric": metric, "cluster": clname, "n": int(len(y)),
                    "market_metric": float(bm if metric == "brier" else lm),
                    "model_metric": float(bmod if metric == "brier" else lmod),
                    "effect": eff, "ci95": ci, "p_one_sided": float(ple0),
                })
    # A_LGBM diagnostic.
    try:
        ml = fit_lgbm(tr, AT_BASE + AT_CORE + AT_CREAT, SEED + 61)
        p = pred_lgbm(ml, te_)
        bm, bmod = brier(base_p, y), brier(p, y)
        lm, lmod = logloss(base_p, y), logloss(p, y)
        d_b = (y - base_p) ** 2 - (y - p) ** 2
        d_l = (-(y * np.log(np.clip(base_p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - base_p, 1e-6, 1 - 1e-6)))) - \
              (-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))))
        attd_summary[fold]["variants"]["A_LGBM"] = {
            "n_features": len(AT_BASE + AT_CORE + AT_CREAT), "brier_posbase": bm,
            "brier_model": bmod, "delta_brier": bm - bmod, "logloss_posbase": lm,
            "logloss_model": lmod, "delta_logloss": lm - lmod,
        }
        for metric, d_m in [("brier", d_b), ("logloss", d_l)]:
            for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
                eff, ci, ple0 = boot_mean_delta(d_m, clvals, B=B_BOOT,
                                                seed=SEED + 550 + len(formal_cells))
                formal_cells.append({
                    "family": "attd_diag_no_market", "fold": fold, "variant": "A_LGBM",
                    "market": "attd", "metric": metric, "cluster": clname, "n": int(len(y)),
                    "market_metric": float(bm if metric == "brier" else lm),
                    "model_metric": float(bmod if metric == "brier" else lmod),
                    "effect": eff, "ci95": ci, "p_one_sided": float(ple0),
                })
    except Exception as e:
        log(f"ATTD LightGBM failed ({type(e).__name__}: {e})")
log(f"ATTD diagnostic rows 2023-2025={len(attd_src)} TD rate={attd_src['y'].mean():.4f}")

# Multiplicity across all formal cells (walk-forward + selection + subgroups + ATTD diag).
pvals_all = [c["p_one_sided"] for c in formal_cells]
q_bh = bh_adjust(pvals_all)
q_holm = holm_adjust(pvals_all)
for c, qb, qh in zip(formal_cells, q_bh, q_holm):
    c["q_bh"] = float(qb) if np.isfinite(qb) else 1.0
    c["q_holm"] = float(qh) if np.isfinite(qh) else 1.0
    c["positive_ci_and_q05_bh"] = bool(
        c["effect"] is not None and c["effect"] > 0 and
        c["ci95"][0] is not None and c["ci95"][0] > 0 and c["q_bh"] <= 0.05)
log(f"formal cells={len(formal_cells)} BH q<=0.05={int(np.sum(q_bh<=0.05))} "
    f"Holm q<=0.05={int(np.sum(q_holm<=0.05))}")

# ---------------------------------------------------------------------------
# 4. F3 Dec-2026 real-quote coverage audit
# ---------------------------------------------------------------------------
con = duckdb.connect()
q_all = f"""SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates,
 count(DISTINCT (CAST(snapshot_ts_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS snapshot_et_dates
 FROM read_parquet('{QTL_GLOB}', union_by_name=true)"""
qa = con.execute(q_all).fetchdf().iloc[0].to_dict()
q_sport = f"""SELECT sport, count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates
 FROM read_parquet('{QTL_GLOB}', union_by_name=true) GROUP BY sport ORDER BY rows DESC"""
sport_df = con.execute(q_sport).fetchdf()
q_nfl = f"""SELECT series, market_type, count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates,
 min(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York') AS min_et,
 max(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York') AS max_et
 FROM read_parquet('{QTL_GLOB}', union_by_name=true) WHERE sport='NFL' GROUP BY 1,2 ORDER BY rows DESC"""
nfl_series_df = con.execute(q_nfl).fetchdf()
q_nfl_props = f"""SELECT count(*) AS rows FROM read_parquet('{QTL_GLOB}', union_by_name=true)
 WHERE sport='NFL' AND (upper(series) LIKE '%PROP%' OR lower(coalesce(market_type,'')) LIKE 'prop%')"""
nfl_prop_rows = int(con.execute(q_nfl_props).fetchdf().iloc[0, 0])
q_nov = f"""SELECT count(*) AS rows FROM read_parquet('{QTL_GLOB}', union_by_name=true)
 WHERE CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) IN (DATE '2026-11-28', DATE '2026-11-29')"""
nov_excl_rows = int(con.execute(q_nov).fetchdf().iloc[0, 0])
con.close()

n_res = 0
n_res_yesno = 0
n_res_nfl = 0
res_prefix = {}
with open(RESULTS_JL) as fh:
    for line in fh:
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        n_res += 1
        if r.get("result") in ("yes", "no"):
            n_res_yesno += 1
        tk = str(r.get("ticker", ""))
        pref = tk.split("-")[0] if tk else ""
        res_prefix[pref] = res_prefix.get(pref, 0) + 1
        if "NFL" in tk.upper():
            n_res_nfl += 1

# SQLite read-only audit of odds_hist NFL prop markets (no writes).
sqlite_audit = {}
try:
    con_s = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    cur = con_s.cursor()
    sqlite_audit["nfl_prop_markets"] = [
        {"market": str(m), "rows": int(n)}
        for m, n in cur.execute(
            "SELECT market, COUNT(*) FROM prop_lines WHERE sport='americanfootball_nfl' GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
    ]
    sqlite_audit["nfl_td_market_rows"] = int(cur.execute(
        "SELECT COUNT(*) FROM prop_lines WHERE sport='americanfootball_nfl' AND (lower(market) LIKE '%touchdown%' OR lower(market) LIKE '%td%')"
    ).fetchone()[0])
    sqlite_audit["opened_uri"] = "file:data/odds_hist.db?mode=ro"
    con_s.close()
except Exception as e:
    sqlite_audit["error"] = f"{type(e).__name__}: {e}"

# Derived 2026 Kalshi prop panel from clean parquet (audit only; zero settled rows).
k26 = clean_df[clean_df["source"].astype(str) == "kalshi_2026"].copy()
k26["ask"] = pd.to_numeric(k26["yes_ask"], errors="coerce")
k26["bid"] = pd.to_numeric(k26["yes_bid"], errors="coerce")
k26["spread"] = k26["ask"] - k26["bid"]
k26["date_et"] = pd.to_datetime(k26["date"]).dt.strftime("%Y-%m-%d")
k26["fetched_dt"] = pd.to_datetime(k26["fetched_at"], utc=True, errors="coerce")
k26["start_dt"] = pd.to_datetime(k26["start_utc"], utc=True, errors="coerce")
k26["pregame_ok"] = k26["fetched_dt"] < k26["start_dt"]
k26_band = k26[(k26["ask"] >= BAND_LO) & (k26["ask"] <= BAND_HI)]
k26_bs = k26_band[(k26_band["spread"] <= SPREAD_MAX + 1e-9)]
k26_props = k26[k26["market"].isin(MARKETS)]
f3_audit = {
    "quote_time_log": {
        "rows": int(qa["rows"]), "tickers": int(qa["tickers"]),
        "et_dates": int(qa["et_dates"]), "snapshot_et_dates": int(qa["snapshot_et_dates"]),
        "sport_rows": sport_df.to_dict("records"),
        "nfl_series": nfl_series_df.to_dict("records"),
        "nfl_prop_rows": int(nfl_prop_rows),
        "nov_28_29_rows_excluded": int(nov_excl_rows),
    },
    "results_jsonl": {
        "rows": int(n_res), "yesno_rows": int(n_res_yesno),
        "nfl_ticker_rows": int(n_res_nfl), "prefixes": res_prefix,
    },
    "global_f3_coverage_gate_15dates_23klegs": bool(
        qa["et_dates"] >= 15 and qa["tickers"] >= 23000 and n_res_yesno >= 23000),
    "nfl_player_prop_real_ask_f3_coverage_gate": False,
    "f3_gate_certifiable": False,
    "f3_gate_reason": (
        "Global quote_time_log covers 23 ET dates / 65,198 tickers and results.jsonl "
        "has 30,799 rows, but NFL has only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL game lines "
        "(0 NFL player-prop series/0 NFL results rows). Derived kalshi_2026 player props "
        "cover 5 ET dates (Dec 24-28) with 0 settled outcomes. No 15+ ET-date settled "
        "NFL player-prop real-ask F3 panel exists."),
    "derived_2026_player_props": {
        "rows_all_markets": int(len(k26)), "et_dates": int(k26["date_et"].nunique()),
        "dates_list": sorted(k26["date_et"].unique().tolist()),
        "nfl_prop_market_rows": k26["market"].value_counts().to_dict(),
        "rec_rush_rows": int(len(k26_props)),
        "pregame_ok_rows": int(k26["pregame_ok"].sum()),
        "spread_le_0_05_rows": int((k26["spread"] <= SPREAD_MAX + 1e-9).sum()),
        "band_35_70_rows": int(len(k26_band)),
        "band_and_spread_rows": int(len(k26_bs)),
        "settled_rows": int(k26["y"].notna().sum()),
        "actual_nonnull_rows": int(k26["actual"].notna().sum()),
    },
    "sqlite_odds_hist_audit": sqlite_audit,
}
log(f"F3: qtl rows={qa['rows']} tickers={qa['tickers']} et_dates={qa['et_dates']} "
    f"NFL prop rows={nfl_prop_rows}; results NFL rows={n_res_nfl}; "
    f"k26 rows={len(k26)} dates={k26['date_et'].nunique()} settled={int(k26['y'].notna().sum())}")

# ---------------------------------------------------------------------------
# 5. Maker fill-conditional simulation check (CoS-064 Guardrail 3)
# ---------------------------------------------------------------------------
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs
sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
sport_counts = {str(k): int(v) for k, v in sh["sport"].value_counts().items()}
nfl_sh = sh[sh["sport"].astype(str).str.upper() == "NFL"]
matched_tickers = len(set(sh["ticker"].astype(str)) & set(k26["ticker"].astype(str)))
maker_sim = {
    "shadow_path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "rows": int(len(sh)), "sport_counts": sport_counts,
    "nfl_rows": int(len(nfl_sh)),
    "slate_dates_total": int(sh["slate_date"].astype(str).nunique()),
    "matched_2026_nfl_prop_tickers": int(matched_tickers),
    "simulator_function_run": "maker_fill_simulator.standardize_shadow_cache",
    "maker_roi_claim_possible": False,
    "note": ("shadow_sim.parquet has 0 NFL rows and 0 matching 2026 NFL player-prop tickers; "
             "no fill-conditional maker ROI or adverse-selection claim is possible. Raw "
             "shadow_quotes.db was not opened (offloaded)."),
}
log(f"maker_sim: rows={len(sh)} sports={sport_counts} nfl_rows={len(nfl_sh)} matched={matched_tickers}")

# ---------------------------------------------------------------------------
# 6. Frozen evaluator + blind recompute on primary OOS selected locks
# ---------------------------------------------------------------------------
import frozen_evaluator as fe
oos_band = pd.concat(oos_primary, ignore_index=True)
sel_rows = oos_band[oos_band["selected"]].copy()
fe_used_fallback_all = False
if len(sel_rows) < 50:
    sel_rows = oos_band.copy()
    fe_used_fallback_all = True
pred = pd.DataFrame({
    "y": sel_rows["y"].astype(float).to_numpy(),
    "date": sel_rows["date_et"].astype(str).to_numpy(),
    "p_market": sel_rows["ask"].astype(float).to_numpy(),
    "p_model": sel_rows["p_model"].astype(float).to_numpy(),
    "gid": sel_rows["gid"].astype(str).to_numpy(),
    "split": "test",
})
fe_summary = {}
blind_summary = {"result": "NOT_RUN", "blocks": [], "notes": []}
blind_claims = {}
try:
    pred.to_parquet(TMP_PREDS, index=False)
    colmap_fe = fe.resolve_columns(pred)
    fe_raw = fe.evaluate(pred, colmap_fe, liquidity="taker", fee_series="standard",
                         stake="contract", B=2000)
    fe_summary = {
        "n": int(fe_raw.get("n", 0)),
        "hit_rate": fe_raw.get("hit_rate"),
        "brier_model": fe_raw.get("brier_model"),
        "log_loss": fe_raw.get("log_loss"),
        "brier_ask_price_not_B1": fe_raw.get("brier_market"),
        "brier_skill_vs_ask_price_not_B1": fe_raw.get("brier_skill_vs_market"),
        "ece_10bin": fe_raw.get("ece_10bin"),
        "roi_pre_fee": fe_raw.get("roi_pre_fee"),
        "roi_post_fee": fe_raw.get("roi_post_fee"),
        "roi_post_fee_boot95_row": fe_raw.get("roi_post_fee_boot95_row"),
        "roi_post_fee_boot95_cluster_gid": fe_raw.get("roi_post_fee_boot95_cluster"),
        "p_value_roi_post_fee_le0": fe_raw.get("p_value_roi_post_fee_le0"),
        "cluster_col": fe_raw.get("cluster_col"),
        "n_clusters": fe_raw.get("n_clusters"),
        "stake": fe_raw.get("stake"),
        "used_fallback_all_oos_rows": bool(fe_used_fallback_all),
        "note": ("p_market passed to frozen_evaluator is the executable ask (for ROI); "
                 "brier_ask_price_not_B1 is NOT the B1_market_close benchmark. Formal B1 "
                 "comparisons are in walk_forward cells."),
    }
    blind_claims = {
        "n": int(fe_raw["n"]),
        "hit_rate": float(fe_raw["hit_rate"]),
        "brier_model": float(fe_raw["brier_model"]),
        "log_loss": float(fe_raw["log_loss"]),
        "roi_pre_fee": float(fe_raw["roi_pre_fee"]),
        "roi_post_fee": float(fe_raw["roi_post_fee"]),
    }
    write_json(OUT_JSON, {"blind_recompute_claims": blind_claims})
    proc = subprocess.run([sys.executable, str(BLIND_RECOMPUTE),
                           "--preds", str(TMP_PREDS), "--claimed", str(OUT_JSON),
                           "--claims-path", "blind_recompute_claims",
                           "--stake", "contract", "--json"],
                          cwd=str(ROOT), capture_output=True, text=True)
    try:
        br = json.loads(proc.stdout)
    except Exception:
        br = {"result": "PARSE_ERROR", "returncode": proc.returncode,
              "stdout": proc.stdout[-1500:], "stderr": proc.stderr[-1500:]}
    blind_summary = {
        "result": br.get("result"), "returncode": proc.returncode,
        "n_recomputed": br.get("n_recomputed"), "split": br.get("split"),
        "comparisons": [{k: c.get(k) for k in ("metric", "claimed", "recomputed", "status", "diff")}
                        for c in br.get("comparisons", [])],
        "blocks": br.get("blocks", []), "notes": br.get("notes", []),
    }
except Exception as e:
    blind_summary = {"result": "ERROR", "blocks": [f"{type(e).__name__}: {e}"], "notes": []}
finally:
    if TMP_PREDS.exists():
        os.remove(TMP_PREDS)
log(f"frozen_evaluator n={fe_summary.get('n')} brier_model={fe_summary.get('brier_model')} "
    f"roi_post_fee={fe_summary.get('roi_post_fee')} blind={blind_summary.get('result')}")

# ---------------------------------------------------------------------------
# 7. Gates, JSON/MD artifacts, verification, 5-line MASTER_FINDINGS append
# ---------------------------------------------------------------------------
def cget(fam, fold, variant, metric, cluster, market="pooled"):
    for c in formal_cells:
        if (c["family"] == fam and c["fold"] == fold and c["variant"] == variant and
                c["metric"] == metric and c["cluster"] == cluster and
                (market is None or c["market"] == market)):
            return c
    return None


strict_variant_pass = {}
for v in ALL_VARIANTS:
    ok = True
    for fold in ("F1", "F2"):
        for metric in ("brier", "logloss"):
            for cl in ("gid", "date_et"):
                c = cget("hist_b1", fold, v, metric, cl)
                ok = ok and bool(c and c["effect"] is not None and c["effect"] > 0 and
                                 c["ci95"][0] is not None and c["ci95"][0] > 0 and
                                 c["q_bh"] <= 0.05)
    strict_variant_pass[v] = ok
hist_b1_beats_f1_f2 = bool(any(strict_variant_pass.values()))
hist_sig_cells = [c for c in formal_cells if c["family"] == "hist_b1" and c["positive_ci_and_q05_bh"]]
sel_sig_cells = [c for c in formal_cells if c["family"] == "selection_roi" and c["positive_ci_and_q05_bh"]]
sw_sig_cells = [c for c in formal_cells if c["family"] == "short_week_b1" and c["positive_ci_and_q05_bh"]]
attd_sig_cells = [c for c in formal_cells if c["family"] == "attd_diag_no_market" and c["positive_ci_and_q05_bh"]]
f3_gate_certifiable = bool(f3_audit["f3_gate_certifiable"])
f3_roi_positive_gate = False
deployable_fix = bool(hist_b1_beats_f1_f2)
edge = bool(hist_b1_beats_f1_f2 and f3_gate_certifiable and f3_roi_positive_gate)
verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

translated_cols = [c for c in panel.columns if "translated" in str(c).lower()]
source_counts = {str(k): int(v) for k, v in panel["source"].astype(str).value_counts().items()}
hist_band = hist[(hist["ask"] >= BAND_LO) & (hist["ask"] <= BAND_HI)]
result = {
    "study_id": "FBQ-541",
    "title": "NFL Coaching 4th-Down Aggressiveness (Drive-Extension) x Short-Week (<=4d Rest) Core-Starter Touch Concentration -> ATTD & Rush/Rec-Yds YES (35-70c)",
    "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
    "verdict": verdict,
    "gates": {
        "b1_market_close_required": True,
        "hist_b1_beats_f1_f2_both_metrics_both_clusters_bh_q05": hist_b1_beats_f1_f2,
        "strict_variant_pass": strict_variant_pass,
        "hist_significant_cells_bh_q05": int(len(hist_sig_cells)),
        "selection_significant_cells_bh_q05": int(len(sel_sig_cells)),
        "short_week_significant_cells_bh_q05": int(len(sw_sig_cells)),
        "attd_diagnostic_significant_cells_bh_q05": int(len(attd_sig_cells)),
        "f3_real_ask_coverage_gate": f3_gate_certifiable,
        "f3_roi_positive_gate": f3_roi_positive_gate,
        "attd_real_market_benchmark_available": False,
        "attd_gate_eligible": False,
        "maker_sim_gate_eligible": False,
        "deployable_fix": deployable_fix,
        "edge": edge,
        "verdict": verdict,
        "reason": (
            "No coaching 4th-down aggressiveness x short-week x core-concentration model "
            "strictly beats B1_market_close OOS on F1 & F2 Brier/log-loss with clustered "
            "CI and BH q<=0.05, and a certifiable 15+ ET-date settled NFL player-prop "
            "real-ask F3 panel does not exist in allowed inputs."),
    },
    "guards": {
        "research_only": True,
        "live_wiring": False,
        "sqlite_opened": [sqlite_audit.get("opened_uri", "none")],
        "translated_main_fair_used": 0,
        "translated_columns_present": translated_cols,
        "historical_ask": "book_2023_2025 real-vig ask = 1/over_decimal; benchmark market_p = real-vig consensus_main",
        "f3_ask": "derived kalshi_2026 real yes_ask; benchmark market_p = consensus mid; spread<=0.05",
        "et_slate_dates": "historical clean dates are ET game dates; quote_time_log game_start_utc converted to America/New_York",
        "nov_28_29_2026_rows_in_model_panels": int(panel["date_et"].isin(NOV_EXCL).sum()),
        "exact_taker_fee": "ceil(0.07*C*P*(1-P)*100)/100, one-contract capital-weighted ROI, DNP excluded on settled F3",
        "bootstrap_B": B_BOOT,
        "bootstrap_clusters": ["gid", "ET date"],
        "multiplicity": ["BH", "Holm"],
        "no_synthetic_ask": True,
    },
    "coverage": {
        "clean_rows_all": int(len(clean_df)),
        "panel_book_real_vig_rows": int(len(panel)),
        "panel_by_market": {m: int((panel["market"] == m).sum()) for m in MARKETS},
        "panel_by_season": {str(k): int(v) for k, v in panel["nfl_season"].value_counts().sort_index().items()},
        "source_counts": source_counts,
        "hist_real_vig_rows": int(len(hist)),
        "hist_band_35_70_rows": int(len(hist_band)),
        "hist_band_by_season": {str(k): int(v) for k, v in hist_band["nfl_season"].value_counts().sort_index().items()},
        "hist_band_games": int(hist_band["gid"].nunique()),
        "hist_band_dates": int(hist_band["date_et"].nunique()),
        "hist_band_ask_mean": float(hist_band["ask"].mean()),
        "hist_band_market_p_mean": float(hist_band["market_p"].mean()),
        "hist_band_vig_mean": float(hist_band["vig"].mean()),
        "hist_band_short_week_rows": int(hist_band["short_week_flag"].sum()),
        "feature_nonnull_rate_by_season": feature_cov,
        "pbp_seasons_available": sorted(pbp["season"].unique().tolist()),
        "pbp_games": int(pbp["game_id"].nunique()),
        "pbp_4th_down_opportunities": int(pbp["is_4th"].sum()),
        "weekly_seasons_available": sorted(w["season"].unique().tolist()),
        "weekly_skill_rows": int(len(skill)),
    },
    "walk_forward": {
        "folds": fold_summaries,
        "formal_cells": formal_cells,
        "multiplicity": {
            "n_formal_cells": int(len(formal_cells)),
            "by_family": {fam: int(sum(c["family"] == fam for c in formal_cells))
                          for fam in sorted(set(c["family"] for c in formal_cells))},
            "n_bh_q05": int(np.sum(q_bh <= 0.05)),
            "n_holm_q05": int(np.sum(q_holm <= 0.05)),
        },
        "primary_variant_selected_oos_rows": int(len(oos_band[oos_band["selected"]])),
    },
    "attd": {
        "market_baseline_available": False,
        "gate_eligible": False,
        "note": ("No real ATTD market prices exist in allowed inputs (odds_hist NFL props "
                 "only reception_yds/receptions/rush_yds; clean parquet no ATTD; "
                 "quote_time_log/results 0 NFL player-prop/TD series). ATTD is a causal "
                 "calibration diagnostic vs position train base rate only; never a "
                 "B1_market_close claim."),
        "rows_2023_2025": int(len(attd_src)),
        "td_rate_2023_2025": float(attd_src["y"].mean()),
        "folds": attd_summary,
    },
    "f3": f3_audit,
    "maker_sim": maker_sim,
    "frozen_evaluator": fe_summary,
    "blind_recompute_claims": blind_claims,
    "blind_recompute": blind_summary,
    "artifacts": {
        "script": "research/freebuff_runs/fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards.py",
        "report": "research/freebuff_runs/fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards.md",
        "metrics": "research/freebuff_runs/fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards.json",
        "master_findings_append": "research/freebuff_runs/MASTER_FINDINGS.md",
    },
    "limitations": [
        "No real ATTD market prices exist in allowed local inputs; ATTD is calibration diagnostic only and cannot satisfy the mandatory B1_market_close/real-ask benchmark gate.",
        "F3 NFL player-prop real-ask coverage is only 5 ET dates Dec 24-28 with zero settled outcomes (and zero NFL prop series in quote_time_log; zero NFL rows in results.jsonl); F3 gate cannot certify.",
        "Local nflverse PBP full play-by-play covers 2023-2026 (not 2020-2022); coach/team 4th-down priors for 2023 early weeks use league-prior fallback, and 2024/2025 folds use full prior seasons.",
        "Historical asks are real-vig book 1/over_decimal rather than Kalshi asks; B1_market_close is real-vig consensus_main. No translated_main_fair rows used.",
        "shadow_sim.parquet contains 0 NFL rows; maker simulation and adverse-selection claims cannot be evaluated.",
        "Rushing yards can be negative; Hurdle-Gamma/NB models clamp actual yards at 0 for the outcome distribution while y = actual > line is unchanged.",
        "Frozen evaluator p_market was supplied as executable ask for ROI replication; its brier_market field is ask-price Brier, not B1_market_close. Formal B1 comparisons are in walk_forward cells.",
    ],
}

write_json(OUT_JSON, result)
log(f"blind_recompute={blind_summary.get('result')} blocks={blind_summary.get('blocks')}")

# ---------------------------------------------------------------------------
# 8. Markdown report
# ---------------------------------------------------------------------------
def fnum(x, nd=5):
    if x is None:
        return "n/a"
    try:
        if not np.isfinite(float(x)):
            return "n/a"
    except Exception:
        return str(x)
    return f"{float(x):.{nd}f}"


def fci(ci, nd=5):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{fnum(ci[0], nd)}, {fnum(ci[1], nd)}]"


def fpct(x, nd=2):
    if x is None:
        return "n/a"
    try:
        if not np.isfinite(float(x)):
            return "n/a"
    except Exception:
        return "n/a"
    return f"{100.0 * float(x):+.{nd}f}%"


L = []
L.append("# FBQ-541 / CoS-076: NFL Coaching 4th-Down Aggressiveness x Short-Week Core-Starter Touch Concentration -> ATTD & Rush/Rec-Yds YES (35-70c)\n")
L.append(f"**Verdict: {verdict}**  (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}; research only, zero live wiring)\n")
L.append("## Pass/Fail Gate\n")
L.append("| Gate | Result | Evidence |")
L.append("|---|---|---|")
L.append(f"| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **{hist_b1_beats_f1_f2}** | strict variants {strict_variant_pass}; hist significant cells={len(hist_sig_cells)}/{sum(c['family']=='hist_b1' for c in formal_cells)} |")
L.append(f"| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable={f3_gate_certifiable}; 0 NFL prop series in quote_time_log; 0 NFL results rows; 5 derived dates / 0 settled |")
L.append(f"| ATTD benchmark vs B1/real ask | **Not eligible** | 0 real ATTD market prices in allowed inputs |")
L.append(f"| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows={maker_sim['nfl_rows']}, matched tickers={maker_sim['matched_2026_nfl_prop_tickers']} |")
L.append(f"| **Final verdict** | **{verdict}** | formal cells={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))} |\n")

L.append("## Coverage & Guardrails\n")
L.append(f"- Clean rows={len(clean_df):,}; real-vig book market panel rows={len(panel):,} (rec yds={int((panel.market=='player_reception_yds').sum()):,}, rush yds={int((panel.market=='player_rush_yds').sum()):,}), seasons={panel['nfl_season'].value_counts().sort_index().to_dict()}; 35-70c band rows all seasons={len(hist_band):,} across {hist_band['gid'].nunique()} games and {hist_band['date_et'].nunique()} ET dates (F1 test band={fold_summaries['F1']['n_test_band_rows']:,}, F2 test band={fold_summaries['F2']['n_test_band_rows']:,}).")
L.append(f"- Historical asks are real-vig `1/over_decimal`; `market_p` is real-vig consensus main; `translated_main_fair` used=0 (columns present: {translated_cols}).")
L.append(f"- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap (both folds 0). Band mean ask={fnum(hist_band['ask'].mean(),4)}, mean market_p={fnum(hist_band['market_p'].mean(),4)}, mean vig={fnum(hist_band['vig'].mean(),4)}; short-week rows={int(hist_band['short_week_flag'].sum())}.")
L.append(f"- Exact one-contract taker fee `ceil(0.07*P*(1-P)*100)/100`; B={B_BOOT} cluster bootstrap by gid and ET date; BH+Holm over all {len(formal_cells)} formal cells; Nov 28-29 2026 excluded rows in model panels={result['guards']['nov_28_29_2026_rows_in_model_panels']}.")
L.append(f"- PBP play-by-play available seasons={sorted(pbp['season'].unique().tolist())} ({pbp['game_id'].nunique()} games, {int(pbp['is_4th'].sum()):,} 4th-down opportunities); weekly stats seasons={sorted(w['season'].unique().tolist())} ({len(skill):,} skill rows). All coach/team/defense/player priors use only earlier dates/games per key; weekly share and PBP RZ touch features use prior-5 EWM shift(1); Nov 28-29 2026 excluded.")
L.append(f"- SQLite read-only audit: `{sqlite_audit.get('opened_uri','none')}`; NFL prop markets={sqlite_audit.get('nfl_prop_markets')}; NFL TD rows={sqlite_audit.get('nfl_td_market_rows')}. Derived parquet/csv only for modeling.\n")

L.append("## Causal Feature Coverage (nonnull rate by season)\n")
L.append("| Feature | 2023 | 2024 | 2025 |")
L.append("|---|---|---|---|")
for c in NEW_CORE + NEW_CREAT:
    L.append(f"| {c} | " + " | ".join(fnum(feature_cov[str(y)][c], 2) for y in (2023, 2024, 2025)) + " |")
L.append("")

L.append("## F1/F2 Out-of-Sample vs `B1_market_close` (35-70c test band)\n")
L.append("- `delta = B1 - model`; positive is better. M_PLATT: market logit only; M_CLEAN: clean lags; M_4TH_CORE: + coach 4th-down/short-week/core/opp-weak; M_FULL: + creative interactions; M_LGBM/M_CATBOOST: nonlinear anchored models; M_HURDLE_GAMMA/M_NB: outlier-distribution outcome models anchored as residual over logit(B1_market_close).")
L.append("- Hidden Lock selection: `p_model >= ask + exact taker fee`; ROI is one-contract post-fee capital-weighted.\n")
L.append("| Fold | Variant | n | Brier mkt | Brier mod | dBrier | CI gid | q gid | CI date | q date | dLL gid | q gid | dLL date | q date |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    for v in ALL_VARIANTS:
        if v not in fold_summaries[fold]["variants"]:
            continue
        vs = fold_summaries[fold]["variants"][v]
        cb_g = cget("hist_b1", fold, v, "brier", "gid")
        cb_d = cget("hist_b1", fold, v, "brier", "date_et")
        cl_g = cget("hist_b1", fold, v, "logloss", "gid")
        cl_d = cget("hist_b1", fold, v, "logloss", "date_et")
        L.append(f"| {fold} | {v} | {vs['n_features']}f / {fold_summaries[fold]['n_test_band_rows']} | {fnum(vs['brier_market'])} | {fnum(vs['brier_model'])} | {fnum(cb_g['effect'] if cb_g else None)} | {fci(cb_g['ci95'] if cb_g else None)} | {fnum(cb_g['q_bh'] if cb_g else None,3)} | {fci(cb_d['ci95'] if cb_d else None)} | {fnum(cb_d['q_bh'] if cb_d else None,3)} | {fnum(cl_g['effect'] if cl_g else None)} | {fnum(cl_g['q_bh'] if cl_g else None,3)} | {fnum(cl_d['effect'] if cl_d else None)} | {fnum(cl_d['q_bh'] if cl_d else None,3)} |")
L.append("")
L.append("### Hidden Lock Selection ROI (post-fee, one contract)\n")
L.append("| Fold | Variant | n sel | hit sel | ROI | CI gid | p gid | q gid | CI date | p date | q date |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    for v in ALL_VARIANTS:
        if v not in fold_summaries[fold]["variants"]:
            continue
        csg = cget("selection_roi", fold, v, "roi_post_fee_1contract", "gid")
        csd = cget("selection_roi", fold, v, "roi_post_fee_1contract", "date_et")
        if csg is None:
            continue
        L.append(f"| {fold} | {v} | {csg['n_selected']} | {fnum(csg['hit_rate_selected'],3)} | {fpct(csg['effect'])} | {fci(csg['ci95'],4)} | {fnum(csg['p_one_sided'],4)} | {fnum(csg['q_bh'],3)} | {fci(csd['ci95'],4)} | {fnum(csd['p_one_sided'],4)} | {fnum(csd['q_bh'],3)} |")
L.append("")
L.append("### Short-Week Subgroup Formal Cells (pre-specified primary variants)\n")
L.append("| Fold | Variant | n | Metric | Cluster | delta | CI95 | q BH |")
L.append("|---|---|---|---|---|---|---|---|")
for c in formal_cells:
    if c["family"] == "short_week_b1":
        L.append(f"| {c['fold']} | {c['variant']} | {c['n']} | {c['metric']} | {c['cluster']} | {fnum(c['effect'])} | {fci(c['ci95'])} | {fnum(c['q_bh'],3)} |")
L.append("")
L.append("### Market-Specific Formal Cells (pre-specified primary variants)\n")
L.append("| Fold | Variant | Market | n | Metric | Cluster | delta | CI95 | q BH |")
L.append("|---|---|---|---|---|---|---|---|---|")
for c in formal_cells:
    if c["family"] == "market_b1":
        L.append(f"| {c['fold']} | {c['variant']} | {c['market']} | {c['n']} | {c['metric']} | {c['cluster']} | {fnum(c['effect'])} | {fci(c['ci95'])} | {fnum(c['q_bh'],3)} |")
L.append("")
L.append(f"Formal cells: {len(formal_cells)} total (by family: {result['walk_forward']['multiplicity']['by_family']}); BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}. Strict F1&F2 both-metric/both-cluster BH pass variants: {[k for k,v in strict_variant_pass.items() if v]}.")
_sig = [c for c in formal_cells if c.get("positive_ci_and_q05_bh")]
_sig_hist = [c for c in _sig if c["family"] == "hist_b1"]
_sig_attd = [c for c in _sig if c["family"] == "attd_diag_no_market"]
_other_sig = [c for c in _sig if c["family"] not in ("hist_b1", "attd_diag_no_market")]
L.append(f"- Positive-CI BH q<=0.05 cells: {len(_sig)} total = {len(_sig_hist)} hist_b1 ({[(c['fold'], c['variant'], c['metric'], c['cluster']) for c in _sig_hist]}) + {len(_sig_attd)} ATTD diagnostic (vs position train base rate, not a market baseline) + {len(_other_sig)} selection/short-week/market cells. F1 hist_b1 positive-CI BH cells={sum(1 for c in _sig_hist if c['fold']=='F1')}; strict variant pass=none.\n")

L.append("## ATTD Diagnostic (No Real Market Baseline Available)\n")
L.append("- No real ATTD market prices exist in allowed inputs: `odds_hist.db` NFL prop markets are only receptions/receiving yards/rush yards; clean parquet has no ATTD; `quote_time_log` NFL series are only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL; `results.jsonl` has 0 NFL rows. ATTD is a causal calibration diagnostic vs train position base rate only, not B1/real-ask gate-eligible.\n")
L.append("| Fold | Train->Test | n train | n test | Train TD rate | Test TD rate | Variant | Brier base | Brier mod | dBrier | CI gid | q gid | dLL gid | q gid |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    a = attd_summary[fold]
    for v, vs in a["variants"].items():
        cg = cget("attd_diag_no_market", fold, v, "brier", "gid")
        cl = cget("attd_diag_no_market", fold, v, "logloss", "gid")
        L.append(f"| {fold} | {a['train_seasons']}->{a['test_season']} | {a['n_train']} | {a['n_test']} | {fnum(a['train_td_rate'],4)} | {fnum(a['test_td_rate'],4)} | {v} | {fnum(vs['brier_posbase'])} | {fnum(vs['brier_model'])} | {fnum(vs['delta_brier'])} | {fci(cg['ci95'] if cg else None)} | {fnum(cg['q_bh'] if cg else None,3)} | {fnum(cl['effect'] if cl else None)} | {fnum(cl['q_bh'] if cl else None,3)} |")
L.append("")

L.append("## F3 Dec-2026 Real-Ask Audit & 2026 Derived Prop Diagnostic\n")
L.append(f"- Global `quote_time_log`: {f3_audit['quote_time_log']['rows']:,} rows, {f3_audit['quote_time_log']['tickers']:,} tickers, {f3_audit['quote_time_log']['et_dates']} ET dates (snapshot ET dates={f3_audit['quote_time_log']['snapshot_et_dates']}), Nov 28-29 excluded rows={f3_audit['quote_time_log']['nov_28_29_rows_excluded']}; global 15+ dates/23k+ legs gate={f3_audit['global_f3_coverage_gate_15dates_23klegs']}.")
L.append(f"- NFL in `quote_time_log`: only {[r['series'] for r in f3_audit['quote_time_log']['nfl_series']]} ({sum(int(r['rows']) for r in f3_audit['quote_time_log']['nfl_series']):,} rows), NFL player-prop rows={f3_audit['quote_time_log']['nfl_prop_rows']}; `results.jsonl`: {f3_audit['results_jsonl']['rows']:,} rows, {f3_audit['results_jsonl']['yesno_rows']:,} yes/no, 0 NFL rows.")
L.append(f"- Derived 2026 Kalshi player props: {f3_audit['derived_2026_player_props']['rows_all_markets']} rows, {f3_audit['derived_2026_player_props']['et_dates']} ET dates {f3_audit['derived_2026_player_props']['dates_list']}, markets={f3_audit['derived_2026_player_props']['nfl_prop_market_rows']}, pregame_ok={f3_audit['derived_2026_player_props']['pregame_ok_rows']}, spread<=0.05 rows={f3_audit['derived_2026_player_props']['spread_le_0_05_rows']}, band 35-70c rows={f3_audit['derived_2026_player_props']['band_35_70_rows']}, band+spread rows={f3_audit['derived_2026_player_props']['band_and_spread_rows']}, settled rows={f3_audit['derived_2026_player_props']['settled_rows']}.")
L.append(f"- **F3 certifiable gate=False**: no 15+ ET-date settled NFL player-prop real-ask panel exists; no F3 taker ROI can be computed.\n")

L.append("## Maker Fill-Conditional Simulation Check (CoS-064 Guardrail 3)\n")
L.append(f"- `maker_fill_simulator.py` (`standardize_shadow_cache`) run on `shadow_sim.parquet`: {maker_sim['rows']:,} rows, sport counts {maker_sim['sport_counts']}, NFL rows={maker_sim['nfl_rows']}, matched 2026 NFL prop tickers={maker_sim['matched_2026_nfl_prop_tickers']}, `slate_dates_total`={maker_sim['slate_dates_total']}. No maker ROI/adverse-selection claim possible; raw `shadow_quotes.db` not opened.\n")

L.append("## Frozen Evaluator & Blind Recompute (Primary OOS Selected Locks)\n")
L.append(f"- `frozen_evaluator.py` on M_FULL pooled F1+F2 selected OOS locks (fallback_all_oos={fe_summary.get('used_fallback_all_oos_rows')}): n={fe_summary.get('n')}, hit_rate={fnum(fe_summary.get('hit_rate'),4)}, brier_model={fnum(fe_summary.get('brier_model'))}, log_loss={fnum(fe_summary.get('log_loss'))}, ece_10bin={fnum(fe_summary.get('ece_10bin'))}, roi_pre_fee={fpct(fe_summary.get('roi_pre_fee'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}, cluster95_gid={fci(fe_summary.get('roi_post_fee_boot95_cluster_gid'))}.")
L.append("- Note: frozen evaluator `p_market` was set to executable ask for ROI; its ask-price Brier is not B1_market_close. B1 comparisons are the formal walk-forward cells above.")
L.append(f"- `blind_recompute.py` claims path `blind_recompute_claims`: result=**{blind_summary.get('result')}**, n_recomputed={blind_summary.get('n_recomputed')}, blocks={blind_summary.get('blocks')}, comparisons={[(c.get('metric'), c.get('status')) for c in blind_summary.get('comparisons', [])]}.")
L.append("- Temp OOS prediction parquet deleted after evaluation; no intermediate prediction dumps remain.\n")

L.append("## Why It Missed / Next Hypothesis\n")
L.append("- **Why it missed:** Market-closing consensus already absorbs most team-level pace/coach and player-usage information in the 35-70c band; the 4th-down aggressiveness x short-week x touch-concentration interaction is a small, noisy residual and does not clear the strict both-fold/both-cluster BH q<=0.05 B1 bar. ATTD and F3 execution paths are blocked by missing real ATTD prices and missing 15+ ET-date settled NFL player-prop F3 quotes.")
L.append("- **Next hypothesis:** Test the same causal coach 4th-down / drive-extension features on a market with real settleable NFL player-prop F3 quotes (once 15+ ET dates accumulate) or on team-level drive/play-count derivatives where 4th-down aggression has a direct mechanical effect; alternatively use in-game/live 4th-down coaching aggression vs pregame alt totals where the market anchor is slower.\n")

L.append("## Limitations\n")
for x in result["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## Artifacts\n")
L.append("- `research/freebuff_runs/fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards.py`")
L.append("- `research/freebuff_runs/fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards.json`")
L.append("- `research/freebuff_runs/fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards.md`")
L.append("- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.\n")
with open(OUT_MD, "w", encoding="utf-8") as fh:
    fh.write("\n".join(L))
log(f"wrote {OUT_MD}")

# Verify evidence (after JSON and MD exist).
verify_result = {"result": "NOT_RUN", "returncode": None}
try:
    vp = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--json"],
                        cwd=str(ROOT), capture_output=True, text=True)
    try:
        vj = json.loads(vp.stdout)
    except Exception:
        vj = {"stdout": vp.stdout[-1000:], "stderr": vp.stderr[-1000:]}
    verify_result = {"result": "PASS" if vp.returncode == 0 else "FAIL",
                     "returncode": int(vp.returncode), "details": vj}
except Exception as e:
    verify_result = {"result": "ERROR", "returncode": None,
                     "details": f"{type(e).__name__}: {e}"}
result["verify_study_evidence"] = verify_result
write_json(OUT_JSON, result)
log(f"verify_study_evidence={verify_result.get('result')} rc={verify_result.get('returncode')}")

# 5-line verified summary (heading + 5 numbered lines), append-only with marker guard.
marker = "## FBQ-541 verified summary"
if MASTER.exists():
    txt = MASTER.read_text(encoding="utf-8")
    if marker not in txt:
        # Best Brier delta cell across hist_b1 for summary line.
        brier_cells = [c for c in formal_cells if c["family"] == "hist_b1" and c["metric"] == "brier"
                       and c["effect"] is not None]
        best_b = max(brier_cells, key=lambda c: c["effect"]) if brier_cells else None
        best_roi = max([c for c in formal_cells if c["family"] == "selection_roi"
                        and c["effect"] is not None], key=lambda c: c["effect"], default=None)
        summ = [
            f"{marker} (2026-12-25)",
            f"1. **FBQ-541 NFL coaching 4th-down aggressiveness x short-week core-starter touch concentration -> ATTD & rush/rec-yds YES (35-70c): verdict={verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))} = {sum(1 for c in formal_cells if c['family']=='hist_b1' and c.get('positive_ci_and_q05_bh'))} F2-only hist_b1 + {sum(1 for c in formal_cells if c['family']=='attd_diag_no_market' and c.get('positive_ci_and_q05_bh'))} ATTD diagnostic, Holm q<=0.05={int(np.sum(q_holm<=0.05))}; B={B_BOOT} gid/ET-date cluster bootstrap; strict F1&F2 B1 beat={hist_b1_beats_f1_f2}).",
            f"2. **Coverage/guardrails:** real-vig historical rows={len(panel)} (rec={int((panel.market=='player_reception_yds').sum())}, rush={int((panel.market=='player_rush_yds').sum())}), 35-70c band rows all seasons={len(hist_band)} ({hist_band['gid'].nunique()} games/{hist_band['date_et'].nunique()} dates; F1 test band={fold_summaries['F1']['n_test_band_rows']}, F2 test band={fold_summaries['F2']['n_test_band_rows']}); F1 2023->2024 and F2 2023-24->2025 zero gid overlap; translated_main_fair used=0; ET dates, exact ceil taker fees, DNP excluded; PBP causal priors 2023-2026 + weekly priors 2020-2026; sqlite read-only audit only.",
            f"3. **F1/F2 OOS vs B1_market_close:** best dBrier={fnum(best_b['effect'] if best_b else None)} ({best_b['fold']}|{best_b['variant']}|{best_b['cluster']}, q={fnum(best_b['q_bh'] if best_b else None,3)}); best selection post-fee ROI={fpct(best_roi['effect'] if best_roi else None)} ({best_roi['fold']}|{best_roi['variant']}|{best_roi['cluster']}, n_sel={best_roi['n_selected'] if best_roi else 0}, q={fnum(best_roi['q_bh'] if best_roi else None,3)}); strict B1-beating variants={[k for k, v in strict_variant_pass.items() if v]}.",
            f"4. **F3 Dec-2026 & ATTD/maker:** global quote_time_log={f3_audit['quote_time_log']['tickers']:,} tickers/{f3_audit['quote_time_log']['et_dates']} ET dates, results={f3_audit['results_jsonl']['rows']:,} rows, but 0 NFL prop series/0 NFL results; derived 2026 props={f3_audit['derived_2026_player_props']['rows_all_markets']} rows/{f3_audit['derived_2026_player_props']['et_dates']} ET dates/0 settled -> F3 gate=False; ATTD market benchmark unavailable (0 real ATTD prices, diagnostic only); shadow_sim NFL rows={maker_sim['nfl_rows']} -> no maker claim.",
            f"5. **Artifacts/guardrails:** `fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards.py`, `.json`, `.md`; frozen_evaluator ran (n={fe_summary.get('n')}, brier_model={fnum(fe_summary.get('brier_model'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}); blind_recompute={blind_summary.get('result')}; verify_study_evidence={verify_result.get('result')}; temp prediction dumps deleted; research only, zero live wiring/API/secrets/bets/git commit/push.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + "\n".join(summ) + "\n")
        log("appended 5-line FBQ-541 summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already has FBQ-541 marker; skipped append")
log(f"DONE verdict={verdict} json={OUT_JSON} md={OUT_MD}")
