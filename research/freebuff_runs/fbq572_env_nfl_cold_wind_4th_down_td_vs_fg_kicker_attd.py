#!/usr/bin/env python3
"""FBQ-572: NFL Cold/Wind 4th-Down Go-Rate Spike -> Red-Zone TD-vs-FG Shift,
Goal-Line RB/QB ATTD & Kicker FG-Under Mispricing.

Branches FBQ-546 (mechanism real, totals priced in). Research only.
Zero live wiring, zero bets/orders/APIs/secrets, zero SQLite opened.
All new files stay inside research/freebuff_runs/.

Data (all derived, read-only):
  - data/raw/nfl_games.csv (2018-2026 REG weather/scores/lines/coaches)
  - data/raw/nfl_week_2020..2026.csv (player weekly stats for position map)
  - research/nfl_specialist/ns9_cos028/raw/play_by_play_2023..2026.csv.gz
  - research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
    (source=book_2023_2025 real-vig consensus_main; kalshi_2026 no ATTD/FG)
  - research/model_continuous/quote_time_log/log/*.parquet (DuckDB read-only)
  - research/forward_tracker/results.jsonl (audit only; 0 NFL rows)
  - data/raw/nfl_v4/weather_*.json (pre-tip forecast json)
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py

CoS-064 guardrails:
  1. Zero translated_main_fair rows. Historical B1 = real-vig consensus_main
     market_p; historical executable ask = real-vig 1/over_decimal.
     F3 uses real Kalshi asks, spread<=0.05, exact ceil taker fee, DNP excluded.
  2. ET slate_date from UTC->America/New_York; Nov 28-29 excluded; full
     quote_time_log + results.jsonl Dec-2026 coverage audited.
     NOTE: NFL ATTD (KXNFLTD) and kicker FG series do NOT exist in
     quote_time_log/results.jsonl (only KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME), so
     the F3 ATTD/kicker real-ask gate cannot certify. Reported honestly.
  3. Maker: maker_fill_simulator.standardize_shadow_cache on shadow_sim.parquet
     (0 NFL rows) -> no maker claim possible.

Walk-forward:
  F1: train 2023 -> test 2024 (zero gid overlap)
  F2: train 2023-24 -> test 2025 (zero gid overlap)
  F3: Dec-2026 real Kalshi NFL totals, ET slate_date, settled games only.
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
from sklearn.linear_model import LogisticRegression, LinearRegression

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq572_env_nfl_cold_wind_4th_down_td_vs_fg_kicker_attd"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq572_tmp_oos_preds.parquet"

NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
PBP_DIR = ROOT / "research/nfl_specialist/ns9_cos028/raw"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_V4 = ROOT / "data/raw/nfl_v4"
WEEK_GLOB = str(ROOT / "data/raw/nfl_week_*.csv")
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"

SEED = 5722026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
BAND_LO, BAND_HI = 0.35, 0.70
NOV_EXCL = {"11-28", "11-29"}
ET = "America/New_York"
T0 = time.time()
LOG = []

ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
MARKETS = ["player_reception_yds", "player_receptions", "player_rush_yds"]

PRIOR_METRICS = [
    "go4_opp", "go4_mid", "go4_short", "rz_td_rate", "rz_fg_rate", "rz_pass_rate",
    "gl_rush_share", "gl_rb_rush_share", "gl_pass_rate", "fg_att_pd", "fg_long_att_pd",
    "kick_pts_share", "pass_rate", "deep_pass_rate", "turnover_rate", "rush_td_share",
]
COACH_METRICS = ["go4_mid", "go4_opp", "rz_pass_rate", "gl_rush_share", "rz_td_rate",
                 "pass_rate", "fg_att_pd"]
K_SH = 6.0


def log(msg):
    m = f"[FBQ-572 {time.time()-T0:7.1f}s] {msg}"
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
    return float(np.mean((y - p) ** 2)) if len(y) else None


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))) if len(y) else None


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


def _cluster_codes(clusters):
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    return codes, len(uniq)


def boot_mean_delta(delta_rows, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta_rows, float)
    point = float(np.mean(d)) if len(d) else None
    if len(d) == 0:
        return point, [None, None], 1.0
    codes, C = _cluster_codes(clusters)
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
    codes, C = _cluster_codes(clusters)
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
    codes, C = _cluster_codes(clusters)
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
# 1. Load nfl_games 2018-2026 REG (weather / coaches / scores / lines)
# ---------------------------------------------------------------------------
GCOLS = ["game_id", "season", "game_type", "week", "gameday", "espn", "home_team",
         "away_team", "home_score", "away_score", "total_line", "spread_line",
         "temp", "wind", "roof", "surface", "home_coach", "away_coach"]
games = pd.read_csv(NFL_GAMES, low_memory=False)
for c in GCOLS:
    if c not in games.columns:
        games[c] = np.nan
games = games[GCOLS].copy()
for c in ["season", "week", "home_score", "away_score", "total_line", "temp", "wind"]:
    games[c] = as_num(games[c])
games["date"] = pd.to_datetime(games["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
games["home_team"] = games["home_team"].map(tns)
games["away_team"] = games["away_team"].map(tns)
games["roof_n"] = games["roof"].astype(str).str.lower()
games["surface_n"] = games["surface"].astype(str).str.lower()
games["outdoor"] = games["roof_n"].isin(["outdoors", "open"]).astype(int)
games["total"] = games["home_score"] + games["away_score"]
games["played"] = games["home_score"].notna() & games["away_score"].notna()
g_reg = games[games["game_type"].astype(str) == "REG"].copy()
game_weather = g_reg.drop_duplicates("game_id").set_index("game_id")[
    ["season", "week", "date", "temp", "wind", "roof_n", "surface_n", "outdoor",
     "total_line", "spread_line", "home_team", "away_team", "home_score",
     "away_score", "total", "played", "espn", "home_coach", "away_coach"]].copy()
log(f"nfl_games REG={len(g_reg)} seasons={int(g_reg.season.min())}-{int(g_reg.season.max())}")

# Team-game coach map (2020-2026; coaches are in nfl_games)
coach_rows = []
for side, oth in (("home", "away"), ("away", "home")):
    x = g_reg[g_reg["season"].between(2020, 2026)].copy()
    coach_rows.append(pd.DataFrame({
        "game_id": x["game_id"].astype(str), "team": x[f"{side}_team"],
        "coach": x[f"{side}_coach"].astype(str)}))
coach_map = pd.concat(coach_rows, ignore_index=True).drop_duplicates(["game_id", "team"])

# Team-game final points (for kick points share)
sc_rows = []
sc = g_reg[g_reg["season"].between(2020, 2026) & g_reg["played"]].copy()
for side, oth in (("home", "away"), ("away", "home")):
    sc_rows.append(pd.DataFrame({
        "game_id": sc["game_id"].astype(str), "team": sc[f"{side}_team"].map(tns),
        "pts_for": sc[f"{side}_score"], "pts_against": sc[f"{oth}_score"]}))
sg_team = pd.concat(sc_rows, ignore_index=True)

# ---------------------------------------------------------------------------
# 2. Load PBP 2023-2026 REG + player position map
# ---------------------------------------------------------------------------
PBP_COLS = [
    "game_id", "season", "week", "game_date", "posteam", "defteam", "down", "ydstogo",
    "yardline_100", "play_type", "field_goal_attempt", "kick_distance", "field_goal_result",
    "punt_attempt", "pass_attempt", "rush_attempt", "pass_length", "air_yards",
    "touchdown", "rush_touchdown", "pass_touchdown", "interception", "fumble_lost",
    "rusher_player_id", "temp", "wind", "roof", "surface", "drive", "fixed_drive_result",
    "drive_inside20", "drive_ended_with_score", "qb_kneel", "qb_spike",
    "home_coach", "away_coach",
]
reg_ids = set(g_reg["game_id"].astype(str))
pbp_parts = []
for y in (2023, 2024, 2025, 2026):
    p = PBP_DIR / f"play_by_play_{y}.csv.gz"
    d = pd.read_csv(p, usecols=lambda c: c in PBP_COLS, low_memory=False)
    d["season"] = y
    d["game_id"] = d["game_id"].astype(str)
    pbp_parts.append(d)
pbp = pd.concat(pbp_parts, ignore_index=True)
pbp = pbp[pbp["game_id"].isin(reg_ids)].copy()
for c in ["down", "ydstogo", "yardline_100", "field_goal_attempt", "kick_distance",
          "pass_attempt", "rush_attempt", "touchdown", "rush_touchdown", "pass_touchdown",
          "interception", "fumble_lost", "temp", "wind", "drive_inside20",
          "drive_ended_with_score", "qb_kneel", "qb_spike"]:
    pbp[c] = as_num(pbp[c]) if c in pbp.columns else np.nan
pbp["posteam"] = pbp["posteam"].map(tns)
pbp["defteam"] = pbp["defteam"].map(tns)
pbp["rusher_player_id"] = pbp["rusher_player_id"].astype(str)
log(f"PBP loaded rows={len(pbp)} games={pbp.game_id.nunique()} seasons={sorted(pbp.season.unique().tolist())}")

# Position map from nfl_week 2020-2026 (player_id -> position)
pos_parts = []
for f in sorted(glob.glob(WEEK_GLOB)):
    try:
        w = pd.read_csv(f, usecols=lambda c: c in ["player_id", "position"], low_memory=False)
        pos_parts.append(w)
    except Exception:
        continue
week = pd.concat(pos_parts, ignore_index=True) if pos_parts else pd.DataFrame()
if len(week):
    week["player_id"] = week["player_id"].astype(str)
    pos_map = (week.dropna(subset=["position"]).drop_duplicates(["player_id", "position"])
               .groupby("player_id")["position"].first().to_dict())
else:
    pos_map = {}
pbp["rusher_pos"] = pbp["rusher_player_id"].map(pos_map)
pbp["rusher_is_rb"] = pbp["rusher_pos"].isin(["RB", "FB"]).astype(float)
pbp["rusher_is_qb"] = (pbp["rusher_pos"] == "QB").astype(float)
log(f"position map n={len(pos_map)} week_rows={len(week)}")

# Weather merge (games primary; PBP fallback)
pbp_gw = pbp.groupby("game_id", as_index=False).agg(
    pbp_temp=("temp", "first"), pbp_wind=("wind", "first"),
    pbp_roof=("roof", "first"), pbp_date=("game_date", "first"))
gw = game_weather[["temp", "wind", "roof_n", "outdoor", "date", "season", "week"]].copy()
gw.index.name = "game_id"
gw = gw.reset_index()
gw["game_id"] = gw["game_id"].astype(str)
gw = gw.merge(pbp_gw, on="game_id", how="left")
gw["temp_eff"] = gw["temp"].where(gw["temp"].notna(), gw["pbp_temp"])
gw["wind_eff"] = gw["wind"].where(gw["wind"].notna(), gw["pbp_wind"])
gw["roof_eff"] = gw["roof_n"].where(gw["roof_n"].notna(), gw["pbp_roof"].astype(str).str.lower())
gw["outdoor_eff"] = gw["roof_eff"].isin(["outdoors", "open"]).astype(int)
gw["cold_sev"] = (np.maximum(0, 32 - as_num(gw["temp_eff"]).fillna(60)) / 10.0).where(gw["outdoor_eff"] == 1, 0.0).clip(0, 4)
gw["wind10"] = (np.clip(as_num(gw["wind_eff"]).fillna(5), 0, 25) / 10.0).where(gw["outdoor_eff"] == 1, 0.0).clip(0, 2.5)
gw["freeze_flag"] = ((gw["outdoor_eff"] == 1) & (as_num(gw["temp_eff"]) < 32)).astype(float)
gw["cold_wind"] = gw["cold_sev"] * gw["wind10"]
gw["regime_coldwind"] = ((gw["freeze_flag"] == 1) & (as_num(gw["wind_eff"]) >= 12)).astype(int)
gw["regime_cold"] = (gw["freeze_flag"] == 1).astype(int)
gw["regime_wind"] = ((gw["outdoor_eff"] == 1) & (as_num(gw["wind_eff"]) >= 12)).astype(int)

# ---- FG make logistic (fold-train) for kicking-range shrinkage ----
pbp["fg_made"] = (pbp["field_goal_result"].astype(str).str.lower().str.startswith("made")).astype(float)
pbp_fg = pbp[(pbp["field_goal_attempt"] == 1) & pbp["kick_distance"].notna()].copy()
pbp_fg["kick_distance"] = as_num(pbp_fg["kick_distance"]).clip(15, 70)
pbp_fg = pbp_fg.merge(gw[["game_id", "outdoor_eff", "temp_eff", "wind_eff"]], on="game_id", how="left")
pbp_fg["_cold"] = np.maximum(0.0, 32.0 - as_num(pbp_fg["temp_eff"]).fillna(60).to_numpy()) / 10.0 * pbp_fg["outdoor_eff"].to_numpy()
pbp_fg["_windx"] = np.clip(np.maximum(np.nan_to_num(as_num(pbp_fg["wind_eff"]).fillna(5).to_numpy(), nan=5.0) - 5.0, 0.0) / 10.0, 0.0, 2.0) * pbp_fg["outdoor_eff"].to_numpy()


def fit_fg_shrink(seasons):
    sub = pbp_fg[pbp_fg["season"].isin(seasons) & pbp_fg["outdoor_eff"].eq(1)].copy()
    if len(sub) < 100:
        return {"d_coef": -0.09, "d2_coef": 0.0, "c_cold": 0.0, "c_wind": 0.0, "n": int(len(sub))}
    d = sub["kick_distance"].to_numpy(float)
    X = np.column_stack([d, d * d / 100.0, sub["_cold"], sub["_windx"]])
    m = LogisticRegression(C=1.0, max_iter=2000).fit(X, sub["fg_made"].to_numpy(float))
    b = m.coef_[0]
    return {"d_coef": float(b[0]), "d2_coef": float(b[1]), "c_cold": float(b[2]),
            "c_wind": float(b[3]), "intercept": float(m.intercept_[0]),
            "n": int(len(sub)), "made_rate": float(sub["fg_made"].mean())}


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


def fg_shrink_at(coef, temp_f, wind_mph):
    cold = max(0.0, 32.0 - temp_f) / 10.0
    w10 = min(max(wind_mph, 0.0), 25.0) / 10.0
    return float(fg_shrink_yards(coef, cold, w10))


mechanism_fg_shrink = {
    "fit_seasons": [2023, 2024, 2025],
    "n_fg_attempts": fg_coef_f3["n"],
    "fg_made_rate": fg_coef_f3.get("made_rate"),
    "coef": fg_coef_f3,
    "yard_loss_at_50yd_ref": {k: fg_shrink_at(fg_coef_f3, t, w) for k, t, w in [
        ("32F_10mph", 32, 10), ("22F_10mph", 22, 10), ("12F_10mph", 12, 10),
        ("32F_15mph", 32, 15), ("22F_15mph", 22, 15), ("12F_15mph", 12, 15),
        ("22F_20mph", 22, 20)]},
}

# ---------------------------------------------------------------------------
# 3. PBP game-team mechanism aggregates (2023-2026)
# ---------------------------------------------------------------------------
pbp = pbp.merge(gw[["game_id", "outdoor_eff", "temp_eff", "wind_eff", "cold_sev", "wind10",
                    "freeze_flag", "cold_wind", "regime_coldwind", "regime_cold", "regime_wind"]],
                on="game_id", how="left")

# decision plays (exclude kneels/spikes), 4th down and red-zone / goal-line
dec = pbp[pbp["play_type"].isin(["pass", "run", "punt", "field_goal"])].copy()
dec = dec[~((dec["qb_kneel"] == 1) | (dec["qb_spike"] == 1))]
dec["is_go"] = dec["play_type"].isin(["pass", "run"]).astype(float)
dec["y100"] = as_num(dec["yardline_100"])
dec["dist"] = as_num(dec["ydstogo"])


def _rate_frame(df, mask, name):
    x = df[mask].copy()
    if len(x) == 0:
        return pd.DataFrame(columns=["game_id", "posteam", name, name + "_n"])
    g = x.groupby(["game_id", "posteam"], sort=False)["is_go"].agg(["sum", "count"]).reset_index()
    g[name] = g["sum"] / g["count"]
    g[name + "_n"] = g["count"]
    return g[["game_id", "posteam", name, name + "_n"]]


d4 = dec[dec["down"] == 4]
r_opp = _rate_frame(d4, d4["y100"] <= 60, "go4_opp")
r_mid = _rate_frame(d4, (d4["y100"] >= 20) & (d4["y100"] <= 45), "go4_mid")
r_short = _rate_frame(d4, (d4["dist"] <= 3) & (d4["y100"] <= 60), "go4_short")

# offensive plays / pass-vs-rush / deep / turnovers
off = pbp[pbp["play_type"].isin(["pass", "run"])].copy()
off["y100"] = as_num(off["yardline_100"])
off["is_pass"] = (off["play_type"] == "pass").astype(float)
off["is_rush"] = (off["play_type"] == "run").astype(float)
off["is_to"] = ((off["interception"] == 1) | (off["fumble_lost"] == 1)).astype(float)
g_off = off.groupby(["game_id", "posteam"], sort=False).agg(
    pass_rate=("is_pass", "mean"), rush_att=("is_rush", "sum"),
    pass_att=("is_pass", "sum"), turnover_rate=("is_to", "mean"),
    off_plays=("is_pass", "size")).reset_index()
g_off["pass_rush_ratio"] = g_off["pass_att"] / (g_off["rush_att"] + 1e-6)

# deep pass rate
pa = pbp[pbp["pass_attempt"] == 1].copy()
pa["is_deep"] = (pa["pass_length"].astype(str).str.lower() == "deep").astype(float)
g_deep = pa.groupby(["game_id", "posteam"], sort=False).agg(deep_pass_rate=("is_deep", "mean")).reset_index()

# red-zone / goal-line play mixes
rz = off[off["y100"] <= 20]
g_rz_play = rz.groupby(["game_id", "posteam"], sort=False).agg(
    rz_pass_rate=("is_pass", "mean"), rz_pass_att=("is_pass", "sum"),
    rz_rush_att=("is_rush", "sum")).reset_index()
gl = off[off["y100"] <= 5].copy()
gl["rb_rush"] = (gl["is_rush"] == 1) * gl["rusher_is_rb"]
gl["qb_rush"] = (gl["is_rush"] == 1) * gl["rusher_is_qb"]
g_gl = gl.groupby(["game_id", "posteam"], sort=False).agg(
    gl_plays=("is_rush", "size"), gl_pass_rate=("is_pass", "mean"),
    gl_rush_att=("is_rush", "sum"), gl_rb_rush=("rb_rush", "sum"),
    gl_qb_rush=("qb_rush", "sum"), gl_rush_td=("rush_touchdown", "sum"),
    gl_pass_td=("pass_touchdown", "sum")).reset_index()
g_gl["gl_rush_share"] = g_gl["gl_rush_att"] / g_gl["gl_plays"].clip(lower=1)
g_gl["gl_rb_rush_share"] = g_gl["gl_rb_rush"] / g_gl["gl_rush_att"].clip(lower=1)
g_gl["gl_qb_rush_share"] = g_gl["gl_qb_rush"] / g_gl["gl_rush_att"].clip(lower=1)
g_gl["gl_rush_td_share"] = g_gl["gl_rush_td"] / (g_gl["gl_rush_td"] + g_gl["gl_pass_td"]).clip(lower=1)

# FG attempts / makes / long / kicking points share
g_fg = pbp[pbp["field_goal_attempt"] == 1].copy()
g_fg["is_long"] = (as_num(g_fg["kick_distance"]) >= 45).astype(float)
g_fg["is_made"] = g_fg["fg_made"]
g_fg = g_fg.groupby(["game_id", "posteam"], sort=False).agg(
    fg_att=("field_goal_attempt", "sum"), fg_made=("is_made", "sum"),
    fg_long_att=("is_long", "sum"), fg_long_made=("is_made", lambda s: np.nan)).reset_index()
# fix long made properly
lm = pbp[(pbp["field_goal_attempt"] == 1) & (as_num(pbp["kick_distance"]) >= 45)].groupby(
    ["game_id", "posteam"], sort=False)["fg_made"].sum().rename("fg_long_made").reset_index()
g_fg = g_fg.drop(columns=["fg_long_made"]).merge(lm, on=["game_id", "posteam"], how="left")
g_fg["fg_long_made"] = g_fg["fg_long_made"].fillna(0)

# Drives: RZ TD vs FG conversion
drv = pbp[pbp["posteam"].notna()].copy()
drv["res"] = drv["fixed_drive_result"].astype(str).str.strip().str.lower()
drv_g = drv.groupby(["game_id", "posteam", "drive"], sort=False).agg(
    inside20=("drive_inside20", "max"), res=("res", "first")).reset_index()
drv_g["is_td"] = (drv_g["res"] == "touchdown").astype(float)
drv_g["is_fg"] = drv_g["res"].isin(["field goal", "field goal made", "made field goal"]).astype(float)
drv_g["is_fg_miss"] = drv_g["res"].isin(["missed field goal"]).astype(float)
drv_g["is_rz"] = (as_num(drv_g["inside20"]).fillna(0) > 0).astype(int)
g_drv = drv_g.groupby(["game_id", "posteam"], sort=False).agg(
    n_drives=("is_td", "size"), td_drives=("is_td", "sum"), fg_drives=("is_fg", "sum"),
    rz_drives=("is_rz", "sum")).reset_index()
rzd = drv_g[drv_g["is_rz"] == 1].groupby(["game_id", "posteam"], sort=False).agg(
    rz_n=("is_td", "size"), rz_td=("is_td", "sum"), rz_fg=("is_fg", "sum")).reset_index()
rzd["rz_td_rate"] = rzd["rz_td"] / rzd["rz_n"]
rzd["rz_fg_rate"] = rzd["rz_fg"] / rzd["rz_n"]
g_drv = g_drv.merge(rzd, on=["game_id", "posteam"], how="left")
g_drv["fg_att_pd"] = g_drv["fg_drives"] / g_drv["n_drives"].clip(lower=1)
g_drv["td_pd"] = g_drv["td_drives"] / g_drv["n_drives"].clip(lower=1)

# Assemble team-game
team_game = r_opp.merge(r_mid, on=["game_id", "posteam"], how="outer")
for x in (r_short, g_off, g_deep, g_rz_play, g_gl, g_fg, g_drv):
    team_game = team_game.merge(x, on=["game_id", "posteam"], how="outer")
team_game = team_game.rename(columns={"posteam": "team"})
team_game["fg_long_att_pd"] = team_game["fg_long_att"] / team_game["n_drives"].clip(lower=1)
team_game = team_game.merge(sg_team, on=["game_id", "team"], how="left")
team_game["kick_pts_share"] = (3.0 * as_num(team_game["fg_made"]).fillna(0)) / as_num(team_game["pts_for"]).clip(lower=1)
team_game = team_game.merge(gw[["game_id", "season", "week", "date", "outdoor_eff", "temp_eff",
                                 "wind_eff", "cold_sev", "wind10", "freeze_flag", "cold_wind",
                                 "regime_coldwind", "regime_cold", "regime_wind"]],
                            on="game_id", how="left")
team_game["date"] = team_game["date"].fillna("")
# attach coach (team's head coach that game)
team_game = team_game.merge(coach_map, on=["game_id", "team"], how="left")
team_game["coach"] = team_game["coach"].fillna("UNK")
team_game = team_game.sort_values(["team", "date", "game_id"]).reset_index(drop=True)


def causal_prior(df, group_col, metric, k=K_SH):
    """Strictly prior-date causal smoothed prior by group_col."""
    d = df.sort_values(["date", "game_id"]).copy()
    m = as_num(d[metric])
    tmp = pd.DataFrame({"date": d["date"].values, "group": d[group_col].astype(str).values,
                        "gid": d["game_id"].astype(str).values, "m": m.values})
    # league prior by date: expanding mean of daily means strictly before date
    daily = tmp.groupby("date")["m"].mean().sort_index()
    lg = daily.shift(1).expanding(min_periods=1).mean().bfill()
    tmp["lg"] = tmp["date"].map(lg)
    tmp = tmp.sort_values(["group", "date", "gid"]).reset_index(drop=True)
    grp = tmp.groupby("group", sort=False)
    tmp["n_prev"] = grp.cumcount().astype(float)
    tmp["sum_prev"] = grp["m"].cumsum() - tmp["m"]
    out = (tmp["sum_prev"] + k * tmp["lg"]) / (tmp["n_prev"] + k)
    # rows with no prior (n_prev==0) fall back to league prior
    out = np.where(tmp["n_prev"].to_numpy() == 0, tmp["lg"].to_numpy(), out.to_numpy())
    return pd.DataFrame({"game_id": tmp["gid"], group_col: tmp["group"], f"pf_{metric}": out})


# team priors by (game_id, team)
tp_frames = []
for m in PRIOR_METRICS:
    if m in team_game.columns:
        p = causal_prior(team_game, "team", m).rename(columns={"team": "team"})
        tp_frames.append(p)
team_prior = tp_frames[0]
for p in tp_frames[1:]:
    team_prior = team_prior.merge(p, on=["game_id", "team"], how="outer")

# coach priors by (game_id, coach) -> merge to team-game by coach
cp_frames = []
for m in COACH_METRICS:
    if m in team_game.columns:
        cp_frames.append(causal_prior(team_game, "coach", m))
coach_prior = cp_frames[0]
for p in cp_frames[1:]:
    coach_prior = coach_prior.merge(p, on=["game_id", "coach"], how="outer")
coach_prior = coach_prior.rename(columns={f"pf_{m}": f"cp_{m}" for m in COACH_METRICS})

# attach coach priors to team_game and merge into team_prior
team_game = team_game.merge(coach_prior, on=["game_id", "coach"], how="left")
cp_cols = ["game_id", "team"] + [f"cp_{m}" for m in COACH_METRICS]
team_prior = team_prior.merge(team_game[cp_cols], on=["game_id", "team"], how="left")

# opponent priors
opp_rows = []
tg_teams = team_game[["game_id", "team"]].dropna().drop_duplicates()
for gid, grp_g in tg_teams.groupby("game_id", sort=False):
    ts = grp_g["team"].tolist()
    if len(ts) >= 2:
        for a, b in ((ts[0], ts[1]), (ts[1], ts[0])):
            opp_rows.append({"game_id": gid, "team": a, "opponent": b})
opp_map = pd.DataFrame(opp_rows).drop_duplicates(["game_id", "team"])
team_prior = team_prior.merge(opp_map, on=["game_id", "team"], how="left")
opp_prior = team_prior[["game_id", "team"] + ["pf_" + m for m in PRIOR_METRICS if "pf_" + m in team_prior.columns] +
                        ["cp_" + m for m in COACH_METRICS if "cp_" + m in team_prior.columns]].copy()
opp_prior = opp_prior.rename(columns={"team": "opponent"})
opp_prior.columns = [("opp_" + c if c not in ("game_id", "opponent") else c) for c in opp_prior.columns]
team_prior = team_prior.merge(opp_prior, on=["game_id", "opponent"], how="left")
log(f"PBP team_game rows={len(team_game)} team_prior rows={len(team_prior)} games={team_prior.game_id.nunique()}")

# ---------------------------------------------------------------------------
# 4. Mechanism diagnostics: cold/wind vs warm, coach aggression interactions
# ---------------------------------------------------------------------------
mech = team_game.merge(gw[["game_id", "outdoor_eff", "cold_sev", "wind10", "freeze_flag",
                           "cold_wind", "regime_coldwind", "regime_cold", "regime_wind"]],
                       on="game_id", how="left", suffixes=("", "_gw"))
mech["outdoor_eff"] = mech["outdoor_eff_gw"].fillna(mech["outdoor_eff_y"] if "outdoor_eff_y" in mech.columns else 0)

MECH_METRICS = [
    ("go4_opp", "4th_down_go_opp_territory"),
    ("go4_mid", "4th_down_go_20_45_ydline"),
    ("go4_short", "4th_down_go_short_yardage"),
    ("rz_td_rate", "red_zone_td_rate"),
    ("rz_fg_rate", "red_zone_fg_rate"),
    ("rz_pass_rate", "red_zone_pass_rate"),
    ("gl_rush_share", "goalline_rush_share"),
    ("gl_rb_rush_share", "goalline_rb_rush_share"),
    ("gl_qb_rush_share", "goalline_qb_rush_share"),
    ("gl_rush_td_share", "goalline_rush_td_share"),
    ("gl_pass_rate", "goalline_pass_rate"),
    ("pass_rate", "pass_attempt_rate"),
    ("pass_rush_ratio", "pass_vs_rush_attempt_ratio"),
    ("fg_att_pd", "fg_attempts_per_drive"),
    ("fg_long_att_pd", "long_fg_attempts_per_drive"),
    ("kick_pts_share", "kicking_points_share"),
    ("td_pd", "td_drives_per_drive"),
    ("deep_pass_rate", "deep_pass_rate"),
    ("turnover_rate", "turnover_rate"),
]
mech_res = {}
for metric, label in MECH_METRICS:
    if metric not in mech.columns:
        continue
    sub = mech[mech[metric].notna()].copy()
    eff, ci, ple0 = boot_diff_groups(sub[metric].to_numpy(float), sub["regime_coldwind"].fillna(0).astype(int).to_numpy(),
                                     sub["game_id"].astype(str).to_numpy(), B=B_BOOT, seed=SEED + 11)
    sub["cw"] = sub["regime_coldwind"].fillna(0).astype(int) == 1
    mech_res[label] = {
        "n_game_teams": int(len(sub)),
        "n_coldwind": int(sub["cw"].sum()),
        "coldwind_mean": float(sub[sub["cw"]][metric].mean()) if sub["cw"].any() else None,
        "warm_mean": float(sub[~sub["cw"]][metric].mean()) if (~sub["cw"]).any() else None,
        "diff": eff, "ci95_gid": ci, "p_le0": ple0,
    }

# Cold-only and wind-only regime diffs for the 4th-down / RZ / goal-line / FG metrics
regime_block = {}
for rname, rcol in [("cold_lt32_outdoor", "regime_cold"), ("wind_ge12_outdoor", "regime_wind"),
                    ("cold_and_wind", "regime_coldwind")]:
    regime_block[rname] = {}
    for metric, label in MECH_METRICS:
        if metric not in mech.columns:
            continue
        sub = mech[mech[metric].notna()].copy()
        eff, ci, ple0 = boot_diff_groups(sub[metric].to_numpy(float), sub[rcol].fillna(0).astype(int).to_numpy(),
                                         sub["game_id"].astype(str).to_numpy(), B=B_BOOT, seed=SEED + 17)
        regime_block[rname][label] = {
            "n": int(len(sub)), "n_regime": int(sub[rcol].fillna(0).astype(int).sum()),
            "regime_mean": float(sub[sub[rcol].fillna(0).astype(int) == 1][metric].mean()) if sub[rcol].fillna(0).astype(int).sum() else None,
            "other_mean": float(sub[sub[rcol].fillna(0).astype(int) == 0][metric].mean()) if (sub[rcol].fillna(0).astype(int) == 0).sum() else None,
            "diff": eff, "ci95_gid": ci, "p_le0": ple0,
        }

# Coach-aggression interaction: cold/wind x high-vs-low coach go prior / RZ pass prior
coach_inter = {}
mech2 = mech.copy()
for m in COACH_METRICS:
    mech2[f"cp_{m}"] = as_num(mech2.get(f"cp_{m}", np.nan))
if mech2["cp_go4_mid"].notna().sum() > 50:
    thr_go = float(mech2["cp_go4_mid"].median())
    thr_rzp = float(mech2["cp_rz_pass_rate"].median()) if mech2["cp_rz_pass_rate"].notna().any() else 0.5
    cw = mech2["regime_coldwind"].fillna(0).astype(int) == 1
    high_go = mech2["cp_go4_mid"] >= thr_go
    high_rzp = mech2["cp_rz_pass_rate"] >= thr_rzp
    for mname, label, grpdef in [
        ("go4_mid", "go4_mid|coldwind_highGoCoach_vs_low", cw & high_go),
        ("go4_mid", "go4_mid|all_highGoCoach_vs_low", high_go),
        ("rz_td_rate", "rz_td|coldwind_highGoCoach_vs_low", cw & high_go),
        ("rz_pass_rate", "rz_pass|coldwind_highRZPassCoach_vs_low", cw & high_rzp),
        ("rz_td_rate", "rz_td|coldwind_highRZPassCoach_vs_low", cw & high_rzp),
        ("gl_rb_rush_share", "gl_rb|coldwind_highRZPassCoach_vs_low", cw & high_rzp),
        ("fg_att_pd", "fg_att_pd|coldwind_highGoCoach_vs_low", cw & high_go),
    ]:
        if mname not in mech2.columns:
            continue
        sub = mech2[mech2[mname].notna()].copy()
        g = grpdef.loc[sub.index].astype(int).to_numpy()
        eff, ci, ple0 = boot_diff_groups(sub[mname].to_numpy(float), g,
                                         sub["game_id"].astype(str).to_numpy(), B=B_BOOT, seed=SEED + 23)
        coach_inter[label] = {
            "n": int(len(sub)), "n_high": int(g.sum()), "n_low": int((1 - g).sum()),
            "high_mean": float(sub[mname].to_numpy(float)[g == 1].mean()) if (g == 1).any() else None,
            "low_mean": float(sub[mname].to_numpy(float)[g == 0].mean()) if (g == 0).any() else None,
            "diff": eff, "ci95_gid": ci, "p_le0": ple0,
        }

# Play-level logistic: 4th-down go in 20-45 window on weather x coach aggression
reg_logit = {}
try:
    d4m = d4[(d4["y100"] >= 20) & (d4["y100"] <= 45)].merge(
        team_game[["game_id", "team", "cp_go4_mid", "cp_rz_pass_rate", "rz_td_rate", "fg_att_pd"]],
        left_on=["game_id", "posteam"], right_on=["game_id", "team"], how="left")
    d4m = d4m[d4m["cp_go4_mid"].notna()].copy()
    if len(d4m) > 200:
        X = np.column_stack([
            d4m["cold_sev"].fillna(0).to_numpy(float),
            d4m["wind10"].fillna(0).to_numpy(float),
            (d4m["cold_sev"].fillna(0) * d4m["wind10"].fillna(0)).to_numpy(float),
            d4m["cp_go4_mid"].to_numpy(float),
            (d4m["cold_sev"].fillna(0) * d4m["cp_go4_mid"]).to_numpy(float),
            (d4m["wind10"].fillna(0) * d4m["cp_go4_mid"]).to_numpy(float),
            d4m["dist"].fillna(5).to_numpy(float),
            d4m["y100"].fillna(35).to_numpy(float),
        ])
        names = ["cold_sev", "wind10", "cold_x_wind", "coach_go_prior",
                 "cold_x_coach_go", "wind_x_coach_go", "ydstogo", "yardline_100"]
        mu, sd = X.mean(0), X.std(0)
        sd = np.where(sd > 1e-9, sd, 1.0)
        Z = np.clip((X - mu) / sd, -8, 8)
        lr = LogisticRegression(C=0.5, max_iter=2000).fit(Z, d4m["is_go"].to_numpy(float))
        reg_logit["go4_mid_play_logit"] = {
            "n": int(len(d4m)), "go_rate": float(d4m["is_go"].mean()),
            "coef_std": dict(zip(names, [float(x) for x in lr.coef_[0]])),
        }
except Exception as e:
    reg_logit["go4_mid_play_logit_error"] = str(e)

# Drive-level logistic: RZ TD vs not on RZ drives (cold/wind + coach priors)
try:
    rz_all = drv_g[drv_g["is_rz"] == 1].merge(
        team_game[["game_id", "team", "cp_rz_pass_rate", "cp_go4_mid"]],
        left_on=["game_id", "posteam"], right_on=["game_id", "team"], how="left")
    rz_all = rz_all.merge(gw[["game_id", "cold_sev", "wind10", "freeze_flag", "cold_wind", "outdoor_eff"]],
                          on="game_id", how="left")
    rz_all = rz_all[rz_all["cold_sev"].notna() & rz_all["cp_rz_pass_rate"].notna()].copy()
    if len(rz_all) > 200:
        X = np.column_stack([
            rz_all["cold_sev"].to_numpy(float), rz_all["wind10"].to_numpy(float),
            (rz_all["cold_sev"] * rz_all["wind10"]).to_numpy(float),
            rz_all["cp_rz_pass_rate"].to_numpy(float),
            (rz_all["cold_sev"] * rz_all["cp_rz_pass_rate"]).to_numpy(float),
            (rz_all["wind10"] * rz_all["cp_rz_pass_rate"]).to_numpy(float),
        ])
        names = ["cold_sev", "wind10", "cold_x_wind", "coach_rz_pass",
                 "cold_x_coach_rz_pass", "wind_x_coach_rz_pass"]
        mu, sd = X.mean(0), X.std(0)
        sd = np.where(sd > 1e-9, sd, 1.0)
        Z = np.clip((X - mu) / sd, -8, 8)
        lr = LogisticRegression(C=0.5, max_iter=2000).fit(Z, rz_all["is_td"].to_numpy(float))
        reg_logit["rz_td_drive_logit"] = {
            "n": int(len(rz_all)), "td_rate": float(rz_all["is_td"].mean()),
            "coef_std": dict(zip(names, [float(x) for x in lr.coef_[0]])),
        }
except Exception as e:
    reg_logit["rz_td_drive_logit_error"] = str(e)

log(f"mechanism go4_mid coldwind={fnum(mech_res['4th_down_go_20_45_ydline']['coldwind_mean'],3)} "
    f"warm={fnum(mech_res['4th_down_go_20_45_ydline']['warm_mean'],3)} "
    f"diff={fnum(mech_res['4th_down_go_20_45_ydline']['diff'],3)}; "
    f"rz_td coldwind={fnum(mech_res['red_zone_td_rate']['coldwind_mean'],3)} warm={fnum(mech_res['red_zone_td_rate']['warm_mean'],3)}; "
    f"fg_long_pd diff={fnum(mech_res['long_fg_attempts_per_drive']['diff'],4)}")

# ---------------------------------------------------------------------------
# 5. Historical real-vig panel (book_2023_2025): F1/F2 walk-forward
# ---------------------------------------------------------------------------
import pyarrow.parquet as pq
schema_cols = set(pq.ParquetFile(CLEAN).schema_arrow.names)
CLEAN_COLS = [
    "gid", "date", "team", "opponent", "market", "line", "actual", "y", "source",
    "nfl_season", "market_p", "over_decimal", "under_decimal", "modal", "alt_dir",
    "roof", "surface", "temp", "wind", "total_line", "spread_line", "team_implied_total",
    "team_spread", "abs_spread", "home_flag", "div_game", "weekday_night", "team_rest",
    "dome", "roof_outdoors", "position", "is_qb", "is_rb", "is_wr", "is_te",
    "games_played_prior", "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
    "receptions_ewm5", "receiving_yards_ewm5", "receiving_yards_ewm10",
    "rushing_yards_ewm5", "rushing_yards_ewm10", "snap_pct_ewm5", "target_share_ewm5",
    "air_yards_share_ewm5", "wopr_ewm5", "adot_ewm5", "rz_carries_ewm5", "rz_targets_ewm5",
    "inside5_carries_ewm5", "inside5_targets_ewm5", "rz_carry_share_ewm5",
    "rz_target_share_ewm5", "inside5_carry_share_ewm5", "team_pass_rate_ewm5",
    "team_pass_rate_pbp_ewm5", "team_epa_per_play_ewm5", "opp_def_epa_per_play_ewm5",
    "opp_def_pass_epa_per_play_ewm5", "pass_epa_per_att_ewm5", "rush_epa_per_carry_ewm5",
    "rec_epa_per_target_ewm5",
]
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
panel["position"] = panel.get("position", pd.Series([""] * len(panel))).astype(str).str.upper()
panel = panel[panel["y"].notna() & panel["ask"].gt(0) & panel["ask"].lt(1) &
              panel["market_p"].between(1e-3, 1 - 1e-3) &
              panel["line"].notna() & panel["vig"].le(0.05)].copy()
log(f"hist real-vig panel rows={len(panel)} seasons={panel.nfl_season.value_counts().sort_index().to_dict()} "
    f"markets={panel.market.value_counts().to_dict()} rungs={panel.rung_group.value_counts().to_dict()}")

# merge team/opponent/coach priors
T_PRIOR_COLS = [f"pf_{m}" for m in PRIOR_METRICS if f"pf_{m}" in team_prior.columns] + \
               [f"cp_{m}" for m in COACH_METRICS if f"cp_{m}" in team_prior.columns]
tp_off = team_prior[["game_id", "team"] + T_PRIOR_COLS].copy()
tp_off.columns = ["gid", "team"] + ["go_" + c for c in T_PRIOR_COLS]
tp_opp = team_prior[["game_id", "team"] + T_PRIOR_COLS + [f"opp_{c}" for c in T_PRIOR_COLS if f"opp_{c}" in team_prior.columns]].copy()
tp_opp_cols = ["gid", "opponent"] + ["oppgo_" + c for c in T_PRIOR_COLS] + \
              [f"opp_opp_{c}" for c in T_PRIOR_COLS if f"opp_{c}" in team_prior.columns]
tp_opp.columns = tp_opp_cols
panel = panel.merge(tp_off, on=["gid", "team"], how="left")
panel = panel.merge(tp_opp, on=["gid", "opponent"], how="left")
for c in panel.columns:
    if c.startswith(("go_", "oppgo_")):
        panel[c] = as_num(panel[c]).fillna(0.0)

# weather fallback from nfl_games
gw_map = game_weather[["temp", "wind", "roof_n", "outdoor"]].rename(
    columns={"temp": "g_temp", "wind": "g_wind", "roof_n": "g_roof", "outdoor": "g_outdoor"})
gw_map.index = gw_map.index.astype(str)
panel = panel.merge(gw_map, left_on="gid", right_index=True, how="left")
panel["temp_f"] = as_num(panel["temp"]).where(as_num(panel["temp"]).notna(), panel["g_temp"])
panel["wind_mph"] = as_num(panel["wind"]).where(as_num(panel["wind"]).notna(), panel["g_wind"])
panel["outdoor_eff"] = panel["outdoor"].astype(int)
# if roof from clean is missing, use games outdoor
panel["outdoor_eff"] = np.where(panel["roof"].astype(str).str.lower().isin(["nan", "none", ""]),
                                as_num(panel["g_outdoor"]).fillna(panel["outdoor_eff"]).astype(int),
                                panel["outdoor_eff"])
panel["temp_missing"] = (panel["outdoor_eff"] == 1) & panel["temp_f"].isna()
panel["wind_missing"] = (panel["outdoor_eff"] == 1) & panel["wind_mph"].isna()

panel["log_line"] = np.log1p(np.clip(as_num(panel["line"]).fillna(0), 0, None))
BASE_FEATS = [c for c in [
    "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10", "receptions_ewm5",
    "receiving_yards_ewm5", "receiving_yards_ewm10", "rushing_yards_ewm5",
    "rushing_yards_ewm10", "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5",
    "wopr_ewm5", "adot_ewm5", "rz_carries_ewm5", "rz_targets_ewm5",
    "inside5_carries_ewm5", "inside5_targets_ewm5", "rz_carry_share_ewm5",
    "rz_target_share_ewm5", "inside5_carry_share_ewm5", "team_pass_rate_ewm5",
    "team_pass_rate_pbp_ewm5", "team_epa_per_play_ewm5", "opp_def_epa_per_play_ewm5",
    "opp_def_pass_epa_per_play_ewm5", "pass_epa_per_att_ewm5", "rush_epa_per_carry_ewm5",
    "rec_epa_per_target_ewm5", "team_implied_total", "total_line", "spread_line",
    "team_spread", "abs_spread", "home_flag", "div_game", "weekday_night", "team_rest",
    "games_played_prior", "line", "log_line", "is_qb", "is_rb", "is_wr", "is_te",
    "dome", "roof_outdoors"] if c in panel.columns]
for c in BASE_FEATS:
    panel[c] = as_num(panel[c]).fillna(0.0)

GO_FEATS = ["go_" + c for c in T_PRIOR_COLS] + \
           [c for c in panel.columns if c.startswith("oppgo_")]
for c in GO_FEATS:
    panel[c] = as_num(panel[c]).fillna(0.0)
WX_FEATS = ["outdoor_eff", "cold_sev", "wind10", "freeze_flag", "cold_wind",
            "fg_shrink_yards", "grass", "temp_missing"]
CREAT_FEATS = ["wx_shrink_x_go_mid", "wx_shrink_x_rz_td", "wx_shrink_x_fg_att",
               "cold_x_coach_go", "wind_x_coach_rzpass", "cold_x_gl_rb", "cold_x_rz_pass",
               "freeze_x_rb", "cold_x_rb", "cold_x_qb", "cold_x_rush_ewm", "wind_x_pass_rate",
               "cold_x_go4_short", "cold_x_rz_td_rate", "cold_x_fg_long", "wind_x_fg_att",
               "cold_x_coach_rz", "triple_cold_wind_coach", "cold_x_gl_pass",
               "implied_wx_resid"]
FEAT_SETS = {
    "M_OFFSET": ["logit_market"],
    "M_WX": ["logit_market"] + BASE_FEATS + WX_FEATS,
    "M_WX_RZ": ["logit_market"] + BASE_FEATS + WX_FEATS + GO_FEATS,
    "M_T2735U": ["logit_market"] + BASE_FEATS + WX_FEATS + GO_FEATS + CREAT_FEATS,
}
VARIANT_ORDER = ["M_OFFSET", "M_WX", "M_WX_RZ", "M_T2735U", "M_LGBM"]


def add_wx(df, fg_coef, train_df):
    d = df.copy()
    tr = train_df
    out_tr = tr[tr["outdoor_eff"] == 1]
    t_med = float(as_num(out_tr["temp_f"]).median()) if as_num(out_tr["temp_f"]).notna().any() else 55.0
    w_med = float(as_num(out_tr["wind_mph"]).median()) if as_num(out_tr["wind_mph"]).notna().any() else 7.0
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
    d["temp_missing"] = (d["outdoor_eff"] == 1) & as_num(d["temp_f"]).isna()
    return d


def add_fold_features(df, fg_coef, train_df):
    d = add_wx(df, fg_coef, train_df)
    d["grass"] = as_num(d.get("grass", 0)).fillna(0)
    for c in GO_FEATS:
        d[c] = as_num(d.get(c, 0)).fillna(0.0)
    # implied total weather residual, learned on train only
    ycol = "team_implied_total"
    if ycol in train_df.columns and as_num(train_df[ycol]).notna().sum() > 100:
        tr_f = add_wx(train_df, fg_coef, train_df)
        zc = [c for c in ["cold_sev", "wind10", "cold_wind", "fg_shrink_yards", "total_line",
                          "abs_spread", "outdoor_eff", "freeze_flag"] if c in tr_f.columns]
        Xtr = tr_f[zc].to_numpy(float)
        ytr = as_num(tr_f[ycol]).to_numpy(float)
        ok = np.isfinite(ytr) & np.all(np.isfinite(Xtr), axis=1)
        if ok.sum() >= 100:
            lin = LinearRegression().fit(Xtr[ok], ytr[ok])
            Xd = d[[c for c in zc if c in d.columns]].to_numpy(float)
            d["implied_wx_resid"] = as_num(d[ycol]).to_numpy(float) - lin.predict(Xd)
        else:
            d["implied_wx_resid"] = 0.0
    else:
        d["implied_wx_resid"] = 0.0
    # creative interactions (t2735u)
    d["wx_shrink_x_go_mid"] = d["fg_shrink_yards"] * d["go_pf_go4_mid"]
    d["wx_shrink_x_rz_td"] = d["fg_shrink_yards"] * d["go_pf_rz_td_rate"]
    d["wx_shrink_x_fg_att"] = d["fg_shrink_yards"] * d["go_pf_fg_att_pd"]
    d["cold_x_coach_go"] = d["cold_sev"] * d["go_cp_go4_mid"]
    d["wind_x_coach_rzpass"] = d["wind10"] * d["go_cp_rz_pass_rate"]
    d["cold_x_gl_rb"] = d["cold_sev"] * d["go_pf_gl_rb_rush_share"]
    d["cold_x_rz_pass"] = d["cold_sev"] * d["go_pf_rz_pass_rate"]
    d["freeze_x_rb"] = d["freeze_flag"] * as_num(d.get("is_rb", 0)).fillna(0)
    d["cold_x_rb"] = d["cold_sev"] * as_num(d.get("is_rb", 0)).fillna(0)
    d["cold_x_qb"] = d["cold_sev"] * as_num(d.get("is_qb", 0)).fillna(0)
    d["cold_x_rush_ewm"] = d["cold_sev"] * as_num(d.get("rushing_yards_ewm5", 0)).fillna(0).clip(0, 150) / 100.0
    d["wind_x_pass_rate"] = d["wind10"] * d["go_pf_pass_rate"]
    d["cold_x_go4_short"] = d["cold_sev"] * d["go_pf_go4_short"]
    d["cold_x_rz_td_rate"] = d["cold_sev"] * d["go_pf_rz_td_rate"]
    d["cold_x_fg_long"] = d["cold_sev"] * d["go_pf_fg_long_att_pd"]
    d["wind_x_fg_att"] = d["wind10"] * d["go_pf_fg_att_pd"]
    d["cold_x_coach_rz"] = d["cold_sev"] * d["go_cp_rz_pass_rate"]
    d["triple_cold_wind_coach"] = d["cold_wind"] * d["go_cp_go4_mid"]
    d["cold_x_gl_pass"] = d["cold_sev"] * d["go_pf_gl_pass_rate"]
    for c in WX_FEATS + CREAT_FEATS:
        d[c] = as_num(d[c]).fillna(0.0)
    d["logit_market"] = logit(d["market_p"].to_numpy(float))
    return d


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
        cnt = tr.groupby("gid")["y"].transform("size").to_numpy(float)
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


FOLDS = [("F1", [2023], 2024, fg_coef_f1), ("F2", [2023, 2024], 2025, fg_coef_f2)]
TARGETS = [f"{mk}_{rg}" for mk in MARKETS for rg in ("main", "alt")]
formal_cells = []
fold_summaries = {}
oos_primary = []

for fold, train_seasons, test_season, fg_coef in FOLDS:
    fold_summaries[fold] = {"train_seasons": train_seasons, "test_season": test_season,
                            "targets": {}, "n_gid_overlap_total": 0}
    for target in TARGETS:
        mk, rg = target.rsplit("_", 1)
        base_all = panel[panel["market"] == mk].copy()
        tr0 = base_all[base_all["nfl_season"].isin(train_seasons)].copy()
        te0 = base_all[base_all["nfl_season"] == test_season].copy()
        if rg in ("main", "alt"):
            tr0 = tr0[tr0["rung_group"] == rg]
            te0 = te0[te0["rung_group"] == rg]
        tr = add_fold_features(tr0, fg_coef, tr0)
        te_all = add_fold_features(te0, fg_coef, tr0)
        gid_overlap = len(set(tr["gid"]) & set(te_all["gid"]))
        fold_summaries[fold]["n_gid_overlap_total"] += gid_overlap
        assert gid_overlap == 0, f"gid overlap {fold} {target}"
        te_band = te_all[(te_all["ask"] >= BAND_LO) & (te_all["ask"] <= BAND_HI)].copy()
        y_all = te_all["y"].to_numpy(float)
        pm_all = te_all["market_p"].to_numpy(float)
        ask_all = te_all["ask"].to_numpy(float)
        gid_cl_all = te_all["gid"].astype(str).to_numpy()
        date_cl_all = te_all["date_et"].astype(str).to_numpy()
        y_b = te_band["y"].to_numpy(float)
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
            d_b = (y_all - pm_all) ** 2 - (y_all - p_all) ** 2
            pmm = np.clip(pm_all, 1e-6, 1 - 1e-6)
            pmod = np.clip(p_all, 1e-6, 1 - 1e-6)
            d_l = (-(y_all * np.log(pmm) + (1 - y_all) * np.log(1 - pmm))) - \
                  (-(y_all * np.log(pmod) + (1 - y_all) * np.log(1 - pmod)))
            fsum["variants"][vname] = {
                "n_features": len(cols), "brier_market": bm, "brier_model": bmod,
                "delta_brier": bm - bmod, "logloss_market": lm, "logloss_model": lmod,
                "delta_logloss": lm - lmod,
                "n_selected": int(sel.sum()),
                "hit_rate_selected": float(y_b[sel].mean()) if sel.sum() else None,
                "mean_p_model_minus_ask": float(np.mean(p_all - ask_all)),
            }
            for metric, d_, base_m, mod_m in [("brier", d_b, bm, bmod), ("logloss", d_l, lm, lmod)]:
                for clname, clvals in [("gid", gid_cl_all), ("date_et", date_cl_all)]:
                    eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT, seed=SEED + 500 + len(formal_cells))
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
                    "date_et": date_cl_b, "y": y_b, "market_p": ask_b,
                    "p_model": p_band, "ask": ask_b, "fee": fee_b, "selected": sel,
                    "line": te_band["line"].to_numpy(float),
                }))
        fold_summaries[fold]["targets"][target] = fsum
    log(f"{fold}: train={train_seasons} test={test_season} targets={len(TARGETS)} "
        f"gid_overlap={fold_summaries[fold]['n_gid_overlap_total']}")

# Outdoor-only subset cells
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
        gid_cl = te_all["gid"].astype(str).to_numpy()
        date_cl = te_all["date_et"].astype(str).to_numpy()
        te_band = te_all[(te_all["ask"] >= BAND_LO) & (te_all["ask"] <= BAND_HI)].copy()
        y_b = te_band["y"].to_numpy(float)
        ask_b = te_band["ask"].to_numpy(float)
        fee_b = ceil_fee_1c(ask_b)
        gid_b = te_band["gid"].astype(str).to_numpy()
        date_b = te_band["date_et"].astype(str).to_numpy()
        for vname in ("M_WX", "M_WX_RZ", "M_T2735U"):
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
                    eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT, seed=SEED + 2500 + len(formal_cells))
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
# 6. 2018-2025 mechanism check on nfl_games: kicking points share / FG rate
#    (team totals only; outcome-side mechanism, no market claim)
# ---------------------------------------------------------------------------
# Field goal attempts / long FG cannot be recovered from nfl_games directly;
# use PBP 2023-2026 for FG and nfl_games 2018-2025 for total/score composition.
# Report scoring-composition regime diagnostic across 2018-2025 games.
gm = g_reg[g_reg["season"].between(2018, 2025) & g_reg["played"]].copy()
gm["outdoor"] = gm["outdoor"].astype(int)
gm["cold_sev"] = (np.maximum(0, 32 - gm["temp"].fillna(60)) / 10.0 * gm["outdoor"]).clip(0, 4)
gm["wind10"] = (np.clip(gm["wind"].fillna(5), 0, 25) / 10.0 * gm["outdoor"]).clip(0, 2.5)
gm["freeze_flag"] = ((gm["outdoor"] == 1) & (gm["temp"] < 32)).astype(float)
gm["cold_wind"] = gm["cold_sev"] * gm["wind10"]
gm["regime_coldwind"] = ((gm["freeze_flag"] == 1) & (gm["wind"] >= 12)).astype(int)
gm["total_resid"] = gm["total"] - gm["total_line"]
gm_res = {}
for label, cond in [("coldwind", gm["regime_coldwind"] == 1),
                    ("cold_lt32_outdoor", gm["freeze_flag"] == 1),
                    ("wind_ge12_outdoor", (gm["outdoor"] == 1) & (gm["wind"] >= 12))]:
    sub = gm[cond]
    base = gm[~cond]
    gm_res[label] = {
        "n": int(len(sub)), "mean_total": float(sub["total"].mean()) if len(sub) else None,
        "mean_total_line": float(sub["total_line"].mean()) if len(sub) else None,
        "mean_resid_actual_minus_line": float((sub["total"] - sub["total_line"]).mean()) if len(sub) else None,
        "var_resid": float((sub["total"] - sub["total_line"]).var()) if len(sub) > 1 else None,
        "base_n": int(len(base)),
        "base_mean_resid": float((base["total"] - base["total_line"]).mean()) if len(base) else None,
        "base_var_resid": float((base["total"] - base["total_line"]).var()) if len(base) > 1 else None,
    }
log(f"nfl_games 2018-2025 scoring composition: coldwind n={gm_res['coldwind']['n']} "
    f"mean_resid={fnum(gm_res['coldwind']['mean_resid_actual_minus_line'],2)} "
    f"base={fnum(gm_res['coldwind']['base_mean_resid'],2)}")

# ---------------------------------------------------------------------------
# 7. F3 Dec-2026 real Kalshi NFL totals panel + coverage audit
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
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE '{ET}')::DATE) AS et_dates,
 count(DISTINCT (CAST(snapshot_ts_utc AS TIMESTAMPTZ) AT TIME ZONE '{ET}')::DATE) AS snapshot_et_dates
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
close_map = f3_close.drop_duplicates(["ticker", "side_l"]).set_index(["ticker", "side_l"])["p_mkt_snap"]
f3_entry["p_mkt_close"] = [close_map.get((t, s), np.nan) for t, s in zip(f3_entry["ticker"], f3_entry["side_l"])]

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

# Weather pre-tip forecast files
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
            "game_id_s": gid, "weather_snap": snap,
            "wx_temp": float(obj["hourly"]["temperature_2m"][idx]),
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
f3_entry["abs_spread"] = 3.0
f3_entry["total_line"] = as_num(f3_entry["game_total_line"]).fillna(f3_entry["game_total_line"])
f3_entry["total_line"] = f3_entry["total_line"].fillna(as_num(f3_entry["line"]))
f3_entry["y_yes"] = np.where(f3_entry["played"] & f3_entry["game_total"].notna() & f3_entry["line"].notna(),
                             (f3_entry["game_total"] > f3_entry["line"]).astype(float), np.nan)
f3_entry["y"] = np.where(f3_entry["side_l"] == "yes", f3_entry["y_yes"], 1.0 - f3_entry["y_yes"])
f3_entry_settled = f3_entry[f3_entry["y"].notna()].copy()

# F3 total model: weather Gaussian (fit on 2018-2025 nfl_games for totals) + red-zone conversion shift
def _fit_total_gauss(df, wx=True):
    mu_cols = ["total_line", "abs_spread"] + (["cold_sev", "wind10", "freeze_flag",
                                               "freeze_wind", "fg_shrink_yards"] if wx else [])
    Xmu = df[mu_cols].to_numpy(float)
    y = df["total"].to_numpy(float)
    mu_m, mu_s = Xmu.mean(0), Xmu.std(0)
    mu_s = np.where(mu_s > 1e-9, mu_s, 1.0)
    Zmu = (Xmu - mu_m) / mu_s
    k = Zmu.shape[1]
    p0 = np.zeros(k + 2)
    p0[0] = float(np.mean(y))
    p0[1 + k] = float(np.log(np.std(y - np.mean(y)) + 1e-6))

    def nll(theta):
        mu = theta[0] + Zmu @ theta[1:1 + k]
        log_sig = theta[1 + k]
        sig = np.exp(log_sig)
        z = (y - mu) / sig
        return float(np.mean(0.5 * z * z + log_sig + 0.5 * np.log(2 * np.pi)))

    from scipy.optimize import minimize
    res = minimize(nll, p0, method="L-BFGS-B", options={"maxiter": 300})
    return {"wx": wx, "mu_cols": mu_cols, "mu_m": mu_m, "mu_s": mu_s,
            "theta": res.x, "k": k, "n": int(len(df))}


def _pred_total_gauss(model, df):
    d = df.copy()
    for c in model["mu_cols"]:
        if c not in d.columns:
            d[c] = 0.0
        d[c] = as_num(d[c]).fillna(0.0)
    Xmu = d[model["mu_cols"]].to_numpy(float)
    Zmu = (Xmu - model["mu_m"]) / model["mu_s"]
    mu = model["theta"][0] + Zmu @ model["theta"][1:1 + model["k"]]
    return mu, np.full(len(d), np.exp(model["theta"][1 + model["k"]]))


gw_pbp = g_reg[g_reg["season"].between(2018, 2025) & g_reg["played"] & g_reg["total_line"].notna()].copy()
gw_pbp["outdoor"] = gw_pbp["outdoor"].astype(int)
gw_pbp["cold_sev"] = (np.maximum(0, 32 - gw_pbp["temp"].fillna(60)) / 10.0 * gw_pbp["outdoor"]).clip(0, 4)
gw_pbp["wind10"] = (np.clip(gw_pbp["wind"].fillna(5), 0, 25) / 10.0 * gw_pbp["outdoor"]).clip(0, 2.5)
gw_pbp["freeze_flag"] = ((gw_pbp["outdoor"] == 1) & (gw_pbp["temp"] < 32)).astype(float)
gw_pbp["freeze_wind"] = gw_pbp["freeze_flag"] * gw_pbp["wind10"]
gw_pbp["abs_spread"] = as_num(gw_pbp["spread_line"]).abs().fillna(3.0)
gw_pbp["fg_shrink_yards"] = fg_shrink_yards(fg_coef_f3, gw_pbp["cold_sev"], gw_pbp["wind10"])
gw_pbp["fg_shrink_yards"] = gw_pbp["fg_shrink_yards"].where(gw_pbp["outdoor"] == 1, 0).clip(0, 15)
m_total_wx = _fit_total_gauss(gw_pbp, wx=True)


def _f3_predict(df, model):
    d = df.copy()
    d["abs_spread"] = d.get("abs_spread", 3.0)
    d["total_line"] = d["total_line"].fillna(d["line"])
    mu, sig = _pred_total_gauss(model, d)
    from scipy.stats import norm
    p_over = 1.0 - norm.cdf(as_num(d["line"]).to_numpy(float), loc=mu, scale=sig)
    p_over = np.clip(p_over, 1e-4, 1.0 - 1e-4)
    return np.where(d["side_l"].to_numpy() == "yes", p_over, 1.0 - p_over)


if len(f3_entry_settled):
    f3_entry_settled["p_model_wx"] = _f3_predict(f3_entry_settled, m_total_wx)

# results.jsonl audit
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

global_gate = bool(int(qa["et_dates"]) >= 15 and int(qa["tickers"]) >= 23000 and n_res >= 23000)
nfl_series_names = [str(x) for x in nfl_series_df["series"].unique().tolist()] if len(nfl_series_df) else []
attd_fg_series_present = [s for s in nfl_series_names if re.search(r"NFLTD|NFLFG|NFLKICK|NFLATT", s)]
f3_games_all = f3_entry["game_id_s"].nunique() if len(f3_entry) else 0
f3_games_played = f3_entry_settled["game_id_s"].nunique() if len(f3_entry_settled) else 0
f3_dates_all = f3_entry["date"].nunique() if len(f3_entry) else 0
f3_dates_settled = f3_entry_settled["date"].nunique() if len(f3_entry_settled) else 0
f3_weather_settled = f3_entry_settled[f3_entry_settled["wx_temp"].notna()]["game_id_s"].nunique() if len(f3_entry_settled) else 0
f3_freezing_settled = f3_entry_settled[(f3_entry_settled["outdoor_eff"] == 1) &
                                       (f3_entry_settled["temp_f_dec"] < 32)]["game_id_s"].nunique() if len(f3_entry_settled) else 0
nfl_et_dates = int(f3_dates_all)
f3_audit = {
    "quote_time_log": {
        "rows": int(qa["rows"]), "tickers": int(qa["tickers"]),
        "et_dates": int(qa["et_dates"]), "snapshot_et_dates": int(qa["snapshot_et_dates"]),
        "nov_28_29_rows_excluded": int(qa_excl["rows"]),
        "nov_28_29_tickers_excluded": int(qa_excl["tickers"]),
    },
    "results_jsonl": {"rows": int(n_res), "nfl_rows": int(n_res_nfl)},
    "nfl_series": nfl_series_df.to_dict("records"),
    "nfl_series_names": nfl_series_names,
    "attd_or_kicker_kalshi_series_present": attd_fg_series_present,
    "global_f3_coverage_gate_15dates_23klegs": global_gate,
    "nfl_totals_f3": {
        "quote_rows_all_raw": int(len(f3q)),
        "tickers_total": int(f3q["ticker"].nunique()) if len(f3q) else 0,
        "games": int(f3_games_all), "et_dates": int(f3_dates_all),
        "entry_band_rows": int(len(f3_entry)),
        "settled_rows": int(len(f3_entry_settled)),
        "settled_games": int(f3_games_played),
        "settled_et_dates": int(f3_dates_settled),
        "weather_games_settled": int(f3_weather_settled),
        "freezing_outdoor_games_settled": int(f3_freezing_settled),
    },
    "f3_gate_certifiable": bool(global_gate and nfl_et_dates >= 15 and f3_dates_settled >= 15 and n_res_nfl >= 23000),
    "f3_gate_reason": (
        "Global quote_time_log/results Dec-2026 coverage passes 15+ ET dates & 23k+ rows, "
        "but the NFL F3 slice has game-level series only (KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME); "
        "KXNFLTD (ATTD) and kicker FG series do not exist in quote_time_log/results.jsonl "
        "(results.jsonl has 0 NFL rows), and NFL totals span "
        f"{nfl_et_dates} ET dates (<15), so the ATTD/kicker real-ask F3 gate cannot certify."),
}

# F3 diagnostic real-ask benchmark + taker arms (totals only)
f3_eval_rows = f3_entry_settled.copy()
if len(f3_eval_rows):
    f3_eval_rows["sel_wx"] = f3_eval_rows["p_model_wx"] >= (f3_eval_rows["ask"] + f3_eval_rows["fee"])
f3_summary = {
    "n_band_settled": int(len(f3_eval_rows)),
    "n_games": int(f3_eval_rows["game_id_s"].nunique()) if len(f3_eval_rows) else 0,
    "n_dates": int(f3_eval_rows["date"].nunique()) if len(f3_eval_rows) else 0,
    "hit_rate": float(f3_eval_rows["y"].mean()) if len(f3_eval_rows) else None,
    "mean_ask": float(f3_eval_rows["ask"].mean()) if len(f3_eval_rows) else None,
    "mean_p_mkt": float(f3_eval_rows["p_mkt"].mean()) if len(f3_eval_rows) else None,
    "models": {}, "arms": [],
}
if len(f3_eval_rows):
    y = f3_eval_rows["y"].to_numpy(float)
    pm = f3_eval_rows["p_mkt"].to_numpy(float)
    p = f3_eval_rows["p_model_wx"].to_numpy(float)
    bm, bmod = brier(pm, y), brier(p, y)
    lm, lmod = logloss(pm, y), logloss(p, y)
    d_b = (y - pm) ** 2 - (y - p) ** 2
    pmm, pmod = np.clip(pm, 1e-6, 1 - 1e-6), np.clip(p, 1e-6, 1 - 1e-6)
    d_l = (-(y * np.log(pmm) + (1 - y) * np.log(1 - pmm))) - \
          (-(y * np.log(pmod) + (1 - y) * np.log(1 - pmod)))
    f3_summary["models"]["F3_TOTAL_WX"] = {
        "n": int(len(y)), "brier_market": bm, "brier_model": bmod, "delta_brier": bm - bmod,
        "logloss_market": lm, "logloss_model": lmod, "delta_logloss": lm - lmod,
    }
    for metric, d_, base_m, mod_m in [("brier", d_b, bm, bmod), ("logloss", d_l, lm, lmod)]:
        for clname, clvals in [("gid", f3_eval_rows["game_id_s"].astype(str).to_numpy()),
                               ("date_et", f3_eval_rows["date"].astype(str).to_numpy())]:
            eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT, seed=SEED + 4000 + len(formal_cells))
            formal_cells.append({
                "family": "f3_b1", "fold": "F3", "target": "NFL_TOTAL_BAND",
                "variant": "F3_TOTAL_WX", "metric": metric, "cluster": clname,
                "n": int(len(y)), "market_metric": float(base_m),
                "model_metric": float(mod_m), "effect": float(eff), "ci95": ci,
                "p_one_sided": float(ple0),
            })
    for arm_name, sel_col in [("F3_ALL_BAND_TAKER", None), ("F3_WX_EDGE_0.00", "sel_wx"),
                              ("F3_WX_EDGE_0.02", "sel_wx_plus2")]:
        d = f3_eval_rows.copy()
        if sel_col == "sel_wx":
            d = d[d["sel_wx"]]
        elif sel_col == "sel_wx_plus2":
            d = d[d["p_model_wx"] >= d["ask"] + d["fee"] + 0.02]
        if len(d) < 10:
            f3_summary["arms"].append({"arm": arm_name, "n": int(len(d)), "status": "too_few"})
            continue
        cost = d["ask"].to_numpy(float) + d["fee"].to_numpy(float)
        profit = d["y"].to_numpy(float) - cost
        rec = {"arm": arm_name, "n": int(len(d)), "games": int(d["game_id_s"].nunique()),
               "dates": int(d["date"].nunique()), "hit_rate": float(d["y"].mean()),
               "mean_ask": float(d["ask"].mean()), "roi_post_fee": float(profit.sum() / cost.sum())}
        for clname, clvals in [("gid", d["game_id_s"].astype(str).to_numpy()),
                               ("date_et", d["date"].astype(str).to_numpy())]:
            roi, ci, ple0 = boot_ratio(profit, cost, clvals, B=B_BOOT, seed=SEED + 4500 + len(formal_cells))
            formal_cells.append({
                "family": "f3_roi", "fold": "F3", "target": "NFL_TOTAL_BAND", "arm": arm_name,
                "variant": arm_name, "metric": "roi_post_fee_1contract", "cluster": clname,
                "n": int(len(d)), "n_selected": int(len(d)),
                "hit_rate_selected": float(d["y"].mean()),
                "effect": roi, "ci95": ci,
                "p_one_sided": float(ple0) if roi is not None else 1.0,
            })
            rec[f"ci95_{clname}"] = ci
            rec[f"p_le0_{clname}"] = float(ple0)
        f3_summary["arms"].append(rec)
log(f"F3: rows_entry_band={len(f3_entry)} settled_rows={len(f3_entry_settled)} "
    f"games_settled={f3_games_played} dates_settled={f3_dates_settled} "
    f"weather_settled={f3_weather_settled} freezing_settled={f3_freezing_settled}; "
    f"NFL series={nfl_series_names}")

# ---------------------------------------------------------------------------
# 8. Maker simulation (CoS-064 Guardrail 3)
# ---------------------------------------------------------------------------
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs
sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
sport_counts = {str(k): int(v) for k, v in sh["sport"].value_counts().items()}
nfl_sh = sh[sh["sport"].astype(str).str.upper() == "NFL"]
matched_tickers = len(set(sh["ticker"].astype(str)) & set(f3_entry["ticker"].astype(str))) if len(f3_entry) else 0
maker_sim = {
    "shadow_path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "rows": int(len(sh)), "sport_counts": sport_counts, "nfl_rows": int(len(nfl_sh)),
    "slate_dates_total": int(sh["slate_date"].astype(str).nunique()),
    "matched_f3_nfl_total_tickers": int(matched_tickers),
    "simulator_function_run": "maker_fill_simulator.standardize_shadow_cache",
    "maker_roi_claim_possible": False,
    "note": ("research/freebuff_runs/fbq404_work/shadow_sim.parquet has 0 NFL rows and 0 "
             "matching F3 NFL tickers; no fill-conditional maker ROI/adverse-selection claim "
             "is possible. Raw shadow_quotes.db not opened (offloaded)."),
}
log(f"maker_sim: rows={len(sh)} sports={sport_counts} nfl_rows={len(nfl_sh)} matched={matched_tickers}")

# ---------------------------------------------------------------------------
# 9. Multiplicity + gates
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
verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
log(f"gates: hist_b1_beats_f1_f2={hist_b1_beats_f1_f2} f3_gate={f3_gate_certifiable} "
    f"f3_roi_pass={len(f3_roi_pass)} edge={edge} deployable={deployable_fix} verdict={verdict}")
log(f"formal cells={len(formal_cells)} BH q<=0.05={int(np.sum(q_bh<=0.05))} "
    f"Holm q<=0.05={int(np.sum(q_holm<=0.05))} hist_sig={len(hist_sig)}")

# ---------------------------------------------------------------------------
# 10. Frozen evaluator + blind recompute (primary M_T2735U OOS band)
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
            "n": int(fe_raw.get("n", 0)), "hit_rate": fe_raw.get("hit_rate"),
            "brier_model": fe_raw.get("brier_model"), "log_loss": fe_raw.get("log_loss"),
            "brier_ask_price_not_B1": fe_raw.get("brier_market"),
            "ece_10bin": fe_raw.get("ece_10bin"),
            "roi_pre_fee": fe_raw.get("roi_pre_fee"), "roi_post_fee": fe_raw.get("roi_post_fee"),
            "roi_post_fee_boot95_row": fe_raw.get("roi_post_fee_boot95_row"),
            "roi_post_fee_boot95_cluster_gid": fe_raw.get("roi_post_fee_boot95_cluster"),
            "p_value_roi_post_fee_le0": fe_raw.get("p_value_roi_post_fee_le0"),
            "cluster_col": fe_raw.get("cluster_col"), "n_clusters": fe_raw.get("n_clusters"),
            "stake": fe_raw.get("stake"), "fallback_all_band_rows": bool(fe_used_fallback_all),
            "note": ("p_market passed to frozen_evaluator is executable ask for ROI replication; "
                     "brier_ask_price_not_B1 is NOT the B1_market_close benchmark. Formal B1 "
                     "comparisons are the walk-forward cells."),
        }
        blind_claims = {
            "n": int(fe_raw["n"]), "hit_rate": float(fe_raw["hit_rate"]),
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
# 11. Assemble JSON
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
    "study": "FBQ-572",
    "title": ("NFL Cold/Wind 4th-Down Go-Rate Spike -> Red-Zone TD-vs-FG Shift, "
              "Goal-Line RB/QB ATTD & Kicker FG-Under Mispricing"),
    "branches": "FBQ-546",
    "verdict": verdict, "edge": edge, "deployable_fix": deployable_fix,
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
        "week_rows": int(len(week)), "position_map_n": int(len(pos_map)),
        "clean_rows": int(len(clean)), "hist_real_vig_rows": int(len(panel)),
        "hist_band_rows": int(len(hist_band)),
        "hist_band_games": int(hist_band["gid"].nunique()),
        "hist_band_dates": int(hist_band["date_et"].nunique()),
        "hist_band_ask_mean": float(hist_band["ask"].mean()) if len(hist_band) else None,
        "hist_band_market_p_mean": float(hist_band["market_p"].mean()) if len(hist_band) else None,
        "hist_band_vig_mean": float(hist_band["vig"].mean()) if len(hist_band) else None,
        "translated_main_fair_columns_present": translated_cols,
        "translated_main_fair_rows_used": 0,
        "weather_outdoor_rows_hist": int((panel["outdoor_eff"] == 1).sum()),
        "weather_freeze_rows_hist": int(((panel["outdoor_eff"] == 1) & (as_num(panel["temp_f"]) < 32)).sum()),
        "weather_temp_missing_rows_hist": int(panel["temp_missing"].sum()),
        "weather_wind_missing_rows_hist": int(panel["wind_missing"].sum()),
        "attd_or_kicker_market_rows_in_hist_panel": 0,
        "attd_or_kicker_market_note": (
            "Historical real-vig book panel has only player_reception_yds, player_receptions, "
            "player_rush_yds; no ATTD or kicker FG market exists in allowed inputs."),
    },
    "mechanism": {
        "fg_kicking_range_shrinkage": mechanism_fg_shrink,
        "pbp_coldwind_vs_warm_game_team": mech_res,
        "pbp_regime_blocks": regime_block,
        "coach_aggression_interactions": coach_inter,
        "mechanism_logits": reg_logit,
        "nfl_games_2018_2025_scoring_composition": gm_res,
    },
    "walk_forward": fold_summaries,
    "formal_cells": formal_cells,
    "formal_summary": {
        "n_formal_cells": int(len(formal_cells)), "n_hist_b1": int(len(hist_cells)),
        "n_selection_roi": int(len(sel_cells)), "n_f3_cells": int(len(f3_cells)),
        "bh_q_le_0_05": int(np.sum(q_bh <= 0.05)),
        "holm_q_le_0_05": int(np.sum(q_holm <= 0.05)),
        "hist_significant_cells": len(hist_sig),
        "best_brier_delta_cell": (
            {k: best_b[k] for k in ("fold", "target", "variant", "cluster", "metric", "n",
                                    "market_metric", "model_metric", "effect", "ci95",
                                    "p_one_sided", "q_bh", "q_holm")} if best_b else None),
        "best_selection_roi_cell": (
            {k: best_roi[k] for k in ("fold", "target", "variant", "cluster", "n",
                                      "n_selected", "effect", "ci95", "p_one_sided",
                                      "q_bh", "q_holm")} if best_roi else None),
    },
    "f3": {**f3_audit, "evaluation": f3_summary},
    "maker_sim": maker_sim,
    "frozen_evaluator": fe_summary,
    "blind_recompute_claims": blind_claims,
    "blind_recompute": blind_summary,
    "guardrails": {
        "sqlite_opened": "none (all inputs derived parquet/csv/json; no DB opened)",
        "synthetic_ask_banned": True, "et_slate_date_joins": True,
        "nov_28_29_excluded": True,
        "exact_taker_fee": "ceil(0.07*C*P*(1-P)*100)/100, one-contract capital-weighted ROI, DNP excluded on settled F3",
        "bootstrap_B": B_BOOT,
        "multiplicity": "BH and Holm across all formal cells (hist_b1 + selection_roi + outdoor + f3)",
        "no_live_wiring": True,
    },
    "artifacts": {
        "script": f"research/freebuff_runs/{STEM}.py",
        "report": f"research/freebuff_runs/{STEM}.md",
        "metrics": f"research/freebuff_runs/{STEM}.json",
        "master_findings_append": "research/freebuff_runs/MASTER_FINDINGS.md",
    },
    "limitations": [
        "Allowed inputs contain NO real ATTD or kicker FG market prices: historical real-vig book panel has only player_reception_yds/player_receptions/player_rush_yds; Kalshi quote_time_log NFL has only KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME; results.jsonl has 0 NFL rows. So the direct ATTD/kicker market gate cannot be tested; F1/F2 tests use the available real-vig player-prop closes as B1_market_close.",
        "PBP local files cover 2023-2026 only; mechanism prior to 2023 is not in PBP.",
        "F3 NFL totals from quote_time_log cover <15 ET dates; pre-tip forecast weather covers only a few games; 0 settled freezing outdoor games on current data cut.",
        "research/freebuff_runs/fbq404_work/shadow_sim.parquet has 0 NFL rows; no fill-conditional maker claim is possible.",
        "Historical weather is missing for a large share of outdoor rows; fold-train medians with missing indicator are used.",
    ],
    "notes": [
        "4th-down mechanism check replicates FBQ-546: cold+wind outdoor games show higher 4th-down go-rate in the 20-45 yard-line window; red-zone TD-vs-FG and goal-line RB/QB rush split shifts are reported as mechanism evidence, not formal market edge.",
        "Frozen evaluator p_market was supplied as executable ask for ROI replication; its brier_market is ask-price Brier, not B1_market_close.",
        "Zero translated_main_fair rows used; clean book_2023_2025 real-vig consensus_main only.",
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
# 12. Markdown report
# ---------------------------------------------------------------------------
L = []
L.append("# FBQ-572: NFL Cold/Wind 4th-Down Go-Rate Spike -> Red-Zone TD-vs-FG Shift, "
         "Goal-Line RB/QB ATTD & Kicker FG-Under Mispricing")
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
L.append(f"| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 ATTD/kicker (CI>0, BH q<=0.05) | "
         f"**{f3_roi_positive_gate}** | F3 certifiable={f3_gate_certifiable}; "
         f"Kalshi NFL series={nfl_series_names}; ATTD/kicker series present={attd_fg_series_present}; "
         f"NFL totals {nfl_et_dates} ET dates/{f3_games_all} games; 0 NFL results rows |")
L.append(f"| Fill-conditional maker adverse-selection reduction | **Not eligible** | "
         f"shadow_sim NFL rows={maker_sim['nfl_rows']}, matched F3 NFL tickers="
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
         f"nfl_games REG {int(g_reg.season.min())}-{int(g_reg.season.max())} for scoring-composition diagnostics.")
L.append(f"- Nov 28-29 excluded in F3; ET slate_date from UTC->America/New_York; exact ceil taker fee "
         "`ceil(0.07*C*P*(1-P)*100)/100`; DNP/unplayed excluded in F3 outcomes.")
L.append("- Direct ATTD / kicker FG markets do not exist in allowed inputs "
         "(history: reception/rush yards & receptions only; Kalshi NFL: spread/total/moneyline only). "
         "Mechanism tests proceed from PBP; F1/F2 benchmark the available real-vig player-prop panel.")
L.append("")
L.append("## Mechanism Diagnostics")
L.append("")
mg = mechanism_fg_shrink
L.append(f"- FG kicking-range shrinkage (fold-train logistic on outdoor PBP 2023-2025, n={mg['n_fg_attempts']} "
         f"attempts, made rate={fnum(mg['fg_made_rate'],3)}): 22F+10mph: "
         f"{fnum(mg['yard_loss_at_50yd_ref']['22F_10mph'],2)} yd; 22F+15mph: "
         f"{fnum(mg['yard_loss_at_50yd_ref']['22F_15mph'],2)} yd; 12F+15mph: "
         f"{fnum(mg['yard_loss_at_50yd_ref']['12F_15mph'],2)} yd.")
L.append("")
L.append("| PBP 2023-2026 game-team outcome | Cold+wind mean | Warm/calm mean | Diff | 95% CI (game) | p(<=0) |")
L.append("|---|---:|---:|---:|---|---:|")
for k, v in mech_res.items():
    L.append(f"| {k} | {fnum(v['coldwind_mean'],4)} | {fnum(v['warm_mean'],4)} | "
             f"{fnum(v['diff'],4)} | [{fnum(v['ci95_gid'][0],4)}, {fnum(v['ci95_gid'][1],4)}] | "
             f"{fnum(v['p_le0'],4)} |")
L.append("")
L.append("- Cold-only and wind-only regime blocks (4th-down, RZ TD/FG, goal-line, FG attempts, kicking share):")
L.append("")
L.append("| Regime | Metric | n | Regime mean | Other mean | Diff | 95% CI |")
L.append("|---|---|---:|---:|---:|---:|---|")
for rname, d in regime_block.items():
    for label in ["4th_down_go_20_45_ydline", "red_zone_td_rate", "red_zone_fg_rate",
                  "goalline_rb_rush_share", "goalline_qb_rush_share", "pass_vs_rush_attempt_ratio",
                  "fg_attempts_per_drive", "long_fg_attempts_per_drive", "kicking_points_share"]:
        if label not in d:
            continue
        v = d[label]
        L.append(f"| {rname} | {label} | {v['n']} | {fnum(v['regime_mean'],4)} | "
                 f"{fnum(v['other_mean'],4)} | {fnum(v['diff'],4)} | "
                 f"[{fnum(v['ci95_gid'][0],4)}, {fnum(v['ci95_gid'][1],4)}] |")
L.append("")
L.append("- Coach-aggression interaction blocks (high vs low coach prior):")
L.append("")
L.append("| Contrast | n | High mean | Low mean | Diff | 95% CI | p(<=0) |")
L.append("|---|---:|---:|---:|---:|---|---:|")
for k, v in coach_inter.items():
    L.append(f"| {k} | {v['n']} | {fnum(v['high_mean'],4)} | {fnum(v['low_mean'],4)} | "
             f"{fnum(v['diff'],4)} | [{fnum(v['ci95_gid'][0],4)}, {fnum(v['ci95_gid'][1],4)}] | "
             f"{fnum(v['p_le0'],4)} |")
L.append("")
L.append("- Mechanism logits (standardized coefficients):")
for k, v in reg_logit.items():
    if isinstance(v, dict) and "coef_std" in v:
        coefs = ", ".join(f"{kk}={fnum(vv,3)}" for kk, vv in v["coef_std"].items())
        L.append(f"  - {k}: n={v['n']}, base_rate={fnum(v.get('go_rate', v.get('td_rate')),3)}; {coefs}")
L.append("")
L.append("- nfl_games 2018-2025 scoring composition (actual total minus closing total_line):")
for k, v in gm_res.items():
    L.append(f"  - {k}: n={v['n']}, mean_resid={fnum(v['mean_resid_actual_minus_line'],2)}, "
             f"var_resid={fnum(v['var_resid'],1)} (base var={fnum(v['base_var_resid'],1)}, "
             f"base resid={fnum(v['base_mean_resid'],2)}).")
L.append("")
L.append("## F1 / F2 Out-of-Sample vs `B1_market_close` (all real-vig rows; 35-70c ROI band)")
L.append("")
L.append("- `delta = B1 - model`; positive is better. M_OFFSET: market logit recalibration only; "
         "M_WX: + base priors + freezing/wind/kicking-shrink; M_WX_RZ: + PBP RZ TD-vs-FG/goal-line/"
         "coach priors; M_T2735U: + creative interactions/composites; M_LGBM: nonlinear anchored on M_T2735U.")
L.append("")
L.append("| Fold | Target | Variant | n | dBrier | dBrier CI(gid) | dBrier CI(date) | q_BH(Brier,gid) | dLogLoss(gid) |")
L.append("|---|---|---|---:|---:|---|---|---:|---:|")
for fold in ("F1", "F2"):
    for target in TARGETS:
        for v in VARIANT_ORDER:
            cells = [c for c in formal_cells if c["family"] == "hist_b1" and c["fold"] == fold and
                     c["target"] == target and c["variant"] == v and c["metric"] == "brier"]
            cg = next((c for c in cells if c["cluster"] == "gid"), None)
            cd = next((c for c in cells if c["cluster"] == "date_et"), None)
            cl = [c for c in formal_cells if c["family"] == "hist_b1" and c["fold"] == fold and
                  c["target"] == target and c["variant"] == v and c["metric"] == "logloss" and
                  c["cluster"] == "gid"]
            if not cg:
                continue
            L.append(f"| {fold} | {target} | {v} | {cg['n']} | {fnum(cg['effect'],5)} | "
                     f"[{fnum(cg['ci95'][0],5)}, {fnum(cg['ci95'][1],5)}] | "
                     f"[{fnum(cd['ci95'][0],5)}, {fnum(cd['ci95'][1],5)}] | "
                     f"{fnum(cg['q_bh'],3)} | {fnum(cl[0]['effect'],5) if cl else 'n/a'} |")
L.append("")
if best_b:
    L.append(f"- Best Brier-delta cell: {best_b['fold']}|{best_b['target']}|{best_b['variant']}|"
             f"{best_b['cluster']} dBrier={fnum(best_b['effect'],5)} "
             f"CI=[{fnum(best_b['ci95'][0],5)}, {fnum(best_b['ci95'][1],5)}] q_BH={fnum(best_b['q_bh'],4)}.")
if best_roi:
    L.append(f"- Best selection-ROI cell: {best_roi['fold']}|{best_roi['target']}|{best_roi['variant']}|"
             f"{best_roi['cluster']} ROI={fpct(best_roi['effect'])} "
             f"CI=[{fpct(best_roi['ci95'][0])}, {fpct(best_roi['ci95'][1])}] q_BH={fnum(best_roi['q_bh'],4)}.")
L.append("")
L.append("## F3 Dec-2026 Real Kalshi (Diagnostic; Gate Not Certifiable)")
L.append("")
L.append(f"- Global quote_time_log: rows={f3_audit['quote_time_log']['rows']:,}, "
         f"tickers={f3_audit['quote_time_log']['tickers']:,}, ET dates={f3_audit['quote_time_log']['et_dates']}; "
         f"results.jsonl rows={f3_audit['results_jsonl']['rows']:,} (NFL rows={f3_audit['results_jsonl']['nfl_rows']}).")
L.append(f"- Global F3 coverage gate (15+ ET dates / 23k+ legs): **{global_gate}**.")
L.append(f"- NFL series in quote_time_log: {nfl_series_names}; ATTD/kicker series: "
         f"{attd_fg_series_present if attd_fg_series_present else 'NONE'}.")
L.append(f"- NFL totals: {f3_audit['nfl_totals_f3']['tickers_total']} tickers / {f3_games_all} games / "
         f"{f3_dates_all} ET dates; settled {len(f3_eval_rows)} band rows / {f3_games_played} games / "
         f"{f3_dates_settled} ET dates; settled weather games={f3_weather_settled}, "
         f"freezing outdoor settled={f3_freezing_settled}.")
L.append(f"- F3 gate certifiable: **{f3_gate_certifiable}**. {f3_audit['f3_gate_reason']}")
if f3_summary["models"]:
    m = f3_summary["models"]["F3_TOTAL_WX"]
    L.append(f"- Diagnostic totals model: n={m['n']}, dBrier={fnum(m['delta_brier'],4)}, "
             f"dLogLoss={fnum(m['delta_logloss'],4)}.")
    for a in f3_summary["arms"]:
        if "roi_post_fee" in a:
            L.append(f"  - Arm {a['arm']}: n={a['n']}, dates={a['dates']}, hit={fnum(a['hit_rate'],3)}, "
                     f"ROI_post_fee={fpct(a['roi_post_fee'])}, CI_gid="
                     f"[{fpct(a.get('ci95_gid',[None,None])[0])}, {fpct(a.get('ci95_gid',[None,None])[1])}].")
        else:
            L.append(f"  - Arm {a['arm']}: n={a['n']} ({a.get('status')}).")
L.append("")
L.append("## Maker Simulation & Frozen Evaluator")
L.append("")
L.append(f"- Maker sim: shadow_sim rows={maker_sim['rows']}, sports={sport_counts}, "
         f"NFL rows={maker_sim['nfl_rows']} -> no fill-conditional maker claim possible.")
if fe_summary:
    L.append(f"- frozen_evaluator: n={fe_summary.get('n')}, brier_model={fnum(fe_summary.get('brier_model'),4)}, "
             f"roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}, "
             f"fallback_all_band_rows={fe_summary.get('fallback_all_band_rows')}.")
L.append(f"- blind_recompute: result={blind_summary.get('result')}, blocks={blind_summary.get('blocks')}.")
L.append("")
L.append(f"## Verdict\n\n**{verdict}** (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}).")
L.append("")
with open(OUT_MD, "w") as fh:
    fh.write("\n".join(L))
log(f"wrote report {OUT_MD}")

# 5-line verified summary appended to MASTER_FINDINGS.md
summary_lines = [
    f"\n## FBQ-572 verified summary (2026-12-25)",
    (f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); branches FBQ-546 "
     f"(cold/wind -> 4th-down go-rate / RZ TD-vs-FG / goal-line RB-QB / FG-under); formal tests={len(formal_cells)}, "
     f"BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}, B={B_BOOT} gid/ET-date clustered."),
    (f"2. **Data/guardrails:** historical real-vig panel={len(panel)} rows (2023-2025 reception/rush yards & receptions; "
     f"translated_main_fair used=0); NO real ATTD or kicker FG market exists in allowed inputs (Kalshi NFL series="
     f"{nfl_series_names}); PBP 2023-2026={len(pbp)} rows/{pbp.game_id.nunique()} games; gid overlap 0; Nov 28-29 excluded; "
     f"exact ceil taker fees."),
    (f"3. **Mechanism:** cold+wind outdoor 4th-down go-rate 20-45 diff="
     f"{fnum(mech_res['4th_down_go_20_45_ydline']['diff'],3)}; RZ TD rate diff="
     f"{fnum(mech_res['red_zone_td_rate']['diff'],3)}; RZ FG rate diff={fnum(mech_res['red_zone_fg_rate']['diff'],3)}; "
     f"goal-line RB rush share diff={fnum(mech_res['goalline_rb_rush_share']['diff'],3)}; pass-vs-rush ratio diff="
     f"{fnum(mech_res['pass_vs_rush_attempt_ratio']['diff'],3)}; FG att/drive diff="
     f"{fnum(mech_res['fg_attempts_per_drive']['diff'],4)}; long-FG/drive diff={fnum(mech_res['long_fg_attempts_per_drive']['diff'],4)}."),
    (f"4. **F1/F2 vs B1_market_close & F3:** hist_b1_beats_f1_f2={hist_b1_beats_f1_f2} (strict variants "
     f"{strict_variant_pass}); hist significant cells={len(hist_sig)}/{len(hist_cells)}; F3 global coverage gate={global_gate}, "
     f"NFL totals {nfl_et_dates} ET dates, settled {f3_dates_settled} dates/{len(f3_eval_rows)} rows, ATTD/FG series NONE; "
     f"F3 gate certifiable={f3_gate_certifiable}; maker_sim NFL rows=0 -> no maker claim."),
    (f"5. **Artifacts/status:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; "
     f"frozen_evaluator ran (n={fe_summary.get('n')}), blind_recompute={blind_summary.get('result')}; "
     f"temp preds deleted; zero SQLite opened, zero live wiring/API/secrets/bets, no git commit/push."),
]
with open(MASTER, "a") as fh:
    fh.write("\n".join(summary_lines) + "\n")
log("appended 5-line FBQ-572 summary to MASTER_FINDINGS.md")

# Disk hygiene: remove any temp prediction dumps created by this study
for p in [TMP_PREDS]:
    if p.exists():
        try:
            p.unlink()
        except Exception:
            pass
log(f"DONE verdict={verdict} json={OUT_JSON} md={OUT_MD}")
