#!/usr/bin/env python3
"""FBQ-574: Branching FBQ-550 (Fixing r=0.037 Box-Proxy Failure):
Direct PBP Spatial Corner-3 Allowed, Backup-Center Rim-Protection Drop-Off &
Star Drive-and-Kick Assisted-3PM Engine -> Role-Player 3PM and Rim-Scorer PTS.

Research only. Strictly read-only inputs (derived parquet/pickle/json/jsonl +
read-only DuckDB scan of quote_time_log/results.jsonl). No SQLite opened, no bets,
no live APIs, no secrets, no live wiring. Writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-574"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq574_feat_nba_true_pbp_spatial_corner3_rim_dropoff"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
FWD_PATH = HERE / "fs_parlay_forward_legs.parquet"
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
TG_PATH = ROOT / "data/nba_factors/team_games.pkl"
ESPN_JSONL = ROOT / "research/matchup_features/phase5_player_perf/cache/espn.jsonl"
PLAYER_SHOT = HERE / "ppa001_cache/player_shot.parquet"
PLAYER_SHOT_2026 = HERE / "ppa001_cache/player_shot_2026.parquet"
BOX_GLOBS = [str(ROOT / "data/raw/nba_v2/box/*.json"),
             str(ROOT / "data/raw/nba_box/*.json")]
RAW_SUMMARY_GLOBS = [str(ROOT / "data/raw/nba_v2/summary/*.json"),
                     str(ROOT / "research/nba_specialist/blowout_mixture/cache/summary/*.json")]
SLIM_SUMMARY_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
TMP_PREDS = HERE / "_fbq574_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq574_tmp_claim.json"
TMP_EVAL = HERE / "_fbq574_tmp_eval.json"

# Reuse verified FBQ-550 primitives (bootstrap, offset logit, box builder, fees).
_spec = importlib.util.spec_from_file_location(
    "fbq550_base", str(HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"))
FB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(FB)
FB.STUDY = STUDY

norm_name = FB.norm_name
norm_team = FB.norm_team
pos_group = FB.pos_group
sigmod = FB.sigmoid
fee_ceil = FB.fee_ceil
taker_fee = FB.taker_fee
maker_fee = FB.maker_fee
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
sanitize = FB.sanitize
fmt = FB.fmt
pct = FB.pct
fmt_ci = FB.fmt_ci
pct_ci = FB.pct_ci
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
boot_diff_means = FB.boot_diff_means
OffsetLogit = FB.OffsetLogit

SEED = 5742026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
PROP_SERIES = ["KXNBA3PT", "KXNBAPTS"]
SERIES_STAT = {"KXNBA3PT": "tpm", "KXNBAPTS": "pts"}
STATS = ["tpm", "pts"]
STAR_USG = 0.13
ROLE_MIN = 12.0
ROLE_TPA = 1.5
RIM_MIN = 12.0
RIM_SHARE_MIN = 0.35
RIM_ATT_MIN = 2.5
C_MODEL = 0.05
MIN_SD_TPM = 0.5
THR_Q = 0.60
LEAGUE_RIM_FG = 0.62
LEAGUE_C3_SHARE = 0.31

HIST_CELLS = [
    "T3_YES_35_70", "T3_HL_35_65", "T3_ROLE_YES_35_70", "T3_ROLE_HIGH_C3",
    "T3_ROLE_STAR_AST3", "T3_ROLE_BACKUP_DROP",
    "PTS_YES_35_70", "PTS_HL_35_65", "PTS_RIM_YES_35_70", "PTS_RIM_SOFT_RIM",
    "PTS_RIM_BACKUP_DROP", "PTS_RIM_STAR_GRAV",
]
F3_CELLS = HIST_CELLS + [
    "T3_ALL_LINES_YES_35_70", "T3_ALT_YES_35_70",
    "PTS_ALL_LINES_YES_35_70", "PTS_ALT_YES_35_70",
]

BASE_BOX_FEATS = list(FB.GRAVITY_FEATS)
PBP_ESPN_FEATS = [
    "team_pbp_rim_fg10", "team_pbp_rim_freq10", "team_pbp_3pa_share10",
    "team_pbp_3pa_rate10", "team_pbp_3pm_rate10", "team_pbp_rim_rate10",
    "opp_pbp_rim_fg10", "opp_pbp_rim_freq10", "opp_pbp_3pa_share10",
    "opp_pbp_3pa_rate10", "opp_pbp_3pm_rate10", "opp_pbp_rim_rate10",
    "player_pbp_rim_share10", "player_pbp_rim_fg10", "player_pbp_3pa_share10",
    "player_pbp_rim_a_mean10", "player_pbp_rim_rate36_10", "player_pbp_3pa_rate36_10",
]
PBP_DIRECT_HYBRID = [
    "opp_pbp_def_c3_share10", "opp_pbp_def_c3_rate10", "opp_pbp_def_c3_fg10",
    "team_pbp_c3_share10", "team_pbp_c3_rate10",
    "star_pbp_ast3pm_rate10", "star_pbp_ast3pm_share10", "team_pbp_ast3pm_rate10",
    "player_pbp_c3_share_prior10", "player_pbp_ast3pm_prior10",
    "backup_c_min_share_prior10", "pbp_backup_rim_dropoff10",
]
PBP_DERIVED = [
    "rim_scorer", "role_x_opp_c3_share", "role_x_corner3_rate",
    "role_x_star_ast3", "rim_x_opp_rim_fg", "rim_x_backup_drop",
    "rim_x_rim_freq", "rim_x_star_grav",
]
PBP_HYBRID_FEATS = list(dict.fromkeys(BASE_BOX_FEATS + PBP_ESPN_FEATS + PBP_DIRECT_HYBRID + PBP_DERIVED))
PBP_DIRECT_EXTRA = [
    "opp_pbp_def_c3_share10", "opp_pbp_def_c3_rate10",
    "star_pbp_ast3pm_rate10_direct", "team_pbp_ast3pm_rate10_direct",
    "pbp_backup_rim_dropoff_direct10", "opp_pbp_rim_fg_primary10",
    "opp_pbp_rim_fg_backup10", "backup_c_min_share_prior10",
    "player_pbp_c3_share_prior10", "player_pbp_ast3pm_prior10",
]
PBP_DIRECT_FEATS = list(dict.fromkeys(BASE_BOX_FEATS + PBP_ESPN_FEATS + PBP_DIRECT_EXTRA))

CREATIVE_CANDIDATES = [
    "opp_pbp_def_c3_share10", "opp_pbp_def_c3_rate10", "opp_pbp_rim_fg10",
    "opp_pbp_rim_freq10", "pbp_backup_rim_dropoff10", "star_pbp_ast3pm_rate10",
    "player_pbp_rim_share10", "role_x_opp_c3_share", "role_x_corner3_rate",
    "role_x_star_ast3", "rim_x_opp_rim_fg", "rim_x_backup_drop",
    "rim_x_rim_freq", "rim_x_star_grav",
]
BOX_MODEL = "BOX_LOGIT"
HYB_MODEL = "PBP_HYBRID_LOGIT"
DIR_MODEL = "PBP_DIRECT_LOGIT"
VARIANT = "FBQ574_PBP_HYBRID_YES_35_70_PRIMARY_F3_OOS"
FAMILY = "FBQ574_NBA_PBP_CORNER3_RIM_DROPOFF"


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


# ======================================================================
# Results & extra box features
# ======================================================================
def load_results_map():
    rc = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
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
            elif rr == "scalar":
                rc["scalar"] += 1
            elif rr == "void":
                rc["void"] += 1
            else:
                rc["other"] += 1
    return res, rc


def add_extra_box_features(pg_all, feat_df):
    pg = pg_all[pg_all["played"] == 1].copy()
    for c in ["min", "pts", "tpm", "tpa", "fga", "fta", "tov", "ast", "reb"]:
        pg[c] = pd.to_numeric(pg.get(c), errors="coerce").fillna(0.0)
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = pg.groupby("pid", sort=False)
    mins = pg["min"].replace(0, np.nan)
    pg["pts_rate"] = (pg["pts"] / mins * 36.0).fillna(0.0)
    ext = pd.DataFrame({"gid": pg["gid"].astype(str), "pid": pg["pid"].astype(str)})
    ext["prior_pts_mean"] = gp["pts"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).values
    ext["prior_pts_sd"] = gp["pts"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std(ddof=1)).values
    ext["prior_pts_rate"] = gp["pts_rate"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).values
    ext = ext.drop_duplicates(["gid", "pid"])
    feat_df = feat_df.copy()
    feat_df["gid"] = feat_df["gid"].astype(str)
    feat_df["pid"] = feat_df["pid"].astype(str)
    for c in ["prior_pts_mean", "prior_pts_sd", "prior_pts_rate"]:
        if c in feat_df.columns:
            feat_df = feat_df.drop(columns=[c])
    feat_df = feat_df.merge(ext, on=["gid", "pid"], how="left")
    if "prior_pts_mean" not in feat_df.columns:
        feat_df["prior_pts_mean"] = np.nan
    return feat_df


# ======================================================================
# Direct PBP aggregate shot zones from ESPN cache (2023-24..2025-26)
# ======================================================================
def parse_espn_pbp(pg_all, tg_all):
    grid = tg_all[["gid", "team", "opp", "date_et", "season", "date_ord", "poss"]].copy()
    grid["gid"] = grid["gid"].astype(str)
    grid["team"] = grid["team"].map(norm_team)
    grid["opp"] = grid["opp"].map(norm_team)
    grid = grid.drop_duplicates(["gid", "team"])
    meta = grid[["gid", "date_et", "season", "date_ord"]].drop_duplicates("gid")
    trows, prows = [], []
    for line in open(ESPN_JSONL):
        try:
            r = json.loads(line)
        except Exception:
            continue
        g = str(r.get("gid", ""))
        for tm, z in (r.get("team") or {}).items():
            trows.append(dict(gid=g, team=norm_team(tm), **z))
        for pid, z in (r.get("player") or {}).items():
            prows.append(dict(gid=g, pid=str(pid), **z))
    T = pd.DataFrame(trows)
    P = pd.DataFrame(prows)
    T["gid"] = T["gid"].astype(str)
    T["team"] = T["team"].map(norm_team)
    zone_cols = ["rim_a", "rim_m", "s2_a", "s2_m", "l2_a", "l2_m", "z3_a", "z3_m"]
    for c in zone_cols:
        if c not in T.columns:
            T[c] = 0.0
        T[c] = pd.to_numeric(T[c], errors="coerce").fillna(0.0)
    T["fga"] = T[["rim_a", "s2_a", "l2_a", "z3_a"]].sum(axis=1)
    T["rim_fg_g"] = np.where(T["rim_a"] > 0, T["rim_m"] / T["rim_a"], np.nan)
    T["rim_freq_g"] = np.where(T["fga"] > 0, T["rim_a"] / T["fga"], np.nan)
    T["z3_share_g"] = np.where(T["fga"] > 0, T["z3_a"] / T["fga"], np.nan)
    T["z3_fg_g"] = np.where(T["z3_a"] > 0, T["z3_m"] / T["z3_a"], np.nan)
    T["s2_share_g"] = np.where(T["fga"] > 0, T["s2_a"] / T["fga"], np.nan)
    T["l2_share_g"] = np.where(T["fga"] > 0, T["l2_a"] / T["fga"], np.nan)
    T = T.merge(meta, on="gid", how="left")
    T = T.merge(grid[["gid", "team", "opp", "poss"]], on=["gid", "team"], how="left")
    T["poss"] = pd.to_numeric(T.get("poss"), errors="coerce").fillna(100.0).replace(0, 100.0)
    T["rim_rate_g"] = T["rim_a"] / T["poss"] * 100.0
    T["z3_rate_g"] = T["z3_a"] / T["poss"] * 100.0
    T["z3m_rate_g"] = T["z3_m"] / T["poss"] * 100.0
    # opponent current-game shot zones -> team defensive allowed in that game
    opp_map = grid[["gid", "team", "opp"]].copy()
    T = T.drop(columns=["opp"]).merge(opp_map, on=["gid", "team"], how="left")
    own_cur = T[["gid", "team", "rim_fg_g", "rim_freq_g", "z3_share_g", "z3_fg_g",
                 "rim_rate_g", "z3_rate_g", "z3m_rate_g", "s2_share_g", "l2_share_g"]].copy()
    own_cur = own_cur.rename(columns={"team": "opp",
                                      "rim_fg_g": "def_rim_fg_g", "rim_freq_g": "def_rim_freq_g",
                                      "z3_share_g": "def_3pa_share_g", "z3_fg_g": "def_z3_fg_g",
                                      "rim_rate_g": "def_rim_rate_g", "z3_rate_g": "def_3pa_rate_g",
                                      "z3m_rate_g": "def_3pm_rate_g",
                                      "s2_share_g": "def_s2_share_g", "l2_share_g": "def_l2_share_g"})
    T = T.merge(own_cur, on=["gid", "opp"], how="left")
    T = T.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    g = T.groupby("team", sort=False)
    roll_map = {
        "team_pbp_rim_fg10": "rim_fg_g", "team_pbp_rim_freq10": "rim_freq_g",
        "team_pbp_3pa_share10": "z3_share_g", "team_pbp_3pa_rate10": "z3_rate_g",
        "team_pbp_3pm_rate10": "z3m_rate_g", "team_pbp_rim_rate10": "rim_rate_g",
        "opp_pbp_rim_fg10": "def_rim_fg_g", "opp_pbp_rim_freq10": "def_rim_freq_g",
        "opp_pbp_3pa_share10": "def_3pa_share_g", "opp_pbp_3pa_rate10": "def_3pa_rate_g",
        "opp_pbp_3pm_rate10": "def_3pm_rate_g", "opp_pbp_rim_rate10": "def_rim_rate_g",
    }
    for out_c, src in roll_map.items():
        T[out_c] = g[src].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    own_cols = ["gid", "team", "date_et", "season"] + [k for k in roll_map if k.startswith("team_")]
    own = T[own_cols].copy()
    def_cols = ["gid", "team", "date_et", "season"] + [k for k in roll_map if k.startswith("opp_")]
    ded = T[def_cols].copy().rename(columns={"team": "opp"})

    # player PBP shot profile (all 2023-24..2025-26 games)
    P["gid"] = P["gid"].astype(str)
    P["pid"] = P["pid"].astype(str)
    for c in zone_cols:
        if c not in P.columns:
            P[c] = 0.0
        P[c] = pd.to_numeric(P[c], errors="coerce").fillna(0.0)
    pf = pg_all[["gid", "pid", "min", "posg", "date_et", "season", "date_ord"]].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf = pf.drop_duplicates(["gid", "pid"])
    P = P.merge(pf[["gid", "pid", "min", "posg", "date_et", "season", "date_ord"]],
                on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    P["min"] = pd.to_numeric(P.get("min"), errors="coerce")
    P["fga"] = P[["rim_a", "s2_a", "l2_a", "z3_a"]].sum(axis=1)
    P["rim_share_g"] = np.where(P["fga"] > 0, P["rim_a"] / P["fga"], np.nan)
    P["rim_fg_g"] = np.where(P["rim_a"] > 0, P["rim_m"] / P["rim_a"], np.nan)
    P["z3_share_g"] = np.where(P["fga"] > 0, P["z3_a"] / P["fga"], np.nan)
    P["rim_rate36_g"] = np.where(P["min"] > 0, P["rim_a"] / P["min"] * 36.0, np.nan)
    P["z3_rate36_g"] = np.where(P["min"] > 0, P["z3_a"] / P["min"] * 36.0, np.nan)
    P["date_ord"] = pd.to_numeric(P["date_ord"], errors="coerce")
    P = P.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = P.groupby("pid", sort=False)
    p_roll = {
        "player_pbp_rim_share10": "rim_share_g", "player_pbp_rim_fg10": "rim_fg_g",
        "player_pbp_3pa_share10": "z3_share_g", "player_pbp_rim_a_mean10": "rim_a",
        "player_pbp_rim_rate36_10": "rim_rate36_g", "player_pbp_3pa_rate36_10": "z3_rate36_g",
        "player_pbp_fga_mean10": "fga",
    }
    for out_c, src in p_roll.items():
        P[out_c] = gp[src].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    P["player_pbp_n10"] = gp["fga"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    keep = ["gid", "pid", "date_et", "season"] + list(p_roll.keys()) + ["player_pbp_n10"]
    player = P[keep].copy()
    log(f"ESPN PBP aggregates: team_games={len(T):,}, player_games={len(P):,}, "
        f"seasons={sorted(T['season'].dropna().astype(str).unique().tolist())}")
    return {"own": own, "def": ded, "player": player, "team_all": T}


# ======================================================================
# Full-PBP text parse (2025-26 slim + 2026-27 raw): corner-3, assists, stints
# ======================================================================
def build_box_context(pg_all, team_df):
    box = pg_all.copy()
    for c in ["min", "starter", "played"]:
        box[c] = pd.to_numeric(box.get(c), errors="coerce").fillna(0.0)
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["team"] = box["team"].map(norm_team)
    box["posg"] = box["posg"].fillna("").astype(str).str.upper().str[0]
    box["date_ord"] = pd.to_numeric(box["date_ord"], errors="coerce")
    posg_map = {}
    for pid, s in box.groupby("pid")["posg"]:
        vals = [v for v in s.dropna().astype(str) if v]
        if vals:
            posg_map[pid] = pd.Series(vals).mode().iloc[0]
    starters_map = {}
    for (g, t), sub in box[box["starter"] == 1].groupby(["gid", "team"]):
        starters_map[(g, t)] = set(sub["pid"].astype(str))
    centers_map = {}
    for (g, t), sub in box[box["posg"] == "C"].groupby(["gid", "team"]):
        centers_map[(g, t)] = set(sub["pid"].astype(str))
    # causal primary center (highest prior-10 box minutes among centers)
    cbox = box[(box["posg"] == "C") & (box["played"] == 1)].copy()
    team_games = box[["team", "gid", "date_ord"]].drop_duplicates().sort_values(["team", "date_ord", "gid"])
    cur_c = cbox.groupby(["gid", "team"])["min"].sum()
    cur_by_pid = cbox.groupby(["gid", "team", "pid"])["min"].sum()
    primary_center = {}
    backup_rows = []
    for team, gdf in team_games.groupby("team", sort=False):
        gids = gdf["gid"].tolist()
        tcm = cbox[cbox["team"] == team].pivot_table(index="gid", columns="pid", values="min", aggfunc="sum")
        tcm = tcm.reindex(gids).fillna(0.0)
        if tcm.shape[1] == 0:
            roll = None
        else:
            roll = tcm.rolling(10, min_periods=1).sum().shift(1)
        for i, g in enumerate(gids):
            pid = ""
            if roll is not None:
                row = roll.iloc[i]
                if row.notna().any() and row.max() > 0:
                    pid = str(row.idxmax())
            if not pid:
                cur = box[(box["gid"] == g) & (box["team"] == team) & (box["posg"] == "C")]
                sc = cur[cur["starter"] == 1]
                if len(sc):
                    pid = str(sc.iloc[0]["pid"])
                elif len(cur):
                    pid = str(cur.iloc[0]["pid"])
            primary_center[(g, team)] = pid
            tot = float(cur_c.get((g, team), 0.0) or 0.0)
            if tot > 0:
                b = 0.0
                if len(cur_by_pid) and (g, team) in cur_by_pid.index.droplevel(2):
                    pass
                sub = cbox[(cbox["gid"] == g) & (cbox["team"] == team) & (cbox["pid"] != pid)]
                b = float(sub["min"].sum())
                sh = b / tot
            else:
                sh = np.nan
            backup_rows.append(dict(gid=g, team=team, date_ord=float(gdf.iloc[i]["date_ord"]),
                                    backup_c_min_share=sh))
    bk = pd.DataFrame(backup_rows)
    if len(bk):
        bk = bk.sort_values(["team", "date_ord", "gid"])
        bk["backup_c_min_share_prior10"] = bk.groupby("team", sort=False)["backup_c_min_share"].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    star_map = {}
    if len(team_df):
        sm = team_df[["gid", "team", "star_pid"]].copy()
        sm["gid"] = sm["gid"].astype(str)
        sm["team"] = sm["team"].map(norm_team)
        for r in sm.drop_duplicates(["gid", "team"]).itertuples(index=False):
            star_map[(r.gid, r.team)] = str(r.star_pid) if pd.notna(r.star_pid) else ""
    return {"posg_map": posg_map, "starters_map": starters_map, "centers_map": centers_map,
            "primary_center": primary_center, "backup_df": bk, "star_map": star_map,
            "box": box}


DIST_RE = re.compile(r"(\d+)[- ]foot")
RIM_WORDS = ("dunk", "layup", "tip", "alley oop", "finger roll", "putback", "floater")


def parse_full_pbp(pg_all, tg_all, team_df):
    ctx = build_box_context(pg_all, team_df)
    posg_map = dict(ctx["posg_map"])
    gmeta = {}
    for r in tg_all.drop_duplicates("gid").itertuples(index=False):
        gmeta[str(r.gid)] = dict(date_et=str(r.date_et)[:10], season=str(r.season),
                                 date_ord=int(r.date_ord), poss=float(r.poss) if pd.notna(r.poss) else 100.0)
    # raw summary paths (union raw + blowout cache), prefer raw
    raw_paths = {}
    for pat in RAW_SUMMARY_GLOBS:
        for p in sorted(glob.glob(pat)):
            try:
                d = json.load(open(p))
            except Exception:
                continue
            hdr = d.get("header") or {}
            g = str(hdr.get("id", "") or "")
            if g and g not in raw_paths:
                raw_paths[g] = p
    slim_paths = {}
    for p in sorted(glob.glob(SLIM_SUMMARY_GLOB)):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        g = str(d.get("id", "") or "")
        if g and g not in raw_paths and g not in slim_paths:
            slim_paths[g] = p

    team_rows = []
    player_rows = []
    stint_valid_games = 0
    n_team_games = 0

    def _process(kind, d, gid):
        nonlocal stint_valid_games, n_team_games
        if kind == "slim":
            raw_date = str(d.get("date", ""))
            season = "2026-27" if raw_date[:10] >= "2026-10-01" else "2025-26"
            tmap = {str(c.get("id")): norm_team(c.get("abbr")) for c in (d.get("competitors") or [])
                    if c.get("id") is not None and c.get("abbr")}
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}
            comps = hdr.get("competitions") or [{}]
            raw_date = str(comps[0].get("date", "") if comps else "")
            season = "2026-27"
            tmap = {}
            bx = d.get("boxscore") or {}
            for t in bx.get("teams") or []:
                tm = t.get("team") or {}
                if tm.get("id") is not None and tm.get("abbreviation"):
                    tmap[str(tm["id"])] = norm_team(tm["abbreviation"])
            plays = d.get("plays") or []
        if not gid or not tmap or not plays:
            return
        try:
            date_et = datetime.fromisoformat(raw_date.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw_date[:10]
        teams = [t for t in set(tmap.values()) if t]
        if len(teams) != 2:
            return
        # starters: box context, with raw boxscore fallback
        starters = {}
        for t in teams:
            starters[t] = set(ctx["starters_map"].get((gid, t), set()))
        if kind == "raw":
            bx = d.get("boxscore") or {}
            for tb in bx.get("players") or []:
                tid = str((tb.get("team") or {}).get("id", ""))
                ab = tmap.get(tid, "")
                if not ab:
                    continue
                st = (tb.get("statistics") or [{}])[0]
                ss = set()
                for a in st.get("athletes") or []:
                    ath = a.get("athlete") or {}
                    pid = str(ath.get("id", "") or "")
                    pos = ((ath.get("position") or {}).get("abbreviation") or "")
                    if pid and pos:
                        posg_map[pid] = pos.upper()[:1] if pos.upper()[:1] in ("G", "F", "C") else "F"
                    if a.get("starter") and not a.get("didNotPlay") and pid:
                        ss.add(pid)
                if not starters.get(ab) and ss:
                    starters[ab] = ss
        valid_start = all(len(starters.get(t, set())) == 5 for t in teams)
        oncourt = {t: set(starters.get(t, set())) for t in teams} if valid_start else None
        invalid_subs = 0
        pcent = {t: ctx["primary_center"].get((gid, t), "") for t in teams}
        centers = {t: set(ctx["centers_map"].get((gid, t), set())) for t in teams}
        # enrich centers from on-court posg for raw/slim
        for t in teams:
            for pid in starters.get(t, set()):
                if posg_map.get(pid) == "C":
                    centers[t].add(pid)
            if pcent[t] and pcent[t] not in centers[t]:
                centers[t].add(pcent[t])
            if not pcent[t]:
                cs = centers[t]
                pcent[t] = next(iter(cs)) if cs else ""
        stars = {t: ctx["star_map"].get((gid, t), "") for t in teams}
        tstat = {t: dict(c3_pa=0, c3_pm=0, t3_pa=0, t3_pm=0, ast3_pm=0, star_ast3pm=0,
                         fga=0, fgm=0, rim_a=0, rim_m=0) for t in teams}
        pstat = {}
        st_rim_m = {t: {"primary": 0.0, "backup": 0.0, "none": 0.0} for t in teams}
        st_rim_a = {t: {"primary": 0.0, "backup": 0.0, "none": 0.0} for t in teams}
        st_shots = {t: {"primary": 0.0, "backup": 0.0, "none": 0.0} for t in teams}

        def _pget(pid, team):
            key = (pid, team)
            if key not in pstat:
                pstat[key] = dict(c3_pa=0, c3_pm=0, t3_pa=0, t3_pm=0, ast3_pm=0,
                                  fga=0, fgm=0, rim_a=0, rim_m=0)
            return pstat[key]

        for pl in plays:
            if kind == "slim":
                typ = str(pl.get("t", "") or "")
                txt = str(pl.get("x", "") or "")
                low = (typ + " " + txt).lower()
                tid = str(pl.get("tm", "") or "")
                ath = pl.get("ath") or []
                if typ.lower() == "substitution":
                    in_pid = str(ath[0]) if len(ath) > 0 else ""
                    out_pid = str(ath[1]) if len(ath) > 1 else ""
                    ab = tmap.get(tid, "")
                    if oncourt is not None and ab in oncourt:
                        if in_pid and out_pid and in_pid != out_pid and out_pid in oncourt[ab] and in_pid not in oncourt[ab]:
                            oncourt[ab].discard(out_pid)
                            oncourt[ab].add(in_pid)
                        else:
                            invalid_subs += 1
                    continue
                is_shot = (("makes" in low or "misses" in low) and "free throw" not in low and
                           any(k in low for k in ("point", "shot", "jumper", "layup", "dunk", "tip",
                                                  "hook", "alley", "floater", "bank")))
                if not is_shot:
                    continue
                shooter = str(ath[0]) if ath else ""
                assister = str(ath[1]) if (len(ath) > 1 and "assist" in low) else ""
                made = ("makes" in low) and ("misses" not in low)
                three = "three point" in low
                dm = DIST_RE.search(low)
                dist = float(dm.group(1)) if dm else None
                corner = bool(three and dist is not None and dist <= 23)
                rim = (not three) and (any(k in low for k in RIM_WORDS) or (dist is not None and dist <= 4))
            else:
                typ = str((pl.get("type") or {}).get("text", "") or "")
                txt = str(pl.get("text", "") or "")
                low = (typ + " " + txt).lower()
                tid = str((pl.get("team") or {}).get("id", "") or "")
                parts = pl.get("participants") or []
                if typ.lower() == "substitution":
                    in_pid = str(((parts[0] or {}).get("athlete") or {}).get("id", "")) if parts else ""
                    out_pid = str(((parts[1] or {}).get("athlete") or {}).get("id", "")) if len(parts) > 1 else ""
                    ab = tmap.get(tid, "")
                    if oncourt is not None and ab in oncourt:
                        if in_pid and out_pid and in_pid != out_pid and out_pid in oncourt[ab] and in_pid not in oncourt[ab]:
                            oncourt[ab].discard(out_pid)
                            oncourt[ab].add(in_pid)
                        else:
                            invalid_subs += 1
                    continue
                if not pl.get("shootingPlay"):
                    continue
                shooter = str(((parts[0] or {}).get("athlete") or {}).get("id", "")) if parts else ""
                assister = str(((parts[1] or {}).get("athlete") or {}).get("id", "")) if len(parts) > 1 else ""
                made = bool(pl.get("scoringPlay")) or ("makes" in low and "misses" not in low)
                pa = pl.get("pointsAttempted")
                three = (pa == 3) or ("three point" in low)
                coord = pl.get("coordinate") or {}
                x = coord.get("x"); y = coord.get("y")
                valid_xy = x is not None and y is not None and -5 <= x <= 55 and -5 <= y <= 60
                dm = DIST_RE.search(low)
                dist = float(dm.group(1)) if dm else None
                corner = bool(three and ((dist is not None and dist <= 23) or
                                         (valid_xy and y <= 14.5 and (x <= 4 or x >= 46))))
                rim = (not three) and (any(k in typ.lower() for k in RIM_WORDS) or
                                       (valid_xy and math.hypot(x - 25.0, y) <= 4.0))
            ab = tmap.get(tid, "")
            if not ab or ab not in tstat:
                continue
            ts = tstat[ab]
            ts["fga"] += 1
            if made:
                ts["fgm"] += 1
            if rim:
                ts["rim_a"] += 1
                if made:
                    ts["rim_m"] += 1
            if three:
                ts["t3_pa"] += 1
                if made:
                    ts["t3_pm"] += 1
                if corner:
                    ts["c3_pa"] += 1
                    if made:
                        ts["c3_pm"] += 1
                if made and assister:
                    ts["ast3_pm"] += 1
                    if stars.get(ab) and assister == stars[ab]:
                        ts["star_ast3pm"] += 1
            if shooter:
                ps = _pget(shooter, ab)
                ps["fga"] += 1
                if made:
                    ps["fgm"] += 1
                if rim:
                    ps["rim_a"] += 1
                    if made:
                        ps["rim_m"] += 1
                if three:
                    ps["t3_pa"] += 1
                    if made:
                        ps["t3_pm"] += 1
                    if corner:
                        ps["c3_pa"] += 1
                        if made:
                            ps["c3_pm"] += 1
                    if made and assister:
                        ps["ast3_pm"] += 1
            if oncourt is not None and len(teams) == 2:
                dteam = teams[0] if teams[1] == ab else teams[1]
                if dteam in oncourt:
                    pc = pcent.get(dteam, "")
                    if pc and pc in oncourt[dteam]:
                        state = "primary"
                    elif any(c in oncourt[dteam] for c in centers.get(dteam, set()) if c != pc):
                        state = "backup"
                    else:
                        state = "none"
                    st_shots[dteam][state] += 1
                    if rim:
                        st_rim_a[dteam][state] += 1
                        # count rim makes against this defense state
                        if made:
                            st_rim_m[dteam][state] += 1
        stint_valid = bool(valid_start and oncourt is not None and invalid_subs == 0 and
                           all(len(oncourt.get(t, set())) == 5 for t in teams))
        if stint_valid:
            stint_valid_games += 1
        n_team_games += len(teams)
        for t in teams:
            ts = tstat[t]
            row = dict(gid=gid, team=t, date_et=date_et, season=season,
                       c3_pa=ts["c3_pa"], c3_pm=ts["c3_pm"], t3_pa=ts["t3_pa"], t3_pm=ts["t3_pm"],
                       ast3_pm=ts["ast3_pm"], star_ast3pm=ts["star_ast3pm"],
                       has_ast=True, stint_valid=stint_valid)
            for state in ("primary", "backup", "none"):
                row[f"rim_a_{state}"] = float(st_rim_a[t][state]) if stint_valid else np.nan
                row[f"rim_m_{state}"] = float(st_rim_m[t][state]) if stint_valid else np.nan
                row[f"shots_{state}"] = float(st_shots[t][state]) if stint_valid else np.nan
            row["shots_total"] = float(sum(st_shots[t].values())) if stint_valid else np.nan
            team_rows.append(row)
        for (pid, t), ps in pstat.items():
            player_rows.append(dict(gid=gid, pid=pid, team=t, date_et=date_et, season=season,
                                    c3_pa=ps["c3_pa"], c3_pm=ps["c3_pm"],
                                    t3_pa=ps["t3_pa"], t3_pm=ps["t3_pm"], ast3_pm=ps["ast3_pm"],
                                    fga=ps["fga"], fgm=ps["fgm"], rim_a=ps["rim_a"], rim_m=ps["rim_m"]))

    n_games = 0
    for g, p in raw_paths.items():
        try:
            d = json.load(open(p))
        except Exception:
            continue
        _process("raw", d, g)
        n_games += 1
    for g, p in slim_paths.items():
        try:
            d = json.load(open(p))
        except Exception:
            continue
        _process("slim", d, g)
        n_games += 1
    team_full = pd.DataFrame(team_rows)
    player_full = pd.DataFrame(player_rows)

    # player_shot cache (2023-24 full, 2024-25 partial) direct corner-3 team/player
    ps_team_list, ps_player_list = [], []
    try:
        ps = pd.read_parquet(PLAYER_SHOT)
        ps["gid"] = ps["gid"].astype(str)
        ps["team"] = ps["team"].map(norm_team)
        ps["date_et"] = ps["date"].astype(str).str[:10]
        for c in ["c3_a", "c3_m", "n3", "m3", "fga", "ast_shot"]:
            ps[c] = pd.to_numeric(ps.get(c), errors="coerce").fillna(0.0)
        tps = ps.groupby(["gid", "team", "date_et", "season"], as_index=False).agg(
            c3_pa=("c3_a", "sum"), c3_pm=("c3_m", "sum"),
            t3_pa=("n3", "sum"), t3_pm=("m3", "sum"), ast_shot=("ast_shot", "sum"))
        tps["season"] = "2023-24"
        tps.loc[tps["date_et"] >= "2024-07-01", "season"] = "2024-25"
        ps_team_list.append(tps)
        # player mapping via fs_nba_base names
        base_nm = pd.read_parquet(BASE_PATH, columns=["pid", "player"]).drop_duplicates("pid")
        base_nm["nk"] = base_nm["player"].map(norm_name)
        nk2pid = base_nm.drop_duplicates("nk").set_index("nk")["pid"].astype(str).to_dict()
        ps["nk"] = ps.get("name", "").map(norm_name)
        ps["pid"] = ps["nk"].map(nk2pid)
        pps = ps.dropna(subset=["pid"]).groupby(
            ["gid", "pid", "date_et", "season"], as_index=False).agg(
            c3_pa=("c3_a", "sum"), c3_pm=("c3_m", "sum"),
            t3_pa=("n3", "sum"), t3_pm=("m3", "sum"), ast3_pm=("c3_m", "sum") if False else ("c3_m", "sum"))
        pps["season"] = "2023-24"
        pps.loc[pps["date_et"] >= "2024-07-01", "season"] = "2024-25"
        pps["ast3_pm"] = np.nan
        ps_player_list.append(pps[["gid", "pid", "date_et", "season", "c3_pa", "c3_pm", "t3_pa", "t3_pm"]])
    except Exception as e:
        log(f"player_shot parse warning: {e}")
    try:
        p26 = pd.read_parquet(PLAYER_SHOT_2026)
        p26["gid"] = p26["gid"].astype(str)
        p26["team"] = p26["team"].map(norm_team)
        p26["date_et"] = p26["date"].astype(str).str[:10]
        for c in ["c3_a", "c3_m", "n3", "m3"]:
            p26[c] = pd.to_numeric(p26.get(c), errors="coerce").fillna(0.0)
        t26 = p26.groupby(["gid", "team", "date_et"], as_index=False).agg(
            c3_pa=("c3_a", "sum"), c3_pm=("c3_m", "sum"),
            t3_pa=("n3", "sum"), t3_pm=("m3", "sum"))
        t26["season"] = "2026-27"
        ps_team_list.append(t26)
    except Exception:
        pass

    if len(ps_team_list):
        ps_team = pd.concat(ps_team_list, ignore_index=True)
        ps_team["source_ps"] = True
        for c in ["ast3_pm", "star_ast3pm", "rim_a_primary", "rim_m_primary", "rim_a_backup",
                  "rim_m_backup", "shots_primary", "shots_backup", "shots_none", "shots_total"]:
            if c not in ps_team.columns:
                ps_team[c] = np.nan
        ps_team["has_ast"] = False
        ps_team["stint_valid"] = False
        team_all = pd.concat([team_full, ps_team[[c for c in team_full.columns if c in ps_team.columns]]],
                             ignore_index=True) if len(team_full) else ps_team
        team_all = team_all.sort_values(["gid", "team", "has_ast"], ascending=[True, True, False])
        team_all = team_all.drop_duplicates(["gid", "team"], keep="first")
    else:
        team_all = team_full.copy()

    player_all = player_full.copy()
    if len(ps_player_list):
        pp = pd.concat(ps_player_list, ignore_index=True)
        for c in ["ast3_pm", "team"]:
            if c not in pp.columns:
                pp[c] = np.nan
        if len(player_all):
            for c in player_all.columns:
                if c not in pp.columns:
                    pp[c] = np.nan
            player_all = pd.concat([player_all, pp[player_all.columns]], ignore_index=True)
        else:
            player_all = pp
        player_all = player_all.drop_duplicates(["gid", "pid"], keep="first")
    if len(player_all):
        player_all["ast3_pm"] = pd.to_numeric(player_all.get("ast3_pm"), errors="coerce")
    log(f"Full PBP parse: games={n_games:,}, team_games={n_team_games:,}, stint_valid_games={stint_valid_games:,}, "
        f"direct_team_rows={len(team_all):,}, direct_player_rows={len(player_all):,}")
    return {"team": team_all, "player": player_all, "stint_valid_games": stint_valid_games,
            "n_games": n_games, "n_team_games": n_team_games, "ctx": ctx}


def build_pbp_tables(pg_all, tg_all, team_df, espn_tabs, full_tabs):
    grid = tg_all[["gid", "team", "opp", "date_et", "season", "date_ord", "poss"]].copy()
    grid["gid"] = grid["gid"].astype(str)
    grid["team"] = grid["team"].map(norm_team)
    grid["opp"] = grid["opp"].map(norm_team)
    grid["poss"] = pd.to_numeric(grid["poss"], errors="coerce").fillna(100.0).replace(0, 100.0)
    grid = grid.drop_duplicates(["gid", "team"]).sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    grid = grid.merge(team_df[["gid", "team", "star_drive_kick_gravity", "star_ast_share",
                               "team_3pm_rate10", "team_3pa_share10", "team_3pa_rate10"]].assign(
        gid=lambda d: d["gid"].astype(str), team=lambda d: d["team"].map(norm_team)).drop_duplicates(["gid", "team"]),
        on=["gid", "team"], how="left")
    # direct full-PBP team table
    ft = full_tabs["team"].copy()
    ft["gid"] = ft["gid"].astype(str)
    ft["team"] = ft["team"].map(norm_team)
    keep_ft = ["gid", "team", "c3_pa", "c3_pm", "t3_pa", "t3_pm", "ast3_pm", "star_ast3pm",
               "has_ast", "stint_valid", "rim_a_primary", "rim_m_primary", "rim_a_backup",
               "rim_m_backup", "shots_primary", "shots_backup", "shots_none", "shots_total"]
    for c in keep_ft:
        if c not in ft.columns:
            ft[c] = np.nan
    ft = ft[keep_ft].drop_duplicates(["gid", "team"])
    grid = grid.merge(ft, on=["gid", "team"], how="left")
    # espn own/def for fallback and features
    grid = grid.merge(espn_tabs["own"].drop(columns=["date_et", "season"], errors="ignore"),
                      on=["gid", "team"], how="left")
    def_espn = espn_tabs["def"].copy()
    def_espn = def_espn.rename(columns={c: "defteam_" + c for c in def_espn.columns if c.startswith("opp_pbp_")})
    grid = grid.merge(def_espn[["gid", "opp"] + [c for c in def_espn.columns if c.startswith("defteam_")]],
                      on=["gid", "opp"], how="left")
    # backup center box exposure
    bk = full_tabs["ctx"]["backup_df"] if full_tabs.get("ctx") else None
    if bk is not None and len(bk):
        grid = grid.merge(bk[["gid", "team", "backup_c_min_share", "backup_c_min_share_prior10"]]
                          .assign(gid=lambda d: d["gid"].astype(str), team=lambda d: d["team"].map(norm_team)),
                          on=["gid", "team"], how="left")
    else:
        grid["backup_c_min_share"] = np.nan
        grid["backup_c_min_share_prior10"] = np.nan
    # direct corner3 share and causal filling per team
    grid["has_c3_direct"] = grid["t3_pa"].notna() & (pd.to_numeric(grid["t3_pa"], errors="coerce") > 0) & grid["c3_pa"].notna()
    grid["c3_share_g"] = np.where(grid["has_c3_direct"],
                                  pd.to_numeric(grid["c3_pa"], errors="coerce") /
                                  pd.to_numeric(grid["t3_pa"], errors="coerce").replace(0, np.nan), np.nan)
    grid["c3_fg_g"] = np.where(pd.to_numeric(grid["c3_pa"], errors="coerce") > 0,
                               pd.to_numeric(grid["c3_pm"], errors="coerce") /
                               pd.to_numeric(grid["c3_pa"], errors="coerce").replace(0, np.nan), np.nan)
    grid = grid.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    est_list, rate_list = [], []
    for team, sub in grid.groupby("team", sort=False):
        last = LEAGUE_C3_SHARE
        est = []
        for idx, r in zip(sub.index, sub.itertuples(index=False)):
            v = getattr(r, "c3_share_g", np.nan)
            if pd.notna(v):
                last = float(np.clip(v, 0.02, 0.70))
            est.append(last)
        # map back
        est_s = pd.Series(est, index=sub.index)
        # own 3PA rate per 100 poss
        has_t3 = sub["t3_pa"].notna() & (sub["t3_pa"] > 0)
        own_rate = np.where(has_t3, pd.to_numeric(sub["t3_pa"], errors="coerce") / sub["poss"] * 100.0,
                            sub["team_pbp_3pa_rate10"].fillna(20.0))
        est_list.append(est_s)
        rate_list.append(pd.Series(est_s.to_numpy(float) * own_rate, index=sub.index))
    grid["c3_share_est_g"] = pd.concat(est_list).sort_index().reindex(grid.index).to_numpy(float)
    grid["c3_rate_est_g"] = pd.concat(rate_list).sort_index().reindex(grid.index).to_numpy(float)
    # opponent current-game corner-3 offense -> team defensive allowed in current game
    opp_cur = grid[["gid", "team", "c3_share_est_g", "c3_rate_est_g", "c3_fg_g"]].copy()
    opp_cur = opp_cur.rename(columns={"team": "opp", "c3_share_est_g": "def_c3_share_g",
                                      "c3_rate_est_g": "def_c3_rate_g", "c3_fg_g": "def_c3_fg_g"})
    grid = grid.merge(opp_cur, on=["gid", "opp"], how="left")
    g = grid.groupby("team", sort=False)
    grid["team_pbp_c3_share10"] = g["c3_share_est_g"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    grid["team_pbp_c3_rate10"] = g["c3_rate_est_g"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    grid["opp_pbp_def_c3_share10"] = g["def_c3_share_g"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    grid["opp_pbp_def_c3_rate10"] = g["def_c3_rate_g"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    grid["opp_pbp_def_c3_fg10"] = g["def_c3_fg_g"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    # direct-only corner3 rolling (NaN where unavailable; ignores NaN observations)
    grid["team_pbp_c3_share10_direct"] = g["c3_share_g"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    # star-assisted 3PM direct & hybrid
    has_ast = grid["has_ast"].fillna(False).astype(bool)
    grid["star_ast3pm_rate_g"] = np.where(has_ast, pd.to_numeric(grid["star_ast3pm"], errors="coerce") /
                                          grid["poss"] * 100.0, np.nan)
    grid["team_ast3pm_rate_g"] = np.where(has_ast, pd.to_numeric(grid["ast3_pm"], errors="coerce") /
                                          grid["poss"] * 100.0, np.nan)
    grid["team_3pm_rate_g"] = np.where(grid["has_c3_direct"], pd.to_numeric(grid["t3_pm"], errors="coerce") /
                                       grid["poss"] * 100.0, np.nan)
    grid["star_ast3pm_share_g"] = np.where(pd.to_numeric(grid["t3_pm"], errors="coerce") > 0,
                                           pd.to_numeric(grid["star_ast3pm"], errors="coerce") /
                                           pd.to_numeric(grid["t3_pm"], errors="coerce"), np.nan)
    grid = grid.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    g = grid.groupby("team", sort=False)
    grid["star_pbp_ast3pm_rate10_direct"] = g["star_ast3pm_rate_g"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    grid["team_pbp_ast3pm_rate10_direct"] = g["team_ast3pm_rate_g"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    grid["star_pbp_ast3pm_share10_direct"] = g["star_ast3pm_share_g"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    grid["star_pbp_ast3pm_rate10"] = grid["star_pbp_ast3pm_rate10_direct"].where(
        grid["star_pbp_ast3pm_rate10_direct"].notna(), grid["star_drive_kick_gravity"].fillna(0.0))
    grid["star_pbp_ast3pm_share10"] = grid["star_pbp_ast3pm_share10_direct"].where(
        grid["star_pbp_ast3pm_share10_direct"].notna(), grid["star_ast_share"].fillna(0.0))
    grid["team_pbp_ast3pm_rate10"] = grid["team_pbp_ast3pm_rate10_direct"].where(
        grid["team_pbp_ast3pm_rate10_direct"].notna(), grid["team_3pm_rate10"].fillna(0.0) * 0.65)
    # backup center rim drop-off direct stints + hybrid exposure fallback
    for c in ["rim_a_primary", "rim_m_primary", "rim_a_backup", "rim_m_backup"]:
        grid[c] = pd.to_numeric(grid.get(c), errors="coerce")
    grid = grid.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    g = grid.groupby("team", sort=False)
    for src in ["rim_a_primary", "rim_m_primary", "rim_a_backup", "rim_m_backup"]:
        grid[src + "_s10"] = g[src].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    grid["opp_pbp_rim_fg_primary10"] = (grid["rim_m_primary_s10"] + LEAGUE_RIM_FG * 15.0) / (grid["rim_a_primary_s10"] + 15.0)
    grid["opp_pbp_rim_fg_backup10"] = (grid["rim_m_backup_s10"] + LEAGUE_RIM_FG * 15.0) / (grid["rim_a_backup_s10"] + 15.0)
    grid["pbp_backup_rim_dropoff_direct10"] = grid["opp_pbp_rim_fg_primary10"] - grid["opp_pbp_rim_fg_backup10"]
    bad_direct = (grid["rim_a_backup_s10"].fillna(0.0) < 5.0) | (grid["rim_a_primary_s10"].fillna(0.0) < 5.0)
    grid.loc[bad_direct, "pbp_backup_rim_dropoff_direct10"] = np.nan
    grid["backup_c_min_share_prior10"] = pd.to_numeric(grid.get("backup_c_min_share_prior10"), errors="coerce")
    team_def_rim10 = pd.to_numeric(grid.get("defteam_opp_pbp_rim_fg10"), errors="coerce")
    grid["opp_pbp_backup_rim_exposure10"] = grid["backup_c_min_share_prior10"] * (team_def_rim10 - LEAGUE_RIM_FG)
    grid["pbp_backup_rim_dropoff10"] = grid["pbp_backup_rim_dropoff_direct10"].where(
        grid["pbp_backup_rim_dropoff_direct10"].notna(), 2.0 * grid["opp_pbp_backup_rim_exposure10"])
    # player direct corner3 share (hybrid causal) + assisted 3PM prior
    pp = full_tabs["player"].copy()
    if len(pp):
        pp["gid"] = pp["gid"].astype(str)
        pp["pid"] = pp["pid"].astype(str)
        pp["date_et"] = pp["date_et"].astype(str).str[:10]
        pp["date_ord"] = pd.to_datetime(pp["date_et"], errors="coerce").map(lambda d: d.toordinal() if pd.notna(d) else np.nan)
        pp = pp[pp["date_ord"].notna()].copy()
        pp["date_ord"] = pp["date_ord"].astype(int)
        pp = pp.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
        pp["c3_share_g"] = np.where(pd.to_numeric(pp["t3_pa"], errors="coerce") > 0,
                                    pd.to_numeric(pp["c3_pa"], errors="coerce") /
                                    pd.to_numeric(pp["t3_pa"], errors="coerce").replace(0, np.nan), np.nan)
        pp["ast3pm_g"] = pd.to_numeric(pp.get("ast3_pm"), errors="coerce")
        pp["ast3pm_rate_g"] = np.where(pd.to_numeric(pp["t3_pa"], errors="coerce") > 0,
                                       pp["ast3pm_g"] / pd.to_numeric(pp["t3_pa"], errors="coerce"), np.nan)
        ests = []
        for pid, sub in pp.groupby("pid", sort=False):
            last = 0.25
            vals = []
            for v in sub["c3_share_g"].to_numpy(float):
                if np.isfinite(v):
                    last = float(np.clip(v, 0.01, 0.85))
                vals.append(last)
            ests.append(pd.Series(vals, index=sub.index))
        pp["c3_share_est_g"] = pd.concat(ests).sort_index().reindex(pp.index).to_numpy(float)
        gp = pp.groupby("pid", sort=False)
        pp["player_pbp_c3_share_prior10"] = gp["c3_share_est_g"].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean())
        pp["player_pbp_ast3pm_prior10"] = gp["ast3pm_rate_g"].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean())
        pplayer = pp[["gid", "pid", "player_pbp_c3_share_prior10", "player_pbp_ast3pm_prior10"]].drop_duplicates(["gid", "pid"])
    else:
        pplayer = pd.DataFrame(columns=["gid", "pid", "player_pbp_c3_share_prior10", "player_pbp_ast3pm_prior10"])

    # Direct 2026-27 player shot profile from raw PBP (causal prior-10 rolling)
    player26 = pd.DataFrame()
    try:
        fp = full_tabs["player"].copy()
        fp["gid"] = fp["gid"].astype(str)
        fp["pid"] = fp["pid"].astype(str)
        fp = fp[fp.get("season", "").astype(str) == "2026-27"].copy()
        if len(fp):
            bx = pg_all[["gid", "pid", "min", "date_ord"]].copy()
            bx["gid"] = bx["gid"].astype(str)
            bx["pid"] = bx["pid"].astype(str)
            bx = bx.drop_duplicates(["gid", "pid"])
            fp = fp.drop_duplicates(["gid", "pid"]).merge(bx, on=["gid", "pid"], how="left")
            for c in ["fga", "rim_a", "rim_m", "t3_pa", "t3_pm", "min"]:
                fp[c] = pd.to_numeric(fp.get(c), errors="coerce").fillna(0.0)
            fp["date_ord"] = pd.to_numeric(fp.get("date_ord"), errors="coerce")
            fp["rim_share_g"] = np.where(fp["fga"] > 0, fp["rim_a"] / fp["fga"], np.nan)
            fp["rim_fg_g"] = np.where(fp["rim_a"] > 0, fp["rim_m"] / fp["rim_a"], np.nan)
            fp["z3_share_g"] = np.where(fp["fga"] > 0, fp["t3_pa"] / fp["fga"], np.nan)
            fp["rim_rate36_g"] = np.where(fp["min"] > 0, fp["rim_a"] / fp["min"] * 36.0, np.nan)
            fp["z3_rate36_g"] = np.where(fp["min"] > 0, fp["t3_pa"] / fp["min"] * 36.0, np.nan)
            fp = fp.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
            gp26 = fp.groupby("pid", sort=False)
            p26_roll = {
                "player_pbp_rim_share10": "rim_share_g", "player_pbp_rim_fg10": "rim_fg_g",
                "player_pbp_3pa_share10": "z3_share_g", "player_pbp_rim_a_mean10": "rim_a",
                "player_pbp_rim_rate36_10": "rim_rate36_g", "player_pbp_3pa_rate36_10": "z3_rate36_g",
                "player_pbp_fga_mean10": "fga",
            }
            for out_c, src in p26_roll.items():
                fp[out_c] = gp26[src].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
            fp["player_pbp_n10"] = gp26["fga"].transform(
                lambda x: x.shift(1).rolling(10, min_periods=1).count())
            player26 = fp[["gid", "pid", "date_et", "season"] + list(p26_roll.keys()) +
                          ["player_pbp_n10"]].copy()
    except Exception as e:
        log(f"2026-27 player PBP profile warning: {e}")

    own_cols = ["gid", "team", "team_pbp_c3_share10", "team_pbp_c3_rate10",
                "team_pbp_c3_share10_direct", "star_pbp_ast3pm_rate10", "star_pbp_ast3pm_share10",
                "star_pbp_ast3pm_rate10_direct", "star_pbp_ast3pm_share10_direct",
                "team_pbp_ast3pm_rate10", "team_pbp_ast3pm_rate10_direct"]
    own = grid[own_cols].copy()
    def_cols = ["gid", "team", "opp_pbp_def_c3_share10", "opp_pbp_def_c3_rate10",
                "opp_pbp_def_c3_fg10", "pbp_backup_rim_dropoff10",
                "pbp_backup_rim_dropoff_direct10", "opp_pbp_rim_fg_primary10",
                "opp_pbp_rim_fg_backup10", "backup_c_min_share_prior10",
                "opp_pbp_backup_rim_exposure10"]
    ded = grid[def_cols].copy().rename(columns={"team": "opp"})
    # team defensive espn features -> keyed by opp
    def_espn2 = def_espn[["gid", "opp"] + [c for c in def_espn.columns if c.startswith("defteam_")]].copy()
    def_espn2 = def_espn2.rename(columns={c: c.replace("defteam_", "") for c in def_espn2.columns if c.startswith("defteam_")})
    log(f"PBP features built: team_pbp_c3_share10 nonnull={own['team_pbp_c3_share10'].notna().mean():.3f}, "
        f"star_direct10 nonnull={own['star_pbp_ast3pm_rate10_direct'].notna().mean():.3f}, "
        f"backup_direct nonnull={ded['pbp_backup_rim_dropoff_direct10'].notna().mean():.3f}, "
        f"backup_hybrid nonnull={ded['pbp_backup_rim_dropoff10'].notna().mean():.3f}")
    return {"own": own, "def": ded, "def_espn": def_espn2, "player": pplayer,
            "espn_own": espn_tabs["own"], "espn_player": espn_tabs["player"],
            "player26": player26, "team_grid": grid}


# ======================================================================
# Attach PBP features to box feature frame
# ======================================================================
def attach_pbp_features(feat_df, pbp_tabs):
    f = feat_df.copy()
    f["gid"] = f["gid"].astype(str)
    f["team"] = f["team"].map(norm_team)
    f["opp"] = f["opp"].map(norm_team)
    f["pid"] = f["pid"].astype(str)
    for key, cols in [
        ("espn_own", ["gid", "team"]),
        ("espn_def", ["gid", "opp"]),
        ("own", ["gid", "team"]),
        ("def", ["gid", "opp"]),
        ("def_espn", ["gid", "opp"]),
        ("espn_player", ["gid", "pid"]),
        ("player", ["gid", "pid"]),
    ]:
        if key == "espn_def":
            tab = pbp_tabs["espn_own"].copy()
            # espn_own built keyed (gid,team) with team_*; espn def features come from parse_espn_pbp def
            continue
        if key == "espn_own":
            tab = pbp_tabs["espn_own"].copy()
            tab = tab.drop(columns=[c for c in ["date_et", "season"] if c in tab.columns])
            f = f.drop(columns=[c for c in tab.columns if c not in ("gid", "team") and c in f.columns])
            f = f.merge(tab, on=["gid", "team"], how="left")
            continue
        if key == "own":
            tab = pbp_tabs["own"].copy()
            f = f.drop(columns=[c for c in tab.columns if c not in ("gid", "team") and c in f.columns])
            f = f.merge(tab, on=["gid", "team"], how="left")
            continue
        if key == "def":
            tab = pbp_tabs["def"].copy()
            f = f.drop(columns=[c for c in tab.columns if c not in ("gid", "opp") and c in f.columns])
            f = f.merge(tab, on=["gid", "opp"], how="left")
            continue
        if key == "def_espn":
            tab = pbp_tabs["def_espn"].copy()
            f = f.drop(columns=[c for c in tab.columns if c not in ("gid", "opp") and c in f.columns])
            f = f.merge(tab, on=["gid", "opp"], how="left")
            continue
        if key == "espn_player":
            tab = pbp_tabs["espn_player"].copy()
            tab = tab.drop(columns=[c for c in ["date_et", "season"] if c in tab.columns])
            f = f.drop(columns=[c for c in tab.columns if c not in ("gid", "pid") and c in f.columns])
            f = f.merge(tab, on=["gid", "pid"], how="left")
            continue
        if key == "player":
            tab = pbp_tabs["player"].copy()
            f = f.drop(columns=[c for c in tab.columns if c not in ("gid", "pid") and c in f.columns])
            f = f.merge(tab, on=["gid", "pid"], how="left")
            continue
    # fill missing player PBP shot-profile features with 2026-27 direct raw PBP profile
    tab26 = pbp_tabs.get("player26")
    if tab26 is not None and len(tab26):
        tab26 = tab26.drop(columns=[c for c in ["date_et", "season"] if c in tab26.columns])
        tab26 = tab26.rename(columns={c: c + "_p26" for c in tab26.columns if c not in ("gid", "pid")})
        f = f.merge(tab26, on=["gid", "pid"], how="left")
        for c in [c[:-4] for c in tab26.columns if c.endswith("_p26")]:
            col26 = c + "_p26"
            if c not in f.columns:
                f[c] = f[col26]
            else:
                f[c] = f[c].combine_first(f[col26])
            f = f.drop(columns=[col26])
    # derived flags/interactions
    for c in PBP_ESPN_FEATS + PBP_DIRECT_HYBRID + PBP_DERIVED + [
        "star_pbp_ast3pm_rate10_direct", "team_pbp_ast3pm_rate10_direct",
        "pbp_backup_rim_dropoff_direct10", "opp_pbp_rim_fg_primary10",
        "opp_pbp_rim_fg_backup10", "opp_pbp_backup_rim_exposure10",
        "team_pbp_c3_share10_direct",
    ]:
        if c not in f.columns:
            f[c] = np.nan
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f["rim_scorer"] = (
        (pd.to_numeric(f.get("prior_min"), errors="coerce").fillna(0.0) >= RIM_MIN) &
        (f["player_pbp_rim_share10"].fillna(-1.0) >= RIM_SHARE_MIN) &
        (f["player_pbp_rim_a_mean10"].fillna(-1.0) >= RIM_ATT_MIN)
    ).astype(float)
    rp = (pd.to_numeric(f.get("role_player"), errors="coerce").fillna(0.0) >= 0.5).astype(float)
    rs = f["rim_scorer"]
    f["role_x_opp_c3_share"] = rp * f["opp_pbp_def_c3_share10"]
    f["role_x_corner3_rate"] = rp * f["opp_pbp_def_c3_rate10"]
    f["role_x_star_ast3"] = rp * f["star_pbp_ast3pm_rate10"]
    f["rim_x_opp_rim_fg"] = rs * f["opp_pbp_rim_fg10"]
    f["rim_x_backup_drop"] = rs * f["pbp_backup_rim_dropoff10"]
    f["rim_x_rim_freq"] = rs * f["opp_pbp_rim_freq10"]
    f["rim_x_star_grav"] = rs * pd.to_numeric(f.get("star_drive_kick_gravity"), errors="coerce")
    for c in PBP_HYBRID_FEATS + PBP_DIRECT_FEATS:
        if c not in f.columns:
            f[c] = np.nan
        f[c] = pd.to_numeric(f[c], errors="coerce")
    log(f"PBP features attached: rows={len(f):,}, rim_scorer mean={f['rim_scorer'].mean():.3f}, "
        f"opp_pbp_def_c3_share10 nonnull={f['opp_pbp_def_c3_share10'].notna().mean():.3f}, "
        f"opp_pbp_rim_fg10 nonnull={f['opp_pbp_rim_fg10'].notna().mean():.3f}")
    return f


# ======================================================================
# Side feature prep (stat-specific)
# ======================================================================
def prepare_side_features(df):
    df = df.copy()
    market = df.get("market", pd.Series("tpm", index=df.index)).astype(str)
    y = (df["side"].astype(str).str.lower().to_numpy() == "yes").astype(int)
    sign = np.where(y == 1, 1.0, -1.0)
    pm = np.full(len(df), np.nan)
    ps = np.full(len(df), np.nan)
    pr = np.full(len(df), np.nan)
    for stat in STATS:
        m = (market == stat).to_numpy()
        if not m.any():
            continue
        if stat == "tpm":
            pm[m] = pd.to_numeric(df.loc[m, "prior_tpm_mean"], errors="coerce").to_numpy(float)
            ps[m] = pd.to_numeric(df.loc[m, "prior_tpm_sd"], errors="coerce").to_numpy(float)
            pr[m] = pd.to_numeric(df.loc[m, "prior_tpm_rate"], errors="coerce").to_numpy(float)
        else:
            pm[m] = pd.to_numeric(df.loc[m, "prior_pts_mean"], errors="coerce").to_numpy(float)
            ps[m] = pd.to_numeric(df.loc[m, "prior_pts_sd"], errors="coerce").to_numpy(float)
            pr[m] = pd.to_numeric(df.loc[m, "prior_pts_rate"], errors="coerce").to_numpy(float)
    ps = np.where(np.isfinite(ps), np.maximum(ps, MIN_SD_TPM), MIN_SD_TPM)
    pr = np.where(np.isfinite(pr), pr, 0.0)
    line = pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
    pm = np.where(np.isfinite(pm), pm, line)
    df["side_yes"] = y
    df["prior_stat_mean"] = pm
    df["prior_stat_sd"] = ps
    df["prior_stat_rate"] = pr
    df["z_side"] = sign * (pm - line) / ps
    df["cushion_side"] = sign * (pm - line)
    zz = (line - pm) / ps
    p_over = np.clip(norm.sf(zz), 1e-4, 1.0 - 1e-4)
    df["p_CONT"] = np.where(y == 1, p_over, 1.0 - p_over)
    for c in PBP_HYBRID_FEATS + PBP_DIRECT_FEATS + CREATIVE_CANDIDATES:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


# ======================================================================
# Historical panel
# ======================================================================
def load_hist_legs(feat_df):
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
          (l["market"].isin(STATS)) &
          (l["side"].astype(str).str.upper().isin(["YES", "NO"]))].copy()
    for c in ["fair", "ask", "line", "hit"]:
        l[c] = pd.to_numeric(l[c], errors="coerce")
    l["y"] = l["hit"]
    l = l[l["fair"].notna() & l["ask"].notna() & l["line"].notna() & l["y"].notna()]
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["ask"].between(1e-4, 1 - 1e-4)]
    audit["fair_eq_ask_rate"] = float((l["fair"] - l["ask"]).abs().le(1e-9).mean()) if len(l) else None
    l = l[(l["fair"] - l["ask"]).abs() > 1e-9].copy()
    audit["alt_dist_nonzero"] = int((pd.to_numeric(l.get("alt_dist"), errors="coerce").fillna(0) != 0).sum()) if "alt_dist" in l.columns else 0
    l["gid"] = l["gid"].astype(str)
    l["nn"] = l["entity"].map(norm_name)
    l["date"] = l["date"].astype(str).str[:10]
    l = l[~l["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    b = pd.read_parquet(BASE_PATH).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    bb = b.drop_duplicates(["gid", "nn", "stat"])[["gid", "nn", "stat", "pid", "team", "opp", "line", "posg_pf"]].copy()
    x = l.merge(bb, left_on=["gid", "nn", "market"], right_on=["gid", "nn", "stat"], how="left")
    audit["base_join_match_rate"] = float(x["pid"].notna().mean()) if len(x) else None
    audit["line_match_rate"] = float((pd.to_numeric(x["line_x"], errors="coerce") ==
                                      pd.to_numeric(x["line_y"], errors="coerce")).mean()) if len(x) else None
    x = x[x["pid"].notna()].copy()
    x = x.rename(columns={"entity": "player", "line_x": "line"})
    keep = ["gid", "date", "season", "pid", "player", "market", "team", "opp", "line",
            "ask", "fair", "y", "side", "posg_pf"]
    x = x[keep].copy()
    x["season"] = x["season"].astype(str)
    x["date"] = x["date"].astype(str).str[:10]
    x["posg"] = x["posg_pf"].fillna("F").map(pos_group)
    x["posg"] = x["posg"].where(x["posg"].isin(["G", "F", "C"]), "F")
    fcols = [c for c in feat_df.columns if c not in ("date_et", "season", "team", "opp", "posg")]
    feat2 = feat_df[["gid", "pid"] + [c for c in fcols if c not in ("gid", "pid", "market", "stat")]].copy()
    feat2 = feat2.drop_duplicates(["gid", "pid"])
    x = x.merge(feat2, on=["gid", "pid"], how="left")
    x = x[x["prior_n"].notna() & (x["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    x["is_guard"] = (x["posg"] == "G").astype(int)
    x["is_wing"] = (x["posg"] == "F").astype(int)
    x["is_big"] = (x["posg"] == "C").astype(int)
    x = prepare_side_features(x)
    x["is_main"] = 1
    x["is_hl"] = x["ask"].between(0.35, 0.65).astype(int)
    x["p_B1"] = np.clip(x["fair"], 1e-4, 1 - 1e-4)
    audit["featured_rows"] = int(len(x))
    audit["featured_by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["featured_by_market"] = {str(k): int(v) for k, v in x.groupby("market").size().items()}
    audit["yes_35_70_rows"] = int(((x["side_yes"] == 1) & x["ask"].between(0.35, 0.70)).sum())
    audit["role_yes_35_70_rows"] = int(((x["market"] == "tpm") & (x["side_yes"] == 1) &
                                        x["ask"].between(0.35, 0.70) & (x["role_player"] == 1)).sum())
    audit["rim_yes_35_70_rows"] = int(((x["market"] == "pts") & (x["side_yes"] == 1) &
                                       x["ask"].between(0.35, 0.70) & (x["rim_scorer"] == 1)).sum())
    audit["gid_unique_by_season_sum"] = int(x.groupby("season")["gid"].nunique().sum())
    log(f"Hist legs: featured={len(x):,}, by_market={audit['featured_by_market']}, "
        f"role_yes35-70={audit['role_yes_35_70_rows']:,}, rim_yes35-70={audit['rim_yes_35_70_rows']:,}")
    return x, audit


def prereg_thresholds(hist):
    t3 = hist[(hist["season"] == "2023-24") & (hist["market"] == "tpm") & (hist["side_yes"] == 1) &
              (hist["ask"].between(0.35, 0.70)) & (hist["role_player"] == 1)].copy()
    if len(t3) < 30:
        t3 = hist[(hist["season"] == "2023-24") & (hist["market"] == "tpm") & (hist["side_yes"] == 1) &
                  (hist["ask"].between(0.35, 0.70))].copy()
    pts = hist[(hist["season"] == "2023-24") & (hist["market"] == "pts") & (hist["side_yes"] == 1) &
               (hist["ask"].between(0.35, 0.70)) & (hist["rim_scorer"] == 1)].copy()
    if len(pts) < 30:
        pts = hist[(hist["season"] == "2023-24") & (hist["market"] == "pts") & (hist["side_yes"] == 1) &
                   (hist["ask"].between(0.35, 0.70))].copy()
    q = THR_Q

    def _q(df, col, default):
        v = pd.to_numeric(df.get(col), errors="coerce")
        if v.notna().sum() < 10:
            return default
        return float(np.nanquantile(v.dropna(), q))

    thr = {
        "quantile": q, "f1_t3_n": int(len(t3)), "f1_pts_n": int(len(pts)),
        "c3_share": _q(t3, "opp_pbp_def_c3_share10", LEAGUE_C3_SHARE),
        "star_ast3": _q(t3, "star_pbp_ast3pm_rate10", 0.5),
        "backup_drop_t3": _q(t3, "pbp_backup_rim_dropoff10", 0.02),
        "rim_fg_soft": _q(pts, "opp_pbp_rim_fg10", LEAGUE_RIM_FG),
        "backup_drop_pts": _q(pts, "pbp_backup_rim_dropoff10", 0.02),
        "star_gravity": _q(t3, "star_drive_kick_gravity", 2.0),
    }
    log(f"Prereg thresholds: {thr}")
    return thr


def cell_masks(df, thr, main_only=True):
    side_yes = pd.to_numeric(df["side_yes"], errors="coerce").fillna(0) == 1
    askv = pd.to_numeric(df["ask"], errors="coerce")
    market = df.get("market", pd.Series("tpm", index=df.index)).astype(str)
    role = pd.to_numeric(df.get("role_player"), errors="coerce").fillna(0) >= 0.5
    rim = pd.to_numeric(df.get("rim_scorer"), errors="coerce").fillna(0) >= 0.5
    main = pd.to_numeric(df.get("is_main"), errors="coerce").fillna(1) == 1
    yes = side_yes & askv.between(0.35, 0.70)
    hl = side_yes & askv.between(0.35, 0.65)
    if main_only:
        yes = yes & main
        hl = hl & main
    t3 = market == "tpm"
    pts = market == "pts"
    c3 = pd.to_numeric(df.get("opp_pbp_def_c3_share10"), errors="coerce").fillna(-9) >= thr["c3_share"]
    star3 = pd.to_numeric(df.get("star_pbp_ast3pm_rate10"), errors="coerce").fillna(-9) >= thr["star_ast3"]
    bdrop = pd.to_numeric(df.get("pbp_backup_rim_dropoff10"), errors="coerce").fillna(-9)
    soft_rim = pd.to_numeric(df.get("opp_pbp_rim_fg10"), errors="coerce").fillna(-9) >= thr["rim_fg_soft"]
    star_grav = pd.to_numeric(df.get("star_drive_kick_gravity"), errors="coerce").fillna(-9) >= thr["star_gravity"]
    masks = {
        "T3_YES_35_70": yes & t3,
        "T3_HL_35_65": hl & t3,
        "T3_ROLE_YES_35_70": yes & t3 & role,
        "T3_ROLE_HIGH_C3": yes & t3 & role & c3,
        "T3_ROLE_STAR_AST3": yes & t3 & role & star3,
        "T3_ROLE_BACKUP_DROP": yes & t3 & role & (bdrop >= thr["backup_drop_t3"]),
        "PTS_YES_35_70": yes & pts,
        "PTS_HL_35_65": hl & pts,
        "PTS_RIM_YES_35_70": yes & pts & rim,
        "PTS_RIM_SOFT_RIM": yes & pts & rim & soft_rim,
        "PTS_RIM_BACKUP_DROP": yes & pts & rim & (bdrop >= thr["backup_drop_pts"]),
        "PTS_RIM_STAR_GRAV": yes & pts & rim & star_grav,
    }
    return masks


def fit_predict_stat(tr, te, feats):
    p_all = np.full(len(te), np.nan)
    if len(tr) < 50 or len(te) == 0:
        return p_all
    mdl = OffsetLogit(C=C_MODEL).fit(
        tr[feats].to_numpy(float), tr["y"].to_numpy(float),
        logit(np.clip(tr["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
    p_all[:] = mdl.predict(
        te[feats].to_numpy(float),
        logit(np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
    return p_all


def run_hist_folds(hist, thr):
    formal = []
    fold_out = {}
    seed_i = 0
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        chrono = bool(pd.to_datetime(tr["date"]).max() < pd.to_datetime(te["date"]).min())
        te = te.copy()
        models_used = [BOX_MODEL, HYB_MODEL, DIR_MODEL]
        for stat in STATS:
            trs = tr[(tr["market"] == stat) & (tr["side_yes"] == 1)].copy()
            tes_idx = te.index[te["market"] == stat]
            if len(tes_idx) == 0:
                continue
            tes = te.loc[tes_idx]
            for mname, feats in [(BOX_MODEL, BASE_BOX_FEATS), (HYB_MODEL, PBP_HYBRID_FEATS),
                                 (DIR_MODEL, PBP_DIRECT_FEATS)]:
                p = fit_predict_stat(trs, tes, feats)
                te.loc[tes_idx, "p_" + mname] = p
        fold_info = {
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_seasons": fold["train"], "test_season": fold["test"],
            "gid_overlap": int(overlap), "chronology": chrono,
            "test_dates": [str(te["date"].min()), str(te["date"].max())],
            "train_dates": [str(tr["date"].min()), str(tr["date"].max())],
            "cells": {},
        }
        masks = cell_masks(te, thr, main_only=False)
        for cell in HIST_CELLS:
            mask = masks.get(cell)
            if mask is None or int(mask.sum()) < MIN_CELL_N:
                fold_info["cells"][cell] = {"n": int(mask.sum()) if mask is not None else 0, "insufficient": True}
                continue
            sub = te[mask].copy()
            c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                     "n_dates": int(sub["date"].nunique()),
                     "dates": [str(sub["date"].min()), str(sub["date"].max())]}
            for mname in [BOX_MODEL, HYB_MODEL, DIR_MODEL]:
                pcol = "p_" + mname
                if pcol not in sub.columns or not sub[pcol].notna().all():
                    continue
                seed_i += 1
                st = boot_two_metrics(sub["y"], sub[pcol], sub["p_B1"],
                                      sub["gid"].astype(str).to_numpy(),
                                      sub["date"].astype(str).to_numpy(),
                                      seed=SEED + 1000 + seed_i, B=B_BOOT)
                st["brier_B1_cont"] = float(np.mean((sub["p_CONT"] - sub["y"]) ** 2))
                st["logloss_B1_cont"] = float(-np.mean(
                    sub["y"] * np.log(sub["p_CONT"].clip(1e-6, 1)) +
                    (1 - sub["y"]) * np.log((1 - sub["p_CONT"]).clip(1e-6, 1))))
                c_out[mname] = st
                if mname in (BOX_MODEL, HYB_MODEL):
                    for metric in ["d_brier", "d_ll"]:
                        formal.append({
                            "id": f"{fold['name']}|{cell}|{mname}|{metric}",
                            "family": "HIST_PROB", "fold": fold["name"], "cell": cell,
                            "model": mname, "metric": metric,
                            "n": int(st["n"]), "delta": st[metric],
                            "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                            "p_raw": st["p_cons"][metric],
                        })
            fold_info["cells"][cell] = c_out
        fold_out[fold["name"]] = fold_info
        log(f"Fold {fold['name']}: train={len(tr):,}, test={len(te):,}, overlap={overlap}, chrono={chrono}")
    return fold_out, formal


def run_t2735u_hist(hist, thr):
    formal = []
    out = {}
    seed_i = 0
    targets = [("T3_ROLE_YES_35_70", "tpm"), ("PTS_RIM_YES_35_70", "pts")]
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        for cell, stat in targets:
            trs = tr[(tr["market"] == stat) & (tr["side_yes"] == 1)].copy()
            tes = te[(te["market"] == stat) & (te["side_yes"] == 1)].copy()
            for cand in CREATIVE_CANDIDATES:
                if cand not in trs.columns or cand not in tes.columns:
                    continue
                if len(trs) < 50 or len(tes) < MIN_CELL_N:
                    continue
                mdl = OffsetLogit(C=C_MODEL).fit(
                    trs[[cand]].to_numpy(float), trs["y"].to_numpy(float),
                    logit(np.clip(trs["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
                tes = tes.copy()
                tes["p_cand"] = mdl.predict(
                    tes[[cand]].to_numpy(float),
                    logit(np.clip(tes["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
                m = cell_masks(tes, thr, main_only=False).get(cell)
                if m is None or int(m.sum()) < MIN_CELL_N:
                    continue
                sub = tes[m].copy()
                if not sub["p_cand"].notna().all():
                    continue
                seed_i += 1
                st = boot_two_metrics(sub["y"], sub["p_cand"], sub["p_B1"],
                                      sub["gid"].astype(str).to_numpy(),
                                      sub["date"].astype(str).to_numpy(),
                                      seed=SEED + 5000 + seed_i, B=B_BOOT)
                out[f"{fold['name']}|{cell}|{cand}"] = {
                    "n": int(st["n"]), "d_brier": st["d_brier"], "d_ll": st["d_ll"],
                    "ci_gid_brier": st["ci_gid"]["d_brier"], "ci_date_brier": st["ci_date"]["d_brier"],
                    "ci_gid_ll": st["ci_gid"]["d_ll"], "ci_date_ll": st["ci_date"]["d_ll"],
                }
                for metric in ["d_brier", "d_ll"]:
                    formal.append({
                        "id": f"T2735U|{fold['name']}|{cell}|{cand}|{metric}",
                        "family": "T2735U_HIST", "fold": fold["name"], "cell": cell,
                        "model": cand, "metric": metric, "n": int(st["n"]),
                        "delta": st[metric],
                        "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                        "p_raw": st["p_cons"][metric],
                    })
    log(f"t2735u creative WF tests: {len(formal)} formal cells")
    return out, formal


# ======================================================================
# F3 Dec-2026 panel (both KXNBA3PT and KXNBAPTS)
# ======================================================================
def load_f3_panel(feat_df, pg_raw, res_map):
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    snaps = sorted(glob.glob(QUOTE_GLOB))
    total_rows = int(con.sql(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchall()[0][0])
    meta = con.sql(f"""
        SELECT q.ticker, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        GROUP BY q.ticker
    """).fetchdf()
    meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    nba_meta = dec_meta[(dec_meta["sport"] == "NBA") & (dec_meta["series"].isin(PROP_SERIES))].copy()
    valid_sides = con.sql(f"""
        SELECT q.ticker, q.side, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid_sides["date"] = pd.to_datetime(valid_sides["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    valid_dec = valid_sides[(valid_sides["date"] >= "2026-12-01") & (valid_sides["date"] <= "2026-12-31") &
                            ~valid_sides["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry = con.sql(f"""
        WITH q AS (
            SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key,
                   q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                   q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, q.injury_status, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.sport = 'NBA' AND q.series IN ('KXNBA3PT','KXNBAPTS')
              AND q.side IN ('yes','no') AND q.pregame AND q.ask_valid
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
              AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    con.close()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                  ~entry["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    entry["ask"] = pd.to_numeric(entry["ask"], errors="coerce")
    entry["bid"] = pd.to_numeric(entry["bid"], errors="coerce")
    entry["line"] = pd.to_numeric(entry["line"], errors="coerce")
    entry["y_side"] = np.where(entry["side_l"] == "yes", entry["y"].astype(float),
                               1.0 - entry["y"].astype(float))
    entry["team"] = entry["team"].map(norm_team)
    entry["market"] = entry["series"].map(SERIES_STAT)
    ydf = entry[entry["side_l"] == "yes"].copy()
    ydf["yes_mid"] = (ydf["bid"] + ydf["ask"]) / 2.0
    ydf["d50"] = (ydf["yes_mid"] - 0.5).abs()
    ydf = ydf.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    ydf["rk"] = ydf.groupby(["date", "game_key", "series", "player", "team"]).cumcount() + 1
    ml = ydf[ydf["rk"] == 1][["date", "game_key", "series", "player", "team", "line"]].rename(
        columns={"line": "main_line"})
    entry = entry.merge(ml, on=["date", "game_key", "series", "player", "team"], how="left")
    entry = entry[entry["main_line"].notna()].copy()
    entry["is_main"] = (entry["line"] == entry["main_line"]).astype(int)
    entry["is_alt"] = (entry["is_main"] == 0).astype(int)
    entry["is_hl"] = entry["ask"].between(0.35, 0.65).astype(int)

    raw_map, raw_dup = {}, {}
    for r in pg_raw.itertuples(index=False):
        nn = norm_name(getattr(r, "name", ""))
        key = (str(r.date_et), nn)
        raw_map.setdefault(key, r)
        raw_dup[(str(r.date_et), nn, norm_team(r.team))] = r
    recs = []
    n_unmatched = n_dnp = 0
    for r in entry.itertuples(index=False):
        nn = norm_name(getattr(r, "player", ""))
        br = raw_map.get((str(r.date), nn))
        if br is None:
            br = raw_dup.get((str(r.date), nn, norm_team(getattr(r, "team", ""))))
        if br is None:
            n_unmatched += 1
            continue
        if int(br.played) != 1:
            n_dnp += 1
            continue
        rec = dict(
            gid=str(br.gid), pid=str(br.pid), date=str(r.date), season="2026-27",
            player=str(r.player), market=str(r.market), series=str(r.series),
            team=norm_team(br.team), opp=norm_team(br.opp), posg=str(br.posg),
            line=float(r.line), ask=float(r.ask), bid=float(r.bid),
            y=float(r.y_side), side=str(r.side_l), ticker=str(r.ticker),
            gid_k=str(r.game_key), main_line=float(r.main_line),
            is_main=int(r.is_main), is_alt=int(r.is_alt), is_hl=int(r.is_hl),
            p_market_mid=float((r.bid + r.ask) / 2.0),
            minutes_to_tip=float(r.minutes_to_tip), injury_status=str(r.injury_status),
        )
        recs.append(rec)
    base = pd.DataFrame(recs)
    if len(base) == 0:
        cov = {"quote_files": len(snaps), "quote_total_rows": total_rows,
               "settled_et_dates_dec": int(dec_meta["date"].nunique()),
               "settled_valid_ticker_sides_dec": int(len(valid_dec)),
               "featured_dates": 0}
        return base, cov
    fcols = [c for c in feat_df.columns if c not in ["date_et", "team", "opp", "posg", "season", "market"]]
    feat2 = feat_df[["gid", "pid"] + [c for c in fcols if c not in ("gid", "pid")]].copy()
    feat2 = feat2.drop_duplicates(["gid", "pid"])
    base = base.merge(feat2, on=["gid", "pid"], how="left")
    raw_feat_rows = int(len(base))
    base = base[base["prior_n"].notna() & (base["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    base["posg"] = base["posg"].map(pos_group)
    base["posg"] = base["posg"].where(base["posg"].isin(["G", "F", "C"]), "F")
    base["is_guard"] = (base["posg"] == "G").astype(int)
    base["is_wing"] = (base["posg"] == "F").astype(int)
    base["is_big"] = (base["posg"] == "C").astype(int)
    base = prepare_side_features(base)
    base["p_B1"] = np.clip(pd.to_numeric(base["p_market_mid"], errors="coerce"), 1e-4, 1 - 1e-4)
    fwd_all_legs = fwd_all_dates = fwd_nba_legs = fwd_nba_dates = 0
    try:
        fw = pd.read_parquet(FWD_PATH, columns=["sport", "date"])
        fw["date"] = fw["date"].astype(str).str[:10]
        fw_dec = fw[(fw["date"] >= "2026-12-01") & (fw["date"] <= "2026-12-31") &
                    ~fw["date"].str.slice(5, 10).isin(NOV_EXCL)]
        fwd_all_legs = int(len(fw_dec))
        fwd_all_dates = int(fw_dec["date"].nunique())
        fw_nba = fw_dec[fw_dec["sport"] == "NBA"]
        fwd_nba_legs = int(len(fw_nba))
        fwd_nba_dates = int(fw_nba["date"].nunique())
    except Exception as e:
        log(f"forward legs coverage warning: {e}")
    cov = {
        "quote_files": int(len(snaps)), "quote_total_rows": int(total_rows),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "nba_3pt_tickers_dec": int(nba_meta.loc[nba_meta["series"] == "KXNBA3PT", "ticker"].nunique()),
        "nba_3pt_dates_dec": int(nba_meta.loc[nba_meta["series"] == "KXNBA3PT", "date"].nunique()),
        "nba_pts_tickers_dec": int(nba_meta.loc[nba_meta["series"] == "KXNBAPTS", "ticker"].nunique()),
        "nba_pts_dates_dec": int(nba_meta.loc[nba_meta["series"] == "KXNBAPTS", "date"].nunique()),
        "entry_ticker_sides": int(len(entry)), "entry_tickers": int(entry["ticker"].nunique()),
        "row_dates": int(entry["date"].nunique()),
        "main_line_sides": int(entry["is_main"].sum()),
        "yes_35_70_main": int(((entry["side_l"] == "yes") & (entry["ask"].between(0.35, 0.70)) &
                               (entry["is_main"] == 1)).sum()),
        "yes_35_70_all_lines": int(((entry["side_l"] == "yes") & (entry["ask"].between(0.35, 0.70))).sum()),
        "matched_box_raw": int(raw_feat_rows), "unmatched_box": int(n_unmatched),
        "dnp_excluded": int(n_dnp),
        "featured_rows": int(len(base)), "featured_dates": int(base["date"].nunique()),
        "featured_games": int(base["gid"].nunique()),
        "featured_by_market": {str(k): int(v) for k, v in base.groupby("market").size().items()},
        "featured_main_yes_35_70": int(((base["side_yes"] == 1) & (base["ask"].between(0.35, 0.70)) &
                                        (base["is_main"] == 1)).sum()),
        "featured_main_role_yes_35_70": int(((base["market"] == "tpm") & (base["side_yes"] == 1) &
                                             (base["ask"].between(0.35, 0.70)) & (base["is_main"] == 1) &
                                             (base["role_player"] == 1)).sum()),
        "featured_main_rim_pts_yes_35_70": int(((base["market"] == "pts") & (base["side_yes"] == 1) &
                                                (base["ask"].between(0.35, 0.70)) & (base["is_main"] == 1) &
                                                (base["rim_scorer"] == 1)).sum()),
        "forward_dec_all_legs": fwd_all_legs, "forward_dec_all_dates": fwd_all_dates,
        "forward_dec_nba_legs": fwd_nba_legs, "forward_dec_nba_dates": fwd_nba_dates,
        "translated_main_fair_rows_used": 0, "nov28_29_excluded": 1,
    }
    log(f"F3 panel: entry_sides={len(entry):,}, matched={raw_feat_rows:,}, featured={len(base):,}, "
        f"dates={cov['featured_dates']}, games={cov['featured_games']}, unmatched={n_unmatched}, dnp={n_dnp}, "
        f"by_market={cov['featured_by_market']}, main_yes35-70={cov['featured_main_yes_35_70']}, "
        f"role3={cov['featured_main_role_yes_35_70']}, rim_pts={cov['featured_main_rim_pts_yes_35_70']}")
    return base, cov


def train_final_models(hist):
    models = {}
    h = hist[(hist["side_yes"] == 1)].copy()
    for stat in STATS:
        hs = h[h["market"] == stat].copy()
        if len(hs) < 100:
            continue
        for mname, feats in [(BOX_MODEL, BASE_BOX_FEATS), (HYB_MODEL, PBP_HYBRID_FEATS)]:
            mdl = OffsetLogit(C=C_MODEL).fit(
                hs[feats].to_numpy(float), hs["y"].to_numpy(float),
                logit(np.clip(hs["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
            models[(stat, mname)] = (feats, mdl)
    # direct arm final models: train on 2025-26 only (direct PBP text available)
    h25 = h[h["season"] == "2025-26"].copy()
    for stat in STATS:
        hs = h25[h25["market"] == stat].copy()
        if len(hs) < 100:
            continue
        mdl = OffsetLogit(C=C_MODEL).fit(
            hs[PBP_DIRECT_FEATS].to_numpy(float), hs["y"].to_numpy(float),
            logit(np.clip(hs["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
        models[(stat, DIR_MODEL)] = (PBP_DIRECT_FEATS, mdl)
    return models


def predict_panel(df, models):
    df = df.copy()
    for mname in [BOX_MODEL, HYB_MODEL, DIR_MODEL]:
        df["p_" + mname] = np.nan
    for stat in STATS:
        idx = df.index[df["market"] == stat]
        if len(idx) == 0:
            continue
        sub = df.loc[idx]
        for mname in [BOX_MODEL, HYB_MODEL, DIR_MODEL]:
            key = (stat, mname)
            if key not in models:
                continue
            feats, mdl = models[key]
            df.loc[idx, "p_" + mname] = mdl.predict(
                sub[feats].to_numpy(float),
                logit(np.clip(sub["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
    return df


def eval_f3(f3, thr):
    out = {"cells": {}}
    formal = []
    masks = cell_masks(f3, thr, main_only=True)
    side_yes = f3["side_yes"] == 1
    askv = f3["ask"]
    masks["T3_ALL_LINES_YES_35_70"] = side_yes & askv.between(0.35, 0.70) & (f3["market"] == "tpm")
    masks["T3_ALT_YES_35_70"] = masks["T3_ALL_LINES_YES_35_70"] & (f3["is_main"] == 0)
    masks["PTS_ALL_LINES_YES_35_70"] = side_yes & askv.between(0.35, 0.70) & (f3["market"] == "pts")
    masks["PTS_ALT_YES_35_70"] = masks["PTS_ALL_LINES_YES_35_70"] & (f3["is_main"] == 0)
    seed_i = 0
    for cell in F3_CELLS:
        mask = masks.get(cell)
        if mask is None or int(mask.sum()) == 0:
            out["cells"][cell] = {"n": 0, "insufficient": True}
            continue
        sub = f3[mask].copy()
        c_out = {"n": int(len(sub)), "n_games": int(sub["gid_k"].nunique()),
                 "n_dates": int(sub["date"].nunique()),
                 "n_tickers": int(sub["ticker"].nunique()),
                 "dates": [str(sub["date"].min()), str(sub["date"].max())],
                 "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
                 "mean_p_model": float(sub["p_" + HYB_MODEL].mean())}
        sub["cost"] = sub["ask"] + taker_fee(sub["ask"].to_numpy(float))
        sub["profit"] = sub["y"] - sub["cost"]
        for mname in [BOX_MODEL, HYB_MODEL, DIR_MODEL]:
            pcol = "p_" + mname
            if pcol not in sub.columns or not sub[pcol].notna().all():
                continue
            pm = np.clip(sub[pcol].to_numpy(float), 1e-6, 1 - 1e-6)
            y = sub["y"].to_numpy(float)
            mk = np.clip(sub["p_market_mid"].to_numpy(float), 1e-6, 1 - 1e-6)
            c_out[f"diag_{mname}"] = {
                "brier_model": float(np.mean((pm - y) ** 2)),
                "brier_market_mid": float(np.mean((mk - y) ** 2)),
                "logloss_model": float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm))),
                "logloss_market_mid": float(-np.mean(y * np.log(mk) + (1 - y) * np.log(1 - mk))),
            }
        for arm in ["ROI_ALL", "ROI_EDGE"]:
            s2 = sub if arm == "ROI_ALL" else sub[sub["p_" + HYB_MODEL] > sub["cost"]].copy()
            if len(s2) == 0:
                c_out[arm] = {"n": 0, "insufficient": True}
                continue
            seed_i += 1
            roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                           s2["gid_k"].astype(str).to_numpy(), s2["date"].astype(str).to_numpy(),
                           seed=SEED + 2000 + seed_i, B=B_BOOT)
            roi["hit_rate"] = float(s2["y"].mean())
            roi["mean_ask"] = float(s2["ask"].mean())
            roi["n_games"] = int(s2["gid_k"].nunique())
            roi["n_dates"] = int(s2["date"].nunique())
            c_out[arm] = roi
            if len(s2) >= MIN_ROI_N:
                formal.append({
                    "id": f"F3|{cell}|{arm}|roi", "family": "F3_ROI", "fold": "F3",
                    "cell": cell, "model": HYB_MODEL, "metric": "roi",
                    "n": int(len(s2)), "delta": roi["roi"],
                    "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
                    "p_raw": roi["p_le0_cons"], "n_dates": int(roi["n_dates"]),
                })
        out["cells"][cell] = c_out
    out["main_base_n"] = int(masks["T3_YES_35_70"].sum() + masks["PTS_YES_35_70"].sum())
    prim = f3[masks["T3_YES_35_70"] | masks["PTS_YES_35_70"]].copy()
    out["primary_f3_panel"] = prim
    log(f"F3 eval: main_base={out['main_base_n']}, cells={F3_CELLS}")
    return out, formal


def run_shadow_maker(f3, thr):
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
    MS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(MS)
    sh = MS.standardize_shadow_cache(str(SHADOW_SIM))
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side_l"] = sh["side"].astype(str).str.lower()
    sh["spread"] = pd.to_numeric(sh["spread"], errors="coerce")
    sh["minutes_to_tip"] = pd.to_numeric(sh["minutes_to_tip"], errors="coerce")
    sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(PROP_SERIES)) &
            (sh["side_l"].isin(["yes", "no"])) & (sh["spread"] <= SPREAD_MAX + 1e-6) &
            (sh["minutes_to_tip"] > 0) & (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
    dates = sorted(sh["slate_date"].dropna().unique().tolist())
    f3cols = ["ticker", "side", "gid", "pid", "market", "series", "posg", "team", "opp",
              "line", "main_line", "is_main", "is_alt", "is_hl", "role_player", "rim_scorer",
              "is_guard", "is_wing", "is_big", "prior_n", "p_" + HYB_MODEL, "p_B1", "ask"]
    for c in PBP_HYBRID_FEATS + PBP_DERIVED + CREATIVE_CANDIDATES:
        if c in f3.columns and c not in f3cols:
            f3cols.append(c)
    f3cols = list(dict.fromkeys([c for c in f3cols if c in f3.columns]))
    base = sh.merge(f3[f3cols], on=["ticker", "side"], how="inner", suffixes=("", "_f"))
    n_unm = int(len(sh) - len(base))
    if len(base) == 0:
        return {"shadow_cache_rows": int(len(sh)), "cells": {}, "insufficient": True, "formal": []}
    base["ask"] = pd.to_numeric(base["ask"], errors="coerce")
    base["side_yes"] = (base["side_l"] == "yes").astype(int)
    base["model_p"] = pd.to_numeric(base.get("p_" + HYB_MODEL), errors="coerce")
    base["hit"] = pd.to_numeric(base["hit"], errors="coerce")
    masks = cell_masks(base, thr, main_only=True)
    masks["SH_HL_35_65"] = (base["side_yes"] == 1) & base["ask"].between(0.35, 0.65) & (base["is_main"] == 1)
    # all-lines by market
    for m in ["tpm", "pts"]:
        masks[f"SH_ALL_{m}_YES_35_70"] = (base["market"] == m) & (base["side_yes"] == 1) & base["ask"].between(0.35, 0.70)
    out_cells = {}
    formal = []
    seed_i = 0
    for name, mask in masks.items():
        sub = base[mask].copy()
        if len(sub) == 0:
            out_cells["SH_" + name] = {"n": 0, "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["slate_date"].nunique()),
              "n_fills_bid": int(pd.to_numeric(sub.get("fill_at_L"), errors="coerce").fillna(0).sum())}
        for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            seed_i += 1
            try:
                st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 3000 + seed_i, include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "point": {kk: pt.get(kk) for kk in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "y_unfilled",
                    "adverse_vs_all", "adverse_vs_unfilled", "mean_ask", "realized_minus_ask",
                    "tail_bust_rate", "roi_fill_ceil", "roi_fill_ceil_07", "roi_fill_exact",
                    "roi_fill_fee0", "roi_uncond_ceil", "close_price", "edge_cents_fill",
                    "n_games", "n_dates"]},
                "ci_gid": {kk: st.get("ci_gid", {}).get(kk) for kk in
                           ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "ci_date": {kk: st.get("ci_date", {}).get(kk) for kk in
                            ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "p_roi_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_roi_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            if tag == "bid" and pt.get("n_fill", 0) >= MIN_ROI_N:
                pvals = [x for x in [co[tag]["p_roi_gid"], co[tag]["p_roi_date"]] if x is not None]
                formal.append({
                    "id": f"MAKER|{name}|{tag}|roi_fill", "family": "MAKER", "fold": "F3",
                    "cell": name, "model": "MAKER", "metric": "roi_fill",
                    "n": int(pt.get("n_fill", 0)), "delta": pt.get("roi_fill_ceil"),
                    "ci_gid": co[tag]["ci_gid"].get("roi_fill_ceil"),
                    "ci_date": co[tag]["ci_date"].get("roi_fill_ceil"),
                    "p_raw": float(max(pvals)) if pvals else None,
                    "n_dates": int(pt.get("n_dates", 0)),
                })
        out_cells["SH_" + name] = co
    log(f"Shadow maker: NBA rows={len(base):,}, dates={len(dates)}, unmatched={n_unm}, cells={len(out_cells)}")
    return {"shadow_cache_rows": int(len(sh)), "shadow_nba_rows": int(len(base)),
            "unmatched_ticker_side": int(n_unm), "shadow_dates": dates,
            "cells": out_cells, "formal": formal}


def run_pbp_arm(hist, f3, thr):
    out = {"arm_f3": None, "hist_split": None, "formal": []}
    formal = []
    # within-2025-26 chronological split (direct features)
    h25 = hist[(hist["season"] == "2025-26") & (hist["side_yes"] == 1)].copy()
    for stat in STATS:
        hs = h25[h25["market"] == stat].copy()
        if len(hs) < 200:
            continue
        dates = sorted(hs["date"].astype(str).unique())
        cut = dates[int(len(dates) * 0.6)] if len(dates) >= 5 else dates[len(dates) // 2]
        tr = hs[hs["date"] < cut].copy()
        te = hs[hs["date"] >= cut].copy()
        if len(tr) < 80 or len(te) < 80:
            continue
        mdl = OffsetLogit(C=C_MODEL).fit(
            tr[PBP_DIRECT_FEATS].to_numpy(float), tr["y"].to_numpy(float),
            logit(np.clip(tr["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
        te["p_PBP_DIRECT"] = mdl.predict(
            te[PBP_DIRECT_FEATS].to_numpy(float),
            logit(np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
        masks = cell_masks(te, thr, main_only=False)
        hs_out = {"cut_date": str(cut), "train_n": int(len(tr)), "test_n": int(len(te)), "cells": {}}
        seed_i = 0
        for cell in [c for c in HIST_CELLS if (("T3_" in c and stat == "tpm") or ("PTS_" in c and stat == "pts"))]:
            mask = masks.get(cell)
            if mask is None or int(mask.sum()) < MIN_CELL_N:
                continue
            sub = te[mask].copy()
            if not sub["p_PBP_DIRECT"].notna().all():
                continue
            seed_i += 1
            st = boot_two_metrics(sub["y"], sub["p_PBP_DIRECT"], sub["p_B1"],
                                  sub["gid"].astype(str).to_numpy(),
                                  sub["date"].astype(str).to_numpy(),
                                  seed=SEED + 7500 + seed_i, B=B_BOOT)
            hs_out["cells"][cell] = {"n": int(st["n"]), "d_brier": st["d_brier"], "d_ll": st["d_ll"],
                                     "ci_gid_brier": st["ci_gid"]["d_brier"],
                                     "ci_date_brier": st["ci_date"]["d_brier"],
                                     "ci_gid_ll": st["ci_gid"]["d_ll"],
                                     "ci_date_ll": st["ci_date"]["d_ll"]}
            for metric in ["d_brier", "d_ll"]:
                formal.append({
                    "id": f"PBP_HIST|{stat}|{cell}|PBP_DIRECT|{metric}",
                    "family": "PBP_HIST", "fold": "F2b", "cell": cell,
                    "model": "PBP_DIRECT", "metric": metric, "n": int(st["n"]),
                    "delta": st[metric], "ci_gid": st["ci_gid"][metric],
                    "ci_date": st["ci_date"][metric], "p_raw": st["p_cons"][metric],
                })
        out["hist_split_" + stat] = hs_out
    # F3 direct arm ROI (use final direct models trained on 2025-26)
    if len(f3) > 0 and ("f3" + DIR_MODEL) is not None:
        f3p = f3.copy()
        masks = cell_masks(f3p, thr, main_only=True)
        arm = {"cells": {}}
        seed_i = 0
        for cell in HIST_CELLS:
            mask = masks.get(cell)
            if mask is None:
                continue
            sub = f3p[mask & f3p["p_" + DIR_MODEL].notna()].copy()
            if len(sub) == 0:
                continue
            sub["cost"] = sub["ask"] + taker_fee(sub["ask"].to_numpy(float))
            sub["profit"] = sub["y"] - sub["cost"]
            co = {"n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                  "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean())}
            for arm_name in ["ROI_ALL", "ROI_EDGE"]:
                s2 = sub if arm_name == "ROI_ALL" else sub[sub["p_" + DIR_MODEL] > sub["cost"]].copy()
                if len(s2) == 0:
                    co[arm_name] = {"n": 0, "insufficient": True}
                    continue
                seed_i += 1
                roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                               s2["gid_k"].astype(str).to_numpy(), s2["date"].astype(str).to_numpy(),
                               seed=SEED + 7800 + seed_i, B=B_BOOT)
                roi["n_dates"] = int(s2["date"].nunique())
                co[arm_name] = roi
                if arm_name == "ROI_ALL" and len(s2) >= MIN_ROI_N:
                    formal.append({
                        "id": f"PBP_F3|{cell}|{arm_name}|roi", "family": "PBP_F3",
                        "fold": "F3", "cell": cell, "model": DIR_MODEL, "metric": "roi",
                        "n": int(len(s2)), "delta": roi["roi"], "ci_gid": roi["ci_gid"],
                        "ci_date": roi["ci_date"], "p_raw": roi["p_le0_cons"],
                        "n_dates": int(roi["n_dates"]),
                    })
            arm["cells"][cell] = co
        out["arm_f3"] = arm
    out["formal"] = formal
    return out


# ======================================================================
# Gates, frozen evaluator, report
# ======================================================================
def finalize_formal(formal):
    pvals = [r.get("p_raw") for r in formal]
    qb = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for r, a, b in zip(formal, qb, qh):
        r["q_bh"] = None if not np.isfinite(a) else float(a)
        r["q_holm"] = None if not np.isfinite(b) else float(b)
    return formal


def compute_gates(hist_formal, t2735_formal, f3_formal, maker_formal, pbp_formal,
                  cov, f3_out, shadow, thr):
    all_formal = hist_formal + t2735_formal + f3_formal + maker_formal + pbp_formal
    cov_gate = bool(cov.get("settled_et_dates_dec", 0) >= 15 and
                    cov.get("settled_valid_ticker_sides_dec", 0) >= 23000 and
                    cov.get("featured_dates", 0) >= 15)
    by_id = {r["id"]: r for r in all_formal}

    def prob_pass(fold, cell, metric, model=HYB_MODEL):
        r = by_id.get(f"{fold}|{cell}|{model}|{metric}")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] < 0 and
                    ci_g[1] is not None and ci_g[1] < 0 and
                    ci_d[1] is not None and ci_d[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                    r.get("n", 0) >= MIN_CELL_N)

    def f3_roi_pass(cell_main):
        c = f3_out["cells"].get(cell_main, {})
        if len(c) == 0 or c.get("insufficient"):
            return False
        for tag in ["ROI_ALL", "ROI_EDGE"]:
            r = by_id.get(f"F3|{cell_main}|{tag}|roi")
            if r is None:
                continue
            ci_g = r.get("ci_gid") or [None, None]
            ci_d = r.get("ci_date") or [None, None]
            if (r.get("n_dates", 0) >= 15 and r.get("n", 0) >= MIN_ROI_N and
                    r.get("delta") is not None and r["delta"] > 0 and
                    ci_g[0] is not None and ci_g[0] > 0 and
                    ci_d[0] is not None and ci_d[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                return True
        return False

    deploy_cells, edge_cells, cell_detail = [], [], {}
    for cell in HIST_CELLS:
        ok_f1_b = prob_pass("F1", cell, "d_brier")
        ok_f1_l = prob_pass("F1", cell, "d_ll")
        ok_f2_b = prob_pass("F2", cell, "d_brier")
        ok_f2_l = prob_pass("F2", cell, "d_ll")
        ok_prob = ok_f1_b and ok_f1_l and ok_f2_b and ok_f2_l
        ok_f3 = f3_roi_pass(cell) if cov_gate else False
        if ok_prob:
            deploy_cells.append(cell)
        if ok_prob and ok_f3:
            edge_cells.append(cell)
        cell_detail[cell] = {"F1_d_brier": ok_f1_b, "F1_d_ll": ok_f1_l,
                             "F2_d_brier": ok_f2_b, "F2_d_ll": ok_f2_l,
                             "prob_pass": ok_prob, "F3_roi_pass": ok_f3}
    maker_reduction_cells = []
    for r in maker_formal:
        if r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n_dates", 0) >= 15:
            maker_reduction_cells.append(r["cell"])
    EDGE = bool(len(edge_cells) > 0 and cov_gate)
    deployable_fix = bool(len(deploy_cells) > 0 or len(maker_reduction_cells) > 0)
    t2735_rank = []
    cands = sorted(set(r["model"] for r in t2735_formal))
    for cand in cands:
        ok = True
        ds = []
        for fold in ["F1", "F2"]:
            for cell in ["T3_ROLE_YES_35_70", "PTS_RIM_YES_35_70"]:
                for metric in ["d_brier", "d_ll"]:
                    r = by_id.get(f"T2735U|{fold}|{cell}|{cand}|{metric}")
                    if r is None:
                        continue
                    ci_g = r.get("ci_gid") or [None, None]
                    ci_d = r.get("ci_date") or [None, None]
                    if not (r.get("delta") is not None and r["delta"] < 0 and
                            ci_g[1] is not None and ci_g[1] < 0 and
                            ci_d[1] is not None and ci_d[1] < 0 and
                            r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                        ok = False
                    if metric == "d_brier" and r.get("delta") is not None:
                        ds.append(r["delta"])
        t2735_rank.append({"candidate": cand, "pass_both_folds_all_metrics": bool(ok),
                           "mean_d_brier": float(np.mean(ds)) if ds else None})
    t2735_rank.sort(key=lambda x: (x["mean_d_brier"] if x["mean_d_brier"] is not None else 9e9))
    as_cells = []
    for k, c in (shadow.get("cells") or {}).items():
        if not isinstance(c, dict) or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            pt = (c.get(tag) or {}).get("point") or {}
            if pt.get("adverse_vs_all") is not None and pt.get("n_fill", 0) >= MIN_ROI_N:
                as_cells.append({"cell": k, "tag": tag, "n_fill": pt.get("n_fill"),
                                 "adverse_vs_all": pt.get("adverse_vs_all"),
                                 "roi_fill_ceil": pt.get("roi_fill_ceil"),
                                 "n_dates": pt.get("n_dates")})
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    return {
        "coverage_gate": cov_gate, "EDGE": EDGE, "DEPLOYABLE_FIX": deployable_fix,
        "verdict": verdict, "deploy_cells": deploy_cells, "edge_cells": edge_cells,
        "cell_detail": cell_detail, "t2735_rank": t2735_rank,
        "maker_reduction_cells": maker_reduction_cells, "maker_as_cells_note": as_cells,
        "n_formal_tests": int(len(all_formal)),
        "bh_le_005": int(sum(1 for r in all_formal if (r.get("q_bh") or 1) <= 0.05)),
        "holm_le_005": int(sum(1 for r in all_formal if (r.get("q_holm") or 1) <= 0.05)),
    }


def run_frozen_eval(primary_rows):
    fsum = {"preds_rows": 0, "variant": None}
    blind_summary = None
    try:
        if primary_rows is None or len(primary_rows) < 50:
            return fsum, blind_summary
        z = primary_rows.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["p_B1"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z["p_" + HYB_MODEL], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", VARIANT, "--family", FAMILY,
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market"]
            fsum["variant"] = VARIANT
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model",
                                                           "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                       "comparisons", "blocks", "notes"] if k in bj}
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
    return fsum, blind_summary


def write_report(results, verdict):
    cov = results["coverage"]
    ha = results["historical_audit"]
    thr = results["thresholds"]
    pbp_cov = results.get("pbp_coverage") or {}
    emp = results.get("empirical") or {}
    L = []
    A = L.append
    A("# FBQ-574: Direct PBP Spatial Corner-3 Allowed, Backup-Center Rim-Protection Drop-Off & Star Drive-and-Kick Assisted-3PM -> Role-Player 3PM and Rim-Scorer PTS")
    A(f"Generated: {results['generated_at']} | Seed: {results['seed']} | B={results['bootstrap_B']} | Verdict: **{verdict}**")
    A("")
    A("## Objective & Hypothesis")
    A("- Branching FBQ-550 (where box opp_def_3pa_share10 vs true PBP corner-3 allowed had r=0.037, while box star drive-and-kick gravity vs star-assisted 3PM had r=0.551): replace box proxies with direct PBP shot-zone geometry (corner-3 allowed, rim protection, backup-center rim-protection drop-off, star drive-and-kick assisted-3PM) and test role-player 3PM and rim-scorer PTS props strictly over logit(B1_market_close) / real Kalshi ask.")
    A("- Counter-hypothesis: direct PBP spatial features are already priced in the real-vig close / Kalshi ask and do not survive clustered uncertainty, exact ceil fees, and multiplicity control; NO EDGE.")
    A("")
    A("## Data & Fixed Split")
    A(f"- Historical F1/F2 real-vig `consensus_main` ONLY: total legs={ha['total_rows']:,}; banned translated_main_fair rows={ha['nba_translated_main_fair_banned']:,}; consensus_main rows={ha['nba_consensus_main_rows']:,}; fair==ask rate={fmt(ha['fair_eq_ask_rate'],6)}; featured legs={ha['featured_rows']:,}; by_season={ha['featured_by_season']}; by_market={ha.get('featured_by_market')}; YES 35-70 rows={ha['yes_35_70_rows']:,}; role 3PM YES 35-70 rows={ha['role_yes_35_70_rows']:,}; rim-scorer PTS YES 35-70 rows={ha['rim_yes_35_70_rows']:,}; base join match={fmt(ha['base_join_match_rate'],4)}, line match={fmt(ha['line_match_rate'],4)}.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`, KXNBA3PT + KXNBAPTS): quote files={cov['quote_files']}, quote rows={cov['quote_total_rows']:,}; Dec ET settled dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; NBA 3PT tickers={cov.get('nba_3pt_tickers_dec',0):,} across {cov.get('nba_3pt_dates_dec',0)} ET dates; NBA PTS tickers={cov.get('nba_pts_tickers_dec',0):,} across {cov.get('nba_pts_dates_dec',0)} ET dates; entry sides={cov['entry_ticker_sides']:,}; main-line YES 35-70 sides={cov['yes_35_70_main']:,}; all-line YES 35-70 sides={cov['yes_35_70_all_lines']:,}; matched box={cov['matched_box_raw']:,}; DNP excluded={cov['dnp_excluded']}; unmatched={cov['unmatched_box']}; featured OOS rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates and {cov['featured_games']} games; by_market={cov.get('featured_by_market')}.")
    A(f"- Forward-leg coverage audit: Dec-2026 all-sport legs={cov['forward_dec_all_legs']:,} over {cov['forward_dec_all_dates']} ET dates; NBA legs={cov['forward_dec_nba_legs']:,} over {cov['forward_dec_nba_dates']} ET dates; multi-date gate (15+ dates, 23k+ valid sides)={results['gates']['coverage_gate']}.")
    A("- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 (16 ET dates) zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).")
    A(f"- Pre-registered F1-train thresholds (q={thr['quantile']}, n_t3={thr['f1_t3_n']:,}, n_pts={thr['f1_pts_n']:,}): opp_pbp_def_c3_share10>={fmt(thr['c3_share'],4)}; star_pbp_ast3pm_rate10>={fmt(thr['star_ast3'],4)}; pbp_backup_rim_dropoff10>={fmt(thr['backup_drop_t3'],4)} (3PM) / >={fmt(thr['backup_drop_pts'],4)} (PTS); opp_pbp_rim_fg10>={fmt(thr['rim_fg_soft'],4)}; star_drive_kick_gravity>={fmt(thr['star_gravity'],4)}.")
    A("")
    A("## Feature Engineering & True-PBP Sources (Strictly Prior-Causal)")
    A(f"- Direct PBP aggregate shot zones (`espn.jsonl`, 2023-24..2025-26): {pbp_cov.get('espn_team_games',0):,} team-games and {pbp_cov.get('espn_player_games',0):,} player-games; team prior-10 rim FG% allowed/frequency, 3PA share/rate allowed, 3PM rate allowed; player prior-10 rim share, rim FG%, 3PA share, rim attempts and 3PA per 36.")
    A(f"- Full-PBP text parse (2025-26 `summary_slim` + 2026-27 raw summaries): games={pbp_cov.get('full_games',0):,}, team-games={pbp_cov.get('full_team_games',0):,}, valid 5-man stint games={pbp_cov.get('stint_valid_games',0):,}; exact corner-3 (text distance <=23 ft, or corner coordinates in raw summaries), star-assisted 3PM (star = prior-10 team top-usage player), player assisted-3PM/corner-3 shares, and on-court backup-center rim-protection drop-off (rim FG% allowed with primary center on court minus with backup center on court).")
    A(f"- Direct corner-3 history (`player_shot.parquet`): 2023-24 full season plus early 2024-25 games; missing 2024-25 games use a causal carry-forward of each team's last observed PBP corner-3 share (no future data) multiplied by the direct PBP 3PA allowed rate. Pre-2025-26 backup-center drop-off falls back to causal box backup-center minute exposure x prior PBP soft-rim deviation; pre-2025-26 star-assisted 3PM falls back to the box star drive-and-kick proxy (r=0.551 with direct PBP in FBQ-550). These fallbacks are reported explicitly; the direct-only arm is evaluated within 2025-26 and on F3.")
    A("- Rim-scorer definition (strictly prior-10 PBP): prior min>=12, prior PBP rim attempt share>=0.35, prior PBP rim attempts>=2.5/game.")
    A("- Role-player 3PM definition: prior min>=12, prior usage share<0.13, prior 3PA>=1.5/game.")
    A("- Creative t2735u candidates tested univariate walk-forward vs B1 on T3_ROLE_YES_35_70 and PTS_RIM_YES_35_70: " + ", ".join(CREATIVE_CANDIDATES) + ".")
    if emp:
        A("")
        A("## Empirical PBP Validation (2025-26 unless noted)")
        A(f"- Box opp_def_3pa_share10 vs true PBP opponent corner-3 share allowed corr={fmt(emp.get('corr_box_vs_pbp_c3_share'),3)} (n={emp.get('n_corr_c3',0):,}); box star_drive_kick_gravity vs true PBP star-assisted 3PM rate corr={fmt(emp.get('corr_box_vs_pbp_star_ast3'),3)} (n={emp.get('n_corr_star',0):,}).")
        A(f"- 2025-26 ROLE 3PM YES 35-70 hit rate high vs low true PBP opp corner-3 share allowed: delta={fmt((emp.get('role3_high_vs_low_c3') or {}).get('delta'),4)} CI_gid={fmt_ci((emp.get('role3_high_vs_low_c3') or {}).get('ci_gid'),4)} CI_date={fmt_ci((emp.get('role3_high_vs_low_c3') or {}).get('ci_date'),4)}.")
        A(f"- 2025-26 RIM PTS YES 35-70 hit rate high vs low true PBP opponent rim FG% allowed: delta={fmt((emp.get('rim_pts_high_vs_low_rimfg') or {}).get('delta'),4)} CI_gid={fmt_ci((emp.get('rim_pts_high_vs_low_rimfg') or {}).get('ci_gid'),4)}; high vs low backup-center rim drop-off: delta={fmt((emp.get('rim_pts_high_vs_low_backup_drop') or {}).get('delta'),4)} CI_gid={fmt_ci((emp.get('rim_pts_high_vs_low_backup_drop') or {}).get('ci_gid'),4)}.")
    A("")
    A("## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main; conservative p=max gid/date; primary PBP_HYBRID_LOGIT)")
    A("| Fold | Cell | n | B1 Brier | Box Brier | Hybrid Brier | Hybrid dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |")
    A("|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---:|---:|")
    byid = {r["id"]: r for r in results["formal_tests"]}
    for fold in ["F1", "F2"]:
        fo = results["historical_folds"][fold]
        for cell in HIST_CELLS:
            c = fo["cells"].get(cell, {})
            if not c or c.get("insufficient"):
                continue
            st = c.get(HYB_MODEL) or {}
            stb = c.get(BOX_MODEL) or {}
            if not st:
                continue
            r_b = byid.get(f"{fold}|{cell}|{HYB_MODEL}|d_brier", {})
            A(f"| {fold} | {cell} | {st['n']} | {fmt(st['brier_market'])} | {fmt(stb.get('brier_model'))} | {fmt(st['brier_model'])} | {fmt(st['d_brier'])} | {fmt_ci(st['ci_gid']['d_brier'])} | {fmt_ci(st['ci_date']['d_brier'])} | {fmt(st['d_ll'])} | {fmt_ci(st['ci_gid']['d_ll'])} | {fmt(r_b.get('q_bh'),4)} | {fmt(r_b.get('q_holm'),4)} |")
    A("")
    A("## t2735u Creative Candidate Walk-Forward Tests (univariate offset logit; ranked by mean dBrier)")
    for t in results["gates"]["t2735_rank"][:10]:
        A(f"- {t['candidate']}: mean_dBrier={fmt(t['mean_d_brier'],5)}, pass_both_folds_all_metrics={t['pass_both_folds_all_metrics']}")
    if results.get("pbp_arm"):
        pa = results["pbp_arm"]
        for k in ["hist_split_tpm", "hist_split_pts"]:
            hs = pa.get(k)
            if not hs:
                continue
            A("")
            A(f"## Supplementary Direct-PBP Arm ({k}; within-2025-26 chronological split; cut={hs.get('cut_date')}, train n={hs.get('train_n')}, test n={hs.get('test_n')})")
            for cell, st in (hs.get("cells") or {}).items():
                A(f"- {cell}: n={st['n']}, dBrier={fmt(st['d_brier'])}, CI_gid={fmt_ci(st['ci_gid_brier'])}, CI_date={fmt_ci(st['ci_date_brier'])}, dLL={fmt(st['d_ll'])}, CI_gid={fmt_ci(st['ci_gid_ll'])}")
    A("")
    A("## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)")
    A("| Cell | n | dates | hit | mean ask | Brier mid | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|")
    for cell in F3_CELLS:
        c = results["f3"]["cells"].get(cell, {})
        if not c or c.get("insufficient"):
            continue
        diag = (c.get("diag_" + HYB_MODEL) or {})
        ra = c.get("ROI_ALL") or {}
        re = c.get("ROI_EDGE") or {}
        rb = byid.get(f"F3|{cell}|ROI_ALL|roi", {})
        A(f"| {cell} | {c.get('n',0)} | {c.get('n_dates',0)} | {fmt(c.get('hit_rate'),3)} | {fmt(c.get('mean_ask'),3)} | {fmt(diag.get('brier_market_mid'))} | {fmt(diag.get('brier_model'))} | {fmt((diag.get('brier_model',0)-diag.get('brier_market_mid',0)) if diag else None)} | {pct(ra.get('roi'))} | {pct_ci(ra.get('ci_gid'))} | {pct_ci(ra.get('ci_date'))} | {fmt(rb.get('q_bh'),4)} | {re.get('n',0)} | {pct(re.get('roi'))} | {pct_ci(re.get('ci_gid'))} |")
    if results.get("pbp_arm", {}).get("arm_f3"):
        af = results["pbp_arm"]["arm_f3"]
        A("")
        A("## Supplementary Direct-PBP Arm F3 (train 2025-26 direct features; F3 PBP rows)")
        for cell, c in (af.get("cells") or {}).items():
            if not c or c.get("n", 0) == 0:
                continue
            ra = c.get("ROI_ALL") or {}
            re = c.get("ROI_EDGE") or {}
            A(f"- {cell}: n={c.get('n',0)}, dates={c.get('n_dates',0)}, hit={fmt(c.get('hit_rate'),3)}, mean ask={fmt(c.get('mean_ask'),3)}, ROI_all={pct(ra.get('roi'))} CI_gid={pct_ci(ra.get('ci_gid'))} CI_date={pct_ci(ra.get('ci_date'))}, ROI_edge n={re.get('n',0)} roi={pct(re.get('roi'))}")
    A("")
    A("## Maker Fill-Conditional Simulation (CoS-064 Guardrail 3: shadow_sim.parquet; strict min ask <= L at bid and bid+1c)")
    sh = results["shadow_maker"]
    A(f"- shadow cache rows={sh.get('shadow_cache_rows',0):,}; NBA matched rows={sh.get('shadow_nba_rows',0):,}; dates={len(sh.get('shadow_dates',[]))} (diagnostic <15 dates; not gate-qualifying).")
    for k, c in (sh.get("cells") or {}).items():
        if not isinstance(c, dict) or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            cc = c.get(tag) or {}
            pt = cc.get("point") or {}
            if not pt:
                continue
            A(f"- {k} | {tag}: n={pt.get('n',0)}, fills={pt.get('n_fill',0)}, fill_rate={fmt(pt.get('fill_rate'),3)}, y_fill={fmt(pt.get('y_fill'),3)}, y_all={fmt(pt.get('y_all'),3)}, AS={fmt(pt.get('adverse_vs_all'),4)} CI_gid={fmt_ci((cc.get('ci_gid') or {}).get('adverse_vs_all'),4)}, ROI_fill={pct(pt.get('roi_fill_ceil'))} CI_gid={pct_ci((cc.get('ci_gid') or {}).get('roi_fill_ceil'))}")
    A("")
    A("## Gates & Ruling")
    g = results["gates"]
    A(f"- Coverage gate (15+ ET dates, 23k+ valid sides, 15+ featured dates)={g['coverage_gate']}; formal tests={g['n_formal_tests']}; BH<=0.05={g['bh_le_005']}; Holm<=0.05={g['holm_le_005']}; EDGE={g['EDGE']}; DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; deck cells={g['deploy_cells']}; edge cells={g['edge_cells']}.")
    A(f"- Verdict: **{verdict}**.")
    fe = results.get("frozen_evaluator") or {}
    bl = results.get("blind_recompute") or {}
    A("")
    A("## Frozen Evaluator & Blind Recompute")
    A(f"- Frozen evaluator preds rows={fe.get('preds_rows',0)}, variant={fe.get('variant')}, metrics={json.dumps(fe.get('metrics', {}))}; blind recompute result={bl.get('result')}, n_recomputed={bl.get('n_recomputed')}.")
    A("")
    A("## Limitations")
    A("- Full raw ESPN play-by-play for 2023-24 and 2024-25 is no longer on disk (offloaded); direct PBP history for those seasons is limited to aggregate shot zones (`espn.jsonl`) plus 2023-24/early-2024-25 `player_shot` corner-3 detail. 2024-25 corner-3 uses a causal carry-forward; backup-center stints and star-assisted 3PM are direct only for 2025-26 and 2026-27.")
    A("- F1/F2 primary `PBP_HYBRID_LOGIT` therefore uses direct PBP spatial features where present and documented causal fallbacks for missing pre-2025-26 text detail; the direct-only arm covers within-2025-26 and F3.")
    A("- F3 KXNBA3PT/KXNBAPTS main-line YES 35-70c cells are thinnish over 16 ET dates, so clustered CIs are wide and small cells are descriptive only.")
    A("- Shadow maker cache covers 10 ET dates (<15), so maker results are diagnostic and cannot qualify the EDGE gate.")
    A("")
    A("## Artifacts")
    A(f"- Script `{STEM}.py`; metrics `{STEM}.json`; report `{STEM}.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    return "\n".join(L) + "\n"


def append_master(results, verdict):
    marker = "## FBQ-574 verified summary"
    g = results["gates"]
    cov = results["coverage"]
    f1c = results["historical_folds"]["F1"]["cells"]
    f2c = results["historical_folds"]["F2"]["cells"]
    sh = results["shadow_maker"]
    emp = results.get("empirical") or {}

    def cs(fc, cell, model=HYB_MODEL):
        st = (fc.get(cell) or {}).get(model) or {}
        if not st:
            return "n=0 dBrier=- dLL=-"
        return f"n={st.get('n',0)} dBrier={fmt(st.get('d_brier'))} dLL={fmt(st.get('d_ll'))}"

    f3t = results["f3"]["cells"].get("T3_ROLE_YES_35_70", {})
    f3r = results["f3"]["cells"].get("PTS_RIM_YES_35_70", {})
    rat, rar = f3t.get("ROI_ALL") or {}, f3r.get("ROI_ALL") or {}
    s1 = (f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); FBQ-574 direct PBP spatial corner-3 allowed + backup-center rim drop-off + star drive-and-kick assisted-3PM -> role-player 3PM & rim-scorer PTS, tested strictly over logit(B1_market_close)/real Kalshi ask; coverage gate={g['coverage_gate']} (Dec ET settled dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 featured rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates, DNP excluded={cov['dnp_excluded']}); formal tests={g['n_formal_tests']}, BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}, B=2000 gid/ET-date clustered.")
    s2 = (f"2. **True-PBP coupling:** box opp_def_3pa_share10 vs PBP opp corner-3 share allowed corr={fmt(emp.get('corr_box_vs_pbp_c3_share'),3)}; box star drive-and-kick gravity vs PBP star-assisted 3PM corr={fmt(emp.get('corr_box_vs_pbp_star_ast3'),3)}; full-PBP games={results.get('pbp_coverage',{}).get('full_games',0):,}, valid stint games={results.get('pbp_coverage',{}).get('stint_valid_games',0):,}, ESPN aggregate team-games={results.get('pbp_coverage',{}).get('espn_team_games',0):,}.")
    s3 = (f"3. **F1/F2 OOS vs B1_market_close (real-vig consensus_main only, translated_main_fair used=0, zero gid overlap):** F1 T3_ROLE_YES_35_70 {cs(f1c,'T3_ROLE_YES_35_70')}; F2 {cs(f2c,'T3_ROLE_YES_35_70')}; F1 PTS_RIM_YES_35_70 {cs(f1c,'PTS_RIM_YES_35_70')}; F2 {cs(f2c,'PTS_RIM_YES_35_70')}; primary model {HYB_MODEL}; passing F1+F2 Brier/log-loss gate={g['deploy_cells']}.")
    s4 = (f"4. **F3 Dec-2026 real Kalshi + maker sim:** role 3PM YES 35-70 n={f3t.get('n',0)} over {f3t.get('n_dates',0)} ET dates, hit={fmt(f3t.get('hit_rate'),3)}, mean ask={fmt(f3t.get('mean_ask'),3)}, ROI_all={pct(rat.get('roi'))} CI_gid={pct_ci(rat.get('ci_gid'))}; rim PTS YES 35-70 n={f3r.get('n',0)}, hit={fmt(f3r.get('hit_rate'),3)}, mean ask={fmt(f3r.get('mean_ask'),3)}, ROI_all={pct(rar.get('roi'))} CI_gid={pct_ci(rar.get('ci_gid'))}; shadow maker rows={sh.get('shadow_cache_rows',0):,} matched={sh.get('shadow_nba_rows',0):,} dates={len(sh.get('shadow_dates',[]))} (diagnostic <15 dates).")
    s5 = (f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date from UTC->America/New_York everywhere; Nov 28-29 excluded; real-vig consensus_main / real Kalshi asks only (translated_main_fair used=0); shadow_sim fill-conditional maker sim; frozen_evaluator+blind_recompute on F3 primary OOS predictions with temp dumps deleted; no SQLite opened, no live wiring/API/secrets/bets/git commit/push.")
    lines = [s1, s2, s3, s4, s5]
    txt = open(MASTER, encoding="utf-8").read() if os.path.exists(MASTER) else ""
    if marker in txt:
        prefix = txt[: txt.index(marker)].rstrip("\n") + "\n"
    else:
        prefix = txt.rstrip("\n") + "\n" if txt else ""
    with open(MASTER, "w", encoding="utf-8") as fh:
        fh.write(prefix + ("\n" if prefix else "") + "\n".join([marker] + lines) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


# ======================================================================
# Empirical validation
# ======================================================================
def empirical_validation(hist, pbp_tabs, full_tabs):
    emp = {}
    tg = pbp_tabs["team_grid"].copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    # box opp_def_3pa_share10 is in team_df? we have hist team_df earlier via feat; use pbp grid own espn
    # Build box opponent defensive proxy from team_df star etc: use grid's espn own 3pa share of opponent
    # For correlation, use feat_df rows? Simpler: team_df not passed; use hist rows (2025-26) at player level.
    h = hist[(hist["season"] == "2025-26")].copy()
    m = pd.to_numeric(h.get("opp_def_3pa_share10"), errors="coerce").notna() & \
        pd.to_numeric(h.get("opp_pbp_def_c3_share10"), errors="coerce").notna()
    if m.sum() > 30:
        emp["corr_box_vs_pbp_c3_share"] = float(np.corrcoef(
            h.loc[m, "opp_def_3pa_share10"].astype(float),
            h.loc[m, "opp_pbp_def_c3_share10"].astype(float))[0, 1])
        emp["n_corr_c3"] = int(m.sum())
    m2 = pd.to_numeric(h.get("star_drive_kick_gravity"), errors="coerce").notna() & \
        pd.to_numeric(h.get("star_pbp_ast3pm_rate10"), errors="coerce").notna()
    if m2.sum() > 30:
        emp["corr_box_vs_pbp_star_ast3"] = float(np.corrcoef(
            h.loc[m2, "star_drive_kick_gravity"].astype(float),
            h.loc[m2, "star_pbp_ast3pm_rate10"].astype(float))[0, 1])
        emp["n_corr_star"] = int(m2.sum())
    # hit-rate splits on 2025-26 YES 35-70
    sub = h[(h["side_yes"] == 1) & (h["ask"].between(0.35, 0.70))].copy()
    r3 = sub[(sub["market"] == "tpm") & (sub["role_player"] == 1)].copy()
    v = pd.to_numeric(r3.get("opp_pbp_def_c3_share10"), errors="coerce")
    if v.notna().sum() > 30:
        med = float(np.nanmedian(v.dropna()))
        st = boot_diff_means(r3.loc[v.notna(), "y"], (v.loc[v.notna()] >= med).astype(float),
                             r3.loc[v.notna(), "gid"].astype(str), r3.loc[v.notna(), "date"].astype(str),
                             seed=SEED + 9001, B=B_BOOT)
        st["median_split"] = med
        emp["role3_high_vs_low_c3"] = st
    rp = sub[(sub["market"] == "pts") & (sub["rim_scorer"] == 1)].copy()
    for col, key, seedv in [("opp_pbp_rim_fg10", "rim_pts_high_vs_low_rimfg", 9002),
                            ("pbp_backup_rim_dropoff10", "rim_pts_high_vs_low_backup_drop", 9003)]:
        v = pd.to_numeric(rp.get(col), errors="coerce")
        if v.notna().sum() > 30:
            med = float(np.nanmedian(v.dropna()))
            st = boot_diff_means(rp.loc[v.notna(), "y"], (v.loc[v.notna()] >= med).astype(float),
                                 rp.loc[v.notna(), "gid"].astype(str), rp.loc[v.notna(), "date"].astype(str),
                                 seed=SEED + seedv, B=B_BOOT)
            st["median_split"] = med
            emp[key] = st
    return emp


# ======================================================================
# Main
# ======================================================================
def main():
    log(f"start {STUDY}")
    for pth in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(pth, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if pth.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")
    res_map, res_counts = load_results_map()
    pg_all, tg_all, pg_raw = FB.load_combined_box()
    feat_df, team_df = FB.build_features(pg_all, tg_all)
    feat_df = add_extra_box_features(pg_all, feat_df)
    espn_tabs = parse_espn_pbp(pg_all, tg_all)
    full_tabs = parse_full_pbp(pg_all, tg_all, team_df)
    pbp_tabs = build_pbp_tables(pg_all, tg_all, team_df, espn_tabs, full_tabs)
    feat_df = attach_pbp_features(feat_df, pbp_tabs)
    hist, hist_audit = load_hist_legs(feat_df)
    thr = prereg_thresholds(hist)
    hist_folds, hist_formal = run_hist_folds(hist, thr)
    t2735_out, t2735_formal = run_t2735u_hist(hist, thr)
    f3, cov = load_f3_panel(feat_df, pg_raw, res_map)
    if len(f3) > 0:
        models = train_final_models(hist)
        f3 = predict_panel(f3, models)
        f3_out, f3_formal = eval_f3(f3, thr)
    else:
        models = {}
        f3_out, f3_formal = {"cells": {}, "main_base_n": 0}, []
    shadow = run_shadow_maker(f3, thr) if len(f3) > 0 else {"cells": {}, "formal": []}
    maker_formal = shadow.pop("formal", [])
    pbp_out = run_pbp_arm(hist, f3, thr) if len(f3) > 0 else {"formal": []}
    pbp_formal = pbp_out.pop("formal", [])
    emp = empirical_validation(hist, pbp_tabs, full_tabs)
    all_formal = hist_formal + t2735_formal + f3_formal + maker_formal + pbp_formal
    finalize_formal(all_formal)
    gates = compute_gates(hist_formal, t2735_formal, f3_formal, maker_formal, pbp_formal,
                          cov, f3_out, shadow, thr)
    primary_panel = f3_out.pop("primary_f3_panel", None)
    fe, blind = run_frozen_eval(primary_panel)
    pbp_cov = {
        "espn_team_games": int(len(espn_tabs["team_all"])),
        "espn_player_games": int(len(espn_tabs["player"])),
        "full_games": int(full_tabs.get("n_games", 0)),
        "full_team_games": int(full_tabs.get("n_team_games", 0)),
        "stint_valid_games": int(full_tabs.get("stint_valid_games", 0)),
        "direct_team_rows": int(len(full_tabs.get("team", []))),
        "direct_player_rows": int(len(full_tabs.get("player", []))),
    }
    results = {
        "study": STUDY,
        "title": "FBQ-574 Direct PBP Spatial Corner-3 Allowed, Backup-Center Rim-Protection Drop-Off & Star Drive-and-Kick Assisted-3PM -> Role-Player 3PM and Rim-Scorer PTS",
        "generated_at": datetime.now(ZoneInfo("UTC")).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": gates["verdict"],
        "coverage": cov, "historical_audit": hist_audit, "thresholds": thr,
        "pbp_coverage": pbp_cov, "empirical": emp,
        "results_counts": res_counts,
        "historical_folds": hist_folds,
        "t2735u": {"cells": t2735_out},
        "f3": {"cells": f3_out.get("cells", {}), "main_base_n": f3_out.get("main_base_n", 0)},
        "shadow_maker": shadow,
        "pbp_arm": pbp_out,
        "formal_tests": all_formal,
        "gates": gates,
        "frozen_evaluator": fe, "blind_recompute": blind,
        "config": {"min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
                   "min_prior_games": MIN_PRIOR_GAMES, "C_model": C_MODEL,
                   "star_usg": STAR_USG, "role_min": ROLE_MIN, "role_tpa": ROLE_TPA,
                   "rim_min": RIM_MIN, "rim_share_min": RIM_SHARE_MIN, "rim_att_min": RIM_ATT_MIN,
                   "spread_max": SPREAD_MAX, "taker_fee": TAKER, "maker_fee": MAKER,
                   "min_sd_tpm": MIN_SD_TPM, "thr_q": THR_Q,
                   "corner3_dist_ft_le": 23, "prop_series": PROP_SERIES},
    }
    safe = sanitize(results)
    txt_json = json.dumps(safe, indent=2, allow_nan=False)
    if re.search(r"(?<![A-Za-z0-9_])(?:nan|NaN|NAN|-?inf|-?Inf|-?INF|Infinity|-Infinity)(?![A-Za-z0-9_])", txt_json):
        raise SystemExit("non-finite token in JSON")
    OUT_JSON.write_text(txt_json + "\n", encoding="utf-8")
    md = write_report(safe, gates["verdict"])
    OUT_MD.write_text(md, encoding="utf-8")
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size} bytes) and {OUT_MD.name} ({OUT_MD.stat().st_size} bytes)")
    v = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                       capture_output=True, text=True)
    log(f"verify_study_evidence rc={v.returncode}")
    if v.returncode != 0:
        print((v.stdout or v.stderr)[-2000:], flush=True)
    if v.returncode == 0:
        append_master(safe, gates["verdict"])
    else:
        log("MASTER append SKIPPED because verifier failed")
    print(json.dumps({
        "verdict": gates["verdict"], "EDGE": gates["EDGE"],
        "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
        "coverage_gate": gates["coverage_gate"],
        "formal_tests": gates["n_formal_tests"],
        "bh_le_005": gates["bh_le_005"], "holm_le_005": gates["holm_le_005"],
        "deploy_cells": gates["deploy_cells"], "edge_cells": gates["edge_cells"],
        "hist_rows": hist_audit["featured_rows"], "f3_rows": cov["featured_rows"],
        "f3_dates": cov["featured_dates"],
        "verify_rc": v.returncode,
        "frozen_metrics": fe.get("metrics"), "blind_result": (blind or {}).get("result"),
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
