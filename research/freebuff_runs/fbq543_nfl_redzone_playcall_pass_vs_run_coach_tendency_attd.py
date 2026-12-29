#!/usr/bin/env python3
"""FBQ-543: NFL Coaching Red-Zone Pass-vs-Run Ratio Over Expected (RZ-PROE) x
Opponent RZ-Def EPA Funnel -> WR/TE vs RB ATTD Mispricing (35-70c).

Research only. Zero live wiring, zero bets/orders/API calls, no credential reads.
Read-only derived parquet/csv only; read-only SQLite URI (?mode=ro) audit only.
All new files stay inside research/freebuff_runs/. Intermediate prediction dumps
are deleted after frozen_evaluator.py runs.

Design
------
Target: ATTD (RB vs WR/TE YES/NO) is the hypothesis target, but NO real ATTD
market prices exist in allowed inputs (odds_hist NFL props = reception_yds,
receptions, rush_yds; clean parquet no ATTD; quote_time_log NFL series =
KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME only; results.jsonl 0 NFL rows). So:
  * Real-ask historical panel (book_2023_2025 real-vig consensus_main):
    player_reception_yds + player_receptions + player_rush_yds YES, 35-70c
    ask band on test, vig<=0.05; ask = 1/over_decimal; B1_market_close =
    real-vig market_p. Zero translated_main_fair rows. F1 2023->2024,
    F2 2023-24->2025, zero gid overlap.
  * ATTD causal diagnostic (2023-2025 weekly player TDs, RB vs WR/TE) vs
    position train base rate only; never a B1_market_close/real-ask claim.
  * F3 Dec-2026 real-quote coverage audit (quote_time_log + results.jsonl, ET
    slate_date, Nov 28-29 excluded); F3 gate cannot certify for NFL ATTD.
  * Maker fill-conditional sim via maker_fill_simulator.py on
    fbq404_work/shadow_sim.parquet (0 NFL rows -> no maker claim).

Strictly-causal PBP features (2023-2026 local nflverse PBP, prior-date only):
  coach RZ-PROE inside-10 / inside-5 / inside-20 (empirical-Bayes shrunk over
  strictly prior dates, heavy and light shrinkage), team RZ-PROE, opponent
  RZ-Def EPA per play / pass EPA / rush EPA / pass-funnel (pass-rush EPA) /
  RZ TD rates allowed / pass TD rate allowed / rush TD rate allowed /
  pass rate faced, player RZ10 touch share and target/rush splits prior-5 EWM.
Interactions (t2735u): coach RZ-PROE x opp funnel, x role (RB / WR-TE),
x player RZ share, x implied total, triple interactions, opp pass-TD x
pass-catchers, opp rush-TD x RB, light-shrink PROE x funnel, etc. Plus
per-feature univariate anchored creative WF cells (family creative_t2735u).
"""
from __future__ import annotations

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
STEM = "fbq543_nfl_redzone_playcall_pass_vs_run_coach_tendency_attd"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq543_tmp_oos_preds.parquet"

RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
ODDS_DB = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5432026
B_BOOT = 2000
SPREAD_MAX = 0.05
BAND_LO, BAND_HI = 0.35, 0.70
MIN_CELL_N = 10
NOV_EXCL = {"2026-11-28", "2026-11-29"}
T0 = time.time()
LOG = []

ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
SKILL_POS = {"RB", "WR", "TE", "FB"}
MARKETS = ["player_reception_yds", "player_receptions", "player_rush_yds"]


def tns(s):
    return s.replace(ALIAS)


