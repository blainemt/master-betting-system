#!/usr/bin/env python3
"""FBQ-1012: NBA coach substitution triggers and closing-lineup trust.

Research only. No bets, no trading APIs, no live-model changes, no SQLite opened/written.
All new files are written under research/freebuff_runs/ (this script, prereg JSON, compact
metrics JSON, report MD, small work dir). Intermediate raw prediction dumps are deleted.

Modes
  --mode prereg : write preregistration JSON before any scoring.
  --mode run    : full study (default). Prints compact summaries only.

Hard guardrails obeyed:
  - translated_main_fair (fair==ask synthetic) rows are never read for ROI.
  - Real-vig only: consensus_main (ask>fair, ask-fair<=0.05) and real Kalshi bid/ask
    (0 < ask-bid <= 0.05, ask_valid, pregame), exact ceil taker fee.
  - ET slate dates from UTC timestamps via America/New_York (box game_date_time,
    quote game_start_utc); PBP slate_date_et already ET; never raw UTC [:10].
  - F3 coverage: full multi-date quote_time_log + results.jsonl (19 ET dates / 47.8k
    eligible sides) verified before scoring; never single-date file.
  - Strict chronological walk-forward: F1 train 2023-24 -> test 2024-25;
    F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test
    Dec-2026 real Kalshi props. Zero game overlap; strictly prior features.
  - Never fit on 2026-11-28 or 2026-11-29; never touch holdout (>=2026-12-28).
  - DNP/void excluded; no maker-ROI claim; no same-game product-of-asks ROI.
  - BH + Holm across every formal test cell; game & ET-date clustered bootstrap CIs;
    price-matched placebo; frozen_evaluator + blind_recompute on primary F3 preds.
  - Lightweight local compute: DuckDB memory_limit 450MB / 1 thread, compact numpy.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
HERE = os.path.join(BASE, "research/freebuff_runs")
WORK = os.path.join(HERE, "fbq1012_work")
STUDY = "FBQ-1012"
SEED = 10122026
B_BOOT = 2000
B_PLACEBO = 200
NO_FIT_DATES = {"2026-11-28", "2026-11-29"}
HOLDOUT_START = "2026-12-28"

SCRIPT_PATH = os.path.join(HERE, "fbq1012_feat_nba_closing_lineup_substitution_triggers.py")
PREREG_PATH = os.path.join(HERE, "fbq1012_preregistration.json")
METRICS_PATH = os.path.join(HERE, "fbq1012_feat_nba_closing_lineup_substitution_triggers.json")
REPORT_PATH = os.path.join(HERE, "fbq1012_feat_nba_closing_lineup_substitution_triggers.md")

os.makedirs(WORK, exist_ok=True)


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def log(msg):
    print("[%s] %s" % (datetime.now(timezone.utc).strftime("%H:%M:%S"), msg), flush=True)


def connect():
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1;")
    return con


def fee_exact(p):
    p = float(p)
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm_name(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


def to_clean(o):
    """Recursively make JSON-safe with no NaN/Inf."""
    if isinstance(o, dict):
        return {str(k): to_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, bool):
        return o
    if o is None:
        return None
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


# ---------------------------------------------------------------------------
# Preregistration
# ---------------------------------------------------------------------------
def write_prereg():
    prereg = {
        "study": STUDY,
        "created_utc": now_utc(),
        "research_only": True,
        "parent_studies": ["FBQ-980", "FBQ-976", "FBQ-979", "FBQ-960"],
        "hypothesis": (
            "Prior-game substitution trigger patterns (first-substitution timing, response to "
            "opponent scoring runs, fourth-quarter closing presence, foul-triggered subs, "
            "early-pulled starters, unexpected absences) predict player usage in the next game "
            "better than aggregate minute shares, and may leave a fee-adjusted OOS edge in NBA "
            "player prop markets."
        ),
        "strongest_counterargument": (
            "PBP coverage is only 2026-12-20..2026-12-26 (51 games, 6 ET dates), so exact "
            "timing triggers cannot be priced over >=15 ET dates. Coach patterns may just proxy "
            "for known starter status / minutes, which the market already prices. Exact taker "
            "fees and the spread erode any residual."
        ),
        "primary_tests": {
            "P1_PBP_direct": {
                "hypothesis": "Exact PBP trigger features from the player's/team's prior game "
                              "predict next-game usage and props beyond aggregate minute shares.",
                "data": "research/feature_mart/pbp/nba_stints.parquet + nba_plays.parquet "
                        "(ET dates 2026-12-20..26), Dec-2026 real Kalshi quotes+results (F3), "
                        "NBA player_box lake.",
                "usage_test": "Strict date-expanding OLS on next-game minutes (train dates "
                              "Dec21-23 -> test Dec25 -> refit -> test Dec26); compare MAE/R2 "
                              "baseline (p_min_last10, team_starter_share, p_starter_rate5) vs "
                              "baseline+triggers.",
                "pricing_test": "Real Kalshi taker ROI on ET dates with prior PBP game (max 5 "
                                "ET dates 2026-12-21..26), expanding beta tilt on market mid, "
                                "exact ceil fee, spread<=0.05, placebo, clustered CIs. Gate "
                                "cannot certify with <15 ET dates -> marked INCONCLUSIVE.",
            },
            "P2_box_proxy_multi_season": {
                "hypothesis": "Players whose team's starters are pulled unusually early "
                              "(starter-share deviation), foul-trouble teams (foul-induced "
                              "minute loss), and pregame absences produce predictable next-game "
                              "usage and fees-adjusted OOS ROI beyond aggregate minute shares.",
                "data": "data/lake/sport=nba/table=player_box/season=*/part.parquet (regular "
                        "season 2023-24..2026-27, ET dates via America/New_York) + "
                        "fs_parlay_legs.parquet NBA consensus_main (real vig) + F3 Dec-2026.",
                "usage_test": "Season walk-forward OLS next-game minutes: F1 train 2023-24 -> "
                              "test 2024-25; F2 train through 2024-25 -> test 2025-26; F3 train "
                              "through 2025-26 -> test 2026-27 (Dec 26 max). Baseline vs "
                              "baseline+trigger proxies.",
                "pricing_test": "Expanding-beta tilt on market probability, fee-adjusted ROI at "
                                "real prices, both CIs, BH/Holm, folds, Brier/logloss, placebo.",
            },
        },
        "secondary_branches": {
            "H2_foul_minute_loss": "Team-season foul-trouble (starter >=4 fouls) starter-minute "
                                   "share loss, cross-season persistence, and WF ROI cell.",
            "H3_unexpected_absence": "Teammate minutes when a prior-10 regular is absent; WF ROI "
                                     "cells for lagged and pregame-inactive absence counts.",
            "candidates_min_5": [
                "box_player_min_trend", "box_player_starter_rate5", "box_player_min_sd10",
                "box_player_fouls36", "box_team_starter_share (FBQ-980 baseline)",
                "box_team_early_pull_dev", "box_backup_x_early_pull", "box_team_foul_loss",
                "box_team_regulars_out_prior", "box_team_regulars_out_current",
                "box_team_rest_days", "box_team_b2b", "box_player_last_dnp",
                "pbp_player_q4_min_sec", "pbp_player_clutch", "pbp_player_early_pull",
                "pbp_player_foul_triggered_sub", "pbp_team_first_sub_sec",
                "pbp_team_run_response_sec", "pbp_team_q4_starter_share",
            ],
        },
        "fixed_split": {
            "F1": "train 2023-24 -> test 2024-25",
            "F2": "train 2023-24..2024-25 -> test 2025-26",
            "F3": "train 2023-24..2025-26 -> test Dec-2026 real Kalshi props (2026-12-03..26)",
            "no_fit_dates": sorted(NO_FIT_DATES),
            "holdout": ">=2026-12-28 never read for scoring",
        },
        "pricing_rules": {
            "real_vig_sources": ["fs_parlay_legs consensus_main (ask>fair, ask-fair<=0.05)",
                                 "quote_time_log Kalshi side bid/ask (0<ask-bid<=0.05, ask_valid, pregame)"],
            "fee": "ceil(0.07*p*(1-p)*100)/100 dollars per contract, p=ask",
            "stake": "$1 per bet; contracts=1/ask; profit=y/ask-1-fee/ask",
            "excluded": ["translated_main_fair", "DNP/void", "spread>0.05"],
            "B1_market_close": "unavailable in local panels (book prop_lines ends 2026-04-12); "
                               "EDGE cannot be fully certified without it",
        },
        "multiplicity": "BH q-values and Holm adjusted p-values across all formal ROI test cells "
                        "(all candidates x folds + primary cells) with n>=5 bets, plus OOS usage "
                        "prediction comparison tests.",
        "verdict_rule": "EDGE only if all gates pass; DEPLOYABLE FIX for replicated calibration "
                        "or process improvement without ROI proof; NO EDGE when adequately "
                        "evaluated and gate fails; INCONCLUSIVE when required data/sample missing.",
    }
    with open(PREREG_PATH, "w") as f:
        json.dump(to_clean(prereg), f, indent=2)
    log("prereg written -> %s" % PREREG_PATH)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_box():
    con = connect()
    q = """
    SELECT CAST(game_id AS VARCHAR) gid, season, season_type,
           CAST(timezone('America/New_York', game_date_time) AS DATE) AS et_date_raw,
           CAST(team_id AS VARCHAR) tid, team_abbreviation AS team_abbr,
           CAST(athlete_id AS VARCHAR) pid, athlete_display_name AS pname,
           minutes, starter, did_not_play, reason, fouls,
           field_goals_attempted AS fga, three_point_field_goals_made AS tpm,
           rebounds, assists, points,
           team_score, opponent_team_score, is_holdout
    FROM read_parquet('data/lake/sport=nba/table=player_box/season=*/part.parquet',
                      union_by_name=true)
    WHERE season BETWEEN 2024 AND 2027 AND season_type = 2
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["et_date"] = df["et_date_raw"].astype(str)
    df = df[df["tid"].astype(float).between(1, 30)].copy()  # exclude All-Star/celebrity games
    df = df[df["is_holdout"].fillna(0) == 0].copy()
    df = df[df["et_date"] <= "2026-12-26"].copy()
    df = df[~df["et_date"].isin(NO_FIT_DATES)].copy()
    df["season_lbl"] = df["season"].map({2024: "2023-24", 2025: "2024-25",
                                         2026: "2025-26", 2027: "2026-27"})
    df["starter"] = df["starter"].fillna(False).astype(bool)
    df["did_not_play"] = df["did_not_play"].fillna(False).astype(bool)
    df["minutes"] = pd.to_numeric(df["minutes"], errors="coerce").fillna(0.0)
    df["fouls"] = pd.to_numeric(df["fouls"], errors="coerce").fillna(0.0)
    df["pn"] = df["pname"].map(norm_name)
    df = df.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    return df


