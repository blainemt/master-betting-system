#!/usr/bin/env python3
"""FBQ-490: NFL Alt-Spread & Alt-Total Discrete Key-Number PMF (3/6/7/10/14)
Conditioned on Dome vs Wind/Temp & Pace-of-Play.

Research only. Zero live wiring, zero betting/API calls, no credential reads,
no SQLite writes (odds_hist.db opened read-only like prior studies if audited).
All new files stay inside research/freebuff_runs/.

Design
------
Historical: data/raw/nfl_games.csv REG 2023-2026 closing spread/total lines,
scores, roof/temp/wind. Causal pre-tip pace-of-play (plays per game / seconds
per play / neutral-script pass rate) and modern 2-pt-conversion aggression are
built from data/raw/nfl_week_*.csv strictly from dates before each game.

Model: discrete integer-outcome PMF (totals and home margins) built from the
training residual histogram relative to the closing line (this preserves exact
NFL key-number mass at 3/6/7/10/14 and key totals). Conditioning variants:
  REGIME  : dome vs outdoor-calm vs outdoor-wind/cold empirical residual
            histogram shrunk to the pooled histogram (key-number shape shift)
  LOC     : strong-ridge location shift on weather + pace features
  SCALE   : strong-ridge variance/scale tilt on weather + pace features
  FULL    : REGIME + LOC + SCALE
  T2735U_CREATIVE : LOC+SCALE using invented creative features (2-pt rate
            league/team, pace x pass, pace x dome, 2-pt x dome, rest, div)
  FULL_CREATIVE   : REGIME + creative LOC + creative SCALE
Baseline B1_market_close = closing line location + unconditional empirical
discrete residual PMF (fit on train fold only). Never a Gaussian strawman.

Walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 ->
test 2025-26. F3 = full multi-date Dec-2026 real Kalshi KXNFLSPREAD/KXNFLTOTAL
asks from quote_time_log (ET slate_date, real asks, spread<=0.05, exact ceil
taker fee 0.07, DNP/unsettled excluded), outcomes from nfl_games.csv scores.
No translated_main_fair rows are used anywhere. Maker sim uses
maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (read-only).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import pickle
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-490"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq490_nfl_alt_spread_total_key_number_weather_pmf"
OUT_SCRIPT = HERE / f"{STEM}.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq490_work"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NFL_WEEK_GLOB = str(ROOT / "data/raw/nfl_week_*.csv")
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

SEED = 490490
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
F3_SERIES = ["KXNFLSPREAD", "KXNFLTOTAL"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SMAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}

D_GRID = np.arange(-45.0, 45.01, 0.5)
Y_TOTAL = np.arange(-10, 111)
Y_MARGIN = np.arange(-80, 81)
ALT_OFFSETS = [int(k) for k in range(-12, 13) if k != 0]
SPREAD_LINES = np.arange(1.5, 15.0, 1.0)
REGIMES = ["dome", "calm", "bad"]
BANDS_H = [("all_alt", None, None), ("band35_70", 0.35, 0.70), ("band75_90", 0.75, 0.90)]
BANDS_F3 = [("35_70", 0.35, 0.70), ("75_90", 0.75, 0.90)]

FEATS_WX = ["dome", "bad_weather", "wind10", "cold_le32", "roof_open", "weather_missing",
            "pace_spp", "pass_rate", "pass_mismatch"]
FEATS_CREATIVE = FEATS_WX + ["two_pt_lg", "two_pt_team", "pace_x_pass", "pace_x_dome",
                             "two_pt_x_dome", "rest_diff", "div_game"]

NFL_CODE = {"ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
            "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
            "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
            "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA", "MIA": "MIA",
            "MIN": "MIN", "NE": "NE", "NO": "NO", "NYG": "NYG", "NYJ": "NYJ",
            "PHI": "PHI", "PIT": "PIT", "SF": "SF", "SEA": "SEA", "TB": "TB",
            "TEN": "TEN", "WAS": "WSH", "JAX": "JAX"}
TITLE_TO_ABBR = {
    "Arizona": "ARI", "Atlanta": "ATL", "Baltimore": "BAL", "Buffalo": "BUF",
    "Carolina": "CAR", "Chicago": "CHI", "Cincinnati": "CIN", "Cleveland": "CLE",
    "Dallas": "DAL", "Denver": "DEN", "Detroit": "DET", "Green Bay": "GB",
    "Houston": "HOU", "Indianapolis": "IND", "Jacksonville": "JAX",
    "Kansas City": "KC", "Las Vegas": "LV", "Los Angeles C": "LAC",
    "Los Angeles R": "LA", "Miami": "MIA", "Minnesota": "MIN",
    "New England": "NE", "New Orleans": "NO", "New York G": "NYG",
    "New York J": "NYJ", "Philadelphia": "PHI", "Pittsburgh": "PIT",
    "San Francisco": "SF", "Seattle": "SEA", "Tampa Bay": "TB",
    "Tennessee": "TEN", "Washington": "WSH",
}

TESTS = []
SEED_STATE = [0]


def next_seed():
    SEED_STATE[0] += 1
    return SEED + SEED_STATE[0]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else (round(v, 8) if abs(v) >= 1e-5 else v)
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def utc_to_et_date(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return str(raw)[:10]


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _factorize(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes.astype(np.int64), len(uniq)


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 3 or len(profit) < 10 or cost.sum() <= 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Pb = P[idx].sum(1)
    Cb = Cs[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(Cb > 0, Pb / Cb, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_pos=float(p_lo), n_clusters=int(C))


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C))


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def parse_game_key(gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        sols = []
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in NFL_CODE and r in NFL_CODE:
                sols.append((NFL_CODE[l], NFL_CODE[r]))
        if sols:
            return sols[0]
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Data build: historical games + causal pre-tip pace / 2pt features
# ---------------------------------------------------------------------------
def build_games_and_features():
    log("building NFL games table + causal pace / neutral-script / 2pt features ...")
    con = duckdb.connect()
    g = con.execute(f"""
        SELECT game_id AS gid, season, week, gameday, weekday, gametime,
               away_team, away_score, home_team, home_score,
               spread_line, total_line, roof, temp, wind, div_game,
               home_rest, away_rest, home_moneyline, away_moneyline,
               over_odds, under_odds
        FROM read_csv_auto('{NFL_GAMES}')
        WHERE season BETWEEN 2023 AND 2026 AND game_type = 'REG'
    """).df()
    tg = con.execute(f"""
        SELECT season, week, game_id, team,
               SUM(attempts) AS att, SUM(carries) AS car,
               SUM(passing_2pt_conversions) AS p2p,
               SUM(rushing_2pt_conversions) AS p2r
        FROM read_csv_auto('{NFL_WEEK_GLOB}')
        WHERE season BETWEEN 2023 AND 2026 AND season_type = 'REG'
        GROUP BY 1,2,3,4
    """).df()
    con.close()
    g["gid"] = g["gid"].astype(str)
    g["season"] = pd.to_numeric(g["season"], errors="coerce")
    g["gameday"] = pd.to_datetime(g["gameday"], errors="coerce")
    for c in ["home_score", "away_score", "spread_line", "total_line", "div_game",
              "home_rest", "away_rest"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["since"] = g["season"].map(SMAP)

    # telemetry per team-game
    tg = tg[tg["game_id"].isin(set(g["gid"]))].copy()
    tg["plays"] = pd.to_numeric(tg["att"], errors="coerce").fillna(0) + \
                  pd.to_numeric(tg["car"], errors="coerce").fillna(0)
    tg["plays"] = np.where(tg["plays"] > 0, tg["plays"], np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        tg["pass_rate"] = np.where(tg["plays"] > 0, tg["att"] / tg["plays"], np.nan)
    tg["two_pt"] = pd.to_numeric(tg["p2p"], errors="coerce").fillna(0) + \
                   pd.to_numeric(tg["p2r"], errors="coerce").fillna(0)
    gd = g[["gid", "gameday"]].drop_duplicates("gid")
    tg = tg.merge(gd, left_on="game_id", right_on="gid", how="left")
    tg = tg.sort_values(["season", "team", "gameday", "game_id"]).reset_index(drop=True)

    # strictly prior rolling team features (last 10 games with earlier gameday)
    out_plays = np.full(len(tg), np.nan)
    out_pass = np.full(len(tg), np.nan)
    out_two = np.full(len(tg), np.nan)
    for _, idx in tg.groupby(["season", "team"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            if pos == 0:
                continue
            cur_date = tg["gameday"].iloc[ii]
            prior = idx[max(0, pos - 10):pos]
            prior = prior[tg["gameday"].to_numpy()[prior] < cur_date]
            if len(prior) == 0:
                continue
            out_plays[ii] = float(np.nanmean(tg["plays"].to_numpy()[prior]))
            out_pass[ii] = float(np.nanmean(tg["pass_rate"].to_numpy()[prior]))
            out_two[ii] = float(np.nanmean(tg["two_pt"].to_numpy()[prior]))
    tg["plays_prior"] = out_plays
    tg["pass_prior"] = out_pass
    tg["two_prior"] = out_two

    # league-wide prior 2pt per team-game per season by date
    lg = tg.groupby(["season", "gameday"])["two_pt"].mean().reset_index().sort_values(["season", "gameday"])
    lg["lg_two_prior"] = lg.groupby("season")["two_pt"].transform(
        lambda x: x.shift(1).expanding().mean())
    g = g.merge(lg[["season", "gameday", "lg_two_prior"]], on=["season", "gameday"], how="left")

    # map team-game rolling features onto home/away side
    tp = tg[["game_id", "team", "plays_prior", "pass_prior", "two_prior"]]
    h = tp.rename(columns={"game_id": "gid", "team": "home_team", "plays_prior": "plays_h",
                           "pass_prior": "pass_h", "two_prior": "two_h"})
    a = tp.rename(columns={"game_id": "gid", "team": "away_team", "plays_prior": "plays_a",
                           "pass_prior": "pass_a", "two_prior": "two_a"})
    g = g.merge(h, on=["gid", "home_team"], how="left").merge(a, on=["gid", "away_team"], how="left")

    g["pace_plays"] = g["plays_h"] + g["plays_a"]
    g["pace_spp"] = np.where(g["pace_plays"] > 0, 3600.0 / g["pace_plays"], np.nan)
    g["pass_rate"] = 0.5 * (g["pass_h"] + g["pass_a"])
    g["pass_mismatch"] = (g["pass_h"] - g["pass_a"]).abs()
    g["two_pt_team"] = 0.5 * (g["two_h"] + g["two_a"])
    g["two_pt_lg"] = g["lg_two_prior"]

    roof = g["roof"].astype(str).str.lower()
    wind = pd.to_numeric(g["wind"], errors="coerce")
    temp = pd.to_numeric(g["temp"], errors="coerce")
    g["dome"] = roof.isin(["dome", "closed"]).astype(float)
    g["roof_open"] = (roof == "open").astype(float)
    g["wind10"] = np.where(wind.notna(), wind / 10.0, np.nan)
    g["cold_le32"] = np.where(temp.notna(), (temp <= 32).astype(float), np.nan)
    g["weather_missing"] = ((g["dome"] == 0) & wind.isna() & temp.isna()).astype(float)
    bad = ((wind >= 10) & wind.notna()).astype(int) + ((temp <= 32) & temp.notna()).astype(int)
    g["bad_weather"] = (bad > 0).astype(float)
    g["regime"] = np.where(g["dome"] > 0, "dome", np.where(g["bad_weather"] > 0, "bad", "calm"))
    g["div_game"] = pd.to_numeric(g["div_game"], errors="coerce").fillna(0.0)
    g["rest_diff"] = (pd.to_numeric(g["home_rest"], errors="coerce")
                      - pd.to_numeric(g["away_rest"], errors="coerce")).clip(-7, 7).fillna(0.0)
    g["pace_x_pass"] = g["pace_plays"] * g["pass_rate"]
    g["pace_x_dome"] = g["pace_spp"] * g["dome"]
    g["two_pt_x_dome"] = g["two_pt_lg"] * g["dome"]
    log(f"games={len(g):,} scored={(g['home_score'].notna() & g['away_score'].notna()).sum():,} "
        f"seasons={g['since'].value_counts().to_dict()}")
    log(f"features non-null: pace_spp={g['pace_spp'].notna().sum()} pass_rate={g['pass_rate'].notna().sum()} "
        f"two_pt_lg={g['two_pt_lg'].notna().sum()} regimes={g['regime'].value_counts().to_dict()}")
    return g


# ---------------------------------------------------------------------------
# F3 real Kalshi panel + full Dec-2026 coverage gate
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def load_f3_panel(games):
    log("scanning quote_time_log + results.jsonl (coverage gate + KXNFL series) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    series_sql = ",".join("'" + s + "'" for s in F3_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ({series_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gk, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf = qdf[~qdf["sd"].isin(list(NOV_EXCL))].copy()
    sp_yes = qdf["ya"] - qdf["yb"]
    sp_no = qdf["na"] - qdf["nb"]
    qdf = qdf[(sp_yes >= -1e-9) & (sp_yes <= SPREAD_MAX + 1e-9)
              & (sp_no >= -1e-9) & (sp_no <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["sp_yes"] = sp_yes
    qdf["sp_no"] = sp_no
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    cov_series = {}
    for s in F3_SERIES:
        z = qdf[qdf["series"] == s]
        cov_series[s] = dict(rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                             games=int(z["gk"].nunique()), et_dates=int(z["sd"].nunique()),
                             date_min=str(z["sd"].min()) if len(z) else None,
                             date_max=str(z["sd"].max()) if len(z) else None)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate, cov_series=cov_series,
        note=("Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage gate; "
              "ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded; "
              "results.jsonl has 0 settled KXNFL rows so NFL outcomes use data/raw/nfl_games.csv scores."))
    log(f"coverage gate={full_gate} date={cov_all['d0']}..{cov_all['d1']} legs={cov_all['legs']:.0f} "
        f"KXNFLSPREAD rows={cov_series['KXNFLSPREAD']['rows']} KXNFLTOTAL rows={cov_series['KXNFLTOTAL']['rows']}")

    # map Kalshi game keys to 2026 nfl_games rows (ET slate date +-1 day, team pair)
    g26 = games[(games["season"] == 2026) & (games["gameday"].notna())].copy()
    g26["gdate"] = g26["gameday"].dt.strftime("%Y-%m-%d")
    idx_map = {}
    for i, r in enumerate(g26.reset_index(drop=True).itertuples(index=False)):
        key = (str(r.gdate), frozenset({str(r.home_team).upper(), str(r.away_team).upper()}))
        idx_map.setdefault(key, i)
    g26r = g26.reset_index(drop=True)
    rows = []
    n_unmapped_gk = 0
    gm = {}
    for gk, z in qdf.groupby("gk"):
        sd = str(z["sd"].iloc[0])
        pair = parse_game_key(gk)
        if pair is None:
            n_unmapped_gk += 1
            continue
        pair = frozenset({p.upper() for p in pair})
        gi = idx_map.get((sd, pair))
        if gi is None:
            for off in (-1, 1):
                d2 = (pd.Timestamp(sd) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                gi = idx_map.get((d2, pair))
                if gi is not None:
                    break
        if gi is None:
            n_unmapped_gk += 1
            continue
        r0 = g26r.iloc[gi]
        gm[gk] = dict(gid=str(r0["gid"]), sd=sd, home_team=str(r0["home_team"]),
                      away_team=str(r0["away_team"]),
                      home_score=pd.to_numeric(r0["home_score"], errors="coerce"),
                      away_score=pd.to_numeric(r0["away_score"], errors="coerce"),
                      closing_total_line=pd.to_numeric(r0["total_line"], errors="coerce"),
                      closing_spread_line=pd.to_numeric(r0["spread_line"], errors="coerce"))
    legs = []
    n_drop = 0
    for r in qdf.itertuples(index=False):
        if r.gk not in gm:
            continue
        ginfo = gm[r.gk]
        hs, as_ = ginfo["home_score"], ginfo["away_score"]
        if pd.isna(hs) or pd.isna(as_):
            n_drop += 1
            continue
        line = float(r.line)
        if r.market == "total":
            y = float((hs + as_) > line)
            team_home = None
            team_abbr = None
            exp_margin = float(ginfo["closing_total_line"])
            cl_main = ginfo["closing_total_line"]
            alt = bool(pd.notna(cl_main) and abs(line - float(cl_main)) > 0.25)
            if pd.isna(cl_main):
                alt = True
        else:
            tname = str(r.title).split(" wins by over")[0].strip()
            team_abbr = TITLE_TO_ABBR.get(tname)
            if team_abbr is None:
                n_drop += 1
                continue
            ht = str(ginfo["home_team"]).upper()
            at = str(ginfo["away_team"]).upper()
            if team_abbr == ht:
                team_home = True
                margin = float(hs - as_)
                exp_margin = float(-ginfo["closing_spread_line"])
            elif team_abbr == at:
                team_home = False
                margin = float(as_ - hs)
                exp_margin = float(ginfo["closing_spread_line"])
            else:
                n_drop += 1
                continue
            y = float(margin > line)
            cs = ginfo["closing_spread_line"]
            if pd.isna(cs):
                alt = True
            else:
                fav_line = abs(float(cs))
                is_fav = exp_margin > 0
                if is_fav:
                    alt = abs(line - fav_line) > 0.25
                else:
                    alt = line > 0.5
        legs.append(dict(
            ticker=r.ticker, series=r.series, market=r.market, gid=ginfo["gid"],
            gk=r.gk, sd=ginfo["sd"], line=line, y_yes=y, alt=alt,
            team_home=team_home, team_abbr=team_abbr,
            ya=float(r.ya), na=float(r.na), yb=float(r.yb), nb=float(r.nb),
            mid_yes=float(r.mid_yes), sp_yes=float(r.sp_yes), sp_no=float(r.sp_no),
            closing_total_line=ginfo["closing_total_line"],
            closing_spread_line=ginfo["closing_spread_line"], exp_margin=exp_margin,
            snapshot_ts=str(r.snapshot_ts), mtt=float(r.mtt),
        ))
    legdf = pd.DataFrame(legs)
    n_gk_mapped = len(gm)
    n_gk_scored = int(legdf["gk"].nunique()) if len(legdf) else 0
    mapping = dict(
        n_tickers_scanned=int(qdf["ticker"].nunique()),
        n_game_keys_scanned=int(qdf["gk"].nunique()),
        n_game_keys_unmapped=int(n_unmapped_gk),
        n_game_keys_mapped_to_2026=int(n_gk_mapped),
        n_game_keys_scored=int(n_gk_scored),
        n_rows_dropped_outcome_unavailable=int(n_drop),
        n_alt_legs=int(legdf["alt"].sum()) if len(legdf) else 0,
        n_dates=int(legdf["sd"].nunique()) if len(legdf) else 0,
        date_min=str(legdf["sd"].min()) if len(legdf) else None,
        date_max=str(legdf["sd"].max()) if len(legdf) else None,
        by_series={s: dict(rows=int((legdf["series"] == s).sum()) if len(legdf) else 0,
                           alt=int(((legdf["series"] == s) & (legdf["alt"])).sum()) if len(legdf) else 0)
                   for s in F3_SERIES},
    )
    log(f"F3 mapped legs={len(legdf)} alt={mapping['n_alt_legs']} games={n_gk_scored} "
        f"dates={mapping['n_dates']} unmapped_gk={n_unmapped_gk} dropped={n_drop}")
    return legdf, coverage, mapping, res_map


# ---------------------------------------------------------------------------
# Discrete key-number PMF model
# ---------------------------------------------------------------------------
def _hist_w(d, grid=D_GRID):
    d = np.asarray(d, dtype=float)
    d = d[np.isfinite(d)]
    bins = np.concatenate([grid - 0.25, [grid[-1] + 0.25]])
    h, _ = np.histogram(np.clip(d, grid[0], grid[-1]), bins=bins)
    h = h.astype(float)
    g = np.exp(-0.5 * (grid / 9.0) ** 2)
    g = g / g.sum()
    if h.sum() <= 0:
        return g
    w = 0.97 * (h / h.sum()) + 0.03 * g
    return w / w.sum()


def _ridge_fit(X, y, alpha=25.0):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(y)
    X = X[ok]
    y = y[ok]
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Z = (X - mu) / sd
    Z = np.where(np.isfinite(Z), Z, 0.0)
    ybar = float(np.mean(y))
    b = np.linalg.solve(Z.T @ Z + alpha * np.eye(Z.shape[1]), Z.T @ (y - ybar))
    return dict(mu=mu, sd=sd, b0=ybar, b=b, n=int(len(y)), alpha=float(alpha))


def _ridge_pred(fit, X):
    Z = (np.asarray(X, dtype=float) - fit["mu"]) / fit["sd"]
    Z = np.where(np.isfinite(Z), Z, 0.0)
    return fit["b0"] + Z @ fit["b"]


def _sigma_mult(fit_var, X, base_var):
    pv = _ridge_pred(fit_var, X)
    ratio = np.clip(pv / max(base_var, 1e-8), 0.85 ** 2, 1.15 ** 2)
    return np.sqrt(ratio)


def fit_model(train):
    """Fit base/regime histograms + ridge location/scale for total and margin."""
    out = {}
    for market in ["total", "margin"]:
        if market == "total":
            y = (train["home_score"] + train["away_score"]).to_numpy(float)
            L = train["total_line"].to_numpy(float)
        else:
            y = (train["home_score"] - train["away_score"]).to_numpy(float)
            L = -train["spread_line"].to_numpy(float)
        ok = np.isfinite(y) & np.isfinite(L)
        tr = train.loc[ok].copy()
        y = y[ok]; L = L[ok]
        e = y - L
        w_base = _hist_w(e)
        w_reg = {}
        n_reg = {}
        reg = tr["regime"].astype(str).to_numpy()
        for rg in REGIMES:
            m = reg == rg
            n_r = int(m.sum())
            n_reg[rg] = n_r
            w_r = _hist_w(e[m]) if n_r > 0 else w_base
            K = 150.0
            wm = (n_r * w_r + K * w_base) / (n_r + K)
            w_reg[rg] = wm / wm.sum()
        X_wx = tr[FEATS_WX].to_numpy(float)
        X_cr = tr[FEATS_CREATIVE].to_numpy(float)
        loc_wx = _ridge_fit(X_wx, e, alpha=25.0)
        loc_cr = _ridge_fit(X_cr, e, alpha=25.0)
        base_var = float(np.mean(e ** 2))
        var_wx = _ridge_fit(X_wx, e ** 2, alpha=60.0)
        var_cr = _ridge_fit(X_cr, e ** 2, alpha=60.0)
        out[market] = dict(w_base=w_base, w_reg=w_reg, n_reg=n_reg,
                           loc_wx=loc_wx, loc_cr=loc_cr,
                           var_wx=var_wx, var_cr=var_cr, base_var=base_var,
                           n_train=int(len(tr)), resid_sd=float(np.std(e)))
    return out


def build_cdf_table(games_sub, art, market, variant):
    """Return (ygrid, cdfs, pmfs) aligned to games_sub row order."""
    ygrid = Y_TOTAL if market == "total" else Y_MARGIN
    if market == "total":
        L = games_sub["total_line"].to_numpy(float)
    else:
        L = -games_sub["spread_line"].to_numpy(float)
    reg = games_sub["regime"].astype(str).to_numpy()
    X_wx = games_sub[FEATS_WX].to_numpy(float)
    X_cr = games_sub[FEATS_CREATIVE].to_numpy(float)
    use_reg = variant in ("REGIME", "FULL", "FULL_CREATIVE")
    if variant in ("B1", "REGIME"):
        delta = np.zeros(len(games_sub))
    elif variant in ("LOC", "FULL"):
        delta = _ridge_pred(art["loc_wx"], X_wx)
    else:
        delta = _ridge_pred(art["loc_cr"], X_cr)
    if variant in ("B1", "REGIME", "LOC"):
        sigma = np.ones(len(games_sub))
    elif variant in ("SCALE", "FULL"):
        sigma = _sigma_mult(art["var_wx"], X_wx, art["base_var"])
    else:
        sigma = _sigma_mult(art["var_cr"], X_cr, art["base_var"])
    n = len(games_sub)
    pmfs = np.zeros((n, len(ygrid)))
    for i in range(n):
        w = art["w_reg"][reg[i]] if use_reg else art["w_base"]
        d = (ygrid - L[i] - delta[i]) / max(sigma[i], 1e-6)
        dens = np.interp(d, D_GRID, w, left=1e-9, right=1e-9) / max(sigma[i], 1e-6)
        s = dens.sum()
        pmfs[i] = dens / s if s > 0 else np.full(len(ygrid), 1.0 / len(ygrid))
    cdfs = np.cumsum(pmfs, axis=1)
    return ygrid, cdfs, pmfs


def cdf_gt(ygrid, cdfs, row_idx, lines):
    idx = np.searchsorted(ygrid, np.asarray(lines, float), side="right") - 1
    out = np.ones(len(lines), dtype=float)
    ok = idx >= 0
    out[ok] = 1.0 - cdfs[row_idx[ok], idx[ok]]
    return np.clip(out, 1e-6, 1 - 1e-6)


def cdf_lt(ygrid, cdfs, row_idx, bounds):
    idx = np.searchsorted(ygrid, np.asarray(bounds, float), side="left") - 1
    out = np.zeros(len(bounds), dtype=float)
    ok = idx >= 0
    out[ok] = cdfs[row_idx[ok], idx[ok]]
    return np.clip(out, 1e-6, 1 - 1e-6)


# ---------------------------------------------------------------------------
# Historical alt-rung leg grid + F1/F2 OOS scoring vs B1_market_close
# ---------------------------------------------------------------------------
def build_hist_legs(test_games):
    g = test_games.reset_index(drop=True)
    rows = []
    for i, r in enumerate(g.itertuples(index=False)):
        hs, as_ = float(r.home_score), float(r.away_score)
        tot = hs + as_
        tl = float(r.total_line)
        if np.isfinite(tl):
            gdate = str(r.gameday)[:10]
            for off in ALT_OFFSETS:
                line = tl + off
                rows.append((i, str(r.gid), gdate, "total", False, line,
                             float(tot > line)))
        sp = float(r.spread_line)
        if np.isfinite(sp):
            mh = hs - as_
            fav_line = abs(sp)
            exp_home = -sp
            for team_home in (True, False):
                mu_team = exp_home if team_home else -exp_home
                is_fav = mu_team > 0
                margin_team = mh if team_home else -mh
                for line in SPREAD_LINES:
                    alt = not (is_fav and abs(line - fav_line) < 1e-6)
                    if not alt:
                        continue
                    rows.append((i, str(r.gid), gdate, "spread", bool(team_home),
                                 float(line), float(margin_team > line)))
    legs = pd.DataFrame(rows, columns=["row", "gid", "date", "market", "team_home",
                                       "line", "y"])
    return g, legs


def predict_hist_legs(g, legs, art, variant):
    p = np.full(len(legs), np.nan)
    for market in ["total", "spread"]:
        m = (legs["market"] == market).to_numpy()
        if not m.any():
            continue
        sub_legs = legs.loc[m]
        mk = "total" if market == "total" else "margin"
        ygrid, cdfs, _ = build_cdf_table(g, art[mk], mk, variant)
        row_idx = sub_legs["row"].to_numpy(int)
        lines = sub_legs["line"].to_numpy(float)
        if market == "total":
            pv = cdf_gt(ygrid, cdfs, row_idx, lines)
        else:
            th = sub_legs["team_home"].to_numpy(bool)
            pv = np.empty(len(sub_legs))
            if th.any():
                pv[th] = cdf_gt(ygrid, cdfs, row_idx[th], lines[th])
            if (~th).any():
                pv[~th] = cdf_lt(ygrid, cdfs, row_idx[~th], -lines[~th])
        p[m] = pv
    return p


def add_score_tests(prefix, part, family, variant, market, fold, y, p_model, p_base,
                    gid, date, bands):
    out = []
    for metric in ["brier", "logloss"]:
        lm = (p_model - y) ** 2 if metric == "brier" else _ll(p_model, y)
        lb = (p_base - y) ** 2 if metric == "brier" else _ll(p_base, y)
        for band, lo, hi in bands:
            mask = np.ones(len(y), dtype=bool)
            if lo is not None:
                mask = (p_base >= lo) & (p_base <= hi)
            if mask.sum() < MIN_CELL_N:
                continue
            dv = (lm - lb)[mask]
            cl_list = [("gid", np.asarray(gid)[mask])]
            if band == "all_alt":
                cl_list.append(("date", np.asarray(date)[mask]))
            for cl_name, clv in cl_list:
                bd = boot_delta(dv, clv, seed=next_seed())
                rec = dict(
                    id=f"{prefix}|{variant}|{market}|{fold}|{metric}|{band}|{cl_name}",
                    part=part, family=family, kind="score", variant=variant, market=market,
                    fold=fold, metric=metric, band=band, cluster=cl_name,
                    baseline="B1_market_close", n=int(mask.sum()),
                    n_games=int(pd.Series(np.asarray(gid)[mask]).nunique()),
                    delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                    base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                    status="ok")
                TESTS.append(rec)
                out.append(rec)
    return out


HIST_VARIANTS = ["REGIME", "LOC", "SCALE", "FULL", "T2735U_CREATIVE", "FULL_CREATIVE"]


def run_hist_decomp(games):
    log("=== F1/F2 OOS discrete key-number PMF decomposition vs B1_market_close ===")
    hist_summaries = []
    hist_pass_summary = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr = games[games["since"].isin(fold["train"])
                    & games["home_score"].notna() & games["away_score"].notna()
                    & games["total_line"].notna() & games["spread_line"].notna()].copy()
        te = games[(games["since"] == fold["test"])
                   & games["home_score"].notna() & games["away_score"].notna()
                   & games["total_line"].notna() & games["spread_line"].notna()].copy()
        log(f"  fold {fname}: train={len(tr)} test={len(te)}")
        art = fit_model(tr)
        g, legs = build_hist_legs(te)
        # B1 baseline
        p_b1 = predict_hist_legs(g, legs, art, "B1")
        for market in ["total", "spread"]:
            m = (legs["market"] == market).to_numpy()
            sub = legs.loc[m].reset_index(drop=True)
            y = sub["y"].to_numpy(float)
            pb = p_b1[m]
            gids = sub["gid"].astype(str).to_numpy()
            dates = sub["date"].astype(str).to_numpy()
            for variant in HIST_VARIANTS:
                p_all = predict_hist_legs(g, legs, art, variant)
                pm = p_all[m]
                add_score_tests("HIST", "hist", f"hist_{market}", variant, market, fname,
                                y, pm, pb, gids, dates, BANDS_H)
                d_brier = float(np.mean((pm - y) ** 2 - (pb - y) ** 2))
                hist_summaries.append(dict(
                    fold=fname, market=market, variant=variant, n_legs=int(len(y)),
                    n_games=int(pd.Series(gids).nunique()),
                    brier=float(np.mean((pm - y) ** 2)),
                    brier_b1=float(np.mean((pb - y) ** 2)),
                    delta_brier=d_brier,
                    logloss=float(np.mean(_ll(pm, y))),
                    logloss_b1=float(np.mean(_ll(pb, y))),
                    delta_logloss=float(np.mean(_ll(pm, y) - _ll(pb, y)))))
        # key-number residual diagnostics from train
        for market in ["total", "margin"]:
            a = art[market]
            hist_pass_summary.setdefault(f"n_train_{market}", a["n_train"])
    log(f"  hist tests added={sum(1 for t in TESTS if t.get('part')=='hist')}")
    return dict(hist_summaries=hist_summaries)


def predict_f3_legs(f3_legs, f3_games, art, variant):
    """Predict P(yes_yes) for each F3 leg under a variant."""
    g = f3_games.reset_index(drop=True)
    gid_to_row = {str(gid): i for i, gid in enumerate(g["gid"].astype(str))}
    p = np.full(len(f3_legs), np.nan)
    # total legs
    mt = (f3_legs["market"] == "total").to_numpy()
    if mt.any():
        ygrid, cdfs, _ = build_cdf_table(g, art["total"], "total", variant)
        idx = np.array([gid_to_row[str(x)] for x in f3_legs.loc[mt, "gid"]])
        p[mt] = cdf_gt(ygrid, cdfs, idx, f3_legs.loc[mt, "line"].to_numpy(float))
    ms = (f3_legs["market"] == "spread").to_numpy()
    if ms.any():
        ygrid, cdfs, _ = build_cdf_table(g, art["margin"], "margin", variant)
        sub = f3_legs.loc[ms]
        idx = np.array([gid_to_row[str(x)] for x in sub["gid"]])
        th = sub["team_home"].astype(bool).to_numpy()
        lines = sub["line"].to_numpy(float)
        pv = np.empty(len(sub))
        if th.any():
            pv[th] = cdf_gt(ygrid, cdfs, idx[th], lines[th])
        if (~th).any():
            pv[~th] = cdf_lt(ygrid, cdfs, idx[~th], -lines[~th])
        p[ms] = pv
    return np.clip(p, 1e-6, 1 - 1e-6)


def run_f3_scoring(f3_legs, f3_games, art):
    log("=== F3 real-ask scoring vs B1_market_close (alt rungs) ===")
    legs = f3_legs.reset_index(drop=True)
    p_b1 = predict_f3_legs(legs, f3_games, art, "B1")
    y = legs["y_yes"].to_numpy(float)
    ya = legs["ya"].to_numpy(float)
    bands = [("all_alt", None, None), ("ya35_70", 0.35, 0.70), ("ya75_90", 0.75, 0.90)]
    for variant in ["FULL", "T2735U_CREATIVE", "FULL_CREATIVE"]:
        pm = predict_f3_legs(legs, f3_games, art, variant)
        for market in ["total", "spread"]:
            m = (legs["market"] == market).to_numpy()
            if m.sum() < MIN_CELL_N:
                continue
            sub_pb = p_b1[m]
            # band masks: all_alt / ask-based ya band
            bspec = [("all_alt", None, None), ("ya35_70", 0.35, 0.70), ("ya75_90", 0.75, 0.90)]
            for band, lo, hi in bspec:
                mask = np.ones(int(m.sum()), dtype=bool)
                if lo is not None:
                    yam = ya[m]
                    mask = (yam >= lo) & (yam <= hi)
                if mask.sum() < MIN_CELL_N:
                    continue
                yv = y[m][mask]
                ya_m = ya[m][mask]
                pbm = sub_pb[mask]
                pmm = pm[m][mask]
                gids = legs.loc[m, "gid"].astype(str).to_numpy()[mask]
                dates = legs.loc[m, "sd"].astype(str).to_numpy()[mask]
                for metric in ["brier", "logloss"]:
                    lm = (pmm - yv) ** 2 if metric == "brier" else _ll(pmm, yv)
                    lb = (pbm - yv) ** 2 if metric == "brier" else _ll(pbm, yv)
                    dv = lm - lb
                    cl_list = [("gid", gids)]
                    if band == "all_alt":
                        cl_list.append(("date", dates))
                    for cl_name, clv in cl_list:
                        bd = boot_delta(dv, clv, seed=next_seed())
                        rec = dict(
                            id=f"F3SCORE|{variant}|{market}|{metric}|{band}|{cl_name}",
                            part="f3", family=f"f3_score_{market}", kind="score",
                            variant=variant, market=market, fold="F3", metric=metric,
                            band=band, cluster=cl_name, baseline="B1_market_close",
                            n=int(mask.sum()),
                            n_games=int(pd.Series(gids).nunique()),
                            delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                            base_loss=float(lb.mean()), model_loss=float(lm.mean()),
                            status="ok")
                        TESTS.append(rec)
    log(f"  F3 score tests total={sum(1 for t in TESTS if t.get('part')=='f3' and t.get('kind')=='score')}")


# ---------------------------------------------------------------------------
# F3 real-ask taker ROI + maker sim (CoS-064 G3)
# ---------------------------------------------------------------------------
def run_f3_roi(f3_legs, f3_games, art):
    log("=== F3 real-ask taker ROI (alt rungs, exact ceil 0.07 fee, spread<=0.05) ===")
    legs = f3_legs.reset_index(drop=True)
    arm_rows = []
    arm_trades = []
    for variant in ["FULL", "FULL_CREATIVE"]:
        p = predict_f3_legs(legs, f3_games, art, variant)
        for market_key in ["ALL_ALT", "total", "spread"]:
            if market_key == "ALL_ALT":
                base_mask = legs["alt"].to_numpy(bool)
            else:
                base_mask = legs["alt"].to_numpy(bool) & (legs["market"] == market_key).to_numpy()
            if base_mask.sum() < MIN_CELL_N:
                continue
            for band_name, lo, hi in BANDS_F3:
                for policy in ["yes", "no", "edge"]:
                    sub = legs.loc[base_mask].copy()
                    pv = p[base_mask]
                    ya = sub["ya"].to_numpy(float)
                    na = sub["na"].to_numpy(float)
                    yv = sub["y_yes"].to_numpy(float)
                    if policy == "yes":
                        side_yes = np.ones(len(sub), dtype=bool)
                        price = ya
                        won = yv > 0.5
                        model_p = pv
                        keep = (price >= lo) & (price <= hi)
                    elif policy == "no":
                        side_yes = np.zeros(len(sub), dtype=bool)
                        price = na
                        won = yv < 0.5
                        model_p = 1.0 - pv
                        keep = (price >= lo) & (price <= hi)
                    else:
                        ey = pv - ya - kalshi_fee(ya, TAKER)
                        en = (1.0 - pv) - na - kalshi_fee(na, TAKER)
                        s_yes = ey >= en
                        best = np.where(s_yes, ey, en)
                        price_c = np.where(s_yes, ya, na)
                        keep = (best > 0.01) & (price_c >= lo) & (price_c <= hi)
                        side_yes = s_yes
                        price = price_c
                        won = np.where(s_yes, yv > 0.5, yv < 0.5)
                        model_p = np.where(s_yes, pv, 1.0 - pv)
                    sub = sub.loc[keep].copy()
                    if len(sub) < MIN_CELL_N:
                        arm_rows.append(dict(arm=f"{variant}|{market_key}|{band_name}|{policy}",
                                             variant=variant, market=market_key, band=band_name,
                                             policy=policy, n=int(len(sub)), status="skipped_n<20"))
                        continue
                    sub["side"] = np.where(side_yes[keep], "yes", "no")
                    sub["price"] = pd.to_numeric(price[keep], errors="coerce")
                    sub["won"] = np.asarray(won)[keep]
                    sub["model_p"] = np.asarray(model_p)[keep]
                    sub = sub[(sub["price"] > 0) & (sub["price"] < 1) & sub["price"].notna()].copy()
                    if len(sub) < MIN_CELL_N:
                        arm_rows.append(dict(arm=f"{variant}|{market_key}|{band_name}|{policy}",
                                             variant=variant, market=market_key, band=band_name,
                                             policy=policy, n=int(len(sub)), status="skipped_n<20"))
                        continue
                    price_v = sub["price"].to_numpy(float)
                    won_v = sub["won"].to_numpy(bool)
                    fee = kalshi_fee(price_v, TAKER)
                    profit = np.where(won_v, 1.0 - price_v, -price_v) - fee
                    cost = price_v + fee
                    roi_point = float(profit.sum() / max(cost.sum(), 1e-9))
                    gids = sub["gid"].astype(str).to_numpy()
                    dates = sub["sd"].astype(str).to_numpy()
                    arm = f"{variant}|{market_key}|{band_name}|{policy}"
                    arm_rows.append(dict(
                        arm=arm, variant=variant, market=market_key, band=band_name,
                        policy=policy, n=int(len(sub)),
                        n_games=int(sub["gid"].nunique()), n_dates=int(sub["sd"].nunique()),
                        avg_price=float(price_v.mean()), hit_rate=float(won_v.mean()),
                        roi=roi_point,
                        model_conditioned=bool(policy == "edge"), status="ok"))
                    arm_trades.append(dict(label=arm, variant=variant, market=market_key,
                                           band=band_name, policy=policy, trades=sub))
                    for cl_name, clv, cl_col in [("gid", gids, "gid"), ("date", dates, "sd")]:
                        br = boot_roi(profit, cost, clv, seed=next_seed())
                        rec = dict(
                            id=f"ROI|{arm}|{cl_name}", part="f3",
                            family=f"f3_roi_{variant}_{market_key}", kind="roi",
                            variant=variant, market=market_key, band=band_name,
                            policy=policy, fold="F3", cluster=cl_name, n=int(len(sub)),
                            n_games=int(sub["gid"].nunique()),
                            n_dates=int(sub["sd"].nunique()),
                            avg_price=float(price_v.mean()),
                            hit_rate=float(won_v.mean()), roi=roi_point,
                            ci=br["ci"], p_value=br["p_two"],
                            n_clusters=br["n_clusters"], status="ok")
                        TESTS.append(rec)
    log(f"  ROI arms={len(arm_trades)} formal ROI tests="
        f"{sum(1 for t in TESTS if t.get('kind')=='roi')}")
    return arm_trades, arm_rows


def run_maker_sim(arm_trades):
    log("=== maker fill-conditional sim (FBQ-404 shadow_sim via maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0, n_matched=0,
                    note="shadow_sim.parquet missing")
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0, n_matched=0, note=str(e))
    arms_out = []
    matched_total = 0
    matched_store = {}
    for arm in arm_trades:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        if "slate_date" not in tr.columns:
            tr = tr.copy()
            tr["slate_date"] = tr["sd"].astype(str)
        sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c", "fill_1c", "ask"]].copy()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
        m = tr.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        n_match = int(len(m))
        matched_total += n_match
        arms_out.append(dict(arm=arm["label"], variant=arm["variant"], market=arm["market"],
                             band=arm["band"], policy=arm["policy"], n_trades=int(len(tr)),
                             n_matched=n_match,
                             cov=float(n_match / max(len(tr), 1))))
        if n_match >= MIN_CELL_N:
            m["gid"] = m["_sh_gid"].astype(str)
            m["slate_date"] = m["_sh_sd"].astype(str)
            m["hit"] = m["won"].astype(float)
            matched_store[arm["label"]] = m
            for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
                st = ms.cell_stats(m, lim_col, fill_col, B=B_BOOT, seed=next_seed(), include_date=True)
                if st is None:
                    continue
                pt = st["point"]
                for cl_name in ["gid", "date"]:
                    bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                    p_pos = bg.get("p_roi_fill_pos")
                    rec = dict(
                        id=f"MAKER|{arm['label']}|{tag}|{cl_name}", part="f3", kind="maker",
                        family="f3_maker", variant=arm["variant"], market=arm["market"],
                        band=arm["band"], policy=arm["policy"], fold="F3", cluster=cl_name,
                        n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                        fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                        y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                        roi_uncond=pt.get("roi_uncond_ceil"),
                        roi_fill=pt.get("roi_fill_ceil"),
                        ci=bg.get("roi_fill_ceil"), p_value=p_pos,
                        n_clusters=bg.get("n_clusters"), status="ok")
                    TESTS.append(rec)
    log(f"  maker matched_total={matched_total} matched_arms={len(matched_store)}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)), n_matched=int(matched_total),
                n_maker_arms_matched=len(matched_store), n_maker_tests=int(
                    sum(1 for t in TESTS if t.get("kind") == "maker")),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                shadow_series=sorted(sh["series"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow_sim cache holds "
                      "NCAAB totals/spreads and NBA/NHL props only; KXNFLSPREAD/KXNFLTOTAL have "
                      "zero overlap, so no maker ROI or |Delta_AS| claim is made."))


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp pred files deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(f3_legs, f3_games, art):
    log("=== frozen_evaluator + blind_recompute on primary F3 FULL model diagnostic ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance=("F3 mapped real Kalshi KXNFLSPREAD/KXNFLTOTAL legs; "
                          "p_market=real yes ask; taker fee"))
    blind_summary = None
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds_F3.csv"
    outj = WORK / "tmp_eval_F3.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        if f3_legs is None or len(f3_legs) < 50:
            return fsum, blind_summary
        p_full = predict_f3_legs(f3_legs, f3_games, art, "FULL")
        pdf = pd.DataFrame({
            "outcome": f3_legs["y_yes"].astype(int).to_numpy(),
            "p_market": f3_legs["ya"].to_numpy(float),
            "p_model": p_full,
            "date": f3_legs["sd"].astype(str).to_numpy(),
            "gid": f3_legs["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3_legs["ticker"].astype(str).to_numpy(),
            "series": f3_legs["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NFL_KEYNUMBER_FULL_alt_all",
               "--family", "fbq490_nfl_key_number_weather_pmf", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NFL_KEYNUMBER_FULL_alt_all"
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq490_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, cpath):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Key-number diagnostic table (pre-tip regime conditioning, training seasons)
# ---------------------------------------------------------------------------
def key_number_diagnostics(games):
    h = games[games["since"].isin(ALL_HIST)
              & games["home_score"].notna() & games["away_score"].notna()].copy()
    h["margin"] = (h["home_score"] - h["away_score"]).abs()
    h["total"] = h["home_score"] + h["away_score"]
    out = []
    for rg in ["dome", "calm", "bad"]:
        z = h[h["regime"] == rg]
        if not len(z):
            continue
        rec = dict(regime=rg, n=int(len(z)),
                   mean_total=float(z["total"].mean()), sd_total=float(z["total"].std()),
                   mean_abs_margin=float(z["margin"].mean()))
        for k in [3, 6, 7, 10, 14]:
            rec[f"P_abs_margin_eq_{k}"] = float((z["margin"] == k).mean())
        rec["P_key_totals"] = float(z["total"].isin([37, 40, 41, 43, 44, 47, 48, 51]).mean())
        out.append(rec)
    # top total values pooled
    top = h["total"].value_counts().head(8)
    return dict(by_regime=out,
                top_totals=[dict(total=int(k), n=int(v), share=float(v / len(h))) for k, v in top.items()],
                n_games=int(len(h)),
                note=("Exact discrete mass by pre-tip weather regime on REG 2023-2025; "
                      "key margin numbers 3/6/7/10/14 and key totals (37/40/41/43/44/47/48/51)."))


def realvig_audit():
    con = duckdb.connect()
    try:
        game_rows = con.execute(f"""
            SELECT sport, lower(market) market, price_source, count(*) n
            FROM read_parquet('{LEGS_PATH}')
            WHERE sport = 'NFL' AND lower(market) IN ('total','spread')
            GROUP BY 1,2,3
        """).df().to_dict("records")
        tl_rows = con.execute(f"""
            SELECT count(*) n FROM read_parquet('{LEGS_PATH}')
            WHERE sport = 'NFL' AND price_source='translated_main_fair'
              AND lower(market) IN ('total','spread')
        """).fetchone()[0]
    except Exception as e:
        game_rows = []
        tl_rows = None
        log(f"realvig audit legs read warning: {e}")
    con.close()
    oh = {}
    try:
        s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        oh["events_by_sport_nfl"] = [
            dict(n=int(r[0]), date_min=r[1], date_max=r[2]) for r in
            s.execute("SELECT count(*), min(commence_time), max(commence_time) FROM events WHERE sport='NFL'").fetchall()]
        s.close()
    except Exception as e:
        oh["error"] = str(e)
    return dict(
        nfl_game_line_price_source_rows=game_rows,
        translated_main_fair_game_line_rows=int(tl_rows) if tl_rows is not None else None,
        odds_hist_game_lines_present=False,
        odds_hist_audit=oh,
        note=("fs_parlay_legs has only NFL player-prop rows (no game total/spread rows; "
              "translated_main_fair game-line rows=0). F1/F2 gate uses real closing lines from "
              "data/raw/nfl_games.csv; F3 ROI uses real Kalshi asks only. Banned translated_main_fair / "
              "zero-vig synthetic rows are never used for ROI or EDGE claims."))


def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = bh_adjust(p)
    qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = bh_adjust(p[idx])
        for i, q in zip(idx, qf):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_total = len(TESTS)
    n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS
                                         if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates():
    def is_sig_improve(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline") == "B1_market_close" and is_sig_improve(t)]
    key = lambda t: (t.get("variant"), t.get("market"), t.get("metric"),
                     t.get("band"), t.get("cluster"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)

    # F3 ROI pass: both gid and date cluster CI > 0 and q <= 0.05
    roi_tests = [t for t in TESTS if t.get("kind") in ("roi", "maker") and t.get("fold") == "F3"]
    roi_groups = {}
    for t in roi_tests:
        base_id = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base_id, {})[t.get("cluster")] = t
    both_pass = []
    gid_only = []
    for base_id, d in roi_groups.items():
        g = d.get("gid")
        dt = d.get("date")
        g_ok = bool(g and g.get("ci") and g["ci"][0] is not None and g["ci"][0] > 0
                    and g.get("q_bh") is not None and g["q_bh"] <= 0.05)
        d_ok = bool(dt and dt.get("ci") and dt["ci"][0] is not None and dt["ci"][0] > 0
                    and dt.get("q_bh") is not None and dt["q_bh"] <= 0.05)
        if g_ok and d_ok:
            both_pass.append(base_id)
        elif g_ok:
            gid_only.append(base_id)
    as_pass = []
    for t in TESTS:
        if t.get("family") == "as_reduction" and t.get("fold") == "F3" and is_sig_improve(t):
            as_pass.append(t["id"])

    hist_F1 = bool(f1_keys)
    hist_F2 = bool(f2_keys)
    edge_flag = bool(matched_hist and both_pass)
    deploy_flag = bool(matched_hist or as_pass)
    verdict = "EDGE" if edge_flag else ("DEPLOYABLE FIX" if deploy_flag else "NO EDGE")
    return dict(
        verdict=verdict, EDGE=edge_flag, DEPLOYABLE_FIX=deploy_flag,
        hist_pass_F1=hist_F1, hist_pass_F2=hist_F2,
        hist_pass_matched=bool(matched_hist),
        matched_hist_cells=[dict(variant=v, market=mk, metric=me, band=b, cluster=c)
                            for (v, mk, me, b, c) in matched_hist],
        f3_roi_pass_both=bool(both_pass), n_f3_roi_pass_both=len(both_pass),
        n_f3_roi_pass_gid_only=len(gid_only),
        f3_roi_root_pass=both_pass[:10],
        adverse_sel_reduction_pass=bool(as_pass), n_as_pass=len(as_pass),
        gate_note=("EDGE requires matched F1&F2 OOS Brier/logloss improvement vs "
                   "B1_market_close (clustered 95% CI, BH q<=0.05) AND F3 real-ask taker or "
                   "fill-conditional maker ROI with both gid & ET-date CIs >0 and q<=0.05. "
                   "DEPLOYABLE FIX requires matched F1&F2 B1 beat or |Delta_AS| reduction "
                   "with q<=0.05."))


# ---------------------------------------------------------------------------
# Reporting / artifacts
# ---------------------------------------------------------------------------
def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{v*100:.2f}%"
    return f"{v:.{nd}f}"


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def save_outputs(result):
    write_json(OUT_JSON, result)
    log(f"wrote {OUT_JSON.name}")
    r = result
    g = r["gates"]
    cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-490: NFL Alt-Spread & Alt-Total Discrete Key-Number PMF (3/6/7/10/14) "
             "Conditioned on Dome vs Wind/Temp & Pace-of-Play")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`). "
             "Research only; zero live wiring; zero bets; no API/secrets; no SQLite writes.")
    L.append("")
    L.append("## 1. Data & Fixed Walk-Forward Split")
    L.append(f"- Historical closing lines/scores/weather: `data/raw/nfl_games.csv` REG 2023-2026, "
             f"n={r['data_summary']['n_games']:,} games, scored={r['data_summary']['n_scored']:,}. "
             f"Seasons: {r['data_summary']['seasons']}.")
    L.append(f"- Causal pre-tip pace features: `data/raw/nfl_week_*.csv` team-game plays/pass-rate/"
             f"2-pt conversions, strictly prior date rolling <=10 games. "
             f"pace_spp non-null={r['data_summary']['n_pace_spp']:,}, pass_rate non-null="
             f"{r['data_summary']['n_pass_rate']:,}, two_pt_lg non-null={r['data_summary']['n_two_pt']:,}.")
    L.append(f"- Regime counts (all REG 2023-2026): {r['data_summary']['regimes']}. "
             "Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
             "F3 full Dec-2026 real Kalshi asks. Zero gid overlap; Nov 28-29 excluded.")
    L.append("")
    L.append("## 2. Discrete Key-Number PMF & Regime Diagnostics")
    L.append("Base PMF = training empirical integer-outcome residual histogram relative to the "
             "closing line (preserves exact discrete key-number spikes). Regime histograms are "
             "empirical dome / outdoor-calm / outdoor-wind-or-cold residuals shrunk to the pooled "
             "histogram (K=150); LOC and SCALE use strong-ridge (alpha=25 loc, alpha=60 variance) "
             "location/fractional-scale tilts on weather + pace features. B1_market_close = closing "
             "line location + unconditional empirical discrete residual PMF (fit on train fold only).")
    L.append("")
    knd = r["key_number_diagnostics"]
    L.append("### Exact key-number mass by regime (REG 2023-2025, training seasons)")
    rows = []
    for z in knd["by_regime"]:
        rows.append([z["regime"], z["n"], fmt(z["mean_total"], 2), fmt(z["sd_total"], 2),
                     fmt(z.get("P_abs_margin_eq_3"), 4), fmt(z.get("P_abs_margin_eq_6"), 4),
                     fmt(z.get("P_abs_margin_eq_7"), 4), fmt(z.get("P_abs_margin_eq_10"), 4),
                     fmt(z.get("P_abs_margin_eq_14"), 4), fmt(z.get("P_key_totals"), 4)])
    L.append(md_table(["regime", "n", "mean_total", "sd_total", "P|m|=3", "P|m|=6",
                       "P|m|=7", "P|m|=10", "P|m|=14", "P(key totals)"], rows))
    L.append("")
    L.append("Top totals: " + ", ".join(f"{t['total']} ({t['share']*100:.1f}%)"
                                         for t in knd["top_totals"]) + ".")
    L.append("")
    L.append("### Ridge location/scale coefficients (final fit on 2023-2025)")
    coef_rows = []
    for market in ["total", "margin"]:
        cf = r["final_model_coefs"][market]
        for fname, b_loc, b_var in cf["rows"]:
            coef_rows.append([market, fname, fmt(b_loc, 4), fmt(b_var, 4)])
    L.append(md_table(["market", "feature", "loc_coef", "var_coef"], coef_rows))
    L.append("")
    L.append("## 3. F1/F2 OOS Scoring vs B1_market_close (clustered 95% CI, BH q)")
    L.append(f"- Hist formal tests={r['multiplicity']['n_tests']} total; BH<=0.05="
             f"{r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}.")
    L.append(f"- Hist pass F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched={g['hist_pass_matched']} "
             f"cells={len(g['matched_hist_cells'])}.")
    hsum = r["hist_summaries"]
    rows = []
    for fold in ["F1", "F2"]:
        for market in ["total", "spread"]:
            for variant in HIST_VARIANTS:
                z = [x for x in hsum if x["fold"] == fold and x["market"] == market
                     and x["variant"] == variant]
                if z:
                    x = z[0]
                    rows.append([fold, market, variant, x["n_legs"], fmt(x["brier"], 5),
                                 fmt(x["brier_b1"], 5), fmt(x["delta_brier"], 5),
                                 fmt(x["delta_logloss"], 5)])
    L.append(md_table(["fold", "market", "variant", "n_alt_legs", "brier", "brier_B1",
                       "delta_brier", "delta_logloss"], rows))
    L.append("")
    L.append("### BH<=0.10 hist cells (improvement = delta<0)")
    cells = sorted([t for t in r["tests"] if t.get("part") == "hist"
                    and t.get("q_bh") is not None and t["q_bh"] <= 0.10],
                   key=lambda x: x["q_bh"])[:25]
    if cells:
        L.append(md_table(["id", "n", "delta", "CI", "p", "q_BH"],
                          [[t["id"], t["n"], fmt(t["delta"], 5),
                            f"[{fmt(t['ci'][0],5)},{fmt(t['ci'][1],5)}]",
                            fmt(t["p_value"], 4), fmt(t["q_bh"], 4)] for t in cells]))
    else:
        L.append("- No hist cell reached q_BH<=0.10.")
    L.append("")
    L.append("## 4. F3 Dec-2026 Real Kalshi Asks (full coverage gate, ET slate_date)")
    L.append(f"- F3 full coverage gate={cov['full_f3_coverage_gate']}: quote_time_log "
             f"{cov['quote_time_log']['rows']:,} rows / {cov['quote_time_log']['unique_legs']:,} legs / "
             f"{cov['quote_time_log']['et_dates']} ET dates ({cov['quote_time_log']['date_min']}.."
             f"{cov['quote_time_log']['date_max']}); results.jsonl {cov['results_jsonl']['n_rows']:,} rows / "
             f"{cov['results_jsonl']['unique_settled_dates']} dates.")
    L.append(f"- KXNFL mapping: tickers scanned={r['f3_mapping']['n_tickers_scanned']}, "
             f"game-keys {r['f3_mapping']['n_game_keys_scanned']} (unmapped={r['f3_mapping']['n_game_keys_unmapped']}, "
             f"mapped to 2026={r['f3_mapping']['n_game_keys_mapped_to_2026']}, "
             f"scored={r['f3_mapping']['n_game_keys_scored']}), dropped unsettled/no-outcome rows="
             f"{r['f3_mapping']['n_rows_dropped_outcome_unavailable']}, alt legs={r['f3_mapping']['n_alt_legs']}, "
             f"ET dates={r['f3_mapping']['n_dates']} ({r['f3_mapping']['date_min']}..{r['f3_mapping']['date_max']}).")
    L.append(f"- KXNFL series rows after filters: {r['f3_mapping']['by_series']}.")
    L.append(f"- F3 scoring tests vs B1_market_close (alt rungs, real ask bands):")
    f3s = [t for t in r["tests"] if t.get("part") == "f3" and t.get("kind") == "score"]
    if f3s:
        best = sorted(f3s, key=lambda x: x.get("q_bh") if x.get("q_bh") is not None else 9)[:15]
        L.append(md_table(["id", "n", "delta", "CI", "p", "q_BH"],
                          [[t["id"], t["n"], fmt(t["delta"], 5),
                            f"[{fmt(t['ci'][0],5)},{fmt(t['ci'][1],5)}]",
                            fmt(t["p_value"], 4), fmt(t["q_bh"], 4)] for t in best]))
    L.append("")
    L.append("### F3 real-ask taker ROI arms (exact ceil 0.07 fee; alt rungs; spread<=0.05)")
    ar = r["roi_arms"]
    arows = []
    for a in ar:
        if a.get("status") != "ok":
            continue
        arows.append([a["arm"], a["n"], a["n_games"], a["n_dates"], fmt(a["avg_price"], 3),
                      fmt(a["hit_rate"], 3), fmt(a["roi"], 4, pct=True)])
    arows = sorted(arows, key=lambda x: x[0])[:60]
    L.append(md_table(["arm", "n", "games", "dates", "avg_price", "hit_rate", "roi_post_fee"],
                      arows) if arows else "- No taker arm reached n>=20.")
    L.append(f"- F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, "
             f"gid-only={g['n_f3_roi_pass_gid_only']}); roots={g['f3_roi_root_pass']}.")
    L.append("")
    L.append("## 5. Maker Fill-Conditional Simulation & Multiplicity")
    mk = r["maker"]
    L.append(f"- maker_fill_simulator.py on `fbq404_work/shadow_sim.parquet`: score_rows="
             f"{mk.get('shadow_cache_rows')}, matched_trades={mk.get('n_matched')}, "
             f"matched_arms={mk.get('n_maker_arms_matched')}, maker_tests={mk.get('n_maker_tests')}.")
    L.append(f"- shadow_sim dates={mk.get('shadow_dates')}, series={mk.get('shadow_series')}. "
             f"{mk.get('note')}")
    L.append(f"- |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).")
    L.append(f"- Multiplicity: {r['multiplicity']['method']}; total tests="
             f"{r['multiplicity']['n_tests']}, with p={r['multiplicity']['n_with_p']}, "
             f"BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}, "
             f"family BH<=0.05={r['multiplicity']['n_family_bh_0_05']}.")
    L.append("")
    L.append("## 6. Frozen Evaluator / Blind Recompute & Guardrails")
    L.append(f"- Frozen evaluator variant: {r['frozen_evaluator'].get('variant')}; metrics="
             f"{json.dumps(sanitize(r['frozen_evaluator'].get('metrics')))}")
    L.append(f"- blind_recompute={json.dumps(sanitize(r.get('blind_recompute')))[:600]}")
    L.append(f"- Real-vig audit: {r['realvig_audit']['note']} "
             f"(translated_main_fair game-line rows="
             f"{r['realvig_audit']['translated_main_fair_game_line_rows']}).")
    L.append("- ET slate_date UTC->America/New_York joins; Nov 28-29 excluded; full multi-date "
             "Dec-2026 quote_time_log + results.jsonl coverage gate; zero SQLite writes; read-only "
             "derived inputs; no live wiring/bets/API/secrets/git push; temp prediction dumps deleted.")
    L.append("")
    L.append("## 7. Verdict & Why")
    L.append(f"- **Verdict: {g['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`).")
    L.append(f"- **{r['why_verdict']}**")
    L.append("")
    L.append("## 8. Artifacts")
    L.append(f"- Script: `{OUT_SCRIPT.name}`; Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`; "
             "5-line verified summary appended to `MASTER_FINDINGS.md`.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")

    # 5-line MASTER_FINDINGS append after verify_study_evidence PASS
    ml = r["master_lines"]
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: "
            f"{vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(ml) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    games = build_games_and_features()
    f3_legs_all, coverage, f3_mapping, res_map = load_f3_panel(games)

    hs = run_hist_decomp(games)

    # F3 games (2026 scored games that appear in F3 legs) + features from games
    f3_gids = sorted(set(f3_legs_all["gid"].astype(str))) if len(f3_legs_all) else []
    f3_games = games[games["gid"].astype(str).isin(f3_gids)].copy()
    f3_games["gid"] = f3_games["gid"].astype(str)
    f3_legs = f3_legs_all.copy()
    log(f"F3 games with features/scores={len(f3_games)} legs={len(f3_legs)} "
        f"alt_legs={int(f3_legs['alt'].sum())}")

    # final fit on all historical training seasons
    tr_final = games[games["since"].isin(ALL_HIST)
                     & games["home_score"].notna() & games["away_score"].notna()
                     & games["total_line"].notna() & games["spread_line"].notna()].copy()
    art_final = fit_model(tr_final)
    log(f"final fit n_total={len(tr_final)} " +
        "; ".join(f"{m}: resid_sd={art_final[m]['resid_sd']:.2f} loc_int={art_final[m]['loc_wx']['b0']:.3f}"
                  for m in ["total", "margin"]))

    f3_alt = f3_legs[f3_legs["alt"]].copy().reset_index(drop=True)
    run_f3_scoring(f3_alt, f3_games, art_final)
    arm_trades, arm_rows = run_f3_roi(f3_alt, f3_games, art_final)
    maker = run_maker_sim(arm_trades)
    frozen_eval, blind_recompute = run_frozen_eval(f3_alt, f3_games, art_final)

    # coefficient tables from final fit
    coefs = {}
    for market in ["total", "margin"]:
        rows = []
        lw = art_final[market]["loc_wx"]
        vw = art_final[market]["var_wx"]
        for i, fname in enumerate(FEATS_WX):
            rows.append((fname, float(lw["b"][i]), float(vw["b"][i])))
        coefs[market] = dict(intercept_loc=float(lw["b0"]), base_var=float(art_final[market]["base_var"]),
                             rows=rows)

    mult = apply_multiplicity()
    gates = compute_gates()
    knd = key_number_diagnostics(games)

    data_summary = dict(
        n_games=int(len(games)), n_scored=int((games["home_score"].notna()
                                               & games["away_score"].notna()).sum()),
        seasons={str(k): int(v) for k, v in games["since"].value_counts().sort_index().items()},
        n_pace_spp=int(games["pace_spp"].notna().sum()),
        n_pass_rate=int(games["pass_rate"].notna().sum()),
        n_two_pt=int(games["two_pt_lg"].notna().sum()),
        regimes={str(k): int(v) for k, v in games["regime"].value_counts().items()},
        note=("Pace features are strictly prior-date rolling means from nfl_week_*.csv; "
              "roof defines dome vs outdoor; temp/wind define outdoor bad-weather regime."))

    matched = gates["matched_hist_cells"]
    both = gates["n_f3_roi_pass_both"]
    if gates["EDGE"]:
        why = (f"Model matched F1&F2 OOS Brier/logloss improvement vs B1_market_close in "
               f"{len(matched)} cell(s) and delivered F3 real-ask net-of-fee ROI in {both} arm(s).")
    elif gates["DEPLOYABLE_FIX"]:
        why = (f"Model matched F1&F2 OOS Brier/logloss improvement vs B1_market_close in "
               f"{len(matched)} cell(s) (BH q<=0.05) but no F3 real-ask taker/maker arm passed "
               f"both-cluster positive ROI gate; verdict DEPLOYABLE FIX only.")
    else:
        why = ("No variant beat B1_market_close OOS on F1 & F2 Brier/logloss with clustered "
               "CI and BH q<=0.05, and no F3 real-ask alt-rung taker/maker arm passed the "
               "both-cluster positive net-of-fee ROI gate. Weather/pace/key-number adjustments "
               "do not clear the multiple-testing threshold against the strong closing-line "
               "discrete PMF baseline.")

    result = dict(
        study=STUDY, title="NFL Alt-Spread & Alt-Total Discrete Key-Number PMF conditioned on Dome vs Wind/Temp & Pace-of-Play",
        verdict=gates["verdict"], EDGE=gates["EDGE"], DEPLOYABLE_FIX=gates["DEPLOYABLE_FIX"],
        gates=gates, why_verdict=why,
        data_summary=data_summary,
        hist_summaries=hs["hist_summaries"],
        key_number_diagnostics=knd,
        final_model_coefs=coefs,
        f3_coverage=coverage,
        f3_mapping=f3_mapping,
        roi_arms=arm_rows,
        maker=maker,
        frozen_evaluator=frozen_eval,
        blind_recompute=blind_recompute,
        realvig_audit=realvig_audit(),
        multiplicity=mult,
        tests=TESTS,
        master_lines=[],
    )

    # 5-line verified summary
    hsum = hs["hist_summaries"]
    best_rows = sorted([t for t in TESTS if t.get("kind") == "score" and t.get("part") == "hist"],
                       key=lambda x: x["delta"])[:3]
    best_txt = "; ".join(
        f"{t['variant']}|{t['market']}|{t['fold']}|{t['metric']}|{t['band']} "
        f"delta={t['delta']:.5f} q={t['q_bh']:.3f}" for t in best_rows) if best_rows else "none"
    roi_ok = [a for a in arm_rows if a.get("status") == "ok"]
    best_roi = max(roi_ok, key=lambda a: a["roi"]) if roi_ok else None
    best_roi_txt = (f"{best_roi['arm']} n={best_roi['n']} ROI={best_roi['roi']*100:.2f}%"
                    if best_roi else "none")
    result["master_lines"] = [
        f"## FBQ-490 verified summary (2026-12-24)",
        f"1. **FBQ-490 NFL alt-spread/alt-total discrete key-number PMF (dome vs wind/temp & pace-of-play): "
        f"verdict={gates['verdict']}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; "
        f"B=2000 gid/ET-date bootstrap; formal tests={mult['n_tests']}, BH<=0.05={mult['n_bh_0_05']}, "
        f"Holm<=0.05={mult['n_holm_0_05']}; F3 coverage gate={coverage['full_f3_coverage_gate']}).",
        f"2. **Data/F3 coverage:** nfl_games REG 2023-2026 n={data_summary['n_games']} scored={data_summary['n_scored']} "
        f"regimes={data_summary['regimes']}; F3 quote_time_log {coverage['quote_time_log']['rows']} rows/"
        f"{coverage['quote_time_log']['unique_legs']} legs/{coverage['quote_time_log']['et_dates']} ET dates + "
        f"results.jsonl {coverage['results_jsonl']['n_rows']} rows; KXNFL mapped alt legs={f3_mapping['n_alt_legs']} "
        f"across {f3_mapping['n_game_keys_scored']} games/{f3_mapping['n_dates']} ET dates; Nov 28-29 excluded; "
        f"translated_main_fair game-line rows=0.",
        f"3. **F1/F2 OOS vs B1_market_close (real closing lines, discrete key-number PMF):** hist pass F1="
        f"{gates['hist_pass_F1']} F2={gates['hist_pass_F2']} matched={gates['hist_pass_matched']} "
        f"cells={len(matched)}; best cells={best_txt}; key-number diagnostics by regime=dome/calm/bad in JSON.",
        f"4. **F3 real Kalshi asks (alt rungs, spread<=0.05, exact ceil taker fee 0.07):** taker/maker ROI "
        f"both-cluster pass={gates['f3_roi_pass_both']} (both={both}, gid-only={gates['n_f3_roi_pass_gid_only']}); "
        f"best arm={best_roi_txt}; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
        f"(rows={maker.get('shadow_cache_rows')}, matched={maker.get('n_matched')}, overlap=0 -> no maker claim); "
        f"|Delta_AS| pass={gates['adverse_sel_reduction_pass']}.",
        f"5. **Artifacts:** script `research/freebuff_runs/{OUT_SCRIPT.name}`, JSON "
        f"`research/freebuff_runs/{OUT_JSON.name}`, MD `research/freebuff_runs/{OUT_MD.name}`; "
        f"frozen_evaluator+blind_recompute run on primary F3 FULL diagnostic (rows={frozen_eval.get('preds_rows')}) "
        f"then temp preds deleted; read-only research only; no live wiring/API/secrets/bets/git push.",
    ]

    save_outputs(result)

    # Disk hygiene: delete temp work dir/caches (no prediction dump retained)
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
        for p in [HERE / f"{STEM}_preds.csv", HERE / f"{STEM}_predictions.parquet",
                  HERE / f"{STEM}_oos_predictions.parquet"]:
            if p.exists():
                p.unlink()
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={gates['verdict']} tests={mult['n_tests']} BH<=0.05={mult['n_bh_0_05']} "
        f"elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