def log(msg):
    m = f"[FBQ-543 {time.time()-T0:7.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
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
        json.dump(sanitize(obj), fh, indent=1)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def ceil_fee_1c(p, rate=0.07):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * len(pv) / np.arange(1, len(pv) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[ok] = np.minimum(q, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * (len(pv) - np.arange(len(pv)))
    q = np.maximum.accumulate(q)
    out[ok] = np.minimum(q, 1.0)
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
    draws = csum[idx].sum(axis=1) / np.where(ccnt[idx].sum(axis=1) > 0,
                                             ccnt[idx].sum(axis=1), np.nan)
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
# 1. Load games / weekly stats / PBP and build strictly-causal RZ-PROE features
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
for c in ["spread_line", "total_line", "home_rest", "away_rest"]:
    gm_all[c] = pd.to_numeric(gm_all[c], errors="coerce")
gm_all = gm_all.dropna(subset=["gameday"])
gm = gm_all[gm_all["season"].between(2023, 2026)].copy()
log(f"games REG 2020-2026={len(gm_all)}, 2023-2026={len(gm)}")

game_day = gm_all[["game_id", "gameday"]].drop_duplicates("game_id")

# Schedule team-game table.
home = gm.assign(team=gm["home_team"], opponent=gm["away_team"], rest=gm["home_rest"],
                 coach=gm["home_coach"], home_flag=1.0)
away = gm.assign(team=gm["away_team"], opponent=gm["home_team"], rest=gm["away_rest"],
                 coach=gm["away_coach"], home_flag=0.0)
tf = pd.concat([home, away], ignore_index=True)
tf = tf[["game_id", "season", "week", "gameday", "team", "opponent", "rest",
         "coach", "home_flag", "spread_line", "total_line", "roof", "surface",
         "temp", "wind", "div_game", "weekday"]].copy()
tf["team_spread"] = np.where(tf["home_flag"] == 1.0, tf["spread_line"], -tf["spread_line"])
tf["team_implied_total"] = tf["total_line"] / 2.0 - tf["team_spread"] / 2.0
tf["abs_spread"] = tf["spread_line"].abs()
log(f"schedule team-games={len(tf)}")

# Weekly player stats 2020-2026.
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
w = w.merge(game_day, on="game_id", how="left")
w = w[w["gameday"].notna()].copy()
tt = w.groupby(["game_id", "team"], as_index=False)["touches"].sum().rename(
    columns={"touches": "team_touches_game"})
w = w.merge(tt, on=["game_id", "team"], how="left")
w["touch_share_game"] = w["touches"] / w["team_touches_game"].replace(0, np.nan)
skill = w[w["pos"].isin(SKILL_POS)].copy()
skill = skill.drop_duplicates(["game_id", "player_id"]).reset_index(drop=True)
log(f"weekly rows={len(w)} skill rows={len(skill)}")

# PBP 2023-2026 (local nflverse).
PCOLS = ["season", "season_type", "week", "game_id", "posteam", "defteam",
         "down", "ydstogo", "yardline_100", "play_type", "home_team", "away_team",
         "rush_attempt", "pass_attempt", "qb_dropback", "epa", "touchdown",
         "pass_touchdown", "rush_touchdown", "receiver_player_id",
         "rusher_player_id", "score_differential"]
ps = []
for y in range(2023, 2027):
    p = RAW / f"play_by_play_{y}.csv.gz"
    if p.exists():
        d = pd.read_csv(p, low_memory=False, usecols=PCOLS)
        ps.append(d[d["season_type"] == "REG"])
pbp = pd.concat(ps, ignore_index=True)
for c in ["posteam", "defteam", "home_team", "away_team"]:
    pbp[c] = tns(pbp[c].astype(str))
for c in ["down", "ydstogo", "yardline_100", "rush_attempt", "pass_attempt",
          "qb_dropback", "epa", "touchdown", "pass_touchdown", "rush_touchdown",
          "score_differential"]:
    pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
pbp = pbp.merge(game_day, on="game_id", how="left")
pbp = pbp[pbp["gameday"].notna()].copy()


def prior_rate_by_date(df, key_cols, num_col, den_col, weight, out_col, fallback):
    """Empirical-Bayes rate using strictly earlier dates only (key and league)."""
    kd = df.groupby(key_cols + ["gameday"], as_index=False).agg(
        num=(num_col, "sum"), den=(den_col, "sum"))
    kd = kd.sort_values(key_cols + ["gameday"])
    g = kd.groupby(key_cols, sort=False)
    kd["pn"] = g["num"].cumsum() - kd["num"]
    kd["pd"] = g["den"].cumsum() - kd["den"]
    dd = df.groupby("gameday", as_index=False).agg(
        num=(num_col, "sum"), den=(den_col, "sum")).sort_values("gameday")
    dd["cum_n"] = dd["num"].cumsum().shift(1).fillna(0.0)
    dd["cum_d"] = dd["den"].cumsum().shift(1).fillna(0.0)
    dd["lg"] = (dd["cum_n"] + fallback * weight) / (dd["cum_d"] + weight)
    kd = kd.merge(dd[["gameday", "lg"]], on="gameday", how="left")
    kd["lg"] = kd["lg"].fillna(fallback)
    kd[out_col] = (kd["pn"] + weight * kd["lg"]) / (kd["pd"] + weight)
    kd[out_col + "_league_prior"] = kd["lg"]
    out = df.merge(kd[key_cols + ["gameday", out_col, out_col + "_league_prior"]],
                   on=key_cols + ["gameday"], how="left")
    return out


def prep_rz(df, yd_lo, yd_hi):
    d = df[(df["yardline_100"] <= yd_hi) & (df["yardline_100"] >= yd_lo) &
           (df["play_type"].isin(["pass", "run"]))].copy()
    d["is_pass"] = (d["play_type"] == "pass").astype(float)
    d["is_rush"] = (d["play_type"] == "run").astype(float)
    d["play"] = 1.0
    d["epa"] = d["epa"].fillna(0.0)
    d["is_td"] = (d["touchdown"].fillna(0) > 0).astype(float)
    d["is_pass_td"] = (d["pass_touchdown"].fillna(0) > 0).astype(float)
    d["is_rush_td"] = (d["rush_touchdown"].fillna(0) > 0).astype(float)
    d["down_b"] = d["down"].fillna(0).astype(int).clip(1, 4)
    d["dist_b"] = pd.cut(d["ydstogo"].fillna(10), [-1, 2, 6, 10, 100], labels=False)
    d["score_b"] = pd.cut(d["score_differential"].fillna(0.0),
                          [-100, -7.5, -0.5, 0.5, 7.5, 100], labels=False)
    if yd_hi <= 5:
        d["yd_b"] = pd.cut(d["yardline_100"], [0, 2.5, 5.0], labels=False)
    elif yd_hi <= 10:
        d["yd_b"] = pd.cut(d["yardline_100"], [0, 5.0, 10.0], labels=False)
    else:
        d["yd_b"] = pd.cut(d["yardline_100"], [0, 10.0, 20.0], labels=False)
    d["yd_b"] = d["yd_b"].fillna(d["yd_b"].median())
    d = prior_rate_by_date(d, ["down_b", "dist_b", "yd_b", "score_b"],
                           "is_pass", "play", 20, "exp_pass_prior", 0.48)
    d["exp_pass_prior"] = d["exp_pass_prior"].fillna(0.48)
    d["rpoe_play"] = d["is_pass"] - d["exp_pass_prior"]
    d["pass_epa_play"] = d["epa"] * d["is_pass"]
    d["rush_epa_play"] = d["epa"] * d["is_rush"]
    return d


rz10 = prep_rz(pbp, 1, 10)
rz5 = prep_rz(pbp, 1, 5)
rz20 = prep_rz(pbp, 1, 20)
log(f"RZ plays: rz10={len(rz10)} (pass={rz10['is_pass'].mean():.3f}) "
    f"rz5={len(rz5)} rz20={len(rz20)}")

# Offense game aggregates.
off_game = rz10.groupby(["game_id", "posteam"], as_index=False).agg(
    n_rz10=("play", "sum"), rz10_pass=("is_pass", "sum"),
    rz10_rpoe_sum=("rpoe_play", "sum"), rz10_epa_sum=("epa", "sum"),
    rz10_pass_epa_sum=("pass_epa_play", "sum"), rz10_rush_epa_sum=("rush_epa_play", "sum"),
    rz10_td=("is_td", "sum"), rz10_pass_td=("is_pass_td", "sum"),
    rz10_rush_td=("is_rush_td", "sum"), n_rz10_rush=("is_rush", "sum"))
o5 = rz5.groupby(["game_id", "posteam"], as_index=False).agg(
    n_rz5=("play", "sum"), rz5_pass=("is_pass", "sum"), rz5_rpoe_sum=("rpoe_play", "sum"))
o20 = rz20.groupby(["game_id", "posteam"], as_index=False).agg(
    n_rz20=("play", "sum"), rz20_pass=("is_pass", "sum"), rz20_rpoe_sum=("rpoe_play", "sum"))
off_game = off_game.merge(o5, on=["game_id", "posteam"], how="left").merge(
    o20, on=["game_id", "posteam"], how="left")
off_game = off_game.merge(
    gm[["game_id", "gameday", "home_team", "away_team", "home_coach", "away_coach"]].drop_duplicates("game_id"),
    on="game_id", how="left")
off_game["coach"] = np.where(off_game["posteam"] == off_game["home_team"],
                             off_game["home_coach"], off_game["away_coach"])
off_game["team"] = off_game["posteam"]
off_game["rz10_proe_game"] = off_game["rz10_rpoe_sum"] / off_game["n_rz10"].replace(0, np.nan)
off_game["rz5_proe_game"] = off_game["rz5_rpoe_sum"] / off_game["n_rz5"].replace(0, np.nan)
off_game["rz20_proe_game"] = off_game["rz20_rpoe_sum"] / off_game["n_rz20"].replace(0, np.nan)
off_game["rz10_pass_rate_game"] = off_game["rz10_pass"] / off_game["n_rz10"].replace(0, np.nan)

# Defense game aggregates.
def_game = rz10.groupby(["game_id", "defteam"], as_index=False).agg(
    n_rz10_def=("play", "sum"), n_rz10_pass_def=("is_pass", "sum"),
    n_rz10_rush_def=("is_rush", "sum"), rz10_epa_def_sum=("epa", "sum"),
    rz10_pass_epa_def_sum=("pass_epa_play", "sum"), rz10_rush_epa_def_sum=("rush_epa_play", "sum"),
    rz10_td_def=("is_td", "sum"), rz10_pass_td_def=("is_pass_td", "sum"),
    rz10_rush_td_def=("is_rush_td", "sum"))
def_game = def_game.merge(gm[["game_id", "gameday"]].drop_duplicates("game_id"),
                          on="game_id", how="left")

# Strictly-prior shrunk coach/team/defense priors.
off_game = prior_rate_by_date(off_game, ["coach"], "rz10_rpoe_sum", "n_rz10", 120,
                              "coach_rz10_proe_prior", 0.0)
off_game = prior_rate_by_date(off_game, ["coach"], "rz10_rpoe_sum", "n_rz10", 40,
                              "coach_rz10_proe_hi_prior", 0.0)
off_game = prior_rate_by_date(off_game, ["coach"], "rz5_rpoe_sum", "n_rz5", 80,
                              "coach_rz5_proe_prior", 0.0)
off_game = prior_rate_by_date(off_game, ["coach"], "rz20_rpoe_sum", "n_rz20", 160,
                              "coach_rz20_proe_prior", 0.0)
off_game = prior_rate_by_date(off_game, ["coach"], "rz10_pass", "n_rz10", 120,
                              "coach_rz10_pass_rate_prior", 0.48)
off_game = prior_rate_by_date(off_game, ["coach"], "rz10_td", "n_rz10", 60,
                              "coach_rz10_td_rate_prior", 0.25)
off_game = prior_rate_by_date(off_game, ["team"], "rz10_rpoe_sum", "n_rz10", 120,
                              "team_rz10_proe_prior", 0.0)
off_game = prior_rate_by_date(off_game, ["team"], "rz10_pass", "n_rz10", 120,
                              "team_rz10_pass_rate_prior", 0.48)

def_game = prior_rate_by_date(def_game, ["defteam"], "rz10_epa_def_sum", "n_rz10_def", 40,
                              "opp_rz10_epa_prior", 0.0)
def_game = prior_rate_by_date(def_game, ["defteam"], "rz10_pass_epa_def_sum", "n_rz10_pass_def", 25,
                              "opp_rz10_pass_epa_prior", 0.0)
def_game = prior_rate_by_date(def_game, ["defteam"], "rz10_rush_epa_def_sum", "n_rz10_rush_def", 25,
                              "opp_rz10_rush_epa_prior", 0.0)
def_game = prior_rate_by_date(def_game, ["defteam"], "rz10_td_def", "n_rz10_def", 40,
                              "opp_rz10_td_rate_prior", 0.25)
def_game = prior_rate_by_date(def_game, ["defteam"], "rz10_pass_td_def", "n_rz10_pass_def", 25,
                              "opp_rz10_pass_td_prior", 0.22)
def_game = prior_rate_by_date(def_game, ["defteam"], "rz10_rush_td_def", "n_rz10_rush_def", 25,
                              "opp_rz10_rush_td_prior", 0.28)
def_game = prior_rate_by_date(def_game, ["defteam"], "n_rz10_pass_def", "n_rz10_def", 40,
                              "opp_rz10_pass_rate_prior", 0.48)
def_game["opp_rz10_pass_funnel_prior"] = (def_game["opp_rz10_pass_epa_prior"]
                                          - def_game["opp_rz10_rush_epa_prior"])
def_game["opp_rz10_funnel_td_prior"] = (def_game["opp_rz10_pass_td_prior"]
                                         - def_game["opp_rz10_rush_td_prior"])

off_feats = ["coach_rz10_proe_prior", "coach_rz10_proe_hi_prior", "coach_rz5_proe_prior",
             "coach_rz20_proe_prior", "coach_rz10_pass_rate_prior", "coach_rz10_td_rate_prior",
             "coach_rz10_proe_prior_league_prior", "team_rz10_proe_prior",
             "team_rz10_pass_rate_prior"]
# avoid duplicated schedule columns from off_game merge
off_sel = off_game[["game_id", "posteam"] + off_feats].copy()
tf = tf.merge(off_sel, left_on=["game_id", "team"], right_on=["game_id", "posteam"], how="left")
tf = tf.drop(columns=["posteam"])
def_feats = ["opp_rz10_epa_prior", "opp_rz10_pass_epa_prior", "opp_rz10_rush_epa_prior",
             "opp_rz10_pass_funnel_prior", "opp_rz10_td_rate_prior", "opp_rz10_pass_td_prior",
             "opp_rz10_rush_td_prior", "opp_rz10_pass_rate_prior", "opp_rz10_funnel_td_prior"]
def_sel = def_game[["game_id", "defteam"] + def_feats].copy()
tf = tf.merge(def_sel, left_on=["game_id", "opponent"], right_on=["game_id", "defteam"], how="left")
tf = tf.drop(columns=["defteam"])
tf["coach_rz10_proe_excess"] = (tf["coach_rz10_proe_prior"]
                               - tf["coach_rz10_proe_prior_league_prior"])
log(f"tf merged: coach_rz10_proe nonnull={tf['coach_rz10_proe_prior'].notna().mean():.3f} "
    f"opp_funnel nonnull={tf['opp_rz10_pass_funnel_prior'].notna().mean():.3f}")

# Weekly player causal features + PBP RZ player touches.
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
skill["player_core_surge_prior"] = (skill["player_touch_share_prior5"]
                                   - skill["player_touch_share_prior10"])

# PBP player RZ touches per game.
rz10_p = rz10.copy()
rz10_p["receiver_player_id"] = rz10_p["receiver_player_id"].astype(str)
rz10_p["rusher_player_id"] = rz10_p["rusher_player_id"].astype(str)
r10 = rz10_p[rz10_p["is_rush"] > 0].groupby(["game_id", "rusher_player_id"]).size().reset_index(
    name="pbp_rz10_rush").rename(columns={"rusher_player_id": "player_id"})
t10 = rz10_p[rz10_p["is_pass"] > 0].groupby(["game_id", "receiver_player_id"]).size().reset_index(
    name="pbp_rz10_tgt").rename(columns={"receiver_player_id": "player_id"})
rz20_p = rz20.copy()
rz20_p["receiver_player_id"] = rz20_p["receiver_player_id"].astype(str)
rz20_p["rusher_player_id"] = rz20_p["rusher_player_id"].astype(str)
r20 = rz20_p[rz20_p["is_rush"] > 0].groupby(["game_id", "rusher_player_id"]).size().reset_index(
    name="pbp_rz_rush").rename(columns={"rusher_player_id": "player_id"})
t20 = rz20_p[rz20_p["is_pass"] > 0].groupby(["game_id", "receiver_player_id"]).size().reset_index(
    name="pbp_rz_tgt").rename(columns={"receiver_player_id": "player_id"})
skill["player_id"] = skill["player_id"].astype(str)
for d in (r10, t10, r20, t20):
    d["player_id"] = d["player_id"].astype(str)
    skill = skill.merge(d, on=["game_id", "player_id"], how="left")
for c in ["pbp_rz10_rush", "pbp_rz10_tgt", "pbp_rz_rush", "pbp_rz_tgt"]:
    skill[c] = pd.to_numeric(skill[c], errors="coerce").fillna(0.0)
skill["pbp_rz10_touches"] = skill["pbp_rz10_rush"] + skill["pbp_rz10_tgt"]
skill["pbp_rz_touches"] = skill["pbp_rz_rush"] + skill["pbp_rz_tgt"]
# Team RZ10 touches per game for share denominator.
team_rz10 = rz10.groupby(["game_id", "posteam"], as_index=False).agg(
    team_rz10_plays=("play", "sum")).rename(columns={"posteam": "team"})
skill = skill.merge(team_rz10, on=["game_id", "team"], how="left")
skill["team_rz10_plays"] = pd.to_numeric(skill["team_rz10_plays"], errors="coerce")
skill["player_rz10_touch_share_game"] = (skill["pbp_rz10_touches"]
                                          / skill["team_rz10_plays"].replace(0, np.nan))
skill = skill.sort_values(["player_id", "gameday", "game_id"]).reset_index(drop=True)
sk23 = skill[skill["season"] >= 2023].copy()
g23 = sk23.groupby("player_id", sort=False)
for c, out, span in [("pbp_rz_touches", "player_pbp_rz_touch_ewm5", 5),
                     ("pbp_rz10_touches", "player_pbp_rz10_touch_ewm5", 5),
                     ("pbp_rz10_tgt", "player_pbp_rz10_tgt_ewm5", 5),
                     ("pbp_rz10_rush", "player_pbp_rz10_rush_ewm5", 5),
                     ("player_rz10_touch_share_game", "player_rz10_touch_share_prior5", 5)]:
    sk23[out] = g23[c].transform(lambda s: s.shift(1).ewm(span=span, min_periods=1, adjust=False).mean())
skill = skill.drop(columns=["player_pbp_rz_touch_ewm5", "player_pbp_rz10_touch_ewm5",
                            "player_pbp_rz10_tgt_ewm5", "player_pbp_rz10_rush_ewm5",
                            "player_rz10_touch_share_prior5"], errors="ignore")
skill = skill.merge(sk23[["game_id", "player_id", "player_pbp_rz_touch_ewm5",
                          "player_pbp_rz10_touch_ewm5", "player_pbp_rz10_tgt_ewm5",
                          "player_pbp_rz10_rush_ewm5", "player_rz10_touch_share_prior5"]],
                    on=["game_id", "player_id"], how="left")
skill["core_rank_prior"] = skill.groupby(["game_id", "team"])["player_touch_share_prior5"].rank(
    method="first", ascending=False)
skill["player_core_top2_prior"] = (
    (skill["core_rank_prior"] <= 2) & (skill["player_touch_share_prior5"].fillna(0.0) >= 0.10)).astype(float)
log(f"skill causal: share5 nonnull={skill['player_touch_share_prior5'].notna().mean():.3f} "
    f"rz10_share nonnull={skill[skill.season>=2023]['player_rz10_touch_share_prior5'].notna().mean():.3f}")

WK_KEEP = ["game_id", "player_id", "player_touch_share_prior5", "player_touch_share_prior10",
           "player_core_surge_prior", "player_core_top2_prior", "wk_touches_prior5",
           "wk_touches_prior10", "wk_carries_prior5", "wk_targets_prior5",
           "wk_receptions_prior5", "wk_receiving_yards_prior5", "wk_rushing_yards_prior5",
           "wk_td_yes_prior10", "player_pbp_rz_touch_ewm5", "player_pbp_rz10_touch_ewm5",
           "player_pbp_rz10_tgt_ewm5", "player_pbp_rz10_rush_ewm5",
           "player_rz10_touch_share_prior5"]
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
              panel["vig"].le(SPREAD_MAX) & panel["line"].notna()].copy()
log(f"market panel: raw={n_raw} real-vig y-valid={len(panel)} "
    f"markets={panel['market'].value_counts().to_dict()}")

panel["team"] = tns(panel["team"].astype(str))
panel["opponent"] = tns(panel["opponent"].astype(str))
panel["game_id"] = panel["game_id"].astype(str)
panel["pid"] = panel["pid"].astype(str)
panel["date_et"] = pd.to_datetime(panel["date"]).dt.strftime("%Y-%m-%d")
panel["gid"] = panel["gid"].astype(str)

tf_m = tf.rename(columns={c: "tf_" + c for c in tf.columns if c not in ("game_id", "team", "opponent")})
panel = panel.merge(tf_m, on=["game_id", "team"], how="left")
panel = panel.merge(wk_feat, left_on=["game_id", "pid"], right_on=["game_id", "player_id"], how="left")

panel["market_rush"] = (panel["market"] == "player_rush_yds").astype(float)
panel["log_line"] = np.log(np.clip(panel["line"], 1.0, 300.0))
panel["line_rel_stat"] = np.where(
    panel["market"] == "player_reception_yds",
    panel["line"] - pd.to_numeric(panel["receiving_yards_ewm5"], errors="coerce"),
    np.where(panel["market"] == "player_receptions",
             panel["line"] - pd.to_numeric(panel["receptions_ewm5"], errors="coerce"),
             panel["line"] - pd.to_numeric(panel["rushing_yards_ewm5"], errors="coerce")))
panel["logit_market"] = logit(panel["market_p"])
panel["player_rz_touch_share_prior"] = np.where(
    panel["market"] == "player_rush_yds",
    pd.to_numeric(panel["rz_carry_share_ewm5"], errors="coerce"),
    pd.to_numeric(panel["rz_target_share_ewm5"], errors="coerce"))

# Role flags and t2735u creative interactions (all strictly prior inputs).
for c in ["is_rb", "is_wr", "is_te"]:
    panel[c] = pd.to_numeric(panel[c], errors="coerce").fillna(0.0)
panel["is_passcatcher"] = np.maximum(panel["is_wr"], panel["is_te"])
panel["role_group"] = np.where(panel["is_rb"] >= 0.5, "RB",
                        np.where(panel["is_passcatcher"] >= 0.5, "WR_TE", "OTHER"))
P = "tf_coach_rz10_proe_prior"
PL = "tf_coach_rz10_proe_hi_prior"
FN = "tf_opp_rz10_pass_funnel_prior"
panel["coach_proe_x_opp_funnel"] = panel[P] * panel[FN]
panel["coach_proe_x_opp_pass_epa"] = panel[P] * panel["tf_opp_rz10_pass_epa_prior"]
panel["coach_proe_x_opp_rush_epa"] = panel[P] * panel["tf_opp_rz10_rush_epa_prior"]
panel["coach_proe_x_role_rb"] = panel[P] * panel["is_rb"]
panel["coach_proe_x_role_passcatcher"] = panel[P] * panel["is_passcatcher"]
panel["opp_funnel_x_role_rb"] = panel[FN] * panel["is_rb"]
panel["opp_funnel_x_role_passcatcher"] = panel[FN] * panel["is_passcatcher"]
panel["proe_x_player_rz10_share"] = panel[P] * panel["player_rz10_touch_share_prior5"]
panel["triple_proe_funnel_rzshare"] = panel[P] * panel[FN] * panel["player_rz10_touch_share_prior5"]
panel["triple_proe_funnel_role_rb"] = panel[P] * panel[FN] * panel["is_rb"]
panel["triple_proe_funnel_role_passcatcher"] = panel[P] * panel[FN] * panel["is_passcatcher"]
panel["coach_proe_x_implied_total"] = panel[P] * panel["tf_team_implied_total"]
panel["opp_pass_td_x_role_passcatcher"] = panel["tf_opp_rz10_pass_td_prior"] * panel["is_passcatcher"]
panel["opp_rush_td_x_role_rb"] = panel["tf_opp_rz10_rush_td_prior"] * panel["is_rb"]
panel["proe_light_x_funnel"] = panel[PL] * panel[FN]
panel["proe_delta_stable_recent"] = panel[P] - panel[PL]
panel["funnel_td_x_role_passcatcher"] = panel["tf_opp_rz10_funnel_td_prior"] * panel["is_passcatcher"]
panel["player_rz10_share_x_role_rb"] = panel["player_rz10_touch_share_prior5"] * panel["is_rb"]
panel["player_rz10_share_x_role_passcatcher"] = panel["player_rz10_touch_share_prior5"] * panel["is_passcatcher"]

BASE_FEATS = [
    "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10", "receptions_ewm5",
    "receiving_yards_ewm5", "receiving_yards_ewm10", "rushing_yards_ewm5", "rushing_yards_ewm10",
    "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
    "rz_carries_ewm5", "rz_targets_ewm5", "inside5_carries_ewm5", "inside5_targets_ewm5",
    "rz_carry_share_ewm5", "rz_target_share_ewm5", "games_played_prior",
    "team_pass_rate_ewm5", "team_implied_total", "abs_spread", "total_line", "home_flag",
    "dome", "wind_mph", "div_game", "line", "log_line", "line_rel_stat", "market_rush",
    "opp_def_pass_epa_per_play_ewm5", "is_rb", "is_wr", "is_te",
]
NEW_CORE = [
    "tf_coach_rz10_proe_prior", "tf_coach_rz10_proe_hi_prior", "tf_coach_rz5_proe_prior",
    "tf_coach_rz20_proe_prior", "tf_coach_rz10_pass_rate_prior", "tf_coach_rz10_proe_excess",
    "tf_team_rz10_proe_prior", "tf_team_rz10_pass_rate_prior",
    "tf_opp_rz10_epa_prior", "tf_opp_rz10_pass_epa_prior", "tf_opp_rz10_rush_epa_prior",
    "tf_opp_rz10_pass_funnel_prior", "tf_opp_rz10_td_rate_prior", "tf_opp_rz10_pass_td_prior",
    "tf_opp_rz10_rush_td_prior", "tf_opp_rz10_pass_rate_prior",
    "player_touch_share_prior5", "player_core_top2_prior", "player_core_surge_prior",
    "player_rz_touch_share_prior", "player_pbp_rz_touch_ewm5", "player_pbp_rz10_touch_ewm5",
    "player_pbp_rz10_tgt_ewm5", "player_pbp_rz10_rush_ewm5", "player_rz10_touch_share_prior5",
]
NEW_CREAT = [
    "coach_proe_x_opp_funnel", "coach_proe_x_opp_pass_epa", "coach_proe_x_opp_rush_epa",
    "coach_proe_x_role_rb", "coach_proe_x_role_passcatcher", "opp_funnel_x_role_rb",
    "opp_funnel_x_role_passcatcher", "proe_x_player_rz10_share", "triple_proe_funnel_rzshare",
    "triple_proe_funnel_role_rb", "triple_proe_funnel_role_passcatcher",
    "coach_proe_x_implied_total", "opp_pass_td_x_role_passcatcher", "opp_rush_td_x_role_rb",
    "proe_light_x_funnel", "proe_delta_stable_recent", "funnel_td_x_role_passcatcher",
    "player_rz10_share_x_role_rb", "player_rz10_share_x_role_passcatcher",
]
ALL_FEATS = BASE_FEATS + NEW_CORE + NEW_CREAT
for c in ALL_FEATS:
    if c not in panel.columns:
        raise SystemExit(f"missing feature column: {c}")
    panel[c] = pd.to_numeric(panel[c], errors="coerce").replace([np.inf, -np.inf], np.nan)

feature_cov = {}
for season in (2023, 2024, 2025):
    sub = panel[panel["nfl_season"] == season]
    feature_cov[str(season)] = {c: float(sub[c].notna().mean()) for c in NEW_CORE + NEW_CREAT}
log(f"feature coverage computed; panel rows={len(panel)}")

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


FOLDS = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
LINEAR_VARIANTS = ["M_PLATT", "M_CLEAN", "M_PROE_CORE", "M_FULL"]
TREE_VARIANTS = ["M_LGBM", "M_CATBOOST"]
ALL_VARIANTS = LINEAR_VARIANTS + TREE_VARIANTS
PRIMARY_VARIANTS = ["M_FULL", "M_LGBM"]
FEAT_SETS = {
    "M_PLATT": ["logit_market"],
    "M_CLEAN": ["logit_market"] + BASE_FEATS,
    "M_PROE_CORE": ["logit_market"] + BASE_FEATS + NEW_CORE,
    "M_FULL": ["logit_market"] + BASE_FEATS + NEW_CORE + NEW_CREAT,
    "M_LGBM": ["logit_market"] + BASE_FEATS + NEW_CORE + NEW_CREAT,
    "M_CATBOOST": ["logit_market"] + BASE_FEATS + NEW_CORE + NEW_CREAT,
}
CREATIVE_CANDIDATES = [
    "coach_proe_x_opp_funnel", "opp_funnel_x_role_rb", "opp_funnel_x_role_passcatcher",
    "triple_proe_funnel_role_rb", "triple_proe_funnel_role_passcatcher",
    "proe_x_player_rz10_share", "coach_proe_x_implied_total", "opp_pass_td_x_role_passcatcher",
    "opp_rush_td_x_role_rb", "proe_delta_stable_recent", "player_rz10_touch_share_prior5",
    "tf_opp_rz10_pass_funnel_prior", "tf_coach_rz10_proe_prior", "funnel_td_x_role_passcatcher",
]

hist = panel[panel["nfl_season"].isin([2023, 2024, 2025])].copy()
formal_cells = []
fold_summaries = {}
oos_primary = []


def add_metric_cells(family, fold, variant, market, n, y, pm, p, gid_cl, date_cl, extra=None,
                     metrics=("brier", "logloss")):
    d_brier = (y - pm) ** 2 - (y - p) ** 2
    d_ll = (-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))) - \
           (-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))))
    for metric, d, base_m, mod_m in [("brier", d_brier, brier(pm, y), brier(p, y)),
                                     ("logloss", d_ll, logloss(pm, y), logloss(p, y))]:
        if metric not in metrics:
            continue
        for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
            eff, ci, ple0 = boot_mean_delta(d, clvals, B=B_BOOT, seed=SEED + 100 + len(formal_cells))
            cell = {"family": family, "fold": fold, "variant": variant, "market": market,
                    "metric": metric, "cluster": clname, "n": int(n),
                    "market_metric": float(base_m), "model_metric": float(mod_m),
                    "effect": eff, "ci95": ci, "p_one_sided": float(ple0)}
            if extra:
                cell.update(extra)
            formal_cells.append(cell)


