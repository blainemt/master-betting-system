#!/usr/bin/env python3
"""FBQ-593: NFL ATTD Custom Stat: Inside-10 Snap-Share vs Touch-Share Divergence,
Pre-Snap Alignment/Motion Proxy & Goal-Line Package Specialists (35-70c).

Research only. Zero live wiring, zero bets/orders/API calls, no credential reads.
Read-only derived parquet/csv only; read-only SQLite URI (?mode=ro) audit only.
All new files stay inside research/freebuff_runs/. Intermediate prediction dumps
are deleted after frozen_evaluator.py / blind_recompute.py run.

What is tested
--------------
1. Anytime-TD label: rushing_tds + receiving_tds >= 1 (return / special-teams TD
   excluded) from nflverse weekly stats 2020-2026 (REG, skill positions).
2. Strictly causal pregame features: full-field usage/yardage shares from weekly
   stats + snap counts; PBP 2023-2026 inside-10/inside-5 carries, inside-10 and
   end-zone targets; PBP participation 2023-2025 inside-10 snap share, goal-line
   package (heavy personnel / under center) participation, pre-snap formation
   (shotgun/under-center/pistol/no-huddle; explicit play-description motion/shift
   tags are rare and reported as such), plus invented t2735u creative interactions.
   All rolling features use strictly prior games only (shift(1) EWM).
3. Expanding walk-forward: F1 train 2023 -> test 2024; F2 train 2023-24 -> test
   2025 (zero gid overlap); multi-season CORE WF 2020->2021 ... 2024->2025 and
   a partial-season 2026 supplementary fold (weeks 1-15/16). Nov 28-29 excluded.
4. Mandatory baselines: B1_market_close (real-vig consensus closing ATTD) and
   Kalshi mid are NOT AVAILABLE for NFL ATTD: odds_hist.db has no touchdown
   market, fs_parlay_legs has zero touchdown rows, quote_time_log has zero
   KXNFLTD rows (NFL has only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL) and
   results.jsonl has zero KXNFLTD rows. Therefore F1/F2 B1 and Kalshi-mid beats
   are explicitly unavailable (not fabricated), F3 15+ ET-date real Kalshi ATTD
   asks do not exist in-project, and no EDGE / DEPLOYABLE FIX can be certified.
5. In-project real Kalshi ATTD asks exist only in
   data/real_bets/kalshi_nfl_td1_2026-11-01_legs.json (11 legs, 2 ET slate dates
   2026-11-01..02);
   reported as a non-certifying diagnostic only.
6. Maker (CoS-064 Guardrail 3): maker_fill_simulator.py on
   fbq404_work/shadow_sim.parquet (read-only); shadow_sim has 0 NFL rows, so no
   maker ROI / adverse-selection claim is made.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq593_nfl_attd_rz_snap_vs_touch_divergence_motion_vultures"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq593_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq593_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq593_tmp_claim.json"

GAMES_CSV = ROOT / "data/raw/nfl_games.csv"
WEEK_TMPL = ROOT / "data/raw/nfl_week_{}.csv"
SNAP_TMPL = ROOT / "data/raw/nfl_v2/snap_counts_{}.csv"
PBP_TMPL = ROOT / "research/nfl_specialist/ns9_cos028/raw/play_by_play_{}.csv.gz"
PART_TMPL = ROOT / "research/nfl_specialist/ns9_cos028/raw/pbp_participation_{}.parquet"
ODDS_DB = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
QUOTE_LOG_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
PARLAY_LEGS = HERE / "fs_parlay_legs.parquet"
REAL_ASK_TD = ROOT / "data/real_bets/kalshi_nfl_td1_2026-11-01_legs.json"

SEED = 5932026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 10
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
SKILL_POS = ["QB", "RB", "WR", "TE", "FB"]
ALIAS = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS", "ARZ": "ARI",
         "LVR": "LV", "OAK": "LV", "SD": "LAC", "STL": "LA"}
T0 = time.time()
LOG = []
_NOV_EXCL_GAME_IDS = set()
NOV_EXCL_ROWS = 0


def log(msg):
    m = f"[FBQ-593 {time.time()-T0:7.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


def tns(s):
    if isinstance(s, str):
        return ALIAS.get(s, s)
    return s.replace(ALIAS)


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"[^a-z ]", " ", x)
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", x)
    return re.sub(r"\s+", " ", x).strip()


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if not math.isfinite(f) else f
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, (pd.Timestamp, datetime)):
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
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def protected_target(path):
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_artifact_path(path):
    if protected_target(path):
        p = path.with_name(path.stem + "_v2" + path.suffix)
        log(f"target {path.name} is git-tracked; writing {p.name} instead")
        return p
    return path


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# math / stats helpers
# ---------------------------------------------------------------------------
def ceil_fee_1c(ask, rate=TAKER):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def ece_10bin(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    bins = np.clip(np.floor(p * 10.0).astype(int), 0, 9)
    e = 0.0
    n = len(p)
    if n == 0:
        return None
    for b in range(10):
        m = bins == b
        if m.sum() > 0:
            e += (m.sum() / n) * abs(p[m].mean() - y[m].mean())
    return float(e)


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
    if len(p) == 0:
        return out
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return out
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    res = np.empty(m, float)
    res[order] = np.minimum(q, 1.0)
    out[idx] = res
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
    if len(p) == 0:
        return out
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return out
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    q = pv[order] * (m - np.arange(m))
    q = np.maximum.accumulate(q)
    res = np.empty(m, float)
    res[order] = np.minimum(q, 1.0)
    out[idx] = res
    return out


def _cluster_prep(vals, clusters):
    v = np.asarray(vals, float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    codes, uniq = pd.factorize(pd.Series(list(cl)).astype(str), sort=False)
    C = len(uniq)
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    return sums, cnts, C


def boot_mean_delta(delta_rows, clusters, B=B_BOOT, seed=SEED):
    sums, cnts, C = _cluster_prep(delta_rows, clusters)
    if len(sums) == 0 or cnts.sum() == 0:
        return None, [None, None], 1.0
    point = float(sums.sum() / cnts.sum())
    if C < 2:
        return point, [None, None], 1.0
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, C, size=(B, C))
    den = cnts[idx].sum(axis=1)
    draws = sums[idx].sum(axis=1) / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def fmt(x, nd=4):
    if x is None:
        return "n/a"
    if isinstance(x, (list, tuple)):
        return "[" + ", ".join(fmt(v, nd) for v in x) + "]"
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        if not np.isfinite(x):
            return "n/a"
        return f"{float(x):.{nd}f}"
    return str(x)


# ---------------------------------------------------------------------------
# 1. Games / schedule context (ET slate_date from nflverse gameday, which is
#    the local ET game date; never sliced from UTC timestamps)
# ---------------------------------------------------------------------------
def load_games():
    cols = ["game_id", "season", "game_type", "week", "gameday", "weekday",
            "home_team", "away_team", "home_rest", "away_rest", "spread_line",
            "total_line", "roof", "surface", "temp", "wind", "div_game",
            "home_score", "away_score"]
    gm = pd.read_csv(GAMES_CSV, low_memory=False,
                     usecols=lambda c: c in cols)
    gm = gm[(gm["game_type"] == "REG") & gm["season"].between(2020, 2026)].copy()
    for c in ["home_team", "away_team"]:
        gm[c] = tns(gm[c].astype(str).str.strip())
    gm["gameday"] = pd.to_datetime(gm["gameday"], errors="coerce")
    gm["slate_date"] = gm["gameday"].dt.strftime("%Y-%m-%d")
    for c in ["spread_line", "total_line", "wind", "temp", "home_rest", "away_rest"]:
        gm[c] = pd.to_numeric(gm[c], errors="coerce")
    nov_excl_games = int(gm["slate_date"].isin(NOV_EXCL).sum())
    global _NOV_EXCL_GAME_IDS
    _NOV_EXCL_GAME_IDS = set(gm.loc[gm["slate_date"].isin(NOV_EXCL), "game_id"].astype(str).tolist())
    gm = gm[~gm["slate_date"].isin(NOV_EXCL)].copy()
    gm["dome"] = gm["roof"].astype(str).str.lower().eq("dome").astype(float)
    h = gm.assign(team=gm["home_team"], opponent=gm["away_team"], home_flag=1.0,
                  team_spread=gm["spread_line"], team_rest=gm["home_rest"])
    a = gm.assign(team=gm["away_team"], opponent=gm["home_team"], home_flag=0.0,
                  team_spread=-gm["spread_line"], team_rest=gm["away_rest"])
    tf = pd.concat([h, a], ignore_index=True)
    tf["team_implied_total"] = tf["total_line"] / 2.0 - tf["team_spread"] / 2.0
    tf["abs_spread"] = tf["spread_line"].abs()
    tf = tf.rename(columns={"wind": "wind_mph", "temp": "temp_f"})
    keep = ["game_id", "season", "week", "gameday", "slate_date", "team", "opponent",
            "home_flag", "team_spread", "team_implied_total", "abs_spread",
            "total_line", "dome", "wind_mph", "temp_f", "div_game", "team_rest",
            "home_score", "away_score"]
    tf = tf[keep].copy()
    log(f"games REG 2020-2026 team-games={len(tf)} games={gm['game_id'].nunique()} "
        f"nov28-29 excluded games={nov_excl_games}")
    return tf


# ---------------------------------------------------------------------------
# 2. Weekly stats + snap counts -> played player-week panel with ATTD label
# ---------------------------------------------------------------------------
WK_COLS = ["player_id", "player_display_name", "position", "season", "week",
           "season_type", "game_id", "team", "opponent_team", "targets",
           "carries", "receptions", "receiving_yards", "rushing_yards",
           "rushing_tds", "receiving_tds", "receiving_air_yards",
           "target_share", "air_yards_share", "wopr", "special_teams_tds"]
NUM_WK = ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
          "rushing_tds", "receiving_tds", "receiving_air_yards"]


def load_weekly_snaps():
    wks = []
    for season in range(2020, 2027):
        p = Path(str(WEEK_TMPL).format(season))
        if not p.exists():
            log(f"missing weekly file {p}")
            continue
        w = pd.read_csv(p, low_memory=False, usecols=lambda c: c in WK_COLS)
        w = w[(w["season_type"] == "REG") &
              w["position"].astype(str).isin(SKILL_POS)].copy()
        for c in NUM_WK:
            if c not in w.columns:
                w[c] = 0.0
            w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
        for c in ["target_share", "air_yards_share", "wopr"]:
            if c not in w.columns:
                w[c] = np.nan
            w[c] = pd.to_numeric(w[c], errors="coerce")
        w["team"] = tns(w["team"].astype(str).str.strip())
        w["opponent"] = tns(w["opponent_team"].astype(str).str.strip())
        w["n"] = w["player_display_name"].map(norm_name)
        w["player_id"] = w["player_id"].astype(str)
        w.loc[w["player_id"].isin(["nan", "None", ""]), "player_id"] = (
            "na::" + w["team"] + "::" + w["n"])
        w["y"] = ((w["rushing_tds"] + w["receiving_tds"]) >= 1).astype(float)
        w["tot_yards"] = w["receiving_yards"] + w["rushing_yards"]
        w["touches"] = w["carries"] + w["targets"]
        w = w.drop_duplicates(["game_id", "player_id"], keep="last")
        wks.append(w[["player_id", "n", "position", "season", "week", "game_id",
                      "team", "opponent", "y", "targets", "carries", "receptions",
                      "receiving_yards", "rushing_yards", "tot_yards", "touches",
                      "rushing_tds", "receiving_tds", "receiving_air_yards",
                      "target_share", "air_yards_share", "wopr"]])
    w = pd.concat(wks, ignore_index=True)

    snaps = []
    scols = ["game_id", "season", "week", "game_type", "team", "player",
             "position", "offense_snaps", "offense_pct"]
    for season in range(2020, 2027):
        p = Path(str(SNAP_TMPL).format(season))
        if not p.exists():
            continue
        s = pd.read_csv(p, low_memory=False, usecols=lambda c: c in scols)
        s = s[(s["game_type"] == "REG") &
              s["position"].astype(str).isin(SKILL_POS)].copy()
        s["offense_snaps"] = pd.to_numeric(s["offense_snaps"], errors="coerce").fillna(0.0)
        s["offense_pct"] = pd.to_numeric(s["offense_pct"], errors="coerce")
        s = s[s["offense_snaps"] > 0].copy()
        s["team"] = tns(s["team"].astype(str).str.strip())
        s["n"] = s["player"].map(norm_name)
        s = s.sort_values("offense_snaps").drop_duplicates(
            ["game_id", "team", "n"], keep="last")
        snaps.append(s[["game_id", "season", "week", "team", "n", "position",
                        "offense_snaps", "offense_pct"]])
    s = pd.concat(snaps, ignore_index=True)

    # map snap-only players to a gsis id where possible (season/team/n)
    id_map = w[["season", "team", "n", "player_id"]].drop_duplicates(
        ["season", "team", "n"]).set_index(["season", "team", "n"])["player_id"].to_dict()

    # weekly rows: attach snap pct
    w = w.merge(s[["game_id", "team", "n", "offense_snaps", "offense_pct"]],
                on=["game_id", "team", "n"], how="left")
    w["snap_pct"] = w["offense_pct"]
    w["offense_snaps"] = w["offense_snaps"]
    w["is_snap_only"] = 0

    # snap-only played rows (played >0 offensive snaps but no stat line -> y=0)
    wk_keys = set(zip(w["game_id"], w["team"], w["n"]))
    s["_key"] = list(zip(s["game_id"], s["team"], s["n"]))
    so = s[~s["_key"].isin(wk_keys)].copy()
    so["player_id"] = [
        id_map.get((a, b, c), f"snap::{b}::{c}")
        for a, b, c in zip(so["season"], so["team"], so["n"])]
    so["y"] = 0.0
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
              "tot_yards", "touches", "rushing_tds", "receiving_tds",
              "receiving_air_yards"]:
        so[c] = 0.0
    so["target_share"] = np.nan
    so["air_yards_share"] = np.nan
    so["wopr"] = np.nan
    so["opponent"] = np.nan
    so["snap_pct"] = so["offense_pct"]
    so["is_snap_only"] = 1
    so = so[w.columns.intersection(so.columns)].copy()
    panel = pd.concat([w, so], ignore_index=True)
    panel["season"] = pd.to_numeric(panel["season"], errors="coerce").astype(int)
    panel["week"] = pd.to_numeric(panel["week"], errors="coerce").astype(int)
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
              "tot_yards", "touches", "rushing_tds", "receiving_tds"]:
        panel[c] = pd.to_numeric(panel[c], errors="coerce").fillna(0.0)
    log(f"player-week panel rows={len(panel)} weekly={len(w)} snap-only={len(so)} "
        f"snap_match_weekly={w['snap_pct'].notna().mean():.3f} "
        f"attd_rate={(panel['y']).mean():.3f}")
    return panel


def attach_game_context(panel, tf):
    gcols = ["game_id", "team", "gameday", "slate_date", "season", "week",
             "opponent", "home_flag", "team_spread", "team_implied_total",
             "abs_spread", "total_line", "dome", "wind_mph", "temp_f", "div_game",
             "team_rest"]
    ctx = tf[gcols].drop_duplicates(["game_id", "team"]).copy()
    panel = panel.drop(columns=[c for c in ["opponent", "season", "week"] if c in panel.columns])
    panel = panel.merge(ctx, on=["game_id", "team"], how="left")
    global NOV_EXCL_ROWS
    NOV_EXCL_ROWS = int(panel["game_id"].astype(str).isin(_NOV_EXCL_GAME_IDS).sum())
    panel = panel[~panel["game_id"].astype(str).isin(_NOV_EXCL_GAME_IDS)].copy()
    miss = int(panel["gameday"].isna().sum())
    n0 = len(panel)
    panel = panel[panel["gameday"].notna()].copy()
    panel["season"] = pd.to_numeric(panel["season"], errors="coerce").fillna(0).astype(int)
    panel["week"] = pd.to_numeric(panel["week"], errors="coerce").fillna(0).astype(int)
    log(f"game context merged: nov28-29_excluded_rows={NOV_EXCL_ROWS} "
        f"missing_gameday_other={miss} dropped={n0-len(panel)} remaining={len(panel)}")
    panel["is_QB"] = (panel["position"] == "QB").astype(float)
    panel["is_RB"] = (panel["position"] == "RB").astype(float)
    panel["is_WR"] = (panel["position"] == "WR").astype(float)
    panel["is_TE"] = (panel["position"] == "TE").astype(float)
    panel["is_FB"] = (panel["position"] == "FB").astype(float)
    # team-game totals from the weekly/snap panel (zeros contribute nothing)
    tm = panel.groupby(["game_id", "team"], as_index=False).agg(
        team_td_g=("y", "sum"),
        team_touches_g=("touches", "sum"),
        team_yards_g=("tot_yards", "sum"),
        team_rush_td_g=("rushing_tds", "sum"),
        team_rec_td_g=("receiving_tds", "sum"))
    panel = panel.merge(tm, on=["game_id", "team"], how="left")
    panel["full_touch_share_g"] = (panel["touches"] /
                                   panel["team_touches_g"].replace(0, np.nan))
    panel["full_yard_share_g"] = (panel["tot_yards"] /
                                  panel["team_yards_g"].replace(0, np.nan))
    # opponent TD-allowed proxy
    opp = tm[["game_id", "team", "team_td_g"]].rename(
        columns={"team": "opponent", "team_td_g": "opp_td_allowed_g"})
    panel = panel.merge(opp, on=["game_id", "opponent"], how="left")
    return panel, tm


# ---------------------------------------------------------------------------
# 3. PBP 2023-2026 inside-10 / inside-5 / end-zone usage + pre-snap proxies
# ---------------------------------------------------------------------------
PBP_COLS = ["game_id", "play_id", "season", "week", "season_type", "posteam",
            "defteam", "yardline_100", "play_type", "rush_attempt", "pass_attempt",
            "complete_pass", "touchdown", "pass_touchdown", "rush_touchdown",
            "td_player_id", "receiver_player_id", "rusher_player_id",
            "passer_player_id", "air_yards", "passing_yards", "rushing_yards",
            "receiving_yards", "desc", "qb_kneel", "qb_spike", "penalty",
            "half_seconds_remaining", "score_differential", "home_team",
            "away_team", "spread_line", "total_line", "game_date"]


def load_pbp_features():
    pbp_counts = []
    pbp_team = []
    pbp_cov = {}
    for season in (2023, 2024, 2025, 2026):
        p = Path(str(PBP_TMPL).format(season))
        if not p.exists():
            log(f"missing PBP {p}")
            continue
        d = pd.read_csv(p, low_memory=False, usecols=lambda c: c in PBP_COLS)
        d = d[(d["season_type"] == "REG") & d["play_type"].isin(["pass", "run"])].copy()
        for c in ["yardline_100", "air_yards", "rush_attempt", "pass_attempt",
                  "qb_kneel", "qb_spike", "pass_touchdown", "rush_touchdown"]:
            d[c] = pd.to_numeric(d[c], errors="coerce")
        d = d[~((d["qb_kneel"].fillna(0) > 0) | (d["qb_spike"].fillna(0) > 0))].copy()
        d["posteam"] = tns(d["posteam"].astype(str))
        d["defteam"] = tns(d["defteam"].astype(str))
        d["i10"] = (d["yardline_100"] <= 10).fillna(False)
        d["i5"] = (d["yardline_100"] <= 5).fillna(False)
        d["is_rush"] = d["rush_attempt"].fillna(0) > 0
        d["is_pass"] = d["pass_attempt"].fillna(0) > 0
        d["ez_tgt"] = (d["is_pass"] & d["receiver_player_id"].notna() &
                       ((d["air_yards"] >= d["yardline_100"]) |
                        (d["yardline_100"] <= 5).fillna(False)))
        desc = d["desc"].fillna("").astype(str)
        d["motion_flag"] = desc.str.contains(r"\b(?:motion|shift)\b", case=False, regex=True)
        d["nohuddle_flag"] = desc.str.contains(r"no huddle", case=False, regex=True)

        # team-game denominators
        d["touch_flag"] = ((d["is_rush"] & d["rusher_player_id"].notna()) |
                           (d["is_pass"] & d["receiver_player_id"].notna()))
        tg = d.groupby(["game_id", "posteam"], as_index=False).agg(
            team_plays=("play_id", "size"),
            team_i10_plays=("i10", "sum"),
            team_i5_plays=("i5", "sum"),
            team_pass_rate_g=("is_pass", "mean"),
            team_motion_proxy_rate_g=("motion_flag", "mean"),
            team_no_huddle_rate_g=("nohuddle_flag", "mean"))
        tg = tg.rename(columns={"posteam": "team"})
        mask = {
            "team_i10_touches": d["i10"] & d["touch_flag"],
            "team_i10_rushes": d["i10"] & d["is_rush"] & d["rusher_player_id"].notna(),
            "team_i5_rushes": d["i5"] & d["is_rush"] & d["rusher_player_id"].notna(),
            "team_i10_targets": d["i10"] & d["is_pass"] & d["receiver_player_id"].notna(),
            "team_ez_targets": d["ez_tgt"],
        }
        for c, m in mask.items():
            tmp = d.assign(_m=m.astype(float)).groupby(["game_id", "posteam"], as_index=False)["_m"].sum()
            tmp = tmp.rename(columns={"posteam": "team", "_m": c})
            tg = tg.merge(tmp, on=["game_id", "team"], how="left")
        tg["team_i10_play_rate_g"] = tg["team_i10_plays"] / tg["team_plays"].replace(0, np.nan)
        pbp_team.append(tg)

        # per-player counts: rusher + receiver
        ru = d[d["is_rush"] & d["rusher_player_id"].notna()].copy()
        ru["player_id"] = ru["rusher_player_id"].astype(str)
        ru["_rush"] = 1.0
        ru["_i10_rush"] = ru["i10"].astype(float)
        ru["_i5_rush"] = ru["i5"].astype(float)
        ru["_rush_td"] = (ru["rush_touchdown"].fillna(0) > 0).astype(float)
        rug = ru.groupby(["game_id", "posteam", "player_id"], as_index=False).agg(
            rush_att=("_rush", "sum"), i10_rush=("_i10_rush", "sum"),
            i5_rush=("_i5_rush", "sum"), rush_td=("_rush_td", "sum"))
        rug = rug.rename(columns={"posteam": "team"})

        re = d[d["is_pass"] & d["receiver_player_id"].notna()].copy()
        re["player_id"] = re["receiver_player_id"].astype(str)
        re["_tgt"] = 1.0
        re["_i10_tgt"] = re["i10"].astype(float)
        re["_i5_tgt"] = re["i5"].astype(float)
        re["_ez_tgt"] = re["ez_tgt"].astype(float)
        re["_rec_td"] = (re["pass_touchdown"].fillna(0) > 0).astype(float)
        reg = re.groupby(["game_id", "posteam", "player_id"], as_index=False).agg(
            targets=("_tgt", "sum"), i10_tgt=("_i10_tgt", "sum"),
            i5_tgt=("_i5_tgt", "sum"), ez_tgt=("_ez_tgt", "sum"),
            rec_td=("_rec_td", "sum"))
        reg = reg.rename(columns={"posteam": "team"})
        pg = rug.merge(reg, on=["game_id", "team", "player_id"], how="outer")
        pg["season"] = season
        pbp_counts.append(pg)
        pbp_cov[str(season)] = dict(
            plays=int(len(d)), games=int(d["game_id"].nunique()),
            i10_plays=int(d["i10"].sum()), i5_plays=int(d["i5"].sum()),
            motion_desc_rate=float(d["motion_flag"].mean()),
            no_huddle_rate=float(d["nohuddle_flag"].mean()))
        log(f"PBP {season}: plays={len(d)} games={d['game_id'].nunique()} "
            f"i10={int(d['i10'].sum())} motion_desc_rate={d['motion_flag'].mean():.4f}")
    pbp_counts = pd.concat(pbp_counts, ignore_index=True) if pbp_counts else pd.DataFrame()
    pbp_team = pd.concat(pbp_team, ignore_index=True) if pbp_team else pd.DataFrame()
    return pbp_counts, pbp_team, pbp_cov


# ---------------------------------------------------------------------------
# 4. PBP participation 2023-2025: inside-10 snap share, goal-line package,
#    pre-snap formation (shotgun / under center / pistol / heavy personnel)
# ---------------------------------------------------------------------------
PART_COLS = ["nflverse_game_id", "play_id", "possession_team", "offense_formation",
             "offense_personnel", "defenders_in_box", "offense_names",
             "offense_positions", "route", "defense_coverage_type"]


def load_participation_features():
    part_player = []
    part_team = []
    part_cov = {}
    for season in (2023, 2024, 2025):
        p = Path(str(PART_TMPL).format(season))
        if not p.exists():
            log(f"missing participation {p}")
            continue
        d = pd.read_parquet(p, columns=[c for c in PART_COLS])
        # PBP minimal join to get yardline/desc/flags
        pbp_p = str(PBP_TMPL).format(season)
        pb = pd.read_csv(pbp_p, low_memory=False, usecols=lambda c: c in
                         ["game_id", "play_id", "season_type", "play_type",
                          "yardline_100", "qb_kneel", "qb_spike", "desc"])
        pb = pb[(pb["season_type"] == "REG") & pb["play_type"].isin(["pass", "run"])].copy()
        pb["yardline_100"] = pd.to_numeric(pb["yardline_100"], errors="coerce")
        pb["qb_kneel"] = pd.to_numeric(pb["qb_kneel"], errors="coerce").fillna(0)
        pb["qb_spike"] = pd.to_numeric(pb["qb_spike"], errors="coerce").fillna(0)
        pb = pb[~((pb["qb_kneel"] > 0) | (pb["qb_spike"] > 0))].copy()
        m = d.merge(pb[["game_id", "play_id", "yardline_100", "desc"]],
                    left_on=["nflverse_game_id", "play_id"],
                    right_on=["game_id", "play_id"], how="inner")
        m["team"] = tns(m["possession_team"].astype(str))
        m["i10"] = (m["yardline_100"] <= 10).fillna(False)
        pers = m["offense_personnel"].fillna("").astype(str)
        # parse counts like "1 C, 2 G, 1 QB, 1 RB, 2 T, 2 TE, 2 WR"
        pc = pers.map(lambda x: {mm.group(2): int(mm.group(1))
                                 for mm in re.finditer(r"(\d+)\s+([A-Z]+)", x)})
        m["n_te"] = pc.map(lambda d: d.get("TE", 0))
        m["n_rb"] = pc.map(lambda d: d.get("RB", 0))
        m["n_wr"] = pc.map(lambda d: d.get("WR", 0))
        m["n_ol"] = pc.map(lambda d: d.get("C", 0) + d.get("G", 0) + d.get("T", 0))
        m["heavy_pkg"] = (m["n_te"] >= 2) | (m["n_rb"] >= 2) | (m["n_ol"] >= 6)
        form = m["offense_formation"].fillna("").astype(str).str.upper()
        m["uc"] = form.eq("UNDER CENTER")
        m["shotgun"] = form.eq("SHOTGUN")
        m["pistol"] = form.eq("PISTOL")
        m["goal_pkg"] = m["heavy_pkg"] | m["uc"]
        desc = m["desc"].fillna("").astype(str)
        m["motion_flag"] = desc.str.contains(r"\b(?:motion|shift)\b", case=False, regex=True)
        m["nohuddle_flag"] = desc.str.contains(r"no huddle", case=False, regex=True)

        # team-game formation / package denominators
        tmp = m.assign(
            _i10=m["i10"].astype(float),
            _i10_heavy=(m["i10"] & m["heavy_pkg"]).astype(float),
            _i10_uc=(m["i10"] & m["uc"]).astype(float),
            _i10_goalpkg=(m["i10"] & m["goal_pkg"]).astype(float),
            _shotgun=m["shotgun"].astype(float),
            _uc=m["uc"].astype(float),
            _pistol=m["pistol"].astype(float),
            _motion=m["motion_flag"].astype(float),
            _nohuddle=m["nohuddle_flag"].astype(float))
        tg = tmp.groupby(["game_id", "team"], as_index=False).agg(
            team_part_plays=("play_id", "size"),
            team_part_i10_plays=("_i10", "sum"),
            team_i10_heavy_plays=("_i10_heavy", "sum"),
            team_i10_uc_plays=("_i10_uc", "sum"),
            team_i10_goalpkg_plays=("_i10_goalpkg", "sum"),
            team_shotgun_rate_g=("_shotgun", "mean"),
            team_uc_rate_g=("_uc", "mean"),
            team_pistol_rate_g=("_pistol", "mean"),
            team_part_motion_rate_g=("_motion", "mean"),
            team_part_nohuddle_rate_g=("_nohuddle", "mean"))
        tg["team_i10_heavy_rate_g"] = (tg["team_i10_heavy_plays"] /
                                       tg["team_part_i10_plays"].replace(0, np.nan))
        tg["team_i10_uc_rate_g"] = (tg["team_i10_uc_plays"] /
                                    tg["team_part_i10_plays"].replace(0, np.nan))
        tg["team_i10_goalpkg_rate_g"] = (tg["team_i10_goalpkg_plays"] /
                                         tg["team_part_i10_plays"].replace(0, np.nan))
        part_team.append(tg)

        # explode players on play (skill only)
        nm = m["offense_names"].fillna("").astype(str).str.split(";")
        ps = m["offense_positions"].fillna("").astype(str).str.split(";")
        ok = nm.str.len().eq(ps.str.len()) & nm.str.len().gt(0)
        e = m.loc[ok, ["game_id", "team", "i10", "heavy_pkg", "uc", "goal_pkg"]].copy()
        e["nm"] = nm[ok].values
        e["ps"] = ps[ok].values
        e = e.explode(["nm", "ps"])
        e = e[e["ps"].astype(str).isin(SKILL_POS)].copy()
        e["n"] = e["nm"].map(norm_name)
        e["_i10"] = e["i10"].astype(float)
        e["_i10_heavy"] = (e["i10"] & e["heavy_pkg"]).astype(float)
        e["_i10_uc"] = (e["i10"] & e["uc"]).astype(float)
        e["_i10_goalpkg"] = (e["i10"] & e["goal_pkg"]).astype(float)
        ep = e.groupby(["game_id", "team", "n"], as_index=False).agg(
            part_snaps=("play_id", "size") if "play_id" in e.columns else ("n", "size"),
            i10_snaps=("_i10", "sum"),
            i10_heavy_snaps=("_i10_heavy", "sum"),
            i10_uc_snaps=("_i10_uc", "sum"),
            i10_goalpkg_snaps=("_i10_goalpkg", "sum"))
        ep = ep.merge(tg[["game_id", "team", "team_part_plays",
                          "team_part_i10_plays", "team_i10_heavy_plays",
                          "team_i10_goalpkg_plays"]], on=["game_id", "team"], how="left")
        ep["i10_snap_share_g"] = np.where(
            ep["team_part_i10_plays"] > 0,
            ep["i10_snaps"] / ep["team_part_i10_plays"].replace(0, np.nan), 0.0)
        ep["full_snap_share_part_g"] = np.where(
            ep["team_part_plays"] > 0,
            ep["part_snaps"] / ep["team_part_plays"].replace(0, np.nan), 0.0)
        ep["gl_package_rate_g"] = np.where(
            ep["team_part_i10_plays"] > 0,
            ep["i10_goalpkg_snaps"] / ep["team_part_i10_plays"].replace(0, np.nan), 0.0)
        ep["i10_heavy_snap_share_g"] = np.where(
            ep["team_i10_heavy_plays"] > 0,
            ep["i10_heavy_snaps"] / ep["team_i10_heavy_plays"].replace(0, np.nan), 0.0)
        ep["season"] = season
        part_player.append(ep)
        part_cov[str(season)] = dict(
            joined_plays=int(len(m)), team_games=int(tg["game_id"].nunique() * 2),
            skill_player_game_rows=int(len(ep)),
            shotgun_rate=float(m["shotgun"].mean()),
            uc_rate=float(m["uc"].mean()),
            heavy_pkg_rate=float(m["heavy_pkg"].mean()),
            i10_goalpkg_rate=float(m.loc[m["i10"], "goal_pkg"].mean()) if m["i10"].any() else None,
            motion_desc_rate=float(m["motion_flag"].mean()))
        log(f"PART {season}: joined_plays={len(m)} player_games={len(ep)} "
            f"shotgun={m['shotgun'].mean():.3f} uc={m['uc'].mean():.3f}")
    part_player = pd.concat(part_player, ignore_index=True) if part_player else pd.DataFrame()
    part_team = pd.concat(part_team, ignore_index=True) if part_team else pd.DataFrame()
    return part_player, part_team, part_cov


# ---------------------------------------------------------------------------
# 5. Assemble panel, merge PBP/participation, build causal lagged features
# ---------------------------------------------------------------------------
def add_player_lag(df, col, span, out):
    v = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
    sv = v.groupby(df["player_id"], sort=False).shift(1)
    df[out] = sv.groupby(df["player_id"], sort=False).transform(
        lambda x: x.ewm(span=span, adjust=False, min_periods=1).mean())
    return df


def add_team_lag(team_df, col, span, out):
    v = pd.to_numeric(team_df[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
    sv = v.groupby(team_df["team"], sort=False).shift(1)
    team_df[out] = sv.groupby(team_df["team"], sort=False).transform(
        lambda x: x.ewm(span=span, adjust=False, min_periods=1).mean())
    return team_df


def assemble_features(panel, tm, pbp_counts, pbp_team, part_player, part_team):
    panel = panel.copy()
    # merge PBP player counts
    if len(pbp_counts):
        panel = panel.merge(
            pbp_counts[["game_id", "team", "player_id", "rush_att", "i10_rush",
                        "i5_rush", "rush_td", "targets", "i10_tgt", "i5_tgt",
                        "ez_tgt", "rec_td"]].rename(columns={c: "pbp_" + c for c in
                        ["rush_att", "i10_rush", "i5_rush", "rush_td", "targets",
                         "i10_tgt", "i5_tgt", "ez_tgt", "rec_td"]}),
            on=["game_id", "team", "player_id"], how="left")
    for c in ["pbp_rush_att", "pbp_i10_rush", "pbp_i5_rush", "pbp_rush_td",
              "pbp_targets", "pbp_i10_tgt", "pbp_i5_tgt", "pbp_ez_tgt", "pbp_rec_td"]:
        if c not in panel.columns:
            panel[c] = np.nan
        m = panel["season"] >= 2023
        panel.loc[m, c] = panel.loc[m, c].fillna(0.0)

    # merge PBP team denominators
    if len(pbp_team):
        panel = panel.merge(
            pbp_team[["game_id", "team", "team_plays", "team_i10_plays",
                      "team_i10_touches", "team_i10_rushes", "team_i10_targets",
                      "team_ez_targets", "team_pass_rate_g",
                      "team_motion_proxy_rate_g", "team_no_huddle_rate_g",
                      "team_i10_play_rate_g"]],
            on=["game_id", "team"], how="left")

    # per-game PBP shares (only 2023+)
    def _share(num, den):
        n = pd.to_numeric(panel[num], errors="coerce")
        d = pd.to_numeric(panel[den], errors="coerce")
        return np.where(d > 0, n / d, np.where(panel["season"] >= 2023, 0.0, np.nan))

    def _share2(num, den):
        n = pd.to_numeric(num, errors="coerce")
        d = pd.to_numeric(den, errors="coerce")
        return np.where(d > 0, n / d, np.where(panel["season"] >= 2023, 0.0, np.nan))

    if "team_i10_touches" in panel.columns:
        n10_all = panel["pbp_i10_rush"].fillna(0) + panel["pbp_i10_tgt"].fillna(0)
        panel["i10_touch_share_g"] = _share2(n10_all, panel["team_i10_touches"])
    else:
        panel["i10_touch_share_g"] = np.nan
    panel["i10_rush_share_g"] = _share("pbp_i10_rush", "team_i10_rushes")
    panel["i10_target_share_g"] = _share("pbp_i10_tgt", "team_i10_targets")
    panel["i5_carry_share_g"] = (_share("pbp_i5_rush", "team_i5_rushes")
                                  if "team_i5_rushes" in panel.columns else np.nan)
    panel["ez_target_share_g"] = _share("pbp_ez_tgt", "team_ez_targets")
    if "team_i10_plays" in panel.columns:
        n10 = panel["pbp_i10_rush"].fillna(0) + panel["pbp_i10_tgt"].fillna(0)
        panel["i10_touch_per_play_g"] = _share2(n10, panel["team_i10_plays"])
    else:
        panel["i10_touch_per_play_g"] = np.nan
    for c in ["i10_touch_share_g", "i10_rush_share_g", "i10_target_share_g",
              "i5_carry_share_g", "ez_target_share_g", "i10_touch_per_play_g"]:
        panel[c] = pd.to_numeric(panel[c], errors="coerce")
        m = panel["season"] < 2023
        panel.loc[m, c] = np.nan

    # participation team context + player shares
    if len(part_team):
        pcols = ["game_id", "team", "team_part_plays", "team_part_i10_plays",
                 "team_i10_heavy_plays", "team_i10_uc_plays", "team_i10_goalpkg_plays",
                 "team_shotgun_rate_g", "team_uc_rate_g", "team_pistol_rate_g",
                 "team_part_motion_rate_g", "team_part_nohuddle_rate_g",
                 "team_i10_heavy_rate_g", "team_i10_uc_rate_g",
                 "team_i10_goalpkg_rate_g"]
        panel = panel.drop(columns=[c for c in pcols if c in panel.columns and c not in
                                    ["game_id", "team"]], errors="ignore")
        panel = panel.merge(part_team[pcols], on=["game_id", "team"], how="left")
    if len(part_player):
        panel = panel.drop(columns=[c for c in
                                    ["i10_snap_share_g", "full_snap_share_part_g",
                                     "gl_package_rate_g", "i10_heavy_snap_share_g",
                                     "i10_snaps", "part_snaps", "i10_goalpkg_snaps"]
                                    if c in panel.columns], errors="ignore")
        panel = panel.merge(
            part_player[["game_id", "team", "n", "i10_snaps", "part_snaps",
                         "i10_goalpkg_snaps", "i10_snap_share_g",
                         "full_snap_share_part_g", "gl_package_rate_g",
                         "i10_heavy_snap_share_g"]],
            on=["game_id", "team", "n"], how="left")

    # chronological sort
    panel = panel.sort_values(["gameday", "game_id", "team", "player_id"]).reset_index(drop=True)
    panel["prior_games"] = panel.groupby("player_id", sort=False).cumcount().astype(float)
    panel["prior_games_log"] = np.log1p(panel["prior_games"])

    # player lagged EWM(5) features
    lag_map = {
        "targets": "targets", "carries": "carries", "receptions": "receptions",
        "receiving_yards": "rec_yards", "rushing_yards": "rush_yards",
        "tot_yards": "tot_yards", "y": "td", "snap_pct": "snap_pct",
        "target_share": "target_share_w", "air_yards_share": "air_yards_share",
        "wopr": "wopr", "full_touch_share_g": "full_touch_share",
        "full_yard_share_g": "full_yard_share",
        "i10_touch_share_g": "i10_touch_share",
        "i10_rush_share_g": "i10_rush_share",
        "i10_target_share_g": "i10_target_share",
        "i5_carry_share_g": "i5_carry_share",
        "ez_target_share_g": "ez_target_share",
        "i10_touch_per_play_g": "i10_touch_per_play",
        "i10_snap_share_g": "i10_snap_share",
        "full_snap_share_part_g": "full_snap_share_part",
        "gl_package_rate_g": "gl_package_rate",
        "i10_heavy_snap_share_g": "i10_heavy_snap_share",
    }
    for src, out in lag_map.items():
        if src not in panel.columns:
            panel[src] = np.nan
        add_player_lag(panel, src, 5, f"{out}_ewm5")
    for src, out in [("targets", "targets"), ("carries", "carries"),
                     ("tot_yards", "tot_yards"), ("snap_pct", "snap_pct"),
                     ("full_yard_share_g", "full_yard_share")]:
        add_player_lag(panel, src, 10, f"{out}_ewm10")

    # team-game table for lagged team priors
    tg = tm.copy()
    tg = tg.merge(tf_global[["game_id", "team", "gameday", "slate_date", "season",
                             "week", "opponent", "home_flag", "team_implied_total",
                             "team_spread", "total_line", "abs_spread", "dome",
                             "wind_mph", "div_game", "team_rest"]].drop_duplicates(
                                 ["game_id", "team"]), on=["game_id", "team"], how="left")
    opp_td = tm[["game_id", "team", "team_td_g"]].rename(
        columns={"team": "opponent", "team_td_g": "opp_td_allowed_g"})
    tg = tg.merge(opp_td, on=["game_id", "opponent"], how="left")
    if len(pbp_team):
        tg = tg.merge(pbp_team[["game_id", "team", "team_i10_play_rate_g",
                                "team_pass_rate_g", "team_motion_proxy_rate_g",
                                "team_no_huddle_rate_g"]],
                      on=["game_id", "team"], how="left")
    if len(part_team):
        tg = tg.merge(part_team[["game_id", "team", "team_shotgun_rate_g",
                                 "team_uc_rate_g", "team_pistol_rate_g",
                                 "team_i10_heavy_rate_g", "team_i10_uc_rate_g",
                                 "team_i10_goalpkg_rate_g",
                                 "team_part_motion_rate_g",
                                 "team_part_nohuddle_rate_g"]],
                      on=["game_id", "team"], how="left")
    tg = tg.sort_values(["gameday", "game_id", "team"]).reset_index(drop=True)
    team_lags = {
        "team_td_g": "team_td_prior", "opp_td_allowed_g": "opp_td_allowed_prior",
        "team_i10_play_rate_g": "team_i10_play_rate_prior",
        "team_pass_rate_g": "team_pass_rate_prior",
        "team_motion_proxy_rate_g": "team_motion_proxy_prior",
        "team_no_huddle_rate_g": "team_no_huddle_prior",
        "team_shotgun_rate_g": "team_shotgun_prior",
        "team_uc_rate_g": "team_uc_prior",
        "team_pistol_rate_g": "team_pistol_prior",
        "team_i10_heavy_rate_g": "team_i10_heavy_prior",
        "team_i10_uc_rate_g": "team_i10_uc_prior",
        "team_i10_goalpkg_rate_g": "team_i10_goal_pkg_prior",
        "team_part_motion_rate_g": "team_part_motion_prior",
        "team_part_nohuddle_rate_g": "team_part_nohuddle_prior",
    }
    for src, out in team_lags.items():
        if src not in tg.columns:
            tg[src] = np.nan
        add_team_lag(tg, src, 8, out)
    panel = panel.merge(
        tg[["game_id", "team", "team_td_prior", "opp_td_allowed_prior",
            "team_i10_play_rate_prior", "team_pass_rate_prior",
            "team_motion_proxy_prior", "team_no_huddle_prior",
            "team_shotgun_prior", "team_uc_prior", "team_pistol_prior",
            "team_i10_heavy_prior", "team_i10_uc_prior",
            "team_i10_goal_pkg_prior", "team_part_motion_prior",
            "team_part_nohuddle_prior"]],
        on=["game_id", "team"], how="left")

    panel = panel.copy()
    # divergence custom stats
    panel["div_i10_touch_vs_yardage"] = (
        panel["i10_touch_share_ewm5"] - panel["full_yard_share_ewm5"])
    panel["div_i10_touch_vs_touchshare"] = (
        panel["i10_touch_share_ewm5"] - panel["full_touch_share_ewm5"])
    panel["div_i10_rush_vs_yardage"] = (
        panel["i10_rush_share_ewm5"] - panel["full_yard_share_ewm5"])
    panel["div_i10_snap_vs_yardage"] = (
        panel["i10_snap_share_ewm5"] - panel["full_yard_share_ewm5"])
    panel["div_i10_snap_vs_touch"] = (
        panel["i10_snap_share_ewm5"] - panel["i10_touch_share_ewm5"])
    panel["div_i10_snap_vs_fullsna"] = (
        panel["i10_snap_share_ewm5"] - panel["full_snap_share_part_ewm5"])
    panel["div_i5_carry_vs_touchshare"] = (
        panel["i5_carry_share_ewm5"] - panel["full_touch_share_ewm5"])
    panel["div_ez_target_vs_targetshare"] = (
        panel["ez_target_share_ewm5"] - panel["target_share_w_ewm5"])
    panel["div_gl_pkg_vs_snap"] = (
        panel["gl_package_rate_ewm5"] - panel["i10_snap_share_ewm5"])

    # invented creative t2735u candidate variables
    panel["ix_motion_x_i10touch"] = (
        panel["team_motion_proxy_prior"] * panel["i10_touch_share_ewm5"])
    panel["ix_nohuddle_x_glpkg"] = (
        panel["team_no_huddle_prior"] * panel["gl_package_rate_ewm5"])
    panel["ix_heavy_x_i10snap"] = (
        panel["team_i10_heavy_prior"] * panel["i10_snap_share_ewm5"])
    panel["ix_uc_x_i5carry"] = (
        panel["team_uc_prior"] * panel["i5_carry_share_ewm5"])
    panel["ix_implied_x_divi10"] = (
        panel["team_implied_total"] * panel["div_i10_touch_vs_yardage"])
    panel["ix_opptd_x_i10touch"] = (
        panel["opp_td_allowed_prior"] * panel["i10_touch_share_ewm5"])
    panel["ix_rb_x_divi10"] = (
        panel["is_RB"] * panel["div_i10_touch_vs_yardage"])
    panel["ix_snapdiv_x_glpkg"] = (
        panel["div_i10_snap_vs_yardage"] * panel["gl_package_rate_ewm5"])
    panel["t2735u_gl_vulture_score"] = (
        panel["div_i5_carry_vs_touchshare"] + panel["div_ez_target_vs_targetshare"])
    panel["t2735u_pkg_specialist"] = (
        panel["gl_package_rate_ewm5"] *
        (1.0 - panel["full_yard_share_ewm5"].clip(0.0, 1.0)))
    panel["t2735u_div_rank_product"] = (
        panel["div_i10_touch_vs_yardage"] * panel["div_i10_snap_vs_yardage"])
    panel["t2735u_motion_role_int"] = (
        panel["team_motion_proxy_prior"] *
        (panel["i10_snap_share_ewm5"] - panel["full_snap_share_part_ewm5"]))
    panel["t2735u_opp_rz_x_glpkg"] = (
        panel["opp_td_allowed_prior"] * panel["gl_package_rate_ewm5"])
    panel["t2735u_td_vs_role"] = (
        panel["td_ewm5"] - 0.18 * panel["i10_touch_share_ewm5"])
    return panel, tg


# ---------------------------------------------------------------------------
# 6. Feature sets, folds, model fitting, evaluation
# ---------------------------------------------------------------------------
CORE_FEATS = [
    "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
    "receptions_ewm5", "rec_yards_ewm5", "rush_yards_ewm5", "tot_yards_ewm5",
    "tot_yards_ewm10", "td_ewm5", "snap_pct_ewm5", "snap_pct_ewm10",
    "target_share_w_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
    "full_touch_share_ewm5", "full_yard_share_ewm5", "full_yard_share_ewm10",
    "prior_games", "prior_games_log", "team_td_prior", "opp_td_allowed_prior",
    "team_implied_total", "team_spread", "total_line", "home_flag", "abs_spread",
    "dome", "wind_mph", "div_game", "team_rest", "is_QB", "is_RB", "is_WR",
    "is_TE", "is_FB"]
I10_TOUCH_FEATS = [
    "i10_touch_share_ewm5", "i10_rush_share_ewm5", "i10_target_share_ewm5",
    "i5_carry_share_ewm5", "ez_target_share_ewm5", "i10_touch_per_play_ewm5",
    "div_i10_touch_vs_yardage", "div_i10_touch_vs_touchshare",
    "div_i10_rush_vs_yardage", "div_i5_carry_vs_touchshare",
    "div_ez_target_vs_targetshare"]
SNAP_ROLE_FEATS = [
    "i10_snap_share_ewm5", "full_snap_share_part_ewm5",
    "div_i10_snap_vs_yardage", "div_i10_snap_vs_touch",
    "div_i10_snap_vs_fullsna", "gl_package_rate_ewm5",
    "i10_heavy_snap_share_ewm5", "div_gl_pkg_vs_snap"]
SNAP_PKG_FEATS = SNAP_ROLE_FEATS + [
    "team_motion_proxy_prior", "team_no_huddle_prior", "team_shotgun_prior",
    "team_uc_prior", "team_i10_heavy_prior", "team_i10_goal_pkg_prior",
    "team_i10_play_rate_prior", "team_part_motion_prior",
    "team_part_nohuddle_prior"]
CREATIVE_FEATS = [
    "ix_motion_x_i10touch", "ix_nohuddle_x_glpkg", "ix_heavy_x_i10snap",
    "ix_uc_x_i5carry", "ix_implied_x_divi10", "ix_opptd_x_i10touch",
    "ix_rb_x_divi10", "ix_snapdiv_x_glpkg", "t2735u_gl_vulture_score",
    "t2735u_pkg_specialist", "t2735u_div_rank_product",
    "t2735u_motion_role_int", "t2735u_opp_rz_x_glpkg", "t2735u_td_vs_role"]
VARIANTS = {
    "CORE": CORE_FEATS,
    "I10_TOUCH": CORE_FEATS + I10_TOUCH_FEATS,
    "SNAP_ROLE": CORE_FEATS + I10_TOUCH_FEATS + SNAP_ROLE_FEATS,
    "MOTION_PKG": CORE_FEATS + I10_TOUCH_FEATS + SNAP_PKG_FEATS,
    "FULL": CORE_FEATS + I10_TOUCH_FEATS + SNAP_PKG_FEATS + CREATIVE_FEATS,
}
for _k in VARIANTS:
    VARIANTS[_k] = list(dict.fromkeys(VARIANTS[_k]))
UNI_FEATS = list(dict.fromkeys(I10_TOUCH_FEATS + SNAP_PKG_FEATS + CREATIVE_FEATS))


def base_probs(train, test, k=100.0):
    ytr = train["y"].to_numpy(float)
    overall = float(np.mean(ytr)) if len(ytr) else 0.18
    rates = {}
    for pos in SKILL_POS:
        sub = train[train["position"] == pos]
        if len(sub) > 0:
            rates[pos] = float((sub["y"].sum() + k * overall) / (len(sub) + k))
        else:
            rates[pos] = overall
    return test["position"].map(rates).fillna(overall).to_numpy(float), overall


def fit_predict_logit(train, test, cols, C=0.1):
    Xtr = train.reindex(columns=cols).apply(pd.to_numeric, errors="coerce")
    Xtr = Xtr.replace([np.inf, -np.inf], np.nan).to_numpy(float)
    Xte = test.reindex(columns=cols).apply(pd.to_numeric, errors="coerce")
    Xte = Xte.replace([np.inf, -np.inf], np.nan).to_numpy(float)
    if Xtr.shape[1] == 0 or len(train) < 50:
        return np.full(len(test), float(train["y"].mean()))
    with np.errstate(all="ignore"):
        col_ok = np.any(np.isfinite(Xtr), axis=0)
        keep = np.where(col_ok)[0]
        if len(keep) == 0:
            return np.full(len(test), float(train["y"].mean()))
        med = np.nanmedian(Xtr[:, keep], axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        Xtk = np.where(np.isnan(Xtr[:, keep]), med, Xtr[:, keep])
        Xek = np.where(np.isnan(Xte[:, keep]), med, Xte[:, keep])
        mu = Xtk.mean(axis=0)
        sd = Xtk.std(axis=0)
        sd = np.where(sd > 1e-12, sd, 1.0)
        keep2 = sd > 1e-12
        if keep2.sum() == 0:
            return np.full(len(test), float(train["y"].mean()))
        Ztr = np.clip((Xtk[:, keep2] - mu[keep2]) / sd[keep2], -8.0, 8.0)
        Zte = np.clip((Xek[:, keep2] - mu[keep2]) / sd[keep2], -8.0, 8.0)
        lr = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
        lr.fit(Ztr, train["y"].to_numpy(float))
        return lr.predict_proba(Zte)[:, 1]


def ll_rows(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def eval_fold(te, p_model, p_base, seed_offset=0):
    y = te["y"].to_numpy(float)
    p_model = np.clip(np.asarray(p_model, float), 1e-6, 1.0 - 1e-6)
    p_base = np.clip(np.asarray(p_base, float), 1e-6, 1.0 - 1e-6)
    bm, bb = brier(p_model, y), brier(p_base, y)
    lm, lb = logloss(p_model, y), logloss(p_base, y)
    db_rows = (y - p_base) ** 2 - (y - p_model) ** 2
    dl_rows = ll_rows(p_base, y) - ll_rows(p_model, y)
    gid = te["game_id"].astype(str).to_numpy()
    date = te["slate_date"].astype(str).to_numpy()
    bg_p, bg_ci, bg_pv = boot_mean_delta(db_rows, gid, seed=SEED + seed_offset)
    bd_p, bd_ci, bd_pv = boot_mean_delta(db_rows, date, seed=SEED + seed_offset + 1)
    lg_p, lg_ci, lg_pv = boot_mean_delta(dl_rows, gid, seed=SEED + seed_offset + 2)
    ld_p, ld_ci, ld_pv = boot_mean_delta(dl_rows, date, seed=SEED + seed_offset + 3)
    return dict(
        n=int(len(te)), n_games=int(te["game_id"].nunique()),
        n_dates=int(te["slate_date"].nunique()),
        hit_rate=float(np.mean(y)), base_rate=float(np.mean(p_base)),
        brier_model=float(bm), brier_base=float(bb),
        logloss_model=float(lm), logloss_base=float(lb),
        ece_model=ece_10bin(p_model, y),
        delta_brier_vs_base=float(bb - bm),
        delta_brier_vs_base_ci_gid=bg_ci, p_delta_brier_vs_base_gid=bg_pv,
        delta_brier_vs_base_ci_date=bd_ci, p_delta_brier_vs_base_date=bd_pv,
        delta_logloss_vs_base=float(lb - lm),
        delta_logloss_vs_base_ci_gid=lg_ci, p_delta_logloss_vs_base_gid=lg_pv,
        delta_logloss_vs_base_ci_date=ld_ci, p_delta_logloss_vs_base_date=ld_pv,
        brier_vs_b1_market_close=None, logloss_vs_b1_market_close=None,
        brier_vs_kalshi_mid=None, logloss_vs_kalshi_mid=None,
        market_baseline_available=False)


def get_fold(panel, tr_seasons, te_season):
    tr = panel[panel["season"].isin(tr_seasons)].copy()
    te = panel[(panel["season"] == te_season) & (panel["prior_games"] >= 1)].copy()
    overlap = len(set(tr["game_id"]) & set(te["game_id"]))
    return tr, te, overlap


def run_variant_fold(panel, variant, cols, tr_seasons, te_season, seed_off):
    tr, te, overlap = get_fold(panel, tr_seasons, te_season)
    if len(tr) < 100 or len(te) < 50:
        return None, overlap, None
    p_model = fit_predict_logit(tr, te, cols, C=0.1)
    p_base, overall = base_probs(tr, te)
    m = eval_fold(te, p_model, p_base, seed_offset=seed_off)
    m["train_n"] = int(len(tr))
    m["train_seasons"] = list(tr_seasons)
    m["test_season"] = int(te_season)
    m["gid_overlap"] = int(overlap)
    m["leak_check_pass"] = bool(overlap == 0 and
                                tr["gameday"].max() < te["gameday"].min())
    m["variant"] = variant
    m["n_features_used"] = int(len(cols))
    return m, overlap, (te, p_model, p_base)


def univariate_test(panel, feat, tr_seasons, te_season, seed_off, fold_name):
    tr, te, overlap = get_fold(panel, tr_seasons, te_season)
    if len(tr) < 100 or len(te) < 50:
        return None
    x_tr = pd.to_numeric(tr[feat], errors="coerce").replace([np.inf, -np.inf], np.nan)
    x_te = pd.to_numeric(te[feat], errors="coerce").replace([np.inf, -np.inf], np.nan)
    if x_tr.notna().sum() < 50 or x_te.notna().sum() < 20:
        return None
    med = float(x_tr.median())
    x_tr = x_tr.fillna(med)
    x_te = x_te.fillna(med)
    mu, sd = float(x_tr.mean()), float(x_tr.std())
    if sd <= 1e-12:
        return None
    lr = LogisticRegression(C=1.0, max_iter=500, solver="lbfgs")
    lr.fit(((x_tr.to_numpy(float) - mu) / sd).reshape(-1, 1),
           tr["y"].to_numpy(float))
    p_model = lr.predict_proba(((x_te.to_numpy(float) - mu) / sd).reshape(-1, 1))[:, 1]
    p_base, _ = base_probs(tr, te)
    y = te["y"].to_numpy(float)
    db = brier(p_base, y) - brier(p_model, y)
    dl = logloss(p_base, y) - logloss(p_model, y)
    return dict(
        feature=feat, fold=fold_name, n=int(len(te)),
        n_games=int(te["game_id"].nunique()),
        coef=float(lr.coef_[0, 0]),
        delta_brier_vs_base=float(db), delta_logloss_vs_base=float(dl),
        db_rows_gid=((y - p_base) ** 2 - (y - np.clip(p_model, 1e-6, 1 - 1e-6)) ** 2),
        dl_rows_gid=(ll_rows(p_base, y) - ll_rows(p_model, y)),
        te_gid=te["game_id"].astype(str).to_numpy(),
        te_date=te["slate_date"].astype(str).to_numpy())


# ---------------------------------------------------------------------------
# 7. Coverage / guardrail checks
# ---------------------------------------------------------------------------
def check_odds_hist():
    out = {"available": False, "atttd_rows": 0, "translated_main_fair_used": 0}
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        cur = con.cursor()
        cur.execute("SELECT market, COUNT(*) FROM prop_lines WHERE sport='americanfootball_nfl' GROUP BY 1")
        nfl_m = {str(a): int(b) for a, b in cur.fetchall()}
        cur.execute("SELECT COUNT(*) FROM prop_lines WHERE lower(market) LIKE '%touchdown%' OR lower(market) LIKE '%anytime%' OR lower(market) LIKE '%_td%'")
        td_rows = int(cur.fetchone()[0])
        con.close()
        out.update(nfl_markets=nfl_m, atttd_rows=td_rows,
                   available=bool(td_rows > 0))
    except Exception as e:
        out["error"] = str(e)
    try:
        con = duckdb.connect()
        r = con.execute(
            "SELECT COUNT(*) FROM '" + str(PARLAY_LEGS) + "' WHERE lower(market) LIKE '%touchdown%' OR lower(market) LIKE '%anytime%'").fetchone()
        out["fs_parlay_legs_atttd_rows"] = int(r[0])
        r2 = con.execute(
            "SELECT COUNT(*) FROM '" + str(PARLAY_LEGS) + "' WHERE upper(sport)='NFL'").fetchone()
        out["fs_parlay_legs_nfl_rows"] = int(r2[0])
        if "translated_main_fair" in [c[0] for c in con.execute(
                "DESCRIBE SELECT * FROM '" + str(PARLAY_LEGS) + "'").fetchall()]:
            out["fs_parlay_translated_main_fair_col_present"] = True
        con.close()
    except Exception as e:
        out["fs_parlay_error"] = str(e)
    out["b1_market_close_available"] = bool(out["available"])
    return out


def check_f3_coverage():
    out = {}
    try:
        con = duckdb.connect()
        q = """
        WITH s AS (
          SELECT ticker, side, sport, series, pregame,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_d
          FROM read_parquet(?)
        )
        SELECT COUNT(DISTINCT et_d) AS n_et_dates,
               COUNT(DISTINCT ticker) AS n_tickers,
               COUNT(DISTINCT (ticker || '|' || side)) AS n_leg_sides,
               MIN(et_d) AS min_et, MAX(et_d) AS max_et
        FROM s WHERE pregame = TRUE
        """
        r = con.execute(q, [QUOTE_LOG_GLOB]).fetchdf().iloc[0]
        q2 = """
        SELECT COUNT(*) AS n_rows, COUNT(DISTINCT ticker) AS n_tickers
        FROM read_parquet(?) WHERE pregame = TRUE AND upper(series) LIKE '%NFL%'
        """
        rn = con.execute(q2, [QUOTE_LOG_GLOB]).fetchdf().iloc[0]
        qt = """
        SELECT COUNT(*) AS n_rows, COUNT(DISTINCT ticker) AS n_tickers
        FROM read_parquet(?) WHERE upper(series)='KXNFLTD' OR upper(ticker) LIKE 'KXNFLTD%'
        """
        rt = con.execute(qt, [QUOTE_LOG_GLOB]).fetchdf().iloc[0]
        qs = """
        SELECT series, COUNT(*) AS n FROM read_parquet(?)
        WHERE upper(series) LIKE '%NFL%' GROUP BY 1
        """
        ser = con.execute(qs, [QUOTE_LOG_GLOB]).fetchdf().to_dict("records")
        con.close()
        out["quote_time_log"] = dict(
            n_et_dates=int(r["n_et_dates"]), n_tickers=int(r["n_tickers"]),
            n_leg_sides=int(r["n_leg_sides"]),
            min_et=str(r["min_et"]), max_et=str(r["max_et"]),
            nfl_rows=int(rn["n_rows"]), nfl_tickers=int(rn["n_tickers"]),
            nfl_series={str(x["series"]): int(x["n"]) for x in ser},
            kxnfltd_rows=int(rt["n_rows"]), kxnfltd_tickers=int(rt["n_tickers"]),
            et_join="America/New_York from game_start_utc timestamptz",
            gate_15_dates_23k_legs=bool(int(r["n_et_dates"]) >= 15 and
                                        int(r["n_leg_sides"]) >= 23000))
    except Exception as e:
        out["quote_time_log"] = {"error": str(e)}
    try:
        rows = 0
        tickers = set()
        nfl_rows = 0
        nfltd_rows = 0
        for line in open(RESULTS_JSONL):
            try:
                r = json.loads(line)
            except Exception:
                continue
            rows += 1
            t = str(r.get("ticker", ""))
            tickers.add(t)
            if t.startswith("KXNFL"):
                nfl_rows += 1
            if t.startswith("KXNFLTD"):
                nfltd_rows += 1
        out["results_jsonl"] = dict(
            n_rows=int(rows), n_tickers=int(len(tickers)),
            nfl_rows=int(nfl_rows), kxnfltd_rows=int(nfltd_rows),
            gate_15_dates_23k_legs=bool(len(tickers) >= 23000))
    except Exception as e:
        out["results_jsonl"] = {"error": str(e)}
    out["global_f3_coverage_gate"] = bool(
        out.get("quote_time_log", {}).get("gate_15_dates_23k_legs", False) and
        out.get("results_jsonl", {}).get("n_rows", 0) >= 23000)
    out["nfl_kxnfltd_recorder_present"] = bool(
        out.get("quote_time_log", {}).get("kxnfltd_rows", 0) > 0 or
        out.get("results_jsonl", {}).get("kxnfltd_rows", 0) > 0)
    return out


def check_maker_sim():
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet", "nfl_rows": 0}
    try:
        mod = load_module("maker_fill_simulator", MAKER_SIM)
        sdf = mod.standardize_shadow_cache(str(SHADOW_SIM))
        out["rows_total"] = int(len(sdf))
        out["n_dates"] = int(sdf["slate_date"].nunique())
        out["dates"] = sorted(sdf["slate_date"].astype(str).unique().tolist())
        out["sport_counts"] = {str(k): int(v) for k, v in sdf["sport"].value_counts().items()}
        nfl = sdf[sdf["sport"].astype(str).str.upper() == "NFL"]
        nfltd = sdf[sdf["series"].astype(str).str.upper() == "KXNFLTD"]
        out["nfl_rows"] = int(len(nfl))
        out["kxnfltd_rows"] = int(len(nfltd))
        out["available"] = bool(len(nfl) > 0 and len(nfltd) > 0)
        out["note"] = ("shadow_sim contains no NFL/KXNFLTD rows (NBA/NCAAB/NHL only); "
                       "fill-conditional maker sim and |Delta_AS| are not estimable. "
                       "No maker ROI claim is made.")
    except Exception as e:
        out["error"] = str(e)
    return out


def check_real_ask_supplementary(panel):
    out = {"source": str(REAL_ASK_TD), "n_rows": 0, "certifying_f3": False,
           "note": "small in-project real Kalshi ATTD ask sample (2 ET slate dates, 2026-11-01..02); non-certifying diagnostic"}
    try:
        legs = json.load(open(REAL_ASK_TD))
        rows = []
        for x in legs:
            ask = float(x.get("ask"))
            start = pd.to_datetime(x.get("start_utc"), utc=True, errors="coerce")
            et_date = start.tz_convert("America/New_York").strftime("%Y-%m-%d") if pd.notna(start) else None
            team = tns(str(x.get("team", "")))
            n = norm_name(x.get("player", ""))
            sub = panel[(panel["season"] == 2026) & (panel["slate_date"] == et_date) &
                        (panel["team"] == team) & (panel["n"] == n)]
            if len(sub) == 0:
                y = None
            else:
                y = float(sub["y"].max())
            fee = float(ceil_fee_1c(ask)) if np.isfinite(ask) else None
            rows.append(dict(ticker=x.get("ticker"), player=x.get("player"),
                             team=team, slate_date=et_date, ask=ask, fee=fee,
                             y=y, matched=bool(y is not None)))
        df = pd.DataFrame(rows)
        matched = df[df["matched"]].copy()
        out["n_rows"] = int(len(df))
        out["n_matched"] = int(len(matched))
        out["n_dnp_unmatched"] = int((~df["matched"]).sum())
        out["n_dates"] = int(matched["slate_date"].nunique())
        if len(matched):
            allin = matched["ask"] + matched["fee"]
            matched["roi_post_fee"] = (matched["y"] - allin) / allin
            matched["edge"] = matched["y"] - allin
            out["n"] = int(len(matched))
            out["hit_rate"] = float(matched["y"].mean())
            out["mean_ask"] = float(matched["ask"].mean())
            out["mean_fee"] = float(matched["fee"].mean())
            out["mean_edge"] = float(matched["edge"].mean())
            out["roi_post_fee"] = float((matched["y"] - allin).sum() / allin.sum())
            out["band_35_70_n"] = int(matched["ask"].between(0.35, 0.70).sum())
            out["slate_dates"] = sorted(matched["slate_date"].unique().tolist())
            out["rows"] = rows
    except Exception as e:
        out["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# 8. Frozen evaluator + blind recompute (calibration audit only)
# ---------------------------------------------------------------------------
def run_frozen_eval(te, p_model, p_base, variant="F2_FULL_CALIB_ONLY"):
    fsum = dict(preds_rows=0, variant=variant,
                note=("p_market column is fold-train position-shrunk base-rate baseline "
                      "(NOT a tradeable price; B1_market_close/Kalshi mid unavailable "
                      "for NFL ATTD). ROI fields are NOT claimable; only calibration "
                      "(n, hit_rate, brier_model, log_loss) is verified."))
    blind = None
    try:
        pdf = pd.DataFrame({
            "outcome": te["y"].astype(int).to_numpy(),
            "p_market": np.clip(p_base, 0.01, 0.99),
            "p_model": np.clip(p_model, 0.005, 0.995),
            "date": te["slate_date"].astype(str).to_numpy(),
            "gid": te["game_id"].astype(str).to_numpy(),
            "fee_type": "taker",
            "split": "F2_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", "FBQ593", "--variant-id", variant,
               "--family", "fbq593_nfl_attd", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log",
               "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if TMP_EVAL.exists():
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "brier_model", "brier_market",
                    "log_loss", "ece_10bin"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons",
                          "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    return fsum, blind


# ---------------------------------------------------------------------------
# 9. Main
# ---------------------------------------------------------------------------
tf_global = None


def main():
    global tf_global
    out_json = safe_artifact_path(OUT_JSON)
    out_md = safe_artifact_path(OUT_MD)
    meta = {"study": "FBQ-593", "generated_utc": datetime.now(timezone.utc).isoformat(),
            "seed": SEED, "B_BOOT": B_BOOT, "script": str(Path(__file__).name)}

    log("loading games / schedule context ...")
    tf = load_games()
    tf_global = tf.copy()
    log("loading weekly stats + snap counts ...")
    panel = load_weekly_snaps()
    panel, tm = attach_game_context(panel, tf)
    rows_by_season = {str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()}
    attd_by_season = {str(k): float(v) for k, v in
                      panel.groupby("season")["y"].mean().sort_index().items()}

    log("loading PBP 2023-2026 features ...")
    pbp_counts, pbp_team, pbp_cov = load_pbp_features()
    # ensure team_i5_rushes denominator exists (computed in load_pbp_features)
    if len(pbp_team) and "team_i5_rushes" not in pbp_team.columns and len(pbp_counts):
        i5 = pbp_counts.groupby(["game_id", "team"], as_index=False)["i5_rush"].sum()
        i5 = i5.rename(columns={"i5_rush": "team_i5_rushes"})
        pbp_team = pbp_team.merge(i5, on=["game_id", "team"], how="left")
    log("loading PBP participation 2023-2025 features ...")
    part_player, part_team, part_cov = load_participation_features()
    log("assembling causal lagged feature panel ...")
    panel, tg = assemble_features(panel, tm, pbp_counts, pbp_team, part_player, part_team)

    # feature coverage by season
    key_feats = ["i10_touch_share_ewm5", "i10_snap_share_ewm5",
                 "div_i10_touch_vs_yardage", "div_i10_snap_vs_yardage",
                 "gl_package_rate_ewm5", "team_motion_proxy_prior",
                 "team_shotgun_prior", "team_i10_heavy_prior"]
    feat_cov = {}
    for season in sorted(panel["season"].unique()):
        sub = panel[panel["season"] == season]
        feat_cov[str(season)] = {c: float(sub[c].notna().mean()) for c in key_feats}

    nov_excl_rows = int(NOV_EXCL_ROWS) + int(panel["slate_date"].isin(NOV_EXCL).sum())
    log(f"final panel rows={len(panel)} seasons={rows_by_season} "
        f"nov28-29_excluded_rows={nov_excl_rows} "
        f"feature_i10_touch_cov_2024={fmt(feat_cov.get('2024', {}).get('i10_touch_share_ewm5'), 3)} "
        f"snap_cov_2024={fmt(feat_cov.get('2024', {}).get('i10_snap_share_ewm5'), 3)}")

    # coverage and guardrails
    odds = check_odds_hist()
    f3cov = check_f3_coverage()
    maker = check_maker_sim()
    realask = check_real_ask_supplementary(panel)

    # ---- walk-forward evaluation ----
    log("running F1/F2 (+2026 supplementary) variant walk-forward ...")
    fold_defs = {
        "F1": ([2023], 2024),
        "F2": ([2023, 2024], 2025),
        "SUPP_2026": ([2023, 2024, 2025], 2026),
    }
    main_results = {}
    pred_cache = {}
    seed_i = 0
    for fname, (trs, tes) in fold_defs.items():
        main_results[fname] = {}
        for vname, cols in VARIANTS.items():
            seed_i += 10
            m, ov, extra = run_variant_fold(panel, vname, cols, trs, tes, seed_i)
            if m is None:
                main_results[fname][vname] = {"error": "insufficient rows", "gid_overlap": ov}
                continue
            main_results[fname][vname] = m
            if extra is not None:
                pred_cache[(fname, vname)] = (extra[0], extra[1], extra[2])
    log(f"F1 CORE/FULL dBrier={fmt(main_results['F1']['CORE'].get('delta_brier_vs_base'))}/"
        f"{fmt(main_results['F1']['FULL'].get('delta_brier_vs_base'))}; "
        f"F2 CORE/FULL={fmt(main_results['F2']['CORE'].get('delta_brier_vs_base'))}/"
        f"{fmt(main_results['F2']['FULL'].get('delta_brier_vs_base'))}")

    log("running multi-season chronological expanding WF (CORE, 2020->2021..2024->2025) ...")
    core_expanding = {}
    exp_folds = [
        ("WF2021", [2020], 2021), ("WF2022", [2020, 2021], 2022),
        ("WF2023", [2020, 2021, 2022], 2023),
        ("WF2024", [2020, 2021, 2022, 2023], 2024),
        ("WF2025", [2020, 2021, 2022, 2023, 2024], 2025),
        ("WF2026", [2020, 2021, 2022, 2023, 2024, 2025], 2026),
    ]
    for fname, trs, tes in exp_folds:
        seed_i += 10
        m, ov, _ = run_variant_fold(panel, "CORE", VARIANTS["CORE"], trs, tes, seed_i)
        if m is not None:
            core_expanding[fname] = m
    log(f"expanding CORE folds={len(core_expanding)}")

    # formal cells: main variant cells + creative univariate cells
    formal_cells = []

    def add_cell(cell_id, family, fold, variant, metric, cluster, point, ci, p, n, n_games):
        formal_cells.append(dict(
            cell_id=cell_id, family=family, fold=fold, variant=variant,
            metric=metric, cluster=cluster, point=float(point) if point is not None else None,
            ci95=ci, p_value=float(p) if p is not None else None,
            n=int(n), n_games=int(n_games)))

    for fname in ("F1", "F2"):
        for vname in VARIANTS:
            m = main_results.get(fname, {}).get(vname, {})
            if "error" in m or "delta_brier_vs_base" not in m:
                continue
            for metric, pref in (("brier", "delta_brier_vs_base"),
                                 ("logloss", "delta_logloss_vs_base")):
                add_cell(f"MAIN|{fname}|{vname}|{metric}|gid", "main_variants",
                         fname, vname, metric, "gid", m.get(pref),
                         m.get(pref + "_ci_gid"), m.get("p_" + pref + "_gid"),
                         m.get("n"), m.get("n_games"))
                add_cell(f"MAIN|{fname}|{vname}|{metric}|date", "main_variants",
                         fname, vname, metric, "date", m.get(pref),
                         m.get(pref + "_ci_date"), m.get("p_" + pref + "_date"),
                         m.get("n"), m.get("n_games"))

    log(f"running {len(UNI_FEATS)} creative t2735u univariate WF tests ...")
    uni_results = []
    for j, feat in enumerate(UNI_FEATS):
        for fname, trs, tes in (("F1", [2023], 2024), ("F2", [2023, 2024], 2025)):
            u = univariate_test(panel, feat, trs, tes, seed_i + j * 7, fname)
            if u is None:
                continue
            for metric, rows_key in (("brier", "db_rows_gid"), ("logloss", "dl_rows_gid")):
                for cluster, cl_key in (("gid", "te_gid"), ("date", "te_date")):
                    point, ci, pv = boot_mean_delta(
                        u[rows_key], u[cl_key], seed=SEED + j * 13 + (0 if metric == "brier" else 1000))
                    cell_id = f"UNI|{fname}|{feat}|{metric}|{cluster}"
                    add_cell(cell_id, "creative_t2735u", fname, feat, metric, cluster,
                             point, ci, pv, u["n"], u["n_games"])
                    uni_results.append(dict(
                        cell_id=cell_id, feature=feat, fold=fname, metric=metric,
                        cluster=cluster, point=float(point) if point is not None else None,
                        ci95=ci, p_value=float(pv) if pv is not None else None,
                        n=u["n"], coef=u["coef"]))

    # multiplicity across all formal cells
    pvals = np.array([c["p_value"] if c["p_value"] is not None else np.nan
                      for c in formal_cells], float)
    qbh = bh_adjust(pvals)
    pholm = holm_adjust(pvals)
    for i, c in enumerate(formal_cells):
        c["q_bh"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        c["p_holm"] = float(pholm[i]) if np.isfinite(pholm[i]) else None
    n_q05 = int(np.nansum(qbh <= 0.05))
    n_holm05 = int(np.nansum(pholm <= 0.05))
    # best cells
    non_null = [c for c in formal_cells if c["point"] is not None]
    best_main = max([c for c in non_null if c["family"] == "main_variants"],
                    key=lambda c: c["point"], default=None)
    best_uni = max([c for c in non_null if c["family"] == "creative_t2735u"],
                   key=lambda c: c["point"], default=None)
    log(f"formal cells={len(formal_cells)} BH<=0.05={n_q05} Holm<=0.05={n_holm05}")

    # frozen evaluator + blind recompute on F2 FULL calibration audit
    te_f2 = pred_cache.get(("F2", "FULL"))
    frozen_sum, blind_sum = None, None
    if te_f2 is not None:
        log("running frozen_evaluator + blind_recompute (F2 FULL calibration audit) ...")
        frozen_sum, blind_sum = run_frozen_eval(te_f2[0], te_f2[1], te_f2[2],
                                                variant="F2_FULL_CALIB_ONLY")
    else:
        frozen_sum = {"error": "F2 FULL predictions unavailable"}

    # ---- gate / verdict ----
    hist_b1_available = bool(odds.get("b1_market_close_available", False))
    f3_15_et_dates = bool(f3cov.get("quote_time_log", {}).get(
        "gate_15_dates_23k_legs", False) and
        f3cov.get("nfl_kxnfltd_recorder_present", False) and
        realask.get("n_dates", 0) >= 15)
    f1_b1 = bool(hist_b1_available and False)
    f2_b1 = bool(hist_b1_available and False)
    f1_f2_beats_b1_both = bool(hist_b1_available and f1_b1 and f2_b1)
    f3_positive_roi_cert = False
    edge_pass = bool(f1_f2_beats_b1_both and f3_15_et_dates and f3_positive_roi_cert)
    deployable = bool(f1_f2_beats_b1_both and
                      (f3_15_et_dates or maker.get("available", False)))
    verdict = "EDGE" if edge_pass else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    gate = dict(
        edge=edge_pass, deployable_fix=deployable,
        f1_beats_b1_market_close=f1_b1, f2_beats_b1_market_close=f2_b1,
        f1_f2_beats_b1_market_close_and_kalshi_mid_both=f1_f2_beats_b1_both,
        hist_b1_market_close_available=hist_b1_available,
        f3_15_et_dates_real_kalshi_atttd=f3_15_et_dates,
        f3_positive_net_fee_roi_cert=f3_positive_roi_cert,
        maker_fill_conditional_as_available=bool(maker.get("available", False)),
        requirements=dict(f1_beats_b1=f1_b1, f2_beats_b1=f2_b1,
                          f3_15_et_dates=f3_15_et_dates,
                          f3_positive_net_fee_roi_ci_bh=f3_positive_roi_cert),
        blindspots_pass178_rule=("0/4 vs Kalshi mid / B1_market_close unavailable -> NO EDGE"))

    results = {
        "meta": meta,
        "verdict": verdict,
        "gate": gate,
        "coverage": {
            "panel_rows_total": int(len(panel)),
            "panel_rows_by_season": rows_by_season,
            "attd_rate_by_season": attd_by_season,
            "snap_match_rate_weekly": float(panel.loc[panel["is_snap_only"] == 0, "snap_pct"].notna().mean())
            if "is_snap_only" in panel.columns else None,
            "nov28_29_excluded_rows": nov_excl_rows,
            "pbp_coverage": pbp_cov,
            "participation_coverage": part_cov,
            "et_slate_date_rule": ("gameday from nflverse schedule (ET local game date); "
                                   "no raw UTC timestamp slicing; F3 uses "
                                   "America/New_York from game_start_utc timestamptz"),
            "feature_coverage_by_season": feat_cov,
        },
        "odds_hist": odds,
        "f3_coverage": f3cov,
        "real_ask_supplementary": realask,
        "maker_sim": maker,
        "features": {
            "core": CORE_FEATS, "i10_touch": I10_TOUCH_FEATS,
            "snap_role": SNAP_ROLE_FEATS, "snap_pkg": SNAP_PKG_FEATS,
            "creative_t2735u": CREATIVE_FEATS,
            "variants": {k: len(v) for k, v in VARIANTS.items()},
        },
        "folds": {
            "F1": {"train": [2023], "test": [2024]},
            "F2": {"train": [2023, 2024], "test": [2025]},
            "SUPP_2026": {"train": [2023, 2024, 2025], "test": [2026],
                          "note": "partial 2026 season, not 15+ ET-date F3"},
            "expanding_core": {k: {"train": v, "test": None}
                               for k, v in [("WF2021", [2020]), ("WF2022", [2020, 2021]),
                                            ("WF2023", [2020, 2021, 2022]),
                                            ("WF2024", [2020, 2021, 2022, 2023]),
                                            ("WF2025", [2020, 2021, 2022, 2023, 2024]),
                                            ("WF2026", [2020, 2021, 2022, 2023, 2024, 2025])]},
        },
        "results": {
            "main_folds": main_results,
            "expanding_core": core_expanding,
        },
        "formal_cells": {
            "n_cells": len(formal_cells),
            "n_bh_q_le_005": n_q05,
            "n_holm_le_005": n_holm05,
            "best_main_cell": best_main,
            "best_creative_cell": best_uni,
            "top_cells": sorted(non_null, key=lambda c: -(c["point"] if c["point"] is not None else -9))[:20],
            "cells": formal_cells,
        },
        "frozen_evaluator": frozen_sum,
        "blind_recompute": blind_sum,
        "diagnosis": (
            "No historical real-vig ATTD market exists (odds_hist.db NFL markets only "
            "reception_yds/receptions/rush_yds; touchdown rows=0; fs_parlay_legs touchdown "
            "rows=0), so B1_market_close is unavailable on F1/F2; KXNFLTD is absent from "
            "quote_time_log and results.jsonl (0 rows; NFL series only GAME/SPREAD/TOTAL), "
            "and the only in-project real Kalshi ATTD asks are 11 legs over 2 ET slate dates "
            "(2026-11-01..02), not 15+ ET slate dates. shadow_sim has 0 NFL rows, so maker "
            "fill-conditional simulation is not estimable. Mandatory B1/Kalshi-mid and "
            "F3 15+ date gates therefore fail; calibration vs base rate is reported only "
            "as a non-certifying research observation."),
        "artifacts": {"script": str(Path(__file__).name), "report": out_md.name,
                      "metrics": out_json.name},
    }

    write_json(out_json, results)

    # ---- markdown report ----
    md = []
    md.append("# FBQ-593: NFL ATTD Custom Stat: Inside-10 Snap-Share vs Touch-Share Divergence, Pre-Snap Alignment/Motion Proxy & Goal-Line Package Specialists (35-70c)\n")
    md.append("Research only. Zero live wiring. Read-only inputs only. Local Python/NumPy/DuckDB compute.")
    md.append(f"Generated: {meta['generated_utc']}\n")
    md.append(f"**Verdict: {verdict}** (EDGE={edge_pass}, DEPLOYABLE_FIX={deployable})\n")
    md.append("## 1. Pass/Fail Gate\n")
    md.append("| Gate | Result | Evidence |")
    md.append("|---|---|---|")
    md.append(f"| Beats `B1_market_close` & Kalshi mid on F1 & F2 OOS Brier/log-loss | **False** | B1/ATTD market unavailable (odds_hist TD rows={odds.get('atttd_rows', 0)}; fs_parlay_legs TD rows={odds.get('fs_parlay_legs_atttd_rows', 'n/a')}); zero `translated_main_fair` used |")
    md.append(f"| Positive net-of-fee real-ask ROI on 15+ ET-date Dec-2026 F3 | **False** | KXNFLTD quote_time_log rows={f3cov.get('quote_time_log', {}).get('kxnfltd_rows', 'n/a')}, results.jsonl KXNFLTD rows={f3cov.get('results_jsonl', {}).get('kxnfltd_rows', 'n/a')}; only small in-project real-ask sample (n={realask.get('n_rows', 0)}, dates={realask.get('n_dates', 'n/a')}) |")
    md.append(f"| Fill-conditional maker AS / ROI | **Not eligible** | shadow_sim rows={maker.get('rows_total', 'n/a')}, NFL rows={maker.get('nfl_rows', 0)}, KXNFLTD rows={maker.get('kxnfltd_rows', 0)} |")
    md.append(f"| **Final verdict** | **{verdict}** | formal cells={len(formal_cells)}, BH q<=0.05={n_q05}, Holm<=0.05={n_holm05} |\n")

    md.append("## 2. Coverage & CoS-064 Guardrails\n")
    q = f3cov.get("quote_time_log", {})
    rj = f3cov.get("results_jsonl", {})
    md.append(f"- Global Dec-2026 F3 coverage: quote_time_log pregame leg-sides={q.get('n_leg_sides')} over {q.get('n_et_dates')} ET dates ({q.get('min_et')}..{q.get('max_et')}); results.jsonl rows={rj.get('n_rows')} tickers={rj.get('n_tickers')}; global gate(15+ dates, 23k+ legs)={f3cov.get('global_f3_coverage_gate')}; Nov 28-29 excluded rows={nov_excl_rows}; ET date joins via America/New_York from UTC timestamps.")
    md.append(f"- NFL KXNFLTD recorder coverage: quote_time_log KXNFLTD rows={q.get('kxnfltd_rows')}; NFL series={q.get('nfl_series')}; results.jsonl NFL rows={rj.get('nfl_rows')} / KXNFLTD={rj.get('kxnfltd_rows')}; recorder_present={f3cov.get('nfl_kxnfltd_recorder_present')}; **15+ ET-date NFL ATTD F3 gate={f3_15_et_dates}**.")
    md.append(f"- Real-vig ATTD market check: odds_hist.db NFL markets={odds.get('nfl_markets')}; ATTD/touchdown rows={odds.get('atttd_rows')}; fs_parlay_legs NFL rows={odds.get('fs_parlay_legs_nfl_rows')} / touchdown rows={odds.get('fs_parlay_legs_atttd_rows')}; B1_market_close available={hist_b1_available}; translated_main_fair rows used=0.")
    md.append(f"- Panel rows={len(panel)} by season={rows_by_season}; ATTD rate by season={attd_by_season}; snap match weekly={fmt(results['coverage']['snap_match_rate_weekly'], 3)}.")
    md.append(f"- PBP seasons={sorted(pbp_cov.keys())}; participation seasons={sorted(part_cov.keys())} (2026 participation parquet absent, so 2026 uses lagged prior 2023-25 participation history only).")
    md.append(f"- Explicit play-description motion/shift tags are rare (PBP motion_desc_rate 2023={fmt(pbp_cov.get('2023', {}).get('motion_desc_rate'), 4)}); pre-snap features are therefore primarily formation/personnel/box alignment and no-huddle proxies (reported transparently).\n")

    md.append("## 3. Features (strictly lagged, shift(1) EWM prior games only)\n")
    md.append(f"- CORE ({len(CORE_FEATS)}): full-field usage/yardage/target shares, snap %, team/opponent TD priors, pregame spread/total/implied total, position dummies.")
    md.append(f"- I10_TOUCH ({len(I10_TOUCH_FEATS)}): inside-10 carry/target shares, inside-5 carry share, end-zone target share, divergence vs full-field yardage/touch share.")
    md.append(f"- SNAP_ROLE/PKG ({len(SNAP_PKG_FEATS)}): inside-10 snap share vs full-field snaps, goal-line package rate (heavy personnel / under center), pre-snap shotgun/UC/pistol/no-huddle/motion proxies.")
    md.append(f"- CREATIVE t2735u ({len(CREATIVE_FEATS)}): {', '.join(CREATIVE_FEATS)}.")
    md.append(f"- Variants: {results['features']['variants']}.\n")
    md.append("Feature non-null coverage by season (selected):\n")
    md.append("| Feature | 2023 | 2024 | 2025 | 2026 |")
    md.append("|---|---|---|---|---|")
    for c in key_feats:
        md.append("| %s | %s | %s | %s | %s |" % (
            c, fmt(feat_cov.get("2023", {}).get(c), 2), fmt(feat_cov.get("2024", {}).get(c), 2),
            fmt(feat_cov.get("2025", {}).get(c), 2), fmt(feat_cov.get("2026", {}).get(c), 2)))

    md.append("\n## 4. F1/F2 Walk-Forward OOS (vs position-shrunk base rate; B=2000 gid/date clustered)\n")
    md.append("B1_market_close and Kalshi mid are unavailable for NFL ATTD, so market deltas are null (not fabricated). `delta = base - model`; positive is better.\n")
    md.append("| Fold | Variant | n | games | Hit | Brier model | Brier base | dBrier [gid CI] | p | q_BH | LogLoss model | dLL [gid CI] | p | ECE |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fname in ("F1", "F2"):
        for vname in VARIANTS:
            m = main_results.get(fname, {}).get(vname, {})
            if "error" in m or "brier_model" not in m:
                continue
            # find matching BH q for gid brier cell
            cid = f"MAIN|{fname}|{vname}|brier|gid"
            qv = next((c.get("q_bh") for c in formal_cells if c["cell_id"] == cid), None)
            md.append("| %s | %s | %d | %d | %.4f | %.4f | %.4f | %s %s | %s | %s | %.4f | %s %s | %s | %s |" % (
                fname, vname, m["n"], m["n_games"], m["hit_rate"], m["brier_model"],
                m["brier_base"], fmt(m["delta_brier_vs_base"]),
                fmt(m["delta_brier_vs_base_ci_gid"]),
                fmt(m["p_delta_brier_vs_base_gid"], 5), fmt(qv, 4),
                m["logloss_model"], fmt(m["delta_logloss_vs_base"]),
                fmt(m["delta_logloss_vs_base_ci_gid"]),
                fmt(m["p_delta_logloss_vs_base_gid"], 5), fmt(m["ece_model"])))

    md.append("\n## 5. Multi-Season Chronological Expanding WF (CORE, 2020/2021->2025)\n")
    md.append("| Fold | Train seasons | Test | n | games | dBrier vs base [gid CI] | p | dLL vs base [gid CI] | p |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for fname, m in core_expanding.items():
        md.append("| %s | %s | %s | %d | %d | %s %s | %s | %s %s | %s |" % (
            fname, m.get("train_seasons"), m.get("test_season"), m["n"], m["n_games"],
            fmt(m["delta_brier_vs_base"]), fmt(m["delta_brier_vs_base_ci_gid"]),
            fmt(m["p_delta_brier_vs_base_gid"], 5), fmt(m["delta_logloss_vs_base"]),
            fmt(m["delta_logloss_vs_base_ci_gid"]),
            fmt(m["p_delta_logloss_vs_base_gid"], 5)))

    md.append("\n## 6. Creative t2735u Univariate WF Tests\n")
    md.append(f"- Formal cells total={len(formal_cells)}; BH q<=0.05={n_q05}; Holm<=0.05={n_holm05}.")
    if best_main:
        md.append(f"- Best main-variant cell: {best_main['cell_id']} (point={fmt(best_main['point'])}, CI={fmt(best_main['ci95'])}, p={fmt(best_main['p_value'], 5)}, q_BH={fmt(best_main['q_bh'])}, n={best_main['n']}).")
    if best_uni:
        md.append(f"- Best creative univariate cell: {best_uni['cell_id']} (point={fmt(best_uni['point'])}, CI={fmt(best_uni['ci95'])}, p={fmt(best_uni['p_value'], 5)}, q_BH={fmt(best_uni['q_bh'])}, n={best_uni['n']}).")
    md.append("- Top 10 formal cells by point delta:")
    md.append("| Cell | Fold | Variant/Feat | Metric | Cluster | n | point | 95% CI | p | q_BH | p_Holm |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for c in results["formal_cells"]["top_cells"][:10]:
        md.append("| %s | %s | %s | %s | %s | %d | %s | %s | %s | %s | %s |" % (
            str(c["cell_id"]).replace("|", "/"), c["fold"], c["variant"], c["metric"], c["cluster"],
            c["n"], fmt(c["point"]), fmt(c["ci95"]), fmt(c["p_value"], 5),
            fmt(c["q_bh"]), fmt(c["p_holm"], 5)))

    md.append("\n## 7. F3 Dec-2026 Real Kalshi ATTD Asks & Supplementary Real-Ask Diagnostic\n")
    md.append(f"- Full 15+ ET-date Dec-2026 real Kalshi ATTD ask panel: **unavailable** (KXNFLTD not captured in `quote_time_log`/`results.jsonl`; NFL series only {q.get('nfl_series')}).")
    ra = realask
    md.append(f"- In-project real-ask file: `{ra.get('source')}` rows={ra.get('n_rows')}, matched outcomes={ra.get('n_matched', 'n/a')}, dates={ra.get('n_dates', 'n/a')}; hit={fmt(ra.get('hit_rate'), 4)}, mean ask={fmt(ra.get('mean_ask'), 4)}, mean ceil fee={fmt(ra.get('mean_fee'), 4)}, mean edge={fmt(ra.get('mean_edge'), 4)}, post-fee ROI={fmt(ra.get('roi_post_fee'), 4)}; band 35-70c n={ra.get('band_35_70_n', 'n/a')}. **Non-certifying (n={ra.get('n_rows', 0)}, ET dates={ra.get('n_dates', 'n/a')}; not 15+ date panel).**\n")

    md.append("## 8. Maker Fill-Conditional Simulation\n")
    md.append(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: total rows={maker.get('rows_total')}, dates={maker.get('n_dates')}, sports={maker.get('sport_counts')}, NFL rows={maker.get('nfl_rows')}, KXNFLTD rows={maker.get('kxnfltd_rows')}; available={maker.get('available')}. No maker ROI / |Delta_AS| claim is made.\n")

    md.append("## 9. Verification (frozen_evaluator + blind_recompute)\n")
    fs = frozen_sum or {}
    md.append(f"- {fs.get('note', '')}")
    md.append(f"- frozen_evaluator rows={fs.get('preds_rows')} metrics={fs.get('metrics')}; blind_recompute={(blind_sum or {}).get('result')}; temp prediction dumps deleted.\n")

    md.append("## 10. Diagnosis / Next Hypothesis\n")
    md.append("- No historical real-vig ATTD market exists in `odds_hist.db` or `fs_parlay_legs.parquet`, so B1_market_close cannot be computed on F1/F2.")
    md.append("- KXNFLTD is absent from `quote_time_log` and `results.jsonl`; only 11 in-project real Kalshi ATTD asks (2 ET slate dates 2026-11-01..02) exist, so the 15+ ET-date F3 gate fails.")
    md.append("- `shadow_sim.parquet` has 0 NFL rows, so fill-conditional maker adverse-selection simulation is not estimable.")
    md.append("- Next: restore KXNFLTD capture into `quote_time_log`/`results.jsonl` across 15+ ET dates and add historical real-vig ATTD closing prices so the mandatory B1/Kalshi-mid and F3 taker/maker gates can be tested.")
    md.append(f"\n## 11. Artifacts\n- Script: `{Path(__file__).name}`\n- Metrics: `{out_json.name}`\n- Report: `{out_md.name}`\n- No raw prediction dump kept (not an EDGE winner).")

    with open(out_md, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")

    # 5-line verified summary appended to MASTER_FINDINGS.md (idempotent)
    try:
        header = "## FBQ-593 verified summary (2026-12-25)"
        txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
        if header not in txt:
            f1b = main_results.get("F1", {}).get("FULL", {})
            f2b = main_results.get("F2", {}).get("FULL", {})
            summary = [
                header,
                f"1. **Verdict: {verdict}** (EDGE={edge_pass}, DEPLOYABLE_FIX={deployable}); mandatory gates fail: B1_market_close/Kalshi mid unavailable for NFL ATTD (odds_hist touchdown rows={odds.get('atttd_rows', 0)}, fs_parlay_legs touchdown rows={odds.get('fs_parlay_legs_atttd_rows', 'n/a')}) and no 15+ ET-date KXNFLTD F3 asks (quote_time_log KXNFLTD rows={q.get('kxnfltd_rows', 'n/a')}, results KXNFLTD rows={rj.get('kxnfltd_rows', 'n/a')}).",
                f"2. **Coverage/guardrails:** panel rows={len(panel)} (2020-2026), seasons={rows_by_season}; PBP 2023-2026, participation 2023-2025; Nov 28-29 excluded rows={nov_excl_rows}; ET slate_date joins; zero translated_main_fair; formal cells={len(formal_cells)}, BH q<=0.05={n_q05}, Holm<=0.05={n_holm05}; B=2000 gid/date clustered.",
                f"3. **F1/F2 OOS vs base rate (B1 unavailable):** F1 FULL dBrier={fmt(f1b.get('delta_brier_vs_base'))} CI {fmt(f1b.get('delta_brier_vs_base_ci_gid'))} p={fmt(f1b.get('p_delta_brier_vs_base_gid'), 5)}; F2 FULL dBrier={fmt(f2b.get('delta_brier_vs_base'))} CI {fmt(f2b.get('delta_brier_vs_base_ci_gid'))} p={fmt(f2b.get('p_delta_brier_vs_base_gid'), 5)}; expanding CORE folds={len(core_expanding)}; no B1/Kalshi-mid beat claimed.",
                f"4. **F3/maker:** 15+ ET-date KXNFLTD gate=False; in-project real-ask diagnostic n={ra.get('n_rows', 0)} over {ra.get('n_dates', 'n/a')} ET dates (matched={ra.get('n_matched', 'n/a')}, post-fee ROI={fmt(ra.get('roi_post_fee'))}); shadow_sim NFL rows=0 -> maker fill-conditional sim not estimable, no maker claim.",
                f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this append; frozen_evaluator+blind_recompute={(blind_sum or {}).get('result')} (calibration audit only, temp dumps deleted); read-only SQLite/parquet only; no live wiring/API/secrets/bets/git push.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                prefix = "" if txt.endswith("\n\n") else ("\n" if txt.endswith("\n") else "\n\n")
                fh.write(prefix + "\n".join(summary) + "\n")
            log(f"appended 5-line summary to {MASTER.name}")
        else:
            log("MASTER_FINDINGS already contains FBQ-593 summary; skipped append")
    except Exception as e:
        log(f"MASTER append failed: {e}")

    log(f"verdict={verdict} | formal={len(formal_cells)} | BH={n_q05} Holm={n_holm05} | "
        f"F1 FULL dBrier={fmt(main_results['F1']['FULL'].get('delta_brier_vs_base'))} | "
        f"F2 FULL dBrier={fmt(main_results['F2']['FULL'].get('delta_brier_vs_base'))} | "
        f"F3gate={f3_15_et_dates} | maker={maker.get('available')}")
    log(f"wrote {out_json} and {out_md}")


if __name__ == "__main__":
    main()