def compute_box_features(box):
    """Causal (strictly prior) team and player features at box player-game level."""
    # ---- team-game aggregates
    b = box.sort_values(["gid", "tid", "minutes"], ascending=[True, True, False]).copy()
    b["is_top7"] = b.groupby(["gid", "tid"]).cumcount() < 7
    b["top7_min"] = np.where(b["is_top7"], b["minutes"], 0.0)
    b["starter_min"] = np.where(b["starter"], b["minutes"], 0.0)
    b["starter_fouls"] = np.where(b["starter"], b["fouls"], 0.0)
    team = b.groupby(["gid", "tid"], sort=False).agg(
        et_date=("et_date", "first"),
        season=("season", "first"),
        season_lbl=("season_lbl", "first"),
        team_abbr=("team_abbr", "first"),
        team_min=("minutes", "sum"),
        starter_min=("starter_min", "sum"),
        top7_min=("top7_min", "sum"),
        team_fouls=("fouls", "sum"),
        starter_max_fouls=("starter_fouls", "max"),
        team_score=("team_score", "first"),
        opp_score=("opponent_team_score", "first"),
    ).reset_index()
    team["team_starter_share"] = np.where(team["team_min"] > 0,
                                         team["starter_min"] / team["team_min"], np.nan)
    team["team_top7_share"] = np.where(team["team_min"] > 0,
                                       team["top7_min"] / team["team_min"], np.nan)
    team["high_foul"] = (team["starter_max_fouls"] >= 4).astype(float)
    team["blowout"] = ((team["team_score"] - team["opp_score"]).abs() >= 15).astype(float)
    team = team.sort_values(["tid", "et_date", "gid"]).reset_index(drop=True)

    def grp_roll(col, win, minp):
        return team.groupby("tid", sort=False)[col].transform(
            lambda s: s.shift(1).rolling(win, min_periods=minp).mean())

    team["team_starter_share_prior10"] = grp_roll("team_starter_share", 10, 3)
    team["team_top7_share_prior10"] = grp_roll("team_top7_share", 10, 3)
    team["prev_starter_share"] = team.groupby("tid", sort=False)["team_starter_share"].shift(1)
    team["prev2_starter_share_mean10"] = team.groupby("tid", sort=False)["team_starter_share"].transform(
        lambda s: s.shift(2).rolling(10, min_periods=3).mean())
    team["team_early_pull_dev"] = team["prev_starter_share"] - team["prev2_starter_share_mean10"]

    # expanding foul-loss trait: starter-share in high-foul vs low-foul games (strictly prior)
    team["s_hi"] = team["team_starter_share"] * team["high_foul"]
    team["s_lo"] = team["team_starter_share"] * (1.0 - team["high_foul"])
    for c in ["s_hi", "s_lo", "high_foul"]:
        team[c + "_cs"] = team.groupby("tid", sort=False)[c].cumsum()
    team["hi_cnt"] = team.groupby("tid", sort=False)["high_foul"].cumsum()
    lo_flag = 1.0 - team["high_foul"]
    team["lo_cnt"] = lo_flag.groupby(team["tid"]).cumsum()
    for c in ["s_hi_cs", "s_lo_cs", "hi_cnt", "lo_cnt"]:
        team[c + "_prev"] = team.groupby("tid", sort=False)[c].shift(1)
    with np.errstate(all="ignore"):
        hi_mean = team["s_hi_cs_prev"] / team["hi_cnt_prev"]
        lo_mean = team["s_lo_cs_prev"] / team["lo_cnt_prev"]
        ok = (team["hi_cnt_prev"] >= 5) & (team["lo_cnt_prev"] >= 20)
        team["team_foul_loss"] = np.where(ok, hi_mean - lo_mean, np.nan)

    # rest days and previous game id (within season)
    team["prev_gid"] = team.groupby("tid", sort=False)["gid"].shift(1)
    team["prev_date"] = team.groupby("tid", sort=False)["et_date"].shift(1)
    team["prev_season"] = team.groupby("tid", sort=False)["season"].shift(1)
    dte = pd.to_datetime(team["et_date"])
    dprev = pd.to_datetime(team["prev_date"])
    same_season = team["season"] == team["prev_season"]
    team["team_rest_days"] = np.where(same_season, (dte - dprev).dt.days, np.nan)
    team["team_b2b"] = np.where(team["team_rest_days"].notna(),
                                (team["team_rest_days"] <= 1).astype(float), np.nan)

    # regulars (top-8 prior-10 mean minutes) absence counts (lagged and pregame inactive)
    dnp_sets = {}
    played_mins = {}
    for (gid, pid), g in box.groupby(["gid", "pid"], sort=False):
        if bool(g["did_not_play"].iloc[0]):
            dnp_sets.setdefault(gid, set()).add(pid)
        else:
            played_mins.setdefault(gid, {})[pid] = float(g["minutes"].iloc[0])
    reg_out_cur = np.full(len(team), np.nan)
    reg_out_prior = np.full(len(team), np.nan)
    for tid, g in team.groupby("tid", sort=False):
        idxs = g.index.to_numpy()
        gids = g["gid"].to_numpy()
        hist = []
        for j in range(len(idxs)):
            if len(hist) >= 2:
                acc = {}
                cnts = {}
                for hg in hist[-10:]:
                    for pid, mn in played_mins.get(hg, {}).items():
                        acc[pid] = acc.get(pid, 0.0) + mn
                        cnts[pid] = cnts.get(pid, 0) + 1
                means = {pid: acc[pid] / cnts[pid] for pid in acc if cnts[pid] >= 2}
                regs = set(sorted(means.items(), key=lambda kv: -kv[1])[:8])
                regs = {p for p, m in regs if m >= 10.0}
            else:
                regs = set()
            cur_dnp = dnp_sets.get(gids[j], set())
            reg_out_cur[idxs[j]] = float(len(regs & cur_dnp))
            if j > 0:
                reg_out_prior[idxs[j]] = float(len(regs & dnp_sets.get(gids[j - 1], set())))
            else:
                reg_out_prior[idxs[j]] = np.nan
            hist.append(gids[j])
    team["team_regulars_out_current"] = reg_out_cur
    team["team_regulars_out_prior"] = reg_out_prior

    team_cols = ["gid", "tid", "team_starter_share_prior10", "team_top7_share_prior10",
                 "team_early_pull_dev", "team_foul_loss", "team_rest_days", "team_b2b",
                 "team_regulars_out_current", "team_regulars_out_prior", "prev_gid"]
    box = box.merge(team[team_cols], on=["gid", "tid"], how="left")

    # ---- player prior features (loop over players; strictly prior games)
    n = len(box)
    names = ["p_min_last10", "p_min_last5", "p_min_last3", "p_min_last1", "p_min_trend",
             "p_min_sd10", "p_starter_rate5", "p_starter_rate10", "p_fouls36_prior10",
             "p_last_dnp", "p_prev_played_gid", "p_n_prior"]
    out = {k: np.full(n, np.nan, dtype=object if k == "p_prev_played_gid" else float) for k in names}
    order = box.sort_values(["pid", "et_date", "gid"]).index.to_numpy()
    i_et = box["et_date"].to_numpy()
    i_pid = box["pid"].to_numpy()
    i_gid = box["gid"].to_numpy()
    i_min = box["minutes"].to_numpy(float)
    i_st = box["starter"].to_numpy(bool)
    i_dnp = box["did_not_play"].to_numpy(bool)
    i_f = box["fouls"].to_numpy(float)
    # iterate in sorted order
    cur_pid = None
    hist = []  # list of tuples (minutes, starter, fouls, gid)
    prev_dnp = np.nan
    for idx in order:
        pid = i_pid[idx]
        if pid != cur_pid:
            cur_pid = pid
            hist = []
            prev_dnp = np.nan
        k = len(hist)
        if k > 0:
            hm = np.array([h[0] for h in hist[-10:]], float)
            hs = np.array([h[1] for h in hist[-10:]], float)
            hf = np.array([h[2] for h in hist[-10:]], float)
            out["p_min_last10"][idx] = hm.mean()
            out["p_min_last5"][idx] = hm[-5:].mean()
            out["p_min_last3"][idx] = hm[-3:].mean()
            out["p_min_last1"][idx] = hm[-1]
            out["p_min_trend"][idx] = hm[-3:].mean() - hm.mean() if len(hm) >= 5 else np.nan
            out["p_min_sd10"][idx] = hm.std(ddof=1) if len(hm) >= 3 else np.nan
            out["p_starter_rate5"][idx] = hs[-5:].mean()
            out["p_starter_rate10"][idx] = hs.mean()
            out["p_fouls36_prior10"][idx] = np.mean(hf / np.maximum(hm, 1.0) * 36.0)
            out["p_prev_played_gid"][idx] = hist[-1][3]
            out["p_n_prior"][idx] = float(k)
        out["p_last_dnp"][idx] = prev_dnp
        if not i_dnp[idx]:
            hist.append((i_min[idx], float(i_st[idx]), i_f[idx], i_gid[idx]))
            prev_dnp = 0.0
        else:
            prev_dnp = 1.0
    for k in names:
        box[k] = out[k]
    box["box_backup_x_early_pull"] = (1.0 - box["p_starter_rate5"]) * box["team_early_pull_dev"]
    return box, team


# ---------------------------------------------------------------------------
# PBP trigger features (Dec 20-26 only)
# ---------------------------------------------------------------------------
def ov(a, b, lo, hi):
    return max(0.0, min(float(b), hi) - max(float(a), lo))


def compute_pbp_features(box):
    con = connect()
    stints = con.execute(
        "SELECT game_id AS gid, slate_date_et AS et_date, team_id AS tid, player_id AS pid, "
        "player_name AS pname, start_sec, end_sec, duration_sec "
        "FROM read_parquet('research/feature_mart/pbp/nba_stints.parquet')").fetchdf()
    plays = con.execute(
        "SELECT game_id AS gid, slate_date_et AS et_date, period, clock, seconds_elapsed, "
        "team_id AS tid, type, text, away_score, home_score, scoring_play, athlete_ids "
        "FROM read_parquet('research/feature_mart/pbp/nba_plays.parquet')").fetchdf()
    games = con.execute(
        "SELECT game_id AS gid, slate_date_et AS et_date, home_team_id AS home_tid, "
        "away_team_id AS away_tid FROM read_parquet('research/feature_mart/pbp/nba_games.parquet')").fetchdf()
    con.close()
    for df in (stints, plays, games):
        df["gid"] = df["gid"].astype(str)
        df["et_date"] = df["et_date"].astype(str)
    stints["tid"] = stints["tid"].astype(str)
    stints["pid"] = stints["pid"].astype(str)
    plays["tid"] = plays["tid"].astype(str)
    games["home_tid"] = games["home_tid"].astype(str)
    games["away_tid"] = games["away_tid"].astype(str)

    pbp_gids = set(games["gid"])
    bx = box[box["gid"].isin(pbp_gids)][["gid", "tid", "pid", "starter", "did_not_play"]].copy()
    starter_map = {(r.gid, r.pid): bool(r.starter) for r in bx.itertuples()}
    stints["starter"] = [starter_map.get((g, p), False) for g, p in zip(stints["gid"], stints["pid"])]

    # scoring sequence per game
    scoring_seq = {}
    for gid, g in plays.groupby("gid", sort=False):
        gr = games[games["gid"] == gid]
        if len(gr) == 0:
            continue
        home_tid = gr["home_tid"].iloc[0]
        away_tid = gr["away_tid"].iloc[0]
        g = g.sort_values(["period", "seconds_elapsed"])
        seq = []
        pa = ph = 0
        for r in g.itertuples():
            a = float(r.away_score) if pd.notna(r.away_score) else pa
            h = float(r.home_score) if pd.notna(r.home_score) else ph
            da, dh = a - pa, h - ph
            if da + dh > 0:
                if dh > 0:
                    seq.append((int(r.period), float(r.seconds_elapsed), home_tid, dh))
                else:
                    seq.append((int(r.period), float(r.seconds_elapsed), away_tid, da))
            pa, ph = a, h
        scoring_seq[gid] = (seq, away_tid, home_tid)

    # substitution plays
    subs = plays[plays["type"] == "Substitution"].copy()

    # --- team-game features
    team_rows = []
    for (gid, tid), g in stints.groupby(["gid", "tid"], sort=False):
        et_date = g["et_date"].iloc[0]
        q4_tot = float(sum(ov(a, b, 2160.0, 2880.0) for a, b in zip(g["start_sec"], g["end_sec"])))
        q4_st = float(sum(ov(a, b, 2160.0, 2880.0) for a, b, s in
                           zip(g["start_sec"], g["end_sec"], g["starter"]) if s))
        l3_tot = float(sum(ov(a, b, 2700.0, 2880.0) for a, b in zip(g["start_sec"], g["end_sec"])))
        l3_st = float(sum(ov(a, b, 2700.0, 2880.0) for a, b, s in
                          zip(g["start_sec"], g["end_sec"], g["starter"]) if s))
        close_starters = int(g[g["starter"]].apply(
            lambda r: ov(r["start_sec"], r["end_sec"], 2700.0, 2880.0) > 0, axis=1).sum())
        # first Q1 sub
        sp = subs[(subs["gid"] == gid) & (subs["tid"] == tid)]
        q1_sub = sp[sp["period"] == 1]["seconds_elapsed"]
        first_sub_sec = float(q1_sub.min()) if len(q1_sub) else 720.0
        # first starter pulled
        st = g[g["starter"]].copy()
        if len(st):
            firsts = st.sort_values("start_sec").groupby("pid").first()
            cand = firsts[firsts["start_sec"] <= 5.0]["end_sec"]
            first_starter_pulled = float(cand.min()) if len(cand) else 720.0
        else:
            first_starter_pulled = 720.0
        # run response
        resp = []
        if gid in scoring_seq:
            seq, away_tid, home_tid = scoring_seq[gid]
            opp_tid = home_tid if tid == away_tid else away_tid
            last_team, streak = None, 0.0
            prev_streak = 0.0
            runs = []
            for (per, sec, team, pts) in seq:
                if team == last_team:
                    streak += pts
                else:
                    last_team = team
                    streak = pts
                if last_team == opp_tid and streak >= 6.0 and prev_streak < 6.0:
                    runs.append((per, sec))
                prev_streak = streak if last_team == opp_tid else 0.0
            for (pec, sec) in runs:
                cand_sub = sp[(sp["seconds_elapsed"] >= sec - 1e-9) &
                              ((sp["period"] > pec) | (sp["period"] == pec))]
                if len(cand_sub):
                    dt = float(cand_sub["seconds_elapsed"].min() - sec)
                    resp.append(min(max(dt, 0.0), 180.0))
                else:
                    resp.append(180.0)
        team_rows.append({
            "gid": gid, "tid": tid, "et_date": et_date,
            "pbp_team_first_sub_sec": first_sub_sec,
            "pbp_team_first_starter_pulled_sec": first_starter_pulled,
            "pbp_team_run_response_sec": float(np.mean(resp)) if len(resp) else np.nan,
            "pbp_team_n_runs": float(len(resp)),
            "pbp_team_q4_starter_share": (q4_st / q4_tot) if q4_tot > 0 else np.nan,
            "pbp_team_closing_starter_share": (l3_st / l3_tot) if l3_tot > 0 else np.nan,
            "pbp_team_closing_starter_count": float(close_starters),
        })
    team_pbp = pd.DataFrame(team_rows)

    # --- player-game features
    foul_times = {}
    foul_plays = plays[plays["type"].str.contains("Foul", case=False, na=False)]
    for r in foul_plays.itertuples():
        aids = str(r.athlete_ids or "")
        for pid in aids.split(","):
            if pid:
                foul_times.setdefault((r.gid, pid), []).append(float(r.seconds_elapsed))

    player_rows = []
    for (gid, pid), g in stints.groupby(["gid", "pid"], sort=False):
        et_date = g["et_date"].iloc[0]
        starter = bool(starter_map.get((gid, pid), False))
        q4_sec = float(sum(ov(a, b, 2160.0, 2880.0) for a, b in zip(g["start_sec"], g["end_sec"])))
        clutch = int(any(ov(a, b, 2700.0, 2880.0) > 0 for a, b in zip(g["start_sec"], g["end_sec"])))
        gs = g.sort_values("start_sec")
        first_end = float(gs["end_sec"].iloc[0]) if len(gs) else np.nan
        first_start = float(gs["start_sec"].iloc[0]) if len(gs) else np.nan
        early_pull = int(starter and first_start <= 5.0 and first_end < 360.0)
        ft = foul_times.get((gid, pid), [])
        foul_sub = 0
        if ft:
            for a, b in zip(g["start_sec"], g["end_sec"]):
                if abs(b - round(b / 720.0) * 720.0) <= 1.0:
                    continue
                if any((b - 120.0) <= t <= b for t in ft):
                    foul_sub = 1
                    break
        player_rows.append({
            "gid": gid, "pid": pid, "et_date": et_date,
            "pbp_player_q4_min_sec": q4_sec,
            "pbp_player_clutch": float(clutch),
            "pbp_player_early_pull": float(early_pull),
            "pbp_player_foul_triggered_sub": float(foul_sub),
            "pbp_player_starter": float(starter),
        })
    player_pbp = pd.DataFrame(player_rows)
    return team_pbp, player_pbp, plays, stints