for fold, train_seasons, test_season in FOLDS:
    tr = hist[hist["nfl_season"].isin(train_seasons)].copy()
    te_ = hist[(hist["nfl_season"] == test_season) &
               (hist["ask"] >= BAND_LO) & (hist["ask"] <= BAND_HI)].copy()
    gid_overlap = len(set(tr["gid"].astype(str)) & set(te_["gid"].astype(str)))
    assert gid_overlap == 0, f"gid overlap {fold}"
    log(f"{fold}: train_rows={len(tr)} test_band={len(te_)} hit={te_['y'].mean():.4f} gid_overlap={gid_overlap}")
    y = te_["y"].to_numpy(float)
    pm = te_["market_p"].to_numpy(float)
    ask = te_["ask"].to_numpy(float)
    fee = ceil_fee_1c(ask)
    gid_cl = te_["gid"].astype(str).to_numpy()
    date_cl = te_["date_et"].astype(str).to_numpy()
    mk_cl = te_["market"].astype(str).to_numpy()
    role_cl = te_["role_group"].astype(str).to_numpy()
    fold_summaries[fold] = {
        "train_seasons": train_seasons, "test_season": test_season,
        "n_train_rows": int(len(tr)), "n_train_games": int(tr["gid"].nunique()),
        "n_test_band_rows": int(len(te_)), "n_test_games": int(te_["gid"].nunique()),
        "n_test_dates": int(te_["date_et"].nunique()), "gid_overlap": int(gid_overlap),
        "test_hit_rate": float(te_["y"].mean()), "variants": {},
        "creative_t2735u": {},
    }
    preds = {}
    for vname in LINEAR_VARIANTS:
        mdl = fit_logit(tr, FEAT_SETS[vname], C=0.1, equalize=True)
        preds[vname] = pred_logit(mdl, te_)
    try:
        ml = fit_lgbm(tr, FEAT_SETS["M_LGBM"], SEED + 17)
        preds["M_LGBM"] = pred_lgbm(ml, te_)
    except Exception as e:
        log(f"{fold} LightGBM failed ({type(e).__name__}: {e})")
    try:
        mc = fit_catboost(tr, FEAT_SETS["M_CATBOOST"], SEED + 29)
        preds["M_CATBOOST"] = pred_catboost(mc, te_)
    except Exception as e:
        log(f"{fold} CatBoost failed ({type(e).__name__}: {e})")

    for vname in ALL_VARIANTS:
        if vname not in preds:
            continue
        p = preds[vname]
        sel = p >= (ask + fee)
        fold_summaries[fold]["variants"][vname] = {
            "n_features": len(FEAT_SETS.get(vname, [])),
            "brier_market": brier(pm, y), "brier_model": brier(p, y),
            "delta_brier": brier(pm, y) - brier(p, y),
            "logloss_market": logloss(pm, y), "logloss_model": logloss(p, y),
            "delta_logloss": logloss(pm, y) - logloss(p, y),
            "n_selected": int(sel.sum()),
            "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
            "mean_p_model_minus_ask": float(np.mean(p - ask)),
        }
        # Family 1: overall vs B1_market_close.
        add_metric_cells("hist_b1", fold, vname, "pooled", len(y), y, pm, p, gid_cl, date_cl)
        # Family 2: selection ROI post-fee (hidden-lock).
        num_sel = y[sel] - ask[sel] - fee[sel]
        den_sel = ask[sel] + fee[sel]
        for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
            roi, ci, ple0 = boot_ratio(num_sel, den_sel, clvals[sel], B=B_BOOT,
                                       seed=SEED + 200 + len(formal_cells))
            formal_cells.append({
                "family": "selection_roi", "fold": fold, "variant": vname,
                "market": "selected", "metric": "roi_post_fee_1contract", "cluster": clname,
                "n": int(len(y)), "n_selected": int(sel.sum()),
                "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
                "effect": roi, "ci95": ci, "p_one_sided": float(ple0),
            })
        if vname in PRIMARY_VARIANTS:
            # Family 3: role subgroup (RB vs WR/TE) formal cells.
            for rg in ("RB", "WR_TE"):
                mm = role_cl == rg
                if mm.sum() < MIN_CELL_N:
                    continue
                add_metric_cells("role_b1", fold, vname, rg, int(mm.sum()), y[mm], pm[mm], p[mm],
                                 gid_cl[mm], date_cl[mm])
            # Family 4: market-specific formal cells.
            for market in MARKETS:
                mm = mk_cl == market
                if mm.sum() < MIN_CELL_N:
                    continue
                add_metric_cells("market_b1", fold, vname, market, int(mm.sum()), y[mm], pm[mm],
                                 p[mm], gid_cl[mm], date_cl[mm])
        if vname == "M_FULL":
            oos_primary.append(pd.DataFrame({
                "fold": fold, "gid": gid_cl, "pid": te_["pid"].astype(str).to_numpy(),
                "market": mk_cl, "date_et": date_cl, "y": y, "market_p": pm,
                "p_model": p, "ask": ask, "fee": fee, "selected": sel,
                "line": te_["line"].to_numpy(float), "role_group": role_cl,
            }))

    # Creative t2735u single-feature anchored WF cells (vs B1_market_close).
    for c in CREATIVE_CANDIDATES:
        if c not in tr.columns:
            continue
        try:
            mdl = fit_logit(tr, ["logit_market", c], C=0.1, equalize=True)
            p = pred_logit(mdl, te_)
            fold_summaries[fold]["creative_t2735u"][c] = {
                "n_features": 2, "brier_market": brier(pm, y), "brier_model": brier(p, y),
                "delta_brier": brier(pm, y) - brier(p, y),
                "logloss_market": logloss(pm, y), "logloss_model": logloss(p, y),
                "delta_logloss": logloss(pm, y) - logloss(p, y),
            }
            add_metric_cells("creative_t2735u", fold, c, "pooled", len(y), y, pm, p, gid_cl, date_cl)
        except Exception as e:
            log(f"creative {c} failed {fold} ({type(e).__name__}: {e})")
    log(f"{fold} done variants={list(preds.keys())}")

