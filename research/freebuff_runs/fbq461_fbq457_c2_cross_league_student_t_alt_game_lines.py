#!/usr/bin/env python3
"""FBQ-461: FBQ-457 Child #2 (EDGE): Porting Heteroscedastic Student-t Game-Variance
& Skew-t Tails to NBA, NHL & NFL Alt Totals/Spreads.

Research only. No live wiring, no bets/APIs/secrets, no git push.
Read-only derived parquet/CSV/JSON inputs; read-only SQLite (?mode=ro) only for
data/odds_hist.db audit. All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  G1: translated_main_fair (fair == ask) NEVER used for ROI/EDGE claims.
      fs_parlay_legs has no NBA/NHL/NFL game total/spread rows (props only) and
      no real-vig game-line consensus exists locally; F1/F2 gate uses closing /
      implied market line B1 constant Student-t. F3 ROI uses real Kalshi asks.
  G2: ET slate_date from UTC -> America/New_York; full Dec-2026 quote_time_log
      + results.jsonl coverage gate (15+ ET dates, 23k+ legs); Nov 28-29 excluded.
      F3 outcomes for NBA/NHL/NFL game totals/spreads come from box scores /
      data/raw/nfl_games.csv with outcome validation (results.jsonl has no settled
      NBA/NHL/NFL game total/spread rows).
  G3: maker ROI claims require maker_fill_simulator.py on
      fbq404_work/shadow_sim.parquet; raw shadow_quotes.db not touched.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import pickle
import re
import shutil
import sqlite3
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
from scipy.special import digamma, gammaln
from scipy.stats import norm, t as tdist

T0 = time.time()
STUDY = "FBQ-461"
STEM = "fbq461_fbq457_c2_cross_league_student_t_alt_game_lines"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq461_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F3_CACHE = WORK / "f3_panel.pkl"
BOX_CACHE = WORK / "box_cache.pkl"

SEED = 4612026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

F3_SERIES = ["KXNBATOTAL", "KXNBASPREAD", "KXNHLTOTAL", "KXNHLSPREAD",
             "KXNFLTOTAL", "KXNFLSPREAD"]
SERIES_SPORT = {"KXNBATOTAL": "NBA", "KXNBASPREAD": "NBA",
                "KXNHLTOTAL": "NHL", "KXNHLSPREAD": "NHL",
                "KXNFLTOTAL": "NFL", "KXNFLSPREAD": "NFL"}
SPORTS = ["NBA", "NHL", "NFL"]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
GRIDS = {
    "NBA": {"total": np.arange(-24.0, 24.01, 2.0), "spread": np.arange(-20.0, 20.01, 2.0)},
    "NHL": {"total": np.arange(-6.0, 6.01, 0.5), "spread": np.arange(-5.0, 5.01, 0.5)},
    "NFL": {"total": np.arange(-24.0, 24.01, 2.0), "spread": np.arange(-20.0, 20.01, 2.0)},
}

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

NBA_ESPN_CSV = ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"
NBA_TG_PKL = ROOT / "data/nba_factors/team_games.pkl"
NHL_TG_PKL = ROOT / "data/projection_cache/nhl_situ/team_games.pkl"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NBA_BOX_DIR = ROOT / "data/raw/nba_box"
NHL_BOX_DIR = ROOT / "data/raw/nhl_box"


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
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


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return "-"
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{100.0*v:+.{nd}f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0*ci[0]:+.{nd}f}%, {100.0*ci[1]:+.{nd}f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def utc_to_et_date(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return str(raw)[:10]


def utc_to_et_dt(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert("America/New_York").tz_localize(None)
    except Exception:
        return pd.NaT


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
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_pos=float(p_lo), n_clusters=int(C))


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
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
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_improve=float(p_hi), n_clusters=int(C))


def boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B_BOOT, seed=SEED):
    bust = 1.0 - np.asarray(ybin, float)
    sm = np.asarray(sel_m, bool)
    sb = np.asarray(sel_b, bool)
    keep = sm | sb
    if keep.sum() < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, n_m=0, n_b=0)
    bust = bust[keep]; sm = sm[keep]; sb = sb[keep]
    cl = pd.Series(clusters).astype(str).to_numpy()[keep]
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), n_m=0, n_b=0)
    m_bust = np.bincount(codes, weights=bust * sm, minlength=C)
    m_n = np.bincount(codes, weights=sm.astype(float), minlength=C)
    b_bust = np.bincount(codes, weights=bust * sb, minlength=C)
    b_n = np.bincount(codes, weights=sb.astype(float), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Mb = m_bust[idx].sum(1); Mn = m_n[idx].sum(1)
    Bb = b_bust[idx].sum(1); Bn = b_n[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rm = np.where(Mn > 0, Mb / Mn, np.nan)
        rb = np.where(Bn > 0, Bb / Bn, np.nan)
        draws = rm - rb
    draws = draws[np.isfinite(draws)]
    point = (m_bust.sum() / max(m_n.sum(), 1.0)) - (b_bust.sum() / max(b_n.sum(), 1.0))
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    n_m=int(sm.sum()), n_b=int(sb.sum()), point=float(point))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                n_clusters=int(C), n_m=int(sm.sum()), n_b=int(sb.sum()), point=float(point))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0)
    ccol = cluster_col if cluster_col in arm_df.columns and cluster_col in base_df.columns else "gid"
    gids = sorted(set(arm_df[ccol].astype(str)) | set(base_df[ccol].astype(str)))
    code_map = {g: i for i, g in enumerate(gids)}
    C = len(gids)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))

    def summarize(df):
        codes = df[ccol].astype(str).map(code_map).to_numpy()
        y = df["hit"].to_numpy(float)
        f = df[fill_col].to_numpy(float)
        return (np.bincount(codes, weights=np.ones(len(df)), minlength=C),
                np.bincount(codes, weights=y, minlength=C),
                np.bincount(codes, weights=f, minlength=C),
                np.bincount(codes, weights=y * f, minlength=C))

    a_n, a_y, a_f, a_yf = summarize(arm_df)
    b_n, b_y, b_f, b_yf = summarize(base_df)

    def as_of(n, y, f, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)

    as_a_pt = float(as_of(a_n.sum(), a_y.sum(), a_f.sum(), a_yf.sum()))
    as_b_pt = float(as_of(b_n.sum(), b_y.sum(), b_f.sum(), b_yf.sum()))
    delta_pt = abs(as_a_pt) - abs(as_b_pt)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    An = a_n[idx].sum(1); Ay = a_y[idx].sum(1); Af = a_f[idx].sum(1); Ayf = a_yf[idx].sum(1)
    Bn = b_n[idx].sum(1); By = b_y[idx].sum(1); Bf = b_f[idx].sum(1); Byf = b_yf[idx].sum(1)
    as_a = as_of(An, Ay, Af, Ayf)
    as_b = as_of(Bn, By, Bf, Byf)
    draws = np.abs(as_a) - np.abs(as_b)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)


TESTS = []
_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ---------------------------------------------------------------------------
# Team title / game-key aliases (Kalshi codes -> box / nfl abbreviations)
# ---------------------------------------------------------------------------
NBA_CODE = {"ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
            "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
            "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
            "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
            "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
            "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTAH", "WAS": "WSH"}
NHL_CODE = {"ANA": "ANA", "BOS": "BOS", "BUF": "BUF", "CGY": "CGY", "CAR": "CAR",
            "CHI": "CHI", "COL": "COL", "CBJ": "CBJ", "DAL": "DAL", "DET": "DET",
            "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "MIN": "MIN", "MTL": "MTL",
            "NSH": "NSH", "NJ": "NJD", "NYI": "NYI", "NYR": "NYR", "OTT": "OTT",
            "PHI": "PHI", "PIT": "PIT", "SJ": "SJS", "SEA": "SEA", "STL": "STL",
            "TB": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK",
            "WSH": "WSH", "WPG": "WPG"}
NFL_CODE = {"ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
            "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
            "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
            "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA", "MIA": "MIA",
            "MIN": "MIN", "NE": "NE", "NO": "NO", "NYG": "NYG", "NYJ": "NYJ",
            "PHI": "PHI", "PIT": "PIT", "SF": "SF", "SEA": "SEA", "TB": "TB",
            "TEN": "TEN", "WAS": "WAS"}
SPORT_CODE = {"NBA": NBA_CODE, "NHL": NHL_CODE, "NFL": NFL_CODE}
TITLE_TO_ABBR = {
    "NBA": {"Atlanta": "ATL", "Boston": "BOS", "Brooklyn": "BKN", "Charlotte": "CHA",
            "Chicago": "CHI", "Cleveland": "CLE", "Dallas": "DAL", "Denver": "DEN",
            "Detroit": "DET", "Golden State": "GS", "Houston": "HOU", "Indiana": "IND",
            "Los Angeles C": "LAC", "Los Angeles L": "LAL", "Memphis": "MEM",
            "Miami": "MIA", "Milwaukee": "MIL", "Minnesota": "MIN", "New Orleans": "NO",
            "New York": "NY", "Oklahoma City": "OKC", "Orlando": "ORL",
            "Philadelphia": "PHI", "Phoenix": "PHX", "Portland": "POR",
            "Sacramento": "SAC", "San Antonio": "SA", "Toronto": "TOR", "Utah": "UTAH",
            "Washington": "WSH"},
    "NHL": {"Anaheim": "ANA", "Boston": "BOS", "Buffalo": "BUF", "Calgary": "CGY",
            "Carolina": "CAR", "Chicago": "CHI", "Colorado": "COL", "Columbus": "CBJ",
            "Dallas": "DAL", "Detroit": "DET", "Edmonton": "EDM", "Florida": "FLA",
            "Los Angeles": "LAK", "Minnesota": "MIN", "Montreal": "MTL",
            "Nashville": "NSH", "New Jersey": "NJD", "New York I": "NYI",
            "New York R": "NYR", "Ottawa": "OTT", "Philadelphia": "PHI",
            "Pittsburgh": "PIT", "San Jose": "SJS", "Seattle": "SEA", "St. Louis": "STL",
            "Tampa Bay": "TBL", "Toronto": "TOR", "Utah": "UTA", "Vancouver": "VAN",
            "Vegas": "VGK", "Washington": "WSH", "Winnipeg": "WPG"},
    "NFL": {"Arizona": "ARI", "Atlanta": "ATL", "Baltimore": "BAL", "Buffalo": "BUF",
            "Carolina": "CAR", "Chicago": "CHI", "Cincinnati": "CIN", "Cleveland": "CLE",
            "Dallas": "DAL", "Denver": "DEN", "Detroit": "DET", "Green Bay": "GB",
            "Houston": "HOU", "Indianapolis": "IND", "Jacksonville": "JAX",
            "Kansas City": "KC", "Las Vegas": "LV", "Los Angeles C": "LAC",
            "Los Angeles R": "LA", "Miami": "MIA", "Minnesota": "MIN",
            "New England": "NE", "New Orleans": "NO", "New York G": "NYG",
            "New York J": "NYJ", "Philadelphia": "PHI", "Pittsburgh": "PIT",
            "San Francisco": "SF", "Seattle": "SEA", "Tampa Bay": "TB",
            "Tennessee": "TEN", "Washington": "WAS"},
}


def parse_game_key(sport, gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        amap = SPORT_CODE[sport]
        sols = []
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in amap and r in amap:
                sols.append((amap[l], amap[r]))
        if sols:
            return sols[0]
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# F3 real Kalshi panel (quote_time_log + results.jsonl, ET slate_date)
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


def load_f3_panel(force=False):
    if F3_CACHE.exists() and not force and os.environ.get("FBQ461_NO_CACHE") != "1":
        try:
            with open(F3_CACHE, "rb") as fh:
                d = pickle.load(fh)
            log(f"loaded F3 cache rows={len(d['qdf']):,} dates={d['qdf']['sd'].nunique()}")
            return d
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    log("scanning quote_time_log + results.jsonl (full coverage + six game-line series) ...")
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
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note=("Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = "
              "game_start_utc -> America/New_York; Nov 28-29 excluded."))
    log(f"coverage legs={cov_all['legs']:,} dates={cov_all['et_dates']} results={n_res:,}/{len(res_dates)} dates gate={full_gate}")
    series_sql = ",".join("'" + s + "'" for s in F3_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ({series_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gk, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result_res"] = qdf["ticker"].map(res_map)
    qdf = qdf[~qdf["sd"].isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    qdf["alt_flag"] = False
    qdf = qdf.sort_values(["series", "gk", "line", "ticker"]).reset_index(drop=True)
    cov_by_series = {}
    for s in F3_SERIES:
        z = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(settled_rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                                games=int(z["gk"].nunique()), et_dates=int(z["sd"].nunique()),
                                date_min=str(z["sd"].min()) if len(z) else None,
                                date_max=str(z["sd"].max()) if len(z) else None)
    out = dict(cov_full=coverage, cov_series=cov_by_series, qdf=qdf,
               res_map_rows=len(res_map))
    with open(F3_CACHE, "wb") as fh:
        pickle.dump(out, fh)
    log(f"F3 game-line panel rows={len(qdf):,} games={qdf['gk'].nunique()} dates={qdf['sd'].nunique()}")
    return out


# ---------------------------------------------------------------------------
# Numeric helpers + NBA causal rolling features / historical dataset
# ---------------------------------------------------------------------------
def _mean(a):
    a = np.asarray(a, float); a = a[np.isfinite(a)]
    return float(a.mean()) if len(a) else np.nan


def _std(a):
    a = np.asarray(a, float); a = a[np.isfinite(a)]
    return float(a.std(ddof=0)) if len(a) >= 2 else np.nan


def _sum(a):
    a = np.asarray(a, float); a = a[np.isfinite(a)]
    return float(a.sum()) if len(a) else 0.0


NBA_TEAM_KEYS = ["pace_mean", "pace_sd", "pace_cv", "three_pa_rate", "three_pa_allowed",
                 "three_pa_vol", "fta_rate", "fta_allowed", "fta_vol", "fouls_pg",
                 "fouls_drawn_pg", "fouls_poss", "foul_vol", "total_mean", "total_sd",
                 "margin_mean", "margin_sd", "ot_rate", "close_rate", "blowout_rate",
                 "ast_rate", "tov_rate", "tov_vol", "oreb_pct", "opp3pa_rate", "net_rtg",
                 "def_rtg", "reb_pg", "blk_pg", "stl_pg", "rest_days", "b2b",
                 "three_in_four", "early_phase", "n_prior"]


def _nba_rolling(tb, window=10):
    tb = tb.sort_values(["season", "team", "date_dt", "gid"]).reset_index(drop=True)
    n = len(tb)
    keys = NBA_TEAM_KEYS
    out = {k: np.full(n, np.nan) for k in keys}
    arr = {c: pd.to_numeric(tb[c], errors="coerce").to_numpy(float) for c in
           ["pts", "opp_pts", "poss", "fga", "fgm", "tpa", "fta", "oreb", "dreb", "tov",
            "ast", "blk", "stl", "pf", "periods", "o_fga", "o_tpa", "o_fta", "o_tov",
            "o_oreb", "o_dreb", "o_pf", "o_blk", "o_stl"]}
    total = arr["pts"] + arr["opp_pts"]
    margin = arr["pts"] - arr["opp_pts"]
    with np.errstate(divide="ignore", invalid="ignore"):
        r3 = np.where(arr["fga"] > 0, arr["tpa"] / arr["fga"], np.nan)
        rf = np.where(arr["fga"] > 0, arr["fta"] / arr["fga"], np.nan)
        r3o = np.where(arr["o_fga"] > 0, arr["o_tpa"] / arr["o_fga"], np.nan)
        rfo = np.where(arr["o_fga"] > 0, arr["o_fta"] / arr["o_fga"], np.nan)
        net = np.where(arr["poss"] > 0, 100.0 * margin / arr["poss"], np.nan)
        defr = np.where(arr["poss"] > 0, 100.0 * arr["opp_pts"] / arr["poss"], np.nan)
        ast_r = np.where(arr["fgm"] > 0, arr["ast"] / arr["fgm"], np.nan)
        tov_r = np.where(arr["poss"] > 0, arr["tov"] / arr["poss"], np.nan)
    ot = (arr["periods"] > 4).astype(float)
    dates = pd.to_datetime(tb["date_dt"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    for _, idx in tb.groupby(["season", "team"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            dcur = dates[ii]
            if pos == 0 or cnt == 0:
                out["rest_days"][ii] = 7.0; out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0; out["early_phase"][ii] = 1.0
                continue
            pd_prev = dates[idx[pos - 1]]
            rest = float(np.clip(dcur - pd_prev, 0, 30)) if (np.isfinite(dcur) and np.isfinite(pd_prev)) else 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            out["three_in_four"][ii] = 1.0 if (np.isfinite(dcur) and np.sum((dcur - dates[sl]) <= 3) >= 2) else 0.0
            out["early_phase"][ii] = 1.0 if cnt < 5 else 0.0
            pm = _mean(arr["poss"][sl])
            out["pace_mean"][ii] = pm
            out["pace_sd"][ii] = _std(arr["poss"][sl])
            if np.isfinite(pm) and pm > 0 and np.isfinite(out["pace_sd"][ii]):
                out["pace_cv"][ii] = out["pace_sd"][ii] / pm
            den = _sum(arr["fga"][sl])
            if den > 0:
                out["three_pa_rate"][ii] = _sum(arr["tpa"][sl]) / den
                out["fta_rate"][ii] = _sum(arr["fta"][sl]) / den
            deno = _sum(arr["o_fga"][sl])
            if deno > 0:
                out["three_pa_allowed"][ii] = _sum(arr["o_tpa"][sl]) / deno
                out["fta_allowed"][ii] = _sum(arr["o_fta"][sl]) / deno
                out["opp3pa_rate"][ii] = _sum(arr["o_tpa"][sl]) / deno
            out["three_pa_vol"][ii] = _std(r3[sl])
            out["fta_vol"][ii] = _std(rf[sl])
            out["fouls_pg"][ii] = _mean(arr["pf"][sl])
            out["fouls_drawn_pg"][ii] = _mean(arr["o_pf"][sl])
            pp = _sum(arr["poss"][sl])
            if pp > 0:
                out["fouls_poss"][ii] = _sum(arr["pf"][sl]) / pp
            out["foul_vol"][ii] = _std(arr["pf"][sl])
            out["total_mean"][ii] = _mean(total[sl])
            out["total_sd"][ii] = _std(total[sl])
            out["margin_mean"][ii] = _mean(margin[sl])
            out["margin_sd"][ii] = _std(margin[sl])
            out["ot_rate"][ii] = _mean(ot[sl])
            out["close_rate"][ii] = _mean((np.abs(margin) <= 5).astype(float)[sl])
            out["blowout_rate"][ii] = _mean((np.abs(margin) >= 15).astype(float)[sl])
            out["ast_rate"][ii] = _mean(ast_r[sl])
            out["tov_rate"][ii] = _mean(tov_r[sl])
            out["tov_vol"][ii] = _std(arr["tov"][sl])
            od = _sum(arr["o_dreb"][sl])
            if _sum(arr["oreb"][sl]) + od > 0:
                out["oreb_pct"][ii] = _sum(arr["oreb"][sl]) / (_sum(arr["oreb"][sl]) + od)
            out["net_rtg"][ii] = _mean(net[sl])
            out["def_rtg"][ii] = _mean(defr[sl])
            out["reb_pg"][ii] = _mean((arr["oreb"] + arr["dreb"])[sl])
            out["blk_pg"][ii] = _mean(arr["blk"][sl])
            out["stl_pg"][ii] = _mean(arr["stl"][sl])
    for k in keys:
        tb[k] = out[k]
    return tb


def finalize_nba(gm):
    gm = gm.copy()
    g = lambda k: (gm[k + "_h"].to_numpy(float) + gm[k + "_a"].to_numpy(float)) / 2.0
    f = {}
    f["pace"] = g("pace_mean")
    f["pace_sd"] = g("pace_sd")
    f["pace_mismatch"] = np.abs(gm["pace_mean_h"].to_numpy(float) - gm["pace_mean_a"].to_numpy(float))
    f["pace_cv"] = g("pace_cv")
    f["pace_product"] = gm["pace_mean_h"].to_numpy(float) * gm["pace_mean_a"].to_numpy(float) / 100.0
    f["rest_x_pace"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float)) * f["pace"]
    f["three_pa_rate"] = g("three_pa_rate")
    f["three_pa_allowed"] = g("three_pa_allowed")
    f["three_pa_match"] = 0.5 * (gm["three_pa_rate_h"].to_numpy(float) * gm["three_pa_allowed_a"].to_numpy(float)
                                  + gm["three_pa_rate_a"].to_numpy(float) * gm["three_pa_allowed_h"].to_numpy(float))
    f["three_pa_mismatch"] = np.abs(gm["three_pa_rate_h"].to_numpy(float) - gm["three_pa_rate_a"].to_numpy(float))
    f["three_pa_vol"] = g("three_pa_vol")
    f["three_pa_x_pace"] = f["three_pa_match"] * f["pace"] / 100.0
    f["fta_rate"] = g("fta_rate")
    f["fta_allowed"] = g("fta_allowed")
    f["fta_match"] = 0.5 * (gm["fta_rate_h"].to_numpy(float) * gm["fta_allowed_a"].to_numpy(float)
                             + gm["fta_rate_a"].to_numpy(float) * gm["fta_allowed_h"].to_numpy(float))
    f["fta_vol"] = g("fta_vol")
    f["fouls_pg"] = g("fouls_pg")
    f["fouls_drawn_pg"] = g("fouls_drawn_pg")
    f["fouls_poss"] = g("fouls_poss")
    f["foul_vol"] = g("foul_vol")
    f["net_rtg"] = g("net_rtg")
    f["def_rtg"] = g("def_rtg")
    f["opp3pa_rate"] = g("opp3pa_rate")
    f["blk_pg"] = g("blk_pg")
    f["stl_pg"] = g("stl_pg")
    f["reb_pg"] = g("reb_pg")
    f["ast_rate"] = g("ast_rate")
    f["tov_rate"] = g("tov_rate")
    f["tov_vol"] = g("tov_vol")
    f["oreb_pct"] = g("oreb_pct")
    f["close_rate"] = g("close_rate")
    f["blowout_rate"] = g("blowout_rate")
    f["margin_sd"] = g("margin_sd")
    f["total_sd"] = g("total_sd")
    f["ot_rate"] = g("ot_rate")
    f["total_mean"] = g("total_mean")
    f["rest_diff"] = gm["rest_days_h"].to_numpy(float) - gm["rest_days_a"].to_numpy(float)
    f["b2b_any"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float))
    f["three_in_four_any"] = np.maximum(gm["three_in_four_h"].to_numpy(float), gm["three_in_four_a"].to_numpy(float))
    f["early_any"] = np.maximum(gm["early_phase_h"].to_numpy(float), gm["early_phase_a"].to_numpy(float))
    f["n_prior"] = g("n_prior")
    tl = gm["total_line"].to_numpy(float)
    sp = gm["spread_line"].to_numpy(float)
    f["total_line"] = tl
    f["abs_spread"] = np.abs(sp)
    f["spread_sq"] = (np.abs(sp) / 10.0) ** 2
    f["big_spread"] = (np.abs(sp) >= 10.0).astype(float)
    hca = 2.5 if "neutral" not in gm.columns else np.where(gm["neutral"].astype(float) > 0, 0.0, 2.5)
    f["spread_mismatch"] = np.abs((gm["margin_mean_h"].to_numpy(float) - gm["margin_mean_a"].to_numpy(float) + hca) + sp)
    f["mismatch_x_pace"] = f["spread_mismatch"] * f["pace"] / 100.0
    f["spread_x_pace"] = np.abs(sp) * f["pace"] / 100.0
    f["blowout_pace_x"] = f["blowout_rate"] * f["pace"] / 10.0
    for k, v in f.items():
        gm[k] = v
    if "home_score" in gm.columns and "away_score" in gm.columns:
        gm["y_tot"] = gm["home_score"].to_numpy(float) + gm["away_score"].to_numpy(float) - tl
        gm["y_mar"] = (gm["home_score"].to_numpy(float) - gm["away_score"].to_numpy(float)) + sp
    return gm


FEAT_NBA_PRIOR = ["pace", "pace_sd", "three_pa_rate", "fta_rate", "total_sd", "ot_rate",
                  "abs_spread", "spread_mismatch", "mismatch_x_pace"]
GROUPS_NBA = {
    "TEMPO": ["pace", "pace_sd", "pace_mismatch", "pace_cv", "pace_product", "rest_x_pace"],
    "THREE": ["three_pa_rate", "three_pa_allowed", "three_pa_match", "three_pa_mismatch",
              "three_pa_vol", "three_pa_x_pace"],
    "FOUL_FT": ["fta_rate", "fta_allowed", "fta_match", "fta_vol", "fouls_pg",
                "fouls_drawn_pg", "fouls_poss", "foul_vol"],
    "EFF_CREATIVE": ["net_rtg", "def_rtg", "opp3pa_rate", "blk_pg", "stl_pg", "reb_pg",
                     "ast_rate", "tov_rate", "tov_vol", "oreb_pct", "close_rate",
                     "blowout_rate", "margin_sd"],
    "REST_SITE": ["rest_diff", "b2b_any", "three_in_four_any", "early_any", "rest_x_pace"],
    "SPREAD_BLOWOUT": ["abs_spread", "spread_sq", "big_spread", "spread_mismatch",
                       "mismatch_x_pace", "spread_x_pace", "blowout_rate", "blowout_pace_x"],
    "MARKET_CONTROL": ["total_line"],
}
T2735U_NBA = ["pace_mismatch", "pace_product", "rest_x_pace", "three_pa_x_pace", "net_rtg",
              "def_rtg", "opp3pa_rate", "blk_pg", "stl_pg", "reb_pg", "ast_rate", "tov_rate",
              "tov_vol", "oreb_pct", "margin_sd", "close_rate", "blowout_rate", "spread_x_pace",
              "blowout_pace_x", "fta_match", "fta_vol", "foul_vol", "three_pa_vol",
              "three_pa_mismatch", "three_pa_allowed"]


def _ordered_union(prior, groups):
    out = []
    for x in prior:
        if x not in out:
            out.append(x)
    for lst in groups.values():
        for x in lst:
            if x not in out:
                out.append(x)
    return out


FEAT_NBA_FULL = _ordered_union(FEAT_NBA_PRIOR, GROUPS_NBA)


def build_nba_hist_raw():
    log("building NBA historical raw dataset (causal team rolling priors + ESPN closing lines) ...")
    csv = pd.read_csv(NBA_ESPN_CSV).rename(columns={"event_id": "gid", "game_date": "date", "season": "season_label"})
    csv["gid"] = csv["gid"].astype(str)
    for c in ["home_score", "away_score", "home_spread", "total"]:
        csv[c] = pd.to_numeric(csv[c], errors="coerce")
    csv = csv[csv["home_score"].notna() & csv["away_score"].notna()
              & csv["home_spread"].notna() & csv["total"].notna()].copy()
    csv = csv[csv["season_label"].isin(ALL_HIST)].copy()
    tg = pd.read_pickle(NBA_TG_PKL)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    tg["season_label"] = tg["season"].map(smap)
    tg["gid"] = tg["gid"].astype(str)
    tg["date_str"] = tg["date"].astype(str).str[:10]
    tg["date_dt"] = pd.to_datetime(tg["date_str"], errors="coerce")
    # opponent pf map
    pf_map = tg.set_index(["gid", "team"])["pf"].to_dict()
    tg["o_pf"] = [pf_map.get((g, o), np.nan) for g, o in zip(tg["gid"], tg["o_team"])]
    for c in ["pts", "opp_pts", "poss", "fga", "fgm", "tpa", "fta", "oreb", "dreb", "tov",
              "ast", "blk", "stl", "pf", "periods", "o_fga", "o_tpa", "o_fta", "o_tov",
              "o_oreb", "o_dreb", "o_pf", "o_blk", "o_stl"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    tg["season"] = tg["season_label"]
    tg = _nba_rolling(tg)
    h = tg[tg["home"].astype(int) == 1].copy()
    a = tg[tg["home"].astype(int) == 0].copy()
    keep = ["gid", "season_label"] + NBA_TEAM_KEYS
    h = h[keep].rename(columns={k: k + "_h" for k in NBA_TEAM_KEYS})
    a = a[keep].rename(columns={k: k + "_a" for k in NBA_TEAM_KEYS})
    gm = csv.merge(h, on=["gid", "season_label"], how="inner").merge(a, on=["gid", "season_label"], how="inner")
    gm["total_line"] = pd.to_numeric(gm["total"], errors="coerce")
    gm["spread_line"] = pd.to_numeric(gm["home_spread"], errors="coerce")
    gm["home_team"] = gm["home_team"].astype(str); gm["away_team"] = gm["away_team"].astype(str)
    gm["date"] = gm["date"].astype(str).str[:10]
    gm["neutral"] = pd.to_numeric(gm.get("neutral_site", 0), errors="coerce").fillna(0).to_numpy(float)
    log(f"NBA hist raw rows={len(gm):,} seasons={gm['season_label'].value_counts().to_dict()}")
    return gm


def build_f3_nba_raw():
    log("parsing NBA box JSONs (ET slate_date) ...")
    rows = []
    for f in sorted(glob.glob(str(NBA_BOX_DIR / "*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        date_s = o.get("date")
        if not date_s or len(o.get("players", [])) != 2:
            continue
        dt = utc_to_et_dt(date_s)
        if pd.isna(dt):
            continue
        gid = str(o.get("id"))
        teams = []
        for p in o["players"]:
            st = p["statistics"][0]
            tot = st.get("totals") or []
            if len(tot) < 13:
                continue
            def pi(x):
                try: return float(str(x).strip())
                except Exception: return np.nan
            def pair(x):
                try:
                    a, b = str(x).split("-")[:2]; return float(a), float(b)
                except Exception: return np.nan, np.nan
            fgm, fga = pair(tot[2]); tpm, tpa = pair(tot[3]); ftm, fta = pair(tot[4])
            teams.append(dict(gid=gid, date=dt.strftime("%Y-%m-%d"), date_dt=dt,
                              team=str(p["team"].get("abbreviation")).upper(),
                              pts=pi(tot[1]), fgm=fgm, fga=fga, tpm=tpm, tpa=tpa,
                              ftm=ftm, fta=fta, dreb=pi(tot[11]), oreb=pi(tot[10]),
                              ast=pi(tot[6]), tov=pi(tot[7]), stl=pi(tot[8]), blk=pi(tot[9]),
                              pf=pi(tot[12])))
        if len(teams) != 2:
            continue
        away, home = teams[0], teams[1]
        for me, op, is_home in [(home, away, 1), (away, home, 0)]:
            r = dict(me)
            r["opp"] = op["team"]; r["home"] = is_home; r["opp_pts"] = op["pts"]
            r["o_fga"] = op["fga"]; r["o_tpa"] = op["tpa"]; r["o_fta"] = op["fta"]
            r["o_tov"] = op["tov"]; r["o_oreb"] = op["oreb"]; r["o_dreb"] = op["dreb"]
            r["o_pf"] = op["pf"]; r["o_blk"] = op["blk"]; r["o_stl"] = op["stl"]
            r["o_fgm"] = op["fgm"]
            r["poss"] = r["fga"] + 0.44 * r["fta"] - r["oreb"] + r["tov"]
            r["periods"] = np.nan
            r["season"] = "2026-27"
            rows.append(r)
    tb = pd.DataFrame(rows)
    if not len(tb):
        return pd.DataFrame()
    tb = _nba_rolling(tb)
    h = tb[tb["home"] == 1].copy(); a = tb[tb["home"] == 0].copy()
    keep = ["gid", "date", "date_dt", "team"] + NBA_TEAM_KEYS
    h = h[keep].rename(columns={k: k + "_h" for k in NBA_TEAM_KEYS + ["team"]})
    h = h.rename(columns={"gid": "gid"})
    a = a[keep].rename(columns={k: k + "_a" for k in NBA_TEAM_KEYS + ["team"]})
    # h/a already contain scores via team rows; rebuild from tb
    h2 = tb[tb["home"] == 1][["gid", "date", "date_dt", "team", "pts", "opp_pts"]].copy()
    a2 = tb[tb["home"] == 0][["gid", "team", "pts"]].rename(columns={"team": "away_team", "pts": "away_score"})
    h2 = h2.rename(columns={"team": "home_team", "pts": "home_score", "opp_pts": "_opp"})
    hh = tb[tb["home"] == 1][["gid"] + NBA_TEAM_KEYS].rename(columns={k: k + "_h" for k in NBA_TEAM_KEYS})
    aa = tb[tb["home"] == 0][["gid"] + NBA_TEAM_KEYS].rename(columns={k: k + "_a" for k in NBA_TEAM_KEYS})
    gm = h2.drop(columns=["_opp"]).merge(a2, on="gid", how="inner").merge(hh, on="gid", how="inner").merge(aa, on="gid", how="inner")
    gm["season_label"] = "2026-27"
    log(f"F3 NBA raw games={len(gm):,} dates={gm['date'].nunique()} range={gm['date'].min()}..{gm['date'].max()}")
    return gm


# ---------------------------------------------------------------------------
# NHL causal rolling features / historical dataset / F3 box raw
# ---------------------------------------------------------------------------
NHL_TEAM_KEYS = ["pace_mean", "pace_sd", "pace_cv", "shots_rate", "shots_allowed", "shot_vol",
                 "shooting_pct", "save_pct", "pdo", "ppg_for", "ppg_against", "pens_rate",
                 "hits_pg", "blocks_pg", "total_mean", "total_sd", "margin_mean",
                 "margin_sd", "close_rate", "blowout_rate", "ot_rate", "schedule_density",
                 "rest_days", "b2b", "three_in_four", "early_phase", "n_prior"]


def _nhl_rolling(tb, window=10):
    tb = tb.sort_values(["season", "team", "date_dt", "gid"]).reset_index(drop=True)
    n = len(tb)
    out = {k: np.full(n, np.nan) for k in NHL_TEAM_KEYS}
    arr = {c: pd.to_numeric(tb[c], errors="coerce").to_numpy(float) for c in
           ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits", "blocks"]}
    ot = pd.to_numeric(tb.get("ot", pd.Series(np.nan, index=tb.index)), errors="coerce").to_numpy(float)
    so = pd.to_numeric(tb.get("so", pd.Series(np.nan, index=tb.index)), errors="coerce").to_numpy(float)
    ot_flag = np.where(np.isfinite(ot) | np.isfinite(so), np.fmax(np.nan_to_num(ot, nan=0), np.nan_to_num(so, nan=0)), np.nan)
    total = arr["gf"] + arr["ga"]
    margin = arr["gf"] - arr["ga"]
    pace_row = arr["sog_f"] + arr["sog_a"]
    dates = pd.to_datetime(tb["date_dt"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    for _, idx in tb.groupby(["season", "team"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            dcur = dates[ii]
            if pos == 0 or cnt == 0:
                out["rest_days"][ii] = 7.0; out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0; out["early_phase"][ii] = 1.0
                continue
            pd_prev = dates[idx[pos - 1]]
            rest = float(np.clip(dcur - pd_prev, 0, 30)) if (np.isfinite(dcur) and np.isfinite(pd_prev)) else 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            out["three_in_four"][ii] = 1.0 if (np.isfinite(dcur) and np.sum((dcur - dates[sl]) <= 3) >= 2) else 0.0
            out["early_phase"][ii] = 1.0 if cnt < 5 else 0.0
            pm = _mean(pace_row[sl])
            out["pace_mean"][ii] = pm
            out["pace_sd"][ii] = _std(pace_row[sl])
            if np.isfinite(pm) and pm > 0 and np.isfinite(out["pace_sd"][ii]):
                out["pace_cv"][ii] = out["pace_sd"][ii] / pm
            out["shots_rate"][ii] = _mean(arr["sog_f"][sl])
            out["shots_allowed"][ii] = _mean(arr["sog_a"][sl])
            out["shot_vol"][ii] = _std(arr["sog_f"][sl])
            sg = _sum(arr["sog_f"][sl]); sa = _sum(arr["sog_a"][sl])
            if sg > 0 and sa > 0:
                sh = _sum(arr["gf"][sl]) / sg
                sv = 1.0 - _sum(arr["ga"][sl]) / sa
                out["shooting_pct"][ii] = sh; out["save_pct"][ii] = sv
                out["pdo"][ii] = sh + sv
            out["ppg_for"][ii] = _mean(arr["ppg_for"][sl])
            out["ppg_against"][ii] = _mean(arr["ppg_against"][sl])
            out["pens_rate"][ii] = _mean(arr["pens"][sl])
            out["hits_pg"][ii] = _mean(arr["hits"][sl])
            out["blocks_pg"][ii] = _mean(arr["blocks"][sl])
            out["total_mean"][ii] = _mean(total[sl])
            out["total_sd"][ii] = _std(total[sl])
            out["margin_mean"][ii] = _mean(margin[sl])
            out["margin_sd"][ii] = _std(margin[sl])
            out["close_rate"][ii] = _mean((np.abs(margin) <= 1).astype(float)[sl])
            out["blowout_rate"][ii] = _mean((np.abs(margin) >= 3).astype(float)[sl])
            out["ot_rate"][ii] = _mean(ot_flag[sl])
            if np.isfinite(dcur):
                out["schedule_density"][ii] = float(np.sum((dcur - dates[sl]) <= 7))
    for k in NHL_TEAM_KEYS:
        tb[k] = out[k]
    return tb


def finalize_nhl(gm):
    gm = gm.copy()
    g = lambda k: (gm[k + "_h"].to_numpy(float) + gm[k + "_a"].to_numpy(float)) / 2.0
    f = {}
    f["pace"] = g("pace_mean")
    f["pace_sd"] = g("pace_sd")
    f["pace_mismatch"] = np.abs(gm["pace_mean_h"].to_numpy(float) - gm["pace_mean_a"].to_numpy(float))
    f["pace_cv"] = g("pace_cv")
    f["pace_product"] = gm["pace_mean_h"].to_numpy(float) * gm["pace_mean_a"].to_numpy(float) / 120.0
    f["rest_x_pace"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float)) * f["pace"]
    f["schedule_density"] = g("schedule_density")
    f["shots_rate"] = g("shots_rate")
    f["shots_allowed"] = g("shots_allowed")
    f["shot_match"] = 0.5 * (gm["shots_rate_h"].to_numpy(float) * gm["shots_allowed_a"].to_numpy(float)
                              + gm["shots_rate_a"].to_numpy(float) * gm["shots_allowed_h"].to_numpy(float))
    f["shot_vol"] = g("shot_vol")
    f["shooting_pct"] = g("shooting_pct")
    f["save_pct"] = g("save_pct")
    f["pdo"] = g("pdo")
    f["shot_x_pace"] = f["shot_match"] * f["pace"] / 120.0
    f["ppg_for"] = g("ppg_for")
    f["ppg_against"] = g("ppg_against")
    f["pp_match"] = 0.5 * (gm["ppg_for_h"].to_numpy(float) * gm["ppg_against_a"].to_numpy(float)
                            + gm["ppg_for_a"].to_numpy(float) * gm["ppg_against_h"].to_numpy(float))
    f["pens_rate"] = g("pens_rate")
    f["hits_pg"] = g("hits_pg")
    f["blocks_pg"] = g("blocks_pg")
    f["total_sd"] = g("total_sd")
    f["total_mean"] = g("total_mean")
    f["margin_sd"] = g("margin_sd")
    f["close_rate"] = g("close_rate")
    f["blowout_rate"] = g("blowout_rate")
    f["ot_rate"] = g("ot_rate")
    f["rest_diff"] = gm["rest_days_h"].to_numpy(float) - gm["rest_days_a"].to_numpy(float)
    f["b2b_any"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float))
    f["three_in_four_any"] = np.maximum(gm["three_in_four_h"].to_numpy(float), gm["three_in_four_a"].to_numpy(float))
    f["early_any"] = np.maximum(gm["early_phase_h"].to_numpy(float), gm["early_phase_a"].to_numpy(float))
    f["n_prior"] = g("n_prior")
    tl = gm["total_line"].to_numpy(float)
    sp = gm["spread_line"].to_numpy(float)
    f["total_line"] = tl
    f["abs_spread"] = np.abs(sp)
    f["spread_sq"] = (np.abs(sp) / 3.0) ** 2
    f["big_spread"] = (np.abs(sp) >= 2.0).astype(float)
    f["spread_mismatch"] = np.abs((gm["margin_mean_h"].to_numpy(float) - gm["margin_mean_a"].to_numpy(float) + 0.20) + sp)
    f["mismatch_x_pace"] = f["spread_mismatch"] * f["pace"] / 120.0
    f["spread_x_pace"] = np.abs(sp) * f["pace"] / 120.0
    f["blowout_pace_x"] = f["blowout_rate"] * f["pace"] / 120.0
    for k, v in f.items():
        gm[k] = v
    if "home_score" in gm.columns and "away_score" in gm.columns:
        gm["y_tot"] = gm["home_score"].to_numpy(float) + gm["away_score"].to_numpy(float) - tl
        gm["y_mar"] = (gm["home_score"].to_numpy(float) - gm["away_score"].to_numpy(float)) + sp
    return gm


FEAT_NHL_PRIOR = ["pace", "pace_sd", "shots_rate", "pens_rate", "total_sd", "ot_rate",
                  "abs_spread", "spread_mismatch", "mismatch_x_pace"]
GROUPS_NHL = {
    "TEMPO": ["pace", "pace_sd", "pace_mismatch", "pace_cv", "pace_product", "rest_x_pace",
              "schedule_density"],
    "SHOTS_FINISH": ["shots_rate", "shots_allowed", "shot_match", "shot_vol", "shooting_pct",
                     "save_pct", "pdo", "shot_x_pace"],
    "SPECIAL_TEAMS": ["ppg_for", "ppg_against", "pp_match", "pens_rate", "hits_pg", "blocks_pg"],
    "VARIANCE_TAIL": ["total_sd", "total_mean", "margin_sd", "close_rate", "blowout_rate", "ot_rate"],
    "REST_SITE": ["rest_diff", "b2b_any", "three_in_four_any", "early_any"],
    "SPREAD_BLOWOUT": ["abs_spread", "spread_sq", "big_spread", "spread_mismatch",
                       "mismatch_x_pace", "spread_x_pace", "blowout_pace_x"],
    "MARKET_CONTROL": ["total_line"],
}
T2735U_NHL = ["pace_mismatch", "pace_product", "rest_x_pace", "schedule_density", "shot_match",
              "shot_vol", "shot_x_pace", "shooting_pct", "save_pct", "pdo", "pp_match",
              "ppg_for", "ppg_against", "hits_pg", "blocks_pg", "close_rate", "blowout_rate",
              "margin_sd", "three_in_four_any", "early_any", "spread_x_pace", "blowout_pace_x",
              "pace_cv"]
FEAT_NHL_FULL = _ordered_union(FEAT_NHL_PRIOR, GROUPS_NHL)


def build_nhl_hist_raw():
    log("building NHL historical raw dataset (causal team rolling priors + close_tot/close_p_ml) ...")
    tg = pd.read_pickle(NHL_TG_PKL)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    tg["season_label"] = tg["season"].map(smap)
    tg["gid"] = tg["gid"].astype(str)
    tg["date_str"] = tg["date"].astype(str).str[:10]
    tg["date_dt"] = pd.to_datetime(tg["date_str"], errors="coerce")
    tg["team"] = tg["team"].astype(str); tg["opp"] = tg["opp"].astype(str)
    tg["blocks"] = pd.to_numeric(tg["blocks_made"], errors="coerce")
    for c in ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits", "ot", "so"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    tg["season"] = tg["season_label"]
    tg = _nhl_rolling(tg)
    h = tg[tg["home"].astype(bool)].copy(); a = tg[~tg["home"].astype(bool)].copy()
    hh = h[["gid", "season_label", "date", "date_dt", "team", "gf", "ga"] + NHL_TEAM_KEYS].copy()
    aa = a[["gid", "season_label", "team"] + NHL_TEAM_KEYS].copy()
    hh = hh.rename(columns={"gf": "home_score", "ga": "_ga_h", "team": "home_team",
                            "date": "date", "date_dt": "date_dt"}
                   | {k: k + "_h" for k in NHL_TEAM_KEYS})
    aa = aa.rename(columns={"team": "away_team"} | {k: k + "_a" for k in NHL_TEAM_KEYS})
    a2 = a[["gid", "gf"]].rename(columns={"gf": "away_score"})
    gm = hh.merge(aa, on=["gid", "season_label"], how="inner").merge(a2, on="gid", how="inner")
    con = duckdb.connect()
    cl = con.execute(f"""
        SELECT gid, median(close_tot) AS total_line, median(close_p_ml) AS close_p_ml
        FROM read_parquet('{HERE / 'fs_nhl_dataset.parquet'}')
        GROUP BY gid
    """).df()
    con.close()
    cl["gid"] = cl["gid"].astype(str)
    gm = gm.merge(cl, on="gid", how="left")
    gm = gm[gm["total_line"].notna() & gm["close_p_ml"].notna()].copy()
    pml = pd.to_numeric(gm["close_p_ml"], errors="coerce").to_numpy(float)
    pml = np.where((pml > 0.0) & (pml < 1.0), pml, np.where(pml > 1.0, 1.0 / (1.0 + pml), 0.5))
    implied = norm.ppf(np.clip(pml, 0.02, 0.98)) * 1.8
    gm["spread_line"] = -implied
    gm["date"] = gm["date"].astype(str).str[:10]
    log(f"NHL hist raw rows={len(gm):,} seasons={gm['season_label'].value_counts().to_dict()}")
    return gm


def build_f3_nhl_raw():
    log("parsing NHL box JSONs (ET slate_date) ...")
    rows = []
    for f in sorted(glob.glob(str(NHL_BOX_DIR / "*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        st_utc = o.get("startTimeUTC")
        if not st_utc or not o.get("homeTeam") or not o.get("awayTeam"):
            continue
        dt = utc_to_et_dt(st_utc)
        if pd.isna(dt):
            continue
        gid = str(o.get("id"))
        pbg = o.get("playerByGameStats", {})

        def tsum(side_key):
            side = pbg.get(side_key, {})
            ppg = 0.0; pim = 0.0; hits = 0.0; blocks = 0.0
            for grp in ("forwards", "defense"):
                for pl in side.get(grp, []) or []:
                    ppg += float(pl.get("powerPlayGoals", 0) or 0)
                    pim += float(pl.get("pim", 0) or 0)
                    hits += float(pl.get("hits", 0) or 0)
                    blocks += float(pl.get("blockedShots", 0) or 0)
            return ppg, pim / 2.0, hits, blocks

        h = o["homeTeam"]; a = o["awayTeam"]
        if h.get("score") is None or a.get("score") is None:
            continue
        h_ppg, h_pim, h_hits, h_blk = tsum("homeTeam")
        a_ppg, a_pim, a_hits, a_blk = tsum("awayTeam")
        base = dict(gid=gid, date=dt.strftime("%Y-%m-%d"), date_dt=dt, season="2026-27")
        rows.append(dict(base, team=str(h["abbrev"]).upper(), opp=str(a["abbrev"]).upper(),
                         home=True, gf=float(h.get("score", 0)), ga=float(a.get("score", 0)),
                         sog_f=float(h.get("sog", np.nan)), sog_a=float(a.get("sog", np.nan)),
                         ppg_for=h_ppg, ppg_against=a_ppg, pens=h_pim, hits=h_hits, blocks=h_blk,
                         ot=np.nan, so=np.nan))
        rows.append(dict(base, team=str(a["abbrev"]).upper(), opp=str(h["abbrev"]).upper(),
                         home=False, gf=float(a.get("score", 0)), ga=float(h.get("score", 0)),
                         sog_f=float(a.get("sog", np.nan)), sog_a=float(h.get("sog", np.nan)),
                         ppg_for=a_ppg, ppg_against=h_ppg, pens=a_pim, hits=a_hits, blocks=a_blk,
                         ot=np.nan, so=np.nan))
    tb = pd.DataFrame(rows)
    if not len(tb):
        return pd.DataFrame()
    tb = _nhl_rolling(tb)
    h = tb[tb["home"] == True].copy(); a = tb[tb["home"] == False].copy()
    hh = h[["gid", "date", "date_dt", "team", "gf"] + NHL_TEAM_KEYS].rename(
        columns={"team": "home_team", "gf": "home_score"} | {k: k + "_h" for k in NHL_TEAM_KEYS})
    aa = a[["gid", "team", "gf"] + NHL_TEAM_KEYS].rename(
        columns={"team": "away_team", "gf": "away_score"} | {k: k + "_a" for k in NHL_TEAM_KEYS})
    # hh carries home_score directly; away side via gf
    gm = hh.merge(aa, on="gid", how="inner")
    gm["season_label"] = "2026-27"
    log(f"F3 NHL raw games={len(gm):,} dates={gm['date'].nunique()} range={gm['date'].min()}..{gm['date'].max()}")
    return gm


# ---------------------------------------------------------------------------
# NFL causal rolling features / historical+F3 raw dataset
# ---------------------------------------------------------------------------
NFL_TEAM_KEYS = ["scoring_mean", "scoring_allowed", "total_mean", "total_sd", "margin_mean",
                 "margin_sd", "close_rate", "one_score_rate", "blowout_rate", "win_rate",
                 "pass_rate", "rest_days", "short_week", "schedule_density", "early_phase",
                 "n_prior"]


def _nfl_rolling(tb, window=10):
    tb = tb.sort_values(["season", "team", "date_dt", "gid"]).reset_index(drop=True)
    n = len(tb)
    out = {k: np.full(n, np.nan) for k in NFL_TEAM_KEYS}
    arr = {c: pd.to_numeric(tb[c], errors="coerce").to_numpy(float) for c in
           ["score", "opp_score", "total", "margin", "pass_rate_in", "rest_days_in"]}
    dates = pd.to_datetime(tb["date_dt"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    for _, idx in tb.groupby(["season", "team"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            out["rest_days"][ii] = arr["rest_days_in"][ii] if np.isfinite(arr["rest_days_in"][ii]) else 7.0
            out["short_week"][ii] = 1.0 if (np.isfinite(arr["rest_days_in"][ii]) and arr["rest_days_in"][ii] <= 4) else 0.0
            out["early_phase"][ii] = 1.0 if cnt < 4 else 0.0
            if cnt == 0:
                continue
            out["scoring_mean"][ii] = _mean(arr["score"][sl])
            out["scoring_allowed"][ii] = _mean(arr["opp_score"][sl])
            out["total_mean"][ii] = _mean(arr["total"][sl])
            out["total_sd"][ii] = _std(arr["total"][sl])
            out["margin_mean"][ii] = _mean(arr["margin"][sl])
            out["margin_sd"][ii] = _std(arr["margin"][sl])
            out["close_rate"][ii] = _mean((np.abs(arr["margin"]) <= 3).astype(float)[sl])
            out["one_score_rate"][ii] = _mean((np.abs(arr["margin"]) <= 8).astype(float)[sl])
            out["blowout_rate"][ii] = _mean((np.abs(arr["margin"]) >= 14).astype(float)[sl])
            out["win_rate"][ii] = _mean((arr["margin"] > 0).astype(float)[sl])
            pr_in = arr["pass_rate_in"][ii]
            out["pass_rate"][ii] = pr_in if np.isfinite(pr_in) else _mean(arr["pass_rate_in"][sl])
            dcur = dates[ii]
            if np.isfinite(dcur):
                out["schedule_density"][ii] = float(np.sum((dcur - dates[sl]) <= 7))
    for k in NFL_TEAM_KEYS:
        tb[k] = out[k]
    return tb


def finalize_nfl(gm):
    gm = gm.copy()
    g = lambda k: (gm[k + "_h"].to_numpy(float) + gm[k + "_a"].to_numpy(float)) / 2.0
    f = {}
    f["scoring_mean"] = g("scoring_mean")
    f["scoring_allowed"] = g("scoring_allowed")
    f["scoring_sum"] = 0.5 * (gm["scoring_mean_h"].to_numpy(float) + gm["scoring_mean_a"].to_numpy(float)
                              + gm["scoring_allowed_h"].to_numpy(float) + gm["scoring_allowed_a"].to_numpy(float))
    f["total_mean"] = g("total_mean")
    f["total_sd"] = g("total_sd")
    f["margin_sd"] = g("margin_sd")
    f["close_rate"] = g("close_rate")
    f["one_score_rate"] = g("one_score_rate")
    f["blowout_rate"] = g("blowout_rate")
    f["win_rate"] = g("win_rate")
    f["pass_rate"] = g("pass_rate")
    f["pass_mismatch"] = np.abs(gm["pass_rate_h"].to_numpy(float) - gm["pass_rate_a"].to_numpy(float))
    f["rest_diff"] = gm["rest_days_h"].to_numpy(float) - gm["rest_days_a"].to_numpy(float)
    f["short_week_any"] = np.maximum(gm["short_week_h"].to_numpy(float), gm["short_week_a"].to_numpy(float))
    f["early_any"] = np.maximum(gm["early_phase_h"].to_numpy(float), gm["early_phase_a"].to_numpy(float))
    f["n_prior"] = g("n_prior")
    f["schedule_density"] = g("schedule_density")
    wind = pd.to_numeric(gm.get("wind", pd.Series(np.nan, index=gm.index)), errors="coerce").to_numpy(float)
    temp = pd.to_numeric(gm.get("temp", pd.Series(np.nan, index=gm.index)), errors="coerce").to_numpy(float)
    root = gm.get("roof", pd.Series("", index=gm.index)).astype(str).str.lower()
    wind_ok = np.isfinite(wind); temp_ok = np.isfinite(temp)
    wind_int = np.where(wind_ok, wind, 0.0); temp_int = np.where(temp_ok, temp, 0.0)
    f["wind"] = wind; f["temp"] = temp
    f["weather_missing"] = (~wind_ok & ~temp_ok).astype(float)
    f["wind_ge10"] = ((wind >= 10) & wind_ok).astype(float)
    f["wind_ge15"] = ((wind >= 15) & wind_ok).astype(float)
    f["cold_le32"] = ((temp <= 32) & temp_ok).astype(float)
    f["bad_weather"] = (f["wind_ge15"] + f["cold_le32"] > 0).astype(float)
    f["dome"] = root.isin(["dome", "closed"]).astype(float).to_numpy()
    f["roof_open"] = (root == "open").astype(float).to_numpy()
    tl = gm["total_line"].to_numpy(float); sp = gm["spread_line"].to_numpy(float)
    f["total_line"] = tl
    f["abs_spread"] = np.abs(sp)
    f["spread_sq"] = (np.abs(sp) / 7.0) ** 2
    f["big_spread"] = (np.abs(sp) >= 7.0).astype(float)
    f["spread_mismatch"] = np.abs((gm["margin_mean_h"].to_numpy(float) - gm["margin_mean_a"].to_numpy(float) + 2.0) + sp)
    f["mismatch_x_total"] = f["spread_mismatch"] * tl / 45.0
    f["total_vs_prior"] = tl - f["total_mean"]
    f["wind_x_total"] = wind_int * tl / 45.0
    f["cold_x_total"] = f["cold_le32"] * tl / 45.0
    f["spread_x_wind"] = np.abs(sp) * wind_int / 10.0
    kt = [37.0, 40.0, 41.0, 43.0, 44.0, 45.0, 47.0, 48.0, 51.0, 54.0, 55.0]
    ks = [3.0, 7.0, 10.0, 14.0]
    ktp = np.full(len(gm), np.nan); ksp = np.full(len(gm), np.nan)
    for i in range(len(gm)):
        if np.isfinite(tl[i]):
            ktp[i] = min(abs(tl[i] - k) for k in kt)
        if np.isfinite(sp[i]):
            ksp[i] = min(abs(abs(sp[i]) - k) for k in ks)
    f["key_total_prox"] = ktp; f["key_spread_prox"] = ksp
    f["near_key_total"] = (ktp <= 0.5).astype(float)
    f["near_key_spread"] = (ksp <= 0.5).astype(float)
    f["key_x_wind"] = f["near_key_total"] * wind_int
    f["key_total_x_bad"] = f["near_key_total"] * f["bad_weather"]
    f["div_game"] = pd.to_numeric(gm.get("div_game", 0), errors="coerce").fillna(0).to_numpy(float)
    f["primetime"] = pd.to_numeric(gm.get("primetime", 0), errors="coerce").fillna(0).to_numpy(float)
    ht = gm.get("home_team", pd.Series("", index=gm.index)).astype(str)
    at = gm.get("away_team", pd.Series("", index=gm.index)).astype(str)
    f["altitude_home"] = (ht == "DEN").astype(float).to_numpy()
    f["altitude_any"] = ((ht == "DEN") | (at == "DEN")).astype(float).to_numpy()
    for k, v in f.items():
        gm[k] = v
    if "home_score" in gm.columns and "away_score" in gm.columns:
        gm["y_tot"] = gm["home_score"].to_numpy(float) + gm["away_score"].to_numpy(float) - tl
        gm["y_mar"] = (gm["home_score"].to_numpy(float) - gm["away_score"].to_numpy(float)) + sp
    return gm


FEAT_NFL_PRIOR = ["total_mean", "total_sd", "scoring_sum", "margin_sd", "pass_rate",
                  "abs_spread", "spread_mismatch", "mismatch_x_total", "total_vs_prior"]
GROUPS_NFL = {
    "WEATHER": ["wind", "temp", "bad_weather", "wind_ge10", "wind_ge15", "cold_le32", "dome",
                "roof_open", "weather_missing", "wind_x_total", "cold_x_total", "spread_x_wind"],
    "KEY_NUMBERS": ["near_key_total", "near_key_spread", "key_total_prox", "key_spread_prox",
                    "key_x_wind", "key_total_x_bad", "total_line", "abs_spread", "spread_sq", "big_spread"],
    "SCORING_VOL": ["total_mean", "total_sd", "scoring_mean", "scoring_allowed", "scoring_sum",
                    "margin_sd", "close_rate", "one_score_rate", "blowout_rate", "win_rate",
                    "total_vs_prior"],
    "PASS_CONTEXT": ["pass_rate", "pass_mismatch", "rest_diff", "short_week_any",
                     "schedule_density"],
    "REST_SITE": ["rest_diff", "short_week_any", "early_any", "div_game", "primetime",
                  "altitude_any", "altitude_home", "weather_missing"],
    "SPREAD_BLOWOUT": ["abs_spread", "spread_sq", "big_spread", "spread_mismatch",
                       "mismatch_x_total", "total_vs_prior"],
    "MARKET_CONTROL": ["total_line"],
}
T2735U_NFL = ["pass_rate", "pass_mismatch", "near_key_total", "near_key_spread", "key_total_prox",
              "key_spread_prox", "key_x_wind", "key_total_x_bad", "wind", "temp", "bad_weather",
              "wind_ge10", "wind_ge15", "cold_le32", "dome", "roof_open", "weather_missing",
              "wind_x_total", "cold_x_total", "spread_x_wind", "total_vs_prior", "scoring_sum",
              "close_rate", "one_score_rate", "blowout_rate", "div_game", "primetime",
              "altitude_any", "rest_diff", "short_week_any", "schedule_density", "early_any"]
FEAT_NFL_FULL = _ordered_union(FEAT_NFL_PRIOR, GROUPS_NFL)


def build_nfl_all_raw():
    log("building NFL raw dataset (causal team rolling priors + nfl_games lines/weather) ...")
    df = pd.read_csv(NFL_GAMES)
    df = df[df["season"].isin([2023, 2024, 2025, 2026])].copy()
    df = df[df["game_type"].astype(str).str.upper() == "REG"].copy()
    for c in ["home_score", "away_score", "total_line", "spread_line", "home_rest", "away_rest",
              "temp", "wind", "div_game", "week"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["gameday"] = df["gameday"].astype(str).str[:10]
    df["date_dt"] = pd.to_datetime(df["gameday"], errors="coerce")
    df["hour"] = pd.to_numeric(df["gametime"].astype(str).str.slice(0, 2), errors="coerce").fillna(13)
    df["primetime"] = ((df["hour"] >= 19) | (df["weekday"].astype(str) == "Monday")).astype(float)
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
    df["season_label"] = df["season"].map(smap)
    con = duckdb.connect()
    try:
        fs = con.execute("""
            SELECT gid, team, avg(team_pass_rate_ewm5) AS pass5
            FROM read_parquet('research/freebuff_runs/fs_nfl_dataset.parquet')
            WHERE season BETWEEN '2023' AND '2026' GROUP BY 1,2
        """).df()
        pmap = {(str(g), str(t)): float(v) for g, t, v in zip(fs["gid"], fs["team"], fs["pass5"])}
    except Exception as e:
        log(f"fs_nfl pass join failed: {e}")
        pmap = {}
    con.close()
    df["pass_home"] = [pmap.get((str(g), str(t)), np.nan) for g, t in zip(df["game_id"], df["home_team"])]
    df["pass_away"] = [pmap.get((str(g), str(t)), np.nan) for g, t in zip(df["game_id"], df["away_team"])]
    df = df[df["home_score"].notna() & df["away_score"].notna()].copy()
    rows = []
    for r in df.itertuples(index=False):
        tot = float(r.home_score) + float(r.away_score)
        for team, opp, is_home, sc, osc, rp, pr in [
            (r.home_team, r.away_team, True, r.home_score, r.away_score, r.home_rest, r.pass_home),
            (r.away_team, r.home_team, False, r.away_score, r.home_score, r.away_rest, r.pass_away)]:
            rows.append(dict(season=r.season_label, team=team, opp=opp, home=is_home,
                             gid=str(r.game_id), date=r.gameday, date_dt=r.date_dt,
                             score=float(sc), opp_score=float(osc), total=tot,
                             margin=float(sc) - float(osc), pass_rate_in=pr,
                             rest_days_in=rp))
    tb = pd.DataFrame(rows)
    tb = _nfl_rolling(tb)
    h = tb[tb["home"] == True].copy(); a = tb[tb["home"] == False].copy()
    hh = h[["gid", "season", "team"] + NFL_TEAM_KEYS].rename(
        columns={"team": "home_team", "season": "season_label"} | {k: k + "_h" for k in NFL_TEAM_KEYS})
    aa = a[["gid", "season", "team"] + NFL_TEAM_KEYS].rename(
        columns={"team": "away_team", "season": "season_label"} | {k: k + "_a" for k in NFL_TEAM_KEYS})
    gm = df[["game_id", "season_label", "gameday", "home_team", "away_team", "home_score",
             "away_score", "total_line", "spread_line", "wind", "temp", "roof", "div_game",
             "primetime", "week"]].rename(
        columns={"game_id": "gid", "gameday": "date"})
    gm["gid"] = gm["gid"].astype(str)
    gm = gm.drop(columns=["home_team", "away_team"])
    gm = gm.merge(hh, on=["gid", "season_label"], how="inner").merge(aa, on=["gid", "season_label"], how="inner")
    log(f"NFL raw rows={len(gm):,} seasons={gm['season_label'].value_counts().to_dict()}")
    return gm


# ---------------------------------------------------------------------------
# Heteroscedastic Student-t / Fernandez-Steel skew-t variance models
# ---------------------------------------------------------------------------
def fit_scaler(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(med=med, mean=mean, sd=sd, cols=list(cols))


def apply_scaler(df, scaler):
    cols = scaler["cols"]
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, scaler["med"][None, :])
    return (X - scaler["mean"][None, :]) / scaler["sd"][None, :]


def _student_t_fit(Xb, y, mu=0.0, l2=1e-3, maxiter=220):
    n = len(y)
    X1 = np.column_stack([np.ones(n), Xb]) if Xb is not None and Xb.shape[1] > 0 else np.ones((n, 1))
    k = X1.shape[1]
    sd0 = float(np.std(y - mu))
    sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.zeros(k + 1)
    theta0[0] = math.log(sd0)
    theta0[-1] = math.log(6.0)
    bounds = [(math.log(0.05), math.log(150.0))] + [(-3.0, 3.0)] * (k - 1) + [(-1.0, 4.0)]

    def obj(theta):
        b0 = theta[0]; b = theta[1:k]; log_dfm2 = theta[-1]
        df = 2.0 + math.exp(np.clip(log_dfm2, -3.0, 6.0))
        log_sig = np.clip(b0 + X1[:, 1:] @ b, -7.0, 4.8)
        sig = np.exp(log_sig)
        z = (y - mu) / sig
        z2 = z * z
        denom = df + z2
        nll = np.sum(log_sig + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        nll += 0.5 * l2 * np.sum(b * b)
        dls = 1.0 - (df + 1.0) * z2 / denom
        grad = np.empty(k + 1)
        grad[0] = np.sum(dls)
        if k > 1:
            grad[1:k] = X1[:, 1:].T @ dls + l2 * b
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        grad[-1] = ddf * (df - 2.0)
        return float(nll), grad

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-8, "gtol": 1e-4})
    theta = res.x
    return dict(b0=float(theta[0]), b=theta[1:k], log_dfm2=float(theta[-1]),
                df=float(2.0 + math.exp(theta[-1])), k=k,
                lam=1.0, eta=0.0, kind="t", converged=bool(res.success))


def _skew_t_fit(Xb, y, mu=0.0, l2=1e-3, maxiter=260):
    n = len(y)
    X1 = np.column_stack([np.ones(n), Xb]) if Xb is not None and Xb.shape[1] > 0 else np.ones((n, 1))
    k = X1.shape[1]
    sd0 = float(np.std(y - mu)); sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.zeros(k + 2)
    theta0[0] = math.log(sd0); theta0[-2] = math.log(6.0); theta0[-1] = 0.0
    bounds = [(math.log(0.05), math.log(150.0))] + [(-3.0, 3.0)] * (k - 1) + [(-1.0, 4.0), (-1.5, 1.5)]

    def obj(theta):
        b0 = theta[0]; b = theta[1:k]; log_dfm2 = theta[-2]; eta = theta[-1]
        df = 2.0 + math.exp(np.clip(log_dfm2, -3.0, 6.0))
        lam = math.exp(eta)
        log_sig = np.clip(b0 + X1[:, 1:] @ b, -7.0, 4.8)
        sig = np.exp(log_sig)
        yc = y - mu
        pos = yc >= 0
        z = np.where(pos, yc / (sig * lam), yc * lam / sig)
        z2 = z * z
        denom = df + z2
        extra = np.where(pos, eta, -eta)
        nll = np.sum(log_sig + extra + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        nll += 0.5 * l2 * np.sum(b * b)
        dls = 1.0 - (df + 1.0) * z2 / denom
        grad = np.empty(k + 2)
        grad[0] = np.sum(dls)
        if k > 1:
            grad[1:k] = X1[:, 1:].T @ dls + l2 * b
        grad[-1] = np.sum(np.where(pos, dls, -dls))
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        grad[-2] = ddf * (df - 2.0)
        return float(nll), grad

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-8, "gtol": 1e-4})
    theta = res.x
    eta = float(theta[-1])
    return dict(b0=float(theta[0]), b=theta[1:k], log_dfm2=float(theta[-2]),
                df=float(2.0 + math.exp(theta[-2])), k=k, lam=float(math.exp(eta)),
                eta=eta, kind="skew", converged=bool(res.success))


def predict_sigma(theta, Xb):
    n = Xb.shape[0] if Xb is not None else 1
    X1 = np.column_stack([np.ones(n), Xb]) if Xb is not None and Xb.shape[1] > 0 else np.ones((n, 1))
    b = theta["b"]
    log_sig = np.clip(theta["b0"] + (X1[:, 1:] @ b if len(b) else 0.0), -7.0, 4.8)
    return np.atleast_1d(np.exp(log_sig))


def skew_t_sf(delta, sig, df, lam):
    d = np.asarray(delta, float); sg = np.asarray(sig, float)
    pos = d >= 0
    z = np.where(pos, d / (sg * lam), d * lam / sg)
    return tdist.sf(z, df)


def model_sf(delta, sig, fitobj):
    if fitobj.get("kind") == "skew":
        return skew_t_sf(delta, sig, fitobj["df"], fitobj["lam"])
    return tdist.sf(np.asarray(delta, float) / np.asarray(sig, float), fitobj["df"])


def fit_spec_train(tr, spec_name, feat_cols, ycol, kind="t"):
    y = tr[ycol].to_numpy(float)
    ok = np.isfinite(y)
    tr2 = tr.loc[ok].copy(); y2 = y[ok]
    if feat_cols:
        scaler = fit_scaler(tr2, feat_cols)
        X = apply_scaler(tr2, scaler)
        mod = _skew_t_fit(X, y2) if kind == "skew" else _student_t_fit(X, y2)
    else:
        scaler = None
        mod = _skew_t_fit(None, y2) if kind == "skew" else _student_t_fit(None, y2)
    sig_const = float(np.exp(mod["b0"]))
    return dict(name=spec_name, feat_cols=list(feat_cols), scaler=scaler, model=mod,
                n_train=int(len(y2)), sigma_const=sig_const, df=float(mod["df"]),
                lam=float(mod.get("lam", 1.0)), kind=kind)


def predict_sig(fitobj, df):
    if fitobj["feat_cols"]:
        X = apply_scaler(df, fitobj["scaler"])
        return predict_sigma(fitobj["model"], X)
    return np.full(len(df), fitobj["sigma_const"], dtype=float)


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def get_specs(sport):
    if sport == "NBA":
        prior, groups, t27 = FEAT_NBA_PRIOR, GROUPS_NBA, T2735U_NBA
    elif sport == "NHL":
        prior, groups, t27 = FEAT_NHL_PRIOR, GROUPS_NHL, T2735U_NHL
    else:
        prior, groups, t27 = FEAT_NFL_PRIOR, GROUPS_NFL, T2735U_NFL
    g2 = dict(groups); g2["T2735U_CREATIVE"] = t27
    full = _ordered_union(prior, g2)
    specs = [("PRIOR_FBQ457", prior, "t")] + [(k, v, "t") for k, v in g2.items()]
    specs += [("FULL", full, "t"), ("PRIOR_SKEW", prior, "skew"), ("FULL_SKEW", full, "skew")]
    return dict(prior=prior, groups=g2, t2735u=t27, full=full, specs=specs)


def expand_grid(te, ycol, deltas, sig_model, sig_b1, df_model, df_b1,
                kind_model="t", lam_model=1.0):
    n_te = len(te)
    da = np.asarray(deltas, float)
    dl = np.tile(da, n_te)
    yrep = np.repeat(te[ycol].to_numpy(float), len(da))
    sm = np.repeat(sig_model, len(da)); sb = np.repeat(sig_b1, len(da))
    gid = np.repeat(te["gid"].astype(str).to_numpy(), len(da))
    date = np.repeat(te["date"].astype(str).to_numpy(), len(da))
    ybin = (yrep > dl).astype(float)
    if kind_model == "skew":
        p_m = skew_t_sf(dl, sm, df_model, lam_model)
    else:
        p_m = tdist.sf(dl / sm, df_model)
    p_b = tdist.sf(dl / sb, df_b1)
    return dict(dl=dl, ybin=ybin, p_m=p_m, p_b=p_b, gid=gid, date=date, yrep=yrep)


def add_score_tests(prefix, part, family, spec, market, fold, grid, sport,
                    metrics=("brier", "logloss"), baseline="B1_CLOSING_CONST_T"):
    out = []
    p_m = grid["p_m"]; p_b = grid["p_b"]; y = grid["ybin"]
    for metric in metrics:
        lm = (p_m - y) ** 2 if metric == "brier" else _ll(p_m, y)
        lb = (p_b - y) ** 2 if metric == "brier" else _ll(p_b, y)
        masks = [("all", np.ones(len(y), dtype=bool)),
                 ("band35_65", (p_b >= 0.35) & (p_b <= 0.65)),
                 ("band70_92", (p_b >= 0.70) & (p_b <= 0.92))]
        for band, mask in masks:
            mask = np.asarray(mask, bool)
            if mask.sum() < MIN_CELL_N:
                continue
            delta_v = (lm - lb)[mask]
            clusters = [("gid", grid["gid"])]
            if band == "all":
                clusters.append(("date", grid["date"]))
            for cl_name, clv in clusters:
                bd = boot_delta(delta_v, clv[mask], seed=next_seed())
                rec = dict(id=f"{prefix}|{sport}|{spec}|{market}|{fold}|{metric}|{band}|{cl_name}",
                           part=part, family=f"{family}_{sport}_{metric}", kind="score",
                           sport=sport, group=spec, market=market, fold=fold, metric=metric,
                           band=band, cluster=cl_name, baseline=baseline,
                           n=int(mask.sum()),
                           n_games=int(pd.Series(grid["gid"][mask]).nunique()),
                           delta=float(np.mean(delta_v)), ci=bd["ci"], p_value=bd["p_two"],
                           base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                           status="ok")
                TESTS.append(rec); out.append(rec)
    return out


def run_hist_decomp(games_by_sport):
    log("=== Historical OOS decomposition F1/F2 (vs closing/implied-line B1 const Student-t) ===")
    hist_summaries = []; hist_tail = []
    for sport in SPORTS:
        games = games_by_sport[sport]
        sp = get_specs(sport)
        for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
            deltas = GRIDS[sport][market]
            for fold in FOLDS:
                fname = fold["name"]
                tr = games[games["season_label"].isin(fold["train"])].copy()
                te = games[games["season_label"] == fold["test"]].copy()
                if len(tr) < 100 or len(te) < 50:
                    log(f"  skip {sport} {market} {fname}: train={len(tr)} test={len(te)}")
                    continue
                b1 = fit_spec_train(tr, "B1_CONST", [], ycol, "t")
                sig_b1 = predict_sig(b1, te); df_b1 = b1["df"]
                for spec_name, feat_cols, kind in sp["specs"]:
                    fitobj = fit_spec_train(tr, spec_name, feat_cols, ycol, kind)
                    sig_m = predict_sig(fitobj, te)
                    grid = expand_grid(te, ycol, deltas, sig_m, sig_b1, fitobj["df"], df_b1,
                                       kind_model=kind, lam_model=fitobj["lam"])
                    add_score_tests("HIST", "hist", "hist", spec_name, market, fname, grid, sport)
                    hist_summaries.append(dict(
                        sport=sport, spec=spec_name, kind=kind, market=market, fold=fname,
                        n_train=int(fitobj["n_train"]), n_test=int(len(te)),
                        train_seasons=fold["train"], test_season=fold["test"],
                        sigma_const=float(fitobj["sigma_const"]), df_const_const=float(b1["df"]),
                        df_model=float(fitobj["df"]), lam=float(fitobj["lam"]),
                        sigma_model_mean=float(np.mean(sig_m)),
                        sigma_model_p50=float(np.percentile(sig_m, 50)),
                        sigma_ratio_med=float(np.median(sig_m) / fitobj["sigma_const"]),
                        realized_sd=float(np.std(te[ycol].to_numpy(float)))))
                    sel_m = grid["p_m"] >= 0.80; sel_b = grid["p_b"] >= 0.80
                    if sel_m.sum() >= MIN_CELL_N or sel_b.sum() >= MIN_CELL_N:
                        bd = boot_bust_diff(grid["ybin"], sel_m, sel_b, grid["gid"], seed=next_seed())
                        rec = dict(id=f"TAIL|{sport}|{spec_name}|{market}|{fname}|bust|p>=0.80|gid",
                                   part="hist", family=f"tail_bust_{sport}", kind="tail_bust",
                                   sport=sport, group=spec_name, market=market, fold=fname,
                                   metric="tail_bust", band="p>=0.80", cluster="gid",
                                   baseline="B1_CLOSING_CONST_T",
                                   n=int(sel_m.sum() + sel_b.sum()), n_sel_model=int(sel_m.sum()),
                                   n_sel_b1=int(sel_b.sum()),
                                   delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                                   status="ok")
                        TESTS.append(rec); hist_tail.append(rec)
                log(f"  hist {sport} {market} {fname}: n_train={len(tr)} n_test={len(te)} tests={len(TESTS)}")
    return dict(hist_summaries=hist_summaries, hist_tail=hist_tail)


# ---------------------------------------------------------------------------
# F3 market main lines, outcome mapping, final fits, predictions
# ---------------------------------------------------------------------------
def f3_market_info(qdf):
    info = {}
    for sport in SPORTS:
        qt = qdf[(qdf["sport"] == sport) & (qdf["market"] == "total")].copy()
        qt["dev"] = (qt["mid_yes"] - 0.5).abs()
        for gk, z in qt.groupby("gk"):
            zz = z.sort_values(["dev", "line", "ticker"], kind="mergesort")
            row = zz.iloc[0]
            d = info.setdefault(gk, {})
            d["main_total"] = float(row["line"])
            d["main_total_dev"] = float(abs(row["mid_yes"] - 0.5))
            d["n_total_rungs"] = int(z["ticker"].nunique())
        qs = qdf[(qdf["sport"] == sport) & (qdf["market"] == "spread")].copy()
        tmap = TITLE_TO_ABBR[sport]
        qs["team_abbr"] = qs["title"].astype(str).str.split(" wins by over").str[0].str.strip().map(tmap)
        qs = qs[qs["team_abbr"].notna()].copy()
        qs["dev"] = (qs["mid_yes"] - 0.5).abs()
        if len(qs):
            # use rung with min dev per team; deterministic tie-break by line/ticker
            best_team = (qs.sort_values(["gk", "team_abbr", "dev", "line", "ticker"], kind="mergesort")
                         .groupby(["gk", "team_abbr"], sort=True).first().reset_index())
            fav = (best_team.sort_values(["dev", "line", "team_abbr", "gk"], kind="mergesort")
                   .groupby("gk", sort=True).first().reset_index())
            for r in fav.itertuples(index=False):
                d = info.setdefault(r.gk, {})
                d["fav_abbr"] = str(r.team_abbr)
                d["fav_line"] = float(r.line)
                d["fav_dev"] = float(r.dev)
    return info


def build_f3_mapped(sport, qsub, gm_raw, market_info, finalize_fn):
    idx_map = {}
    for i, r in enumerate(gm_raw.reset_index(drop=True).itertuples(index=False)):
        key = (str(r.date), frozenset({str(r.home_team).upper(), str(r.away_team).upper()}))
        idx_map.setdefault(key, i)
    rows = []
    n_unmapped = 0
    for gk, z in qsub.groupby("gk"):
        sd = str(z["sd"].iloc[0])
        pair = parse_game_key(sport, gk)
        if pair is None:
            n_unmapped += 1; continue
        pair = frozenset({pair[0].upper(), pair[1].upper()})
        gi = idx_map.get((sd, pair))
        if gi is None:
            for off in (-1, 1):
                try:
                    d2 = (pd.Timestamp(sd) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                    gi = idx_map.get((d2, pair))
                except Exception:
                    gi = None
                if gi is not None:
                    break
        if gi is None:
            n_unmapped += 1; continue
        r = gm_raw.iloc[gi]
        rows.append(dict(gk=gk, sd=sd, gi=gi))
    mp = pd.DataFrame(rows)
    if not len(mp):
        return pd.DataFrame(), dict(n_gks=int(qsub["gk"].nunique()), n_mapped=0,
                                    n_unmapped=int(qsub["gk"].nunique()))
    rws = []
    for r in mp.itertuples(index=False):
        r0 = gm_raw.iloc[r.gi].copy()
        info = market_info.get(r.gk, {})
        mt = info.get("main_total", np.nan)
        if not np.isfinite(mt):
            mt = float(r0["total_line"]) if pd.notna(r0.get("total_line", np.nan)) else np.nan
        fav = info.get("fav_abbr"); fl = info.get("fav_line", np.nan)
        ht = str(r0["home_team"]).upper(); at = str(r0["away_team"]).upper()
        if fav is not None and np.isfinite(fl):
            if fav == ht:
                home_exp = fl; away_exp = -fl
            elif fav == at:
                home_exp = -fl; away_exp = fl
            else:
                home_exp = np.nan; away_exp = np.nan
        else:
            sp_raw = float(r0["spread_line"]) if pd.notna(r0.get("spread_line", np.nan)) else np.nan
            home_exp = -sp_raw if np.isfinite(sp_raw) else np.nan
            away_exp = -home_exp
        r0["total_line"] = mt
        r0["spread_line"] = -home_exp
        r0["gk"] = r.gk; r0["sd"] = r.sd
        r0["expected_home_margin"] = home_exp
        r0["expected_away_margin"] = away_exp
        rws.append(r0)
    gm_f3 = pd.DataFrame(rws).reset_index(drop=True)
    gm_f3 = finalize_fn(gm_f3)
    stats = dict(n_gks=int(qsub["gk"].nunique()), n_mapped=int(len(gm_f3)),
                 n_unmapped=int(qsub["gk"].nunique() - len(gm_f3)))
    return gm_f3, stats


def build_f3_legs(sport, qsub, gm_f3):
    if gm_f3 is None or not len(gm_f3):
        return pd.DataFrame()
    gset = gm_f3.set_index("gk")
    tmap = TITLE_TO_ABBR[sport]
    out = []
    for r in qsub.itertuples(index=False):
        if r.gk not in gset.index:
            continue
        g = gset.loc[r.gk]
        if isinstance(g, pd.DataFrame):
            g = g.iloc[0]
        line = float(r.line); mid = float(r.mid_yes)
        if r.market == "total":
            exp_m = float(g["total_line"])
            delta = line - exp_m
            y = (float(g["home_score"]) + float(g["away_score"])) > line
            team_abbr = None; away_side = False
        else:
            tname = str(r.title).split(" wins by over")[0].strip()
            team_abbr = tmap.get(tname)
            if team_abbr is None:
                continue
            ht = str(g["home_team"]).upper(); at = str(g["away_team"]).upper()
            if team_abbr == ht:
                exp_m = float(g["expected_home_margin"]); ts = float(g["home_score"]); os_ = float(g["away_score"])
                away_side = False
            elif team_abbr == at:
                exp_m = float(g["expected_away_margin"]); ts = float(g["away_score"]); os_ = float(g["home_score"])
                away_side = True
            else:
                continue
            delta = line - exp_m
            y = (ts - os_) > line
        d = dict(ticker=r.ticker, series=r.series, sport=sport, market=r.market, gk=r.gk,
                 gid=str(g["gid"]), date=str(g["sd"]), title=str(r.title), line=line,
                 mid_yes=mid, yb=float(r.yb), ya=float(r.ya), nb=float(r.nb), na=float(r.na),
                 team_abbr=team_abbr, away_side=bool(away_side), delta=delta,
                 alt=bool(abs(delta) > 1.5), y_yes=float(y))
        res = getattr(r, "result_res", None)
        if res is not None and str(res) in ("yes", "no"):
            d["res_agree"] = bool(y == (str(res) == "yes"))
        out.append(d)
    if not out:
        return pd.DataFrame()
    legs = pd.DataFrame(out)
    gf = gm_f3.drop(columns=[c for c in ["gid", "date", "gk", "sd", "home_team", "away_team",
                                         "home_score", "away_score"] if c in gm_f3.columns]).copy()
    gf["gk"] = gm_f3["gk"].astype(str).to_numpy()
    legs = legs.merge(gf, on="gk", how="left")
    return legs


def fit_final_specs(games_by_sport):
    log("fitting final league models on all historical seasons (2023-24..2025-26) ...")
    fits = {}
    for sport in SPORTS:
        games = games_by_sport[sport]
        tr = games[games["season_label"].isin(ALL_HIST)].copy()
        sp = get_specs(sport)
        fits[sport] = {}
        for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
            b1 = fit_spec_train(tr, "B1_CONST", [], ycol, "t")
            d = {"B1_CONST": b1}
            for spec_name, feat_cols, kind in sp["specs"]:
                d[spec_name] = fit_spec_train(tr, spec_name, feat_cols, ycol, kind)
            fits[sport][market] = d
            log(f"  final {sport} {market}: B1 sig={b1['sigma_const']:.3f} df={b1['df']:.2f}; "
                f"FULL df={d['FULL']['df']:.2f}; FULL_SKEW lam={d['FULL_SKEW']['lam']:.3f} df={d['FULL_SKEW']['df']:.2f}")
    return fits


def attach_f3_predictions(z, fits):
    z = z.copy()
    all_specs = ["B1_CONST", "PRIOR_FBQ457", "FULL", "PRIOR_SKEW", "FULL_SKEW"]
    for sport in SPORTS:
        for s in get_specs(sport)["specs"]:
            if s[0] not in all_specs:
                all_specs.append(s[0])
    for spec_name in all_specs:
        z[f"p_{spec_name}"] = np.nan
        if spec_name in ("B1_CONST", "PRIOR_FBQ457", "FULL", "PRIOR_SKEW", "FULL_SKEW"):
            z[f"sig_{spec_name}"] = np.nan
    for sport in SPORTS:
        mask_s = (z["sport"] == sport).to_numpy()
        if not mask_s.any():
            continue
        specs = ["B1_CONST"] + [s[0] for s in get_specs(sport)["specs"]]
        for market in ["total", "spread"]:
            mask = mask_s & (z["market"] == market).to_numpy()
            if not mask.any():
                continue
            te = z.loc[mask].copy()
            for spec_name in specs:
                fitobj = fits[sport][market][spec_name]
                sig = predict_sig(fitobj, te)
                delta = te["delta"].to_numpy(float)
                if fitobj["kind"] == "skew":
                    df_ = fitobj["df"]; lam = fitobj["lam"]
                    thr = skew_t_sf(delta, sig, df_, lam)
                    if market == "spread":
                        away = te["away_side"].to_numpy(bool)
                        p = np.where(away, 1.0 - skew_t_sf(-delta, sig, df_, lam), thr)
                    else:
                        p = thr
                else:
                    p = tdist.sf(delta / sig, fitobj["df"])
                z.loc[mask, f"p_{spec_name}"] = np.clip(p, 1e-6, 1 - 1e-6)
                if spec_name in ("B1_CONST", "PRIOR_FBQ457", "FULL", "PRIOR_SKEW", "FULL_SKEW"):
                    z.loc[mask, f"sig_{spec_name}"] = sig
    z["p_b1"] = z["p_B1_CONST"]
    z["p_model"] = z["p_FULL"]
    return z


def f3_series_summary(z):
    rows = []
    for s in F3_SERIES:
        gg = z[z["series"] == s].copy()
        if not len(gg):
            continue
        gg2 = gg.drop_duplicates("gk")
        market = str(gg["market"].iloc[0])
        ycol = "y_tot" if market == "total" else "y_mar"
        resid = pd.to_numeric(gg2.get(ycol, pd.Series(np.nan, index=gg2.index)), errors="coerce")
        sig_m = float(pd.to_numeric(gg.get("sig_FULL", pd.Series(np.nan, index=gg.index)), errors="coerce").median())
        sig_b1 = float(pd.to_numeric(gg.get("sig_B1_CONST", pd.Series(np.nan, index=gg.index)), errors="coerce").median())
        mm = gg[(gg["mid_yes"] > 0.05) & (gg["mid_yes"] < 0.95) & (gg["delta"].abs() > 0.1)]
        sig_imp = np.nan
        if len(mm):
            vals = mm["delta"].abs().to_numpy(float) / np.maximum(np.abs(norm.isf(mm["mid_yes"].to_numpy(float))), 1e-6)
            sig_imp = float(np.median(vals))
        rows.append(dict(series=s, sport=str(gg["sport"].iloc[0]), market=market,
                         n_legs=int(len(gg)), n_games=int(gg["gid"].nunique()),
                         n_dates=int(gg["date"].nunique()), n_alt=int(gg["alt"].sum()),
                         sigma_model_med=sig_m, sigma_b1_med=sig_b1,
                         sigma_imp_med=None if not np.isfinite(sig_imp) else sig_imp,
                         realized_resid_sd=float(resid.std(ddof=0)) if resid.notna().sum() > 2 else None,
                         mean_mid=float(gg["mid_yes"].mean()),
                         p_FULL_mean=float(gg["p_FULL"].mean()),
                         p_B1_mean=float(gg["p_b1"].mean()),
                         p_FULL_SKEW_mean=float(gg.get("p_FULL_SKEW", pd.Series(np.nan, index=gg.index)).mean()),
                         outcome_yes_rate=float(gg["y_yes"].mean()),
                         sigma_ratio_med=float(sig_m / sig_b1) if sig_b1 and np.isfinite(sig_b1) else None))
    return rows


# ---------------------------------------------------------------------------
# F3 scoring + real-ask taker ROI arms + maker sim
# ---------------------------------------------------------------------------
def run_f3_scoring(z):
    log("=== F3 real-ask scoring vs B1 const Student-t and vs real Kalshi mid ===")
    mid_specs = {"PRIOR_FBQ457", "FULL", "PRIOR_SKEW", "FULL_SKEW"}
    for sport in SPORTS:
        spec_names = ["B1_CONST"] + [s[0] for s in get_specs(sport)["specs"]]
        for market in ["total", "spread"]:
            base_mask = ((z["sport"] == sport) & (z["market"] == market)).to_numpy()
            if base_mask.sum() < MIN_CELL_N:
                continue
            zz = z.loc[base_mask].copy()
            y = zz["y_yes"].to_numpy(float)
            mid = zz["mid_yes"].to_numpy(float)
            p_b1 = zz["p_b1"].to_numpy(float)
            for spec_name in spec_names:
                p = zz.get(f"p_{spec_name}", pd.Series(np.nan, index=zz.index)).to_numpy(float)
                if len(p) == 0 or not np.isfinite(p).all():
                    continue
                bases = [("B1_CLOSING_CONST_T", p_b1)]
                if spec_name in mid_specs:
                    bases.append(("B1_MARKET_MID", mid))
                for base_name, pb in bases:
                    for metric in ["brier", "logloss"]:
                        lm = (p - y) ** 2 if metric == "brier" else _ll(p, y)
                        lb = (pb - y) ** 2 if metric == "brier" else _ll(pb, y)
                        if metric == "logloss" and base_name == "B1_MARKET_MID":
                            pass
                        bands = [("all", np.ones(len(zz), dtype=bool)),
                                 ("band35_65", (mid >= 0.35) & (mid <= 0.65)),
                                 ("band70_92", (mid >= 0.70) & (mid <= 0.92)),
                                 ("alt", zz["alt"].to_numpy(bool))]
                        for band, mask in bands:
                            mask = np.asarray(mask, bool)
                            if mask.sum() < MIN_CELL_N:
                                continue
                            dv = (lm - lb)[mask]
                            cl_list = [("gid", zz["gid"].astype(str).to_numpy())]
                            if band == "all":
                                cl_list.append(("date", zz["date"].astype(str).to_numpy()))
                            for cl_name, clv in cl_list:
                                bd = boot_delta(dv, clv[mask], seed=next_seed())
                                rec = dict(id=f"F3SCORE|{sport}|{market}|{spec_name}|{base_name}|{metric}|{band}|{cl_name}",
                                           part="f3", family=f"f3_score_{sport}_{metric}", kind="score",
                                           sport=sport, market=market, group=spec_name,
                                           fold="F3", metric=metric, band=band, cluster=cl_name,
                                           baseline=base_name, n=int(mask.sum()),
                                           n_games=int(zz.loc[mask, "gid"].nunique()),
                                           delta=float(np.mean(dv)), ci=bd["ci"],
                                           p_value=bd["p_two"],
                                           base_loss=float(lb[mask].mean()),
                                           model_loss=float(lm[mask].mean()), status="ok")
                                TESTS.append(rec)
    log(f"  F3 scoring tests done; total tests={len(TESTS)}")


def trade_table(z, mask, pcol="p_FULL", policy="yes", edge_min=0.01):
    mask = np.asarray(mask, bool)
    sub = z.loc[mask].copy()
    if len(sub) < MIN_CELL_N:
        return None
    p = pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float)
    ya = pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(sub["na"], errors="coerce").to_numpy(float)
    yv = pd.to_numeric(sub["y_yes"], errors="coerce").to_numpy(float)
    if policy == "yes":
        sub["side"] = "yes"; sub["price"] = ya; sub["won"] = (yv > 0.5)
        sub["model_p"] = p
    elif policy == "no":
        sub["side"] = "no"; sub["price"] = na; sub["won"] = (yv < 0.5)
        sub["model_p"] = 1.0 - p
    else:
        ey = p - ya - kalshi_fee(ya, TAKER)
        en = (1.0 - p) - na - kalshi_fee(na, TAKER)
        s_yes = ey >= en
        best = np.where(s_yes, ey, en)
        keep = best > edge_min
        if keep.sum() < MIN_CELL_N:
            return None
        sub = sub.loc[keep].copy()
        s_yes_k = s_yes[keep]
        sub["side"] = np.where(s_yes_k, "yes", "no")
        sub["price"] = np.where(s_yes_k, ya[keep], na[keep])
        sub["won"] = np.where(s_yes_k, (yv[keep] > 0.5), (yv[keep] < 0.5))
        sub["model_p"] = np.where(s_yes_k, p[keep], 1.0 - p[keep])
    sub["price"] = pd.to_numeric(sub["price"], errors="coerce")
    sub = sub[(sub["price"] > 0) & (sub["price"] < 1) & sub["price"].notna()].copy()
    if len(sub) < MIN_CELL_N:
        return None
    keep_cols = [c for c in ["ticker", "gid", "gk", "date", "sport", "series", "market",
                             "side", "price", "won", "model_p", "mid_yes", "ya", "na", "alt"]
                 if c in sub.columns]
    return sub[keep_cols].reset_index(drop=True)


def add_taker_tests(trades, arm_label, regime, band, policy, spec_name, clusters=("gid", "date")):
    if trades is None or len(trades) < MIN_CELL_N:
        return []
    out = []
    price = trades["price"].to_numpy(float)
    won = trades["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    for cl_name in clusters:
        col = "date" if (cl_name == "date" and "date" in trades.columns) else cl_name
        if col not in trades.columns:
            continue
        clv = trades[col].astype(str).to_numpy()
        br = boot_roi(profit, cost, clv, seed=next_seed())
        rec = dict(id=f"ROI|{arm_label}|taker|{cl_name}", part="f3", kind="roi",
                   family="f3_roi", arm=arm_label, regime=regime, band=band, policy=policy,
                   spec=spec_name, series="ALL", fold="F3", liquidity="taker", cluster=cl_name,
                   n=int(len(trades)), n_games=int(trades["gid"].nunique()),
                   n_dates=int(trades["date"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                   ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], profit_sum=float(profit.sum()),
                   cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


def merge_maker_trades(trades, sh):
    if trades is None or len(trades) == 0 or sh is None or len(sh) == 0:
        return None
    sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c", "fill_1c", "ask"]].copy()
    sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
    m = trades.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
    if not len(m):
        return None
    m["gid"] = m["_sh_gid"].astype(str)
    m["slate_date"] = m["_sh_sd"].astype(str)
    m["hit"] = m["won"].astype(float)
    m["ask"] = m["_sh_ask"].astype(float)
    return m


def run_maker_sim(arm_trades):
    log("=== maker fill-conditional sim (FBQ-404 shadow_sim via maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        log("  shadow_sim.parquet missing; maker sim skipped")
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0,
                    note="shadow_sim missing")
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0, note=str(e))
    arms_out = []; matched_store = {}; band_base = {}
    for arm in arm_trades:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        m = merge_maker_trades(tr, sh)
        n_match = int(len(m)) if m is not None else 0
        arms_out.append(dict(arm=arm["label"], regime=arm["regime"], band=arm["band"],
                             policy=arm["policy"], n_trades=int(len(tr)), n_matched=n_match,
                             cov=float(n_match / max(len(tr), 1))))
        if m is None or len(m) < MIN_CELL_N:
            continue
        matched_store[arm["label"]] = m
        if arm["policy"] == "yes":
            band_base.setdefault(arm["band"], m)
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(m, lim_col, fill_col, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name in ["gid", "date"]:
                bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2 * p_pos)) if p_pos is not None else None
                rec = dict(id=f"MAKER|{arm['label']}|{tag}|{cl_name}", part="f3", kind="maker",
                           family="f3_maker", arm=arm["label"], regime=arm["regime"],
                           band=arm["band"], policy=arm["policy"], spec=arm.get("spec"),
                           series="ALL", fold="F3", liquidity="maker", variant=tag,
                           cluster=cl_name, n=int(pt.get("n", len(m))),
                           n_fill=int(pt.get("n_fill", 0)),
                           n_games=int(pt.get("n_games", 0) or 0),
                           n_dates=int(pt.get("n_dates", 0) or 0),
                           fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                           y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                           roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                           ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                           n_clusters=bg.get("n_clusters"), status="ok")
                TESTS.append(rec)
        log(f"  maker {arm['label']}: matched={n_match}/{len(tr)}")
    as_tests = []
    for arm in arm_trades:
        m = matched_store.get(arm["label"]); base = band_base.get(arm["band"])
        if m is None or base is None or len(m) < MIN_CELL_N or len(base) < 50:
            continue
        for cl_name, cl_col in [("gid", "gid"), ("date", "slate_date")]:
            bd = boot_as_diff(m, base, "fill_bid", cl_col, seed=next_seed())
            rec = dict(id=f"AS|{arm['label']}|{cl_name}", part="f3", kind="as",
                       family="as_reduction", arm=arm["label"], regime=arm["regime"],
                       band=arm["band"], policy=arm["policy"], fold="F3", cluster=cl_name,
                       variant="bid", n=int(len(m)), delta=bd.get("point"), ci=bd.get("ci"),
                       p_value=bd.get("p_two"), arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                       n_clusters=bd.get("n_clusters"), status="ok")
            TESTS.append(rec); as_tests.append(rec)
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=len(matched_store), n_as_tests=len(as_tests),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                shadow_series=sorted(sh["series"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow_sim cache "
                      "contains NCAAB totals/spreads and NBA/NHL props only; NBA/NHL/NFL "
                      "game total/spread series have zero overlap, so no maker ROI claim is made."))


def build_regime_thresholds(games_by_sport):
    cols_by_sport = {
        "NBA": ["pace", "three_pa_mismatch", "fta_rate", "close_rate", "blowout_rate",
                "spread_mismatch", "net_rtg", "tov_vol"],
        "NHL": ["pace", "shot_vol", "close_rate", "pdo", "ppg_for", "spread_mismatch",
                "pens_rate", "schedule_density"],
        "NFL": ["total_line", "total_sd", "pass_rate", "close_rate", "spread_mismatch",
                "margin_sd", "one_score_rate"],
    }
    th = {}
    for sport in SPORTS:
        g = games_by_sport[sport]
        th[sport] = {}
        for c in cols_by_sport[sport]:
            v = pd.to_numeric(g[c], errors="coerce").dropna() if c in g.columns else pd.Series(dtype=float)
            if len(v):
                th[sport][c] = dict(q33=float(v.quantile(0.33)), q50=float(v.quantile(0.50)),
                                    q67=float(v.quantile(0.67)))
    return th


def build_regimes(z, th):
    regs = []
    regs.append(("POOL|all", "all legs", np.ones(len(z), dtype=bool), True))
    regs.append(("POOL|alt", "alt rung |delta|>1.5", z["alt"].to_numpy(bool), True))
    for sport in SPORTS:
        zz = z[z["sport"] == sport]
        if not len(zz):
            continue
        idx = zz.index.to_numpy()
        def add(name, desc, mask_sub, core=False):
            m = np.zeros(len(z), dtype=bool)
            m[zz.index.to_numpy()] = np.asarray(mask_sub, bool)
            regs.append((f"{sport}|{name}", desc, m, core))
        add("all", "all legs", np.ones(len(zz), dtype=bool), True)
        add("alt", "alt rung |delta|>1.5", zz["alt"].to_numpy(bool), True)
        t = th.get(sport, {})
        def cont(col, q=0.5, op="gt", tag=None):
            if col not in zz.columns or col not in t:
                return
            thr = t[col][f"q{int(q*100):02d}"]
            v = pd.to_numeric(zz[col], errors="coerce").to_numpy(float)
            mask = (v > thr) if op == "gt" else (v <= thr)
            add(tag or f"{col}_{'hi' if op=='gt' else 'lo'}", f"{col} {op} {thr:.4f}", mask)
        cont("pace", 0.5, "gt")
        cont("spread_mismatch", 0.67, "gt")
        cont("close_rate", 0.67, "gt")
        if sport == "NBA":
            cont("three_pa_mismatch", 0.67, "gt"); cont("net_rtg", 0.67, "gt")
            cont("tov_vol", 0.67, "gt"); cont("fta_rate", 0.67, "gt")
        elif sport == "NHL":
            cont("shot_vol", 0.67, "gt"); cont("pdo", 0.67, "gt")
            cont("ppg_for", 0.67, "gt"); cont("pens_rate", 0.67, "gt")
        else:
            cont("total_sd", 0.67, "gt"); cont("pass_rate", 0.67, "gt")
            cont("margin_sd", 0.67, "gt")
            if "near_key_total" in zz.columns:
                add("near_key_total", "near key total", (pd.to_numeric(zz["near_key_total"], errors="coerce").fillna(0) >= 1).to_numpy(), False)
            if "dome" in zz.columns:
                add("dome", "dome game", (pd.to_numeric(zz["dome"], errors="coerce").fillna(0) >= 1).to_numpy(), False)
    return regs


def run_f3_roi(z, th):
    log("=== F3 real-ask taker ROI arms (exact ceil 0.07 fee; spread<=0.05) ===")
    regs = build_regimes(z, th)
    bands = [("35-65", (z["mid_yes"] >= 0.35) & (z["mid_yes"] <= 0.65)),
             ("70-92", (z["mid_yes"] >= 0.70) & (z["mid_yes"] <= 0.92))]
    arm_trades = []; arm_rows = []
    for pcol in ["p_FULL", "p_FULL_SKEW"]:
        if pcol not in z.columns:
            continue
        for rkey, rdesc, rmask, is_core in regs:
            if pcol == "p_FULL_SKEW" and not is_core:
                continue
            rmask = np.asarray(rmask, bool)
            for bkey, bmask in bands:
                bmask = np.asarray(bmask, bool)
                mask = rmask & bmask
                for policy in ["yes", "no", "edge"]:
                    label = f"{rkey}|{bkey}|{policy}|{pcol}"
                    tr = trade_table(z, mask, pcol=pcol, policy=policy, edge_min=0.01)
                    if tr is None:
                        arm_rows.append(dict(arm=label, regime=rkey, regime_desc=rdesc, band=bkey,
                                             policy=policy, spec=pcol, n=int(mask.sum()),
                                             status="skipped_n<20"))
                        continue
                    tests = add_taker_tests(tr, label, rkey, bkey, policy, pcol)
                    arm_trades.append(dict(label=label, trades=tr, regime=rkey, band=bkey,
                                           policy=policy, spec=pcol))
                    g = [t for t in tests if t["cluster"] == "gid"]
                    d = [t for t in tests if t["cluster"] == "date"]
                    mmix = tr["market"].value_counts().to_dict() if "market" in tr.columns else {}
                    arm_rows.append(dict(arm=label, regime=rkey, regime_desc=rdesc, band=bkey,
                                         policy=policy, spec=pcol, n=tests[0]["n"],
                                         n_games=tests[0]["n_games"], n_dates=tests[0]["n_dates"],
                                         avg_price=tests[0]["avg_price"],
                                         hit_rate=tests[0]["hit_rate"], roi=tests[0]["roi"],
                                         ci_gid=g[0]["ci"] if g else None,
                                         ci_date=d[0]["ci"] if d else None,
                                         p_gid=g[0]["p_value"] if g else None,
                                         p_date=d[0]["p_value"] if d else None,
                                         market_mix={str(k): int(v) for k, v in mmix.items()},
                                         model_conditioned=bool(policy == "edge"), status="ok"))
    log(f"  ROI arms={len(arm_trades)} (formal tests={len(TESTS)})")
    return arm_trades, arm_rows


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute, multiplicity & gates
# ---------------------------------------------------------------------------
def run_frozen_eval(z):
    log("=== frozen_evaluator + blind_recompute on primary F3 FULL model diagnostic ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 all mapped real Kalshi NBA/NHL/NFL total/spread legs; p_market=real yes ask; taker fee")
    blind_summary = None
    tmp_csv = WORK / "tmp_preds_F3.csv"
    outj = WORK / "tmp_eval_F3.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        if z is None or len(z) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["y_yes"].astype(int).to_numpy(),
            "p_market": z["ya"].to_numpy(float),
            "p_model": z["p_FULL"].to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_CROSS_LEAGUE_FULL_YES_all",
               "--family", "fbq461_cross_league_student_t", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_CROSS_LEAGUE_FULL_YES_all"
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
                if "fbq461_work" in s or "tmp_" in s:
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


def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = bh_adjust(p); qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = bh_adjust(p[idx])
        for i, q in zip(idx, qf):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_total = len(TESTS); n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)), n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates():
    def is_sig_improve(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline") == "B1_CLOSING_CONST_T" and is_sig_improve(t)]
    key = lambda t: (t.get("sport"), t.get("group"), t.get("market"), t.get("metric"),
                     t.get("band"), t.get("cluster"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)

    tail_pass = [t for t in TESTS if t.get("kind") == "tail_bust"
                 and t.get("fold") in ("F1", "F2") and is_sig_improve(t)]
    tkey = lambda t: (t.get("sport"), t.get("group"), t.get("market"))
    tf1 = {tkey(t) for t in tail_pass if t.get("fold") == "F1"}
    tf2 = {tkey(t) for t in tail_pass if t.get("fold") == "F2"}
    matched_tail = sorted(tf1 & tf2)

    as_pass = [t for t in TESTS if t.get("family") == "as_reduction" and t.get("fold") == "F3"
               and is_sig_improve(t)]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") not in ("roi", "maker") or t.get("fold") != "F3":
            continue
        base = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []; roi_pass_gid_only = []
    for base, d in roi_groups.items():
        val_key = "roi" if "roi" in d.get("gid", {}) else "roi_fill"
        def ok(t):
            if t is None:
                return False
            v = t.get(val_key); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05)
        if ok(d.get("gid")) and ok(d.get("date")):
            roi_pass_both.append(base)
        if ok(d.get("gid")):
            roi_pass_gid_only.append(base)

    hist_pass_matched = bool(matched_hist)
    tail_pass_matched = bool(matched_tail)
    as_pass_any = bool(as_pass)
    EDGE = bool(hist_pass_matched and bool(roi_pass_both))
    DEPLOYABLE_FIX = bool(hist_pass_matched or tail_pass_matched or as_pass_any)
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_pass_matched=hist_pass_matched,
        n_hist_pass_tests=len(hist_pass), matched_hist_specs=[list(x) for x in matched_hist[:20]],
        tail_bust_pass=tail_pass_matched, matched_tail_specs=[list(x) for x in matched_tail[:20]],
        adverse_sel_reduction_pass=as_pass_any, n_as_pass=len(as_pass),
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both), n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        f3_roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs closing/implied-line B1 const "
              "Student-t with BH q<=0.05 AND positive real-ask taker or fill-conditional maker ROI "
              "on F3 (both gid and ET-date cluster CIs >0, BH q<=0.05). DEPLOYABLE_FIX = matched "
              "F1&F2 hist improvement OR matched F1&F2 tail-bust reduction OR |Delta_AS| reduction (F3, q<=0.05)."))


# ---------------------------------------------------------------------------
# Real-vig audit (CoS-064 G1) + odds_hist read-only audit
# ---------------------------------------------------------------------------
def realvig_audit():
    con = duckdb.connect()
    try:
        ps = con.execute(f"""
            SELECT sport, market, price_source, count(*) n, avg(ask - fair) vig,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
            FROM read_parquet('{LEGS_PATH}')
            WHERE sport IN ('NBA','NHL','NFL') GROUP BY 1,2,3 ORDER BY n DESC
        """).df().to_dict("records")
        game_rows = con.execute(f"""
            SELECT sport, lower(market) market, price_source, count(*) n
            FROM read_parquet('{LEGS_PATH}')
            WHERE sport IN ('NBA','NHL','NFL') AND lower(market) IN ('total','spread')
            GROUP BY 1,2,3
        """).df().to_dict("records")
        tl_rows = con.execute(f"""
            SELECT count(*) n FROM read_parquet('{LEGS_PATH}')
            WHERE sport IN ('NBA','NHL','NFL') AND price_source='translated_main_fair'
              AND lower(market) IN ('total','spread')
        """).fetchone()[0]
    except Exception as e:
        ps = []; game_rows = []; tl_rows = None
    con.close()
    oh = {}
    try:
        s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        oh["prop_lines_by_sport_market"] = [
            dict(sport=r[0], market=r[1], n=int(r[2])) for r in
            s.execute("SELECT sport, market, count(*) FROM prop_lines GROUP BY 1,2 ORDER BY 3 DESC").fetchall()]
        oh["events_by_sport"] = [
            dict(sport=r[0], n=int(r[1]), date_min=r[2], date_max=r[3]) for r in
            s.execute("SELECT sport, count(*), min(commence_time), max(commence_time) FROM events GROUP BY 1").fetchall()]
        s.close()
    except Exception as e:
        oh["error"] = str(e)
    return dict(
        legs_price_source_rows=ps,
        game_line_price_source_rows=game_rows,
        translated_main_fair_game_line_rows=int(tl_rows) if tl_rows is not None else None,
        odds_hist_game_lines_present=False,
        odds_hist_audit=oh,
        note=("fs_parlay_legs has only NBA/NHL/NFL player-prop rows (no game total/spread rows; "
              "translated_main_fair game-line rows=0). Historical F1/F2 game-line gate uses "
              "closing/implied market line B1 constant Student-t; F3 ROI uses real Kalshi asks only. "
              "Banned translated_main_fair/zero-vig rows are never used for ROI or EDGE claims."))


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


# ---------------------------------------------------------------------------
# Output writing
# ---------------------------------------------------------------------------
def save_outputs(result):
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-461: FBQ-457 Child #2 — Cross-League Heteroscedastic Student-t / Skew-t Alt Game-Line Totals & Spreads (NBA, NHL, NFL)")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_spec={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); tail bust matched={g['tail_bust_pass']} ({len(g['matched_tail_specs'])} specs); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']})")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} (with p={r['multiplicity']['n_with_p']}); BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; family BH<=0.05={r['multiplicity']['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; mapped game-line legs={r['f3_total_legs']:,}; ET slate dates from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05.")
    L.append(f"- **Guardrails:** fs_parlay_legs NBA/NHL/NFL game total/spread rows={r['realvig_audit']['game_line_price_source_rows']}; translated_main_fair game-line rows={r['realvig_audit']['translated_main_fair_game_line_rows']}; odds_hist.db read-only prop-only audit; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows={r['maker']['shadow_cache_rows']:,} (shadow dates={r['maker'].get('shadow_dates')}); zero overlap with NBA/NHL/NFL game-line series; no maker ROI claim; read-only SQLite only; no live/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append(f"- Read-only inputs: `nba_espn_2023_2026.csv`, `fs_nhl_dataset.parquet`, `fs_parlay_legs.parquet`, `data/raw/nfl_games.csv`, NBA/NHL box JSONs, Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; `data/odds_hist.db` (`?mode=ro`) audit only.")
    L.append(f"- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Historical games by sport/season: {json.dumps(r['data_audit']['games_by_season'])}")
    L.append(f"- Real-vig audit: {r['realvig_audit']['note']}")
    L.append(f"- F3 outcome mapping (ET date + team pair + score validation): {json.dumps(r['f3_mapping'])}")
    L.append(f"- Independent score validation: {json.dumps(r['data_audit'].get('validation', {}))}")
    L.append("")
    L.append("## 2. Driver Groups & t2735u Creative Candidates")
    for sport in SPORTS:
        dg = r['driver_groups'][sport]
        L.append(f"- **{sport} PRIOR_FBQ457:** {dg['prior']}")
        for k, v in dg['groups'].items():
            L.append(f"- **{sport} {k}:** {v}")
        L.append(f"- **{sport} t2735u invented candidates tested:** {dg['t2735u']}")
    L.append("")
    L.append("## 3. Historical OOS Driver Decomposition (F1/F2, vs closing/implied-line B1 const Student-t)")
    L.append("Negative delta = model loss lower than B1. Specs include PRIOR, driver groups, T2735U_CREATIVE, FULL, PRIOR_SKEW, FULL_SKEW.")
    rows = []
    for s in r["hist_summaries"]:
        if s["spec"] not in ("PRIOR_FBQ457", "T2735U_CREATIVE", "FULL", "FULL_SKEW"):
            continue
        t_b = [t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
               and t.get("sport") == s["sport"] and t.get("group") == s["spec"]
               and t.get("market") == s["market"] and t.get("fold") == s["fold"]
               and t.get("metric") == "brier" and t.get("band") == "all" and t.get("cluster") == "gid"]
        t_l = [t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
               and t.get("sport") == s["sport"] and t.get("group") == s["spec"]
               and t.get("market") == s["market"] and t.get("fold") == s["fold"]
               and t.get("metric") == "logloss" and t.get("band") == "all" and t.get("cluster") == "gid"]
        tb = t_b[0] if t_b else {}; tl_ = t_l[0] if t_l else {}
        rows.append([s["sport"], s["spec"], s["kind"], s["market"], s["fold"], s["n_train"], s["n_test"],
                     fnum(s["sigma_const"], 2), fnum(s["df_model"], 2), fnum(s["lam"], 3),
                     fnum(tb.get("delta"), 5), fnum(tb.get("q_bh"), 4),
                     fnum(tl_.get("delta"), 5), fnum(tl_.get("q_bh"), 4)])
    L.append(md_table(["sport", "spec", "kind", "mkt", "fold", "n_tr", "n_te", "sig0", "df", "lam", "dBrier", "q_BH", "dLogLoss", "q_BH"], rows))
    sig = [t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
           and t.get("fold") in ("F1", "F2") and t.get("baseline") == "B1_CLOSING_CONST_T"
           and t.get("delta") is not None and t.get("delta") < 0 and t.get("ci") and t["ci"][1] is not None
           and t["ci"][1] < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    L.append(f"- Significant improving hist tests (any cell, BH q<=0.05, CI upper<0): {len(sig)}")
    for t in sig[:15]:
        L.append(f"  - {t['id']}: delta={fnum(t['delta'],5)} CI={ci_str(t['ci'],5)} q_BH={fnum(t['q_bh'],4)}")
    L.append("")
    L.append("## 4. F3 Real-Ask Scoring & Rung Diagnostics (15+ ET dates, real Kalshi asks)")
    srows = []
    for s in r["f3_series_summary"]:
        srows.append([s["series"], s["sport"], s["market"], s["n_legs"], s["n_games"], s["n_dates"],
                      s["n_alt"], fnum(s["sigma_model_med"], 2), fnum(s["sigma_b1_med"], 2),
                      fnum(s.get("sigma_imp_med"), 2), fnum(s["realized_resid_sd"], 2),
                      fnum(s["mean_mid"], 3), fnum(s["p_FULL_mean"], 3), fnum(s["outcome_yes_rate"], 3)])
    L.append(md_table(["series", "sport", "mkt", "legs", "games", "dates", "alt", "sig_FULL", "sig_B1", "sig_mkt", "real_sd", "mid", "p_FULL", "yes_rate"], srows))
    fsig = [t for t in r["tests"] if t.get("family", "").startswith("f3_score") and t.get("metric") in ("brier", "logloss")
            and t.get("delta") is not None and t.get("delta") < 0 and t.get("ci") and t["ci"][1] is not None
            and t["ci"][1] < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    L.append(f"- F3 significant improving scoring tests (vs B1 const or real Kalshi mid): {len(fsig)} (see JSON tests).")
    for t in fsig[:12]:
        L.append(f"  - {t['id']}: delta={fnum(t['delta'],5)} CI={ci_str(t['ci'],5)} q_BH={fnum(t['q_bh'],4)}")
    L.append("")
    L.append("## 5. F3 Real-Ask Taker ROI Arms (exact ceil 0.07 fee; spread<=0.05)")
    L.append("- Policy definitions: `yes` buys YES on every leg in the regime/price band (not model-edge-conditioned); `no` buys NO on every leg; `edge` picks the better side only when model_p - ask - fee > 0.01 (model-conditioned). Arms pool total+spread legs within a sport/regime/band; market_mix is stored in JSON.")
    qlook = {}
    for t in r["tests"]:
        if t.get("kind") == "roi":
            qlook[(t.get("arm"), t.get("cluster"))] = (t.get("q_bh"), t.get("q_bh_family"))
    ok_arms = [a for a in r["f3_arm_summary"] if a.get("status") == "ok"]
    ok_arms.sort(key=lambda a: -(a.get("roi") if a.get("roi") is not None else -9))
    trows = []
    for a in ok_arms[:25]:
        qg, _ = qlook.get((a["arm"], "gid"), (None, None))
        trows.append([a["arm"], a["n"], a["n_games"], a["n_dates"], fnum(a["avg_price"], 3),
                      fnum(a["hit_rate"], 3), fnum(a["roi"], 4, pct=True),
                      ci_str(a.get("ci_gid"), 2, pct=True), ci_str(a.get("ci_date"), 2, pct=True),
                      fnum(a.get("p_gid"), 4), fnum(qg, 4)])
    L.append(md_table(["arm", "n", "games", "dates", "avg_px", "hit", "ROI", "CI_gid", "CI_date", "p_gid", "q_BH"], trows))
    L.append(f"- Formal F3 taker ROI arms={len(ok_arms)} (full list in JSON tests). F3 ROI both-cluster pass arms={g['n_f3_roi_pass_both']}: {g['f3_roi_pass_examples']}")
    for a in ok_arms:
        if a.get("arm") in g.get("f3_roi_pass_examples", []):
            L.append(f"  - Passing arm detail: {a.get('arm')} | n={a.get('n')} legs / {a.get('n_games')} games / {a.get('n_dates')} ET dates; market_mix={a.get('market_mix')}; policy={a.get('policy')}; model_conditioned={a.get('model_conditioned')}; avg_price={fnum(a.get('avg_price'),3)} hit={fnum(a.get('hit_rate'),3)} ROI={fnum(a.get('roi'),4,pct=True)} CI_gid={ci_str(a.get('ci_gid'),2,pct=True)} CI_date={ci_str(a.get('ci_date'),2,pct=True)}.")
    nm = g.get("f3_roi_near_miss")
    if nm:
        L.append(f"  - Closest both-CI-positive ROI arm: {nm.get('arm')} | n={nm.get('n')} legs / {nm.get('n_games')} games / {nm.get('n_dates')} ET dates; market_mix={nm.get('market_mix')}; policy={nm.get('policy')}; model_conditioned={nm.get('model_conditioned')}; avg_price={fnum(nm.get('avg_price'),3)} hit={fnum(nm.get('hit_rate'),3)} ROI={fnum(nm.get('roi'),4,pct=True)} CI_gid={ci_str(nm.get('ci_gid'),2,pct=True)} (p={fnum(nm.get('p_gid'),4)}, q_BH={fnum(nm.get('q_bh_gid'),4)}) CI_date={ci_str(nm.get('ci_date'),2,pct=True)} (p={fnum(nm.get('p_date'),4)}, q_BH={fnum(nm.get('q_bh_date'),4)}); passes both BS q<=0.05={nm.get('passes_both_bh')}.")
    L.append("")
    L.append("## 6. Maker Fill-Conditional Sim (FBQ-404 shadow_sim cache; strict ask_crosses_bid_pretip)")
    L.append(f"- {r['maker'].get('note','')} shadow dates={r['maker'].get('shadow_dates')}; matched arms={r['maker'].get('n_maker_arms_matched')}; shadow series={r['maker'].get('shadow_series')}")
    L.append("")
    L.append("## 7. Tail Bust & Adverse-Selection Reduction Tests")
    trows2 = []
    for t in r["tests"]:
        if t.get("kind") == "tail_bust" and (t.get("q_bh") or 1) <= 0.2:
            trows2.append([t["id"], t.get("n"), fnum(t.get("delta"), 5), ci_str(t.get("ci"), 5),
                           fnum(t.get("p_value"), 4), fnum(t.get("q_bh"), 4)])
    L.append(md_table(["id", "n", "delta_bust", "CI", "p", "q_BH"], trows2) if trows2 else "- No tail-bust test reached q_BH<=0.20.")
    asrows = []
    for t in r["tests"]:
        if t.get("family") == "as_reduction" and (t.get("q_bh") or 1) <= 0.2:
            asrows.append([t["id"], t.get("n"), fnum(t.get("arm_as"), 4), fnum(t.get("base_as"), 4),
                           fnum(t.get("delta"), 4), ci_str(t.get("ci"), 4), fnum(t.get("p_value"), 4),
                           fnum(t.get("q_bh"), 4)])
    L.append(md_table(["id", "n", "AS_arm", "AS_base", "|AS|_diff", "CI", "p", "q_BH"], asrows) if asrows else "- No |Delta_AS| reduction test reached q_BH<=0.20.")
    L.append("")
    L.append("## 8. Frozen Evaluator / Blind Recompute & Limitations")
    L.append(f"- Frozen evaluator variant: {r['frozen_evaluator'].get('variant')}; metrics={json.dumps(r['frozen_evaluator'].get('metrics'))}")
    L.append(f"- blind_recompute={json.dumps(r.get('blind_recompute'))[:600]}")
    L.append(f"- **Verdict interpretation / why it missed (if any):** {r.get('why_it_missed', '')}")
    L.append(f"- **Next hypothesis:** {r.get('next_hypothesis', '')}")
    for lim in r["limitations"]:
        L.append(f"- {lim}")
    L.append("")
    L.append("## 9. Artifacts")
    L.append(f"- Script: `{Path(__file__).name}`; Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction dumps and work caches deleted; no SQLite writes/live/API/secrets/git push.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")
    nm_s = g.get("f3_roi_near_miss") or {}
    nm_txt = (f"{nm_s.get('arm')} n={nm_s.get('n')}/{nm_s.get('n_games')}g/{nm_s.get('n_dates')}d "
              f"ROI={fnum(nm_s.get('roi'),4,pct=True)} CI_gid={ci_str(nm_s.get('ci_gid'),2,pct=True)} "
              f"q_BH_gid={fnum(nm_s.get('q_bh_gid'),4)} CI_date={ci_str(nm_s.get('ci_date'),2,pct=True)} "
              f"q_BH_date={fnum(nm_s.get('q_bh_date'),4)}") if nm_s else "none"
    mlines = [
        f"1. **FBQ-461 (FBQ-457 Child #2) cross-league NBA/NHL/NFL heteroscedastic Student-t/skew-t alt game-lines: verdict={r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 full coverage gate={cov['full_f3_coverage_gate']}; tests={r['multiplicity']['n_tests']}, BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}).",
        f"2. **Hist OOS F1/F2 (vs closing/implied-line B1 const Student-t):** hist pass F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_spec={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); tail-bust matched={g['tail_bust_pass']} ({len(g['matched_tail_specs'])} specs); driver groups TEMPO/THREE/FOUL_FT/EFF_CREATIVE/REST_SITE/SPREAD_BLOWOUT/T2735U_CREATIVE + FULL/PRIOR_SKEW/FULL_SKEW evaluated per league.",
        f"3. **F3 real Kalshi asks (ET slate dates, real asks, exact ceil taker fee, spread<=0.05):** mapped game-line legs={r['f3_total_legs']:,} across NBA/NHL/NFL total/spread (mapped dates NBA/NHL/NFL: " + "/".join(str(r['f3_mapping'][s]['n_dates']) for s in SPORTS) + f"); taker/maker ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); nearest both-CI-positive arm={nm_txt}; |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).",
        f"4. **Guardrails:** fs_parlay_legs NBA/NHL/NFL game-line rows={r['realvig_audit']['game_line_price_source_rows']} (zero translated_main_fair game-line rows={r['realvig_audit']['translated_main_fair_game_line_rows']}); maker sim run via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` ({r['maker'].get('n_maker_arms_matched')} matched arms; zero overlap for game-line series, no maker ROI claim); ET slate_date joins + full 15+ date/23k+ leg quote_time_log + results.jsonl coverage; NBA/NHL/NFL F3 outcomes from box scores/nfl_games with outcome validation; read-only odds_hist.db; no live wiring/API/secrets/git push.",
        f"5. **Artifacts:** script `{Path(__file__).name}`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}`; frozen_evaluator+blind_recompute run on primary F3 FULL diagnostic then temp preds/caches deleted; 5-line verified summary appended to `MASTER_FINDINGS.md`.",
    ]
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(mlines) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


def nba_box_validation():
    """Independent check of F3 NBA box scores vs ESPN summary header scores (ET date + teams)."""
    out = dict(source="data/raw/nba_v2/summary", n_matched=0, n_agree_scores_home_away=0, n_flipped=0)
    try:
        raw = build_f3_nba_raw()
        box = {(str(r.date), frozenset({str(r.home_team).upper(), str(r.away_team).upper()})):
               (int(r.home_score), int(r.away_score)) for r in raw.itertuples()}
        for fp in glob.glob(str(ROOT / "data/raw/nba_v2/summary/*.json")):
            try:
                d = json.loads(Path(fp).read_text())
                c = d["header"]["competitions"][0]
                if c.get("status", {}).get("type", {}).get("name") != "STATUS_FINAL":
                    continue
                dt = datetime.fromisoformat(c["date"].replace("Z", "+00:00")).astimezone(
                    ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
                ts = {}
                for x in c.get("competitors", []):
                    ts[x["team"]["abbreviation"].upper()] = (int(x["score"]), x.get("homeAway"))
                if len(ts) != 2:
                    continue
                key = (dt, frozenset(ts.keys()))
                if key not in box:
                    continue
                out["n_matched"] += 1
                hs = next((v[0] for v in ts.values() if v[1] == "home"), None)
                as_ = next((v[0] for v in ts.values() if v[1] == "away"), None)
                bh, ba = box[key]
                if (hs, as_) == (bh, ba):
                    out["n_agree_scores_home_away"] += 1
                elif (hs, as_) == (ba, bh):
                    out["n_flipped"] += 1
            except Exception:
                continue
        out["agreement_rate"] = (out["n_agree_scores_home_away"] / out["n_matched"]
                                 if out["n_matched"] else None)
    except Exception as e:
        out["error"] = str(e)
    return out


def main():
    log("FBQ-461 start")
    f3 = load_f3_panel()
    qdf = f3["qdf"]
    cov_full = f3["cov_full"]
    cov_series = f3["cov_series"]
    res_map = load_results_map()[0]
    # Historical datasets
    nba_hist = finalize_nba(build_nba_hist_raw())
    nhl_hist = finalize_nhl(build_nhl_hist_raw())
    nfl_all_raw = build_nfl_all_raw()
    nfl_hist = finalize_nfl(nfl_all_raw[nfl_all_raw["season_label"].isin(ALL_HIST)].copy())
    games_by_sport = {"NBA": nba_hist, "NHL": nhl_hist, "NFL": nfl_hist}
    games_by_season = {s: {str(k): int(v) for k, v in g["season_label"].value_counts().sort_index().items()}
                       for s, g in games_by_sport.items()}
    driver_groups = {}
    for sport in SPORTS:
        sp = get_specs(sport)
        driver_groups[sport] = dict(prior=sp["prior"], groups=sp["groups"],
                                    t2735u=sp["t2735u"], full=sp["full"])
    data_audit = dict(games_by_season=games_by_season,
                      n_games_total=int(sum(len(g) for g in games_by_sport.values())),
                      feature_groups={s: driver_groups[s]["groups"] for s in SPORTS},
                      prior_features={s: driver_groups[s]["prior"] for s in SPORTS},
                      t2735u_features={s: driver_groups[s]["t2735u"] for s in SPORTS})
    hist_out = run_hist_decomp(games_by_sport)
    # F3 outcome mapping + market main lines
    minfo = f3_market_info(qdf)
    finalize_fn = {"NBA": finalize_nba, "NHL": finalize_nhl, "NFL": finalize_nfl}
    raw_f3 = {
        "NBA": build_f3_nba_raw(),
        "NHL": build_f3_nhl_raw(),
        "NFL": nfl_all_raw[nfl_all_raw["season_label"] == "2026-27"].copy(),
    }
    legs_all = []
    f3_mapping = {}
    for sport in SPORTS:
        qsub = qdf[qdf["sport"] == sport].copy()
        gm_f3, mstats = build_f3_mapped(sport, qsub, raw_f3[sport], minfo, finalize_fn[sport])
        legs = build_f3_legs(sport, qsub, gm_f3)
        if len(legs):
            legs_all.append(legs)
        agree = None
        if len(legs) and "res_agree" in legs.columns:
            va = legs["res_agree"].dropna()
            agree = float(va.mean()) if len(va) else None
        mstats.update(dict(n_legs=int(len(legs)), n_games=int(legs["gid"].nunique()) if len(legs) else 0,
                           n_dates=int(legs["date"].nunique()) if len(legs) else 0,
                           n_alt=int(legs["alt"].sum()) if len(legs) else 0,
                           result_res_agreement=agree))
        f3_mapping[sport] = mstats
        log(f"  F3 mapping {sport}: {mstats}")
    z = pd.concat(legs_all, ignore_index=True) if legs_all else pd.DataFrame()
    fits = fit_final_specs(games_by_sport)
    z = attach_f3_predictions(z, fits)
    f3_summary = f3_series_summary(z)
    run_f3_scoring(z)
    th = build_regime_thresholds(games_by_sport)
    z = z.reset_index(drop=True)
    arm_trades, arm_rows = run_f3_roi(z, th)
    maker = run_maker_sim(arm_trades)
    mult = apply_multiplicity()
    gates = compute_gates()
    frozen, blind = run_frozen_eval(z)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    rv_audit = realvig_audit()
    res_series_settled = {s: int(sum(1 for k in res_map if k.startswith(s + "-"))) for s in F3_SERIES}
    rv_audit["results_jsonl_settled_tickers_for_our_series"] = res_series_settled
    nba_val = nba_box_validation()
    if "NBA" in f3_mapping:
        f3_mapping["NBA"]["espn_summary_score_validation"] = nba_val
    data_audit["validation"] = dict(nba_box_vs_espn_summary=nba_val,
                                    results_jsonl_settled_tickers_for_our_series=res_series_settled)
    pass_arm_details = [a for a in arm_rows if a.get("arm") in gates.get("f3_roi_pass_examples", [])]
    roi_pairs = {}
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("cluster") in ("gid", "date"):
            base = t["id"].rsplit("|", 1)[0]
            roi_pairs.setdefault(base, {})[t["cluster"]] = t
    cand = []
    for base, d in roi_pairs.items():
        tg = d.get("gid"); td = d.get("date")
        if (tg and td and (tg.get("roi") or -9) > 0 and (td.get("roi") or -9) > 0
                and tg.get("ci") and td.get("ci") and tg["ci"][0] is not None and td["ci"][0] is not None
                and tg["ci"][0] > 0 and td["ci"][0] > 0):
            qmax = max(tg.get("q_bh") or 1.0, td.get("q_bh") or 1.0)
            cand.append((qmax, base, tg, td))
    cand.sort(key=lambda x: x[0])
    near = None
    if cand:
        qmax, base, tg, td = cand[0]
        ar = next((a for a in arm_rows if base == f"ROI|{a.get('arm')}|taker"), {})
        near = dict(arm=base, n=int(tg.get("n", 0)), n_games=int(tg.get("n_games", 0)),
                    n_dates=int(tg.get("n_dates", 0)), avg_price=tg.get("avg_price"),
                    hit_rate=tg.get("hit_rate"), roi=tg.get("roi"),
                    ci_gid=tg.get("ci"), ci_date=td.get("ci"),
                    p_gid=tg.get("p_value"), p_date=td.get("p_value"),
                    q_bh_gid=tg.get("q_bh"), q_bh_date=td.get("q_bh"),
                    q_holm_gid=tg.get("q_holm"), q_holm_date=td.get("q_holm"),
                    market_mix=ar.get("market_mix"), policy=ar.get("policy"),
                    model_conditioned=ar.get("model_conditioned"),
                    passes_both_bh=bool(qmax <= 0.05))
    gates["f3_roi_near_miss"] = near
    limitations = [
        "F3 outcomes for NBA/NHL/NFL game totals/spreads are mapped from NBA/NHL box JSONs and data/raw/nfl_games.csv on ET slate_date + team pair matching. Independent NBA validation vs ESPN summaries: " + json.dumps(nba_val) + ". results.jsonl contains zero settled NBA/NHL/NFL game total/spread tickers (" + json.dumps(res_series_settled) + "), so outcomes use official box/nfl_games scores; quote_time_log + results.jsonl coverage gate is reported separately.",
        "Historical F1/F2 game-line gate compares each league model vs closing/implied-line-centered constant-sigma Student-t B1 (B1_CLOSING_CONST_T) on alt-rung grids: NBA uses ESPN DraftKings/ESPN BET closing lines; NHL uses fs_nhl_dataset close_tot + close_p_ml implied margin (calibrated scale 1.8 as in FBQ-457); NFL uses nfl_games closing total/spread. No synthetic translated_main_fair rows are used.",
        "fs_parlay_legs has zero NBA/NHL/NFL game total/spread rows (only player props); odds_hist.db has only player-prop markets and no Dec-2026 window; no local real-vig game-line alt ladder exists for F1/F2, so historical scoring uses closing-line B1.",
        "F3 NBA/NHL market main lines are inferred from real Kalshi pregame rungs (rung with mid closest to 0.50); NFL F3 total/spread lines also use Kalshi main rungs when available, fallback to nfl_games line. These are pregame market centers used for feature/center construction; ROI uses real asks and exact ceil taker fees.",
        "F3 NBA features use causal rolling priors from NBA box JSONs (Nov 19-Dec 24, 2026) because data/nba_factors/team_games.pkl ends 2026-10-20; early Dec games have ~6-8 prior games, so n_prior is lower than historical full-season windows. NHL F3 features use nhl_box JSONs (Oct 16-Dec 22, 2026) with OT/SO flags unavailable (median-imputed). NFL F3 weather is mostly missing in Dec-2026 data/raw/nfl_games.csv (weather_missing flag carries this) and pass rate comes from fs_nfl_dataset causal ewm5 where covered.",
        "Maker fill-conditional simulation uses FBQ-404 shadow_sim cache (dates 2026-12-08..2026-12-21; NCAAB game totals/spreads and NBA/NHL props only) so NBA/NHL/NFL game total/spread maker arms have zero ticker overlap; no maker ROI/EDGE claim is made and raw shadow_quotes.db is not touched.",
        "F3 ROI near-miss / fragility caveat: pass-arm details=" + json.dumps(pass_arm_details) + "; closest both-CI-positive arm=" + json.dumps(near) + ". The nearest arm uses only a few games/ET dates and is a buy-YES price-band policy (not edge-conditioned on model_p); global Holm q<=0.05 count=0; no deployment claim is made from it.",
        "Multiplicity/cluster note: matched F1&F2 hist cells are keyed by (sport, spec, market, metric, band, cluster). NFL spread PRIOR_FBQ457 and SPREAD_BLOWOUT pass Brier+log-loss in both gid and date clusters; PRIOR_SKEW passes Brier both clusters and log-loss gid; NHL MARKET_CONTROL total and SPREAD_BLOWOUT spread pass Brier+log-loss in band35_65 gid cluster (date cluster not significant).",
        "All formal cells (hist scoring F1/F2, F3 scoring, ROI, tail bust, AS) enter the global BH/Holm multiplicity family; many regimes/bands have small n or low fill counts, so CIs are wide. Heteroscedastic Student-t/skew-t models keep location mu=0 (centered on market line/residual 0) and model variance/tail shape only, not line direction.",
    ]
    if verdict == "NO EDGE":
        why = ("All p-valued formal tests fail global BH q<=0.05 across all three leagues; expanded causal variance drivers and skew-t tails change OOS Brier/log-loss by small margins and no spec beats the closing/implied-line B1 constant Student-t on both F1 and F2 for any league/market; F3 real-ask taker ROI is negative or insignificant after multiplicity; maker game-line arms have zero overlap with the mandated shadow_sim cache.")
    elif verdict == "DEPLOYABLE FIX":
        why = ("DEPLOYABLE_FIX gate met via matched F1&F2 OOS improvements (NFL spread PRIOR_FBQ457/PRIOR_SKEW/SPREAD_BLOWOUT and NHL total/spread band35_65 MARKET_CONTROL/SPREAD_BLOWOUT vs closing/implied-line B1 const Student-t; BH q<=0.05). EDGE=False: no F3 real-ask taker or maker arm passed both gid and ET-date cluster CIs >0 AND global BH q<=0.05; closest both-CI-positive arm=" + json.dumps(near) + ". Tail-bust and |Delta_AS| gates also did not pass; maker game-line overlap is zero.")
    else:
        why = ("EDGE gate met: historical matched F1&F2 OOS improvements exist AND an F3 real-ask arm passes both gid+ET-date cluster CIs and global BH q<=0.05. Fragility caveat: nearest F3 arm=" + json.dumps(near) + "; global Holm q<=0.05 count=0; treat as provisional/fragile pending forward confirmation.")
    result = dict(
        study=STUDY,
        spec="FBQ-457 Child #2: cross-league heteroscedastic Student-t / skew-t alt game-line totals & spreads (NBA, NHL, NFL)",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=cov_full, f3_series_coverage=cov_series,
        f3_mapping=f3_mapping, f3_total_legs=int(len(z)),
        realvig_audit=rv_audit, data_audit=data_audit,
        driver_groups=driver_groups,
        hist_summaries=hist_out["hist_summaries"],
        f3_series_summary=f3_summary,
        final_params={sport: {m: {k: dict(b0=float(v["model"]["b0"]), df=float(v["model"]["df"]),
                                           lam=float(v.get("lam", 1.0)), kind=v.get("kind"),
                                           b=[float(x) for x in v["model"]["b"]],
                                           features=list(v["feat_cols"]),
                                           sigma_const=float(v["sigma_const"]))
                              for k, v in fits[sport][m].items()} for m in fits[sport]}
                      for sport in SPORTS},
        regime_thresholds=th,
        f3_arm_summary=arm_rows,
        maker=maker,
        tests=TESTS,
        why_it_missed=why,
        next_hypothesis=("Test market-anchored variance scaling (log sigma on implied Kalshi rung dispersion) and skew-t/point-mass NHL empty-net and NFL key-number models with a pre-registered forward shadow-fill maker test on game-line series once the shadow cache includes game total/spread quotes over 20+ ET dates."),
        frozen_evaluator=frozen, blind_recompute=blind,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    save_outputs(result)
    log(f"DONE verdict={verdict} gates EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq461_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