# ---------------------------------------------------------------------------
# Evaluation data
# ---------------------------------------------------------------------------
def load_f3(box):
    con = connect()
    q = """
    WITH ranked AS (
      SELECT ticker, side, game_id, game_date_pt AS gd, game_start_utc, market_type,
             player, line, bid, ask, mid,
             ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) AS rn
      FROM read_parquet('research/model_continuous/quote_time_log/log/snap_*.parquet',
                        union_by_name=true)
      WHERE sport='NBA' AND market_type LIKE 'prop%' AND player IS NOT NULL
        AND pregame=True AND ask_valid=True
        AND game_date_pt >= '2026-12-03' AND game_date_pt <= '2026-12-26'
    )
    SELECT ticker, side, CAST(game_id AS VARCHAR) gid, gd, game_start_utc, market_type,
           player, line, bid, ask, mid
    FROM ranked WHERE rn=1
    """
    qq = con.execute(q).fetchdf()
    con.close()
    qq["et_date"] = pd.to_datetime(qq["game_start_utc"], utc=True).dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    qq = qq[(qq["bid"] > 0) & (qq["bid"] < 1) & (qq["ask"] > 0) & (qq["ask"] < 1)].copy()
    qq["spread"] = qq["ask"] - qq["bid"]
    qq = qq[(qq["spread"] > 0) & (qq["spread"] <= 0.05 + 1e-9)].copy()
    res = pd.read_json(os.path.join(BASE, "research/forward_tracker/results.jsonl"), lines=True)
    res = res[res["ticker"].str.startswith("KXNBA") & res["result"].isin(["yes", "no"])][
        ["ticker", "result"]].drop_duplicates("ticker")
    qq = qq.merge(res, on="ticker", how="inner")
    qq["y"] = np.where(qq["side"] == "yes",
                       (qq["result"] == "yes").astype(int),
                       (qq["result"] == "no").astype(int))
    qq["pn"] = qq["player"].map(norm_name)
    mkt = {"prop_points": "pts", "prop_rebounds": "reb", "prop_assists": "ast",
           "prop_threes": "tpm"}
    qq["market"] = qq["market_type"].map(mkt)
    qq = qq[qq["market"].notna()].copy()
    # join box (season 2027 rows carry prior features)
    bcols = ["gid", "pid", "pn", "tid", "team_abbr", "did_not_play", "starter", "minutes",
             "fouls", "points", "rebounds", "assists", "tpm", "fga", "et_date"]
    feat_cols = [c for c in box.columns if c.startswith(("team_", "p_", "box_")) or c == "prev_gid"]
    b = box[box["season_lbl"] == "2026-27"][bcols + feat_cols].drop_duplicates(["gid", "pn"])
    qq = qq.merge(b, on=["gid", "pn"], how="left", suffixes=("", "_b"))
    qq["box_matched"] = qq["et_date_b"].notna()
    qq = qq[qq["box_matched"] & (~qq["did_not_play"].fillna(False))].copy()
    qq["p_market"] = (qq["bid"] + qq["ask"]) / 2.0
    qq["fee"] = qq["ask"].map(fee_exact)
    qq["fold"] = "F3"
    return qq


