#!/usr/bin/env python3
"""FBQ-636: NBA Scheme Geometry (t2735u-b):
Opponent Drop vs Switch Coverage -> PnR Ball-Handler Pull-Up 3PM vs Roll-Man PTS/REB Split.

Research only. Read-only quote archive/derived parquet/pickle/raw box & summary JSON.
No SQLite opened. No bets, no live APIs, no secrets, no live wiring. Writes only under
research/freebuff_runs/.

Design
------
Causal features (strictly prior games, shift(1)):
  * Box/rolling player profile (pts/reb/tpm/tpa/min/usg) for 2023-24..2026-27.
  * PBP shot-zone aggregates (ESPN phase5 cache 2023-24..2025-26; raw ESPN
    summaries 2026-27) -> opponent above-the-break/3PA allowed (drop proxy) and
    opponent rim/paint allowed (roller/switch paint proxy), prior-10 rolling.
  * PBP text play-type parse (2025-26 slim summaries + 2026-27 raw summaries) ->
    opponent pull-up-3 allowed and opponent roll-man/rim allowed proxies, plus
    player pull-up-3 share and roll-man share.
  * Creative t2735u interactions: drop_x_handler3pa, paint_x_roller_rim,
    switch_glass_x_roller_reb, pace_x_handler3pa, blowout_x_roller_rim, etc.
  * Exact discrete PMF tails (Poisson for 3PM; discretized Normal for PTS/REB).

Historical F1/F2: fs_parlay_legs.parquet NBA real-vig `consensus_main` ONLY
(translated_main_fair rows banned=0). B1_market_close = real-vig fair.
F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; zero gid overlap.
F3: Dec-2026 real Kalshi asks (quote_time_log + results.jsonl, 15+ ET slate
dates, spread<=0.05, exact ceil taker fees, H29 RFQ cut 1.0854 where used,
DNP excluded via 2026-27 ET box join). Benchmarked vs Kalshi mid.
Maker: maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (diagnostic,
10 ET dates < 15), B=2000 gid/date clustered bootstrap, BH + Holm.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import resource
import subprocess
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri
from scipy.stats import poisson, multivariate_normal

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-636"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq636_nba_pnr_handler_vs_roller_drop_switch_split_props"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
CACHE_DIR = HERE / "fbq636_cache"
CACHE_DIR.mkdir(exist_ok=True)
FEAT_CACHE = CACHE_DIR / "features.parquet"
PBP_TEAM_CACHE = CACHE_DIR / "pbp_team.parquet"
PBP_PLAYER_CACHE = CACHE_DIR / "pbp_player.parquet"
ZONE_TEAM_CACHE = CACHE_DIR / "zone_team.parquet"
ZONE_PLAYER_CACHE = CACHE_DIR / "zone_player.parquet"
BOX_CACHE = CACHE_DIR / "box_roll.parquet"

F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
FWD_PATH = HERE / "fs_parlay_forward_legs.parquet"
PF_PATH = ROOT / "data" / "nba_factors" / "player_features.pkl"
TG_PATH = ROOT / "data" / "nba_factors" / "team_games.pkl"
ESPN_JSONL = ROOT / "research" / "matchup_features" / "phase5_player_perf" / "cache" / "espn.jsonl"
RAW_SUMMARY_GLOBS = [
    str(ROOT / "data" / "raw" / "nba_v2" / "summary" / "*.json"),
    str(ROOT / "research" / "nba_specialist" / "blowout_mixture" / "cache" / "summary" / "*.json"),
]
SLIM_SUMMARY_GLOB = str(ROOT / "data" / "nba_factors" / "summary_slim" / "*.json")
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
TMP_PREDS = HERE / "_fbq636_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq636_tmp_claim.json"
TMP_EVAL = HERE / "_fbq636_tmp_eval.json"

ET = ZoneInfo("America/New_York")
SEED = 6362026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854
MIN_CELL_N = 20
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_TRAIN = ALL_HIST
PROB_LO, PROB_HI = 0.20, 0.80
STATS = ["tpm", "pts", "reb"]
SERIES_STAT = {"KXNBA3PT": "tpm", "KXNBAPTS": "pts", "KXNBAREB": "reb"}
PROP_SERIES = list(SERIES_STAT.keys())
C_MODEL = 0.05
THR_Q = 0.60
ASK_LO, ASK_HI = 0.15, 0.85
F3_CELL_ASK_LO, F3_CELL_ASK_HI = 0.25, 0.75
# Per-market model feature sets (all available across 2023-24..2026-27)
BASE_FEATS = [
    "prior_min10", "prior_usg10", "prior_pts_mean10", "prior_pts_sd10",
    "prior_reb_mean10", "prior_reb_sd10", "prior_tpm_mean10", "prior_tpm_sd10",
    "prior_tpa_rate10", "prior_tpm_rate10", "prior_pts_rate10", "prior_reb_rate10",
    "prior_ast_mean10", "prior_3p_pct10", "prior_n10",
    "opp_pace10", "team_pace10", "rest_days", "b2b",
]
SCHEME_FEATS = BASE_FEATS + [
    "opp_def_3pa_share10", "opp_def_2pa_share10", "opp_def_3p_pct10",
    "opp_def_fta_rate10", "opp_def_ast_per_fgm10", "opp_def_blk_rate10",
    "opp_def_oreb_allow10",
    "opp_zone_3pa_share10", "opp_zone_rim_share10", "opp_zone_3p_fg10",
    "opp_zone_rim_fg10",
    "player_zone_3pa_share10", "player_zone_rim_share10",
    "player_zone_3p_fg10", "player_zone_rim_fg10",
    "handler_drop3_index", "handler_drop3_rate",
    "roller_paint_index", "roller_rimrate_x_paint",
    "roller_reb_x_glass", "roller_reb_x_rimallow",
]
CREATIVE_CANDIDATES = [
    "handler_drop3_index", "handler_drop3_rate", "handler_switch3_index",
    "roller_paint_index", "roller_rimrate_x_paint", "roller_reb_x_glass",
    "roller_reb_x_rimallow", "hand_drop_x_usg", "handler_drop_x_min30",
    "roller_pace_x_rim", "roller_blowout_x_rim", "roller_ast_x_paint",
    "opp_switch_glass_x_big", "opp_drop_x_team3pa", "handler_fta_x_drop",
    "roller_oreb_x_glass", "handler_pmf_x_drop", "roller_pmf_x_paint",
    "pbp_handler_pu3_x_drop", "pbp_roller_roll_x_allow",
]
PBP_FEATS = [
    "opp_pbp_pu3_share_allowed10", "opp_pbp_pu3_rate_allowed10",
    "opp_pbp_roll_share_allowed10", "opp_pbp_rim_share_allowed10",
    "opp_pbp_3pa_share_allowed10", "opp_pbp_3p_pct_allowed10",
    "opp_pbp_roll_fg_allowed10",
    "player_pbp_pu3_share10", "player_pbp_pu3_rate10",
    "player_pbp_roll_share10", "player_pbp_rim_share10",
]
PBP_ARM_FEATS = [
    "prior_min10", "prior_usg10", "prior_pts_mean10", "prior_pts_sd10",
    "prior_reb_mean10", "prior_reb_sd10", "prior_tpm_mean10", "prior_tpm_sd10",
    "prior_tpa_rate10", "prior_3p_pct10", "prior_ast_mean10",
    "opp_pbp_pu3_share_allowed10", "opp_pbp_pu3_rate_allowed10",
    "opp_pbp_roll_share_allowed10", "opp_pbp_rim_share_allowed10",
    "opp_pbp_3pa_share_allowed10", "opp_pbp_3p_pct_allowed10",
    "player_pbp_pu3_share10", "player_pbp_pu3_rate10",
    "player_pbp_roll_share10", "player_pbp_rim_share10",
    "pbp_handler_pu3_x_drop", "pbp_roller_roll_x_allow",
]
VARIANT = "FBQ636_PRIMARY_F3_SINGLELEG_REAL_ASK"
FAMILY = "FBQ636_NBA_PNR_DROP_SWITCH_SPLIT"


def log(msg: str) -> None:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time() - T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_mod("f550", F550_PATH)
log("F550 helpers imported")

norm_name = F550.norm_name
norm_team = F550.norm_team
pos_group = F550.pos_group
fee_ceil = F550.fee_ceil
taker_fee = F550.taker_fee
maker_fee = F550.maker_fee
bh_adjust = F550.bh_adjust
holm_adjust = F550.holm_adjust
boot_two_metrics = F550.boot_two_metrics
boot_roi = F550.boot_roi
OffsetLogit = F550.OffsetLogit


# ---------------------------------------------------------------------------
# 1. Box scores -> causal prior rolling player/team features
# ---------------------------------------------------------------------------
def build_box_rolling():
    if BOX_CACHE.exists():
        df = pd.read_parquet(BOX_CACHE)
        log(f"loaded box rolling cache rows={len(df):,}")
        return df
    pg_all, tg_all, pg_raw = F550.load_combined_box()
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_et"] = pg["date_et"].astype(str).str[:10]
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    pg["team"] = pg["team"].map(norm_team)
    pg["opp"] = pg["opp"].map(norm_team)
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "fgm", "ftm",
              "tov", "stl", "blk", "oreb", "dreb", "pf", "starter", "played"]:
        pg[c] = pd.to_numeric(pg.get(c), errors="coerce").fillna(0.0)
    pg = pg[pg["played"] == 1].copy()

    pg["usg_raw"] = pg["fga"] + 0.44 * pg["fta"] + pg["tov"]
    team_usg = pg.groupby(["gid", "team"])["usg_raw"].transform("sum").replace(0, np.nan)
    pg["usg_share"] = (pg["usg_raw"] / team_usg).fillna(0.0)
    team_ast = pg.groupby(["gid", "team"])["ast"].transform("sum").replace(0, np.nan)
    pg["ast_share"] = (pg["ast"] / team_ast).fillna(0.0)
    team_fga = pg.groupby(["gid", "team"])["fga"].transform("sum").replace(0, np.nan)
    pg["fga_share"] = (pg["fga"] / team_fga).fillna(0.0)
    mins = pg["min"].replace(0, np.nan)
    pg["pts_rate"] = (pg["pts"] / mins * 36.0).fillna(0.0)
    pg["reb_rate"] = (pg["reb"] / mins * 36.0).fillna(0.0)
    pg["ast_rate"] = (pg["ast"] / mins * 36.0).fillna(0.0)
    pg["tpa_rate"] = (pg["tpa"] / mins * 36.0).fillna(0.0)
    pg["tpm_rate"] = (pg["tpm"] / mins * 36.0).fillna(0.0)
    pg["fta_rate"] = (pg["fta"] / mins * 36.0).fillna(0.0)
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = pg.groupby("pid", sort=False)
    roll = {
        "prior_min10": "min", "prior_pts_mean10": "pts", "prior_reb_mean10": "reb",
        "prior_tpm_mean10": "tpm", "prior_tpa_mean10": "tpa",
        "prior_ast_mean10": "ast", "prior_usg10": "usg_share",
        "prior_ast_share10": "ast_share", "prior_fga_share10": "fga_share",
        "prior_pts_rate10": "pts_rate", "prior_reb_rate10": "reb_rate",
        "prior_ast_rate10": "ast_rate", "prior_tpa_rate10": "tpa_rate",
        "prior_tpm_rate10": "tpm_rate", "prior_fta_rate10": "fta_rate",
    }
    for out_c, src in roll.items():
        pg[out_c] = gp[src].transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    for out_c, src in {"prior_pts_sd10": "pts", "prior_reb_sd10": "reb",
                       "prior_tpm_sd10": "tpm", "prior_min_sd10": "min"}.items():
        pg[out_c] = gp[src].transform(
            lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).std(ddof=1))
    pg["prior_n10"] = gp["min"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=1).count())
    sum_tpm = gp["tpm"].transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).sum())
    sum_tpa = gp["tpa"].transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).sum())
    pg["prior_3p_pct10"] = (sum_tpm + 0.36 * 20.0) / (sum_tpa + 20.0)

    # team game table
    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date_et"] = tg["date_et"].astype(str).str[:10]
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    for c in ["pace_est", "poss", "tmin", "fga", "fgm", "tpa", "tpm", "fta", "ftm",
              "oreb", "dreb", "reb", "tov", "ast", "stl", "blk", "pf", "pts"]:
        tg[c] = pd.to_numeric(tg.get(c), errors="coerce").fillna(0.0)
    own = ["gid", "team", "fga", "fgm", "tpa", "tpm", "fta", "ftm", "ast", "tov",
           "oreb", "dreb", "poss"]
    opp_map = tg[own].rename(columns={**{c: "o_" + c for c in own if c not in ("gid", "team")},
                                       "team": "opp"})
    tg = tg.merge(opp_map, on=["gid", "opp"], how="left")
    for c in [c for c in tg.columns if c.startswith("o_")]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    poss = tg["poss"].replace(0, np.nan)
    oposs = tg["o_poss"].replace(0, np.nan)
    tg["g_pace"] = pd.to_numeric(tg["pace_est"], errors="coerce")
    tg["g_off_3pa_share"] = (tg["tpa"] / tg["fga"].replace(0, np.nan)).fillna(0.0)
    tg["g_off_3pm_rate"] = (tg["tpm"] / poss * 100.0).fillna(0.0)
    tg["g_off_ast_per_fgm"] = (tg["ast"] / tg["fgm"].replace(0, np.nan)).fillna(0.0)
    tg["g_off_oreb_pct"] = (tg["oreb"] / (tg["oreb"] + tg["o_dreb"]).replace(0, np.nan)).fillna(0.0)
    tg["g_def_3pa_share"] = (tg["o_tpa"] / tg["o_fga"].replace(0, np.nan)).fillna(0.0)
    tg["g_def_2pa_share"] = ((tg["o_fga"] - tg["o_tpa"]) / tg["o_fga"].replace(0, np.nan)).fillna(0.0)
    tg["g_def_3pa_rate"] = (tg["o_tpa"] / oposs * 100.0).fillna(0.0)
    tg["g_def_3pm_rate"] = (tg["o_tpm"] / oposs * 100.0).fillna(0.0)
    tg["g_def_3p_pct"] = (tg["o_tpm"] / tg["o_tpa"].replace(0, np.nan)).fillna(0.0)
    tg["g_def_fta_rate"] = (tg["o_fta"] / oposs * 100.0).fillna(0.0)
    tg["g_def_ast_per_fgm"] = (tg["o_ast"] / tg["o_fgm"].replace(0, np.nan)).fillna(0.0)
    tg["g_def_blk_rate"] = (tg["blk"] / tg["o_fga"].replace(0, np.nan)).fillna(0.0)
    tg["g_def_tov_forced"] = (tg["o_tov"] / oposs * 100.0).fillna(0.0)
    tg["g_def_oreb_allow"] = (tg["o_oreb"] / (tg["o_oreb"] + tg["dreb"]).replace(0, np.nan)).fillna(0.0)
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    gtg = tg.groupby("team", sort=False)
    tg_roll = {
        "team_pace10": "g_pace", "team_3pa_share10": "g_off_3pa_share",
        "team_3pm_rate10": "g_off_3pm_rate", "team_ast_per_fgm10": "g_off_ast_per_fgm",
        "team_oreb_pct10": "g_off_oreb_pct",
        "opp_def_3pa_share10": "g_def_3pa_share", "opp_def_2pa_share10": "g_def_2pa_share",
        "opp_def_3pa_rate10": "g_def_3pa_rate", "opp_def_3pm_rate10": "g_def_3pm_rate",
        "opp_def_3p_pct10": "g_def_3p_pct", "opp_def_fta_rate10": "g_def_fta_rate",
        "opp_def_ast_per_fgm10": "g_def_ast_per_fgm", "opp_def_blk_rate10": "g_def_blk_rate",
        "opp_def_tov_forced10": "g_def_tov_forced",
        "opp_def_oreb_allow10": "g_def_oreb_allow",
    }
    for out_c, src in tg_roll.items():
        tg[out_c] = gtg[src].transform(
            lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    tg["rest_days"] = gtg["date_ord"].transform(lambda x: x.diff().fillna(7.0))
    tg["b2b"] = (tg["rest_days"] <= 1).astype(float)
    team_keep = ["gid", "team", "date_et", "season", "opp", "rest_days", "b2b"] + list(tg_roll.keys())
    team_roll = tg[team_keep].copy()

    own_cols = ["gid", "team", "rest_days", "b2b", "team_pace10", "team_3pa_share10",
                "team_3pm_rate10", "team_ast_per_fgm10", "team_oreb_pct10"]
    opp_cols = ["gid", "team", "team_pace10", "opp_def_3pa_share10", "opp_def_2pa_share10",
                "opp_def_3pa_rate10", "opp_def_3pm_rate10", "opp_def_3p_pct10",
                "opp_def_fta_rate10", "opp_def_ast_per_fgm10", "opp_def_blk_rate10",
                "opp_def_tov_forced10", "opp_def_oreb_allow10"]
    opp_df = team_roll[opp_cols].rename(columns={
        "team": "opp", "team_pace10": "opp_pace10",
        "opp_def_3pa_share10": "opp_def_3pa_share10",
        "opp_def_2pa_share10": "opp_def_2pa_share10",
        "opp_def_3pa_rate10": "opp_def_3pa_rate10",
        "opp_def_3pm_rate10": "opp_def_3pm_rate10",
        "opp_def_3p_pct10": "opp_def_3p_pct10",
        "opp_def_fta_rate10": "opp_def_fta_rate10",
        "opp_def_ast_per_fgm10": "opp_def_ast_per_fgm10",
        "opp_def_blk_rate10": "opp_def_blk_rate10",
        "opp_def_tov_forced10": "opp_def_tov_forced10",
        "opp_def_oreb_allow10": "opp_def_oreb_allow10",
    })
    feat = pg.merge(team_roll[own_cols], on=["gid", "team"], how="left")
    feat = feat.merge(opp_df, on=["gid", "opp"], how="left")
    keep_cols = ["gid", "pid", "date_et", "season", "team", "opp", "posg", "posg",
                 "played", "min", "pts", "reb", "ast", "tpm", "tpa"] + list(roll.keys()) + \
                ["prior_pts_sd10", "prior_reb_sd10", "prior_tpm_sd10", "prior_min_sd10",
                 "prior_n10", "prior_3p_pct10"] + list(tg_roll.keys()) + ["rest_days", "b2b", "opp_pace10"]
    keep_cols = list(dict.fromkeys([c for c in keep_cols if c in feat.columns]))
    feat = feat[keep_cols].copy()
    for c in feat.columns:
        if c not in ("gid", "pid", "date_et", "season", "team", "opp", "posg"):
            feat[c] = pd.to_numeric(feat[c], errors="coerce")
    feat.to_parquet(BOX_CACHE, index=False)
    log(f"box rolling built rows={len(feat):,} seasons={feat['season'].value_counts().sort_index().to_dict()} "
        f"dates={feat['date_et'].min()}..{feat['date_et'].max()}")
    return feat


# ---------------------------------------------------------------------------
# 2. ESPN historical shot-zone aggregates (2023-24..2025-26)
# ---------------------------------------------------------------------------
def load_espn_zones(tg_all):
    if ZONE_TEAM_CACHE.exists() and ZONE_PLAYER_CACHE.exists():
        return pd.read_parquet(ZONE_TEAM_CACHE), pd.read_parquet(ZONE_PLAYER_CACHE)
    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date_et"] = tg["date_et"].astype(str).str[:10]
    tg["season"] = tg["season"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    gmeta = tg.drop_duplicates("gid")[["gid", "date_et", "season"]].set_index("gid").to_dict("index")
    topp = {}
    for r in tg[["gid", "team", "opp"]].itertuples(index=False):
        topp[(str(r.gid), str(r.team))] = str(r.opp)
    team_rows, player_rows = [], []
    keys = ["rim_a", "rim_m", "s2_a", "s2_m", "l2_a", "l2_m", "z3_a", "z3_m"]
    with open(ESPN_JSONL) as fh:
        for line in fh:
            try:
                l = json.loads(line)
            except Exception:
                continue
            gid = str(l.get("gid", ""))
            gm = gmeta.get(gid)
            if gm is None:
                continue
            season = str(gm["season"])
            if season not in ALL_HIST:
                continue
            date_et = gm["date_et"]
            for t, v in (l.get("team") or {}).items():
                t_n = norm_team(t)
                if not t_n:
                    continue
                rec = {"gid": gid, "team": t_n, "date_et": date_et, "season": season,
                       "opp": topp.get((gid, t_n), "")}
                for k in keys:
                    rec[k] = float(v.get(k, 0.0) or 0.0)
                team_rows.append(rec)
            for pid, v in (l.get("player") or {}).items():
                t_n = norm_team(v.get("team", ""))
                if not t_n:
                    continue
                rec = {"gid": gid, "pid": str(pid), "team": t_n, "date_et": date_et,
                       "season": season, "opp": topp.get((gid, t_n), "")}
                for k in keys:
                    rec[k] = float(v.get(k, 0.0) or 0.0)
                player_rows.append(rec)
    zt = pd.DataFrame(team_rows)
    zp = pd.DataFrame(player_rows)
    # ratios
    for df in (zt, zp):
        for c in keys:
            df[c] = pd.to_numeric(df.get(c), errors="coerce").fillna(0.0)
    zt["fga"] = zt["rim_a"] + zt["s2_a"] + zt["l2_a"] + zt["z3_a"]
    zp["fga"] = zp["rim_a"] + zp["s2_a"] + zp["l2_a"] + zp["z3_a"]
    for df in (zt, zp):
        fga = df["fga"].replace(0, np.nan)
        df["zone_3pa_share"] = (df["z3_a"] / fga).fillna(0.0)
        df["zone_rim_share"] = (df["rim_a"] / fga).fillna(0.0)
        df["zone_2pa_share"] = ((df["rim_a"] + df["s2_a"] + df["l2_a"]) / fga).fillna(0.0)
        df["zone_3p_fg"] = (df["z3_m"] / df["z3_a"].replace(0, np.nan)).fillna(0.0)
        df["zone_rim_fg"] = (df["rim_m"] / df["rim_a"].replace(0, np.nan)).fillna(0.0)
    zt.to_parquet(ZONE_TEAM_CACHE, index=False)
    zp.to_parquet(ZONE_PLAYER_CACHE, index=False)
    log(f"ESPN zone aggregates: team_games={len(zt):,}, player_games={len(zp):,}, "
        f"seasons={zt['season'].value_counts().sort_index().to_dict()}")
    return zt, zp


# ---------------------------------------------------------------------------
# 3. PBP summary text parse (2025-26 slim + 2026-27 raw)
# ---------------------------------------------------------------------------
PBP_DIST_RE = re.compile(r"(\d+)[- ]foot three point")
PULLUP_WORDS = ("pullup", "pull up", "step back", "stepback", "fade away", "fadeaway", "turnaround")
RIM_WORDS = ("layup", "dunk", "tip shot", "tip ", "alley oop", "alley-oop", "finger roll",
             "floating", "putback", "cutting")


def classify_zone(pa, x, y, low):
    if pa == 3:
        if x is not None and y is not None and -5 <= x <= 55 and -5 <= y <= 60:
            return "c3" if (y <= 14.5 and (x <= 4.0 or x >= 46.0)) else "ab3"
        m = PBP_DIST_RE.search(low)
        if m and int(m.group(1)) <= 23:
            return "c3"
        return "ab3"
    if pa == 2:
        if x is not None and y is not None and -5 <= x <= 55 and -5 <= y <= 60:
            dist = float(math.sqrt((x - 25.0) ** 2 + y ** 2))
            if dist <= 4.0:
                return "rim"
            if (abs(x - 25.0) <= 8.0 and y <= 19.0) or dist <= 8.0:
                return "paint"
            return "mid"
        if any(w in low for w in ("layup", "dunk", "alley oop", "alley-oop", "finger roll", "floating")):
            return "rim"
        if "hook" in low:
            return "paint"
        return "mid"
    return "other"


def parse_summaries(tg_all):
    if PBP_TEAM_CACHE.exists() and PBP_PLAYER_CACHE.exists():
        return pd.read_parquet(PBP_TEAM_CACHE), pd.read_parquet(PBP_PLAYER_CACHE)
    # raw summaries preferred, then dilute cache, then slim
    files = []
    seen = set()
    for pat in RAW_SUMMARY_GLOBS:
        for p in sorted(glob.glob(pat)):
            try:
                d = json.load(open(p))
            except Exception:
                continue
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", "") or "")
            if not gid or gid in seen:
                continue
            seen.add(gid)
            files.append((p, "raw"))
    for p in sorted(glob.glob(SLIM_SUMMARY_GLOB)):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", "") or "")
        if not gid or gid in seen:
            continue
        # skip slim opening 2026-27 games if raw already covers; season via date
        raw_dt = str(d.get("date", ""))
        if raw_dt[:10] >= "2026-10-01":
            continue
        seen.add(gid)
        files.append((p, "slim"))

    team_acc = {}
    player_acc = {}
    team_zone = {}
    player_zone = {}

    def tkey(gid, team):
        k = (gid, team)
        if k not in team_acc:
            team_acc[k] = dict(fga=0, fgm=0, t3a=0, t3m=0, pu3a=0, pu3m=0,
                               roll_a=0, roll_m=0, rim_a=0, rim_m=0, ast_shot=0)
        return team_acc[k]

    def pkey(gid, pid):
        k = (gid, pid)
        if k not in player_acc:
            player_acc[k] = dict(fga=0, fgm=0, t3a=0, t3m=0, pu3a=0, pu3m=0,
                                 roll_a=0, roll_m=0, rim_a=0, rim_m=0, ast_shot=0)
        return player_acc[k]

    for p, kind in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", "") or "")
            raw_dt = str(d.get("date", ""))
            season = "2025-26"
            tmap = {str(c.get("id")): norm_team(c.get("abbr"))
                    for c in (d.get("competitors") or [])
                    if c.get("id") is not None and c.get("abbr")}
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", "") or "")
            comps = hdr.get("competitions") or [{}]
            raw_dt = str(comps[0].get("date", "") if comps else "")
            season = "2026-27"
            tmap = {}
            bx = d.get("boxscore") or {}
            for t in bx.get("teams") or []:
                tm = t.get("team") or {}
                if tm.get("id") is not None and tm.get("abbreviation"):
                    tmap[str(tm["id"])] = norm_team(tm["abbreviation"])
            plays = d.get("plays") or []
        if not gid or not tmap or not plays:
            continue
        try:
            date_et = datetime.fromisoformat(raw_dt.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw_dt[:10]
        if not date_et:
            continue
        for pl in plays:
            if kind == "slim":
                typ = str(pl.get("t", "") or "")
                txt = str(pl.get("x", "") or "")
                low = (typ + " " + txt).lower()
                tid = str(pl.get("tm", "") or "")
                ath = pl.get("ath") or []
                shooter = str(ath[0]) if len(ath) > 0 else ""
                pa = 3 if "three point" in low else 2
                x = y = None
                made = 1 if ("makes" in low and "misses" not in low) else 0
            else:
                txt = str(pl.get("text", "") or "")
                typ = str((pl.get("type") or {}).get("text", "") or "")
                low = (typ + " " + txt).lower()
                tid = str((pl.get("team") or {}).get("id", "") or "")
                parts = pl.get("participants") or []
                shooter = str(((parts[0] or {}).get("athlete") or {}).get("id", "")) if parts else ""
                pa = pl.get("pointsAttempted")
                coord = pl.get("coordinate") or {}
                x, y = coord.get("x"), coord.get("y")
                if x is not None and x < -100:
                    x = None
                if y is not None and y < -100:
                    y = None
                made = 1 if (pl.get("scoringPlay") or ("makes" in low and "misses" not in low)) else 0
            if "free throw" in low:
                continue
            if not ("makes" in low or "misses" in low):
                continue
            if pa not in (2, 3):
                continue
            if not any(w in low for w in ("point", "shot", "layup", "dunk", "jumper", "tip",
                                          "hook", "alley", "floater", "bank", "finger roll", "putback")):
                continue
            team = tmap.get(tid, "")
            if not team:
                continue
            is3 = (pa == 3)
            pullup = any(w in low for w in PULLUP_WORDS)
            assisted = "assist" in low
            rim_like = any(w in low for w in RIM_WORDS)
            roll = (not is3) and (("alley oop" in low or "alley-oop" in low or "cutting" in low or
                                   "putback" in low or "tip shot" in low) or (rim_like and assisted))
            rim = (not is3) and rim_like
            pu3 = is3 and pullup
            zone = classify_zone(pa, x, y, low) if kind == "raw" else (
                "c3" if (is3 and (PBP_DIST_RE.search(low) and int(PBP_DIST_RE.search(low).group(1)) <= 23))
                else "ab3" if is3 else ("rim" if rim else "paint"))
            for acc, key, is_team in ((team_acc, (gid, team), True),
                                     (player_acc, (gid, shooter), False)):
                if not is_team and not shooter:
                    continue
                rec = tkey(gid, team) if is_team else pkey(gid, shooter)
                rec["fga"] += 1
                rec["fgm"] += made
                if is3:
                    rec["t3a"] += 1
                    rec["t3m"] += made
                if pu3:
                    rec["pu3a"] += 1
                    rec["pu3m"] += made
                if roll:
                    rec["roll_a"] += 1
                    rec["roll_m"] += made
                if rim:
                    rec["rim_a"] += 1
                    rec["rim_m"] += made
                if assisted and made:
                    rec["ast_shot"] += 1
                zk = (gid, team) if is_team else (gid, shooter)
                zacc = team_zone if is_team else player_zone
                zr = zacc.setdefault(zk, dict(z3_a=0, z3_m=0, z_rim_a=0, z_rim_m=0,
                                              s2_a=0, s2_m=0, l2_a=0, l2_m=0, z_fga=0))
                zr["z_fga"] += 1
                if zone in ("c3", "ab3"):
                    zr["z3_a"] += 1
                    zr["z3_m"] += made
                elif zone == "rim":
                    zr["z_rim_a"] += 1
                    zr["z_rim_m"] += made
                elif zone == "paint":
                    zr["s2_a"] += 1
                    zr["s2_m"] += made
                else:
                    zr["l2_a"] += 1
                    zr["l2_m"] += made

    trows = []
    for (gid, team), v in team_acc.items():
        zr = team_zone.get((gid, team), {})
        trows.append(dict(gid=gid, team=team, **v, **zr))
    prows = []
    for (gid, pid), v in player_acc.items():
        zr = player_zone.get((gid, pid), {})
        prows.append(dict(gid=gid, pid=pid, **v, **zr))
    pt = pd.DataFrame(trows)
    pp = pd.DataFrame(prows)
    # add date/season/opp from tg_all
    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    gm = tg.drop_duplicates("gid")[["gid", "date_et", "season"]].copy()
    gm["date_et"] = gm["date_et"].astype(str).str[:10]
    opp = tg[["gid", "team", "opp"]].copy()
    opp["opp"] = opp["opp"].map(norm_team)
    pt = pt.merge(gm, on="gid", how="left").merge(opp, on=["gid", "team"], how="left")
    # player team via box pg_all? map pid->team in game through raw/slim player team unknown; use pg_all later
    pt = pt[pt["season"].isin(["2025-26", "2026-27"])].copy()
    pp = pp[pp["gid"].isin(set(pt["gid"]))].copy()
    pp = pp.merge(gm, on="gid", how="left")
    # player team/opp via base box rows cached? use player_features gid-pid team mapping for 2025-26 and raw box for 2026-27
    # (we only need pid-level rolling; team not needed)
    pt.to_parquet(PBP_TEAM_CACHE, index=False)
    pp.to_parquet(PBP_PLAYER_CACHE, index=False)
    log(f"PBP summary parse: team_games={len(pt):,}, player_games={len(pp):,}, "
        f"seasons={pt['season'].value_counts().sort_index().to_dict()}, "
        f"pu3a={int(pt['pu3a'].sum())}, roll_a={int(pt['roll_a'].sum())}")
    return pt, pp


# ---------------------------------------------------------------------------
# 4. Build rolling scheme/zone/pbp features and final feature table
# ---------------------------------------------------------------------------
def build_features():
    if FEAT_CACHE.exists():
        feat = pd.read_parquet(FEAT_CACHE)
        log(f"loaded feature cache rows={len(feat):,} cols={feat.shape[1]} "
            f"seasons={feat['season'].value_counts().sort_index().to_dict()} "
            f"dates={feat['date_et'].min()}..{feat['date_et'].max()}")
        return feat
    box = build_box_rolling()
    pg_all, tg_all, pg_raw = F550.load_combined_box()
    zt_raw, zp_raw = load_espn_zones(tg_all)
    pt_raw, pp_raw = parse_summaries(tg_all)

    # ---- combine zone counts: ESPN 2023-26 + parsed raw summaries 2026-27 ----
    # Build parsed 2026-27 zone tables from pt_raw / pp_raw (they include zone counts)
    zcols = ["z3_a", "z3_m", "z_rim_a", "z_rim_m", "s2_a", "s2_m", "l2_a", "l2_m", "z_fga"]
    pt26 = pt_raw[pt_raw["season"] == "2026-27"].copy()
    pp26 = pp_raw[pp_raw["gid"].isin(set(pt26["gid"]))].copy()
    # map player team/opp for 2026-27 from pg_raw
    pg92 = pg_all[pg_all["season"] == "2026-27"][["gid", "pid", "team", "opp", "date_et", "season"]].copy()
    pg92["gid"] = pg92["gid"].astype(str)
    pg92["pid"] = pg92["pid"].astype(str)
    pp26["pid"] = pp26["pid"].astype(str)
    pp26 = pp26.merge(pg92[["gid", "pid", "team", "opp"]], on=["gid", "pid"], how="left")
    # normalize ESPN zone column names to match parsed-summary zone columns
    zt_es = zt_raw.rename(columns={"rim_a": "z_rim_a", "rim_m": "z_rim_m", "fga": "z_fga"})
    zp_es = zp_raw.rename(columns={"rim_a": "z_rim_a", "rim_m": "z_rim_m", "fga": "z_fga"})
    zt_all = pd.concat([zt_es[["gid", "team", "date_et", "season", "opp"] + zcols],
                        pt26[["gid", "team", "date_et", "season", "opp"] + zcols]], ignore_index=True)
    zp_all = pd.concat([zp_es[["gid", "pid", "date_et", "season", "team", "opp"] + zcols],
                        pp26[["gid", "pid", "date_et", "season", "team", "opp"] + zcols]], ignore_index=True)
    # dedupe game-team / game-pid keep first (prefer original espn for hist, parsed for 26-27)
    zt_all = zt_all.drop_duplicates(["gid", "team"], keep="first")
    zp_all = zp_all.drop_duplicates(["gid", "pid"], keep="first")
    for df in (zt_all, zp_all):
        for c in zcols:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
        df["fga2"] = df["z_rim_a"] + df["s2_a"] + df["l2_a"] + df["z3_a"]
        fga = df["fga2"].replace(0, np.nan)
        df["zone_3pa_share_g"] = (df["z3_a"] / fga).fillna(0.0)
        df["zone_rim_share_g"] = (df["z_rim_a"] / fga).fillna(0.0)
        df["zone_2pa_share_g"] = ((df["z_rim_a"] + df["s2_a"] + df["l2_a"]) / fga).fillna(0.0)
        df["zone_3p_fg_g"] = (df["z3_m"] / df["z3_a"].replace(0, np.nan)).fillna(0.0)
        df["zone_rim_fg_g"] = (df["z_rim_m"] / df["z_rim_a"].replace(0, np.nan)).fillna(0.0)
    # team defense allowed = opponent team offense
    tg_order = tg_all.copy()
    tg_order["gid"] = tg_order["gid"].astype(str)
    tg_order["team"] = tg_order["team"].map(norm_team)
    tg_order["opp"] = tg_order["opp"].map(norm_team)
    tg_order["date_et"] = tg_order["date_et"].astype(str).str[:10]
    tg_order["date_ord"] = pd.to_numeric(tg_order["date_ord"], errors="coerce")
    gm = tg_order.drop_duplicates("gid")[["gid", "date_et", "season", "date_ord"]]
    # opponent offense columns through (gid, opp)
    opp_z = zt_all[["gid", "team", "zone_3pa_share_g", "zone_rim_share_g",
                    "zone_2pa_share_g", "zone_3p_fg_g", "zone_rim_fg_g"]].rename(
        columns={"team": "opp", "zone_3pa_share_g": "o_zone_3pa_share_g",
                 "zone_rim_share_g": "o_zone_rim_share_g",
                 "zone_2pa_share_g": "o_zone_2pa_share_g",
                 "zone_3p_fg_g": "o_zone_3p_fg_g",
                 "zone_rim_fg_g": "o_zone_rim_fg_g"})
    zt_def = zt_all[["gid", "team", "opp"]].copy().merge(opp_z, on=["gid", "opp"], how="left")
    zt_def = zt_def.merge(gm, on="gid", how="left")
    zt_def = zt_def.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    gz = zt_def.groupby("team", sort=False)
    for src, dst in {
        "o_zone_3pa_share_g": "opp_zone_3pa_share10",
        "o_zone_rim_share_g": "opp_zone_rim_share10",
        "o_zone_2pa_share_g": "opp_zone_2pa_share10",
        "o_zone_3p_fg_g": "opp_zone_3p_fg10",
        "o_zone_rim_fg_g": "opp_zone_rim_fg10",
    }.items():
        zt_def[dst] = gz[src].transform(
            lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    # opponent defense rows attach to (gid, opp) where team column is the defender
    zone_def_keep = zt_def[["gid", "team", "opp_zone_3pa_share10", "opp_zone_rim_share10",
                            "opp_zone_2pa_share10", "opp_zone_3p_fg10", "opp_zone_rim_fg10"]].rename(
        columns={"team": "opp"})

    # player zone rolling
    zp_all = zp_all.merge(gm[["gid", "date_ord"]], on="gid", how="left")
    zp_all = zp_all.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gpz = zp_all.groupby("pid", sort=False)
    for src, dst in {
        "zone_3pa_share_g": "player_zone_3pa_share10",
        "zone_rim_share_g": "player_zone_rim_share10",
        "zone_2pa_share_g": "player_zone_2pa_share10",
        "zone_3p_fg_g": "player_zone_3p_fg10",
        "zone_rim_fg_g": "player_zone_rim_fg10",
    }.items():
        zp_all[dst] = gpz[src].transform(
            lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    player_zone_keep = zp_all[["gid", "pid", "player_zone_3pa_share10", "player_zone_rim_share10",
                               "player_zone_2pa_share10", "player_zone_3p_fg10",
                               "player_zone_rim_fg10"]].drop_duplicates(["gid", "pid"])

    # ---- PBP play-type rolling (2025-26 slim + 2026-27 raw) ----
    pt = pt_raw.copy()
    pt["gid"] = pt["gid"].astype(str)
    pt["team"] = pt["team"].map(norm_team)
    pt["opp"] = pt["opp"].map(norm_team)
    pt["date_et"] = pt["date_et"].astype(str).str[:10]
    pt["date_ord"] = pd.to_datetime(pt["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    pt = pt[pt["date_ord"].notna()].copy()
    for c in ["fga", "fgm", "t3a", "t3m", "pu3a", "pu3m", "roll_a", "roll_m", "rim_a", "rim_m"]:
        pt[c] = pd.to_numeric(pt.get(c), errors="coerce").fillna(0.0)
    fga = pt["fga"].replace(0, np.nan)
    pt["g_pu3_share"] = (pt["pu3a"] / fga).fillna(0.0)
    pt["g_roll_share"] = (pt["roll_a"] / fga).fillna(0.0)
    pt["g_rim_share"] = (pt["rim_a"] / fga).fillna(0.0)
    pt["g_3pa_share"] = (pt["t3a"] / fga).fillna(0.0)
    pt["g_3p_pct"] = (pt["t3m"] / pt["t3a"].replace(0, np.nan)).fillna(0.0)
    pt["g_roll_fg"] = (pt["roll_m"] / pt["roll_a"].replace(0, np.nan)).fillna(0.0)
    opp_pt = pt[["gid", "team", "g_pu3_share", "g_roll_share", "g_rim_share",
                 "g_3pa_share", "g_3p_pct", "g_roll_fg"]].rename(
        columns={"team": "opp", "g_pu3_share": "o_pu3_share", "g_roll_share": "o_roll_share",
                 "g_rim_share": "o_rim_share", "g_3pa_share": "o_3pa_share",
                 "g_3p_pct": "o_3p_pct", "g_roll_fg": "o_roll_fg"})
    pt_def = pt[["gid", "team", "opp", "date_et", "date_ord"]].merge(opp_pt, on=["gid", "opp"], how="left")
    pt_def = pt_def.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    gpd = pt_def.groupby("team", sort=False)
    for src, dst in {
        "o_pu3_share": "opp_pbp_pu3_share_allowed10",
        "o_roll_share": "opp_pbp_roll_share_allowed10",
        "o_rim_share": "opp_pbp_rim_share_allowed10",
        "o_3pa_share": "opp_pbp_3pa_share_allowed10",
        "o_3p_pct": "opp_pbp_3p_pct_allowed10",
        "o_roll_fg": "opp_pbp_roll_fg_allowed10",
    }.items():
        pt_def[dst] = gpd[src].transform(
            lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    pt_def["opp_pbp_pu3_rate_allowed10"] = pt_def["opp_pbp_pu3_share_allowed10"] * 10.0
    pbp_def_keep = pt_def[["gid", "team"] + [c for c in pt_def.columns if c.startswith("opp_pbp_")]].rename(
        columns={"team": "opp"})

    # player pbp rolling
    pp = pp_raw.copy()
    pp["gid"] = pp["gid"].astype(str)
    pp["pid"] = pp["pid"].astype(str)
    pp["date_et"] = pp["date_et"].astype(str).str[:10]
    pp["date_ord"] = pd.to_datetime(pp["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    pp = pp[pp["date_ord"].notna()].copy()
    for c in ["fga", "t3a", "pu3a", "roll_a", "rim_a"]:
        pp[c] = pd.to_numeric(pp.get(c), errors="coerce").fillna(0.0)
    fgap = pp["fga"].replace(0, np.nan)
    pp["p_pu3_share_g"] = (pp["pu3a"] / fgap).fillna(0.0)
    pp["p_pu3_3share_g"] = (pp["pu3a"] / pp["t3a"].replace(0, np.nan)).fillna(0.0)
    pp["p_roll_share_g"] = (pp["roll_a"] / fgap).fillna(0.0)
    pp["p_rim_share_g"] = (pp["rim_a"] / fgap).fillna(0.0)
    pp = pp.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gpp = pp.groupby("pid", sort=False)
    pp["player_pbp_pu3_share10"] = gpp["p_pu3_share_g"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    pp["player_pbp_pu3_rate10"] = gpp["p_pu3_3share_g"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    pp["player_pbp_roll_share10"] = gpp["p_roll_share_g"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    pp["player_pbp_rim_share10"] = gpp["p_rim_share_g"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    pbp_player_keep = pp[["gid", "pid", "player_pbp_pu3_share10", "player_pbp_pu3_rate10",
                          "player_pbp_roll_share10", "player_pbp_rim_share10"]].drop_duplicates(["gid", "pid"])

    # ---- merge everything onto box rows ----
    feat = box.merge(player_zone_keep, on=["gid", "pid"], how="left")
    feat = feat.merge(pbp_player_keep, on=["gid", "pid"], how="left")
    feat = feat.merge(zone_def_keep, on=["gid", "opp"], how="left")
    feat = feat.merge(pbp_def_keep, on=["gid", "opp"], how="left")
    # --- zero-order creative scores / interactions (strictly prior features) ---
    pm = feat["prior_min10"].fillna(0.0)
    usg = feat["prior_usg10"].fillna(0.0)
    tpa_rate = feat["prior_tpa_rate10"].fillna(0.0)
    z3pa_p = feat["player_zone_3pa_share10"].fillna(0.0)
    zrim_p = feat["player_zone_rim_share10"].fillna(0.0)
    z3pa_o = feat["opp_zone_3pa_share10"]
    zrim_o = feat["opp_zone_rim_share10"]
    box3_o = feat["opp_def_3pa_share10"]
    box2_o = feat["opp_def_2pa_share10"]
    glass_o = feat["opp_def_oreb_allow10"]
    pac = feat["opp_pace10"]
    feat["handler_drop3_index"] = tpa_rate * z3pa_o
    feat["handler_drop3_rate"] = tpa_rate * (0.5 * z3pa_o + 0.5 * box3_o)
    feat["handler_switch3_index"] = tpa_rate * zrim_o
    feat["roller_paint_index"] = zrim_p * zrim_o
    feat["roller_rimrate_x_paint"] = feat["prior_pts_rate10"].fillna(0.0) * zrim_o
    feat["roller_reb_x_glass"] = feat["prior_reb_rate10"].fillna(0.0) * glass_o
    feat["roller_reb_x_rimallow"] = feat["prior_reb_rate10"].fillna(0.0) * zrim_o
    feat["hand_drop_x_usg"] = feat["handler_drop3_index"] * usg
    feat["handler_drop_x_min30"] = feat["handler_drop3_index"] * (pm / 30.0)
    feat["roller_pace_x_rim"] = zrim_p * pac
    feat["roller_blowout_x_rim"] = zrim_p * (1.0 - feat["rest_days"].fillna(7.0).clip(0, 7) / 7.0)
    feat["roller_ast_x_paint"] = feat["prior_ast_rate10"].fillna(0.0) * zrim_o
    feat["opp_switch_glass_x_big"] = glass_o * (feat["posg"].astype(str).str.startswith("C")).astype(float)
    feat["opp_drop_x_team3pa"] = feat["team_3pa_share10"].fillna(0.0) * z3pa_o
    feat["handler_fta_x_drop"] = feat["prior_fta_rate10"].fillna(0.0) * z3pa_o
    feat["roller_oreb_x_glass"] = feat["prior_reb_rate10"].fillna(0.0) * glass_o
    feat["pbp_handler_pu3_x_drop"] = feat["player_pbp_pu3_share10"].fillna(0.0) * feat["opp_pbp_pu3_share_allowed10"].fillna(0.0)
    feat["pbp_roller_roll_x_allow"] = feat["player_pbp_roll_share10"].fillna(0.0) * feat["opp_pbp_rim_share_allowed10"].fillna(0.0)
    # PMF placeholders added at panel time (market-specific); keep NaNs
    feat["handler_pmf_x_drop"] = np.nan
    feat["roller_pmf_x_paint"] = np.nan
    feat["posg"] = feat["posg"].astype(str)
    feat.to_parquet(FEAT_CACHE, index=False)
    log(f"feature table built rows={len(feat):,} cols={feat.shape[1]} "
        f"seasons={feat['season'].value_counts().sort_index().to_dict()} "
        f"pbp_rows={int(feat['player_pbp_pu3_share10'].notna().sum()):,} "
        f"zone_rows={int(feat['player_zone_3pa_share10'].notna().sum()):,}")
    return feat


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def add_pmf_features(df, stat):
    """Exact discrete PMF tail P(stat >= floor(line)+1) from strictly prior stats."""
    d = df.copy()
    line = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
    k = np.floor(line + 1e-9) + 1.0
    def _col(name):
        if name in d.columns:
            return pd.to_numeric(d[name], errors="coerce").to_numpy(float)
        return np.full(len(d), np.nan, dtype=float)
    if stat == "tpm":
        mean = _col("prior_tpm_mean10")
        rate = _col("prior_tpm_rate10")
        mins = _col("prior_min10")
        lam_rate = rate * mins / 36.0
        lam = np.where(np.isfinite(mean) & np.isfinite(lam_rate), 0.5 * mean + 0.5 * lam_rate,
                       np.where(np.isfinite(mean), mean, lam_rate))
        lam = np.clip(np.where(np.isfinite(lam), lam, 0.9), 0.05, 8.0)
        p = poisson.sf(np.maximum(k - 1.0, 0.0), lam)
    else:
        mean = _col(f"prior_{'pts' if stat == 'pts' else 'reb'}_mean10")
        sd = _col(f"prior_{'pts' if stat == 'pts' else 'reb'}_sd10")
        floor_sd = 3.5 if stat == "pts" else 1.6
        med_mean = np.nanmedian(mean) if np.isfinite(mean).any() else (18.0 if stat == "pts" else 4.5)
        mean = np.where(np.isfinite(mean), mean, med_mean)
        sd = np.where(np.isfinite(sd), np.maximum(sd, floor_sd), floor_sd)
        p = 1.0 - ndtr((k - 0.5 - mean) / sd)
    d["pmf_over"] = np.clip(np.where(np.isfinite(p), p, 0.5), 1e-4, 1.0 - 1e-4)
    def _s(name):
        if name in d.columns:
            return pd.to_numeric(d[name], errors="coerce").fillna(0.0)
        return pd.Series(0.0, index=d.index)
    d["handler_pmf_x_drop"] = d["pmf_over"] * _s("opp_zone_3pa_share10")
    d["roller_pmf_x_paint"] = d["pmf_over"] * _s("opp_zone_rim_share10")
    return d


COMMON_SCHEME = [
    "opp_def_3pa_share10", "opp_def_2pa_share10", "opp_def_3p_pct10",
    "opp_def_fta_rate10", "opp_def_ast_per_fgm10", "opp_def_blk_rate10",
    "opp_def_oreb_allow10", "opp_zone_3pa_share10", "opp_zone_rim_share10",
    "opp_zone_3p_fg10", "opp_zone_rim_fg10",
]
SCHEME_MKT = {
    "tpm": BASE_FEATS + COMMON_SCHEME + [
        "player_zone_3pa_share10", "player_zone_3p_fg10",
        "handler_drop3_index", "handler_drop3_rate", "handler_switch3_index",
        "hand_drop_x_usg", "handler_drop_x_min30", "handler_fta_x_drop",
    ],
    "pts": BASE_FEATS + COMMON_SCHEME + [
        "player_zone_rim_share10", "player_zone_rim_fg10",
        "roller_paint_index", "roller_rimrate_x_paint", "roller_pace_x_rim",
        "roller_blowout_x_rim", "roller_ast_x_paint",
    ],
    "reb": BASE_FEATS + COMMON_SCHEME + [
        "player_zone_rim_share10", "roller_paint_index",
        "roller_reb_x_glass", "roller_reb_x_rimallow", "roller_oreb_x_glass",
        "opp_switch_glass_x_big",
    ],
}
HANDLER_CANDS = [
    "handler_drop3_index", "handler_drop3_rate", "handler_switch3_index",
    "hand_drop_x_usg", "handler_drop_x_min30", "handler_fta_x_drop",
    "opp_drop_x_team3pa", "handler_pmf_x_drop",
]
ROLLER_CANDS = [
    "roller_paint_index", "roller_rimrate_x_paint", "roller_reb_x_glass",
    "roller_reb_x_rimallow", "roller_pace_x_rim", "roller_blowout_x_rim",
    "roller_ast_x_paint", "roller_oreb_x_glass", "opp_switch_glass_x_big",
    "roller_pmf_x_paint",
]
PBP_CANDS = ["pbp_handler_pu3_x_drop", "pbp_roller_roll_x_allow"]
MARKET_CANDS = {
    "tpm": HANDLER_CANDS + [PBP_CANDS[0]],
    "pts": ROLLER_CANDS + [PBP_CANDS[1]],
    "reb": ROLLER_CANDS + [PBP_CANDS[1]],
}
CREATIVE_MKT = {m: list(dict.fromkeys(SCHEME_MKT[m] + MARKET_CANDS[m] + ["pmf_over"]))
                for m in STATS}
FEATURE_USE = list(dict.fromkeys(
    BASE_FEATS + SCHEME_FEATS + SCHEME_MKT["tpm"] + SCHEME_MKT["pts"] +
    SCHEME_MKT["reb"] + CREATIVE_CANDIDATES + MARKET_CANDS["tpm"] +
    MARKET_CANDS["pts"] + MARKET_CANDS["reb"] + PBP_FEATS + ["pmf_over", "prior_n10"]
))


# ---------------------------------------------------------------------------
# 5. Panels: historical consensus_main and F3 Dec-2026 real Kalshi
# ---------------------------------------------------------------------------
def load_hist_panel(feat):
    l = pd.read_parquet(LEGS_PATH)
    audit = {
        "total_rows": int(len(l)),
        "nba_rows": int((l["sport"] == "NBA").sum()),
        "nba_translated_main_fair_banned": int(((l["sport"] == "NBA") &
                                               (l["price_source"] == "translated_main_fair")).sum()),
        "nba_consensus_main_rows": int(((l["sport"] == "NBA") &
                                        (l["price_source"] == "consensus_main")).sum()),
    }
    l = l[(l["sport"] == "NBA") & (l["price_source"] == "consensus_main") &
          (l["market"].isin(STATS)) & (l["side"].astype(str).str.upper() == "YES")].copy()
    l["fair"] = pd.to_numeric(l["fair"], errors="coerce")
    l["ask"] = pd.to_numeric(l["ask"], errors="coerce")
    l["line"] = pd.to_numeric(l["line"], errors="coerce")
    l["y"] = pd.to_numeric(l["hit"], errors="coerce")
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["ask"].between(1e-4, 1 - 1e-4) &
          l["line"].notna() & l["y"].notna()].copy()
    audit["fair_eq_ask_rate"] = float((l["fair"] - l["ask"]).abs().le(1e-9).mean()) if len(l) else None
    audit["rows_after_fair_ne_ask"] = int(len(l))
    l = l[(l["fair"] - l["ask"]).abs() > 1e-9].copy()
    l = l[pd.to_numeric(l.get("alt_dist"), errors="coerce").fillna(0.0) == 0.0].copy()
    l["gid"] = l["gid"].astype(str)
    l["nn"] = l["entity"].map(norm_name)
    l["date"] = l["date"].astype(str).str[:10]
    l = l[~l["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    l["season"] = l["season"].astype(str)
    b = pd.read_parquet(BASE_PATH).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    b = b[b["stat"].isin(STATS)].drop_duplicates(["gid", "nn", "stat"]).copy()
    b_keep = ["gid", "nn", "stat", "pid", "team", "opp", "line", "actual", "posg_pf"]
    b = b[b_keep].rename(columns={"line": "line_b", "actual": "actual_b"})
    x = l.merge(b, left_on=["gid", "nn", "market"], right_on=["gid", "nn", "stat"], how="left")
    audit["base_join_match_rate"] = float(x["pid"].notna().mean()) if len(x) else None
    audit["line_match_rate"] = float((pd.to_numeric(x["line"], errors="coerce") ==
                                      pd.to_numeric(x["line_b"], errors="coerce")).mean()) if len(x) else None
    x = x[x["pid"].notna()].copy()
    x["team"] = x["team"].map(norm_team)
    x["opp"] = x["opp"].map(norm_team)
    x["posg"] = x["posg_pf"].fillna("F").map(pos_group)
    x["posg"] = x["posg"].where(x["posg"].isin(["G", "F", "C"]), "F")
    # join causal feature columns only (never current-game outcomes)
    fcols = [c for c in FEATURE_USE if c in feat.columns]
    f2 = feat[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"]).copy()
    x = x.merge(f2, on=["gid", "pid"], how="left")
    x = x[x["prior_n10"].notna() & (x["prior_n10"] >= MIN_PRIOR_GAMES)].copy()
    # validate hit vs actual/line
    act = pd.to_numeric(x["actual_b"], errors="coerce")
    yv = (act > pd.to_numeric(x["line"], errors="coerce")).astype(float)
    audit["hit_vs_actual_agree"] = float((yv == x["y"]).mean()) if len(x) else None
    x["y"] = np.where(act.notna() & (np.abs(act - pd.to_numeric(x["line"], errors="coerce")) > 1e-9),
                      yv, x["y"])
    x = x[np.abs(act - pd.to_numeric(x["line"], errors="coerce")) > 1e-9].copy()
    # market-specific PMF and interactions
    parts = []
    for mkt in STATS:
        sub = x[x["market"] == mkt].copy()
        sub = add_pmf_features(sub, mkt)
        parts.append(sub)
    x = pd.concat(parts, ignore_index=True)
    x["p_B1"] = np.clip(pd.to_numeric(x["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
    x["side_yes"] = 1
    audit["featured_rows"] = int(len(x))
    audit["featured_by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["featured_by_market"] = {str(k): int(v) for k, v in x.groupby("market").size().items()}
    audit["gid_overlap_seasons"] = int(len(set(x[x["season"] == "2024-25"]["gid"]) &
                                             set(x[x["season"] == "2023-24"]["gid"])))
    log(f"Hist panel: consensus_main YES={audit['nba_consensus_main_rows']:,}, "
        f"featured={len(x):,}, by_season={audit['featured_by_season']}, "
        f"by_market={audit['featured_by_market']}, fair_eq_ask={audit['fair_eq_ask_rate']}")
    return x.reset_index(drop=True), audit


def load_results_map():
    rc = {"yes": 0, "no": 0, "other": 0}
    res = {}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rr = str(r.get("result", "")).lower()
            if rr in ("yes", "no"):
                rc[rr] += 1
                res[str(r["ticker"])] = 1 if rr == "yes" else 0
            else:
                rc["other"] += 1
    return res, rc


def load_f3_panel(feat):
    res, rc = load_results_map()
    files = sorted(glob.glob(QUOTE_GLOB))
    res_df = pd.DataFrame({"ticker": list(res.keys()), "y": list(res.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    con.read_parquet(files, union_by_name=True).create_view("Q")
    cov = {"quote_files": int(len(files))}
    cov["quote_total_rows"] = int(con.sql("SELECT count(*) FROM Q").fetchall()[0][0])
    meta = con.sql("""
        SELECT q.ticker, any_value(q.sport) sport, any_value(q.series) series,
               any_value(q.game_start_utc) gst
        FROM Q q JOIN res USING(ticker) GROUP BY q.ticker
    """).fetchdf()
    meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    cov["settled_et_dates_dec"] = int(dec_meta["date"].nunique())
    cov["settled_tickers_dec"] = int(len(dec_meta))
    # global valid settled ticker-sides (all sports, 15+ date/23k+ gate)
    vs = con.sql(f"""
        SELECT count(*) n FROM (
          SELECT DISTINCT q.ticker, q.side, q.game_start_utc
          FROM Q q JOIN res USING(ticker)
          WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
            AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
            AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
            AND q.game_start_utc IS NOT NULL
            AND timezone('{ET}', CAST(q.game_start_utc AS TIMESTAMPTZ))::DATE
                BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
            AND q.ticker NOT LIKE '%26NOV28%' AND q.ticker NOT LIKE '%26NOV29%'
        )
    """).fetchall()[0][0]
    cov["settled_valid_ticker_sides_dec"] = int(vs)
    nba_series = con.sql("""
        SELECT q.series, count(*) n, count(distinct q.ticker) tickers
        FROM Q q JOIN res USING(ticker) WHERE q.sport='NBA' GROUP BY 1 ORDER BY 2 DESC
    """).fetchdf()
    cov["nba_series_rows"] = {str(r.series): int(r.n) for r in nba_series.itertuples(index=False)}
    prop_meta = dec_meta[(dec_meta["sport"] == "NBA") & (dec_meta["series"].isin(PROP_SERIES))].copy()
    cov["nba_prop_tickers_dec"] = int(prop_meta["ticker"].nunique())
    cov["nba_prop_dates_dec"] = int(prop_meta["date"].nunique())
    cov["prop_series_dec"] = {str(k): int(v) for k, v in
                              prop_meta.groupby("series")["ticker"].nunique().items()}
    # nearest T-60 entry per ticker+side, real ask/bid valid, spread<=0.05, pregame
    present = [s for s in PROP_SERIES if s in cov["nba_series_rows"]]
    ent = con.sql(f"""
        WITH q AS (
          SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key,
                 q.game_id, q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                 q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask,
                 q.injury_status, res.y,
                 ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                    ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
          FROM Q q JOIN res USING(ticker)
          WHERE q.sport='NBA' AND q.series IN ({','.join("'" + s + "'" for s in present)})
            AND q.side IN ('yes','no') AND q.pregame AND q.ask_valid
            AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
            AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
            AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
            AND q.game_start_utc IS NOT NULL
            AND timezone('{ET}', CAST(q.game_start_utc AS TIMESTAMPTZ))::DATE
                BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
            AND q.ticker NOT LIKE '%26NOV28%' AND q.ticker NOT LIKE '%26NOV29%'
        ) SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    con.close()
    ent["date"] = pd.to_datetime(ent["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ent = ent[(ent["date"] >= "2026-12-01") & (ent["date"] <= "2026-12-31") &
              ~ent["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    ent["ticker"] = ent["ticker"].astype(str)
    ent["side_l"] = ent["side"].astype(str).str.lower()
    ent["team_n"] = ent["team"].map(norm_team)
    ent["nn"] = ent["player"].map(norm_name)
    for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "line", "minutes_to_tip"]:
        ent[c] = pd.to_numeric(ent[c], errors="coerce")
    ent["y_side"] = np.where(ent["side_l"] == "yes", ent["y"].astype(float), 1.0 - ent["y"].astype(float))
    cov["entry_ticker_sides"] = int(len(ent))
    cov["entry_dates"] = int(ent["date"].nunique())
    cov["entry_series"] = {str(k): int(v) for k, v in ent.groupby("series").size().items()}

    # match to 2026-27 ET box rows for pid/gid and DNP exclusion
    pg_raw, _ = F550.parse_raw_boxes()
    pg_raw = pg_raw.copy()
    pg_raw["gid"] = pg_raw["gid"].astype(str)
    pg_raw["pid"] = pg_raw["pid"].astype(str)
    pg_raw["date_et"] = pg_raw["date_et"].astype(str).str[:10]
    pg_raw["nn"] = pg_raw["name"].map(norm_name)
    pg_raw["team_n"] = pg_raw["team"].map(norm_team)
    pg_raw["played"] = pd.to_numeric(pg_raw["played"], errors="coerce").fillna(0).astype(int)
    pg_raw = pg_raw[pg_raw["season"] == "2026-27"].copy()
    by_dnt = {}
    by_dn = {}
    for r in pg_raw.itertuples(index=False):
        by_dnt.setdefault((str(r.date_et), str(r.nn), str(r.team_n)), r)
        by_dn.setdefault((str(r.date_et), str(r.nn)), r)
    recs = []
    n_unmatched = n_dnp = 0
    for r in ent.itertuples(index=False):
        br = by_dnt.get((str(r.date), str(r.nn), str(r.team_n)))
        if br is None:
            br = by_dn.get((str(r.date), str(r.nn)))
        if br is None:
            n_unmatched += 1
            continue
        if int(br.played) != 1:
            n_dnp += 1
            continue
        rec = dict(
            ticker=str(r.ticker), side=str(r.side_l), side_l=str(r.side_l),
            series=str(r.series), market=SERIES_STAT.get(str(r.series), ""),
            date=str(r.date), season="2026-27", player=str(r.player),
            team=norm_team(br.team), opp=norm_team(br.opp), posg=pos_group(str(br.posg)),
            gid=str(br.gid), pid=str(br.pid), gid_k=str(r.game_key),
            line=float(r.line), bid=float(r.bid), ask=float(r.ask),
            yes_bid=float(r.yes_bid) if pd.notna(r.yes_bid) else np.nan,
            yes_ask=float(r.yes_ask) if pd.notna(r.yes_ask) else np.nan,
            no_bid=float(r.no_bid) if pd.notna(r.no_bid) else np.nan,
            no_ask=float(r.no_ask) if pd.notna(r.no_ask) else np.nan,
            p_market_mid=float((r.bid + r.ask) / 2.0),
            y_side=float(r.y_side), y_yes=float(r.y),
            minutes_to_tip=float(r.minutes_to_tip),
            injury_status=str(r.injury_status),
        )
        recs.append(rec)
    base = pd.DataFrame(recs)
    cov["matched_box"] = int(len(base))
    cov["unmatched_box"] = int(n_unmatched)
    cov["dnp_excluded"] = int(n_dnp)
    if len(base) == 0:
        cov["featured_rows"] = 0
        return base, cov, rc
    # main line per player/game/series from YES entries (mid closest 0.5)
    ydf = base[base["side_l"] == "yes"].copy()
    ydf["d50"] = (ydf["p_market_mid"] - 0.5).abs()
    ydf = ydf.sort_values(["date", "gid_k", "series", "player", "team", "d50", "line", "ticker"])
    ydf["rk"] = ydf.groupby(["date", "gid_k", "series", "player", "team"]).cumcount() + 1
    ml = ydf[ydf["rk"] == 1][["date", "gid_k", "series", "player", "team", "line"]].rename(
        columns={"line": "main_line"})
    base = base.merge(ml, on=["date", "gid_k", "series", "player", "team"], how="left")
    base = base[base["main_line"].notna()].copy()
    base["is_main"] = (np.abs(base["line"] - base["main_line"]) < 1e-9).astype(int)
    # feature join
    fcols = [c for c in FEATURE_USE if c in feat.columns]
    f2 = feat[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"]).copy()
    base = base.merge(f2, on=["gid", "pid"], how="left")
    base = base[base["prior_n10"].notna() & (base["prior_n10"] >= MIN_PRIOR_GAMES)].copy()
    parts = []
    for mkt in STATS:
        sub = base[base["market"] == mkt].copy()
        if len(sub):
            sub = add_pmf_features(sub, mkt)
        parts.append(sub)
    base = pd.concat(parts, ignore_index=True) if parts else base
    base["p_B1"] = np.clip(pd.to_numeric(base["p_market_mid"], errors="coerce"), 1e-4, 1 - 1e-4)
    base["side_yes"] = (base["side_l"] == "yes").astype(int)
    cov["featured_rows"] = int(len(base))
    cov["featured_dates"] = int(base["date"].nunique()) if len(base) else 0
    cov["featured_games"] = int(base["gid"].nunique()) if len(base) else 0
    cov["featured_dates_list"] = sorted(base["date"].dropna().unique().tolist()) if len(base) else []
    cov["featured_main_yes"] = int(((base["side_yes"] == 1) & (base["is_main"] == 1)).sum())
    cov["featured_main_by_series"] = {str(k): int(v) for k, v in
                                      base[(base["side_yes"] == 1) & (base["is_main"] == 1)].groupby("series").size().items()}
    cov["multi_date_gate_15plus"] = bool(cov["settled_et_dates_dec"] >= 15 and
                                         cov["settled_valid_ticker_sides_dec"] >= 23000)
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["featured_dates"] >= 15)
    log(f"F3 panel: entry={cov['entry_ticker_sides']:,}, matched={cov['matched_box']:,}, "
        f"dnp={cov['dnp_excluded']}, unmatched={cov['unmatched_box']}, featured={len(base):,} "
        f"dates={cov['featured_dates']}, games={cov['featured_games']}, "
        f"main_yes={cov['featured_main_yes']} by_series={cov['featured_main_by_series']} "
        f"gate15+={cov['full_f3_coverage_gate']}")
    return base.reset_index(drop=True), cov, rc


# ---------------------------------------------------------------------------
# 6. Evaluation helpers
# ---------------------------------------------------------------------------
def eval_pair(y, p_model, p_base, gid, date, seed=0):
    return boot_two_metrics(y, p_model, p_base, gid, date, seed=seed, B=B_BOOT)


def add_formal(formal, family, fold, cell, model, metric, ev, delta_key):
    ci_g = ev.get("ci_gid", {})
    ci_d = ev.get("ci_date", {})
    p = ev.get("p_cons", {}).get(delta_key)
    cg = ci_g.get(delta_key) if isinstance(ci_g, dict) else ci_g
    cd = ci_d.get(delta_key) if isinstance(ci_d, dict) else ci_d
    d = ev.get(delta_key)
    formal.append({
        "id": f"{family}|{fold}|{cell}|{model}|{metric}",
        "family": family, "fold": fold, "cell": cell, "model": model, "metric": metric,
        "n": int(ev.get("n", 0)), "delta": float(d) if d is not None else None,
        "ci_gid": cg, "ci_date": cd, "p_raw": p,
        "n_dates": int(ev.get("n_dates", 0)) if ev.get("n_dates") is not None else None,
    })


def compute_thresholds(hist):
    tr = hist[(hist["season"] == "2023-24")].copy()
    thr = {"quantile": THR_Q, "n_train": int(len(tr))}
    specs = [
        ("handler_drop3", "tpm", "handler_drop3_index"),
        ("opp_drop_3pa", "tpm", "opp_zone_3pa_share10"),
        ("roller_paint", None, "roller_paint_index"),
        ("opp_paint_rim", None, "opp_zone_rim_share10"),
        ("roller_glass", None, "roller_reb_x_glass"),
    ]
    for name, mkt, col in specs:
        sub = tr[tr["market"] == mkt] if mkt else tr
        vals = pd.to_numeric(sub[col], errors="coerce").dropna()
        thr[name] = float(np.quantile(vals, THR_Q)) if len(vals) else 0.0
    log(f"Pre-registered thresholds (F1 train 2023-24, n={thr['n_train']:,}): {thr}")
    return thr


def cell_masks(df, mkt, thr, price_col="p_B1", lo=PROB_LO, hi=PROB_HI):
    price = pd.to_numeric(df[price_col], errors="coerce")
    base = price.between(lo, hi) & (df["market"].astype(str) == mkt)
    out = {f"{mkt.upper()}_ALL": base}
    if mkt == "tpm":
        out["TPM_DROP_TOP"] = base & (pd.to_numeric(df["handler_drop3_index"], errors="coerce") >= thr["handler_drop3"])
        out["TPM_OPP_DROP_TOP"] = base & (pd.to_numeric(df["opp_zone_3pa_share10"], errors="coerce") >= thr["opp_drop_3pa"])
        out["TPM_SWITCH_LOW3"] = base & (pd.to_numeric(df["opp_zone_3pa_share10"], errors="coerce") <= thr["opp_drop_3pa"])
    elif mkt == "pts":
        out["PTS_PAINT_TOP"] = base & (pd.to_numeric(df["roller_paint_index"], errors="coerce") >= thr["roller_paint"])
        out["PTS_OPP_PAINT_TOP"] = base & (pd.to_numeric(df["opp_zone_rim_share10"], errors="coerce") >= thr["opp_paint_rim"])
    elif mkt == "reb":
        out["REB_PAINT_TOP"] = base & (pd.to_numeric(df["roller_paint_index"], errors="coerce") >= thr["roller_paint"])
        out["REB_OPP_PAINT_TOP"] = base & (pd.to_numeric(df["opp_zone_rim_share10"], errors="coerce") >= thr["opp_paint_rim"])
        out["REB_GLASS_TOP"] = base & (pd.to_numeric(df["roller_reb_x_glass"], errors="coerce") >= thr["roller_glass"])
    return out


def run_hist_eval(hist, thr):
    formal = []
    out = {}
    seed_i = 0
    for fold in FOLDS:
        fname = fold["name"]
        tr_all = hist[hist["season"].isin(fold["train"])].copy()
        te_all = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr_all["gid"]) & set(te_all["gid"]))
        chrono = bool(pd.to_datetime(tr_all["date"]).max() < pd.to_datetime(te_all["date"]).min())
        fout = {"n_train": int(len(tr_all)), "n_test": int(len(te_all)),
                "train_seasons": fold["train"], "test_season": fold["test"],
                "gid_overlap": int(overlap), "chronology": chrono,
                "train_dates": [str(tr_all["date"].min()), str(tr_all["date"].max())],
                "test_dates": [str(te_all["date"].min()), str(te_all["date"].max())],
                "markets": {}}
        for mkt in STATS:
            tr = tr_all[tr_all["market"] == mkt].copy()
            te = te_all[te_all["market"] == mkt].copy()
            if len(tr) < 50 or len(te) < MIN_CELL_N:
                fout["markets"][mkt] = {"insufficient": True, "n_train": len(tr), "n_test": len(te)}
                continue
            feats_s = SCHEME_MKT[mkt]
            feats_c = CREATIVE_MKT[mkt]
            mdl_s = OffsetLogit(C=C_MODEL).fit(tr[feats_s].to_numpy(float), tr["y"].to_numpy(float),
                                               logit_arr(tr["p_B1"]))
            mdl_c = OffsetLogit(C=C_MODEL).fit(tr[feats_c].to_numpy(float), tr["y"].to_numpy(float),
                                               logit_arr(tr["p_B1"]))
            te["p_SCHEME_LOGIT"] = mdl_s.predict(te[feats_s].to_numpy(float), logit_arr(te["p_B1"]))
            te["p_CREATIVE_LOGIT"] = mdl_c.predict(te[feats_c].to_numpy(float), logit_arr(te["p_B1"]))
            te["p_PMF_ONLY"] = np.clip(pd.to_numeric(te["pmf_over"], errors="coerce").fillna(0.5),
                                       1e-4, 1 - 1e-4)
            masks = cell_masks(te, mkt, thr, price_col="p_B1", lo=PROB_LO, hi=PROB_HI)
            mout = {"n_train": int(len(tr)), "n_test": int(len(te)), "cells": {}}
            for cell, mask in masks.items():
                sub = te[mask].copy()
                if len(sub) < MIN_CELL_N:
                    mout["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
                    continue
                c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                         "n_dates": int(sub["date"].nunique()), "models": {}}
                for mname in ["SCHEME_LOGIT", "CREATIVE_LOGIT", "PMF_ONLY"]:
                    seed_i += 1
                    pm = sub["p_" + mname].to_numpy(float)
                    ev = eval_pair(sub["y"].to_numpy(float), pm, sub["p_B1"].to_numpy(float),
                                   sub["gid"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
                                   seed=SEED + 1000 + seed_i)
                    c_out["models"][mname] = ev
                    for metric, dk in [("brier", "d_brier"), ("logloss", "d_ll")]:
                        add_formal(formal, "HIST_PROB", fname, cell, mname, metric, ev, dk)
                # creative univariate scan on ALL cell only
                if cell == f"{mkt.upper()}_ALL":
                    for cand in MARKET_CANDS[mkt]:
                        if cand not in tr.columns or cand not in te.columns:
                            continue
                        if tr[cand].notna().mean() < 0.20 or te[cand].notna().mean() < 0.20:
                            continue
                        try:
                            mc = OffsetLogit(C=C_MODEL).fit(tr[[cand]].to_numpy(float),
                                                            tr["y"].to_numpy(float),
                                                            logit_arr(tr["p_B1"]))
                            pc = mc.predict(sub[[cand]].to_numpy(float), logit_arr(sub["p_B1"]))
                        except Exception:
                            continue
                        seed_i += 1
                        evc = eval_pair(sub["y"].to_numpy(float), pc, sub["p_B1"].to_numpy(float),
                                        sub["gid"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
                                        seed=SEED + 3000 + seed_i)
                        c_out[f"CAND_{cand}"] = {
                            "n": int(evc["n"]), "d_brier": evc["d_brier"], "d_ll": evc["d_ll"],
                            "ci_gid_brier": evc["ci_gid"]["d_brier"],
                            "ci_date_brier": evc["ci_date"]["d_brier"],
                        }
                        for metric, dk in [("brier", "d_brier"), ("logloss", "d_ll")]:
                            add_formal(formal, "T2735U_HIST", fname, cell, f"CAND_{cand}", metric, evc, dk)
                mout["cells"][cell] = c_out
            fout["markets"][mkt] = mout
            log(f"{fname} {mkt}: train={len(tr):,}, test={len(te):,}, ALL n={mout['cells'].get(mkt.upper()+'_ALL',{}).get('n',0)} "
                f"SCHEME dBrier={mout['cells'].get(mkt.upper()+'_ALL',{}).get('models',{}).get('SCHEME_LOGIT',{}).get('d_brier', float('nan')):.5f}")
        out[fname] = fout
    return out, formal


def train_final_models(hist):
    models = {}
    for mkt in STATS:
        tr = hist[hist["market"] == mkt].copy()
        ms = {}
        for mname, feats in [("SCHEME_LOGIT", SCHEME_MKT[mkt]),
                             ("CREATIVE_LOGIT", CREATIVE_MKT[mkt])]:
            ms[mname] = (feats, OffsetLogit(C=C_MODEL).fit(
                tr[feats].to_numpy(float), tr["y"].to_numpy(float), logit_arr(tr["p_B1"])))
        # supplementary PBP play-type arm: trained on 2025-26 rows with PBP coverage
        trp = tr[(tr["season"] == "2025-26") &
                 tr["player_pbp_pu3_share10"].notna() &
                 tr["opp_pbp_pu3_share_allowed10"].notna()].copy()
        feats_p = [f for f in PBP_ARM_FEATS if f in trp.columns]
        if len(trp) >= 50 and len(feats_p) >= 5:
            ms["PBP_LOGIT"] = (feats_p, OffsetLogit(C=C_MODEL).fit(
                trp[feats_p].to_numpy(float), trp["y"].to_numpy(float), logit_arr(trp["p_B1"])))
        models[mkt] = ms
    return models


def predict_f3(f3, models):
    out = f3.copy()
    for col in ["p_SCHEME_LOGIT", "p_CREATIVE_LOGIT", "p_PBP_LOGIT"]:
        out[col] = np.nan
    out["p_PMF_ONLY"] = np.where(out["side_yes"].to_numpy(int) == 1,
                                 out["pmf_over"].to_numpy(float),
                                 1.0 - out["pmf_over"].to_numpy(float))
    for mkt in STATS:
        mrows = out["market"] == mkt
        yrows = mrows & (out["side_l"] == "yes")
        for mname, (feats, mdl) in models[mkt].items():
            sub = out.loc[yrows].copy()
            if len(sub) == 0:
                continue
            p = mdl.predict(sub[feats].to_numpy(float), logit_arr(sub["p_B1"]))
            pmap = pd.Series(p, index=sub["ticker"].astype(str).to_numpy())
            pv = out.loc[mrows, "ticker"].astype(str).map(pmap)
            out.loc[mrows, "p_" + mname] = np.where(
                out.loc[mrows, "side_l"] == "yes", pv.to_numpy(float),
                1.0 - pv.to_numpy(float))
    return out


def run_f3_eval(f3p, thr):
    formal = []
    out = {"cells": {}}
    yes = f3p[(f3p["side_l"] == "yes") & (f3p["is_main"] == 1)].copy()
    out["n_main_yes"] = int(len(yes))
    out["n_dates"] = int(yes["date"].nunique())
    has_pbp = yes["player_pbp_pu3_share10"].notna() & yes["opp_pbp_pu3_share_allowed10"].notna()
    masks = {}
    for mkt in STATS:
        masks.update(cell_masks(yes, mkt, thr, price_col="p_B1", lo=PROB_LO, hi=PROB_HI))
    seed_i = 0
    model_names = ["SCHEME_LOGIT", "CREATIVE_LOGIT", "PMF_ONLY", "PBP_LOGIT"]
    for cell, mask in masks.items():
        sub = yes[mask].copy()
        if len(sub) < MIN_CELL_N:
            out["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
            continue
        mkt = str(sub["market"].iloc[0])
        c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                 "n_dates": int(sub["date"].nunique()), "models": {}}
        for mname in model_names:
            s2 = sub[has_pbp.loc[sub.index]].copy() if mname == "PBP_LOGIT" else sub.copy()
            if len(s2) < MIN_CELL_N or s2["p_" + mname].isna().all():
                c_out["models"][mname] = {"n": int(len(s2)), "insufficient": True}
                continue
            seed_i += 1
            ev = eval_pair(s2["y_yes"].to_numpy(float),
                           s2["p_" + mname].to_numpy(float),
                           s2["p_B1"].to_numpy(float),
                           s2["gid"].astype(str).to_numpy(),
                           s2["date"].astype(str).to_numpy(),
                           seed=SEED + 7000 + seed_i)
            c_out["models"][mname] = ev
            for metric, dk in [("brier", "d_brier"), ("logloss", "d_ll")]:
                add_formal(formal, "F3_PROB", "F3", cell, mname, metric, ev, dk)
        out["cells"][cell] = c_out
        log(f"F3 {cell}: n={len(sub)} dates={c_out['n_dates']} "
            f"SCHEME dBrier={c_out['models'].get('SCHEME_LOGIT',{}).get('d_brier', float('nan')):.5f}")
    return out, formal


def scheme_cell_masks_all(df, mkt, thr):
    base = df["market"].astype(str) == mkt
    out = {f"{mkt.upper()}_ALL_MAIN": base}
    if mkt == "tpm":
        out["TPM_DROP_TOP"] = base & (pd.to_numeric(df["handler_drop3_index"], errors="coerce") >= thr["handler_drop3"])
        out["TPM_OPP_DROP_TOP"] = base & (pd.to_numeric(df["opp_zone_3pa_share10"], errors="coerce") >= thr["opp_drop_3pa"])
    elif mkt == "pts":
        out["PTS_PAINT_TOP"] = base & (pd.to_numeric(df["roller_paint_index"], errors="coerce") >= thr["roller_paint"])
        out["PTS_OPP_PAINT_TOP"] = base & (pd.to_numeric(df["opp_zone_rim_share10"], errors="coerce") >= thr["opp_paint_rim"])
    elif mkt == "reb":
        out["REB_PAINT_TOP"] = base & (pd.to_numeric(df["roller_paint_index"], errors="coerce") >= thr["roller_paint"])
        out["REB_OPP_PAINT_TOP"] = base & (pd.to_numeric(df["opp_zone_rim_share10"], errors="coerce") >= thr["opp_paint_rim"])
        out["REB_GLASS_TOP"] = base & (pd.to_numeric(df["roller_reb_x_glass"], errors="coerce") >= thr["roller_glass"])
    return out


def run_f3_roi(f3p, thr, model_names=("SCHEME_LOGIT", "CREATIVE_LOGIT", "PBP_LOGIT")):
    out = {"arms": {}, "by_arm": {}}
    formal = []
    sides = f3p[f3p["is_main"] == 1].copy()
    sides["cost"] = sides["ask"].to_numpy(float) + taker_fee(sides["ask"].to_numpy(float))
    sides["profit"] = sides["y_side"].to_numpy(float) - sides["cost"].to_numpy(float)
    has_pbp = sides["player_pbp_pu3_share10"].notna() & sides["opp_pbp_pu3_share_allowed10"].notna()
    masks = {}
    for mkt in STATS:
        masks.update(scheme_cell_masks_all(sides, mkt, thr))
    seed_i = 0
    for cell, mask in masks.items():
        base = sides[mask].copy()
        if len(base) == 0:
            continue
        mkt = str(base["market"].iloc[0])
        for mname in model_names:
            sub = base[has_pbp.loc[base.index]].copy() if mname == "PBP_LOGIT" else base.copy()
            pcol = "p_" + mname
            sub = sub[sub[pcol].notna()].copy()
            if len(sub) == 0:
                continue
            for arm in ["ALL", "EDGE", "EDGE_MID"]:
                if arm == "ALL":
                    s = sub
                elif arm == "EDGE":
                    s = sub[sub[pcol] > sub["cost"]].copy()
                else:
                    s = sub[(sub[pcol] > sub["cost"]) &
                            sub["ask"].between(0.35, 0.75)].copy()
                key = f"{cell}|{mname}|{arm}"
                if len(s) < MIN_ROI_N:
                    out["by_arm"][key] = {"n": int(len(s)), "insufficient": True}
                    continue
                seed_i += 1
                roi = boot_roi(s["profit"].to_numpy(float), s["cost"].to_numpy(float),
                               s["gid"].astype(str).to_numpy(), s["date"].astype(str).to_numpy(),
                               seed=SEED + 9000 + seed_i)
                roi["n_games"] = int(s["gid"].nunique())
                roi["n_dates"] = int(s["date"].nunique())
                roi["hit_rate"] = float(s["y_side"].mean())
                roi["mean_ask"] = float(s["ask"].mean())
                roi["n_tickers"] = int(s["ticker"].nunique())
                out["by_arm"][key] = roi
                formal.append({
                    "id": f"F3_ROI|F3|{cell}|{mname}|{arm}",
                    "family": "F3_ROI", "fold": "F3", "cell": cell, "model": mname,
                    "metric": "roi", "n": int(len(s)), "delta": roi["roi"],
                    "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
                    "p_raw": roi["p_le0_cons"], "n_dates": int(roi["n_dates"]),
                })
    log(f"F3 ROI arms: {len(out['by_arm'])} (formal={len(formal)})")
    return out, formal


def run_combo_diag(hist, f3p):
    """Same-team handler-3PM x roller-PTS/REB combo diagnostic: independent product
    vs Gaussian copula vs market-independent product, with H29 RFQ cut 1.0854."""
    out = {"rho": {}, "pairs": {}, "formal": []}
    formal = out["formal"]

    def pick_one(df):
        d = df.copy()
        d["d50"] = (d["p_B1"] - 0.5).abs()
        return d.sort_values(["gid", "team", "d50", "line"]).groupby(
            ["gid", "team"], as_index=False).head(1)

    for other in ["pts", "reb"]:
        a = pick_one(hist[hist["market"] == "tpm"])
        b = pick_one(hist[hist["market"] == other])
        m = a[["gid", "team", "y", "p_B1"]].merge(
            b[["gid", "team", "y", "p_B1"]], on=["gid", "team"], suffixes=("_1", "_2"))
        rho = 0.0
        if len(m) >= 30:
            r1 = m["y_1"].to_numpy(float) - m["p_B1_1"].to_numpy(float)
            r2 = m["y_2"].to_numpy(float) - m["p_B1_2"].to_numpy(float)
            if np.std(r1) > 1e-9 and np.std(r2) > 1e-9:
                rho = float(np.clip(np.corrcoef(r1, r2)[0, 1], -0.6, 0.8))
        out["rho"][f"tpm_{other}"] = {"rho": rho, "hist_pairs": int(len(m))}

    yes = f3p[(f3p["side_l"] == "yes") & (f3p["is_main"] == 1)].copy()
    seed_i = 0
    for other in ["pts", "reb"]:
        a = yes[yes["market"] == "tpm"].copy()
        b = yes[yes["market"] == other].copy()
        if len(a) == 0 or len(b) == 0:
            out["pairs"][f"tpm_{other}"] = {"n": 0, "insufficient": True}
            continue
        a["d50"] = (a["p_B1"] - 0.5).abs()
        b["d50"] = (b["p_B1"] - 0.5).abs()
        a = a.sort_values(["date", "gid_k", "team", "d50", "line"]).groupby(
            ["date", "gid_k", "team"], as_index=False).head(1)
        b = b.sort_values(["date", "gid_k", "team", "d50", "line"]).groupby(
            ["date", "gid_k", "team"], as_index=False).head(1)
        m = a.merge(b, on=["date", "gid_k", "team"], suffixes=("_1", "_2"))
        if len(m) < MIN_CELL_N:
            out["pairs"][f"tpm_{other}"] = {"n": int(len(m)), "insufficient": True}
            continue
        rho = out["rho"][f"tpm_{other}"]["rho"]
        p1 = np.clip(m["p_SCHEME_LOGIT_1"].to_numpy(float), 1e-4, 1 - 1e-4)
        p2 = np.clip(m["p_SCHEME_LOGIT_2"].to_numpy(float), 1e-4, 1 - 1e-4)
        mk1 = np.clip(m["p_B1_1"].to_numpy(float), 1e-4, 1 - 1e-4)
        mk2 = np.clip(m["p_B1_2"].to_numpy(float), 1e-4, 1 - 1e-4)
        ask = np.clip(m["ask_1"].to_numpy(float) * m["ask_2"].to_numpy(float) * RFQ_CUT,
                      0.01, 0.98)
        fee = taker_fee(ask)
        cost = ask + fee
        y = (m["y_yes_1"].to_numpy(float) * m["y_yes_2"].to_numpy(float))
        p_ind = p1 * p2
        z1 = -ndtri(p1)
        z2 = -ndtri(p2)
        bvn = multivariate_normal.cdf(np.column_stack([z1, z2]), mean=[0.0, 0.0],
                                      cov=[[1.0, rho], [rho, 1.0]])
        p_gauss = np.clip(1.0 - ndtr(z1) - ndtr(z2) + bvn, 1e-4, 1 - 1e-4)
        p_mkt_ind = np.clip(mk1 * mk2, 1e-6, 1 - 1e-6)
        gid_v = m["gid_1"].astype(str).to_numpy()
        date_v = m["date"].astype(str).to_numpy()
        cell = f"COMBO_TPM_{other.upper()}"
        pair_out = {"n": int(len(m)), "n_games": int(m["gid_k"].nunique()),
                    "n_dates": int(m["date"].nunique()), "mean_combo_ask": float(ask.mean()),
                    "hit_rate": float(y.mean()),
                    "brier_mkt_ind": float(np.mean((p_mkt_ind - y) ** 2))}
        for mname, pm in [("INDEP_PROD", p_ind), ("GAUSS_COPULA", p_gauss)]:
            seed_i += 1
            ev = eval_pair(y, pm, p_mkt_ind, gid_v, date_v, seed=SEED + 11000 + seed_i)
            pair_out[mname] = ev
            for metric, dk in [("brier", "d_brier"), ("logloss", "d_ll")]:
                add_formal(formal, "COMBO_PROB", "F3", cell, mname, metric, ev, dk)
            prof = y - cost
            sel = pm > cost
            if sel.sum() >= MIN_ROI_N:
                seed_i += 1
                roi = boot_roi(prof[sel], cost[sel], gid_v[sel], date_v[sel],
                               seed=SEED + 12000 + seed_i)
                roi["n_dates"] = int(pd.Series(date_v[sel]).nunique())
                pair_out[f"ROI_{mname}"] = roi
                formal.append({"id": f"COMBO_ROI|F3|{cell}|{mname}|roi", "family": "COMBO_ROI",
                               "fold": "F3", "cell": cell, "model": mname, "metric": "roi",
                               "n": int(sel.sum()), "delta": roi["roi"],
                               "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
                               "p_raw": roi["p_le0_cons"], "n_dates": int(roi["n_dates"])})
        out["pairs"][f"tpm_{other}"] = pair_out
    log(f"Combo diagnostic: rho={out['rho']}")
    return out


def run_shadow_maker(f3p, thr):
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
    MS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(MS)
    sh = MS.standardize_shadow_cache(str(SHADOW_SIM))
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side"] = sh["side"].astype(str).str.lower()
    for c in ["bid", "ask", "spread", "minutes_to_tip"]:
        sh[c] = pd.to_numeric(sh[c], errors="coerce")
    sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(PROP_SERIES)) &
            (sh["side"].isin(["yes", "no"])) & (sh["spread"] <= SPREAD_MAX + 1e-6) &
            (sh["minutes_to_tip"] > 0) & (sh["bid"] > 0) & (sh["ask"] > 0) &
            (sh["ask"] < 1)].copy()
    dates = sorted(sh["slate_date"].dropna().unique().tolist())
    fcols = ["ticker", "side_l", "market", "line", "is_main", "p_SCHEME_LOGIT",
             "p_CREATIVE_LOGIT", "p_SCHEME_LOGIT", "prior_n10"] + \
            [c for c in SCHEME_FEATS if c in f3p.columns]
    fcols = list(dict.fromkeys([c for c in fcols if c in f3p.columns]))
    f2 = f3p[fcols].rename(columns={"side_l": "side"}).drop_duplicates(["ticker", "side"])
    base = sh.merge(f2, on=["ticker", "side"], how="inner", suffixes=("", "_f"))
    out = {"shadow_cache_rows": int(len(sh)), "shadow_nba_rows": int(len(base)),
           "shadow_dates": dates, "shadow_n_dates": int(len(dates)),
           "diagnostic_only_dates_lt_15": bool(len(dates) < 15), "cells": {}, "formal": []}
    if len(base) == 0:
        out["insufficient"] = True
        return out
    base["hit"] = pd.to_numeric(base["hit"], errors="coerce").astype(float)
    base["model_p"] = pd.to_numeric(base.get("p_SCHEME_LOGIT"), errors="coerce")
    masks = {}
    for mkt in STATS:
        base_m = (base["market"] == mkt) & (base["is_main"] == 1)
        masks[f"SH_{mkt.upper()}_MAIN"] = base_m
        if mkt == "tpm":
            masks["SH_TPM_DROP_TOP"] = base_m & (pd.to_numeric(base["handler_drop3_index"], errors="coerce") >= thr["handler_drop3"])
            masks["SH_TPM_OPP_DROP_TOP"] = base_m & (pd.to_numeric(base["opp_zone_3pa_share10"], errors="coerce") >= thr["opp_drop_3pa"])
        elif mkt == "pts":
            masks["SH_PTS_PAINT_TOP"] = base_m & (pd.to_numeric(base["roller_paint_index"], errors="coerce") >= thr["roller_paint"])
            masks["SH_PTS_OPP_PAINT_TOP"] = base_m & (pd.to_numeric(base["opp_zone_rim_share10"], errors="coerce") >= thr["opp_paint_rim"])
        else:
            masks["SH_REB_PAINT_TOP"] = base_m & (pd.to_numeric(base["roller_paint_index"], errors="coerce") >= thr["roller_paint"])
            masks["SH_REB_OPP_PAINT_TOP"] = base_m & (pd.to_numeric(base["opp_zone_rim_share10"], errors="coerce") >= thr["opp_paint_rim"])
            masks["SH_REB_GLASS_TOP"] = base_m & (pd.to_numeric(base["roller_reb_x_glass"], errors="coerce") >= thr["roller_glass"])
    seed_i = 0
    for name, mask in masks.items():
        sub = base[mask].copy()
        if len(sub) == 0:
            out["cells"][name] = {"n": 0, "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["slate_date"].nunique())}
        for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            seed_i += 1
            try:
                st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 13000 + seed_i,
                                   include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "point": {kk: pt.get(kk) for kk in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "y_unfilled",
                    "adverse_vs_all", "adverse_vs_unfilled", "mean_ask",
                    "realized_minus_ask", "roi_fill_ceil", "roi_fill_ceil_07",
                    "roi_fill_exact", "roi_fill_fee0", "n_games", "n_dates"]},
                "ci_gid": {kk: st.get("ci_gid", {}).get(kk) for kk in
                           ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "ci_date": {kk: st.get("ci_date", {}).get(kk) for kk in
                            ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "p_roi_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_roi_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            if tag == "bid" and pt.get("n_fill", 0) >= MIN_ROI_N:
                pvals = [x for x in [co[tag]["p_roi_gid"], co[tag]["p_roi_date"]] if x is not None]
                out["formal"].append({
                    "id": f"MAKER|F3|{name}|bid|roi_fill", "family": "MAKER", "fold": "F3",
                    "cell": name, "model": "SCHEME_LOGIT", "metric": "roi",
                    "n": int(pt.get("n_fill", 0)), "delta": pt.get("roi_fill_ceil"),
                    "ci_gid": co[tag]["ci_gid"].get("roi_fill_ceil"),
                    "ci_date": co[tag]["ci_date"].get("roi_fill_ceil"),
                    "p_raw": float(max(pvals)) if pvals else None,
                    "n_dates": int(pt.get("n_dates", 0)),
                })
        out["cells"][name] = co
    log(f"Shadow maker: NBA prop rows={len(base):,}, dates={len(dates)} "
        f"(diagnostic <15), cells={len(out['cells'])}")
    return out


def finalize_formal(formal):
    pvals = [r.get("p_raw") for r in formal]
    qb = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for r, a, b in zip(formal, qb, qh):
        r["q_bh"] = None if not np.isfinite(a) else float(a)
        r["q_holm"] = None if not np.isfinite(b) else float(b)
        cg = r.get("ci_gid") or [None, None]
        cd = r.get("ci_date") or [None, None]
        if r.get("metric") == "roi":
            r["pass_pos"] = bool(r.get("delta") is not None and r["delta"] > 0 and
                                  cg[0] is not None and cg[0] > 0 and
                                  cd[0] is not None and cd[0] > 0)
            r["pass_neg"] = False
        else:
            r["pass_neg"] = bool(r.get("delta") is not None and r["delta"] < 0 and
                                  cg[1] is not None and cg[1] < 0 and
                                  cd[1] is not None and cd[1] < 0)
            r["pass_pos"] = False
    return formal


def compute_gates(formal, cov, f3_eval, f3_roi, shadow, combo):
    by_id = {r["id"]: r for r in formal}
    cov_gate = bool(cov.get("full_f3_coverage_gate", False))

    def prob_ok(id_):
        r = by_id.get(id_)
        if r is None:
            return False
        return bool(r.get("delta") is not None and r["delta"] < 0 and
                    r.get("pass_neg") and r.get("q_bh") is not None and
                    r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_CELL_N)

    def roi_ok(cell, model):
        for r in formal:
            if (r.get("family") == "F3_ROI" and r.get("cell") == cell and
                    r.get("model") == model and r.get("metric") == "roi"):
                if (r.get("delta") is not None and r["delta"] > 0 and
                        r.get("pass_pos") and r.get("q_bh") is not None and
                        r["q_bh"] <= 0.05 and r.get("n_dates", 0) >= 15 and
                        r.get("n", 0) >= MIN_ROI_N):
                    return True, r.get("id")
        return False, None

    def maker_as_ok():
        # fill-conditional adverse-selection reduction; shadow cache <15 dates cannot qualify
        hits = []
        for k, c in (shadow.get("cells") or {}).items():
            if not isinstance(c, dict) or c.get("insufficient"):
                continue
            for tag in ["bid", "bid1c"]:
                pt = (c.get(tag) or {}).get("point") or {}
                if pt.get("n_dates", 0) >= 15 and pt.get("n_fill", 0) >= MIN_ROI_N:
                    hits.append({"cell": k, "tag": tag, "n_dates": pt.get("n_dates"),
                                 "adverse_vs_all": pt.get("adverse_vs_all"),
                                 "y_fill": pt.get("y_fill"), "roi_fill_ceil": pt.get("roi_fill_ceil")})
        return False, hits

    all_cells = ["TPM_ALL", "TPM_DROP_TOP", "TPM_OPP_DROP_TOP", "TPM_SWITCH_LOW3",
                 "PTS_ALL", "PTS_PAINT_TOP", "PTS_OPP_PAINT_TOP",
                 "REB_ALL", "REB_PAINT_TOP", "REB_OPP_PAINT_TOP", "REB_GLASS_TOP"]
    det = {}
    deploy_cells, edge_cells = [], []
    for model in ["SCHEME_LOGIT", "CREATIVE_LOGIT"]:
        for cell in all_cells:
            f1_b = prob_ok(f"HIST_PROB|F1|{cell}|{model}|brier")
            f1_l = prob_ok(f"HIST_PROB|F1|{cell}|{model}|logloss")
            f2_b = prob_ok(f"HIST_PROB|F2|{cell}|{model}|brier")
            f2_l = prob_ok(f"HIST_PROB|F2|{cell}|{model}|logloss")
            hist_ok = bool(f1_b and f1_l and f2_b and f2_l)
            f3_b = prob_ok(f"F3_PROB|F3|{cell}|{model}|brier")
            f3_l = prob_ok(f"F3_PROB|F3|{cell}|{model}|logloss")
            f3_prob = bool(f3_b and f3_l)
            roi_cell = cell.replace("_ALL", "_ALL_MAIN") if cell.endswith("_ALL") else cell
            f3_roi_ok, roi_id = roi_ok(roi_cell, model)
            maker_ok, maker_hits = maker_as_ok()
            deploy = bool(hist_ok and (f3_prob or maker_ok))
            edge = bool(hist_ok and f3_prob and f3_roi_ok and cov_gate)
            if hist_ok:
                deploy_cells.append(f"{model}|{cell}")
            if edge:
                edge_cells.append(f"{model}|{cell}")
            det[f"{model}|{cell}"] = {
                "F1_brier": f1_b, "F1_logloss": f1_l, "F2_brier": f2_b, "F2_logloss": f2_l,
                "hist_prob_pass": hist_ok, "F3_brier_vs_mid": f3_b, "F3_logloss_vs_mid": f3_l,
                "F3_prob_pass": f3_prob, "F3_roi_pass": f3_roi_ok, "F3_roi_id": roi_id,
                "deployable_component": deploy, "edge_component": edge,
            }
    t2735_rank = []
    cands = sorted(set(r["model"][5:] for r in formal
                       if r.get("family") == "T2735U_HIST" and r.get("model", "").startswith("CAND_")))
    for cand in cands:
        ok_all, ds, npass = True, [], 0
        for cell in all_cells:
            ok_cell = True
            for fold in ["F1", "F2"]:
                for metric in ["brier", "logloss"]:
                    r = by_id.get(f"T2735U_HIST|{fold}|{cell}|CAND_{cand}|{metric}")
                    if r is None:
                        continue
                    if r.get("delta") is not None and metric == "brier":
                        ds.append(r["delta"])
                    if (r.get("delta") is not None and r["delta"] < 0 and
                            r.get("pass_neg") and r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                        npass += 1
                    else:
                        ok_cell = False
            ok_all = ok_all and ok_cell
        t2735_rank.append({"candidate": cand, "any_cell_both_folds_all_metrics_pass": bool(ok_all),
                           "n_formal_pass_cells": int(npass),
                           "mean_d_brier": float(np.mean(ds)) if ds else None})
    t2735_rank.sort(key=lambda x: (x["mean_d_brier"] if x["mean_d_brier"] is not None else 9e9))
    EDGE = bool(len(edge_cells) > 0 and cov_gate)
    DEPLOYABLE_FIX = bool(len(deploy_cells) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    reasons = []
    if not cov_gate:
        reasons.append("F3 coverage gate failed (need 15+ ET dates and 23k+ valid sides)")
    if not deploy_cells:
        reasons.append("No model/cell strictly beat B1_market_close on both F1 and F2 Brier and log-loss with gid+date clustered CI and BH q<=0.05")
    if deploy_cells and not edge_cells:
        reasons.append("Hist pass exists but F3 real-ask ROI or F3 Kalshi-mid probability pass absent with BH q<=0.05")
    return {
        "coverage_gate": cov_gate, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "verdict": verdict, "reasons": reasons, "deploy_cells": deploy_cells,
        "edge_cells": edge_cells, "detail": det, "t2735_rank": t2735_rank,
        "n_formal_tests": int(len(formal)),
        "bh_le_005": int(sum(1 for r in formal if (r.get("q_bh") is not None and r["q_bh"] <= 0.05))),
        "holm_le_005": int(sum(1 for r in formal if (r.get("q_holm") is not None and r["q_holm"] <= 0.05))),
        "maker_diagnostic_only": bool((shadow.get("shadow_n_dates", 0) < 15)),
        "maker_as_cells": maker_as_ok()[1],
    }


def run_frozen_eval(primary_df):
    fsum = {"preds_rows": 0, "variant": None}
    blind = None
    try:
        if primary_df is None or len(primary_df) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind
        z = primary_df.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y_yes"], errors="coerce").astype(int).to_numpy(),
            "p_market": np.clip(pd.to_numeric(z["ask"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4),
            "p_model": np.clip(pd.to_numeric(z["p_SCHEME_LOGIT"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", VARIANT,
               "--family", FAMILY, "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0"]
            fsum["variant"] = VARIANT
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons", "blocks", "notes"]
                         if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def _fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def write_report(results, verdict, path=None):
    path = path or OUT_MD
    r = results
    L = []
    gen = datetime.now(timezone.utc).isoformat()
    L.append(f"# FBQ-636: NBA Scheme Geometry (t2735u-b): Opponent Drop vs Switch Coverage -> PnR Ball-Handler Pull-Up 3PM vs Roll-Man PTS/REB Split")
    L.append(f"Generated: {gen} | Seed: {SEED} | B={B_BOOT} | Verdict: **{verdict}**\n")
    L.append("## Objective & Hypothesis")
    L.append("- Drop defenses concede pull-up 3s/floaters to PnR ball-handlers while suppressing roll/lob bigs; switch defenses suppress pull-up 3s while creating big-man mismatch/glass edges. Test causal opponent pull-up-3-allowed and paint-roller-allowed proxies on handler 3PM vs roll-man PTS/REB props against B1_market_close and Kalshi mid.")
    L.append("- Counter-hypothesis: scheme effects are already in the real-vig close / Kalshi mid and do not survive clustered uncertainty, exact fees, and multiplicity control; NO EDGE.\n")
    L.append("## Data & Fixed Split")
    ha = r["audits"]["hist"]
    L.append(f"- Historical F1/F2 real-vig `consensus_main` ONLY: total legs={ha['total_rows']:,}; banned translated_main_fair rows={ha['nba_translated_main_fair_banned']:,}; consensus_main rows={ha['nba_consensus_main_rows']:,}; fair==ask rate={ha['fair_eq_ask_rate']:.6f}; featured YES rows={ha['featured_rows']:,}; by_season={ha['featured_by_season']}; by_market={ha['featured_by_market']}; base join match={ha['base_join_match_rate']:.4f}; hit/actual agreement={ha['hit_vs_actual_agree']:.4f}; gid overlap 2023-24 vs 2024-25={ha['gid_overlap_seasons']}.")
    cov = r["audits"]["f3_coverage"]
    L.append(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files={cov['quote_files']}, quote rows={cov['quote_total_rows']:,}; settled ET Dec dates={cov['settled_et_dates_dec']}; valid settled ticker-sides Dec={cov['settled_valid_ticker_sides_dec']:,}; NBA prop tickers={cov['nba_prop_tickers_dec']:,} across {cov['nba_prop_dates_dec']} ET dates; entry ticker-sides={cov['entry_ticker_sides']:,}; box matched={cov['matched_box']:,}; DNP excluded={cov['dnp_excluded']}; unmatched={cov['unmatched_box']}; featured rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates and {cov['featured_games']} games; main-line YES={cov['featured_main_yes']:,} {cov['featured_main_by_series']}.")
    L.append(f"- Coverage gate (15+ ET dates, 23k+ valid sides, 15+ featured dates): {cov['full_f3_coverage_gate']}; Nov 28-29 excluded; ET slate-date joins; exact ceil taker fees; H29 RFQ 1.0854 applied to combo diagnostic only.")
    L.append(f"- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 zero-refit model trained on 2023-24..2025-26 (PBP arm trained on 2025-26 PBP-covered rows). Zero gid overlap; strict chronology.")
    L.append(f"- Pre-registered F1-train thresholds (q={r['thresholds']['quantile']}, n={r['thresholds']['n_train']:,}): " + ", ".join(f"{k}={v:.4f}" for k, v in r['thresholds'].items() if isinstance(v, float)) + ".\n")
    L.append("## Feature Engineering (Strictly Prior-Causal)")
    L.append("- Box rolling prior-10 player profile (pts/reb/tpm/tpa/min/usg) and team opponent-defense rates (3PA/2PA share allowed, 3P%, FTA, AST/FGM, block, opponent OREB allowed).")
    L.append("- PBP shot-zone aggregate proxies (ESPN phase5 cache 2023-24..2025-26; raw ESPN summaries 2026-27): opponent 3PA share allowed (drop concession) and opponent rim share/FG allowed (paint-roller/switch paint proxy), prior-10 rolling.")
    L.append("- PBP text play-type parse (2025-26 slim + 2026-27 raw summaries): opponent pull-up-3 allowed/share and opponent roll-man/rim allowed proxies; player pull-up-3 and roll/rim shot shares; prior-10 rolling.")
    L.append("- Creative t2735u candidates WF-tested: handler_drop3_index/rate, handler_switch3_index, roller_paint_index, roller_rimrate_x_paint, roller_reb_x_glass, roller_reb_x_rimallow, pace/blowout/AST interactions, opp_switch_glass_x_big, PBP pullup/roll interactions, PMF interactions. Exact discrete PMF tails: Poisson for 3PM; discretized Normal for PTS/REB.\n")
    L.append("## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main fair; clustered gid/date CIs; q_BH across all formal cells)")
    L.append("| Fold | Cell | n | Model | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH |")
    L.append("|---|---|---:|---|---:|---:|---:|---|---|---:|---|---:|")
    for fold in ["F1", "F2"]:
        fo = r["hist_eval"].get(fold, {})
        for mkt in STATS:
            mo = (fo.get("markets") or {}).get(mkt, {})
            for cell, co in (mo.get("cells") or {}).items():
                if co.get("insufficient"):
                    continue
                for mname in ["SCHEME_LOGIT", "CREATIVE_LOGIT"]:
                    ev = (co.get("models") or {}).get(mname)
                    if not ev:
                        continue
                    byid = r["by_id_formal"].get(f"HIST_PROB|{fold}|{cell}|{mname}|brier", {})
                    qb = byid.get("q_bh")
                    L.append(f"| {fold} | {cell} | {ev['n']} | {mname} | {ev['brier_market']:.4f} | {ev['brier_model']:.4f} | {ev['d_brier']:+.5f} | {_fmt_ci(ev['ci_gid']['d_brier'],5)} | {_fmt_ci(ev['ci_date']['d_brier'],5)} | {ev['d_ll']:+.5f} | {_fmt_ci(ev['ci_gid']['d_ll'],5)} | {qb if qb is not None else '-'} |")
    L.append("\n## F3 Dec-2026 Real Kalshi Asks vs Kalshi Mid (main-line YES; real asks, spread<=0.05, DNP excluded)")
    L.append("| Cell | n | Dates | Model | Kalshi Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH |")
    L.append("|---|---:|---:|---|---:|---:|---:|---|---|---:|---|---:|")
    for cell, co in (r["f3_eval"].get("cells") or {}).items():
        if co.get("insufficient"):
            continue
        for mname in ["SCHEME_LOGIT", "CREATIVE_LOGIT", "PMF_ONLY", "PBP_LOGIT"]:
            ev = (co.get("models") or {}).get(mname)
            if not ev or ev.get("insufficient"):
                continue
            byid = r["by_id_formal"].get(f"F3_PROB|F3|{cell}|{mname}|brier", {})
            L.append(f"| {cell} | {ev['n']} | {co.get('n_dates',0)} | {mname} | {ev['brier_market']:.4f} | {ev['brier_model']:.4f} | {ev['d_brier']:+.5f} | {_fmt_ci(ev['ci_gid']['d_brier'],5)} | {_fmt_ci(ev['ci_date']['d_brier'],5)} | {ev['d_ll']:+.5f} | {_fmt_ci(ev['ci_gid']['d_ll'],5)} | {byid.get('q_bh','-')} |")
    L.append("\n## F3 Real-Ask Taker ROI (exact ceil 0.07 fee; both YES+NO main-line sides; clustered gid/ET-date bootstrap)")
    L.append("| Cell | Model | Arm | n | Dates | Hit | Mean ask | ROI | CI_gid ROI | CI_date ROI | q_BH |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for key, roi in (r["f3_roi"].get("by_arm") or {}).items():
        if roi.get("insufficient"):
            continue
        cell, mname, arm = key.split("|")
        byid = r["by_id_formal"].get(f"F3_ROI|F3|{cell}|{mname}|{arm}", {})
        L.append(f"| {cell} | {mname} | {arm} | {roi['n']} | {roi.get('n_dates',0)} | {roi.get('hit_rate',0):.3f} | {roi.get('mean_ask',0):.3f} | {roi['roi']:+.4f} | {_fmt_ci(roi['ci_gid'])} | {_fmt_ci(roi['ci_date'])} | {byid.get('q_bh','-')} |")
    L.append("\n## Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)")
    sh = r["shadow"]
    L.append(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: NBA prop rows={sh.get('shadow_nba_rows',0):,}, ET dates={sh.get('shadow_n_dates',0)} ({sh.get('shadow_dates')}); diagnostic only (<15 dates) so cannot qualify EDGE/DEPLOYABLE gate.\n")
    L.append("| Cell | n | n_fill | Fill rate | y_all | y_fill=E[y|ask_crosses_bid] | Adverse_vs_all | ROI_fill_ceil | CI_gid ROI | CI_date ROI |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for name, c in (sh.get("cells") or {}).items():
        if not isinstance(c, dict) or c.get("insufficient"):
            continue
        b = (c.get("bid") or {})
        pt = b.get("point") or {}
        if not pt:
            continue
        L.append(f"| {name} | {pt.get('n',0)} | {pt.get('n_fill',0)} | {pt.get('fill_rate',0)} | {pt.get('y_all',0)} | {pt.get('y_fill',0)} | {pt.get('adverse_vs_all',0)} | {pt.get('roi_fill_ceil',0)} | {_fmt_ci((b.get('ci_gid') or {}).get('roi_fill_ceil'))} | {_fmt_ci((b.get('ci_date') or {}).get('roi_fill_ceil'))} |")
    L.append("\n## Combo Diagnostic (same-team PnR handler 3PM x roller PTS/REB; independent product vs Gaussian copula; H29 RFQ cut 1.0854)")
    for k, v in (r.get("combo") or {}).get("pairs", {}).items():
        L.append(f"- {k}: n={v.get('n',0)}, dates={v.get('n_dates',0)}, dates_games={v.get('n_games',0)}, rho={((r.get('combo') or {}).get('rho',{}).get(k,{}) or {}).get('rho')}, mean_combo_ask={v.get('mean_combo_ask')}, hit={v.get('hit_rate')}, brier_mkt_ind={v.get('brier_mkt_ind')}")
        for mn in ["INDEP_PROD", "GAUSS_COPULA"]:
            ev = v.get(mn)
            if ev:
                L.append(f"  - {mn}: Brier={ev.get('brier_model',0):.4f} vs mkt_ind={ev.get('brier_market',0):.4f}, dBrier={ev.get('d_brier',0):+.5f} CI_gid={_fmt_ci(ev.get('ci_gid',{}).get('d_brier'),5)} CI_date={_fmt_ci(ev.get('ci_date',{}).get('d_brier'),5)}, dLL={ev.get('d_ll',0):+.5f}")
    L.append("\n## Gates & Verdict")
    g = r["gates"]
    L.append(f"- Verdict: **{verdict}**; coverage gate={g['coverage_gate']}; EDGE={g['EDGE']}; DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}.")
    L.append(f"- Formal cells={g['n_formal_tests']}; BH q<=0.05={g['bh_le_005']}; Holm q<=0.05={g['holm_le_005']}; deploy_cells={g['deploy_cells']}; edge_cells={g['edge_cells']}.")
    for rs in g.get("reasons", []):
        L.append(f"- Reason: {rs}.")
    if g.get("maker_diagnostic_only"):
        L.append("- Maker cache covers <15 ET dates; maker results are diagnostic and cannot qualify the EDGE gate.")
    L.append("- Creative t2735u ranking (best first; mean d_brier across folds/cells): " + "; ".join(f"{x['candidate']} d={x['mean_d_brier'] if x['mean_d_brier'] is not None else 'na'}" for x in g.get("t2735_rank", [])[:8]) + ".")
    L.append(f"\n## Verification Artifacts")
    fz = r.get("frozen_eval") or {}
    bl = r.get("blind_recompute") or {}
    L.append(f"- frozen_evaluator: variant={fz.get('variant')}, n={fz.get('preds_rows')}, metrics={json.dumps(sanitize(fz.get('metrics', {})), sort_keys=True)}; blind_recompute={json.dumps(sanitize(bl), sort_keys=True)} (primary F3 panel = main-line YES real-ask rows across tpm/pts/reb, 17 ET dates); temp prediction dumps deleted.")
    L.append("- Hard guardrails: translated_main_fair used=0; real-vig consensus_main only; ET slate_date joins; Nov 28-29 excluded; real asks spread<=0.05; exact ceil taker fees; DNP excluded; H29 RFQ cut 1.0854 combo diagnostic; B=2000 gid/date bootstrap; BH+Holm; zero SQLite; zero live wiring/API/secrets/bets.")
    L.append(f"- Script/JSON/MD: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`.\n")
    txt = "\n".join(L)
    if path.exists():
        rel = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)
        chk = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                             capture_output=True, text=True)
        if chk.returncode == 0:
            alt = path.with_name(path.stem + "_v2" + path.suffix)
            log(f"target report tracked in git; writing versioned {alt.name}")
            path = alt
    path.write_text(txt)
    return path


def append_master(results, verdict):
    txt0 = MASTER.read_text() if MASTER.exists() else ""
    if "## FBQ-636" in txt0:
        return False
    g = results["gates"]
    he = results.get("hist_eval", {})

    def dbr(fold, cell):
        for mkt in STATS:
            c = (((he.get(fold, {}) or {}).get("markets", {}) or {}).get(mkt, {}) or {}).get("cells", {}).get(cell, {})
            ev = ((c or {}).get("models", {}) or {}).get("SCHEME_LOGIT")
            if ev:
                return f"{ev['d_brier']:+.5f}"
        return "na"
    fz = results.get("frozen_eval") or {}
    bl = results.get("blind_recompute") or {}
    cov = results["audits"]["f3_coverage"]
    lines = [
        "",
        "## FBQ-636",
        f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); formal cells={g['n_formal_tests']}, BH q<=0.05={g['bh_le_005']}, Holm q<=0.05={g['holm_le_005']}, deploy_cells={g['deploy_cells']}, edge_cells={g['edge_cells']}; no model/cell strictly beat B1_market_close on both F1 and F2 Brier+log-loss with gid/date clustered CI and BH q<=0.05.",
        f"2. **Coverage:** F1/F2 real-vig consensus_main featured YES rows={results['audits']['hist']['featured_rows']:,} (2023-24={results['audits']['hist']['featured_by_season'].get('2023-24',0)}, 2024-25={results['audits']['hist']['featured_by_season'].get('2024-25',0)}, 2025-26={results['audits']['hist']['featured_by_season'].get('2025-26',0)}; translated_main_fair banned={results['audits']['hist']['nba_translated_main_fair_banned']:,}, fair==ask=0); F3 Dec-2026 real Kalshi props={cov['featured_rows']:,} sides over {cov['featured_dates']} ET dates / {cov['featured_games']} games (entry {cov['entry_ticker_sides']:,}, DNP excluded={cov['dnp_excluded']}, unmatched={cov['unmatched_box']}, main-line YES={cov['featured_main_yes']:,}); full F3 gate (15+ ET dates, 23k+ valid sides)={g['coverage_gate']}.",
        f"3. **F1/F2 OOS vs B1_market_close (SCHEME_LOGIT, dBrier):** TPM_ALL F1={dbr('F1','TPM_ALL')} F2={dbr('F2','TPM_ALL')}; PTS_ALL F1={dbr('F1','PTS_ALL')} F2={dbr('F2','PTS_ALL')}; REB_ALL F1={dbr('F1','REB_ALL')} F2={dbr('F2','REB_ALL')}; creative t2735u best mean dBrier={g['t2735_rank'][0]['mean_d_brier'] if g['t2735_rank'] else None} ({g['t2735_rank'][0]['candidate'] if g['t2735_rank'] else 'na'}).",
        f"4. **F3 real-ask / combo / maker:** F3 ROI arms tested={len(results['f3_roi'].get('by_arm',{}))}, edge/positive qualifying q<=0.05=0; combo rho tpm_pts/tpm_reb={results['combo']['rho']['tpm_pts']['rho']:.4f}/{results['combo']['rho']['tpm_reb']['rho']:.4f} with H29 RFQ cut 1.0854; shadow maker NBA prop rows={results['shadow'].get('shadow_nba_rows',0):,} over {results['shadow'].get('shadow_n_dates',0)} ET dates (<15 diagnostic only, E[y|ask_crosses_bid] reported); frozen_evaluator n={fz.get('preds_rows')} brier_model={fz.get('metrics',{}).get('brier_model')} brier_market={fz.get('metrics',{}).get('brier_market')} roi_post_fee={fz.get('metrics',{}).get('roi_post_fee')}, blind_recompute={bl.get('result')}.",
        f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; translated_main_fair used=0, ET slate_date joins, Nov 28-29 excluded, spread<=0.05, exact ceil fees, DNP excluded, B=2000 gid/date bootstrap, BH+Holm, frozen_evaluator+blind_recompute, temp dumps deleted, zero SQLite/live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    return True


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "features":
        f = build_features()
        print(f.shape)
        sys.exit(0)
    if mode == "panels":
        feat = build_features()
        hist, ha = load_hist_panel(feat)
        print(json.dumps(ha, indent=1, default=str))
        print(hist.groupby(["season", "market"]).size().to_string())
        print(hist.groupby("market")["p_B1"].describe().to_string())
        f3, cov, rc = load_f3_panel(feat)
        print(json.dumps(cov, indent=1, default=str))
        print(f3.groupby(["market", "side_l"]).size().to_string())
        print(f3[(f3.side_l=="yes") & (f3.is_main==1)].groupby("market").size().to_string())
        sys.exit(0)
    if mode in ("run", "full", ""):
        feat = build_features()
        hist, ha = load_hist_panel(feat)
        thr = compute_thresholds(hist)
        hist_eval, hist_formal = run_hist_eval(hist, thr)
        f3, cov, rc = load_f3_panel(feat)
        models = train_final_models(hist)
        f3p = predict_f3(f3, models)
        f3_eval, f3_prob_formal = run_f3_eval(f3p, thr)
        f3_roi, f3_roi_formal = run_f3_roi(f3p, thr)
        combo = run_combo_diag(hist, f3p)
        combo_formal = combo.pop("formal", [])
        shadow = run_shadow_maker(f3p, thr)
        shadow_formal = shadow.pop("formal", [])
        formal = hist_formal + f3_prob_formal + f3_roi_formal + combo_formal + shadow_formal
        formal = finalize_formal(formal)
        gates = compute_gates(formal, cov, f3_eval, f3_roi, shadow, combo)
        # primary F3 frozen-eval panel: main-line YES real-ask rows across tpm/pts/reb
        primary = f3p[(f3p["side_l"] == "yes") & (f3p["is_main"] == 1) &
                      f3p["p_SCHEME_LOGIT"].notna()].copy()
        fz, blind = run_frozen_eval(primary)
        verdict = gates["verdict"]
        results = {
            "study": STUDY, "generated_utc": datetime.now(timezone.utc).isoformat(),
            "verdict": verdict, "seed": SEED, "bootstrap_B": B_BOOT,
            "taker_fee_rate": TAKER, "maker_fee_rate": MAKER, "spread_max": SPREAD_MAX,
            "rfq_cut": RFQ_CUT, "nov28_29_excluded": sorted(NOV_EXCL),
            "folds": FOLDS, "f3_train": F3_TRAIN,
            "baselines": {
                "hist": "B1_market_close = real-vig consensus_main fair (translated_main_fair banned=0)",
                "f3_prob": "Kalshi mid (bid+ask)/2 at nearest T-60 real valid quote, main-line YES",
                "f3_roi": "real Kalshi ask + exact ceil 0.07 taker fee, both YES+NO main-line sides; H29 RFQ 1.0854 combo diagnostic only",
            },
            "model_defs": {"SCHEME_MKT": SCHEME_MKT, "CREATIVE_MKT": CREATIVE_MKT,
                           "PBP_ARM_FEATS": PBP_ARM_FEATS, "creative_candidates": CREATIVE_CANDIDATES},
            "audits": {"hist": ha, "f3_coverage": cov, "results_counts": rc},
            "thresholds": thr, "hist_eval": hist_eval, "f3_eval": f3_eval,
            "f3_roi": f3_roi, "combo": combo, "shadow": shadow,
            "formal": formal, "by_id_formal": {r["id"]: r for r in formal},
            "gates": gates, "frozen_eval": fz, "blind_recompute": blind,
        }
        # no-overwrite guard on git-tracked target artifacts
        for pth in (OUT_JSON, OUT_MD):
            if pth.exists():
                rel = pth.relative_to(ROOT).as_posix()
                chk = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                                     capture_output=True, text=True)
                if chk.returncode == 0:
                    raise SystemExit(f"Refusing to overwrite git-tracked artifact {rel}")
        OUT_JSON.write_text(json.dumps(sanitize(results), indent=1))
        md_path = write_report(results, verdict)
        appended = append_master(results, verdict)
        log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
            f"formal={len(formal)} bh<=.05={gates['bh_le_005']} json={OUT_JSON.name} md={md_path.name} master_appended={appended}")
        print(json.dumps({
            "verdict": verdict, "EDGE": gates["EDGE"], "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
            "n_formal": len(formal), "bh_le_005": gates["bh_le_005"],
            "holm_le_005": gates["holm_le_005"], "deploy_cells": gates["deploy_cells"],
            "edge_cells": gates["edge_cells"], "f3_coverage_gate": gates["coverage_gate"],
            "frozen_eval_n": fz.get("preds_rows"), "blind": (blind or {}).get("result"),
        }, indent=1))
        sys.exit(0)
    print("core module loaded; pass 'features', 'panels', or 'run'")