# ---------------------------------------------------------------------------
# 3. ATTD causal diagnostic panel (no real ATTD market prices exist)
# ---------------------------------------------------------------------------
attd_src = skill[(skill["season"].between(2023, 2025)) & skill["pos"].isin(["RB", "WR", "TE"])].copy()
attd_src = attd_src.merge(tf_m, on=["game_id", "team"], how="left")
attd_src["is_rb"] = (attd_src["pos"] == "RB").astype(float)
attd_src["is_wr"] = (attd_src["pos"] == "WR").astype(float)
attd_src["is_te"] = (attd_src["pos"] == "TE").astype(float)
attd_src["is_passcatcher"] = np.maximum(attd_src["is_wr"], attd_src["is_te"])
attd_src["role_group"] = np.where(attd_src["is_rb"] >= 0.5, "RB", "WR_TE")
attd_src["coach_proe_x_opp_funnel"] = attd_src[P] * attd_src[FN]
attd_src["coach_proe_x_role_rb"] = attd_src[P] * attd_src["is_rb"]
attd_src["coach_proe_x_role_passcatcher"] = attd_src[P] * attd_src["is_passcatcher"]
attd_src["opp_funnel_x_role_rb"] = attd_src[FN] * attd_src["is_rb"]
attd_src["opp_funnel_x_role_passcatcher"] = attd_src[FN] * attd_src["is_passcatcher"]
attd_src["triple_proe_funnel_role_rb"] = attd_src[P] * attd_src[FN] * attd_src["is_rb"]
attd_src["triple_proe_funnel_role_passcatcher"] = attd_src[P] * attd_src[FN] * attd_src["is_passcatcher"]
attd_src["proe_x_player_rz10_share"] = attd_src[P] * attd_src["player_rz10_touch_share_prior5"]
attd_src["opp_pass_td_x_role_passcatcher"] = attd_src["tf_opp_rz10_pass_td_prior"] * attd_src["is_passcatcher"]
attd_src["opp_rush_td_x_role_rb"] = attd_src["tf_opp_rz10_rush_td_prior"] * attd_src["is_rb"]
attd_src["proe_light_x_funnel"] = attd_src[PL] * attd_src[FN]
attd_src["funnel_td_x_role_passcatcher"] = attd_src["tf_opp_rz10_funnel_td_prior"] * attd_src["is_passcatcher"]
attd_src["player_rz10_share_x_role_rb"] = attd_src["player_rz10_touch_share_prior5"] * attd_src["is_rb"]
attd_src["player_rz10_share_x_role_passcatcher"] = attd_src["player_rz10_touch_share_prior5"] * attd_src["is_passcatcher"]
attd_src["y"] = attd_src["td_yes"].astype(float)
attd_src["gid"] = attd_src["game_id"].astype(str)
attd_src["date_et"] = pd.to_datetime(attd_src["gameday"]).dt.strftime("%Y-%m-%d")
attd_src = attd_src.rename(columns={"player_id": "pid"})
AT_BASE = ["team_implied_total", "abs_spread", "total_line", "home_flag",
           "is_rb", "is_wr", "is_te"]
