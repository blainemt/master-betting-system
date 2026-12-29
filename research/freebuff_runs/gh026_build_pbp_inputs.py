#!/usr/bin/env python3
"""GH-026 data prep: compact nflfastR PBP 2018-2025 inputs + enriched real-vig NFL prop legs.

Read-only inputs:
  - research/nfl_specialist/ns9_cos028/raw/play_by_play_2023..2025.csv.gz
  - research/freebuff_runs/gh026_work/raw/play_by_play_2018..2022.parquet (nflverse-data release)
  - research/freebuff_runs/fs_parlay_scored_nfl.parquet
  - research/freebuff_runs/fs_nfl_contracts_features.parquet
  - research/freebuff_runs/fs_nfl_dataset.parquet
  - data/odds_hist.db (read-only URI audit only)

Writes only under research/freebuff_runs/gh026_work/.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "gh026_work")
RAW = os.path.join(WORK, "raw")
os.makedirs(WORK, exist_ok=True)
T0 = time.time()

PBP_COLS = [
    "game_id", "season", "week", "game_date", "season_type", "posteam", "defteam",
    "drive", "play_id", "game_seconds_remaining", "score_differential", "qtr",
    "yardline_100", "play_type", "down", "ydstogo", "pass_attempt", "rush_attempt",
    "complete_pass", "receiving_yards", "rushing_yards", "receiver_player_id",
    "rusher_player_id", "qb_kneel", "qb_spike", "play_deleted",
    "drive_time_of_possession", "posteam_score", "posteam_score_post",
    "defteam_score", "defteam_score_post", "total_home_score", "total_away_score",
    "fixed_drive_result", "drive_play_count", "air_yards", "epa", "wp", "cpoe",
    "xyac_mean_yardage", "xyac_epa", "home_wp", "away_wp", "spread_line",
    "total_line", "home_team", "away_team", "punt_attempt", "field_goal_attempt",
    "field_goal_result",
]


def log(msg):
    print(f"[prep {time.time()-T0:6.1f}s] {msg}", flush=True)


def parse_clock(s):
    """Parse 'M:SS' strings to seconds; NaN -> NaN."""
    if pd.isna(s):
        return np.nan
    s = str(s).strip()
    if not s or ":" not in s:
        try:
            return float(s)
        except Exception:
            return np.nan
    a, b = s.split(":", 1)
    try:
        return int(a) * 60 + float(b)
    except Exception:
        return np.nan


def read_season(yr):
    if yr <= 2022:
        p = os.path.join(RAW, f"play_by_play_{yr}.parquet")
        import pyarrow.parquet as pq
        avail = set(pq.ParquetFile(p).schema_arrow.names)
        cols = [c for c in PBP_COLS if c in avail]
        df = pd.read_parquet(p, columns=cols)
    else:
        p = os.path.join(HERE, "..", "nfl_specialist", "ns9_cos028", "raw",
                         f"play_by_play_{yr}.csv.gz")
        hdr = pd.read_csv(p, nrows=0, compression="gzip").columns
        cols = [c for c in PBP_COLS if c in hdr]
        df = pd.read_csv(p, usecols=cols, compression="gzip", low_memory=False)
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.strftime("%Y-%m-%d")
    for c in ["season", "week"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if "play_deleted" in df:
        df = df[pd.to_numeric(df["play_deleted"], errors="coerce").fillna(0) != 1]
    df = df[(df["season_type"] == "REG") & (df["week"].between(1, 18))].copy()
    df = df[df["game_id"].notna()].copy()
    df["play_id"] = pd.to_numeric(df["play_id"], errors="coerce")
    df = df.sort_values(["game_id", "play_id"]).reset_index(drop=True)
    log(f"season {yr}: rows={len(df)} games={df.game_id.nunique()} columns={len(cols)}")
    return df


def add_game_context(df):
    """Add correct implied totals from nflfastR spread_line/total_line.

    Empirical check: spread_line > 0 -> home team favored (corr with home margin +0.49).
    home_implied = total/2 + spread/2; away_implied = total/2 - spread/2.
    """
    df = df.copy()
    spread = pd.to_numeric(df["spread_line"], errors="coerce")
    total = pd.to_numeric(df["total_line"], errors="coerce")
    df["home_implied"] = total / 2.0 + spread / 2.0
    df["away_implied"] = total / 2.0 - spread / 2.0
    return df


def aggregate_season(df, yr):
    # ---------- drive keys and durations ----------
    d = df[df["drive"].notna()].copy()
    d["drive_id"] = d["game_id"].astype(str) + "_" + d["drive"].astype(str)
    # drive duration fallback: start time minus next drive start time in same game
    drv_first = d.groupby("drive_id").agg(
        game_id=("game_id", "first"),
        start_gsc=("game_seconds_remaining", "max"),
    ).reset_index().sort_values(["game_id", "start_gsc"], ascending=[True, False])
    drv_first["next_gsc"] = drv_first.groupby("game_id")["start_gsc"].shift(-1)
    drv_first["fallback_dur"] = (drv_first["start_gsc"] - drv_first["next_gsc"]).clip(lower=5.0, upper=900.0)
    fallback_map = drv_first.set_index("drive_id")["fallback_dur"].to_dict()

    # ---------- team-game context and efficiency ----------
    df = df.copy()
    df["pass_att_flag"] = ((df["play_type"] == "pass") & (pd.to_numeric(df["pass_attempt"], errors="coerce").fillna(0) == 1)).astype(int)
    df["rush_att_flag"] = ((df["play_type"] == "run") & (pd.to_numeric(df["rush_attempt"], errors="coerce").fillna(0) == 1)).astype(int)
    df["kneel"] = pd.to_numeric(df.get("qb_kneel"), errors="coerce").fillna(0).astype(int)
    df["spike"] = pd.to_numeric(df.get("qb_spike"), errors="coerce").fillna(0).astype(int)
    off = df[df["posteam"].notna()].copy()
    off["epa_f"] = pd.to_numeric(off["epa"], errors="coerce")
    off["cpoe_f"] = pd.to_numeric(off["cpoe"], errors="coerce")
    off["xyac_f"] = pd.to_numeric(off["xyac_mean_yardage"], errors="coerce")
    off["recv_f"] = pd.to_numeric(off["receiving_yards"], errors="coerce")
    off["rush_f"] = pd.to_numeric(off["rushing_yards"], errors="coerce")
    off["air_f"] = pd.to_numeric(off["air_yards"], errors="coerce")
    off["comp_f"] = pd.to_numeric(off["complete_pass"], errors="coerce")

    # team-game
    tg = off.groupby(["game_id", "posteam"], as_index=False).agg(
        season=("season", "first"), week=("week", "first"), game_date=("game_date", "first"),
        defteam=("defteam", "first"), home_team=("home_team", "first"),
        away_team=("away_team", "first"), spread_line=("spread_line", "first"),
        total_line=("total_line", "first"), home_implied=("home_implied", "first"),
        away_implied=("away_implied", "first"),
        pass_att=("pass_att_flag", "sum"), rush_att=("rush_att_flag", "sum"),
        epa_mean=("epa_f", "mean"), cpoe_mean=("cpoe_f", "mean"),
        xyac_mean=("xyac_f", "mean"),
        last_post=("posteam_score_post", "last"),
        last_defpost=("defteam_score_post", "last"),
        last_home=("total_home_score", "last"), last_away=("total_away_score", "last"),
    )
    tg["plays"] = tg["pass_att"] + tg["rush_att"]
    tg["home_flag"] = (tg["posteam"] == tg["home_team"]).astype(int)
    tg["implied_total"] = np.where(tg["home_flag"] == 1, tg["home_implied"], tg["away_implied"])
    tg["opp_implied_total"] = np.where(tg["home_flag"] == 1, tg["away_implied"], tg["home_implied"])
    tg["team_points"] = np.where(tg["home_flag"] == 1, tg["last_home"], tg["last_away"])
    tg["opp_points"] = np.where(tg["home_flag"] == 1, tg["last_away"], tg["last_home"])
    tg["team_pass_rate"] = tg["pass_att"] / tg["plays"].replace(0, np.nan)
    tg = tg.drop(columns=["last_post", "last_defpost", "last_home", "last_away"])
    tg = tg.rename(columns={"posteam": "team", "defteam": "opp"})

    # ---------- player-game (targets/carries) ----------
    comp = pd.to_numeric(off["complete_pass"], errors="coerce").fillna(0)
    pass_t = off[(off["play_type"] == "pass") & off["receiver_player_id"].notna()
                 & (off["pass_att_flag"] == 1) & (off["kneel"] == 0) & (off["spike"] == 0)].copy()
    pass_t["deep"] = (pd.to_numeric(pass_t["air_yards"], errors="coerce") >= 15).astype(int)
    pass_t["complete"] = pd.to_numeric(pass_t["complete_pass"], errors="coerce").fillna(0).clip(0, 1)
    pass_t["rec_y"] = np.where(pass_t["complete"] == 1, pd.to_numeric(pass_t["receiving_yards"], errors="coerce").fillna(0), 0.0)
    rush_p = off[(off["play_type"] == "run") & (off["rusher_player_id"].notna())
                 & (off["rush_att_flag"] == 1) & (off["kneel"] == 0)].copy()
    rush_p["rush_y"] = pd.to_numeric(rush_p["rushing_yards"], errors="coerce").fillna(0.0)
    rush_p["rush_att_flag"] = 1

    pg_pass = pass_t.groupby(["game_id", "posteam", "receiver_player_id"], as_index=False).agg(
        targets=("receiver_player_id", "size"), deep_targets=("deep", "sum"),
        receptions=("complete", "sum"), receiving_yards=("rec_y", "sum"),
    ).rename(columns={"receiver_player_id": "player_id", "posteam": "team"})
    pg_rush = rush_p.groupby(["game_id", "posteam", "rusher_player_id"], as_index=False).agg(
        carries=("rush_att_flag", "sum"), rushing_yards=("rush_y", "sum"),
    ).rename(columns={"rusher_player_id": "player_id", "posteam": "team"})
    pg = pg_pass.merge(pg_rush, on=["game_id", "team", "player_id"], how="outer")
    for c in ["targets", "deep_targets", "receptions", "receiving_yards", "carries", "rushing_yards"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    # team totals in player-games
    t_targets = pass_t.groupby(["game_id", "posteam"]).agg(
        team_targets=("receiver_player_id", "size"), team_deep_targets=("deep", "sum")
    ).reset_index().rename(columns={"posteam": "team"})
    t_carries = rush_p.groupby(["game_id", "posteam"]).agg(
        team_carries=("rush_att_flag", "sum")
    ).reset_index().rename(columns={"posteam": "team"})
    tgm = tg[["game_id", "team", "season", "week", "game_date", "opp", "home_flag",
              "implied_total", "opp_implied_total", "spread_line", "total_line",
              "pass_att", "rush_att", "plays", "team_targets_tg", "team_carries_tg"]] \
        if "team_targets_tg" in tg.columns else tg[["game_id", "team", "season", "week", "game_date",
              "opp", "home_flag", "implied_total", "opp_implied_total", "spread_line",
              "total_line", "pass_att", "rush_att", "plays"]].copy()
    pg = pg.merge(tgm, on=["game_id", "team"], how="left")
    pg = pg.merge(t_targets, on=["game_id", "team"], how="left")
    pg = pg.merge(t_carries, on=["game_id", "team"], how="left")
    pg["team_targets"] = pg["team_targets"].fillna(0.0)
    pg["team_deep_targets"] = pg["team_deep_targets"].fillna(0.0)
    pg["team_carries"] = pg["team_carries"].fillna(0.0)
    # add team totals to tg
    tg = tg.merge(t_targets, on=["game_id", "team"], how="left")
    tg = tg.merge(t_carries, on=["game_id", "team"], how="left")
    # keep team_targets as team_targets (not in tg before); okay

    # ---------- drives ----------
    # drive posteam: first non-null in drive; time from drive_time_of_possession fallback
    d["dtime"] = d["drive_time_of_possession"].map(parse_clock)
    drv = d.groupby("drive_id", as_index=False).agg(
        game_id=("game_id", "first"), season=("season", "first"), week=("week", "first"),
        game_date=("game_date", "first"), drive=("drive", "first"),
        posteam=("posteam", "first"), defteam=("defteam", "first"),
        home_team=("home_team", "first"), away_team=("away_team", "first"),
        spread_line=("spread_line", "first"), total_line=("total_line", "first"),
        home_implied=("home_implied", "first"), away_implied=("away_implied", "first"),
        start_gsc=("game_seconds_remaining", "max"),
        start_qtr=("qtr", "first"),
        start_score_diff=("score_differential", "first"),
        start_yardline_100=("yardline_100", "first"),
        home_wp=("home_wp", "first"), away_wp=("away_wp", "first"),
        first_home=("total_home_score", "first"), last_home=("total_home_score", "last"),
        first_away=("total_away_score", "first"), last_away=("total_away_score", "last"),
        dtime=("dtime", "first"), n_plays=("play_id", "size"),
        fixed_drive_result=("fixed_drive_result", "first"),
    )
    drv = drv[drv["posteam"].notna()].copy()
    drv["home_flag"] = (drv["posteam"] == drv["home_team"]).astype(int)
    drv["off_points"] = np.clip(np.where(drv["home_flag"] == 1,
                                 drv["last_home"] - drv["first_home"],
                                 drv["last_away"] - drv["first_away"]), 0, 14)
    drv["def_points"] = np.clip(np.where(drv["home_flag"] == 1,
                                 drv["last_away"] - drv["first_away"],
                                 drv["last_home"] - drv["first_home"]), 0, 14)
    drv["wp_start"] = np.where(drv["home_flag"] == 1, drv["home_wp"], drv["away_wp"])
    drv["wp_start"] = pd.to_numeric(drv["wp_start"], errors="coerce").fillna(0.5).clip(0.001, 0.999)
    drv["implied_total"] = np.where(drv["home_flag"] == 1, drv["home_implied"], drv["away_implied"])
    drv["time_consumed"] = drv["dtime"].fillna(drv["drive_id"].map(fallback_map)).fillna(
        (drv["n_plays"] * 25.0)).clip(lower=5.0, upper=900.0)
    drv = drv.drop(columns=["home_wp", "away_wp", "first_home", "last_home", "first_away", "last_away", "dtime"])

    # ---------- skill plays ----------
    sp_pass = pass_t[[
        "game_id", "season", "week", "game_date", "drive", "play_id", "posteam", "defteam",
        "air_yards", "epa", "cpoe", "xyac_mean_yardage", "xyac_epa", "home_wp", "away_wp",
        "home_team", "receiver_player_id", "complete", "rec_y", "deep",
    ]].copy()
    sp_pass["kind"] = 1
    sp_pass["yards"] = sp_pass["rec_y"].astype(float)
    sp_pass["complete"] = sp_pass["complete"].astype(int)
    sp_pass["deep"] = sp_pass["deep"].astype(int)
    sp_pass["player_id"] = sp_pass["receiver_player_id"]
    sp_pass = sp_pass.rename(columns={"rec_y": "unused_rec_y"})
    sp_rush = rush_p[[
        "game_id", "season", "week", "game_date", "drive", "play_id", "posteam", "defteam",
        "epa", "home_wp", "away_wp", "home_team", "rusher_player_id", "rush_y",
    ]].copy()
    sp_rush["kind"] = 2
    sp_rush["yards"] = sp_rush["rush_y"].astype(float)
    sp_rush["complete"] = 1
    sp_rush["deep"] = 0
    sp_rush["air_yards"] = np.nan
    sp_rush["cpoe"] = np.nan
    sp_rush["xyac_mean_yardage"] = np.nan
    sp_rush["xyac_epa"] = np.nan
    sp_rush["player_id"] = sp_rush["rusher_player_id"]
    sp_rush = sp_rush.rename(columns={"rush_y": "unused_rush_y"})
    sp = pd.concat([sp_pass, sp_rush], ignore_index=True)
    sp["drive_id"] = sp["game_id"].astype(str) + "_" + sp["drive"].astype(str)
    sp = sp[sp["drive"].notna()].copy()
    sp["wp_posteam"] = np.where(sp["posteam"] == sp["home_team"],
                                pd.to_numeric(sp["home_wp"], errors="coerce"),
                                pd.to_numeric(sp["away_wp"], errors="coerce"))
    sp = sp.sort_values(["game_id", "play_id"]).reset_index(drop=True)
    sp_keep = ["drive_id", "game_id", "season", "week", "game_date", "play_id", "posteam",
               "defteam", "kind", "complete", "yards", "deep", "air_yards", "epa", "cpoe",
               "xyac_mean_yardage", "xyac_epa", "wp_posteam", "player_id"]
    sp = sp[sp_keep].copy()

    # skill play counts / efficiency per drive
    sp["_epa"] = pd.to_numeric(sp["epa"], errors="coerce")
    sp["_cpoe"] = pd.to_numeric(sp["cpoe"], errors="coerce")
    sp["_xyac"] = pd.to_numeric(sp["xyac_mean_yardage"], errors="coerce")
    sp["_is_pass"] = (sp["kind"] == 1).astype(int)
    sp["_is_complete"] = ((sp["kind"] == 1) & (sp["complete"] == 1)).astype(int)
    sp["_is_rush"] = (sp["kind"] == 2).astype(int)
    dplay = sp.groupby("drive_id", as_index=False).agg(
        n_skill_plays=("play_id", "size"), n_pass_targets=("_is_pass", "sum"),
        n_complete=("_is_complete", "sum"), n_rush=("_is_rush", "sum"),
        sum_epa=("_epa", "sum"), mean_cpoe=("_cpoe", "mean"),
        mean_xyac=("_xyac", "mean"),
    )
    drv = drv.merge(dplay, on="drive_id", how="left")
    for c in ["n_skill_plays", "n_pass_targets", "n_complete", "n_rush"]:
        drv[c] = drv[c].fillna(0).astype(int)
    drv["sum_epa"] = drv["sum_epa"].fillna(0.0)
    drv_keep = ["drive_id", "game_id", "season", "week", "game_date", "drive", "posteam",
                "defteam", "home_team", "away_team", "home_flag", "spread_line", "total_line",
                "implied_total", "start_gsc", "start_qtr", "start_score_diff",
                "start_yardline_100", "wp_start", "off_points", "def_points", "time_consumed",
                "n_plays", "fixed_drive_result", "n_skill_plays", "n_pass_targets",
                "n_complete", "n_rush", "sum_epa", "mean_cpoe", "mean_xyac"]
    drv = drv[drv_keep].copy()
    sp = sp.drop(columns=["_epa", "_cpoe", "_xyac", "_is_pass", "_is_complete", "_is_rush"])

    return drv, sp, pg, tg


def main():
    drives_all, sp_all, pg_all, tg_all = [], [], [], []
    for yr in range(2018, 2026):
        df = read_season(yr)
        df = add_game_context(df)
        drv, sp, pg, tg = aggregate_season(df, yr)
        drives_all.append(drv)
        sp_all.append(sp)
        pg_all.append(pg)
        tg_all.append(tg)
        log(f"season {yr} aggregated: drives={len(drv)} skill_plays={len(sp)} player_games={len(pg)} team_games={len(tg)}")
        del df, drv, sp, pg, tg

    drives = pd.concat(drives_all, ignore_index=True)
    sp = pd.concat(sp_all, ignore_index=True)
    pg = pd.concat(pg_all, ignore_index=True)
    tg = pd.concat(tg_all, ignore_index=True)
    for c in ["season", "week"]:
        drives[c] = drives[c].astype(int)
        sp[c] = sp[c].astype(int)
        pg[c] = pg[c].astype(int)
        tg[c] = tg[c].astype(int)

    drives.to_parquet(os.path.join(WORK, "pbp_drives_2018_2025.parquet"), index=False)
    sp.to_parquet(os.path.join(WORK, "pbp_skill_plays_2018_2025.parquet"), index=False)
    pg.to_parquet(os.path.join(WORK, "pbp_player_games_2018_2025.parquet"), index=False)
    tg.to_parquet(os.path.join(WORK, "pbp_team_games_2018_2025.parquet"), index=False)
    log(f"wrote compact PBP: drives={len(drives)} sp={len(sp)} pg={len(pg)} tg={len(tg)}")

    # ---------- enrich prop legs ----------
    legs = pd.read_parquet(os.path.join(HERE, "fs_parlay_scored_nfl.parquet"))
    n0 = len(legs)
    # drop integer lines (push risk); 8 legs out of 82076
    half = (np.abs(legs["line"].values % 1.0 - 0.5) < 1e-6)
    legs = legs[half].copy()
    legs["season_num"] = legs["season"].str[:4].astype(int)
    legs["week"] = legs["gid"].str.split("_").str[1].astype(int)

    cf = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"),
                         columns=["gid", "pid", "player", "market", "line"])
    cf["player_key"] = cf["player"].astype(str).str.lower().str.strip()
    cfmap = cf[["gid", "player_key", "market", "line", "pid"]].drop_duplicates(
        ["gid", "player_key", "market", "line"])
    legs = legs.merge(cfmap, on=["gid", "player_key", "market", "line"], how="left")
    ds = pd.read_parquet(os.path.join(HERE, "fs_nfl_dataset.parquet"),
                         columns=["gid", "pid", "team", "position"]).drop_duplicates(["gid", "pid"])
    legs = legs.merge(ds, on=["gid", "pid"], how="left")

    # game context from PBP team games (target seasons 2023-2025)
    ghome = tg[tg["home_flag"] == 1][["game_id", "home_implied", "away_implied", "spread_line",
                                      "total_line", "week", "game_date"]].drop_duplicates("game_id")
    legs = legs.merge(ghome, left_on="gid", right_on="game_id", how="left", suffixes=("", "_tg"))
    legs["team_implied_pbp"] = np.where(legs["team"] == legs["gid"].str.split("_").str[-1],
                                        legs["home_implied"], legs["away_implied"])
    legs["date_match_pbp"] = (legs["date"].astype(str) == legs["game_date"].astype(str))
    legs["is_home"] = (legs["team"] == legs["gid"].str.split("_").str[-1]).astype(int)

    out_cols = ["leg_id", "sport", "season", "season_num", "date", "gid", "week", "entity",
                "player_key", "pid", "team", "position", "market", "side", "line", "alt_dist",
                "ask", "fair", "hit", "price_source", "p_prior", "team_implied_pbp",
                "spread_line", "total_line", "is_home", "date_match_pbp"]
    legs_out = legs[out_cols].copy()
    legs_out.to_parquet(os.path.join(WORK, "gh026_legs_enriched.parquet"), index=False)

    # ---------- audit odds_hist read-only join ----------
    audit = {
        "legs_raw": int(n0),
        "legs_half_line": int(len(legs_out)),
        "legs_dropped_integer_line": int(n0 - len(legs)),
        "pid_match_rate": float(legs["pid"].notna().mean()),
        "team_match_rate": float(legs["team"].notna().mean()),
        "position_match_rate": float(legs["position"].notna().mean()),
        "pbp_date_match_rate": float(legs["date_match_pbp"].mean()),
        "price_sources": legs_out["price_source"].value_counts().to_dict(),
        "sports": legs_out["sport"].value_counts().to_dict(),
        "seasons": legs_out["season"].value_counts().to_dict(),
        "games": int(legs_out["gid"].nunique()),
        "players": int(legs_out["player_key"].nunique()),
        "markets": legs_out["market"].value_counts().to_dict(),
        "ask_gt_fair_rate": float((legs_out["ask"] > legs_out["fair"]).mean()),
        "fair_equals_ask_rows": int((legs_out["fair"] == legs_out["ask"]).sum()),
        "date_pbp_mismatch_games": int(legs.loc[~legs["date_match_pbp"], "gid"].nunique()),
    }
    # sample audit vs odds_hist read-only
    try:
        con = sqlite3.connect("file:/workspace/master-betting/data/odds_hist.db?mode=ro", uri=True)
        ev = pd.read_sql_query(
            "select event_id, commence_time, home, away from events "
            "where sport='americanfootball_nfl' and commence_time>='2023-09-01' and commence_time<'2026-02-01'",
            con)
        pl = pd.read_sql_query(
            "select event_id, snapshot_ts, book, market, player, line, over_price, under_price "
            "from prop_lines where sport='americanfootball_nfl' and event_id in "
            "(select event_id from events where sport='americanfootball_nfl' and commence_time>='2023-09-01' and commence_time<'2026-02-01')",
            con)
        con.close()
        audit["odds_hist_nfl_events_2023_2025"] = int(len(ev))
        audit["odds_hist_nfl_prop_rows_2023_2025"] = int(len(pl))
        audit["odds_hist_books"] = int(pl["book"].nunique())
        audit["odds_hist_markets"] = pl["market"].value_counts().to_dict()
        # provenance check: compare a sample of contracts features over/under decimals to DB latest quotes
        cfa = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"),
                              columns=["event_id", "market", "player", "line", "date",
                                       "over_decimal", "under_decimal", "market_p", "books"])
        cfa = cfa[cfa["event_id"].notna()].drop_duplicates(["event_id", "market", "player", "line"])
        smp = cfa.sample(n=min(2000, len(cfa)), random_state=20261227).copy()
        pl["snapshot_ts"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
        pl_last = pl.sort_values("snapshot_ts").groupby(
            ["event_id", "market", "player", "line", "book"], as_index=False).tail(1)
        med = pl_last.groupby(["event_id", "market", "player", "line"], as_index=False).agg(
            od=("over_price", "median"), ud=("under_price", "median"), nb=("book", "size"))
        def dec(o):
            try:
                o = float(o)
            except Exception:
                return np.nan
            if not np.isfinite(o) or o == 0:
                return np.nan
            return 1.0 + (o / 100.0 if o > 0 else 100.0 / abs(o))
        med["over_dec_db"] = med["od"].map(dec)
        med["under_dec_db"] = med["ud"].map(dec)
        mm = smp.merge(med[["event_id", "market", "player", "line", "over_dec_db", "under_dec_db", "nb"]],
                       on=["event_id", "market", "player", "line"], how="left")
        audit["sample_contract_rows"] = int(len(mm))
        audit["sample_db_match_rate"] = float(mm["nb"].notna().mean())
        both = mm[mm["nb"].notna() & mm["over_decimal"].notna() & mm["under_decimal"].notna() & np.isfinite(mm["over_dec_db"]) & np.isfinite(mm["under_dec_db"])]
        if len(both):
            qo = 1.0 / both["over_decimal"].astype(float)
            qu = 1.0 / both["under_decimal"].astype(float)
            fair_calc = qo / (qo + qu)
            audit["sample_fair_vs_db_median_abs_diff"] = float(
                (both["market_p"].astype(float) - fair_calc).abs().median())
            audit["sample_n_db_compared"] = int(len(both))
    except Exception as e:
        audit["odds_hist_audit_error"] = repr(e)

    # coverage by season
    cov = legs_out.groupby("season").agg(
        legs=("leg_id", "size"), games=("gid", "nunique"), dates=("date", "nunique"),
        players=("player_key", "nunique")).reset_index()
    audit["coverage_by_season"] = cov.to_dict(orient="records")
    audit["teams_implied_missing"] = int(legs_out["team_implied_pbp"].isna().sum())
    audit["script"] = "gh026_build_pbp_inputs.py"
    with open(os.path.join(WORK, "gh026_inputs_audit.json"), "w") as f:
        json.dump(audit, f, indent=1, default=str)
    log("audit: " + json.dumps({k: v for k, v in audit.items() if not isinstance(v, (dict, list))}, default=str))
    print(json.dumps(audit, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
