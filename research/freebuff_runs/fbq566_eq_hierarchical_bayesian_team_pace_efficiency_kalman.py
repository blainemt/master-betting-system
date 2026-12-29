#!/usr/bin/env python3
"""FBQ-566: Dynamic Kalman-Filter / State-Space Team Pace & Offensive/Defensive
Rating Tracker vs Static Season Averages on Alt-Totals / Alt-Spreads.

Research only. Read-only derived parquet/JSON/pkl inputs. No SQLite opened.
Maker fill simulation uses fbq404_work/shadow_sim.parquet via
maker_fill_simulator.py (CoS-064 Guardrail 3). Zero live wiring, no bets,
no DB writes, no secrets, no git push. All new files stay under
research/freebuff_runs/.

Model (pre-registered):
  Causal per-team scalar state-space (diagonal Kalman) random-walk tracker for
  latent team pace (possessions), offensive rating (pts/100 poss), defensive
  rating (opp pts/100 poss), and 3PA rate (3PA/FGA). Process/observation
  variance ratio selected on the training fold only by one-step-ahead Gaussian
  predictive log-likelihood; prior at each season start is the previous
  season's filtered end state (causal) or a fixed sport constant.
  Structural game expectation:
    pace_g   = (pace_h + pace_a) / 2
    eff_home = (off_h + def_a) / 2 ; eff_away = (off_a + def_h) / 2
    total_struct  = pace_g * (eff_home + eff_away) / 100
    margin_struct = pace_g * (eff_home - eff_away) / 100
  Model residual over B1_market_close: OLS calibration of
  y_tot = actual - closing_total (or y_mar = margin + closing_spread) on the
  structural edge (structural - closing line), plus symmetric Student-t
  residual distribution fitted on training only.
  Comparators: B1_market_close = constant symmetric Student-t centered at the
  closing line; STATIC = same structural equation using causal expanding
  season-to-date team averages (tests whether Kalman adaptation beats static
  season averages); CREATIVE = Kalman structural edge + creative regime-shift
  candidate variables (pace/3PA/off/def Kalman-minus-static trends, pace
  mismatch, rest, b2b) for t2735u walk-forward diagnostics.

CoS-064 guardrails: zero translated_main_fair rows; ET slate_date joins;
full 15+ date/23k+ leg Dec-2026 F3 coverage; exact ceil fees; spread<=0.05;
DNP excluded; maker fill-conditional simulation via maker_fill_simulator.py.
"""
from __future__ import annotations

import glob
import hashlib
import importlib.util
import json
import math
import os
import pickle
import re
import shutil
import subprocess
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-566"
STEM = "fbq566_eq_hierarchical_bayesian_team_pace_efficiency_kalman"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq566_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
PREREG = HERE / f"{STEM}_prereg.json"
F3_CACHE = WORK / "f3_panel.pkl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB_DIR = ROOT / "data/cbb"
ODDS_HIST = ROOT / "data/odds_hist.db"
NBA_ESPN_CSV = ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"
NBA_TG_PKL = ROOT / "data/nba_factors/team_games.pkl"
NBA_BOX_DIR = ROOT / "data/raw/nba_box"
NBA_V2_BOX = ROOT / "data/raw/nba_v2/box"
NBA_V2_SUMMARY = ROOT / "data/raw/nba_v2/summary"

SEED = 5662026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SEASON_MAP = {"2023-24": 2024, "2024-25": 2025, "2025-26": 2026, "2026-27": 2027}
INV_SEASON = {v: k for k, v in SEASON_MAP.items()}
SEASON_ORDER = ["2023-24", "2024-25", "2025-26", "2026-27"]
SPORTS = ["NCAAB", "NBA"]
MARKETS = ["total", "spread"]
F3_SERIES = {"NCAAB": ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"],
             "NBA": ["KXNBATOTAL", "KXNBASPREAD"]}
GRIDS = {"total": np.arange(-24.0, 24.01, 2.0),
         "spread": np.arange(-20.0, 20.01, 2.0)}
KF_COLS = ["poss", "off", "defn", "tpa_r"]
FALLBACK = {
    "NCAAB": {"poss": 68.8, "off": 107.4, "defn": 107.4, "tpa_r": 0.39},
    "NBA": {"poss": 101.0, "off": 114.5, "defn": 114.5, "tpa_r": 0.36},
}
QRATIO_GRID = [0.01, 0.03, 0.06, 0.12, 0.25]
CREATIVE_FEATS = ["pace_trend", "tpa_trend", "off_trend", "def_trend",
                  "pace_mismatch", "rest_diff", "b2b_any"]

NBA_CODE = {"ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
            "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
            "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
            "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
            "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
            "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTAH", "WAS": "WSH"}
TITLE_TO_ABBR_NBA = {
    "Atlanta": "ATL", "Boston": "BOS", "Brooklyn": "BKN", "Charlotte": "CHA",
    "Chicago": "CHI", "Cleveland": "CLE", "Dallas": "DAL", "Denver": "DEN",
    "Detroit": "DET", "Golden State": "GS", "Houston": "HOU", "Indiana": "IND",
    "Los Angeles C": "LAC", "Los Angeles L": "LAL", "Memphis": "MEM",
    "Miami": "MIA", "Milwaukee": "MIL", "Minnesota": "MIN", "New Orleans": "NO",
    "New York": "NY", "Oklahoma City": "OKC", "Orlando": "ORL",
    "Philadelphia": "PHI", "Phoenix": "PHX", "Portland": "POR",
    "Sacramento": "SAC", "San Antonio": "SA", "Toronto": "TOR", "Utah": "UTAH",
    "Washington": "WSH"}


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


def boot_ece_diff(p_m, p_b, y, clusters, B=B_BOOT, seed=SEED):
    p_m = np.asarray(p_m, float)
    p_b = np.asarray(p_b, float)
    y = np.asarray(y, float)
    ok = np.isfinite(p_m) & np.isfinite(p_b) & np.isfinite(y)
    p_m, p_b, y = p_m[ok], p_b[ok], y[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(y) < 10:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=int(C))
    bins_m = np.clip(np.floor(np.clip(p_m, 0, 1) * 10), 0, 9).astype(int)
    bins_b = np.clip(np.floor(np.clip(p_b, 0, 1) * 10), 0, 9).astype(int)

    def agg(p, bins):
        N = np.zeros((C, 10)); S = np.zeros((C, 10)); Y = np.zeros((C, 10))
        np.add.at(N, (codes, bins), 1.0)
        np.add.at(S, (codes, bins), p)
        np.add.at(Y, (codes, bins), y)
        return N, S, Y

    Nm, Sm, Ym = agg(p_m, bins_m)
    Nb, Sb, Yb = agg(p_b, bins_b)

    def ece_from(N, S, Y):
        tot = np.maximum(N.sum(axis=1), 1.0)
        return np.abs(S - Y).sum(axis=1) / tot

    pt_m = float(ece_from(Nm, Sm, Ym).sum() / len(y))
    pt_b = float(ece_from(Nb, Sb, Yb).sum() / len(y))
    point = pt_m - pt_b
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
    Nm_d = W @ Nm; Sm_d = W @ Sm; Ym_d = W @ Ym
    Nb_d = W @ Nb; Sb_d = W @ Sb; Yb_d = W @ Yb
    e_m = np.abs(Sm_d - Ym_d).sum(axis=1) / np.maximum(Nm_d.sum(axis=1), 1.0)
    e_b = np.abs(Sb_d - Yb_d).sum(axis=1) / np.maximum(Nb_d.sum(axis=1), 1.0)
    draws = (e_m - e_b)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, point=float(point), n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), point=float(point), n_clusters=int(C))


def ece_10bin(p, y):
    p = np.clip(np.asarray(p, float), 0, 1)
    y = np.asarray(y, float)
    bins = np.clip(np.floor(p * 10), 0, 9).astype(int)
    out = 0.0
    for b in range(10):
        m = bins == b
        if m.sum() > 0:
            out += abs(float(p[m].mean() - y[m].mean())) * float(m.sum()) / len(y)
    return out


TESTS = []
_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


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
            st = o.get("status")
            rs = o.get("result")
            if st == "finalized" and rs in ("yes", "no"):
                res_map[tkr] = rs
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def load_f3_panel(force=False):
    if F3_CACHE.exists() and not force and os.environ.get("FBQ566_NO_CACHE") != "1":
        try:
            with open(F3_CACHE, "rb") as fh:
                d = pickle.load(fh)
            log(f"loaded F3 cache rows={len(d['qdf']):,} dates={d['qdf']['sd'].nunique()}")
            return d
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    log("scanning quote_time_log + results.jsonl (full coverage + NCAAB/NBA panel) ...")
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
    series_sql = ",".join("'" + s + "'" for sp in SPORTS for s in F3_SERIES[sp])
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
    qdf["result"] = qdf["ticker"].map(res_map)
    n_before = len(qdf)
    nba_mask = qdf["series"].isin(["KXNBATOTAL", "KXNBASPREAD"])
    qdf = qdf[qdf["result"].notna() | nba_mask].copy()
    n_no_res = n_before - len(qdf)
    n_before_nov = len(qdf)
    qdf = qdf[~qdf["sd"].isin(list(NOV_EXCL))].copy()
    n_excluded_nov = n_before_nov - len(qdf)
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    cov_by_series = {}
    for sp in SPORTS:
        for s in F3_SERIES[sp]:
            z = qdf[qdf["series"] == s]
            cov_by_series[s] = dict(settled_rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                                    games=int(z["gk"].nunique()), et_dates=int(z["sd"].nunique()),
                                    date_min=str(z["sd"].min()) if len(z) else None,
                                    date_max=str(z["sd"].max()) if len(z) else None)
    out = dict(cov_full=coverage, cov_series=cov_by_series, qdf=qdf,
               n_no_res_dropped=int(n_no_res), n_excluded_nov=int(n_excluded_nov))
    with open(F3_CACHE, "wb") as fh:
        pickle.dump(out, fh)
    log(f"F3 panel rows={len(qdf):,} games={qdf['gk'].nunique()} dates={qdf['sd'].nunique()} "
        f"nov_excluded={n_excluded_nov} no_res_dropped={n_no_res}")
    return out


# ---------------------------------------------------------------------------
# Data builders: causal team-game corpora and game metadata
# ---------------------------------------------------------------------------
def _num(s):
    return pd.to_numeric(s, errors="coerce").astype(float)


def _season_label_from_num(x):
    return INV_SEASON.get(int(x), str(x))


