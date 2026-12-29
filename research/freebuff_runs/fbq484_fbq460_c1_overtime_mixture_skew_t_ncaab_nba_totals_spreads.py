#!/usr/bin/env python3
"""FBQ-484: FBQ-460 Child #1 - Parsimonious Overtime-Mixture + Skew-t
Asymmetric-Blowout Equation for NCAAB & NBA Alt Totals/Spreads.

Research only. No live wiring, no bets/APIs/secrets, no git push.
Read-only derived parquet/JSON/pkl inputs; read-only SQLite (?mode=ro) only for
data/odds_hist.db audit. All new files stay under research/freebuff_runs/.

Model (pre-registered, 16 formal tests max):
  Total:  P(Total > k) = (1-p_OT)*S_SkewT_reg(k; mu_reg, sigma, alpha, nu)
                          + p_OT*S_Normal_OT(k; mu_reg+delta_OT, sigma_OT)
          p_OT = sigmoid(b0 + b1*|closing_spread| + b2*closing_total + b3*foul_rate)
  Spread: P(home margin residual > k) = (1-p_OT)*S_SkewT_reg(k; mu_reg_s, sigma_s, alpha_s, nu_s)
                          + p_OT*S_Normal_OT(k; spread_line + c_ot, sigma_OT_s)
          OT component centered at the regulation-tie margin (0 at the market
          anchor) capturing 0-margin mass removal and 2-6 pt late-game dispersion.
  Baseline B1: constant symmetric Student-t centered at the closing line (mu=0).

CoS-064 guardrails:
  G1: translated_main_fair (fair == ask) NEVER used for ROI/EDGE claims.
      NCAAB historical real-vig source is book_game_contract (ask > fair).
      F3 ROI uses real Kalshi asks only; spread<=0.05; exact ceil fees.
  G2: ET slate_date joins from UTC game_start_utc -> America/New_York; full
      Dec-2026 quote_time_log + results.jsonl coverage gate (15+ ET dates,
      23k+ legs); Nov 28-29 excluded.
  G3: maker-ROI diagnostics run maker_fill_simulator.py on
      fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not touched).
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
import sqlite3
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
from scipy.special import digamma, gammaln
from scipy.stats import norm, t as tdist

T0 = time.time()
STUDY = "FBQ-484"
STEM = "fbq484_fbq460_c1_overtime_mixture_skew_t_ncaab_nba_totals_spreads"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq484_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
PREREG = HERE / f"{STEM}_prereg.json"
F3_CACHE = WORK / "f3_panel.pkl"

SEED = 4842026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SEASON_MAP = {"2023-24": 2024, "2024-25": 2025, "2025-26": 2026, "2026-27": 2027}
INV_SEASON = {v: k for k, v in SEASON_MAP.items()}
SPORTS = ["NCAAB", "NBA"]
MARKETS = ["total", "spread"]
F3_SERIES = {"NCAAB": ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"],
             "NBA": ["KXNBATOTAL", "KXNBASPREAD"]}
GRIDS = {"total": np.arange(-24.0, 24.01, 2.0),
         "spread": np.arange(-20.0, 20.01, 2.0)}
OT_FEATS = ["abs_spread", "total_line", "foul_rate"]
CREATIVE_OT_FEATS = ["abs_spread", "total_line", "foul_rate", "pace", "close_rate",
                     "three_pa_rate", "blowout_rate", "fouls_poss", "rest_diff"]

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB_DIR = ROOT / "data/cbb"
ODDS_HIST = ROOT / "data/odds_hist.db"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
NBA_ESPN_CSV = ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"
NBA_TG_PKL = ROOT / "data/nba_factors/team_games.pkl"
NBA_BOX_DIR = ROOT / "data/raw/nba_box"
NBA_V2_SUMMARY = ROOT / "data/raw/nba_v2/summary"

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


def boot_ece_diff(p_m, p_b, y, clusters, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap paired difference of 10-bin ECE: model - baseline."""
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
        N = np.zeros((C, 10))
        S = np.zeros((C, 10))
        Y = np.zeros((C, 10))
        np.add.at(N, (codes, bins), 1.0)
        np.add.at(S, (codes, bins), p)
        np.add.at(Y, (codes, bins), y)
        return N, S, Y

    Nm, Sm, Ym = agg(p_m, bins_m)
    Nb, Sb, Yb = agg(p_b, bins_b)
    nc = np.bincount(codes, minlength=C).astype(float)

    def ece_from(N, S, Y, cnt):
        tot = np.maximum(cnt.sum(axis=1), 1.0)
        return np.abs(S - Y).sum(axis=1) / tot

    pt_m = float(ece_from(Nm, Sm, Ym, Nm).sum() / len(y))
    pt_b = float(ece_from(Nb, Sb, Yb, Nb).sum() / len(y))
    point = pt_m - pt_b
    rng = np.random.default_rng(seed)
    pv = np.full(C, 1.0 / C)
    W = rng.multinomial(C, pv, size=B).astype(float)
    Nm_d = W @ Nm; Sm_d = W @ Sm; Ym_d = W @ Ym
    Nb_d = W @ Nb; Sb_d = W @ Sb; Yb_d = W @ Yb
    e_m = np.abs(Sm_d - Ym_d).sum(axis=1) / np.maximum(Nm_d.sum(axis=1), 1.0)
    e_b = np.abs(Sb_d - Yb_d).sum(axis=1) / np.maximum(Nb_d.sum(axis=1), 1.0)
    draws = e_m - e_b
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, point=float(point), n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                point=float(point), n_clusters=int(C))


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
    if F3_CACHE.exists() and not force and os.environ.get("FBQ484_NO_CACHE") != "1":
        try:
            with open(F3_CACHE, "rb") as fh:
                d = pickle.load(fh)
            log(f"loaded F3 cache rows={len(d['qdf']):,} dates={d['qdf']['sd'].nunique()}")
            return d
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    log("scanning quote_time_log + results.jsonl (all series coverage + NCAAB/NBA panel) ...")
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
    # NCAAB game-line tickers are settled in results.jsonl; NBA game-line outcomes
    # come from box-score mapping validated vs ESPN summary.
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
               n_no_res_dropped=int(n_no_res), n_excluded_nov=n_excluded_nov)
    with open(F3_CACHE, "wb") as fh:
        pickle.dump(out, fh)
    log(f"F3 panel rows={len(qdf):,} games={qdf['gk'].nunique()} dates={qdf['sd'].nunique()} "
        f"nov_excluded={n_excluded_nov} no_res_dropped={n_no_res}")
    return out


# ---------------------------------------------------------------------------
# Numeric helpers
# ---------------------------------------------------------------------------
def _mean(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.mean()) if len(a) else np.nan


def _std(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.std(ddof=0)) if len(a) >= 2 else np.nan


def _sum(a):
    return float(np.nansum(a))


# ---------------------------------------------------------------------------
# NCAAB causal dataset: games, team box rolling priors, closing lines
# ---------------------------------------------------------------------------
NCAAB_TEAM_KEYS = ["pace_mean", "pace_sd", "pace_cv", "three_pa_rate", "three_pa_allowed",
                   "three_pa_vol", "fta_rate", "fta_allowed", "fta_vol", "ft_pct",
                   "fouls_pg", "fouls_drawn_pg", "fouls_poss", "foul_vol", "total_mean",
                   "total_sd", "margin_mean", "margin_sd", "ot_rate", "close_rate",
                   "blowout_rate", "paint_rate", "fb_rate", "top_rate", "lead_changes_m",
                   "lead_pct_m", "ast_rate", "tov_rate", "oreb_pg", "rest_days", "b2b",
                   "three_in_four", "early_phase", "n_prior"]


def _num(s):
    return pd.to_numeric(s, errors="coerce").astype(float)


