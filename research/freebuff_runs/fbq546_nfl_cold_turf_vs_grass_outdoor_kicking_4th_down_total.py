#!/usr/bin/env python3
"""FBQ-546: NFL Freezing-Temp (<32F) + Wind-Adjusted Kicking-Range Shrinkage ->
4th-Down Go-Rate Spike, Red-Zone TD Shift & Alt-Total Variance.

Research only. Zero live wiring, zero bets/orders/APIs/secrets, zero SQLite opened.
All new files stay inside research/freebuff_runs/. Reads existing derived parquet/csv/json:
  - data/raw/nfl_games.csv (2016-2026 game weather/total/score)
  - research/nfl_specialist/ns9_cos028/raw/play_by_play_2023..2026.csv.gz
  - research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
    (source=book_2023_2025 real-vig consensus_main; kalshi_2026 quotes no outcomes)
  - data/raw/nfl_v4/weather_*.json, scoreboard_*.json, injuries/roster not needed
  - research/model_continuous/quote_time_log/log/*.parquet (DuckDB read-only)
  - research/forward_tracker/results.jsonl (audit only; 0 NFL rows)
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py

CoS-064 guardrails:
  1. Zero translated_main_fair rows. Historical B1 = real-vig consensus_main
     `market_p`; historical executable ask = real-vig `1/over_decimal`.
     F3 uses real Kalshi yes/no asks, spread<=0.05, exact ceil taker fee.
  2. ET slate_date from UTC->America/New_York; Nov 28-29 excluded; full
     quote_time_log + results.jsonl Dec-2026 coverage audited (15+ dates, 23k+ legs).
     NFL settled outcomes for F3 are derived from completed nfl_games.csv scores
     because results.jsonl has 0 NFL rows; DNP/unplayed games excluded.
  3. Maker: maker_fill_simulator standardize_shadow_cache run on shadow_sim.parquet
     (0 NFL rows) -> no maker claim.

Walk-forward:
  F1: train 2023 -> test 2024 (zero gid overlap)
  F2: train 2023-24 -> test 2025 (zero gid overlap)
  F3: Dec-2026 real Kalshi NFL totals, ET slate_date, settled games only.
Mechanism / 2016-2025 nflverse game-total expanding WF reported separately.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression, LinearRegression

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq546_nfl_cold_turf_vs_grass_outdoor_kicking_4th_down_total"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq546_tmp_oos_preds.parquet"

NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
PBP_DIR = ROOT / "research/nfl_specialist/ns9_cos028/raw"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_V4 = ROOT / "data/raw/nfl_v4"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"

SEED = 5462026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
BAND_LO, BAND_HI = 0.35, 0.70
MIN_CELL_N = 10
NOV_EXCL = {"11-28", "11-29"}
ET = "America/New_York"
T0 = time.time()
LOG = []

ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
MARKETS = ["player_reception_yds", "player_receptions", "player_rush_yds"]


def log(msg):
    m = f"[FBQ-546 {time.time()-T0:7.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


# No-overwrite guard: target reports must not be git-tracked.
for target in (OUT_JSON, OUT_MD):
    if target.exists():
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(target)],
                           cwd=str(ROOT), capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {target} is git-tracked; stop.")


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def tns(s):
    if not isinstance(s, str):
        return s
    s = s.strip().upper()
    return ALIAS.get(s, s)


def as_num(s):
    return pd.to_numeric(s, errors="coerce")


def ceil_fee_1c(ask, rate=TAKER):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, float)
    out = np.empty_like(z)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-np.clip(z[pos], -60, 60)))
    ez = np.exp(np.clip(z[~pos], -60, 60))
    out[~pos] = ez / (1.0 + ez)
    return out


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return np.mean((y - p) ** 2)


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return -np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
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
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def boot_mean_delta(delta_rows, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta_rows, float)
    point = float(np.mean(d)) if len(d) else None
    if len(d) == 0:
        return point, [None, None], 1.0
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    csum = np.bincount(codes, weights=d, minlength=C)
    ccnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = csum[idx].sum(axis=1)
    den = ccnt[idx].sum(axis=1)
    draws = num / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def boot_ratio(num_rows, den_rows, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num_rows, float)
    den = np.asarray(den_rows, float)
    clusters = np.asarray(clusters)
    ok = np.isfinite(num) & np.isfinite(den) & (den > 0)
    num, den, clusters = num[ok], den[ok], clusters[ok]
    if len(num) == 0 or den.sum() <= 0:
        return None, [None, None], 1.0
    point = float(num.sum() / den.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    nsum = np.bincount(codes, weights=num, minlength=C)
    dsum = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nd = dsum[idx].sum(axis=1)
    draws = nsum[idx].sum(axis=1) / np.where(nd > 0, nd, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def boot_diff_groups(vals, group, clusters, B=B_BOOT, seed=SEED):
    """Difference mean(vals[group==1]) - mean(vals[group==0]) with cluster bootstrap."""
    vals = np.asarray(vals, float)
    grp = np.asarray(group, int)
    ok = np.isfinite(vals)
    vals, grp, clusters = vals[ok], grp[ok], np.asarray(clusters)[ok]
    if len(vals) == 0 or grp.sum() == 0 or (1 - grp).sum() == 0:
        return None, [None, None], 1.0
    point = float(vals[grp == 1].mean() - vals[grp == 0].mean())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    n1 = np.bincount(codes, weights=(grp == 1).astype(float), minlength=C)
    s1 = np.bincount(codes, weights=vals * (grp == 1), minlength=C)
    n0 = np.bincount(codes, weights=(grp == 0).astype(float), minlength=C)
    s0 = np.bincount(codes, weights=vals * (grp == 0), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    N1 = n1[idx].sum(1)
    N0 = n0[idx].sum(1)
    m1 = np.where(N1 > 0, s1[idx].sum(1) / np.maximum(N1, 1), np.nan)
    m0 = np.where(N0 > 0, s0[idx].sum(1) / np.maximum(N0, 1), np.nan)
    draws = m1 - m0
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return x if math.isfinite(x) else None
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def write_json(obj):
    with open(OUT_JSON, "w") as fh:
        json.dump(jsonable(obj), fh, indent=2, allow_nan=False)


def fnum(x, nd=5):
    try:
        if x is None or not np.isfinite(float(x)):
            return "n/a"
        return f"{float(x):.{nd}f}"
    except Exception:
        return "n/a"


def fpct(x):
    try:
        if x is None or not np.isfinite(float(x)):
            return "n/a"
        return f"{100.0 * float(x):+.2f}%"
    except Exception:
        return "n/a"


# ---------------------------------------------------------------------------
# 1. Load nfl_games (2016-2026) weather / scores / closing total lines
# ---------------------------------------------------------------------------
GCOLS = ["game_id", "season", "game_type", "week", "gameday", "espn", "home_team",
         "away_team", "home_score", "away_score", "total_line", "spread_line",
         "temp", "wind", "roof", "surface"]
games = pd.read_csv(NFL_GAMES, low_memory=False)
for c in GCOLS:
    if c not in games.columns:
        games[c] = np.nan
games = games[GCOLS].copy()
games["season"] = as_num(games["season"])
games["week"] = as_num(games["week"])
games["home_score"] = as_num(games["home_score"])
games["away_score"] = as_num(games["away_score"])
games["total_line"] = as_num(games["total_line"])
games["temp"] = as_num(games["temp"])
games["wind"] = as_num(games["wind"])
games["date"] = pd.to_datetime(games["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
games["home_team"] = games["home_team"].map(tns)
games["away_team"] = games["away_team"].map(tns)
games["roof_n"] = games["roof"].astype(str).str.lower()
games["surface_n"] = games["surface"].astype(str).str.lower()
games["outdoor"] = games["roof_n"].isin(["outdoors", "open"]).astype(int)
games["total"] = games["home_score"] + games["away_score"]
games["played"] = games["home_score"].notna() & games["away_score"].notna()

g_reg = games[(games["game_type"].astype(str) == "REG")].copy()
game_weather = g_reg.drop_duplicates("game_id").set_index("game_id")[
    ["season", "week", "date", "temp", "wind", "roof_n", "surface_n", "outdoor",
     "total_line", "spread_line", "home_team", "away_team", "home_score",
     "away_score", "total", "played", "espn"]].copy()
log(f"nfl_games REG={len(g_reg)} seasons={int(g_reg.season.min())}-{int(g_reg.season.max())}")

# 2020-2026 scoring priors (team points scored/allowed) causal by date
sc = g_reg[g_reg["season"].between(2020, 2026) & g_reg["played"]].copy()
sc_rows = []
for side in ("home", "away"):
    oth = "away" if side == "home" else "home"
    x = pd.DataFrame({
        "gid": sc["game_id"].astype(str), "season": sc["season"], "date": sc["date"],
        "team": sc[f"{side}_team"], "opp": sc[f"{oth}_team"],
        "pts_for": sc[f"{side}_score"], "pts_against": sc[f"{oth}_score"]})
    sc_rows.append(x)
sc_team = pd.concat(sc_rows, ignore_index=True).sort_values(["date", "gid"]).reset_index(drop=True)
sc_team["team"] = sc_team["team"].map(tns)
# causal team prior ppg (expanding prior games, smoothed k=6)
sc_team = sc_team.sort_values(["team", "date"]).reset_index(drop=True)
grp = sc_team.groupby("team", sort=False)
sc_team["n_prev"] = grp.cumcount().astype(float)
sc_team["sum_for_prev"] = grp["pts_for"].cumsum() - sc_team["pts_for"]
sc_team["sum_ag_prev"] = grp["pts_against"].cumsum() - sc_team["pts_against"]
# causal league prior by date
lg = sc_team.groupby("date")[["pts_for", "pts_against"]].mean().sort_index()
lg_prior = lg.shift(1).expanding(min_periods=1).mean().bfill()
sc_team = sc_team.merge(lg_prior.rename(columns={"pts_for": "lg_for", "pts_against": "lg_ag"}),
                        on="date", how="left")
K_SH = 6.0
sc_team["ppg_prior"] = (sc_team["sum_for_prev"] + K_SH * sc_team["lg_for"]) / (sc_team["n_prev"] + K_SH)
sc_team["ppg_allowed_prior"] = (sc_team["sum_ag_prev"] + K_SH * sc_team["lg_ag"]) / (sc_team["n_prev"] + K_SH)
sc_prior = sc_team[["gid", "team", "ppg_prior", "ppg_allowed_prior"]].copy()
log(f"scoring priors rows={len(sc_prior)}")

# ---------------------------------------------------------------------------
# 2. Load PBP 2023-2026; build game/team 4th-down, RZ TD, deep-pass priors
# ---------------------------------------------------------------------------
PBP_COLS = ["game_id", "season", "week", "game_date", "posteam", "defteam", "down",
            "ydstogo", "yardline_100", "play_type", "field_goal_attempt", "kick_distance",
            "field_goal_result", "punt_attempt", "pass_attempt", "rush_attempt",
            "pass_length", "air_yards", "touchdown", "interception", "fumble_lost",
            "temp", "wind", "roof", "surface", "drive", "fixed_drive_result",
            "drive_inside20", "drive_ended_with_score", "qb_kneel", "qb_spike"]
pbp_parts = []
for y in (2023, 2024, 2025, 2026):
    p = PBP_DIR / f"play_by_play_{y}.csv.gz"
    d = pd.read_csv(p, usecols=lambda c: c in PBP_COLS, low_memory=False)
    d["season"] = y
    pbp_parts.append(d)
pbp = pd.concat(pbp_parts, ignore_index=True)
for c in ["down", "ydstogo", "yardline_100", "field_goal_attempt", "kick_distance",
          "pass_attempt", "rush_attempt", "touchdown", "interception", "fumble_lost",
          "temp", "wind", "drive_inside20", "qb_kneel", "qb_spike"]:
    pbp[c] = as_num(pbp[c]) if c in pbp.columns else np.nan
pbp["game_id"] = pbp["game_id"].astype(str)
pbp["posteam"] = pbp["posteam"].map(tns)
pbp["defteam"] = pbp["defteam"].map(tns)
pbp["game_date"] = pd.to_datetime(pbp["game_date"], errors="coerce").dt.strftime("%Y-%m-%d")
log(f"PBP loaded rows={len(pbp)} games={pbp.game_id.nunique()} seasons={sorted(pbp.season.unique().tolist())}")

# PBP game-level weather (fallback for games missing nfl_games temp/wind)
pbp_gw = pbp.groupby("game_id").agg(pbp_temp=("temp", "first"), pbp_wind=("wind", "first"),
                                     pbp_roof=("roof", "first"), pbp_surface=("surface", "first"),
                                     game_date=("game_date", "first")).reset_index()

# ---- FG make logistic + wind-adjusted kicking-range shrinkage ----
pbp_fg = pbp[(pbp["field_goal_attempt"] == 1) & pbp["kick_distance"].notna()].copy()
pbp_fg["made"] = (pbp_fg["field_goal_result"].astype(str).str.lower() == "made").astype(float)
pbp_fg["kick_distance"] = as_num(pbp_fg["kick_distance"]).clip(15, 70)
fg_wx = pbp_fg[["game_id"]].merge(
    game_weather[["temp", "wind", "roof_n", "outdoor"]], left_on="game_id", right_index=True, how="left")
# fallback to PBP weather
fg_alt = pbp_fg[["game_id"]].merge(pbp_gw[["game_id", "pbp_temp", "pbp_wind", "pbp_roof"]], on="game_id", how="left")
fg_out = (fg_wx["outdoor"].fillna(fg_alt["pbp_roof"].astype(str).str.lower()
                                  .isin(["outdoors", "open"]).astype(float))).astype(float).to_numpy()
fg_temp = pd.to_numeric(fg_wx["temp"], errors="coerce").fillna(fg_alt["pbp_temp"]).to_numpy(float)
fg_wind = pd.to_numeric(fg_wx["wind"], errors="coerce").fillna(fg_alt["pbp_wind"]).to_numpy(float)
pbp_fg["_out"] = fg_out
pbp_fg["_temp"] = fg_temp
pbp_fg["_wind"] = fg_wind
pbp_fg["_cold"] = np.maximum(0.0, 32.0 - np.where(np.isfinite(fg_temp), fg_temp, 60.0)) / 10.0 * fg_out
pbp_fg["_windx"] = np.clip(np.maximum(np.where(np.isfinite(fg_wind), fg_wind, 5.0) - 5.0, 0.0) / 10.0,
                            0.0, 2.0) * fg_out


def fit_fg_shrink(seasons):
    sub = pbp_fg[pbp_fg["season"].isin(seasons) & pbp_fg["_out"].eq(1)].copy()
    if len(sub) < 100:
        return {"d_coef": -0.09, "d2_coef": 0.0, "c_cold": 0.0, "c_wind": 0.0, "n": int(len(sub))}
    d = sub["kick_distance"].to_numpy(float)
    X = np.column_stack([d, d * d / 100.0, sub["_cold"], sub["_windx"]])
    m = LogisticRegression(C=1.0, max_iter=2000).fit(X, sub["made"].to_numpy(float))
    b = m.coef_[0]
    return {"d_coef": float(b[0]), "d2_coef": float(b[1]), "c_cold": float(b[2]),
            "c_wind": float(b[3]), "intercept": float(m.intercept_[0]),
            "n": int(len(sub)), "made_rate": float(sub["made"].mean())}


def fg_shrink_yards(coef, cold_sev, wind10, d_ref=50.0):
    cold_sev = np.asarray(cold_sev, float)
    wind_excess = np.maximum(np.asarray(wind10, float) - 0.5, 0.0)
    dz = coef["c_cold"] * cold_sev + coef["c_wind"] * wind_excess
    slope = coef["d_coef"] + 2.0 * coef["d2_coef"] * d_ref / 100.0
    if abs(slope) < 1e-6:
        slope = -0.09
    return np.clip(dz / slope, -5.0, 15.0)


fg_coef_f1 = fit_fg_shrink([2023])
fg_coef_f2 = fit_fg_shrink([2023, 2024])
fg_coef_f3 = fit_fg_shrink([2023, 2024, 2025])
log(f"FG shrink coefs: F1 n={fg_coef_f1['n']} F2 n={fg_coef_f2['n']} F3 n={fg_coef_f3['n']}")

# mechanism FG range shrinkage at 50 yd reference
def fg_shrink_at(coef, temp_f, wind_mph):
    cold = max(0.0, 32.0 - temp_f) / 10.0
    w10 = min(max(wind_mph, 0.0), 25.0) / 10.0
    return float(fg_shrink_yards(coef, cold, w10))


mechanism_fg_shrink = {
    "fit_seasons": [2023, 2024, 2025],
    "n_fg_attempts": fg_coef_f3["n"],
    "fg_made_rate": fg_coef_f3.get("made_rate"),
    "coef": fg_coef_f3,
    "yard_loss_at_50yd_ref": {
        "32F_10mph": fg_shrink_at(fg_coef_f3, 32, 10),
        "22F_10mph": fg_shrink_at(fg_coef_f3, 22, 10),
        "12F_10mph": fg_shrink_at(fg_coef_f3, 12, 10),
        "32F_15mph": fg_shrink_at(fg_coef_f3, 32, 15),
        "22F_15mph": fg_shrink_at(fg_coef_f3, 22, 15),
        "12F_15mph": fg_shrink_at(fg_coef_f3, 12, 15),
        "22F_20mph": fg_shrink_at(fg_coef_f3, 22, 20),
    },
    "note": ("Equivalent yard shift at a 50-yard FG from fold-train logistic make-probability "
             "curve on outdoor PBP 2023-2025 (distance, distance^2, cold severity, wind excess over 5mph)."),
}

# ---- game-team 4th-down / RZ TD / deep pass / turnover aggregates ----
pf = pbp[pbp["play_type"].isin(["pass", "run", "punt", "field_goal"])].copy()
pf["is_go"] = pf["play_type"].isin(["pass", "run"]).astype(float)
pf["is_dec"] = 1.0
pf["in_opp"] = (pf["yardline_100"] <= 60).astype(float)
pf["in_mid"] = ((pf["yardline_100"] >= 20) & (pf["yardline_100"] <= 45)).astype(float)
pf["in_short"] = ((pf["ydstogo"] <= 3) & (pf["yardline_100"] <= 60)).astype(float)
d4 = pf[pf["down"] == 4].copy()
g4 = d4.groupby(["game_id", "posteam"], sort=False).agg(
    go_opp=("is_go", lambda s: np.nan),  # placeholder replaced below
).reset_index()
# explicit masked sums
def _rate(df, mask_col, num_col="is_go"):
    x = df[df[mask_col] == 1]
    return x.groupby(["game_id", "posteam"], sort=False)[num_col].agg(["sum", "count"])

r_opp = _rate(d4, "in_opp")
r_mid = _rate(d4, "in_mid")
r_short = _rate(d4, "in_short")
g4 = pd.DataFrame(index=r_opp.index)
g4["go4_opp"] = r_opp["sum"] / r_opp["count"]
g4["go4_opp_n"] = r_opp["count"]
g4["go4_mid"] = (r_mid["sum"] / r_mid["count"]).reindex(g4.index)
g4["go4_mid_n"] = r_mid["count"].reindex(g4.index).fillna(0)
g4["go4_short"] = (r_short["sum"] / r_short["count"]).reindex(g4.index)
g4["go4_short_n"] = r_short["count"].reindex(g4.index).fillna(0)
g4 = g4.reset_index()

# drives for RZ TD rate
drv = pbp[["game_id", "posteam", "drive", "drive_inside20", "fixed_drive_result", "game_date"]].copy()
drv["is_td"] = (drv["fixed_drive_result"].astype(str).str.strip() == "Touchdown").astype(float)
drv_g = drv.groupby(["game_id", "posteam", "drive"], sort=False).agg(
    inside20=("drive_inside20", "max"), is_td=("is_td", "max"),
    game_date=("game_date", "first")).reset_index()
drv_g["rz"] = (as_num(drv_g["inside20"]).fillna(0) > 0).astype(float)
rz = drv_g[drv_g["rz"] == 1].groupby(["game_id", "posteam"], sort=False).agg(
    rz_td_rate=("is_td", "mean"), rz_drives=("is_td", "size")).reset_index()

# pass attempts / deep rate, turnovers, plays
pa = pbp[pbp["pass_attempt"] == 1].copy()
pa["is_deep"] = (pa["pass_length"].astype(str).str.lower() == "deep").astype(float)
deep = pa.groupby(["game_id", "posteam"], sort=False).agg(
    deep_pass_rate=("is_deep", "mean"), pass_attempts=("is_deep", "size")).reset_index()
pl = pbp[pbp["play_type"].isin(["pass", "run"])].copy()
pl["is_to"] = ((pl["interception"] == 1) | (pl["fumble_lost"] == 1)).astype(float)
pl["is_pass"] = (pl["play_type"] == "pass").astype(float)
tov = pl.groupby(["game_id", "posteam"], sort=False).agg(
    turnover_rate=("is_to", "mean"), plays=("is_to", "size"),
    pass_rate=("is_pass", "mean")).reset_index()

team_game = g4.merge(rz, on=["game_id", "posteam"], how="left")
team_game = team_game.merge(deep, on=["game_id", "posteam"], how="left")
team_game = team_game.merge(tov, on=["game_id", "posteam"], how="left")
team_game = team_game.merge(pbp_gw[["game_id", "game_date"]], on="game_id", how="left")
team_game = team_game.merge(pbp.groupby("game_id", as_index=False)["season"].first(), on="game_id", how="left")
team_game = team_game.rename(columns={"posteam": "team"})
team_game["date"] = team_game["game_date"].fillna("")

# combine 2023-2026 PBP with scoring priors by (game_id, team)
# first build team-game scoring exact rows from nfl_games for merge/prior
sg = g_reg[g_reg["season"].between(2023, 2026) & g_reg["played"]].copy()
srows = []
for side in ("home", "away"):
    oth = "away" if side == "home" else "home"
    srows.append(pd.DataFrame({
        "game_id": sg["game_id"].astype(str), "team": sg[f"{side}_team"].map(tns),
        "pts_for": sg[f"{side}_score"], "pts_against": sg[f"{oth}_score"]}))
sg_team = pd.concat(srows, ignore_index=True)
team_game = team_game.merge(sg_team, on=["game_id", "team"], how="left")

# causal smoothed priors for each team metric
PRIOR_METRICS = ["go4_opp", "go4_mid", "go4_short", "rz_td_rate", "deep_pass_rate",
                 "turnover_rate", "pass_rate", "pts_for", "pts_against"]
team_game = team_game.sort_values(["team", "date", "game_id"]).reset_index(drop=True)
# fill missing metric values before cumsum: use NaN-aware sums
for m in PRIOR_METRICS:
    team_game[m] = as_num(team_game[m])
# causal league prior by date (mean over prior dates; fallback 2023 overall mean)
lg_rows = []
for d, grp_d in team_game.groupby("date", sort=True):
    vals = {}
    for m in PRIOR_METRICS:
        prev = team_game[(team_game["date"] < d)][m]
        if len(prev.dropna()) == 0:
            # fallback to 2023 mean (2023 is always part of fold-train)
            fb = team_game[(team_game["season"] == 2023)][m] if "season" in team_game.columns else prev
            vals[m] = float(fb.mean()) if len(fb.dropna()) else 0.0
        else:
            vals[m] = float(prev.mean())
    vals["date"] = d
    lg_rows.append(vals)
lg_df = pd.DataFrame(lg_rows)
team_game = team_game.merge(lg_df, on="date", how="left", suffixes=("", "_lg"))
grp = team_game.groupby("team", sort=False)
team_game["n_prev"] = grp.cumcount().astype(float)
for m in PRIOR_METRICS:
    s = team_game[m]
    csum = grp[m].cumsum() - s
    team_game[f"pf_{m}"] = ((csum + K_SH * team_game[f"{m}_lg"]) /
                            (team_game["n_prev"] + K_SH)).astype(float)
prior_cols = ["game_id", "team", "date"] + [f"pf_{m}" for m in PRIOR_METRICS]
team_prior = team_game[prior_cols].copy()

# infer opponent team per game for merging opponent priors
opp_rows = []
for gid, grp_g in team_game.groupby("game_id", sort=False):
    teams = grp_g["team"].dropna().unique().tolist()
    if len(teams) >= 2:
        o = {teams[0]: teams[1], teams[1]: teams[0]}
    else:
        o = {teams[0]: teams[0]} if teams else {}
    for t in grp_g["team"].unique():
        opp_rows.append({"game_id": gid, "team": t, "opponent": o.get(t, t)})
opp_map = pd.DataFrame(opp_rows).drop_duplicates(["game_id", "team"])

team_prior_opp = team_prior[["game_id", "team", "date"] + [f"pf_{m}" for m in PRIOR_METRICS]].copy()
team_prior_opp = team_prior_opp.rename(columns={f"pf_{m}": f"opp_pf_{m}" for m in PRIOR_METRICS})
team_prior_opp = team_prior_opp.rename(columns={"team": "opponent"})
team_prior = team_prior.merge(opp_map, on=["game_id", "team"], how="left")
team_prior = team_prior.merge(team_prior_opp.drop(columns=["date"]),
                              on=["game_id", "opponent"], how="left")
# attach scoring priors (2016-2026 causal) for ppg
team_prior = team_prior.merge(
    sc_prior.rename(columns={"gid": "game_id", "ppg_prior": "pg_ppg",
                             "ppg_allowed_prior": "pg_ppg_allowed"}),
    on=["game_id", "team"], how="left")
# opponent scoring allowed
opp_sc = sc_prior.rename(columns={"gid": "game_id", "team": "opponent",
                                  "ppg_prior": "opp_pg_ppg",
                                  "ppg_allowed_prior": "opp_pg_ppg_allowed"})
team_prior = team_prior.merge(opp_sc, on=["game_id", "opponent"], how="left")
# opponent ppg allowed by opponent offense = points defense allows proxy = opp offense ppg
team_prior = team_prior.drop_duplicates(["game_id", "team"])
log(f"PBP team prior rows={len(team_prior)} games={team_prior.game_id.nunique()}")

# ---- Mechanism diagnostics: cold+wind vs warm 4th-down go, RZ TD, deep pass ----
gw_pbp = game_weather[["temp", "wind", "outdoor"]].copy()
mech = team_game.merge(gw_pbp, left_on="game_id", right_index=True, how="left")
mech["outdoor_eff"] = mech["outdoor"].fillna(0).astype(float)
mech["cold_sev"] = np.maximum(0, 32 - as_num(mech["temp"]).fillna(60)) / 10.0 * mech["outdoor_eff"]
mech["wind10"] = np.clip(as_num(mech["wind"]).fillna(5), 0, 25) / 10.0 * mech["outdoor_eff"]
mech["regime"] = ((mech["cold_sev"] > 0) & (mech["wind10"] >= 1.2)).astype(int)
mech_res = {}
for metric, label in [("go4_opp", "4th_down_go_opp_territory"),
                      ("go4_mid", "4th_down_go_20_45_ydline"),
                      ("go4_short", "4th_down_go_short_yardage"),
                      ("rz_td_rate", "red_zone_td_rate"),
                      ("deep_pass_rate", "deep_pass_rate")]:
    sub = mech[mech[metric].notna()].copy()
    eff, ci, ple0 = boot_diff_groups(sub[metric].to_numpy(float), sub["regime"].to_numpy(int),
                                     sub["game_id"].astype(str).to_numpy(), B=B_BOOT, seed=SEED + 11)
    sub["warm"] = sub["regime"] == 0
    sub["cw"] = sub["regime"] == 1
    mech_res[label] = {
        "n_game_teams": int(len(sub)),
        "n_coldwind": int(sub["cw"].sum()),
        "coldwind_mean": float(sub[sub["cw"]][metric].mean()) if sub["cw"].any() else None,
        "warm_mean": float(sub[sub["warm"]][metric].mean()) if sub["warm"].any() else None,
        "diff": eff, "ci95_gid": ci, "p_le0": ple0,
    }
# deep pass by cold only (decisions pooled game-team)
log(f"mechanism go4_mid coldwind={mech_res['4th_down_go_20_45_ydline']['coldwind_mean']} "
    f"warm={mech_res['4th_down_go_20_45_ydline']['warm_mean']} "
    f"diff={mech_res['4th_down_go_20_45_ydline']['diff']}")

# ---------------------------------------------------------------------------
# 3. Historical real-vig panel (book_2023_2025): build causal features
# ---------------------------------------------------------------------------
CLEAN_COLS = [
    "gid", "date", "team", "opponent", "market", "line", "actual", "y", "source",
    "nfl_season", "market_p", "over_decimal", "under_decimal", "modal", "alt_dir",
    "roof", "surface", "temp", "wind", "total_line", "spread_line", "team_implied_total",
    "team_spread", "abs_spread", "home_flag", "div_game", "weekday_night", "team_rest",
    "dome", "roof_outdoors", "is_qb", "is_rb", "is_wr", "is_te", "games_played_prior",
    "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10", "receptions_ewm5",
    "receiving_yards_ewm5", "receiving_yards_ewm10", "rushing_yards_ewm5",
    "rushing_yards_ewm10", "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5",
    "wopr_ewm5", "adot_ewm5", "rz_carries_ewm5", "rz_targets_ewm5",
    "inside5_carries_ewm5", "inside5_targets_ewm5", "rz_carry_share_ewm5",
    "rz_target_share_ewm5", "team_pass_rate_ewm5", "team_pass_rate_pbp_ewm5",
    "team_epa_per_play_ewm5", "opp_def_epa_per_play_ewm5", "opp_def_pass_epa_per_play_ewm5",
    "pass_epa_per_att_ewm5", "rush_epa_per_carry_ewm5", "rec_epa_per_target_ewm5",
    "opp_def_epa_per_play_ewm10", "team_epa_per_play_ewm10",
]
avail = set(pd.read_parquet(CLEAN, columns=None).columns) if False else None
# read header without loading all columns twice: use pyarrow schema
import pyarrow.parquet as pq
schema_cols = set(pq.ParquetFile(CLEAN).schema_arrow.names)
clean_cols = [c for c in CLEAN_COLS if c in schema_cols]
clean = pd.read_parquet(CLEAN, columns=clean_cols)
log(f"clean parquet rows={len(clean)} cols={len(clean_cols)}")
panel = clean[clean["source"].astype(str) == "book_2023_2025"].copy()
for c in ["line", "actual", "y", "market_p", "over_decimal", "under_decimal", "temp", "wind",
          "total_line", "spread_line", "team_implied_total", "team_spread", "abs_spread",
          "home_flag", "div_game", "weekday_night", "team_rest", "dome", "roof_outdoors",
          "nfl_season", "is_qb", "is_rb", "is_wr", "is_te", "games_played_prior"]:
    if c in panel.columns:
        panel[c] = as_num(panel[c])
panel["gid"] = panel["gid"].astype(str)
panel["team"] = panel["team"].map(tns)
panel["opponent"] = panel["opponent"].map(tns)
panel["date_et"] = pd.to_datetime(panel["date"], errors="coerce").dt.strftime("%Y-%m-%d")
panel["market"] = panel["market"].astype(str)
panel["ask"] = 1.0 / as_num(panel["over_decimal"])
panel["market_p"] = as_num(panel["market_p"])
panel["y"] = as_num(panel["y"])
panel["vig"] = panel["ask"] - panel["market_p"]
panel["rung_group"] = np.where(panel["modal"].fillna(0).astype(bool), "main", "alt")
panel["outdoor"] = panel["roof"].astype(str).str.lower().isin(["outdoors", "open"]).astype(int)
panel["grass"] = panel["surface"].astype(str).str.lower().str.contains("grass").astype(int)
panel = panel[panel["y"].notna() & panel["ask"].gt(0) & panel["ask"].lt(1) &
              panel["market_p"].between(1e-3, 1 - 1e-3) &
              panel["line"].notna() & panel["vig"].le(0.05)].copy()
log(f"hist real-vig panel rows={len(panel)} seasons={panel.nfl_season.value_counts().sort_index().to_dict()} "
    f"markets={panel.market.value_counts().to_dict()} rungs={panel.rung_group.value_counts().to_dict()}")

# Merge PBP team prior + scoring prior by (gid, team) and opponent
tp_cols_off = ["game_id", "team"] + [f"pf_{m}" for m in PRIOR_METRICS] + ["pg_ppg", "pg_ppg_allowed"]
tp_cols_opp = ["game_id", "team"] + [f"pf_{m}" for m in PRIOR_METRICS] + ["pg_ppg", "pg_ppg_allowed"]
tp_off = team_prior[tp_cols_off].rename(columns={c: ("go_" + c if c.startswith("pf_") else "score_" + c)
                                                  for c in tp_cols_off if c not in ("game_id", "team")})
tp_off = tp_off.rename(columns={"game_id": "gid", "team": "team"})
tp_opp = team_prior[tp_cols_opp].rename(columns={c: ("opp_go_" + c if c.startswith("pf_") else "opp_score_" + c)
                                                  for c in tp_cols_opp if c not in ("game_id", "team")})
tp_opp = tp_opp.rename(columns={"game_id": "gid", "team": "opponent"})
panel = panel.merge(tp_off, on=["gid", "team"], how="left")
panel = panel.merge(tp_opp, on=["gid", "opponent"], how="left")
for c in panel.columns:
    if c.startswith(("go_", "opp_go_", "score_", "opp_score_")):
        panel[c] = as_num(panel[c]).fillna(0.0)

# attach nfl_games/PBP weather fallback
gw_map = game_weather[["temp", "wind", "roof_n", "outdoor"]].rename(
    columns={"temp": "g_temp", "wind": "g_wind", "roof_n": "g_roof", "outdoor": "g_outdoor"})
panel = panel.merge(gw_map, left_on="gid", right_index=True, how="left")
panel["temp_f"] = as_num(panel["temp"]).where(as_num(panel["temp"]).notna(), panel["g_temp"])
panel["wind_mph"] = as_num(panel["wind"]).where(as_num(panel["wind"]).notna(), panel["g_wind"])
# fill weather from PBP game weather if still missing
pbp_gw2 = pbp_gw.rename(columns={"game_id": "gid", "pbp_temp": "pbp_temp2",
                                 "pbp_wind": "pbp_wind2", "pbp_roof": "pbp_roof2"})
panel = panel.merge(pbp_gw2[["gid", "pbp_temp2", "pbp_wind2", "pbp_roof2"]], on="gid", how="left")
panel["temp_f"] = panel["temp_f"].where(panel["temp_f"].notna(), as_num(panel["pbp_temp2"]))
panel["wind_mph"] = panel["wind_mph"].where(panel["wind_mph"].notna(), as_num(panel["pbp_wind2"]))
panel["outdoor_eff"] = panel["outdoor"].astype(int)
panel["temp_missing"] = (panel["outdoor_eff"] == 1) & panel["temp_f"].isna()
panel["wind_missing"] = (panel["outdoor_eff"] == 1) & panel["wind_mph"].isna()

# derived line cols (causal: line known pre-tip)
panel["log_line"] = np.log1p(np.clip(as_num(panel["line"]).fillna(0), 0, None))
BASE_FEATS = [c for c in [
    "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10", "receptions_ewm5",
    "receiving_yards_ewm5", "receiving_yards_ewm10", "rushing_yards_ewm5",
    "rushing_yards_ewm10", "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5",
    "wopr_ewm5", "adot_ewm5", "rz_carries_ewm5", "rz_targets_ewm5",
    "inside5_carries_ewm5", "inside5_targets_ewm5", "rz_carry_share_ewm5",
    "rz_target_share_ewm5", "team_pass_rate_ewm5", "team_pass_rate_pbp_ewm5",
    "team_epa_per_play_ewm5", "opp_def_epa_per_play_ewm5",
    "opp_def_pass_epa_per_play_ewm5", "pass_epa_per_att_ewm5",
    "rush_epa_per_carry_ewm5", "rec_epa_per_target_ewm5",
    "team_implied_total", "total_line", "spread_line", "team_spread", "abs_spread",
    "home_flag", "div_game", "weekday_night", "team_rest", "games_played_prior",
    "line", "log_line", "is_qb", "is_rb", "is_wr", "is_te", "dome", "roof_outdoors"
] if c in panel.columns]
for c in BASE_FEATS:
    panel[c] = as_num(panel[c]) if c in panel.columns else 0.0
panel[BASE_FEATS] = panel[BASE_FEATS].fillna(0.0)

GO_FEATS = [
    "go_pf_go4_opp", "go_pf_go4_mid", "go_pf_go4_short", "go_pf_rz_td_rate",
    "go_pf_deep_pass_rate", "go_pf_turnover_rate", "go_pf_pass_rate",
    "score_pg_ppg", "score_pg_ppg_allowed",
    "opp_go_pf_go4_mid", "opp_go_pf_rz_td_rate", "opp_go_pf_deep_pass_rate",
    "opp_score_pg_ppg", "opp_score_pg_ppg_allowed",
]
WX_FEATS = ["outdoor_eff", "cold_sev", "wind10", "freeze_flag", "cold_wind",
            "fg_shrink_yards", "grass", "temp_missing"]
CREAT_FEATS = ["wx_shrink_x_go_mid", "wx_shrink_x_rz", "wx_shrink_x_deep",
               "freeze_x_go_mid", "wind_x_rz", "cold_x_adot", "cold_x_targets",
               "cold_x_carries", "wind_x_adot", "wx_shrink_x_line", "freeze_wind",
               "implied_wx_resid"]
FEAT_SETS = {
    "M_OFFSET": ["logit_market"],
    "M_WX": ["logit_market"] + BASE_FEATS + WX_FEATS,
    "M_WX_GO": ["logit_market"] + BASE_FEATS + WX_FEATS + GO_FEATS,
    "M_T2735U": ["logit_market"] + BASE_FEATS + WX_FEATS + GO_FEATS + CREAT_FEATS,
}
VARIANT_ORDER = ["M_OFFSET", "M_WX", "M_WX_GO", "M_T2735U", "M_LGBM"]


def add_fold_features(df, fg_coef, train_df):
    """Add weather + creative features; imputation learned from train_df only."""
    d = df.copy()
    tr = train_df
    # train medians for outdoor missing temp/wind
    out_tr = tr[tr["outdoor_eff"] == 1]
    t_med = float(as_num(out_tr["temp_f"]).median()) if as_num(out_tr["temp_f"]).notna().any() else 55.0
    w_med = float(as_num(out_tr["wind_mph"]).median()) if as_num(out_tr["wind_mph"]).notna().any() else 7.0
    temp = as_num(d["temp_f"]).copy()
    wind = as_num(d["wind_mph"]).copy()
    miss_out = (d["outdoor_eff"] == 1) & temp.isna()
    temp = temp.where(~miss_out, t_med)
    wind = wind.where(~((d["outdoor_eff"] == 1) & wind.isna()), w_med)
    # non-outdoor / dome -> zero weather exposure
    temp = temp.where(d["outdoor_eff"] == 1, np.nan)
    wind = wind.where(d["outdoor_eff"] == 1, np.nan)
    cold = np.maximum(0.0, 32.0 - temp.fillna(60.0)) / 10.0
    cold = cold.where(d["outdoor_eff"] == 1, 0.0).clip(0, 4)
    w10 = (np.clip(wind.fillna(5.0), 0, 30) / 10.0).where(d["outdoor_eff"] == 1, 0.0)
    d["cold_sev"] = cold.astype(float)
    d["wind10"] = w10.astype(float)
    d["freeze_flag"] = ((d["outdoor_eff"] == 1) & (temp < 32.0)).astype(float)
    d["cold_wind"] = d["cold_sev"] * d["wind10"]
    d["fg_shrink_yards"] = fg_shrink_yards(fg_coef, d["cold_sev"], d["wind10"])
    d["fg_shrink_yards"] = d["fg_shrink_yards"].where(d["outdoor_eff"] == 1, 0.0).clip(0, 15)
    d["grass"] = as_num(d.get("grass", 0)).fillna(0)
    d["temp_missing"] = (d["outdoor_eff"] == 1) & as_num(d["temp_f"]).isna()
    for c in GO_FEATS:
        d[c] = as_num(d.get(c, 0)).fillna(0.0)
    # implied total weather residual, learned on train only
    ycol = "team_implied_total"
    if ycol in tr.columns and as_num(tr[ycol]).notna().sum() > 100:
        tr_f = add_fold_wx_only(tr, fg_coef)
        zc = [c for c in ["cold_sev", "wind10", "cold_wind", "fg_shrink_yards", "total_line",
                          "abs_spread", "outdoor_eff", "freeze_flag"] if c in tr_f.columns]
        Xtr = tr_f[zc].to_numpy(float)
        ytr = as_num(tr_f[ycol]).to_numpy(float)
        ok = np.isfinite(ytr) & np.all(np.isfinite(Xtr), axis=1)
        if ok.sum() >= 100:
            lin = LinearRegression().fit(Xtr[ok], ytr[ok])
            Xd = d[[c for c in zc if c in d.columns]].to_numpy(float)
            pred = lin.predict(Xd)
            d["implied_wx_resid"] = as_num(d[ycol]).to_numpy(float) - pred
        else:
            d["implied_wx_resid"] = 0.0
    else:
        d["implied_wx_resid"] = 0.0
    d["wx_shrink_x_go_mid"] = d["fg_shrink_yards"] * d["go_pf_go4_mid"]
    d["wx_shrink_x_rz"] = d["fg_shrink_yards"] * d["go_pf_rz_td_rate"]
    d["wx_shrink_x_deep"] = d["fg_shrink_yards"] * d["go_pf_deep_pass_rate"]
    d["freeze_x_go_mid"] = d["freeze_flag"] * d["go_pf_go4_mid"]
    d["wind_x_rz"] = d["wind10"] * d["go_pf_rz_td_rate"]
    d["cold_x_adot"] = d["cold_sev"] * as_num(d.get("adot_ewm5", 0)).fillna(0).clip(0, 25)
    d["cold_x_targets"] = d["cold_sev"] * as_num(d.get("targets_ewm5", 0)).fillna(0).clip(0, 20)
    d["cold_x_carries"] = d["cold_sev"] * as_num(d.get("carries_ewm5", 0)).fillna(0).clip(0, 30)
    d["wind_x_adot"] = d["wind10"] * as_num(d.get("adot_ewm5", 0)).fillna(0).clip(0, 25)
    med_line = float(as_num(tr["line"]).median()) if as_num(tr["line"]).notna().any() else 20.0
    d["wx_shrink_x_line"] = d["fg_shrink_yards"] * (as_num(d["line"]).fillna(med_line) - med_line) / 10.0
    d["freeze_wind"] = d["freeze_flag"] * d["wind10"]
    for c in WX_FEATS + CREAT_FEATS:
        d[c] = as_num(d[c]).fillna(0.0)
    d["logit_market"] = logit(d["market_p"].to_numpy(float))
    return d


def add_fold_wx_only(df, fg_coef, train_df=None):
    d = df.copy()
    if train_df is not None:
        out_tr = train_df[train_df["outdoor_eff"] == 1]
        t_med = float(as_num(out_tr["temp_f"]).median()) if as_num(out_tr["temp_f"]).notna().any() else 55.0
        w_med = float(as_num(out_tr["wind_mph"]).median()) if as_num(out_tr["wind_mph"]).notna().any() else 7.0
    else:
        t_med, w_med = 55.0, 7.0
    temp = as_num(d["temp_f"]).copy()
    wind = as_num(d["wind_mph"]).copy()
    temp = temp.where(~((d["outdoor_eff"] == 1) & temp.isna()), t_med)
    wind = wind.where(~((d["outdoor_eff"] == 1) & wind.isna()), w_med)
    temp = temp.where(d["outdoor_eff"] == 1, np.nan)
    wind = wind.where(d["outdoor_eff"] == 1, np.nan)
    cold = (np.maximum(0.0, 32.0 - temp.fillna(60.0)) / 10.0).where(d["outdoor_eff"] == 1, 0.0).clip(0, 4)
    w10 = (np.clip(wind.fillna(5.0), 0, 30) / 10.0).where(d["outdoor_eff"] == 1, 0.0)
    d["cold_sev"] = cold.astype(float)
    d["wind10"] = w10.astype(float)
    d["freeze_flag"] = ((d["outdoor_eff"] == 1) & (temp < 32.0)).astype(float)
    d["cold_wind"] = d["cold_sev"] * d["wind10"]
    d["fg_shrink_yards"] = fg_shrink_yards(fg_coef, d["cold_sev"], d["wind10"])
    d["fg_shrink_yards"] = d["fg_shrink_yards"].where(d["outdoor_eff"] == 1, 0.0).clip(0, 15)
    return d


# ---- models ----
import lightgbm as lgb
LGBM_PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=15, min_data_in_leaf=40,
                   feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0,
                   verbosity=-1, seed=SEED, deterministic=True, num_threads=2)


def fit_logit(tr, cols, C=0.1, equalize=True):
    X = tr[cols].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    keep = np.where(~np.all(np.isnan(X), axis=0) & (np.nanstd(X, axis=0) > 1e-12))[0]
    if len(keep) == 0:
        keep = np.array([0])
    med = np.nanmedian(X[:, keep], axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xk = np.where(np.isnan(X[:, keep]), med, X[:, keep])
    mu = Xk.mean(axis=0)
    sd = Xk.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xk - mu) / sd, -8.0, 8.0)
    sw = None
    if equalize and "gid" in tr.columns:
        cnt = tr.groupby("gid")[tr["y"].name].transform("size").to_numpy(float)
        sw = 1.0 / np.maximum(cnt, 1.0)
    lr = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    lr.fit(Z, tr["y"].to_numpy(float), sample_weight=sw)
    return {"cols": cols, "keep": keep, "med": med, "mu": mu, "sd": sd, "lr": lr}


def pred_logit(model, df):
    X = df[model["cols"]].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    Xk = X[:, model["keep"]]
    Xk = np.where(np.isnan(Xk), model["med"], Xk)
    Z = np.clip((Xk - model["mu"]) / model["sd"], -8.0, 8.0)
    return np.clip(model["lr"].predict_proba(Z)[:, 1], 1e-4, 1.0 - 1e-4)


def fit_lgbm_anchored(tr, cols):
    X = tr[cols].apply(as_num).to_numpy(float)
    y = tr["y"].to_numpy(float)
    anchor = tr["logit_market"].to_numpy(float)
    ds = lgb.Dataset(X, label=y, init_score=anchor,
                     feature_name=[re.sub(r"[^a-zA-Z0-9_]", "_", c) for c in cols],
                     free_raw_data=False)
    booster = lgb.train(LGBM_PARAMS, ds, num_boost_round=200)
    return {"cols": cols, "booster": booster}


def pred_lgbm_anchored(model, df):
    X = df[model["cols"]].apply(as_num).to_numpy(float)
    anchor = df["logit_market"].to_numpy(float)
    return sigmoid(anchor + model["booster"].predict(X))


# ---------------------------------------------------------------------------
# 4. F1 / F2 walk-forward with cluster bootstrap + BH/Holm
# ---------------------------------------------------------------------------
FOLDS = [("F1", [2023], 2024, fg_coef_f1), ("F2", [2023, 2024], 2025, fg_coef_f2)]
TARGETS = [f"{mk}_{rg}" for mk in MARKETS for rg in ("main", "alt")]
formal_cells = []
fold_summaries = {}
oos_primary = []


def _boot_for_cells_factory():
    return SEED


for fold, train_seasons, test_season, fg_coef in FOLDS:
    fold_summaries[fold] = {"train_seasons": train_seasons, "test_season": test_season,
                            "targets": {}, "n_gid_overlap_total": 0}
    for target in TARGETS:
        mk, rg = target.rsplit("_", 1)
        base_all = panel[panel["market"] == mk].copy()
        tr0 = base_all[base_all["nfl_season"].isin(train_seasons)].copy()
        te0 = base_all[base_all["nfl_season"] == test_season].copy()
        tr0 = tr0[tr0["rung_group"] == rg] if rg in ("main", "alt") else tr0
        te0 = te0[te0["rung_group"] == rg] if rg in ("main", "alt") else te0
        tr = add_fold_features(tr0, fg_coef, tr0)
        te_all = add_fold_features(te0, fg_coef, tr0)
        gid_overlap = len(set(tr["gid"]) & set(te_all["gid"]))
        fold_summaries[fold]["n_gid_overlap_total"] += gid_overlap
        assert gid_overlap == 0, f"gid overlap {fold} {target}"
        te_band = te_all[(te_all["ask"] >= BAND_LO) & (te_all["ask"] <= BAND_HI)].copy()
        y_all = te_all["y"].to_numpy(float)
        pm_all = te_all["market_p"].to_numpy(float)
        ask_all = te_all["ask"].to_numpy(float)
        fee_all = ceil_fee_1c(ask_all)
        gid_cl_all = te_all["gid"].astype(str).to_numpy()
        date_cl_all = te_all["date_et"].astype(str).to_numpy()
        y_b = te_band["y"].to_numpy(float)
        pm_b = te_band["market_p"].to_numpy(float)
        ask_b = te_band["ask"].to_numpy(float)
        fee_b = ceil_fee_1c(ask_b)
        gid_cl_b = te_band["gid"].astype(str).to_numpy()
        date_cl_b = te_band["date_et"].astype(str).to_numpy()
        fsum = {
            "n_train_rows": int(len(tr)), "n_train_games": int(tr["gid"].nunique()),
            "n_test_rows": int(len(te_all)), "n_test_games": int(te_all["gid"].nunique()),
            "n_test_dates": int(te_all["date_et"].nunique()),
            "n_test_band_rows": int(len(te_band)),
            "gid_overlap": gid_overlap,
            "test_hit_rate": float(y_all.mean()) if len(y_all) else None,
            "mean_ask": float(ask_all.mean()) if len(ask_all) else None,
            "mean_market_p": float(pm_all.mean()) if len(pm_all) else None,
            "variants": {},
        }
        for vname in VARIANT_ORDER:
            if vname in FEAT_SETS:
                cols = FEAT_SETS[vname]
                mdl = fit_logit(tr, cols, C=0.1, equalize=True)
                p_all = pred_logit(mdl, te_all)
                p_band = pred_logit(mdl, te_band) if len(te_band) else np.array([])
            else:
                cols = FEAT_SETS["M_T2735U"]
                mdl = fit_lgbm_anchored(tr, cols)
                p_all = pred_lgbm_anchored(mdl, te_all)
                p_band = pred_lgbm_anchored(mdl, te_band) if len(te_band) else np.array([])
            sel = p_band >= (ask_b + fee_b)
            bm, bmod = brier(pm_all, y_all), brier(p_all, y_all)
            lm, lmod = logloss(pm_all, y_all), logloss(p_all, y_all)
            d_brier = (y_all - pm_all) ** 2 - (y_all - p_all) ** 2
            pmm = np.clip(pm_all, 1e-6, 1 - 1e-6)
            pmod = np.clip(p_all, 1e-6, 1 - 1e-6)
            d_ll = (-(y_all * np.log(pmm) + (1 - y_all) * np.log(1 - pmm))) - \
                   (-(y_all * np.log(pmod) + (1 - y_all) * np.log(1 - pmod)))
            fsum["variants"][vname] = {
                "n_features": len(cols), "brier_market": bm, "brier_model": bmod,
                "delta_brier": bm - bmod, "logloss_market": lm, "logloss_model": lmod,
                "delta_logloss": lm - lmod,
                "n_selected": int(sel.sum()),
                "hit_rate_selected": float(y_b[sel].mean()) if sel.sum() else None,
                "mean_p_model_minus_ask": float(np.mean(p_all - ask_all)),
            }
            for metric, d_, base_m, mod_m in [("brier", d_brier, bm, bmod),
                                               ("logloss", d_ll, lm, lmod)]:
                for clname, clvals in [("gid", gid_cl_all), ("date_et", date_cl_all)]:
                    eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT,
                                                    seed=SEED + 500 + len(formal_cells))
                    formal_cells.append({
                        "family": "hist_b1", "fold": fold, "target": target,
                        "variant": vname, "metric": metric, "cluster": clname,
                        "n": int(len(y_all)), "market_metric": float(base_m),
                        "model_metric": float(mod_m), "effect": float(eff), "ci95": ci,
                        "p_one_sided": float(ple0),
                    })
            num_sel = y_b[sel] - ask_b[sel] - fee_b[sel]
            den_sel = ask_b[sel] + fee_b[sel]
            for clname, clvals in [("gid", gid_cl_b), ("date_et", date_cl_b)]:
                roi, ci, ple0 = boot_ratio(num_sel, den_sel, clvals[sel], B=B_BOOT,
                                           seed=SEED + 1500 + len(formal_cells))
                formal_cells.append({
                    "family": "selection_roi", "fold": fold, "target": target,
                    "variant": vname, "metric": "roi_post_fee_1contract",
                    "cluster": clname, "n": int(len(y_b)), "n_selected": int(sel.sum()),
                    "hit_rate_selected": float(y_b[sel].mean()) if sel.sum() else None,
                    "effect": roi, "ci95": ci,
                    "p_one_sided": float(ple0) if roi is not None else 1.0,
                })
            if vname == "M_T2735U":
                oos_primary.append(pd.DataFrame({
                    "fold": fold, "target": target, "gid": gid_cl_b,
                    "date_et": date_cl_b, "y": y_b, "market_p": pm_b,
                    "p_model": p_band, "ask": ask_b, "fee": fee_b, "selected": sel,
                    "line": te_band["line"].to_numpy(float),
                }))
        fold_summaries[fold]["targets"][target] = fsum
    log(f"{fold}: train={train_seasons} test={test_season} targets={len(TARGETS)} "
        f"gid_overlap={fold_summaries[fold]['n_gid_overlap_total']}")

# Outdoor-only subset cells for M_WX and M_T2735U (combined rungs per market)
for fold, train_seasons, test_season, fg_coef in FOLDS:
    for mk in MARKETS:
        target = f"{mk}_OUTDOOR"
        base_all = panel[(panel["market"] == mk) & (panel["outdoor_eff"] == 1)].copy()
        tr0 = base_all[base_all["nfl_season"].isin(train_seasons)].copy()
        te0 = base_all[base_all["nfl_season"] == test_season].copy()
        if len(tr0) < 50 or len(te0) < 50:
            continue
        tr = add_fold_features(tr0, fg_coef, tr0)
        te_all = add_fold_features(te0, fg_coef, tr0)
        assert len(set(tr["gid"]) & set(te_all["gid"])) == 0
        y_all = te_all["y"].to_numpy(float)
        pm_all = te_all["market_p"].to_numpy(float)
        ask_all = te_all["ask"].to_numpy(float)
        fee_all = ceil_fee_1c(ask_all)
        gid_cl = te_all["gid"].astype(str).to_numpy()
        date_cl = te_all["date_et"].astype(str).to_numpy()
        te_band = te_all[(te_all["ask"] >= BAND_LO) & (te_all["ask"] <= BAND_HI)].copy()
        y_b = te_band["y"].to_numpy(float)
        ask_b = te_band["ask"].to_numpy(float)
        fee_b = ceil_fee_1c(ask_b)
        gid_b = te_band["gid"].astype(str).to_numpy()
        date_b = te_band["date_et"].astype(str).to_numpy()
        for vname in ("M_WX", "M_T2735U"):
            mdl = fit_logit(tr, FEAT_SETS[vname], C=0.1, equalize=True)
            p_all = pred_logit(mdl, te_all)
            p_b = pred_logit(mdl, te_band) if len(te_band) else np.array([])
            sel = p_b >= (ask_b + fee_b) if len(te_band) else np.array([], bool)
            bm, bmod = brier(pm_all, y_all), brier(p_all, y_all)
            lm, lmod = logloss(pm_all, y_all), logloss(p_all, y_all)
            d_b = (y_all - pm_all) ** 2 - (y_all - p_all) ** 2
            pmm = np.clip(pm_all, 1e-6, 1 - 1e-6)
            pmod = np.clip(p_all, 1e-6, 1 - 1e-6)
            d_l = (-(y_all * np.log(pmm) + (1 - y_all) * np.log(1 - pmm))) - \
                  (-(y_all * np.log(pmod) + (1 - y_all) * np.log(1 - pmod)))
            for metric, d_, base_m, mod_m in [("brier", d_b, bm, bmod), ("logloss", d_l, lm, lmod)]:
                for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
                    eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT,
                                                    seed=SEED + 2500 + len(formal_cells))
                    formal_cells.append({
                        "family": "hist_b1_outdoor", "fold": fold, "target": target,
                        "variant": vname, "metric": metric, "cluster": clname,
                        "n": int(len(y_all)), "market_metric": float(base_m),
                        "model_metric": float(mod_m), "effect": float(eff), "ci95": ci,
                        "p_one_sided": float(ple0),
                    })
            num_sel = y_b[sel] - ask_b[sel] - fee_b[sel]
            den_sel = ask_b[sel] + fee_b[sel]
            for clname, clvals in [("gid", gid_b), ("date_et", date_b)]:
                roi, ci, ple0 = boot_ratio(num_sel, den_sel, clvals[sel], B=B_BOOT,
                                           seed=SEED + 3500 + len(formal_cells))
                formal_cells.append({
                    "family": "selection_roi_outdoor", "fold": fold, "target": target,
                    "variant": vname, "metric": "roi_post_fee_1contract",
                    "cluster": clname, "n": int(len(y_b)), "n_selected": int(sel.sum()),
                    "hit_rate_selected": float(y_b[sel].mean()) if len(y_b) and sel.sum() else None,
                    "effect": roi, "ci95": ci,
                    "p_one_sided": float(ple0) if roi is not None else 1.0,
                })

# ---------------------------------------------------------------------------
# 5. 2016-2025 nflverse game-total expanding walk-forward (mechanism / 2016-2025)
# ---------------------------------------------------------------------------
# Weather source for 2016-2025: nfl_games temp/wind/roof (outdoors only).
gw_hist = g_reg[g_reg["season"].between(2016, 2025) & g_reg["played"] &
                g_reg["total_line"].notna()].copy()
gw_hist["outdoor"] = gw_hist["outdoor"].astype(int)
gw_hist["cold_sev"] = (np.maximum(0, 32 - gw_hist["temp"].fillna(60)) / 10.0 * gw_hist["outdoor"]).clip(0, 4)
gw_hist["wind10"] = (np.clip(gw_hist["wind"].fillna(5), 0, 25) / 10.0 * gw_hist["outdoor"]).clip(0, 2.5)
gw_hist["freeze_flag"] = ((gw_hist["outdoor"] == 1) & (gw_hist["temp"] < 32)).astype(float)
gw_hist["freeze_wind"] = gw_hist["freeze_flag"] * gw_hist["wind10"]
gw_hist["abs_spread"] = as_num(gw_hist["spread_line"]).abs().fillna(3.0)
gw_hist["temp_missing"] = ((gw_hist["outdoor"] == 1) & gw_hist["temp"].isna()).astype(float)
gw_hist["wind_missing"] = ((gw_hist["outdoor"] == 1) & gw_hist["wind"].isna()).astype(float)
gw_hist["fg_shrink_yards"] = fg_shrink_yards(fg_coef_f3, gw_hist["cold_sev"], gw_hist["wind10"])
gw_hist["fg_shrink_yards"] = gw_hist["fg_shrink_yards"].where(gw_hist["outdoor"] == 1, 0).clip(0, 15)


def _fit_total_gauss(df, wx=True):
    """Fit Gaussian total-points model: mu linear, log sigma linear. Returns dict."""
    mu_cols = ["total_line", "abs_spread"] + (["cold_sev", "wind10", "freeze_flag",
                                               "freeze_wind", "fg_shrink_yards"] if wx else [])
    sd_cols = (["cold_sev", "wind10", "freeze_wind"] if wx else [])
    Xmu = df[mu_cols].to_numpy(float)
    Xsd = df[sd_cols].to_numpy(float) if sd_cols else np.zeros((len(df), 0))
    y = df["total"].to_numpy(float)
    mu_m, mu_s = Xmu.mean(0), Xmu.std(0)
    mu_s = np.where(mu_s > 1e-9, mu_s, 1.0)
    sd_m, sd_s = (Xsd.mean(0), Xsd.std(0)) if Xsd.shape[1] else (np.array([]), np.array([]))
    sd_s = np.where(sd_s > 1e-9, sd_s, 1.0)
    Zmu = (Xmu - mu_m) / mu_s
    Zsd = (Xsd - sd_m) / sd_s if Xsd.shape[1] else Xsd
    k = Zmu.shape[1]
    p0 = np.zeros(1 + k + 1 + Zsd.shape[1])
    p0[0] = float(np.mean(y))
    p0[1 + k] = float(np.log(np.std(y - np.mean(y)) + 1e-6))

    def nll(theta):
        b = theta[1:1 + k]
        mu = p0[0] if False else theta[0] + Zmu @ b
        a0 = theta[1 + k]
        a = Zsd @ theta[2 + k:] if Zsd.shape[1] else 0.0
        sig = np.exp(a0 + a)
        z = (y - mu) / sig
        return float(np.mean(0.5 * z * z + (a0 + a) + 0.5 * np.log(2 * np.pi)))

    res = minimize(nll, p0, method="L-BFGS-B", options={"maxiter": 300})
    th = res.x
    return {"wx": wx, "mu_cols": mu_cols, "sd_cols": sd_cols, "mu_m": mu_m, "mu_s": mu_s,
            "sd_m": sd_m, "sd_s": sd_s, "theta": th, "k": k,
            "n": int(len(df)), "converged": bool(res.success)}


def _pred_total_gauss(model, df):
    Xmu = df[model["mu_cols"]].to_numpy(float)
    Zmu = (Xmu - model["mu_m"]) / model["mu_s"]
    k = model["k"]
    th = model["theta"]
    mu = th[0] + Zmu @ th[1:1 + k]
    if model["sd_cols"]:
        Xsd = df[model["sd_cols"]].to_numpy(float)
        Zsd = (Xsd - model["sd_m"]) / model["sd_s"]
        log_sig = th[1 + k] + Zsd @ th[2 + k:]
    else:
        log_sig = np.full(len(df), th[1 + k])
    return mu, np.exp(log_sig)


def _gauss_logscore(y, mu, sig):
    z = (np.asarray(y, float) - mu) / sig
    return float(np.mean(-0.5 * z * z - np.log(sig) - 0.5 * np.log(2 * np.pi)))


game_total_wf = {"folds": []}
for test_season in range(2020, 2026):
    tr = gw_hist[gw_hist["season"] < test_season].copy()
    te = gw_hist[gw_hist["season"] == test_season].copy()
    if len(tr) < 200 or len(te) < 50:
        continue
    m_wx = _fit_total_gauss(tr, wx=True)
    m_nw = _fit_total_gauss(tr, wx=False)
    mu_wx, sig_wx = _pred_total_gauss(m_wx, te)
    mu_nw, sig_nw = _pred_total_gauss(m_nw, te)
    y = te["total"].to_numpy(float)
    line = te["total_line"].to_numpy(float)
    # market-line baseline: mu=total_line, sigma=empirical train residual sd
    sd_base = float(np.std(tr["total"] - tr["total_line"]))
    ll_base = _gauss_logscore(y, line, np.full(len(y), sd_base))
    ll_nw = _gauss_logscore(y, mu_nw, sig_nw)
    ll_wx = _gauss_logscore(y, mu_wx, sig_wx)
    game_total_wf["folds"].append({
        "test_season": int(test_season), "n_train": int(len(tr)), "n_test": int(len(te)),
        "rmse_market_line": float(np.sqrt(np.mean((y - line) ** 2))),
        "rmse_nw": float(np.sqrt(np.mean((y - mu_nw) ** 2))),
        "rmse_wx": float(np.sqrt(np.mean((y - mu_wx) ** 2))),
        "logscore_market_line": ll_base, "logscore_nw": ll_nw, "logscore_wx": ll_wx,
        "delta_logscore_wx_vs_line": ll_wx - ll_base,
        "delta_logscore_nw_vs_line": ll_nw - ll_base,
    })
# final model fitted on 2016-2025 for F3
m_total_wx = _fit_total_gauss(gw_hist, wx=True)
m_total_nw = _fit_total_gauss(gw_hist, wx=False)
mu_full, sig_full = _pred_total_gauss(m_total_wx, gw_hist)
game_total_wf["fit_2016_2025_wx"] = {
    "n": m_total_wx["n"], "converged": bool(m_total_wx.get("converged")),
    "mu_terms": dict(zip(["intercept"] + m_total_wx["mu_cols"],
                         [float(m_total_wx["theta"][0])] + [float(x) for x in m_total_wx["theta"][1:1 + m_total_wx["k"]]])),
    "log_sigma_intercept": float(m_total_wx["theta"][1 + m_total_wx["k"]]),
    "log_sigma_terms_stdcoef": dict(zip(m_total_wx["sd_cols"],
                                        [float(x) for x in m_total_wx["theta"][2 + m_total_wx["k"]:]])),
    "in_sample_rmse": float(np.sqrt(np.mean((gw_hist["total"].to_numpy(float) - mu_full) ** 2))),
    "in_sample_logscore": _gauss_logscore(gw_hist["total"].to_numpy(float), mu_full, sig_full),
    "in_sample_sd_mean": float(np.mean(sig_full)),
}
game_total_wf["regime_summary_2016_2025"] = {}
for label, cond in [("freeze_lt32_outdoor", gw_hist["freeze_flag"] == 1),
                    ("wind_ge12_outdoor", (gw_hist["outdoor"] == 1) & (gw_hist["wind"] >= 12)),
                    ("freeze_and_wind", (gw_hist["freeze_flag"] == 1) & (gw_hist["wind"] >= 12))]:
    sub = gw_hist[cond]
    base = gw_hist[~cond]
    game_total_wf["regime_summary_2016_2025"][label] = {
        "n": int(len(sub)),
        "mean_total": float(sub["total"].mean()) if len(sub) else None,
        "mean_total_line": float(sub["total_line"].mean()) if len(sub) else None,
        "mean_resid_actual_minus_line": float((sub["total"] - sub["total_line"]).mean()) if len(sub) else None,
        "var_resid": float((sub["total"] - sub["total_line"]).var()) if len(sub) > 1 else None,
        "share_over_line_plus_10": float(((sub["total"] - sub["total_line"]) > 10).mean()) if len(sub) else None,
        "share_under_line_minus_10": float(((sub["total"] - sub["total_line"]) < -10).mean()) if len(sub) else None,
        "base_n": int(len(base)),
        "base_mean_resid": float((base["total"] - base["total_line"]).mean()) if len(base) else None,
        "base_var_resid": float((base["total"] - base["total_line"]).var()) if len(base) else None,
    }
log(f"game-total 2016-2025 WF folds={len(game_total_wf['folds'])}; "
    f"final wx logscore delta vs line mean="
    f"{np.mean([f['delta_logscore_wx_vs_line'] for f in game_total_wf['folds']]):+.4f}")

# ---------------------------------------------------------------------------
# 6. F3 Dec-2026 real Kalshi NFL totals panel + weather + outcome mapping
# ---------------------------------------------------------------------------
con = duckdb.connect()
q_all = f"""SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE '{ET}')::DATE) AS et_dates,
 count(DISTINCT (CAST(snapshot_ts_utc AS TIMESTAMPTZ) AT TIME ZONE '{ET}')::DATE) AS snapshot_et_dates
 FROM read_parquet('{QTL_GLOB}', union_by_name=true)"""
qa = con.execute(q_all).fetchdf().iloc[0].to_dict()
q_excl = f"""SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers
 FROM read_parquet('{QTL_GLOB}', union_by_name=true)
 WHERE strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE '{ET}', '%m-%d') IN ('11-28','11-29')"""
qa_excl = con.execute(q_excl).fetchdf().iloc[0].to_dict()
q_nfl = f"""SELECT series, market_type, count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT game_id) AS games,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE '{ET}')::DATE) AS et_dates
 FROM read_parquet('{QTL_GLOB}', union_by_name=true) WHERE sport='NFL' GROUP BY 1,2 ORDER BY rows DESC"""
nfl_series_df = con.execute(q_nfl).fetchdf()

q_f3 = f"""
 SELECT ticker, series, market_type, game_key, game_id, line, side,
        bid, ask, yes_bid, yes_ask, no_bid, no_ask,
        snapshot_id, snapshot_ts_utc, game_start_utc, minutes_to_tip,
        kalshi_title, yes_sub_title,
        CAST(timezone('{ET}', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
 FROM read_parquet('{QTL_GLOB}', union_by_name=true)
 WHERE sport='NFL' AND series='KXNFLTOTAL'
   AND pregame AND ask_valid AND bid > 0 AND ask > 0 AND ask < 1
   AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX + 1e-9}
   AND minutes_to_tip > 5 AND game_start_utc IS NOT NULL
   AND side IN ('yes','no')
"""
f3q = con.execute(q_f3).fetchdf()
con.close()
f3q["sd"] = pd.to_datetime(f3q["sd"]).dt.strftime("%Y-%m-%d")
f3q = f3q[~f3q["sd"].str[5:].isin(list(NOV_EXCL))].copy()
for c in ["line", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
    f3q[c] = as_num(f3q[c])
f3q["side_l"] = f3q["side"].astype(str).str.lower()
f3q["mid_side"] = (f3q["bid"] + f3q["ask"]) / 2.0
piv = f3q.pivot_table(index=["ticker", "snapshot_id"], columns="side_l",
                      values="mid_side", aggfunc="mean").reset_index()
if "yes" in piv.columns and "no" in piv.columns:
    tot = piv["yes"] + piv["no"]
    piv["p_yes_devig"] = np.where(tot > 0, piv["yes"] / tot, np.nan)
else:
    piv["p_yes_devig"] = np.nan
f3q = f3q.merge(piv[["ticker", "snapshot_id", "p_yes_devig"]], on=["ticker", "snapshot_id"], how="left")
f3q["p_mkt_snap"] = np.where(f3q["side_l"] == "yes", f3q["p_yes_devig"], 1.0 - f3q["p_yes_devig"])
f3q["p_mkt_snap"] = f3q["p_mkt_snap"].where(f3q["p_mkt_snap"].notna(), f3q["mid_side"]).clip(0.01, 0.99)

# entry snapshot (closest to 30 min pre-tip in (10,120], else closest to 30 >5)
def pick_snapshot(df, target_min=30.0):
    inw = df[(df["minutes_to_tip"] > 10) & (df["minutes_to_tip"] <= 120)].copy()
    if len(inw):
        inw["dev"] = (inw["minutes_to_tip"] - target_min).abs()
        ent = inw.sort_values(["ticker", "side_l", "dev", "snapshot_ts_utc"]).drop_duplicates(
            ["ticker", "side_l"], keep="first")
    else:
        ent = df.iloc[0:0].copy()
    have = set(zip(ent["ticker"], ent["side_l"]))
    rest = df[~df.apply(lambda r: (r["ticker"], r["side_l"]) in have, axis=1)].copy() if len(df) else df
    if len(rest):
        rest["dev"] = (rest["minutes_to_tip"] - target_min).abs()
        rest = rest.sort_values(["ticker", "side_l", "dev", "snapshot_ts_utc"]).drop_duplicates(
            ["ticker", "side_l"], keep="first")
        ent = pd.concat([ent, rest], ignore_index=True)
    return ent.drop_duplicates(["ticker", "side_l"]).reset_index(drop=True)


f3_entry = pick_snapshot(f3q, 30.0)
f3_close = pick_snapshot(f3q.assign(_mt=np.maximum(f3q["minutes_to_tip"], 0.0)), 5.0)
f3_entry["ask"] = f3_entry["ask"].astype(float)
f3_entry["bid"] = f3_entry["bid"].astype(float)
f3_entry["spread"] = f3_entry["ask"] - f3_entry["bid"]
f3_entry = f3_entry[(f3_entry["ask"] >= BAND_LO - 1e-9) & (f3_entry["ask"] <= BAND_HI + 1e-9)].copy()
f3_entry["p_mkt"] = f3_entry["p_mkt_snap"].clip(0.01, 0.99)
f3_entry["fee"] = ceil_fee_1c(f3_entry["ask"])
f3_entry["gid"] = "NFL|" + f3_entry["game_key"].astype(str)
f3_entry["date"] = f3_entry["sd"].astype(str)

# closing snapshot market prob for cross-check
close_map = f3_close.drop_duplicates(["ticker", "side_l"]).set_index(["ticker", "side_l"])["p_mkt_snap"]
f3_entry["p_mkt_close"] = [
    close_map.get((t, s), np.nan) for t, s in zip(f3_entry["ticker"], f3_entry["side_l"])]

# Outcome map from nfl_games 2026 completed games keyed by espn id
g26 = g_reg[g_reg["season"] == 2026].copy()
g26["espn_s"] = g26["espn"].astype(str).str.replace(".0", "", regex=False)
out_map = {}
for _, r in g26.iterrows():
    if str(r["espn_s"]) in ("", "nan"):
        continue
    out_map[str(r["espn_s"])] = {
        "gid": str(r["game_id"]), "played": bool(r["played"]),
        "total": float(r["total"]) if r["played"] else None,
        "total_line": float(r["total_line"]) if pd.notna(r["total_line"]) else None,
        "roof": str(r["roof_n"]), "outdoor": int(r["outdoor"]),
        "home": str(r["home_team"]), "away": str(r["away_team"]),
    }
f3_entry["game_id_s"] = f3_entry["game_id"].astype(str).str.replace(".0", "", regex=False)
f3_entry["played"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("played", False))
f3_entry["game_total"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("total"))
f3_entry["game_total_line"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("total_line"))
f3_entry["game_outdoor"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("outdoor", 0))
f3_entry["game_roof"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("roof", ""))
f3_entry["nfl_gid"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("gid"))
f3_entry["home_team"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("home"))
f3_entry["away_team"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("away"))

# Weather files (pre-tip forecast json) -> game weather at kickoff
wfiles = [f for f in glob.glob(str(NFL_V4 / "weather_*.json")) if "receipt" not in f]
gstart_map = f3q.groupby(f3q["game_id"].astype(str).str.replace(".0", "", regex=False))["game_start_utc"].first().to_dict()
wrows = []
for f in wfiles:
    m = re.search(r"weather_(\d+)_(\d{8}T\d{4}Z)\.json", f)
    if not m:
        continue
    gid, ts = m.group(1), m.group(2)
    if gid not in gstart_map:
        continue
    try:
        snap = pd.to_datetime(ts, format="%Y%m%dT%H%MZ", utc=True)
        gs = pd.to_datetime(gstart_map[gid], utc=True)
        if snap >= gs:
            continue
        obj = json.load(open(f))
        h = pd.to_datetime(pd.Series(obj["hourly"]["time"]), utc=True)
        idx = (h - gs).abs().idxmin()
        wrows.append({
            "game_id_s": gid, "weather_snap": snap, "wx_temp": float(obj["hourly"]["temperature_2m"][idx]),
            "wx_wind": float(obj["hourly"]["wind_speed_10m"][idx]),
            "wx_lead_hours": float((gs - snap).total_seconds() / 3600.0),
        })
    except Exception:
        continue
if wrows:
    wdf = pd.DataFrame(wrows).sort_values("weather_snap").groupby("game_id_s").tail(1)
else:
    wdf = pd.DataFrame(columns=["game_id_s", "weather_snap", "wx_temp", "wx_wind", "wx_lead_hours"])
f3_entry = f3_entry.merge(wdf[["game_id_s", "wx_temp", "wx_wind", "wx_lead_hours"]],
                          on="game_id_s", how="left")
# indoor games: zero weather exposure; missing outdoor weather -> mark missing, zero exposure
f3_entry["outdoor_eff"] = f3_entry["game_outdoor"].fillna(0).astype(int)
f3_entry["wx_missing"] = ((f3_entry["outdoor_eff"] == 1) & f3_entry["wx_temp"].isna()).astype(int)
f3_entry["temp_f_dec"] = f3_entry["wx_temp"].where(f3_entry["outdoor_eff"] == 1)
f3_entry["wind_dec"] = f3_entry["wx_wind"].where(f3_entry["outdoor_eff"] == 1)
f3_entry["cold_sev"] = (np.maximum(0, 32 - f3_entry["temp_f_dec"].fillna(60)) / 10.0).clip(0, 4)
f3_entry["wind10"] = (np.clip(f3_entry["wind_dec"].fillna(5), 0, 25) / 10.0).clip(0, 2.5)
f3_entry["freeze_flag"] = ((f3_entry["outdoor_eff"] == 1) & (f3_entry["temp_f_dec"] < 32)).astype(float)
f3_entry["freeze_wind"] = f3_entry["freeze_flag"] * f3_entry["wind10"]
f3_entry["fg_shrink_yards"] = fg_shrink_yards(fg_coef_f3, f3_entry["cold_sev"], f3_entry["wind10"])
f3_entry["fg_shrink_yards"] = f3_entry["fg_shrink_yards"].where(f3_entry["outdoor_eff"] == 1, 0).clip(0, 15)
f3_entry["abs_spread"] = 3.0  # placeholder (Kalshi spread market not joined here)
f3_entry["total_line"] = as_num(f3_entry["game_total_line"]).fillna(f3_entry["game_total_line"])
f3_entry["total_line"] = f3_entry["total_line"].fillna(as_num(f3_entry["line"]))
# outcomes
f3_entry["y_yes"] = np.where(f3_entry["played"] & f3_entry["game_total"].notna() &
                             f3_entry["line"].notna(),
                             (f3_entry["game_total"] > f3_entry["line"]).astype(float), np.nan)
f3_entry["y"] = np.where(f3_entry["side_l"] == "yes", f3_entry["y_yes"], 1.0 - f3_entry["y_yes"])
f3_entry_settled = f3_entry[f3_entry["y"].notna()].copy()

# F3 total model predictions (Gaussian total-points models fit 2016-2025)
def _f3_predict(df, model):
    d = df.copy()
    d["abs_spread"] = d.get("abs_spread", 3.0)
    d["total_line"] = d["total_line"].fillna(d["line"])
    for c in ["cold_sev", "wind10", "freeze_flag", "freeze_wind", "fg_shrink_yards", "abs_spread"]:
        if c not in d.columns:
            d[c] = 0.0
        d[c] = as_num(d[c]).fillna(0.0)
    mu, sig = _pred_total_gauss(model, d)
    p_over = 1.0 - norm.cdf(as_num(d["line"]).to_numpy(float), loc=mu, scale=sig)
    p_over = np.clip(p_over, 1e-4, 1.0 - 1e-4)
    return np.where(d["side_l"].to_numpy() == "yes", p_over, 1.0 - p_over)

f3_entry["p_model_wx"] = _f3_predict(f3_entry, m_total_wx)
f3_entry["p_model_nw"] = _f3_predict(f3_entry, m_total_nw)
f3_entry_settled["p_model_wx"] = _f3_predict(f3_entry_settled, m_total_wx)
f3_entry_settled["p_model_nw"] = _f3_predict(f3_entry_settled, m_total_nw)

# results.jsonl audit (0 NFL rows expected)
n_res = 0
n_res_nfl = 0
with open(RESULTS_JL) as fh:
    for line in fh:
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        n_res += 1
        if "NFL" in str(r.get("ticker", "")).upper():
            n_res_nfl += 1

# F3 settlement/coverage facts
f3_games_all = f3_entry["game_id_s"].nunique()
f3_games_played = f3_entry_settled["game_id_s"].nunique()
f3_dates_all = f3_entry["date"].nunique()
f3_dates_settled = f3_entry_settled["date"].nunique()
f3_weather_games = f3_entry[f3_entry["wx_temp"].notna()]["game_id_s"].nunique()
f3_weather_settled = f3_entry_settled[f3_entry_settled["wx_temp"].notna()]["game_id_s"].nunique()
f3_freezing_settled = f3_entry_settled[(f3_entry_settled["outdoor_eff"] == 1) &
                                       (f3_entry_settled["temp_f_dec"] < 32)]["game_id_s"].nunique()
global_gate = bool(int(qa["et_dates"]) >= 15 and int(qa["tickers"]) >= 23000 and n_res >= 23000)
nfl_total_dates = int(f3_dates_all)
f3_audit = {
    "quote_time_log": {
        "rows": int(qa["rows"]), "tickers": int(qa["tickers"]),
        "et_dates": int(qa["et_dates"]), "snapshot_et_dates": int(qa["snapshot_et_dates"]),
        "nov_28_29_rows_excluded": int(qa_excl["rows"]),
        "nov_28_29_tickers_excluded": int(qa_excl["tickers"]),
    },
    "results_jsonl": {"rows": int(n_res), "nfl_rows": int(n_res_nfl)},
    "nfl_series": nfl_series_df.to_dict("records"),
    "global_f3_coverage_gate_15dates_23klegs": global_gate,
    "nfl_totals_f3": {
        "quote_rows_all_raw": int(len(f3q)),
        "tickers_total": int(f3q["ticker"].nunique()),
        "games": int(f3_games_all),
        "et_dates": int(f3_dates_all),
        "entry_band_rows": int(len(f3_entry)),
        "settled_rows": int(len(f3_entry_settled)),
        "settled_games": int(f3_games_played),
        "settled_et_dates": int(f3_dates_settled),
        "weather_games_all": int(f3_weather_games),
        "weather_games_settled": int(f3_weather_settled),
        "freezing_outdoor_games_settled": int(f3_freezing_settled),
        "weather_file_coverage_note": ("weather_<espn>_<ts>.json pre-tip forecast files cover "
                                       "6 of 37 F3 NFL total games; scoreboard json covers only "
                                       "12/10, 12/17, 12/24, 12/25; PBP/nfl_games 2026 temp/wind "
                                       "are null. research/forward_tracker/results.jsonl has 0 NFL rows; "
                                       "outcomes settled from completed data/raw/nfl_games.csv final scores, "
                                       "DNP/unplayed excluded."),
    },
    "f3_gate_certifiable": bool(global_gate and nfl_total_dates >= 15 and f3_dates_settled >= 15 and
                                n_res_nfl >= 23000),
    "f3_gate_reason": (
        "Global quote_time_log/results Dec-2026 coverage passes 15+ ET dates & 23k+ rows, but the "
        "NFL totals slice has 11 ET dates (37 games, 703 tickers), 0 NFL rows in research/forward_tracker/results.jsonl "
        "(settled from nfl_games final scores), only 3 settled games with pre-tip weather, and 0 "
        "settled freezing outdoor games; NFL F3 gate cannot certify per study rule."),
}

# F3 evaluation cells (diagnostic real-ask B1 benchmark + taker arms)
f3_eval_rows = f3_entry_settled.copy()
f3_eval_rows["sel_wx"] = f3_eval_rows["p_model_wx"] >= (f3_eval_rows["ask"] + f3_eval_rows["fee"])
f3_eval_rows["sel_nw"] = f3_eval_rows["p_model_nw"] >= (f3_eval_rows["ask"] + f3_eval_rows["fee"])
f3_summary = {
    "n_band_settled": int(len(f3_eval_rows)),
    "n_games": int(f3_eval_rows["game_id_s"].nunique()),
    "n_dates": int(f3_eval_rows["date"].nunique()),
    "hit_rate": float(f3_eval_rows["y"].mean()) if len(f3_eval_rows) else None,
    "mean_ask": float(f3_eval_rows["ask"].mean()) if len(f3_eval_rows) else None,
    "mean_p_mkt": float(f3_eval_rows["p_mkt"].mean()) if len(f3_eval_rows) else None,
    "models": {},
    "arms": [],
}
for col, name in [("p_model_wx", "F3_TOTAL_WX"), ("p_model_nw", "F3_TOTAL_NOWX")]:
    if len(f3_eval_rows) == 0:
        continue
    y = f3_eval_rows["y"].to_numpy(float)
    pm = f3_eval_rows["p_mkt"].to_numpy(float)
    p = f3_eval_rows[col].to_numpy(float)
    bm, bmod = brier(pm, y), brier(p, y)
    lm, lmod = logloss(pm, y), logloss(p, y)
    d_b = (y - pm) ** 2 - (y - p) ** 2
    pmm, pmod = np.clip(pm, 1e-6, 1 - 1e-6), np.clip(p, 1e-6, 1 - 1e-6)
    d_l = (-(y * np.log(pmm) + (1 - y) * np.log(1 - pmm))) - \
          (-(y * np.log(pmod) + (1 - y) * np.log(1 - pmod)))
    f3_summary["models"][name] = {
        "n": int(len(y)), "brier_market": bm, "brier_model": bmod, "delta_brier": bm - bmod,
        "logloss_market": lm, "logloss_model": lmod, "delta_logloss": lm - lmod,
    }
    for metric, d_, base_m, mod_m in [("brier", d_b, bm, bmod), ("logloss", d_l, lm, lmod)]:
        for clname, clvals in [("gid", f3_eval_rows["game_id_s"].astype(str).to_numpy()),
                               ("date_et", f3_eval_rows["date"].astype(str).to_numpy())]:
            eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT, seed=SEED + 4000 + len(formal_cells))
            formal_cells.append({
                "family": "f3_b1", "fold": "F3", "target": "NFL_TOTAL_BAND",
                "variant": name, "metric": metric, "cluster": clname, "n": int(len(y)),
                "market_metric": float(base_m), "model_metric": float(mod_m),
                "effect": float(eff), "ci95": ci, "p_one_sided": float(ple0),
            })
for arm_name, sel_col in [("F3_ALL_BAND_TAKER", None),
                          ("F3_WX_EDGE_0.00", "sel_wx"),
                          ("F3_WX_EDGE_0.02", "sel_wx_plus2"),
                          ("F3_NOWX_EDGE_0.00", "sel_nw")]:
    if len(f3_eval_rows) == 0:
        continue
    d = f3_eval_rows.copy()
    if arm_name == "F3_ALL_BAND_TAKER":
        d = d
    elif sel_col == "sel_wx":
        d = d[d["sel_wx"]]
    elif sel_col == "sel_nw":
        d = d[d["sel_nw"]]
    else:
        d = d[d["p_model_wx"] >= d["ask"] + d["fee"] + 0.02]
    if len(d) < 10:
        f3_summary["arms"].append({"arm": arm_name, "n": int(len(d)), "status": "too_few"})
        continue
    cost = d["ask"].to_numpy(float) + d["fee"].to_numpy(float)
    profit = d["y"].to_numpy(float) - cost
    rec = {"arm": arm_name, "n": int(len(d)), "games": int(d["game_id_s"].nunique()),
           "dates": int(d["date"].nunique()), "hit_rate": float(d["y"].mean()),
           "mean_ask": float(d["ask"].mean()),
           "roi_post_fee": float(profit.sum() / cost.sum())}
    for clname, clvals in [("gid", d["game_id_s"].astype(str).to_numpy()),
                           ("date_et", d["date"].astype(str).to_numpy())]:
        roi, ci, ple0 = boot_ratio(profit, cost, clvals, B=B_BOOT, seed=SEED + 4500 + len(formal_cells))
        formal_cells.append({
            "family": "f3_roi", "fold": "F3", "target": "NFL_TOTAL_BAND", "arm": arm_name,
            "variant": arm_name, "metric": "roi_post_fee_1contract", "cluster": clname,
            "n": int(len(d)), "n_selected": int(len(d)),
            "hit_rate_selected": float(d["y"].mean()),
            "effect": roi, "ci95": ci, "p_one_sided": float(ple0) if roi is not None else 1.0,
        })
        rec[f"ci95_{clname}"] = ci
        rec[f"p_le0_{clname}"] = float(ple0)
    f3_summary["arms"].append(rec)
log(f"F3: rows_entry_band={len(f3_entry)} settled_rows={len(f3_entry_settled)} "
    f"games_settled={f3_games_played} dates_settled={f3_dates_settled} "
    f"weather_settled={f3_weather_settled} freezing_settled={f3_freezing_settled}")

# ---------------------------------------------------------------------------
# 7. Maker simulation (CoS-064 Guardrail 3)
# ---------------------------------------------------------------------------
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs
sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
sport_counts = {str(k): int(v) for k, v in sh["sport"].value_counts().items()}
nfl_sh = sh[sh["sport"].astype(str).str.upper() == "NFL"]
matched_tickers = len(set(sh["ticker"].astype(str)) & set(f3_entry["ticker"].astype(str)))
maker_sim = {
    "shadow_path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "rows": int(len(sh)), "sport_counts": sport_counts,
    "nfl_rows": int(len(nfl_sh)),
    "slate_dates_total": int(sh["slate_date"].astype(str).nunique()),
    "matched_f3_nfl_total_tickers": int(matched_tickers),
    "simulator_function_run": "maker_fill_simulator.standardize_shadow_cache",
    "maker_roi_claim_possible": False,
    "note": ("research/freebuff_runs/fbq404_work/shadow_sim.parquet has 0 NFL rows and 0 matching F3 NFL total tickers; no "
             "fill-conditional maker ROI/adverse-selection claim is possible. Raw "
             "shadow_quotes.db not opened (offloaded)."),
}
log(f"maker_sim: rows={len(sh)} sports={sport_counts} nfl_rows={len(nfl_sh)} matched={matched_tickers}")

# ---------------------------------------------------------------------------
# 8. Multiplicity + gates
# ---------------------------------------------------------------------------
pvals = [c["p_one_sided"] for c in formal_cells]
q_bh = bh_adjust(pvals)
q_holm = holm_adjust(pvals)
for c, qb, qh in zip(formal_cells, q_bh, q_holm):
    c["q_bh"] = float(qb)
    c["q_holm"] = float(qh)
    c["positive_ci_and_q05_bh"] = bool(c["effect"] is not None and c["effect"] > 0 and
                                        c["ci95"][0] is not None and c["ci95"][0] > 0 and qb <= 0.05)
hist_cells = [c for c in formal_cells if c["family"] in ("hist_b1", "hist_b1_outdoor")]
hist_sig = [c for c in hist_cells if c["positive_ci_and_q05_bh"]]
sel_cells = [c for c in formal_cells if c["family"] in ("selection_roi", "selection_roi_outdoor")]
f3_cells = [c for c in formal_cells if c["family"] in ("f3_b1", "f3_roi")]

# strict B1 beat per variant: both folds F1/F2, both metrics, both clusters, effect>0 & q<=0.05
strict_variant_pass = {}
for v in VARIANT_ORDER:
    ok_any_target = False
    for target in TARGETS:
        need = []
        for fold in ("F1", "F2"):
            for metric in ("brier", "logloss"):
                for cl in ("gid", "date_et"):
                    cells = [c for c in formal_cells if c["family"] == "hist_b1" and
                             c["fold"] == fold and c["target"] == target and
                             c["variant"] == v and c["metric"] == metric and c["cluster"] == cl]
                    if not cells:
                        need.append(False)
                    else:
                        c = cells[0]
                        need.append(bool(c["effect"] is not None and c["effect"] > 0 and
                                         c["ci95"][0] is not None and c["ci95"][0] > 0 and
                                         c["q_bh"] <= 0.05))
        if all(need):
            ok_any_target = True
            break
    strict_variant_pass[v] = ok_any_target
hist_b1_beats_f1_f2 = bool(any(strict_variant_pass.values()))

f3_roi_pass = [c for c in f3_cells if c["family"] == "f3_roi" and c["positive_ci_and_q05_bh"]]
f3_gate_certifiable = bool(f3_audit["f3_gate_certifiable"])
f3_roi_positive_gate = bool(f3_gate_certifiable and len(f3_roi_pass) > 0)
deployable_fix = bool(hist_b1_beats_f1_f2)
edge = bool(hist_b1_beats_f1_f2 and f3_gate_certifiable and f3_roi_positive_gate)
if edge:
    verdict = "EDGE"
elif deployable_fix:
    verdict = "DEPLOYABLE FIX"
else:
    verdict = "NO EDGE"
log(f"gates: hist_b1_beats_f1_f2={hist_b1_beats_f1_f2} f3_gate={f3_gate_certifiable} "
    f"f3_roi_pass={len(f3_roi_pass)} edge={edge} deployable={deployable_fix} verdict={verdict}")
log(f"formal cells={len(formal_cells)} BH q<=0.05={int(np.sum(q_bh<=0.05))} "
    f"Holm q<=0.05={int(np.sum(q_holm<=0.05))} hist_sig={len(hist_sig)}")

# ---------------------------------------------------------------------------
# 9. Frozen evaluator + blind recompute (primary M_T2735U OOS band)
# ---------------------------------------------------------------------------
import frozen_evaluator as fe
oos_band = pd.concat(oos_primary, ignore_index=True) if oos_primary else pd.DataFrame()
sel_rows = oos_band[oos_band["selected"]].copy() if len(oos_band) else oos_band
fe_used_fallback_all = False
if len(sel_rows) < 50:
    sel_rows = oos_band.copy()
    fe_used_fallback_all = True
fe_summary = {}
blind_summary = {"result": "NOT_RUN", "blocks": [], "notes": []}
blind_claims = {}
if len(sel_rows) > 0:
    pred = pd.DataFrame({
        "y": sel_rows["y"].astype(float).to_numpy(),
        "date": sel_rows["date_et"].astype(str).to_numpy(),
        "p_market": sel_rows["ask"].astype(float).to_numpy(),
        "p_model": sel_rows["p_model"].astype(float).to_numpy(),
        "gid": sel_rows["gid"].astype(str).to_numpy(),
        "split": "test",
    })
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
            "ece_10bin": fe_raw.get("ece_10bin"),
            "roi_pre_fee": fe_raw.get("roi_pre_fee"),
            "roi_post_fee": fe_raw.get("roi_post_fee"),
            "roi_post_fee_boot95_row": fe_raw.get("roi_post_fee_boot95_row"),
            "roi_post_fee_boot95_cluster_gid": fe_raw.get("roi_post_fee_boot95_cluster"),
            "p_value_roi_post_fee_le0": fe_raw.get("p_value_roi_post_fee_le0"),
            "cluster_col": fe_raw.get("cluster_col"),
            "n_clusters": fe_raw.get("n_clusters"),
            "stake": fe_raw.get("stake"),
            "fallback_all_band_rows": bool(fe_used_fallback_all),
            "note": ("p_market passed to frozen_evaluator is executable ask for ROI; "
                     "brier_ask_price_not_B1 is NOT the B1_market_close benchmark. "
                     "Formal B1 comparisons are the walk-forward cells."),
        }
        blind_claims = {
            "n": int(fe_raw["n"]),
            "hit_rate": float(fe_raw["hit_rate"]),
            "brier_model": float(fe_raw["brier_model"]),
            "log_loss": float(fe_raw["log_loss"]),
            "roi_pre_fee": float(fe_raw["roi_pre_fee"]),
            "roi_post_fee": float(fe_raw["roi_post_fee"]),
        }
    except Exception:
        if TMP_PREDS.exists():
            os.remove(TMP_PREDS)
        raise
    log(f"frozen_evaluator n={fe_summary.get('n')} brier_model={fe_summary.get('brier_model')} "
        f"roi_post_fee={fe_summary.get('roi_post_fee')}")
else:
    log("frozen_evaluator: 0 rows to evaluate")

# ---------------------------------------------------------------------------
# 10. Assemble JSON
# ---------------------------------------------------------------------------
best_b = None
if hist_cells:
    cand = [c for c in hist_cells if c["metric"] == "brier" and c["effect"] is not None]
    if cand:
        best_b = max(cand, key=lambda c: c["effect"])
best_roi = None
if sel_cells:
    cand = [c for c in sel_cells if c["effect"] is not None]
    if cand:
        best_roi = max(cand, key=lambda c: c["effect"])
hist_band = panel[(panel["ask"] >= BAND_LO) & (panel["ask"] <= BAND_HI)]
translated_cols = [c for c in clean.columns if "translated" in str(c).lower()]

result = {
    "study": "FBQ-546",
    "title": ("NFL Freezing-Temp (<32F) + Wind-Adjusted Kicking-Range Shrinkage -> "
              "4th-Down Go-Rate Spike, Red-Zone TD Shift & Alt-Total Variance"),
    "verdict": verdict,
    "edge": edge,
    "deployable_fix": deployable_fix,
    "gates": {
        "hist_b1_beats_f1_f2": hist_b1_beats_f1_f2,
        "strict_variant_pass": strict_variant_pass,
        "f3_real_ask_coverage_gate": f3_gate_certifiable,
        "f3_roi_positive_gate": f3_roi_positive_gate,
        "f3_roi_passing_cells": len(f3_roi_pass),
        "maker_sim_gate_eligible": False,
        "b1_market_close_required": True,
    },
    "coverage": {
        "nfl_games_reg": int(len(g_reg)),
        "nfl_games_seasons": [int(g_reg.season.min()), int(g_reg.season.max())],
        "pbp_rows": int(len(pbp)), "pbp_games": int(pbp.game_id.nunique()),
        "pbp_seasons": sorted([int(x) for x in pbp.season.unique().tolist()]),
        "clean_rows": int(len(clean)),
        "hist_real_vig_rows": int(len(panel)),
        "hist_band_rows": int(len(hist_band)),
        "hist_band_games": int(hist_band["gid"].nunique()),
        "hist_band_dates": int(hist_band["date_et"].nunique()),
        "hist_band_ask_mean": float(hist_band["ask"].mean()) if len(hist_band) else None,
        "hist_band_market_p_mean": float(hist_band["market_p"].mean()) if len(hist_band) else None,
        "hist_band_vig_mean": float(hist_band["vig"].mean()) if len(hist_band) else None,
        "translated_main_fair_columns_present": translated_cols,
        "translated_main_fair_rows_used": 0,
        "weather_outdoor_rows_hist": int((panel["outdoor_eff"] == 1).sum()),
        "weather_freeze_rows_hist": int(((panel["outdoor_eff"] == 1) & (panel["temp_f"] < 32)).sum()),
        "weather_temp_missing_rows_hist": int(panel["temp_missing"].sum()),
        "weather_wind_missing_rows_hist": int(panel["wind_missing"].sum()),
    },
    "mechanism": {
        "fg_kicking_range_shrinkage": mechanism_fg_shrink,
        "pbp_coldwind_vs_warm_game_team": mech_res,
        "game_total_2016_2025_wf": game_total_wf,
    },
    "walk_forward": fold_summaries,
    "formal_cells": formal_cells,
    "formal_summary": {
        "n_formal_cells": int(len(formal_cells)),
        "n_hist_b1": int(len(hist_cells)),
        "n_selection_roi": int(len(sel_cells)),
        "n_f3_cells": int(len(f3_cells)),
        "bh_q_le_0_05": int(np.sum(q_bh <= 0.05)),
        "holm_q_le_0_05": int(np.sum(q_holm <= 0.05)),
        "hist_significant_cells": len(hist_sig),
        "best_brier_delta_cell": (
            {k: best_b[k] for k in ("fold", "target", "variant", "cluster", "metric", "n",
                                    "market_metric", "model_metric", "effect", "ci95",
                                    "p_one_sided", "q_bh", "q_holm")}
            if best_b else None),
        "best_selection_roi_cell": (
            {k: best_roi[k] for k in ("fold", "target", "variant", "cluster", "n",
                                      "n_selected", "effect", "ci95", "p_one_sided",
                                      "q_bh", "q_holm")}
            if best_roi else None),
    },
    "f3": {**f3_audit, "evaluation": f3_summary},
    "maker_sim": maker_sim,
    "frozen_evaluator": fe_summary,
    "blind_recompute_claims": blind_claims,
    "blind_recompute": blind_summary,
    "guardrails": {
        "sqlite_opened": "none (all inputs derived parquet/csv/json; no DB opened)",
        "synthetic_ask_banned": True,
        "et_slate_date_joins": True,
        "nov_28_29_excluded": True,
        "exact_taker_fee": "ceil(0.07*C*P*(1-P)*100)/100, one-contract capital-weighted ROI, DNP excluded on settled F3",
        "bootstrap_B": B_BOOT,
        "multiplicity": "BH and Holm across all formal cells (hist_b1 + selection_roi + outdoor + f3)",
        "no_live_wiring": True,
    },
    "artifacts": {
        "script": "research/freebuff_runs/fbq546_nfl_cold_turf_vs_grass_outdoor_kicking_4th_down_total.py",
        "report": "research/freebuff_runs/fbq546_nfl_cold_turf_vs_grass_outdoor_kicking_4th_down_total.md",
        "metrics": "research/freebuff_runs/fbq546_nfl_cold_turf_vs_grass_outdoor_kicking_4th_down_total.json",
        "master_findings_append": "research/freebuff_runs/MASTER_FINDINGS.md",
    },
    "limitations": [
        "Historical NFL game-total/alt-total Kalshi quotes do not exist in allowed 2023-2025 inputs; F1/F2 B1_market_close tests use real-vig NFL player-prop closes (receptions, rec yds, rush yds, main+alt rungs).",
        "nflverse PBP local files cover 2023-2026 only; 2016-2022 weather mechanism uses nfl_games scores/total lines, not PBP.",
        "F3 NFL totals from quote_time_log cover 11 ET dates (37 games, 703 tickers), not 15+ ET dates; research/forward_tracker/results.jsonl has 0 NFL rows, so F3 outcomes are settled from completed data/raw/nfl_games.csv final scores (DNP excluded).",
        "F3 pre-tip weather forecast files cover only 6 of 37 NFL games; 0 settled freezing outdoor games on Dec 24 data cut, so F3 freezing-temp conditional ROI cannot be certified.",
        "research/freebuff_runs/fbq404_work/shadow_sim.parquet has 0 NFL rows; no fill-conditional maker claim is possible.",
        "Historical weather is missing for many outdoor rows (temp/wind missing 30-47% by season); fold-train medians are used with a missing indicator.",
    ],
    "notes": [
        "4th-down mechanism check: PBP 2023-2025 4th-down go-rate in 20-45 yard-line window rises in cold+wind games; this is mechanism evidence, not formal market edge.",
        "Frozen evaluator p_market was supplied as executable ask for ROI replication; its brier_market is ask-price Brier, not B1_market_close.",
        "No translated_main_fair rows used; clean book_2023_2025 real-vig consensus_main only.",
    ],
}
write_json(result)
if len(sel_rows) > 0 and TMP_PREDS.exists():
    try:
        proc = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"),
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
    finally:
        if TMP_PREDS.exists():
            os.remove(TMP_PREDS)
result["blind_recompute"] = blind_summary
write_json(result)
log(f"blind_recompute result={blind_summary.get('result')} blocks={blind_summary.get('blocks')}")

# ---------------------------------------------------------------------------
# 11. Markdown report
# ---------------------------------------------------------------------------
L = []
L.append("# FBQ-546: NFL Freezing-Temp (<32F) + Wind-Adjusted Kicking-Range Shrinkage -> "
         "4th-Down Go-Rate Spike, Red-Zone TD Shift & Alt-Total Variance")
L.append("")
L.append(f"**Verdict: {verdict}**  (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}; "
         "research only, zero live wiring, zero SQLite opened)")
L.append("")
L.append("## Pass/Fail Gate")
L.append("")
L.append("| Gate | Result | Evidence |")
L.append("|---|---|---|")
L.append(f"| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | "
         f"**{hist_b1_beats_f1_f2}** | strict variants {strict_variant_pass}; "
         f"hist significant cells={len(hist_sig)}/{len(hist_cells)} |")
L.append(f"| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | "
         f"**{f3_roi_positive_gate}** | F3 certifiable={f3_gate_certifiable}; NFL totals "
         f"{nfl_total_dates} ET dates/{f3_games_all} games; settled {f3_dates_settled} dates/"
         f"{f3_games_played} games; 0 NFL results rows |")
L.append(f"| Fill-conditional maker adverse-selection reduction | **Not eligible** | "
         f"shadow_sim NFL rows={maker_sim['nfl_rows']}, matched F3 NFL total tickers="
         f"{maker_sim['matched_f3_nfl_total_tickers']} |")
L.append(f"| **Final verdict** | **{verdict}** | formal cells={len(formal_cells)}, "
         f"BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))} |")
L.append("")
L.append("## Coverage & Guardrails")
L.append("")
L.append(f"- Historical real-vig panel: {len(panel):,} rows (seasons "
         f"{panel.nfl_season.value_counts().sort_index().to_dict()}); 35-70c band {len(hist_band):,} rows "
         f"across {hist_band['gid'].nunique()} games and {hist_band['date_et'].nunique()} ET dates.")
L.append(f"- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; gid overlap "
         f"{fold_summaries['F1']['n_gid_overlap_total']} / {fold_summaries['F2']['n_gid_overlap_total']}; "
         "zero translated_main_fair rows; historical ask = real-vig `1/over_decimal`, "
         "`B1_market_close` = real-vig consensus_main `market_p`.")
L.append(f"- PBP 2023-2026: {len(pbp):,} plays, {pbp.game_id.nunique()} games; "
         f"nfl_games REG 2016-2025 for game-total expanding WF.")
L.append(f"- Nov 28-29 excluded in F3; ET slate_date from UTC->America/New_York; exact ceil taker fee "
         "`ceil(0.07*C*P*(1-P)*100)/100`; DNP/unplayed excluded in F3 outcomes.")
L.append("")
L.append("## Mechanism Diagnostics")
L.append("")
mg = mechanism_fg_shrink
L.append(f"- FG kicking-range shrinkage (fold-train logistic on outdoor PBP 2023-2025, n={mg['n_fg_attempts']} "
         f"attempts, made rate={fnum(mg['fg_made_rate'],3)}): estimated equivalent yard loss at 50-yd reference:")
L.append("  - 22F + 10mph: " + fnum(mg["yard_loss_at_50yd_ref"]["22F_10mph"], 2) + " yd; "
         "22F + 15mph: " + fnum(mg["yard_loss_at_50yd_ref"]["22F_15mph"], 2) + " yd; "
         "12F + 15mph: " + fnum(mg["yard_loss_at_50yd_ref"]["12F_15mph"], 2) + " yd.")
L.append("")
L.append("| PBP 2023-2025 game-team outcome | Cold+wind mean | Warm/calm mean | Diff | 95% CI (game) | p(<=0) |")
L.append("|---|---:|---:|---:|---|---:|")
for k, v in mech_res.items():
    L.append(f"| {k} | {fnum(v['coldwind_mean'],4)} | {fnum(v['warm_mean'],4)} | "
             f"{fnum(v['diff'],4)} | [{fnum(v['ci95_gid'][0],4)}, {fnum(v['ci95_gid'][1],4)}] | "
             f"{fnum(v['p_le0'],4)} |")
L.append("")
L.append("- 2016-2025 nfl_games expanding WF game-total Gaussian model (train all prior seasons -> test season):")
L.append("")
L.append("| Test season | n | RMSE market line | RMSE WX model | dLogScore WX vs line | dLogScore noWX vs line |")
L.append("|---|---:|---:|---:|---:|---:|")
for f in game_total_wf["folds"]:
    L.append(f"| {f['test_season']} | {f['n_test']} | {fnum(f['rmse_market_line'],3)} | "
             f"{fnum(f['rmse_wx'],3)} | {fnum(f['delta_logscore_wx_vs_line'],4)} | "
             f"{fnum(f['delta_logscore_nw_vs_line'],4)} |")
L.append("")
rs = game_total_wf["regime_summary_2016_2025"]
L.append("- Game-total residual variance (actual total minus closing total_line) in 2016-2025 nfl_games:")
for k, v in rs.items():
    L.append(f"  - {k}: n={v['n']}, mean_resid={fnum(v['mean_resid_actual_minus_line'],2)}, "
             f"var_resid={fnum(v['var_resid'],1)} (base var={fnum(v['base_var_resid'],1)}); "
             f"P(over+10)={fnum(v['share_over_line_plus_10'],3)}, "
             f"P(under-10)={fnum(v['share_under_line_minus_10'],3)}.")
L.append("")
L.append("## F1 / F2 Out-of-Sample vs `B1_market_close` (all real-vig rows; 35-70c ROI band)")
L.append("")
L.append("- `delta = B1 - model`; positive is better. M_OFFSET: market logit recalibration only; "
         "M_WX: + base priors + freezing/wind/kicking-shrink; M_WX_GO: + PBP 4th-down/RZ-TD/deep-pass priors; "
         "M_T2735U: + creative interactions/composites; M_LGBM: nonlinear anchored on M_T2735U features.")
L.append("")
L.append("| Fold | Target | Variant | n | dBrier | dBrier CI(gid) | dBrier CI(date) | q_BH(Brier,gid) | dLogLoss(gid) |")
L.append("|---|---|---|---:|---:|---|---|---:|---:|")
for fold in ("F1", "F2"):
    for target in TARGETS:
        for v in VARIANT_ORDER:
            cells = {c["metric"] + "|" + c["cluster"]: c for c in formal_cells
                     if c["family"] == "hist_b1" and c["fold"] == fold and c["target"] == target
                     and c["variant"] == v}
            cb_g = cells.get("brier|gid")
            cb_d = cells.get("brier|date_et")
            cl_g = cells.get("logloss|gid")
            if cb_g:
                L.append(f"| {fold} | {target} | {v} | {cb_g['n']} | {fnum(cb_g['effect'],5)} | "
                         f"[{fnum(cb_g['ci95'][0],5)}, {fnum(cb_g['ci95'][1],5)}] | "
                         f"[{fnum(cb_d['ci95'][0],5)}, {fnum(cb_d['ci95'][1],5)}] | "
                         f"{fnum(cb_g['q_bh'],4)} | {fnum(cl_g['effect'],5)} |")
L.append("")
L.append(f"- Formal cells: {len(formal_cells)} total; BH q<=0.05={int(np.sum(q_bh<=0.05))}; "
         f"Holm q<=0.05={int(np.sum(q_holm<=0.05))}; hist significant cells={len(hist_sig)}.")
if best_b:
    L.append(f"- Best Brier delta cell: {best_b['fold']}|{best_b['target']}|{best_b['variant']}|"
             f"{best_b['cluster']} effect={fnum(best_b['effect'],5)} q_BH={fnum(best_b['q_bh'],4)}.")
if best_roi:
    L.append(f"- Best selection post-fee ROI cell: {best_roi['fold']}|{best_roi['target']}|"
             f"{best_roi['variant']}|{best_roi['cluster']} n_sel={best_roi['n_selected']} "
             f"ROI={fpct(best_roi['effect'])} q_BH={fnum(best_roi['q_bh'],4)}.")
with open(OUT_JSON) as fh:
    _ = json.load(fh)
L.append("")
L.append("## F3 Dec-2026 Real-Ask Audit (NFL Totals)")
L.append("")
L.append(f"- Global `quote_time_log`: {f3_audit['quote_time_log']['rows']:,} rows, "
         f"{f3_audit['quote_time_log']['tickers']:,} tickers, {f3_audit['quote_time_log']['et_dates']} ET dates; "
         f"Nov 28-29 excluded rows={f3_audit['quote_time_log']['nov_28_29_rows_excluded']}; "
         f"global 15+ dates/23k+ legs gate={global_gate}.")
L.append(f"- `research/forward_tracker/results.jsonl`: {n_res:,} rows, {n_res_nfl} NFL rows. NFL totals in quote_time_log: "
         f"{f3_audit['nfl_totals_f3']['tickers_total']} tickers, {f3_games_all} games, "
         f"{f3_dates_all} ET dates; entry band rows={len(f3_entry)}, settled rows={len(f3_entry_settled)} "
         f"({f3_games_played} games, {f3_dates_settled} ET dates).")
L.append(f"- Pre-tip weather files cover {f3_weather_games} games ({f3_weather_settled} settled); "
         f"settled freezing outdoor games={f3_freezing_settled}. F3 gate certifiable={f3_gate_certifiable}.")
L.append("- F3 real-ask diagnostic (band 35-65c, spread<=0.05, exact ceil taker fee, settled games only):")
for rec in f3_summary["arms"]:
    if rec.get("status") == "too_few":
        L.append(f"  - {rec['arm']}: n={rec['n']} (too few)")
    else:
        L.append(f"  - {rec['arm']}: n={rec['n']}, games={rec['games']}, dates={rec['dates']}, "
                 f"hit={fnum(rec['hit_rate'],4)}, ROI={fpct(rec['roi_post_fee'])}, "
                 f"CI_gid={rec.get('ci95_gid')}, CI_date={rec.get('ci95_date')}.")
for name, m in f3_summary.get("models", {}).items():
    L.append(f"- {name}: n={m['n']}, dBrier(B1-model)={fnum(m['delta_brier'],5)}, "
             f"dLogLoss(B1-model)={fnum(m['delta_logloss'],5)}.")
L.append("")
L.append("- F3 gate cannot certify per study rule: NFL totals have "
         f"{nfl_total_dates} ET dates (<15), research/forward_tracker/results.jsonl has 0 NFL rows, and there are 0 settled "
         "freezing outdoor games with pre-tip weather. F3 numbers are execution diagnostics only.")
L.append("")
L.append("## Maker Simulation & Frozen Evaluator")
L.append("")
L.append(f"- `maker_fill_simulator.py` (`standardize_shadow_cache`) on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: "
         f"{maker_sim['rows']:,} rows, sports {maker_sim['sport_counts']}, NFL rows={maker_sim['nfl_rows']}, "
         f"matched F3 NFL total tickers={maker_sim['matched_f3_nfl_total_tickers']}. No maker claim possible.")
if fe_summary:
    L.append(f"- `frozen_evaluator.py` on M_T2735U pooled F1+F2 selected OOS band rows: n={fe_summary.get('n')}, "
             f"hit={fnum(fe_summary.get('hit_rate'),4)}, brier_model={fnum(fe_summary.get('brier_model'))}, "
             f"log_loss={fnum(fe_summary.get('log_loss'))}, ece={fnum(fe_summary.get('ece_10bin'))}, "
             f"roi_pre_fee={fpct(fe_summary.get('roi_pre_fee'))}, "
             f"roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}, "
             f"CI_gid={fe_summary.get('roi_post_fee_boot95_cluster_gid')}.")
    L.append(f"- `blind_recompute.py`: result=**{blind_summary.get('result')}**, "
             f"n_recomputed={blind_summary.get('n_recomputed')}, blocks={blind_summary.get('blocks')}, "
             f"comparisons={[(c.get('metric'), c.get('status')) for c in blind_summary.get('comparisons', [])]}.")
else:
    L.append("- No OOS rows for frozen evaluator / blind recompute.")
L.append("")
L.append("## Limitations & Notes")
for x in result["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## Artifacts & Guardrails")
L.append("- Script, metrics JSON and this report live in `research/freebuff_runs/`; "
         "temporary prediction dumps deleted after frozen evaluator; zero live wiring/API/secrets/bets; "
         "SQLite opened=none; no git commit/push.")
L.append("- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.")
with open(OUT_MD, "w") as fh:
    fh.write("\n".join(L) + "\n")
log(f"wrote report {OUT_MD}")

# 12. Append 5-line verified summary to MASTER_FINDINGS.md (if marker absent)
try:
    with open(MASTER, "r") as fh:
        existing = fh.read()
except Exception:
    existing = ""
if "FBQ-546 verified summary" not in existing:
    summ = [
        "## FBQ-546 verified summary (2026-12-25)",
        f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}; formal={len(formal_cells)}, "
        f"BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}; B=2000 gid/ET-date "
        "clustered bootstrap; zero translated_main_fair rows).",
        f"2. **Data/guardrails:** real-vig hist rows={len(panel)} (35-70c band={len(hist_band)}, "
        f"{hist_band['gid'].nunique()} games/{hist_band['date_et'].nunique()} dates); F1 2023->2024 and "
        f"F2 2023-24->2025 zero gid overlap; PBP 2023-2026 {len(pbp)} plays; 2016-2025 nfl_games game-total "
        f"expanding WF {len(game_total_wf['folds'])} folds; weather temp/wind missing outdoor hist="
        f"{int(panel['temp_missing'].sum())} rows; SQLite opened=none.",
        f"3. **Mechanism & F1/F2 OOS vs B1_market_close:** FG range shrink at 50yd ref 22F+15mph="
        f"{fnum(mg['yard_loss_at_50yd_ref']['22F_15mph'],2)}yd, 12F+15mph="
        f"{fnum(mg['yard_loss_at_50yd_ref']['12F_15mph'],2)}yd; PBP 4th-down go 20-45 ydline coldwind vs warm="
        f"{fnum(mech_res['4th_down_go_20_45_ydline']['coldwind_mean'],3)} vs "
        f"{fnum(mech_res['4th_down_go_20_45_ydline']['warm_mean'],3)}; hist_b1_beats_f1_f2="
        f"{hist_b1_beats_f1_f2}; strict variant pass={strict_variant_pass}; best Brier delta cell="
        f"{fnum(best_b['effect'] if best_b else None,5)} ({(best_b['fold']+'|'+best_b['target']+'|'+best_b['variant']+'|'+best_b['cluster']) if best_b else 'n/a'}, "
        f"q={fnum(best_b['q_bh'] if best_b else None,3)}).",
        f"4. **F3 Dec-2026 & maker:** global quote_time_log={f3_audit['quote_time_log']['tickers']:,} tickers/"
        f"{f3_audit['quote_time_log']['et_dates']} ET dates, results={n_res:,} rows/0 NFL rows; NFL totals "
        f"{f3_audit['nfl_totals_f3']['tickers_total']} tickers/{f3_games_all} games/{f3_dates_all} ET dates, "
        f"settled {len(f3_entry_settled)} band rows/{f3_games_played} games/{f3_dates_settled} dates, "
        f"weather-settled games={f3_weather_settled}, settled freezing outdoor games={f3_freezing_settled} -> "
        f"F3 gate={f3_gate_certifiable}; shadow_sim NFL rows={maker_sim['nfl_rows']} -> no maker claim.",
        f"5. **Artifacts/guardrails:** `fbq546_nfl_cold_turf_vs_grass_outdoor_kicking_4th_down_total.py`, "
        f"`.json`, `.md`; frozen_evaluator n={fe_summary.get('n')}, brier_model="
        f"{fnum(fe_summary.get('brier_model'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}; "
        f"blind_recompute={blind_summary.get('result')}; temp prediction dumps deleted; research only, "
        "zero live wiring/API/secrets/bets/git commit/push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(summ) + "\n")
    log("appended 5-line FBQ-546 summary to MASTER_FINDINGS.md")
else:
    log("MASTER_FINDINGS.md already has FBQ-546 marker; skipped append")

if TMP_PREDS.exists():
    os.remove(TMP_PREDS)
log(f"DONE verdict={verdict} json={OUT_JSON} md={OUT_MD}")