AT_CORE = ["tf_coach_rz10_proe_prior", "tf_coach_rz10_proe_hi_prior", "tf_coach_rz5_proe_prior",
           "tf_coach_rz20_proe_prior", "tf_coach_rz10_pass_rate_prior",
           "tf_opp_rz10_pass_funnel_prior", "tf_opp_rz10_pass_epa_prior",
           "tf_opp_rz10_rush_epa_prior", "tf_opp_rz10_td_rate_prior", "tf_opp_rz10_pass_td_prior",
           "tf_opp_rz10_rush_td_prior", "player_touch_share_prior5",
           "player_pbp_rz10_touch_ewm5", "player_pbp_rz10_tgt_ewm5",
           "player_pbp_rz10_rush_ewm5", "player_rz10_touch_share_prior5"]
AT_CREAT = ["coach_proe_x_opp_funnel", "coach_proe_x_role_rb", "coach_proe_x_role_passcatcher",
            "opp_funnel_x_role_rb", "opp_funnel_x_role_passcatcher",
            "triple_proe_funnel_role_rb", "triple_proe_funnel_role_passcatcher",
            "proe_x_player_rz10_share", "opp_pass_td_x_role_passcatcher", "opp_rush_td_x_role_rb",
            "proe_light_x_funnel", "funnel_td_x_role_passcatcher"]
