"""01_NFL-01: Leak-free NFL contract feature table rebuild + strict temporal audit.

Research only.  All SQLite access is read-only URI mode.  No DB writes.
Builds:
  research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
  research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean_manifest.json
  research/freebuff_runs/nfl-01_leakfree_feature_rebuild_strict_temporal_audit.json
  research/freebuff_runs/nfl-01_leakfree_feature_rebuild_strict_temporal_audit.md
Does NOT touch the old fs_nfl_build.py or fs_nfl_contracts_features.parquet.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
STUDY = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028")
RAW = os.path.join(STUDY, "raw")
FBR = os.path.join(ROOT, "research", "freebuff_runs")
CLEAN_PARQUET = os.path.join(STUDY, "fs_nfl_contracts_features_clean.parquet")
MANIFEST_JSON = os.path.join(STUDY, "fs_nfl_contracts_features_clean_manifest.json")
METRICS_JSON = os.path.join(FBR, "nfl-01_leakfree_feature_rebuild_strict_temporal_audit.json")
REPORT_MD = os.path.join(FBR, "nfl-01_leakfree_feature_rebuild_strict_temporal_audit.md")

OLD_TABLE = os.path.join(FBR, "fs_nfl_contracts_features.parquet")
CONTRACTS_PKL = os.path.join(ROOT, "data", "projection_cache", "nfl_contracts.pkl")
SNAPSHOTS_DB = os.path.join(ROOT, "data", "snapshots.db")

SAME_GAME_COLS = [
    "snap_pct", "offense_snaps", "target_share", "air_yards_share",
    "wopr", "receiving_air_yards", "route_proxy", "route_proxy_prior",
]

# Raw per-game player values that are lagged in the clean table.
BASE_PLAYER_RAW = [
    "targets", "carries", "receptions", "receiving_yards", "rushing_yards",
    "snap_pct", "offense_snaps", "target_share", "air_yards_share", "wopr",
    "receiving_air_yards",
]
NEW_PLAYER_RAW = [
    "adot", "pass_epa_per_att", "rush_epa_per_carry", "rec_epa_per_target",
    "passing_cpoe", "rz_carries", "rz_targets", "inside5_carries",
    "inside5_targets", "rz_carry_share", "rz_target_share",
    "inside5_carry_share", "inside5_target_share", "route_participation",
]
PLAYER_RAW = BASE_PLAYER_RAW + NEW_PLAYER_RAW

LAG_SUFFIXES = ["_last", "_ewm5", "_ewm10", "_ma3"]

PHYS_COLS = [
    "nfl_iol_vs_idl_wt_delta", "nfl_off_iol_wt_prior", "nfl_opp_idl_wt_prior",
    "nfl_phys_trench_pass_mismatch", "nfl_phys_trench_run_mismatch",
    "nfl_phys_wr_size_vs_opp_cb", "nfl_phys_rb_power_x_light_box",
    "nfl_phys_yac_x_opp_soft_tackling", "nfl_phys_wr_vs_grabby_secondary",
    "nfl_player_ht_in", "nfl_player_wt_lb", "nfl_player_bmi",
    "nfl_opp_dl_pressure_rate_prior", "nfl_opp_dl_tfl_rate_prior",
    "nfl_opp_blitz_rate_prior",
]
TACT_COLS = [
    "ta_nfl_team_proe_prior6", "ta_nfl_p_3rd4th_tgt_share",
    "ta_nfl_p_rz_touch_share", "ta_nfl_p_gl_carry_share",
    "ta_nfl_p_tgt_share_neutral", "ta_nfl_p_tgt_share_lead7",
    "ta_nfl_p_tgt_share_trail7", "ta_nfl_p_carry_share_lead7",
    "ta_nfl_p_carry_share_trail7", "ta_nfl_snap_cv5", "ta_nfl_snap_std5",
    "tb_nfl_p_adot_prior", "tb_nfl_p_deep_tgt_share", "tb_nfl_p_short_tgt_share",
    "tb_nfl_p_yac_per_rec_prior", "tb_nfl_p_contested_rate",
    "tb_nfl_p_ngs_8box_prior", "tb_nfl_p_ngs_cush_prior",
    "tb_nfl_p_ngs_ryoe_prior", "tb_nfl_p_ngs_sep_prior",
    "tb_nfl_p_tgt_share_vs_blitz", "tb_nfl_opp_pressure_rate",
    "tb_nfl_opp_blitz_rate", "tb_nfl_opp_sack_rate",
    "tb_nfl_opp_stacked_box_rate", "tb_nfl_opp_adot_allowed",
    "tb_nfl_opp_deep_allowed_rate", "tb_nfl_opp_yac_allowed",
    "tb_nfl_opp_avg_box",
]
TAIL_COLS = [
    "th_nfl_blowout_prob_proxy", "th_nfl_dc_is_rb2", "th_nfl_dc_promo_to_1",
    "th_nfl_fav_ge10_flag", "th_nfl_l3_snap_min", "th_nfl_lagged_adot",
    "th_nfl_lagged_carries_pg", "th_nfl_lagged_deep_tgt_rate",
    "th_nfl_lagged_rec25_rate", "th_nfl_lagged_targets_pg",
    "th_nfl_low_snap_tail_rate10", "th_nfl_opp_pace_prior6",
    "th_nfl_team_pace_prior6", "th_nfl_rb1_out_prevg",
    "th_nfl_wr1_out_prevg", "th_nfl_vac_car_prevg", "th_nfl_vac_tgt_prevg",
    "th_nfl_vac_elast_rec_yds", "th_nfl_vac_elast_rush_yds",
    "th_nfl_rb_snap_share_prior3", "th_nfl_role_flip_rate10",
    "th_nfl_role_promo_spike_risk", "th_nfl_snap_mean10",
    "th_nfl_snap_range10", "th_nfl_pass_yds_dud50_12",
    "th_nfl_rec_dud50_12", "th_nfl_rush_yds_dud50_12",
    "th_nfl_td_zero_rate12", "th_nfl_rec_zero_rate12",
    "th_nfl_rec_yds_dud50_12",
]

CONTEXT_COLS = [
    "home_flag", "team_spread", "total_line", "team_implied_total",
    "abs_spread", "is_favorite", "abs_spread_ge7", "abs_spread_ge10",
    "dome", "roof_open", "roof_outdoors", "temp_f", "wind_mph",
    "wind_ge10", "wind_ge15", "cold_le32", "bad_weather",
    "weather_missing", "wind_missing", "div_game", "weekday_night",
    "team_rest", "player_rest_days", "short_week", "long_rest",
    "games_played_prior", "season_game_num",
    "is_qb", "is_rb", "is_wr", "is_te",
]

TEAM_RAW = [
    "team_epa_per_play", "team_pass_epa_per_play", "team_pass_rate_pbp",
    "team_dropback_rate", "team_pass_rate_week",
]
DEF_RAW = ["opp_def_epa_per_play", "opp_def_pass_epa_per_play"]


def _log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def norm_name(s):
    """Basic normalized player name (alnum lower)."""
    return re.sub(r"[^a-z]", "", str(s).lower())


def norm_name_base(s):
    """Normalized name with common generational suffixes removed."""
    toks = re.sub(r"[^a-z ]", " ", str(s).lower()).split()
    toks = [t for t in toks if t not in {"jr", "sr", "ii", "iii", "iv"}]
    return "".join(toks)


# ---------------------------------------------------------------------------
# Raw source loaders
# ---------------------------------------------------------------------------

def _read_weekly_year(yr, cols):
    path = os.path.join(ROOT, "data", "raw", f"nfl_week_{yr}.csv")
    header = pd.read_csv(path, nrows=0).columns.tolist()
    use = [c for c in cols if c in header]
    df = pd.read_csv(path, usecols=use, low_memory=False)
    for c in cols:
        if c not in df.columns:
            df[c] = np.nan
    return df


WEEK_COLS = [
    "game_id", "season", "week", "season_type", "player_id",
    "player_display_name", "position", "team", "opponent_team", "targets",
    "carries", "receptions", "receiving_yards", "rushing_yards",
    "receiving_air_yards", "target_share", "air_yards_share", "wopr",
    "passing_epa", "rushing_epa", "receiving_epa", "passing_cpoe",
    "attempts", "completions", "passing_yards", "passing_tds", "rushing_tds",
    "receiving_tds", "receiving_yards_after_catch", "passing_interceptions",
]


def load_weekly():
    frames = []
    for yr in range(2020, 2027):
        w = _read_weekly_year(yr, WEEK_COLS)
        w = w[w["season_type"].astype(str) == "REG"].copy()
        w["season"] = w["season"].astype(int)
        w["week"] = w["week"].astype(int)
        w["game_id"] = w["game_id"].astype(str)
        w["player_id"] = w["player_id"].astype(str)
        frames.append(w)
    w = pd.concat(frames, ignore_index=True)
    w = w.drop_duplicates(["game_id", "player_id"]).reset_index(drop=True)
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
              "receiving_air_yards", "target_share", "air_yards_share", "wopr",
              "passing_epa", "rushing_epa", "receiving_epa", "passing_cpoe",
              "attempts", "completions", "passing_yards", "passing_tds",
              "rushing_tds", "receiving_tds", "receiving_yards_after_catch",
              "passing_interceptions"]:
        w[c] = pd.to_numeric(w[c], errors="coerce")
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
              "receiving_air_yards", "attempts", "completions", "passing_yards",
              "passing_tds", "rushing_tds", "receiving_tds",
              "receiving_yards_after_catch", "passing_interceptions"]:
        w[c] = w[c].fillna(0.0)
    w["nn"] = w["player_display_name"].map(norm_name)
    w["norm_base"] = w["player_display_name"].map(norm_name_base)
    # Clean raw per-game derived values
    w["adot"] = np.where(w["targets"] > 0, w["receiving_air_yards"] / w["targets"], np.nan)
    w["pass_epa_per_att"] = np.where(w["attempts"] > 0, w["passing_epa"] / w["attempts"], np.nan)
    w["rush_epa_per_carry"] = np.where(w["carries"] > 0, w["rushing_epa"] / w["carries"], np.nan)
    w["rec_epa_per_target"] = np.where(w["targets"] > 0, w["receiving_epa"] / w["targets"], np.nan)
    return w


def load_snaps():
    frames = []
    for yr in range(2020, 2027):
        p = os.path.join(ROOT, "data", "raw", "nfl_v2", f"snap_counts_{yr}.csv")
        header = pd.read_csv(p, nrows=0).columns.tolist()
        use = [c for c in ["game_id", "season", "week", "game_type", "player", "team",
                           "offense_snaps", "offense_pct"] if c in header]
        s = pd.read_csv(p, usecols=use, low_memory=False)
        s = s[s["game_type"].astype(str) == "REG"].copy()
        s["game_id"] = s["game_id"].astype(str)
        s["team"] = s["team"].astype(str)
        s["snap_nn"] = s["player"].map(norm_name)
        frames.append(s[["game_id", "team", "snap_nn", "offense_snaps", "offense_pct"]])
    s = pd.concat(frames, ignore_index=True)
    s = s.drop_duplicates(["game_id", "team", "snap_nn"]).reset_index(drop=True)
    s = s.rename(columns={"offense_pct": "snap_pct"})
    return s


def load_games():
    g = pd.read_csv(os.path.join(ROOT, "data", "raw", "nfl_games.csv"), low_memory=False)
    g = g[(g["game_type"].astype(str) == "REG") & (g["season"] >= 2020)].copy()
    g["gameday"] = pd.to_datetime(g["gameday"])
    g["game_id"] = g["game_id"].astype(str)
    return g


def load_pbp_teams():
    path = os.path.join(ROOT, "data", "raw", "nfl_v2", "v3", "pbp_teams.csv")
    t = pd.read_csv(path, low_memory=False)
    t["game_id"] = t["game_id"].astype(str)
    t["season"] = t["game_id"].str[:4].astype(int)
    t["week"] = t["game_id"].str.split("_").str[1].astype(int)
    t["team"] = t["posteam"].astype(str)
    t["defteam"] = t["defteam"].astype(str)
    plays = pd.to_numeric(t["plays"], errors="coerce").replace(0, np.nan)
    pass_plays = pd.to_numeric(t["pass_plays"], errors="coerce").replace(0, np.nan)
    t["team_epa_per_play"] = pd.to_numeric(t["epa"], errors="coerce") / plays
    t["team_pass_epa_per_play"] = pd.to_numeric(t["pass_epa"], errors="coerce") / pass_plays
    t["team_pass_rate_pbp"] = pass_plays / plays
    t["team_dropback_rate"] = pd.to_numeric(t["qb_dropback"], errors="coerce") / plays
    off = t[["game_id", "season", "week", "team"] + TEAM_RAW[:4]].copy()
    dfn = t[["game_id", "season", "week", "defteam"]].copy()
    dfn["opp_def_epa_per_play"] = pd.to_numeric(t["epa"], errors="coerce") / plays
    dfn["opp_def_pass_epa_per_play"] = pd.to_numeric(t["pass_epa"], errors="coerce") / pass_plays
    dfn = dfn.rename(columns={"defteam": "team"})
    return off, dfn


def load_pbp_player_rz():
    frames = []
    ev_cols = ["game_id", "play_id", "season", "week", "season_type", "posteam",
               "yardline_100", "play_type", "pass_attempt", "rush_attempt",
               "passer_player_id", "receiver_player_id", "rusher_player_id"]
    for yr in range(2023, 2027):
        p = os.path.join(RAW, f"play_by_play_{yr}.csv.gz")
        if not os.path.exists(p):
            _log(f"missing {p}; skipping RZ season {yr}")
            continue
        d = pd.read_csv(p, usecols=lambda c: c in ev_cols, low_memory=False)
        d = d[d["season_type"].astype(str) == "REG"].copy()
        d["yardline_100"] = pd.to_numeric(d["yardline_100"], errors="coerce")
        rush = d[(pd.to_numeric(d["rush_attempt"], errors="coerce") == 1) & d["rusher_player_id"].notna()].copy()
        rush = rush[["game_id", "season", "week", "posteam", "rusher_player_id", "yardline_100"]]
        rush = rush.rename(columns={"rusher_player_id": "pid"})
        rush["is_rush"] = 1
        rush["is_tgt"] = 0
        tgt = d[(pd.to_numeric(d["pass_attempt"], errors="coerce") == 1) & d["receiver_player_id"].notna()].copy()
        tgt = tgt[["game_id", "season", "week", "posteam", "receiver_player_id", "yardline_100"]]
        tgt = tgt.rename(columns={"receiver_player_id": "pid"})
        tgt["is_rush"] = 0
        tgt["is_tgt"] = 1
        ev = pd.concat([rush, tgt], ignore_index=True)
        ev["is_rz"] = (ev["yardline_100"] <= 20).astype(int)
        ev["is_in5"] = (ev["yardline_100"] <= 5).astype(int)
        ev["rz_carries"] = ev["is_rush"] * ev["is_rz"]
        ev["inside5_carries"] = ev["is_rush"] * ev["is_in5"]
        ev["rz_targets"] = ev["is_tgt"] * ev["is_rz"]
        ev["inside5_targets"] = ev["is_tgt"] * ev["is_in5"]
        ev["pid"] = ev["pid"].astype(str)
        grp = ev.groupby(["game_id", "season", "week", "posteam", "pid"], as_index=False)[
            ["rz_carries", "inside5_carries", "rz_targets", "inside5_targets"]].sum()
        team = ev.groupby(["game_id", "season", "week", "posteam"], as_index=False)[
            ["rz_carries", "inside5_carries", "rz_targets", "inside5_targets"]].sum()
        team = team.rename(columns={
            "rz_carries": "team_rz_carries", "inside5_carries": "team_inside5_carries",
            "rz_targets": "team_rz_targets", "inside5_targets": "team_inside5_targets"})
        grp = grp.merge(team, on=["game_id", "season", "week", "posteam"], how="left")
        grp["rz_carry_share"] = grp["rz_carries"] / grp["team_rz_carries"].replace(0, np.nan)
        grp["inside5_carry_share"] = grp["inside5_carries"] / grp["team_inside5_carries"].replace(0, np.nan)
        grp["rz_target_share"] = grp["rz_targets"] / grp["team_rz_targets"].replace(0, np.nan)
        grp["inside5_target_share"] = grp["inside5_targets"] / grp["team_inside5_targets"].replace(0, np.nan)
        frames.append(grp[["game_id", "season", "week", "posteam", "pid",
                           "rz_carries", "rz_targets", "inside5_carries", "inside5_targets",
                           "rz_carry_share", "rz_target_share",
                           "inside5_carry_share", "inside5_target_share"]])
        _log(f"RZ {yr}: {len(ev)} rush/target events, {len(grp)} player-games")
    if not frames:
        return pd.DataFrame(columns=["game_id", "pid", "rz_carries", "rz_targets",
                                     "inside5_carries", "inside5_targets", "rz_carry_share",
                                     "rz_target_share", "inside5_carry_share",
                                     "inside5_target_share"])
    out = pd.concat(frames, ignore_index=True)
    out = out.drop_duplicates(["game_id", "pid"]).reset_index(drop=True)
    return out


def load_participation_routes():
    frames = []
    for yr in range(2023, 2026):
        ppath = os.path.join(RAW, f"pbp_participation_{yr}.parquet")
        pbp_path = os.path.join(RAW, f"play_by_play_{yr}.csv.gz")
        if not (os.path.exists(ppath) and os.path.exists(pbp_path)):
            _log(f"missing participation/PBP for {yr}; skip")
            continue
        p = pd.read_parquet(ppath, columns=["nflverse_game_id", "play_id", "offense_players"])
        p = p.rename(columns={"nflverse_game_id": "game_id"})
        pbp = pd.read_csv(pbp_path, usecols=lambda c: c in
                          ["game_id", "play_id", "season", "week", "season_type", "qb_dropback"],
                          low_memory=False)
        pbp = pbp[pbp["season_type"].astype(str) == "REG"].copy()
        pbp["qb_dropback"] = pd.to_numeric(pbp["qb_dropback"], errors="coerce")
        drops = pbp[pbp["qb_dropback"] == 1][["game_id", "play_id", "season", "week"]].copy()
        team_drop = drops.groupby(["game_id"]).size().rename("team_dropbacks").reset_index()
        m = p.merge(drops, on=["game_id", "play_id"], how="inner")
        m = m[m["offense_players"].notna()].copy()
        m["offense_players"] = m["offense_players"].astype(str)
        ex = m.assign(pid=m["offense_players"].str.split(";")).explode("pid")
        ex = ex[ex["pid"].notna() & (ex["pid"].astype(str).str.len() > 0)].copy()
        ex["pid"] = ex["pid"].astype(str)
        counts = ex.groupby(["game_id", "season", "week", "pid"], as_index=False).size().rename(columns={"size": "route_plays"})
        counts = counts.merge(team_drop, on="game_id", how="left")
        counts["route_participation"] = counts["route_plays"] / counts["team_dropbacks"].replace(0, np.nan)
        frames.append(counts[["game_id", "season", "week", "pid", "route_participation"]])
        _log(f"participation {yr}: matched {len(m)} plays, {len(counts)} player-games")
    if not frames:
        return pd.DataFrame(columns=["game_id", "pid", "route_participation"])
    out = pd.concat(frames, ignore_index=True).drop_duplicates(["game_id", "pid"]).reset_index(drop=True)
    return out


# ---------------------------------------------------------------------------
# Lag engine
# ---------------------------------------------------------------------------

def add_lag_features(df, group_col, value_cols, pos_col=None, date_col="date"):
    """Add strictly lagged last/ewm/ma3 features within (group, season).

    df must already contain target rows (or target weeks) as rows with NaN raw values.
    For rows with no same-season prior game, fill from prior-season carry shrunk
    toward the positional/league prior mean (shrink 0.5).
    """
    df = df.copy()
    seasons = sorted(df["season"].dropna().astype(int).unique().tolist())
    df = df.sort_values([group_col, "season", "week"], kind="mergesort").reset_index(drop=True)
    grp_keys = [df[group_col], df["season"]]
    prev_week = df.groupby([group_col, "season"], sort=False)["week"].shift(1)
    df["_src_week"] = prev_week.fillna(0).astype(float)
    # Add lag features
    for col in value_cols:
        if col not in df.columns:
            df[col] = np.nan
        last = df.groupby([group_col, "season"], sort=False)[col].shift(1)
        df[f"{col}_last"] = last
        if last.notna().any():
            e5 = last.groupby(grp_keys, sort=False).ewm(span=5, min_periods=1).mean()
            e10 = last.groupby(grp_keys, sort=False).ewm(span=10, min_periods=1).mean()
            m3 = last.groupby(grp_keys, sort=False).rolling(3, min_periods=1).mean()
            df[f"{col}_ewm5"] = e5.droplevel([0, 1]).reindex(df.index) if isinstance(e5.index, pd.MultiIndex) else e5
            df[f"{col}_ewm10"] = e10.droplevel([0, 1]).reindex(df.index) if isinstance(e10.index, pd.MultiIndex) else e10
            df[f"{col}_ma3"] = m3.droplevel([0, 1]).reindex(df.index) if isinstance(m3.index, pd.MultiIndex) else m3
        else:
            df[f"{col}_ewm5"] = np.nan
            df[f"{col}_ewm10"] = np.nan
            df[f"{col}_ma3"] = np.nan

    # Prior-season fallback for rows where lag is NaN (week 1 / first game of season)
    season_mean = df.groupby([group_col, "season"])[value_cols].mean().reset_index()
    groups = pd.Index(df[group_col].dropna().unique())
    grid = pd.MultiIndex.from_product([groups, seasons], names=[group_col, "season"]).to_frame(index=False)
    grid = grid.merge(season_mean, on=[group_col, "season"], how="left")
    grid = grid.sort_values([group_col, "season"]).reset_index(drop=True)
    prior_wide = grid[[group_col, "season"]].copy()
    for col in value_cols:
        ff = grid.groupby(group_col, sort=False)[col].ffill()
        ps = ff.groupby(grid[group_col], sort=False).shift(1)
        prior_wide[f"{col}_prior"] = ps.values
    prior_wide = prior_wide.set_index([group_col, "season"])
    idx = pd.MultiIndex.from_arrays([df[group_col], df["season"].astype(int)], names=[group_col, "season"])
    pr = prior_wide.reindex(idx).reset_index(drop=True)

    # Positional / league prior means per target season (expanding prior seasons)
    pms = []
    for S in seasons:
        prior_df = df[df["season"] < S]
        if len(prior_df) == 0:
            continue
        if pos_col is not None and pos_col in df.columns:
            pm = prior_df.groupby(pos_col)[value_cols].mean().reset_index()
        else:
            pm = prior_df[value_cols].mean().to_frame().T
        pm["season"] = S
        pms.append(pm)
    if pos_col is not None and pos_col in df.columns:
        if pms:
            pm_all = pd.concat(pms, ignore_index=True)
            pm_all[pos_col] = pm_all[pos_col].astype(str)
            pm_wide = pm_all.set_index([pos_col, "season"])[value_cols].add_suffix("_pm")
            pos_arr = df[pos_col].fillna("UNK").astype(str).values
            idx_pm = pd.MultiIndex.from_arrays([pos_arr, df["season"].astype(int)], names=[pos_col, "season"])
            pmm = pm_wide.reindex(idx_pm).reset_index(drop=True)
        else:
            pmm = pd.DataFrame(0.0, index=range(len(df)), columns=[f"{c}_pm" for c in value_cols])
    else:
        if pms:
            pm_all = pd.concat(pms, ignore_index=True)
            pm_wide = pm_all.set_index("season")[value_cols].add_suffix("_pm")
            pmm = pm_wide.reindex(df["season"].astype(int)).reset_index(drop=True)
        else:
            pmm = pd.DataFrame(0.0, index=range(len(df)), columns=[f"{c}_pm" for c in value_cols])
    pmm = pmm.fillna(0.0)
    for col in value_cols:
        prior_vals = pd.to_numeric(pr[f"{col}_prior"], errors="coerce").values.astype(float)
        pm_vals = pd.to_numeric(pmm[f"{col}_pm"], errors="coerce").values.astype(float)
        fallback = np.where(np.isfinite(prior_vals), 0.5 * prior_vals + 0.5 * pm_vals, pm_vals)
        for suf in LAG_SUFFIXES:
            cc = f"{col}{suf}"
            if cc in df.columns:
                vals = pd.to_numeric(df[cc], errors="coerce").values.astype(float)
                m = ~np.isfinite(vals)
                vals[m] = fallback[m]
                df[cc] = vals
    return df


# ---------------------------------------------------------------------------
# Kalshi 2026 contracts
# ---------------------------------------------------------------------------

def _parse_games_2026():
    g = load_games()
    g = g[g["season"] == 2026].copy()
    g["gameday"] = pd.to_datetime(g["gameday"])
    # kickoff UTC: gameday + gametime are America/New_York local
    def _kick(row):
        try:
            hh, mm = str(row["gametime"]).split(":")[:2]
            local = pd.Timestamp(row["gameday"]).replace(hour=int(hh), minute=int(mm))
            return local.tz_localize(ZoneInfo("America/New_York")).tz_convert(timezone.utc)
        except Exception:
            return pd.NaT
    g["kickoff_utc"] = g.apply(_kick, axis=1)
    return g


def _kalshi_event_team_key(away, home):
    def _alias(t):
        t = str(t)
        if t == "LA":
            return "LAR"
        if t == "JAX":
            return "JAC"
        return t
    return _alias(away) + _alias(home)


def load_kalshi_2026():
    """Return (contract_rows, summary). Uses read-only SQLite."""
    series_map = {
        "KXNFLREC": "player_receptions",
        "KXNFLRECYDS": "player_reception_yds",
        "KXNFLRSHYDS": "player_rush_yds",
        "KXNFLPASSYDS": "player_pass_yds",
    }
    g26 = _parse_games_2026()
    # Event key map: date + away+home (Kalshi convention)
    ev_map = {}
    for _, r in g26.iterrows():
        ds = pd.Timestamp(r["gameday"]).strftime("%y%b%d").upper()
        key = ds + _kalshi_event_team_key(r["away_team"], r["home_team"])
        ev_map[key] = r
    conn = sqlite3.connect(f"file:{SNAPSHOTS_DB}?mode=ro", uri=True)
    q = """
        SELECT id, event_id, start_utc, series, ticker, kalshi_event, market,
               player, player_norm, line, threshold, floor_strike,
               yes_bid, yes_ask, no_bid, no_ask, fetched_at
        FROM kalshi_ladder_snapshot
        WHERE series IN ('KXNFLREC','KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS')
          AND league = 'nfl'
    """
    raw = pd.read_sql_query(q, conn)
    conn.close()
    summary = {
        "raw_snapshot_rows": int(len(raw)),
        "raw_by_series": raw["series"].value_counts().to_dict(),
    }
    raw["fetched_at_dt"] = pd.to_datetime(raw["fetched_at"], utc=True, errors="coerce")
    # Parse event -> game
    def _parse_event(kalshi_event):
        try:
            part = str(kalshi_event).split("-", 1)[1]
            return ev_map.get(part)
        except Exception:
            return None
    ev_rows = {}
    for ke in raw["kalshi_event"].dropna().unique():
        ev_rows[ke] = _parse_event(ke)
    matched_events = {k: v for k, v in ev_rows.items() if v is not None}
    unmatched_events = [k for k, v in ev_rows.items() if v is None]
    summary["kalshi_events_total"] = int(len(ev_rows))
    summary["kalshi_events_matched"] = int(len(matched_events))
    summary["kalshi_events_unmatched"] = unmatched_events[:20]
    # Attach game info
    raw["k_game_id"] = raw["kalshi_event"].map(lambda k: matched_events[k]["game_id"] if k in matched_events else None)
    raw["k_kickoff"] = raw["kalshi_event"].map(lambda k: matched_events[k]["kickoff_utc"] if k in matched_events else pd.NaT)
    raw["k_week"] = raw["kalshi_event"].map(lambda k: matched_events[k]["week"] if k in matched_events else np.nan)
    raw["k_gameday"] = raw["kalshi_event"].map(lambda k: matched_events[k]["gameday"] if k in matched_events else pd.NaT)
    raw["k_home"] = raw["kalshi_event"].map(lambda k: matched_events[k]["home_team"] if k in matched_events else None)
    raw["k_away"] = raw["kalshi_event"].map(lambda k: matched_events[k]["away_team"] if k in matched_events else None)
    # Pregame only: fetched_at < kickoff
    has_game = raw["k_game_id"].notna() & raw["k_kickoff"].notna() & raw["fetched_at_dt"].notna()
    pregame_mask = has_game & (raw["fetched_at_dt"] < raw["k_kickoff"])
    pre = raw[pregame_mask].copy()
    summary["rows_with_matched_game"] = int(has_game.sum())
    summary["rows_excluded_not_pregame_or_unmatched"] = int(len(raw) - len(pre))
    # latest pregame snapshot per ticker
    pre = pre.sort_values(["ticker", "fetched_at_dt", "id"])
    pre = pre.drop_duplicates("ticker", keep="last").copy()
    summary["rows_after_latest_ticker_dedup"] = int(len(pre))
    # Valid asks
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "line", "threshold", "floor_strike"]:
        pre[c] = pd.to_numeric(pre[c], errors="coerce")
    valid_price = pre["yes_bid"].notna() & pre["yes_ask"].notna()
    summary["rows_excluded_missing_price"] = int((~valid_price).sum())
    pre = pre[valid_price].copy()
    pre["line"] = pre["line"].fillna(pre["floor_strike"]).fillna(pre["threshold"] - 0.5)
    # Player -> pid mapping
    w = load_weekly()
    w26 = w[w["season"] == 2026].copy()
    vol = w26.groupby("player_id")[["targets", "carries", "attempts"]].sum().sum(axis=1).rename("vol")
    # latest team/position in 2026
    w26 = w26.sort_values(["player_id", "week"])
    latest_meta = w26.groupby("player_id").tail(1)[["player_id", "team", "position"]].copy()
    latest_meta = latest_meta.merge(vol, on="player_id", how="left")
    # name keys from all 2026 weekly rows
    w26_named = w26[["player_id", "player_display_name", "team"]].drop_duplicates()
    w26_named["norm_base"] = w26_named["player_display_name"].map(norm_name_base)
    w26_named = w26_named.merge(vol, on="player_id", how="left")
    # roster fallback
    rpath = os.path.join(ROOT, "data", "raw", "nfl_v4", "roster_weekly_2026.csv")
    roster = pd.read_csv(rpath, usecols=["season", "team", "week", "game_type", "position",
                                         "status", "full_name", "gsis_id"], low_memory=False)
    roster = roster[roster["game_type"].astype(str) == "REG"].copy()
    roster["norm_base"] = roster["full_name"].map(norm_name_base)
    roster = roster.rename(columns={"gsis_id": "pid"})

    # team key from ticker segment
    all_teams = sorted(set(g26["home_team"]).union(set(g26["away_team"])), key=len, reverse=True)

    def _ticker_team(ticker, home, away):
        try:
            seg = str(ticker).split("-")[2]
        except Exception:
            return None
        def _al(t):
            t = str(t)
            return "LAR" if t == "LA" else ("JAC" if t == "JAX" else t)
        pairs = [(str(away), _al(away)), (str(home), _al(home))]
        for nfl_t, code in sorted(pairs, key=lambda x: len(x[1]), reverse=True):
            if seg.startswith(code):
                return nfl_t
        return None

    def _match_pid(player_name, team, home, away, ticker):
        nb = norm_name_base(player_name)
        t = _ticker_team(ticker, home, away)
        if t is None:
            t = team
        game_teams = {str(home), str(away)}
        cand = w26_named[w26_named["norm_base"] == nb]
        if t is not None:
            c2 = cand[cand["team"] == t]
            if len(c2):
                cand = c2
        elif len(cand):
            c2 = cand[cand["team"].isin(game_teams)]
            if len(c2):
                cand = c2
        if len(cand) == 0 and t is not None:
            rc = roster[(roster["norm_base"] == nb) & (roster["team"] == t)]
            if len(rc):
                rc = rc.sort_values("week")
                return rc.iloc[-1]["pid"], t
        if len(cand) == 0:
            c3 = w26_named[w26_named["norm_base"] == nb]
            if len(c3):
                cand = c3
            else:
                rc = roster[roster["norm_base"] == nb]
                if len(rc):
                    rc = rc.sort_values("week")
                    return rc.iloc[-1]["pid"], rc.iloc[-1]["team"]
        if len(cand) == 0:
            return None, t
        cand = cand.sort_values("vol", ascending=False)
        return cand.iloc[0]["player_id"], t

    pids = []
    kteams = []
    for r in pre.to_dict("records"):
        pid, t = _match_pid(r["player"], None, r["k_home"], r["k_away"], r["ticker"])
        pids.append(pid)
        kteams.append(t)
    pre["pid"] = pids
    pre["kalshi_team"] = kteams
    summary["rows_excluded_unmatched_player"] = int(pre["pid"].isna().sum())
    pre = pre[pre["pid"].notna()].copy()
    summary["rows_final_pregame_priced_matched"] = int(len(pre))
    summary["unique_players_matched"] = int(pre["pid"].nunique())
    summary["unique_events_matched"] = int(pre["k_game_id"].nunique())
    # Map to contract schema
    out = pd.DataFrame({
        "event_id": [hashlib.md5(str(g).encode()).hexdigest() for g in pre["k_game_id"]],
        "market": pre["series"].map(series_map),
        "player": pre["player"],
        "line": pre["line"].astype(float),
        "gid": pre["k_game_id"].astype(str),
        "pid": pre["pid"].astype(str),
        "date": pd.to_datetime(pre["k_gameday"]),
        "actual": np.nan,
        "y": np.nan,
        "books": 1,
        "market_p": ((pre["yes_bid"] + pre["yes_ask"]) / 2.0).clip(0, 1),
        "over_decimal": np.where(pre["yes_ask"] > 0, 1.0 / pre["yes_ask"], np.nan),
        "under_decimal": np.where(pre["no_ask"] > 0, 1.0 / pre["no_ask"], np.nan),
        "actual_book": "kalshi",
        "actual_over_decimal": np.nan,
        "actual_under_decimal": np.nan,
        "modal": False,
        "nfl_season": 2026,
        "week": pre["k_week"].astype(int),
        "yes_bid": pre["yes_bid"].astype(float),
        "yes_ask": pre["yes_ask"].astype(float),
        "no_bid": pre["no_bid"].astype(float),
        "no_ask": pre["no_ask"].astype(float),
        "kalshi_spread": (pre["yes_ask"] - pre["yes_bid"]).astype(float),
        "ticker": pre["ticker"],
        "kalshi_event": pre["kalshi_event"],
        "fetched_at": pre["fetched_at"],
        "start_utc": pre["k_kickoff"].astype(str),
        "kalshi_event_id": pre["event_id"].astype(str),
        "kalshi_series": pre["series"],
        "kalshi_team": pre["kalshi_team"],
    })
    # modal strike per gid/market/pid: closest to 0.5
    out["_dist"] = (out["market_p"] - 0.5).abs()
    modal_idx = out.groupby(["gid", "market", "pid"])["_dist"].idxmin()
    out["modal"] = out.index.isin(modal_idx)
    modal_line = out[out["modal"]].set_index(["gid", "market", "pid"])["line"]
    out["modal_line"] = out.set_index(["gid", "market", "pid"]).index.map(modal_line)
    out["modal_line"] = out["modal_line"].fillna(out["line"])
    out["alt_dir"] = np.where(out["modal"], "main",
                              np.where(out["line"] < out["modal_line"], "low", "high"))
    out = out.drop(columns=["_dist"])
    return out, summary


# ---------------------------------------------------------------------------
# Frame preparation and target features
# ---------------------------------------------------------------------------

def prepare_frames():
    t0 = time.time()
    w = load_weekly()
    w = w.rename(columns={"game_id": "gid", "player_id": "pid"})
    _log(f"weekly rows {len(w)}")
    snaps = load_snaps().rename(columns={"game_id": "gid"})
    w = w.merge(snaps, left_on=["gid", "team", "nn"],
                right_on=["gid", "team", "snap_nn"], how="left")
    w["snap_pct"] = pd.to_numeric(w["snap_pct"], errors="coerce").fillna(0.0)
    w["offense_snaps"] = pd.to_numeric(w["offense_snaps"], errors="coerce").fillna(0.0)

    # Team weekly pass rate
    tg = w.groupby(["gid", "season", "week", "team"], as_index=False)[["attempts", "carries"]].sum()
    tg["team_pass_rate_week"] = tg["attempts"] / (tg["attempts"] + tg["carries"]).replace(0, np.nan)
    w = w.merge(tg[["gid", "team", "team_pass_rate_week"]], on=["gid", "team"], how="left")

    # PBP team offense / defense
    pbp_off, pbp_def = load_pbp_teams()
    pbp_off = pbp_off.rename(columns={"game_id": "gid"})
    pbp_def = pbp_def.rename(columns={"game_id": "gid", "team": "opp_team"})
    w = w.merge(pbp_off, on=["gid", "season", "week", "team"], how="left")
    w = w.merge(pbp_def.rename(columns={"opp_team": "opponent_team"}),
                on=["gid", "season", "week", "opponent_team"], how="left")

    # PBP player RZ
    rz = load_pbp_player_rz()
    if len(rz):
        rz = rz.rename(columns={"game_id": "gid", "posteam": "team"})
        w = w.merge(rz.drop(columns=[c for c in ["season", "week", "team"] if c in rz.columns]),
                    on=["gid", "pid"], how="left")
        mask23 = w["season"] >= 2023
        for c in ["rz_carries", "rz_targets", "inside5_carries", "inside5_targets",
                  "rz_carry_share", "rz_target_share", "inside5_carry_share", "inside5_target_share"]:
            w.loc[mask23, c] = w.loc[mask23, c].fillna(0.0)
    else:
        for c in ["rz_carries", "rz_targets", "inside5_carries", "inside5_targets",
                  "rz_carry_share", "rz_target_share", "inside5_carry_share", "inside5_target_share"]:
            w[c] = np.nan

    # Participation routes
    part = load_participation_routes()
    if len(part):
        part = part.rename(columns={"game_id": "gid"})
        w = w.merge(part.drop(columns=[c for c in ["season", "week"] if c in part.columns]),
                    on=["gid", "pid"], how="left")
        charted_games = set(part["gid"].unique())
        m = w["season"].between(2023, 2025) & w["gid"].isin(charted_games)
        w.loc[m, "route_participation"] = w.loc[m, "route_participation"].fillna(0.0)
    else:
        w["route_participation"] = np.nan

    # Dates from games
    games = load_games()
    games = games.rename(columns={"game_id": "gid"})
    w = w.merge(games[["gid", "gameday"]].drop_duplicates("gid"), on="gid", how="left")
    w = w.rename(columns={"gameday": "date"})
    w["date"] = pd.to_datetime(w["date"], errors="coerce")
    spine = w.copy()

    # Team-game frame: pbp_off + weekly team pass rate
    team_game = tg[["gid", "season", "week", "team", "team_pass_rate_week"]].copy()
    team_game = team_game.merge(pbp_off, on=["gid", "season", "week", "team"], how="left")
    team_game = team_game.drop_duplicates(["gid", "team"]).reset_index(drop=True)
    pbp_def2 = pbp_def.drop_duplicates(["gid", "opp_team"]).reset_index(drop=True)
    _log(f"frames prepared in {time.time()-t0:.1f}s; spine {len(spine)} rows")
    return {"spine": spine, "team_game": team_game, "pbp_def": pbp_def2}


def compute_target_features(frames, targets, include_derived=True):
    """Compute all target features from already-loaded frames.

    targets: DataFrame with gid, pid, target_season, target_week, team, position.
    Returns targets with feature columns merged.
    """
    t0 = time.time()
    spine = frames["spine"].copy()
    team_game = frames["team_game"].copy()
    pbp_def = frames["pbp_def"].copy()
    targets = targets.copy()

    # Ensure team/position/date exist for target rows
    tkey = targets[["gid", "pid", "target_season", "target_week", "team", "position"]].copy()
    tkey = tkey.drop_duplicates(["gid", "pid"]).copy()
    if "date" in targets.columns:
        tkey = tkey.merge(targets[["gid", "pid", "date"]].drop_duplicates(["gid", "pid"]),
                          on=["gid", "pid"], how="left")
    else:
        tkey["date"] = pd.NaT
    have = set(zip(spine["gid"].astype(str), spine["pid"].astype(str)))
    missing_mask = [((str(g), str(p)) not in have) for g, p in zip(tkey["gid"], tkey["pid"])]
    add_spine = tkey[missing_mask].copy()
    if len(add_spine):
        add_spine["season"] = add_spine["target_season"].astype(int)
        add_spine["week"] = add_spine["target_week"].astype(int)
        for c in spine.columns:
            if c not in add_spine.columns:
                add_spine[c] = np.nan
        add_spine["season"] = add_spine["season"].astype(spine["season"].dtype)
        add_spine["week"] = add_spine["week"].astype(spine["week"].dtype)
        add_spine["_synthetic"] = 1
        spine["_synthetic"] = 0
        spine = pd.concat([spine, add_spine[spine.columns]], ignore_index=True)

    # Team lag features (for route_proxy and target merge)
    team_target_keys = targets[["team", "target_season", "target_week", "opponent"]].drop_duplicates().copy()
    tg_add = team_target_keys[["team", "target_season", "target_week"]].drop_duplicates()
    tg_add = tg_add.rename(columns={"target_season": "season", "target_week": "week"})
    tg_have = set(zip(team_game["team"].astype(str), team_game["season"].astype(int), team_game["week"].astype(int)))
    tg_miss = [((str(r.team), int(r.target_season), int(r.target_week)) not in tg_have)
               for r in team_target_keys.itertuples()]
    if any(tg_miss):
        extra = team_target_keys[tg_miss][["team", "target_season", "target_week"]].drop_duplicates()
        extra = extra.rename(columns={"target_season": "season", "target_week": "week"})
        for c in team_game.columns:
            if c not in extra.columns:
                extra[c] = np.nan
        team_game["_synthetic"] = 0
        extra["_synthetic"] = 1
        team_game = pd.concat([team_game, extra[team_game.columns]], ignore_index=True)
    team_lag = add_lag_features(team_game, "team", TEAM_RAW, pos_col=None)
    team_lag = team_lag.rename(columns={"gid": "gid"})
    # team lag columns to merge
    team_lag_cols = []
    for c in TEAM_RAW:
        for suf in LAG_SUFFIXES:
            team_lag_cols.append(f"{c}{suf}")
    team_lag["team_pass_rate_ewm5"] = team_lag["team_pass_rate_week_ewm5"]
    team_lag["team_pass_rate_ewm10"] = team_lag["team_pass_rate_week_ewm10"]
    team_lag_cols += ["team_pass_rate_ewm5", "team_pass_rate_ewm10"]

    # Route proxy raw on spine uses prior team pass rate (same-season/prior carry)
    spine = spine.merge(team_lag[["team", "season", "week", "team_pass_rate_ewm5",
                                  "team_pass_rate_ewm10", "_src_week"]]
                        .drop_duplicates(["team", "season", "week"])
                        .rename(columns={"_src_week": "_team_src_week"}),
                        on=["team", "season", "week"], how="left")
    spine["route_proxy"] = spine["snap_pct"] * spine["team_pass_rate_ewm5"]
    spine["_team_src_week"] = spine["_team_src_week"].fillna(0.0)

    # Player lag features
    spine_lag = add_lag_features(spine, "pid", PLAYER_RAW + ["route_proxy"], pos_col="position")
    # player source week = max of player and team source week
    spine_lag["_src_week"] = np.maximum(spine_lag["_src_week"].fillna(0.0),
                                        spine_lag["_team_src_week"].fillna(0.0))
    player_lag_cols = []
    for c in PLAYER_RAW + ["route_proxy"]:
        for suf in LAG_SUFFIXES:
            player_lag_cols.append(f"{c}{suf}")
    # Clean composite route proxy from lagged snap only (all seasons, esp. 2026)
    spine_lag["route_proxy_lagged_clean"] = (
        spine_lag["snap_pct_last"] * spine_lag["team_pass_rate_ewm5"])
    player_lag_cols.append("route_proxy_lagged_clean")
    # Unified route participation: participation 2023-25 where available; 2026 proxy from LAGGED snap only
    for suf in ["_last", "_ewm5", "_ewm10", "_ma3"]:
        a = spine_lag[f"route_participation{suf}"].where(spine_lag["season"] <= 2025)
        spine_lag[f"route_participation{suf}"] = a
        b = spine_lag["route_proxy_lagged_clean"]
        spine_lag[f"route_part_clean{suf}"] = a.where(a.notna(), b)
        player_lag_cols.append(f"route_part_clean{suf}")

    # Defense lag features keyed by opponent team
    def_target_keys = targets[["opponent", "target_season", "target_week"]].drop_duplicates()
    def_target_keys = def_target_keys.rename(columns={"opponent": "opp_team",
                                                      "target_season": "season",
                                                      "target_week": "week"})
    def_have = set(zip(pbp_def["opp_team"].astype(str), pbp_def["season"].astype(int), pbp_def["week"].astype(int)))
    dmask = [((str(r.opp_team), int(r.season), int(r.week)) not in def_have) for r in def_target_keys.itertuples()]
    if any(dmask):
        extra = def_target_keys[dmask].copy()
        for c in pbp_def.columns:
            if c not in extra.columns:
                extra[c] = np.nan
        pbp_def["_synthetic"] = 0
        extra["_synthetic"] = 1
        pbp_def = pd.concat([pbp_def, extra[pbp_def.columns]], ignore_index=True)
    def_lag = add_lag_features(pbp_def, "opp_team", DEF_RAW, pos_col=None)
    def_lag_cols = [f"{c}{suf}" for c in DEF_RAW for suf in LAG_SUFFIXES]

    # Build target key frame for merge
    out = targets.copy()
    out["season"] = out["target_season"].astype(int)
    out["week"] = out["target_week"].astype(int)
    # Merge player lag features on gid+pid
    pl = spine_lag[["gid", "pid", "season", "week"] + player_lag_cols + ["_src_week", "_team_src_week",
                                                                          "team_pass_rate_ewm5", "team_pass_rate_ewm10"]].copy()
    pl = pl.drop_duplicates(["gid", "pid"])
    out = out.merge(pl.drop(columns=["season", "week"]), on=["gid", "pid"], how="left")
    # Merge team lag features on team+season+week
    tcols = ["team", "season", "week"] + [c for c in team_lag_cols if c not in ("team_pass_rate_ewm5", "team_pass_rate_ewm10")]
    # team_lag_cols includes team_pass_rate_ewm5/ewm10; keep them from team merge too
    tcols = ["team", "season", "week"] + team_lag_cols + ["_src_week"]
    tl = team_lag[tcols].drop_duplicates(["team", "season", "week"])
    tl = tl.rename(columns={"_src_week": "_team_lag_src_week",
                            "team_pass_rate_ewm5": "team_pass_rate_ewm5_t",
                            "team_pass_rate_ewm10": "team_pass_rate_ewm10_t"})
    out = out.merge(tl, on=["team", "season", "week"], how="left")
    # Prefer team merge values for team_pass_rate columns (target row)
    out["team_pass_rate_ewm5"] = out["team_pass_rate_ewm5"].where(out["team_pass_rate_ewm5"].notna(),
                                                               out["team_pass_rate_ewm5_t"])
    out["team_pass_rate_ewm10"] = out["team_pass_rate_ewm10"].where(out["team_pass_rate_ewm10"].notna(),
                                                                   out["team_pass_rate_ewm10_t"])
    out = out.drop(columns=[c for c in ["team_pass_rate_ewm5_t", "team_pass_rate_ewm10_t"] if c in out.columns])
    # Merge defense lag features on opponent+season+week
    dl = def_lag[["opp_team", "season", "week"] + def_lag_cols + ["_src_week"]].drop_duplicates(["opp_team", "season", "week"])
    dl = dl.rename(columns={"opp_team": "opponent", "_src_week": "_def_lag_src_week"})
    out = out.merge(dl, on=["opponent", "season", "week"], how="left")
    # feature_max_week: max player/team/def same-season source week (0 if prior-season only)
    out["feature_max_week"] = np.maximum.reduce([
        out["_src_week"].fillna(0.0).values,
        out["_team_lag_src_week"].fillna(0.0).values,
        out["_def_lag_src_week"].fillna(0.0).values,
    ])
    out["feature_max_week"] = out["feature_max_week"].astype(float)
    out["feature_source_max_season"] = np.where(
        out["feature_max_week"] > 0,
        out["target_season"].astype(float),
        out["target_season"].astype(float) - 1.0)

    # Derived prior-only tables
    if include_derived:
        phys = pd.read_parquet(os.path.join(ROOT, "research", "matchup_features",
                                            "physicality", "nfl_physicality.parquet"))
        phys = phys[["game_id", "pid", "season", "week"] + PHYS_COLS].copy()
        phys = phys.rename(columns={"game_id": "gid"})
        phys["pid"] = phys["pid"].astype(str)
        phys["gid"] = phys["gid"].astype(str)
        # direct match
        pm = phys.rename(columns={c: f"phys_{c}" for c in PHYS_COLS})
        pm["_phys_exact"] = 1
        out = out.merge(pm.drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
        out["_phys_src_week"] = np.nan
        # asof fallback for missing (e.g., 2026 wk16 not built yet): latest prior physicality row
        miss = out["_phys_exact"].isna()
        if miss.any():
            phys_s = phys.copy()
            phys_s["_k"] = phys_s["season"].astype(int) * 100 + phys_s["week"].astype(int)
            phys_s = phys_s.sort_values(["_k", "pid"])
            phys_cols_ren = {c: f"phys_{c}" for c in PHYS_COLS}
            phys_use = phys_s[["pid", "_k", "season", "week"] + PHYS_COLS].rename(columns=phys_cols_ren)
            tgt_m = out.loc[miss, ["pid", "target_season", "target_week"]].copy()
            tgt_m["_k"] = tgt_m["target_season"].astype(int) * 100 + tgt_m["target_week"].astype(int)
            tgt_m["_row"] = out.index[miss]
            tgt_m = tgt_m.sort_values(["_k", "pid"])
            asof = pd.merge_asof(tgt_m, phys_use, on="_k", by="pid", direction="backward",
                                 allow_exact_matches=False)
            asof = asof.set_index("_row")
            for c in PHYS_COLS:
                col = f"phys_{c}"
                out.loc[asof.index, col] = asof[col].values
            out.loc[miss, "_phys_src_week"] = asof["week"].values
        out["_phys_src_week"] = out["_phys_src_week"].fillna(
            np.maximum(out["target_week"].astype(float) - 1.0, 0.0))
        out["_phys_exact"] = out["_phys_exact"].fillna(0)
        out = out.drop(columns=["_phys_src_week"])

        # Tactical
        ta = pd.read_parquet(os.path.join(ROOT, "research", "matchup_features",
                                          "cos061_tactical", "nfl_tactical_features.parquet"))
        ta = ta[["gid", "pid"] + TACT_COLS].copy()
        ta["pid"] = ta["pid"].astype(str)
        ta["gid"] = ta["gid"].astype(str)
        ta["_has_tactical"] = 1
        out = out.merge(ta.drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
        out["_has_tactical"] = out["_has_tactical"].fillna(0)

        # Tail hazard
        th = pd.read_parquet(os.path.join(ROOT, "research", "matchup_features",
                                          "cos065_tail_hazard", "nfl_tail_hazard.parquet"))
        th = th[["gid", "pid"] + TAIL_COLS].copy()
        th["pid"] = th["pid"].astype(str)
        th["gid"] = th["gid"].astype(str)
        th["_has_tail"] = 1
        out = out.merge(th.drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
        out["_has_tail"] = out["_has_tail"].fillna(0)
    else:
        for c in PHYS_COLS:
            out[f"phys_{c}"] = np.nan
        for c in TACT_COLS:
            out[c] = np.nan
        for c in TAIL_COLS:
            out[c] = np.nan
        out["_has_tactical"] = 0
        out["_has_tail"] = 0
        out["_phys_exact"] = 0
    # Derived source week upper bound (prior-only by construction)
    out["feature_max_week"] = np.maximum(
        out["feature_max_week"].astype(float),
        out["target_week"].astype(float) - 1.0)
    out.loc[out["feature_max_week"] < 0, "feature_max_week"] = 0.0
    _log(f"target features computed in {time.time()-t0:.1f}s; rows {len(out)}")
    return out


# ---------------------------------------------------------------------------
# Build clean table
# ---------------------------------------------------------------------------

def build_clean(write_outputs=True):
    t0 = time.time()
    os.makedirs(STUDY, exist_ok=True)
    # Base 2023-2025 contracts: keep identifiers/labels/context, drop same-game + old lag/derived
    old = pq.read_table(OLD_TABLE).to_pandas()
    keep_base = [
        "event_id", "market", "player", "line", "gid", "pid", "date", "actual", "y",
        "books", "market_p", "over_decimal", "under_decimal", "actual_book",
        "actual_over_decimal", "actual_under_decimal", "modal", "nfl_season", "week",
        "modal_line", "alt_dir", "home", "home_team", "away_team", "game_id",
        "spread_line", "total_line", "roof", "surface", "temp", "wind", "div_game",
        "home_rest", "away_rest", "weekday", "opponent", "team", "position",
        "team_rest", "team_spread",
        "team_implied_total", "abs_spread", "is_favorite", "abs_spread_ge7",
        "abs_spread_ge10", "dome", "roof_open", "roof_outdoors", "weather_missing",
        "wind_missing", "temp_f", "wind_mph", "wind_ge10", "wind_ge15", "cold_le32",
        "bad_weather", "home_flag", "weekday_night", "player_rest_days",
        "season_game_num", "games_played_prior", "short_week", "long_rest",
    ]
    base = old[[c for c in keep_base if c in old.columns]].copy()
    for c in keep_base:
        if c not in base.columns:
            base[c] = np.nan
    base = base[keep_base]
    base["source"] = "book_2023_2025"

    # 2026 Kalshi prop contracts
    k26, ksum = load_kalshi_2026()
    _log(f"Kalshi 2026 rows: {len(k26)} ; summary {ksum}")
    # team/position for 2026
    w = load_weekly()
    w26 = w[w["season"] == 2026].sort_values(["player_id", "week"])
    meta = w26.groupby("player_id").tail(1)[["player_id", "team", "position"]].rename(
        columns={"player_id": "pid"})
    k26 = k26.merge(meta, on="pid", how="left")
    k26["team"] = k26["team"].where(k26["team"].notna(), k26["kalshi_team"])
    k26["position"] = k26["position"].fillna("UNK")
    # For Kalshi rows, get game teams/context
    g26 = _parse_games_2026()
    gctx = g26[["game_id", "week", "gameday", "away_team", "home_team", "spread_line",
                "total_line", "roof", "surface", "temp", "wind", "div_game", "home_rest",
                "away_rest", "weekday"]].drop_duplicates("game_id")
    k26 = k26.merge(gctx.rename(columns={"game_id": "gid", "week": "week_g",
                                         "gameday": "gameday_g"}),
                    on="gid", how="left")
    # Ensure team aligns with event teams; if player's latest team not in game, use kalshi_team
    def _fix_team(row):
        h = str(row.get("home_team")); a = str(row.get("away_team"))
        t = row.get("team")
        if t in (h, a):
            return t
        kt = row.get("kalshi_team")
        if kt in (h, a):
            return kt
        return t
    k26["team"] = k26.apply(_fix_team, axis=1)
    k26["home_flag"] = (k26["team"].astype(str) == k26["home_team"].astype(str)).astype(float)
    k26["opponent"] = np.where(k26["home_flag"] > 0.5, k26["away_team"], k26["home_team"])
    k26["date"] = pd.to_datetime(k26["gameday_g"])
    k26["week"] = k26["week_g"].astype(int)
    # context compute like old builder
    k26["team_spread"] = np.where(k26["home_flag"] > 0.5, k26["spread_line"], -k26["spread_line"])
    k26["team_implied_total"] = k26["total_line"] / 2.0 - k26["team_spread"] / 2.0
    k26["abs_spread"] = k26["spread_line"].abs()
    k26["is_favorite"] = (k26["team_spread"] < 0).astype(float)
    k26["abs_spread_ge7"] = (k26["abs_spread"] >= 7).astype(float)
    k26["abs_spread_ge10"] = (k26["abs_spread"] >= 10).astype(float)
    roof = k26["roof"].astype(str).str.lower()
    k26["dome"] = roof.isin(["dome", "closed"]).astype(float)
    k26["roof_open"] = roof.eq("open").astype(float)
    k26["roof_outdoors"] = roof.eq("outdoors").astype(float)
    k26["weather_missing"] = k26["temp"].isna().astype(float)
    k26["wind_missing"] = k26["wind"].isna().astype(float)
    k26["temp_f"] = k26["temp"].fillna(k26["temp"].median() if k26["temp"].notna().any() else 50.0)
    k26["wind_mph"] = k26["wind"].fillna(0.0)
    k26["wind_ge10"] = (k26["wind_mph"] >= 10).astype(float)
    k26["wind_ge15"] = (k26["wind_mph"] >= 15).astype(float)
    k26["cold_le32"] = (k26["temp_f"] <= 32).astype(float)
    k26["bad_weather"] = ((k26["wind_mph"] >= 15) | (k26["temp_f"] <= 32)).astype(float)
    k26["weekday_night"] = k26["weekday"].astype(str).isin(["Thursday", "Monday"]).astype(float)
    k26["home_rest"] = k26["home_rest"].astype(float)
    k26["away_rest"] = k26["away_rest"].astype(float)
    k26["team_rest"] = np.where(k26["home_flag"] > 0.5, k26["home_rest"], k26["away_rest"]).astype(float)
    k26["home"] = k26["home_flag"]
    k26["game_id"] = k26["gid"]
    k26["source"] = "kalshi_2026"
    # columns to align with base
    for c in keep_base:
        if c not in k26.columns:
            k26[c] = np.nan
    k26 = k26[keep_base + ["source", "yes_bid", "yes_ask", "no_bid", "no_ask",
                           "kalshi_spread", "ticker", "kalshi_event", "fetched_at",
                           "start_utc", "kalshi_event_id", "kalshi_series", "kalshi_team"]]
    # For 2026 rows, compute rest/short_week/long_rest/season_game_num/games_played_prior later from spine
    targets = pd.concat([base, k26], ignore_index=True, sort=False)
    targets["target_season"] = targets["nfl_season"].astype(int)
    targets["target_week"] = targets["week"].astype(int)
    targets["gid"] = targets["gid"].astype(str)
    targets["pid"] = targets["pid"].astype(str)

    # Frames for features
    frames = prepare_frames()
    spine = frames["spine"]
    # merge team/position/date onto targets (2023-2025 need team/position)
    ts = spine[["gid", "pid", "team", "position"]].drop_duplicates(["gid", "pid"])
    # for 2026 target keys not in spine, compute from k26 (already has team/position)
    targets = targets.merge(ts.rename(columns={"team": "_team_sp", "position": "_pos_sp"}),
                            on=["gid", "pid"], how="left")
    targets["team"] = targets["team"].where(targets["team"].notna(), targets["_team_sp"])
    targets["position"] = targets["position"].where(targets["position"].notna(), targets["_pos_sp"])
    targets = targets.drop(columns=["_team_sp", "_pos_sp"])
    # 2026 rows have no 2023-25 team; k26 already set team/position
    # date for 2026 rows set; for base rows keep old date
    # opponent for base rows exists from old; ensure
    # For 2026 synthetic targets, team must be set; fill missing from kalshi_team
    if "kalshi_team" in targets.columns:
        targets["team"] = targets["team"].where(targets["team"].notna(), targets["kalshi_team"])
    targets["position"] = targets["position"].fillna("UNK")
    targets["opponent"] = targets["opponent"].astype(str)

    # Compute rest/schedule features for 2026 target rows from spine history + target date
    # Build player history (date from spine)
    spine_dates = spine[["gid", "pid", "season", "week", "date"]].copy()
    spine_dates["date"] = pd.to_datetime(spine_dates["date"], errors="coerce")
    gmap_date = load_games()[["game_id", "gameday"]].drop_duplicates("game_id").rename(
        columns={"game_id": "gid", "gameday": "gdate"})
    targets = targets.merge(gmap_date, on="gid", how="left")
    targets["date"] = pd.to_datetime(targets["date"]).fillna(pd.to_datetime(targets["gdate"]))
    targets = targets.drop(columns=["gdate"])
    spine_dates = spine_dates.merge(gmap_date, left_on="gid", right_on="gid", how="left")
    spine_dates["date"] = spine_dates["date"].fillna(spine_dates["gdate"])
    spine_dates = spine_dates.drop(columns=["gdate"])
    # per player prior games
    hist_cnt_season = spine_dates.groupby(["pid", "season"])["week"].agg(["count", "max"]).reset_index()
    hist_cnt_all = spine_dates.groupby("pid")["week"].count().rename("games_played_prior").reset_index()
    # latest prior game date per (pid, target_season, target_week)
    sd_sorted = spine_dates.sort_values(["pid", "season", "week"]).copy()
    sd_sorted["_k"] = sd_sorted["season"] * 100 + sd_sorted["week"]
    # For target rows: last prior game
    tgt_rest = targets[["pid", "target_season", "target_week", "date"]].copy()
    tgt_rest["_k"] = tgt_rest["target_season"] * 100 + tgt_rest["target_week"]
    tgt_rest["_row"] = targets.index
    tgt_rest = tgt_rest.sort_values(["_k", "pid"])
    sd_use = sd_sorted[["pid", "_k", "date", "season", "week"]].rename(
        columns={"date": "prev_date", "season": "prev_season", "week": "prev_week"})
    sd_use = sd_use.sort_values(["_k", "pid"])
    # asof backward strictly earlier (allow_exact_matches=False); drop rows with same k for the target game itself
    asof = pd.merge_asof(tgt_rest, sd_use, on="_k", by="pid", direction="backward",
                         allow_exact_matches=False)
    asof = asof.set_index("_row").sort_index()
    rest_days = (targets["date"] - pd.to_datetime(asof["prev_date"]).reindex(targets.index)).dt.days
    # for base rows use old values where present; for 2026 compute
    is26 = targets["target_season"] == 2026
    targets.loc[is26, "player_rest_days"] = rest_days[is26].fillna(7.0)
    targets.loc[is26, "team_rest"] = targets.loc[is26, "team_rest"].fillna(7.0)
    targets["player_rest_days"] = pd.to_numeric(targets["player_rest_days"], errors="coerce").fillna(7.0)
    targets["team_rest"] = pd.to_numeric(targets["team_rest"], errors="coerce").fillna(7.0)
    targets["short_week"] = (targets["player_rest_days"] <= 4).astype(float)
    targets["long_rest"] = (targets["player_rest_days"] >= 10).astype(float)
    # season game num & games played prior for 2026 (same-season count prior + 1)
    # reuse spine counts
    cnt_s = spine_dates.groupby(["pid", "season"]).size().rename("n").reset_index()
    targets = targets.merge(cnt_s.rename(columns={"season": "target_season"}).rename(columns={"n": "_n_sp"}),
                            on=["pid", "target_season"], how="left")
    # prior same-season count = number of spine weeks < target_week
    # compute via asof prev_week? simpler: for 2026 target week16, count of 2026 spine rows <=15
    prior_s_count = sd_sorted[sd_sorted["season"] == 2026].groupby("pid").size().rename("n2026").reset_index()
    targets = targets.merge(prior_s_count, on="pid", how="left")
    n2026 = targets["n2026"].fillna(0.0)
    targets["games_played_prior"] = pd.to_numeric(targets["games_played_prior"], errors="coerce")
    targets["games_played_prior"] = targets["games_played_prior"].fillna(n2026)
    # total prior games = all spine rows for pid before target; approximate with total 2020-2026 prior
    # for base keep old; for 2026 compute count of all spine rows <=15 2026 + prior seasons
    all_prior = spine_dates.groupby("pid").size().rename("n_all").reset_index()
    targets = targets.merge(all_prior, on="pid", how="left")
    targets.loc[is26, "games_played_prior"] = n2026[is26]
    targets["season_game_num"] = pd.to_numeric(targets["season_game_num"], errors="coerce")
    targets.loc[is26, "season_game_num"] = n2026[is26] + 1.0
    # ensure numeric context
    for c in ["home_flag", "team_spread", "total_line", "team_implied_total", "abs_spread",
              "is_favorite", "abs_spread_ge7", "abs_spread_ge10", "dome", "roof_open",
              "roof_outdoors", "temp_f", "wind_mph", "wind_ge10", "wind_ge15", "cold_le32",
              "bad_weather", "weather_missing", "wind_missing", "div_game", "weekday_night"]:
        targets[c] = pd.to_numeric(targets[c], errors="coerce").fillna(0.0)
    # position dummies
    pos = targets["position"].astype(str).str.upper()
    targets["is_qb"] = pos.eq("QB").astype(float)
    targets["is_rb"] = pos.isin(["RB", "FB", "HB"]).astype(float)
    targets["is_wr"] = pos.eq("WR").astype(float)
    targets["is_te"] = pos.eq("TE").astype(float)
    # fill opponent/team missing
    targets["team"] = targets["team"].astype(str)
    targets["opponent"] = targets["opponent"].astype(str)

    # Compute features
    feat = compute_target_features(frames, targets)
    # keep week (target week alias), drop helper season
    if "season" in feat.columns:
        feat = feat.drop(columns=["season"])

    # Beneficiary guard and 2026 teammate-out proxy
    # prior team game week
    gsched = load_games()[["season", "week", "home_team", "away_team"]].copy()
    team_weeks = []
    for _, r in gsched.iterrows():
        team_weeks.append((r["season"], r["home_team"], r["week"]))
        team_weeks.append((r["season"], r["away_team"], r["week"]))
    tw = pd.DataFrame(team_weeks, columns=["season", "team", "week"]).drop_duplicates()
    tw = tw.sort_values(["season", "team", "week"])
    tw["prev_team_week"] = tw.groupby(["season", "team"])["week"].shift(1)
    tw2 = tw.rename(columns={"season": "target_season", "week": "target_week"})[
        ["target_season", "team", "target_week", "prev_team_week"]]
    feat = feat.merge(tw2, on=["target_season", "team", "target_week"], how="left")
    # first game of season prev_team_week NaN -> no prior game
    presence = spine_dates[["pid", "season", "week"]].copy()
    presence["_pres"] = 1
    feat = feat.merge(presence.rename(columns={"season": "target_season", "week": "prev_team_week"}),
                      on=["pid", "target_season", "prev_team_week"], how="left")
    feat["beneficiary_guard_prev_game"] = feat["_pres"].fillna(0.0).astype(float)
    # 2023-2025 guarded vac features
    for src in ["th_nfl_vac_tgt_prevg", "th_nfl_vac_car_prevg"]:
        feat[f"{src}_guarded"] = feat[src].fillna(0.0) * feat["beneficiary_guard_prev_game"]
    # 2026 teammate-out proxy from week-15 weekly stats + week-16 roster status
    rpath = os.path.join(ROOT, "data", "raw", "nfl_v4", "roster_weekly_2026.csv")
    roster = pd.read_csv(rpath, usecols=["season", "team", "week", "game_type", "position",
                                         "status", "gsis_id", "full_name"], low_memory=False)
    roster = roster[roster["game_type"].astype(str) == "REG"].copy()
    r16 = roster[roster["week"] == 16].copy()
    r16_status = r16.set_index(["team", "gsis_id"])["status"] if len(r16) else pd.Series(dtype=object)
    w26 = load_weekly()
    w26 = w26[w26["season"] == 2026]
    w15 = w26[w26["week"] == 15][["player_id", "team", "targets", "carries"]].copy()
    w15 = w15.groupby(["player_id", "team"], as_index=False)[["targets", "carries"]].sum()
    # out players on team week16: roster status != ACT (and not DEV? DEV = practice squad)
    out_status = {"INA", "RES", "RET", "EXE", "TRD", "CUT", "TRC", "TRT"}
    r16_out = r16[r16["status"].isin(out_status)][["team", "gsis_id"]].drop_duplicates()
    r16_out = r16_out.merge(w15, left_on=["gsis_id", "team"], right_on=["player_id", "team"], how="left")
    vac_team = r16_out.groupby("team")[["targets", "carries"]].sum().rename(
        columns={"targets": "kalshi_vac_tgt_prevg", "carries": "kalshi_vac_car_prevg"}).reset_index()
    feat = feat.merge(vac_team, left_on="team", right_on="team", how="left")
    # For 2026 rows use proxy as extra columns; guarded
    for c in ["kalshi_vac_tgt_prevg", "kalshi_vac_car_prevg"]:
        feat[f"{c}_guarded"] = feat[c].fillna(0.0) * feat["beneficiary_guard_prev_game"]
    # Fill missing 2026 vac proxies to 0
    for c in ["kalshi_vac_tgt_prevg", "kalshi_vac_car_prevg",
              "kalshi_vac_tgt_prevg_guarded", "kalshi_vac_car_prevg_guarded"]:
        feat[c] = feat[c].fillna(0.0)

    # Final cleanup: fill feature NaNs with 0, keep identifiers/labels intact
    id_label_cols = set([
        "event_id", "market", "player", "line", "gid", "pid", "date", "actual", "y",
        "books", "market_p", "over_decimal", "under_decimal", "actual_book",
        "actual_over_decimal", "actual_under_decimal", "modal", "nfl_season", "week",
        "modal_line", "alt_dir", "home", "home_team", "away_team", "game_id",
        "spread_line", "total_line", "roof", "surface", "temp", "wind", "div_game",
        "home_rest", "away_rest", "weekday", "opponent", "team", "position",
        "team_rest", "team_spread", "team_implied_total", "abs_spread", "is_favorite",
        "abs_spread_ge7", "abs_spread_ge10", "dome", "roof_open", "roof_outdoors",
        "weather_missing", "wind_missing", "temp_f", "wind_mph", "wind_ge10",
        "wind_ge15", "cold_le32", "bad_weather", "home_flag", "weekday_night",
        "player_rest_days", "season_game_num", "games_played_prior", "short_week",
        "long_rest", "source", "target_season", "target_week", "yes_bid", "yes_ask",
        "no_bid", "no_ask", "kalshi_spread", "ticker", "kalshi_event", "fetched_at",
        "start_utc", "kalshi_event_id", "kalshi_series", "kalshi_team",
        "feature_max_week", "feature_source_max_season",
    ])
    # feature columns = all numeric columns not in id_label_cols and not helper underscore cols
    feat = feat.rename(columns={"_has_tactical": "has_tactical", "_has_tail": "has_tail",
                                "_phys_exact": "has_phys_exact"}, errors="ignore")
    drop_helpers = [c for c in feat.columns if c.startswith("_")]
    drop_helpers += [c for c in ["week_x", "week_y", "season_x", "season_y",
                                 "n2026", "n_all", "prev_team_week"] if c in feat.columns]
    feat = feat.drop(columns=drop_helpers, errors="ignore")
    # Drop intermediate raw player columns (keep only lagged features):
    raw_drop = [c for c in (PLAYER_RAW + ["route_proxy", "route_proxy_prior",
                                         "snap_pct_raw", "team_pass_rate_week"]) if c in feat.columns]
    # Do not drop context columns that coincide with raw names (none of PLAYER_RAW except maybe passing_cpoe? passing_cpoe is raw)
    feat = feat.drop(columns=raw_drop, errors="ignore")
    # Some columns like date, target ids; ensure feature list
    helper_cols = set(["source", "gid", "pid", "event_id", "market", "player", "line"])
    # Fill NaN in feature columns with 0 (bool columns kept)
    excl = id_label_cols | set(["date", "roof", "surface", "weekday", "opponent", "team", "position",
                                "actual_book", "source", "ticker", "kalshi_event",
                                "fetched_at", "start_utc", "kalshi_event_id",
                                "kalshi_series", "kalshi_team", "event_id", "market",
                                "player", "gid", "pid", "home_team", "away_team", "game_id"])
    for c in feat.columns:
        if c in excl:
            continue
        if feat[c].dtype == object:
            continue
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.0)
    # Ensure modal bool/alt_dir strings
    feat["modal"] = feat["modal"].fillna(False).astype(bool)
    # Order columns: base ids first
    first = ["event_id", "market", "player", "line", "gid", "pid", "date", "actual", "y",
             "books", "market_p", "over_decimal", "under_decimal", "actual_book",
             "actual_over_decimal", "actual_under_decimal", "modal", "nfl_season", "week",
             "target_season", "target_week", "feature_max_week", "feature_source_max_season",
             "modal_line", "alt_dir", "source", "team", "position", "opponent",
             "home_flag", "home_team", "away_team", "game_id", "spread_line", "total_line",
             "roof", "surface", "temp", "wind", "div_game", "home_rest", "away_rest",
             "weekday", "team_rest", "team_spread", "team_implied_total", "abs_spread",
             "is_favorite", "abs_spread_ge7", "abs_spread_ge10", "dome", "roof_open",
             "roof_outdoors", "weather_missing", "wind_missing", "temp_f", "wind_mph",
             "wind_ge10", "wind_ge15", "cold_le32", "bad_weather", "weekday_night",
             "player_rest_days", "season_game_num", "games_played_prior", "short_week",
             "long_rest", "yes_bid", "yes_ask", "no_bid", "no_ask", "kalshi_spread",
             "ticker", "kalshi_event", "fetched_at", "start_utc", "kalshi_event_id",
             "kalshi_series", "kalshi_team", "beneficiary_guard_prev_game"]
    first = [c for c in first if c in feat.columns]
    rest = [c for c in feat.columns if c not in first]
    feat = feat[first + rest].reset_index(drop=True)
    _log(f"clean table built: {feat.shape} in {time.time()-t0:.1f}s")

    manifest = build_manifest(feat)
    if write_outputs:
        feat.to_parquet(CLEAN_PARQUET, index=False)
        with open(MANIFEST_JSON, "w") as f:
            json.dump(manifest, f, indent=2, default=str)
        _log(f"wrote {CLEAN_PARQUET} and {MANIFEST_JSON}")
    return feat, manifest, ksum, frames


def build_manifest(df):
    cols = list(df.columns)
    entries = []
    for c in cols:
        group = "identifier"
        source = "derived"
        lag = "n/a"
        notes = ""
        if c in SAME_GAME_COLS:
            group = "same_game_DROPPED"
            lag = "DROPPED"
        elif c in ("event_id", "market", "player", "line", "gid", "pid", "date", "actual", "y",
                   "books", "market_p", "over_decimal", "under_decimal", "actual_book",
                   "actual_over_decimal", "actual_under_decimal", "modal", "nfl_season",
                   "week", "modal_line", "alt_dir", "source", "yes_bid", "yes_ask", "no_bid",
                   "no_ask", "kalshi_spread", "ticker", "kalshi_event", "fetched_at",
                   "start_utc", "kalshi_event_id", "kalshi_series", "kalshi_team",
                   "has_tactical", "has_tail", "has_phys_exact"):
            group = "label_or_market_or_id"
        elif c in ("target_season", "target_week", "feature_max_week", "feature_source_max_season"):
            group = "temporal_audit"
        elif c.endswith(tuple(LAG_SUFFIXES)) or c in ("route_proxy_lagged_clean",) or c.startswith("route_part_clean"):
            root = None
            for suf in LAG_SUFFIXES:
                if c.endswith(suf):
                    root = c[:-len(suf)]
                    break
            if c in ("route_proxy_lagged_clean",) or c.startswith("route_part_clean"):
                group = "advanced_lagged"
                source = "weekly + snaps + pbp_teams"
                lag = "strict same-season prior game; prior-season carry shrunk 0.5 to prior-season positional/league mean for week 1"
                notes = "2026 route proxy uses LAGGED snap_pct_last x team_pass_rate_ewm5 only"
            elif root in (PLAYER_RAW + ["route_proxy"]):
                group = "player_lagged_base" if root in BASE_PLAYER_RAW + ["route_proxy"] else "player_lagged_advanced"
                source = "data/raw/nfl_week_2020..2026.csv; snap_counts; pbp; participation"
                lag = "strict same-season prior game (week < target_week); prior-season carry shrunk 0.5 to prior-season positional mean for week 1"
            else:
                group = "team_or_def_lagged"
                source = "pbp_teams + weekly team aggregates"
                lag = "strict same-season prior game; prior-season carry shrunk 0.5 to prior-season league mean"
        elif c.startswith("phys_"):
            group = "physicality_prior"
            source = "research/matchup_features/physicality/nfl_physicality.parquet"
            lag = "prior-only by construction (n_prior_p, shift(1)); direct row for target game"
        elif c.startswith("ta_") or c.startswith("tb_"):
            group = "tactical_prior"
            source = "research/matchup_features/cos061_tactical/nfl_tactical_features.parquet"
            lag = "prior-only by construction (n_prior_p); 2023-2025 coverage only"
        elif c.startswith("th_nfl_"):
            group = "tail_hazard_prior"
            source = "research/matchup_features/cos065_tail_hazard/nfl_tail_hazard.parquet"
            lag = "prior-only by construction (shift(1), pre-tip depth chart); 2023-2025 coverage only"
        elif c.startswith("kalshi_vac_"):
            group = "teammate_out_2026"
            source = "roster_weekly_2026 + weekly week15"
            lag = "prior-week vacated load from roster-out players; guarded by prior-game participation"
        elif c in CONTEXT_COLS or c in ("spread_line", "total_line", "roof", "surface", "temp", "wind",
                                        "home_rest", "away_rest", "weekday", "home_team", "away_team",
                                        "game_id", "opponent", "team", "position"):
            group = "pregame_context"
            source = "nfl_games.csv; derived spread/total/weather/rest"
            lag = "pregame known at kickoff (closing spread/total caveat: historical labels only for betting ROI)"
        elif c == "beneficiary_guard_prev_game":
            group = "teammate_out_guard"
            source = "weekly spine + nfl_games schedule"
            lag = "prior team game only"
        else:
            group = "other"
        entries.append({"column": c, "group": group, "source": source,
                        "lag_rule": lag, "notes": notes})
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dropped_same_game_columns": SAME_GAME_COLS,
        "columns": entries,
    }


def main():
    feat, manifest, ksum, frames = build_clean(write_outputs=True)
    # Quick summary print
    bms = {f"{k[0]}|{k[1]}": int(v) for k, v in feat.groupby(["source", "market"]).size().items()}
    print(json.dumps({
        "rows": int(len(feat)),
        "cols": int(feat.shape[1]),
        "by_source": feat["source"].value_counts().to_dict(),
        "by_market_source": bms,
        "kalshi_summary": ksum,
    }, indent=2, default=str))


if __name__ == "__main__":
    main()