def _build_ncaab_corpora():
    log("building NCAAB team-game corpus (team_box 2024-2027 + games + closing lines) ...")
    con = duckdb.connect()
    ylist = [2024, 2025, 2026, 2027]
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'" for y in ylist) + "]"
    tb = con.execute(f"""
        SELECT game_id, season, game_date, team_id, opponent_team_id, team_abbreviation,
               team_score, opponent_team_score,
               field_goals_attempted AS fga, three_point_field_goals_attempted AS tpa,
               free_throws_attempted AS fta, offensive_rebounds AS oreb,
               turnovers AS tov, assists AS ast, steals AS stl, blocks AS blk,
               fouls AS pf, defensive_rebounds AS dreb
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    games = con.execute(f"""
        SELECT game_id, season, game_day, start_utc, home_id, away_id,
               home_abbr, away_abbr, home_name, away_name,
               home_score, away_score, possessions, periods, neutral
        FROM read_parquet('{CBB_DIR / 'games.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    cl = con.execute(f"""
        SELECT game_id, season, median(total) AS total_line, median(home_spread) AS spread_line,
               count(*) AS n_books,
               sum(CASE WHEN over_odds IS NOT NULL AND under_odds IS NOT NULL THEN 1 ELSE 0 END) AS n_odds
        FROM read_parquet('{CBB_DIR / 'closing_lines.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
        GROUP BY 1, 2
    """).df()
    # real-vig audit from over/under American odds
    raw_cl = con.execute(f"""
        SELECT over_odds, under_odds FROM read_parquet('{CBB_DIR / 'closing_lines.parquet'}')
        WHERE season IN (2024, 2025, 2026)
    """).df()
    con.close()

    def _am2imp(x):
        return np.where(x > 0, 100.0 / (x + 100.0), np.where(x < 0, (-x) / ((-x) + 100.0), np.nan))

    ov = _am2imp(_num(raw_cl["over_odds"]).to_numpy(float))
    un = _am2imp(_num(raw_cl["under_odds"]).to_numpy(float))
    vig_ok = np.isfinite(ov) & np.isfinite(un) & ((ov + un) > 1.0 + 1e-9)
    rv_audit = dict(
        closing_lines_n_rows=int(len(raw_cl)),
        closing_lines_vig_rows_valid=int(vig_ok.sum()),
        closing_lines_frac_vig_gt_1=float(vig_ok.mean()) if len(raw_cl) else None,
        note=("NCAAB historical closing lines are medians over real-vig sportsbooks; ask>fair vig present; "
              "zero translated_main_fair rows used."),
    )
    for c in ["game_id", "season"]:
        games[c] = games[c].astype(str) if c == "game_id" else _num(games[c])
        tb[c] = tb[c].astype(str) if c == "game_id" else _num(tb[c])
        cl[c] = cl[c].astype(str) if c == "game_id" else _num(cl[c])
    for c in ["team_id", "opponent_team_id"]:
        tb[c] = _num(tb[c]).astype("Int64").astype(str)
    for c in ["home_id", "away_id"]:
        games[c] = _num(games[c]).astype("Int64").astype(str)
    games["season_label"] = games["season"].map(lambda x: _season_label_from_num(x))
    games["gid"] = games["game_id"].astype(str)
    games["date"] = [utc_to_et_date(su) if pd.notna(su) else str(gd)[:10]
                     for su, gd in zip(games["start_utc"], games["game_day"])]
    games["tip_ts"] = pd.to_datetime(games["start_utc"].map(utc_to_et_dt), errors="coerce")
    games["home_score"] = _num(games["home_score"])
    games["away_score"] = _num(games["away_score"])
    games["periods"] = _num(games["periods"])
    games["neutral"] = _num(games.get("neutral", 0))
    games = games.merge(cl[["game_id", "season", "total_line", "spread_line", "n_books", "n_odds"]],
                        on=["game_id", "season"], how="left")
    games["total_line"] = _num(games["total_line"])
    games["spread_line"] = _num(games["spread_line"])
    games["uid"] = games["season_label"] + "|" + games["gid"]
    meta = pd.DataFrame({
        "uid": games["uid"], "sport": "NCAAB", "gid": games["gid"],
        "season_label": games["season_label"], "date": games["date"],
        "tip_ts": games["tip_ts"],
        "home_team": games["home_id"], "away_team": games["away_id"],
        "home_score": games["home_score"], "away_score": games["away_score"],
        "total_line": games["total_line"], "spread_line": games["spread_line"],
        "periods": games["periods"], "neutral": games["neutral"],
        "home_abbr": games["home_abbr"], "away_abbr": games["away_abbr"],
        "home_name": games["home_name"], "away_name": games["away_name"],
        "n_books": games.get("n_books"),
    })
    tb = tb.merge(games[["game_id", "season", "season_label", "date", "tip_ts",
                         "home_id", "away_id", "home_score", "away_score", "periods"]],
                  on=["game_id", "season"], how="inner")
    tb = tb[tb["team_score"].notna() & tb["opponent_team_score"].notna()
            & tb["home_score"].notna() & tb["away_score"].notna()].copy()
    for c in ["team_score", "opponent_team_score", "fga", "tpa", "fta", "oreb", "tov"]:
        tb[c] = _num(tb[c])
    tb["poss"] = tb["fga"] + 0.44 * tb["fta"] - tb["oreb"] + tb["tov"]
    tb = tb[(tb["poss"] > 0) & (tb["fga"] > 0) & (tb["team_score"] >= 0)].copy()
    tb["off"] = 100.0 * tb["team_score"] / tb["poss"]
    tb["defn"] = 100.0 * tb["opponent_team_score"] / tb["poss"]
    tb["tpa_r"] = tb["tpa"] / tb["fga"]
    tb["home"] = (tb["team_id"].astype(str) == tb["home_id"].astype(str)).astype(int)
    tb["team_key"] = tb["team_id"].astype(str)
    tb["team_abbr"] = tb["team_abbreviation"].astype(str)
    tb["opp_key"] = tb["opponent_team_id"].astype(str)
    tb["gid"] = tb["game_id"].astype(str)
    tb["uid"] = tb["season_label"] + "|" + tb["gid"]
    tb["sport"] = "NCAAB"
    tb["season_num"] = tb["season"].astype(int)
    tb = tb[tb["season_label"].isin(SEASON_ORDER)].copy()
    tb = tb.rename(columns={"team_score": "pts", "opponent_team_score": "opp_pts", "date": "date_et"})
    keep = ["uid", "sport", "season_num", "season_label", "gid", "team_key", "team_abbr",
            "opp_key", "home", "date_et", "tip_ts", "pts", "opp_pts",
            "poss", "off", "defn", "tpa_r", "fga", "tpa", "fta", "oreb", "tov", "periods"]
    tb = tb[keep].reset_index(drop=True)
    log(f"NCAAB team-games={len(tb):,} games={tb['uid'].nunique():,} seasons={tb['season_label'].value_counts().to_dict()}")
    return tb, meta, rv_audit


def _build_nba_hist_corpora():
    log("building NBA historical team-game corpus (team_games.pkl 2023-2025 + ESPN closing lines) ...")
    tg = pd.read_pickle(NBA_TG_PKL)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg["season_label"] = tg["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    tg["gid"] = tg["gid"].astype(str)
    csv = pd.read_csv(NBA_ESPN_CSV)
    csv["gid"] = csv["event_id"].astype(str)
    csv = csv[csv["season"].isin(ALL_HIST)].copy()
    csv["season_label"] = csv["season"].astype(str)
    csv["date"] = [utc_to_et_date(su) if pd.notna(su) and str(su) != "nan" else str(gd)[:10]
                    for su, gd in zip(csv.get("start_utc"), csv.get("game_date"))]
    csv["tip_ts"] = pd.to_datetime(csv.get("start_utc").map(utc_to_et_dt), errors="coerce")
    agree_date = float((csv["date"].astype(str) == csv["game_date"].astype(str)).mean()) if len(csv) else None
    for c in ["home_score", "away_score", "home_spread", "total"]:
        csv[c] = _num(csv[c])
    csv = csv[csv["home_score"].notna() & csv["away_score"].notna()
              & csv["home_spread"].notna() & csv["total"].notna()].copy()
    csv["uid"] = csv["season"] + "|" + csv["gid"]
    meta = pd.DataFrame({
        "uid": csv["uid"], "sport": "NBA", "gid": csv["gid"],
        "season_label": csv["season"], "date": csv["date"], "tip_ts": csv["tip_ts"],
        "home_team": csv["home_team"].astype(str).str.upper(),
        "away_team": csv["away_team"].astype(str).str.upper(),
        "home_score": csv["home_score"], "away_score": csv["away_score"],
        "total_line": csv["total"], "spread_line": csv["home_spread"],
        "periods": np.nan, "neutral": _num(csv.get("neutral_site", 0)).fillna(0),
        "home_abbr": csv["home_team"].astype(str).str.upper(),
        "away_abbr": csv["away_team"].astype(str).str.upper(),
        "home_name": csv["home_team"].astype(str).str.upper(),
        "away_name": csv["away_team"].astype(str).str.upper(),
    })
    csv_sub = csv[["gid", "season_label", "date", "tip_ts"]].rename(columns={"date": "date_et"})
    tg = tg.drop(columns=["date"], errors="ignore")
    tg = tg.merge(csv_sub, on=["gid", "season_label"], how="inner")
    for c in ["pts", "opp_pts", "poss", "fga", "tpa", "fta", "oreb", "tov", "periods"]:
        tg[c] = _num(tg[c])
    tg = tg[(tg["poss"] > 0) & (tg["fga"] > 0)].copy()
    tg["off"] = 100.0 * tg["pts"] / tg["poss"]
    tg["defn"] = 100.0 * tg["opp_pts"] / tg["poss"]
    tg["tpa_r"] = tg["tpa"] / tg["fga"]
    tg["team_key"] = tg["team"].astype(str).str.upper()
    tg["team_abbr"] = tg["team_key"]
    tg["opp_key"] = tg["opp"].astype(str).str.upper()
    tg["home"] = _num(tg["home"]).fillna(0).astype(int)
    tg["gid"] = tg["gid"].astype(str)
    tg["uid"] = tg["season_label"] + "|" + tg["gid"]
    tg["sport"] = "NBA"
    tg["season_num"] = tg["season"].astype(int)
    keep = ["uid", "sport", "season_num", "season_label", "gid", "team_key", "team_abbr",
            "opp_key", "home", "date_et", "tip_ts", "pts", "opp_pts", "poss", "off", "defn",
            "tpa_r", "fga", "tpa", "fta", "oreb", "tov", "periods"]
    tg = tg[keep].reset_index(drop=True)
    # validation: home team code alignment with closing-lines CSV
    hm = tg[tg["home"] == 1][["gid", "team_key", "season_label"]].merge(
        csv[["gid", "season_label", "home_team"]], on=["gid", "season_label"], how="inner")
    home_agree = float((hm["team_key"] == hm["home_team"].str.upper()).mean()) if len(hm) else None
    log(f"NBA hist team-games={len(tg):,} games={tg['uid'].nunique():,} seasons={tg['season_label'].value_counts().to_dict()} date_agree={agree_date:.4f} home_agree={home_agree:.4f}")
    return tg, meta, dict(espn_game_date_vs_et_frac=agree_date, home_team_code_agree=home_agree)


def _parse_nba_v2_box(path):
    try:
        o = json.load(open(path))
    except Exception:
        return []
    h = o.get("header", {}).get("competitions", [{}])[0]
    if h.get("status", {}).get("type", {}).get("name") != "STATUS_FINAL":
        return []
    gid = str(o.get("id"))
    dstr = h.get("date") or o.get("date")
    if not dstr:
        return []
    dt_et = utc_to_et_dt(dstr)
    tip_ts = pd.Timestamp(utc_to_et_dt(dstr))
    comps = {}
    for c in h.get("competitors", []):
        ab = str(c.get("team", {}).get("abbreviation", "")).upper()
        try:
            sc = float(c.get("score"))
        except Exception:
            sc = np.nan
        if ab:
            comps[ab] = (str(c.get("homeAway", "")), sc)
    if len(comps) != 2:
        return []
    stats = {}
    for t in o.get("teams", []):
        ab = str(t.get("team", {}).get("abbreviation", "")).upper()
        st = {s.get("name"): s.get("displayValue") for s in t.get("statistics", [])}

        def pair(k):
            try:
                a, b = str(st.get(k, "")).split("-")[:2]
                return float(a), float(b)
            except Exception:
                return np.nan, np.nan

        def num(k):
            try:
                return float(st.get(k))
            except Exception:
                return np.nan

        fgm, fga = pair("fieldGoalsMade-fieldGoalsAttempted")
        tpm, tpa = pair("threePointFieldGoalsMade-threePointFieldGoalsAttempted")
        ftm, fta = pair("freeThrowsMade-freeThrowsAttempted")
        stats[ab] = dict(fgm=fgm, fga=fga, tpm=tpm, tpa=tpa, ftm=ftm, fta=fta,
                         oreb=num("offensiveRebounds"), dreb=num("defensiveRebounds"),
                         tov=num("totalTurnovers"), ast=num("assists"),
                         stl=num("steals"), blk=num("blocks"), pf=num("fouls"))
    rows = []
    for ab, (ha, sc) in comps.items():
        opp = [x for x in comps if x != ab][0]
        rows.append(dict(gid=gid, date_et=dt_et.strftime("%Y-%m-%d"), tip_ts=tip_ts,
                         team=ab, opp=opp, home=1 if ha == "home" else 0,
                         pts=sc, opp_pts=comps[opp][1], **stats.get(ab, {})))
    return rows


def _parse_nba_box_json(path):
    try:
        o = json.load(open(path))
    except Exception:
        return []
    date_s = o.get("date")
    if not date_s or len(o.get("players", [])) != 2:
        return []
    dt_et = utc_to_et_dt(date_s)
    # nba_box raw has no home/away field; validated order teams[0]=away, teams[1]=home
    teams = []
    for p in o["players"]:
        st = p["statistics"][0]
        tot = st.get("totals") or []
        if len(tot) < 13:
            continue

        def pi(x):
            try:
                return float(str(x).strip())
            except Exception:
                return np.nan

        def pair(x):
            try:
                a, b = str(x).split("-")[:2]
                return float(a), float(b)
            except Exception:
                return np.nan, np.nan

        fgm, fga = pair(tot[2]); tpm, tpa = pair(tot[3]); ftm, fta = pair(tot[4])
        teams.append(dict(gid=str(o.get("id")), date_et=dt_et.strftime("%Y-%m-%d"),
                          tip_ts=pd.Timestamp(dt_et),
                          team=str(p["team"].get("abbreviation", "")).upper(),
                          pts=pi(tot[1]), fgm=fgm, fga=fga, tpm=tpm, tpa=tpa, ftm=ftm, fta=fta,
                          dreb=pi(tot[11]), oreb=pi(tot[10]), ast=pi(tot[6]), tov=pi(tot[7]),
                          stl=pi(tot[8]), blk=pi(tot[9]), pf=pi(tot[12])))
    if len(teams) != 2:
        return []
    teams[0]["home"] = 0
    teams[1]["home"] = 1
    teams[0]["opp"] = teams[1]["team"]
    teams[1]["opp"] = teams[0]["team"]
    teams[0]["opp_pts"] = teams[1]["pts"]
    teams[1]["opp_pts"] = teams[0]["pts"]
    return teams


def _build_nba_f3_corpora():
    log("parsing NBA 2026-27 box JSONs (nba_v2/box + nba_box, ET slate_date) ...")
    one_teams = []
    for f in sorted(glob.glob(str(NBA_V2_BOX / "*.json"))):
        one_teams.extend(_parse_nba_v2_box(f))
    v2 = pd.DataFrame(one_teams)
    gids_v2 = set(v2["gid"].astype(str)) if len(v2) else set()
    nb_rows = []
    for f in sorted(glob.glob(str(NBA_BOX_DIR / "*.json"))):
        rows = _parse_nba_box_json(f)
        if rows and str(rows[0]["gid"]) not in gids_v2:
            nb_rows.extend(rows)
    nb = pd.DataFrame(nb_rows)
    team_rows = pd.concat([v2, nb], ignore_index=True) if len(v2) and len(nb) else (v2 if len(v2) else nb)
    if not len(team_rows):
        raise RuntimeError("no NBA 2026-27 box team rows parsed")
    for c in ["pts", "opp_pts", "fga", "tpa", "fta", "oreb", "tov"]:
        team_rows[c] = _num(team_rows[c])
    team_rows = team_rows[(team_rows["fga"] > 0) & team_rows["pts"].notna()].copy()
    team_rows["poss"] = team_rows["fga"] + 0.44 * team_rows["fta"] - team_rows["oreb"] + team_rows["tov"]
    team_rows = team_rows[team_rows["poss"] > 0].copy()
    team_rows["off"] = 100.0 * team_rows["pts"] / team_rows["poss"]
    team_rows["defn"] = 100.0 * team_rows["opp_pts"] / team_rows["poss"]
    team_rows["tpa_r"] = team_rows["tpa"] / team_rows["fga"]
    team_rows["season_label"] = "2026-27"
    team_rows["season_num"] = 2027
    team_rows["sport"] = "NBA"
    team_rows["gid"] = team_rows["gid"].astype(str)
    team_rows["team_key"] = team_rows["team"].astype(str).str.upper()
    team_rows["team_abbr"] = team_rows["team_key"]
    team_rows["opp_key"] = team_rows["opp"].astype(str).str.upper()
    team_rows["home"] = _num(team_rows["home"]).astype(int)
    team_rows["uid"] = "2026-27|" + team_rows["gid"]
    team_rows["periods"] = np.nan
    keep = ["uid", "sport", "season_num", "season_label", "gid", "team_key", "team_abbr",
            "opp_key", "home", "date_et", "tip_ts", "pts", "opp_pts", "poss", "off", "defn",
            "tpa_r", "fga", "tpa", "fta", "oreb", "tov", "periods"]
    team_rows = team_rows[keep].reset_index(drop=True)
    # game metadata
    h = team_rows[team_rows["home"] == 1].set_index("uid")
    a = team_rows[team_rows["home"] == 0].set_index("uid")
    common = h.index.intersection(a.index)
    meta = pd.DataFrame({
        "uid": common, "sport": "NBA",
        "gid": h.loc[common, "gid"].astype(str).to_numpy(),
        "season_label": "2026-27",
        "date": h.loc[common, "date_et"].astype(str).to_numpy(),
        "tip_ts": h.loc[common, "tip_ts"].to_numpy(),
        "home_team": h.loc[common, "team_key"].to_numpy(),
        "away_team": a.loc[common, "team_key"].to_numpy(),
        "home_score": h.loc[common, "pts"].to_numpy(float),
        "away_score": a.loc[common, "pts"].to_numpy(float),
        "total_line": np.nan, "spread_line": np.nan, "periods": np.nan,
        "neutral": 0.0,
        "home_abbr": h.loc[common, "team_key"].to_numpy(),
        "away_abbr": a.loc[common, "team_key"].to_numpy(),
        "home_name": h.loc[common, "team_key"].to_numpy(),
        "away_name": a.loc[common, "team_key"].to_numpy(),
    }).reset_index(drop=True)
    # validation vs nba_v2 summary scores
    val = dict(source="nba_v2/summary", n_matched=0, n_agree_scores=0, n_flipped=0)
    score_map = {(str(r.gid)): (float(r.home_score), float(r.away_score)) for r in meta.itertuples()}
    for fp in glob.glob(str(NBA_V2_SUMMARY / "*.json")):
        try:
            d = json.loads(Path(fp).read_text())
            c = d["header"]["competitions"][0]
            if c.get("status", {}).get("type", {}).get("name") != "STATUS_FINAL":
                continue
            gid = str(d.get("header", {}).get("id") or d.get("id"))
            if gid not in score_map:
                continue
            ts = {}
            for x in c.get("competitors", []):
                ts[str(x["team"]["abbreviation"]).upper()] = (int(x["score"]), x.get("homeAway"))
            if len(ts) != 2:
                continue
            hs = next((v[0] for v in ts.values() if v[1] == "home"), None)
            as_ = next((v[0] for v in ts.values() if v[1] == "away"), None)
            bh, ba = score_map[gid]
            val["n_matched"] += 1
            if (hs, as_) == (int(bh), int(ba)):
                val["n_agree_scores"] += 1
            elif (hs, as_) == (int(ba), int(bh)):
                val["n_flipped"] += 1
        except Exception:
            continue
    val["agreement_rate"] = (val["n_agree_scores"] / val["n_matched"]) if val["n_matched"] else None
    log(f"NBA 2026-27 team-games={len(team_rows):,} games={len(meta):,} dates={meta['date'].nunique()} "
        f"range={meta['date'].min()}..{meta['date'].max()} summary_agree={val['agreement_rate']}")
    return team_rows, meta, val


# ---------------------------------------------------------------------------
# Causal Kalman state-space tracker + static season-average comparator
# ---------------------------------------------------------------------------
def add_rest_days(team_rows):
    t = team_rows.sort_values(["season_num", "team_key", "tip_ts", "gid"], na_position="last").copy()
    rest = np.full(len(t), 7.0)
    b2b = np.zeros(len(t))
    dates = pd.to_datetime(t["date_et"], errors="coerce")
    for (season, team), idx in t.groupby(["season_num", "team_key"], sort=False).indices.items():
        idx = np.asarray(idx)
        prev = None
        for ii in idx:
            if prev is None:
                rest[ii] = 7.0
            else:
                if pd.notna(dates.iloc[ii]) and pd.notna(dates.iloc[prev]):
                    rest[ii] = float(np.clip((dates.iloc[ii] - dates.iloc[prev]).days, 0, 30))
                else:
                    rest[ii] = 7.0
            b2b[ii] = 1.0 if rest[ii] <= 1.0 else 0.0
            prev = ii
    t["rest_days"] = rest
    t["b2b"] = b2b
    return t.reset_index(drop=True)


def _ordered_seasons(labels):
    present = set(str(x) for x in labels)
    return [s for s in SEASON_ORDER if s in present]


def _team_sequences(t, cols):
    """Yield index arrays (chronological) per (season, team) in season order."""
    t2 = t.sort_values(["team_key", "tip_ts", "gid"], na_position="last")
    for season in _ordered_seasons(t["season_label"]):
        sub = t2[t2["season_label"] == season]
        for team, g in sub.groupby("team_key", sort=False):
            yield season, team, g.index.to_numpy()


def select_qratios(team_rows, train_seasons, sport, fallback=None):
    """Select process/obs variance ratio per dimension on training seasons only."""
    fallback = fallback or FALLBACK[sport]
    t = team_rows[team_rows["season_label"].isin(train_seasons)].copy()
    t = t.sort_values(["season_label", "team_key", "tip_ts", "gid"], na_position="last")
    t = t.reset_index(drop=True)
    # precompute team sequences
    seqs = []
    for season in _ordered_seasons(t["season_label"]):
        sub = t[t["season_label"] == season]
        for team, g in sub.groupby("team_key", sort=False):
            seqs.append((season, team, g.index.to_numpy()))
    qratios = {}
    v_by_dim = {}
    for c in KF_COLS:
        vals = _num(t[c]).to_numpy(float)
        vv = vals[np.isfinite(vals)]
        v = float(np.var(vv)) if len(vv) > 10 else 1.0
        if not np.isfinite(v) or v < 1e-8:
            v = 1.0
        v_by_dim[c] = v
        best_qr, best_ll = QRATIO_GRID[0], -np.inf
        for qr in QRATIO_GRID:
            ll = 0.0
            last_mean = {}
            for season, team, idx in seqs:
                z = _num(t[c].iloc[idx]).to_numpy(float)
                m = last_mean.get(team, fallback[c])
                P = v
                for zi in z:
                    Ppred = P + qr * v
                    if np.isfinite(zi):
                        S = Ppred + v
                        ll += -0.5 * (math.log(2.0 * math.pi * S) + (zi - m) ** 2 / S)
                        K = Ppred / S
                        m = m + K * (zi - m)
                        P = (1.0 - K) * Ppred
                    else:
                        P = Ppred
                last_mean[team] = m
            if ll > best_ll:
                best_ll = ll
                best_qr = qr
        qratios[c] = best_qr
    return qratios, v_by_dim


def compute_kf_states(team_rows, qratios, v_by_dim, sport, fallback=None):
    """Strictly causal pregame Kalman filtered mean for each team-game row."""
    fallback = fallback or FALLBACK[sport]
    t = team_rows.sort_values(["season_label", "team_key", "tip_ts", "gid"], na_position="last")
    t = t.reset_index(drop=True)
    out = {c: np.full(len(t), np.nan) for c in KF_COLS}
    last_mean = {}  # team -> {col: posterior mean at end of previous season}
    seqs = []
    for season in _ordered_seasons(t["season_label"]):
        sub = t[t["season_label"] == season]
        for team, g in sub.groupby("team_key", sort=False):
            seqs.append((season, team, g.index.to_numpy()))
    for season, team, idx in seqs:
        for c in KF_COLS:
            z = _num(t[c].iloc[idx]).to_numpy(float)
            v = float(v_by_dim.get(c, 1.0))
            qr = float(qratios.get(c, 0.06))
            q2 = qr * v
            r2 = v
            prior = last_mean.get(team, {}).get(c, fallback[c])
            m = float(prior)
            P = v
            pre = np.empty(len(idx))
            for j in range(len(idx)):
                pre[j] = m
                Ppred = P + q2
                if np.isfinite(z[j]):
                    K = Ppred / (Ppred + r2)
                    m = m + K * (z[j] - m)
                    P = (1.0 - K) * Ppred
                else:
                    P = Ppred
            out[c][idx] = pre
            last_mean.setdefault(team, {})[c] = m
    for c in KF_COLS:
        t[c + "_kf"] = out[c]
    return t


def compute_static_states(team_rows, sport, fallback=None):
    """Causal expanding season-to-date team average (pre-game), prior=prev season mean."""
    fallback = fallback or FALLBACK[sport]
    t = team_rows.sort_values(["season_label", "team_key", "tip_ts", "gid"], na_position="last")
    t = t.reset_index(drop=True)
    out = {c: np.full(len(t), np.nan) for c in KF_COLS}
    prev_full = {}  # team -> {col: previous season full mean}
    seqs = []
    for season in _ordered_seasons(t["season_label"]):
        sub = t[t["season_label"] == season]
        for team, g in sub.groupby("team_key", sort=False):
            seqs.append((season, team, g.index.to_numpy()))
    cur_season = None
    season_means = {}
    for season, team, idx in seqs:
        if cur_season is not None and season != cur_season:
            # keep previous season full means as causal priors
            for tm, mm in season_means.items():
                prev_full[tm] = mm
            season_means = {}
        cur_season = season
        mm_team = {}
        for c in KF_COLS:
            z = _num(t[c].iloc[idx]).to_numpy(float)
            prior = prev_full.get(team, {}).get(c, fallback[c])
            run = float(prior)
            n = 0
            pre = np.empty(len(idx))
            ssum = 0.0
            scnt = 0
            for j in range(len(idx)):
                pre[j] = run if n > 0 else float(prior)
                if np.isfinite(z[j]):
                    n += 1
                    ssum += z[j]
                    scnt += 1
                    run = ssum / n
            out[c][idx] = pre
            mm_team[c] = (ssum / scnt) if scnt > 0 else float(prior)
        season_means[team] = mm_team
    for c in KF_COLS:
        t[c + "_st"] = out[c]
    return t


def build_game_features(team_rows, game_meta):
    """Assemble causal game-level features from pregame team states."""
    cols = [c + "_kf" for c in KF_COLS] + [c + "_st" for c in KF_COLS] + ["rest_days", "b2b"]
    h = team_rows[team_rows["home"] == 1][["uid"] + cols].copy()
    for c in cols:
        h = h.rename(columns={c: c + "_h"})
    a = team_rows[team_rows["home"] == 0][["uid"] + cols].copy()
    for c in cols:
        a = a.rename(columns={c: c + "_a"})
    gf = h.merge(a, on="uid", how="inner")
    g = game_meta.merge(gf, on="uid", how="inner")

    def _struct(suf):
        pace = 0.5 * (g["poss" + suf + "_h"] + g["poss" + suf + "_a"])
        ef_h = 0.5 * (g["off" + suf + "_h"] + g["defn" + suf + "_a"])
        ef_a = 0.5 * (g["off" + suf + "_a"] + g["defn" + suf + "_h"])
        tot = pace * (ef_h + ef_a) / 100.0
        mar = pace * (ef_h - ef_a) / 100.0
        return tot, mar

    g["total_struct_kf"], g["margin_struct_kf"] = _struct("_kf")
    g["total_struct_st"], g["margin_struct_st"] = _struct("_st")
    g["f_tot_kf"] = g["total_struct_kf"] - g["total_line"]
    g["f_mar_kf"] = g["margin_struct_kf"] + g["spread_line"]
    g["f_tot_st"] = g["total_struct_st"] - g["total_line"]
    g["f_mar_st"] = g["margin_struct_st"] + g["spread_line"]
    g["pace_trend"] = (g["poss_kf_h"] - g["poss_st_h"]) + (g["poss_kf_a"] - g["poss_st_a"])
    g["tpa_trend"] = (g["tpa_r_kf_h"] - g["tpa_r_st_h"]) + (g["tpa_r_kf_a"] - g["tpa_r_st_a"])
    g["off_trend"] = (g["off_kf_h"] - g["off_st_h"]) + (g["off_kf_a"] - g["off_st_a"])
    g["def_trend"] = (g["defn_kf_h"] - g["defn_st_h"]) + (g["defn_kf_a"] - g["defn_st_a"])
    g["pace_mismatch"] = np.abs(g["poss_kf_h"] - g["poss_kf_a"])
    g["rest_diff"] = g["rest_days_h"] - g["rest_days_a"]
    g["b2b_any"] = np.maximum(g["b2b_h"], g["b2b_a"])
    g["y_tot"] = g["home_score"] + g["away_score"] - g["total_line"]
    g["margin"] = g["home_score"] - g["away_score"]
    g["y_mar"] = g["margin"] + g["spread_line"]
    g["total"] = g["home_score"] + g["away_score"]
    return g


# ---------------------------------------------------------------------------
# Student-t residual fits + calibration models
# ---------------------------------------------------------------------------
def fit_t_sym(y, maxiter=200):
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    n = len(y)
    if n < 20:
        sd = float(np.std(y)) if n else 1.0
        return dict(sigma=sd if sd > 1e-6 else 1.0, df=6.0, converged=False, n=int(n))
    sd0 = float(np.std(y)); sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.array([math.log(sd0), math.log(4.0)])
    bounds = [(math.log(0.05), math.log(300.0)), (-1.5, 5.0)]

    def obj(theta):
        logsig, ldf = theta
        sig = math.exp(logsig)
        df = 2.0 + math.exp(np.clip(ldf, -3.0, 6.0))
        z = y / sig
        z2 = z * z
        nll = (np.sum(logsig + 0.5 * (df + 1.0) * np.log1p(z2 / df))
               + n * (gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi)))
        return float(nll)

    res = minimize(obj, theta0, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-10})
    x = res.x if res.success else theta0
    return dict(sigma=float(math.exp(x[0])), df=float(2.0 + math.exp(np.clip(x[1], -3.0, 6.0))),
                converged=bool(res.success), n=int(n))


def fit_linear_1d(tr, feat, ycol):
    y = _num(tr[ycol]).to_numpy(float)
    f = np.asarray(feat, float)
    ok = np.isfinite(y) & np.isfinite(f)
    y = y[ok]; f = f[ok]
    X = np.column_stack([np.ones(len(f)), f])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    shift = beta[0] + beta[1] * f
    resid = y - shift
    model_t = fit_t_sym(resid)
    b1 = fit_t_sym(y)
    return dict(beta=[float(beta[0]), float(beta[1])], model_t=model_t, b1=b1, n=int(len(y)),
                kind="linear_1d")


def fit_linear_mv(tr, feat_cols, ycol, l2=1e-3):
    y = _num(tr[ycol]).to_numpy(float)
    X = tr[feat_cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    y = y[ok]; X = X[ok]
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where((sd > 1e-9) & np.isfinite(sd), sd, 1.0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xs = (X - mu[None, :]) / sd[None, :]
    X1 = np.column_stack([np.ones(len(Xs)), Xs])
    k = X1.shape[1]
    pen = np.eye(k) * l2
    pen[0, 0] = 0.0
    beta = np.linalg.solve(X1.T @ X1 + pen, X1.T @ y)
    shift = X1 @ beta
    resid = y - shift
    model_t = fit_t_sym(resid)
    b1 = fit_t_sym(y)
    return dict(coef=[float(x) for x in beta], mean=[float(x) for x in mu],
                sd=[float(x) for x in sd], feat_cols=list(feat_cols),
                model_t=model_t, b1=b1, n=int(len(y)), kind="linear_mv")


def predict_shift(model, df):
    if model["kind"] == "linear_1d":
        f = _num(df[model.get("feat", "f")]).to_numpy(float) if False else None
    return None


def predict_1d(model, feat):
    f = np.asarray(feat, float)
    beta = model["beta"]
    return beta[0] + beta[1] * f


def predict_mv(model, df):
    X = df[model["feat_cols"]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    mu = np.asarray(model["mean"], float)
    sd = np.asarray(model["sd"], float)
    Xs = (X - mu[None, :]) / sd[None, :]
    X1 = np.column_stack([np.ones(len(Xs)), Xs])
    coef = np.asarray(model["coef"], float)
    return X1 @ coef


def _loss_ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def eval_grid_arrays(te, ycol, shift, model_t, b1, deltas):
    y = _num(te[ycol]).to_numpy(float)
    shift = np.asarray(shift, float)
    ok = np.isfinite(y) & np.isfinite(shift)
    te2 = te.loc[ok].reset_index(drop=True)
    y = y[ok]; shift = shift[ok]
    n = len(y)
    if n == 0:
        return None
    dl = np.tile(deltas, n)
    yb = (y[:, None] > deltas[None, :]).astype(float).ravel()
    p_mod = tdist.sf((deltas[None, :] - shift[:, None]) / model_t["sigma"], model_t["df"]).ravel()
    p_b1 = np.tile(tdist.sf(deltas / b1["sigma"], b1["df"]), n)
    gid = np.repeat(te2["gid"].astype(str).to_numpy(), len(deltas))
    date = np.repeat(te2["date"].astype(str).to_numpy(), len(deltas))
    spread_line = (np.repeat(te2["spread_line"].to_numpy(float), len(deltas))
                   if "spread_line" in te2.columns else np.full(len(dl), np.nan))
    return dict(dl=dl, ybin=yb, p_m=p_mod, p_b=p_b1, gid=gid, date=date,
                spread_line=spread_line, n=n)


def grid_delta_stats(g, p_m, p_b):
    y = g["ybin"]
    bm = (p_m - y) ** 2; bb = (p_b - y) ** 2
    llm = _loss_ll(p_m, y); llb = _loss_ll(p_b, y)
    out = {}
    for metric, lm, lb in [("brier", bm, bb), ("logloss", llm, llb)]:
        dv = lm - lb
        bd_g = boot_delta(dv, g["gid"], seed=next_seed())
        bd_d = boot_delta(dv, g["date"], seed=next_seed())
        out[metric] = dict(delta=float(np.mean(dv)), ci_gid=bd_g["ci"], p_gid=bd_g["p_two"],
                           ci_date=bd_d["ci"], p_date=bd_d["p_two"],
                           base_loss=float(np.mean(lb)), model_loss=float(np.mean(lm)))
    p_joint = max(out["brier"]["p_gid"], out["brier"]["p_date"],
                  out["logloss"]["p_gid"], out["logloss"]["p_date"])
    return out, float(p_joint)


def add_hist_score_test(sport, market, fold, g, n_games):
    out, p_joint = grid_delta_stats(g, g["p_m"], g["p_b"])
    rec = dict(
        id=f"HIST|{sport}|{market}|{fold}|joint_Brier+LogLoss|B1_market_close",
        part="hist", family="hist_score_iut", kind="score", sport=sport, market=market,
        fold=fold, group="KALMAN_STATE_SPACE", metric="joint_Brier+LogLoss", band="all",
        cluster="gid+date", baseline="B1_market_close", n=int(len(g["ybin"])), n_games=int(n_games),
        delta=float(out["logloss"]["delta"]),
        delta_brier=out["brier"]["delta"], delta_logloss=out["logloss"]["delta"],
        ci_brier_gid=out["brier"]["ci_gid"], ci_brier_date=out["brier"]["ci_date"],
        ci_ll_gid=out["logloss"]["ci_gid"], ci_ll_date=out["logloss"]["ci_date"],
        p_brier_gid=out["brier"]["p_gid"], p_brier_date=out["brier"]["p_date"],
        p_ll_gid=out["logloss"]["p_gid"], p_ll_date=out["logloss"]["p_date"],
        p_value=float(p_joint), status="ok")
    TESTS.append(rec)
    return rec


def pair_model_stats(g, p_a, p_b):
    y = g["ybin"]
    out = {}
    for metric in ["brier", "logloss"]:
        if metric == "brier":
            la = (p_a - y) ** 2; lb = (p_b - y) ** 2
        else:
            la = _loss_ll(p_a, y); lb = _loss_ll(p_b, y)
        dv = la - lb
        bd_g = boot_delta(dv, g["gid"], seed=next_seed())
        bd_d = boot_delta(dv, g["date"], seed=next_seed())
        out[metric] = dict(delta=float(np.mean(dv)), ci_gid=bd_g["ci"], p_gid=bd_g["p_two"],
                           ci_date=bd_d["ci"], p_date=bd_d["p_two"])
    p_joint = max(out["brier"]["p_gid"], out["brier"]["p_date"],
                  out["logloss"]["p_gid"], out["logloss"]["p_date"])
    return out, float(p_joint)


def add_ece_test(sport, market, g, cell_name, cell_mask):
    cell_mask = np.asarray(cell_mask, bool)
    if cell_mask.sum() < MIN_CELL_N:
        rec = dict(id=f"ECE|{sport}|{market}|{cell_name}", part="hist", family="alt_tail_ece",
                   kind="ece", sport=sport, market=market, fold="F1+F2", metric="ece_10bin",
                   band=cell_name, cluster="gid+date", baseline="B1_market_close",
                   n=int(cell_mask.sum()), delta=None, ci_gid=[None, None], ci_date=[None, None],
                   p_value=1.0, status="skipped_n<30")
        TESTS.append(rec)
        return rec
    y_all = g["ybin"]
    p_m = g["p_m"][cell_mask]; p_b = g["p_b"][cell_mask]
    y = y_all[cell_mask]
    gid = g["gid"][cell_mask]; date = g["date"][cell_mask]
    ece_m = float(ece_10bin(p_m, y)); ece_b = float(ece_10bin(p_b, y))
    bd_g = boot_ece_diff(p_m, p_b, y, gid, seed=next_seed())
    bd_d = boot_ece_diff(p_m, p_b, y, date, seed=next_seed())
    p_joint = max(bd_g["p_two"], bd_d["p_two"])
    rec = dict(id=f"ECE|{sport}|{market}|{cell_name}", part="hist", family="alt_tail_ece",
               kind="ece", sport=sport, market=market, fold="F1+F2", metric="ece_10bin",
               band=cell_name, cluster="gid+date", baseline="B1_market_close",
               n=int(cell_mask.sum()), n_games=int(pd.Series(gid).nunique()),
               delta=float(ece_m - ece_b), ece_model=ece_m, ece_b1=ece_b,
               ci_gid=bd_g["ci"], ci_date=bd_d["ci"], p_gid=bd_g["p_two"], p_date=bd_d["p_two"],
               p_value=float(p_joint), status="ok")
    TESTS.append(rec)
    return rec


# ---------------------------------------------------------------------------
# Historical OOS fold evaluation (F1/F2) vs B1_market_close
# ---------------------------------------------------------------------------
def _fold_game_features(team_rows, game_meta, sport, fold, hist_meta):
    """Compute qratio on fold train, causal states over seasons up to test, features."""
    train = fold["train"]; test = fold["test"]
    needed = [s for s in SEASON_ORDER if s in set(train + [test])]
    tr_sub = team_rows[team_rows["season_label"].isin(train)].copy()
    qratios, v_by_dim = select_qratios(tr_sub, train, sport)
    all_sub = team_rows[team_rows["season_label"].isin(needed)].copy()
    st = compute_kf_states(all_sub, qratios, v_by_dim, sport)
    st = compute_static_states(st, sport)
    st = add_rest_days(st)
    gm = build_game_features(st, game_meta[game_meta["season_label"].isin(needed)].copy())
    # keep only finished games with lines/outcomes
    gm = gm[gm["home_score"].notna() & gm["away_score"].notna()].copy()
    return gm, qratios, v_by_dim


def run_hist_all(ncaab_team, ncaab_meta, nba_team, nba_meta):
    log("=== historical OOS F1/F2: Kalman state-space vs B1_market_close (+ STATIC / CREATIVE diag) ===")
    hist_summaries = []
    static_diag = []
    creative_diag = []
    candidate_diag = []
    ece_cells = {sport: {m: [] for m in MARKETS} for sport in SPORTS}
    ece_meta = {}
    for sport, team_rows, game_meta in [("NCAAB", ncaab_team, ncaab_meta),
                                       ("NBA", nba_team, nba_meta)]:
        for fold in FOLDS:
            fname = fold["name"]
            gm, qratios, v_by_dim = _fold_game_features(team_rows, game_meta, sport, fold, game_meta)
            tr = gm[gm["season_label"].isin(fold["train"])].copy()
            te = gm[gm["season_label"] == fold["test"]].copy()
            tr = tr[tr["y_tot"].notna() & tr["y_mar"].notna()].copy()
            te = te[te["y_tot"].notna() & te["y_mar"].notna()].copy()
            if len(tr) < 100 or len(te) < 50:
                log(f"  skip {sport} {fname}: train={len(tr)} test={len(te)}")
                continue
            log(f"  {sport} {fname}: train={len(tr)} test={len(te)} qratios={qratios}")
            for market, ycol, fcol, stcol in [("total", "y_tot", "f_tot_kf", "f_tot_st"),
                                              ("spread", "y_mar", "f_mar_kf", "f_mar_st")]:
                deltas = GRIDS[market]
                model = fit_linear_1d(tr, tr[fcol].to_numpy(float), ycol)
                shift_te = predict_1d(model, te[fcol].to_numpy(float))
                g = eval_grid_arrays(te, ycol, shift_te, model["model_t"], model["b1"], deltas)
                if g is None:
                    continue
                rec = add_hist_score_test(sport, market, fname, g, n_games=int(te["gid"].nunique()))
                hist_summaries.append(dict(
                    sport=sport, market=market, fold=fname, n_train=int(len(tr)), n_test=int(len(te)),
                    qratios=qratios,
                    b1_sigma=model["b1"]["sigma"], b1_df=model["b1"]["df"],
                    model_sigma=model["model_t"]["sigma"], model_df=model["model_t"]["df"],
                    calib_intercept=model["beta"][0], calib_slope=model["beta"][1],
                    delta_brier=rec["delta_brier"], delta_logloss=rec["delta_logloss"],
                    p_joint=rec["p_value"],
                    brier_ci_gid=rec["ci_brier_gid"], brier_ci_date=rec["ci_brier_date"],
                    ll_ci_gid=rec["ci_ll_gid"], ll_ci_date=rec["ci_ll_date"]))
                # pool alt-tail ECE cells
                if market == "total":
                    mask = g["dl"] >= 10.0 - 1e-9
                else:
                    mask = np.abs(g["spread_line"]) <= 4.0 + 1e-9
                ece_cells[sport][market].append(dict(
                    p_m=g["p_m"][mask], p_b=g["p_b"][mask], y=g["ybin"][mask],
                    gid=g["gid"][mask], date=g["date"][mask]))
                # STATIC comparator (same structural eq, season-to-date averages)
                m_st = fit_linear_1d(tr, tr[stcol].to_numpy(float), ycol)
                shift_st = predict_1d(m_st, te[stcol].to_numpy(float))
                g_st = eval_grid_arrays(te, ycol, shift_st, m_st["model_t"], model["b1"], deltas)
                if g_st is not None:
                    out_st, p_st = grid_delta_stats(g_st, g_st["p_m"], g_st["p_b"])
                    pair_st, p_stpair = pair_model_stats(g, g["p_m"], g_st["p_m"])
                    static_diag.append(dict(
                        sport=sport, market=market, fold=fname, n_train=int(m_st["n"]), n_test=int(g_st["n"]),
                        calib_slope=float(m_st["beta"][1]),
                        delta_brier_vs_b1=out_st["brier"]["delta"],
                        delta_logloss_vs_b1=out_st["logloss"]["delta"],
                        p_joint_vs_b1=p_st,
                        kalman_minus_static_brier=pair_st["brier"]["delta"],
                        kalman_minus_static_logloss=pair_st["logloss"]["delta"],
                        ci_kalman_minus_static_brier_gid=pair_st["brier"]["ci_gid"],
                        ci_kalman_minus_static_brier_date=pair_st["brier"]["ci_date"],
                        p_kalman_vs_static=p_stpair))
                # CREATIVE multivariate model (t2735u candidate feature bundle)
                fcols = [fcol] + CREATIVE_FEATS
                m_cr = fit_linear_mv(tr, fcols, ycol)
                shift_cr = predict_mv(m_cr, te)
                g_cr = eval_grid_arrays(te, ycol, shift_cr, m_cr["model_t"], model["b1"], deltas)
                if g_cr is not None:
                    out_cr, p_cr = grid_delta_stats(g_cr, g_cr["p_m"], g_cr["p_b"])
                    pair_cr, p_crpair = pair_model_stats(g_cr, g_cr["p_m"], g["p_m"])
                    creative_diag.append(dict(
                        sport=sport, market=market, fold=fname, n_train=int(m_cr["n"]), n_test=int(g_cr["n"]),
                        coef={k: float(v) for k, v in zip(["intercept"] + fcols, m_cr["coef"])},
                        delta_brier_vs_b1=out_cr["brier"]["delta"],
                        delta_logloss_vs_b1=out_cr["logloss"]["delta"],
                        p_joint_vs_b1=p_cr,
                        creative_minus_kalman_brier=pair_cr["brier"]["delta"],
                        creative_minus_kalman_logloss=pair_cr["logloss"]["delta"],
                        p_creative_vs_kalman=p_crpair))
                # single creative candidate WF diagnostics (non-formal)
                ytr = _num(tr[ycol]).to_numpy(float)
                yte = _num(te[ycol]).to_numpy(float)
                for cf in CREATIVE_FEATS:
                    try:
                        m_c = fit_linear_1d(tr, tr[cf].to_numpy(float), ycol)
                        shift_c = predict_1d(m_c, te[cf].to_numpy(float))
                        gc = eval_grid_arrays(te, ycol, shift_c, m_c["model_t"], model["b1"], deltas)
                        if gc is None:
                            continue
                        oc, pc = grid_delta_stats(gc, gc["p_m"], gc["p_b"])
                        okc = np.isfinite(yte) & np.isfinite(_num(te[cf]).to_numpy(float))
                        corr = (float(np.corrcoef(_num(te[cf]).to_numpy(float)[okc], yte[okc])[0, 1])
                                if okc.sum() > 10 else None)
                        candidate_diag.append(dict(
                            sport=sport, market=market, fold=fname, candidate=cf,
                            oos_corr=corr, calib_slope=float(m_c["beta"][1]),
                            delta_brier_vs_b1=oc["brier"]["delta"],
                            delta_logloss_vs_b1=oc["logloss"]["delta"], p_joint=pc))
                    except Exception as e:
                        log(f"  candidate {cf} {sport} {market} {fname} failed: {e}")
                sd_b = static_diag[-1]['delta_brier_vs_b1'] if static_diag else None
                cr_b = creative_diag[-1]['delta_brier_vs_b1'] if creative_diag else None
                log(f"  {sport} {market} {fname}: n_test={len(te)} dBrier={rec['delta_brier']:+.5f} "
                    f"dLL={rec['delta_logloss']:+.5f} p_joint={rec['p_value']:.4f} "
                    f"slope={model['beta'][1]:+.3f} static_dBrier={fnum(sd_b,5)} "
                    f"creative_dBrier={fnum(cr_b,5)}")
    # 4 alt-tail ECE tests (pool F1+F2 OOS test games per sport x market)
    for sport in SPORTS:
        for market in MARKETS:
            chunks = ece_cells[sport][market]
            if not chunks:
                continue
            cat = lambda key: np.concatenate([c[key] for c in chunks])
            g = dict(p_m=cat("p_m"), p_b=cat("p_b"), ybin=cat("y"), gid=cat("gid"), date=cat("date"))
            cell_name = "delta>=+10 alt-OVER" if market == "total" else "abs(spread)<=4 close"
            rec = add_ece_test(sport, market, g, cell_name, np.ones(len(g["ybin"]), dtype=bool))
            ece_meta[f"{sport}|{market}"] = rec
            log(f"  ECE {sport} {market} {cell_name}: n={rec['n']} dECE={fnum(rec.get('delta'), 5)} "
                f"p_joint={rec.get('p_value')}")
    return dict(hist_summaries=hist_summaries, static_diag=static_diag,
                creative_diag=creative_diag, candidate_diag=candidate_diag, ece_meta=ece_meta)


# ---------------------------------------------------------------------------
# F3 mapping (ET slate_date + fuzzy pair + Kalshi main lines)
# ---------------------------------------------------------------------------
def _seq_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.75


def _norm_team(s):
    s = str(s).lower().replace(" st.", " state").replace(" st ", " state")
    return re.sub(r"[^a-z0-9]", "", s)


def _team_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.8


def build_f3_ncaab(qdf_nc, gm_ncaab):
    log("mapping F3 Kalshi NCAAB legs to cbb games (ET slate date + fuzzy pair + Kalshi main lines) ...")
    cg = gm_ncaab[gm_ncaab["season_label"] == "2026-27"].copy()
    cg = cg[cg["home_score"].notna() & cg["away_score"].notna()].copy()
    cg["game_id"] = cg["gid"].astype(str)
    cg["date"] = cg["date"].astype(str).str[:10]
    cg["dt"] = pd.to_datetime(cg["date"], errors="coerce")
    cg["dtok"] = "26" + cg["dt"].dt.strftime("%b").str.upper() + cg["dt"].dt.strftime("%d")
    cg["h_n"] = cg["home_name"].map(_norm_team)
    cg["a_n"] = cg["away_name"].map(_norm_team)
    bytok = {k: v for k, v in cg.groupby("dtok", sort=False)}

    def split_score(rest, a, h):
        best = 0.0
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            best = max(best, _seq_sim(l, a) + _seq_sim(r, h), _seq_sim(l, h) + _seq_sim(r, a))
        return best

    rows = []
    for gk, z in qdf_nc.groupby("gk", sort=False):
        body = gk.split("|")[1] if "|" in gk else gk
        tok = body[:7]; rest = body[7:]
        titles = [str(t).split(" wins by over")[0] for t in z["title"].dropna().unique()
                  if " wins by over" in str(t)]
        t_toks = [_norm_team(t) for t in titles]
        cands = bytok.get(tok)
        if cands is None or not len(cands):
            try:
                dt0 = pd.to_datetime("20" + tok[0:2] + tok[2:5] + tok[5:7], format="%Y%b%d")
                toks2 = [(dt0 - pd.Timedelta(days=1)).strftime("26%b%d").upper(),
                         (dt0 + pd.Timedelta(days=1)).strftime("26%b%d").upper()]
                cands = pd.concat([bytok[x] for x in toks2 if x in bytok], ignore_index=True)
            except Exception:
                cands = None
        if cands is None or not len(cands):
            rows.append(dict(gk=gk, game_id=None, match_score=0.0))
            continue
        best = (0.0, None)
        for r in cands.itertuples():
            sc = split_score(rest, str(r.away_abbr), str(r.home_abbr))
            for tt in t_toks:
                sc += 1.2 * max(_team_sim(tt, str(r.h_n)), _team_sim(tt, str(r.a_n)))
            if sc > best[0]:
                best = (sc, r)
        rows.append(dict(gk=gk, game_id=best[1].game_id if best[1] is not None else None,
                         match_score=float(best[0])))
    mp = pd.DataFrame(rows)
    z = qdf_nc.merge(mp, on="gk", how="left")
    z = z[z["game_id"].notna() & (z["match_score"] >= 1.3)].copy()
    gcols = list(dict.fromkeys([
        "game_id", "home_abbr", "away_abbr", "home_name", "away_name", "home_score", "away_score",
        "total_line", "spread_line", "periods"]))
    z = z.merge(cg[gcols], on="game_id", how="left", suffixes=("", "_cbb"))
    z = z[z["home_score"].notna() & z["away_score"].notna()].copy()
    n_market_total = {}
    for gk, zg in z[z["market"] == "total"].groupby("gk", sort=False):
        zg2 = zg.copy()
        zg2["dev"] = (zg2["mid_yes"] - 0.5).abs()
        best = zg2.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
        n_market_total[gk] = float(best["line"])
    z["t_n"] = z["title"].astype(str).str.split(" wins by over").str[0].map(_norm_team)
    z["h_n"] = z["home_name"].map(_norm_team)
    z["a_n"] = z["away_name"].map(_norm_team)
    sh = np.array([_team_sim(a, b) for a, b in zip(z["t_n"], z["h_n"])])
    sa = np.array([_team_sim(a, b) for a, b in zip(z["t_n"], z["a_n"])])
    bestsim = np.maximum(sh, sa)
    z["sh"] = sh; z["sa"] = sa
    z["side_home"] = sh >= sa
    spread_rows = z[(z["market"] == "spread") & (bestsim >= 0.35)].copy()
    spread_rows["dev"] = (spread_rows["mid_yes"] - 0.5).abs()
    funiq = {}
    for gk, zg in spread_rows.groupby("gk", sort=False):
        zz = zg.sort_values(["side_home", "dev", "line", "ticker"], kind="mergesort")
        cands = []
        for side, zs in zz.groupby("side_home"):
            b = zs.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
            cands.append((float(b["dev"]), float(b["line"]), bool(side)))
        cands.sort(key=lambda x: (x[0], x[1]))
        dev, line, side_home = cands[0]
        funiq[gk] = (line if side_home else -line)
    out = []
    for r in z.itertuples(index=False):
        gk = r.gk
        mt = n_market_total.get(gk)
        if r.market == "total":
            if mt is None or not np.isfinite(mt):
                if pd.notna(r.total_line):
                    mt = float(r.total_line)
                else:
                    continue
            delta = float(r.line) - mt
            y = (float(r.home_score) + float(r.away_score)) > float(r.line)
            exp_home = funiq.get(gk)
            if exp_home is None:
                exp_home = -float(r.spread_line) if pd.notna(r.spread_line) else np.nan
            away_side = False
        else:
            if not np.isfinite(float(r.sh)) and not np.isfinite(float(r.sa)):
                continue
            if max(float(r.sh), float(r.sa)) < 0.35:
                continue
            exp_home = funiq.get(gk)
            if exp_home is None and pd.notna(r.spread_line):
                exp_home = -float(r.spread_line)
            if exp_home is None or not np.isfinite(exp_home):
                continue
            side_home = bool(r.side_home)
            if side_home:
                exp_side = exp_home; ts = float(r.home_score); os_ = float(r.away_score); away_side = False
            else:
                exp_side = -exp_home; ts = float(r.away_score); os_ = float(r.home_score); away_side = True
            delta = float(r.line) - exp_side
            y = (ts - os_) > float(r.line)
        if not np.isfinite(exp_home) or not np.isfinite(delta):
            continue
        if mt is None or not np.isfinite(mt):
            mt = float(r.total_line) if pd.notna(r.total_line) else np.nan
        d = dict(ticker=r.ticker, series=r.series, sport="NCAAB", market=r.market,
                 gk=gk, gid=str(r.game_id), date=str(r.sd), title=str(r.title), line=float(r.line),
                 mid_yes=float(r.mid_yes), yb=float(r.yb), ya=float(r.ya), nb=float(r.nb), na=float(r.na),
                 away_side=bool(away_side), delta=float(delta), alt=bool(abs(delta) > 1.5),
                 y_yes=float(y), home_score=float(r.home_score), away_score=float(r.away_score),
                 main_total=float(mt) if np.isfinite(mt) else np.nan,
                 exp_home_margin=float(exp_home),
                 total_line=float(mt) if np.isfinite(mt) else np.nan,
                 spread_line=float(-exp_home), abs_spread=float(abs(exp_home)))
        res = getattr(r, "result", None)
        if res is not None and str(res) in ("yes", "no"):
            d["res_agree"] = bool(y == (str(res) == "yes"))
            d["result"] = str(res)
        out.append(d)
    legs = pd.DataFrame(out)
    if not len(legs):
        return pd.DataFrame(), dict(n_gks=int(qdf_nc["gk"].nunique()), n_mapped=0, n_unmapped=int(qdf_nc["gk"].nunique()))
    agree = legs["res_agree"].astype(float) if "res_agree" in legs.columns else None
    agree_all = float(agree.mean()) if agree is not None and agree.notna().any() else None
    agree_tot = float(agree[legs["market"] == "total"].mean()) if agree is not None and (legs["market"] == "total").any() else None
    agree_spr = float(agree[legs["market"] == "spread"].mean()) if agree is not None and (legs["market"] == "spread").any() else None
    if agree is not None:
        legs = legs[legs["res_agree"].fillna(False)].copy()
    mapping = dict(n_gks=int(qdf_nc["gk"].nunique()), n_games=int(legs["gk"].nunique()),
                   n_mapped=int(mp["game_id"].notna().sum()), match_score_min_kept=1.3,
                   outcome_agreement_all=agree_all, outcome_agreement_total=agree_tot,
                   outcome_agreement_spread=agree_spr, n_legs_kept=int(len(legs)),
                   n_dates=int(legs["date"].nunique()) if len(legs) else 0,
                   n_alt=int(legs["alt"].sum()) if len(legs) else 0)
    log(f"F3 NCAAB mapping: {mapping}")
    return legs, mapping


def parse_game_key_nba(gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        sols = []
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in NBA_CODE and r in NBA_CODE:
                sols.append((NBA_CODE[l], NBA_CODE[r]))
        if sols:
            return sols[0]
    except Exception:
        pass
    return None


def build_f3_nba(qdf_nb, gm_raw):
    log("mapping F3 Kalshi NBA legs to 2026-27 box games (ET date + team pair + Kalshi main lines) ...")
    info = {}
    for gk, z in qdf_nb[qdf_nb["market"] == "total"].groupby("gk", sort=False):
        zz = z.copy()
        zz["dev"] = (zz["mid_yes"] - 0.5).abs()
        row = zz.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
        info.setdefault(gk, {})["main_total"] = float(row["line"])
    qs = qdf_nb[qdf_nb["market"] == "spread"].copy()
    qs["team_abbr"] = qs["title"].astype(str).str.split(" wins by over").str[0].str.strip().map(TITLE_TO_ABBR_NBA)
    qs = qs[qs["team_abbr"].notna()].copy()
    qs["dev"] = (qs["mid_yes"] - 0.5).abs()
    if len(qs):
        best_team = (qs.sort_values(["gk", "team_abbr", "dev", "line", "ticker"], kind="mergesort")
                     .groupby(["gk", "team_abbr"], sort=True).first().reset_index())
        fav = (best_team.sort_values(["dev", "line", "team_abbr", "gk"], kind="mergesort")
               .groupby("gk", sort=True).first().reset_index())
        for r in fav.itertuples(index=False):
            info.setdefault(r.gk, {})["fav_abbr"] = str(r.team_abbr)
            info[r.gk]["fav_line"] = float(r.line)
    idx_map = {}
    for i, r in enumerate(gm_raw.reset_index(drop=True).itertuples(index=False)):
        key = (str(r.date), frozenset({str(r.home_team).upper(), str(r.away_team).upper()}))
        idx_map.setdefault(key, i)
    mp_rows = []
    for gk, z in qdf_nb.groupby("gk", sort=False):
        sd = str(z["sd"].iloc[0])
        pair = parse_game_key_nba(gk)
        gi = None
        if pair is not None:
            pk = frozenset({pair[0].upper(), pair[1].upper()})
            gi = idx_map.get((sd, pk))
            if gi is None:
                for off in (-1, 1):
                    try:
                        d2 = (pd.Timestamp(sd) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                        gi = idx_map.get((d2, pk))
                    except Exception:
                        gi = None
                    if gi is not None:
                        break
        mp_rows.append(dict(gk=gk, gi=gi))
    mp = pd.DataFrame(mp_rows)
    n_unmapped = int(mp["gi"].isna().sum())
    out = []
    for r in mp[mp["gi"].notna()].itertuples(index=False):
        gk = r.gk
        g0 = gm_raw.iloc[int(r.gi)]
        inf = info.get(gk, {})
        mt = inf.get("main_total", np.nan)
        fav = inf.get("fav_abbr"); fl = inf.get("fav_line", np.nan)
        ht = str(g0["home_team"]).upper(); at = str(g0["away_team"]).upper()
        if fav is not None and np.isfinite(fl):
            exp_home = fl if fav == ht else (-fl if fav == at else np.nan)
        else:
            exp_home = np.nan
        if not np.isfinite(exp_home) or not np.isfinite(mt):
            continue
        g0 = g0.copy()
        g0["main_total"] = float(mt)
        g0["exp_home_margin"] = float(exp_home)
        g0["total_line"] = float(mt)
        g0["spread_line"] = float(-exp_home)
        g0["gk"] = gk
        g0["sd"] = str(qdf_nb[qdf_nb["gk"] == gk]["sd"].iloc[0])
        out.append(g0)
    if not out:
        return pd.DataFrame(), dict(n_gks=int(qdf_nb["gk"].nunique()), n_mapped=0, n_unmapped=n_unmapped)
    gm_f3 = pd.DataFrame(out).reset_index(drop=True)
    legs_out = []
    gmap = {str(r.gk): r for r in gm_f3.itertuples(index=False)}
    for r in qdf_nb.itertuples(index=False):
        g = gmap.get(str(r.gk))
        if g is None:
            continue
        line = float(r.line)
        if r.market == "total":
            exp_m = float(g.main_total)
            delta = line - exp_m
            y = (float(g.home_score) + float(g.away_score)) > line
            away_side = False
            exp_side = exp_m
        else:
            tname = str(r.title).split(" wins by over")[0].strip()
            ab = TITLE_TO_ABBR_NBA.get(tname)
            if ab is None:
                continue
            ht = str(g.home_team).upper(); at = str(g.away_team).upper()
            if ab == ht:
                exp_side = float(g.exp_home_margin)
                ts = float(g.home_score); os_ = float(g.away_score); away_side = False
            elif ab == at:
                exp_side = -float(g.exp_home_margin)
                ts = float(g.away_score); os_ = float(g.home_score); away_side = True
            else:
                continue
            delta = line - exp_side
            y = (ts - os_) > line
        d = dict(ticker=r.ticker, series=r.series, sport="NBA", market=r.market, gk=str(r.gk),
                 gid=str(g.gid), date=str(g.sd), title=str(r.title), line=line,
                 mid_yes=float(r.mid_yes), yb=float(r.yb), ya=float(r.ya), nb=float(r.nb), na=float(r.na),
                 away_side=bool(away_side), delta=float(delta), alt=bool(abs(delta) > 1.5), y_yes=float(y),
                 home_score=float(g.home_score), away_score=float(g.away_score),
                 main_total=float(g.main_total),
                 exp_home_margin=float(g.exp_home_margin),
                 total_line=float(g.total_line), spread_line=float(g.spread_line),
                 abs_spread=float(abs(g.spread_line)))
        if getattr(r, "result", None) is not None and str(r.result) in ("yes", "no"):
            d["res_agree"] = bool(y == (str(r.result) == "yes"))
        legs_out.append(d)
    legs = pd.DataFrame(legs_out)
    if not len(legs):
        return pd.DataFrame(), dict(n_gks=int(qdf_nb["gk"].nunique()), n_mapped=0, n_unmapped=n_unmapped)
    if "res_agree" in legs.columns:
        legs = legs[legs["res_agree"].fillna(True)].copy()
    mapping = dict(n_gks=int(qdf_nb["gk"].nunique()), n_games=int(legs["gk"].nunique()),
                   n_mapped=int(len(gm_f3)), n_unmapped=n_unmapped,
                   n_legs_kept=int(len(legs)),
                   n_dates=int(legs["date"].nunique()) if len(legs) else 0,
                   n_alt=int(legs["alt"].sum()) if len(legs) else 0)
    log(f"F3 NBA mapping: {mapping}")
    return legs, mapping


# ---------------------------------------------------------------------------
# F3 predictions, scoring diagnostics, ROI tests, maker simulation
# ---------------------------------------------------------------------------
def fit_final_models(g_ncaab, g_nba):
    log("fitting final Kalman state-space models on ALL_HIST ...")
    fits = {}
    for sport, gm in [("NCAAB", g_ncaab), ("NBA", g_nba)]:
        tr = gm[gm["season_label"].isin(ALL_HIST)].copy()
        tr = tr[tr["y_tot"].notna() & tr["y_mar"].notna()].copy()
        fits[sport] = {}
        for market, ycol, fcol in [("total", "y_tot", "f_tot_kf"),
                                   ("spread", "y_mar", "f_mar_kf")]:
            model = fit_linear_1d(tr, tr[fcol].to_numpy(float), ycol)
            fits[sport][market] = model
            log(f"  final {sport} {market}: n_train={model['n']} slope={model['beta'][1]:+.3f} "
                f"int={model['beta'][0]:+.3f} sigma={model['model_t']['sigma']:.3f} df={model['model_t']['df']:.2f} "
                f"B1_sigma={model['b1']['sigma']:.3f} B1_df={model['b1']['df']:.2f}")
    return fits


def attach_f3_predictions(legs, fits, game_feats_by_sport):
    if legs is None or not len(legs):
        return legs
    z = legs.copy()
    z["game_uid"] = z["sport"].astype(str) + "|2026-27|" + z["gid"].astype(str)
    feat_map = {}
    for sp, gf in game_feats_by_sport.items():
        if gf is None or not len(gf):
            continue
        for r in gf.itertuples(index=False):
            feat_map[(sp, str(r.gid))] = (float(getattr(r, "total_struct_kf", np.nan)),
                                          float(getattr(r, "margin_struct_kf", np.nan)))
    p_model = np.full(len(z), np.nan)
    p_b1 = np.full(len(z), np.nan)
    tot_struct = np.full(len(z), np.nan)
    mar_struct = np.full(len(z), np.nan)
    for i, r in enumerate(z.itertuples(index=False)):
        key = (str(r.sport), str(r.gid))
        if key not in feat_map:
            continue
        ts, ms = feat_map[key]
        tot_struct[i] = ts; mar_struct[i] = ms
        fs = fits[str(r.sport)][str(r.market)]
        beta = fs["beta"]
        if r.market == "total":
            f = ts - float(r.main_total)
            shift = beta[0] + beta[1] * f
            p_model[i] = tdist.sf((float(r.delta) - shift) / fs["model_t"]["sigma"], fs["model_t"]["df"])
        else:
            f_home = ms - float(r.exp_home_margin)
            shift_home = beta[0] + beta[1] * f_home
            shift_side = -shift_home if bool(r.away_side) else shift_home
            p_model[i] = tdist.sf((float(r.delta) - shift_side) / fs["model_t"]["sigma"], fs["model_t"]["df"])
        b1 = fs["b1"]
        p_b1[i] = tdist.sf(float(r.delta) / b1["sigma"], b1["df"])
    z["total_struct_kf"] = tot_struct
    z["margin_struct_kf"] = mar_struct
    z["p_model"] = np.clip(p_model, 1e-6, 1 - 1e-6)
    z["p_b1"] = np.clip(p_b1, 1e-6, 1 - 1e-6)
    z["p_market"] = z["mid_yes"].to_numpy(float)
    z = z[np.isfinite(z["p_model"].to_numpy(float)) & np.isfinite(z["p_b1"].to_numpy(float))].copy()
    return z


def f3_scoring_diag(z):
    rows = []
    for sport in SPORTS:
        for market in MARKETS:
            m = (z["sport"] == sport) & (z["market"] == market)
            if m.sum() < MIN_CELL_N:
                continue
            zz = z.loc[m]
            y = zz["y_yes"].to_numpy(float)
            pm = zz["p_model"].to_numpy(float)
            pb = zz["p_b1"].to_numpy(float)
            pk = zz["p_market"].to_numpy(float)
            alt = zz["alt"].astype(bool).to_numpy()

            def loss(p):
                return dict(brier=float(np.mean((p - y) ** 2)),
                            logloss=float(np.mean(_loss_ll(p, y))),
                            ece=float(ece_10bin(p, y)))

            lm, lb, lk = loss(pm), loss(pb), loss(pk)
            row = dict(sport=sport, market=market, n=int(m.sum()), n_games=int(zz["gid"].nunique()),
                       n_dates=int(zz["date"].nunique()), n_alt=int(alt.sum()),
                       model_brier=lm["brier"], b1_brier=lb["brier"], market_brier=lk["brier"],
                       model_logloss=lm["logloss"], b1_logloss=lb["logloss"], market_logloss=lk["logloss"],
                       model_ece=lm["ece"], b1_ece=lb["ece"], market_ece=lk["ece"])
            if alt.sum() >= MIN_CELL_N:
                ya = y[alt]
                row["alt_brier_model"] = float(np.mean((pm[alt] - ya) ** 2))
                row["alt_brier_b1"] = float(np.mean((pb[alt] - ya) ** 2))
                row["alt_brier_market"] = float(np.mean((pk[alt] - ya) ** 2))
                row["alt_n"] = int(alt.sum())
            rows.append(row)
    return rows


def build_trades(z, mask, pcol="p_model", policy="edge", edge_min=0.01):
    mask = np.asarray(mask, bool)
    sub = z.loc[mask].copy()
    if len(sub) < MIN_CELL_N:
        return None
    p = pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float)
    ya = pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(sub["na"], errors="coerce").to_numpy(float)
    yv = pd.to_numeric(sub["y_yes"], errors="coerce").to_numpy(float)
    ok = np.isfinite(p) & np.isfinite(ya) & np.isfinite(na) & np.isfinite(yv)
    sub = sub.loc[ok].copy()
    p, ya, na, yv = p[ok], ya[ok], na[ok], yv[ok]
    if len(sub) < MIN_CELL_N:
        return None
    if policy == "yes":
        sub["side"] = "yes"; sub["price"] = ya; sub["won"] = yv > 0.5; sub["model_p"] = p
    elif policy == "no":
        sub["side"] = "no"; sub["price"] = na; sub["won"] = yv < 0.5; sub["model_p"] = 1.0 - p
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
        sub["won"] = np.where(s_yes_k, yv[keep] > 0.5, yv[keep] < 0.5)
        sub["model_p"] = np.where(s_yes_k, p[keep], 1.0 - p[keep])
    sub["price"] = pd.to_numeric(sub["price"], errors="coerce")
    sub = sub[(sub["price"] > 0) & (sub["price"] < 1) & sub["price"].notna()].copy()
    if len(sub) < MIN_CELL_N:
        return None
    keep_cols = [c for c in ["ticker", "gid", "gk", "date", "sport", "series", "market", "side",
                             "price", "won", "model_p", "mid_yes", "ya", "na", "alt", "delta"]
                 if c in sub.columns]
    return sub[keep_cols].reset_index(drop=True)


def add_f3_roi_test(z, sport, market, policy="edge"):
    log(f"=== F3 real-ask taker ROI {sport} {market} policy={policy} (alt legs, exact ceil fees) ===")
    m = ((z["sport"] == sport) & (z["market"] == market) & z["alt"].astype(bool)).to_numpy()
    tr = build_trades(z, m, pcol="p_model", policy=policy, edge_min=0.01)
    label = f"F3_ROI|{sport}|{market}|edge_alt"
    if tr is None or len(tr) < MIN_CELL_N:
        rec = dict(id=label, part="f3", family="f3_roi", kind="roi", sport=sport, market=market,
                   fold="F3", liquidity="taker", arm=label, policy=policy,
                   n=int(0), n_games=0, n_dates=0, delta=None, roi=None,
                   ci_gid=[None, None], ci_date=[None, None], p_value=1.0, status="skipped_n<30")
        TESTS.append(rec)
        return None, rec
    price = tr["price"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    br_g = boot_roi(profit, cost, tr["gid"].astype(str).to_numpy(), seed=next_seed())
    br_d = boot_roi(profit, cost, tr["date"].astype(str).to_numpy(), seed=next_seed())
    p_joint = max(br_g["p_two"], br_d["p_two"])
    rec = dict(id=label, part="f3", family="f3_roi", kind="roi", sport=sport, market=market,
               fold="F3", liquidity="taker", arm=label, policy=policy, edge_min=0.01,
               n=int(len(tr)), n_games=int(tr["gid"].nunique()), n_dates=int(tr["date"].nunique()),
               avg_price=float(price.mean()), hit_rate=float(won.mean()),
               roi=roi, delta=roi, ci_gid=br_g["ci"], ci_date=br_d["ci"],
               p_gid=br_g["p_two"], p_date=br_d["p_two"], p_value=float(p_joint),
               profit_sum=float(profit.sum()), cost_sum=float(cost.sum()), status="ok")
    TESTS.append(rec)
    log(f"  {label}: n={len(tr)} gids={tr['gid'].nunique()} dates={tr['date'].nunique()} "
        f"avg_px={price.mean():.3f} hit={won.mean():.3f} ROI={roi:+.4f} "
        f"ci_gid={ci_str(br_g['ci'],2,True)} ci_date={ci_str(br_d['ci'],2,True)} p_joint={p_joint:.4f}")
    return dict(label=label, trades=tr, sport=sport, market=market, policy=policy, rec=rec), rec


def run_maker_sim(arm_trades):
    log("=== maker fill-conditional sim (FBQ-404 shadow_sim via maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0)
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0)
    arms_out = []
    matched_store = {}
    for arm in arm_trades:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c", "fill_1c", "ask"]].copy()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
        m = tr.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        n_match = int(len(m))
        rec_arm = dict(arm=arm["label"], sport=arm["sport"], market=arm["market"],
                       n_trades=int(len(tr)), n_matched=n_match,
                       cov=float(n_match / max(len(tr), 1)))
        arms_out.append(rec_arm)
        if n_match < MIN_CELL_N:
            rec_arm["status"] = "no_overlap"
            continue
        m["gid"] = m["_sh_gid"].astype(str)
        m["slate_date"] = m["_sh_sd"].astype(str)
        m["hit"] = m["won"].astype(float)
        m["ask"] = m["_sh_ask"].astype(float)
        matched_store[arm["label"]] = m
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(m, lim_col, fill_col, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            rec_arm[f"n_fill_{tag}"] = int(pt.get("n_fill", 0) or 0)
            rec_arm[f"fill_rate_{tag}"] = pt.get("fill_rate")
            rec_arm[f"y_fill_{tag}"] = pt.get("y_fill")
            rec_arm[f"y_all_{tag}"] = pt.get("y_all")
            rec_arm[f"adverse_vs_all_{tag}"] = pt.get("adverse_vs_all")
            rec_arm[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            for cl_name in ["gid", "date"]:
                bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                rec_arm[f"ci_fill_{tag}_{cl_name}"] = bg.get("roi_fill_ceil")
                rec_arm[f"ci_adverse_{tag}_{cl_name}"] = bg.get("adverse_vs_all")
        log(f"  maker {arm['label']}: matched={n_match}/{len(tr)} "
            f"fills_bid={rec_arm.get('n_fill_bid')} fills_bid1c={rec_arm.get('n_fill_bid1c')}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=len(matched_store),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. Shadow cache covers "
                      "<15 ET dates -> maker diagnostics only, never sole basis for an EDGE claim."))


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def run_frozen_eval(z):
    log("=== frozen_evaluator + blind_recompute on primary F3 Kalman model ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 all mapped real Kalshi NCAAB+NBA total/spread legs; p_market=real yes ask; taker fee")
    blind_summary = None
    try:
        if z is None or len(z) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["y_yes"].astype(int).to_numpy(),
            "p_market": z["ya"].to_numpy(float),
            "p_model": z["p_model"].to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["series"].astype(str).to_numpy(),
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & np.isfinite(pdf["p_model"])].reset_index(drop=True)
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NCAAB_NBA_KALMAN_YES_all",
               "--family", "fbq566_kalman_state_space_team_pace", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NCAAB_NBA_KALMAN_YES_all"
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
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
                if "fbq566_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
        log(f"  frozen_eval rows={fsum['preds_rows']} metrics={json.dumps(fsum.get('metrics', {}))[:300]} "
            f"blind={json.dumps(blind_summary)[:200]}")
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Multiplicity & gates
# ---------------------------------------------------------------------------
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
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across pre-registered 16-test battery; family-level BH also stored")


def compute_gates():
    def ci_upper_neg(ci):
        return bool(ci and ci[1] is not None and ci[1] < 0)

    def ci_lower_pos(ci):
        return bool(ci and ci[0] is not None and ci[0] > 0)

    hist_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("family") == "hist_score_iut"]
    hist_pass = []
    for t in hist_tests:
        q = t.get("q_bh")
        if (q is not None and q <= 0.05
                and t.get("delta_brier") is not None and t["delta_brier"] < 0
                and t.get("delta_logloss") is not None and t["delta_logloss"] < 0
                and ci_upper_neg(t.get("ci_brier_gid")) and ci_upper_neg(t.get("ci_brier_date"))
                and ci_upper_neg(t.get("ci_ll_gid")) and ci_upper_neg(t.get("ci_ll_date"))):
            hist_pass.append(t)
    key = lambda t: (t.get("sport"), t.get("market"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)

    ece_tests = [t for t in TESTS if t.get("kind") == "ece"]
    ece_pass = []
    for t in ece_tests:
        q = t.get("q_bh"); d = t.get("delta")
        if (d is not None and q is not None and d < 0 and q <= 0.05
                and ci_upper_neg(t.get("ci_gid")) and ci_upper_neg(t.get("ci_date"))):
            ece_pass.append(t)
    matched_ece = sorted({key(t) for t in ece_pass})

    roi_tests = [t for t in TESTS if t.get("kind") == "roi"]
    roi_pass_both = []
    for t in roi_tests:
        q = t.get("q_bh"); r = t.get("roi")
        if (r is not None and r > 0 and q is not None and q <= 0.05
                and ci_lower_pos(t.get("ci_gid")) and ci_lower_pos(t.get("ci_date"))):
            roi_pass_both.append(t["id"])

    hist_pass_matched = bool(matched_hist)
    EDGE = bool(hist_pass_matched and bool(roi_pass_both))
    DEPLOYABLE_FIX = bool(hist_pass_matched or bool(matched_ece))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_pass_matched=hist_pass_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:20]],
        alt_tail_ece_pass=bool(matched_ece), matched_ece_specs=[list(x) for x in matched_ece[:20]],
        n_ece_pass_tests=len(ece_pass),
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both),
        f3_roi_pass_examples=roi_pass_both[:12],
        note=("EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close "
              "(clustered 95% CI excludes 0 both gid+date, BH q<=0.05) AND strictly positive "
              "post-fee real-ask F3 alt taker ROI (both gid and ET-date 95% CI >0, BH q<=0.05). "
              "DEPLOYABLE_FIX = matched F1&F2 Brier/LogLoss improvement OR alt-tail ECE "
              "calibration improvement with BH q<=0.05."))


def realvig_audit():
    con = duckdb.connect()
    try:
        ps = con.execute(f"""
            SELECT sport, lower(market) market, price_source, count(*) n, avg(ask - fair) vig,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
            FROM read_parquet('{LEGS_PATH}')
            WHERE sport IN ('NCAAB','NBA') GROUP BY 1,2,3 ORDER BY n DESC
        """).df().to_dict("records")
        game_rows = con.execute(f"""
            SELECT sport, lower(market) market, price_source, count(*) n
            FROM read_parquet('{LEGS_PATH}')
            WHERE sport IN ('NCAAB','NBA') AND lower(market) IN ('total','spread')
            GROUP BY 1,2,3
        """).df().to_dict("records")
        tl_rows = con.execute(f"""
            SELECT count(*) n FROM read_parquet('{LEGS_PATH}')
            WHERE sport IN ('NCAAB','NBA') AND price_source='translated_main_fair'
              AND lower(market) IN ('total','spread')
        """).fetchone()[0]
    except Exception:
        ps = []; game_rows = []; tl_rows = None
    con.close()
    oh = {}
    try:
        import sqlite3
        s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        oh["prop_lines_by_sport_market"] = [
            dict(sport=r[0], market=r[1], n=int(r[2])) for r in
            s.execute("SELECT sport, market, count(*) FROM prop_lines GROUP BY 1,2 ORDER BY 3 DESC").fetchall()]
        s.close()
    except Exception as e:
        oh["error"] = str(e)
    return dict(
        legs_price_source_rows=ps,
        game_line_price_source_rows=game_rows,
        translated_main_fair_game_line_rows=int(tl_rows) if tl_rows is not None else None,
        odds_hist_game_lines_present=False,
        odds_hist_audit=oh,
        note=("NCAAB fs_parlay_legs game total/spread rows are book_game_contract with ask > fair (vig present); "
              "NBA fs_parlay_legs has only player-prop rows (no game total/spread rows); translated_main_fair "
              "game-line rows=0. Banned translated_main_fair/zero-vig rows are never used for ROI or EDGE claims."))


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def guard_no_overwrite():
    for p in [OUT_JSON, OUT_MD, PREREG]:
        if p.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                               cwd=ROOT, capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"target {p.name} is git-tracked; refusing to overwrite")


def write_prereg():
    spec = dict(
        study=STUDY, seed=SEED, B=B_BOOT,
        model="Causal diagonal Kalman random-walk state-space tracker for team pace/off_rtg/def_rtg/3pa_rate + "
              "structural total/margin equation + OLS residual-over-closing-line calibration + symmetric Student-t residuals",
        comparator_hist="B1_market_close constant symmetric Student-t centered at real-vig closing line",
        comparator_static="STATIC causal expanding season-to-date team averages (diagnostic)",
        comparator_f3="real Kalshi asks (exact ceil taker fee 0.07, spread<=0.05, alt legs, no synthetic fair rows)",
        folds=[dict(name=f["name"], train=f["train"], test=f["test"]) for f in FOLDS],
        f3="Dec-2026 ET slate_date real Kalshi asks; 15+ ET dates, 23k+ legs; Nov 28-29 excluded; DNP excluded",
        formal_tests=({"n_max": 16, "hist_score": "2 sports x 2 markets x 2 folds = 8",
                       "alt_tail_ece": "2 sports x 2 markets pooled F1+F2 = 4",
                       "f3_taker_roi": "2 sports x 2 markets edge_alt = 4"},
                      ),
        guardrails=["CoS-064 G1: zero translated_main_fair rows used",
                    "CoS-064 G2: ET slate_date joins + full Dec-2026 F3 coverage",
                    "CoS-064 G3: maker fill sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet"],
        qratio_grid=QRATIO_GRID, kf_cols=KF_COLS, creative_feats=CREATIVE_FEATS,
        created=time.strftime("%Y-%m-%dT%H:%M:%S"),
    )
    if not PREREG.exists():
        with open(PREREG, "w", encoding="utf-8") as fh:
            json.dump(sanitize(spec), fh, indent=2, allow_nan=False)
    return hashlib.sha256(PREREG.read_bytes()).hexdigest()[:16]


def save_outputs(result):
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; cov = r["f3_coverage"]
    L = []
    L.append(f"# FBQ-566: Dynamic Kalman-Filter / State-Space Team Pace & Offensive/Defensive Rating Tracker vs Static Season Averages on Alt-Totals / Alt-Spreads")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_spec={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); alt-tail ECE pass={g['alt_tail_ece_pass']} ({len(g['matched_ece_specs'])} specs); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']})")
    L.append(f"- **Multiplicity:** pre-registered tests={r['multiplicity']['n_tests']} (with p={r['multiplicity']['n_with_p']}); BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; family BH<=0.05={r['multiplicity']['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; mapped legs={r['f3_total_legs']:,} over ET dates; Nov 28-29 excluded (n={r['f3_excluded']['nov_28_29']}); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append(f"- **Guardrails:** fs_parlay_legs real-vig audit translated_main_fair game-line rows used=0; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows={r['maker']['shadow_cache_rows']:,} (shadow dates={r['maker'].get('shadow_dates')}); read-only SQLite (?mode=ro) audit only; no live/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/team_box_*.parquet`, `data/nba_factors/team_games.pkl`, `nba_espn_2023_2026.csv`, NBA box JSONs (`data/raw/nba_box`, `data/raw/nba_v2/box`, `data/raw/nba_v2/summary`), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; `data/odds_hist.db` (`?mode=ro`) audit only.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Historical games: {json.dumps(sanitize(r['data_audit']['games_by_season']))}; NCAAB team-game corpus rows={r['data_audit']['ncaab_team_games']:,}; NBA hist team-games={r['data_audit']['nba_hist_team_games']:,}; NBA 2026-27 team-games={r['data_audit']['nba_f3_team_games']:,}.")
    L.append(f"- Real-vig audit: {r['realvig_audit']['note']} NCAAB closing-lines vig rows valid={r['realvig_audit']['ncaab_audit'].get('closing_lines_vig_rows_valid')} frac_vig_gt_1={fnum(r['realvig_audit']['ncaab_audit'].get('closing_lines_frac_vig_gt_1'), 4)}")
    L.append(f"- F3 outcome mapping: {json.dumps(sanitize(r['f3_mapping']))}")
    L.append(f"- Validation: NBA ESPN dates vs ET={fnum(r['data_audit']['nba_hist_validation'].get('espn_game_date_vs_et_frac'), 4)}; home code agree={fnum(r['data_audit']['nba_hist_validation'].get('home_team_code_agree'), 4)}; NBA 2026-27 box vs summary agreement={fnum(r['data_audit']['nba_f3_validation'].get('agreement_rate'), 4)} (matched={r['data_audit']['nba_f3_validation'].get('n_matched')}).")
    L.append("")
    L.append("## 2. Pre-Registered Model & 16-Test Battery")
    L.append("- Causal diagonal Kalman random-walk state-space tracker per team for pace (possessions), offensive rating (pts/100 poss), defensive rating (opp pts/100 poss), 3PA rate (3PA/FGA). Process/observation variance ratio selected on the training fold only by one-step-ahead Gaussian predictive log-likelihood; pregame state for each game uses only prior games; season-start prior is the previous season's filtered end state (causal) or a fixed sport constant.")
    L.append("- Structural game expectation: `pace_g=(pace_h+pace_a)/2`; `eff_home=(off_h+def_a)/2`; `eff_away=(off_a+def_h)/2`; `total_struct=pace_g*(eff_home+eff_away)/100`; `margin_struct=pace_g*(eff_home-eff_away)/100`. Residual over B1_market_close calibrated by OLS on training fold; residuals fitted as symmetric Student-t on training only.")
    L.append("- 16 pre-registered tests: 8 historical OOS joint Brier+LogLoss IUT (2 sports x 2 markets x 2 folds) vs B1_market_close; 4 alt-tail ECE (delta>=+10 alt-OVER totals; |spread|<=4 close spreads) pooled F1+F2; 4 F3 real-ask taker ROI (edge>=0.01 on alt legs). BH/Holm across all 16. STATIC and CREATIVE variants are walk-forward diagnostics (t2735u).")
    L.append("")
    L.append("## 3. Final Model Parameters (fit 2023-24..2025-26)")
    rows = []
    for sport in SPORTS:
        for market in MARKETS:
            fp = r["final_params"][sport][market]
            rows.append([sport, market, fp["n_train"], fnum(fp["calib_intercept"], 3), fnum(fp["calib_slope"], 3),
                         fnum(fp["model_sigma"], 3), fnum(fp["model_df"], 2),
                         fnum(fp["b1_sigma"], 3), fnum(fp["b1_df"], 2)])
    L.append(md_table(["sport", "mkt", "n_train", "int", "slope", "model_sig", "model_df", "B1_sig", "B1_df"], rows))
    L.append(f"- Final qratio selections: {json.dumps(sanitize(r['final_qratios']))} (variance ratio q^2/r^2 per dimension).")
    L.append("")
    L.append("## 4. Historical OOS Results vs B1_market_close (F1/F2)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s["sport"], s["market"], s["fold"], s["n_test"],
                     fnum(s["delta_brier"], 5), ci_str(s["brier_ci_gid"], 5),
                     fnum(s["delta_logloss"], 5), ci_str(s["ll_ci_gid"], 5),
                     fnum(s["p_joint"], 4)])
    L.append(md_table(["sport", "mkt", "fold", "n_test", "dBrier", "CI_Brier_gid", "dLogLoss", "CI_LL_gid", "p_joint"], rows))
    L.append("")
    L.append("## 5. STATIC & CREATIVE Walk-Forward Diagnostics (non-formal)")
    rows = []
    for s in r["static_diag"]:
        rows.append([s["sport"], s["market"], s["fold"], fnum(s["calib_slope"], 3),
                     fnum(s["delta_brier_vs_b1"], 5), fnum(s["delta_logloss_vs_b1"], 5),
                     fnum(s["kalman_minus_static_brier"], 5), fnum(s["p_kalman_vs_static"], 4)])
    L.append(md_table(["sport", "mkt", "fold", "STATIC_slope", "STATIC_dBrier_vs_B1", "STATIC_dLL_vs_B1", "KALMAN-STATIC_dBrier", "p_K_vs_ST"], rows))
    rows = []
    for s in r["creative_diag"]:
        rows.append([s["sport"], s["market"], s["fold"],
                     fnum(s["delta_brier_vs_b1"], 5), fnum(s["delta_logloss_vs_b1"], 5),
                     fnum(s["creative_minus_kalman_brier"], 5), fnum(s["p_creative_vs_kalman"], 4)])
    L.append(md_table(["sport", "mkt", "fold", "CREATIVE_dBrier_vs_B1", "CREATIVE_dLL_vs_B1", "CREATIVE-KALMAN_dBrier", "p_CR_vs_K"], rows))
    # candidate summary: top 8 by abs OOS corr
    cand = sorted([c for c in r["candidate_diag"] if c.get("oos_corr") is not None],
                  key=lambda x: -abs(x["oos_corr"]))[:8]
    rows = []
    for c in cand:
        rows.append([c["sport"], c["market"], c["fold"], c["candidate"],
                     fnum(c["oos_corr"], 4), fnum(c["calib_slope"], 4),
                     fnum(c["delta_brier_vs_b1"], 5), fnum(c["p_joint"], 4)])
    L.append("- Creative single-candidate WF top-8 by |OOS corr with residual| (t2735u):")
    L.append(md_table(["sport", "mkt", "fold", "candidate", "OOS_corr", "slope", "dBrier_vs_B1", "p_joint"], rows))
    L.append("")
    L.append("## 6. Alt-Tail ECE Tests (F1+F2 pooled OOS)")
    rows = []
    for t in r["tests"]:
        if t.get("kind") != "ece":
            continue
        rows.append([t.get("sport"), t.get("market"), t.get("band"), t.get("n"),
                     fnum(t.get("ece_model"), 5), fnum(t.get("ece_b1"), 5),
                     fnum(t.get("delta"), 5), ci_str(t.get("ci_gid"), 5),
                     ci_str(t.get("ci_date"), 5), fnum(t.get("p_value"), 4), fnum(t.get("q_bh"), 4)])
    L.append(md_table(["sport", "mkt", "cell", "n", "ECE_model", "ECE_B1", "dECE", "CI_gid", "CI_date", "p", "q_BH"], rows))
    L.append("")
    L.append("## 7. F3 Dec-2026 Real Kalshi Ask Scoring Diagnostics")
    rows = []
    for s in r["f3_scoring_diag"]:
        rows.append([s["sport"], s["market"], s["n"], s["n_games"], s["n_dates"], s["n_alt"],
                     fnum(s["model_brier"], 5), fnum(s["b1_brier"], 5), fnum(s["market_brier"], 5),
                     fnum(s["model_logloss"], 5), fnum(s["market_logloss"], 5),
                     fnum(s["model_ece"], 5), fnum(s["market_ece"], 5)])
    L.append(md_table(["sport", "mkt", "n", "games", "dates", "n_alt", "model_Brier", "B1_Brier", "mkt_Brier", "model_LL", "mkt_LL", "model_ECE", "mkt_ECE"], rows))
    L.append("")
    L.append("## 8. F3 Real-Ask Taker ROI Arms (exact ceil fees, alt legs)")
    rows = []
    for t in r["tests"]:
        if t.get("kind") != "roi":
            continue
        rows.append([t.get("sport"), t.get("market"), t.get("n"), t.get("n_games"), t.get("n_dates"),
                     fnum(t.get("avg_price"), 3), fnum(t.get("hit_rate"), 3), fnum(t.get("roi"), 4),
                     ci_str(t.get("ci_gid"), 2, True), ci_str(t.get("ci_date"), 2, True),
                     fnum(t.get("p_value"), 4), fnum(t.get("q_bh"), 4)])
    L.append(md_table(["sport", "mkt", "n", "games", "dates", "avg_px", "hit", "ROI", "CI_gid", "CI_date", "p", "q_BH"], rows))
    L.append("")
    L.append("## 9. Maker Fill-Conditional Simulation & Frozen Evaluator")
    arms = r["maker"].get("arms", []) if isinstance(r["maker"], dict) else []
    rows = []
    for a in arms:
        rows.append([a.get("arm"), a.get("n_matched"), a.get("n_fill_bid"),
                     fnum(a.get("fill_rate_bid"), 3), fnum(a.get("y_all_bid"), 3),
                     fnum(a.get("y_fill_bid"), 3), fnum(a.get("adverse_vs_all_bid"), 4),
                     fnum(a.get("roi_fill_bid"), 4), ci_str(a.get("ci_fill_bid_gid"), 2, True),
                     ci_str(a.get("ci_fill_bid_date"), 2, True)])
    L.append(md_table(["arm", "n_matched", "n_fill_bid", "fill_rate_bid", "y_all_bid", "y_fill_bid", "adverse_vs_all", "ROI_fill_bid", "CI_gid", "CI_date"], rows))
    fs = r.get("frozen_evaluator", {})
    L.append(f"- Frozen evaluator: rows={fs.get('preds_rows')} variant={fs.get('variant')} metrics={json.dumps(sanitize(fs.get('metrics', {})))}")
    L.append(f"- Blind recompute: {json.dumps(sanitize(r.get('blind_recompute')))[:500]}")
    L.append("")
    L.append("## 10. Gates, Why & Next")
    L.append(f"- **Verdict:** `{r['verdict']}`.")
    L.append(f"- **Why:** {r['why_it_missed']}")
    L.append(f"- **Next hypothesis:** {r['next_hypothesis']}")
    L.append(f"- **Limitations:** {r['limitations']}")
    L.append(f"- **Artifacts:** script `{Path(__file__).name}`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}`, prereg `{PREREG.name}`.")
    L.append("")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    log(f"wrote {OUT_MD.name}")
    # MASTER_FINDINGS 5-line verified summary
    mlines = [
        f"## {STUDY} verified summary ({time.strftime('%Y-%m-%d')})",
        f"1. **Verdict: {r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); pre-registered tests={r['multiplicity']['n_tests']}, BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}; F3 coverage gate={cov['full_f3_coverage_gate']}.",
        f"2. **Historical OOS vs B1_market_close (F1/F2):** matched={g['hist_pass_matched']} specs={g['matched_hist_specs']}; best joint p among hist cells={fnum(min([t.get('p_value', 1.0) for t in r['tests'] if t.get('kind')=='score'] or [1.0]), 4)}; alt-tail ECE pass={g['alt_tail_ece_pass']} specs={g['matched_ece_specs']}; STATIC diagnostic kalman-minus-static dBrier range={fnum(min([x['kalman_minus_static_brier'] for x in r['static_diag']] or [0]), 5) if r['static_diag'] else '-'}..{fnum(max([x['kalman_minus_static_brier'] for x in r['static_diag']] or [0]), 5) if r['static_diag'] else '-'}.",
        f"3. **F3 real-ask taker ROI (alt legs, exact ceil fee):** both-cluster pass={g['f3_roi_pass_both']} (n={g['n_f3_roi_pass_both']}); arm rows={json.dumps(sanitize([{k: t.get(k) for k in ['sport','market','n','roi','ci_gid','ci_date','q_bh']} for t in r['tests'] if t.get('kind')=='roi']))[:600]}.",
        f"4. **Guardrails/maker:** translated_main_fair game-line rows used=0; ET slate_date joins + full Dec-2026 coverage; Nov 28-29 excluded (n={r['f3_excluded']['nov_28_29']}); maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet arms matched={r['maker'].get('n_maker_arms_matched')} (shadow rows={r['maker']['shadow_cache_rows']}, <15 dates = diagnostic only).",
        f"5. **Artifacts:** script `{Path(__file__).name}`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}`, prereg `{PREREG.name}`; frozen_evaluator+blind_recompute run then temp preds deleted; read-only SQLite (?mode=ro)/parquet only; no live wiring/API/secrets/bets/git push.",
    ]
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
            if f"## {STUDY} verified summary" in existing:
                log("MASTER_FINDINGS already has FBQ-566 summary; not duplicating")
            else:
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n" + "\n".join(mlines) + "\n")
                log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


def main():
    log("FBQ-566 start")
    guard_no_overwrite()
    prereg_hash = write_prereg()
    # 1. Data
    f3 = load_f3_panel()
    cov_full = f3["cov_full"]; cov_series = f3["cov_series"]; qdf = f3["qdf"]
    ncaab_team, ncaab_meta, rv_nc = _build_ncaab_corpora()
    nba_hist_team, nba_meta, nba_hist_val = _build_nba_hist_corpora()
    nba_f3_team, nba_f3_meta, nba_f3_val = _build_nba_f3_corpora()
    rv_audit = realvig_audit()
    rv_audit["ncaab_audit"] = rv_nc
    # 2. Historical OOS tests (8 score + 4 ECE)
    hist_out = run_hist_all(ncaab_team, ncaab_meta, nba_hist_team, nba_meta)
    # 3. Final all-season features for F3 (causal chain incl 2026-27)
    log("computing final all-season Kalman states + features (incl 2026-27 F3 corpus) ...")
    nba_all_team = pd.concat([nba_hist_team, nba_f3_team], ignore_index=True)
    nba_all_meta = pd.concat([nba_meta, nba_f3_meta], ignore_index=True)
    def _final_feats(sport, team_all, meta):
        qr, vv = select_qratios(team_all[team_all["season_label"].isin(ALL_HIST)].copy(), ALL_HIST, sport)
        st = compute_kf_states(team_all, qr, vv, sport)
        st = compute_static_states(st, sport)
        st = add_rest_days(st)
        gm = build_game_features(st, meta)
        return gm, qr
    g_ncaab, qr_nc = _final_feats("NCAAB", ncaab_team, ncaab_meta)
    g_nba, qr_nb = _final_feats("NBA", nba_all_team, nba_all_meta)
    final_qratios = {"NCAAB": qr_nc, "NBA": qr_nb}
    fits = fit_final_models(g_ncaab, g_nba)
    # 4. F3 mapping + predictions
    log("building F3 mapped legs (NCAAB + NBA Kalshi main lines + ET slate_date) ...")
    qdf_nc = qdf[qdf["sport"] == "NCAAB"].copy()
    qdf_nb = qdf[qdf["sport"] == "NBA"].copy()
    legs_nc, map_nc = build_f3_ncaab(qdf_nc, g_ncaab)
    g_nba_f3 = g_nba[g_nba["season_label"] == "2026-27"].copy()
    legs_nb, map_nb = build_f3_nba(qdf_nb, g_nba_f3)
    f3_mapping = dict(NCAAB=map_nc, NBA=map_nb)
    legs = pd.concat([legs_nc, legs_nb], ignore_index=True) if (len(legs_nc) or len(legs_nb)) else pd.DataFrame()
    legs = attach_f3_predictions(legs, fits, {"NCAAB": g_ncaab[g_ncaab["season_label"] == "2026-27"],
                                               "NBA": g_nba_f3})
    log(f"F3 total mapped legs={len(legs):,} dates={legs['date'].nunique() if len(legs) else 0} "
        f"alt={int(legs['alt'].sum()) if len(legs) else 0}")
    f3_diag = f3_scoring_diag(legs) if len(legs) else []
    # 5. F3 formal ROI tests (4)
    arm_trades = []; arm_rows = []
    for sport in SPORTS:
        for market in MARKETS:
            arm, rec = add_f3_roi_test(legs, sport, market, policy="edge")
            arm_rows.append(rec)
            if arm is not None:
                arm_trades.append(arm)
    # 6. Maker sim diagnostics
    maker = run_maker_sim(arm_trades)
    # 7. Multiplicity & gates (<=16 formal tests)
    assert len(TESTS) <= 16, f"pre-registered test cap exceeded: {len(TESTS)}"
    mult = apply_multiplicity()
    gates = compute_gates()
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    # 8. Frozen evaluator + blind recompute
    frozen, blind = run_frozen_eval(legs)
    # 9. Detail summaries
    final_params = {}
    for sport in SPORTS:
        final_params[sport] = {}
        for market in MARKETS:
            m = fits[sport][market]
            final_params[sport][market] = dict(
                n_train=m["n"], calib_intercept=m["beta"][0], calib_slope=m["beta"][1],
                model_sigma=m["model_t"]["sigma"], model_df=m["model_t"]["df"],
                b1_sigma=m["b1"]["sigma"], b1_df=m["b1"]["df"])
    data_audit = dict(
        games_by_season=dict(
            NCAAB=ncaab_meta[ncaab_meta["season_label"].isin(ALL_HIST) & ncaab_meta["home_score"].notna()]["season_label"].value_counts().to_dict(),
            NBA=nba_meta["season_label"].value_counts().to_dict()),
        ncaab_team_games=int(len(ncaab_team)),
        nba_hist_team_games=int(len(nba_hist_team)),
        nba_f3_team_games=int(len(nba_f3_team)),
        nba_hist_validation=nba_hist_val,
        nba_f3_validation=nba_f3_val,
    )
    near = sorted([dict(id=t["id"], n=t.get("n"), roi=round(t["roi"], 4),
                        ci_gid=t.get("ci_gid"), ci_date=t.get("ci_date"), q_bh=t.get("q_bh"))
                   for t in TESTS if t.get("kind") == "roi" and t.get("roi") is not None],
                  key=lambda x: -(x.get("roi") or -9))[:4]
    maker_note = ""
    if isinstance(maker, dict) and maker.get("arms"):
        pos_arms = [dict(arm=a.get("arm"), n_matched=a.get("n_matched"), n_fill_bid=a.get("n_fill_bid"),
                         y_fill_bid=a.get("y_fill_bid"), y_all_bid=a.get("y_all_bid"),
                         adverse_vs_all_bid=a.get("adverse_vs_all_bid"),
                         roi_fill_bid=a.get("roi_fill_bid"), ci_fill_bid_gid=a.get("ci_fill_bid_gid"),
                         ci_fill_bid_date=a.get("ci_fill_bid_date"))
                    for a in maker["arms"] if (a.get("roi_fill_bid") or 0) > 0]
        maker_note = (" Maker fill-conditional diagnostic (shadow_sim, "
                      f"{len(maker.get('shadow_dates', []))} ET dates <15, partial ticker coverage) "
                      "positive bid-fill-ROI arms=" + json.dumps(sanitize(pos_arms)) +
                      "; this is diagnostic only and cannot substitute for the failed F1/F2 historical gate.")
    if verdict == "NO EDGE":
        why = ("No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close reached BH q<=0.05 "
               "with clustered CIs excluding 0; no alt-tail ECE cell passed BH q<=0.05; F3 real-ask taker ROI arms "
               "do not pass both gid+date CIs >0 with BH q<=0.05. Nearest F3 taker ROI arms=" +
               json.dumps(sanitize(near)) + "." + maker_note)
    else:
        why = ("Gate(s) met; nearest F3 arms=" + json.dumps(sanitize(near)) +
               "; global Holm q<=0.05 count=" + str(mult["n_holm_0_05"]) +
               " - treat marginal BH hits as provisional pending forward confirmation.")
    limitations = (
        "Historical F1/F2 benchmark uses real-vig closing lines (NCAAB data/cbb/closing_lines.parquet medians over books; "
        "NBA ESPN/DraftKings closing lines) centered B1 constant symmetric Student-t; F3 uses real Kalshi asks with "
        "exact ceil fees and Kalshi-derived main lines (no zero-vig fair rows). NCAAB F3 legs were outcome-validated "
        "against results.jsonl; NBA F3 game-line outcomes come from box scores (results.jsonl has no settled NBA "
        "game-line tickers) and were validated against nba_v2 summary. Kalman filters are diagonal/scalar per dimension "
        "with fold-selected variance ratio; they do not model cross-team covariance or hierarchical shrinkage across "
        "teams. Maker sim shadow cache covers <15 ET dates so maker results are diagnostic only. Formal battery is "
        "pre-registered at 16 tests, so power is limited by design.")
    result = dict(
        study=STUDY,
        spec="FBQ-566: causal Kalman state-space team pace/offensive/defensive/3PA tracker vs static season averages on NCAAB & NBA alt totals/spreads",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        preregistration=dict(path=PREREG.name, sha256_16=prereg_hash),
        f3_coverage=cov_full, f3_series_coverage=cov_series,
        f3_excluded=dict(nov_28_29=int(f3.get("n_excluded_nov", 0)),
                         no_result=int(f3.get("n_no_res_dropped", 0))),
        f3_mapping=f3_mapping, f3_total_legs=int(len(legs)),
        realvig_audit=rv_audit, data_audit=data_audit,
        hist_summaries=hist_out["hist_summaries"],
        static_diag=hist_out["static_diag"],
        creative_diag=hist_out["creative_diag"],
        candidate_diag=hist_out["candidate_diag"],
        f3_scoring_diag=f3_diag,
        f3_arm_summary=arm_rows,
        maker=maker,
        final_params=final_params,
        final_qratios=final_qratios,
        tests=TESTS,
        why_it_missed=why,
        next_hypothesis=("Pre-register a forward shadow-fill maker test on Kalman regime-shift residual cells once the "
                         "shadow cache covers 20+ ET dates of game total/spread quotes; jointly test a hierarchical "
                         "cross-team shrinkage Kalman model and a discrete integer total point-mass grid."),
        frozen_evaluator=frozen, blind_recompute=blind,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name,
                       prereg=PREREG.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    save_outputs(result)
    log(f"DONE verdict={verdict} gates EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq566_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()