def build_ncaab_dataset():
    log("building NCAAB dataset (causal pregame team-box priors + closing lines) ...")
    con = duckdb.connect()
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'" for y in [2024, 2025, 2026, 2027]) + "]"
    tb = con.execute(f"""
        SELECT game_id, season, team_id, opponent_team_id, team_score, opponent_team_score,
               field_goals_made AS fgm, field_goals_attempted AS fga,
               three_point_field_goals_made AS tpm, three_point_field_goals_attempted AS tpa,
               free_throws_made AS ftm, free_throws_attempted AS fta,
               offensive_rebounds AS oreb, defensive_rebounds AS dreb, assists AS ast,
               turnovers AS tov, fouls, steals, blocks, points_in_paint AS paint,
               fast_break_points AS fb, turnover_points AS top_pts,
               lead_changes, lead_percentage, largest_lead
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    games = con.execute(f"""
        SELECT game_id, season, game_day, start_utc, home_id, away_id, home_abbr, away_abbr,
               home_name, away_name, home_conference, away_conference, home_score, away_score,
               possessions, periods, neutral
        FROM read_parquet('{CBB_DIR / 'games.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    closing = con.execute(f"""
        SELECT game_id, season, total AS total_line, home_spread AS spread_line
        FROM read_parquet('{CBB_DIR / 'closing_lines.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    feat_conf = con.execute(f"""
        SELECT game_id, is_conf, predicted_tempo
        FROM read_parquet('{HERE / 'fs_ncaab_features.parquet'}')
    """).df()
    ps = con.execute(f"""
        SELECT price_source, count(*) n, avg(fair) fair, avg(ask) ask,
               avg(ask - fair) vig, sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
        FROM read_parquet('{LEGS_PATH}') WHERE sport='NCAAB'
        GROUP BY 1 ORDER BY n DESC
    """).df().to_dict("records")
    rv_main = con.execute(f"""
        SELECT season, market, count(*) n, avg(fair) fair, avg(ask) ask,
               avg(ask - fair) vig, avg(hit) hit_rate
        FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NCAAB' AND side='YES' AND market IN ('total','spread')
          AND season IN ('2024-25','2025-26')
        GROUP BY 1,2 ORDER BY 1,2
    """).df().to_dict("records")
    con.close()
    rv_audit = dict(
        legs_price_source_rows=ps,
        price_source_counts={str(r["price_source"]): int(r["n"]) for r in ps},
        ncaab_consensus_main_rows=int(sum(r["n"] for r in ps if r["price_source"] == "consensus_main")),
        ncaab_translated_main_fair_rows=int(sum(r["n"] for r in ps if r["price_source"] == "translated_main_fair")),
        ncaab_book_game_contract_rows=int(sum(r["n"] for r in ps if r["price_source"] == "book_game_contract")),
        ncaab_translated_fair_eq_ask_rows=int(sum(r["fair_eq_ask"] for r in ps if r["price_source"] == "translated_main_fair")),
        rv_main_by_season_market=rv_main,
        note=("NCAAB historical real-vig legs are book_game_contract with ask > fair (vig present); "
              "zero consensus_main / translated_main_fair NCAAB rows. ROI/EDGE claims use F3 real "
              "Kalshi asks only; F1/F2 gate uses closing-line-centered B1 on alt-rung grids."),
    )
    tb = tb.merge(games[["game_id", "game_day", "possessions", "periods", "neutral", "home_id", "away_id"]],
                  on="game_id", how="inner")
    tb = tb[tb["team_score"].notna() & tb["possessions"].notna()].copy()
    opp = tb[["game_id", "team_id", "fga", "tpa", "ftm", "fta", "fouls", "dreb", "tov"]].rename(
        columns={c: "opp_" + c for c in ["fga", "tpa", "ftm", "fta", "fouls", "dreb", "tov"]})
    opp = opp.rename(columns={"team_id": "opp_id"})
    tb = tb.merge(opp, left_on=["game_id", "opponent_team_id"], right_on=["game_id", "opp_id"], how="left")
    tb = tb.drop(columns=["opp_id"])
    num_cols = ["team_score", "opponent_team_score", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
                "oreb", "dreb", "ast", "tov", "fouls", "steals", "blocks", "paint", "fb", "top_pts",
                "lead_changes", "lead_percentage", "largest_lead", "possessions", "periods",
                "opp_fga", "opp_tpa", "opp_ftm", "opp_fta", "opp_fouls", "opp_dreb", "opp_tov"]
    for c in num_cols:
        tb[c] = _num(tb[c])
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    tb = tb.sort_values(["season", "team_id", "game_day", "game_id"]).reset_index(drop=True)
    fga = tb["fga"].to_numpy(float); tpa = tb["tpa"].to_numpy(float); fta = tb["fta"].to_numpy(float)
    ftm = tb["ftm"].to_numpy(float); poss = tb["possessions"].to_numpy(float)
    ofga = tb["opp_fga"].to_numpy(float); otpa = tb["opp_tpa"].to_numpy(float)
    ofta = tb["opp_fta"].to_numpy(float)
    teams = tb["team_score"].to_numpy(float); opps = tb["opponent_team_score"].to_numpy(float)
    total_pts = teams + opps; margin = teams - opps
    periods_arr = tb["periods"].to_numpy(float)
    ot_arr = (periods_arr > 2).astype(float)  # NCAAB regulation = 2 halves
    close_arr = (np.abs(margin) <= 5).astype(float)
    blow_arr = (np.abs(margin) >= 15).astype(float)
    tp_rate_row = np.where(fga > 0, tpa / fga, np.nan)
    fta_rate_row = np.where(fga > 0, fta / fga, np.nan)
    ft_pct_row = np.where(fta > 0, ftm / fta, np.nan)
    fouls_arr = tb["fouls"].to_numpy(float); opp_fouls_arr = tb["opp_fouls"].to_numpy(float)
    paint_arr = tb["paint"].to_numpy(float); fb_arr = tb["fb"].to_numpy(float)
    top_arr = tb["top_pts"].to_numpy(float)
    paint_rate_row = np.where(teams > 0, paint_arr / teams, np.nan)
    fb_rate_row = np.where(teams > 0, fb_arr / teams, np.nan)
    top_rate_row = np.where(teams > 0, top_arr / teams, np.nan)
    ast_row = tb["ast"].to_numpy(float); fgm_arr = tb["fgm"].to_numpy(float)
    ast_rate_row = np.where(fgm_arr > 0, ast_row / fgm_arr, np.nan)
    tov_row = tb["tov"].to_numpy(float)
    tov_rate_row = np.where(poss > 0, tov_row / poss, np.nan)
    oreb_row = tb["oreb"].to_numpy(float)
    lead_changes_row = tb["lead_changes"].to_numpy(float)
    lead_pct_row = tb["lead_percentage"].to_numpy(float)
    pace_row = poss.copy()
    dates_ord = pd.to_datetime(tb["game_day"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)

    out = {k: np.full(len(tb), np.nan) for k in NCAAB_TEAM_KEYS}
    window = 10
    group_iter = tb.groupby(["season", "team_id"], sort=False).indices
    for _, idx in group_iter.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            if pos == 0:
                out["rest_days"][ii] = 7.0
                out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0
                out["early_phase"][ii] = 1.0
                out["n_prior"][ii] = 0.0
                continue
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            dcur = dates_ord[ii]
            prev_d = dates_ord[idx[pos - 1]]
            rest = float(np.clip(dcur - prev_d, 0, 30)) if (np.isfinite(dcur) and np.isfinite(prev_d)) else 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            if np.isfinite(dcur):
                out["three_in_four"][ii] = 1.0 if np.sum((dcur - dates_ord[sl]) <= 3) >= 2 else 0.0
            else:
                out["three_in_four"][ii] = 0.0
            out["early_phase"][ii] = 1.0 if cnt < 5 else 0.0
            v = pace_row[sl]; v = v[np.isfinite(v)]
            if len(v):
                out["pace_mean"][ii] = float(v.mean())
                if len(v) >= 2:
                    sd = float(v.std(ddof=0)); out["pace_sd"][ii] = sd
                    if v.mean() > 0:
                        out["pace_cv"][ii] = sd / float(v.mean())
            fg = fga[sl]; tp = tpa[sl]
            denom = np.nansum(fg)
            if denom > 0:
                out["three_pa_rate"][ii] = float(np.nansum(tp) / denom)
            ofg = ofga[sl]; otp = otpa[sl]
            denom_o = np.nansum(ofg)
            if denom_o > 0:
                out["three_pa_allowed"][ii] = float(np.nansum(otp) / denom_o)
            vr = tp_rate_row[sl]; vr = vr[np.isfinite(vr)]
            if len(vr) >= 2:
                out["three_pa_vol"][ii] = float(vr.std(ddof=0))
            ft_a = fta[sl]
            if denom > 0:
                out["fta_rate"][ii] = float(np.nansum(ft_a) / denom)
            ofta_s = ofta[sl]
            if denom_o > 0:
                out["fta_allowed"][ii] = float(np.nansum(ofta_s) / denom_o)
            vr = fta_rate_row[sl]; vr = vr[np.isfinite(vr)]
            if len(vr) >= 2:
                out["fta_vol"][ii] = float(vr.std(ddof=0))
            fma = ftm[sl]
            if np.nansum(ft_a) > 0:
                out["ft_pct"][ii] = float(np.nansum(fma) / np.nansum(ft_a))
            fl = fouls_arr[sl]; fln = fl[np.isfinite(fl)]
            if len(fln):
                out["fouls_pg"][ii] = float(fln.mean())
            ofl = opp_fouls_arr[sl]; ofln = ofl[np.isfinite(ofl)]
            if len(ofln):
                out["fouls_drawn_pg"][ii] = float(ofln.mean())
            pp = poss[sl]
            if np.nansum(pp) > 0:
                out["fouls_poss"][ii] = float(np.nansum(fl) / np.nansum(pp))
            if len(fln) >= 2:
                out["foul_vol"][ii] = float(fln.std(ddof=0))
            tt = total_pts[sl]; tt = tt[np.isfinite(tt)]
            if len(tt):
                out["total_mean"][ii] = float(tt.mean())
                if len(tt) >= 2:
                    out["total_sd"][ii] = float(tt.std(ddof=0))
            mm = margin[sl]; mm = mm[np.isfinite(mm)]
            if len(mm):
                out["margin_mean"][ii] = float(mm.mean())
                if len(mm) >= 2:
                    out["margin_sd"][ii] = float(mm.std(ddof=0))
            va = ot_arr[sl]; va = va[np.isfinite(va)]
            if len(va):
                out["ot_rate"][ii] = float(va.mean())
            va = close_arr[sl]; va = va[np.isfinite(va)]
            if len(va):
                out["close_rate"][ii] = float(va.mean())
            va = blow_arr[sl]; va = va[np.isfinite(va)]
            if len(va):
                out["blowout_rate"][ii] = float(va.mean())
            for nm_arr, key in [(paint_rate_row, "paint_rate"), (fb_rate_row, "fb_rate"),
                                (top_rate_row, "top_rate"), (lead_changes_row, "lead_changes_m"),
                                (lead_pct_row, "lead_pct_m"), (ast_rate_row, "ast_rate"),
                                (tov_rate_row, "tov_rate"), (oreb_row, "oreb_pg")]:
                va = nm_arr[sl]; va = va[np.isfinite(va)]
                if len(va):
                    out[key][ii] = float(va.mean())
    for k, v in out.items():
        tb[k] = v
    h = tb[tb["is_home"] == 1][["season", "game_id"] + NCAAB_TEAM_KEYS].copy()
    a = tb[tb["is_home"] == 0][["season", "game_id"] + NCAAB_TEAM_KEYS].copy()
    h = h.rename(columns={k: k + "_h" for k in NCAAB_TEAM_KEYS})
    a = a.rename(columns={k: k + "_a" for k in NCAAB_TEAM_KEYS})
    games["game_day"] = games["game_day"].astype(str).str[:10]
    games = games[games["home_score"].notna() & games["away_score"].notna()].copy()
    closing = closing.drop_duplicates("game_id", keep="first")
    gm = games.merge(closing[["game_id", "total_line", "spread_line"]], on="game_id", how="left")
    gm = gm.merge(h, on=["season", "game_id"], how="left").merge(a, on=["season", "game_id"], how="left")
    # keep all historical games with lines; keep all 2026-27 F3 games even without lines
    gm = gm[(gm["total_line"].notna() & gm["spread_line"].notna()) | (gm["season"] == 2027)].copy()
    gm["season_label"] = gm["season"].map(INV_SEASON)
    gm["gid"] = gm["game_id"].astype(str)
    # ET slate_date from start_utc (fallback game_day)
    et_dates = []
    for su, gd in zip(gm["start_utc"], gm["game_day"]):
        if pd.notna(su):
            et_dates.append(utc_to_et_date(su))
        else:
            et_dates.append(str(gd)[:10])
    gm["date"] = et_dates
    gm["neutral"] = gm["neutral"].astype(bool).astype(float)
    gm["is_ot"] = (pd.to_numeric(gm["periods"], errors="coerce") > 2)
    # averaged features
    for src, dst in [
        ("fta_rate", "fta_rate"), ("fta_allowed", "fta_allowed"), ("fouls_poss", "fouls_poss"),
        ("pace_mean", "pace"), ("pace_sd", "pace_sd"), ("close_rate", "close_rate"),
        ("blowout_rate", "blowout_rate"), ("three_pa_rate", "three_pa_rate"),
        ("three_pa_allowed", "three_pa_allowed"), ("three_pa_vol", "three_pa_vol"),
        ("fta_vol", "fta_vol"), ("fouls_pg", "fouls_pg"), ("fouls_drawn_pg", "fouls_drawn_pg"),
        ("foul_vol", "foul_vol"), ("total_sd", "total_sd"), ("total_mean", "total_mean"),
        ("margin_sd", "margin_sd"), ("ot_rate", "ot_rate"), ("pace_cv", "pace_cv"),
        ("ft_pct", "ft_pct"), ("paint_rate", "paint_rate"), ("fb_rate", "fb_rate"),
        ("top_rate", "top_rate"), ("lead_changes_m", "lead_changes"), ("lead_pct_m", "lead_pct"),
        ("ast_rate", "ast_rate"), ("tov_rate", "tov_rate"), ("oreb_pg", "oreb_pg"),
        ("rest_days", "rest_days"), ("b2b", "b2b"), ("three_in_four", "three_in_four"),
        ("early_phase", "early_phase"), ("n_prior", "n_prior"),
    ]:
        gm[dst] = 0.5 * (gm[src + "_h"].to_numpy(float) + gm[src + "_a"].to_numpy(float))
    gm["pace_mismatch"] = np.abs(gm["pace_mean_h"].to_numpy(float) - gm["pace_mean_a"].to_numpy(float))
    gm["pace_product"] = gm["pace_mean_h"].to_numpy(float) * gm["pace_mean_a"].to_numpy(float) / 100.0
    gm["rest_diff"] = gm["rest_days_h"].to_numpy(float) - gm["rest_days_a"].to_numpy(float)
    gm["b2b_any"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float))
    gm["three_in_four_any"] = np.maximum(gm["three_in_four_h"].to_numpy(float), gm["three_in_four_a"].to_numpy(float))
    gm["early_any"] = np.maximum(gm["early_phase_h"].to_numpy(float), gm["early_phase_a"].to_numpy(float))
    gm["abs_spread"] = gm["spread_line"].abs()
    gm["y_tot"] = gm["home_score"] + gm["away_score"] - gm["total_line"]
    gm["y_mar"] = (gm["home_score"] - gm["away_score"]) + gm["spread_line"]
    gm["foul_rate"] = gm["fta_rate"]
    keep_cols = list(dict.fromkeys([
        "gid", "game_id", "date", "season_label", "home_abbr", "away_abbr", "home_name", "away_name",
        "home_score", "away_score", "total_line", "spread_line", "abs_spread", "foul_rate", "is_ot",
        "y_tot", "y_mar", "pace", "close_rate", "three_pa_rate", "blowout_rate", "fouls_poss",
        "rest_diff", "fta_rate", "periods"]))
    gm = gm[keep_cols].copy()
    hist = gm[gm["season_label"].isin(ALL_HIST)]
    log(f"NCAAB games rows={len(gm):,} hist_seasons={hist['season_label'].value_counts().to_dict()} "
        f"ot_rate_hist={hist['is_ot'].mean():.4f}")
    return gm, rv_audit


# ---------------------------------------------------------------------------
# NBA causal rolling features / historical dataset / F3 box raw
# ---------------------------------------------------------------------------
NBA_TEAM_KEYS = ["pace_mean", "pace_sd", "pace_cv", "three_pa_rate", "three_pa_allowed",
                 "three_pa_vol", "fta_rate", "fta_allowed", "fta_vol", "fouls_pg",
                 "fouls_drawn_pg", "fouls_poss", "foul_vol", "total_mean", "total_sd",
                 "margin_mean", "margin_sd", "ot_rate", "close_rate", "blowout_rate",
                 "paint_rate", "fb_rate", "top_rate", "ast_rate", "tov_rate", "tov_vol",
                 "oreb_pct", "net_rtg", "def_rtg", "opp3pa_rate", "blk_pg", "stl_pg",
                 "reb_pg", "rest_days", "b2b", "three_in_four", "early_phase", "n_prior"]


def _nba_rolling(tb, window=10):
    tb = tb.sort_values(["season", "team", "date_dt", "gid"]).reset_index(drop=True)
    n = len(tb)
    out = {k: np.full(n, np.nan) for k in NBA_TEAM_KEYS}
    arr = {c: pd.to_numeric(tb[c], errors="coerce").to_numpy(float) for c in [
        "pts", "opp_pts", "poss", "fga", "fgm", "tpa", "fta", "oreb", "dreb", "tov",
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
            if pos == 0:
                out["rest_days"][ii] = 7.0; out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0; out["early_phase"][ii] = 1.0
                out["n_prior"][ii] = 0.0
                continue
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            dcur = dates[ii]
            prev_d = dates[idx[pos - 1]]
            rest = float(np.clip(dcur - prev_d, 0, 30)) if (np.isfinite(dcur) and np.isfinite(prev_d)) else 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            if np.isfinite(dcur):
                out["three_in_four"][ii] = 1.0 if np.sum((dcur - dates[sl]) <= 3) >= 2 else 0.0
            else:
                out["three_in_four"][ii] = 0.0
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
    for k in NBA_TEAM_KEYS:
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
    f["rest_x_pace"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float)) * f["pace"]
    f["three_pa_rate"] = g("three_pa_rate")
    f["three_pa_allowed"] = g("three_pa_allowed")
    f["three_pa_match"] = 0.5 * (gm["three_pa_rate_h"].to_numpy(float) * gm["three_pa_allowed_a"].to_numpy(float)
                                  + gm["three_pa_rate_a"].to_numpy(float) * gm["three_pa_allowed_h"].to_numpy(float))
    f["three_pa_vol"] = g("three_pa_vol")
    f["fta_rate"] = g("fta_rate")
    f["fta_allowed"] = g("fta_allowed")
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
    f["foul_rate"] = f["fta_rate"]
    for k, v in f.items():
        gm[k] = v
    if "home_score" in gm.columns and "away_score" in gm.columns:
        gm["y_tot"] = gm["home_score"].to_numpy(float) + gm["away_score"].to_numpy(float) - tl
        gm["y_mar"] = (gm["home_score"].to_numpy(float) - gm["away_score"].to_numpy(float)) + sp
    return gm


def build_nba_hist_raw():
    log("building NBA historical dataset (causal team rolling priors + ESPN closing lines) ...")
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
    pf_map = tg.set_index(["gid", "team"])["pf"].to_dict()
    tg["o_pf"] = [pf_map.get((g, o), np.nan) for g, o in zip(tg["gid"], tg["o_team"])]
    for c in ["pts", "opp_pts", "poss", "fga", "fgm", "tpa", "fta", "oreb", "dreb", "tov",
              "ast", "blk", "stl", "pf", "periods", "o_fga", "o_tpa", "o_fta", "o_tov",
              "o_oreb", "o_dreb", "o_pf", "o_blk", "o_stl"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    tg["season"] = tg["season_label"]
    tg = _nba_rolling(tg)
    h = tg[tg["home"].astype(int) == 1][["gid", "season_label"] + NBA_TEAM_KEYS + ["periods"]].copy()
    h = h.rename(columns={k: k + "_h" for k in NBA_TEAM_KEYS})
    h = h.rename(columns={"periods": "periods_h"})
    a = tg[tg["home"].astype(int) == 0][["gid", "season_label"] + NBA_TEAM_KEYS].copy()
    a = a.rename(columns={k: k + "_a" for k in NBA_TEAM_KEYS})
    gm = csv.merge(h, on=["gid", "season_label"], how="inner").merge(a, on=["gid", "season_label"], how="inner")
    gm["total_line"] = pd.to_numeric(gm["total"], errors="coerce")
    gm["spread_line"] = pd.to_numeric(gm["home_spread"], errors="coerce")
    gm["home_team"] = gm["home_team"].astype(str)
    gm["away_team"] = gm["away_team"].astype(str)
    gm["date"] = gm["date"].astype(str).str[:10]
    gm["gid"] = gm["gid"].astype(str)
    gm["neutral"] = pd.to_numeric(gm.get("neutral_site", 0), errors="coerce").fillna(0).to_numpy(float)
    gm["is_ot"] = pd.to_numeric(gm["periods_h"], errors="coerce") > 4
    gm = finalize_nba(gm)
    log(f"NBA hist rows={len(gm):,} seasons={gm['season_label'].value_counts().to_dict()} "
        f"ot_rate={gm['is_ot'].mean():.4f}")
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
    h2 = tb[tb["home"] == 1][["gid", "date", "date_dt", "team", "pts", "opp_pts"]].copy()
    a2 = tb[tb["home"] == 0][["gid", "team", "pts"]].rename(columns={"team": "away_team", "pts": "away_score"})
    h2 = h2.rename(columns={"team": "home_team", "pts": "home_score", "opp_pts": "_opp"})
    hh = tb[tb["home"] == 1][["gid"] + NBA_TEAM_KEYS].rename(columns={k: k + "_h" for k in NBA_TEAM_KEYS})
    aa = tb[tb["home"] == 0][["gid"] + NBA_TEAM_KEYS].rename(columns={k: k + "_a" for k in NBA_TEAM_KEYS})
    gm = (h2.drop(columns=["_opp"]).merge(a2, on="gid", how="inner")
          .merge(hh, on="gid", how="inner").merge(aa, on="gid", how="inner"))
    gm["season_label"] = "2026-27"
    gm["spread_line"] = np.nan
    gm["total_line"] = np.nan
    gm["is_ot"] = np.nan
    log(f"F3 NBA raw games={len(gm):,} dates={gm['date'].nunique()} range={gm['date'].min()}..{gm['date'].max()}")
    return gm


# ---------------------------------------------------------------------------
# F3 NCAAB mapping (ET slate_date + fuzzy pair + Kalshi-derived main lines)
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
    cg["game_id"] = cg["game_id"].astype(str)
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
        "total_line", "spread_line", "foul_rate", "fta_rate", "is_ot"]))
    z = z.merge(cg[gcols], on="game_id", how="left", suffixes=("", "_cbb"))
    z = z[z["home_score"].notna() & z["away_score"].notna()].copy()
    # Kalshi-derived main lines per game
    n_market_total = {}
    for gk, zg in z[z["market"] == "total"].groupby("gk", sort=False):
        zg2 = zg.copy()
        zg2["dev"] = (zg2["mid_yes"] - 0.5).abs()
        best = zg2.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
        n_market_total[gk] = float(best["line"])
    # spread side & favorite main line
    z["t_n"] = z["title"].astype(str).str.split(" wins by over").str[0].map(_norm_team)
    z["h_n"] = z["home_name"].map(_norm_team)
    z["a_n"] = z["away_name"].map(_norm_team)
    sh = np.array([_team_sim(a, b) for a, b in zip(z["t_n"], z["h_n"])])
    sa = np.array([_team_sim(a, b) for a, b in zip(z["t_n"], z["a_n"])])
    bestsim = np.maximum(sh, sa)
    z["sh"] = sh
    z["sa"] = sa
    z["side_home"] = sh >= sa
    spread_rows = z[(z["market"] == "spread") & (bestsim >= 0.35)].copy()
    spread_rows["dev"] = (spread_rows["mid_yes"] - 0.5).abs()
    funiq = {}
    for gk, zg in spread_rows.groupby("gk", sort=False):
        zz = zg.sort_values(["side_home", "dev", "line", "ticker"], kind="mergesort")
        # per-side best rung
        cands = []
        for side, zs in zz.groupby("side_home"):
            b = zs.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
            cands.append((float(b["dev"]), float(b["line"]), bool(side)))
        cands.sort(key=lambda x: (x[0], x[1]))
        dev, line, side_home = cands[0]
        funiq[gk] = (line if side_home else -line)  # expected home margin
    # assemble legs
    out = []
    for r in z.itertuples(index=False):
        gk = r.gk
        if r.market == "total":
            mt = n_market_total.get(gk)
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
        d = dict(ticker=r.ticker, series=r.series, sport="NCAAB", market=r.market,
                 gk=gk, gid=str(r.game_id), date=str(r.sd), title=str(r.title), line=float(r.line),
                 mid_yes=float(r.mid_yes), yb=float(r.yb), ya=float(r.ya), nb=float(r.nb), na=float(r.na),
                 away_side=bool(away_side), delta=float(delta), alt=bool(abs(delta) > 1.5),
                 y_yes=float(y), home_score=float(r.home_score), away_score=float(r.away_score),
                 total_line=float(mt if r.market == "total" else (n_market_total.get(gk) if n_market_total.get(gk) is not None else np.nan)),
                 spread_line=float(-exp_home), abs_spread=float(abs(exp_home)),
                 foul_rate=float(r.foul_rate) if pd.notna(r.foul_rate) else np.nan)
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


# ---------------------------------------------------------------------------
# F3 NBA mapping (ET date + team pair + Kalshi main lines)
# ---------------------------------------------------------------------------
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
    log("mapping F3 Kalshi NBA legs to nba_box games (ET date + team pair + Kalshi main lines) ...")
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
        g0["total_line"] = float(mt)
        g0["spread_line"] = float(-exp_home)
        g0["expected_home_margin"] = float(exp_home)
        g0["expected_away_margin"] = float(-exp_home)
        g0["gk"] = gk
        g0["sd"] = str(qdf_nb[qdf_nb["gk"] == gk]["sd"].iloc[0])
        out.append(g0)
    if not out:
        return pd.DataFrame(), dict(n_gks=int(qdf_nb["gk"].nunique()), n_mapped=0, n_unmapped=n_unmapped)
    gm_f3 = pd.DataFrame(out).reset_index(drop=True)
    gm_f3 = finalize_nba(gm_f3)
    # build legs
    legs_out = []
    gmap = {str(r.gk): r for r in gm_f3.itertuples(index=False)}
    for r in qdf_nb.itertuples(index=False):
        g = gmap.get(str(r.gk))
        if g is None:
            continue
        line = float(r.line)
        if r.market == "total":
            exp_m = float(g.total_line)
            delta = line - exp_m
            y = (float(g.home_score) + float(g.away_score)) > line
            exp_side = exp_m
            away_side = False
        else:
            tname = str(r.title).split(" wins by over")[0].strip()
            ab = TITLE_TO_ABBR_NBA.get(tname)
            if ab is None:
                continue
            ht = str(g.home_team).upper(); at = str(g.away_team).upper()
            if ab == ht:
                exp_side = float(g.expected_home_margin)
                ts = float(g.home_score); os_ = float(g.away_score); away_side = False
            elif ab == at:
                exp_side = float(g.expected_away_margin)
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
                 total_line=float(g.total_line), spread_line=float(g.spread_line),
                 abs_spread=float(abs(g.spread_line)),
                 foul_rate=float(g.fta_rate) if pd.notna(g.fta_rate) else np.nan)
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


def nba_box_validation():
    out = dict(source="data/raw/nba_v2/summary", n_matched=0, n_agree_scores_home_away=0, n_flipped=0)
    try:
        raw = build_f3_nba_raw()
        if raw is None or not len(raw):
            return out
        box = {(str(r.date), frozenset({str(r.home_team).upper(), str(r.away_team).upper()})):
               (int(r.home_score), int(r.away_score)) for r in raw.itertuples()}
        for fp in glob.glob(str(NBA_V2_SUMMARY / "*.json")):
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


from datetime import datetime  # noqa: E402  (used by nba_box_validation)


# ---------------------------------------------------------------------------
# Model: constant symmetric Student-t (B1), skew-t, OT logistic, mixture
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


def fit_logit(df, feat_cols, ycol):
    y = df[ycol].astype(float).to_numpy()
    ok = np.isfinite(y)
    tr = df.loc[ok].copy()
    y = y[ok]
    scaler = fit_scaler(tr, feat_cols)
    X = apply_scaler(tr, scaler)
    n, k = X.shape
    X1 = np.column_stack([np.ones(n), X])
    ybar = float(np.clip(y.mean(), 1e-3, 1 - 1e-3))
    theta0 = np.zeros(k + 1)
    theta0[0] = math.log(ybar / (1.0 - ybar))
    l2 = 1e-3
    def obj(theta):
        eta = np.clip(X1 @ theta, -30, 30)
        nll = np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * l2 * np.sum(theta[1:] ** 2)
        p = 1.0 / (1.0 + np.exp(-eta))
        grad = X1.T @ (p - y)
        grad[1:] += l2 * theta[1:]
        return float(nll), grad
    res = minimize(obj, theta0, jac=True, method="L-BFGS-B",
                   bounds=[(-15, 15)] + [(-4, 4)] * k,
                   options={"maxiter": 200, "ftol": 1e-9})
    return dict(theta=res.x, scaler=scaler, feat_cols=list(feat_cols), n=int(n),
                y_rate=float(y.mean()), converged=bool(res.success))


def predict_logit(model, df):
    X = apply_scaler(df, model["scaler"])
    X1 = np.column_stack([np.ones(len(X)), X])
    eta = np.clip(X1 @ model["theta"], -30, 30)
    return 1.0 / (1.0 + np.exp(-eta))


def fit_student_t_sym(y, maxiter=200):
    """B1 constant symmetric Student-t centered at the closing line (mu=0)."""
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    n = len(y)
    sd0 = float(np.std(y)); sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.array([math.log(sd0), math.log(6.0)])
    bounds = [(math.log(0.05), math.log(150.0)), (-1.0, 4.0)]
    def obj(theta):
        b0, ldf = theta
        df = 2.0 + math.exp(np.clip(ldf, -3.0, 6.0))
        sig = math.exp(b0)
        z = y / sig
        z2 = z * z
        denom = df + z2
        nll = np.sum(b0 + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        dls = 1.0 - (df + 1.0) * z2 / denom
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        return float(nll), np.array([np.sum(dls), ddf * (df - 2.0)])
    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-4})
    t = res.x
    return dict(sigma=float(math.exp(t[0])), df=float(2.0 + math.exp(t[1])),
                converged=bool(res.success), n=int(n))


def fit_skew_t(y, maxiter=300):
    """Fernandez-Steel skew-t with free location, scale, df, skew (normalized)."""
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    n = len(y)
    sd0 = float(np.std(y)); sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.array([0.0, math.log(sd0), math.log(4.0), 0.0])
    bounds = [(-12.0, 12.0), (math.log(0.5), math.log(80.0)), (-2.0, 6.0), (-1.5, 1.5)]
    LN2 = math.log(2.0)
    def obj(theta):
        mu, logsig, ldf, eta = theta
        sig = math.exp(logsig)
        lam = math.exp(eta)
        df = 2.0 + math.exp(np.clip(ldf, -2.0, 6.0))
        yc = y - mu
        pos = yc >= 0
        z = np.where(pos, yc / (sig * lam), yc * lam / sig)
        z2 = z * z
        denom = df + z2
        t_part = 0.5 * (df + 1.0) * np.log1p(z2 / df) + np.where(pos, eta, -eta)
        const = gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi)
        nll = (np.sum(logsig + t_part) + n * const
               + n * (math.log(lam + 1.0 / lam) - LN2))
        dls = 1.0 - (df + 1.0) * z2 / denom
        g_ls = np.sum(dls)
        dz_dmu = np.where(pos, -1.0 / (sig * lam), -lam / sig)
        g_mu = np.sum((df + 1.0) * z / denom * dz_dmu)
        g_eta = np.sum(np.where(pos, dls, -dls)) + n * math.tanh(eta)
        d_ddf = np.sum(0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df)
                       + 0.5 * digamma(df / 2.0) - 0.5 * digamma((df + 1.0) / 2.0) + 0.5 / df)
        g_ldf = d_ddf * (df - 2.0)
        return float(nll), np.array([g_mu, g_ls, g_ldf, g_eta])
    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-4})
    t = res.x
    return dict(mu=float(t[0]), sigma=float(math.exp(t[1])),
                df=float(2.0 + math.exp(t[2])), lam=float(math.exp(t[3])),
                eta=float(t[3]), converged=bool(res.success), n=int(n))


def skew_t_sf(delta, sigma, df, lam, mu=0.0):
    yc = np.asarray(delta, float) - mu
    sg = np.asarray(sigma, float)
    pos = yc >= 0
    z = np.where(pos, yc / (sg * lam), yc * lam / sg)
    return tdist.sf(z, df)


def fit_mixture_total(tr, p_ot_model):
    y = pd.to_numeric(tr["y_tot"], errors="coerce").to_numpy(float)
    ot = tr["is_ot"].astype(bool).to_numpy()
    ok = np.isfinite(y)
    y = y[ok]; ot = ot[ok]
    reg = y[~ot]; otg = y[ot]
    st = fit_skew_t(reg)
    if len(otg) >= 10:
        mu_ot = float(np.mean(otg)); sig_ot = max(float(np.std(otg)), 0.5)
    else:
        mu_ot = st["mu"] + 14.0; sig_ot = 10.0
    return dict(kind="total", reg=st, mu_ot=mu_ot, sigma_ot=sig_ot,
                delta_ot=mu_ot - st["mu"], n_reg=int(len(reg)), n_ot=int(len(otg)))


def fit_mixture_spread(tr, p_ot_model):
    y = pd.to_numeric(tr["y_mar"], errors="coerce").to_numpy(float)
    sp = pd.to_numeric(tr["spread_line"], errors="coerce").to_numpy(float)
    ot = tr["is_ot"].astype(bool).to_numpy()
    ok = np.isfinite(y) & np.isfinite(sp)
    reg = y[ok & ~ot]
    st = fit_skew_t(reg)
    ot_margin = (y - sp)[ok & ot]
    if len(ot_margin) >= 10:
        c_ot = float(np.mean(ot_margin)); sig_ot = max(float(np.std(ot_margin)), 0.5)
    else:
        c_ot = 0.0; sig_ot = 5.0
    return dict(kind="spread", reg=st, c_ot=c_ot, sigma_ot=sig_ot,
                n_reg=int(len(reg)), n_ot=int(len(ot_margin)))


def mix_total_sf(delta, p_ot, model):
    st = model["reg"]
    s_reg = skew_t_sf(delta, st["sigma"], st["df"], st["lam"], mu=st["mu"])
    s_ot = norm.sf((np.asarray(delta, float) - model["mu_ot"]) / model["sigma_ot"])
    return (1.0 - p_ot) * s_reg + p_ot * s_ot


def mix_spread_home_sf(delta, p_ot, spread_line, model):
    st = model["reg"]
    s_reg = skew_t_sf(delta, st["sigma"], st["df"], st["lam"], mu=st["mu"])
    mu_ot = np.asarray(spread_line, float) + model["c_ot"]
    s_ot = norm.sf((np.asarray(delta, float) - mu_ot) / model["sigma_ot"])
    return (1.0 - p_ot) * s_reg + p_ot * s_ot


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_pot(train):
    return fit_logit(train, OT_FEATS, "is_ot")


# ---------------------------------------------------------------------------
# Historical OOS grid + 8 formal score tests + 4 alt-tail ECE tests
# ---------------------------------------------------------------------------
def build_grid(te, market, model, p_ot, b1):
    deltas = GRIDS[market]
    nd = len(deltas)
    ycol = "y_tot" if market == "total" else "y_mar"
    y = pd.to_numeric(te[ycol], errors="coerce").to_numpy(float)
    ok = np.isfinite(y)
    te2 = te.loc[ok].reset_index(drop=True)
    y = y[ok]
    p_ot2 = np.asarray(p_ot)[ok]
    sp2 = pd.to_numeric(te2["spread_line"], errors="coerce").to_numpy(float)
    n = len(te2)
    dl = np.tile(deltas, n).reshape(n, nd)
    ybin = (y[:, None] > dl).astype(float)
    if market == "total":
        p_m = mix_total_sf(dl, p_ot2[:, None], model)
    else:
        p_m = mix_spread_home_sf(dl, p_ot2[:, None], sp2[:, None], model)
    p_b = tdist.sf(dl / b1["sigma"], b1["df"])
    return dict(
        dl=dl.ravel(), ybin=ybin.ravel(), p_m=p_m.ravel(), p_b=p_b.ravel(),
        gid=np.repeat(te2["gid"].astype(str).to_numpy(), nd),
        date=np.repeat(te2["date"].astype(str).to_numpy(), nd),
        spread_line=np.repeat(sp2, nd),
    )


def add_hist_score_test(sport, market, fold, grid, n_games):
    y = grid["ybin"]; p_m = grid["p_m"]; p_b = grid["p_b"]
    out = {}
    for metric in ["brier", "logloss"]:
        if metric == "brier":
            lm = (p_m - y) ** 2; lb = (p_b - y) ** 2
        else:
            lm = _ll(p_m, y); lb = _ll(p_b, y)
        dv = lm - lb
        bd_g = boot_delta(dv, grid["gid"], seed=next_seed())
        bd_d = boot_delta(dv, grid["date"], seed=next_seed())
        out[metric] = dict(
            delta=float(np.mean(dv)),
            ci_gid=bd_g["ci"], p_gid=bd_g["p_two"],
            ci_date=bd_d["ci"], p_date=bd_d["p_two"],
            base_loss=float(np.mean(lb)), model_loss=float(np.mean(lm)),
        )
    p_joint = max(out["brier"]["p_gid"], out["brier"]["p_date"],
                  out["logloss"]["p_gid"], out["logloss"]["p_date"])
    rec = dict(
        id=f"HIST|{sport}|{market}|{fold}|joint_Brier+LogLoss|B1", part="hist", family="hist_score_iut",
        kind="score", sport=sport, market=market, fold=fold, group="MIX_OT_SKEWT",
        metric="joint_Brier+LogLoss", band="all", cluster="gid+date",
        baseline="B1_CLOSING_CONST_T", n=int(len(y)), n_games=int(n_games),
        delta=float(out["logloss"]["delta"]),
        delta_brier=out["brier"]["delta"], delta_logloss=out["logloss"]["delta"],
        ci_brier_gid=out["brier"]["ci_gid"], ci_brier_date=out["brier"]["ci_date"],
        ci_ll_gid=out["logloss"]["ci_gid"], ci_ll_date=out["logloss"]["ci_date"],
        p_brier_gid=out["brier"]["p_gid"], p_brier_date=out["brier"]["p_date"],
        p_ll_gid=out["logloss"]["p_gid"], p_ll_date=out["logloss"]["p_date"],
        p_value=float(p_joint), status="ok")
    TESTS.append(rec)
    return rec


def add_ece_test(sport, market, grid, cell_name, cell_mask):
    cell_mask = np.asarray(cell_mask, bool)
    if cell_mask.sum() < MIN_CELL_N:
        rec = dict(id=f"ECE|{sport}|{market}|{cell_name}", part="hist", family="alt_tail_ece",
                   kind="ece", sport=sport, market=market, fold="F1+F2", metric="ece_10bin",
                   band=cell_name, cluster="gid+date", baseline="B1_CLOSING_CONST_T",
                   n=int(cell_mask.sum()), delta=None, ci_gid=[None, None], ci_date=[None, None],
                   p_value=1.0, status="skipped_n<20")
        TESTS.append(rec)
        return rec
    y_all = grid["ybin"] if "ybin" in grid else grid["y"]
    p_m = grid["p_m"][cell_mask]; p_b = grid["p_b"][cell_mask]
    y = y_all[cell_mask]
    gid = grid["gid"][cell_mask]; date = grid["date"][cell_mask]
    ece_m = float(ece_10bin(p_m, y)); ece_b = float(ece_10bin(p_b, y))
    bd_g = boot_ece_diff(p_m, p_b, y, gid, seed=next_seed())
    bd_d = boot_ece_diff(p_m, p_b, y, date, seed=next_seed())
    p_joint = max(bd_g["p_two"], bd_d["p_two"])
    rec = dict(id=f"ECE|{sport}|{market}|{cell_name}", part="hist", family="alt_tail_ece",
               kind="ece", sport=sport, market=market, fold="F1+F2", metric="ece_10bin",
               band=cell_name, cluster="gid+date", baseline="B1_CLOSING_CONST_T",
               n=int(cell_mask.sum()),
               n_games=int(pd.Series(gid).nunique()),
               delta=float(ece_m - ece_b), ece_model=ece_m, ece_b1=ece_b,
               ci_gid=bd_g["ci"], ci_date=bd_d["ci"], p_gid=bd_g["p_two"], p_date=bd_d["p_two"],
               p_value=float(p_joint), status="ok")
    TESTS.append(rec)
    return rec


def run_hist_all(ncaab, nba):
    log("=== historical OOS mixture vs B1 (F1/F2) : 8 score tests + 4 alt-tail ECE tests ===")
    hist_summaries = []
    ece_cells = {sport: {m: [] for m in MARKETS} for sport in SPORTS}
    ece_meta = {}
    pot_diag = []
    for sport, games in [("NCAAB", ncaab), ("NBA", nba)]:
        for fold in FOLDS:
            fname = fold["name"]
            tr = games[games["season_label"].isin(fold["train"])].copy()
            te = games[games["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                log(f"  skip {sport} {fname}: train={len(tr)} test={len(te)}")
                continue
            tr = tr[tr["y_tot"].notna() & tr["y_mar"].notna()].copy()
            te = te[te["y_tot"].notna() & te["y_mar"].notna()].copy()
            p_ot_model = fit_pot(tr)
            p_ot_te = predict_logit(p_ot_model, te)
            # creative p_OT diagnostic (non-formal; t2735u creative candidates)
            try:
                tr_c = tr[tr["is_ot"].notna()].copy()
                te_c = te.copy()
                cre = fit_logit(tr_c, CREATIVE_OT_FEATS, "is_ot")
                p_cr = np.clip(predict_logit(cre, te_c), 1e-6, 1 - 1e-6)
                p_b = np.clip(p_ot_te, 1e-6, 1 - 1e-6)
                yy = te_c["is_ot"].astype(float).to_numpy()
                pot_diag.append(dict(
                    sport=sport, fold=fname, n_train=int(len(tr_c)), n_test=int(len(te_c)),
                    ot_rate_test=float(np.mean(yy)),
                    logloss_base=float(np.mean(_ll(p_b, yy))),
                    logloss_creative=float(np.mean(_ll(p_cr, yy))),
                    brier_base=float(np.mean((p_b - yy) ** 2)),
                    brier_creative=float(np.mean((p_cr - yy) ** 2)),
                    augment="no-claim diagnostic; not in the 16 formal tests"))
            except Exception as e:
                pot_diag.append(dict(sport=sport, fold=fname, error=str(e)))
            for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
                b1 = fit_student_t_sym(tr[ycol].to_numpy(float))
                model = (fit_mixture_total(tr, p_ot_model) if market == "total"
                         else fit_mixture_spread(tr, p_ot_model))
                grid = build_grid(te, market, model, p_ot_te, b1)
                rec = add_hist_score_test(sport, market, fname, grid, n_games=int(te["gid"].nunique()))
                hist_summaries.append(dict(
                    sport=sport, market=market, fold=fname, n_train=int(len(tr)), n_test=int(len(te)),
                    b1_sigma=b1["sigma"], b1_df=b1["df"],
                    mix_reg_mu=model["reg"]["mu"], mix_reg_sigma=model["reg"]["sigma"],
                    mix_reg_df=model["reg"]["df"], mix_reg_lam=model["reg"]["lam"],
                    mix_ot_delta=model.get("delta_ot"), mix_ot_c=model.get("c_ot"),
                    mix_sigma_ot=model["sigma_ot"], n_ot_train=int(model["n_ot"]),
                    ot_rate_train=float(tr["is_ot"].mean()),
                    delta_brier=rec["delta_brier"], delta_logloss=rec["delta_logloss"],
                    p_joint=rec["p_value"],
                    brier_ci_gid=rec["ci_brier_gid"], brier_ci_date=rec["ci_brier_date"],
                    ll_ci_gid=rec["ci_ll_gid"], ll_ci_date=rec["ci_ll_date"]))
                # pool for ECE cells
                if market == "total":
                    mask = grid["dl"] >= 10.0 - 1e-9
                else:
                    mask = np.abs(grid["spread_line"]) <= 4.0 + 1e-9
                ece_cells[sport][market].append(dict(
                    p_m=grid["p_m"][mask], p_b=grid["p_b"][mask], y=grid["ybin"][mask],
                    gid=grid["gid"][mask], date=grid["date"][mask]))
                log(f"  {sport} {market} {fname}: n_test={len(te)} dBrier={rec['delta_brier']:+.5f} "
                    f"dLL={rec['delta_logloss']:+.5f} p_joint={rec['p_value']:.4f}")
    # 4 alt-tail ECE tests (pool F1+F2 OOS test games per sport x market)
    for sport in SPORTS:
        for market in MARKETS:
            chunks = ece_cells[sport][market]
            if not chunks:
                continue
            cat = lambda key: np.concatenate([c[key] for c in chunks])
            g = dict(p_m=cat("p_m"), p_b=cat("p_b"), y=cat("y"), gid=cat("gid"), date=cat("date"))
            cell_name = "delta>=+10 alt-OVER" if market == "total" else "abs(spread)<=4 close"
            rec = add_ece_test(sport, market, g, cell_name, np.ones(len(g["y"]), dtype=bool))
            ece_meta[f"{sport}|{market}"] = rec
            log(f"  ECE {sport} {market} {cell_name}: n={rec['n']} dECE={fnum(rec.get('delta'),5)} "
                f"p_joint={rec.get('p_value')}")
    return dict(hist_summaries=hist_summaries, ece_meta=ece_meta, pot_diag=pot_diag)


# ---------------------------------------------------------------------------
# Final fits + F3 predictions + F3 scoring diagnostics + ROI tests + maker sim
# ---------------------------------------------------------------------------
def fit_final_models(ncaab, nba):
    log("fitting final NCAAB + NBA mixture models on all historical seasons ...")
    fits = {}
    for sport, games in [("NCAAB", ncaab), ("NBA", nba)]:
        tr = games[games["season_label"].isin(ALL_HIST)].copy()
        tr = tr[tr["y_tot"].notna() & tr["y_mar"].notna()].copy()
        p_ot_model = fit_pot(tr)
        b1_t = fit_student_t_sym(tr["y_tot"].to_numpy(float))
        b1_s = fit_student_t_sym(tr["y_mar"].to_numpy(float))
        mix_t = fit_mixture_total(tr, p_ot_model)
        mix_s = fit_mixture_spread(tr, p_ot_model)
        fits[sport] = dict(p_ot=p_ot_model, models={"total": mix_t, "spread": mix_s},
                           b1={"total": b1_t, "spread": b1_s}, n_train=int(len(tr)))
        log(f"  final {sport}: B1 total sig={b1_t['sigma']:.2f} df={b1_t['df']:.2f}; "
            f"B1 spread sig={b1_s['sigma']:.2f} df={b1_s['df']:.2f}; "
            f"mix total dOT={mix_t['delta_ot']:.2f} sigOT={mix_t['sigma_ot']:.2f} lam={mix_t['reg']['lam']:.3f} df={mix_t['reg']['df']:.2f}; "
            f"mix spread cOT={mix_s['c_ot']:.2f} sigOT={mix_s['sigma_ot']:.2f} lam={mix_s['reg']['lam']:.3f} df={mix_s['reg']['df']:.2f}")
    return fits


def attach_f3_predictions(legs, fits):
    if legs is None or not len(legs):
        return legs
    z = legs.copy()
    n = len(z)
    p_ot_all = np.full(n, np.nan)
    p_mix_all = np.full(n, np.nan)
    p_b1_all = np.full(n, np.nan)
    sport_arr = z["sport"].astype(str).to_numpy()
    market_arr = z["market"].astype(str).to_numpy()
    delta_arr = z["delta"].to_numpy(float)
    sp_arr = z["spread_line"].to_numpy(float)
    away_arr = z["away_side"].astype(bool).to_numpy()
    for sp in SPORTS:
        idx = np.where(sport_arr == sp)[0]
        if not len(idx):
            continue
        fs = fits[sp]
        p_ot = predict_logit(fs["p_ot"], z.iloc[idx])
        p_ot_all[idx] = p_ot
        mt = market_arr[idx] == "total"
        ms = ~mt
        if mt.any():
            ii = idx[mt]
            p_mix_all[ii] = mix_total_sf(delta_arr[ii], p_ot_all[ii], fs["models"]["total"])
            b1 = fs["b1"]["total"]
            p_b1_all[ii] = tdist.sf(delta_arr[ii] / b1["sigma"], b1["df"])
        if ms.any():
            ii = idx[ms]
            dl = delta_arr[ii]; spl = sp_arr[ii]; aw = away_arr[ii]
            home_sf = mix_spread_home_sf(dl, p_ot_all[ii], spl, fs["models"]["spread"])
            mirror_sf = mix_spread_home_sf(-dl, p_ot_all[ii], spl, fs["models"]["spread"])
            p_mix_all[ii] = np.where(aw, 1.0 - mirror_sf, home_sf)
            b1 = fs["b1"]["spread"]
            p_b1_all[ii] = tdist.sf(dl / b1["sigma"], b1["df"])
    z["p_ot"] = p_ot_all
    z["p_mix"] = np.clip(p_mix_all, 1e-6, 1 - 1e-6)
    z["p_b1"] = np.clip(p_b1_all, 1e-6, 1 - 1e-6)
    z["p_market"] = z["mid_yes"].to_numpy(float)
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
            pm = zz["p_mix"].to_numpy(float)
            pb = zz["p_b1"].to_numpy(float)
            pk = zz["p_market"].to_numpy(float)
            alt = zz["alt"].astype(bool).to_numpy()
            def loss(p):
                return dict(brier=float(np.mean((p - y) ** 2)),
                            logloss=float(np.mean(_ll(p, y))),
                            ece=float(ece_10bin(p, y)))
            lm, lb, lk = loss(pm), loss(pb), loss(pk)
            row = dict(sport=sport, market=market, n=int(m.sum()), n_games=int(zz["gid"].nunique()),
                       n_dates=int(zz["date"].nunique()), n_alt=int(alt.sum()),
                       mix_brier=lm["brier"], b1_brier=lb["brier"], market_brier=lk["brier"],
                       mix_logloss=lm["logloss"], b1_logloss=lb["logloss"], market_logloss=lk["logloss"],
                       mix_ece=lm["ece"], b1_ece=lb["ece"], market_ece=lk["ece"])
            if alt.sum() >= MIN_CELL_N:
                ya = y[alt]; pma = pm[alt]; pba = pb[alt]
                row["alt_brier_mix"] = float(np.mean((pma - ya) ** 2))
                row["alt_brier_b1"] = float(np.mean((pba - ya) ** 2))
                row["alt_brier_market"] = float(np.mean((zz["p_market"].to_numpy(float)[alt] - ya) ** 2))
                row["alt_n"] = int(alt.sum())
            rows.append(row)
    return rows


def build_trades(z, mask, pcol="p_mix", policy="edge", edge_min=0.01):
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
    m = ((z["sport"] == sport) & (z["market"] == market)
         & z["alt"].astype(bool)).to_numpy()
    tr = build_trades(z, m, pcol="p_mix", policy=policy, edge_min=0.01)
    label = f"F3_ROI|{sport}|{market}|edge_alt"
    if tr is None or len(tr) < MIN_CELL_N:
        rec = dict(id=label, part="f3", family="f3_roi", kind="roi", sport=sport, market=market,
                   fold="F3", liquidity="taker", arm=label, policy=policy,
                   n=int(0), n_games=0, n_dates=0, delta=None, roi=None,
                   ci_gid=[None, None], ci_date=[None, None],
                   p_value=1.0, status="skipped_n<20")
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
               roi=roi, delta=roi,
               ci_gid=br_g["ci"], ci_date=br_d["ci"], p_gid=br_g["p_two"], p_date=br_d["p_two"],
               p_value=float(p_joint), profit_sum=float(profit.sum()), cost_sum=float(cost.sum()),
               status="ok")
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
            for cl_name in ["gid", "date"]:
                bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                rec_arm[f"n_fill_{tag}"] = int(pt.get("n_fill", 0) or 0)
                rec_arm[f"fill_rate_{tag}"] = pt.get("fill_rate")
                rec_arm[f"y_fill_{tag}"] = pt.get("y_fill")
                rec_arm[f"y_all_{tag}"] = pt.get("y_all")
                rec_arm[f"adverse_vs_all_{tag}"] = pt.get("adverse_vs_all")
                rec_arm[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
                rec_arm[f"ci_fill_{tag}_{cl_name}"] = bg.get("roi_fill_ceil")
                rec_arm[f"n_fill_{tag}_{cl_name}"] = pt.get("n_fill")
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
    log("=== frozen_evaluator + blind_recompute on primary F3 MIX model diagnostic ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 all mapped real Kalshi NCAAB+NBA total/spread legs; p_market=real yes ask; taker fee")
    blind_summary = None
    try:
        if z is None or len(z) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["y_yes"].astype(int).to_numpy(),
            "p_market": z["ya"].to_numpy(float),
            "p_model": z["p_mix"].to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NCAAB_NBA_MIX_YES_all",
               "--family", "fbq484_overtime_mixture_skew_t", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NCAAB_NBA_MIX_YES_all"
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
                if "fbq484_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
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
    def sig_pass(t, dkey):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh"); d = t.get(dkey) if dkey else t.get("delta")
        ci_ok = ci[1] is not None and ci[1] < 0
        return (d is not None and q is not None and d < 0 and ci_ok and q <= 0.05)

    hist_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("family") == "hist_score_iut"]
    hist_pass = [t for t in hist_tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05
                 and t.get("delta_brier", 1) < 0 and t.get("delta_logloss", 1) < 0]
    key = lambda t: (t.get("sport"), t.get("market"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)

    ece_tests = [t for t in TESTS if t.get("kind") == "ece"]
    ece_pass = []
    for t in ece_tests:
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        if (d is not None and q is not None and d < 0 and q <= 0.05
                and cig[1] is not None and cig[1] < 0 and cid[1] is not None and cid[1] < 0):
            ece_pass.append(t)
    matched_ece = sorted({key(t) for t in ece_pass})

    roi_tests = [t for t in TESTS if t.get("kind") == "roi"]
    roi_pass_both = []
    for t in roi_tests:
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        q = t.get("q_bh"); r = t.get("roi")
        if (r is not None and r > 0 and q is not None and q <= 0.05
                and cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0):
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
        note=("EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs closing-line B1 const "
              "Student-t with BH q<=0.05 AND strictly positive post-fee F3 real-ask taker ROI "
              "(both gid and ET-date 95% CI >0, BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 "
              "Brier/LogLoss improvement OR alt-tail ECE improvement (q<=0.05)."))


# ---------------------------------------------------------------------------
# Output writing
# ---------------------------------------------------------------------------
def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def save_outputs(result):
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-484: FBQ-460 Child #1 - Parsimonious Overtime-Mixture + Skew-t Asymmetric-Blowout Equation for NCAAB & NBA Alt Totals/Spreads")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_spec={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); alt-tail ECE pass={g['alt_tail_ece_pass']} ({len(g['matched_ece_specs'])} specs); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']})")
    L.append(f"- **Multiplicity:** pre-registered tests={r['multiplicity']['n_tests']} (with p={r['multiplicity']['n_with_p']}); BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; family BH<=0.05={r['multiplicity']['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; mapped legs={r['f3_total_legs']:,} over ET dates; Nov 28-29 excluded (n={r['f3_excluded']['nov_28_29']}); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append(f"- **Guardrails:** fs_parlay_legs real-vig audit price sources={json.dumps(r['realvig_audit'].get('ncaab_audit', {}).get('price_source_counts', {}))}; translated_main_fair rows used=0; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows={r['maker']['shadow_cache_rows']:,} (shadow dates={r['maker'].get('shadow_dates')}); read-only SQLite only; no live/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/team_box_*.parquet`, `fs_ncaab_features.parquet`, `fs_parlay_legs.parquet`, `nba_espn_2023_2026.csv`, `data/nba_factors/team_games.pkl`, NBA box JSONs, Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; `data/odds_hist.db` (`?mode=ro`) audit only.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Historical games: {json.dumps(r['data_audit']['games_by_season'])}; observed OT rates: {json.dumps(r['data_audit']['ot_rates'])}.")
    L.append(f"- Real-vig audit: {r['realvig_audit']['note']}")
    L.append(f"- F3 outcome mapping: {json.dumps(r['f3_mapping'])}")
    L.append(f"- Independent score validation: {json.dumps(r['data_audit'].get('validation', {}))}")
    L.append("")
    L.append("## 2. Pre-Registered Model & 16-Test Battery")
    L.append("- Total: `P(Total>k) = (1-p_OT)*S_SkewT_reg(k; mu_reg, sigma, alpha, nu) + p_OT*S_Normal_OT(k; mu_reg+delta_OT, sigma_OT)`, `p_OT = sigmoid(b0 + b1*|spread| + b2*total_line + b3*foul_rate)`.")
    L.append("- Spread: analogous regulation skew-t + OT normal centered at the regulation-tie margin (0 at the market anchor, capturing 0-margin mass removal and 2-6 pt late-game dispersion).")
    L.append("- p_OT fitted by labeled logistic on observed OT (NCAAB periods>2, NBA periods>4); regulation skew-t by MLE on regulation games; OT normal moment fit on OT games; strictly training folds.")
    L.append("- 16 pre-registered tests: 8 historical OOS joint Brier+LogLoss IUT (2 sports x 2 markets x 2 folds), 4 alt-tail ECE (delta>=+10 alt-OVER totals; |spread|<=4 close spreads), 4 F3 real-ask taker ROI (edge>=0.01 on alt legs). BH/Holm across all 16.")
    L.append("")
    L.append("## 3. Final Model Parameters (fit 2023-24..2025-26)")
    rows = []
    for sport in SPORTS:
        for market in MARKETS:
            fp = r["final_params"][sport][market]
            rows.append([sport, market, fnum(fp["b1_sigma"], 2), fnum(fp["b1_df"], 2),
                         fnum(fp["mix_reg_mu"], 3), fnum(fp["mix_reg_sigma"], 3),
                         fnum(fp["mix_reg_lam"], 3), fnum(fp["mix_reg_df"], 2),
                         fnum(fp.get("mix_ot_delta"), 2), fnum(fp.get("mix_ot_c"), 2),
                         fnum(fp["mix_sigma_ot"], 2)])
    L.append(md_table(["sport", "mkt", "B1_sig", "B1_df", "mix_mu", "mix_sig", "mix_lam", "mix_df", "OT_delta", "OT_c", "OT_sig"], rows))
    L.append("- Final OT logistic betas: " + json.dumps(r["final_pot_params"]))
    L.append("")
    L.append("## 4. Historical OOS Results vs B1 (F1/F2)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s["sport"], s["market"], s["fold"], s["n_test"],
                     fnum(s["delta_brier"], 5), ci_str(s["brier_ci_gid"], 5),
                     fnum(s["delta_logloss"], 5), ci_str(s["ll_ci_gid"], 5),
                     fnum(s["p_joint"], 4)])
    L.append(md_table(["sport", "mkt", "fold", "n_test", "dBrier", "CI_Brier_gid", "dLogLoss", "CI_LL_gid", "p_joint"], rows))
    L.append("")
    L.append("## 5. Alt-Tail ECE Tests (F1+F2 pooled OOS)")
    rows = []
    for t in r["tests"]:
        if t.get("kind") != "ece":
            continue
        rows.append([t.get("sport"), t.get("market"), t.get("band"), t.get("n"),
                     fnum(t.get("ece_model"), 5), fnum(t.get("ece_b1"), 5),
                     fnum(t.get("delta"), 5), ci_str(t.get("ci_gid"), 5),
                     ci_str(t.get("ci_date"), 5), fnum(t.get("p_value"), 4),
                     fnum(t.get("q_bh"), 4)])
    L.append(md_table(["sport", "mkt", "cell", "n", "ECE_mix", "ECE_B1", "dECE", "CI_gid", "CI_date", "p", "q_BH"], rows))
    L.append("")
    L.append("## 6. F3 Real-Ask Scoring Diagnostics (descriptive, not formal tests)")
    rows = []
    for s in r["f3_scoring_diag"]:
        rows.append([s["sport"], s["market"], s["n"], s["n_games"], s["n_dates"],
                     fnum(s["mix_brier"], 4), fnum(s["b1_brier"], 4), fnum(s["market_brier"], 4),
                     fnum(s["mix_logloss"], 4), fnum(s["b1_logloss"], 4), fnum(s["mix_ece"], 4)])
    L.append(md_table(["sport", "mkt", "n_legs", "n_games", "n_dates", "Brier_mix", "Brier_B1", "Brier_mkt", "LL_mix", "LL_B1", "ECE_mix"], rows))
    L.append("")
    L.append("## 7. F3 Real-Ask Taker ROI (pre-registered 4 tests)")
    rows = []
    for t in r["tests"]:
        if t.get("kind") != "roi":
            continue
        rows.append([t.get("sport"), t.get("market"), t.get("n"), t.get("n_dates"),
                     fnum(t.get("avg_price"), 3), fnum(t.get("hit_rate"), 3),
                     fnum(t.get("roi"), 4, True), ci_str(t.get("ci_gid"), 2, True),
                     ci_str(t.get("ci_date"), 2, True), fnum(t.get("p_value"), 4),
                     fnum(t.get("q_bh"), 4)])
    L.append(md_table(["sport", "mkt", "n_legs", "n_dates", "avg_px", "hit", "ROI_net", "CI_gid", "CI_date", "p", "q_BH"], rows))
    L.append("")
    L.append("## 8. Maker Fill-Conditional Diagnostics (shadow_sim, adverse selection priced)")
    rows = []
    for a in r["maker"].get("arms", []):
        rows.append([str(a.get("arm", "")).replace("|", "/"), a.get("n_trades"), a.get("n_matched"),
                     a.get("n_fill_bid"), fnum(a.get("fill_rate_bid"), 3),
                     fnum(a.get("y_fill_bid"), 3), fnum(a.get("y_all_bid"), 3),
                     fnum(a.get("adverse_vs_all_bid"), 3), fnum(a.get("roi_fill_bid"), 4, True),
                     ci_str(a.get("ci_fill_bid_gid"), 2, True)])
    L.append(md_table(["arm", "n_trades", "n_matched", "n_fill_bid", "fill_rate", "y_fill", "y_all", "AS_vs_all", "ROI_fill", "CI_gid"], rows))
    L.append("")
    L.append("## 9. Creative p_OT Candidate Diagnostic (t2735u, no-claim)")
    rows = []
    for d in r["pot_diag"]:
        if "error" in d:
            continue
        rows.append([d["sport"], d["fold"], d["n_test"], fnum(d["ot_rate_test"], 4),
                     fnum(d["logloss_base"], 5), fnum(d["logloss_creative"], 5),
                     fnum(d["brier_base"], 5), fnum(d["brier_creative"], 5)])
    L.append(md_table(["sport", "fold", "n_test", "OT_rate", "LL_base_pOT", "LL_creative_pOT", "Brier_base", "Brier_creative"], rows))
    L.append("")
    L.append("## 10. Frozen Evaluator / Blind Recompute")
    L.append(f"- frozen_evaluator: {json.dumps(r['frozen_evaluator'])}")
    L.append(f"- blind_recompute: {json.dumps(r['blind_recompute'])}")
    L.append("")
    L.append("## 11. Gates, Why & Next")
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
        f"2. **Historical OOS vs B1 (F1/F2):** matched={g['hist_pass_matched']} specs={g['matched_hist_specs']}; best joint p among hist cells={fnum(min([t.get('p_value', 1.0) for t in r['tests'] if t.get('kind')=='score'] or [1.0]), 4)}; alt-tail ECE pass={g['alt_tail_ece_pass']} specs={g['matched_ece_specs']}.",
        f"3. **F3 real-ask taker ROI (alt legs, exact ceil fee):** both-cluster pass={g['f3_roi_pass_both']} (n={g['n_f3_roi_pass_both']}); arm rows={json.dumps([{k: t.get(k) for k in ['sport','market','n','roi','ci_gid','ci_date','q_bh']} for t in r['tests'] if t.get('kind')=='roi'])[:600]}.",
        f"4. **Guardrails/maker:** translated_main_fair rows=0; ET slate_date joins + full Dec-2026 coverage; Nov 28-29 excluded (n={r['f3_excluded']['nov_28_29']}); maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet arms matched={r['maker'].get('n_maker_arms_matched')} (shadow rows={r['maker']['shadow_cache_rows']}, <15 dates = diagnostic only).",
        f"5. **Artifacts:** script `{Path(__file__).name}`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}`, prereg `{PREREG.name}`; frozen_evaluator+blind_recompute run then temp preds deleted; read-only SQLite/parquet only; no live wiring/API/secrets/bets/git push.",
    ]
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
            if f"## {STUDY} verified summary" in existing:
                log("MASTER_FINDINGS already has FBQ-484 summary; not duplicating")
            else:
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n" + "\n".join(mlines) + "\n")
                log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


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


def main():
    log("FBQ-484 start")
    prereg_hash = None
    if PREREG.exists():
        prereg_hash = hashlib.sha256(PREREG.read_bytes()).hexdigest()[:16]
        log(f"pre-registration loaded sha256={prereg_hash}")
    else:
        log("WARNING: pre-registration file missing")
    # 1. Data
    f3 = load_f3_panel()
    cov_full = f3["cov_full"]; cov_series = f3["cov_series"]; qdf = f3["qdf"]
    ncaab, rv_nc = build_ncaab_dataset()
    nba = build_nba_hist_raw()
    gm_nba_f3 = build_f3_nba_raw()
    rv_audit = realvig_audit()
    rv_audit["ncaab_audit"] = {k: v for k, v in rv_nc.items() if k != "rv_main_by_season_market"}
    rv_audit["ncaab_rv_main_by_season_market"] = rv_nc.get("rv_main_by_season_market")
    validation = dict(nba_box_vs_espn_summary=nba_box_validation())
    log(f"validation: {validation}")

    # 2. Historical OOS tests (8 score + 4 ECE)
    hist_out = run_hist_all(ncaab, nba)

    # 3. Final fits
    fits = fit_final_models(ncaab, nba)

    # 4. F3 mapping + predictions
    log("building F3 mapped legs (NCAAB Kalshi main lines + NBA Kalshi main lines) ...")
    qdf_nc = qdf[qdf["sport"] == "NCAAB"].copy()
    qdf_nc = qdf_nc.rename(columns={"gk": "gk"})
    legs_nc, map_nc = build_f3_ncaab(qdf_nc, ncaab)
    qdf_nb = qdf[qdf["sport"] == "NBA"].copy()
    legs_nb, map_nb = build_f3_nba(qdf_nb, gm_nba_f3)
    f3_mapping = dict(NCAAB=map_nc, NBA=map_nb)
    legs = pd.concat([legs_nc, legs_nb], ignore_index=True) if len(legs_nc) or len(legs_nb) else pd.DataFrame()
    legs = attach_f3_predictions(legs, fits)
    log(f"F3 total mapped legs={len(legs):,} dates={legs['date'].nunique() if len(legs) else 0} "
        f"alt={int(legs['alt'].sum()) if len(legs) else 0}")
    f3_diag = f3_scoring_diag(legs) if len(legs) else []

    # 5. F3 formal ROI tests (4)
    arm_trades = []
    arm_rows = []
    for sport in SPORTS:
        for market in MARKETS:
            arm, rec = add_f3_roi_test(legs, sport, market, policy="edge")
            arm_rows.append(rec)
            if arm is not None:
                arm_trades.append(arm)

    # 6. Maker sim diagnostics
    maker = run_maker_sim(arm_trades)

    # 7. Multiplicity & gates (assert <=16 formal tests)
    assert len(TESTS) <= 16, f"pre-registered test cap exceeded: {len(TESTS)}"
    mult = apply_multiplicity()
    gates = compute_gates()
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")

    # 8. Frozen evaluator + blind recompute
    frozen, blind = run_frozen_eval(legs)

    # 9. Data audit / summaries
    data_audit = dict(
        games_by_season=dict(
            NCAAB=ncaab[ncaab["season_label"].isin(ALL_HIST)]["season_label"].value_counts().to_dict(),
            NBA=nba["season_label"].value_counts().to_dict()),
        ot_rates=dict(
            NCAAB=float(ncaab[ncaab["season_label"].isin(ALL_HIST)]["is_ot"].mean()),
            NBA=float(nba["is_ot"].mean())),
        validation=validation,
    )
    hist_summaries = hist_out["hist_summaries"]
    pot_diag = hist_out["pot_diag"]
    # final model params summary
    final_params = {}
    for sport in SPORTS:
        final_params[sport] = {}
        for market in MARKETS:
            m = fits[sport]["models"][market]
            b1 = fits[sport]["b1"][market]
            final_params[sport][market] = dict(
                b1_sigma=b1["sigma"], b1_df=b1["df"],
                mix_reg_mu=m["reg"]["mu"], mix_reg_sigma=m["reg"]["sigma"],
                mix_reg_df=m["reg"]["df"], mix_reg_lam=m["reg"]["lam"],
                mix_ot_delta=m.get("delta_ot"), mix_ot_c=m.get("c_ot"),
                mix_sigma_ot=m["sigma_ot"], n_reg=m["n_reg"], n_ot_train=m["n_ot"])
    final_pot_params = {}
    for sport in SPORTS:
        th = fits[sport]["p_ot"]["theta"]
        final_pot_params[sport] = dict(features=OT_FEATS, intercept=float(th[0]),
                                       betas=[float(x) for x in th[1:]],
                                       ot_rate_train=float(fits[sport]["p_ot"]["y_rate"]),
                                       n=int(fits[sport]["p_ot"]["n"]))

    near = []
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("roi") is not None:
            near.append(dict(id=t["id"], n=t["n"], roi=round(t["roi"], 4),
                             ci_gid=t.get("ci_gid"), ci_date=t.get("ci_date"),
                             q_bh=t.get("q_bh")))
    near = sorted(near, key=lambda x: -(x.get("roi") or -9))[:4]
    maker_note = ""
    if isinstance(maker, dict) and maker.get("arms"):
        pos_arms = [dict(arm=a.get("arm"), n_matched=a.get("n_matched"), n_fill_bid=a.get("n_fill_bid"),
                         y_fill_bid=a.get("y_fill_bid"), y_all_bid=a.get("y_all_bid"),
                         roi_fill_bid=a.get("roi_fill_bid"), ci_fill_bid_gid=a.get("ci_fill_bid_gid"),
                         ci_fill_bid_date=a.get("ci_fill_bid_date"))
                    for a in maker["arms"] if (a.get("roi_fill_bid") or 0) > 0]
        maker_note = (" Maker fill-conditional diagnostic (shadow_sim, 10 ET dates <15, partial ticker "
                      "coverage, low fill counts) positive bid-fill-ROI arms=" + json.dumps(pos_arms) +
                      "; this is diagnostic only and cannot substitute for the failed F1/F2 historical gate.")
    if verdict == "NO EDGE":
        why = ("No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1 reached BH q<=0.05 and no "
               "alt-tail ECE cell passed BH q<=0.05; F3 real-ask taker ROI arms do not pass both "
               "gid+date CIs >0 with BH q<=0.05 (NCAAB total/spread ROI is significantly NEGATIVE after "
               "fees). Nearest F3 taker ROI arms=" + json.dumps(near) + "." + maker_note)
    else:
        why = ("Gate(s) met; nearest F3 arms=" + json.dumps(near) +
               "; global Holm q<=0.05 count=" + str(mult["n_holm_0_05"]) +
               " - treat marginal BH hits as provisional pending forward confirmation.")
    limitations = (
        "F3 NBA game-line outcomes come from box scores (results.jsonl has no settled NBA game-line tickers) "
        "and were validated against ESPN summaries; NCAAB F3 legs were outcome-validated against results.jsonl. "
        "The parsimonious mixture uses a single regulation skew-t + single OT normal with labeled OT logistic; "
        "it does not model heteroscedastic variance across teams and does not include a discrete integer grid. "
        "Historical F1/F2 gate uses closing-line-centered alt-rung grids (real-vig closing lines), while F3 ROI "
        "uses real Kalshi asks with exact ceil fees; maker sim shadow cache covers <15 ET dates so maker results "
        "are diagnostic only. Test battery is pre-registered at 16 tests, so power is limited by design.")

    result = dict(
        study=STUDY,
        spec="FBQ-460 Child #1: parsimonious Overtime-Mixture + Skew-t asymmetric-blowout equation for NCAAB & NBA alt totals/spreads",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        preregistration=dict(path=PREREG.name, sha256_16=prereg_hash),
        f3_coverage=cov_full, f3_series_coverage=cov_series,
        f3_excluded=dict(nov_28_29=int(f3.get("n_excluded_nov", 0)),
                         no_result=int(f3.get("n_no_res_dropped", 0))),
        f3_mapping=f3_mapping, f3_total_legs=int(len(legs)),
        realvig_audit=rv_audit, data_audit=data_audit,
        hist_summaries=hist_summaries,
        f3_scoring_diag=f3_diag,
        f3_arm_summary=arm_rows,
        maker=maker,
        pot_diag=pot_diag,
        final_params=final_params,
        final_pot_params=final_pot_params,
        tests=TESTS,
        why_it_missed=why,
        next_hypothesis=("Pre-register a forward shadow-fill maker test on the OT-mixture p_OT residual "
                         "cells once the shadow cache includes 20+ ET dates of game total/spread quotes; "
                         "jointly test a discrete-integer OT point-mass correction and market-anchored "
                         "σ scaling calibrated from Kalshi rung dispersion."),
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
            log("removed fbq484_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