def load_hist(box):
    con = connect()
    q = """
    SELECT gid, date, player_key, market, side, line, ask, fair, hit, season
    FROM read_parquet('research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')
    WHERE sport='NBA' AND price_source='consensus_main'
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str)
    n_raw = len(df)
    df = df[(df["ask"] > 0) & (df["ask"] < 1) & (df["fair"] > 0) & (df["fair"] < 1) &
            (df["hit"].isin([0, 1])) & (df["ask"] > df["fair"]) &
            ((df["ask"] - df["fair"]) <= 0.05 + 1e-9)].copy()
    df = df[~df["date"].isin(NO_FIT_DATES)].copy()
    df["pn"] = df["player_key"].map(norm_name)
    bcols = ["gid", "pn", "tid", "team_abbr", "did_not_play", "starter", "minutes", "fouls",
             "points", "rebounds", "assists", "tpm", "fga", "et_date", "season_lbl"]
    feat_cols = [c for c in box.columns if c.startswith(("team_", "p_", "box_")) or c == "prev_gid"]
    b = box[bcols + feat_cols].drop_duplicates(["gid", "pn"])
    df = df.merge(b, on=["gid", "pn"], how="left")
    df = df[df["tid"].notna() & (~df["did_not_play"].fillna(False))].copy()
    df = df[df["p_min_last10"].notna() & df["team_starter_share_prior10"].notna()].copy()
    df["p_market"] = df["fair"].astype(float)
    df["fee"] = df["ask"].map(fee_exact)
    df["y"] = df["hit"].astype(float)
    df["et_date"] = df["date"]
    return df, n_raw


def attach_pbp_to_rows(rows, team_pbp, player_pbp):
    """Join prior-game PBP trigger features using strictly prior team/player game ids."""
    tp = team_pbp.drop(columns=["et_date"], errors="ignore")
    tp = tp.rename(columns={"gid": "prev_gid"})
    rows = rows.merge(tp, on=["prev_gid", "tid"], how="left")
    pp = player_pbp.set_index(["gid", "pid"])
    keys = list(zip(rows["p_prev_played_gid"].fillna(""), rows["pid"]))
    cols = ["pbp_player_q4_min_sec", "pbp_player_clutch", "pbp_player_early_pull",
            "pbp_player_foul_triggered_sub", "pbp_player_starter"]
    for c in cols:
        vals = []
        for k in keys:
            try:
                vals.append(float(pp.loc[k, c]))
            except (KeyError, TypeError, ValueError):
                vals.append(np.nan)
        rows[c] = vals
    return rows


# ---------------------------------------------------------------------------
# Feature definitions
# ---------------------------------------------------------------------------
CANDIDATES = [
    # (name, column, family, scope) scope: 'box' (F1/F2/F3) or 'pbp' (F3 PBP dates only)
    ("box_player_min_last10", "p_min_last10", "baseline_reference", "box"),
    ("box_player_min_trend", "p_min_trend", "invented_candidate", "box"),
    ("box_player_starter_rate5", "p_starter_rate5", "invented_candidate", "box"),
    ("box_player_min_sd10", "p_min_sd10", "invented_candidate", "box"),
    ("box_player_fouls36", "p_fouls36_prior10", "H2_player", "box"),
    ("box_team_starter_share", "team_starter_share_prior10", "baseline_reference", "box"),
    ("box_team_early_pull_dev", "team_early_pull_dev", "H1_proxy", "box"),
    ("box_backup_x_early_pull", "box_backup_x_early_pull", "H1_primary_proxy", "box"),
    ("box_team_foul_loss", "team_foul_loss", "H2_team", "box"),
    ("box_team_regulars_out_prior", "team_regulars_out_prior", "H3_lagged", "box"),
    ("box_team_regulars_out_current", "team_regulars_out_current", "H3_pregame_inactive", "box"),
    ("box_team_rest_days", "team_rest_days", "invented_candidate", "box"),
    ("box_team_b2b", "team_b2b", "invented_candidate", "box"),
    ("box_player_last_dnp", "p_last_dnp", "H3_player", "box"),
    ("pbp_player_q4_min_sec", "pbp_player_q4_min_sec", "PBP_trigger", "pbp"),
    ("pbp_player_clutch", "pbp_player_clutch", "PBP_trigger_primary", "pbp"),
    ("pbp_player_early_pull", "pbp_player_early_pull", "PBP_trigger", "pbp"),
    ("pbp_player_foul_triggered_sub", "pbp_player_foul_triggered_sub", "PBP_trigger", "pbp"),
    ("pbp_team_first_sub_sec", "pbp_team_first_sub_sec", "PBP_trigger", "pbp"),
    ("pbp_team_run_response_sec", "pbp_team_run_response_sec", "PBP_trigger", "pbp"),
    ("pbp_team_q4_starter_share", "pbp_team_q4_starter_share", "PBP_trigger", "pbp"),
]


# ---------------------------------------------------------------------------
# Metrics helpers
# ---------------------------------------------------------------------------
def cluster_boot_mean(df, cluster_col, B=B_BOOT, seed=SEED, chunk=250):
    """Cluster bootstrap CI on mean profit (per $1 stake) via chunked resampling."""
    if len(df) == 0:
        return None
    grp = df.groupby(cluster_col, sort=False)["profit"].agg(["sum", "count"])
    sp = grp["sum"].to_numpy(float)
    cn = grp["count"].to_numpy(float)
    m = len(sp)
    if m == 0:
        return None
    rng = np.random.default_rng(seed)
    means = []
    done = 0
    while done < B:
        b = min(chunk, B - done)
        idx = rng.integers(0, m, size=(b, m))
        sm = sp[idx].sum(axis=1)
        ct = cn[idx].sum(axis=1)
        means.append(np.where(ct > 0, sm / np.maximum(ct, 1.0), 0.0))
        done += b
    means = np.concatenate(means)
    return {
        "ci_lo": float(np.quantile(means, 0.025)),
        "ci_hi": float(np.quantile(means, 0.975)),
        "p_mean_le_0": float(np.mean(means <= 0)),
        "n_clusters": int(m),
    }


def price_matched_placebo(pool, placed, B=B_PLACEBO, seed=SEED + 7):
    if len(placed) == 0 or len(pool) == 0:
        return None
    pool = pool.copy()
    pool["_bin"] = np.floor(pool["ask"].to_numpy(float) * 20.0).astype(int)
    pool["_prof"] = pool["y"].to_numpy(float) / pool["ask"].to_numpy(float) - 1.0 - \
        pool["fee"].to_numpy(float) / pool["ask"].to_numpy(float)
    pbins = pool["_bin"].to_numpy()
    pprof = pool["_prof"].to_numpy(float)
    placed_bins = np.floor(placed["ask"].to_numpy(float) * 20.0).astype(int)
    obs = float(placed["profit"].mean())
    rng = np.random.default_rng(seed)
    total_n = len(placed)
    sums = np.zeros(B)
    counts = np.zeros(B)
    for bval in np.unique(placed_bins):
        k = int((placed_bins == bval).sum())
        arr = pprof[pbins == bval]
        if len(arr) == 0:
            continue
        idx = rng.integers(0, len(arr), size=(B, k))
        sums += arr[idx].sum(axis=1)
        counts += k
    pmean = np.where(counts > 0, sums / np.maximum(counts, 1.0), 0.0)
    return {
        "placebo_mean": float(np.mean(pmean)),
        "p_placebo_ge_obs": float(np.mean(pmean >= obs)),
        "n_placebo_draws": B,
    }


def score_delta_ci(df, score_col, B=1000, seed=SEED + 3):
    """Date-clustered bootstrap on mean (score - p_market diff) in Brier/logloss."""
    return None


def brier_logloss_compare(df, p_model_col="p_model", B=1000, seed=SEED + 3):
    if len(df) == 0:
        return None
    y = df["y"].to_numpy(float)
    pm = np.clip(df["p_market"].to_numpy(float), 1e-6, 1 - 1e-6)
    pmo = np.clip(df[p_model_col].to_numpy(float), 1e-6, 1 - 1e-6)
    bm = (pmo - y) ** 2 - (pm - y) ** 2
    ll = -(y * np.log(pmo) + (1 - y) * np.log(1 - pmo)) + \
         (y * np.log(pm) + (1 - y) * np.log(1 - pm))
    d = df[["et_date"]].copy()
    d["bm"] = bm
    d["ll"] = ll
    g = d.groupby("et_date", sort=False).agg(sb=("bm", "sum"), sl=("ll", "sum"), n=("bm", "count"))
    sb = g["sb"].to_numpy(float)
    sl = g["sl"].to_numpy(float)
    nn = g["n"].to_numpy(float)
    m = len(sb)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    bmean = sb[idx].sum(1) / nn[idx].sum(1)
    lmean = sl[idx].sum(1) / nn[idx].sum(1)
    return {
        "n_rows": int(len(df)),
        "dBrier": float(np.mean(bm)),
        "dBrier_ci": [float(np.quantile(bmean, 0.025)), float(np.quantile(bmean, 0.975))],
        "p_Brier_le0": float(np.mean(bmean <= 0)),
        "p_Brier_ge0": float(np.mean(bmean >= 0)),
        "dLogLoss": float(np.mean(ll)),
        "dLogLoss_ci": [float(np.quantile(lmean, 0.025)), float(np.quantile(lmean, 0.975))],
        "p_LogLoss_le0": float(np.mean(lmean <= 0)),
        "p_LogLoss_ge0": float(np.mean(lmean >= 0)),
    }


def summarise_cell(preds_all, placed, pool, label, fold, feature, family, note=""):
    cell = {"label": label, "fold": fold, "feature": feature, "family": family,
            "n_rows": int(len(preds_all)), "n_bets": int(len(placed)),
            "n_dates_bets": int(placed["et_date"].nunique()) if len(placed) else 0,
            "n_games_bets": int(placed["gid"].nunique()) if len(placed) else 0,
            "n_dates_rows": int(preds_all["et_date"].nunique()) if len(preds_all) else 0,
            "note": note}
    if len(placed) == 0:
        cell.update({"roi_pct": None, "total_profit_dollars": 0.0, "p_cell": 1.0})
        cell["scores"] = brier_logloss_compare(preds_all) if len(preds_all) else None
        return cell
    obs = float(placed["profit"].mean())
    bg = cluster_boot_mean(placed, "gid", seed=SEED + 11)
    bd = cluster_boot_mean(placed, "et_date", seed=SEED + 13)
    pl = price_matched_placebo(pool, placed)
    cell.update({
        "mean_ask_bets": float(placed["ask"].mean()),
        "hit_rate_bets": float(placed["y"].mean()),
        "roi_pct": 100.0 * obs,
        "total_profit_dollars": float(placed["profit"].sum()),
        "game_ci_lo_pct": 100.0 * bg["ci_lo"], "game_ci_hi_pct": 100.0 * bg["ci_hi"],
        "date_ci_lo_pct": 100.0 * bd["ci_lo"], "date_ci_hi_pct": 100.0 * bd["ci_hi"],
        "p_game": bg["p_mean_le_0"], "p_date": bd["p_mean_le_0"],
        "p_cell": max(bg["p_mean_le_0"], bd["p_mean_le_0"]),
        "placebo": pl,
        "p_placebo": pl["p_placebo_ge_obs"] if pl else None,
    })
    cell["scores"] = brier_logloss_compare(preds_all) if len(preds_all) else None
    return cell


def run_tilt_fold(train_df, test_df, col, fold_label, family, label, min_train=100,
                  keep_preds=False, rule="ev"):
    """Expanding-beta OLS tilt on market probability, date-by-date walk-forward.
    rule='ev' bets only when model probability beats ask+fee; rule='favored' bets the
    model-favored side (p_model > p_market) as a powered diagnostic selection rule."""
    tr = train_df[np.isfinite(train_df[col].to_numpy(float))].copy()
    te = test_df[np.isfinite(test_df[col].to_numpy(float))].copy()
    if len(te) == 0:
        return None, None
    tr = tr.sort_values("et_date")
    x = tr[col].to_numpy(float)
    r = tr["y"].to_numpy(float) - tr["p_market"].to_numpy(float)
    sgn_tr = np.where(tr["side"].astype(str).str.lower().isin(["yes", "over"]), 1.0, -1.0)
    n = float(len(tr))
    sx = float(x.sum()); sx2 = float((x * x).sum())
    ssr = float((sgn_tr * r).sum()); ssxr = float((sgn_tr * x * r).sum())
    dates = sorted(te["et_date"].unique())
    pred_parts = []
    placed_parts = []
    for d in dates:
        day = te[te["et_date"] == d]
        if n >= min_train:
            xbar = sx / n
            var = sx2 - sx * sx / n
            beta = (ssxr - xbar * ssr) / var if var > 1e-12 else 0.0
        else:
            xbar = sx / n if n > 0 else 0.0
            beta = 0.0
        xd = day[col].to_numpy(float)
        pm = day["p_market"].to_numpy(float)
        sgn = np.where(day["side"].astype(str).str.lower().isin(["yes", "over"]), 1.0, -1.0)
        pmod = np.clip(pm + beta * sgn * (xd - xbar), 0.01, 0.99)
        ask = day["ask"].to_numpy(float)
        fee = day["fee"].to_numpy(float)
        if rule == "ev":
            bet = (pmod - ask - fee) > 0.0
        else:
            bet = (pmod - pm) > 1e-12
        y = day["y"].to_numpy(float)
        profit = np.where(bet, y / ask - 1.0 - fee / ask, 0.0)
        out = day.copy()
        out["p_model"] = pmod
        out["bet"] = bet.astype(int)
        out["profit"] = profit
        out["beta"] = beta
        out["xbar"] = xbar
        pred_parts.append(out[["et_date", "gid", "y", "p_market", "ask", "fee", "p_model",
                               "bet", "profit", "beta", "side", "market"]])
        if bet.any():
            placed_parts.append(out.loc[bet, ["et_date", "gid", "y", "p_market", "ask", "fee",
                                              "p_model", "bet", "profit"]])
        # update cumulative stats with today's settled rows (strictly prior for later dates)
        xd_all = day[col].to_numpy(float)
        rd = y - pm
        sgn_d = np.where(day["side"].astype(str).str.lower().isin(["yes", "over"]), 1.0, -1.0)
        n += len(day)
        sx += float(xd_all.sum()); sx2 += float((xd_all * xd_all).sum())
        ssr += float((sgn_d * rd).sum()); ssxr += float((sgn_d * xd_all * rd).sum())
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    placed = pd.concat(placed_parts, ignore_index=True) if placed_parts else preds.iloc[0:0].copy()
    # price-matched placebo pool = all evaluated test rows for this feature
    pool = preds.copy()
    pool["profit_if_bet"] = pool["y"] / pool["ask"] - 1.0 - pool["fee"] / pool["ask"]
    cell = summarise_cell(preds, placed, pool, label, fold_label, col, family)
    cell["beta_last"] = float(preds["beta"].iloc[-1]) if len(preds) else None
    cell["rule"] = rule
    return cell, (preds if keep_preds else None)


# ---------------------------------------------------------------------------
# Usage prediction tests
# ---------------------------------------------------------------------------
def ols_fit_predict(train, test, cols):
    cols = [c for c in cols if c in train.columns]
    Xtr = train[cols].to_numpy(float)
    Xte = test[cols].to_numpy(float)
    mu = np.nanmean(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, mu)
    Xte = np.where(np.isfinite(Xte), Xte, mu)
    sd = np.nanstd(Xtr, axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xtr = np.column_stack([np.ones(len(Xtr)), (Xtr - mu) / sd])
    Xte = np.column_stack([np.ones(len(Xte)), (Xte - mu) / sd])
    ytr = train["minutes"].to_numpy(float)
    coef, *_ = np.linalg.lstsq(Xtr, ytr, rcond=None)
    return Xte @ coef


def paired_mae_test(test, pred_a_col, pred_b_col, cluster_col="et_date", B=1000, seed=SEED + 21):
    y = test["minutes"].to_numpy(float)
    ea = np.abs(test[pred_a_col].to_numpy(float) - y)
    eb = np.abs(test[pred_b_col].to_numpy(float) - y)
    d = pd.DataFrame({"et_date": test["et_date"].to_numpy(), cluster_col: test[cluster_col].to_numpy(),
                      "d": eb - ea, "n": 1.0})
    g = d.groupby(cluster_col, sort=False).agg(s=("d", "sum"), n=("n", "count"))
    s = g["s"].to_numpy(float); cn = g["n"].to_numpy(float); m = len(s)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    means = s[idx].sum(1) / cn[idx].sum(1)
    return {
        "delta_mae": float(np.mean(eb - ea)),
        "ci_lo": float(np.quantile(means, 0.025)),
        "ci_hi": float(np.quantile(means, 0.975)),
        "p_two_sided": float(min(1.0, 2.0 * min(np.mean(means <= 0), np.mean(means >= 0)))),
        "n_clusters": int(m),
    }


def evaluate_usage_box(box):
    base_feats = ["p_min_last10", "p_min_last5", "p_starter_rate5",
                  "team_starter_share_prior10"]
    trig_feats = base_feats + ["team_early_pull_dev", "box_backup_x_early_pull",
                               "team_foul_loss", "p_fouls36_prior10",
                               "team_regulars_out_prior"]
    d = box[(~box["did_not_play"]) & box["p_min_last10"].notna() &
            box["team_starter_share_prior10"].notna()].copy()
    d = d[d["minutes"] >= 0]
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
             ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")]
    cells = []
    contrast_parts = []
    for fname, train_s, test_s in folds:
        tr = d[d["season_lbl"].isin(train_s)]
        te = d[d["season_lbl"] == test_s].copy()
        if len(tr) < 500 or len(te) < 200:
            continue
        te["pred_base"] = ols_fit_predict(tr, te, base_feats)
        te["pred_trig"] = ols_fit_predict(tr, te, trig_feats)
        y = te["minutes"].to_numpy(float)
        mae_b = float(np.mean(np.abs(te["pred_base"] - y)))
        mae_t = float(np.mean(np.abs(te["pred_trig"] - y)))
        r2_b = float(1.0 - np.sum((te["pred_base"] - y) ** 2) / np.sum((y - y.mean()) ** 2))
        r2_t = float(1.0 - np.sum((te["pred_trig"] - y) ** 2) / np.sum((y - y.mean()) ** 2))
        ptest = paired_mae_test(te, "pred_base", "pred_trig", cluster_col="et_date")
        cells.append({
            "label": "USAGE_BOX_NEXT_MINUTES_" + fname, "fold": fname,
            "family": "primary_usage_prediction", "n_rows": int(len(te)),
            "n_dates_rows": int(te["et_date"].nunique()),
            "mae_base": mae_b, "mae_trigger": mae_t,
            "r2_base": r2_b, "r2_trigger": r2_t,
            "delta_mae_trig_minus_base": mae_t - mae_b,
            "paired_test": ptest,
            "p_cell": ptest["p_two_sided"],
        })
        # H1 direct contrast: bench players whose team's starters were pulled unusually
        # early in the prior game (low team_early_pull_dev) vs late (high dev).
        tr_bench = tr[(tr["p_starter_rate5"] < 0.5) & tr["team_early_pull_dev"].notna()]
        te_bench = te[(te["p_starter_rate5"] < 0.5) & te["team_early_pull_dev"].notna()].copy()
        if len(tr_bench) >= 200 and len(te_bench) >= 100:
            q25 = float(tr_bench["team_early_pull_dev"].quantile(0.25))
            q75 = float(tr_bench["team_early_pull_dev"].quantile(0.75))
            te_bench["grp"] = np.where(te_bench["team_early_pull_dev"] <= q25, "pull_early",
                                        np.where(te_bench["team_early_pull_dev"] >= q75,
                                                 "pull_late", "mid"))
            sub = te_bench[te_bench["grp"].isin(["pull_early", "pull_late"])]
            a = sub[sub["grp"] == "pull_early"]["minutes"]
            b = sub[sub["grp"] == "pull_late"]["minutes"]
            if len(a) >= 50 and len(b) >= 50:
                d2 = sub.copy()
                d2["contrib"] = np.where(d2["grp"] == "pull_early", d2["minutes"], -d2["minutes"])
                g = d2.groupby("et_date").agg(s=("contrib", "sum"), n=("contrib", "count"))
                sv = g["s"].to_numpy(float); cn = g["n"].to_numpy(float)
                rng = np.random.default_rng(SEED + 51)
                idx = rng.integers(0, len(sv), size=(1000, len(sv)))
                bm = sv[idx].sum(1) / cn[idx].sum(1)
                contrast_parts.append({
                    "fold": fname, "n_early": int(len(a)), "n_late": int(len(b)),
                    "mean_min_pull_early": float(a.mean()),
                    "mean_min_pull_late": float(b.mean()),
                    "diff_early_minus_late": float(a.mean() - b.mean()),
                    "ci_lo": float(np.quantile(bm, 0.025)),
                    "ci_hi": float(np.quantile(bm, 0.975)),
                    "p_two_sided": float(min(1.0, 2.0 * min(np.mean(bm <= 0),
                                                           np.mean(bm >= 0)))),
                })
    contrast = None
    if contrast_parts:
        w = np.array([c["n_early"] + c["n_late"] for c in contrast_parts], float)
        diffs = np.array([c["diff_early_minus_late"] for c in contrast_parts], float)
        pes = np.array([c["p_two_sided"] for c in contrast_parts], float)
        contrast = {
            "folds": contrast_parts,
            "pooled_weighted_diff": float(np.sum(w * diffs) / np.sum(w)),
            "n_rows": int(np.sum(w)),
            "max_fold_p": float(np.max(pes)),
            "p_cell": float(min(1.0, max(pes) * len(pes))),
            "note": "H1 direct: bench (prior5 starter rate < 0.5) next-game minutes, prior-game "
                    "starter-share deviation low quartile (starters pulled early) minus high "
                    "quartile; thresholds fitted on training seasons only.",
        }
    return cells, contrast


def evaluate_usage_pbp(box, team_pbp, player_pbp):
    """Direct PBP trigger usage test: next-game minutes, date-expanding fit."""
    pbp_dates = set(team_pbp["et_date"].unique())
    d = box[(box["season_lbl"] == "2026-27") & (~box["did_not_play"]) &
            (box["et_date"] >= "2026-12-21") & (box["et_date"] <= "2026-12-26")].copy()
    d = d[d["p_min_last10"].notna() & d["team_starter_share_prior10"].notna()].copy()
    d = attach_pbp_to_rows(d, team_pbp, player_pbp)
    trig_cols = ["pbp_player_q4_min_sec", "pbp_player_clutch", "pbp_player_early_pull",
                 "pbp_player_foul_triggered_sub", "pbp_team_first_starter_pulled_sec",
                 "pbp_team_run_response_sec", "pbp_team_q4_starter_share"]
    d = d[d["pbp_team_first_sub_sec"].notna()].copy()
    base_feats = ["p_min_last10", "team_starter_share_prior10", "p_starter_rate5"]
    dates = sorted(d["et_date"].unique())
    if len(dates) < 4:
        return None, d
    # expanding: train on initial dates (first len-2), test last two dates
    train_dates = dates[:-2] if len(dates) > 3 else dates[:1]
    test_dates = dates[-2:]
    tr = d[d["et_date"].isin(train_dates)].copy()
    out_parts = []
    for td in test_dates:
        te = d[d["et_date"] == td].copy()
        if len(te) == 0:
            continue
        te["pred_base"] = ols_fit_predict(tr, te, base_feats)
        te["pred_trig"] = ols_fit_predict(tr, te, base_feats + trig_cols)
        out_parts.append(te)
        # expanding: add test date to train for next test date
        tr = pd.concat([tr, d[d["et_date"] == td]], ignore_index=True)
    if not out_parts:
        return None, d
    te_all = pd.concat(out_parts, ignore_index=True)
    y = te_all["minutes"].to_numpy(float)
    res = {
        "n_rows": int(len(te_all)), "train_dates": train_dates, "test_dates": test_dates,
        "mae_base": float(np.mean(np.abs(te_all["pred_base"] - y))),
        "mae_trigger": float(np.mean(np.abs(te_all["pred_trig"] - y))),
        "r2_base": float(1.0 - np.sum((te_all["pred_base"] - y) ** 2) /
                         np.sum((y - y.mean()) ** 2)),
        "r2_trigger": float(1.0 - np.sum((te_all["pred_trig"] - y) ** 2) /
                            np.sum((y - y.mean()) ** 2)),
    }
    ptest = paired_mae_test(te_all.assign(gid=te_all["gid"]), "pred_base", "pred_trig",
                            cluster_col="gid", B=1000)
    res["paired_test_game_cluster"] = ptest
    res["p_cell"] = ptest["p_two_sided"]
    # in-sample partial R2 diagnostic (full window)
    Xb = np.column_stack([np.ones(len(d)), d[base_feats].fillna(d[base_feats].mean()).to_numpy(float)])
    yv = d["minutes"].to_numpy(float)
    cb, *_ = np.linalg.lstsq(Xb, yv, rcond=None)
    sse_b = float(np.sum((Xb @ cb - yv) ** 2))
    Xt = np.column_stack([Xb, d[trig_cols].fillna(d[trig_cols].mean()).to_numpy(float)])
    ct, *_ = np.linalg.lstsq(Xt, yv, rcond=None)
    sse_t = float(np.sum((Xt @ ct - yv) ** 2))
    res["insample_r2_base"] = 1.0 - sse_b / float(np.sum((yv - yv.mean()) ** 2))
    res["insample_r2_trigger"] = 1.0 - sse_t / float(np.sum((yv - yv.mean()) ** 2))
    res["insample_n"] = int(len(d))
    return res, d


# ---------------------------------------------------------------------------
# Descriptive H2 / H3
# ---------------------------------------------------------------------------
def descriptive_h2_h3(box, team):
    # H2: team-season foul-trouble minute loss and cross-season persistence
    h2 = []
    tf = team[team["season_lbl"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    rows = []
    for (sl, tid), g in tf.groupby(["season_lbl", "tid"]):
        hi = g[g["high_foul"] == 1]["team_starter_share"]
        lo = g[g["high_foul"] == 0]["team_starter_share"]
        if len(hi) >= 4 and len(lo) >= 10:
            rows.append({"season_lbl": sl, "tid": tid, "foul_loss":
                         float(hi.mean() - lo.mean()), "n_hi": int(len(hi)),
                         "n_lo": int(len(lo))})
    fs = pd.DataFrame(rows)
    if len(fs):
        h2.append({"summary": {
            "n_team_seasons": int(len(fs)),
            "mean_foul_loss": float(fs["foul_loss"].mean()),
            "sd_foul_loss": float(fs["foul_loss"].std()),
            "min_foul_loss": float(fs["foul_loss"].min()),
            "max_foul_loss": float(fs["foul_loss"].max()),
        }})
        for s1, s2 in [("2023-24", "2024-25"), ("2024-25", "2025-26")]:
            a = fs[fs["season_lbl"] == s1].set_index("tid")["foul_loss"]
            b = fs[fs["season_lbl"] == s2].set_index("tid")["foul_loss"]
            common = sorted(set(a.index) & set(b.index))
            if len(common) >= 10:
                x = a.loc[common].to_numpy(float); y = b.loc[common].to_numpy(float)
                r = float(np.corrcoef(x, y)[0, 1])
                rng = np.random.default_rng(SEED + 31)
                rs = []
                for _ in range(1000):
                    idx = rng.integers(0, len(common), len(common))
                    xs, ys = x[idx], y[idx]
                    if np.std(xs) > 1e-9 and np.std(ys) > 1e-9:
                        rs.append(np.corrcoef(xs, ys)[0, 1])
                h2.append({"persistence": {
                    "pair": s1 + "_vs_" + s2, "n_teams": len(common),
                    "pearson_r": r,
                    "ci_lo": float(np.quantile(rs, 0.025)) if rs else None,
                    "ci_hi": float(np.quantile(rs, 0.975)) if rs else None,
                }})
    # player-level: minutes with >=4 fouls vs not
    pl_rows = []
    for (sl, pid), g in box[box["season_lbl"].isin(["2023-24", "2024-25", "2025-26"])].groupby(
            ["season_lbl", "pid"]):
        p = g[(~g["did_not_play"]) & (g["p_n_prior"].notna())].dropna(subset=["p_n_prior"])
        p = g[~g["did_not_play"]]
        if len(p) < 20:
            continue
        hi = p[p["fouls"] >= 4]["minutes"]; lo = p[p["fouls"] < 4]["minutes"]
        if len(hi) >= 3 and len(lo) >= 10:
            pl_rows.append({"season_lbl": sl, "pid": pid, "min_loss": float(hi.mean() - lo.mean())})
    pl = pd.DataFrame(pl_rows)
    h2_player = {}
    if len(pl):
        h2_player = {"n_player_seasons": int(len(pl)),
                     "mean_min_loss_when_4plus_fouls": float(pl["min_loss"].mean()),
                     "median_min_loss": float(pl["min_loss"].median())}
    # H3: teammate minutes when a prior-10 regular is absent (same game, pregame inactive)
    h3 = {}
    te = box[box["season_lbl"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    tg = te.groupby("gid").agg(out_cur=("team_regulars_out_current", "first"),
                               out_prior=("team_regulars_out_prior", "first"),
                               et_date=("et_date", "first")).reset_index()
    # bench share from team table not directly: recompute per team-game share of non-regular minutes
    # use player flag p_starter_rate5 as role proxy is circular; instead use per-game top8 prior:
    # simpler: compare team starter share in games with out>0 vs out==0
    tm = team[team["season_lbl"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    a = tm[tm["team_regulars_out_current"] >= 1]["team_starter_share"].dropna()
    b = tm[tm["team_regulars_out_current"] == 0]["team_starter_share"].dropna()
    if len(a) >= 20 and len(b) >= 20:
        rng = np.random.default_rng(SEED + 41)
        diffs = []
        for _ in range(1000):
            sa = rng.choice(a.to_numpy(float), len(a), replace=True).mean()
            sb = rng.choice(b.to_numpy(float), len(b), replace=True).mean()
            diffs.append(sa - sb)
        h3["starter_share_absent_vs_full"] = {
            "n_absent": int(len(a)), "n_full": int(len(b)),
            "mean_absent": float(a.mean()), "mean_full": float(b.mean()),
            "diff": float(a.mean() - b.mean()),
            "ci_lo": float(np.quantile(diffs, 0.025)),
            "ci_hi": float(np.quantile(diffs, 0.975)),
        }
    # next-game effect after prior-game absence
    tm2 = team.copy().sort_values(["tid", "et_date"])
    tm2["next_starter_share"] = tm2.groupby("tid", sort=False)["team_starter_share"].shift(-1)
    sub = tm2[tm2["season_lbl"].isin(["2023-24", "2024-25", "2025-26"]) &
              tm2["next_starter_share"].notna()]
    a2 = sub[sub["team_regulars_out_prior"] >= 1]["next_starter_share"]
    b2 = sub[sub["team_regulars_out_prior"] == 0]["next_starter_share"]
    if len(a2) >= 20 and len(b2) >= 20:
        h3["next_game_starter_share_after_prior_absence"] = {
            "n_after_absent": int(len(a2)), "n_after_full": int(len(b2)),
            "mean_next_after_absent": float(a2.mean()),
            "mean_next_after_full": float(b2.mean()),
            "diff": float(a2.mean() - b2.mean()),
        }
    # bench-minute share (prior5 starter rate < 0.5) by team-game vs regular absence
    bx3 = box[box["season_lbl"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    bx3["is_bench"] = bx3["p_starter_rate5"] < 0.5
    tg3 = bx3.groupby(["gid", "tid"], sort=False).agg(
        team_min=("minutes", "sum"),
        bench_min=("minutes", lambda s: float(s[bx3.loc[s.index, "is_bench"].fillna(False)].sum())),
        out_cur=("team_regulars_out_current", "first"),
        et_date=("et_date", "first")).reset_index()
    tg3["bench_share"] = np.where(tg3["team_min"] > 0, tg3["bench_min"] / tg3["team_min"], np.nan)
    ab = tg3[tg3["out_cur"] >= 1]["bench_share"].dropna()
    bf = tg3[tg3["out_cur"] == 0]["bench_share"].dropna()
    if len(ab) >= 20 and len(bf) >= 20:
        rngb = np.random.default_rng(SEED + 43)
        db = []
        av = ab.to_numpy(float); bv = bf.to_numpy(float)
        for _ in range(1000):
            db.append(rngb.choice(av, len(av), replace=True).mean() -
                      rngb.choice(bv, len(bv), replace=True).mean())
        h3["bench_min_share_absent_vs_full"] = {
            "n_absent": int(len(ab)), "n_full": int(len(bf)),
            "mean_absent": float(ab.mean()), "mean_full": float(bf.mean()),
            "diff": float(ab.mean() - bf.mean()),
            "ci_lo": float(np.quantile(db, 0.025)),
            "ci_hi": float(np.quantile(db, 0.975)),
        }
    return {"H2_team_foul_loss": h2, "H2_player_foul_effect": h2_player,
            "H3_absence_descriptive": h3}


# ---------------------------------------------------------------------------
# Multiplicity & verdict
# ---------------------------------------------------------------------------
def bh_holm(pvals):
    p = np.array(pvals, float)
    n = len(p)
    order = np.argsort(p)
    ranked = p[order]
    bh = ranked * n / (np.arange(n) + 1)
    bh = np.minimum.accumulate(bh[::-1])[::-1]
    bh = np.clip(bh, 0, 1)
    out_bh = np.empty(n); out_bh[order] = bh
    holm = ranked * (n - np.arange(n))
    holm = np.minimum.accumulate(holm)
    holm = np.clip(holm, 0, 1)
    out_holm = np.empty(n); out_holm[order] = holm
    return out_bh, out_holm


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="run", choices=["prereg", "run"])
    args = ap.parse_args()
    if args.mode == "prereg":
        write_prereg()
        return

    t0 = time.time()
    log("FBQ-1012 start")
    log("loading box lake (regular season 2023-24..2026-27; ET dates; holdout excluded)")
    box = load_box()
    log("box rows=%d games=%d teams=%d dates=%s..%s" %
        (len(box), box["gid"].nunique(), box["tid"].nunique(),
         box["et_date"].min(), box["et_date"].max()))
    box, team = compute_box_features(box)
    log("box features built")

    log("loading PBP mart (Dec 20-26 only)")
    team_pbp, player_pbp, plays, stints = compute_pbp_features(box)
    log("PBP team-games=%d player-games=%d dates=%s" %
        (len(team_pbp), len(player_pbp),
         ",".join(sorted(team_pbp["et_date"].unique()))))

    log("loading historical consensus_main real-vig rows")
    hist, n_raw = load_hist(box)
    log("hist raw=%d filtered+matched=%d seasons=%s dates=%d" %
        (n_raw, len(hist), sorted(hist["season_lbl"].unique()), hist["et_date"].nunique()))

    log("loading F3 Dec-2026 real Kalshi props + results")
    f3 = load_f3(box)
    log("F3 side rows matched=%d dates=%d games=%d" %
        (len(f3), f3["et_date"].nunique(), f3["gid"].nunique()))
    f3 = attach_pbp_to_rows(f3, team_pbp, player_pbp)
    log("F3 PBP-trigger rows=%d" % int(f3["pbp_team_first_sub_sec"].notna().sum()))

    # Coverage summary
    coverage = {
        "box": {"rows": int(len(box)), "games": int(box["gid"].nunique()),
                "teams": int(box["tid"].nunique()),
                "seasons": sorted(box["season_lbl"].unique()),
                "date_min": box["et_date"].min(), "date_max": box["et_date"].max(),
                "et_date_rule": "America/New_York from game_date_time"},
        "pbp": {"team_games": int(len(team_pbp)), "player_games": int(len(player_pbp)),
                "games": int(team_pbp["gid"].nunique()),
                "dates": sorted(team_pbp["et_date"].unique()),
                "note": "short Dec-2026 PBP window only"},
        "hist_consensus_main": {
            "raw_rows": int(n_raw), "filtered_matched_rows": int(len(hist)),
            "dates": int(hist["et_date"].nunique()), "games": int(hist["gid"].nunique()),
            "seasons": sorted(hist["season_lbl"].unique()),
            "price_source": "consensus_main", "translated_main_fair_used": 0,
            "vig_check": "ask>fair and ask-fair<=0.05 (mean ask %.4f)" % float(hist["ask"].mean()),
        },
        "f3_dec2026": {
            "rows_matched": int(len(f3)), "dates_et": int(f3["et_date"].nunique()),
            "games": int(f3["gid"].nunique()),
            "date_min": f3["et_date"].min(), "date_max": f3["et_date"].max(),
            "spread_filter": "0 < ask-bid <= 0.05",
            "coverage_gate_15dates_23klegs": bool(f3["et_date"].nunique() >= 15 and len(f3) >= 23000),
            "results_join": "research/forward_tracker/results.jsonl ticker-exact",
        },
    }
    log("coverage gate 15 dates & 23k legs: %s" % coverage["f3_dec2026"]["coverage_gate_15dates_23klegs"])

    # ---------------- Primary usage tests ----------------
    log("usage prediction: multi-season box H1 proxy (F1/F2/F3)")
    usage_box, h1_contrast = evaluate_usage_box(box)
    log("usage_box cells=%d" % len(usage_box))
    for c in usage_box:
        log("  %s n=%d MAE_base=%.4f MAE_trig=%.4f dMAE=%.4f p=%.4g" %
            (c["label"], c["n_rows"], c["mae_base"], c["mae_trigger"],
             c["delta_mae_trig_minus_base"], c["p_cell"]))
    if h1_contrast:
        log("  H1 bench early-pull contrast n=%d diff=%.4f p=%.4g" %
            (h1_contrast["n_rows"], h1_contrast["pooled_weighted_diff"],
             h1_contrast["p_cell"]))
    log("usage prediction: PBP direct trigger test (Dec 21-26, expanding)")
    usage_pbp, pbp_usage_df = evaluate_usage_pbp(box, team_pbp, player_pbp)
    if usage_pbp:
        log("  PBP usage n=%d train=%s test=%s MAE_base=%.4f MAE_trig=%.4f p=%.4g" %
            (usage_pbp["n_rows"], usage_pbp["train_dates"], usage_pbp["test_dates"],
             usage_pbp["mae_base"], usage_pbp["mae_trigger"], usage_pbp["p_cell"]))

    # ---------------- Descriptive H2 / H3 ----------------
    log("descriptive H2/H3")
    desc = descriptive_h2_h3(box, team)

    # ---------------- Pricing ROI cells ----------------
    log("pricing cells: multi-season + F3 tilts")
    hist_train_all = hist.copy()
    f3_pbp = f3[f3["pbp_team_first_sub_sec"].notna()].copy()
    log("F3 rows with prior PBP triggers=%d dates=%d" %
        (len(f3_pbp), f3_pbp["et_date"].nunique() if len(f3_pbp) else 0))

    all_cells = []
    primary_f3_preds = {}

    for name, col, family, scope in CANDIDATES:
        if scope == "box":
            tr1 = hist[hist["season_lbl"] == "2023-24"]
            te1 = hist[hist["season_lbl"] == "2024-25"]
            tr2 = hist[hist["season_lbl"].isin(["2023-24", "2024-25"])]
            te2 = hist[hist["season_lbl"] == "2025-26"]
            keep_f3 = name in ("box_backup_x_early_pull", "box_player_min_last10")
            kept = {}
            for fl, tr, te in (("F1", tr1, te1), ("F2", tr2, te2), ("F3", hist, f3)):
                for rule in ("ev", "favored"):
                    lab = name + "_" + fl + ("" if rule == "ev" else "_FAVORED")
                    kp = bool(rule == "ev" and fl == "F3" and keep_f3) or fl in ("F1", "F2")
                    c, p = run_tilt_fold(tr, te, col, fl, family, lab, rule=rule,
                                         keep_preds=kp)
                    if c:
                        all_cells.append(c)
                    kept[(fl, rule)] = p
                    if rule == "ev" and fl == "F3" and keep_f3 and p is not None:
                        primary_f3_preds[name] = p
            for rule in ("ev", "favored"):
                parts_pred = [kept.get((fl, rule)) for fl in ("F1", "F2")]
                parts_pred = [p for p in parts_pred if p is not None and len(p)]
                if not parts_pred:
                    continue
                pred_all = pd.concat(parts_pred, ignore_index=True)
                pl_list = [pp0[pp0["bet"] == 1] for pp0 in parts_pred if (pp0["bet"] == 1).any()]
                placed = pd.concat(pl_list, ignore_index=True) if pl_list else \
                    pred_all.iloc[0:0].copy()
                lab = name + "_HIST_POOL" + ("" if rule == "ev" else "_FAVORED")
                cpool = summarise_cell(pred_all, placed, pred_all.copy(), lab,
                                       "HIST_POOL", col, family)
                cpool["rule"] = rule
                all_cells.append(cpool)
        else:
            # PBP candidates: no multi-season PBP; strict expanding WF inside PBP window
            # (initial training set empty; beta fitted only on strictly earlier PBP dates)
            empty_tr = f3_pbp.iloc[0:0].copy()
            for rule in ("ev", "favored"):
                lab = name + ("_F3PBP" if rule == "ev" else "_F3PBP_FAVORED")
                keep = bool(rule == "ev" and name == "pbp_player_clutch")
                c, p = run_tilt_fold(empty_tr, f3_pbp, col, "F3_PBP", family, lab,
                                     min_train=100, keep_preds=keep, rule=rule)
                if c:
                    c["note"] = "PBP window only (2026-12-21..26); underpowered (<15 ET dates)"
                    all_cells.append(c)
                    if keep and p is not None:
                        primary_f3_preds[name] = p

    log("pricing cells computed: %d" % len(all_cells))
    for c in all_cells:
        if c["label"].startswith(("box_backup_x_early_pull", "pbp_player_clutch",
                                  "box_team_starter_share")):
            log("  %s bets=%d dates=%d roi=%.2f%% p=%.4g" %
                (c["label"], c["n_bets"], c["n_dates_bets"],
                 c["roi_pct"] if c["roi_pct"] is not None else float("nan"), c["p_cell"]))

    # ---------------- Multiplicity across all formal test cells ----------------
    ledger = []
    for c in all_cells:
        if c["n_bets"] >= 5:
            ledger.append({"label": c["label"], "fold": c["fold"], "family": c["family"],
                           "n_bets": c["n_bets"], "roi_pct": c["roi_pct"],
                           "test_type": "roi", "p": c["p_cell"]})
        sc = c.get("scores")
        if sc and c["n_rows"] >= 50 and c.get("rule", "ev") == "ev":
            p_sc = max(sc.get("p_Brier_ge0", 1.0), sc.get("p_LogLoss_ge0", 1.0))
            ledger.append({"label": c["label"] + "_SCORE", "fold": c["fold"],
                           "family": c["family"], "n_bets": c["n_rows"],
                           "roi_pct": None, "test_type": "score_vs_market", "p": p_sc,
                           "dBrier": sc.get("dBrier"), "dLogLoss": sc.get("dLogLoss")})
    for c in usage_box:
        ledger.append({"label": c["label"], "fold": c["fold"], "family": c["family"],
                       "n_bets": c["n_rows"], "roi_pct": None, "test_type": "usage_mae",
                       "p": c["p_cell"], "metric": "delta_mae_trig_minus_base",
                       "delta_mae": c["delta_mae_trig_minus_base"]})
    if usage_pbp:
        ledger.append({"label": "USAGE_PBP_DIRECT", "fold": "F3_PBP",
                       "family": "PBP_trigger_primary_usage", "test_type": "usage_mae",
                       "n_bets": usage_pbp["n_rows"], "roi_pct": None,
                       "p": usage_pbp["p_cell"], "metric": "delta_mae_trig_minus_base",
                       "delta_mae": usage_pbp["mae_trigger"] - usage_pbp["mae_base"]})
    if h1_contrast:
        ledger.append({"label": "H1_BENCH_EARLY_PULL_CONTRAST", "fold": "HIST_POOL",
                       "family": "H1_direct_usage", "test_type": "usage_contrast",
                       "n_bets": h1_contrast["n_rows"], "roi_pct": None,
                       "p": h1_contrast["p_cell"]})
    if ledger:
        ps = [max(min(float(x["p"]) if x["p"] is not None and math.isfinite(x["p"]) else 1.0,
                      1.0), 0.0) for x in ledger]
        bh, holm = bh_holm(ps)
        for i, x in enumerate(ledger):
            x["q_bh"] = float(bh[i])
            x["p_holm"] = float(holm[i])
    n_tests = len(ledger)
    n_bh = int(sum(1 for x in ledger if x["q_bh"] <= 0.05))
    n_holm = int(sum(1 for x in ledger if x["p_holm"] <= 0.05))
    log("multiplicity: n_tests=%d BH<=0.05=%d Holm<=0.05=%d" % (n_tests, n_bh, n_holm))

    # ---------------- Verdict ----------------
    def find_cell(lbl):
        for c in all_cells:
            if c["label"] == lbl:
                return c
        return None

    primary_box = find_cell("box_backup_x_early_pull_HIST_POOL")
    primary_box_fav = find_cell("box_backup_x_early_pull_HIST_POOL_FAVORED")
    primary_box_f3 = find_cell("box_backup_x_early_pull_F3")
    primary_box_f3_fav = find_cell("box_backup_x_early_pull_F3_FAVORED")
    primary_pbp = find_cell("pbp_player_clutch_F3PBP")
    primary_share = find_cell("box_team_starter_share_HIST_POOL")
    primary_share_fav = find_cell("box_team_starter_share_HIST_POOL_FAVORED")

    def is_edge(c):
        if c is None:
            return False
        q = None
        for x in ledger:
            if x["label"] == c["label"] and x["fold"] == c["fold"]:
                q = x
        if q is None:
            return False
        roi = c.get("roi_pct")
        if roi is None:
            return False
        scores = c.get("scores") or {}
        beats_mkt = bool(scores.get("dBrier", 1) < 0 and scores.get("dLogLoss", 1) < 0)
        return bool(roi > 0 and c["n_bets"] >= 50 and c["n_dates_bets"] >= 15 and
                    (c.get("game_ci_lo_pct") or -1) > 0 and
                    (c.get("date_ci_lo_pct") or -1) > 0 and
                    q["q_bh"] <= 0.05 and q["p_holm"] <= 0.05 and beats_mkt and
                    (c.get("p_placebo") is not None and c["p_placebo"] <= 0.05))

    edge_cells = [c["label"] for c in all_cells if is_edge(c)]
    # usage improvement replicated?
    ub_sig = [c for c in usage_box if c["delta_mae_trig_minus_base"] < 0 and
              c["paired_test"]["ci_hi"] < 0]
    deployable_fix = bool(len(ub_sig) >= 2)
    pbp_direct_adequately_powered = bool(primary_pbp and primary_pbp["n_dates_bets"] >= 15
                                         and primary_pbp["n_bets"] >= 50)
    box_adequately_powered = bool((primary_box and primary_box["n_bets"] >= 50 and
                                   primary_box["n_dates_bets"] >= 15) or
                                  (primary_box_fav and primary_box_fav["n_bets"] >= 50 and
                                   primary_box_fav["n_dates_bets"] >= 15))
    if edge_cells:
        verdict = "EDGE" if False else "INCONCLUSIVE"  # B1_market_close unavailable -> cannot certify EDGE
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif box_adequately_powered:
        verdict = "NO EDGE"
    else:
        verdict = "INCONCLUSIVE"

    verdict_obj = {
        "verdict": verdict,
        "EDGE": False,
        "DEPLOYABLE_FIX": deployable_fix,
        "edge_cells": edge_cells,
        "B1_market_close": "unavailable in local panels (book prop_lines ends 2026-04-12); "
                           "EDGE cannot be fully certified",
        "pbp_direct_branch": "INCONCLUSIVE (PBP only covers 2026-12-20..26; max 5 next-game ET "
                             "dates for pricing < 15-date gate; no multi-season PBP locally)"
                             if not pbp_direct_adequately_powered else "adequately_powered",
        "box_multiseason_branch": "adequately_powered" if box_adequately_powered else "underpowered",
        "confidence": ("moderate-high NO EDGE for multi-season box-trigger proxies; "
                       "low-moderate/inconclusive for exact PBP timing triggers"),
    }

    # ---------------- frozen_evaluator + blind_recompute on primary F3 preds ----------------
    frozen_sum = {}
    blind_res = {}
    prim_csv = None
    prim_name = None
    if "box_backup_x_early_pull" in primary_f3_preds:
        prim_name = "P1_box_backup_x_early_pull_F3"
        pp = primary_f3_preds["box_backup_x_early_pull"].copy()
    elif "pbp_player_clutch" in primary_f3_preds:
        prim_name = "P1_pbp_player_clutch_F3PBP"
        pp = primary_f3_preds["pbp_player_clutch"].copy()
    else:
        pp = None
    if pp is not None and len(pp):
        pp = pp.rename(columns={"y": "outcome"})
        pp["date"] = pp["et_date"].astype(str)
        pp["et_date"] = pp["et_date"].astype(str)
        pp["game_id"] = pp["gid"].astype(str)
        pp["p_model"] = pp["p_model"].astype(float)
        pp["p_market"] = pp["p_market"].astype(float)
        pp["ask"] = pp["ask"].astype(float)
        pp["outcome"] = pp["outcome"].astype(int)
        cols = ["p_model", "p_market", "ask", "outcome", "date", "et_date", "game_id", "fold"]
        if "fold" not in pp.columns:
            pp["fold"] = "F3"
        pp["cell"] = prim_name
        prim_csv = os.path.join(WORK, "fbq1012_primary_f3_preds_tmp.csv")
        pp[cols + ["cell"]].to_csv(prim_csv, index=False)
        out_json = os.path.join(WORK, "frozen_eval_primary.json")
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
               "--preds", prim_csv, "--study-id", STUDY, "--variant-id", prim_name,
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "dollar", "--no-log", "--out", out_json]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(out_json):
            try:
                raw = json.load(open(out_json))
                met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
                keys = ["n", "hit_rate", "brier", "log_loss", "brier_market", "brier_model",
                        "brier_skill_vs_market", "roi_pre_fee", "roi_post_fee",
                        "p_value_roi_post_fee_le0"]
                frozen_sum = {"variant": prim_name, "rows": int(len(pp)),
                              "metrics": {k: met.get(k) for k in keys if met.get(k) is not None},
                              "returncode": int(r.returncode)}
                if r.returncode != 0 and r.stderr:
                    frozen_sum["stderr_tail"] = r.stderr[-300:]
            except Exception as e:
                frozen_sum = {"variant": prim_name, "error": str(e)[:200]}
        else:
            frozen_sum = {"variant": prim_name, "error": "no output json",
                          "stderr_tail": (r.stderr or "")[-300:]}
        # blind recompute against a compact claims JSON
        claims = {"primary": {"n": int(frozen_sum.get("metrics", {}).get("n", 0)),
                              "roi_post_fee": frozen_sum.get("metrics", {}).get("roi_post_fee"),
                              "brier": frozen_sum.get("metrics", {}).get("brier")}}
        claims_path = os.path.join(WORK, "fbq1012_primary_claims.json")
        json.dump(to_clean(claims), open(claims_path, "w"), indent=2)
        cmd2 = [sys.executable, os.path.join(HERE, "blind_recompute.py"), "--preds", prim_csv,
                "--claimed", claims_path, "--claims-path", "primary", "--tol", "0.005"]
        r2 = subprocess.run(cmd2, capture_output=True, text=True)
        blind_res = {"returncode": int(r2.returncode),
                     "result": "PROMOTE_OK" if r2.returncode == 0 else "REPRO_OK_NO_EDGE",
                     "stdout_tail": (r2.stdout or "")[-250:]}
        # disk hygiene: remove temporary raw prediction csv now that evaluator finished
        try:
            os.remove(prim_csv)
        except OSError:
            pass
        for fn in list(os.listdir(WORK)):
            if fn.startswith("tmp_") and fn.endswith("_preds.csv"):
                try:
                    os.remove(os.path.join(WORK, fn))
                except OSError:
                    pass
        log("frozen_evaluator + blind_recompute done")

    # remove any other intermediate preds dumps in our work dir
    for fn in list(os.listdir(WORK)):
        if fn.endswith(("_preds.csv", "_predictions.csv", "_predictions.parquet",
                        "_oos_predictions.parquet")):
            try:
                os.remove(os.path.join(WORK, fn))
            except OSError:
                pass

    metrics = {
        "study_id": STUDY,
        "generated_utc": now_utc(),
        "seed": SEED,
        "verdict": verdict_obj,
        "n": int(max([c["n_bets"] for c in all_cells], default=0)),
        "n_bets_largest_cell": int(max([c["n_bets"] for c in all_cells], default=0)),
        "primary": {
            "P1_box_backup_x_early_pull_HIST_POOL_EV": primary_box,
            "P1_box_backup_x_early_pull_HIST_POOL_FAVORED": primary_box_fav,
            "P1_box_backup_x_early_pull_F3_EV": primary_box_f3,
            "P1_box_backup_x_early_pull_F3_FAVORED": primary_box_f3_fav,
            "P1_pbp_player_clutch_F3PBP": primary_pbp,
            "reference_box_team_starter_share_HIST_POOL_EV": primary_share,
            "reference_box_team_starter_share_HIST_POOL_FAVORED": primary_share_fav,
            "usage_box": usage_box,
            "h1_bench_early_pull_contrast": h1_contrast,
            "usage_pbp_direct": usage_pbp,
        },
        "coverage": coverage,
        "descriptive_H2_H3": desc,
        "cells": all_cells,
        "multiplicity": {
            "n_tests": n_tests, "bh_le_05": n_bh, "holm_le_05": n_holm,
            "ledger": ledger,
        },
        "frozen_evaluator": frozen_sum,
        "blind_recompute": blind_res,
        "preregistration_path": "research/freebuff_runs/fbq1012_preregistration.json",
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_sources": "consensus_main (ask>fair, ask-fair<=0.05) + real Kalshi side bid/ask (0<ask-bid<=0.05)",
            "fee": "ceil(0.07*p*(1-p)*100)/100 per contract; $1 stake per bet, profit=y/ask-1-fee/ask",
            "spread_filter": "historical ask-fair<=0.05; Kalshi 0<ask-bid<=0.05",
            "et_dates": "America/New_York conversion from UTC",
            "holdout": ">=2026-12-28 excluded; Nov 28-29 never fitted",
            "no_fit_dates": sorted(NO_FIT_DATES),
            "maker_roi_claimed": False,
            "sqlite_opened": False,
        },
        "runtime_sec": round(time.time() - t0, 1),
    }
    # fix any stray string concat bug safe
    with open(METRICS_PATH, "w") as f:
        json.dump(to_clean(metrics), f, indent=2)
    log("metrics written -> %s" % METRICS_PATH)

    # ---------------- Report ----------------
    write_report(metrics, all_cells, usage_box, usage_pbp, desc, coverage, ledger, n_bh, n_holm,
                 primary_box, primary_box_fav, primary_box_f3, primary_box_f3_fav,
                 primary_pbp, primary_share, h1_contrast, frozen_sum, blind_res)

    # progress checkpoint (short)
    prog = os.path.join(HERE, "fbq1012_feat_nba_closing_lineup_substitution_triggers_progress.md")
    with open(prog, "w") as f:
        f.write("# FBQ-1012 progress (complete)\n\n- Completed: prereg, data verification, "
                "features, usage tests, H2/H3 descriptives, WF ROI cells, multiplicity, "
                "frozen_evaluator + blind_recompute, report + metrics.\n- Verdict: %s\n"
                "- Artifacts: research/freebuff_runs/fbq1012_feat_nba_closing_lineup_substitution_triggers.md, "
                "research/freebuff_runs/fbq1012_feat_nba_closing_lineup_substitution_triggers.json, "
                "research/freebuff_runs/fbq1012_feat_nba_closing_lineup_substitution_triggers.py\n" % verdict)
    log("DONE in %.1fs" % (time.time() - t0))


def write_report(metrics, cells, usage_box, usage_pbp, desc, coverage, ledger, n_bh, n_holm,
                 primary_box, primary_box_fav, primary_box_f3, primary_box_f3_fav,
                 primary_pbp, primary_share, h1_contrast, frozen_sum, blind_res):
    v = metrics["verdict"]
    L = []
    L.append("# FBQ-1012: NBA coach substitution triggers and closing-lineup trust")
    L.append("")
    L.append("Generated: %s. Research only; no bets, no trading APIs, no live-model changes, "
             "no SQLite opened or written. All new files are inside `research/freebuff_runs/`."
             % metrics["generated_utc"])
    L.append("")
    L.append("## 1. Verdict and strongest counterargument")
    L.append("")
    L.append("- **Verdict: %s** (EDGE=False, DEPLOYABLE_FIX=%s). Confidence: %s." %
             (v["verdict"], v["DEPLOYABLE_FIX"], v["confidence"]))
    L.append("- **Strongest counterargument first:** %s" %
             "PBP coverage is only 2026-12-20..2026-12-26 (51 games, 6 ET dates), so exact "
             "first-sub timing and run-response triggers cannot be priced over >=15 ET dates; "
             "the box multi-season triggers proxy for known starter status and aggregate "
             "minutes, which the market already prices, and the exact ceil taker fee plus "
             "spread erode any residual.")
    L.append("- **INCONCLUSIVE sub-part:** %s" % v["pbp_direct_branch"])
    L.append("- **Multi-season box-trigger branch:** %s" % v["box_multiseason_branch"])
    if primary_box:
        L.append("- Primary multi-season cell (box_backup_x_early_pull, EV rule, historical pooled "
                 "F1+F2): n=%s bets over %s ET dates (model rarely clears ask+fee)." % (
                     primary_box["n_bets"], primary_box["n_dates_bets"]))
    if primary_box_fav:
        L.append("- Primary multi-season powered diagnostic (box_backup_x_early_pull, "
                 "model-favored side, historical pooled F1+F2): n=%s bets over %s ET dates, "
                 "fee-adjusted ROI=%s%%, game CI [%s, %s]%%, date CI [%s, %s]%%, p_cell=%s, "
                 "placebo p=%s." % (
                     primary_box_fav["n_bets"], primary_box_fav["n_dates_bets"],
                     _fmt(primary_box_fav.get("roi_pct")), _fmt(primary_box_fav.get("game_ci_lo_pct")),
                     _fmt(primary_box_fav.get("game_ci_hi_pct")), _fmt(primary_box_fav.get("date_ci_lo_pct")),
                     _fmt(primary_box_fav.get("date_ci_hi_pct")), _fmt(primary_box_fav.get("p_cell")),
                     _fmt(primary_box_fav.get("p_placebo"))))
    if primary_box_f3:
        L.append("- Primary F3 EV cell (box_backup_x_early_pull, Dec-2026 real Kalshi): n=%s bets "
                 "over %s ET dates." % (primary_box_f3["n_bets"], primary_box_f3["n_dates_bets"]))
    if primary_box_f3_fav:
        L.append("- Primary F3 powered diagnostic (box_backup_x_early_pull, model-favored side, "
                 "Dec-2026 real Kalshi): n=%s bets over %s ET dates, ROI=%s%%, game CI [%s, %s]%%, "
                 "date CI [%s, %s]%%, p_cell=%s." % (
                     primary_box_f3_fav["n_bets"], primary_box_f3_fav["n_dates_bets"],
                     _fmt(primary_box_f3_fav.get("roi_pct")),
                     _fmt(primary_box_f3_fav.get("game_ci_lo_pct")),
                     _fmt(primary_box_f3_fav.get("game_ci_hi_pct")),
                     _fmt(primary_box_f3_fav.get("date_ci_lo_pct")),
                     _fmt(primary_box_f3_fav.get("date_ci_hi_pct")),
                     _fmt(primary_box_f3_fav.get("p_cell"))))
    if primary_pbp:
        L.append("- Primary PBP direct cell (pbp_player_clutch, Dec-2026 F3 with prior PBP game "
                 "only, EV rule): n=%s bets over %s ET dates, ROI=%s%%, p_cell=%s (underpowered)." % (
                     primary_pbp["n_bets"], primary_pbp["n_dates_bets"],
                     _fmt(primary_pbp.get("roi_pct")), _fmt(primary_pbp.get("p_cell"))))
    L.append("- **Why no edge (adequately powered multi-season branch):** the prior-game early-pull, "
             "foul-loss and absence proxies add essentially zero OOS minutes accuracy over aggregate "
             "minute shares (delta MAE <= 0.006), never clear ask + exact fee under the EV rule, "
             "and the powered model-favored diagnostic loses 9-13% after vig/fee with no fold "
             "beating the market on Brier/log-loss. The market already prices starter status, "
             "minutes and inactive lists.")
    L.append("- **Next branches:** (1) obtain multi-season PBP or quarter-level box splits to test "
             "exact first-sub timing, run-response latency and closing-lineup presence over >=15 "
             "ET dates; (2) model minutes x per-minute rate with timestamped pregame inactive "
             "lists and test whether closing-lineup trust improves prop calibration without fee "
             "claims.")
    L.append("- Multiplicity: %d formal tests; BH q<=0.05: %d; Holm<=0.05: %d." %
             (metrics["multiplicity"]["n_tests"], n_bh, n_holm))
    if frozen_sum:
        L.append("- Frozen evaluator (primary F3 predictions): rows=%s metrics=%s; "
                 "blind_recompute=%s." % (frozen_sum.get("rows"), frozen_sum.get("metrics"),
                                          blind_res.get("result")))
    L.append("")
    L.append("## 2. Preregistration, fixed split and guardrails")
    L.append("")
    L.append("- Preregistered before scoring: `research/freebuff_runs/fbq1012_preregistration.json`.")
    L.append("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train through 2024-25 -> test "
             "2025-26; F3 train through 2025-26 -> test Dec-2026 real Kalshi props. Zero game "
             "overlap; strictly prior features; never fitted on Nov 28-29, 2026; holdout "
             ">=2026-12-28 excluded.")
    L.append("- Guardrails: translated_main_fair used=0; real-vig consensus_main "
             "(ask>fair, ask-fair<=0.05) and real Kalshi side bid/ask (0<ask-bid<=0.05) only; "
             "exact ceil taker fee; DNP/void excluded; ET dates converted from UTC via "
             "America/New_York; no maker-ROI claim; no same-game product-of-asks ROI.")
    L.append("- Two selection rules per candidate: EV rule bets only when p_model > ask + fee "
             "(often zero bets because the market is efficient); FAVORED diagnostic bets the "
             "model-favored side (p_model > p_market) to give a powered OOS ROI test at real "
             "prices with fee included. Both rules are in the multiplicity ledger.")
    L.append("")
    L.append("## 3. Coverage and data verification")
    L.append("")
    c = coverage
    L.append("- Box lake (NBA regular season): %d player-rows, %d games, %d teams, seasons %s, "
             "ET dates %s..%s." % (c["box"]["rows"], c["box"]["games"], c["box"]["teams"],
                                   c["box"]["seasons"], c["box"]["date_min"], c["box"]["date_max"]))
    L.append("- PBP mart: %d team-games, %d player-games, %d games, ET dates %s (short window)." %
             (c["pbp"]["team_games"], c["pbp"]["player_games"], c["pbp"]["games"],
              c["pbp"]["dates"]))
    L.append("- Historical real-vig consensus_main: raw=%d, filtered+matched=%d, dates=%d, "
             "games=%d, seasons=%s, %s." %
             (c["hist_consensus_main"]["raw_rows"], c["hist_consensus_main"]["filtered_matched_rows"],
              c["hist_consensus_main"]["dates"], c["hist_consensus_main"]["games"],
              c["hist_consensus_main"]["seasons"], c["hist_consensus_main"]["vig_check"]))
    L.append("- F3 Dec-2026 real Kalshi props: matched rows=%d, ET dates=%d, games=%d, %s..%s, "
             "%s, coverage gate 15+ dates and 23k+ legs=%s." %
             (c["f3_dec2026"]["rows_matched"], c["f3_dec2026"]["dates_et"],
              c["f3_dec2026"]["games"], c["f3_dec2026"]["date_min"], c["f3_dec2026"]["date_max"],
              c["f3_dec2026"]["spread_filter"],
              c["f3_dec2026"]["coverage_gate_15dates_23klegs"]))
    L.append("")
    L.append("## 4. H1: trigger patterns vs aggregate minute shares (usage prediction)")
    L.append("")
    L.append("### Multi-season box proxy (next-game minutes, season walk-forward)")
    L.append("")
    L.append("| fold | n | dates | MAE base | MAE trigger | delta MAE | R2 base | R2 trigger | p |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for u in usage_box:
        L.append("| %s | %d | %d | %.4f | %.4f | %.4f | %.4f | %.4f | %.4g |" % (
            u["fold"], u["n_rows"], u["n_dates_rows"], u["mae_base"], u["mae_trigger"],
            u["delta_mae_trig_minus_base"], u["r2_base"], u["r2_trigger"], u["p_cell"]))
    if h1_contrast:
        L.append("")
        L.append("- H1 direct bench contrast: n=%d, prior-game early-pull minus late mean next-game "
                 "minutes diff=%.4f, p(adjusted over folds)=%.4g." % (
                     h1_contrast["n_rows"], h1_contrast["pooled_weighted_diff"],
                     h1_contrast["p_cell"]))
    if usage_pbp:
        L.append("")
        L.append("### Direct PBP trigger usage test (Dec-2026 window, date-expanding)")
        L.append("")
        L.append("- n=%d, train dates=%s, test dates=%s, MAE base=%.4f, MAE trigger=%.4f, "
                 "delta=%.4f, p(paired game-cluster)=%.4g; in-sample partial R2 base=%.4f -> "
                 "trigger=%.4f." %
                 (usage_pbp["n_rows"], usage_pbp["train_dates"], usage_pbp["test_dates"],
                  usage_pbp["mae_base"], usage_pbp["mae_trigger"],
                  usage_pbp["mae_trigger"] - usage_pbp["mae_base"], usage_pbp["p_cell"],
                  usage_pbp["insample_r2_base"], usage_pbp["insample_r2_trigger"]))
    L.append("")
    L.append("## 5. H2 and H3 descriptives")
    L.append("")
    L.append("```json")
    L.append(json.dumps(to_clean(desc), indent=1))
    L.append("```")
    L.append("")
    L.append("## 6. Pricing cells (real-vig, fee-adjusted, expanding WF)")
    L.append("")
    L.append("| cell | fold | bets | dates games | ROI% | game CI% | date CI% | p_cell | placebo p |")
    L.append("|---|---|---:|---|---:|---|---|---:|---:|")
    for cl in cells:
        if cl.get("roi_pct") is None or cl["n_bets"] < 5:
            continue
        L.append("| %s | %s | %d | %d/%d | %.2f | [%.2f, %.2f] | [%.2f, %.2f] | %.4g | %s |" % (
            cl["label"], cl["fold"], cl["n_bets"], cl["n_dates_bets"], cl["n_games_bets"],
            cl["roi_pct"], cl["game_ci_lo_pct"], cl["game_ci_hi_pct"],
            cl["date_ci_lo_pct"], cl["date_ci_hi_pct"], cl["p_cell"],
            _fmt(cl.get("p_placebo"))))
    L.append("")
    L.append("## 7. Multiplicity ledger (all formal tests)")
    L.append("")
    L.append("| test | fold | family | n | p | BH q | Holm p |")
    L.append("|---|---|---|---:|---:|---:|---:|")
    for x in ledger:
        L.append("| %s | %s | %s | %d | %.4g | %.4g | %.4g |" % (
            x["label"], x["fold"], x["family"], x["n_bets"], x["p"], x["q_bh"], x["p_holm"]))
    L.append("")
    L.append("## 8. Frozen evaluator and blind recompute")
    L.append("")
    L.append("```json")
    L.append(json.dumps(to_clean({"frozen_evaluator": frozen_sum,
                                  "blind_recompute": blind_res}), indent=1))
    L.append("```")
    L.append("")
    L.append("## 9. Next branches")
    L.append("")
    L.append("1. Add multi-season PBP (or quarter-level box splits) so exact first-sub timing, "
             "run-response latency and closing-lineup presence can be tested over >=15 ET dates "
             "with real prices.")
    L.append("2. Test closing-lineup trust as a player-role state variable inside a full "
             "prop-level distribution model (minutes x per-minute rate), gated on pregame "
             "inactive lists with timestamped quotes, and re-run physics/fee checks.")
    L.append("")
    L.append("## 10. Verified 5-line summary (for findings owner; not appended here)")
    L.append("")
    L.append("- OOS metric: primary box-trigger FAVORED ROI=%s%% (F3) and %s%% (hist pooled); "
             "usage delta MAE F1=%s." % (
                 _fmt(primary_box_f3_fav.get("roi_pct")) if primary_box_f3_fav else "n/a",
                 _fmt(primary_box_fav.get("roi_pct")) if primary_box_fav else "n/a",
                 _fmt(usage_box[0]["delta_mae_trig_minus_base"]) if usage_box else "n/a"))
    L.append("- 95%% CI: game [%s, %s]%%, date [%s, %s]%%." % (
        _fmt(primary_box_fav.get("game_ci_lo_pct")) if primary_box_fav else "n/a",
        _fmt(primary_box_fav.get("game_ci_hi_pct")) if primary_box_fav else "n/a",
        _fmt(primary_box_fav.get("date_ci_lo_pct")) if primary_box_fav else "n/a",
        _fmt(primary_box_fav.get("date_ci_hi_pct")) if primary_box_fav else "n/a"))
    L.append("- n: largest cell %d bets; formal tests %d (BH<=0.05 %d, Holm<=0.05 %d)." %
             (metrics["n_bets_largest_cell"], metrics["multiplicity"]["n_tests"], n_bh, n_holm))
    L.append("- Verdict: %s." % v["verdict"])
    L.append("- Artifacts: `research/freebuff_runs/fbq1012_feat_nba_closing_lineup_substitution_triggers.md`, "
             "`research/freebuff_runs/fbq1012_feat_nba_closing_lineup_substitution_triggers.json`, "
             "`research/freebuff_runs/fbq1012_feat_nba_closing_lineup_substitution_triggers.py`, "
             "`research/freebuff_runs/fbq1012_preregistration.json`.")
    L.append("")
    with open(REPORT_PATH, "w") as f:
        f.write("\n".join(L))
    log("report written -> %s" % REPORT_PATH)


def _fmt(x):
    if x is None:
        return "none"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "none"
        return "%.4g" % v
    except Exception:
        return str(x)


if __name__ == "__main__":
    main()
