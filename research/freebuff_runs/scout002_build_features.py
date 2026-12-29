#!/usr/bin/env python3
"""GH-032 / scout002 feature build: referee crew priors, positional-defense mapping,
shot-chart spatial matchup (box proxy + play-text zones) and jet-lag composites.

Read-only inputs only (pickle/parquet/JSON). No SQLite, no bets, no APIs, no secrets.
Writes only under research/freebuff_runs/scout002_work/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd

T0 = time.time()
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "scout002_work"
INPUTS = WORK / "inputs"
INPUTS.mkdir(parents=True, exist_ok=True)
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
TG_PATH = ROOT / "data/nba_factors/team_games.pkl"
OFF_PATH = ROOT / "data/nba_factors/officials.pkl"
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_SUM_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"


def log(msg: str) -> None:
    print(f"[scout002-feat {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load_mod("fbq550_helpers", F550_PATH)
norm_team = M.norm_team
norm_name = M.norm_name
pos_group = M.pos_group

ARENA = {
    "ATL": (33.757, -84.396), "BOS": (42.366, -71.062), "BKN": (40.683, -73.975),
    "CHA": (35.225, -80.839), "CHI": (41.881, -87.674), "CLE": (41.496, -81.688),
    "DAL": (32.790, -96.810), "DEN": (39.749, -105.007), "DET": (42.341, -83.055),
    "GS": (37.768, -122.388), "HOU": (29.751, -95.362), "IND": (39.764, -86.155),
    "LAC": (34.043, -118.267), "LAL": (34.043, -118.267), "MEM": (35.138, -90.051),
    "MIA": (25.781, -80.187), "MIL": (43.045, -87.917), "MIN": (44.980, -93.276),
    "NO": (29.949, -90.082), "NY": (40.751, -73.994), "OKC": (35.463, -97.515),
    "ORL": (28.539, -81.384), "PHI": (39.901, -75.172), "PHX": (33.446, -112.071),
    "POR": (45.532, -122.667), "SAC": (38.580, -121.500), "SA": (29.427, -98.438),
    "TOR": (43.643, -79.379), "UTAH": (40.768, -111.901), "WSH": (38.898, -77.021),
}
TZ = {
    "ATL": 0, "BOS": 0, "BKN": 0, "CHA": 0, "CHI": -1, "CLE": 0, "DAL": -1,
    "DEN": -2, "DET": 0, "GS": -3, "HOU": -1, "IND": 0, "LAC": -3, "LAL": -3,
    "MEM": -1, "MIA": 0, "MIL": -1, "MIN": -1, "NO": -1, "NY": 0, "OKC": -1,
    "ORL": 0, "PHI": 0, "PHX": -2, "POR": -3, "SAC": -3, "SA": -1, "TOR": 0,
    "UTAH": -2, "WSH": 0,
}


def haversine(lat1, lon1, lat2, lon2):
    if any(v is None or not np.isfinite(v) for v in [lat1, lon1, lat2, lon2]):
        return np.nan
    r = 3959.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


# ---------------------------------------------------------------------------
# 1. Unified box panel (2023-24..2026-27) and rolling features
# ---------------------------------------------------------------------------
def build_box_features():
    pf = pd.read_pickle(PF_PATH).copy()
    pf = pf[pd.to_numeric(pf.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    pf["season"] = pd.to_numeric(pf["season"]).astype(int).map(lambda s: f"{s}-{s + 1 - 2000:02d}")
    pf["date_et"] = pf["date"].astype(str).str[:10]
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["posg"] = pf.get("posg", "").fillna("").map(pos_group)
    pf["name"] = ""
    pf["height"] = pd.to_numeric(pf.get("height"), errors="coerce")
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fgm", "tpa", "fta", "ftm",
              "pf", "tov", "oreb", "dreb", "blk", "stl", "starter", "tpm"]:
        if c in pf.columns:
            pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["played"] = (pf["min"] > 0).astype(int)
    pcols = ["gid", "date_et", "season", "team", "opp", "pid", "name", "posg", "starter",
             "min", "pts", "reb", "ast", "tpm", "fga", "fgm", "tpa", "fta", "ftm",
             "pf", "tov", "oreb", "dreb", "blk", "stl", "height", "played"]
    pg_hist = pf[pcols].copy()

    pg_raw, tg_raw = M.parse_raw_boxes()
    pg_raw = pg_raw.copy()
    pg_raw["season"] = "2026-27"
    pg_raw["gid"] = pg_raw["gid"].astype(str)
    pg_raw["pid"] = pg_raw["pid"].astype(str)
    pg_raw["date_et"] = pg_raw["date_et"].astype(str).str[:10]
    pg_raw["team"] = pg_raw["team"].map(norm_team)
    pg_raw["opp"] = pg_raw["opp"].map(norm_team)
    pg_raw["posg"] = pg_raw.get("posg", "").fillna("").map(pos_group)
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fgm", "tpa", "fta", "ftm",
              "pf", "tov", "oreb", "dreb", "blk", "stl", "starter"]:
        pg_raw[c] = pd.to_numeric(pg_raw.get(c), errors="coerce").fillna(0.0)
    pg_raw["played"] = (pg_raw["min"] > 0).astype(int)
    hmap = pf.dropna(subset=["height"]).groupby("pid")["height"].median()
    posg_h = pf.dropna(subset=["height"]).groupby("posg")["height"].mean()
    pg_raw["height"] = pg_raw["pid"].map(hmap)
    pg_raw["height"] = pg_raw["height"].fillna(pg_raw["posg"].map(posg_h)).fillna(float(pf["height"].mean()))
    pg_raw = pg_raw[pcols + ["nn"]].copy()

    pg = pd.concat([pg_hist, pg_raw.drop(columns=["nn"])], ignore_index=True)
    pg["date_ord"] = pd.to_datetime(pg["date_et"], errors="coerce").map(lambda d: d.toordinal())

    # league scaling constants from 2023-25 (pre-2026-27) box
    hist = pg[pg["season"] != "2026-27"]
    lp = hist[hist["played"] == 1]
    lteam = lp.groupby(["gid", "team"]).agg(pts=("pts", "sum"), reb=("reb", "sum"), ast=("ast", "sum"),
                                            tpm=("tpm", "sum"), fga=("fga", "sum"), tpa=("tpa", "sum"),
                                            fta=("fta", "sum"), pf=("pf", "sum"), oreb=("oreb", "sum"),
                                            tov=("tov", "sum"), blk=("blk", "sum"),
                                            tmin=("min", "sum"), m_pts=("pts", "mean")).reset_index()
    # proper team totals
    team_hist = lp.groupby(["gid", "team", "date_et", "season", "opp"], as_index=False).agg(
        min=("min", "sum"), pts=("pts", "sum"), reb=("reb", "sum"), ast=("ast", "sum"),
        tpm=("tpm", "sum"), fga=("fga", "sum"), tpa=("tpa", "sum"), fta=("fta", "sum"),
        pf=("pf", "sum"), oreb=("oreb", "sum"), tov=("tov", "sum"), blk=("blk", "sum"),
        height=("height", "mean"))
    topp = team_hist[["gid", "team", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "min"]].rename(
        columns={"team": "opp", "pts": "o_pts", "reb": "o_reb", "ast": "o_ast", "tpm": "o_tpm",
                 "tpa": "o_tpa", "fga": "o_fga", "fta": "o_fta", "min": "o_min"})
    th = team_hist.merge(topp, on=["gid", "opp"], how="left")
    league_stat_p36 = {}
    for s in ["pts", "reb", "ast", "tpm"]:
        v = th[f"o_{s}"] / th["o_min"].replace(0, np.nan) * 36.0
        league_stat_p36[s] = float(v.mean())
    league_pf100 = float((th["pf"] / (th["fga"] + 0.44 * th["fta"] - th["oreb"] + th["tov"]).replace(0, np.nan) * 100).mean())
    league_fta100 = float((th["fta"] / (th["fga"] + 0.44 * th["fta"] - th["oreb"] + th["tov"]).replace(0, np.nan) * 100).mean())
    league_height = float(th["height"].mean())
    log(f"league constants: p36={league_stat_p36}, pf100={league_pf100:.3f}, fta100={league_fta100:.3f}, height={league_height:.2f}")

    # ---- team table (all seasons)
    pl = pg[pg["played"] == 1].copy()
    tg = pl.groupby(["gid", "date_et", "season", "team", "opp"], as_index=False).agg(
        min=("min", "sum"), pts=("pts", "sum"), reb=("reb", "sum"), ast=("ast", "sum"),
        tpm=("tpm", "sum"), fga=("fga", "sum"), fgm=("fgm", "sum"), tpa=("tpa", "sum"),
        fta=("fta", "sum"), ftm=("ftm", "sum"), pf=("pf", "sum"), oreb=("oreb", "sum"),
        dreb=("dreb", "sum"), tov=("tov", "sum"), blk=("blk", "sum"), stl=("stl", "sum"),
        height=("height", "mean"))
    tg["poss"] = tg["fga"] + 0.44 * tg["fta"] - tg["oreb"] + tg["tov"]
    tg["pace"] = tg["poss"] * 240.0 / tg["min"].replace(0, np.nan)
    tg["date_ord"] = pd.to_datetime(tg["date_et"]).map(lambda d: d.toordinal())
    tg["pf100"] = tg["pf"] / tg["poss"].replace(0, np.nan) * 100.0
    tg["fta100"] = tg["fta"] / tg["poss"].replace(0, np.nan) * 100.0
    opp_cols = ["gid", "team", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "min"]
    tg_opp = tg[opp_cols].rename(columns={
        "team": "opp", "pts": "o_pts", "reb": "o_reb", "ast": "o_ast", "tpm": "o_tpm",
        "fga": "o_fga", "tpa": "o_tpa", "fta": "o_fta", "min": "o_min"})
    tg = tg.merge(tg_opp, on=["gid", "opp"], how="left")
    tg["allow3pa"] = tg["o_tpa"] / tg["o_fga"].replace(0, np.nan)
    tg["allow3p_pct"] = tg["o_tpm"] / tg["o_tpa"].replace(0, np.nan)
    tg["allow_fta"] = tg["o_fta"] / tg["o_fga"].replace(0, np.nan)
    tg["allow_blk"] = tg["blk"] / tg["o_fga"].replace(0, np.nan)
    tg["abs_margin"] = (tg["pts"] - tg["o_pts"]).abs()
    tg["blowout"] = (tg["abs_margin"] >= 15).astype(float)
    tg["garbage"] = (tg["abs_margin"] >= 20).astype(float)
    for s in ["pts", "reb", "ast", "tpm"]:
        tg[f"allow_{s}_p36"] = tg[f"o_{s}"] / tg["o_min"].replace(0, np.nan) * 36.0

    # team rolling prior 10 (reset per season)
    tg = tg.sort_values(["season", "team", "date_ord", "gid"]).reset_index(drop=True)
    g = tg.groupby(["season", "team"], sort=False)

    def roll(col, minp=3, func="mean"):
        x = g[col]
        sh = x.shift(1)
        r = sh.rolling(10, min_periods=minp)
        return r.mean().astype(float) if func == "mean" else r.sum().astype(float)

    tg["roll_t_pace"] = roll("pace")
    tg["roll_t_pf100"] = roll("pf100")
    tg["roll_t_fta100"] = roll("fta100")
    tg["roll_t_allow3pa"] = roll("allow3pa")
    tg["roll_t_allow3p_pct"] = roll("allow3p_pct")
    tg["roll_t_allow_fta"] = roll("allow_fta")
    tg["roll_t_allow_blk"] = roll("allow_blk")
    tg["roll_t_blowout"] = roll("blowout")
    tg["roll_t_garbage"] = roll("garbage")
    tg["roll_t_height"] = roll("height")
    for s in ["pts", "reb", "ast", "tpm"]:
        tg[f"roll_allow_{s}_p36"] = roll(f"allow_{s}_p36")

    # team-posg tables for positional defense
    pgp = pl.groupby(["gid", "date_et", "season", "team", "posg"], as_index=False).agg(
        pts=("pts", "sum"), reb=("reb", "sum"), ast=("ast", "sum"), tpm=("tpm", "sum"),
        min=("min", "sum"), pf=("pf", "sum"), height=("height", "mean"))
    pgp["date_ord"] = pd.to_datetime(pgp["date_et"]).map(lambda d: d.toordinal())
    # defender PF rate by posg (team's own players)
    pgp["pf_p36"] = pgp["pf"] / pgp["min"].replace(0, np.nan) * 36.0
    for s in ["pts", "reb", "ast", "tpm"]:
        pgp[f"p36_{s}"] = pgp[f"{s}"] / pgp["min"].replace(0, np.nan) * 36.0
    # allowed posg: opponent's offensive posg rows -> defender team
    tgmap = tg[["gid", "team", "opp"]].drop_duplicates(["gid", "team"]).copy()
    pgp_off = pgp.merge(tgmap.rename(columns={"opp": "def_team"}),
                        on=["gid", "team"], how="left")
    apg = pgp_off.groupby(["gid", "def_team", "posg", "date_et", "season"], as_index=False).agg(
        pts=("pts", "sum"), reb=("reb", "sum"), ast=("ast", "sum"), tpm=("tpm", "sum"),
        min=("min", "sum"), height=("height", "mean"))
    apg["date_ord"] = pd.to_datetime(apg["date_et"]).map(lambda d: d.toordinal())
    for s in ["pts", "reb", "ast", "tpm"]:
        apg[f"allow_{s}_p36"] = apg[s] / apg["min"].replace(0, np.nan) * 36.0
    # rolling team-posg (reset per season)
    apg = apg.sort_values(["season", "def_team", "posg", "date_ord", "gid"]).reset_index(drop=True)
    ga = apg.groupby(["season", "def_team", "posg"], sort=False)
    for s in ["pts", "reb", "ast", "tpm"]:
        apg[f"roll_allow_{s}_p36"] = ga[f"allow_{s}_p36"].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    apg["roll_posg_height"] = ga["height"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    pgp = pgp.sort_values(["season", "team", "posg", "date_ord", "gid"]).reset_index(drop=True)
    gp = pgp.groupby(["season", "team", "posg"], sort=False)
    pgp["roll_pf_p36"] = gp["pf_p36"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    # league constants for posg
    hist_pgp = pgp[pgp["season"] != "2026-27"]
    league_posg_pf_p36 = {p: float(hist_pgp.loc[hist_pgp["posg"] == p, "pf_p36"].mean())
                          for p in ["G", "F", "C"]}
    league_posg_pf_p36["?"] = float(hist_pgp["pf_p36"].mean())

    # ---- player rolling (reset per season, prior 10 played games)
    p = pl.sort_values(["season", "pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = p.groupby(["season", "pid"], sort=False)
    for s in ["pts", "reb", "ast", "tpm"]:
        p[f"roll_mean_{s}"] = gp[s].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
        p[f"roll_sd_{s}"] = gp[s].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std())
    p["roll_min_mean"] = gp["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["roll_p_min_lt24"] = gp["min"].transform(
        lambda x: (x < 24).astype(float).shift(1).rolling(10, min_periods=3).mean())
    p["prior_fta_sum10"] = gp["fta"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    p["prior_fga_sum10"] = gp["fga"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    p["prior_tpa_sum10"] = gp["tpa"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    p["prior_tpm_sum10"] = gp["tpm"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    p["roll_tpa_vol"] = gp["tpa"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["roll_fga_vol"] = gp["fga"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["roll_starter"] = gp["starter"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["roll_n_prior"] = gp["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    p["pf36_g"] = p["pf"] / p["min"].replace(0, np.nan) * 36.0
    p["roll_p_pf36"] = gp["pf36_g"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["p_fta_rate"] = (p["prior_fta_sum10"] + 30.0 * 0.27) / (p["prior_fga_sum10"] + 30.0)
    p["shot_share3"] = (p["prior_tpa_sum10"] + 0.38 * 30.0) / (p["prior_fga_sum10"] + 30.0)
    p["shot_3p_pct"] = (p["prior_tpm_sum10"] + 0.36 * 20.0) / (p["prior_tpa_sum10"] + 20.0)
    p["shot_3p_vol"] = p["roll_tpa_vol"]

    # opponent lookup
    to = tg[["gid", "team", "roll_t_pace", "roll_t_pf100", "roll_t_fta100", "roll_t_allow3pa",
             "roll_t_allow3p_pct", "roll_t_allow_fta", "roll_t_allow_blk", "roll_t_blowout",
             "roll_t_garbage", "roll_t_height"] + [f"roll_allow_{s}_p36" for s in ["pts", "reb", "ast", "tpm"]]].copy()
    to = to.rename(columns={"team": "opp",
                            "roll_t_pace": "opp_prior_pace",
                            "roll_t_pf100": "opp_prior_pf100",
                            "roll_t_fta100": "opp_prior_fta100",
                            "roll_t_allow3pa": "opp_allow3pa",
                            "roll_t_allow3p_pct": "opp_allow3p_pct",
                            "roll_t_allow_fta": "opp_allow_fta",
                            "roll_t_allow_blk": "opp_allow_blk",
                            "roll_t_blowout": "opp_prior_blowout",
                            "roll_t_garbage": "opp_prior_garbage",
                            "roll_t_height": "opp_prior_team_height"})
    for s in ["pts", "reb", "ast", "tpm"]:
        to = to.rename(columns={f"roll_allow_{s}_p36": f"opp_allow_{s}_p36"})
    p = p.merge(to, on=["gid", "opp"], how="left")
    p = p.merge(tg[["gid", "team", "roll_t_pace", "roll_t_blowout", "roll_t_garbage", "roll_t_height"]]
                .rename(columns={"roll_t_pace": "own_prior_pace", "roll_t_blowout": "own_prior_blowout",
                                 "roll_t_garbage": "own_prior_garbage", "roll_t_height": "own_prior_team_height"}),
                on=["gid", "team"], how="left")
    p["pace_game"] = (p["opp_prior_pace"] + p["own_prior_pace"]) / 2.0
    p["roll_t_pace"] = p["opp_prior_pace"]
    # positional defense lookup
    ap = apg[["gid", "def_team", "posg"] + [f"roll_allow_{s}_p36" for s in ["pts", "reb", "ast", "tpm"]]
             + ["roll_posg_height"]].copy()
    ap = ap.rename(columns={"def_team": "opp"})
    p = p.merge(ap, on=["gid", "opp", "posg"], how="left")
    pf_map = pgp[["gid", "team", "posg", "roll_pf_p36"]].rename(columns={"team": "opp"})
    p = p.merge(pf_map, on=["gid", "opp", "posg"], how="left")
    p["posg_def_ratio"] = np.nan
    p["dvp_stat"] = np.nan
    p["dvp_posg_stat"] = np.nan
    # store per-stat positional ratios separately
    for s in ["pts", "reb", "ast", "tpm"]:
        p[f"dvp_{s}"] = p[f"opp_allow_{s}_p36"] / league_stat_p36[s]
        p[f"dvp_posg_{s}"] = p[f"roll_allow_{s}_p36"] / league_stat_p36[s]
    p["opp_posg_pf_rate"] = p["roll_pf_p36"] / p["posg"].map(league_posg_pf_p36).replace(0, np.nan)
    p["height_delta_pos"] = p["height"] - p["roll_posg_height"]
    p["opp_team_height_rel"] = p["opp_prior_team_height"] - league_height
    p["t_pace"] = p["opp_prior_pace"]
    p["t_blowout_game"] = p["opp_prior_blowout"]
    p["t_garbage_game"] = p["opp_prior_garbage"]
    p["blowout_rate_prior"] = p["own_prior_blowout"]
    # shot proxy interactions
    p["shot_opp_allow3pa"] = p["opp_allow3pa"]
    p["shot_opp_allow3p_pct"] = p["opp_allow3p_pct"]
    p["shot_opp_allow_blk"] = p["opp_allow_blk"]
    p["shot_opp_allow_fta"] = p["opp_allow_fta"]
    p["shot_fit_3"] = (p["shot_share3"] - 0.38) * (p["opp_allow3pa"] - 0.38)
    p["shot_fit_rim"] = ((1.0 - p["shot_share3"]) - 0.62) * (p["opp_allow_blk"] - 0.05)
    p["shot_fit_fg3"] = p["shot_share3"] * (p["opp_allow3p_pct"] - 0.36)
    p["shot_fta_match"] = p["p_fta_rate"] * p["opp_allow_fta"]

    # cleanup columns to keep
    keep = ["gid", "date_et", "season", "team", "opp", "pid", "posg", "height", "played",
            "starter", "min", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "pf",
            "roll_mean_pts", "roll_sd_pts", "roll_mean_reb", "roll_sd_reb", "roll_mean_ast",
            "roll_sd_ast", "roll_mean_tpm", "roll_sd_tpm", "roll_min_mean", "roll_p_min_lt24",
            "roll_n_prior", "roll_starter", "roll_p_pf36", "p_fta_rate", "shot_share3",
            "shot_3p_pct", "shot_3p_vol", "shot_fit_3", "shot_fit_rim", "shot_fit_fg3",
            "shot_fta_match", "shot_opp_allow3pa", "shot_opp_allow3p_pct", "shot_opp_allow_blk",
            "shot_opp_allow_fta", "t_pace", "pace_game", "t_blowout_game", "t_garbage_game",
            "blowout_rate_prior", "dvp_stat", "dvp_posg_stat", "dvp_pts", "dvp_reb", "dvp_ast",
            "dvp_tpm", "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm",
            "posg_def_ratio", "opp_posg_pf_rate", "height_delta_pos", "opp_team_height_rel"]
    feat = p[keep + ["opp_prior_team_height", "own_prior_team_height"]].copy()

    # team rolling table for schedule/travel + returned constants
    tg_save = tg[["gid", "date_et", "season", "team", "opp", "pace", "pf", "fta", "poss", "roll_t_pace"]].copy()

    out = {
        "feat_pg": feat,
        "feat_pg_statwide": p[["gid", "pid", "roll_mean_pts", "roll_sd_pts", "roll_mean_reb",
                               "roll_sd_reb", "roll_mean_ast", "roll_sd_ast", "roll_mean_tpm",
                               "roll_sd_tpm", "roll_min_mean", "roll_p_min_lt24", "roll_n_prior"]].copy(),
        "tg": tg_save,
        "constants": {"league_stat_p36": league_stat_p36, "league_pf100": league_pf100,
                      "league_fta100": league_fta100, "league_height": league_height,
                      "league_posg_pf_p36": league_posg_pf_p36},
        "box_audit": {
            "pg_rows": int(len(pg)),
            "played_rows": int(len(pl)),
            "seasons": {str(k): int(v) for k, v in pg["season"].value_counts().items()},
            "raw_2026_27_games": int(pg_raw["gid"].nunique()),
            "raw_2026_27_dates": [str(pg_raw["date_et"].min()), str(pg_raw["date_et"].max())],
            "team_rows": int(len(tg)),
        },
    }
    log(f"box features built: played rows={len(pl):,}, team rows={len(tg):,}")
    return out


# ---------------------------------------------------------------------------
# 2. Crew whistle priors
# ---------------------------------------------------------------------------
def build_crew_features(box_out):
    tg = pd.read_pickle(TG_PATH).copy()
    tg = tg[pd.to_numeric(tg.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["date_et"] = tg["date"].astype(str).str[:10]
    tg["home"] = pd.to_numeric(tg["home"], errors="coerce").fillna(0).astype(int)
    for c in ["pf", "fta", "poss", "pace"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    h = tg[tg["home"] == 1].copy()
    a = tg[tg["home"] == 0].copy()
    hm = h[["gid", "date_et", "pf", "fta", "poss", "pace"]].rename(
        columns={"pf": "pf_h", "fta": "fta_h", "poss": "poss_h", "pace": "pace_h"})
    am = a[["gid", "pf", "fta", "poss", "pace"]].rename(
        columns={"pf": "pf_a", "fta": "fta_a", "poss": "poss_a", "pace": "pace_a"})
    g = hm.merge(am, on="gid", how="inner")
    g["foul100"] = (g["pf_h"] + g["pf_a"]) / (g["poss_h"] + g["poss_a"]).replace(0, np.nan) * 100.0
    g["fta100"] = (g["fta_h"] + g["fta_a"]) / (g["poss_h"] + g["poss_a"]).replace(0, np.nan) * 100.0
    g["home_bias"] = g["pf_h"] - g["pf_a"]
    g["pace_g"] = (g["pace_h"] + g["pace_a"]) / 2.0
    metrics = ["foul100", "fta100", "home_bias", "pace_g"]
    g = g.dropna(subset=["foul100"])

    off = pd.read_pickle(OFF_PATH).copy()
    off["gid"] = off["gid"].astype(str)

    def norm_ref(x):
        return re.sub(r"[^a-z ]+", " ", str(x or "").lower()).strip()

    off["refs"] = off["officials"].map(lambda x: [norm_ref(s) for s in x] if isinstance(x, list) else [])
    g2 = g.merge(off[["gid", "refs"]], on="gid", how="inner")
    outp = g2.explode("refs").dropna(subset=["refs"]).rename(columns={"refs": "ref"})
    outp = outp.drop_duplicates(["gid", "ref"])
    game_refs = outp.groupby("gid")["ref"].apply(list)

    league_day = g.groupby("date_et")[metrics].mean().sort_index()
    _exp = league_day.expanding().mean()
    league_prior = _exp.shift(1).fillna(_exp)
    ref_day = outp.groupby(["ref", "date_et"])[metrics].mean().reset_index()
    ref_day["n"] = outp.groupby(["ref", "date_et"])["gid"].nunique().values
    ref_day = ref_day.sort_values(["ref", "date_et"]).reset_index(drop=True)
    gr = ref_day.groupby("ref", sort=False)
    for m in metrics:
        ref_day[f"prior_sum_{m}"] = gr[m].transform(lambda x: x.shift(1).cumsum())
    ref_day["prior_n"] = gr["n"].transform(lambda x: x.shift(1).cumsum())
    ref_game = outp[["gid", "ref", "date_et"]].merge(
        ref_day[["ref", "date_et", "prior_n"] + [f"prior_sum_{m}" for m in metrics]],
        on=["ref", "date_et"], how="left")
    lp = league_prior.reset_index()
    ref_game = ref_game.merge(lp, on="date_et", how="left")
    K = 10.0
    for m in metrics:
        ref_game[f"ref_{m}"] = (ref_game[f"prior_sum_{m}"].fillna(0.0) + K * ref_game[m].fillna(0.0)) / (
            ref_game["prior_n"].fillna(0.0) + K)
    ref_game["known"] = (ref_game["prior_n"].fillna(0.0) > 0).astype(int)
    crew = ref_game.groupby("gid").agg(
        crew_foul100=("ref_foul100", "mean"), crew_fta100=("ref_fta100", "mean"),
        crew_home_bias=("ref_home_bias", "mean"), crew_pace=("ref_pace_g", "mean"),
        crew_n_min=("prior_n", "min"), crew_known=("known", "min"),
        crew_size=("ref", "nunique")).reset_index()
    crew["crew_known_share_any"] = crew["gid"].map(
        ref_game.assign(anyk=1).groupby("gid")["anyk"].max())
    crew["crew_known"] = crew["crew_known"].astype(float)

    # F3 crew from nba_v2 summary
    f3_rows = []
    for f in sorted(glob.glob(RAW_SUM_GLOB)):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = Path(f).stem
        offs = (d.get("gameInfo") or {}).get("officials") or []
        names = [norm_ref(o.get("fullName") or o.get("displayName") or "") for o in offs]
        names = [x for x in names if x]
        f3_rows.append({"gid": str(gid), "refs": names})
    f3o = pd.DataFrame(f3_rows)
    f3e = f3o.explode("refs").dropna(subset=["refs"]).rename(columns={"refs": "ref"})
    # final per-ref priors through 2025-26
    final = ref_day.sort_values(["ref", "date_et"]).groupby("ref").agg(
        prior_n=("n", "sum"), **{f"prior_sum_{m}": (m, "sum") for m in metrics}).reset_index()
    league_final = g[metrics].mean()
    ref_final = final.set_index("ref")
    f3_crew_rows = []
    for gid, sub in f3e.groupby("gid"):
        refs = list(sub["ref"])
        if not refs:
            continue
        vals = {m: [] for m in metrics}
        ns = []
        knowns = []
        for r in refs:
            if r in ref_final.index:
                row = ref_final.loc[r]
                n = float(row["prior_n"])
                for m in metrics:
                    vals[m].append((float(row[f"prior_sum_{m}"]) + K * float(league_final[m])) / (n + K))
                ns.append(n)
                knowns.append(1)
            else:
                for m in metrics:
                    vals[m].append(float(league_final[m]))
                ns.append(0.0)
                knowns.append(0)
        f3_crew_rows.append({
            "gid": str(gid), "crew_foul100": float(np.mean(vals["foul100"])),
            "crew_fta100": float(np.mean(vals["fta100"])),
            "crew_home_bias": float(np.mean(vals["home_bias"])),
            "crew_pace": float(np.mean(vals["pace_g"])),
            "crew_n_min": float(np.min(ns)), "crew_known": float(np.min(knowns)),
            "crew_size": float(len(refs)),
        })
    crew_f3 = pd.DataFrame(f3_crew_rows)
    audit = {
        "hist_games_with_crew": int(crew["gid"].nunique()),
        "hist_games_total": int(g["gid"].nunique()),
        "hist_crew_unknown_share": float((crew["crew_known"] == 0).mean()),
        "league_means": {m: float(league_final[m]) for m in metrics},
        "f3_summary_games": int(len(f3o)),
        "f3_games_with_officials": int((f3o["refs"].map(len) > 0).sum()),
        "f3_crew_known_share_all3": float((crew_f3["crew_known"] == 1).mean()) if len(crew_f3) else None,
        "f3_crew_mean_nmin": float(crew_f3["crew_n_min"].mean()) if len(crew_f3) else None,
        "K_shrink": K,
    }
    log(f"crew features: hist={len(crew)}, f3={len(crew_f3)}, audit={audit}")
    return crew, crew_f3, audit


# ---------------------------------------------------------------------------
# 3. True shot-chart parse from play text (2025-26 slim + 2026-27 raw summaries)
# ---------------------------------------------------------------------------
SHOT_TYPES = ("shot", "layup", "dunk", "jumper", "pointer", "hook", "tip", "alley oop",
              "finger roll", "bank", "fadeaway", "pullup", "step back")


def _extract_shots_from_summary(gid, plays, is_raw):
    out = []
    for pl in plays or []:
        if is_raw:
            txt = str(pl.get("text") or "")
            ttype = str(((pl.get("type") or {}).get("text")) or "")
            parts = pl.get("participants") or []
            ath = []
            for p in parts:
                a = (p or {}).get("athlete") or {}
                if a.get("id") is not None:
                    ath.append(str(a.get("id")))
        else:
            txt = str(pl.get("x") or "")
            ttype = str(pl.get("t") or "")
            ath = [str(x) for x in (pl.get("ath") or []) if x is not None]
        low = txt.lower()
        tl = ttype.lower()
        if not ath:
            continue
        if "free throw" in low or "free throw" in tl:
            continue
        if "turnover" in low or "turnover" in tl:
            continue
        if "technical" in low or "delay of game" in low:
            continue
        is_block = (" blocks " in low and any(k in low for k in ("shot", "layup", "dunk", "jumper", "tip", "pointer")))
        is_shot = ((" makes " in low or " misses " in low) and any(k in low for k in SHOT_TYPES))
        if not (is_block or is_shot):
            continue
        if "rebound" in low:
            continue
        made = 0 if is_block else (1 if " makes " in low else 0)
        m = re.search(r"(\d+)-foot", low)
        dist = float(m.group(1)) if m else np.nan
        is3 = ("three point" in low) or ("three-pointer" in low) or ("3-pointer" in low) or ("three pointer" in low)
        is_rim = any(k in low for k in ("layup", "dunk", "alley oop", "tip shot", "putback", "finger roll", "hook shot")) or (
            np.isfinite(dist) and dist <= 4.0)
        if is3:
            zone = "three"
        elif is_rim:
            zone = "rim"
        else:
            zone = "mid"
        out.append((gid, ath[0], dist, int(is3), int(is_rim), zone, made))
    return out


def build_shot_features(pg_feat):
    shot_rows = []
    seen_gids = set()
    n_files_raw = n_files_slim = 0
    for f in sorted(glob.glob(RAW_SUM_GLOB)):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = Path(f).stem
        if gid in seen_gids:
            continue
        seen_gids.add(gid)
        n_files_raw += 1
        shot_rows.extend(_extract_shots_from_summary(gid, d.get("plays"), True))
    for f in sorted(glob.glob(SLIM_GLOB)):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen_gids:
            continue
        seen_gids.add(gid)
        n_files_slim += 1
        shot_rows.extend(_extract_shots_from_summary(gid, d.get("plays"), False))
    shots = pd.DataFrame(shot_rows, columns=["gid", "pid", "dist", "is3", "is_rim", "zone", "made"])
    shots["gid"] = shots["gid"].astype(str)
    shots["pid"] = shots["pid"].astype(str)
    log(f"shots parsed: raw files={n_files_raw}, slim files={n_files_slim}, shot events={len(shots):,}")

    # roster mapping (played rows only) from pg panel
    rf = pg_feat[["gid", "pid", "date_et", "season", "team", "opp"]].drop_duplicates(["gid", "pid"]).copy()
    sf = shots.merge(rf, on=["gid", "pid"], how="inner")
    drop_rate = 1.0 - len(sf) / max(len(shots), 1)
    log(f"shots mapped to roster: mapped={len(sf):,}, drop_rate={drop_rate:.4f}")
    sf["fga"] = 1.0
    sf["is_mid"] = ((sf["is3"] == 0) & (sf["is_rim"] == 0)).astype(int)
    sf["made3"] = sf["made"] * sf["is3"]
    sf["made_rim"] = sf["made"] * sf["is_rim"]
    sf["made_mid"] = sf["made"] * sf["is_mid"]
    sf["dist_sum"] = sf["dist"].fillna(0.0)
    sf["dist_n"] = sf["dist"].notna().astype(int)

    pgame = sf.groupby(["gid", "date_et", "season", "pid", "team", "opp"], as_index=False).agg(
        fga=("fga", "sum"), made=("made", "sum"), three_n=("is3", "sum"), rim_n=("is_rim", "sum"),
        mid_n=("is_mid", "sum"), made3=("made3", "sum"), made_rim=("made_rim", "sum"),
        made_mid=("made_mid", "sum"), dist_sum=("dist_sum", "sum"), dist_n=("dist_n", "sum"))
    pgame["share3"] = pgame["three_n"] / pgame["fga"].replace(0, np.nan)
    pgame["rimshare"] = pgame["rim_n"] / pgame["fga"].replace(0, np.nan)
    pgame["midshare"] = pgame["mid_n"] / pgame["fga"].replace(0, np.nan)
    pgame["mean_dist"] = pgame["dist_sum"] / pgame["dist_n"].replace(0, np.nan)
    pgame["fg3"] = pgame["made3"] / pgame["three_n"].replace(0, np.nan)
    pgame["fg_rim"] = pgame["made_rim"] / pgame["rim_n"].replace(0, np.nan)
    pgame["fg_mid"] = pgame["made_mid"] / pgame["mid_n"].replace(0, np.nan)
    pgame["date_ord"] = pd.to_datetime(pgame["date_et"]).map(lambda d: d.toordinal())
    pgame = pgame.sort_values(["season", "pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = pgame.groupby(["season", "pid"], sort=False)

    def rmean(col, minp=3):
        return gp[col].transform(lambda x: x.shift(1).rolling(10, min_periods=minp).mean())

    pgame["pr_share3"] = rmean("share3")
    pgame["pr_rimshare"] = rmean("rimshare")
    pgame["pr_midshare"] = rmean("midshare")
    pgame["pr_dist"] = rmean("mean_dist")
    pgame["pr_n"] = gp["gid"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    # player prior-season (2025-26) fallback profile
    s25 = pgame[pgame["season"] == "2025-26"].groupby("pid").agg(
        fb_share3=("share3", "mean"), fb_rimshare=("rimshare", "mean"),
        fb_midshare=("midshare", "mean"), fb_dist=("mean_dist", "mean")).reset_index()

    # team allowed shots: shots by team O -> defender T
    tgmap = pg_feat[["gid", "team", "opp", "date_et", "season"]].drop_duplicates(["gid", "team"]).copy()
    team_shots = sf[["gid", "team", "opp", "date_et", "season", "is3", "is_rim", "is_mid", "made", "made3",
                     "made_rim", "made_mid", "dist", "dist_n"]].copy()
    # map each shot's team to the opponent (defender)
    def_map = pg_feat[["gid", "team", "opp"]].drop_duplicates(["gid", "team"]).rename(
        columns={"team": "opp", "opp": "def_team"})
    team_shots = team_shots.merge(def_map, on=["gid", "opp"], how="left")
    ag = team_shots.groupby(["gid", "def_team", "date_et", "season"], as_index=False).agg(
        fga=("is3", "size"), three_n=("is3", "sum"), rim_n=("is_rim", "sum"),
        made=("made", "sum"), made3=("made3", "sum"), made_rim=("made_rim", "sum"),
        mid_n=("is_mid", "sum"), made_mid=("made_mid", "sum"), dist=("dist", "mean"))
    ag["allow3"] = ag["three_n"] / ag["fga"].replace(0, np.nan)
    ag["allow_rim"] = ag["rim_n"] / ag["fga"].replace(0, np.nan)
    ag["allow_mid"] = ag["mid_n"] / ag["fga"].replace(0, np.nan)
    ag["allow_fg3"] = ag["made3"] / ag["three_n"].replace(0, np.nan)
    ag["allow_fg_rim"] = ag["made_rim"] / ag["rim_n"].replace(0, np.nan)
    ag["allow_fg_mid"] = ag["made_mid"] / ag["mid_n"].replace(0, np.nan)
    ag["allow_dist"] = ag["dist"]
    ag["allow_fg"] = ag["made"] / ag["fga"].replace(0, np.nan)
    ag["date_ord"] = pd.to_datetime(ag["date_et"]).map(lambda d: d.toordinal())
    ag = ag.sort_values(["season", "def_team", "date_ord", "gid"]).reset_index(drop=True)
    ga = ag.groupby(["season", "def_team"], sort=False)

    def rmean_t(col, minp=3):
        return ga[col].transform(lambda x: x.shift(1).rolling(10, min_periods=minp).mean())

    for c in ["allow3", "allow_rim", "allow_mid", "allow_fg3", "allow_fg_rim", "allow_fg_mid",
              "allow_dist", "allow_fg"]:
        ag[f"t_{c}"] = rmean_t(c)
    ag["t_n"] = ga["gid"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    s25t = ag[ag["season"] == "2025-26"].groupby("def_team").agg(
        fb_allow3=("allow3", "mean"), fb_allow_rim=("allow_rim", "mean"),
        fb_allow_fg3=("allow_fg3", "mean"), fb_allow_fg_rim=("allow_fg_rim", "mean"),
        fb_allow_fg_mid=("allow_fg_mid", "mean"), fb_allow_dist=("allow_dist", "mean"),
        fb_allow_fg=("allow_fg", "mean")).reset_index()

    # assemble player-level true features (by gid,pid)
    tf = pgame[["gid", "date_et", "season", "pid", "team", "opp", "pr_share3", "pr_rimshare",
                "pr_midshare", "pr_dist", "pr_n"]].copy()
    agj = ag.rename(columns={"def_team": "opp"})[
        ["gid", "opp", "t_allow3", "t_allow_fg3", "t_allow_fg_rim", "t_allow_fg_mid",
         "t_allow_dist", "t_allow_fg"]].copy()
    tf = tf.merge(agj, on=["gid", "opp"], how="left")
    # fallback to 2025-26 season profile where prior-10 unavailable (used for F3 / S1)
    tf = tf.merge(s25, on="pid", how="left")
    tfb = s25t.rename(columns={"def_team": "opp"})
    tf = tf.merge(tfb, on="opp", how="left")
    is_f3 = (tf["season"] == "2026-27")
    for col, prc, fbc in [
        ("true_share3", "pr_share3", "fb_share3"),
        ("true_rimshare", "pr_rimshare", "fb_rimshare"),
        ("true_midshare", "pr_midshare", "fb_midshare"),
        ("true_dist", "pr_dist", "fb_dist"),
        ("true_opp_allow3", "t_allow3", "fb_allow3"),
        ("true_opp_allow_fg3", "t_allow_fg3", "fb_allow_fg3"),
        ("true_opp_allow_rimfg", "t_allow_fg_rim", "fb_allow_fg_rim"),
        ("true_opp_allow_fgmid", "t_allow_fg_mid", "fb_allow_fg_mid"),
        ("true_opp_dist", "t_allow_dist", "fb_allow_dist"),
        ("true_opp_allow_fg", "t_allow_fg", "fb_allow_fg"),
    ]:
        tf[col] = np.where(is_f3, tf[prc].fillna(tf[fbc]), tf[prc])
    midshare = tf["true_midshare"].fillna(0.0)
    tf["true_spatial_fit"] = (tf["true_share3"].fillna(0.36) * tf["true_opp_allow_fg3"].fillna(0.36)
                              + tf["true_rimshare"].fillna(0.42) * tf["true_opp_allow_rimfg"].fillna(0.60)
                              + midshare * tf["true_opp_allow_fgmid"].fillna(0.42))
    tf["true_dist_gap"] = (tf["true_dist"] - tf["true_opp_dist"]).abs()
    tf["true_zone_edge"] = ((tf["true_share3"].fillna(0.36) - 0.36) * (tf["true_opp_allow_fg3"].fillna(0.36) - 0.36)
                            + (tf["true_rimshare"].fillna(0.42) - 0.42) * (tf["true_opp_allow_rimfg"].fillna(0.60) - 0.60))
    tf["true_prior_games"] = tf["pr_n"].fillna(0.0)

    # validation: aggregated shots per team-game vs box FGA
    sf_team = sf.groupby(["gid", "team", "season"], as_index=False)["fga"].sum()
    box_team = (pg_feat[pg_feat["played"] == 1]
                .groupby(["gid", "team", "season"], as_index=False)["fga"].sum()
                .rename(columns={"fga": "box_fga"}))
    val = sf_team.merge(box_team, on=["gid", "team", "season"], how="left")
    val["ratio"] = val["fga"] / val["box_fga"].replace(0, np.nan)
    s25p = pgame[pgame["season"] == "2025-26"]
    s25a = ag[ag["season"] == "2025-26"]
    shot_consts = {
        "true_share3": float(s25p["share3"].mean()),
        "true_rimshare": float(s25p["rimshare"].mean()),
        "true_midshare": float(s25p["midshare"].mean()),
        "true_dist": float(s25p["mean_dist"].mean()),
        "true_opp_allow3": float(s25a["allow3"].mean()),
        "true_opp_allow_fg3": float(s25a["allow_fg3"].mean()),
        "true_opp_allow_rimfg": float(s25a["allow_fg_rim"].mean()),
        "true_opp_allow_fgmid": float(s25a["allow_fg_mid"].mean()),
        "true_opp_dist": float(s25a["allow_dist"].mean()),
        "true_opp_allow_fg": float(s25a["allow_fg"].mean()),
    }
    shot_audit = {
        "events": int(len(shots)), "mapped_events": int(len(sf)), "drop_rate": float(drop_rate),
        "by_season": {str(k): int(v) for k, v in sf["season"].value_counts().items()},
        "coverage_2025_26_games": int(sf.loc[sf["season"] == "2025-26", "gid"].nunique()),
        "coverage_2026_27_games": int(sf.loc[sf["season"] == "2026-27", "gid"].nunique()),
        "fga_ratio_by_season": {str(k): float(v) for k, v in val.groupby("season")["ratio"].mean().items()},
        "dist_observed_share": float(shots["dist"].notna().mean()),
        "zone_share": {str(k): float(v) for k, v in shots["zone"].value_counts(normalize=True).items()},
        "fallback_constants": shot_consts,
    }
    log(f"shot features built: {shot_audit}")
    return tf, shot_audit


def main():
    box = build_box_features()
    # attach stat-specific convenience columns: keep feat_pg wide then panels will select by stat
    feat_pg = box["feat_pg"]
    box_pg_wide = feat_pg.copy()
    box_pg_wide.to_parquet(WORK / "box_pg.parquet", index=False)
    box["tg"].to_parquet(WORK / "box_tg.parquet", index=False)
    crew, crew_f3, crew_audit = build_crew_features(box)
    crew.to_parquet(WORK / "crew_hist.parquet", index=False)
    crew_f3.to_parquet(WORK / "crew_f3.parquet", index=False)
    tf, shot_audit = build_shot_features(box_pg_wide)
    tf.to_parquet(WORK / "shot_true.parquet", index=False)
    meta = {"constants": box["constants"], "box_audit": box["box_audit"],
            "crew_audit": crew_audit, "shot_audit": shot_audit}
    json.dump(meta, open(WORK / "features_meta.json", "w"), indent=2)
    log("features stage complete")


if __name__ == "__main__":
    main()