AT_FEAT_SETS = {"A_SCHED": AT_BASE, "A_CORE": AT_BASE + AT_CORE, "A_FULL": AT_BASE + AT_CORE + AT_CREAT}
for c in AT_BASE + AT_CORE + AT_CREAT:
    if c not in attd_src.columns:
        raise SystemExit(f"missing attd feature: {c}")
    attd_src[c] = pd.to_numeric(attd_src[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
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
        "pos_base_rates": {str(k): float(v) for k, v in pos_rate.items()}, "variants": {},
    }
    fold_preds = {}
    for vname, cols in AT_FEAT_SETS.items():
        mdl = fit_logit(tr, cols, C=0.1, equalize=False)
        p = pred_logit(mdl, te_)
        fold_preds[vname] = p
        bm, bmod = brier(base_p, y), brier(p, y)
        lm, lmod = logloss(base_p, y), logloss(p, y)
        attd_summary[fold]["variants"][vname] = {
            "n_features": len(cols), "brier_posbase": bm, "brier_model": bmod,
            "delta_brier": bm - bmod, "logloss_posbase": lm, "logloss_model": lmod,
            "delta_logloss": lm - lmod,
        }
        add_metric_cells("attd_diag_no_market", fold, vname, "attd", len(y), y, base_p, p,
                         gid_cl, date_cl)
    try:
        ml = fit_lgbm(tr, AT_BASE + AT_CORE + AT_CREAT, SEED + 61)
        p = pred_lgbm(ml, te_)
        fold_preds["A_LGBM"] = p
        bm, bmod = brier(base_p, y), brier(p, y)
        lm, lmod = logloss(base_p, y), logloss(p, y)
        attd_summary[fold]["variants"]["A_LGBM"] = {
            "n_features": len(AT_BASE + AT_CORE + AT_CREAT), "brier_posbase": bm,
            "brier_model": bmod, "delta_brier": bm - bmod, "logloss_posbase": lm,
            "logloss_model": lmod, "delta_logloss": lm - lmod,
        }
        add_metric_cells("attd_diag_no_market", fold, "A_LGBM", "attd", len(y), y, base_p, p,
                         gid_cl, date_cl)
    except Exception as e:
        log(f"ATTD LightGBM failed ({type(e).__name__}: {e})")
    # Role subgroup diagnostic cells for A_FULL (RB vs WR/TE).
    if "A_FULL" in fold_preds:
        p = fold_preds["A_FULL"]
        role_cl = te_["role_group"].astype(str).to_numpy()
        for rg in ("RB", "WR_TE"):
            mm = role_cl == rg
            if mm.sum() < MIN_CELL_N:
                continue
            add_metric_cells("attd_diag_no_market", fold, "A_FULL", "attd_" + rg,
                             int(mm.sum()), y[mm], base_p[mm], p[mm], gid_cl[mm], date_cl[mm])
log(f"ATTD diagnostic rows 2023-2025={len(attd_src)} TD rate={attd_src['y'].mean():.4f}")

# Multiplicity across all formal cells.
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
 WHERE sport='NFL' AND (upper(series) LIKE '%PROP%' OR lower(coalesce(market_type,'')) LIKE 'prop%'
 OR upper(series) LIKE '%TD%' OR upper(series) LIKE '%TOUCHDOWN%') """
nfl_prop_rows = int(con.execute(q_nfl_props).fetchdf().iloc[0, 0])
q_nfl_et = f"""SELECT count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates
 FROM read_parquet('{QTL_GLOB}', union_by_name=true) WHERE sport='NFL'"""
nfl_et_dates = int(con.execute(q_nfl_et).fetchdf().iloc[0, 0])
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
f3_audit = {
    "quote_time_log": {
        "rows": int(qa["rows"]), "tickers": int(qa["tickers"]),
        "et_dates": int(qa["et_dates"]), "snapshot_et_dates": int(qa["snapshot_et_dates"]),
        "sport_rows": sport_df.to_dict("records"),
        "nfl_series": nfl_series_df.to_dict("records"),
        "nfl_et_dates": nfl_et_dates, "nfl_prop_rows": int(nfl_prop_rows),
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
        "Global quote_time_log covers 23 ET dates / 65198 tickers and results.jsonl "
        "covers 30799 rows, but NFL has 0 player-prop/TD series (only KXNFLSPREAD/"
        "KXNFLTOTAL/KXNFLGAME across 11 ET dates), 0 NFL results rows, and the derived "
        "kalshi_2026 props cover only 5 ET dates Dec 24-28 with zero settled outcomes "
        "and no ATTD market -> NFL ATTD real-ask F3 gate cannot certify."),
    "derived_2026_player_props": {
        "rows_all_markets": int(len(k26)), "markets": k26["market"].value_counts().to_dict(),
        "et_dates": int(k26["date_et"].nunique()),
        "date_min": str(k26["date_et"].min()), "date_max": str(k26["date_et"].max()),
        "band_35_70_rows": int(len(k26_band)),
        "band_spread_le_05_rows": int(len(k26_bs)),
        "settled_rows": int(k26["y"].notna().sum()) if "y" in k26.columns else 0,
        "actual_nonnull_rows": int(k26["actual"].notna().sum()),
    },
    "sqlite_odds_hist_audit": sqlite_audit,
}
log(f"F3: qtl rows={qa['rows']} tickers={qa['tickers']} et_dates={qa['et_dates']} "
    f"NFL prop rows={nfl_prop_rows} NFL et_dates={nfl_et_dates}; results NFL rows={n_res_nfl}; "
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
maker_band = sh[(pd.to_numeric(sh["ask"], errors="coerce") >= 0.35) &
                (pd.to_numeric(sh["ask"], errors="coerce") <= 0.70)].copy()
maker_diag = None
try:
    cs = mfs.cell_stats(maker_band, "L_bid", "fill_bid", B=B_BOOT, seed=SEED + 9)
    if cs is not None:
        pt = cs.get("point", {})
        maker_diag = {
            "band": "35-70", "n": int(len(maker_band)),
            "n_dates": int(maker_band["slate_date"].nunique()),
            "sports": {str(k): int(v) for k, v in maker_band["sport"].value_counts().items()},
            "fill_rate": pt.get("fill_rate"), "y_fill": pt.get("y_fill"),
            "adverse_vs_all": pt.get("adverse_vs_all"),
            "roi_fill": pt.get("roi_fill"),
            "roi_fill_ci_gid": (cs.get("ci_gid") or {}).get("roi_fill_ci"),
            "note": "diagnostic only: 0 NFL rows; non-NFL shadow rows; no maker claim",
        }
except Exception as e:
    maker_diag = {"error": f"{type(e).__name__}: {e}"}
maker_sim = {
    "shadow_path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "rows": int(len(sh)), "sport_counts": sport_counts,
    "nfl_rows": int(len(nfl_sh)),
    "slate_dates_total": int(sh["slate_date"].astype(str).nunique()),
    "matched_2026_nfl_prop_tickers": int(matched_tickers),
    "simulator_function_run": "maker_fill_simulator.standardize_shadow_cache + cell_stats",
    "diagnostic_35_70_all_sports": maker_diag,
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
                         stake="contract", B=B_BOOT)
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
role_sig_cells = [c for c in formal_cells if c["family"] == "role_b1" and c["positive_ci_and_q05_bh"]]
creative_sig_cells = [c for c in formal_cells if c["family"] == "creative_t2735u" and c["positive_ci_and_q05_bh"]]
sel_sig_cells = [c for c in formal_cells if c["family"] == "selection_roi" and c["positive_ci_and_q05_bh"]]
attd_sig_cells = [c for c in formal_cells if c["family"] == "attd_diag_no_market" and c["positive_ci_and_q05_bh"]]
f3_gate_certifiable = bool(f3_audit["f3_gate_certifiable"])
f3_roi_positive_gate = False
deployable_fix = bool(hist_b1_beats_f1_f2)
edge = bool(hist_b1_beats_f1_f2 and f3_gate_certifiable and f3_roi_positive_gate)
verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

translated_cols = [c for c in panel.columns if "translated" in str(c).lower()]
hist_band = hist[(hist["ask"] >= BAND_LO) & (hist["ask"] <= BAND_HI)]
result = {
    "study_id": "FBQ-543",
    "title": ("NFL Coaching Red-Zone Pass-vs-Run Ratio Over Expected (RZ-PROE) x Opponent "
              "RZ-Def EPA Funnel -> WR/TE vs RB ATTD Mispricing (35-70c)"),
    "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
    "verdict": verdict,
    "gates": {
        "b1_market_close_required": True,
        "hist_b1_beats_f1_f2_both_metrics_both_clusters_bh_q05": hist_b1_beats_f1_f2,
        "strict_variant_pass": strict_variant_pass,
        "hist_significant_cells_bh_q05": int(len(hist_sig_cells)),
        "role_significant_cells_bh_q05": int(len(role_sig_cells)),
        "creative_significant_cells_bh_q05": int(len(creative_sig_cells)),
        "selection_significant_cells_bh_q05": int(len(sel_sig_cells)),
        "attd_diagnostic_significant_cells_bh_q05": int(len(attd_sig_cells)),
        "f3_real_ask_coverage_gate": f3_gate_certifiable,
        "f3_roi_positive_gate": f3_roi_positive_gate,
        "attd_real_market_benchmark_available": False,
        "attd_gate_eligible": False,
        "edge": edge, "deployable_fix": deployable_fix,
    },
    "guards": {
        "research_only": True, "live_wiring": False,
        "sqlite_opened": ["file:data/odds_hist.db?mode=ro"],
        "translated_main_fair_used": 0,
        "translated_columns_present": translated_cols,
        "historical_ask": "book_2023_2025 real-vig ask = 1/over_decimal; benchmark market_p = real-vig consensus_main",
        "f3_ask": "quote_time_log real Kalshi asks (audit only for NFL); derived kalshi_2026 props Dec 24-28",
        "et_slate_dates": "historical clean dates are ET game dates; quote_time_log game_start_utc converted to America/New_York",
        "exact_taker_fee": "ceil(0.07*C*P*(1-P)*100)/100, one-contract ROI, DNP excluded on settled F3",
        "spread_filter": f"<= {SPREAD_MAX}",
        "nov_28_29_2026_rows_in_model_panels": int(panel["date_et"].isin(NOV_EXCL).sum()),
        "nov_28_29_2026_rows_quote_time_log_excluded": int(f3_audit["quote_time_log"]["nov_28_29_rows_excluded"]),
        "bootstrap_B": B_BOOT, "seed": SEED,
        "multiplicity": "BH + Holm across all formal cells",
        "makers": "maker_fill_simulator.py fill-conditional on fbq404_work/shadow_sim.parquet (0 NFL rows)",
    },
    "coverage": {
        "clean_rows_all": int(len(clean_df)),
        "panel_book_real_vig_rows": int(len(panel)),
        "panel_by_market": {str(k): int(v) for k, v in panel["market"].value_counts().items()},
        "panel_by_season": {str(k): int(v) for k, v in panel["nfl_season"].value_counts().sort_index().items()},
        "source_counts": {str(k): int(v) for k, v in panel["source"].astype(str).value_counts().items()},
        "hist_real_vig_rows": int(len(hist)),
        "hist_band_35_70_rows": int(len(hist_band)),
        "hist_band_by_market": {str(k): int(v) for k, v in hist_band["market"].value_counts().items()},
        "hist_band_by_role": {str(k): int(v) for k, v in hist_band["role_group"].value_counts().items()},
        "hist_band_games": int(hist_band["gid"].nunique()),
        "hist_band_dates": int(hist_band["date_et"].nunique()),
        "hist_band_ask_mean": float(hist_band["ask"].mean()),
        "hist_band_market_p_mean": float(hist_band["market_p"].mean()),
        "hist_band_vig_mean": float(hist_band["vig"].mean()),
        "feature_nonnull_rate_by_season": feature_cov,
        "pbp_seasons_available": sorted(pbp["season"].unique().tolist()),
        "pbp_games": int(pbp["game_id"].nunique()),
        "pbp_rz10_plays": int(len(rz10)), "pbp_rz5_plays": int(len(rz5)),
        "pbp_rz20_plays": int(len(rz20)),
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
                 "quote_time_log NFL series only KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME; "
                 "results.jsonl 0 NFL rows). ATTD is a causal calibration diagnostic vs "
                 "position train base rate only; never a B1_market_close claim."),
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
        "script": f"research/freebuff_runs/{STEM}.py",
        "report": f"research/freebuff_runs/{STEM}.md",
        "metrics": f"research/freebuff_runs/{STEM}.json",
        "master_findings_append": "research/freebuff_runs/MASTER_FINDINGS.md",
    },
    "limitations": [
        "No real ATTD market prices exist in allowed local inputs; ATTD is calibration diagnostic only and cannot satisfy the mandatory B1_market_close/real-ask benchmark gate.",
        "F3 NFL real-ask coverage is only game markets (KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME, 11 ET dates) with 0 NFL player-prop/TD series in quote_time_log, 0 NFL results rows, and target logits zip 5 ET dates Dec 24-28 with zero settled outcomes; F3 gate cannot certify.",
        "Local nflverse PBP full play-by-play covers 2023-2026 (not 2020-2022); coach/team/defense RZ priors for 2023 early weeks use league-prior fallback, and 2024/2025 folds use full prior seasons.",
        "Historical asks are real-vig book 1/over_decimal rather than Kalshi asks; B1_market_close is real-vig consensus_main. No translated_main_fair rows used.",
        "shadow_sim.parquet contains 0 NFL rows; maker simulation and adverse-selection claims cannot be evaluated.",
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
L.append("# FBQ-543: NFL Coaching RZ-PROE x Opponent RZ-Def EPA Funnel -> WR/TE vs RB ATTD Mispricing (35-70c)\n")
L.append(f"**Verdict: {verdict}**  (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}; research only, zero live wiring)\n")
L.append("## Pass/Fail Gate\n")
L.append("| Gate | Result | Evidence |")
L.append("|---|---|---|")
L.append(f"| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **{hist_b1_beats_f1_f2}** | strict variants {strict_variant_pass}; hist significant cells={len(hist_sig_cells)}/{sum(c['family']=='hist_b1' for c in formal_cells)} |")
L.append(f"| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable={f3_gate_certifiable}; 0 NFL prop/TD series in quote_time_log (11 NFL ET dates game markets only); 0 NFL results rows; derived props 5 ET dates/0 settled |")
L.append(f"| ATTD benchmark vs B1/real ask | **Not eligible** | 0 real ATTD market prices in allowed inputs |")
L.append(f"| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows={maker_sim['nfl_rows']}, matched tickers={maker_sim['matched_2026_nfl_prop_tickers']} |")
L.append(f"| **Final verdict** | **{verdict}** | formal cells={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))} |\n")

L.append("## Coverage & Guardrails\n")
L.append(f"- Clean rows={len(clean_df):,}; real-vig book market panel rows={len(panel):,} (rec yds={int((panel.market=='player_reception_yds').sum()):,}, receptions={int((panel.market=='player_receptions').sum()):,}, rush yds={int((panel.market=='player_rush_yds').sum()):,}), seasons={panel['nfl_season'].value_counts().sort_index().to_dict()}; 35-70c test-band rows={len(hist_band):,} across {hist_band['gid'].nunique()} games and {hist_band['date_et'].nunique()} ET dates (roles={hist_band['role_group'].value_counts().to_dict()}).")
L.append(f"- Historical asks are real-vig `1/over_decimal`; `market_p` is real-vig consensus main; `translated_main_fair` used=0 (columns present: {translated_cols}).")
L.append(f"- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap (both folds 0). Band mean ask={fnum(hist_band['ask'].mean(),4)}, mean market_p={fnum(hist_band['market_p'].mean(),4)}, mean vig={fnum(hist_band['vig'].mean(),4)}.")
L.append(f"- Exact one-contract taker fee `ceil(0.07*P*(1-P)*100)/100`; B={B_BOOT} cluster bootstrap by gid and ET date; BH+Holm over all {len(formal_cells)} formal cells; Nov 28-29 2026 excluded rows in model panels={result['guards']['nov_28_29_2026_rows_in_model_panels']}.")
L.append(f"- PBP play-by-play available seasons={sorted(pbp['season'].unique().tolist())} ({pbp['game_id'].nunique()} games; RZ10 plays={len(rz10):,}, RZ5={len(rz5):,}, RZ20={len(rz20):,}); weekly stats seasons={sorted(w['season'].unique().tolist())} ({len(skill):,} skill rows). All coach/team/defense priors use only earlier dates per key; RZ expected pass probability uses prior-date league situation rates; player share and PBP RZ touch features use prior-5 EWM shift(1).")
L.append(f"- SQLite read-only audit: `{sqlite_audit.get('opened_uri','none')}`; NFL prop markets={sqlite_audit.get('nfl_prop_markets')}; NFL TD rows={sqlite_audit.get('nfl_td_market_rows')}. Derived parquet/csv only for modeling.\n")

L.append("## Causal Feature Coverage (nonnull rate by season)\n")
L.append("| Feature | 2023 | 2024 | 2025 |")
L.append("|---|---|---|---|")
for c in NEW_CORE + NEW_CREAT:
    L.append(f"| {c} | " + " | ".join(fnum(feature_cov[str(y)][c], 2) for y in (2023, 2024, 2025)) + " |")
L.append("")

L.append("## F1/F2 Out-of-Sample vs `B1_market_close` (35-70c test band)\n")
L.append("- `delta = B1 - model`; positive is better. M_PLATT: market logit only; M_CLEAN: clean lags; M_PROE_CORE: + coach/team RZ-PROE, opp RZ EPA funnel, player RZ shares; M_FULL: + creative interactions; M_LGBM/M_CATBOOST: nonlinear anchored models.")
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

L.append("### Role Subgroup Formal Cells (RB vs WR/TE, primary variants)\n")
L.append("| Fold | Variant | Role | n | dBrier | CI gid | q gid | dLL gid | q gid |")
L.append("|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    for v in PRIMARY_VARIANTS:
        for rg in ("RB", "WR_TE"):
            cb = cget("role_b1", fold, v, "brier", "gid", rg)
            cl = cget("role_b1", fold, v, "logloss", "gid", rg)
            if cb is None:
                continue
            L.append(f"| {fold} | {v} | {rg} | {cb['n']} | {fnum(cb['effect'])} | {fci(cb['ci95'])} | {fnum(cb['q_bh'],3)} | {fnum(cl['effect'] if cl else None)} | {fnum(cl['q_bh'] if cl else None,3)} |")
L.append("")

L.append("### Creative t2735u Single-Feature Anchored WF Cells vs `B1_market_close`\n")
L.append("| Candidate | Fold | dBrier | CI gid | q gid | dLL gid | q gid |")
L.append("|---|---|---|---|---|---|---|")
for c in CREATIVE_CANDIDATES:
    for fold in ("F1", "F2"):
        cb = cget("creative_t2735u", fold, c, "brier", "gid")
        cl = cget("creative_t2735u", fold, c, "logloss", "gid")
        if cb is None:
            continue
        L.append(f"| {c} | {fold} | {fnum(cb['effect'])} | {fci(cb['ci95'])} | {fnum(cb['q_bh'],3)} | {fnum(cl['effect'] if cl else None)} | {fnum(cl['q_bh'] if cl else None,3)} |")
L.append("")

L.append("## ATTD Diagnostic (No Real Market Baseline Available)\n")
L.append("- No real ATTD market prices exist in allowed inputs: `odds_hist.db` NFL prop markets are only receptions/receiving yards/rush yards; clean parquet has no ATTD; `quote_time_log` NFL series are only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL; `results.jsonl` has 0 NFL rows. ATTD (RB vs WR/TE) is a causal calibration diagnostic vs train position base rate only, not B1/real-ask gate-eligible.\n")
for fold in ("F1", "F2"):
    a = attd_summary[fold]
    L.append(f"- **{fold}** (train {a['train_seasons']} -> test {a['test_season']}): n_train={a['n_train']:,}, n_test={a['n_test']:,}, test TD rate={fnum(a['test_td_rate'],4)}, gid overlap={a['gid_overlap']}.")
    for v, vv in a["variants"].items():
        cb = cget("attd_diag_no_market", fold, v, "brier", "gid", "attd")
        L.append(f"  - {v}: dBrier vs pos base={fnum(vv['delta_brier'])} (CI {fci(cb['ci95'] if cb else None)}, q={fnum(cb['q_bh'] if cb else None,3)}), dLL={fnum(vv['delta_logloss'])}.")
    for rg in ("RB", "WR_TE"):
        cb = cget("attd_diag_no_market", fold, "A_FULL", "brier", "gid", "attd_" + rg)
        if cb is not None:
            L.append(f"  - A_FULL {rg}: n={cb['n']}, dBrier vs pos base={fnum(cb['effect'])} (CI {fci(cb['ci95'])}, q={fnum(cb['q_bh'],3)}).")
L.append("")

L.append("## F3 Dec-2026 Real Kalshi Ask Audit\n")
L.append(f"- quote_time_log: rows={f3_audit['quote_time_log']['rows']:,}, tickers={f3_audit['quote_time_log']['tickers']:,}, ET dates={f3_audit['quote_time_log']['et_dates']}, snapshot ET dates={f3_audit['quote_time_log']['snapshot_et_dates']}; global 15-date/23k-leg gate={f3_audit['global_f3_coverage_gate_15dates_23klegs']}.")
L.append(f"- NFL: series rows={f3_audit['quote_time_log']['nfl_series']}, NFL ET dates={f3_audit['quote_time_log']['nfl_et_dates']}, NFL prop/TD rows={f3_audit['quote_time_log']['nfl_prop_rows']}.")
L.append(f"- results.jsonl: rows={f3_audit['results_jsonl']['rows']:,}, yes/no rows={f3_audit['results_jsonl']['yesno_rows']:,}, NFL rows={f3_audit['results_jsonl']['nfl_ticker_rows']}.")
L.append(f"- Derived kalshi_2026 props: rows={f3_audit['derived_2026_player_props']['rows_all_markets']}, markets={f3_audit['derived_2026_player_props']['markets']}, ET dates={f3_audit['derived_2026_player_props']['et_dates']} ({f3_audit['derived_2026_player_props']['date_min']}..{f3_audit['derived_2026_player_props']['date_max']}), settled={f3_audit['derived_2026_player_props']['settled_rows']}.")
L.append(f"- F3 gate certifiable={f3_gate_certifiable}: {f3_audit['f3_gate_reason']}\n")

L.append("## Maker Fill-Conditional Simulation & Frozen Evaluator\n")
L.append(f"- shadow_sim rows={maker_sim['rows']:,} sports={maker_sim['sport_counts']} NFL rows={maker_sim['nfl_rows']} matched 2026 NFL prop tickers={maker_sim['matched_2026_nfl_prop_tickers']}; diagnostic 35-70 all-sports={maker_sim['diagnostic_35_70_all_sports']}; no maker ROI/adverse-selection claim possible.")
L.append(f"- frozen_evaluator (M_FULL selected OOS rows, fallback_all={fe_used_fallback_all}): n={fe_summary.get('n')}, hit={fnum(fe_summary.get('hit_rate'))}, brier_model={fnum(fe_summary.get('brier_model'))}, log_loss={fnum(fe_summary.get('log_loss'))}, roi_pre_fee={fpct(fe_summary.get('roi_pre_fee'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}.")
L.append(f"- blind_recompute: {blind_summary.get('result')} (n={blind_summary.get('n_recomputed')}, blocks={blind_summary.get('blocks')}).\n")

L.append("## Limitations\n")
for x in result["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## Artifacts\n")
L.append(f"- `research/freebuff_runs/{STEM}.py`")
L.append(f"- `research/freebuff_runs/{STEM}.json`")
L.append(f"- `research/freebuff_runs/{STEM}.md`")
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
marker = "## FBQ-543 verified summary"
if MASTER.exists():
    txt = MASTER.read_text(encoding="utf-8")
    if marker not in txt:
        brier_cells = [c for c in formal_cells if c["family"] == "hist_b1" and c["metric"] == "brier"
                       and c["effect"] is not None]
        best_b = max(brier_cells, key=lambda c: c["effect"]) if brier_cells else None
        roi_cells = [c for c in formal_cells if c["family"] == "selection_roi"
                     and c["effect"] is not None]
        best_roi = max(roi_cells, key=lambda c: c["effect"]) if roi_cells else None
        summ = [
            f"{marker} (2026-12-25)",
            f"1. **FBQ-543 NFL coaching RZ-PROE x opponent RZ-Def EPA funnel -> WR/TE vs RB ATTD (35-70c): verdict={verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}; B={B_BOOT} gid/ET-date cluster bootstrap; strict F1&F2 B1 beat={hist_b1_beats_f1_f2}).",
            f"2. **Coverage/guardrails:** real-vig historical rows={len(panel)} (rec_yds={int((panel.market=='player_reception_yds').sum())}, rec={int((panel.market=='player_receptions').sum())}, rush_yds={int((panel.market=='player_rush_yds').sum())}), 35-70c test band={len(hist_band)} ({hist_band['gid'].nunique()} games/{hist_band['date_et'].nunique()} dates); F1 2023->2024 and F2 2023-24->2025 zero gid overlap; translated_main_fair used=0; ET dates, exact ceil taker fees, DNP excluded; PBP causal RZ priors 2023-2026 + weekly priors 2020-2026; sqlite read-only audit only.",
            f"3. **F1/F2 OOS vs B1_market_close:** best dBrier={fnum(best_b['effect'] if best_b else None)} ({best_b['fold']}|{best_b['variant']}|{best_b['cluster']}, q={fnum(best_b['q_bh'] if best_b else None,3)}); best selection post-fee ROI={fpct(best_roi['effect'] if best_roi else None)} ({best_roi['fold']}|{best_roi['variant']}|{best_roi['cluster']}, n_sel={best_roi['n_selected'] if best_roi else 0}, q={fnum(best_roi['q_bh'] if best_roi else None,3)}); strict B1-beating variants={[k for k,v in strict_variant_pass.items() if v]}.",
            f"4. **F3 Dec-2026 & ATTD/maker:** global quote_time_log={f3_audit['quote_time_log']['tickers']:,} tickers/{f3_audit['quote_time_log']['et_dates']} ET dates, results={f3_audit['results_jsonl']['rows']:,} rows, but NFL=0 prop/TD series (11 ET dates game markets only) and 0 NFL results rows; derived 2026 props={f3_audit['derived_2026_player_props']['rows_all_markets']} rows/{f3_audit['derived_2026_player_props']['et_dates']} ET dates/0 settled -> F3 gate=False; ATTD market benchmark unavailable (0 real ATTD prices, diagnostic only); shadow_sim NFL rows={maker_sim['nfl_rows']} -> no maker claim.",
            f"5. **Artifacts/guardrails:** `{STEM}.py`, `.json`, `.md`; frozen_evaluator ran (n={fe_summary.get('n')}, brier_model={fnum(fe_summary.get('brier_model'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}); blind_recompute={blind_summary.get('result')}; verify_study_evidence={verify_result.get('result')}; temp prediction dumps deleted; research only, zero live wiring/API/secrets/bets/git commit/push.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + "\n".join(summ) + "\n")
        log("appended 5-line FBQ-543 summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already has FBQ-543 marker; skipped append")
log(f"DONE verdict={verdict} json={OUT_JSON} md={OUT_MD}")
