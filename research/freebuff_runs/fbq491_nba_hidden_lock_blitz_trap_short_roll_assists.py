#!/usr/bin/env python3
"""FBQ-491: NBA Hidden Locks (35-70c): Opponent Blitz/Trap Rate x Short-Roll
Big & Secondary-Creator Assist/Points Spikes.

Research only. Read-only derived parquet/JSON/pkl inputs; odds_hist.db is
opened with ?mode=ro; maker sim uses fbq404_work/shadow_sim.parquet via
maker_fill_simulator.py. No DB writes, no live wiring, no bets/APIs/secrets,
no git push. All new files stay under research/freebuff_runs/.

Scope: 35-70c YES hidden locks on NBA AST/PTS alt rungs, strictly pre-tip
causal box/PBP proxy features, walk-forward tested vs B1_market_close in
F1 (2023-24 -> 2024-25) and F2 (2023-24..2024-25 -> 2025-26), and vs real
Kalshi asks on full 15+ ET slate_date Dec-2026 F3 (spread<=0.05, exact ceil
taker fee, DNP excluded).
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
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln
from scipy.stats import nbinom

T0 = time.time()
STUDY = "FBQ-491"
STEM = "fbq491_nba_hidden_lock_blitz_trap_short_roll_assists"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq491_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F3_CACHE = WORK / "f3_panel.pkl"
BOX_CACHE = WORK / "box_all.pkl"

SEED = 4912026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
PROP_SERIES = ["KXNBAPTS", "KXNBAAST"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAAST": "ast"}
BANDS = [("all_alt", None), ("band35_70", (0.35, 0.70))]

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_BASE = HERE / "fs_nba_base.parquet"
PF_PKL = ROOT / "data/nba_factors/player_features.pkl"
BOX_DIRS = [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]
PBP_DIR = ROOT / "data/nba_factors/summary_slim"
PBP26 = ROOT / "research/ideas/data_dig/clean/nba_stats_pbp_2026-10-21_2026-11-30.parquet"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"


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


def norm_tokens(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return [t for t in s.split() if t]


def norm_name(s):
    return " ".join(norm_tokens(s))


def utc_to_et_date(raw):
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    try:
        dt = pd.to_datetime(s, utc=True, errors="coerce")
        if pd.isna(dt):
            return None
        return dt.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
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
    order = np.argsort(pv)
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
    s = pd.Series(clusters).astype(str).reset_index(drop=True)
    vals = [x if (isinstance(x, str) and x != "" and x.lower() not in ("nan", "none", "<na>")) else "NA"
            for x in s.tolist()]
    codes, uniq = pd.factorize(np.asarray(vals, dtype=object), sort=False)
    codes = np.asarray(codes, dtype=np.int64)
    codes[codes < 0] = 0
    return codes, max(1, len(uniq))


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 3 or len(profit) < 10 or cost.sum() <= 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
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
    idx = rng.integers(0, C, size=(B, C))
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_improve=float(p_hi), n_clusters=int(C))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, point=None)
    ccol = cluster_col if cluster_col in arm_df.columns and cluster_col in base_df.columns else "gid"
    gids = sorted(set(arm_df[ccol].astype(str)) | set(base_df[ccol].astype(str)))
    code_map = {g: i for i, g in enumerate(gids)}
    C = len(gids)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=None)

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
# F3 real Kalshi panel + full coverage (ET slate_date)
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
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    return res_map, n_res, sorted(res_dates)


def load_f3_panel(force=False):
    if F3_CACHE.exists() and not force and os.environ.get("FBQ491_NO_CACHE") != "1":
        try:
            with open(F3_CACHE, "rb") as fh:
                d = pd.read_pickle(fh)
            log(f"loaded F3 cache: legs={len(d['legs']):,}")
            return d
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    log("scanning quote_time_log + results.jsonl (ET slate_date, nearest T-60) ...")
    gp = str(QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{gp}', union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{gp}', union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    server_sql = ",".join("'" + s + "'" for s in PROP_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, game_id,
                   player, team, snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, model_status, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-60), minutes_to_tip) rn
            FROM read_parquet('{gp}', union_by_name=True)
            WHERE series IN ({server_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(game_id) game_id, max(player) player,
               max(team) team, max(sd) sd, max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(glob.glob(gp)), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note=("Full Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = "
              "game_start_utc -> America/New_York; Nov 28-29 excluded; real Kalshi bids/asks only."))
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna()].copy()
    qdf = qdf[~qdf["sd"].str[5:10].isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["N"] = np.where(qdf["line"].notna(), np.round(qdf["line"] + 0.5), np.nan)
    qdf = qdf[qdf["N"].notna()].copy()
    qdf["N"] = qdf["N"].astype(int)
    cov_by_series = {}
    for s in PROP_SERIES:
        z = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(settled_rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                                games=int(z["gid"].nunique()), et_dates=int(z["sd"].nunique()),
                                date_min=str(z["sd"].min()) if len(z) else None,
                                date_max=str(z["sd"].max()) if len(z) else None)
    legs = qdf[qdf["series"].isin(PROP_SERIES)].copy().reset_index(drop=True)
    legs["stat"] = legs["series"].map(SERIES_STAT)
    legs["y_yes"] = (legs["result"] == "yes").astype(float)
    legs["ticker"] = legs["ticker"].astype(str)
    legs["gid"] = legs["gid"].astype(str)
    legs["game_id"] = legs["game_id"].astype(str)
    legs["sd"] = legs["sd"].astype(str)
    legs["nk"] = legs["player"].map(norm_name)
    out = dict(cov_full=coverage, cov_series=cov_by_series, preview_rows=int(len(qdf)), legs=legs)
    with open(F3_CACHE, "wb") as fh:
        pd.to_pickle(out, fh)
    log(f"F3 full gate={full_gate} legs={cov_all['legs']:,} dates={cov_all['et_dates']} | "
        f"settled NBA PTS/AST legs={len(legs):,} by_series={legs.groupby('series').size().to_dict()}")
    return out


# ---------------------------------------------------------------------------
# Historical real-vig odds_hist alt-rung consensus (>=2 books, closing)
# ---------------------------------------------------------------------------
def am2imp(price):
    p = np.asarray(price, dtype=float)
    dec = np.where(p > 0, p / 100.0 + 1.0,
                   np.where(p < 0, 100.0 / np.where(p < 0, -p, np.nan) + 1.0, np.nan))
    return np.where(np.isfinite(dec) & (dec > 1.0), 1.0 / dec, np.nan)


def load_odds_alt_consensus():
    log("loading read-only odds_hist.db NBA PTS/AST alt-rung consensus (>=2 books) ...")
    s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
    q = """
        SELECT market, player, line, over_price, under_price, book, commence_time, snapshot_ts
        FROM prop_lines
        WHERE sport='basketball_nba' AND market IN ('player_points','player_assists')
    """
    df = pd.read_sql_query(q, s)
    s.close()
    df["ts"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["date_et"] = df["ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["snap_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df = df[df["date_et"].notna() & df["line"].notna()
            & df["over_price"].notna() & df["under_price"].notna()].copy()
    df["stat"] = df["market"].map({"player_points": "pts", "player_assists": "ast"})
    df["nk"] = df["player"].map(norm_name)
    io = am2imp(df["over_price"].to_numpy(float))
    iu = am2imp(df["under_price"].to_numpy(float))
    ok = np.isfinite(io) & np.isfinite(iu) & (io > 0.01) & (io < 0.99) & (iu > 0.01) & (iu < 0.99)
    df = df.loc[ok].copy()
    io = io[ok]; iu = iu[ok]
    df["fair_over"] = io / (io + iu)
    df["imp_over"] = io
    line2 = df["line"].to_numpy(float) * 2.0
    half_ok = (np.abs(line2 - np.round(line2)) < 1e-6) & ((np.round(line2).astype(int) % 2) == 1)
    df = df.loc[half_ok].copy()
    df["N"] = np.round(df["line"].to_numpy(float) + 0.5).astype(int)
    # Per book-line latest snapshot = closing; aggregate devig fair_over across >=2 books.
    df = df.sort_values(["stat", "nk", "date_et", "line", "book", "snap_ts"])
    close_bl = df.groupby(["stat", "nk", "date_et", "line", "book"], as_index=False).tail(1)
    close = close_bl.groupby(["stat", "nk", "date_et", "line", "N"], as_index=False).agg(
        market_p_close=("fair_over", "mean"),
        imp_over_close=("imp_over", "mean"),
        n_books_close=("book", "nunique"))
    close = close[close["n_books_close"] >= 2].copy()
    log(f"odds_hist alt consensus rows={len(close):,} by_stat={close.groupby('stat').size().to_dict()}")
    audit = dict(
        source="data/odds_hist.db prop_lines (read-only URI ?mode=ro)",
        n_rows_raw=int(len(df)), n_books_distinct=int(df["book"].nunique()),
        consensus_rows=int(len(close)), n_books_min=2,
        frac_over_under_sum_gt_1=float((io + iu > 1.0).mean()) if len(io) else None,
        note=("per-book devig fair_over=io/(io+iu) at latest snapshot (closing), averaged across >=2 books; "
              "zero translated_main_fair or synthetic fair==ask rows used."))
    return dict(close=close, audit=audit)


def load_fs_base():
    cols = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line", "actual",
            "min", "posg_pf", "n_prior", "mean_stat", "sd_stat", "min_mean", "rest_days", "b2b",
            "games_last7", "dvp_stat", "pace_game", "t_pace", "ot_pace", "t_net_rtg", "ot_net_rtg",
            "home", "prior_over_main"]
    fs = pd.read_parquet(FS_BASE, columns=cols)
    fs = fs[fs["stat"].isin(["ast", "pts"]) & fs["actual"].notna() & (fs["min"] >= 1)].copy()
    fs["gid"] = fs["gid"].astype(str)
    fs["pid"] = fs["pid"].astype(str)
    fs["season"] = fs["season"].astype(str)
    fs["nk"] = fs["player"].map(norm_name)
    log(f"fs_nba_base rows={len(fs):,} by_season_stat={fs.groupby(['season','stat']).size().to_dict()}")
    return fs


# ---------------------------------------------------------------------------
# Box logs: historical player_features + 2026-27 raw box JSONs (ET dates)
# ---------------------------------------------------------------------------
def _parse_min(v):
    if v is None:
        return 0.0
    s = str(v).strip()
    if not s or s in ("-", "0"):
        return 0.0
    if ":" in s:
        a, b = s.split(":", 1)
        try:
            return float(a) + float(b) / 60.0
        except Exception:
            return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


def _split_made(v):
    try:
        a, b = str(v).split("-")
        return float(a), float(b)
    except Exception:
        return np.nan, np.nan


def _parse_box_2026():
    files = {}
    for d in BOX_DIRS:
        for f in sorted(glob.glob(str(Path(d) / "*.json"))):
            gid = Path(f).stem
            if gid not in files:
                files[gid] = f
    rows = []
    team_rows = []
    for gid, f in files.items():
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        date_et = utc_to_et_date(o.get("date"))
        if not date_et:
            continue
        teams_meta = {}
        for t in o.get("teams", []) or []:
            tt = t.get("team", {})
            if tt.get("abbreviation"):
                teams_meta[tt["abbreviation"]] = t.get("homeAway")
        abbrevs = list(teams_meta.keys())
        if len(abbrevs) < 2:
            for pteam in o.get("players", []) or []:
                ab = (pteam.get("team") or {}).get("abbreviation")
                if ab and ab not in abbrevs:
                    abbrevs.append(ab)
        for tb in o.get("players", []) or []:
            team = (tb.get("team") or {}).get("abbreviation")
            if not team:
                continue
            opp = [x for x in abbrevs if x != team]
            opp = opp[0] if opp else None
            if not tb.get("statistics"):
                continue
            st = tb["statistics"][0]
            names = st.get("names") or []
            idx = {n: i for i, n in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete") or {}
                pid = str(ath.get("id", ""))
                if not pid:
                    continue
                name = ath.get("displayName") or ""
                pos = ((ath.get("position") or {}).get("abbreviation") or "").upper()[:1]
                if pos not in ("G", "F", "C"):
                    pos = "F"
                dnp = 1 if (a.get("didNotPlay") or a.get("stats") is None) else 0
                sv = a.get("stats") or []
                rec = dict(season_label="2026-27", gid=str(gid), date_et=date_et, pid=pid,
                           name=name, nk=norm_name(name), team=team, opp=opp, posg=pos,
                           starter=1 if a.get("starter") else 0, dnp=dnp, min=0.0, pts=0.0,
                           reb=0.0, ast=0.0, tov=0.0, stl=0.0, blk=0.0, fgm=0.0, fga=0.0,
                           tpm=0.0, tpa=0.0, ftm=0.0, fta=0.0, oreb=0.0, dreb=0.0, pf=0.0, pm=0.0)
                if not dnp and len(sv) > 0:
                    def gv(nm, j):
                        i = idx.get(nm, j)
                        return sv[i] if i < len(sv) else None
                    rec["min"] = _parse_min(gv("MIN", 0))
                    rec["pts"] = float(gv("PTS", 1) or 0)
                    fgm, fga = _split_made(gv("FG", 2)); tpm, tpa = _split_made(gv("3PT", 3))
                    ftm, fta = _split_made(gv("FT", 4))
                    rec.update(reb=float(gv("REB", 5) or 0), ast=float(gv("AST", 6) or 0),
                               tov=float(gv("TO", 7) or 0), stl=float(gv("STL", 8) or 0),
                               blk=float(gv("BLK", 9) or 0), oreb=float(gv("OREB", 10) or 0),
                               dreb=float(gv("DREB", 11) or 0), pf=float(gv("PF", 12) or 0),
                               pm=float(gv("+/-", 13) or 0),
                               fgm=fgm, fga=fga, tpm=tpm, tpa=tpa, ftm=ftm, fta=fta)
                    if rec["min"] <= 0:
                        rec["dnp"] = 1
                rows.append(rec)
    log(f"parsed 2026-27 box games={len(files):,} player_rows={len(rows):,}")
    return pd.DataFrame(rows)


def load_box_all(force=False):
    if BOX_CACHE.exists() and not force and os.environ.get("FBQ491_NO_CACHE") != "1":
        try:
            return pd.read_pickle(BOX_CACHE)
        except Exception as e:
            log(f"box cache read failed: {e}")
    log("building unified box logs (2023-26 player_features + 2026-27 raw box JSONs) ...")
    pf = pd.read_pickle(PF_PKL)
    pf = pf[pf["season"].isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    pf["season_label"] = pf["season"].map(smap)
    cols = ["season_label", "gid", "date", "pid", "team", "opp", "posg", "starter", "dnp",
            "min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
            "ftm", "fta", "oreb", "dreb", "pf", "pm"]
    pf = pf[cols].rename(columns={"date": "date_et"})
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date_et"] = pf["date_et"].astype(str)
    for c in ["min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
              "ftm", "fta", "oreb", "dreb", "pf", "pm"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["starter"] = pd.to_numeric(pf.get("starter"), errors="coerce").fillna(0).astype(int)
    pf["dnp"] = pd.to_numeric(pf.get("dnp"), errors="coerce").fillna(0).astype(int)
    pf.loc[pf["min"] <= 0, "dnp"] = 1
    pf["posg"] = pf["posg"].fillna("F").astype(str).str.upper().str[:1]
    pf.loc[~pf["posg"].isin(["G", "F", "C"]), "posg"] = "F"
    bx = _parse_box_2026()
    allb = pd.concat([pf, bx], ignore_index=True)
    allb = allb[allb["date_et"].notna() & allb["gid"].notna() & allb["pid"].notna()].copy()
    allb = allb.sort_values(["date_et", "gid"]).reset_index(drop=True)
    with open(BOX_CACHE, "wb") as fh:
        pd.to_pickle(allb, fh)
    log(f"unified box rows={len(allb):,} seasons={allb.groupby('season_label').size().to_dict()}")
    return allb


# ---------------------------------------------------------------------------
# Unified causal feature frame (strictly prior dates, box-score derived)
# ---------------------------------------------------------------------------
def _rolling_prior(df, group, cols, windows=(5, 10, 20), min_periods=2):
    """Add prior-game rolling means per group using shift(1) (strictly earlier games)."""
    out = df.copy()
    g = out.groupby(group, sort=False)
    for c in cols:
        s = pd.to_numeric(out[c], errors="coerce")
        out[c] = s
        for w in windows:
            out[f"{c}_{w}"] = g[c].transform(
                lambda x, w=w: x.shift(1).rolling(w, min_periods=min_periods).mean())
    return out


def build_feature_frame(box, fs_base):
    """Build per-(gid,pid) causal pre-tip feature frame for all seasons."""
    log("building causal feature frame ...")
    b = box.copy()
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype(int)
    b["min_c"] = b["min"].clip(lower=1.0)
    b["usage"] = (b["fga"] + 0.44 * b["fta"] + b["tov"]) / b["min_c"]
    b["ast36"] = 36.0 * b["ast"] / b["min_c"]
    b["pts36"] = 36.0 * b["pts"] / b["min_c"]
    b["tpm36"] = 36.0 * b["tpm"] / b["min_c"]
    b["date_dt"] = pd.to_datetime(b["date_et"], errors="coerce")
    b["date_ord"] = b["date_dt"].map(lambda d: d.toordinal() if pd.notna(d) else np.nan)

    # Player name map for historical rows (pid -> player name from fs_nba_base).
    pmap = fs_base.drop_duplicates("pid").set_index("pid")["player"].to_dict()
    if "name" not in b.columns:
        b["name"] = b["pid"].map(pmap)
    else:
        b["name"] = b["name"].where(b["name"].notna() & (b["name"].astype(str).str.len() > 0),
                                      b["pid"].map(pmap))
    b["nk"] = b["name"].map(norm_name)

    # ---- Team-game aggregates (played rows only) ----
    pl = b[b["played"] == 1].copy()
    tg = pl.groupby(["season_label", "gid", "date_et", "team", "opp"], as_index=False).agg(
        t_pts=("pts", "sum"), t_ast=("ast", "sum"), t_fgm=("fgm", "sum"),
        t_fga=("fga", "sum"), t_fg3a=("tpa", "sum"), t_tpm=("tpm", "sum"),
        t_fta=("fta", "sum"), t_ftm=("ftm", "sum"), t_tov=("tov", "sum"),
        t_stl=("stl", "sum"), t_blk=("blk", "sum"), t_oreb=("oreb", "sum"),
        t_dreb=("dreb", "sum"), t_min=("min", "sum"))
    tg["t_poss"] = tg["t_fga"] + 0.44 * tg["t_fta"] - tg["t_oreb"] + tg["t_tov"]
    tg["t_pace"] = 48.0 * tg["t_poss"] / (tg["t_min"] / 5.0).clip(lower=1.0)
    tg["t_ast_per_fgm"] = tg["t_ast"] / tg["t_fgm"].clip(lower=1.0)
    tg["t_tpa_rate"] = tg["t_fg3a"] / tg["t_fga"].clip(lower=1.0)

    # Attach team totals to player rows for per-game shares (used only in prior windows).
    b = b.merge(tg[["gid", "team", "t_pts", "t_ast", "t_min", "t_poss", "t_pace"]],
                on=["gid", "team"], how="left")
    b["ast_share"] = b["ast"] / b["t_ast"].clip(lower=1.0)
    b["pts_share"] = b["pts"] / b["t_pts"].clip(lower=1.0)
    b["min_share"] = b["min"] / b["t_min"].clip(lower=1.0)
    pl = b[b["played"] == 1].copy()

    # ---- Team defensive/offensive prior-10 rolling profile ----
    opp_side = tg[["gid", "team", "t_pts", "t_ast", "t_fgm", "t_fga", "t_fg3a",
                   "t_fta", "t_tov", "t_poss", "t_pace", "t_stl"]].copy()
    opp_side = opp_side.rename(columns={c: "o_" + c for c in opp_side.columns if c not in ("gid", "team")})
    tr = tg[["season_label", "gid", "date_et", "team", "opp"]].merge(
        opp_side, left_on=["gid", "opp"], right_on=["gid", "team"], how="left", suffixes=("", "_o"))
    tr = tr.drop(columns=[c for c in tr.columns if c == "team_o"], errors="ignore")
    tr["def_pts_per100"] = 100.0 * tr["o_t_pts"] / tr["o_t_poss"].clip(lower=1.0)
    tr["def_ast_per_fgm"] = tr["o_t_ast"] / tr["o_t_fgm"].clip(lower=1.0)
    tr["def_tpa_rate"] = tr["o_t_fg3a"] / tr["o_t_fga"].clip(lower=1.0)
    tr["def_fta_rate"] = tr["o_t_fta"] / tr["o_t_fga"].clip(lower=1.0) if "o_t_fta" in tr.columns else np.nan
    tr["def_tov_forced100"] = 100.0 * tr["o_t_tov"] / tr["o_t_poss"].clip(lower=1.0)
    own = tg[["gid", "team", "t_pace", "t_ast_per_fgm", "t_tpa_rate", "t_poss", "t_stl"]]
    tr = tr.merge(own, on=["gid", "team"], how="left", suffixes=("", "_own"))
    tr["def_stl100"] = 100.0 * tr["t_stl"] / tr["t_poss"].clip(lower=1.0)
    tr["team_pace"] = tr["t_pace_own"] if "t_pace_own" in tr.columns else tr["t_pace"]
    tr["team_ast_per_fgm"] = tr["t_ast_per_fgm_own"] if "t_ast_per_fgm_own" in tr.columns else tr["t_ast_per_fgm"]
    tr["team_tpa_rate"] = tr["t_tpa_rate_own"] if "t_tpa_rate_own" in tr.columns else tr["t_tpa_rate"]
    tr = tr.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    roll_cols = ["def_stl100", "def_tov_forced100", "def_ast_per_fgm", "def_tpa_rate",
                 "def_fta_rate", "def_pts_per100", "def_pace_o" if "def_pace_o" in tr.columns else "t_pace",
                 "team_pace", "team_ast_per_fgm", "team_tpa_rate"]
    roll_cols = [c for c in dict.fromkeys(roll_cols) if c in tr.columns]
    g_tr = tr.groupby("team", sort=False)
    for c in roll_cols:
        tr[c] = pd.to_numeric(tr[c], errors="coerce")
        tr[f"{c}_r10"] = g_tr[c].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    # Causal cross-sectional z-score by date (strictly prior dates for scaling).
    zsrc = {}
    for c in ["def_stl100_r10", "def_tov_forced100_r10", "def_ast_per_fgm_r10",
              "def_tpa_rate_r10", "def_pts_per100_r10"]:
        if c not in tr.columns:
            continue
        dd = tr.groupby("date_et")[c].agg(["mean", "std"]).sort_index()
        pm = dd["mean"].shift(1).expanding().mean()
        ps = dd["std"].shift(1).expanding().mean()
        m = tr["date_et"].map(pm)
        s = tr["date_et"].map(ps)
        zsrc[c] = ((tr[c] - m) / s.replace(0, np.nan)).fillna(0.0)
    tr["blitz_z"] = np.mean([zsrc[c].to_numpy(float) for c in zsrc], axis=0) if zsrc else 0.0
    tr["blitz_press_z"] = np.mean([zsrc[c].to_numpy(float) for c in
                                   ["def_stl100_r10", "def_tov_forced100_r10"] if c in zsrc], axis=0) \
        if any(c in zsrc for c in ["def_stl100_r10", "def_tov_forced100_r10"]) else 0.0
    keep_tr = ["gid", "team", "blitz_z", "blitz_press_z"] + [f"{c}_r10" for c in roll_cols]
    trk = tr[keep_tr].copy()
    trk = trk.rename(columns={c: "tm_" + c for c in trk.columns if c not in ("gid", "team")})
    tr_opp = trk.rename(columns={c: "opp_" + c.replace("tm_", "") for c in trk.columns if c not in ("gid", "team")})
    tr_opp = tr_opp.rename(columns={"gid": "gid", "team": "opp_team_key"})

    # ---- Player prior rolling features (played rows only, shift(1)) ----
    p = pl.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    pg = p.groupby("pid", sort=False)
    stat_cols = ["min", "pts", "ast", "tpm", "tov", "stl", "fga", "fta", "usage",
                 "ast36", "pts36", "ast_share", "pts_share", "min_share"]
    for c in stat_cols:
        p[c] = pd.to_numeric(p[c], errors="coerce")
        for w in (5, 10, 20):
            p[f"{c}_{w}"] = pg[c].transform(
                lambda x, w=w: x.shift(1).rolling(w, min_periods=2).mean())
    for c in ["pts", "ast", "min"]:
        p[f"{c}_sd10"] = pg[c].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std())
    p["n_prior_games"] = pg.cumcount()
    prev_date = pg["date_ord"].shift(1)
    p["rest_days"] = (p["date_ord"] - prev_date).clip(lower=0)
    p["b2b"] = (p["rest_days"] <= 1.0).astype(float)
    # games_last7 per player
    gl7 = np.zeros(len(p))
    for pid, idx in pg.groups.items():
        ix = np.asarray(list(idx))
        ords = p.loc[ix, "date_ord"].to_numpy(float)
        for j in range(len(ix)):
            d = ords[j]
            if np.isfinite(d):
                gl7[ix[j]] = float(np.sum((ords[:j] >= d - 7) & (ords[:j] < d)))
    p["games_last7"] = gl7
    p["position_group"] = p["posg"]

    # ---- Vacancy / previous-game absence features per team-game ----
    played_map = {}
    team_game_meta = []
    for (gid, team), grp in pl.groupby(["gid", "team"], sort=False):
        played_map[(gid, team)] = set(grp["pid"].astype(str))
    team_tl = tg[["season_label", "gid", "date_et", "team"]].sort_values(["team", "date_et", "gid"])
    vac_rows = []
    for team, grp in team_tl.groupby("team", sort=False):
        games = grp.reset_index(drop=True)
        for k in range(1, len(games)):
            gid = str(games.loc[k, "gid"]); date_et = str(games.loc[k, "date_et"])
            gid_p = str(games.loc[k - 1, "gid"])
            played_p = played_map.get((gid_p, team), set())
            rec = dict(gid=gid, team=team, vac_min_prev=np.nan, vac_ast_prev=np.nan,
                       vac_pts_prev=np.nan, vac_usg_prev=np.nan, vac_n_prev=0.0,
                       vac_star_out_prev=0.0, vac_c_out_prev=0.0, vac_big_ast_prev=0.0,
                       vac_big_min_prev=0.0)
            if k >= 2:
                gid_p2 = str(games.loc[k - 2, "gid"])
                played_p2 = played_map.get((gid_p2, team), set())
                absent = played_p2 - played_p
                if absent:
                    p2 = pl[(pl["gid"] == gid_p2) & (pl["team"] == team)].copy()
                    p2["pid"] = p2["pid"].astype(str)
                    if len(p2):
                        top2 = set(p2.nlargest(2, "usage")["pid"].astype(str))
                        ab = p2[p2["pid"].isin(absent)]
                        if len(ab):
                            rec["vac_min_prev"] = float(ab["min"].sum() / 240.0)
                            rec["vac_ast_prev"] = float(ab["ast"].sum() / max(p2["ast"].sum(), 1.0))
                            rec["vac_pts_prev"] = float(ab["pts"].sum() / max(p2["pts"].sum(), 1.0))
                            rec["vac_usg_prev"] = float((ab["usage"] * ab["min"]).sum() / max(ab["min"].sum(), 1.0))
                            rec["vac_n_prev"] = float(ab["pid"].nunique())
                            rec["vac_star_out_prev"] = float(ab["pid"].isin(top2).any())
                            rec["vac_c_out_prev"] = float(ab["posg"].isin(["C"]).any())
                            abig = ab[ab["posg"].isin(["C", "F"])]
                            rec["vac_big_ast_prev"] = float(abig["ast"].sum() / max(p2["ast"].sum(), 1.0))
                            rec["vac_big_min_prev"] = float(abig["min"].sum() / 240.0)
            vac_rows.append(rec)
            team_game_meta.append(dict(gid=gid, team=team, played_prev=played_p,
                                       played_prev2=(played_map.get((str(games.loc[k - 2, "gid"]), team), set()) if k >= 2 else set())))
    vac = pd.DataFrame(vac_rows)
    vmeta = pd.DataFrame([d for d in team_game_meta])
    # Per-player missed_prev_game / first_back using team-game play sets.
    miss_map = {}
    for d in team_game_meta:
        miss_map[(d["gid"], d["team"])] = (d["played_prev"], d["played_prev2"])
    b["pid_s"] = b["pid"].astype(str)
    miss_prev = np.zeros(len(b)); first_back = np.zeros(len(b))
    for i, (gid, team, pid) in enumerate(zip(b["gid"].astype(str), b["team"].astype(str), b["pid_s"])):
        mm = miss_map.get((gid, team))
        if mm is None:
            miss_prev[i] = 0.0; first_back[i] = 0.0
        else:
            pp, pp2 = mm
            mp = 1.0 if pid not in pp else 0.0
            miss_prev[i] = mp
            first_back[i] = 1.0 if (mp > 0 and pid in pp2) else 0.0
    b["missed_prev_game"] = miss_prev
    b["first_back"] = first_back
    # return_min_lift: prior mean min in first_back games minus overall prior min10 (causal)
    b = b.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    bg = b.groupby("pid", sort=False)
    b["_fb_min"] = b["min"] * b["first_back"]
    fb_min_sum = bg["_fb_min"].transform(lambda x: x.shift(1).cumsum())
    fb_cnt = bg["first_back"].transform(lambda x: x.shift(1).cumsum())
    prior_min_mean = bg["min"].transform(lambda x: x.shift(1).cumsum()) / bg.cumcount().clip(lower=1)
    b["return_min_lift"] = np.where(fb_cnt > 0, fb_min_sum / fb_cnt.clip(lower=1) - prior_min_mean, 0.0)
    b = b.drop(columns=["_fb_min"])

    # ---- Merge player rolling + team rolling + vacancy onto every box row ----
    p_merge_cols = ["gid", "pid"] + [c for c in p.columns if re.search(r"_(?:5|10|20)$", c)] + [
        "pts_sd10", "ast_sd10", "min_sd10", "n_prior_games", "rest_days", "b2b", "games_last7"]
    p_merge_cols = list(dict.fromkeys(p_merge_cols))
    f = b.merge(p[p_merge_cols], on=["gid", "pid"], how="left")
    # current-team prior profile + opponent prior defensive profile
    tmcols = [c for c in trk.columns if c not in ("gid", "team")]
    f = f.merge(trk, on=["gid", "team"], how="left")
    oppcols = [c for c in tr_opp.columns if c not in ("gid", "opp_team_key")]
    f = f.merge(tr_opp, left_on=["gid", "opp"], right_on=["gid", "opp_team_key"], how="left")
    f = f.drop(columns=["opp_team_key"], errors="ignore")
    # rename own/opp profile columns to readable names
    ren = {}
    for c in tmcols:
        if c.startswith("tm_"):
            base = c[3:]
            if base.startswith("def_stl100_r10"): ren[c] = "team_def_stl100_10"
            elif base.startswith("def_tov_forced100_r10"): ren[c] = "team_def_tovforced100_10"
            elif base.startswith("def_ast_per_fgm_r10"): ren[c] = "team_allow_ast_per_fgm_10"
            elif base.startswith("def_tpa_rate_r10"): ren[c] = "team_allow_tpa_rate_10"
            elif base.startswith("def_pts_per100_r10"): ren[c] = "team_def_pts_per100_10"
            elif base.startswith("team_pace_r10"): ren[c] = "team_pace_10"
            elif base.startswith("team_ast_per_fgm_r10"): ren[c] = "team_ast_per_fgm_10"
            elif base.startswith("team_tpa_rate_r10"): ren[c] = "team_tpa_rate_10"
            elif base == "blitz_z": ren[c] = "team_blitz_z"
            elif base == "blitz_press_z": ren[c] = "team_blitz_press_z"
    f = f.rename(columns=ren)
    ren2 = {}
    for c in oppcols:
        base = c[4:] if c.startswith("opp_") else c
        if base.startswith("def_stl100_r10"): ren2[c] = "opp_def_stl100_10"
        elif base.startswith("def_tov_forced100_r10"): ren2[c] = "opp_def_tovforced100_10"
        elif base.startswith("def_ast_per_fgm_r10"): ren2[c] = "opp_allow_ast_per_fgm_10"
        elif base.startswith("def_tpa_rate_r10"): ren2[c] = "opp_allow_tpa_rate_10"
        elif base.startswith("def_pts_per100_r10"): ren2[c] = "opp_def_pts_per100_10"
        elif base.startswith("def_fta_rate_r10"): ren2[c] = "opp_allow_fta_rate_10"
        elif base.startswith("team_pace_r10"): ren2[c] = "opp_pace_10"
        elif base.startswith("team_ast_per_fgm_r10"): ren2[c] = "opp_ast_per_fgm_10"
        elif base.startswith("team_tpa_rate_r10"): ren2[c] = "opp_tpa_rate_10"
        elif base == "blitz_z": ren2[c] = "opp_blitz_z"
        elif base == "blitz_press_z": ren2[c] = "opp_blitz_press_z"
    f = f.rename(columns=ren2)
    if len(vac):
        f = f.merge(vac, on=["gid", "team"], how="left")
        for c in ["vac_min_prev", "vac_ast_prev", "vac_pts_prev", "vac_usg_prev",
                  "vac_n_prev", "vac_star_out_prev", "vac_c_out_prev",
                  "vac_big_ast_prev", "vac_big_min_prev"]:
            if c in f.columns:
                f[c] = pd.to_numeric(f[c], errors="coerce").fillna(0.0)
    else:
        for c in ["vac_min_prev", "vac_ast_prev", "vac_pts_prev", "vac_usg_prev", "vac_n_prev",
                  "vac_star_out_prev", "vac_c_out_prev", "vac_big_ast_prev", "vac_big_min_prev"]:
            f[c] = 0.0
    f = _add_creative(f)
    log(f"feature frame rows={len(f):,} cols={f.shape[1]} seasons={f.groupby('season_label').size().to_dict()}")
    return f


def _add_creative(f):
    f = f.copy()
    posg = f["posg"].astype(str).str.upper().str[:1]
    f["is_g"] = (posg == "G").astype(float)
    f["is_f"] = (posg == "F").astype(float)
    f["is_c"] = (posg == "C").astype(float)
    f["is_big"] = posg.isin(["C", "F"]).astype(float)
    def col(name, default=np.nan):
        if name in f.columns:
            return pd.to_numeric(f[name], errors="coerce")
        return pd.Series(default, index=f.index, dtype=float)
    min10 = col("min_10"); usage10 = col("usage_10"); ast36_5 = col("ast36_5"); ast36_10 = col("ast36_10")
    ast36_20 = col("ast36_20"); pts36_5 = col("pts36_5"); pts36_10 = col("pts36_10")
    pts36_20 = col("pts36_20")
    star = ((min10 >= 31.0) | (usage10 >= 0.60)).fillna(False)
    f["star_prior"] = star.astype(float)
    f["sec_creator"] = ((~star) & (ast36_10 >= 2.5)).astype(float)
    f["sr_big_pts"] = col("is_big") * pts36_5
    f["sr_big_ast"] = col("is_big") * ast36_5
    f["sr_big_pts_spike"] = col("is_big") * (pts36_5 - pts36_20)
    f["sr_big_ast_spike"] = col("is_big") * (ast36_5 - ast36_20)
    f["sec_ast_spike"] = col("sec_creator") * (ast36_5 - ast36_20)
    f["blitz_x_big_ast"] = col("opp_blitz_z").fillna(0.0) * col("is_big") * ast36_10
    f["blitz_x_big_pts"] = col("opp_blitz_z").fillna(0.0) * col("is_big") * pts36_10
    f["blitz_x_sec_ast"] = col("opp_blitz_z").fillna(0.0) * col("sec_creator") * ast36_10
    f["blitz_x_sr_big_pts"] = col("opp_blitz_z").fillna(0.0) * col("is_big") * (pts36_5 - pts36_20)
    f["blitz_x_sr_big_ast"] = col("opp_blitz_z").fillna(0.0) * col("is_big") * (ast36_5 - ast36_20)
    f["blitz_x_sec_ast_spike"] = col("opp_blitz_z").fillna(0.0) * col("sec_creator") * (ast36_5 - ast36_20)
    f["is_big_x_vac_min"] = col("is_big") * col("vac_min_prev").fillna(0.0)
    f["is_big_x_vac_ast"] = col("is_big") * col("vac_ast_prev").fillna(0.0)
    f["sec_x_vac_min"] = col("sec_creator") * col("vac_min_prev").fillna(0.0)
    f["blitz_x_vac_big_ast"] = col("opp_blitz_z").fillna(0.0) * col("is_big") * col("vac_ast_prev").fillna(0.0)
    f["opp_ast_x_big"] = col("opp_allow_ast_per_fgm_10").fillna(0.0) * col("is_big")
    # composite blitz/trap pressure indicator
    f["blitz_trap_env"] = ((col("opp_blitz_z").fillna(0.0) >= 0.25) |
                           (col("vac_min_prev").fillna(0.0) >= 0.08)).astype(float)
    return f


FEAT_SETS = {
    "hist": [
        "min_5", "min_10", "min_20", "pts_5", "pts_10", "pts_20", "ast_5", "ast_10", "ast_20",
        "ast36_5", "ast36_10", "ast36_20", "pts36_5", "pts36_10", "pts36_20",
        "tpm_10", "tov_10", "stl_10", "fga_10", "fta_10", "usage_10",
        "ast_share_10", "pts_share_10", "min_share_10", "pts_sd10", "ast_sd10", "min_sd10",
        "n_prior_games", "rest_days", "b2b", "games_last7",
        "team_pace_10", "team_ast_per_fgm_10", "team_tpa_rate_10",
        "opp_pace_10", "opp_ast_per_fgm_10", "opp_tpa_rate_10",
        "is_g", "is_f", "is_c", "starter",
    ],
    "blitz": [
        "opp_blitz_z", "opp_blitz_press_z", "opp_def_stl100_10",
        "opp_def_tovforced100_10", "opp_allow_ast_per_fgm_10", "opp_allow_tpa_rate_10",
        "opp_allow_fta_rate_10", "opp_def_pts_per100_10",
    ],
    "pos": [
        "is_big", "sec_creator", "star_prior", "vac_min_prev", "vac_ast_prev", "vac_pts_prev",
        "vac_usg_prev", "vac_n_prev", "vac_star_out_prev", "vac_c_out_prev",
        "vac_big_ast_prev", "vac_big_min_prev", "missed_prev_game", "first_back",
        "return_min_lift", "is_big_x_vac_min", "is_big_x_vac_ast", "sec_x_vac_min", "opp_ast_x_big",
    ],
    "creative": [
        "sr_big_pts", "sr_big_ast", "sr_big_pts_spike", "sr_big_ast_spike", "sec_ast_spike",
        "blitz_x_big_ast", "blitz_x_big_pts", "blitz_x_sec_ast", "blitz_x_sr_big_pts",
        "blitz_x_sr_big_ast", "blitz_x_sec_ast_spike", "blitz_x_vac_big_ast", "blitz_trap_env",
    ],
}
FEAT_GROUPS = {
    "hist": FEAT_SETS["hist"],
    "blitz": FEAT_SETS["hist"] + FEAT_SETS["blitz"],
    "pos": FEAT_SETS["hist"] + FEAT_SETS["blitz"] + FEAT_SETS["pos"],
    "full": FEAT_SETS["hist"] + FEAT_SETS["blitz"] + FEAT_SETS["pos"] + FEAT_SETS["creative"],
}


# ---------------------------------------------------------------------------
# Historical alt-rung panel
# ---------------------------------------------------------------------------
def add_feature_cols(f, feats_df, on_left=None, on_right=None):
    allf = [c for c in dict.fromkeys([x for g in FEAT_GROUPS.values() for x in g]) if c != "min"]
    keep = ["gid", "pid", "posg"] + [c for c in allf if c in feats_df.columns]
    ff = feats_df[list(dict.fromkeys(keep))].copy()
    ff = ff.drop_duplicates(["gid", "pid"])
    return f


def build_hist_panel(fs_base, odds, feats):
    log("building historical alt-rung panel (odds_hist real-vig consensus x fs_nba_base x causal features) ...")
    close = odds["close"].copy()
    fs = fs_base.rename(columns={"line": "main_line"}).copy()
    m = fs.merge(close, on=["stat", "nk", "date_et"], how="inner", suffixes=("", "_odd"))
    m["is_alt"] = (np.abs(m["line"].to_numpy(float) - m["main_line"].to_numpy(float)) > 1e-6)
    m = m[m["is_alt"]].copy()
    allf = [c for c in dict.fromkeys([x for g in FEAT_GROUPS.values() for x in g]) if c != "min"]
    feat_keep = ["gid", "pid", "posg" if "posg" in feats.columns else "is_c"] + \
                [c for c in allf if c in feats.columns]
    feat_keep = list(dict.fromkeys(feat_keep))
    ff = feats[feat_keep].drop_duplicates(["gid", "pid"]).copy()
    m = m.drop(columns=[c for c in ["posg_pf"] if c in m.columns], errors="ignore")
    m = m.merge(ff, on=["gid", "pid"], how="left", suffixes=("", "_f"))
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m["season_label"] = m["season"].astype(str)
    m["y_yes"] = (m["actual"].to_numpy(float) >= m["N"].to_numpy(int)).astype(float)
    m["market_logit"] = logit(m["market_p_close"])
    m = m[(m["market_p_close"] > 0.002) & (m["market_p_close"] < 0.998)
          & (m["N"] >= 1) & (m["N"] <= 70) & m["actual"].notna()].copy()
    m["band35_70"] = ((m["market_p_close"] >= 0.35 - 1e-9) &
                      (m["market_p_close"] <= 0.70 + 1e-9)).astype(int)
    log(f"hist alt panel rows={len(m):,} by season/stat={m.groupby(['season_label','stat']).size().to_dict()} "
        f"band35_70={m.groupby(['season_label','stat'])['band35_70'].sum().to_dict()} "
        f"feat_cov={float(m['pts_10'].notna().mean() if 'pts_10' in m.columns else 0):.3f}")
    return m


# ---------------------------------------------------------------------------
# Models: NB2 count GLM, residual-over-market logit, HistGradientBoosting
# ---------------------------------------------------------------------------
def fit_feature_scaler(df, feats):
    med = {}; mean = {}; std = {}
    for f in feats:
        s = pd.to_numeric(df[f], errors="coerce") if f in df.columns else pd.Series(np.nan, index=df.index)
        arr = s.to_numpy(float)
        m = float(np.nanmedian(arr)) if np.isfinite(arr).any() else 0.0
        x = s.fillna(m).to_numpy(float)
        mu = float(x.mean()) if len(x) else 0.0
        sd = float(x.std(ddof=0)) if len(x) else 1.0
        sd = sd if sd > 1e-8 else 1.0
        med[f] = m; mean[f] = mu; std[f] = sd
    return dict(medians=med, means=mean, stds=std)


def apply_feature_scaler(df, feats, scaler):
    cols = []
    for f in feats:
        if f in df.columns:
            s = pd.to_numeric(df[f], errors="coerce")
        else:
            s = pd.Series(np.nan, index=df.index)
        x = s.fillna(scaler["medians"].get(f, 0.0)).to_numpy(float)
        z = (x - scaler["means"].get(f, 0.0)) / scaler["stds"].get(f, 1.0)
        cols.append(np.clip(z, -5.0, 5.0))
    return np.column_stack(cols) if cols else np.zeros((len(df), 0))


def compute_mu_base(df, stat, league_mean, k=3.0):
    col_prior = "pts_10" if stat == "pts" else "ast_10"
    prior = pd.to_numeric(df[col_prior], errors="coerce").to_numpy(float) if col_prior in df.columns else np.full(len(df), np.nan)
    n = pd.to_numeric(df["n_prior_games"], errors="coerce").fillna(0).to_numpy(float) if "n_prior_games" in df.columns else np.zeros(len(df))
    n = np.clip(n, 0.0, 10.0)
    prior = np.where(np.isfinite(prior) & (prior > 0), prior, league_mean)
    mu = (n * prior + k * league_mean) / (n + k)
    return np.clip(mu, 0.05, 45.0)


def fit_glm_mu(X, y, offset, l2=2.0):
    y = np.asarray(y, float); offset = np.asarray(offset, float)
    p = X.shape[1]

    def obj(b):
        eta = np.clip(offset + X @ b, math.log(0.02), math.log(60.0))
        mu = np.exp(eta)
        nll = float(np.sum(mu - y * eta) + 0.5 * l2 * np.sum(b * b))
        grad = X.T @ (mu - y) + l2 * b
        return nll, grad

    res = minimize(obj, np.zeros(p), jac=True, method="L-BFGS-B",
                   options={"maxiter": 150, "ftol": 1e-9})
    return res.x.astype(float)


def fit_nb2_alpha(y, mu):
    from scipy.optimize import minimize_scalar
    y = np.asarray(y, float); mu = np.clip(np.asarray(mu, float), 0.02, None)

    def nll(loga):
        a = math.exp(np.clip(loga, -10.0, 2.0))
        r = 1.0 / a
        p = r / (r + mu)
        return float(-np.sum(nbinom.logpmf(y, r, p)))

    res = minimize_scalar(nll, bounds=(math.log(1e-4), math.log(5.0)), method="bounded",
                          options={"xatol": 1e-4, "maxiter": 60})
    return float(math.exp(res.x))


def nb2_sf(N, mu, alpha):
    N = np.asarray(N, float); mu = np.clip(np.asarray(mu, float), 0.02, 60.0)
    a = float(np.clip(alpha, 1e-4, 5.0))
    r = 1.0 / a
    p = r / (r + mu)
    return np.clip(nbinom.sf(N - 1.0, r, p), 1e-6, 1.0 - 1e-6)


def fit_resid_logit(X, y, offset, l2=5.0):
    y = np.asarray(y, float); offset = np.asarray(offset, float)
    p = X.shape[1]

    def obj(theta):
        b0 = theta[0]; w = theta[1:]
        eta = offset + b0 + X @ w
        nll = float(np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * l2 * np.sum(w * w))
        pr = expit(eta)
        grad = np.empty_like(theta)
        grad[0] = float(np.sum(pr - y))
        grad[1:] = X.T @ (pr - y) + l2 * w
        return nll, grad

    res = minimize(obj, np.zeros(p + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 200, "ftol": 1e-9})
    return res.x.astype(float)


def predict_resid_logit(X, offset, theta):
    eta = offset + theta[0] + X @ theta[1:]
    return np.clip(expit(eta), 1e-6, 1.0 - 1e-6)


def fit_hgb(df, feats, market_logit):
    from sklearn.ensemble import HistGradientBoostingClassifier
    cols = list(feats) + ["market_logit"]
    X = pd.DataFrame(index=df.index)
    for c in feats:
        X[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    X["market_logit"] = market_logit
    y = df["_y"].to_numpy(int) if "_y" in df.columns else df["y_yes"].to_numpy(int)
    clf = HistGradientBoostingClassifier(max_iter=120, learning_rate=0.05, max_leaf_nodes=15,
                                         min_samples_leaf=40, l2_regularization=1.0,
                                         early_stopping=False, random_state=SEED)
    clf.fit(X.to_numpy(float), y)
    return dict(clf=clf, features=cols)


def predict_hgb(fit, df, feats, market_logit):
    cols = list(feats) + ["market_logit"]
    X = pd.DataFrame(index=df.index)
    for c in feats:
        X[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    X["market_logit"] = market_logit
    return np.clip(fit["clf"].predict_proba(X.to_numpy(float))[:, 1], 1e-6, 1.0 - 1e-6)


def fit_all_models(train, stat):
    y = train["actual"].to_numpy(float)
    league_mean = float(train["actual"].mean())
    mu_base = compute_mu_base(train, stat, league_mean)
    out = dict(stat=stat, league_mean=league_mean, feats={}, nb2={}, resid={}, hgb={})
    ybin = (train["actual"].to_numpy(float) >= train["N"].to_numpy(int)).astype(float)
    mlog = np.asarray(logit(train["market_p_close"]), float)
    tr = train.copy(); tr["_y"] = ybin
    for grp, feats in FEAT_GROUPS.items():
        feats_c = [c for c in feats if c != "min"]
        out["feats"][grp] = feats_c
        scaler = fit_feature_scaler(train, feats_c)
        X = apply_feature_scaler(train, feats_c, scaler)
        beta = fit_glm_mu(X, y, np.log(mu_base), l2=2.0)
        mu_glm = np.clip(np.exp(np.log(mu_base) + X @ beta), 0.02, 60.0)
        alpha = fit_nb2_alpha(y, mu_glm)
        out["nb2"][grp] = dict(scaler=scaler, beta=beta, alpha=alpha)
        th = fit_resid_logit(X, ybin, mlog, l2=5.0)
        out["resid"][grp] = dict(scaler=scaler, theta=th)
        hfit = fit_hgb(tr, feats_c, mlog)
        out["hgb"][grp] = hfit
    return out


def predict_all_models(fit, df, stat, market_col="market_p_close"):
    mu_base = compute_mu_base(df, stat, fit["league_mean"])
    ybin = (df["actual"].to_numpy(float) >= df["N"].to_numpy(int)).astype(float) if "actual" in df.columns else np.zeros(len(df))
    mkt = pd.to_numeric(df[market_col], errors="coerce").to_numpy(float)
    mlog = logit(mkt)
    tmp = df.copy(); tmp["_y"] = ybin
    out = {}
    for grp, feats in fit["feats"].items():
        nb = fit["nb2"][grp]
        X = apply_feature_scaler(df, feats, nb["scaler"])
        mu = np.clip(np.exp(np.log(mu_base) + X @ nb["beta"]), 0.02, 60.0)
        out[f"p_NB2_{grp}"] = nb2_sf(df["N"].to_numpy(float), mu, nb["alpha"])
        rs = fit["resid"][grp]
        Xr = apply_feature_scaler(df, feats, rs["scaler"])
        out[f"p_ResidLogit_{grp}"] = predict_resid_logit(Xr, mlog, rs["theta"])
        out[f"p_HGB_{grp}"] = predict_hgb(fit["hgb"][grp], tmp, feats, mlog)
    return out


PRIMARY_MODELS = [("NB2", "full"), ("ResidLogit", "full"), ("HGB", "full")]
ALL_GRPS = ["hist", "blitz", "pos", "full"]


def loss_vals(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def add_delta_test(part, family, kind, stat, fold, model, metric, band, baseline,
                   delta, clusters, extra=None):
    delta = np.asarray(delta, float)
    if len(delta) < MIN_CELL_N:
        return
    for cl_name, cl_vec in clusters:
        bd = boot_delta(delta, cl_vec, seed=next_seed())
        rec = dict(
            id=f"{part}|{stat}|{fold}|{model}|{metric}|{band}|{baseline}|{cl_name}",
            part=part, family=family, kind=kind, stat=stat, fold=fold, model=model,
            metric=metric, band=band, baseline=baseline, cluster=cl_name,
            n=int(len(delta)), delta=float(np.mean(delta)), ci=bd["ci"],
            p_value=bd["p_two"], p_improve=bd["p_improve"], n_clusters=bd["n_clusters"],
            status="ok")
        if extra:
            rec.update(extra)
        TESTS.append(rec)


def run_hist_eval(panel):
    log("=== Historical OOS evaluation F1/F2 (alt rungs, vs B1_market_close) ===")
    summaries = []
    for stat in ["pts", "ast"]:
        sp = panel[panel["stat"] == stat].copy()
        for fold in FOLDS:
            tr = sp[sp["season_label"].isin(fold["train"])].copy()
            te = sp[sp["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
            fit = fit_all_models(tr, stat)
            preds = predict_all_models(fit, te, stat, market_col="market_p_close")
            for k, v in preds.items():
                te[k] = v
            if "p_NB2_full" not in te.columns:
                continue
            y = te["y_yes"].to_numpy(float)
            gid = te["gid"].astype(str).to_numpy()
            date = te["date_et"].astype(str).to_numpy()
            mkt = te["market_p_close"].to_numpy(float)
            bands = {"all_alt": np.ones(len(te), dtype=bool),
                     "band35_70": ((mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9))}
            for model_name in ["NB2", "ResidLogit", "HGB"]:
                for grp in ALL_GRPS:
                    pcol = f"p_{model_name}_{grp}"
                    p_mod = te[pcol].to_numpy(float)
                    model = f"{model_name}_{grp}"
                    for band, mask in bands.items():
                        if int(mask.sum()) < MIN_CELL_N:
                            continue
                        cls = [("gid", gid[mask]), ("date", date[mask])]
                        for metric in ["brier", "logloss"]:
                            delta = (loss_vals(p_mod[mask], y[mask], metric)
                                     - loss_vals(mkt[mask], y[mask], metric))
                            add_delta_test("hist", f"hist_{metric}", "score", stat, fold["name"],
                                           model, metric, band, "B1_market_close", delta, cls,
                                           extra=dict(n_dates=int(len(set(date[mask]))),
                                                      n_games=int(len(set(gid[mask])))))
            m35 = bands["band35_70"]
            summ = dict(stat=stat, fold=fold["name"], n_train=int(len(tr)), n_test=int(len(te)),
                        n_gid_overlap=int(overlap), n_band35_70=int(m35.sum()),
                        n_games_test=int(te["gid"].nunique()),
                        hit_rate_test=float(y.mean()), market_mean=float(mkt.mean()),
                        market_brier=float(np.mean((mkt - y) ** 2)),
                        market_logloss=float(np.mean(loss_vals(mkt, y, "logloss"))))
            for model_name in ["NB2", "ResidLogit", "HGB"]:
                pcol = f"p_{model_name}_full"
                pm = te[pcol].to_numpy(float)
                summ[f"brier_{model_name}_full"] = float(np.mean((pm - y) ** 2))
                summ[f"brier_{model_name}_full_band35_70"] = float(np.mean((pm[m35] - y[m35]) ** 2)) if m35.sum() else None
                summ[f"brier_market_band35_70"] = float(np.mean((mkt[m35] - y[m35]) ** 2)) if m35.sum() else None
            # B1_cont diagnostic (Gaussian from prior mean/sd)
            sdcol = "pts_sd10" if stat == "pts" else "ast_sd10"
            if sdcol in te.columns:
                from scipy.stats import norm
                mu_b = compute_mu_base(te, stat, fit["league_mean"])
                sd_b = pd.to_numeric(te[sdcol], errors="coerce").fillna(
                    float(pd.to_numeric(tr[sdcol], errors="coerce").median())).to_numpy(float)
                sd_b = np.clip(sd_b, 0.8, 30.0)
                p_cont = 1.0 - norm.cdf(te["N"].to_numpy(float) - 0.5, loc=mu_b, scale=sd_b)
                summ["brier_B1_cont"] = float(np.mean((p_cont - y) ** 2))
            summaries.append(summ)
            log(f"  {stat} {fold['name']}: train={len(tr):,} test={len(te):,} band35_70={int(m35.sum()):,} "
                f"gid_overlap={overlap} market_brier={summ['market_brier']:.4f} "
                f"NB2={summ.get('brier_NB2_full', float('nan')):.4f} "
                f"Resid={summ.get('brier_ResidLogit_full', float('nan')):.4f} "
                f"HGB={summ.get('brier_HGB_full', float('nan')):.4f}")
    return summaries


# ---------------------------------------------------------------------------
# PBP auxiliary creative variables (2025-26 summary_slim + 2026-27 Oct-Nov PBP)
# ---------------------------------------------------------------------------
TRI_MAP = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH",
           "WAS": "WSH", "CHO": "CHA", "PHO": "PHX"}


def _norm_team(s):
    s = str(s).strip().upper()
    return TRI_MAP.get(s, s)


def _pbp_rates_df(rows):
    d = pd.DataFrame(rows)
    if not len(d):
        return d
    d["pbp_stl_rate"] = d["def_stl"] / d["opp_plays"].clip(lower=1)
    d["pbp_tov_forced_rate"] = (d["def_badpass"] + d["def_lostball"]) / d["opp_plays"].clip(lower=1)
    d["pbp_badpass_rate"] = d["def_badpass"] / d["opp_plays"].clip(lower=1)
    d["pbp_lostball_rate"] = d["def_lostball"] / d["opp_plays"].clip(lower=1)
    d["pbp_ast_allowed_rate"] = d["opp_ast"] / d["opp_made"].clip(lower=1)
    d["pbp_rim_allowed_rate"] = d["opp_rim"] / d["opp_shots"].clip(lower=1)
    d["pbp_three_allowed_rate"] = d["opp_three"] / d["opp_shots"].clip(lower=1)
    return d


def parse_pbp_summary():
    files = glob.glob(str(PBP_DIR / "*.json"))
    log(f"parsing PBP summary_slim JSONs ({len(files)} files) ...")
    rows = []
    shot_keys = ("shot", "layup", "dunk", "hook", "floater", "tip", "heave")
    for f in files:
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        date_et = utc_to_et_date(o.get("date"))
        if not date_et:
            continue
        gid = str(o.get("id"))
        comps = {str(c.get("id")): _norm_team(c.get("abbr")) for c in o.get("competitors", []) or []}
        abbrs = [v for v in comps.values() if v]
        if len(set(abbrs)) < 2:
            continue
        agg = {ab: dict(gid=gid, date_et=date_et, team=ab, n_plays=0, off_shots=0, off_rim=0,
                        off_three=0, off_made=0, off_ast=0, def_stl=0, def_badpass=0, def_lostball=0)
               for ab in abbrs}
        for p in o.get("plays", []) or []:
            tm = comps.get(str(p.get("tm")))
            if tm not in agg:
                continue
            opp = [a for a in abbrs if a != tm][0]
            t = (p.get("t") or "").lower()
            x = (p.get("x") or "").lower()
            agg[tm]["n_plays"] += 1
            if "steal" in x:
                agg[opp]["def_stl"] += 1
            if "turnover" in t or "turnover" in x:
                if "bad pass" in x or "bad_pass" in t:
                    agg[opp]["def_badpass"] += 1
                elif "lost ball" in x:
                    agg[opp]["def_lostball"] += 1
            if "free throw" in t:
                continue
            if any(k in t for k in shot_keys):
                agg[tm]["off_shots"] += 1
                m = re.search(r"(\d+)\s*(?:'|foot|feet|ft)", x)
                dist = int(m.group(1)) if m else (30 if ("three" in x or "3pt" in x) else 10)
                if dist <= 4:
                    agg[tm]["off_rim"] += 1
                if ("three point" in x or "3pt" in x or "3-point" in x or "three-point" in x
                        or dist >= 23):
                    agg[tm]["off_three"] += 1
                if "makes" in x or "made" in t:
                    agg[tm]["off_made"] += 1
                    if "assists" in x or " ast)" in x:
                        agg[tm]["off_ast"] += 1
        for ab in abbrs:
            opp = [a for a in abbrs if a != ab][0]
            r = agg[ab]; ro = agg[opp]
            rows.append(dict(season_label="2025-26" if date_et < "2026-06-01" else "2026-27",
                             gid=gid, date_et=date_et, team=ab,
                             n_plays=r["n_plays"], off_shots=r["off_shots"], off_rim=r["off_rim"],
                             off_three=r["off_three"], off_made=r["off_made"], off_ast=r["off_ast"],
                             def_stl=r["def_stl"], def_badpass=r["def_badpass"],
                             def_lostball=r["def_lostball"], opp_plays=ro["n_plays"],
                             opp_shots=ro["off_shots"], opp_rim=ro["off_rim"],
                             opp_three=ro["off_three"], opp_made=ro["off_made"], opp_ast=ro["off_ast"]))
    d = _pbp_rates_df(rows)
    log(f"PBP summary team-games={len(d):,} games={d['gid'].nunique() if len(d) else 0}")
    return d


def parse_pbp_26():
    if not PBP26.exists():
        return pd.DataFrame()
    log("parsing 2026-27 stats PBP parquet (Oct 21-Nov 30) ...")
    p = pd.read_parquet(PBP26, columns=["nba_game_id", "game_date", "action_type", "sub_type",
                                        "team_tricode", "player_id", "description"])
    p["date_et"] = p["game_date"].astype(str).str[:10]
    p["team"] = p["team_tricode"].map(lambda x: _norm_team(x) if pd.notna(x) else None)
    p = p[p["team"].notna()].copy()
    gid_teams = p.groupby("nba_game_id")["team"].apply(lambda s: sorted(set(s))).to_dict()
    rows = []
    shot_types = {"Made Shot", "Missed Shot", "Heave"}
    for gid, g in p.groupby("nba_game_id", sort=False):
        teams = gid_teams.get(gid, [])
        if len(teams) < 2:
            continue
        date_et = str(g["date_et"].iloc[0])
        agg = {ab: dict(season_label="2026-27", gid=str(gid), date_et=date_et, team=ab,
                        n_plays=0, off_shots=0, off_rim=0, off_three=0, off_made=0, off_ast=0,
                        def_stl=0, def_badpass=0, def_lostball=0) for ab in teams}
        for r in g.itertuples(index=False):
            tm = r.team
            if tm not in agg:
                continue
            opp = [a for a in teams if a != tm][0]
            at = str(r.action_type or ""); st = str(r.sub_type or ""); desc = str(r.description or "")
            dl = desc.lower()
            agg[tm]["n_plays"] += 1
            if at == "Turnover":
                if "bad pass" in dl:
                    agg[opp]["def_badpass"] += 1
                elif "lost ball" in dl:
                    agg[opp]["def_lostball"] += 1
                if "steal" in dl:
                    agg[opp]["def_stl"] += 1
            elif at in shot_types or ("Shot" in at):
                agg[tm]["off_shots"] += 1
                m = re.search(r"(\d+)\s*(?:'|foot|feet|ft)", dl)
                dist = int(m.group(1)) if m else (30 if "3pt" in dl or "three" in dl else 10)
                if dist <= 4:
                    agg[tm]["off_rim"] += 1
                if ("3pt" in dl or "three" in dl or "3-point" in dl or dist >= 23):
                    agg[tm]["off_three"] += 1
                if at == "Made Shot" or "makes" in dl:
                    agg[tm]["off_made"] += 1
                    if re.search(r"\(\s*[^)]*\d+\s+ast\s*\)", dl):
                        agg[tm]["off_ast"] += 1
        for ab in teams:
            opp = [a for a in teams if a != ab][0]
            r = agg[ab]; ro = agg[opp]
            rows.append(dict(season_label="2026-27", gid=str(gid), date_et=date_et, team=ab,
                             n_plays=r["n_plays"], off_shots=r["off_shots"], off_rim=r["off_rim"],
                             off_three=r["off_three"], off_made=r["off_made"], off_ast=r["off_ast"],
                             def_stl=r["def_stl"], def_badpass=r["def_badpass"],
                             def_lostball=r["def_lostball"], opp_plays=ro["n_plays"],
                             opp_shots=ro["off_shots"], opp_rim=ro["off_rim"],
                             opp_three=ro["off_three"], opp_made=ro["off_made"], opp_ast=ro["off_ast"]))
    d = _pbp_rates_df(rows)
    log(f"PBP 2026 team-games={len(d):,} games={d['gid'].nunique() if len(d) else 0}")
    return d


PBP_ROLL_COLS = ["pbp_stl_rate", "pbp_tov_forced_rate", "pbp_badpass_rate", "pbp_lostball_rate",
                 "pbp_ast_allowed_rate", "pbp_rim_allowed_rate", "pbp_three_allowed_rate"]
PBP_FEATS = ["pbp_stl_rate_10", "pbp_tov_forced_rate_10", "pbp_badpass_rate_10",
             "pbp_ast_allowed_rate_10", "pbp_rim_allowed_rate_10", "pbp_three_allowed_rate_10",
             "pbp_pressure", "pbp_pressure_x_big_ast", "pbp_pressure_x_sec_ast",
             "pbp_ast_allowed_x_big"]


def build_pbp_roll():
    s = parse_pbp_summary()
    p26 = parse_pbp_26()
    parts = [d for d in [s, p26] if d is not None and len(d)]
    if not parts:
        return pd.DataFrame()
    d = pd.concat(parts, ignore_index=True)
    d = d.drop_duplicates(["season_label", "gid", "team"])
    d = d.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    g = d.groupby("team", sort=False)
    for c in PBP_ROLL_COLS:
        d[c] = pd.to_numeric(d[c], errors="coerce")
        d[f"{c}_10"] = g[c].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    d["pbp_pressure"] = ((d["pbp_stl_rate_10"] - 0.08) / 0.03
                         + (d["pbp_tov_forced_rate_10"] - 0.14) / 0.04
                         + (d["pbp_ast_allowed_rate_10"] - 0.60) / 0.08
                         + (d["pbp_rim_allowed_rate_10"] - 0.35) / 0.08)
    roll_cols = [f"{c}_10" for c in PBP_ROLL_COLS] + ["pbp_pressure"]
    out = d[["team", "date_et"] + roll_cols].copy()
    out["date_dt"] = pd.to_datetime(out["date_et"], errors="coerce")
    return out.sort_values("date_dt").reset_index(drop=True)


def attach_pbp(df, pbp_roll):
    df = df.copy()
    if pbp_roll is None or not len(pbp_roll) or "opp" not in df.columns:
        for c in PBP_FEATS:
            df[c] = np.nan
        return df
    dcol = "sd" if "sd" in df.columns else "date_et"
    df["_dt"] = pd.to_datetime(df[dcol].astype(str), errors="coerce")
    left = df.sort_values("_dt").reset_index().rename(columns={"index": "_row"})
    left["opp_n"] = left["opp"].map(_norm_team)
    right = pbp_roll.copy()
    right["team"] = right["team"].map(_norm_team)
    right = right.sort_values("date_dt")
    m = pd.merge_asof(left.sort_values("_dt"), right, left_on="_dt", right_on="date_dt",
                      left_by="opp_n", right_by="team", direction="backward",
                      allow_exact_matches=False)
    m = m.sort_values("_row")
    pcols = [f"{c}_10" for c in PBP_ROLL_COLS] + ["pbp_pressure"]
    for c in pcols:
        df[c] = m[c].to_numpy(float) if c in m.columns else np.nan
    ib = pd.to_numeric(df.get("is_big", 0), errors="coerce").fillna(0.0).to_numpy(float) if "is_big" in df.columns else np.zeros(len(df))
    sc = pd.to_numeric(df.get("sec_creator", 0), errors="coerce").fillna(0.0).to_numpy(float) if "sec_creator" in df.columns else np.zeros(len(df))
    a36 = pd.to_numeric(df.get("ast36_10", 0), errors="coerce").fillna(0.0).to_numpy(float) if "ast36_10" in df.columns else np.zeros(len(df))
    pp = df["pbp_pressure"].to_numpy(float) if "pbp_pressure" in df.columns else np.zeros(len(df))
    aa = df["pbp_ast_allowed_rate_10"].to_numpy(float) if "pbp_ast_allowed_rate_10" in df.columns else np.zeros(len(df))
    df["pbp_pressure_x_big_ast"] = pp * ib * a36
    df["pbp_pressure_x_sec_ast"] = pp * sc * a36
    df["pbp_ast_allowed_x_big"] = aa * ib
    df = df.drop(columns=["_dt"], errors="ignore")
    return df


def run_pbp_aux(panel):
    log("=== PBP auxiliary chronological split (2025-26 H1 -> H2) ===")
    s = panel[(panel["season_label"] == "2025-26") & panel["pbp_pressure"].notna()].copy()
    if len(s) < 300:
        log(f"  PBP aux skipped: rows with PBP features={len(s)}")
        return [], {}
    out_sums = []
    final_pbp = {}
    feats_hist = [c for c in FEAT_GROUPS["full"] if c != "min"]
    for stat in ["pts", "ast"]:
        sp = s[s["stat"] == stat].copy()
        tr = sp[sp["date_et"] <= "2026-01-15"].copy()
        te = sp[sp["date_et"] > "2026-01-15"].copy()
        if len(tr) < 100 or len(te) < 50:
            continue
        feats = feats_hist + PBP_FEATS
        scaler = fit_feature_scaler(tr, feats)
        Xtr = apply_feature_scaler(tr, feats, scaler)
        ytr = tr["y_yes"].to_numpy(float)
        mtr = np.asarray(logit(tr["market_p_close"]), float)
        th = fit_resid_logit(Xtr, ytr, mtr, l2=5.0)
        Xte = apply_feature_scaler(te, feats, scaler)
        mte = np.asarray(logit(te["market_p_close"]), float)
        p = predict_resid_logit(Xte, mte, th)
        te["p_PBP_ResidLogit"] = p
        y = te["y_yes"].to_numpy(float)
        mkt = te["market_p_close"].to_numpy(float)
        gid = te["gid"].astype(str).to_numpy(); date = te["date_et"].astype(str).to_numpy()
        for band, mask in [("all_alt", np.ones(len(te), bool)),
                           ("band35_70", (mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9))]:
            if int(mask.sum()) < MIN_CELL_N:
                continue
            cls = [("gid", gid[mask]), ("date", date[mask])]
            for metric in ["brier", "logloss"]:
                delta = (loss_vals(p[mask], y[mask], metric)
                         - loss_vals(mkt[mask], y[mask], metric))
                add_delta_test("hist", f"pbp_aux_{metric}", "score", stat, "PBP25H2",
                               "PBP_ResidLogit", metric, band, "B1_market_close", delta, cls)
        out_sums.append(dict(stat=stat, n_train=int(len(tr)), n_test=int(len(te)),
                             n_test_band35_70=int(((mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9)).sum()),
                             brier_market=float(np.mean((mkt - y) ** 2)),
                             brier_pbp=float(np.mean((p - y) ** 2)),
                             brier_market_band35_70=float(np.mean((mkt[(mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9)] - y[(mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9)]) ** 2)),
                             brier_pbp_band35_70=float(np.mean((p[(mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9)] - y[(mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9)]) ** 2))))
        # final PBP model on all 2025-26 PBP rows for F3 auxiliary scoring
        scaler_f = fit_feature_scaler(sp, feats)
        Xf = apply_feature_scaler(sp, feats, scaler_f)
        th_f = fit_resid_logit(Xf, sp["y_yes"].to_numpy(float),
                               np.asarray(logit(sp["market_p_close"]), float), l2=5.0)
        final_pbp[stat] = dict(feats=feats, scaler=scaler_f, theta=th_f)
        log(f"  PBP aux {stat}: train={len(tr)} test={len(te)} "
            f"brier mkt={out_sums[-1]['brier_market']:.4f} pbp={out_sums[-1]['brier_pbp']:.4f}")
    return out_sums, final_pbp


# ---------------------------------------------------------------------------
# F3 feature merge, model scoring, real-ask taker arms
# ---------------------------------------------------------------------------
def build_f3_features(legs, feats):
    log("merging F3 legs with 2026-27 causal features (gid=game_id + normalized name, ET) ...")
    f26 = feats[feats["season_label"] == "2026-27"].copy()
    allf = [c for c in dict.fromkeys([x for g in FEAT_GROUPS.values() for x in g] + PBP_FEATS) if c != "min"]
    keep = ["gid", "nk", "pid", "date_et", "team", "opp", "posg", "dnp", "min", "played"] + \
           [c for c in allf if c in f26.columns]
    keep = list(dict.fromkeys(keep))
    f26 = f26[keep].copy()
    f26["gid"] = f26["gid"].astype(str)
    legs = legs.copy()
    legs["game_id"] = legs["game_id"].astype(str)
    m = legs.merge(f26, left_on=["game_id", "nk"], right_on=["gid", "nk"], how="left",
                   suffixes=("", "_box"))
    if "gid_box" in m.columns:
        m["box_gid"] = m["gid_box"]
        m = m.drop(columns=["gid_box"])
    else:
        m["box_gid"] = m["gid"]
    m["feat_match"] = np.where(m["pid"].notna(), "gid_name", "unmatched")
    # fallback 1: same normalized name + team + ET date
    um = m["pid"].isna()
    if um.any():
        f26b = f26.drop_duplicates(["nk", "team", "date_et"]).rename(columns={"team": "team_box"})
        fb = m.loc[um, ["nk", "team", "sd"]].merge(
            f26b, left_on=["nk", "team", "sd"], right_on=["nk", "team_box", "date_et"], how="left")
        cols_fb = [c for c in f26b.columns if c not in ("nk", "team_box", "date_et")]
        # fill only still-missing rows
        m_idx = m.index[um]
        for c in cols_fb:
            if c not in m.columns:
                m[c] = np.nan
            m.loc[m_idx, c] = fb[c].to_numpy()
        filled = m.loc[m_idx, "pid"].notna()
        m.loc[m_idx[filled.to_numpy()], "feat_match"] = "name_team_date"
    # fallback 2: latest prior date <= sd for same name
    um = m["pid"].isna()
    if um.any():
        f26s = f26.sort_values("date_et")
        for idx in m.index[um]:
            nm = m.at[idx, "nk"]; sd = str(m.at[idx, "sd"])
            z = f26s[(f26s["nk"] == nm) & (f26s["date_et"] <= sd)]
            if len(z):
                zr = z.iloc[-1]
                for c in f26.columns:
                    if c not in ("nk",) and c not in m.columns:
                        m[c] = np.nan
                    if c not in ("nk", "gid") and c in zr.index:
                        m.at[idx, c] = zr[c]
                m.at[idx, "feat_match"] = "prior_snapshot"
    # DNP / unmatched exclusion: require a played box row for this game (dnp==0 and min>0)
    m["box_dnp"] = pd.to_numeric(m.get("dnp"), errors="coerce")
    m["box_min"] = pd.to_numeric(m.get("min"), errors="coerce")
    n_total = len(m)
    dnp_mask = (m["box_dnp"] == 1) | (m["box_min"] <= 0)
    unmatched = m["pid"].isna() | (m["feat_match"] == "prior_snapshot")
    m = m[~(dnp_mask | unmatched)].copy()
    m["n_excluded_dnp_unmatched"] = int(n_total - len(m))
    # team column: use quote team when box team missing
    if "team_box" in m.columns and "team" in m.columns:
        pass
    log(f"F3 legs total={n_total:,} kept_played={len(m):,} excluded_dnp_unmatched={n_total-len(m):,} "
        f"by_series={m.groupby('series').size().to_dict()} match={m['feat_match'].value_counts().to_dict()}")
    return m.reset_index(drop=True)


def run_f3_scores(f3_all, pbp_final):
    log("=== F3 real-Kalshi score tests (vs real mid_yes, Brier/logloss) ===")
    summaries = []
    for stat in ["pts", "ast"]:
        z = f3_all.get(stat)
        if z is None or not len(z):
            continue
        y = z["y_yes"].to_numpy(float)
        mid = z["mid_yes"].to_numpy(float)
        gid = z["gid"].astype(str).to_numpy()
        date = z["sd"].astype(str).to_numpy()
        ya = z["ya"].to_numpy(float)
        bands = {"all_f3": np.ones(len(z), dtype=bool),
                 "band35_70": ((ya >= 0.35 - 1e-9) & (ya <= 0.70 + 1e-9))}
        models = []
        for mn in ["NB2", "ResidLogit", "HGB"]:
            for grp in ALL_GRPS:
                models.append((f"{mn}_{grp}", f"p_{mn}_{grp}"))
        if "p_PBP_ResidLogit" in z.columns:
            models.append(("PBP_ResidLogit", "p_PBP_ResidLogit"))
        for label, pcol in models:
            if pcol not in z.columns:
                continue
            p = z[pcol].to_numpy(float)
            for band, mask in bands.items():
                if int(mask.sum()) < MIN_CELL_N:
                    continue
                cls = [("gid", gid[mask]), ("date", date[mask])]
                for metric in ["brier", "logloss"]:
                    delta = loss_vals(p[mask], y[mask], metric) - loss_vals(mid[mask], y[mask], metric)
                    add_delta_test("F3", f"f3_{metric}", "score", stat, "F3", label, metric,
                                   band, "B1_market_real_mid", delta, cls,
                                   extra=dict(n_dates=int(len(set(date[mask]))),
                                              n_games=int(len(set(gid[mask])))))
        m35 = bands["band35_70"]
        summ = dict(stat=stat, n_legs=int(len(z)), n_games=int(z["gid"].nunique()),
                    n_dates=int(z["sd"].nunique()),
                    n_band35_70=int(m35.sum()), hit_rate=float(y.mean()),
                    mean_mid=float(mid.mean()), mean_ask_yes=float(ya.mean()),
                    brier_mid=float(np.mean((mid - y) ** 2)),
                    logloss_mid=float(np.mean(loss_vals(mid, y, "logloss"))),
                    brier_mid_band35_70=float(np.mean((mid[m35] - y[m35]) ** 2)) if m35.sum() else None)
        for mn in ["NB2", "ResidLogit", "HGB"]:
            pc = f"p_{mn}_full"
            if pc in z.columns:
                p = z[pc].to_numpy(float)
                summ[f"brier_{mn}_full"] = float(np.mean((p - y) ** 2))
                summ[f"brier_{mn}_full_band35_70"] = float(np.mean((p[m35] - y[m35]) ** 2)) if m35.sum() else None
                summ[f"mean_p_{mn}_full_band35_70"] = float(p[m35].mean()) if m35.sum() else None
        if "p_PBP_ResidLogit" in z.columns:
            p = z["p_PBP_ResidLogit"].to_numpy(float)
            summ["brier_PBP_ResidLogit"] = float(np.mean((p - y) ** 2))
        summaries.append(summ)
        log(f"  F3 {stat}: legs={len(z):,} dates={summ['n_dates']} band35_70={int(m35.sum()):,} "
            f"brier mid={summ['brier_mid']:.4f} NB2={summ.get('brier_NB2_full', float('nan')):.4f} "
            f"Resid={summ.get('brier_ResidLogit_full', float('nan')):.4f} "
            f"HGB={summ.get('brier_HGB_full', float('nan')):.4f}")
    return summaries


def _trade_cols(sub, price_arr, won_arr, model_p_arr):
    keep = ["ticker", "gid", "sd", "series", "stat", "N", "line", "mid_yes", "ya", "nb", "na", "result"]
    out = sub[[c for c in keep if c in sub.columns]].copy()
    out["side"] = "yes"
    out["price"] = np.asarray(price_arr, float)
    out["won"] = np.asarray(won_arr, bool)
    out["model_p"] = np.asarray(model_p_arr, float)
    out = out[(out["price"] > 0) & (out["price"] < 1) & out["price"].notna()].copy()
    return out.reset_index(drop=True)


def build_taker_arms(f3_all):
    log("=== building F3 real-ask YES taker arms (35-70c band, exact ceil fee) ===")
    frames = [z for z in f3_all.values() if z is not None and len(z)]
    if not frames:
        return []
    all_legs = pd.concat(frames, ignore_index=True)
    all_legs["ya"] = pd.to_numeric(all_legs["ya"], errors="coerce")
    all_legs["mid_yes"] = pd.to_numeric(all_legs["mid_yes"], errors="coerce")
    all_legs["fee_yes"] = kalshi_fee(all_legs["ya"].to_numpy(float), TAKER)
    all_legs["edge_yes"] = (all_legs["ya"].to_numpy(float) * 0.0)
    band = (all_legs["ya"] >= 0.35 - 1e-9) & (all_legs["ya"] <= 0.70 + 1e-9)
    all_legs["band35_70"] = band.astype(int)
    arms = []
    groups = [("ALL", all_legs)] + [(s, all_legs[all_legs["series"] == s].copy())
                                    for s in sorted(all_legs["series"].dropna().unique())]
    for gname, gdf in groups:
        if len(gdf) < MIN_CELL_N:
            continue
        for bname, lo, hi in [("35_70", 0.35, 0.70), ("35_50", 0.35, 0.50), ("50_70", 0.50, 0.70)]:
            mk = (gdf["ya"] >= lo - 1e-9) & (gdf["ya"] <= hi + 1e-9)
            if int(mk.sum()) < MIN_CELL_N:
                continue
            sub = gdf.loc[mk].copy()
            tr = _trade_cols(sub, sub["ya"].to_numpy(float),
                             (sub["result"] == "yes").to_numpy(bool),
                             pd.to_numeric(sub["mid_yes"], errors="coerce").to_numpy(float))
            arms.append(dict(label=f"pure_yes_{bname}_{gname}", trades=tr,
                             stat="ALL" if gname == "ALL" else str(tr["stat"].iloc[0]),
                             series=gname, model="pure", kind=f"pure_yes_{bname}"))
    # model edge arms on 35-70c YES
    mod_specs = [("NB2", "full", "p_NB2_full"),
                 ("ResidLogit", "full", "p_ResidLogit_full"),
                 ("HGB", "full", "p_HGB_full")]
    if "p_PBP_ResidLogit" in all_legs.columns:
        mod_specs.append(("PBP", "aux", "p_PBP_ResidLogit"))
    for model, grp, pcol in mod_specs:
        if pcol not in all_legs.columns:
            continue
        for thr in [0.02, 0.05]:
            for gname, gdf in groups:
                if len(gdf) < MIN_CELL_N:
                    continue
                p = pd.to_numeric(gdf[pcol], errors="coerce").to_numpy(float)
                ya = gdf["ya"].to_numpy(float)
                fee = kalshi_fee(ya, TAKER)
                mk = ((gdf["band35_70"].to_numpy(int) == 1) & (p - ya - fee > thr))
                if int(mk.sum()) < MIN_CELL_N:
                    continue
                sub = gdf.loc[mk].copy()
                tr = _trade_cols(sub, ya[mk], (sub["result"] == "yes").to_numpy(bool), p[mk])
                arms.append(dict(label=f"{model}_{grp}_edge{int(thr*100)}_{gname}", trades=tr,
                                 stat="ALL" if gname == "ALL" else str(tr["stat"].iloc[0]),
                                 series=gname, model=f"{model}_{grp}", kind=f"edge{int(thr*100)}"))
    # creative hidden-lock filters (full models only)
    for model, pcol in [("NB2", "p_NB2_full"), ("ResidLogit", "p_ResidLogit_full"),
                        ("HGB", "p_HGB_full")]:
        if pcol not in all_legs.columns:
            continue
        p = pd.to_numeric(all_legs[pcol], errors="coerce").to_numpy(float)
        ya = all_legs["ya"].to_numpy(float)
        fee = kalshi_fee(ya, TAKER)
        base = (all_legs["band35_70"].to_numpy(int) == 1) & (p - ya - fee > 0.02)
        is_big = pd.to_numeric(all_legs.get("is_big", 0), errors="coerce").fillna(0).to_numpy(float) > 0
        sec = pd.to_numeric(all_legs.get("sec_creator", 0), errors="coerce").fillna(0).to_numpy(float) > 0
        spike = ((pd.to_numeric(all_legs.get("sr_big_ast_spike", 0), errors="coerce").fillna(0).to_numpy(float) > 0)
                 | (pd.to_numeric(all_legs.get("sr_big_pts_spike", 0), errors="coerce").fillna(0).to_numpy(float) > 0)
                 | (pd.to_numeric(all_legs.get("sec_ast_spike", 0), errors="coerce").fillna(0).to_numpy(float) > 0))
        env = pd.to_numeric(all_legs.get("blitz_trap_env", 0), errors="coerce").fillna(0).to_numpy(float) > 0
        vacb = ((pd.to_numeric(all_legs.get("vac_min_prev", 0), errors="coerce").fillna(0).to_numpy(float) >= 0.05)
                | (pd.to_numeric(all_legs.get("vac_big_min_prev", 0), errors="coerce").fillna(0).to_numpy(float) >= 0.05))
        filters = {
            "creative_blitz_spike": base & env & (is_big | sec) & spike,
            "creative_blitz_env": base & env,
            "creative_big_vac": base & is_big & vacb,
            "creative_sec_creator": base & sec & spike,
        }
        for fname, mk in filters.items():
            if int(mk.sum()) < MIN_CELL_N:
                continue
            sub = all_legs.loc[mk].copy()
            tr = _trade_cols(sub, ya[mk], (sub["result"] == "yes").to_numpy(bool), p[mk])
            arms.append(dict(label=f"{model}_full_{fname}_ALL", trades=tr, stat="ALL",
                             series="ALL", model=f"{model}_full", kind=fname))
    log(f"  taker arms={len(arms)} total_trades={sum(len(a['trades']) for a in arms):,}")
    return arms


def add_taker_tests(tr, label, stat, series, family="f3_roi"):
    if tr is None or len(tr) < MIN_CELL_N:
        return []
    price = tr["price"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    out = []
    for cl_name, cl_col in [("gid", "gid"), ("date", "sd")]:
        br = boot_roi(profit, cost, tr[cl_col].astype(str).to_numpy(), seed=next_seed())
        rec = dict(id=f"ROI|{label}|{cl_name}", part="F3", kind="roi", family=family,
                   arm=label, stat=stat, series=series, fold="F3", liquidity="taker",
                   cluster=cl_name, side="yes", n=int(len(tr)),
                   n_games=int(tr["gid"].nunique()), n_dates=int(tr["sd"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()), ci=br["ci"], p_value=br["p_two"],
                   p_pos=br["p_pos"], n_clusters=br["n_clusters"],
                   profit_sum=float(profit.sum()), cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (maker_fill_simulator + shadow_sim.parquet)
# ---------------------------------------------------------------------------
def merge_maker_trades(trades, sh):
    if trades is None or len(trades) == 0 or sh is None or len(sh) == 0:
        return None
    tt = trades.copy()
    sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
             "L_1c", "fill_1c", "ask", "hit"]].copy()
    sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                            "ask": "_sh_ask", "hit": "_sh_hit"})
    m = tt.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
    if not len(m):
        return None
    m["gid"] = m["_sh_gid"].astype(str)
    m["slate_date"] = m["_sh_sd"].astype(str)
    m["hit"] = pd.to_numeric(m["_sh_hit"], errors="coerce").fillna(0).astype(float)
    m["ask"] = pd.to_numeric(m["_sh_ask"], errors="coerce").astype(float)
    return m.reset_index(drop=True)


def run_maker_sim(arms):
    log("=== maker fill-conditional sim (maker_fill_simulator + shadow_sim.parquet) ===")
    if not SHADOW_SIM.exists():
        log("  shadow_sim.parquet missing; maker sim skipped")
        return dict(error="shadow_sim_missing", arms=[], n_as_tests=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], n_as_tests=0, shadow_dates=[])
    base_pool = sh[sh["series"].isin(PROP_SERIES)
                   & (sh["ask"] >= 0.35 - 1e-9) & (sh["ask"] <= 0.90 + 1e-9)].copy()
    base_by = {"ALL": base_pool}
    for ser in PROP_SERIES:
        base_by[ser] = base_pool[base_pool["series"] == ser].copy()
    arms_out = []
    n_as = 0
    for arm in arms:
        label = arm["label"]
        tr = arm["trades"]
        m = merge_maker_trades(tr, sh)
        row = dict(label=label, model=arm["model"], kind=arm["kind"], series=arm["series"],
                   stat=arm.get("stat"), n_trades=int(len(tr)),
                   n_matched=int(len(m)) if m is not None else 0,
                   n_dates=int(m["slate_date"].nunique()) if m is not None and len(m) else 0,
                   n_games=int(m["gid"].nunique()) if m is not None and len(m) else 0)
        if m is None or len(m) < MIN_CELL_N:
            arms_out.append(row); continue
        for tag, (Lcol, Fcol) in [("bid", ("L_bid", "fill_bid")), ("bid1c", ("L_1c", "fill_1c"))]:
            st = ms.cell_stats(m, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name, key in [("gid", "ci_gid"), ("date", "ci_date")]:
                bg = st.get(key, {}) or {}
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
                rec = dict(id=f"MAKER|{label}|{tag}|{cl_name}", part="F3", kind="maker",
                           family="f3_maker", arm=label, model=arm["model"],
                           kind_arm=arm["kind"], stat=arm.get("stat"), series=arm["series"],
                           fold="F3", liquidity="maker", variant=tag, cluster=cl_name,
                           n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                           n_games=int(pt.get("n_games", 0) or 0), n_dates=int(pt.get("n_dates", 0) or 0),
                           fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                           y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                           roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                           ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                           n_clusters=bg.get("n_clusters"), status="ok")
                TESTS.append(rec)
            row[f"fill_{tag}"] = pt.get("n_fill")
            row[f"fill_rate_{tag}"] = pt.get("fill_rate")
            row[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            row[f"y_fill_{tag}"] = pt.get("y_fill")
            row[f"y_all_{tag}"] = pt.get("y_all")
            row[f"as_{tag}"] = pt.get("adverse_vs_all")
            base = base_by.get(arm["series"], base_by["ALL"])
            if base is not None and len(base) >= 50 and len(m) >= MIN_CELL_N:
                for cl_name, ccol in [("gid", "gid"), ("date", "slate_date")]:
                    bd = boot_as_diff(m, base, Fcol, ccol, seed=next_seed())
                    if bd.get("point") is None:
                        continue
                    rec = dict(id=f"AS|{label}|{tag}|{cl_name}", part="F3", kind="as",
                               family="as_reduction", arm=label, model=arm["model"],
                               kind_arm=arm["kind"], stat=arm.get("stat"), series=arm["series"],
                               fold="F3", cluster=cl_name, variant=tag, n=int(len(m)),
                               delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                               arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                               n_clusters=bd.get("n_clusters"), status="ok")
                    TESTS.append(rec); n_as += 1
        arms_out.append(row)
    log(f"  maker arms matched={sum(1 for a in arms_out if a['n_matched']>=MIN_CELL_N)}/{len(arms_out)} "
        f"as_tests={n_as} shadow_dates={sorted(sh['slate_date'].astype(str).unique())[:3]}..")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=int(sum(1 for a in arms_out if a["n_matched"] >= MIN_CELL_N)),
                n_as_tests=int(n_as),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


# ---------------------------------------------------------------------------
# Multiplicity, gates, frozen evaluator, outputs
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
    n_total = len(TESTS); n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                         and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates(f3_cov, maker_info):
    def sig(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") in ("hist", "F3")
                 and t.get("kind") == "score" and t.get("fold") in ("F1", "F2")
                 and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline", "").startswith("B1") and sig(t)]
    key = lambda t: (t.get("stat"), t.get("model"), t.get("metric"), t.get("band"), t.get("cluster"))
    f1 = {key(t): t for t in hist_pass if t.get("fold") == "F1"}
    f2 = {key(t): t for t in hist_pass if t.get("fold") == "F2"}
    matched_keys = sorted(set(f1) & set(f2))
    matched_market = [k for k in matched_keys if k[1].startswith(("NB2", "ResidLogit", "HGB"))]

    pbp_pass = [t for t in TESTS if t.get("family", "").startswith("pbp_aux")
                and t.get("fold") == "PBP25H2" and sig(t)]
    pbp_examples = [list(key(t)) for t in pbp_pass[:20]]

    as_groups = {}
    for t in TESTS:
        if t.get("family") == "as_reduction" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            as_groups.setdefault(base, {})[t.get("cluster")] = t
    as_pass_both = [b for b, d in as_groups.items()
                    if sig(d.get("gid", {})) and sig(d.get("date", {}))]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []; roi_pass_gid_only = []; roi_pass_taker_15d = []
    for base, d in roi_groups.items():
        g = d.get("gid"); dt = d.get("date")
        def ok(t):
            if t is None:
                return False
            v = t.get("roi"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n") or 0) >= MIN_CELL_N)
        if ok(g) and ok(dt):
            roi_pass_both.append(base)
            if g.get("n_dates", 0) >= 15:
                roi_pass_taker_15d.append(base)
        if ok(g):
            roi_pass_gid_only.append(base)

    mk_groups = {}
    for t in TESTS:
        if t.get("kind") == "maker" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            mk_groups.setdefault(base, {})[t.get("cluster")] = t
    maker_pass_both = []
    for base, d in mk_groups.items():
        g = d.get("gid"); dt = d.get("date")
        def okm(t):
            if t is None:
                return False
            v = t.get("roi_fill"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n_fill") or 0) >= 20)
        if okm(g) and okm(dt):
            maker_pass_both.append(base)

    hist_matched = bool(matched_keys)
    f3_gate = bool(f3_cov.get("full_f3_coverage_gate", False))
    shadow_dates = maker_info.get("shadow_dates", []) if isinstance(maker_info, dict) else []
    maker_15d = bool(maker_pass_both) and len(shadow_dates) >= 15
    EDGE = bool(f3_gate and hist_matched and (bool(roi_pass_taker_15d) or maker_15d))
    DEPLOYABLE_FIX = bool(hist_matched or bool(as_pass_both))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1), hist_pass_F2=bool(f2),
        hist_pass_matched=hist_matched,
        hist_pass_matched_market=bool(matched_market),
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(k) for k in matched_keys[:40]],
        pbp_aux_pass=bool(pbp_pass), n_pbp_aux_pass_tests=len(pbp_pass),
        pbp_aux_examples=pbp_examples[:15],
        adverse_sel_reduction_pass=bool(as_pass_both), n_as_pass=len(as_pass_both),
        as_pass_examples=as_pass_both[:12],
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both),
        n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        n_f3_roi_pass_taker_15d=len(roi_pass_taker_15d),
        f3_roi_pass_taker_15d=bool(roi_pass_taker_15d),
        roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        f3_roi_pass_maker=bool(maker_pass_both),
        n_f3_roi_pass_maker=len(maker_pass_both),
        maker_pass_examples=maker_pass_both[:12],
        shadow_n_dates=len(shadow_dates),
        maker_min_fill=20,
        f3_full_coverage_gate=f3_gate,
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_market_close (clustered CI, BH q<=0.05) "
              "AND positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 or fill-conditional maker ROI "
              "with shadow cache >=15 ET dates (both gid and ET-date cluster CIs >0, BH q<=0.05; maker n_fill>=20). "
              "DEPLOYABLE_FIX = matched F1&F2 OOS improvement vs B1_market_close OR fill-conditional |Delta_AS| reduction "
              "(F3, both clusters, BH q<=0.05). Beating B1_cont alone never qualifies."))


def _scrub_tmp_paths(o):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k in ("preds_path", "preds", "claimed", "out_path", "out"):
                out[k] = "deleted_temp_file"
            else:
                out[k] = _scrub_tmp_paths(v)
        return out
    if isinstance(o, list):
        return [_scrub_tmp_paths(v) for v in o]
    if isinstance(o, str) and ("tmp_preds" in o or "tmp_claimed" in o or "tmp_eval" in o):
        return "deleted_temp_file"
    return o


def run_frozen_eval(f3_all, pbp_final):
    log("=== frozen_evaluator + blind_recompute on primary F3 OOS diagnostics ===")
    fsum = dict(preds_rows=0, variants={}, metadata={
        "train_seasons_F1": ["2023-24"], "test_seasons_F1": ["2024-25"],
        "train_seasons_F2": ["2023-24", "2024-25"], "test_seasons_F2": ["2025-26"],
        "f3": "Dec-2026 real Kalshi NBA PTS/AST 35-70c YES asks; ET slate dates; Nov 28-29 excluded; DNP excluded",
        "fee_type": "taker", "fee_series": "standard",
        "p_market": "real Kalshi yes ask (F3); p_model = FBQ-491 causal feature model P(YES)"})
    variants = {}
    for stat in ["pts", "ast"]:
        z = f3_all.get(stat)
        if z is None or not len(z):
            continue
        b = z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy()
        if len(b) >= 50 and "p_ResidLogit_full" in b.columns:
            variants[f"F3_{stat}_35_70_ResidLogit_full_YES"] = b
        if len(b) >= 50 and "p_HGB_full" in b.columns:
            variants[f"F3_{stat}_35_70_HGB_full_YES"] = b
    frames = []
    for stat in ["pts", "ast"]:
        z = f3_all.get(stat)
        if z is not None and len(z) and "p_ResidLogit_full" in z.columns:
            frames.append(z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy())
    if frames:
        pcat = pd.concat(frames, ignore_index=True)
        if len(pcat) >= 50:
            variants["F3_PTSAST_35_70_ResidLogit_full_YES"] = pcat
    blind_summary = None
    for var, z in variants.items():
        try:
            if z is None or len(z) < 50:
                continue
            pcol = "p_HGB_full" if "HGB" in var else "p_ResidLogit_full"
            pdf = pd.DataFrame({
                "date": z["sd"].astype(str).to_numpy(),
                "outcome": z["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(z["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(z[pcol], errors="coerce").to_numpy(float),
                "gid": z["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            fsum["preds_rows"] += int(len(pdf))
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            outj = WORK / f"tmp_eval_{tag}.json"
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", var,
                   "--family", "fbq491_hidden_lock_blitz_trap", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                try:
                    fsum["variants"][var] = _scrub_tmp_paths(json.load(open(outj)))
                except Exception:
                    fsum["variants"][var] = {"error": "json_read_failed"}
            else:
                fsum["variants"][var] = {"error": (r.stderr or r.stdout)[-600:]}
            try:
                outj.unlink(); tmp_csv.unlink()
            except Exception:
                pass
        except Exception as e:
            fsum["variants"][var] = {"error": str(e)}
    try:
        best_var = None; best_n = -1
        for var, z in variants.items():
            if z is not None and len(z) > best_n:
                best_n = len(z); best_var = var
        if best_var is not None and best_n >= 50:
            sub = variants[best_var].reset_index(drop=True)
            pcol = "p_HGB_full" if "HGB" in best_var else "p_ResidLogit_full"
            pdf = pd.DataFrame({
                "date": sub["sd"].astype(str).to_numpy(),
                "outcome": sub["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float),
                "gid": sub["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            tag = re.sub(r"[^A-Za-z0-9_]", "_", best_var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            pdf.to_csv(tmp_csv, index=False)
            claimed = dict(n=int(len(pdf)),
                           brier=float((pdf["p_model"] - pdf["outcome"]).pow(2).mean()),
                           log_loss=float(-(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
                                             + (1 - pdf["outcome"]) * np.log(np.clip(1 - pdf["p_model"], 1e-6, 1 - 1e-6))).mean()),
                           roi_post_fee=None)
            fv = fsum["variants"].get(best_var, {})
            mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
            try:
                if mm.get("brier") is not None:
                    claimed["brier"] = float(mm["brier"])
                if mm.get("log_loss") is not None:
                    claimed["log_loss"] = float(mm["log_loss"])
                if mm.get("roi_post_fee") is not None:
                    claimed["roi_post_fee"] = float(mm["roi_post_fee"])
            except Exception:
                pass
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            except Exception:
                blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            for pth in (cpath, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
            blind_summary = _scrub_tmp_paths(blind_summary)
            blind_summary["variant"] = best_var
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def fnum(v, nd=4):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "NA"
    return f"{x:.{nd}f}"


def fpct(v, nd=2):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "NA"
    return f"{100.0*x:.{nd}f}%"


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def build_master_append(result):
    g = result["gates"]; m = result["multiplicity"]; cov = result["f3_coverage"]
    roi = result["roi_summary"]
    return [
        f"1. **FBQ-491 NBA hidden locks (35-70c YES, AST/PTS alt rungs): verdict={result['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 full coverage gate={g['f3_full_coverage_gate']}; "
        f"tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}).",
        f"2. **Hist OOS F1/F2 vs B1_market_close (real-vig odds_hist alt consensus >=2 books):** "
        f"matched pass={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}); "
        f"hist pass tests={g['n_hist_pass_tests']}; PBP aux chronological pass={g['pbp_aux_pass']} ({g['n_pbp_aux_pass_tests']} tests).",
        f"3. **F3 Dec-2026 real Kalshi asks (ET slate dates, spread<=0.05, exact ceil taker fee, DNP out):** "
        f"full coverage legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}; "
        f"settled NBA PTS/AST legs={roi['total_target_legs']:,}; taker arms={roi['n_taker_arms']}; "
        f"ROI both-cluster pass={g['f3_roi_pass_both']} (15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); "
        f"maker pass={g['f3_roi_pass_maker']} ({g['n_f3_roi_pass_maker']}).",
        f"4. **Maker/AS:** maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
        f"(matched arms={roi['maker_matched_arms']}, shadow dates={roi['shadow_n_dates']}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} "
        f"(n={g['n_as_pass']}).",
        f"5. **Artifacts/guardrails:** Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this append; "
        f"zero translated_main_fair/synthetic rows; read-only odds_hist ?mode=ro; ET slate_date joins; full 15+ date/23k+ leg F3; "
        f"temp preds deleted; no live/API/bets/git push. Next: {result['next_hypothesis'][:220]}",
    ]


def save_outputs(result):
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(pth)],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting")
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; m = r["multiplicity"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-491: NBA Hidden Locks (35-70c) — Opponent Blitz/Trap x Short-Roll Big & Secondary-Creator AST/PTS Spikes")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_full_coverage_gate']}")
    L.append(f"- **Gates detail:** hist matched={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; "
             f"market baseline specs={len(g['matched_hist_specs'])}); PBP aux pass={g['pbp_aux_pass']} ({g['n_pbp_aux_pass_tests']}); "
             f"F3 taker both-cluster pass={g['f3_roi_pass_both']} (15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); "
             f"maker pass={g['f3_roi_pass_maker']} ({g['n_f3_roi_pass_maker']}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']})")
    L.append(f"- **Multiplicity:** tests={m['n_tests']} (with p={m['n_with_p']}); BH<=0.05={m['n_bh_0_05']}; Holm<=0.05={m['n_holm_0_05']}; family BH<=0.05={m['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled dates={cov['results_jsonl']['unique_settled_dates']}; settled NBA PTS/AST legs={r['roi_summary']['total_target_legs']:,}; "
             f"ET slate dates, Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append(f"- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical real-vig consensus from "
             f"odds_hist multi-book >=2 devig; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` "
             f"(rows={r['roi_summary']['shadow_rows']}, dates={r['roi_summary']['shadow_n_dates']}); raw shadow_quotes.db not touched; "
             f"read-only SQLite ?mode=ro only; no live/API/secrets/bets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Inputs: `fs_nba_base.parquet`, `data/nba_factors/player_features.pkl`, 2026-27 raw box JSONs "
             "(UTC->America/New_York ET slate_date), `data/odds_hist.db` (`?mode=ro`), Dec-2026 `quote_time_log` + "
             "`results.jsonl`, `data/nba_factors/summary_slim/*.json`, 2026-27 Oct-Nov stats PBP parquet, "
             "`fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Real-vig audit: {r['realvig_audit']}")
    L.append(f"- Causal feature groups: hist={len(FEAT_GROUPS['hist'])}, blitz=+{len(FEAT_SETS['blitz'])}, "
             f"pos=+{len(FEAT_SETS['pos'])}, creative=+{len(FEAT_SETS['creative'])}; PBP aux={len(PBP_FEATS)}.")
    L.append(f"- t2735u creative variables: {r['t2735u_features']}")
    L.append("")
    L.append("## 2. Historical OOS F1/F2 Summaries (alt rungs, vs B1_market_close)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s["stat"], s["fold"], s["n_train"], s["n_test"], s["n_band35_70"], s["n_games_test"],
                     fnum(s.get("hit_rate_test"), 3), fnum(s["market_brier"]), fnum(s.get("brier_NB2_full")),
                     fnum(s.get("brier_ResidLogit_full")), fnum(s.get("brier_HGB_full")), fnum(s.get("brier_B1_cont"))])
    L.append(md_table(["stat", "fold", "n_train", "n_test", "band35_70", "games", "hit", "mkt_brier",
                       "NB2", "ResidLogit", "HGB", "B1_cont"], rows))
    L.append("")
    L.append("## 3. Historical OOS Pass Tables (matched F1 & F2, BH q<=0.05 vs B1_market_close)")
    if g["matched_hist_specs"]:
        L.append(md_table(["stat", "model", "metric", "band", "cluster"], g["matched_hist_specs"]))
    else:
        L.append("- No matched F1&F2 spec passed vs B1_market_close.")
    near = sorted([t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
                   and t.get("family", "").startswith("hist_") and t.get("fold") in ("F1", "F2")
                   and t.get("metric") in ("brier", "logloss") and t.get("delta") is not None
                   and (t.get("ci") or [None, None])[1] is not None and t.get("q_bh") is not None],
                  key=lambda t: (t["q_bh"], abs(t["delta"])))[:20]
    if near:
        L.append("Top near-pass historical tests (lowest q_BH):")
        rows = [[t["stat"], t["fold"], t["model"], t["metric"], t["band"], t["baseline"], t["cluster"],
                 t["n"], fnum(t["delta"], 6), f"[{fnum(t['ci'][0], 6)}, {fnum(t['ci'][1], 6)}]",
                 fnum(t["p_value"], 4), fnum(t["q_bh"], 4)] for t in near]
        L.append(md_table(["stat", "fold", "model", "metric", "band", "baseline", "cl", "n", "delta", "CI", "p", "q_BH"], rows))
    L.append("")
    L.append("## 4. PBP Auxiliary Chronological Split (2025-26 H1 -> H2)")
    if r["pbp_summaries"]:
        rows = [[s["stat"], s["n_train"], s["n_test"], s["n_test_band35_70"], fnum(s["brier_market"]),
                 fnum(s["brier_pbp"]), fnum(s["brier_market_band35_70"]), fnum(s["brier_pbp_band35_70"])]
                for s in r["pbp_summaries"]]
        L.append(md_table(["stat", "n_train", "n_test", "band35_70", "mkt_brier", "pbp_brier", "mkt_brier_35_70", "pbp_brier_35_70"], rows))
    else:
        L.append("- PBP aux skipped (insufficient matched rows).")
    L.append("- PBP summary_slim covers 2025-26 season (plus 2 Oct-2026 games); 2026-27 stats PBP ends Nov 30, before all F3 Dec dates; "
             "so F3 PBP features use rolling last-10 through Nov 30 only (no Dec PBP).")
    L.append("")
    L.append("## 5. F3 Real-Kalshi Summaries & Taker ROI Arms")
    rows = []
    for s in r["f3_summaries"]:
        rows.append([s["stat"], s["n_legs"], s["n_games"], s["n_dates"], s["n_band35_70"],
                     fnum(s["hit_rate"], 3), fnum(s["brier_mid"]), fnum(s.get("brier_NB2_full")),
                     fnum(s.get("brier_ResidLogit_full")), fnum(s.get("brier_HGB_full")),
                     fnum(s.get("brier_PBP_ResidLogit"))])
    L.append(md_table(["stat", "legs", "games", "dates", "band35_70", "hit", "brier_mid", "NB2", "ResidLogit", "HGB", "PBP"], rows))
    roi_t = [t for t in r["tests"] if t.get("kind") == "roi" and t.get("cluster") == "gid"]
    roi_t = sorted(roi_t, key=lambda t: -(t.get("roi") if t.get("roi") is not None else -9))[:30]
    rows = []
    for t in roi_t:
        rows.append([t["arm"], t["stat"], t["n"], t["n_games"], t["n_dates"], fnum(t["avg_price"], 3),
                     fnum(t["hit_rate"], 3), fpct(t["roi"], 2),
                     f"[{fpct(t['ci'][0], 2)}, {fpct(t['ci'][1], 2)}]", fnum(t["p_value"], 4), fnum(t["q_bh"], 4)])
    L.append(md_table(["arm", "stat", "n", "games", "dates", "avg_px", "hit", "ROI", "95% CI (gid)", "p", "q_BH"], rows))
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation & Adverse Selection")
    mk = r["maker"]
    L.append(f"- Shadow cache rows={r['roi_summary']['shadow_rows']}, ET dates={r['roi_summary']['shadow_n_dates']} "
             f"({', '.join(mk.get('shadow_dates', [])[:5])}...); strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; "
             f"raw shadow_quotes.db offloaded and not touched.")
    mk_arms = sorted([a for a in mk.get("arms", []) if a.get("n_matched", 0) >= MIN_CELL_N],
                     key=lambda a: -(a.get("roi_fill_bid") if a.get("roi_fill_bid") is not None else -9))[:20]
    if mk_arms:
        rows = [[a["label"], a["n_matched"], a["n_dates"], a.get("fill_bid"), fnum(a.get("fill_rate_bid"), 3),
                 fnum(a.get("y_fill_bid"), 3), fnum(a.get("as_bid"), 4), fpct(a.get("roi_fill_bid"), 2)]
                for a in mk_arms]
        L.append(md_table(["arm", "n_matched", "dates", "n_fill_bid", "fill_rate", "y_fill", "AS_bid", "ROI_fill"], rows))
    else:
        L.append("- No maker arm reached minimum matched rows.")
    L.append(f"- |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); examples: {g['as_pass_examples']}")
    L.append("")
    L.append("## 7. Frozen Evaluator / Blind Recompute")
    L.append(f"- Primary F3 diagnostic variants: {list(r['frozen_evaluator'].get('variants', {}).keys())}")
    L.append(f"- Pred rows evaluated={r['frozen_evaluator'].get('preds_rows')}; blind_recompute={json.dumps(sanitize(r['blind_recompute']))[:600]}")
    L.append("")
    L.append("## 8. Why It Missed / Next Hypothesis")
    L.append(f"- {r['why_it_missed']}")
    L.append(f"- Next: {r['next_hypothesis']}")
    L.append("")
    L.append("## 9. Limitations")
    for x in r["limitations"]:
        L.append(f"- {x}")
    L.append("")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    log(f"wrote {OUT_MD.name}")
    # MASTER_FINDINGS append (5-line block, replace prior FBQ-491 block if rerun)
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        txt = re.sub(r"\n*## FBQ-491 verified summary\n.*?(?=\n## |\Z)", "", txt, flags=re.S)
        block = "\n## FBQ-491 verified summary\n" + "\n".join(build_master_append(result)) + "\n"
        MASTER.write_text(txt.rstrip() + "\n" + block, encoding="utf-8")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append warning: {e}")


def main():
    f3 = load_f3_panel()
    odds = load_odds_alt_consensus()
    fs = load_fs_base()
    box = load_box_all()
    feats = build_feature_frame(box, fs)
    panel = build_hist_panel(fs, odds, feats)
    pbp_roll = build_pbp_roll()
    panel = attach_pbp(panel, pbp_roll)
    hist_sums = run_hist_eval(panel)
    pbp_sums, pbp_final = run_pbp_aux(panel)
    final_fits = {}
    for stat in ["pts", "ast"]:
        sp = panel[panel["stat"] == stat].copy()
        final_fits[stat] = fit_all_models(sp, stat)
        log(f"  final fit {stat}: n={len(sp):,} alpha_full={final_fits[stat]['nb2']['full']['alpha']:.4f}")
    f3_m = build_f3_features(f3["legs"], feats)
    f3_m = attach_pbp(f3_m, pbp_roll)
    f3_all = {}
    for stat in ["pts", "ast"]:
        z = f3_m[f3_m["stat"] == stat].copy().reset_index(drop=True)
        if not len(z):
            continue
        preds = predict_all_models(final_fits[stat], z, stat, market_col="mid_yes")
        for k, v in preds.items():
            z[k] = v
        if stat in pbp_final:
            pm = pbp_final[stat]
            try:
                X = apply_feature_scaler(z, pm["feats"], pm["scaler"])
                z["p_PBP_ResidLogit"] = predict_resid_logit(X, np.asarray(logit(z["mid_yes"]), float), pm["theta"])
            except Exception as e:
                log(f"  PBP F3 predict warning ({stat}): {e}")
        f3_all[stat] = z
    f3_sums = run_f3_scores(f3_all, pbp_final)
    arms = build_taker_arms(f3_all)
    for arm in arms:
        add_taker_tests(arm["trades"], arm["label"], arm["stat"], arm["series"], family="f3_roi")
    maker = run_maker_sim(arms)
    mult = apply_multiplicity()
    gates = compute_gates(f3["cov_full"], maker)
    frozen, blind = run_frozen_eval(f3_all, pbp_final)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    total_target_legs = int(sum(len(z) for z in f3_all.values() if z is not None))
    roi_summary = dict(
        total_target_legs=total_target_legs, n_taker_arms=len(arms),
        maker_matched_arms=int(maker.get("n_maker_arms_matched", 0)),
        shadow_rows=int(maker.get("shadow_cache_rows", 0)),
        shadow_n_dates=len(maker.get("shadow_dates", [])),
        taker_arms=[dict(label=a["label"], n=int(len(a["trades"])), series=a["series"],
                         stat=a.get("stat"), model=a["model"], kind=a["kind"]) for a in arms])
    best_arm = None
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("cluster") == "gid":
            if best_arm is None or (t.get("roi") or -9) > (best_arm.get("roi") or -9):
                best_arm = t
    hist_best = sorted([t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                        and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                        and t.get("q_bh") is not None], key=lambda t: t["q_bh"])[:3]
    why = (
        f"EDGE={gates['EDGE']} because F3 full coverage gate={gates['f3_full_coverage_gate']}, "
        f"matched F1&F2 Brier/logloss pass vs B1_market_close={gates['hist_pass_matched']} "
        f"(F1={gates['hist_pass_F1']}, F2={gates['hist_pass_F2']}; matched specs={len(gates['matched_hist_specs'])}), "
        f"F3 taker both-cluster positive ROI pass={gates['f3_roi_pass_both']} "
        f"(15+ ET-date pass={gates['n_f3_roi_pass_taker_15d']}), maker pass={gates['f3_roi_pass_maker']} "
        f"(shadow dates={gates['shadow_n_dates']}). DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} from matched F1&F2 "
        f"Brier/log-loss pass={gates['hist_pass_matched']} or |Delta_AS| reduction pass={gates['adverse_sel_reduction_pass']} "
        f"(n={gates['n_as_pass']}). Best F3 taker arm (gid): "
        f"{(best_arm or {}).get('arm')} n={(best_arm or {}).get('n')} dates={(best_arm or {}).get('n_dates')} "
        f"ROI={fnum((best_arm or {}).get('roi'), 4)} q_BH={fnum((best_arm or {}).get('q_bh'), 4)}. "
        f"Closest hist q_BH={fnum((hist_best[0] if hist_best else {}).get('q_bh'), 4)} "
        f"({(hist_best[0] if hist_best else {}).get('model')}/{(hist_best[0] if hist_best else {}).get('metric')}/"
        f"{(hist_best[0] if hist_best else {}).get('band')}). No synthetic prices or single-date F3 slices were used.")
    next_h = ("Re-test the blitz/trap x short-roll big / secondary-creator composite in a forward shadow-lock panel on 20+ ET dates "
              f"with a refreshed maker quote cache (current cache covers {gates['shadow_n_dates']} ET dates), and add explicit PBP double-team/trap event tags "
              "if a 2026-27 Dec PBP feed becomes available.")
    limitations = [
        "F3 legs are real Kalshi asks only (spread<=0.05, ask_valid, pregame, nearest T-60 snapshot, exact ceil taker fee 0.07, DNP excluded); "
        "Nov 28-29 excluded; ET slate_date = game_start_utc -> America/New_York; zero translated_main_fair or synthetic fair==ask rows.",
        "Historical alt-rung market prices come from odds_hist.db multi-book (>=2 books) devigged closing consensus; fs_parlay_legs consensus_main is main-line only "
        "and translated_main_fair is banned and unused. Historical panel is restricted to alt rungs (line != fs_nba_base main line).",
        "PBP summary_slim covers 2025-26 (plus 2 Oct-2026 games); 2026-27 stats PBP ends Nov 30 before all F3 Dec dates, so F3 PBP uses rolling prior-10 "
        "through Nov 30 only. No explicit double-team/trap text exists in the PBP feeds; blitz/trap proxies use steals, bad-pass/lost-ball turnovers forced, "
        "assist-per-FGM allowed, 3PA/rim rates allowed.",
        "Causal features use strictly earlier dates (shift(1)/merge_asof allow_exact_matches=False); box dates converted UTC->ET for 2026-27; F1/F2 gid overlap zero.",
        "Maker fill-conditional cache fbq404_work/shadow_sim.parquet covers 9 ET dates (Dec 8-21), so maker arms overlap part of F3 and cannot satisfy a 15+ date "
        "maker EDGE condition; raw shadow_quotes.db was offloaded and not touched. Taker arms cover the full F3 panel.",
        "Bootstrap inference uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity correction is applied across all formal tests.",
    ]
    result = dict(
        study=STUDY,
        spec="FBQ-491 NBA hidden locks 35-70c YES: opponent blitz/trap x short-roll big & secondary-creator AST/PTS spikes on alt rungs",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        realvig_audit=odds["audit"], hist_panel_summaries=[], hist_summaries=hist_sums,
        pbp_summaries=pbp_sums, f3_summaries=f3_sums,
        t2735u_features=dict(feature_groups={"hist": FEAT_SETS["hist"], "blitz": FEAT_SETS["blitz"],
                                            "pos": FEAT_SETS["pos"], "creative": FEAT_SETS["creative"]},
                             pbp_aux=PBP_FEATS),
        roi_summary=roi_summary, maker=maker, tests=TESTS,
        frozen_evaluator=frozen, blind_recompute=blind,
        why_it_missed=why, next_hypothesis=next_h,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1))
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq491_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
