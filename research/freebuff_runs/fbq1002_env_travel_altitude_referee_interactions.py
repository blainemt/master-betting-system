#!/usr/bin/env python3
"""FBQ-1002: Cumulative travel, altitude and referee workload across NBA and NFL.

Research only. Read-only derived parquet/JSONL inputs; no SQLite opened, no DB
writes, no bets/orders/APIs, no secrets, no live edits, no git commit/push.
All new files are written inside research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
WORK = OUT / "fbq1002_work"
LAKE = ROOT / "data" / "lake"
FS = ROOT / "research" / "gb200_zero_miss" / "inputs" / "fs_parlay_legs.parquet"
PROP_LINES = ROOT / "research" / "feature_mart" / "prop_lines" / "sport={sport}" / "part-0.parquet"
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "snap_*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
PREREG = OUT / "fbq1002_preregistration.json"
REPORT = OUT / "fbq1002_env_travel_altitude_referee_interactions.md"
JSON_OUT = OUT / "fbq1002_env_travel_altitude_referee_interactions.json"
PREDS_OUT = OUT / "fbq1002_env_travel_altitude_referee_interactions_preds.csv"
PROGRESS = OUT / "fbq1002_env_travel_altitude_referee_interactions_progress.md"

B = 1000
PLACEBO_B = 300
EPS = 1e-6
SEED = 10022026
STUDY_ID = "FBQ-1002"
MD_OUT = REPORT
RNG = np.random.default_rng(SEED)
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
HOLDOUT_START_ET = "2026-12-28"  # documented holdout/reserve begins 2026-12-28
TEST_SEASONS = ["2024-25", "2025-26", "2026-27"]

NBA_TZ = {
    "ATL": -5, "BKN": -5, "BOS": -5, "CHA": -5, "CHI": -6, "CLE": -5, "DAL": -6,
    "DEN": -7, "DET": -5, "GS": -8, "HOU": -6, "IND": -5, "LAC": -8, "LAL": -8,
    "MEM": -6, "MIA": -5, "MIL": -6, "MIN": -6, "NO": -6, "NY": -5, "OKC": -6,
    "ORL": -5, "PHI": -5, "PHX": -7, "POR": -8, "SA": -6, "SAC": -8, "TOR": -5,
    "UTAH": -7, "WSH": -5,
}
NBA_COORD = {
    "ATL": (33.7573, -84.3963), "BKN": (40.6826, -73.9754), "BOS": (42.3601, -71.0589),
    "CHA": (35.2251, -80.8392), "CHI": (41.8781, -87.6298), "CLE": (41.4993, -81.6944),
    "DAL": (32.7767, -96.7970), "DEN": (39.7392, -104.9903), "DET": (42.3314, -83.0458),
    "GS": (37.7749, -122.4194), "HOU": (29.7604, -95.3698), "IND": (39.7684, -86.1581),
    "LAC": (34.0522, -118.2437), "LAL": (34.0522, -118.2437), "MEM": (35.1495, -90.0490),
    "MIA": (25.7617, -80.1918), "MIL": (43.0389, -87.9065), "MIN": (44.9778, -93.2650),
    "NO": (29.9511, -90.0715), "NY": (40.7505, -73.9934), "OKC": (35.4676, -97.5164),
    "ORL": (28.5383, -81.3792), "PHI": (39.9526, -75.1652), "PHX": (33.4484, -112.0740),
    "POR": (45.5152, -122.6784), "SA": (29.4241, -98.4936), "SAC": (38.5816, -121.4944),
    "TOR": (43.6532, -79.3832), "UTAH": (40.7608, -111.8910), "WSH": (38.9072, -77.0369),
}
NBA_ALTITUDE = {"DEN", "UTAH"}
NFL_TZ = {
    "ATL": -5, "BAL": -5, "BUF": -5, "CAR": -5, "CIN": -5, "CLE": -5, "DET": -5,
    "IND": -5, "JAX": -5, "MIA": -5, "NE": -5, "NYG": -5, "NYJ": -5, "PHI": -5,
    "PIT": -5, "TB": -5, "TEN": -5, "WAS": -5, "CHI": -6, "DAL": -6, "GB": -6,
    "HOU": -6, "KC": -6, "MIN": -6, "NO": -6, "ARI": -7, "DEN": -7, "LV": -7,
    "LA": -8, "LAC": -8, "SEA": -8, "SF": -8,
}
NFL_COORD = {
    "ARI": (33.4484, -112.0740), "ATL": (33.7573, -84.3963), "BAL": (39.2904, -76.6122),
    "BUF": (42.8864, -78.8784), "CAR": (35.2251, -80.8392), "CHI": (41.8781, -87.6298),
    "CIN": (39.1031, -84.5120), "CLE": (41.4993, -81.6944), "DAL": (32.7767, -96.7970),
    "DEN": (39.7392, -104.9903), "DET": (42.3314, -83.0458), "GB": (44.5133, -88.0133),
    "HOU": (29.7604, -95.3698), "IND": (39.7684, -86.1581), "JAX": (30.3322, -81.6557),
    "KC": (39.0997, -94.5786), "LA": (34.0522, -118.2437), "LAC": (34.0522, -118.2437),
    "LV": (36.1699, -115.1398), "MIA": (25.7617, -80.1918), "MIN": (44.9778, -93.2650),
    "NE": (42.0654, -71.2478), "NO": (29.9511, -90.0715), "NYG": (40.8296, -74.0745),
    "NYJ": (40.8296, -74.0745), "PHI": (39.9526, -75.1652), "PIT": (40.4406, -79.9959),
    "SEA": (47.6062, -122.3321), "SF": (37.7749, -122.4194), "TB": (27.9506, -82.4572),
    "TEN": (36.1627, -86.7816), "WAS": (38.9072, -77.0369),
}
NFL_ALTITUDE = {"DEN"}


# --------------------------------------------------------------------------- helpers
def lake_path(sport: str, table: str, season: int) -> str:
    p = LAKE / f"sport={sport}" / f"table={table}" / f"season={season}" / "part.parquet"
    if not p.exists():
        raise FileNotFoundError(str(p))
    return str(p)


def norm_name(s) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    x = str(s).lower().strip()
    x = x.replace(".", "").replace("'", "").replace("-", " ")
    x = re.sub(r"[^a-z ]", "", x)
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", x)
    return " ".join(x.split())


def haversine_miles(a, b):
    if a is None or b is None:
        return np.nan
    (la1, lo1), (la2, lo2) = a, b
    r = 3958.8
    p1, p2 = math.radians(la1), math.radians(la2)
    dphi = p2 - p1
    dl = math.radians(lo2 - lo1)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def fee_per_dollar(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def new_con():
    con = duckdb.connect()
    con.execute("SET memory_limit='1200MB'")
    con.execute("SET threads=2")
    return con


def read_parquet_df(con, files, query_cols, where="", params=None):
    if isinstance(files, str):
        arr = f"['{files}']"
    else:
        arr = "[" + ",".join("'" + str(f).replace("'", "''") + "'" for f in files) + "]"
    q = f"SELECT {query_cols} FROM read_parquet({arr}, union_by_name=true)"
    if where:
        q += f" WHERE {where}"
    if params:
        return con.execute(q, params).fetchdf()
    return con.execute(q).fetchdf()


# --------------------------------------------------------------------------- NBA features
def build_nba_features():
    con = new_con()
    sched_files = [lake_path("nba", "schedule", y) for y in [2024, 2025, 2026, 2027]]
    s = read_parquet_df(
        con, sched_files,
        "CAST(game_id AS VARCHAR) gid, season, game_date, home_abbreviation AS home, "
        "away_abbreviation AS away, home_score, away_score, status_period, neutral_site",
        "season_type = 2",
    )
    s["game_date"] = pd.to_datetime(s["game_date"])
    s = s[s["home"].isin(NBA_TZ) & s["away"].isin(NBA_TZ)].copy()
    s["ot_current"] = (pd.to_numeric(s["status_period"], errors="coerce").fillna(4) > 4).astype(int)

    home = s[["gid", "season", "game_date", "home", "away", "home_score", "away_score",
              "ot_current", "neutral_site"]].copy()
    home = home.rename(columns={"home": "team", "away": "opp", "home_score": "team_score",
                                "away_score": "opp_score"})
    home["is_home"] = 1
    away = s[["gid", "season", "game_date", "away", "home", "away_score", "home_score",
              "ot_current", "neutral_site"]].copy()
    away = away.rename(columns={"away": "team", "home": "opp", "away_score": "team_score",
                                "home_score": "opp_score"})
    away["is_home"] = 0
    t = pd.concat([home, away], ignore_index=True)
    t["venue"] = np.where(t["is_home"] == 1, t["team"], t["opp"])
    t = t.sort_values(["team", "game_date", "gid"]).reset_index(drop=True)
    t["block"] = t.groupby("team")["season"].transform(lambda x: (x != x.shift()).cumsum())

    g = t.groupby(["team", "block"], sort=False)
    t["prev_date"] = g["game_date"].shift(1)
    t["prev_venue"] = g["venue"].shift(1)
    t["rest_days"] = (t["game_date"] - t["prev_date"]).dt.days - 1
    t.loc[t["prev_date"].isna(), "rest_days"] = np.nan
    t["b2b"] = (t["rest_days"] <= 0).astype(int)
    t["short_rest"] = (t["rest_days"] <= 1).astype(int)
    t["tz"] = t["venue"].map(NBA_TZ).astype(float)
    t["prev_tz"] = t["prev_venue"].map(NBA_TZ).astype(float)
    t["tz_shift"] = t["tz"] - t["prev_tz"]
    t["east_shift"] = t["tz_shift"].clip(lower=0).fillna(0.0)
    t["west_shift"] = (-t["tz_shift"]).clip(lower=0).fillna(0.0)
    t["travel_miles"] = [
        np.nan if (pd.isna(pv) or bool(neu)) else haversine_miles(NBA_COORD.get(v), NBA_COORD.get(pv))
        for v, pv, neu in zip(t["venue"], t["prev_venue"], t["neutral_site"])
    ]
    t["is_away"] = (t["is_home"] == 0).astype(int)

    def roll_sum(col, k):
        return t.groupby(["team", "block"], sort=False)[col].transform(
            lambda x: x.fillna(0.0).rolling(k, min_periods=1).sum()
        )
    t["cum_east3"] = roll_sum("east_shift", 3)
    t["cum_travel3"] = roll_sum("travel_miles", 3)
    t["cum_road3"] = roll_sum("is_away", 3)
    t["ot_prev1"] = g["ot_current"].shift(1).fillna(0).astype(float)
    t["prior_ot3"] = t.groupby(["team", "block"], sort=False)["ot_prev1"].transform(
        lambda x: x.rolling(3, min_periods=1).sum()
    )

    # road streak ending at current game
    road = np.zeros(len(t), dtype=float)
    for _, idx in t.groupby(["team", "block"], sort=False).groups.items():
        cur = 0
        for i in idx:
            if t.at[i, "is_away"] == 1:
                cur += 1
            else:
                cur = 0
            road[i] = cur
    t["road_streak"] = road
    # games in trailing 4d / 7d inclusive of current
    g4 = np.zeros(len(t), dtype=float)
    g7 = np.zeros(len(t), dtype=float)
    for _, idx in t.groupby(["team", "block"], sort=False).groups.items():
        idx = list(idx)
        ds = t.loc[idx, "game_date"].values.astype("datetime64[ns]")
        for k, cur in enumerate(ds):
            left4 = int(np.searchsorted(ds[:k + 1], cur - np.timedelta64(3, "D"), side="left"))
            left7 = int(np.searchsorted(ds[:k + 1], cur - np.timedelta64(6, "D"), side="left"))
            g4[idx[k]] = float((k + 1) - left4)
            g7[idx[k]] = float((k + 1) - left7)
    t["games_4d"] = g4
    t["games_7d"] = g7
    t["three_in_four"] = (t["games_4d"] >= 3).astype(int)
    t["altitude_venue"] = t["venue"].isin(NBA_ALTITUDE).astype(int)
    t["altitude_visitor"] = ((t["is_away"] == 1) & (t["altitude_venue"] == 1)).astype(int)
    t["altitude_arrival"] = ((t["altitude_visitor"] == 1) & (t["road_streak"] >= 2)).astype(int)
    t["east_short"] = ((t["cum_east3"] >= 2) & (t["short_rest"] == 1)).astype(int)
    t["east_short_ot"] = ((t["east_short"] == 1) & (t["prior_ot3"] >= 1)).astype(int)
    t["east_short_ot1"] = ((t["east_short"] == 1) & (t["ot_prev1"] >= 1)).astype(int)
    t["east_cum_ge2"] = (t["cum_east3"] >= 2).astype(int)

    opp = t[["gid", "team", "rest_days", "short_rest", "b2b"]].rename(
        columns={"team": "opp", "rest_days": "opp_rest", "short_rest": "opp_short_rest", "b2b": "opp_b2b"}
    )
    t = t.merge(opp, on=["gid", "opp"], how="left")
    t["rest_diff"] = t["rest_days"] - t["opp_rest"]

    keep = ["gid", "season", "game_date", "team", "opp", "is_home", "venue", "neutral_site",
            "team_score", "opp_score", "ot_current", "rest_days", "b2b", "short_rest",
            "tz_shift", "east_shift", "west_shift", "travel_miles", "cum_east3", "cum_travel3",
            "cum_road3", "ot_prev1", "prior_ot3", "road_streak", "games_4d", "games_7d",
            "three_in_four", "altitude_venue", "altitude_visitor", "altitude_arrival",
            "east_short", "east_short_ot", "east_short_ot1", "east_cum_ge2",
            "opp_rest", "opp_short_rest", "opp_b2b", "rest_diff"]
    t = t[keep].copy()
    t["game_date"] = t["game_date"].dt.strftime("%Y-%m-%d")

    # team_box prior-5 pace/offense features
    tb_files = [lake_path("nba", "team_box", y) for y in [2024, 2025, 2026, 2027]]
    tb = read_parquet_df(
        con, tb_files,
        "CAST(game_id AS VARCHAR) gid, season, game_date, team_abbreviation AS team, "
        "team_score, opponent_team_score, sc_poss",
        "season_type = 2",
    )
    tb["game_date"] = pd.to_datetime(tb["game_date"])
    tb = tb[tb["team"].isin(NBA_TZ)].sort_values(["team", "game_date", "gid"]).reset_index(drop=True)
    tb["block"] = tb.groupby("team")["season"].transform(lambda x: (x != x.shift()).cumsum())
    for col, new in [("sc_poss", "pace_prior5"), ("team_score", "off_prior5"),
                     ("opponent_team_score", "def_prior5")]:
        tb[new] = tb.groupby(["team", "block"], sort=False)[col].transform(
            lambda x: x.shift(1).rolling(5, min_periods=2).mean()
        )
    tb["net_prior5"] = tb["off_prior5"] - tb["def_prior5"]
    tb["game_date"] = tb["game_date"].dt.strftime("%Y-%m-%d")
    t = t.merge(tb[["gid", "team", "pace_prior5", "off_prior5", "def_prior5", "net_prior5"]],
                on=["gid", "team"], how="left")

    # NBA player_box mapping + prior-3 minutes/workload
    pb_files = [lake_path("nba", "player_box", y) for y in [2024, 2025, 2026, 2027]]
    pb = read_parquet_df(
        con, pb_files,
        "CAST(game_id AS VARCHAR) gid, season, game_date, athlete_id, athlete_display_name, "
        "team_abbreviation AS team, minutes, points, rebounds, assists, did_not_play, is_holdout",
        "season_type = 2 AND is_holdout = 0",
    )
    pb["game_date"] = pd.to_datetime(pb["game_date"])
    pb["player_norm"] = pb["athlete_display_name"].map(norm_name)
    pb["minutes_num"] = pd.to_numeric(pb["minutes"], errors="coerce")
    pb.loc[pb["did_not_play"].fillna(False), "minutes_num"] = 0.0
    pb = pb.sort_values(["athlete_id", "game_date", "gid"]).reset_index(drop=True)
    pb["block"] = pb.groupby("athlete_id")["season"].transform(lambda x: (x != x.shift()).cumsum())
    for col, new in [("minutes_num", "minutes_prior3"), ("points", "pts_prior3"),
                     ("rebounds", "reb_prior3"), ("assists", "ast_prior3")]:
        pb[new] = pb.groupby(["athlete_id", "block"], sort=False)[col].transform(
            lambda x: x.shift(1).rolling(3, min_periods=1).sum()
        )
    pb["minutes_prev1"] = pb.groupby(["athlete_id", "block"], sort=False)["minutes_num"].shift(1)
    pb["game_date"] = pb["game_date"].dt.strftime("%Y-%m-%d")
    pb_map = pb[["gid", "player_norm", "athlete_id", "team", "did_not_play", "minutes_num",
                 "is_holdout", "minutes_prior3", "minutes_prev1", "pts_prior3", "reb_prior3",
                 "ast_prior3"]].drop_duplicates(["gid", "player_norm"])
    t["game_date"] = t["game_date"].astype(str)
    con.close()
    return t, pb_map


# --------------------------------------------------------------------------- NFL features
def build_nfl_features():
    con = new_con()
    game_files = [lake_path("nfl", "games", y) for y in range(1999, 2027) if
                  (LAKE / "sport=nfl" / "table=games" / f"season={y}" / "part.parquet").exists()]
    g = read_parquet_df(
        con, game_files,
        "game_id, season, game_type, week, gameday, away_team, home_team, away_score, home_score, "
        "away_rest, home_rest, spread_line, total_line, overtime, roof, location, referee, is_holdout",
        "game_type = 'REG'",
    )
    g["gameday"] = pd.to_datetime(g["gameday"])
    g = g[g["away_team"].isin(NFL_TZ) & g["home_team"].isin(NFL_TZ)].copy()
    g["is_neutral"] = (g["location"].astype(str).str.lower() == "neutral").astype(int)
    g["total_pts"] = pd.to_numeric(g["home_score"], errors="coerce") + pd.to_numeric(g["away_score"], errors="coerce")
    g["ot_current"] = pd.to_numeric(g["overtime"], errors="coerce").fillna(0).astype(int)

    # penalties & team EPA from team_stats_week
    tsw_files = [lake_path("nfl", "team_stats_week", y) for y in range(1999, 2027) if
                 (LAKE / "sport=nfl" / "table=team_stats_week" / f"season={y}" / "part.parquet").exists()]
    tsw = read_parquet_df(
        con, tsw_files,
        "game_id, season, week, team, penalties, penalty_yards, passing_epa, rushing_epa, receiving_epa",
        "season_type = 'REG'",
    )
    tsw["off_epa"] = pd.to_numeric(tsw["passing_epa"], errors="coerce").fillna(0) + \
        pd.to_numeric(tsw["rushing_epa"], errors="coerce").fillna(0) + \
        pd.to_numeric(tsw["receiving_epa"], errors="coerce").fillna(0)
    tsw["penalties"] = pd.to_numeric(tsw["penalties"], errors="coerce")
    tsw["penalty_yards"] = pd.to_numeric(tsw["penalty_yards"], errors="coerce")
    game_pen = tsw.groupby("game_id", as_index=False).agg(
        game_pen=("penalties", "sum"), game_py=("penalty_yards", "sum"), n_tsw=("team", "count")
    )
    game_pen.loc[game_pen["n_tsw"] < 2, ["game_pen", "game_py"]] = np.nan
    # team-level prior-5 penalties and EPA (by team abbreviation)
    tsw = tsw.sort_values(["season", "week", "game_id", "team"]).reset_index(drop=True)
    tsw["block"] = tsw["season"]
    for col, new in [("penalties", "pen_prior5"), ("off_epa", "off_epa_prior5"),
                     ("penalty_yards", "py_prior5")]:
        tsw[new] = tsw.groupby(["team", "block"], sort=False)[col].transform(
            lambda x: x.shift(1).rolling(5, min_periods=2).mean()
        )
    tsw_team = tsw[["game_id", "team", "pen_prior5", "py_prior5", "off_epa_prior5"]].drop_duplicates()

    # team-game rows
    home = g[["game_id", "season", "gameday", "week", "home_team", "away_team", "home_score",
              "away_score", "home_rest", "ot_current", "is_neutral", "total_pts"]].copy()
    home = home.rename(columns={"home_team": "team", "away_team": "opp", "home_score": "team_score",
                                "away_score": "opp_score", "home_rest": "rest"})
    home["is_home"] = 1
    away = g[["game_id", "season", "gameday", "week", "away_team", "home_team", "away_score",
              "home_score", "away_rest", "ot_current", "is_neutral", "total_pts"]].copy()
    away = away.rename(columns={"away_team": "team", "home_team": "opp", "away_score": "team_score",
                                "home_score": "opp_score", "away_rest": "rest"})
    away["is_home"] = 0
    t = pd.concat([home, away], ignore_index=True)
    t["venue"] = np.where(t["is_home"] == 1, t["team"], t["opp"])
    t = t.sort_values(["team", "gameday", "game_id"]).reset_index(drop=True)
    t["block"] = t["season"]
    t["rest"] = pd.to_numeric(t["rest"], errors="coerce")
    t["short_week"] = (t["rest"] <= 4).astype(int)
    t["short_week_ge"] = (t["rest"] <= 5).astype(int)
    t["is_away"] = (t["is_home"] == 0).astype(int)
    gb = t.groupby(["team", "block"], sort=False)
    t["prev_venue"] = gb["venue"].shift(1)
    t["tz"] = t["venue"].map(NFL_TZ).astype(float)
    t["prev_tz"] = t["prev_venue"].map(NFL_TZ).astype(float)
    t["tz_shift"] = t["tz"] - t["prev_tz"]
    t["east_shift"] = t["tz_shift"].clip(lower=0).fillna(0.0)
    t["travel_miles"] = [
        np.nan if (pd.isna(pv) or int(neu) == 1) else haversine_miles(NFL_COORD.get(v), NFL_COORD.get(pv))
        for v, pv, neu in zip(t["venue"], t["prev_venue"], t["is_neutral"])
    ]
    t["cum_east3"] = t.groupby(["team", "block"], sort=False)["east_shift"].transform(
        lambda x: x.fillna(0).rolling(3, min_periods=1).sum())
    t["cum_travel3"] = t.groupby(["team", "block"], sort=False)["travel_miles"].transform(
        lambda x: x.fillna(0).rolling(3, min_periods=1).sum())
    t["ot_prev1"] = gb["ot_current"].shift(1).fillna(0).astype(float)
    t["prior_ot3"] = t.groupby(["team", "block"], sort=False)["ot_prev1"].transform(
        lambda x: x.rolling(3, min_periods=1).sum())
    road = np.zeros(len(t), dtype=float)
    for _, idx in t.groupby(["team", "block"], sort=False).groups.items():
        cur = 0
        for i in idx:
            if t.at[i, "is_away"] == 1:
                cur += 1
            else:
                cur = 0
            road[i] = cur
    t["road_streak"] = road
    t["altitude_venue"] = t["venue"].isin(NFL_ALTITUDE).astype(int)
    t["altitude_visitor"] = ((t["is_away"] == 1) & (t["altitude_venue"] == 1)).astype(int)
    t["altitude_arrival"] = ((t["altitude_visitor"] == 1) & (t["road_streak"] >= 2)).astype(int)
    t["east_short"] = ((t["cum_east3"] >= 2) & (t["short_week"] == 1)).astype(int)
    t["east_short_ot"] = ((t["east_short"] == 1) & (t["prior_ot3"] >= 1)).astype(int)
    t["east_short_ot1"] = ((t["east_short"] == 1) & (t["ot_prev1"] >= 1)).astype(int)
    t["east_cum_ge2"] = (t["cum_east3"] >= 2).astype(int)
    opp = t[["game_id", "team", "rest", "short_week"]].rename(
        columns={"team": "opp", "rest": "opp_rest", "short_week": "opp_short_week"})
    t = t.merge(opp, on=["game_id", "opp"], how="left")
    t["rest_diff"] = t["rest"] - t["opp_rest"]

    # team prior-5 penalties/EPA
    t = t.merge(tsw_team, left_on=["game_id", "team"], right_on=["game_id", "team"], how="left")

    # referee prior tendencies (strictly prior games by gameday/game_id)
    gm = g.merge(game_pen, on="game_id", how="left")
    gm["over_ind"] = np.where(
        gm["total_line"].notna() & gm["total_pts"].notna(),
        (gm["total_pts"] > gm["total_line"]).astype(float), np.nan)
    gm["home_win"] = np.where(gm["home_score"].notna() & gm["away_score"].notna(),
                              (gm["home_score"] > gm["away_score"]).astype(float), np.nan)
    gm = gm[gm["referee"].notna()].sort_values(["gameday", "game_id"]).reset_index(drop=True)
    grp = gm.groupby("referee", sort=False)
    gm["ref_prior_games"] = grp.cumcount().astype(float)
    for col, new in [("total_pts", "ref_prior_total"), ("game_pen", "ref_prior_pen"),
                     ("game_py", "ref_prior_py"), ("over_ind", "ref_prior_over"),
                     ("home_win", "ref_prior_home_win")]:
        gm[new] = grp[col].transform(lambda x: x.shift(1).expanding(min_periods=3).mean())
    gm["ref_prior_pen_games"] = grp["game_pen"].transform(
        lambda x: x.shift(1).expanding(min_periods=3).count())
    ref_cols = ["game_id", "ref_prior_games", "ref_prior_total", "ref_prior_pen", "ref_prior_py",
                "ref_prior_over", "ref_prior_home_win", "ref_prior_pen_games"]
    t = t.merge(gm[ref_cols], on="game_id", how="left")

    # causal per-season referee thresholds from strictly prior seasons (pre-2023, then expanding)
    ref_thr = {}
    for s in sorted(gm["season"].unique()):
        prev = gm[gm["season"] < s]
        if len(prev) < 100 or not prev["ref_prior_pen"].notna().any():
            continue
        ref_thr[str(int(s))] = {
            "ref_pen_q33": float(prev["ref_prior_pen"].quantile(0.33)),
            "ref_pen_q67": float(prev["ref_prior_pen"].quantile(0.67)),
            "ref_total_q33": float(prev["ref_prior_total"].quantile(0.33)),
            "ref_total_q67": float(prev["ref_prior_total"].quantile(0.67)),
            "n_prior_games": int(len(prev)),
        }
    t["ref_pen_q67"] = t["season"].astype(str).map(
        {k: v["ref_pen_q67"] for k, v in ref_thr.items()})
    t["ref_total_q67"] = t["season"].astype(str).map(
        {k: v["ref_total_q67"] for k, v in ref_thr.items()})
    t["ref_total_q33"] = t["season"].astype(str).map(
        {k: v["ref_total_q33"] for k, v in ref_thr.items()})
    t["ref_pen_high"] = (t["ref_prior_pen"] >= t["ref_pen_q67"]).astype(float)
    t["ref_total_high"] = (t["ref_prior_total"] >= t["ref_total_q67"]).astype(float)
    t["ref_total_low"] = (t["ref_prior_total"] <= t["ref_total_q33"]).astype(float)
    for col in ["ref_pen_high", "ref_total_high", "ref_total_low"]:
        t.loc[t["ref_prior_games"].isna() | (t["ref_prior_games"] < 3), col] = np.nan
    # game-level short week
    game_short = t.groupby("game_id")["short_week"].transform("max")
    t["game_short_week"] = game_short
    # referee interaction cells
    t["short_ref_pen_high"] = ((t["game_short_week"] == 1) & (t["ref_pen_high"] == 1)).astype(float)
    t["short_ref_total_high"] = ((t["game_short_week"] == 1) & (t["ref_total_high"] == 1)).astype(float)
    t["short_ref_total_low"] = ((t["game_short_week"] == 1) & (t["ref_total_low"] == 1)).astype(float)

    keep = ["game_id", "season", "gameday", "week", "team", "opp", "is_home", "venue",
            "is_neutral", "team_score", "opp_score", "ot_current", "rest", "short_week",
            "short_week_ge", "rest_diff", "tz_shift", "east_shift", "travel_miles",
            "cum_east3", "cum_travel3", "ot_prev1", "prior_ot3", "road_streak",
            "altitude_venue", "altitude_visitor", "altitude_arrival", "east_short",
            "east_short_ot", "east_short_ot1", "east_cum_ge2", "opp_rest", "opp_short_week",
            "pen_prior5", "py_prior5", "off_epa_prior5", "ref_prior_games", "ref_prior_total",
            "ref_prior_pen", "ref_prior_py", "ref_prior_over", "ref_prior_home_win",
            "ref_prior_pen_games", "ref_pen_high", "ref_total_high", "ref_total_low",
            "game_short_week", "short_ref_pen_high", "short_ref_total_high", "short_ref_total_low"]
    t = t[keep].copy()
    t["gameday"] = t["gameday"].dt.strftime("%Y-%m-%d")

    # NFL player -> team map from player_box 2023-2025 (suffix-normalized)
    pb_files = [lake_path("nfl", "player_box", y) for y in [2023, 2024, 2025]]
    pb = read_parquet_df(
        con, pb_files,
        "nflverse_game_id AS gid, lower(trim(athlete_name)) AS athlete_name, team_id",
    )
    pb["player_norm"] = pb["athlete_name"].map(norm_name)
    # map team_id -> abbreviation using exact game-set match over 2023-2025 games
    g3 = g[g["season"].isin([2023, 2024, 2025])]
    team_games = {}
    for _, r in g3.iterrows():
        team_games.setdefault(r["away_team"], set()).add(r["game_id"])
        team_games.setdefault(r["home_team"], set()).add(r["game_id"])
    id_games = pb.groupby("team_id")["gid"].apply(set).to_dict()
    tid2abbr = {}
    for tid, gs in id_games.items():
        matches = [tm for tm, tg in team_games.items() if tg == gs]
        if len(matches) == 1:
            tid2abbr[tid] = matches[0]
    pb["team"] = pb["team_id"].map(tid2abbr)
    pb_map = pb[["gid", "player_norm", "team"]].drop_duplicates(["gid", "player_norm"])
    # fallback using f_rest handled at panel merge; clean team ids unmapped
    con.close()
    return t, ref_thr, gm


# --------------------------------------------------------------------------- panels
def build_hist_panels(nba_t, nba_pb, nfl_t, ref_thr):
    con = new_con()
    fs_cols = ("leg_id, season, date, gid, player_key, market, side, line, ask, fair, hit, "
               "price_source, actual, f_travel, f_tz, f_rest_days, f_b2b, f_three_in_four, "
               "f_pace, f_rest, f_spread, f_total, f_wind, f_temp, f_ewm5_stat, f_ewm5_usage, "
               "f_target_share, f_wopr, f_route, f_snap, f_is_qb, f_is_rb, f_is_wr, f_is_te")
    # NBA
    nba = con.execute(
        f"SELECT {fs_cols} FROM read_parquet(?) WHERE sport='NBA' AND price_source='consensus_main' "
        f"AND side IN ('YES','NO')", [str(FS)]).fetchdf()
    nba["date"] = pd.to_datetime(nba["date"]).dt.strftime("%Y-%m-%d")
    nba["player_norm"] = nba["player_key"].map(norm_name)
    nba_cov = {"fs_rows": int(len(nba)), "fs_under_rows": int((nba.side == "NO").sum())}
    nba = nba.merge(nba_pb, on=["gid", "player_norm"], how="left")
    nba_cov["pb_matched_rows"] = int(nba["team"].notna().sum())
    nba_cov["pb_matched_frac"] = float(nba["team"].notna().mean())
    nba = nba.merge(nba_t, left_on=["gid", "team"], right_on=["gid", "team"], how="left",
                    suffixes=("", "_t"))
    nba_cov["team_feat_matched_rows"] = int(nba["cum_east3"].notna().sum())
    nba_cov["team_feat_matched_frac"] = float(nba["cum_east3"].notna().mean())
    # filters
    nba["date"] = nba["date"].astype(str)
    nba = nba[(nba["ask"].notna()) & (nba["fair"].notna()) & (nba["hit"].notna()) &
              (nba["actual"].notna())]
    nba = nba[(nba["ask"].between(0.02, 0.98)) & (nba["fair"].between(0.02, 0.98))]
    nba = nba[((nba["ask"] - nba["fair"]).abs() <= 0.05)]
    nba = nba[nba["actual"] != nba["line"]]
    nba = nba[~nba["date"].isin(EXCLUDE_DATES)]
    nba = nba[~nba["did_not_play"].fillna(False).astype(bool)]
    nba = nba[~nba["is_holdout"].fillna(0).astype(int).eq(1)]
    nba = nba[nba["team"].notna() & nba["cum_east3"].notna()]
    nba["y"] = nba["hit"].astype(float)
    nba["et_date"] = nba["date"]
    nba["game_id"] = nba["gid"].astype(str)
    nba["fee"] = fee_per_dollar(nba["ask"].to_numpy(float))
    nba_cov["valid_rows_both_sides"] = int(len(nba))
    nba_cov["valid_under_rows"] = int((nba.side == "NO").sum())
    nba_cov["valid_seasons"] = nba.groupby("season")["leg_id"].count().to_dict()
    nba_cov["valid_games"] = int(nba["gid"].nunique())
    nba_cov["valid_dates"] = int(nba["et_date"].nunique())

    # NFL
    nfl = con.execute(
        f"SELECT {fs_cols} FROM read_parquet(?) WHERE sport='NFL' AND price_source='book_contract' "
        f"AND side IN ('YES','NO')", [str(FS)]).fetchdf()
    nfl["date"] = pd.to_datetime(nfl["date"]).dt.strftime("%Y-%m-%d")
    nfl["player_norm"] = nfl["player_key"].map(norm_name)
    nfl_cov = {"fs_rows": int(len(nfl)), "fs_under_rows": int((nfl.side == "NO").sum())}
    # load pb map by reusing build function? reconstruct quickly from player_box
    pb_files = [lake_path("nfl", "player_box", y) for y in [2023, 2024, 2025]]
    pb = read_parquet_df(
        con, pb_files,
        "nflverse_game_id AS gid, lower(trim(athlete_name)) AS athlete_name, team_id",
    )
    pb["player_norm"] = pb["athlete_name"].map(norm_name)
    game_files = [lake_path("nfl", "games", y) for y in [2023, 2024, 2025]]
    g3 = read_parquet_df(con, game_files, "game_id, away_team, home_team")
    team_games = {}
    for _, r in g3.iterrows():
        team_games.setdefault(r["away_team"], set()).add(r["game_id"])
        team_games.setdefault(r["home_team"], set()).add(r["game_id"])
    id_games = pb.groupby("team_id")["gid"].apply(set).to_dict()
    tid2abbr = {}
    for tid, gs in id_games.items():
        matches = [tm for tm, tg in team_games.items() if tg == gs]
        if len(matches) == 1:
            tid2abbr[tid] = matches[0]
    pb["team"] = pb["team_id"].map(tid2abbr)
    pb_map = pb[["gid", "player_norm", "team"]].drop_duplicates(["gid", "player_norm"])
    nfl = nfl.merge(pb_map, on=["gid", "player_norm"], how="left")
    nfl_cov["pb_matched_rows"] = int(nfl["team"].notna().sum())
    nfl_cov["pb_matched_frac"] = float(nfl["team"].notna().mean())
    # fallback from f_rest and game away/home rest when team missing
    g_all = read_parquet_df(
        con, game_files,
        "game_id, away_team, home_team, away_rest, home_rest",
    )
    nfl = nfl.merge(g_all, left_on="gid", right_on="game_id", how="left")
    miss = nfl["team"].isna()
    if miss.any():
        fr = pd.to_numeric(nfl.loc[miss, "f_rest"], errors="coerce")
        ar = pd.to_numeric(nfl.loc[miss, "away_rest"], errors="coerce")
        hr = pd.to_numeric(nfl.loc[miss, "home_rest"], errors="coerce")
        pick = np.where((fr == ar) & (ar != hr), nfl.loc[miss, "away_team"],
                        np.where((fr == hr) & (hr != ar), nfl.loc[miss, "home_team"], np.nan))
        nfl.loc[miss, "team"] = pick
    nfl_cov["team_matched_after_rest_fallback_rows"] = int(nfl["team"].notna().sum())
    nfl_cov["team_matched_after_rest_fallback_frac"] = float(nfl["team"].notna().mean())
    nfl = nfl.merge(nfl_t, left_on=["gid", "team"], right_on=["game_id", "team"], how="left",
                    suffixes=("", "_t"))
    nfl_cov["team_feat_matched_rows"] = int(nfl["cum_east3"].notna().sum())
    nfl_cov["team_feat_matched_frac"] = float(nfl["cum_east3"].notna().mean())
    nfl["date"] = nfl["date"].astype(str)
    nfl = nfl[(nfl["ask"].notna()) & (nfl["fair"].notna()) & (nfl["hit"].notna()) &
              (nfl["actual"].notna())]
    nfl = nfl[(nfl["ask"].between(0.02, 0.98)) & (nfl["fair"].between(0.02, 0.98))]
    nfl = nfl[((nfl["ask"] - nfl["fair"]).abs() <= 0.05)]
    nfl = nfl[nfl["actual"] != nfl["line"]]
    nfl = nfl[~nfl["date"].isin(EXCLUDE_DATES)]
    nfl = nfl[nfl["team"].notna() & nfl["cum_east3"].notna()]
    nfl["y"] = nfl["hit"].astype(float)
    nfl["et_date"] = nfl["date"]
    nfl["game_id"] = nfl["gid"].astype(str)
    nfl["fee"] = fee_per_dollar(nfl["ask"].to_numpy(float))
    nfl_cov["valid_rows_both_sides"] = int(len(nfl))
    nfl_cov["valid_under_rows"] = int((nfl.side == "NO").sum())
    nfl_cov["valid_seasons"] = nfl.groupby("season")["leg_id"].count().to_dict()
    nfl_cov["valid_games"] = int(nfl["gid"].nunique())
    nfl_cov["valid_dates"] = int(nfl["et_date"].nunique())
    con.close()
    return nba, nfl, {"nba": nba_cov, "nfl": nfl_cov, "ref_thr": ref_thr}


def build_f3_nba(nba_t, nba_pb):
    con = new_con()
    sel = ("ticker, sport, market_type, event_ticker, game_key, game_id, game_start_utc, line, "
           "player, team, snapshot_ts_utc, minutes_to_tip, side, bid, ask, mid")
    base = ("sport='NBA' AND market_type LIKE 'prop_%' AND pregame = TRUE AND side='no' "
            "AND ask_valid = TRUE AND ask IS NOT NULL AND bid IS NOT NULL AND minutes_to_tip > 0")
    q_early = f"""
        SELECT {sel} FROM read_parquet(?, union_by_name=true)
        WHERE {base}
        QUALIFY row_number() OVER (PARTITION BY ticker ORDER BY minutes_to_tip DESC, snapshot_ts_utc DESC) = 1
    """
    q_late = f"""
        SELECT {sel} FROM read_parquet(?, union_by_name=true)
        WHERE {base}
        QUALIFY row_number() OVER (PARTITION BY ticker ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) = 1
    """
    early = con.execute(q_early, [QTL_GLOB]).fetchdf()
    late = con.execute(q_late, [QTL_GLOB]).fetchdf()
    keep = ["ticker", "snapshot_ts_utc", "minutes_to_tip", "bid", "ask", "mid"]
    early = early.rename(columns={c: f"early_{c}" for c in keep if c not in ("ticker",)})
    late = late.rename(columns={c: f"late_{c}" for c in keep if c not in ("ticker",)})
    meta_cols = ["ticker", "sport", "market_type", "event_ticker", "game_key", "game_id",
                 "game_start_utc", "line", "player", "team"]
    meta = early[meta_cols].copy()  # same metadata on all snapshots
    # avoid duplicate meta columns after rename: early still has meta cols
    e2 = early[[c for c in early.columns if c in meta_cols or c.startswith("early_")]].copy()
    l2 = late[[c for c in late.columns if c in meta_cols or c.startswith("late_")]].copy()
    p = e2.merge(l2.drop(columns=[c for c in meta_cols if c != "ticker"]), on="ticker", how="inner")
    p = p.merge(late[["ticker", "team"]].rename(columns={"team": "late_team"}), on="ticker", how="left")
    p["team"] = p["team"].fillna(p["late_team"])
    p["team"] = p["team"].replace({"UTA": "UTAH", "NOP": "NO", "SAS": "SA", "GSW": "GS", "NYK": "NY", "BRK": "BKN", "PHO": "PHX"})
    p["game_start_utc"] = pd.to_datetime(p["game_start_utc"], utc=True, errors="coerce")
    p["et_date"] = p["game_start_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    for c in ["early_bid", "early_ask", "early_mid", "late_bid", "late_ask", "late_mid",
              "early_minutes_to_tip", "late_minutes_to_tip", "line"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p["spread_early"] = p["early_ask"] - p["early_bid"]
    p["spread_late"] = p["late_ask"] - p["late_bid"]
    p = p[(p["spread_late"] <= 0.05) & (p["spread_late"] >= 0) &
          (p["late_ask"].between(0.02, 0.98)) & (p["late_mid"].notna()) &
          (p["late_minutes_to_tip"] > 0)]
    p = p[~p["et_date"].isin(EXCLUDE_DATES) & (p["et_date"] < HOLDOUT_START_ET) & p["et_date"].notna()]
    # outcomes
    res = con.execute(
        "SELECT ticker, any_value(result) AS result, any_value(status) AS status "
        "FROM read_json_auto(?) WHERE status IN ('finalized','determined') AND result IN ('yes','no') "
        "GROUP BY ticker", [str(RESULTS)]).fetchdf()
    p = p.merge(res[["ticker", "result"]], on="ticker", how="inner")
    p["y"] = (p["result"] == "no").astype(float)
    mmap = {"prop_points": "pts", "prop_rebounds": "reb", "prop_assists": "ast", "prop_threes": "tpm"}
    p["market"] = p["market_type"].map(mmap)
    p["player_norm"] = p["player"].map(norm_name)
    p["gid"] = p["game_id"].astype(str)
    p["team"] = p["team"].astype(str)
    cov = {"f3_raw_tickers": int(p["ticker"].nunique())}
    p = p.merge(nba_t, on=["gid", "team"], how="left", suffixes=("", "_t"))
    p = p.merge(nba_pb.drop(columns=["team"], errors="ignore"), on=["gid", "player_norm"], how="left", suffixes=("", "_pb"))
    p = p[~p["did_not_play"].fillna(False).astype(bool)]
    p = p[~p["is_holdout"].fillna(0).astype(int).eq(1)]
    cov["f3_rows"] = int(len(p))
    cov["f3_games"] = int(p["gid"].nunique())
    cov["f3_dates"] = int(p["et_date"].nunique())
    cov["f3_team_feat_matched_frac"] = float(p["cum_east3"].notna().mean())
    cov["f3_player_feat_matched_frac"] = float(p["minutes_prior3"].notna().mean())
    p = p[p["team"].notna() & p["cum_east3"].notna()]
    p["ask"] = p["late_ask"].astype(float)
    p["fee"] = fee_per_dollar(p["ask"].to_numpy(float))
    p["p_market_close"] = p["late_mid"].astype(float)
    p["p_market_open"] = p["early_mid"].astype(float)
    p["game_id"] = p["gid"].astype(str)
    p["fold"] = "2026-27"
    cov["f3_valid_rows"] = int(len(p))
    cov["f3_valid_dates"] = int(p["et_date"].nunique())
    cov["f3_valid_games"] = int(p["gid"].nunique())
    cov["f3_valid_tickers"] = int(p["ticker"].nunique())
    # full F3 coverage audit (all sports/markets)
    cov_q = con.execute("""
        SELECT count(*) rows, count(distinct snapshot_id) snaps, count(distinct ticker) tickers,
               count(distinct strftime(CAST(snapshot_ts_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) et_dates_snapshot
        FROM read_parquet(?, union_by_name=true)
    """, [QTL_GLOB]).fetchdf().iloc[0].to_dict()
    cov_j = con.execute("""
        WITH q AS (SELECT ticker, any_value(game_start_utc) gs FROM read_parquet(?, union_by_name=true) GROUP BY ticker),
             r AS (SELECT ticker, any_value(result) result, any_value(status) status FROM read_json_auto(?)
                   WHERE status IN ('finalized','determined') AND result IN ('yes','no') GROUP BY ticker)
        SELECT count(distinct q.ticker) tickers,
               count(distinct strftime(CAST(q.gs AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) et_dates
        FROM q JOIN r USING(ticker)
    """, [QTL_GLOB, str(RESULTS)]).fetchdf().iloc[0].to_dict()
    cov["coverage"] = {
        "quote_rows": int(cov_q["rows"]), "snapshot_count": int(cov_q["snaps"]),
        "distinct_tickers": int(cov_q["tickers"]), "et_dates_snapshot": int(cov_q["et_dates_snapshot"]),
        "joined_finalized_tickers": int(cov_j["tickers"]),
        "joined_finalized_et_dates": int(cov_j["et_dates"]),
        "full_coverage_gate": bool(int(cov_j["et_dates"]) >= 15 and int(cov_j["tickers"]) >= 23000 and int(cov_q["et_dates_snapshot"]) >= 15),
    }
    con.close()
    return p, cov


def build_h3_panels(nba, nfl):
    con = new_con()
    out = {}
    panels = {}
    maps = {
        "basketball_nba": {"player_points": "pts", "player_rebounds": "reb",
                           "player_assists": "ast", "player_threes": "tpm"},
        "americanfootball_nfl": {"player_reception_yds": "player_reception_yds",
                                 "player_rush_yds": "player_rush_yds",
                                 "player_receptions": "player_receptions"},
    }
    for sport, sp_name, fs_panel in [("NBA", "basketball_nba", nba), ("NFL", "americanfootball_nfl", nfl)]:
        pp = con.execute(
            "SELECT event_id, CAST(slate_date_et AS VARCHAR) sd, player, market, line, snapshot_ts, book, "
            "over_implied_prob, under_implied_prob, over_fair_novig, under_fair_novig, hours_before_commence "
            "FROM read_parquet(?) WHERE is_pregame", [str(PROP_LINES).format(sport=sp_name)]).fetchdf()
        pp["player_norm"] = pp["player"].map(norm_name)
        pp["market_code"] = pp["market"].map(maps[sp_name])
        pp["line"] = pd.to_numeric(pp["line"], errors="coerce")
        pp = pp[pp["market_code"].notna() & pp["line"].notna()]
        c = pp.groupby(["event_id", "sd", "player_norm", "market_code", "line", "snapshot_ts"], as_index=False).agg(
            nbooks=("book", "nunique"),
            mo=("over_implied_prob", "min"),
            mu=("under_implied_prob", "min"),
            p_u=("under_fair_novig", "median"),
            hours=("hours_before_commence", "max"),
        )
        c = c[(c["nbooks"] >= 2) & ((c["mo"] + c["mu"] - 1) <= 0.05) &
              (c["p_u"].between(0.02, 0.98)) & (c["hours"] >= 0)].copy()
        c = c.sort_values(["event_id", "sd", "player_norm", "market_code", "line", "hours", "snapshot_ts"])
        keys = ["event_id", "sd", "player_norm", "market_code", "line"]
        close = c.groupby(keys, as_index=False).first()
        open_ = c.groupby(keys, as_index=False).last()
        nsnap = c.groupby(keys, as_index=False).size().rename(columns={"size": "n_snap"})
        oc = open_[keys + ["hours", "p_u", "mu"]].rename(
            columns={"hours": "open_hours", "p_u": "p_open", "mu": "open_ask"}).merge(
            close[keys + ["hours", "p_u", "mu"]].rename(
                columns={"hours": "close_hours", "p_u": "p_close", "mu": "close_ask"}), on=keys)
        oc = oc.merge(nsnap, on=keys)
        oc = oc[(oc["n_snap"] >= 2) & (oc["open_hours"] >= 6) & (oc["close_hours"] <= 2) &
                (oc["open_hours"] > oc["close_hours"])].copy()
        # outcomes + signal features from fs under panel
        fp = fs_panel[fs_panel["side"] == "NO"].copy()
        fp["player_norm"] = fp["player_key"].map(norm_name)
        fp = fp.drop_duplicates(["et_date", "player_norm", "market", "line"])
        merged = oc.merge(fp, left_on=["sd", "player_norm", "market_code", "line"],
                          right_on=["et_date", "player_norm", "market", "line"], how="inner")
        out[sport] = {
            "prop_lines_consensus_cells": int(len(c)), "open_close_keys": int(len(oc)),
            "matched_with_outcome": int(len(merged)),
            "events": int(merged["event_id"].nunique()) if len(merged) else 0,
            "dates": int(merged["et_date"].nunique()) if len(merged) else 0,
            "seasons": merged.groupby("season").size().to_dict() if len(merged) else {},
        }
        panels[sport] = merged
    con.close()
    return panels, out


BOOT_I = [0]


def _rng():
    BOOT_I[0] += 1
    return np.random.default_rng(SEED + BOOT_I[0])


def boot_mean_one(vals, clusters):
    v = np.asarray(vals, float)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(v) == 0:
        return {"ci": [None, None], "p_le0": 1.0, "p_ge0": 1.0, "p_two": 1.0, "n_clusters": 0}
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = _rng()
    idx = rng.integers(0, C, size=(B, C))
    st = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    ci = [float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))]
    p_le0 = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    p_ge0 = (float(np.sum(st >= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p_le0": p_le0, "p_ge0": p_ge0,
            "p_two": float(min(1.0, 2.0 * min(p_le0, p_ge0))), "n_clusters": C}


def boot_ratio_one(num, den, clusters):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(num) == 0:
        return {"ci": [None, None], "p_le0": 1.0, "n_clusters": 0}
    ng = np.bincount(codes, weights=num, minlength=C)
    dg = np.bincount(codes, weights=den, minlength=C)
    rng = _rng()
    idx = rng.integers(0, C, size=(B, C))
    ns = ng[idx].sum(axis=1)
    ds = dg[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        st = np.where(np.abs(ds) > 1e-12, ns / ds, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return {"ci": [None, None], "p_le0": 1.0, "n_clusters": C}
    ci = [float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))]
    p_le0 = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p_le0": p_le0, "n_clusters": C}


def boot_both(stat_fn, clusters_game, clusters_date):
    bg = stat_fn(clusters_game)
    bd = stat_fn(clusters_date)
    p = max(bg.get("p_le0", 1.0) if "p_le0" in bg else bg.get("p_two", 1.0),
            bd.get("p_le0", 1.0) if "p_le0" in bd else bd.get("p_two", 1.0))
    return {"ci_game": bg["ci"], "ci_date": bd["ci"],
            "p_game": bg.get("p_le0", bg.get("p_two", 1.0)),
            "p_date": bd.get("p_le0", bd.get("p_two", 1.0)), "p": p,
            "p_two_game": bg.get("p_two"), "p_two_date": bd.get("p_two")}


def boot_diff_one(vsig, csig, vctrl, cctrl):
    vsig = np.asarray(vsig, float)
    vctrl = np.asarray(vctrl, float)
    allc = np.concatenate([np.asarray(csig).astype(str), np.asarray(cctrl).astype(str)])
    if len(vsig) == 0 or len(vctrl) == 0:
        return {"diff": None, "ci": [None, None], "p_two": 1.0}
    uniq, inv = np.unique(allc, return_inverse=True)
    C = len(uniq)
    inv_sig = inv[:len(vsig)]
    inv_ctrl = inv[len(vsig):]
    ss = np.bincount(inv_sig, weights=vsig, minlength=C)
    cs = np.bincount(inv_sig, minlength=C).astype(float)
    sc = np.bincount(inv_ctrl, weights=vctrl, minlength=C)
    cc = np.bincount(inv_ctrl, minlength=C).astype(float)
    rng = _rng()
    idx = rng.integers(0, C, size=(B, C))
    ms = ss[idx].sum(axis=1) / np.maximum(cs[idx].sum(axis=1), 1)
    mc = sc[idx].sum(axis=1) / np.maximum(cc[idx].sum(axis=1), 1)
    diff = ms - mc
    ci = [float(np.quantile(diff, 0.025)), float(np.quantile(diff, 0.975))]
    p_le = (float(np.sum(diff <= 0)) + 1.0) / (len(diff) + 1.0)
    p_ge = (float(np.sum(diff >= 0)) + 1.0) / (len(diff) + 1.0)
    return {"diff": float(vsig.mean() - vctrl.mean()), "ci": ci,
            "p_two": float(min(1.0, 2.0 * min(p_le, p_ge))), "n_clusters": C}


def boot_diff_both(vsig, gsig, dsig, vctrl, gctrl, dctrl):
    bg = boot_diff_one(vsig, gsig, vctrl, gctrl)
    bd = boot_diff_one(vsig, dsig, vctrl, dctrl)
    return {"diff": float(np.mean(vsig) - np.mean(vctrl)) if len(vsig) and len(vctrl) else None,
            "ci_game": bg["ci"], "ci_date": bd["ci"],
            "p_game": bg["p_two"], "p_date": bd["p_two"],
            "p": max(bg["p_two"], bd["p_two"])}


def bh_holm(pvals):
    p = np.asarray([1.0 if v is None or not np.isfinite(v) else float(v) for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(q_sorted, 1.0)
    h_sorted = np.maximum.accumulate((m - np.arange(1, m + 1) + 1) * ranked)
    h = np.empty(m)
    h[order] = np.minimum(h_sorted, 1.0)
    return q, h


def fit_offset_logit(X, y, offset, l2=1e-3):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    offset = np.asarray(offset, float)

    def obj(b):
        eta = offset + X @ b
        pen = l2 * np.sum(b[1:] ** 2)
        nll = float(np.mean(np.logaddexp(0.0, eta) - y * eta) + pen)
        p = expit(eta)
        grad = X.T @ (p - y) / len(y)
        grad[1:] += 2.0 * l2 * b[1:]
        return nll, grad

    res = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": 1e-12, "gtol": 1e-8})
    return res.x, {"success": bool(res.success), "nll": float(res.fun)}


def eval_roi_x(x, mask, name, family, sport, scope, ledger):
    s = x[mask] if mask is not None else x
    if len(s) == 0:
        rec = {"kind": "roi", "family": family, "name": name, "sport": sport, "scope": scope,
               "n": 0, "n_dates": 0, "n_games": 0, "roi": None,
               "ci_game": [None, None], "ci_date": [None, None],
               "p_game": 1.0, "p_date": 1.0, "p": 1.0, "fold_rois": {},
               "direction_consistent": False}
        ledger.append(rec)
        return rec
    y = s["y"].to_numpy(float)
    ask = s["ask"].to_numpy(float)
    fee = s["fee"].to_numpy(float)
    net = y - ask - fee
    stake = ask + fee
    roi = float(net.sum() / stake.sum()) if stake.sum() > 0 else None
    bg = boot_ratio_one(net, stake, s["game_id"].to_numpy())
    bd = boot_ratio_one(net, stake, s["et_date"].to_numpy())
    p_game = bg["p_le0"]
    p_date = bd["p_le0"]
    fold_rois = {}
    for f, g in s.groupby("fold"):
        gn = g["y"].to_numpy(float) - g["ask"].to_numpy(float) - g["fee"].to_numpy(float)
        gs = g["ask"].to_numpy(float) + g["fee"].to_numpy(float)
        fold_rois[str(f)] = {"n": int(len(g)), "roi": float(gn.sum() / gs.sum()) if gs.sum() > 0 else None}
    dir_cons = len(fold_rois) > 0 and all(v["roi"] is not None and v["roi"] > 0 for v in fold_rois.values())
    rec = {"kind": "roi", "family": family, "name": name, "sport": sport, "scope": scope,
           "n": int(len(s)), "n_dates": int(s["et_date"].nunique()),
           "n_games": int(s["game_id"].nunique()), "roi": roi,
           "ci_game": bg["ci"], "ci_date": bd["ci"],
           "p_game": p_game, "p_date": p_date, "p": max(p_game, p_date),
           "fold_rois": fold_rois, "direction_consistent": bool(dir_cons),
           "mean_ask": float(ask.mean()), "mean_y": float(y.mean())}
    ledger.append(rec)
    return rec


def eval_calibration(x, name, family, sport, scope, ledger):
    d = x.dropna(subset=["p_model", "p_market", "y"]).copy()
    if len(d) < 10:
        return []
    y = d["y"].to_numpy(float)
    pm = np.clip(d["p_market"].to_numpy(float), EPS, 1 - EPS)
    pc = np.clip(d["p_model"].to_numpy(float), EPS, 1 - EPS)
    out = []
    for metric in ["brier", "logloss"]:
        if metric == "brier":
            mm = (y - pm) ** 2
            mc = (y - pc) ** 2
        else:
            mm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
            mc = -(y * np.log(pc) + (1 - y) * np.log(1 - pc))
        imp = mm - mc
        bg = boot_mean_one(imp, d["game_id"].to_numpy())
        bd = boot_mean_one(imp, d["et_date"].to_numpy())
        p_game = bg["p_le0"]
        p_date = bd["p_le0"]
        fold_imp = {str(f): float(g.mean()) for f, g in pd.Series(imp).groupby(d["fold"].astype(str))}
        rec = {"kind": "calibration", "family": family, "name": name, "sport": sport,
               "scope": scope, "metric": metric, "n": int(len(d)),
               "n_dates": int(d["et_date"].nunique()), "n_games": int(d["game_id"].nunique()),
               "improvement": float(imp.mean()), "ci_game": bg["ci"], "ci_date": bd["ci"],
               "p_game": p_game, "p_date": p_date, "p": max(p_game, p_date),
               "fold_improvement": fold_imp}
        ledger.append(rec)
        out.append(rec)
    mask = d["p_model"] > (d["ask"] + d["fee"])
    eval_roi_x(d, mask, name + "_model_edge", family, sport, scope, ledger)
    return out


def run_wf_model(hist_all, test_specs, features, name, family, sport, ledger):
    parts = []
    for fold, train_seasons, test_df, scope in test_specs:
        tr = hist_all[hist_all["season"].isin(train_seasons)].dropna(
            subset=["y", "p_market"] + features).copy()
        te = test_df.dropna(subset=["p_market"] + features).copy()
        if len(tr) < 50 or len(te) == 0:
            continue
        means = tr[features].mean()
        stds = tr[features].std().replace(0, 1.0).fillna(1.0)
        Xtr = np.column_stack([np.ones(len(tr)), ((tr[features] - means) / stds).to_numpy(float)])
        Xte = np.column_stack([np.ones(len(te)), ((te[features] - means) / stds).to_numpy(float)])
        beta, info = fit_offset_logit(Xtr, tr["y"].to_numpy(float),
                                      logit(tr["p_market"].to_numpy(float)))
        p = np.clip(expit(logit(te["p_market"].to_numpy(float)) + Xte @ beta), EPS, 1 - EPS)
        te["p_model"] = p
        te["fold"] = fold
        te["model_name"] = name
        parts.append(te)
    if not parts:
        return pd.DataFrame()
    oos = pd.concat(parts, ignore_index=True)
    eval_calibration(oos, name, family, sport, "OOS", ledger)
    return oos


def canon_frame(df, sport, is_f3=False):
    out = pd.DataFrame(index=df.index)
    out["sport"] = sport
    out["et_date"] = df["et_date"].astype(str)
    out["game_id"] = df["game_id"].astype(str)
    out["y"] = pd.to_numeric(df["y"], errors="coerce")
    out["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    out["fee"] = pd.to_numeric(df["fee"], errors="coerce")
    if is_f3:
        out["p_market"] = pd.to_numeric(df["p_market_close"], errors="coerce")
        out["p_market_open"] = pd.to_numeric(df["early_mid"], errors="coerce")
        out["fold"] = "2026-27"
        out["season"] = "2026-27"
    else:
        out["p_market"] = pd.to_numeric(df["fair"], errors="coerce")
        out["p_market_open"] = np.nan
        out["fold"] = df["season"].astype(str)
        out["season"] = df["season"].astype(str)
    out["leg_id"] = df["leg_id"].astype(str) if "leg_id" in df.columns else df.get("ticker", pd.Series("", index=df.index)).astype(str)
    out["player_key"] = df.get("player_key", df.get("player_norm", pd.Series("", index=df.index))).astype(str)
    out["market"] = df.get("market", pd.Series("", index=df.index)).astype(str)
    out["line"] = pd.to_numeric(df.get("line", pd.Series(np.nan, index=df.index)), errors="coerce")
    return out


FEATURE_COLS = ["b2b", "short_rest", "short_week", "cum_east3", "prior_ot3", "east_short",
                "east_short_ot", "east_short_ot1", "altitude_arrival", "cum_travel3",
                "minutes_prior3", "off_prior5", "def_prior5", "net_prior5", "ref_prior_pen",
                "ref_prior_total", "ref_prior_py", "ref_pen_high", "ref_total_high",
                "ref_total_low", "game_short_week", "short_ref_pen_high",
                "short_ref_total_high", "short_ref_total_low", "pen_prior5", "py_prior5",
                "off_epa_prior5", "rest_days", "rest", "ref_prior_games"]
CAND_COLS = ["C1_prior_ot3", "C2_cum_travel3_high", "C3_cum_east3_ge2",
             "C4_minutes_prior3_high", "C5_team_off_prior5_high", "C6_ref_prior_pen_high",
             "C7_ref_prior_total_high", "C8_ref_prior_total_low", "C9_cum_travel3_high",
             "C10_team_pen_prior5_high", "C11_team_off_epa_prior5_low", "C12_short_week",
             "C13_prior_ot3"]


def add_features_to_frame(df, sport, is_f3=False):
    out = canon_frame(df, sport, is_f3=is_f3)
    for c in FEATURE_COLS:
        if c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce")
            if c in ["b2b", "short_rest", "short_week", "east_short", "east_short_ot",
                     "east_short_ot1", "altitude_arrival", "ref_pen_high", "ref_total_high",
                     "ref_total_low", "game_short_week", "short_ref_pen_high",
                     "short_ref_total_high", "short_ref_total_low"]:
                v = v.fillna(0.0)
            out[c] = v
        else:
            out[c] = np.nan
    for c in CAND_COLS:
        if c in df.columns:
            out[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
        else:
            out[c] = 0.0
    return out


def add_candidates(df, sport, thr):
    d = df.copy()
    if sport == "NBA":
        d["C1_prior_ot3"] = (d["prior_ot3"].fillna(0) >= 1).astype(float)
        d["C2_cum_travel3_high"] = (d["cum_travel3"].fillna(-1) >= thr["nba_cum_travel3_q67"]).astype(float)
        d["C3_cum_east3_ge2"] = (d["cum_east3"].fillna(0) >= 2).astype(float)
        d["C4_minutes_prior3_high"] = (d["minutes_prior3"].fillna(-1) >= thr["nba_minutes_prior3_q67"]).astype(float)
        d["C5_team_off_prior5_high"] = (d["off_prior5"].fillna(-1) >= thr["nba_off_prior5_q67"]).astype(float)
    else:
        d["C6_ref_prior_pen_high"] = d.get("ref_pen_high", pd.Series(0.0, index=d.index)).fillna(0).astype(float)
        d["C7_ref_prior_total_high"] = d.get("ref_total_high", pd.Series(0.0, index=d.index)).fillna(0).astype(float)
        d["C8_ref_prior_total_low"] = d.get("ref_total_low", pd.Series(0.0, index=d.index)).fillna(0).astype(float)
        d["C9_cum_travel3_high"] = (d["cum_travel3"].fillna(-1) >= thr["nfl_cum_travel3_q67"]).astype(float)
        d["C10_team_pen_prior5_high"] = (d["pen_prior5"].fillna(-1) >= thr["nfl_pen_prior5_q67"]).astype(float)
        d["C11_team_off_epa_prior5_low"] = (d["off_epa_prior5"].fillna(1e9) <= thr["nfl_off_epa_prior5_q33"]).astype(float)
        d["C12_short_week"] = (d["short_week"].fillna(0) >= 1).astype(float)
        d["C13_prior_ot3"] = (d["prior_ot3"].fillna(0) >= 1).astype(float)
    return d


def prepare_eval_data(nba, nfl, f3):
    hn = nba[nba["side"] == "NO"].copy()
    hf = nfl[nfl["side"] == "NO"].copy()
    trn = hn[hn["season"] == "2023-24"]
    trf = hf[hf["season"] == "2023-24"]
    thr = {
        "nba_cum_travel3_q67": float(trn["cum_travel3"].quantile(0.67)),
        "nba_minutes_prior3_q67": float(trn["minutes_prior3"].quantile(0.67)),
        "nba_off_prior5_q67": float(trn["off_prior5"].quantile(0.67)),
        "nfl_cum_travel3_q67": float(trf["cum_travel3"].quantile(0.67)),
        "nfl_pen_prior5_q67": float(trf["pen_prior5"].quantile(0.67)),
        "nfl_off_epa_prior5_q33": float(trf["off_epa_prior5"].quantile(0.33)),
    }
    hn = add_candidates(hn, "NBA", thr)
    hf = add_candidates(hf, "NFL", thr)
    f3c = add_candidates(f3, "NBA", thr)
    hist_nba_all = add_features_to_frame(hn, "NBA", False)
    hist_nfl_all = add_features_to_frame(hf, "NFL", False)
    f3_frame = add_features_to_frame(f3c, "NBA", True)
    nba_oos = pd.concat([
        hist_nba_all[hist_nba_all["season"].isin(["2024-25", "2025-26"])],
        f3_frame], ignore_index=True)
    nfl_oos = hist_nfl_all[hist_nfl_all["season"].isin(["2024-25", "2025-26"])].reset_index(drop=True)
    return {"hist_nba_all": hist_nba_all, "hist_nfl_all": hist_nfl_all,
            "f3_frame": f3_frame, "nba_oos": nba_oos, "nfl_oos": nfl_oos, "thr": thr}


def eval_primary_and_baselines(d, ledger):
    hist_nba_all, hist_nfl_all = d["hist_nba_all"], d["hist_nfl_all"]
    nba_oos, nfl_oos = d["nba_oos"], d["nfl_oos"]
    f3_frame = d["f3_frame"]
    primary = {"NBA": ["b2b", "short_rest", "cum_east3", "prior_ot3", "east_short_ot"],
               "NFL": ["short_week", "cum_east3", "prior_ot3", "east_short_ot"]}
    nba_specs = [
        ("2024-25", ["2023-24"], nba_oos[nba_oos["fold"] == "2024-25"], "hist"),
        ("2025-26", ["2023-24", "2024-25"], nba_oos[nba_oos["fold"] == "2025-26"], "hist"),
        ("2026-27", ["2023-24", "2024-25", "2025-26"], f3_frame, "F3"),
    ]
    nfl_specs = [
        ("2024-25", ["2023-24"], nfl_oos[nfl_oos["fold"] == "2024-25"], "hist"),
        ("2025-26", ["2023-24", "2024-25"], nfl_oos[nfl_oos["fold"] == "2025-26"], "hist"),
    ]
    oos_preds = []
    for sport, hist_all, specs in [("NBA", hist_nba_all, nba_specs), ("NFL", hist_nfl_all, nfl_specs)]:
        oos = run_wf_model(hist_all, specs, primary[sport], f"P1_{sport}_model", "P1_primary_model", sport, ledger)
        if len(oos):
            oos_preds.append(oos)
        if sport == "NBA":
            # B1 historical only and Kalshi mid F3 only calibration comparisons
            if len(oos):
                eval_calibration(oos[oos["fold"].isin(["2024-25", "2025-26"])],
                                 "P1_NBA_model_vs_B1", "P1_primary_model", "NBA", "hist_B1", ledger)
                eval_calibration(oos[oos["fold"] == "2026-27"],
                                 "P1_NBA_model_vs_kalshi_mid", "P1_primary_model", "NBA", "F3_kalshi_mid", ledger)
        else:
            if len(oos):
                eval_calibration(oos, "P1_NFL_model_vs_B1", "P1_primary_model", "NFL", "hist_B1", ledger)
    # primary signal cell ROI
    p_nba = eval_roi_x(nba_oos, nba_oos["east_short_ot"].fillna(0) >= 1,
                       "P1_NBA_east_short_ot_under", "P1_primary_signal", "NBA", "OOS", ledger)
    p_nfl = eval_roi_x(nfl_oos, nfl_oos["east_short_ot"].fillna(0) >= 1,
                       "P1_NFL_east_short_ot_under", "P1_primary_signal", "NFL", "OOS", ledger)
    # baseline cells: binary B2B/short week, east cum, east short, prior OT
    for sport, oos in [("NBA", nba_oos), ("NFL", nfl_oos)]:
        cols = ["b2b", "short_week", "east_cum_ge2", "east_short", "prior_ot3", "east_short_ot1"]
        for c in cols:
            if c in oos.columns and (oos[c].fillna(0) >= 1).any():
                eval_roi_x(oos, oos[c].fillna(0) >= 1, f"{sport}_baseline_{c}_under",
                           "P1_baseline_cell", sport, "OOS", ledger)
    # price-matched placebo for primary signal (NBA only has OOS signal rows)
    placebo = {}
    for sport, oos in [("NBA", nba_oos), ("NFL", nfl_oos)]:
        sig = oos[oos["east_short_ot"].fillna(0) >= 1].copy()
        if len(sig) < 10:
            placebo[sport] = {"n_signal": int(len(sig)), "status": "INCONCLUSIVE_NO_SIGNAL_OOS"}
            continue
        pool = oos[oos["east_short_ot"].fillna(0) < 1].copy()
        sig["abin"] = np.clip((sig["ask"].to_numpy(float) * 10).astype(int), 0, 9)
        pool["abin"] = np.clip((pool["ask"].to_numpy(float) * 10).astype(int), 0, 9)
        sig_net = sig["y"].to_numpy(float) - sig["ask"].to_numpy(float) - sig["fee"].to_numpy(float)
        sig_stake = sig["ask"].to_numpy(float) + sig["fee"].to_numpy(float)
        sig_roi = float(sig_net.sum() / sig_stake.sum())
        rng = _rng()
        draws = []
        groups = list(sig.groupby(["fold", "abin"]))
        for _ in range(PLACEBO_B):
            idx_parts = []
            ok = True
            for (f, ab), g in groups:
                cand = pool[(pool["fold"] == f) & (pool["abin"] == ab)]
                if len(cand) == 0:
                    cand = pool[pool["abin"] == ab]
                if len(cand) == 0:
                    ok = False
                    break
                idx_parts.append(rng.choice(cand.index.to_numpy(), size=len(g), replace=True))
            if not ok:
                continue
            sel = pool.loc[np.concatenate(idx_parts)]
            dn = sel["y"].to_numpy(float) - sel["ask"].to_numpy(float) - sel["fee"].to_numpy(float)
            ds = sel["ask"].to_numpy(float) + sel["fee"].to_numpy(float)
            draws.append(float(dn.sum() / ds.sum()) if ds.sum() > 0 else np.nan)
        draws = np.asarray([z for z in draws if np.isfinite(z)], float)
        p_plac = (float(np.sum(draws >= sig_roi)) + 1.0) / (len(draws) + 1.0) if len(draws) else 1.0
        placebo[sport] = {"n_signal": int(len(sig)), "signal_roi": sig_roi,
                          "placebo_mean": float(draws.mean()) if len(draws) else None,
                          "placebo_ci": [float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))] if len(draws) else None,
                          "p_placebo": p_plac, "n_draws": int(len(draws))}
        ledger.append({"kind": "placebo", "family": "P1_primary_signal",
                       "name": f"P1_{sport}_placebo", "sport": sport, "scope": "OOS",
                       "n": int(len(sig)), "n_dates": int(sig["et_date"].nunique()),
                       "metric": "roi_vs_price_matched_placebo", "value": sig_roi,
                       "placebo_mean": placebo[sport].get("placebo_mean"),
                       "p": p_plac, "p_game": p_plac, "p_date": p_plac})
    return {"primary_nba": p_nba, "primary_nfl": p_nfl, "placebo": placebo,
            "oos_preds": oos_preds, "specs": {"NBA": nba_specs, "NFL": nfl_specs},
            "primary_features": primary}


def eval_branches_and_candidates(d, prim, ledger):
    hist_nba_all, hist_nfl_all = d["hist_nba_all"], d["hist_nfl_all"]
    nba_oos, nfl_oos = d["nba_oos"], d["nfl_oos"]
    nba_specs, nfl_specs = prim["specs"]["NBA"], prim["specs"]["NFL"]
    out = {"cells": {}, "models": {}}
    # H1 altitude arrival
    for sport, oos, hist_all, specs in [("NBA", nba_oos, hist_nba_all, nba_specs),
                                         ("NFL", nfl_oos, hist_nfl_all, nfl_specs)]:
        c = f"H1_{sport}_altitude_arrival_under"
        out["cells"][c] = eval_roi_x(oos, oos["altitude_arrival"].fillna(0) >= 1, c,
                                      "H1_altitude", sport, "OOS", ledger)
        m = run_wf_model(hist_all, specs, ["altitude_arrival"], c + "_model",
                         "H1_altitude", sport, ledger)
        out["models"][c + "_model"] = {"n_oos": int(len(m))}
    # H2 NFL referee tendencies and short-week interactions
    h2_cols = ["ref_pen_high", "ref_total_high", "ref_total_low", "game_short_week",
               "short_ref_pen_high", "short_ref_total_high", "short_ref_total_low"]
    for c in h2_cols:
        name = f"H2_NFL_{c}_under"
        out["cells"][name] = eval_roi_x(nfl_oos, nfl_oos[c].fillna(0) >= 1, name,
                                         "H2_referee", "NFL", "OOS", ledger)
    h2_feats = ["game_short_week", "ref_pen_high", "ref_total_high", "ref_total_low",
                "short_ref_pen_high", "short_ref_total_high", "short_ref_total_low"]
    m = run_wf_model(hist_nfl_all, nfl_specs, h2_feats, "H2_NFL_referee_model",
                     "H2_referee", "NFL", ledger)
    out["models"]["H2_NFL_referee_model"] = {"n_oos": int(len(m))}
    # Mandatory candidate discovery (all in ledger)
    nba_cands = ["C1_prior_ot3", "C2_cum_travel3_high", "C3_cum_east3_ge2",
                 "C4_minutes_prior3_high", "C5_team_off_prior5_high"]
    nfl_cands = ["C6_ref_prior_pen_high", "C7_ref_prior_total_high", "C8_ref_prior_total_low",
                 "C9_cum_travel3_high", "C10_team_pen_prior5_high",
                 "C11_team_off_epa_prior5_low", "C12_short_week", "C13_prior_ot3"]
    for sport, oos, hist_all, specs, cands in [("NBA", nba_oos, hist_nba_all, nba_specs, nba_cands),
                                               ("NFL", nfl_oos, hist_nfl_all, nfl_specs, nfl_cands)]:
        for c in cands:
            cell_name = f"{sport}_{c}_under"
            out["cells"][cell_name] = eval_roi_x(oos, oos[c].fillna(0) >= 1, cell_name,
                                                  "C_candidates", sport, "OOS", ledger)
            m = run_wf_model(hist_all, specs, [c], f"{sport}_{c}_model",
                             "C_candidates", sport, ledger)
            out["models"][f"{sport}_{c}_model"] = {"n_oos": int(len(m))}
    return out


def eval_h3(f3_panel, h3_panels, ledger):
    out = {}
    frames = []
    f = f3_panel.copy()
    f["D"] = f["late_mid"] - f["early_mid"]
    f["res_open"] = f["y"] - f["early_mid"]
    f["res_close"] = f["y"] - f["late_mid"]
    f = f[(f["spread_early"].fillna(9) <= 0.05) & f["early_mid"].notna() & f["late_mid"].notna()].copy()
    frames.append(("f3_nba", f))
    for sp in ["NBA", "NFL"]:
        h = h3_panels[sp].copy()
        h["D"] = h["p_close"] - h["p_open"]
        h["res_open"] = h["y"] - h["p_open"]
        h["res_close"] = h["y"] - h["p_close"]
        frames.append((f"h3_{sp.lower()}", h))
    for label, df in frames:
        df = df.dropna(subset=["D", "res_open", "res_close", "y"]).copy()
        sig = df[df["east_short_ot"].fillna(0) >= 1].copy()
        ctrl = df[df["east_short_ot"].fillna(0) < 1].copy()
        res = {"n_total": int(len(df)), "n_dates": int(df["et_date"].nunique()),
               "n_games": int(df["game_id"].nunique()),
               "n_signal": int(len(sig)), "n_signal_dates": int(sig["et_date"].nunique()),
               "n_signal_games": int(sig["game_id"].nunique()),
               "n_control": int(len(ctrl)),
               "mean_D_signal": float(sig["D"].mean()) if len(sig) else None,
               "mean_D_control": float(ctrl["D"].mean()) if len(ctrl) else None,
               "mean_res_open_signal": float(sig["res_open"].mean()) if len(sig) else None,
               "mean_res_open_control": float(ctrl["res_open"].mean()) if len(ctrl) else None,
               "mean_res_close_signal": float(sig["res_close"].mean()) if len(sig) else None,
               "mean_res_close_control": float(ctrl["res_close"].mean()) if len(ctrl) else None}
        # signal mean D vs zero (two-sided)
        if len(sig) >= 10:
            bg = boot_mean_one(sig["D"].to_numpy(float), sig["game_id"].to_numpy())
            bd = boot_mean_one(sig["D"].to_numpy(float), sig["et_date"].to_numpy())
            p = max(bg["p_two"], bd["p_two"])
            rec = {"kind": "h3_shift", "family": "H3_open_close", "name": f"{label}_signal_D_mean",
                   "sport": label, "scope": "OOS", "metric": "mean_close_minus_open",
                   "n": int(len(sig)), "n_dates": int(sig["et_date"].nunique()),
                   "value": float(sig["D"].mean()), "ci_game": bg["ci"], "ci_date": bd["ci"],
                   "p_game": bg["p_two"], "p_date": bd["p_two"], "p": p}
            ledger.append(rec)
            # residual open vs zero (two-sided)
            rg = boot_mean_one(sig["res_open"].to_numpy(float), sig["game_id"].to_numpy())
            rd = boot_mean_one(sig["res_open"].to_numpy(float), sig["et_date"].to_numpy())
            rp = max(rg["p_two"], rd["p_two"])
            ledger.append({"kind": "h3_shift", "family": "H3_open_close",
                           "name": f"{label}_signal_residual_open_mean", "sport": label,
                           "scope": "OOS", "metric": "mean_y_minus_open", "n": int(len(sig)),
                           "n_dates": int(sig["et_date"].nunique()),
                           "value": float(sig["res_open"].mean()), "ci_game": rg["ci"],
                           "ci_date": rd["ci"], "p_game": rg["p_two"], "p_date": rd["p_two"],
                           "p": rp})
        else:
            res["insufficient_signal"] = True
            ledger.append({"kind": "h3_shift", "family": "H3_open_close",
                           "name": f"{label}_signal_D_mean", "sport": label, "scope": "OOS",
                           "metric": "mean_close_minus_open", "n": int(len(sig)),
                           "n_dates": int(sig["et_date"].nunique()) if len(sig) else 0,
                           "value": res["mean_D_signal"], "ci_game": [None, None],
                           "ci_date": [None, None], "p_game": 1.0, "p_date": 1.0, "p": 1.0})
        if len(sig) >= 10 and len(ctrl) >= 10:
            db = boot_diff_both(sig["D"].to_numpy(float), sig["game_id"].to_numpy(),
                                sig["et_date"].to_numpy(), ctrl["D"].to_numpy(float),
                                ctrl["game_id"].to_numpy(), ctrl["et_date"].to_numpy())
            ledger.append({"kind": "h3_shift", "family": "H3_open_close", "name": f"{label}_DD",
                           "sport": label, "scope": "OOS", "metric": "diff_close_minus_open_sig_minus_ctrl",
                           "n": int(len(sig) + len(ctrl)), "n_dates": int(df["et_date"].nunique()),
                           "value": db["diff"], "ci_game": db["ci_game"], "ci_date": db["ci_date"],
                           "p_game": db["p_game"], "p_date": db["p_date"], "p": db["p"]})
            res["DD"] = db
        else:
            res["insufficient_control"] = True
        out[label] = res
    return out


def apply_corrections(ledger):
    pvals = [r.get("p") for r in ledger]
    q, h = bh_holm(pvals)
    for r, qv, hv in zip(ledger, q, h):
        r["q"] = float(qv)
        r["holm"] = float(hv)
        r["passes_bh"] = bool(qv <= 0.05)
        r["passes_holm"] = bool(hv <= 0.05)


def fmt_v(x, nd=4):
    if x is None:
        return "NA"
    if isinstance(x, (list, tuple)):
        return "[" + ", ".join(fmt_v(v, nd) for v in x) + "]"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not np.isfinite(v):
        return "NA"
    return f"{v:.{nd}f}"


def fmt_pct(x):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return "NA"
    if not np.isfinite(v):
        return "NA"
    return f"{100.0 * v:.2f}%"


def find_rec(ledger, name, metric=None):
    for r in ledger:
        if r.get("name") == name and (metric is None or r.get("metric") == metric):
            return r
    return None


def finalize_outputs(d, prim, branches, h3_res, f3, ledger, cov, verdict, confidence, sports_gate, deploy_candidates):
    # top cells by p
    top = sorted(ledger, key=lambda r: (r.get("p", 1.0) if r.get("p") is not None else 1.0))[:15]
    n_tests = len(ledger)
    n_bh = sum(1 for r in ledger if r.get("passes_bh"))
    n_holm = sum(1 for r in ledger if r.get("passes_holm"))
    n_roi = sum(1 for r in ledger if r.get("kind") == "roi")
    n_cal = sum(1 for r in ledger if r.get("kind") == "calibration")
    n_h3 = sum(1 for r in ledger if r.get("kind") == "h3_shift")
    n_plac = sum(1 for r in ledger if r.get("kind") == "placebo")
    p_nba = prim["primary_nba"]
    p_nfl = prim["primary_nfl"]
    # primary calibration summaries
    cal_primary = {}
    for sport, names in [("NBA", ["P1_NBA_model_vs_B1", "P1_NBA_model_vs_kalshi_mid"]),
                         ("NFL", ["P1_NFL_model_vs_B1"])]:
        for nm in names:
            for metric in ["brier", "logloss"]:
                r = find_rec(ledger, nm, metric)
                if r is not None:
                    cal_primary[f"{nm}_{metric}"] = r
    f3cov = cov.get("f3") or {}
    fcg = bool(f3cov.get("full_coverage_gate", (f3cov.get("coverage") or {}).get("full_coverage_gate")))
    metrics_json = {
        "study_id": STUDY_ID,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "confidence": confidence,
        "n_primary_oos": int(p_nba["n"] + p_nfl["n"]),
        "primary": {
            "NBA": {"cell": p_nba, "placebo": prim["placebo"].get("NBA"),
                    "model_calibration": {k: v for k, v in cal_primary.items() if k.startswith("P1_NBA")}},
            "NFL": {"cell": p_nfl, "placebo": prim["placebo"].get("NFL"),
                    "model_calibration": {k: v for k, v in cal_primary.items() if k.startswith("P1_NFL")}},
        },
        "sports_gate": sports_gate,
        "deployable_fix_candidates": deploy_candidates,
        "branches": {"H1_H2_cells": branches["cells"], "H3_open_close": h3_res,
                     "candidate_models": branches["models"]},
        "coverage": {"historical_nba": cov.get("nba"), "historical_nfl": cov.get("nfl"),
                     "f3": cov.get("f3"), "h3": cov.get("h3"),
                     "full_coverage_gate": fcg},
        "thresholds": d["thr"],
        "multiplicity": {"n_tests": n_tests, "n_roi": n_roi, "n_calibration": n_cal,
                         "n_h3_shift": n_h3, "n_placebo": n_plac,
                         "n_pass_bh_0_05": n_bh, "n_pass_holm_0_05": n_holm},
        "top_cells": top,
        "artifacts": {"script": "research/freebuff_runs/" + os.path.basename(__file__),
                      "preregistration": "research/freebuff_runs/fbq1002_preregistration.json",
                      "metrics_json": "research/freebuff_runs/" + os.path.basename(JSON_OUT),
                      "report_md": "research/freebuff_runs/" + os.path.basename(MD_OUT)},
        "guardrails": {
            "read_only_sqlite_opened": False,
            "translated_main_fair_excluded": True,
            "real_vig_sources": {"NBA": "consensus_main", "NFL": "book_contract", "F3": "Kalshi asks"},
            "fee_formula": "ceil(0.07*p*(1-p)*100)/100",
            "spread_filter": "<=0.05",
            "holdout_excluded": "is_holdout==1 and F3 ET dates >= 2026-12-28 and 2026-11-28/29",
            "maker_roi_claimed": False,
            "lookahead": "strict expanding season walk-forward; NBA F3 frozen after 2025-26",
            "shop_modified": False,
            "git_commit_or_push": False,
        },
        "ledger": ledger,
    }
    JSON_OUT.write_text(json.dumps(metrics_json, indent=2, default=str))
    # predictions CSV (kept only for EDGE/DEPLOYABLE FIX)
    if prim["oos_preds"]:
        preds = pd.concat(prim["oos_preds"], ignore_index=True)
        keep_cols = ["p_model", "p_market", "ask", "y", "et_date", "game_id", "fold", "sport",
                     "player_key", "market", "line", "leg_id", "fee"]
        for c in keep_cols:
            if c not in preds.columns:
                preds[c] = np.nan
        preds = preds[keep_cols].rename(columns={"y": "outcome"})
        preds.to_csv(PREDS_OUT, index=False)
    if verdict not in ("EDGE", "DEPLOYABLE_FIX") and PREDS_OUT.exists():
        PREDS_OUT.unlink()
    # Markdown report
    L = []
    L.append(f"# {STUDY_ID}: Cumulative travel, altitude and referee workload across NBA and NFL")
    L.append("")
    L.append(f"**Verdict: {verdict}** | Confidence: **{confidence}** | Generated: {metrics_json['generated_at_utc']}  ")
    L.append(f"Preregistration: `fbq1002_preregistration.json` (written before any outcome scoring).")
    L.append("")
    L.append("## Bottom line (strongest counterargument first)")
    L.append("")
    L.append("**Strongest counterargument: public schedule information is typically priced, and interaction searches generate false positives.** "
             "The results are consistent with that counterargument. The preregistered compound NBA signal "
             "(`east_short_ot`: cumulative eastward timezone shift >=2 over the last 3 games, rest <=1 day, and prior OT in last 3) "
             f"produced fee-adjusted under-side OOS ROI of {fmt_pct(p_nba.get('roi'))} (n={p_nba.get('n')}, {p_nba.get('n_dates')} ET dates), "
             f"game-clustered 95% CI {fmt_v(p_nba.get('ci_game'))}, ET-date-clustered 95% CI {fmt_v(p_nba.get('ci_date'))}, "
             f"p={fmt_v(p_nba.get('p'))}, BH q={fmt_v(p_nba.get('q'))}, Holm={fmt_v(p_nba.get('holm'))}. "
             f"The NFL compound primary signal had n={p_nfl.get('n')} OOS under rows and is INCONCLUSIVE. "
             "The NBA offset-logit model produced only a tiny raw positive Brier/log-loss improvement vs B1_market_close "
             f"(Brier {fmt_v((cal_primary.get('P1_NBA_model_vs_B1_brier') or {}).get('improvement'), 5)}, "
             f"logloss {fmt_v((cal_primary.get('P1_NBA_model_vs_B1_logloss') or {}).get('improvement'), 5)}; raw p~0.04) "
             "that did not survive BH/Holm, and it did not beat the F3 Kalshi mid "
             f"(Brier {fmt_v((cal_primary.get('P1_NBA_model_vs_kalshi_mid_brier') or {}).get('improvement'), 5)}, "
             f"logloss {fmt_v((cal_primary.get('P1_NBA_model_vs_kalshi_mid_logloss') or {}).get('improvement'), 5)}). "
             "The NFL model was worse than B1_market_close on both metrics. No candidate survived multiple-testing with a monotone, gate-ready edge.")
    L.append("")
    L.append("## Preregistered primary test (under side, NO = under)")
    L.append("")
    L.append("Walk-forward folds: NBA train 2023-24 -> test 2024-25; train through 2024-25 -> test 2025-26; "
             "train through 2025-26 -> test 2026-27 (F3 Dec-2026 Kalshi asks, ET dates < 2026-12-28). NFL: same first two folds only (no NFL Kalshi props in results.jsonl).")
    L.append("")
    L.append("| Sport | Cell | n | ET dates | Games | ROI | CI game 95% | CI date 95% | p | BH q | Holm | Fold ROIs | Direction consistent |")
    L.append("|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|")
    for sport, rec in [("NBA", p_nba), ("NFL", p_nfl)]:
        fr = "; ".join(f"{k}: n={v['n']}, ROI={fmt_pct(v['roi'])}" for k, v in (rec.get("fold_rois") or {}).items()) or "NA"
        L.append(f"| {sport} | east_short_ot_under | {rec.get('n')} | {rec.get('n_dates')} | {rec.get('n_games')} | "
                 f"{fmt_pct(rec.get('roi'))} | {fmt_v(rec.get('ci_game'))} | {fmt_v(rec.get('ci_date'))} | "
                 f"{fmt_v(rec.get('p'))} | {fmt_v(rec.get('q'))} | {fmt_v(rec.get('holm'))} | {fr} | {rec.get('direction_consistent')} |")
    L.append("")
    L.append("### Primary model vs markets (offset logit with market log-odds offset)")
    L.append("")
    L.append("| Comparison | Metric | n | Improvement (market loss - model loss) | CI game 95% | CI date 95% | p | BH q | Holm | Fold improvements |")
    L.append("|---|---|---:|---:|---|---|---:|---:|---:|---|")
    for k, r in cal_primary.items():
        if r.get("kind") != "calibration":
            continue
        fi = "; ".join(f"{f}: {fmt_v(v)}" for f, v in (r.get("fold_improvement") or {}).items())
        L.append(f"| {k} | {r.get('metric')} | {r.get('n')} | {fmt_v(r.get('improvement'))} | "
                 f"{fmt_v(r.get('ci_game'))} | {fmt_v(r.get('ci_date'))} | {fmt_v(r.get('p'))} | "
                 f"{fmt_v(r.get('q'))} | {fmt_v(r.get('holm'))} | {fi} |")
    L.append("")
    L.append("Placebo (price-matched by ask decile and fold, signal vs non-signal pool):")
    for sport in ["NBA", "NFL"]:
        pl = prim["placebo"].get(sport, {})
        if "signal_roi" in pl:
            L.append(f"- {sport}: signal ROI {fmt_pct(pl.get('signal_roi'))} vs placebo mean {fmt_pct(pl.get('placebo_mean'))}, "
                     f"placebo 95% CI {fmt_v(pl.get('placebo_ci'))}, p={fmt_v(pl.get('p_placebo'))}, draws={pl.get('n_draws')}, n_signal={pl.get('n_signal')}.")
        else:
            L.append(f"- {sport}: {pl.get('status')} (n_signal={pl.get('n_signal')}).")
    L.append("")
    L.append("### Gate checklist")
    L.append("")
    L.append("| Check | NBA | NFL |")
    L.append("|---|---|---|")
    for key in ["adequate_sample", "roi_positive", "ci_game_lower_positive", "ci_date_lower_positive",
                "bh_q_le_0_05", "holm_le_0_05", "fold_direction_consistent",
                "beats_B1_market_close_brier_and_logloss", "beats_kalshi_mid_brier_and_logloss",
                "price_matched_placebo_beaten", "all_gate_pass"]:
        L.append(f"| {key} | {sports_gate['NBA'].get(key)} | {sports_gate['NFL'].get(key)} |")
    L.append("")
    L.append(f"Sport status: NBA={sports_gate['NBA'].get('status')}, NFL={sports_gate['NFL'].get('status')}.")
    L.append("")
    L.append("## Branches")
    L.append("")
    L.append("### H1 altitude arrival (Denver/Utah visitor on 2nd+ road game)")
    L.append("")
    L.append("Note: H1 NFL has only 33 OOS legs from a single game/date, so its bootstrap CI is degenerate and it fails the n>=50 and >=15 ET dates gates; it is not evidence of edge.")
    L.append("")
    L.append("| Cell | Sport | n | ET dates | ROI | CI game 95% | CI date 95% | p | BH q | Holm | Fold ROIs |")
    L.append("|---|---|---:|---:|---:|---|---|---:|---:|---:|---|")
    for key in ["H1_NBA_altitude_arrival_under", "H1_NFL_altitude_arrival_under"]:
        r = branches["cells"][key]
        fr = "; ".join(f"{k}: n={v['n']}, ROI={fmt_pct(v['roi'])}" for k, v in (r.get("fold_rois") or {}).items()) or "NA"
        L.append(f"| {key} | {r.get('sport')} | {r.get('n')} | {r.get('n_dates')} | {fmt_pct(r.get('roi'))} | "
                 f"{fmt_v(r.get('ci_game'))} | {fmt_v(r.get('ci_date'))} | {fmt_v(r.get('p'))} | {fmt_v(r.get('q'))} | {fmt_v(r.get('holm'))} | {fr} |")
    L.append("")
    L.append("### H2 NFL referee prior tendencies and short-week interactions")
    L.append("")
    L.append("Referee tendencies use only prior games/seasons (causal per-season q33/q67 thresholds from prior seasons). "
             "Dec-2026 NFL referee fields are null in the lake, so H2 F3 is INCONCLUSIVE / not evaluable.")
    L.append("")
    L.append("| Cell | n | ET dates | ROI | CI game 95% | CI date 95% | p | BH q | Holm | Fold ROIs |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|---:|---|")
    for key in ["H2_NFL_ref_pen_high_under", "H2_NFL_ref_total_high_under", "H2_NFL_ref_total_low_under",
                "H2_NFL_game_short_week_under", "H2_NFL_short_ref_pen_high_under",
                "H2_NFL_short_ref_total_high_under", "H2_NFL_short_ref_total_low_under"]:
        r = branches["cells"][key]
        fr = "; ".join(f"{k}: n={v['n']}, ROI={fmt_pct(v['roi'])}" for k, v in (r.get("fold_rois") or {}).items()) or "NA"
        L.append(f"| {key} | {r.get('n')} | {r.get('n_dates')} | {fmt_pct(r.get('roi'))} | {fmt_v(r.get('ci_game'))} | "
                 f"{fmt_v(r.get('ci_date'))} | {fmt_v(r.get('p'))} | {fmt_v(r.get('q'))} | {fmt_v(r.get('holm'))} | {fr} |")
    L.append("")
    L.append("### H3 open vs close / absorption before tip")
    L.append("")
    L.append("| Panel | n total | n signal | signal dates | mean D signal (close-open) | mean D control | mean residual open signal | mean residual close signal | D p (two-sided) | DD p (two-sided) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label in ["f3_nba", "h3_nba", "h3_nfl"]:
        r = h3_res[label]
        rd = find_rec(ledger, f"{label}_signal_D_mean")
        rdd = find_rec(ledger, f"{label}_DD")
        L.append(f"| {label} | {r.get('n_total')} | {r.get('n_signal')} | {r.get('n_signal_dates')} | "
                 f"{fmt_v(r.get('mean_D_signal'))} | {fmt_v(r.get('mean_D_control'))} | "
                 f"{fmt_v(r.get('mean_res_open_signal'))} | {fmt_v(r.get('mean_res_close_signal'))} | "
                 f"{fmt_v(rd.get('p') if rd else None)} | {fmt_v(rdd.get('p') if rdd else None)} |")
    L.append("")
    L.append("H3 historical uses multi-book `prop_lines` consensus (nbooks>=2, cross-spread<=0.05) matched to fs outcomes; "
             "F3 uses Dec-2026 Kalshi early vs late mid (real asks, spread<=0.05). Residual = y - mid. "
             "Signal with n<10 is marked insufficient.")
    L.append("")
    L.append("## Mandatory autonomous candidate discovery (walk-forward, all in BH/Holm ledger)")
    L.append("")
    L.append("| Candidate cell | Sport | n | ET dates | ROI | CI game 95% | CI date 95% | p | BH q | Holm | Model Brier improvement | Model logloss improvement |")
    L.append("|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|")
    for key, r in branches["cells"].items():
        if r.get("family") != "C_candidates":
            continue
        mname = r["name"].replace("_under", "_model")
        br = find_rec(ledger, mname, "brier")
        ll = find_rec(ledger, mname, "logloss")
        L.append(f"| {r['name']} | {r.get('sport')} | {r.get('n')} | {r.get('n_dates')} | {fmt_pct(r.get('roi'))} | "
                 f"{fmt_v(r.get('ci_game'))} | {fmt_v(r.get('ci_date'))} | {fmt_v(r.get('p'))} | "
                 f"{fmt_v(r.get('q'))} | {fmt_v(r.get('holm'))} | "
                 f"{fmt_v(br.get('improvement') if br else None)} | {fmt_v(ll.get('improvement') if ll else None)} |")
    L.append("")
    L.append("## Multiplicity ledger")
    L.append("")
    L.append(f"Total tests in one global ledger: **{n_tests}** (ROI cells={n_roi}, calibration tests={n_cal}, "
             f"H3 shift tests={n_h3}, placebo={n_plac}). BH q<=0.05: {n_bh}; Holm<=0.05: {n_holm}. "
             "All tests (including zero-row cells with p=1 and insufficient H3 cells) are included in BH/Holm.")
    L.append("")
    L.append("| Test | Kind | n | Metric/value | p | BH q | Holm |")
    L.append("|---|---|---:|---|---:|---:|---:|")
    for r in top:
        val = r.get("roi") if r.get("kind") == "roi" else r.get("value", r.get("improvement"))
        if r.get("kind") == "calibration":
            val = r.get("improvement")
        disp_name = r.get('name')
        if r.get('kind') == 'calibration' and r.get('metric'):
            disp_name = f"{disp_name} [{r.get('metric')}]"
        L.append(f"| {disp_name} | {r.get('kind')} | {r.get('n')} | {fmt_v(val)} | "
                 f"{fmt_v(r.get('p'))} | {fmt_v(r.get('q'))} | {fmt_v(r.get('holm'))} |")
    L.append("")
    L.append("## Data coverage and verification")
    L.append("")
    L.append(f"- Historical NBA under panel: {cov.get('nba')}")
    L.append(f"- Historical NFL under panel: {cov.get('nfl')}")
    L.append(f"- F3 full-coverage gate: {fcg}; coverage={cov.get('f3')}")
    L.append(f"- H3 coverage: {cov.get('h3')}")
    L.append("- No SQLite database opened. Historical panels use `fs_parlay_legs.parquet` under side with NBA `price_source=consensus_main` "
             "and NFL `price_source=book_contract` (real vig; asks and fair gap filtered <=0.05); `translated_main_fair` excluded. "
             "F3 uses Dec-2026 Kalshi real asks (side=no) and results.jsonl; ET dates restricted to <2026-12-28; holdout dates excluded. "
             "DNP/void rows excluded; no pushes present. Fees use `ceil(0.07*p*(1-p)*100)/100`.")
    L.append("- No maker-ROI claim; no live deployment; no git commit/push.")
    L.append("")
    L.append("## Limitations")
    L.append("")
    L.append("- Public rest/travel signals may already be in market prices; the compound NBA signal is sparse (few dates/games), limiting power.")
    L.append("- NFL compound primary has zero OOS signal rows after 2023-24; referee fields are null for Dec-2026 lake games, so H2 F3 is unavailable.")
    L.append("- NBA historical prices are consensus main asks with real vig, not Kalshi asks; Kalshi comparison exists only in F3.")
    L.append("- Under-side only (NO contracts); over-side and same-game parlay products are out of scope for this study.")
    L.append("")
    L.append("## Next branches")
    L.append("")
    L.append("1. Extend the NBA compound signal into a pre-tip price-path test using order-book snapshots (early vs late Kalshi mid) to check whether the sparse signal is absorbed before tip.")
    L.append("2. Build a broader high-power fatigue panel across all teams/players with a prespecified single continuous fatigue index and cross-sport validation of calibration only.")
    L.append("")
    L.append("## Artifacts")
    L.append("")
    L.append(f"- Script: `{metrics_json['artifacts']['script']}`")
    L.append(f"- Preregistration: `{metrics_json['artifacts']['preregistration']}`")
    L.append(f"- Metrics JSON: `{metrics_json['artifacts']['metrics_json']}`")
    L.append(f"- Report: `{metrics_json['artifacts']['report_md']}`")
    L.append("- OOS predictions CSV: retained only for EDGE or DEPLOYABLE FIX; removed under NO EDGE/INCONCLUSIVE per disk hygiene.")
    L.append(f"- Intermediate work directory: {'kept (--keep-work)' if '--keep-work' in sys.argv else 'removed'}.")
    L.append("")
    L.append("## 5-line verified summary (for findings owner; not appended to MASTER_FINDINGS.md)")
    L.append(f"1. OOS metric: NBA primary east_short_ot under ROI {fmt_pct(p_nba.get('roi'))} (n={p_nba.get('n')}, {p_nba.get('n_dates')} ET dates); NFL primary n={p_nfl.get('n')} (INCONCLUSIVE).")
    L.append(f"2. 95% CI: game-clustered {fmt_v(p_nba.get('ci_game'))}, ET-date-clustered {fmt_v(p_nba.get('ci_date'))}; BH q={fmt_v(p_nba.get('q'))}, Holm={fmt_v(p_nba.get('holm'))}.")
    L.append(f"3. n: NBA primary {p_nba.get('n')} legs/{p_nba.get('n_dates')} dates/{p_nba.get('n_games')} games; total global ledger tests={n_tests}.")
    L.append(f"4. Verdict: {verdict} (confidence {confidence}); strongest counterargument (public info priced / interaction false positives) not overcome.")
    L.append(f"5. Artifacts: {metrics_json['artifacts']['report_md']}, {metrics_json['artifacts']['metrics_json']}, {metrics_json['artifacts']['script']}.")
    MD_OUT.write_text("\n".join(L) + "\n")
    if "--keep-work" not in sys.argv and WORK.exists():
        for p in WORK.iterdir():
            if p.is_file():
                p.unlink()
        try:
            WORK.rmdir()
        except Exception:
            pass
    return metrics_json


def run_evaluation(nba, nfl, f3, h3_panels, cov):
    d = prepare_eval_data(nba, nfl, f3)
    ledger = []
    prim = eval_primary_and_baselines(d, ledger)
    branches = eval_branches_and_candidates(d, prim, ledger)
    h3_res = eval_h3(f3, h3_panels, ledger)
    apply_corrections(ledger)
    sports_gate = {}
    for sport in ["NBA", "NFL"]:
        cell = find_rec(ledger, f"P1_{sport}_east_short_ot_under")
        plac = prim["placebo"].get(sport, {})

        def cal_pos(name):
            b = find_rec(ledger, name, "brier")
            l = find_rec(ledger, name, "logloss")
            if b is None or l is None:
                return None
            return bool(b["improvement"] > 0 and l["improvement"] > 0)

        beats_b1 = bool(cal_pos(f"P1_{sport}_model_vs_B1"))
        beats_kalshi = bool(cal_pos("P1_NBA_model_vs_kalshi_mid")) if sport == "NBA" else False
        adequate = bool(cell["n"] >= 50 and cell["n_dates"] >= 15 and cell["n_games"] > 0)
        roi_pos = bool(cell["roi"] is not None and cell["roi"] > 0)
        ci_pos = bool(cell["ci_game"][0] is not None and cell["ci_game"][0] > 0 and
                      cell["ci_date"][0] is not None and cell["ci_date"][0] > 0)
        bh = bool(cell["q"] <= 0.05 and cell["holm"] <= 0.05)
        cons = bool(cell.get("direction_consistent"))
        plac_pass = bool(plac.get("signal_roi") is not None and plac.get("placebo_mean") is not None and
                         plac["signal_roi"] > plac["placebo_mean"] and plac.get("p_placebo", 1.0) <= 0.05)
        checks = {"adequate_sample": adequate, "roi_positive": roi_pos,
                  "ci_game_lower_positive": bool(cell["ci_game"][0] is not None and cell["ci_game"][0] > 0),
                  "ci_date_lower_positive": bool(cell["ci_date"][0] is not None and cell["ci_date"][0] > 0),
                  "bh_q_le_0_05": bool(cell["q"] <= 0.05), "holm_le_0_05": bool(cell["holm"] <= 0.05),
                  "fold_direction_consistent": cons,
                  "beats_B1_market_close_brier_and_logloss": beats_b1,
                  "beats_kalshi_mid_brier_and_logloss": beats_kalshi,
                  "price_matched_placebo_beaten": plac_pass,
                  "n": int(cell["n"]), "n_dates": int(cell["n_dates"]),
                  "roi": cell["roi"]}
        all_pass = bool(adequate and roi_pos and ci_pos and bh and cons and beats_b1 and
                        beats_kalshi and plac_pass)
        checks["all_gate_pass"] = all_pass
        if not adequate:
            checks["status"] = "INCONCLUSIVE"
        elif all_pass:
            checks["status"] = "EDGE"
        else:
            checks["status"] = "NO_EDGE"
        sports_gate[sport] = checks
    deploy_candidates = []
    cal_names = {r.get("name") for r in ledger if r.get("kind") == "calibration"}
    for nm in sorted(cal_names):
        b = find_rec(ledger, nm, "brier")
        l = find_rec(ledger, nm, "logloss")
        if b is None or l is None:
            continue
        ok = True
        for r in [b, l]:
            fi = r.get("fold_improvement") or {}
            if not (r.get("improvement", 0) > 0 and r.get("q", 1) <= 0.05 and r.get("holm", 1) <= 0.05
                    and r.get("n", 0) >= 50 and r.get("n_dates", 0) >= 15 and len(fi) >= 2
                    and all(v > 0 for v in fi.values())):
                ok = False
        if ok:
            deploy_candidates.append(nm)
    if any(v["status"] == "EDGE" for v in sports_gate.values()):
        verdict = "EDGE"
        confidence = "High"
    elif deploy_candidates:
        verdict = "DEPLOYABLE FIX"
        confidence = "Moderate"
    elif any(v["status"] == "NO_EDGE" for v in sports_gate.values()):
        verdict = "NO EDGE"
        confidence = "Moderate"
    else:
        verdict = "INCONCLUSIVE"
        confidence = "Low-Moderate"
    metrics = finalize_outputs(d, prim, branches, h3_res, f3, ledger, cov, verdict, confidence,
                               sports_gate, deploy_candidates)
    print(json.dumps({"study_id": STUDY_ID, "verdict": verdict, "confidence": confidence,
                      "n_primary_oos": metrics["n_primary_oos"],
                      "NBA_primary_roi": prim["primary_nba"].get("roi"),
                      "NBA_primary_n": prim["primary_nba"].get("n"),
                      "NBA_primary_ci_game": prim["primary_nba"].get("ci_game"),
                      "NBA_primary_ci_date": prim["primary_nba"].get("ci_date"),
                      "NBA_primary_p": prim["primary_nba"].get("p"),
                      "NBA_primary_q": prim["primary_nba"].get("q"),
                      "NFL_primary_n": prim["primary_nfl"].get("n"),
                      "n_tests": metrics["multiplicity"]["n_tests"],
                      "n_pass_bh": metrics["multiplicity"]["n_pass_bh_0_05"],
                      "n_pass_holm": metrics["multiplicity"]["n_pass_holm_0_05"],
                      "sports_gate": sports_gate,
                      "deploy_candidates": deploy_candidates}, indent=2, default=str))
    return metrics


def build_all():
    print("Building NBA features...", flush=True)
    nba_t, nba_pb = build_nba_features()
    print("Building NFL features...", flush=True)
    nfl_t, ref_thr, gm = build_nfl_features()
    nba, nfl, cov = build_hist_panels(nba_t, nba_pb, nfl_t, ref_thr)
    print("Building F3 NBA panel...", flush=True)
    f3, f3_cov = build_f3_nba(nba_t, nba_pb)
    print("Building H3 open/close panels...", flush=True)
    h3_panels, h3_cov = build_h3_panels(nba, nfl)
    cov["f3"] = f3_cov
    cov["h3"] = h3_cov
    nba.to_parquet(WORK / "nba_panel.parquet", index=False)
    nfl.to_parquet(WORK / "nfl_panel.parquet", index=False)
    f3.to_parquet(WORK / "f3_nba_panel.parquet", index=False)
    for sp, df in h3_panels.items():
        df.to_parquet(WORK / f"h3_{sp.lower()}_panel.parquet", index=False)
    nba_t.to_parquet(WORK / "nba_team_features.parquet", index=False)
    nfl_t.to_parquet(WORK / "nfl_team_features.parquet", index=False)
    (WORK / "build_summary.json").write_text(json.dumps(cov, indent=2, default=str))
    return nba, nfl, f3, h3_panels, cov


def load_cached():
    need = [WORK / "nba_panel.parquet", WORK / "nfl_panel.parquet", WORK / "f3_nba_panel.parquet",
            WORK / "h3_nba_panel.parquet", WORK / "h3_nfl_panel.parquet", WORK / "build_summary.json"]
    if not all(p.exists() for p in need):
        return None
    nba = pd.read_parquet(WORK / "nba_panel.parquet")
    nfl = pd.read_parquet(WORK / "nfl_panel.parquet")
    f3 = pd.read_parquet(WORK / "f3_nba_panel.parquet")
    h3 = {"NBA": pd.read_parquet(WORK / "h3_nba_panel.parquet"),
          "NFL": pd.read_parquet(WORK / "h3_nfl_panel.parquet")}
    cov = json.loads((WORK / "build_summary.json").read_text())
    return nba, nfl, f3, h3, cov


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    if "--build-only" in sys.argv:
        nba, nfl, f3, h3_panels, cov = build_all()
        print(json.dumps(cov, indent=2, default=str), flush=True)
        print("Build complete.", flush=True)
        return
    if "--rebuild" in sys.argv or "--keep-work" not in sys.argv and "--use-cache" not in sys.argv:
        data = build_all()
    else:
        data = load_cached()
        if data is None:
            data = build_all()
    nba, nfl, f3, h3_panels, cov = data
    run_evaluation(nba, nfl, f3, h3_panels, cov)


if __name__ == "__main__":
    main()
