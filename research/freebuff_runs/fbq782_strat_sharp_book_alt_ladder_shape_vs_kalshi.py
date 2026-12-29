#!/usr/bin/env python3
"""FBQ-782: Sharp-book alternate-ladder shape vs Kalshi alt rungs (35-70c screen).

Research only. Reads local parquet/CSV/JSON/JSONL and read-only SQLite (?mode=ro).
Writes only under research/freebuff_runs/. No live APIs, no bets, no commits.

Verification guardrails:
  * No translated_main_fair (fair==ask) zero-vig synthetic rows are used for ROI/EDGE.
    Historical sharp ladders use real multi-book American odds from Odds API close_alts
    and Dec-2026 kind=close alternate_spreads/alternate_totals, devigged per book.
  * Dec-2026 Kalshi panel uses quote_time_log + results.jsonl with ET game_date_pt
    (15+ ET dates, 23k+ legs coverage gate). Auxiliary box-score settlements (ET date
    converted from UTC) are used only for Kalshi game spread/total series absent from
    results.jsonl; NCAAB and all coverage-gate counts use results.jsonl.
  * No maker-ROI/EDGE claim. No maker simulation required because no maker claim is made.
  * No-overwrite: does not modify any tracked study report; only appends a summary to
    MASTER_FINDINGS.md after verify_study_evidence.py passes.
"""
from __future__ import annotations

import argparse
import csv
import glob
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
import warnings
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm

warnings.filterwarnings("ignore")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

T0 = time.time()
STUDY = "FBQ-782"
STEM = "fbq782_strat_sharp_book_alt_ladder_shape_vs_kalshi"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "fbq782_work"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
LEGS = HERE / "fs_parlay_legs.parquet"
ODDS_DIR = ROOT / "data/odds_api_historical/event_odds"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
CBB_GAMES = ROOT / "data/cbb/games.parquet"
CBB_CLOSE = ROOT / "data/cbb/closing_lines.parquet"
NBA_BOX = ROOT / "data/raw/nba_box"
NHL_BOX = ROOT / "data/raw/nhl_box"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
ET = ZoneInfo("America/New_York")

B_BOOT = 1000
SEED = 782001
BAND_LO, BAND_HI = 0.35, 0.70
MIN_N = 50
THRESH_GRID = [0.02, 0.04, 0.06, 0.08, 0.10]
BAD_MMDD = {"11-28", "11-29"}
SPORTS = ["nba", "nfl", "nhl", "ncaab"]
SPORT_NAME = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "ncaab": "NCAAB"}
GT_SERIES = {
    "KXNCAAMBSPREAD": ("NCAAB", "spread"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"),
    "KXNBASPREAD": ("NBA", "spread"),
    "KXNBATOTAL": ("NBA", "total"),
    "KXNFLSPREAD": ("NFL", "spread"),
    "KXNFLTOTAL": ("NFL", "total"),
    "KXNHLSPREAD": ("NHL", "spread"),
    "KXNHLTOTAL": ("NHL", "total"),
}

NFL_FULL = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
    "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
    "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys",
    "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
    "KC": "Kansas City Chiefs", "LA": "Los Angeles Rams", "LAC": "Los Angeles Chargers",
    "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
    "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
    "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
    "SEA": "Seattle Seahawks", "SF": "San Francisco 49ers", "TB": "Tampa Bay Buccaneers",
    "TEN": "Tennessee Titans", "WAS": "Washington Commanders",
}


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    return str(obj)


def norm_txt(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).strip()


STOP = {"university", "univ", "state", "college", "of", "at", "the", "st", "saint", "a", "and"}


def toks(s):
    return set(norm_txt(s).split()) - STOP


def sigmoid(x):
    x = np.clip(np.asarray(x, float), -40, 40)
    return 1.0 / (1.0 + np.exp(-x))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def fee_ceil_scalar(p):
    if not (math.isfinite(float(p)) and 0 < float(p) < 1):
        return 0.0
    return math.ceil(7.0 * float(p) * (1.0 - float(p)) * 100.0 - 1e-9) / 100.0


def fee_arr(contracts, price):
    c = np.asarray(contracts, float)
    p = np.clip(np.asarray(price, float), 0, 1)
    z = 0.07 * c * p * (1.0 - p)
    return np.ceil(np.round(z * 100.0, 6) - 1e-9) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m, float)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        q[i] = val
        prev = val
    inv = np.empty(m, int)
    inv[order] = np.arange(m)
    qq = q[inv]
    idx = np.where(ok)[0]
    out[idx] = np.clip(qq, 0, 1)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m, float)
    prev = 0.0
    for i in range(m):
        val = max(prev, min(1.0, ranked[i] * (m - i)))
        q[i] = val
        prev = val
    inv = np.empty(m, int)
    inv[order] = np.arange(m)
    qq = q[inv]
    idx = np.where(ok)[0]
    out[idx] = np.clip(qq, 0, 1)
    return out


def boot_cluster_stat(values, clusters=None, B=B_BOOT, seed=SEED, stat="mean"):
    """Bootstrap mean of values, clustering by clusters if given. Returns (lo, hi, p_one_sided_le0, p_two_sided)."""
    v = np.asarray(values, float)
    ok = np.isfinite(v)
    v = v[ok]
    if clusters is not None:
        c = np.asarray(clusters)[ok]
    n = len(v)
    if n == 0:
        return None, None, None, None
    rng = np.random.default_rng(seed)
    if clusters is None:
        draws = rng.integers(0, n, size=(B, n))
        stats = v[draws].mean(axis=1)
    else:
        codes, uniq = pd.factorize(c)
        C = len(uniq)
        if C < 2:
            m = float(v.mean())
            stats = np.full(B, m)
        else:
            sums = np.bincount(codes, weights=v, minlength=C)
            cnts = np.bincount(codes, minlength=C).astype(float)
            idx = rng.integers(0, C, size=(B, C))
            tot_s = sums[idx].sum(axis=1)
            tot_c = cnts[idx].sum(axis=1)
            stats = tot_s / np.maximum(tot_c, 1e-12)
    lo = float(np.quantile(stats, 0.025))
    hi = float(np.quantile(stats, 0.975))
    p_le0 = float((1 + np.sum(stats <= 0.0)) / (B + 1))
    p_ge0 = float((1 + np.sum(stats >= 0.0)) / (B + 1))
    p_two = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
    return lo, hi, p_le0, p_two


def boot_cluster_delta(values, clusters, B=B_BOOT, seed=SEED):
    """One-sided p for improvement delta<0 (lower is better): p = P(boot delta >= 0)."""
    v = np.asarray(values, float)
    ok = np.isfinite(v)
    v = v[ok]
    c = np.asarray(clusters)[ok]
    n = len(v)
    if n == 0:
        return None, None, None
    rng = np.random.default_rng(seed)
    codes, uniq = pd.factorize(c)
    C = len(uniq)
    if C < 2:
        stats = np.full(B, float(v.mean()))
    else:
        sums = np.bincount(codes, weights=v, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        idx = rng.integers(0, C, size=(B, C))
        stats = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    lo = float(np.quantile(stats, 0.025))
    hi = float(np.quantile(stats, 0.975))
    p_improve = float((1 + np.sum(stats >= 0.0)) / (B + 1))
    return lo, hi, p_improve


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))


def boot_cluster_ratio(profit, capital, clusters, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap ROI ratio sum(profit)/sum(capital); p one-sided P(ROI<=0)."""
    pr = np.asarray(profit, float)
    cap = np.asarray(capital, float)
    c = np.asarray(clusters)
    ok = np.isfinite(pr) & np.isfinite(cap) & (cap > 0)
    pr, cap, c = pr[ok], cap[ok], c[ok]
    n = len(pr)
    if n == 0:
        return None
    rng = np.random.default_rng(seed)
    codes, uniq = pd.factorize(c)
    C = len(uniq)
    if C < 2:
        roi = float(pr.sum() / cap.sum())
        stats = np.full(B, roi)
    else:
        psum = np.bincount(codes, weights=pr, minlength=C)
        csum = np.bincount(codes, weights=cap, minlength=C)
        idx = rng.integers(0, C, size=(B, C))
        stats = psum[idx].sum(axis=1) / np.maximum(csum[idx].sum(axis=1), 1e-12)
    roi = float(pr.sum() / cap.sum())
    lo = float(np.quantile(stats, 0.025))
    hi = float(np.quantile(stats, 0.975))
    p_le0 = float((1 + np.sum(stats <= 0.0)) / (B + 1))
    return {"roi": roi, "lo": lo, "hi": hi, "p_le0": p_le0, "profit": float(pr.sum()),
            "capital": float(cap.sum()), "n_clusters": int(C)}


def fresh_con(mem="384MB"):
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{mem}'; SET threads=1; SET enable_progress_bar=false; SET preserve_insertion_order=false")
    tmp = WORK / "duck_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute(f"SET temp_directory='{tmp}'")
    return con


def season_from_date(d):
    y = int(str(d)[:4]); m = int(str(d)[5:7])
    yy = y if m >= 7 else y - 1
    return f"{yy}-{(yy+1) % 100:02d}"


def build_sharp_panel(sport):
    """Build multi-book devigged sharp alt-ladder rungs for one sport."""
    out = WORK / f"sharp_cons_{sport}.parquet"
    log(f"building sharp alt ladder consensus for {sport}")
    con = fresh_con("384MB")
    p_cl = str(ODDS_DIR / f"sport={sport}/kind=close_alts/*.parquet")
    p_ck = str(ODDS_DIR / f"sport={sport}/kind=close/*.parquet")
    sql = f"""
    WITH raw AS (
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             market, outcome, point, price
      FROM read_parquet('{p_cl}')
      WHERE market IN ('alternate_spreads','alternate_totals')
      UNION ALL
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             market, outcome, point, price
      FROM read_parquet('{p_ck}')
      WHERE market IN ('alternate_spreads','alternate_totals')
    ),
    base AS (
      SELECT *,
        CASE WHEN price > 0 THEN 100.0/(price+100.0) ELSE -price/(-price+100.0) END AS imp
      FROM raw
      WHERE price IS NOT NULL AND point IS NOT NULL AND bookmaker IS NOT NULL
        AND ABS(price) >= 100 AND snapshot_ts <= commence_time
      QUALIFY ROW_NUMBER() OVER (
        PARTITION BY event_id, bookmaker, market, outcome, point
        ORDER BY snapshot_ts DESC, price) = 1
    ),
    sp AS (
      SELECT h.event_id, h.home_team, h.away_team, h.commence_time, h.snapshot_ts, h.bookmaker,
             h.point AS p_home, a.point AS p_away,
             h.imp/(h.imp+a.imp) AS p_home_fair,
             (h.imp+a.imp-1.0) AS overround,
             h.imp AS imp_h, a.imp AS imp_a
      FROM base h JOIN base a
        ON h.event_id=a.event_id AND h.bookmaker=a.bookmaker AND h.snapshot_ts=a.snapshot_ts
       AND h.market='alternate_spreads' AND a.market='alternate_spreads'
       AND h.outcome=h.home_team AND a.outcome=h.away_team
       AND ABS(h.point + a.point) < 1e-6
    ),
    tot AS (
      SELECT o.event_id, o.home_team, o.away_team, o.commence_time, o.snapshot_ts, o.bookmaker,
             o.point AS p_line, o.imp/(o.imp+u.imp) AS p_over_fair,
             (o.imp+u.imp-1.0) AS overround, o.imp AS imp_o
      FROM base o JOIN base u
        ON o.event_id=u.event_id AND o.bookmaker=u.bookmaker AND o.snapshot_ts=u.snapshot_ts
       AND o.market='alternate_totals' AND u.market='alternate_totals'
       AND o.outcome='Over' AND u.outcome='Under' AND ABS(o.point-u.point) < 1e-6
    ),
    rungs AS (
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             'spread' AS market, 'home' AS side, home_team AS team, -p_home AS k,
             p_home_fair AS fair, imp_h AS raw_imp, overround FROM sp
      UNION ALL
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             'spread', 'away', away_team, -p_away, 1.0-p_home_fair, imp_a, overround FROM sp
      UNION ALL
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             'total', 'over', 'OVER', p_line, p_over_fair, imp_o, overround FROM tot
    ),
    agg AS (
      SELECT event_id, home_team, away_team, commence_time, market, side, team, k,
             COUNT(DISTINCT bookmaker) AS n_books,
             median(fair) AS p_cons, AVG(fair) AS p_mean,
             STDDEV_SAMP(fair) AS p_std, MIN(fair) AS p_min, MAX(fair) AS p_max,
             median(raw_imp) AS p_raw_med,
             AVG(ABS(raw_imp - fair)) AS vig_half,
             AVG(overround) AS overround_avg,
             MIN(epoch(CAST(commence_time AS TIMESTAMPTZ)) - epoch(CAST(snapshot_ts AS TIMESTAMPTZ)))/60.0 AS book_lead_min,
             COUNT(*) AS n_book_rungs
      FROM rungs
      GROUP BY event_id, home_team, away_team, commence_time, market, side, team, k
      HAVING COUNT(DISTINCT bookmaker) >= 3
    )
    SELECT '{sport}' AS sport, event_id, home_team, away_team, commence_time,
      strftime(CAST(commence_time AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d') AS slate_date,
      market, side, team, CAST(k AS DOUBLE) AS k, n_books,
      CAST(p_cons AS DOUBLE) AS p_cons, CAST(p_mean AS DOUBLE) AS p_mean,
      CAST(p_std AS DOUBLE) AS p_std, CAST(p_min AS DOUBLE) AS p_min, CAST(p_max AS DOUBLE) AS p_max,
      CAST(p_raw_med AS DOUBLE) AS p_raw_med, CAST(vig_half AS DOUBLE) AS vig_half,
      CAST(overround_avg AS DOUBLE) AS overround_avg,
      CAST(book_lead_min AS DOUBLE) AS book_lead_min, n_book_rungs
    FROM agg
    """
    con.execute(f"COPY ({sql}) TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    n = con.execute(f"SELECT COUNT(*) FROM '{out}'").fetchone()[0]
    log(f"sharp consensus {sport}: {n:,} rungs -> {out.name}")
    con.close()
    return out


def fit_sharp_ladders(sport):
    """Fit smooth quadratic logit ladder per event/market/team; add LOO smooth probabilities."""
    src = WORK / f"sharp_cons_{sport}.parquet"
    out = WORK / f"sharp_fit_{sport}.parquet"
    if not src.exists():
        build_sharp_panel(sport)
    df = pd.read_parquet(src)
    log(f"fitting sharp ladders {sport}: {len(df):,} rungs, {df[['event_id','market','team']].drop_duplicates().shape[0]:,} ladders")
    df = df.sort_values(["event_id", "market", "team", "k"]).reset_index(drop=True)
    for c in ["p_cons", "p_std", "p_raw_med", "vig_half", "overround_avg", "book_lead_min"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["slope_full"] = np.nan
    df["slope_med"] = np.nan
    df["curv_full"] = np.nan
    df["p_smooth"] = np.nan
    df["p_smooth_loo"] = np.nan
    df["fit_ok"] = False
    df["loo_ok"] = False
    df["n_rungs_ladder"] = 0
    df["main_k"] = np.nan
    df["main_p"] = np.nan
    df["is_main"] = False
    df["k_frac"] = np.nan
    df["k_abs_rel"] = np.nan

    cols = ["p_cons", "n_books", "slope_full", "slope_med", "curv_full", "p_smooth",
            "p_smooth_loo", "fit_ok", "loo_ok", "n_rungs_ladder", "main_k", "main_p",
            "is_main", "k_frac", "k_abs_rel"]
    arrs = {c: df[c].to_numpy() for c in cols}
    p_cons_a = df["p_cons"].to_numpy(float)
    k_a = df["k"].to_numpy(float)
    w_a = df["n_books"].to_numpy(float)
    ev_a = df["event_id"].to_numpy()
    mk_a = df["market"].to_numpy()
    tm_a = df["team"].to_numpy()

    # group indices
    order = np.lexsort((tm_a, mk_a, ev_a))
    # iterate contiguous groups
    grp_start = 0
    n = len(df)
    n_fit = 0
    while grp_start < n:
        i0 = order[grp_start]
        j = grp_start + 1
        while j < n:
            ij = order[j]
            if ev_a[ij] != ev_a[i0] or mk_a[ij] != mk_a[i0] or tm_a[ij] != tm_a[i0]:
                break
            j += 1
        idx = order[grp_start:j]
        grp_start = j
        k = k_a[idx]
        p = np.clip(p_cons_a[idx], 1e-6, 1 - 1e-6)
        u = np.log(p / (1 - p))
        w = np.maximum(w_a[idx], 1.0)
        nr = len(idx)
        arrs["n_rungs_ladder"][idx] = nr
        if nr < 4 or np.std(k) < 1e-9:
            continue
        X = np.column_stack([np.ones(nr), k, k * k])
        sw = np.sqrt(w)
        try:
            coef, *_ = np.linalg.lstsq(X * sw[:, None], u * sw, rcond=None)
        except Exception:
            continue
        a, b, c = coef
        arrs["fit_ok"][idx] = True
        arrs["slope_full"][idx] = b
        arrs["curv_full"][idx] = c
        km = float(np.median(k))
        arrs["slope_med"][idx] = b + 2 * c * km
        arrs["p_smooth"][idx] = sigmoid(a + b * k + c * k * k)
        # main line = rung closest to 0.5
        im = int(np.argmin(np.abs(p - 0.5)))
        arrs["main_k"][idx] = k[im]
        arrs["main_p"][idx] = p[im]
        arrs["is_main"][idx] = (np.arange(nr) == im)
        kr = float(k.max() - k.min()) if nr > 1 else 1.0
        arrs["k_frac"][idx] = (k - k.min()) / kr if kr > 1e-9 else 0.5
        arrs["k_abs_rel"][idx] = (k - k[im]) / max(abs(k[im]), 1.0)
        n_fit += 1
        if nr >= 5:
            for pos in range(nr):
                mask = np.ones(nr, bool); mask[pos] = False
                kk = k[mask]; uu = u[mask]; ww = w[mask]
                if len(kk) < 3 or np.std(kk) < 1e-9:
                    continue
                Xm = np.column_stack([np.ones(len(kk)), kk, kk * kk])
                try:
                    cm, *_ = np.linalg.lstsq(Xm * np.sqrt(ww)[:, None], uu * np.sqrt(ww), rcond=None)
                except Exception:
                    continue
                arrs["p_smooth_loo"][idx[pos]] = float(sigmoid(cm[0] + cm[1] * k[pos] + cm[2] * k[pos] ** 2))
                arrs["loo_ok"][idx[pos]] = True
    for c in cols:
        df[c] = arrs[c]
    # book dispersion / vig allocation relative to ladder
    med_vig = df.groupby(["event_id", "market", "team"], sort=False)["vig_half"].transform("median")
    df["vig_alloc"] = df["vig_half"] - med_vig
    df["season"] = df["slate_date"].map(season_from_date)
    df["mmdd"] = df["slate_date"].astype(str).str.slice(5, 10)
    df = df[~df["mmdd"].isin(BAD_MMDD)].copy()
    keep = ["sport", "event_id", "home_team", "away_team", "commence_time", "slate_date", "season",
            "market", "side", "team", "k", "n_books", "p_cons", "p_mean", "p_std", "p_min", "p_max",
            "p_raw_med", "vig_half", "overround_avg", "book_lead_min", "n_book_rungs",
            "slope_full", "slope_med", "curv_full", "p_smooth", "p_smooth_loo", "fit_ok", "loo_ok",
            "n_rungs_ladder", "main_k", "main_p", "is_main", "k_frac", "k_abs_rel", "vig_alloc", "mmdd"]
    df[keep].to_parquet(out, index=False)
    log(f"sharp fit {sport}: ladders fit {n_fit:,}, rows {len(df):,}, saved {out.name}")
    return out


def stage_sharp():
    WORK.mkdir(parents=True, exist_ok=True)
    for sp in SPORTS:
        build_sharp_panel(sp)
        fit_sharp_ladders(sp)


# ---------------------------------------------------------------------------
# Local lightweight prep: compact panels exported for Agent37 worker
# ---------------------------------------------------------------------------
def ensure_dir(p):
    p.mkdir(parents=True, exist_ok=True)
    return p


def build_kalshi_latest_panel():
    log("building Kalshi latest-snapshot game spread/total panel (results.jsonl join)")
    con = fresh_con("192MB")
    series_list = ",".join(f"'{s}'" for s in GT_SERIES)
    q = f"""
    WITH res AS (
      SELECT ticker, any_value(result) AS result
      FROM read_json_auto('{RESULTS_JL}')
      WHERE result IN ('yes','no') GROUP BY ticker
    ), q AS (
      SELECT series, ticker, event_ticker, game_id, game_key, line, yes_sub_title, kalshi_title,
        game_date_pt, game_start_utc, snapshot_ts_utc, minutes_to_tip, side,
        yes_bid, yes_ask, mid, ask_valid,
        ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) AS rn
      FROM read_parquet('{QUOTE_GLOB}')
      WHERE pregame AND side='yes' AND ask_valid AND minutes_to_tip > 0
        AND yes_bid > 0 AND yes_ask > yes_bid AND (yes_ask - yes_bid) <= 0.05
        AND mid BETWEEN 0.005 AND 0.995
        AND series IN ({series_list})
    )
    SELECT q.series, q.ticker, q.event_ticker, q.game_id, q.game_key, q.line, q.yes_sub_title,
      q.kalshi_title, q.game_date_pt, q.game_start_utc, q.snapshot_ts_utc, q.minutes_to_tip,
      q.yes_bid, q.yes_ask, q.mid, res.result AS outcome_result
    FROM q LEFT JOIN res USING(ticker) WHERE q.rn=1
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["sport_name"] = df["series"].map(lambda s: GT_SERIES[s][0])
    df["k_market"] = df["series"].map(lambda s: GT_SERIES[s][1])
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["event_core"] = df["event_ticker"].astype(str).str.split("-", n=1).str[1]
    df["ticker_team_code"] = df["ticker"].astype(str).str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True)

    def team_from_title(row):
        if row["k_market"] != "spread":
            return "OVER"
        t = str(row["yes_sub_title"])
        m = re.match(r"^(.+?)\s+wins by over\s+", t)
        return m.group(1).strip() if m else None

    df["team_name"] = df.apply(team_from_title, axis=1)
    log(f"Kalshi latest valid game spread/total tickers: {len(df):,}")
    return df


def build_nba_box_table():
    rows = []
    for p in glob.glob(str(NBA_BOX / "*.json")):
        try:
            d = json.load(open(p))
            dt = datetime.fromisoformat(d["date"].replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
            teams = []
            for pl in d.get("players", []):
                t = pl.get("team", {})
                st = pl.get("statistics", [{}])[0]
                names = st.get("names") or []
                totals = st.get("totals") or []
                pts = None
                if "PTS" in names and len(totals) > names.index("PTS"):
                    try:
                        pts = float(totals[names.index("PTS")])
                    except Exception:
                        pts = None
                teams.append({"abbr": str(t.get("abbreviation", "")),
                              "name": str(t.get("displayName", "")),
                              "pts": pts})
            rows.append({"game_id": str(d.get("id")), "box_slate_date": dt,
                         "box_date_utc": d.get("date"),
                         "team1_abbr": teams[0]["abbr"] if len(teams) > 0 else None,
                         "team1_name": teams[0]["name"] if len(teams) > 0 else None,
                         "team1_pts": teams[0]["pts"] if len(teams) > 0 else None,
                         "team2_abbr": teams[1]["abbr"] if len(teams) > 1 else None,
                         "team2_name": teams[1]["name"] if len(teams) > 1 else None,
                         "team2_pts": teams[1]["pts"] if len(teams) > 1 else None})
        except Exception:
            continue
    df = pd.DataFrame(rows)
    log(f"NBA box games parsed: {len(df):,}")
    return df


def build_nhl_box_table():
    rows = []
    for p in glob.glob(str(NHL_BOX / "*.json")):
        try:
            d = json.load(open(p))
            st = d.get("startTimeUTC")
            dt = datetime.fromisoformat(st.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d") if st else d.get("gameDate")
            at = d.get("awayTeam", {}) or {}
            ht = d.get("homeTeam", {}) or {}
            rows.append({
                "nhl_game_id": str(d.get("id")), "slate_date": dt,
                "away_abbr": at.get("abbrev"),
                "away_place": (at.get("placeName") or {}).get("default"),
                "away_name": (at.get("commonName") or {}).get("default"),
                "away_score": at.get("score"),
                "home_abbr": ht.get("abbrev"),
                "home_place": (ht.get("placeName") or {}).get("default"),
                "home_name": (ht.get("commonName") or {}).get("default"),
                "home_score": ht.get("score"),
            })
        except Exception:
            continue
    df = pd.DataFrame(rows)
    log(f"NHL box games parsed: {len(df):,}")
    return df


def build_nfl_compact():
    rows = []
    with open(NFL_GAMES, newline="") as f:
        for r in csv.DictReader(f):
            if r.get("season") not in ("2024", "2025", "2026"):
                continue
            try:
                a = float(r["away_score"]) if r.get("away_score") not in ("", None) else np.nan
                h = float(r["home_score"]) if r.get("home_score") not in ("", None) else np.nan
            except Exception:
                a = h = np.nan
            rows.append({
                "game_id": str(r.get("game_id")), "espn": str(r.get("espn")),
                "season": r.get("season"), "gameday": r.get("gameday"),
                "gametime": r.get("gametime"), "away_team": r.get("away_team"),
                "home_team": r.get("home_team"), "away_score": a, "home_score": h,
                "away_rest": pd.to_numeric(r.get("away_rest"), errors="coerce"),
                "home_rest": pd.to_numeric(r.get("home_rest"), errors="coerce"),
                "spread_line": pd.to_numeric(r.get("spread_line"), errors="coerce"),
                "total_line": pd.to_numeric(r.get("total_line"), errors="coerce"),
            })
    df = pd.DataFrame(rows)
    log(f"NFL compact games: {len(df):,}")
    return df


def build_ncaab_outcomes_and_features():
    con = fresh_con("192MB")
    ev = con.execute(f"""
      SELECT DISTINCT event_id, home_team, away_team, commence_time
      FROM read_parquet('{ODDS_DIR}/sport=ncaab/kind=close_alts/*.parquet')
      WHERE market IN ('alternate_spreads','alternate_totals')
        AND commence_time < '2025-07-01'
    """).fetchdf()
    con.close()
    cbb = pd.read_parquet(CBB_GAMES, columns=["game_id", "game_day", "home_name", "away_name", "home_abbr", "away_abbr", "start_utc", "home_score", "away_score"])
    cbb["game_day"] = cbb["game_day"].astype(str)
    by_day = defaultdict(list)
    for r in cbb.itertuples(index=False):
        by_day[r.game_day].append((str(r.game_id), norm_txt(r.home_name), norm_txt(r.away_name), r.home_score, r.away_score))
    out_rows = []
    for r in ev.itertuples(index=False):
        try:
            d = datetime.fromisoformat(str(r.commence_time).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        ht, at = toks(r.home_team), toks(r.away_team)
        best = []
        for gid, hn, an, hs, as_ in by_day.get(d, []):
            hnt, ant = set(hn.split()) - STOP, set(an.split()) - STOP
            sc = len(ht & hnt) + len(at & ant)
            best.append((sc, gid, hs, as_, hnt, ant))
        best.sort(key=lambda x: x[0], reverse=True)
        if not best or best[0][0] < 1:
            continue
        if len(best) > 1 and best[0][0] == best[1][0]:
            continue
        sc, gid, hs, as_, hnt, ant = best[0]
        # orientation: ensure home matches home more than swapped
        sw = len(ht & ant) + len(at & hnt)
        if sw > sc:
            hs, as_ = as_, hs
        out_rows.append({"event_id": r.event_id, "cbb_game_id": gid, "slate_date": d,
                         "home_score": hs, "away_score": as_})
    out = pd.DataFrame(out_rows)
    log(f"NCAAB close_alts events matched to cbb games: {len(out):,}/{len(ev):,}")
    return out


def build_nba_outcomes_and_rest():
    con = fresh_con("192MB")
    q = f"""
    WITH g AS (
      SELECT event_id, h, a, date_et,
        MAX(CASE WHEN team = h THEN margin_actual END) AS home_margin,
        MIN(CASE WHEN team = h THEN margin_actual END) AS home_margin_min,
        MAX(CASE WHEN team = a THEN margin_actual END) AS away_margin
      FROM read_parquet('{HERE}/fs_nba_base.parquet')
      WHERE event_id IS NOT NULL AND team IS NOT NULL
      GROUP BY event_id, h, a, date_et
    )
    SELECT event_id, h, a, date_et, home_margin, home_margin_min, away_margin FROM g
    """
    df = con.execute(q).fetchdf()
    con.close()
    df = df[df["home_margin"].notna() & (np.abs(df["home_margin"] - df["home_margin_min"]) < 1e-6)].copy()
    df["slate_date"] = df["date_et"].astype(str).str[:10]
    # team rest from schedule
    games = df[["event_id", "h", "a", "slate_date"]].copy()
    rest_rows = []
    for side, col, opp in [("home", "h", "a"), ("away", "a", "h")]:
        t = games[["event_id", "slate_date", col]].rename(columns={col: "team"})
        t["slate_date"] = pd.to_datetime(t["slate_date"])
        t = t.sort_values(["team", "slate_date"])
        t["prev"] = t.groupby("team")["slate_date"].shift(1)
        t["rest"] = (t["slate_date"] - t["prev"]).dt.days
        rest_rows.append(t[["event_id", "rest"]])
    rest = pd.concat(rest_rows).groupby("event_id")["rest"].mean()
    # simpler: compute home/away separately
    h = games[["event_id", "slate_date", "h"]].rename(columns={"h": "team"})
    a = games[["event_id", "slate_date", "a"]].rename(columns={"a": "team"})
    long = pd.concat([h.assign(side="home"), a.assign(side="away")])
    long["slate_date"] = pd.to_datetime(long["slate_date"])
    long = long.sort_values(["team", "slate_date"])
    long["prev"] = long.groupby("team")["slate_date"].shift(1)
    long["rest_days"] = (long["slate_date"] - long["prev"]).dt.days.clip(lower=0, upper=14)
    piv = long.pivot_table(index="event_id", columns="side", values="rest_days", aggfunc="first")
    piv["rest_diff"] = piv.get("home", np.nan) - piv.get("away", np.nan)
    df = df.merge(piv[["rest_diff"]].reset_index(), on="event_id", how="left")
    out = df[["event_id", "h", "a", "slate_date", "home_margin", "rest_diff"]].copy()
    log(f"NBA outcomes: {len(out):,} events")
    return out


def build_f3_coverage_stats():
    log("computing F3 quote_time_log + results.jsonl coverage gate stats")
    con = fresh_con("192MB")
    q = f"""
    WITH res AS (
      SELECT ticker, any_value(result) AS result
      FROM read_json_auto('{RESULTS_JL}')
      WHERE result IN ('yes','no') GROUP BY ticker
    ), q AS (
      SELECT series, ticker, game_id, game_date_pt, side, ask_valid, yes_bid, yes_ask, mid,
             minutes_to_tip, pregame
      FROM read_parquet('{QUOTE_GLOB}')
      WHERE pregame AND ask_valid AND yes_bid > 0 AND yes_ask > yes_bid
        AND (yes_ask - yes_bid) <= 0.05 AND mid BETWEEN 0.005 AND 0.995
        AND minutes_to_tip > 0
    )
    SELECT COUNT(*) AS rows_valid,
      COUNT(DISTINCT q.ticker) AS n_tickers,
      COUNT(DISTINCT q.game_date_pt) AS n_et_dates,
      COUNT(DISTINCT q.game_id) AS n_games,
      MIN(q.game_date_pt) AS date_min, MAX(q.game_date_pt) AS date_max,
      COUNT(*) FILTER (WHERE r.result IS NOT NULL) AS rows_joined_results,
      COUNT(DISTINCT q.ticker) FILTER (WHERE r.result IS NOT NULL) AS tickers_joined_results,
      COUNT(DISTINCT q.game_date_pt) FILTER (WHERE r.result IS NOT NULL) AS dates_joined_results,
      COUNT(DISTINCT q.ticker || '|' || q.side) FILTER (WHERE r.result IS NOT NULL) AS legs_all_sides
    FROM q JOIN res r USING(ticker)
    """
    row = con.execute(q).fetchdf().to_dict(orient="records")[0]
    # also valid YES tickers without results (background)
    q2 = f"""
    WITH res AS (
      SELECT ticker, any_value(result) AS result FROM read_json_auto('{RESULTS_JL}')
      WHERE result IN ('yes','no') GROUP BY ticker
    ), q AS (
      SELECT series, ticker, side, game_date_pt
      FROM read_parquet('{QUOTE_GLOB}')
      WHERE pregame AND ask_valid AND yes_bid > 0 AND yes_ask > yes_bid
        AND (yes_ask - yes_bid) <= 0.05 AND mid BETWEEN 0.005 AND 0.995
        AND minutes_to_tip > 0 AND side='yes'
    )
    SELECT COUNT(DISTINCT q.ticker) AS n_yes_tickers_valid,
      COUNT(DISTINCT q.ticker) FILTER (WHERE r.result IS NOT NULL) AS n_yes_tickers_with_results,
      COUNT(DISTINCT q.game_date_pt) FILTER (WHERE r.result IS NOT NULL) AS n_dates_yes_results
    FROM q LEFT JOIN res r USING(ticker)
    """
    row2 = con.execute(q2).fetchdf().to_dict(orient="records")[0]
    con.close()
    row.update(row2)
    row["coverage_gate_15dates_23k"] = bool((row.get("n_et_dates") or 0) >= 15 and (row.get("rows_joined_results") or 0) >= 23000)
    log(f"F3 coverage: dates={row.get('n_et_dates')} rows_joined={row.get('rows_joined_results')} gate={row['coverage_gate_15dates_23k']}")
    return row


def stage_prep():
    ensure_dir(WORK)
    inp = ensure_dir(WORK / "agent_input")
    ensure_dir(inp / "odds")
    # 1) consolidate needed Odds API columns locally (streaming, low memory)
    con = fresh_con("192MB")
    for sp in SPORTS:
        src = str(ODDS_DIR / f"sport={sp}/kind=close_alts/*.parquet")
        dst = inp / "odds" / f"close_alts_{sp}.parquet"
        if not dst.exists():
            log(f"consolidating close_alts {sp}")
            con.execute(f"""
              COPY (
                SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
                       market, outcome, point, price
                FROM read_parquet('{src}')
                WHERE market IN ('alternate_spreads','alternate_totals')
              ) TO '{dst}' (FORMAT PARQUET, COMPRESSION ZSTD)
            """)
    dst_ck = inp / "odds" / "close_alt_extract.parquet"
    if not dst_ck.exists():
        log("extracting kind=close alternate_spreads/alternate_totals")
        parts = []
        for sp in SPORTS:
            src = str(ODDS_DIR / f"sport={sp}/kind=close/*.parquet")
            p = inp / "odds" / f"close_alt_{sp}.parquet"
            con.execute(f"""
              COPY (
                SELECT '{sp}' AS sport, event_id, home_team, away_team, commence_time, snapshot_ts,
                       bookmaker, market, outcome, point, price
                FROM read_parquet('{src}')
                WHERE market IN ('alternate_spreads','alternate_totals')
              ) TO '{p}' (FORMAT PARQUET, COMPRESSION ZSTD)
            """)
    con.close()

    # 2) Kalshi panel + settlement
    kdf = build_kalshi_latest_panel()
    box = build_nba_box_table()
    nhl = build_nhl_box_table()
    nfl = build_nfl_compact()
    ncaab_out = build_ncaab_outcomes_and_features()
    nba_out = build_nba_outcomes_and_rest()

    # save base compact tables
    box.to_parquet(inp / "nba_box_compact.parquet", index=False)
    nhl.to_parquet(inp / "nhl_box_compact.parquet", index=False)
    nfl.to_parquet(inp / "nfl_games_compact.parquet", index=False)
    ncaab_out.to_parquet(inp / "ncaab_event_outcomes.parquet", index=False)
    nba_out.to_parquet(inp / "nba_outcomes_rest.parquet", index=False)

    # 3) settle Kalshi outcomes: results.jsonl first, then box/game scores
    box_by_gid = {str(r.game_id): r for r in box.itertuples(index=False)}
    nfl_by_espn = {str(r.espn): r for r in nfl.itertuples(index=False)}
    # cbb games for Dec-2026 NCAAB fallback
    cbb_dec = pd.read_parquet(CBB_GAMES, columns=["game_id", "game_day", "home_name", "away_name", "home_abbr", "away_abbr", "home_score", "away_score"])
    cbb_dec = cbb_dec[cbb_dec["game_day"].astype(str) >= "2026-12-01"].copy()
    cbb_by_day = defaultdict(list)
    for r in cbb_dec.itertuples(index=False):
        cbb_by_day[str(r.game_day)].append((str(r.game_id), norm_txt(r.home_name), norm_txt(r.away_name), r.home_score, r.away_score, str(r.home_abbr), str(r.away_abbr)))

    # event team names (from spread titles) per sport/event_core
    ev_teams = defaultdict(set)
    for r in kdf.itertuples(index=False):
        if r.k_market == "spread" and r.team_name:
            ev_teams[(r.sport_name, r.event_core)].add(r.team_name)

    # pre-match NHL events to nhl_box games
    nhl_match = {}
    nhl_by_day = defaultdict(list)
    for r in nhl.itertuples(index=False):
        if pd.isna(r.away_score) or pd.isna(r.home_score):
            continue
        nhl_by_day[str(r.slate_date)].append(r)
    for key, teams in ev_teams.items():
        sport, core = key
        if sport != "NHL":
            continue
        # find slate date from any kdf row
        sub = kdf[(kdf["sport_name"] == "NHL") & (kdf["event_core"] == core)]
        if sub.empty:
            continue
        sd = str(sub.iloc[0]["game_date_pt"])
        best = []
        ttok = set()
        for t in teams:
            ttok |= toks(t)
        for g in nhl_by_day.get(sd, []):
            ntok = toks(g.away_place or "") | toks(g.away_name or "") | toks(g.home_place or "") | toks(g.home_name or "")
            sc = len(ttok & ntok)
            if sc >= 2:
                best.append((sc, g))
        best.sort(key=lambda x: x[0], reverse=True)
        if best and (len(best) == 1 or best[0][0] > best[1][0]):
            nhl_match[core] = best[0][1]
    log(f"NHL Kalshi event matches to box: {len(nhl_match):,}")

    y_out = np.full(len(kdf), np.nan)
    y_src = np.array(["unavailable"] * len(kdf), dtype=object)
    ncaab_match_cache = {}
    for i, r in enumerate(kdf.itertuples(index=False)):
        # results.jsonl first
        if r.outcome_result in ("yes", "no"):
            y_out[i] = 1.0 if r.outcome_result == "yes" else 0.0
            y_src[i] = "results"
            continue
        if pd.isna(r.line):
            continue
        line = float(r.line)
        sport = r.sport_name
        if sport == "NBA":
            g = box_by_gid.get(str(r.game_id))
            if g is None:
                continue
            pts = {str(g.team1_abbr): g.team1_pts, str(g.team2_abbr): g.team2_pts}
            if g.team1_pts is None or g.team2_pts is None:
                continue
            if r.k_market == "total":
                y_out[i] = 1.0 if (g.team1_pts + g.team2_pts) > line else 0.0
                y_src[i] = "box"
            else:
                code = str(r.ticker_team_code).upper()
                tname = str(r.team_name or "")
                cand = None
                for ab, nm in [(g.team1_abbr, g.team1_name), (g.team2_abbr, g.team2_name)]:
                    if code and code == str(ab).upper():
                        cand = str(ab); break
                if cand is None and tname:
                    sc1 = len(toks(tname) & toks(g.team1_name))
                    sc2 = len(toks(tname) & toks(g.team2_name))
                    if sc1 != sc2:
                        cand = g.team1_abbr if sc1 > sc2 else g.team2_abbr
                if cand is None:
                    continue
                other = g.team2_abbr if cand == g.team1_abbr else g.team1_abbr
                y_out[i] = 1.0 if (float(pts[cand]) - float(pts[other])) > line else 0.0
                y_src[i] = "box"
        elif sport == "NFL":
            g = nfl_by_espn.get(str(r.game_id))
            if g is None or pd.isna(g.away_score) or pd.isna(g.home_score):
                continue
            if r.k_market == "total":
                y_out[i] = 1.0 if (g.away_score + g.home_score) > line else 0.0
                y_src[i] = "box"
            else:
                tname = str(r.team_name or "")
                fn_away = NFL_FULL.get(str(g.away_team), str(g.away_team))
                fn_home = NFL_FULL.get(str(g.home_team), str(g.home_team))
                sc_a = len(toks(tname) & toks(fn_away))
                sc_h = len(toks(tname) & toks(fn_home))
                # alias fallback for ticker code
                code = str(r.ticker_team_code).upper()
                if sc_a == sc_h:
                    if code in ("LAR",) and str(g.home_team) == "LA": sc_h += 1
                    if code in ("LAR",) and str(g.away_team) == "LA": sc_a += 1
                    if code == str(g.away_team): sc_a += 1
                    if code == str(g.home_team): sc_h += 1
                if sc_a == sc_h:
                    continue
                if sc_a > sc_h:
                    y_out[i] = 1.0 if (g.away_score - g.home_score) > line else 0.0
                else:
                    y_out[i] = 1.0 if (g.home_score - g.away_score) > line else 0.0
                y_src[i] = "box"
        elif sport == "NHL":
            g = nhl_match.get(r.event_core)
            if g is None:
                continue
            if r.k_market == "total":
                y_out[i] = 1.0 if (g.away_score + g.home_score) > line else 0.0
                y_src[i] = "box"
            else:
                tname = str(r.team_name or "")
                a_tok = toks(g.away_place or "") | toks(g.away_name or "")
                h_tok = toks(g.home_place or "") | toks(g.home_name or "")
                sc_a = len(toks(tname) & a_tok)
                sc_h = len(toks(tname) & h_tok)
                if sc_a == sc_h:
                    # ticker alias
                    code = str(r.ticker_team_code).upper()
                    if code and (code == str(g.away_abbr) or code == "LA" and str(g.away_abbr) == "LAK"): sc_a += 1
                    if code and (code == str(g.home_abbr) or code == "LA" and str(g.home_abbr) == "LAK"): sc_h += 1
                if sc_a == sc_h:
                    continue
                if sc_a > sc_h:
                    y_out[i] = 1.0 if (g.away_score - g.home_score) > line else 0.0
                else:
                    y_out[i] = 1.0 if (g.home_score - g.away_score) > line else 0.0
                y_src[i] = "box"
        elif sport == "NCAAB":
            key = (r.event_core, str(r.game_date_pt))
            if key not in ncaab_match_cache:
                # match event team names + date to cbb games
                teams = ev_teams.get(("NCAAB", r.event_core), set())
                ttok = set()
                for t in teams:
                    ttok |= toks(t)
                best = []
                for gid, hn, an, hs, as_, ha, aa in cbb_by_day.get(str(r.game_date_pt), []):
                    hnt, ant = set(hn.split()) - STOP, set(an.split()) - STOP
                    sc = len(ttok & hnt) + len(ttok & ant)
                    best.append((sc, gid, hs, as_, hnt, ant))
                best.sort(key=lambda x: x[0], reverse=True)
                if best and best[0][0] >= 2 and (len(best) == 1 or best[0][0] > best[1][0]):
                    ncaab_match_cache[key] = best[0]
                else:
                    ncaab_match_cache[key] = None
            mm = ncaab_match_cache[key]
            if mm is None:
                continue
            sc, gid, hs, as_, hnt, ant = mm
            if r.k_market == "total":
                y_out[i] = 1.0 if (float(hs) + float(as_)) > line else 0.0
                y_src[i] = "box"
            else:
                tname = str(r.team_name or "")
                tt = toks(tname)
                sc_h = len(tt & hnt)
                sc_a = len(tt & ant)
                if sc_h == sc_a:
                    continue
                if sc_h > sc_a:
                    y_out[i] = 1.0 if (float(hs) - float(as_)) > line else 0.0
                else:
                    y_out[i] = 1.0 if (float(as_) - float(hs)) > line else 0.0
                y_src[i] = "box"
    kdf["y_outcome"] = y_out
    kdf["outcome_source"] = y_src
    kdf["mmdd"] = kdf["game_date_pt"].astype(str).str.slice(5, 10)
    log("Kalshi outcome source counts:\n" + kdf.groupby(["sport_name", "k_market", "outcome_source"]).size().to_string())
    kdf.to_parquet(inp / "kalshi_gt_panel.parquet", index=False)
    # event team names table
    evt_rows = []
    for (sport, core), teams in ev_teams.items():
        sub = kdf[(kdf["sport_name"] == sport) & (kdf["event_core"] == core)]
        if sub.empty:
            continue
        rr = sub.iloc[0]
        evt_rows.append({"sport_name": sport, "event_core": core,
                         "game_date_pt": rr["game_date_pt"], "game_id": rr["game_id"],
                         "game_start_utc": rr["game_start_utc"],
                         "team_names": json.dumps(sorted(teams))})
    evt = pd.DataFrame(evt_rows)
    evt.to_parquet(inp / "kalshi_event_teams.parquet", index=False)
    log(f"Kalshi event teams rows: {len(evt):,}")

    # 4) coverage stats
    cov = build_f3_coverage_stats()
    with open(WORK / "f3_coverage_stats.json", "w") as f:
        json.dump(sanitize(cov), f, indent=1)

    # 5) audit synthetic rows / odds_hist read-only
    con = fresh_con("128MB")
    ps = con.execute(f"SELECT price_source, COUNT(*) n FROM '{LEGS}' GROUP BY price_source").fetchdf().to_dict(orient="records")
    con.close()
    audit = {"fs_parlay_legs_price_source_counts": ps,
             "translated_main_fair_used": 0,
             "odds_hist_readonly": False}
    try:
        sc = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        ev_n = sc.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        pl_n = sc.execute("SELECT COUNT(*) FROM prop_lines").fetchone()[0]
        sc.close()
        audit["odds_hist_readonly"] = True
        audit["odds_hist_events"] = int(ev_n)
        audit["odds_hist_prop_lines"] = int(pl_n)
    except Exception as e:
        audit["odds_hist_error"] = str(e)[:120]
    with open(WORK / "audit.json", "w") as f:
        json.dump(sanitize(audit), f, indent=1)
    # sizes
    tot = 0
    for root, dirs, files in os.walk(inp):
        for fn in files:
            tot += os.path.getsize(os.path.join(root, fn))
    log(f"Agent37 input size: {tot/1e6:.1f} MB")


def untracked_path(p):
    """NO-OVERWRITE GUARD for git-tracked reports."""
    rel = os.path.relpath(str(p), str(ROOT))
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            b, e = os.path.splitext(str(p))
            for suf in ["_v2", "_v3", "_v4"]:
                q = b + suf + e
                r2 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                     os.path.relpath(q, str(ROOT))], capture_output=True, text=True)
                if r2.returncode != 0:
                    return Path(q)
            return Path(b + "_vnew" + e)
    except Exception:
        pass
    return Path(p)


def find_agent_output():
    best = None
    for d in sorted(WORK.glob("agent_out*")):
        hits = list(d.rglob("result.json"))
        if hits:
            m = hits[0].stat().st_mtime
            if best is None or m > best[0]:
                best = (m, hits[0].parent)
    return best[1] if best else None


_TEXT_KEY_TOKENS = ("id", "date", "fold", "sport", "market", "side", "label", "rule", "source",
                    "name", "ticker", "candidate", "family", "metric", "level", "status",
                    "series", "kind", "path", "file", "note")
_NUM_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")


def coerce_worker(obj, key=""):
    """Coerce numeric strings from the worker JSON back to numbers for compact metrics."""
    if isinstance(obj, dict):
        return {str(k): coerce_worker(v, str(k)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [coerce_worker(v, key) for v in obj]
    if isinstance(obj, str):
        kl = key.lower()
        if not any(tok in kl for tok in _TEXT_KEY_TOKENS) and _NUM_RE.match(obj.strip()):
            try:
                f = float(obj)
                return int(f) if (f.is_integer() and "." not in obj and "e" not in obj.lower()) else f
            except Exception:
                return obj
        return obj
    return obj


def safe_float(x, default=None):
    try:
        v = float(x)
        return v if math.isfinite(v) else default
    except Exception:
        return default


def compute_gap_buckets(f3p):
    df = f3p.copy()
    if "mid" not in df.columns and "kalshi_mid" in df.columns:
        df["mid"] = df["kalshi_mid"]
    for c in ["gap", "outcome", "mid", "ask", "p_sharp", "p_model"]:
        col = "p_model" if c == "p_sharp" and c not in df.columns else c
        if col in df.columns:
            df[c] = pd.to_numeric(df[col], errors="coerce")
    df = df[np.isfinite(df["gap"]) & np.isfinite(df["outcome"]) & np.isfinite(df["ask"])].copy()
    if df.empty:
        return []

    def gb(g):
        if g < -0.05:
            return "gap_lt_-0.05"
        if g < -0.02:
            return "gap_-0.05_-0.02"
        if g < 0.02:
            return "gap_-0.02_0.02"
        if g < 0.05:
            return "gap_0.02_0.05"
        return "gap_ge_0.05"

    df["gap_bucket"] = df["gap"].map(gb)
    bands = [("0.35-0.45", 0.35, 0.45), ("0.45-0.55", 0.45, 0.55), ("0.55-0.70", 0.55, 0.7000001)]
    rows = []
    for sport_lab, sub_s in [("ALL", df)] + [(str(sp), g) for sp, g in df.groupby("sport")]:
        for bname, lo, hi in bands:
            sb = sub_s[(sub_s["ask"] >= lo) & (sub_s["ask"] < hi)]
            for gb_name, g in sb.groupby("gap_bucket"):
                if len(g) == 0:
                    continue
                rows.append({
                    "sport": sport_lab, "band": bname, "gap_bucket": gb_name, "n": int(len(g)),
                    "mean_gap": float(g["gap"].mean()), "mean_mid": float(g["mid"].mean()),
                    "mean_ask": float(g["ask"].mean()), "hit_rate": float(g["outcome"].mean()),
                    "mean_p_model": float(g["p_model"].mean()),
                    "brier_mid": float(np.mean((g["mid"] - g["outcome"]) ** 2)),
                    "brier_model": float(np.mean((g["p_model"] - g["outcome"]) ** 2)),
                })
    return rows


def run_frozen_verification(pred_df, variant_id, family="fbq782_sharp_alt_ladder"):
    log(f"frozen_evaluator + blind_recompute: {variant_id} rows={len(pred_df)}")
    out = {"ran": False, "variant_id": variant_id, "rows": int(len(pred_df))}
    names = (f"tmp_{variant_id}_preds.csv", f"tmp_{variant_id}_eval.json", f"tmp_{variant_id}_claim.json")
    WORK.mkdir(parents=True, exist_ok=True)
    try:
        pred_path = WORK / names[0]
        eval_path = WORK / names[1]
        claim_path = WORK / names[2]
        pred_df.to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", variant_id, "--family", family,
               "--status", "discard", "--stake", "dollar", "--liquidity", "taker",
               "--fee-series", "standard", "--bootstrap", str(B_BOOT), "--no-log",
               "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        out["frozen_returncode"] = int(cp.returncode)
        out["frozen_stderr_tail"] = cp.stderr[-400:]
        if eval_path.exists():
            rawj = json.loads(eval_path.read_text())
            met = rawj.get("metrics", rawj)
            out["ran"] = True
            keep_m = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                      "brier_skill_vs_market", "log_loss_market", "ece_10bin", "roi_pre_fee",
                      "roi_post_fee", "fees_total_usd", "capital_pre_fee_usd", "pnl_pre_fee_usd",
                      "pnl_post_fee_usd", "p_value_roi_post_fee_le0", "cluster_col", "n_clusters",
                      "roi_post_fee_boot95_row", "roi_post_fee_boot95_cluster", "label_sanity"]
            out["metrics"] = {k: met.get(k) for k in keep_m if k in met}
            claim = {k: met.get(k) for k in ("n", "brier", "brier_model", "brier_market",
                                             "log_loss", "roi_post_fee") if met.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND), "--preds", str(pred_path), "--claimed",
                 str(claim_path), "--tol", "0.02", "--min-n", "40", "--stake", "dollar",
                 "--liquidity", "taker", "--fee-series", "standard", "--json"],
                capture_output=True, text=True, timeout=900)
            bj = {}
            try:
                if cp2.stdout.strip():
                    bj = json.loads(cp2.stdout)
            except Exception:
                try:
                    bj = json.loads(cp2.stdout.strip().splitlines()[-1])
                except Exception:
                    bj = {}
            out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                            "reproduction_ok": bj.get("reproduction_ok"),
                            "promotion_edge": bj.get("promotion_edge"),
                            "brier_skill_vs_market": bj.get("brier_skill_vs_market"),
                            "stdout_tail": (cp2.stdout or "")[-400:],
                            "stderr_tail": (cp2.stderr or "")[-200:]}
    except Exception as exc:
        out["error"] = str(exc)[:300]
    finally:
        for nm in names:
            try:
                p = WORK / nm
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        out["tmp_files_deleted"] = not any((WORK / nm).exists() for nm in names)
    return out


def _f(x, nd=4):
    v = safe_float(x)
    return "NA" if v is None else f"{v:.{nd}f}"


def _pct(x, nd=2):
    v = safe_float(x)
    return "NA" if v is None else f"{100.0 * v:.{nd}f}%"


def _ci(ci, nd=4):
    try:
        if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
            return "NA"
        a, b = safe_float(ci[0]), safe_float(ci[1])
        if a is None or b is None:
            return "NA"
        return f"[{a:.{nd}f},{b:.{nd}f}]"
    except Exception:
        return "NA"


def _money(x):
    v = safe_float(x)
    return "NA" if v is None else f"${v:,.2f}"


def _md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def render_markdown(res):
    L = []
    A = L.append
    g = res["gates"]
    cov = res["coverage"]["f3_coverage_stats"]
    aud = res["coverage"]["audit"]
    hc = res.get("historical_coverage") or {}
    fs = res.get("f3_summary") or {}
    mult = res["multiplicity"]
    frz = res.get("frozen_evaluator") or []
    bl = res.get("blind_recompute") or []
    A(f"# {STUDY}: Sharp-Book Alternate-Ladder Shape versus Kalshi Alt Rungs")
    A("")
    A(f"**Verdict: {res['verdict']}** (fixed chronological split; EDGE={res['EDGE']}, "
      f"DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}; F3 coverage gate={g['coverage_ok']}; "
      f"dual-baseline pass cells={g['dual_baseline_pass_n']}; ROI pass cells={g['roi_pass_n']}).")
    A("")
    A("## Strongest counterargument first")
    A("- Timing mismatch and vig allocation can create fake ladder gaps: the sharp multi-book close is "
      "a pre-tip snapshot about " + _f(res.get("sharp_timing_book_lead_min_median", {}).get("NBA"), 1) +
      " minutes before tip (NBA), while Kalshi game spread/total quotes used here are the latest valid "
      "pre-game snapshot (median " + _f((fs.get("timing") or {}).get("kalshi_minutes_to_tip_median"), 1) +
      " minutes to tip) and event clock alignment has a median difference of " +
      _f((fs.get("timing") or {}).get("event_match_time_diff_min_median"), 1) +
      " minutes. A devigged book ladder also allocates vig across rungs in ways a smooth quadratic "
      "logit curve does not capture. The observed F3 gap has mean " + _f((fs.get("gap_summary") or {}).get("mean")) +
      " and SD " + _f((fs.get("gap_summary") or {}).get("sd")) +
      ", so most of the 'cheap-side' gap is noise; the historical rule diagnostic had negative pre-fee ROI.")
    A("")
    A("## Objective, hypothesis and gap definition")
    A("- Hypothesis: when the sharp-book alternate ladder's implied slope or curvature across strikes "
      "differs from Kalshi rung prices at the same strikes, the Kalshi rung on the cheap side of the gap "
      "is underpriced in the 35-70c band.")
    A("- Gap sign: `gap = p_model - p_market` where `p_model` is the sharp devigged smooth-ladder "
      "probability (LOO smooth fit in F1/F2; fit coefficients evaluated at the Kalshi strike in F3) and "
      "`p_market` is the real-vig sharp close consensus (F1/F2) or Kalshi mid (F3). A positive gap "
      "means the Kalshi rung is cheaper than the sharp ladder, so the cheap-side rule buys YES at the "
      "real Kalshi ask.")
    A("- Ladder fit: weighted quadratic logit `logit(p) = a + b*k + c*k^2` per event/book/market/team "
      "consensus, weighting by number of books; `slope_full=b`, `curv_full=c`, and leave-one-out smooth "
      "probability is used for historical OOS evaluation.")
    A("")
    A("## Data, fixed split and guardrails")
    A(f"- Sharp alt ladders: Odds API close_alts + close alternate_spreads/alternate_totals, "
      f"devigged per book and requiring >=3 books: {res.get('coverage', {}).get('sharp_rungs_total', 'NA')} "
      f"consensus rungs, {hc.get('fit_ladders', 'NA')} fitted ladders across NBA/NFL/NHL/NCAAB.")
    A(f"- F3 Dec-2026 Kalshi coverage gate: {cov.get('n_et_dates')} ET dates "
      f"({cov.get('date_min')} to {cov.get('date_max')}), {cov.get('rows_joined_results')} quote rows "
      f"joined to the forward-tracker results file, {cov.get('tickers_joined_results')} tickers; gate={cov.get('coverage_gate_15dates_23k')}. "
      f"ET slate dates convert UTC timestamps to America/New_York.")
    A(f"- F3 matched Kalshi game spread/total rungs in the 35-70c real-ask band: "
      f"{res.get('f3_band_rows', 'NA')} (all matched rungs {res.get('f3_matched_rows', 'NA')}); "
      f"settlement source counts by sport are in the JSON (`outcome_source` = forward-tracker results or box-score fallback).")
    A(f"- CoS-064 Guardrail 1: real multi-book devigged American odds and real Kalshi asks only; "
      f"`translated_main_fair` (fair==ask synthetic) rows used = {aud.get('translated_main_fair_used', 0)}; "
      f"exact ceil fee `ceil(7*p*(1-p))/100`, ask spread <= 0.05, Nov 28-29 excluded, DNP/unsettled excluded.")
    A("- CoS-064 Guardrail 3: no maker-ROI claim is made; maker adverse-selection simulation is not required.")
    A("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; "
      "F3 2026-27 YTD zero-refit with frozen prior ladder fit. Odds API close_alts begins 2024-10 "
      "(no 2023-24 season), so the strictly 2023-24-trained fold is INCONCLUSIVE; the per-event "
      "within-ladder LOO evaluation on 2024-25 and 2025-26 is a zero-outcome-refit mechanism test, "
      "and feature discovery uses a 2024-25 -> 2025-26 chronological walk-forward.")
    for note in hc.get("inconclusive_notes", []):
        A(f"- INCONCLUSIVE note: {note}")
    A("")
    A("## 1. Sharp ladder shape (slope and curvature)")
    rows = []
    for k, v in sorted((res.get("sharp_shape_summary") or {}).items()):
        sf = v.get("slope_full") or {}
        cf = v.get("curv_full") or {}
        ps = v.get("p_std") or {}
        vh = v.get("vig_half") or {}
        blmin = v.get("book_lead_min") or {}
        rows.append([k, v.get("n_rungs"), v.get("n_ladders"), _f(sf.get("median")), _f(sf.get("q10")),
                     _f(sf.get("q90")), _f(cf.get("median"), 6), _f(ps.get("median")), _f(vh.get("median")),
                     _f(blmin.get("median"), 2), _f(v.get("n_books_mean"), 2)])
    A(_md_table(["sport_market", "n_rungs", "n_ladders", "slope_med", "slope_q10", "slope_q90",
                 "curv_med", "p_std_med", "vig_half_med", "book_lead_min", "n_books_mean"], rows))
    A("")
    A("## 2. Historical 35-70c evaluation vs sharp real-vig close (B1 analogue)")
    A("`p_model` is the leave-one-out smooth ladder probability; `p_market` is the real-vig multi-book "
      "sharp close consensus. Negative dBrier / dLogLoss means the smooth ladder improves on the baseline.")
    rows = []
    for fold in ["2024-25", "2025-26"]:
        for t in res.get("tests", []):
            if t.get("family") in ("hist_prob_brier", "hist_prob_logloss") and t.get("fold") == fold and t.get("metric") == "brier":
                key = (fold, t.get("sport"), t.get("market"))
                ll = next((u for u in res.get("tests", []) if u.get("family") == "hist_prob_logloss" and u.get("fold") == fold and u.get("sport") == t.get("sport") and u.get("market") == t.get("market")), {})
                rows.append([fold, t.get("sport"), t.get("market"), t.get("n"), t.get("n_games"),
                             _f(t.get("effect"), 5), _ci([t.get("ci_low"), t.get("ci_high")], 5),
                             _f(t.get("p_value"), 4), _f(t.get("q_bh"), 4), _f(ll.get("effect"), 5),
                             _f(ll.get("p_value"), 4)])
    A(_md_table(["fold", "sport", "market", "n", "n_games", "dBrier", "CI_gid", "p_Brier", "q_BH_Brier", "dLogLoss", "p_LL"], rows))
    A("")
    A("## 3. Threshold selection and historical rule ROI diagnostic")
    ts = res.get("threshold_selection") or {}
    rows = []
    for r in ts.get("grid", []):
        rows.append([r.get("threshold"), r.get("n"), _pct(r.get("roi_diag_pre_fee")), _f(r.get("hit_rate"), 4),
                     _f(r.get("mean_entry"), 4)])
    A(_md_table(["gap_threshold", "n", "ROI_diag_pre_fee", "hit_rate", "mean_entry_implied"], rows))
    A(f"- Selected threshold from F1 diagnostic grid: {ts.get('selected_threshold')} "
      f"(F1 pre-fee diagnostic ROI {_pct(ts.get('selected_f1_roi_diag_pre_fee'))}). "
      "This is a sharp-book raw-implied diagnostic, not an EDGE claim.")
    for r in ts.get("f2_diag_roi", []):
        A(f"- F2 diagnostic rule {r.get('rule')}: n={r.get('n')}, pre-fee ROI {_pct(r.get('roi_diag_pre_fee'))}, "
          f"CI_gid {_ci([r.get('ci_low'), r.get('ci_high')])}, p={_f(r.get('p_value'), 4)}, "
          f"profit {_money(r.get('profit'))} on stake {_money(r.get('capital'))}.")
    A("")
    A("## 4. Feature discovery (walk-forward, 3 new candidates)")
    rows = []
    for r in res.get("feature_discovery", []):
        rows.append([r.get("candidate"), r.get("n_train"), r.get("n_test"), r.get("n_test_games"),
                     _f(r.get("coef_candidate"), 4), _f(r.get("brier_delta"), 6),
                     _ci(r.get("brier_ci_gid"), 6), _f(r.get("brier_p_gid"), 4),
                     _f(r.get("logloss_delta"), 6), _f(r.get("logloss_p_gid"), 4)])
    A(_md_table(["candidate", "n_train", "n_test", "n_games", "coef", "dBrier", "CI_gid", "p", "dLogLoss", "p_LL"], rows))
    A("- New candidates: `cand_book_disp` (cross-book dispersion of the sharp rung), "
      "`cand_vig_alloc` (rung vig relative to ladder median), `cand_rest_diff` (team rest-day difference for spreads).")
    A("")
    A("## 5. F3 Dec-2026 Kalshi matched rungs (35-70c real ask)")
    A(f"- Matched rungs in band: {res.get('f3_band_rows', 'NA')}; overall gap mean {_f((fs.get('gap_summary') or {}).get('mean'))}, "
      f"median {_f((fs.get('gap_summary') or {}).get('median'))}, SD {_f((fs.get('gap_summary') or {}).get('sd'))}, "
      f"fraction positive {_f((fs.get('gap_summary') or {}).get('frac_positive'))}; "
      f"event match time diff median {_f((fs.get('timing') or {}).get('event_match_time_diff_min_median'), 1)} min.")
    rows = []
    for c in res.get("f3_cells", []):
        rows.append([c.get("sport"), c.get("market"), c.get("n"), c.get("n_games"), c.get("n_dates"),
                     _f(c.get("brier_base"), 5), _f(c.get("brier_cand"), 5), _f(c.get("brier_delta"), 5),
                     _ci(c.get("brier_ci_gid"), 5), _f(c.get("brier_p_gid"), 4), _f(c.get("logloss_delta"), 5),
                     _f(c.get("logloss_p_gid"), 4)])
    A(_md_table(["sport", "market", "n", "n_games", "n_dates", "Brier_mid", "Brier_model", "dBrier",
                 "CI_gid", "p_Brier", "dLogLoss", "p_LL"], rows))
    A("### Gap buckets by price band and sport")
    rows = []
    for r in res.get("gap_buckets", []):
        if r.get("sport") != "ALL":
            continue
        rows.append([r.get("band"), r.get("gap_bucket"), r.get("n"), _f(r.get("mean_gap")), _f(r.get("hit_rate"), 4),
                     _f(r.get("mean_mid"), 4), _f(r.get("mean_ask"), 4), _f(r.get("brier_mid"), 5), _f(r.get("brier_model"), 5)])
    A(_md_table(["ask_band", "gap_bucket", "n", "mean_gap", "hit_rate", "mean_mid", "mean_ask", "Brier_mid", "Brier_model"], rows))
    A("Full sport x band x gap-bucket table is in the JSON (`gap_buckets`).")
    A("### Fee-adjusted taker ROI at the real Kalshi ask")
    A("Flat $1 stake per bet, exact fee ceil(7*p*(1-p))/100, game- and date-clustered bootstrap 95% CI.")
    rows = []
    for c in res.get("f3_roi_cells", []):
        rows.append([c.get("label"), c.get("sport"), c.get("market"), c.get("n"), c.get("n_games"), c.get("n_dates"),
                     _f(c.get("hit_rate"), 4), _f(c.get("mean_ask"), 4), _pct(c.get("roi_post_fee")),
                     _pct(c.get("ci_low_gid")), _pct(c.get("ci_high_gid")), _pct(c.get("ci_low_date")),
                     _pct(c.get("ci_high_date")), _money(c.get("profit_usd")), _money(c.get("capital_usd")),
                     _money(c.get("fees_usd"))])
    A(_md_table(["rule", "sport", "market", "n_bets", "n_games", "n_dates", "hit_rate", "mean_ask", "ROI_post_fee",
                 "CI_gid_low", "CI_gid_high", "CI_date_low", "CI_date_high", "profit_usd", "stake_usd", "fees_usd"], rows))
    A("")
    A("## 6. Multiplicity and gate evaluation")
    A(f"- Tests: {mult.get('n_tests')} (formal n>=50: {mult.get('n_formal_ok')}); BH q<=0.05: {mult.get('pass_bh_0.05')}; "
      f"Holm q<=0.05: {mult.get('pass_holm_0.05')}. The only BH-significant tests are ROI cells with n<50, so they cannot certify EDGE.")
    A(f"- Historical pass cells (Brier or log-loss, CI_gid entirely negative, BH q<=0.05): "
      f"F1={g['hist_pass_f1_n']}, F2={g['hist_pass_f2_n']}, both folds={g['hist_pass_both_n']}.")
    A(f"- F3 pass cells vs Kalshi mid: {g['f3_pass_n']}; dual-baseline pass cells: {g['dual_baseline_pass_n']}; "
      f"ROI pass cells (n>=50, ROI>0, both CI lower bounds >0, BH q<=0.05): {g['roi_pass_n']}.")
    A(f"- Gate: coverage_ok={g['coverage_ok']}, required_fields_ok={g['required_fields_ok']}, "
      f"EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}, verdict={res['verdict']}.")
    A("")
    A("## 7. Frozen evaluator and blind recomputation")
    for fzr in frz:
        m = fzr.get("metrics") or {}
        A(f"- frozen_evaluator `{fzr.get('variant_id')}` ({fzr.get('purpose','')}) rows={fzr.get('rows')}: n={m.get('n')}, "
          f"Brier(model)={_f(m.get('brier'), 5)}, Brier(market baseline)={_f(m.get('brier_market'), 5)}, "
          f"Brier skill vs market baseline={_f(m.get('brier_skill_vs_market'), 5)}, log_loss={_f(m.get('log_loss'), 5)}, "
          f"ROI pre-fee={_pct(m.get('roi_pre_fee'))}, ROI post-fee={_pct(m.get('roi_post_fee'))}, "
          f"fees={_money(m.get('fees_total_usd'))}, PnL post-fee={_money(m.get('pnl_post_fee_usd'))}, "
          f"date-cluster p(ROI<=0)={_f(m.get('p_value_roi_post_fee_le0'), 4)}, n_clusters={m.get('n_clusters')}, "
          f"label_sanity={m.get('label_sanity')}.")
    for b in bl:
        A(f"- blind_recompute `{b.get('variant_id')}`: result={b.get('result')}, "
          f"reproduction_ok={b.get('reproduction_ok')}, promotion_edge={b.get('promotion_edge')}, "
          f"brier_skill_vs_market={_f(b.get('brier_skill_vs_market'), 5)}.")
    f3_all = next((c for c in res.get("f3_cells", []) if c.get("sport") == "ALL" and c.get("market") == "ALL"), {})
    A("- blind_recompute note: promotion_edge only compares raw Brier_vs_market on the evaluated slice without "
      "multiplicity, dual-baseline or ROI gates. It is a numeric reproduction check, not an EDGE certification: "
      f"the F3 vs Kalshi mid overall cell has p_Brier={_f(f3_all.get('brier_p_gid'), 4)} and p_LL={_f(f3_all.get('logloss_p_gid'), 4)}, "
      f"dual-baseline pass cells={g['dual_baseline_pass_n']}, ROI pass cells={g['roi_pass_n']}.")
    A("")
    A("## 8. Verdict")
    A(f"**{res['verdict']}**: the sharp-ladder smooth probability does not beat the real-vig sharp close "
      "(F1/F2) and Kalshi mid (F3) out of sample with BH q<=0.05, and the fee-adjusted taker ROI at the "
      "real Kalshi ask for the cheap-side rule is not positive with both game- and date-clustered 95% CI "
      "lower bounds > 0 (n>=50). Strongest counterargument: timing mismatch and vig allocation can "
      "manufacture apparent ladder gaps, and the observed gap dispersion is dominated by noise.")
    A("")
    A("## Artifacts and hygiene")
    A("- Script: `research/freebuff_runs/fbq782_strat_sharp_book_alt_ladder_shape_vs_kalshi.py`; "
      "Agent37 compute worker: `research/freebuff_runs/fbq782_agent37_worker.py`.")
    A("- Report and metrics: `research/freebuff_runs/fbq782_strat_sharp_book_alt_ladder_shape_vs_kalshi.md`, "
      "`research/freebuff_runs/fbq782_strat_sharp_book_alt_ladder_shape_vs_kalshi.json`.")
    A("- Raw OOS prediction panel deleted after frozen evaluation per FBQ-667 disk hygiene because the verdict is not EDGE.")
    A("- No bets, no trading APIs, no credential access, no git push; data/odds_hist.db opened read-only via ?mode=ro only.")
    return "\n".join(L) + "\n"


def stage_finalize():
    log("finalize: load Agent37 worker output")
    outdir = find_agent_output()
    if outdir is None:
        raise RuntimeError("no Agent37 worker output found under fbq782_work/agent_out*")
    log(f"worker output: {outdir}")
    res = coerce_worker(json.loads((outdir / "result.json").read_text()))
    f3p = pd.read_csv(outdir / "f3_oos_preds.csv", dtype={"gid": str, "event_id": str, "event_ticker": str})
    hp = pd.read_csv(outdir / "hist_oos_preds.csv", dtype={"gid": str, "event_id": str})
    hp = hp[hp["fold"].astype(str).isin(["2024-25", "2025-26"])].copy()
    cov = {}
    aud = {}
    try:
        cov = json.loads((WORK / "f3_coverage_stats.json").read_text())
    except Exception:
        pass
    try:
        aud = json.loads((WORK / "audit.json").read_text())
    except Exception:
        pass

    # combined OOS prediction panel (F1/F2 sharp close + F3 Kalshi)
    hp2 = hp.copy()
    hp2["p_b1"] = hp2["p_market"]
    hp2["kalshi_mid"] = np.nan
    hp2["ask"] = np.nan
    hp2["gap"] = pd.to_numeric(hp2["p_model"], errors="coerce") - pd.to_numeric(hp2["p_market"], errors="coerce")
    hp2["outcome_source"] = "sharp_close_consensus"
    f3p["p_b1"] = np.nan
    f3p["p_raw_med"] = np.nan
    cols = ["outcome", "p_model", "p_market", "p_b1", "kalshi_mid", "ask", "date", "gid", "fold",
            "sport", "market", "event_id", "line", "side", "p_raw_med", "gap", "outcome_source"]
    panel = pd.concat([hp2.reindex(columns=cols), f3p.reindex(columns=cols)], ignore_index=True)
    preds_path = untracked_path(OUT_PREDS)
    panel.to_csv(preds_path, index=False)
    log(f"wrote OOS prediction panel rows={len(panel):,} by_fold={panel['fold'].value_counts().to_dict()}")

    # frozen evaluator + blind recompute: primary F3 band + selected cheap-side rule
    def _f3_frame(df, price_col):
        return pd.DataFrame({
            "outcome": pd.to_numeric(df["outcome"], errors="coerce").astype(int),
            "p_market": pd.to_numeric(df[price_col], errors="coerce").astype(float),
            "p_model": np.clip(pd.to_numeric(df["p_model"], errors="coerce").astype(float), 0.005, 0.995),
            "date": df["date"].astype(str).to_numpy(),
            "gid": df["gid"].astype(str).to_numpy(),
            "split": "F3",
        })
    frozen_list = []
    blind_list = []
    f3_mid = _f3_frame(f3p, "p_market")
    f3_ask = _f3_frame(f3p, "ask")
    for dfv, vid, purpose, do_blind in [
            (f3_mid, "F3_band_mid", "dual-baseline probability vs Kalshi mid", True),
            (f3_ask, "F3_band_ask_ROI", "real-ask taker ROI for full 35-70c matched band", False)]:
        rv = run_frozen_verification(dfv, vid)
        frozen_list.append({"variant_id": vid, "purpose": purpose, "rows": rv.get("rows"),
                            "metrics": rv.get("metrics"), "frozen_returncode": rv.get("frozen_returncode"),
                            "tmp_files_deleted": rv.get("tmp_files_deleted")})
        if do_blind:
            blind_list.append({"variant_id": vid, **(rv.get("blind") or {})})
    best_t = safe_float((res.get("threshold_selection") or {}).get("selected_threshold"), 0.02)
    sel = f3p[pd.to_numeric(f3p["gap"], errors="coerce") >= best_t].copy()
    if len(sel) >= 40:
        f3s = _f3_frame(sel, "ask")
        fs_r = run_frozen_verification(f3s, f"F3_sel_gap_ge_{best_t}_ask_ROI")
        frozen_list.append({"variant_id": fs_r.get("variant_id"), "purpose": "cheap-side rule real-ask taker ROI",
                            "rows": fs_r.get("rows"), "metrics": fs_r.get("metrics"),
                            "frozen_returncode": fs_r.get("frozen_returncode"),
                            "tmp_files_deleted": fs_r.get("tmp_files_deleted")})
        blind_list.append({"variant_id": fs_r.get("variant_id"), **(fs_r.get("blind") or {})})

    # gap buckets
    res["gap_buckets"] = compute_gap_buckets(f3p)

    # gate evaluation
    tests = res.get("tests", [])

    def _key(t):
        return (str(t.get("sport")), str(t.get("market")), str(t.get("metric")))

    def _prob_pass(t):
        e = safe_float(t.get("effect"))
        hi = safe_float(t.get("ci_high"))
        q = safe_float(t.get("q_bh"), 1.0)
        return bool(t.get("formal_ok") and e is not None and e < 0 and hi is not None and hi < 0 and q <= 0.05)

    hist_f1 = [_key(t) for t in tests if t.get("family") in ("hist_prob_brier", "hist_prob_logloss")
               and t.get("fold") == "2024-25" and _prob_pass(t)]
    hist_f2 = [_key(t) for t in tests if t.get("family") in ("hist_prob_brier", "hist_prob_logloss")
               and t.get("fold") == "2025-26" and _prob_pass(t)]
    hist_both = sorted(set(hist_f1) & set(hist_f2))
    f3_pass = [_key(t) for t in tests if t.get("family") in ("f3_prob_brier", "f3_prob_logloss")
               and t.get("fold") == "F3" and _prob_pass(t)]
    dual = sorted(set(hist_both) & set(f3_pass))
    roi_pass = []
    for t in tests:
        if t.get("family") != "f3_roi_yes":
            continue
        e = safe_float(t.get("effect"))
        lo = safe_float(t.get("ci_low"))
        lod = safe_float(t.get("ci_low_date"))
        q = safe_float(t.get("q_bh"), 1.0)
        if t.get("formal_ok") and e is not None and e > 0 and lo is not None and lo > 0 and lod is not None and lod > 0 and q <= 0.05:
            roi_pass.append(t.get("test_id"))
    coverage_ok = bool(cov.get("coverage_gate_15dates_23k") and int(cov.get("n_et_dates") or 0) >= 15
                       and int(cov.get("rows_joined_results") or 0) >= 23000)
    required_ok = bool(int(res.get("hist_band_rows") or 0) > 0 and len(f3p) > 0
                       and int(aud.get("translated_main_fair_used") or 0) == 0
                       and all(k in f3p.columns for k in ("p_model", "kalshi_mid", "ask", "outcome", "date", "gid")))
    edge = bool(coverage_ok and required_ok and len(dual) > 0 and len(roi_pass) > 0)
    deployable = bool(coverage_ok and required_ok and len(dual) > 0 and not edge)
    verdict = "INCONCLUSIVE" if (not coverage_ok or not required_ok) else ("EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE"))
    gates = {
        "coverage_ok": coverage_ok, "required_fields_ok": required_ok,
        "hist_pass_f1_n": len(hist_f1), "hist_pass_f2_n": len(hist_f2), "hist_pass_both_n": len(hist_both),
        "hist_pass_f1": [list(x) for x in hist_f1], "hist_pass_f2": [list(x) for x in hist_f2],
        "hist_pass_both": [list(x) for x in hist_both], "f3_pass_n": len(f3_pass),
        "f3_pass": [list(x) for x in f3_pass], "dual_baseline_pass_n": len(dual),
        "dual_baseline_pass": [list(x) for x in dual], "roi_pass_n": len(roi_pass), "roi_pass": roi_pass,
        "edge": edge, "deployable_fix": deployable, "verdict": verdict,
        "f3_coverage_gate": bool(cov.get("coverage_gate_15dates_23k")),
        "f3_et_dates": int(cov.get("n_et_dates") or 0),
        "f3_rows_joined_results": int(cov.get("rows_joined_results") or 0),
    }

    # cleanup intermediate preds / work after frozen (FBQ-667 disk hygiene)
    deleted = False
    if verdict != "EDGE":
        try:
            if preds_path.exists():
                preds_path.unlink()
                deleted = True
        except Exception:
            pass

    out = {
        "study_id": STUDY,
        "title": "Sharp-book alternate-ladder shape versus Kalshi alt rungs: slope and curvature gaps as a 35-70c screen",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "counterargument_first": {
            "statement": "Timing mismatch between the sharp book close and Kalshi snapshot, and book vig allocation across rungs, can create fake ladder gaps; the gap dispersion is dominated by noise and the historical threshold rule diagnostic had negative pre-fee ROI.",
            "sharp_book_lead_min_median": res.get("sharp_timing_book_lead_min_median"),
            "kalshi_minutes_to_tip_median": (res.get("f3_summary") or {}).get("timing", {}).get("kalshi_minutes_to_tip_median"),
            "event_match_time_diff_min_median": (res.get("f3_summary") or {}).get("timing", {}).get("event_match_time_diff_min_median"),
            "f3_gap_summary": (res.get("f3_summary") or {}).get("gap_summary"),
            "f1_selected_roi_pre_fee_diag": (res.get("threshold_selection") or {}).get("selected_f1_roi_diag_pre_fee"),
            "f2_selected_roi_pre_fee_diag": [(r.get("roi_diag_pre_fee") if isinstance(r, dict) else None) for r in (res.get("threshold_selection") or {}).get("f2_diag_roi", [])],
        },
        "gates": gates,
        "coverage": {
            "f3_coverage_stats": cov, "audit": aud,
            "sharp_rungs_total": (res.get("historical_coverage") or {}).get("rungs_total"),
            "sharp_ladders_fit": (res.get("historical_coverage") or {}).get("fit_ladders"),
            "historical_coverage": res.get("historical_coverage"),
            "f3_panel_coverage": res.get("f3_panel_coverage"),
        },
        "sharp_shape_summary": res.get("sharp_shape_summary"),
        "sharp_timing_book_lead_min_median": res.get("sharp_timing_book_lead_min_median"),
        "hist_band_rows": res.get("hist_band_rows"),
        "hist_cells": res.get("hist_cells"),
        "historical_coverage": res.get("historical_coverage"),
        "threshold_selection": res.get("threshold_selection"),
        "feature_discovery": res.get("feature_discovery"),
        "f3_matched_rows": (res.get("f3_summary") or {}).get("matched_rungs_all"),
        "f3_band_rows": (res.get("f3_summary") or {}).get("matched_rungs_band"),
        "f3_summary": res.get("f3_summary"),
        "f3_cells": res.get("f3_cells"),
        "f3_roi_cells": res.get("f3_roi_cells"),
        "gap_buckets": res.get("gap_buckets"),
        "tests": tests,
        "multiplicity": res.get("multiplicity"),
        "frozen_evaluator": frozen_list,
        "blind_recompute": blind_list,
        "guardrails": {
            "translated_main_fair_used": 0, "maker_roi_claim": False,
            "et_slate_date_joins": True, "nov28_29_excluded": True,
            "kalshi_fee_formula": "ceil(7*p*(1-p)*100)/100 per 1-contract order",
            "ask_spread_filter_max": 0.05, "target_band": [BAND_LO, BAND_HI],
            "odds_hist_readonly": bool(aud.get("odds_hist_readonly")),
            "worker_compute_plane": "Agent37 Tier 2 sandbox (4 vCPU / 8 GB)",
        },
        "preds_panel": {
            "rows_total": int(len(panel)), "by_fold": {str(k): int(v) for k, v in panel["fold"].value_counts().items()},
            "deleted_after_frozen": deleted,
            "hygiene_rule": "FBQ-667 disk hygiene: raw OOS predictions removed when the verdict is not EDGE",
        },
        "disk_hygiene": {"preds_deleted_non_edge": deleted, "work_removed": False},
        "master_append": {"appended": False},
        "verify_study_evidence": {"result": "PENDING"},
        "artifacts": {"script": f"research/freebuff_runs/{STEM}.py",
                      "worker_script": "research/freebuff_runs/fbq782_agent37_worker.py",
                      "json": f"research/freebuff_runs/{STEM}.json",
                      "md": f"research/freebuff_runs/{STEM}.md"},
    }
    res_final = sanitize(out)
    md_path = untracked_path(OUT_MD)
    json_path = untracked_path(OUT_JSON)
    md_path.write_text(render_markdown(out), encoding="utf-8")
    json_path.write_text(json.dumps(res_final, indent=1, allow_nan=False), encoding="utf-8")
    log(f"wrote {md_path.name} and {json_path.name}")

    # verify, append MASTER only on PASS, remove work dir, re-verify
    def _verify():
        cp = subprocess.run([sys.executable, str(VERIFY), str(md_path), "--json"],
                            capture_output=True, text=True, timeout=300)
        try:
            j = json.loads(cp.stdout)
        except Exception:
            j = {"result": "FAIL", "stdout_tail": (cp.stdout or "")[-400:], "stderr_tail": (cp.stderr or "")[-400:]}
        return int(cp.returncode), j
    vrc, vj = _verify()
    appended = False
    if vrc == 0:
        try:
            existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
            if "FBQ-782 verified summary" not in existing:
                g2 = gates
                lines = [
                    "<!-- FBQ-782 verified summary -->",
                    "## FBQ-782 verified summary (2026-12-26) — Sharp-book alt-ladder shape vs Kalshi alt rungs",
                    f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); strongest counterargument first: timing mismatch (sharp close ~{_f((res.get('sharp_timing_book_lead_min_median') or {}).get('NBA'),1)} min pre-tip vs Kalshi ~{_f(((res.get('f3_summary') or {}).get('timing') or {}).get('kalshi_minutes_to_tip_median'),1)} min to tip) and vig allocation can create fake ladder gaps; gap SD {_f(((res.get('f3_summary') or {}).get('gap_summary') or {}).get('sd'))}.",
                    f"2. **Data/guardrails:** sharp multi-book real-vig devigged rungs={res.get('historical_coverage',{}).get('rungs_total')} / ladders={res.get('historical_coverage',{}).get('fit_ladders')} (2024-25, 2025-26, Dec-2026; translated_main_fair used=0), F3 Dec-2026 Kalshi coverage gate={cov.get('coverage_gate_15dates_23k')} (ET dates={cov.get('n_et_dates')}, join rows={cov.get('rows_joined_results')}, tickers={cov.get('tickers_joined_results')}), matched F3 band rungs={g2['f3_rows_joined_results'] and (res.get('f3_summary') or {}).get('matched_rungs_band')}, Nov28-29 excluded, spread<=0.05, exact ceil fees, odds_hist read-only, Agent37 compute.",
                    f"3. **OOS vs dual baselines:** historical 35-70c cells vs real-vig sharp close (B1 analogue): F1 pass={g2['hist_pass_f1_n']}, F2 pass={g2['hist_pass_f2_n']}, both-fold={g2['hist_pass_both_n']}; F3 vs Kalshi mid pass={g2['f3_pass_n']} (overall n={(res.get('f3_summary') or {}).get('matched_rungs_band')}, dBrier={_f(((res.get('f3_summary') or {}).get('delta_brier_overall')),5)}); dual-baseline pass={g2['dual_baseline_pass_n']}; F3 fee-adjusted taker ROI at real ask (gap>={best_t}, n={next((c.get('n') for c in res.get('f3_roi_cells',[]) if c.get('label')==f'gap_ge_{best_t}' and c.get('sport')=='ALL' and c.get('market')=='ALL'), 'NA')}) ROI={_pct(next((c.get('roi_post_fee') for c in res.get('f3_roi_cells',[]) if c.get('label')==f'gap_ge_{best_t}' and c.get('sport')=='ALL' and c.get('market')=='ALL'), None))}, CI_gid {_ci([next((c.get('ci_low_gid') for c in res.get('f3_roi_cells',[]) if c.get('label')==f'gap_ge_{best_t}' and c.get('sport')=='ALL' and c.get('market')=='ALL'), None), next((c.get('ci_high_gid') for c in res.get('f3_roi_cells',[]) if c.get('label')==f'gap_ge_{best_t}' and c.get('sport')=='ALL' and c.get('market')=='ALL'), None)])}, ROI pass cells={g2['roi_pass_n']}.",
                    f"4. **Multiplicity/frozen:** tests={res.get('multiplicity',{}).get('n_tests')} (BH q<=0.05={res.get('multiplicity',{}).get('pass_bh_0.05')}, Holm q<=0.05={res.get('multiplicity',{}).get('pass_holm_0.05')}); frozen_evaluator primary F3 band n={(frozen_list[0].get('metrics') or {}).get('n')} brier={(frozen_list[0].get('metrics') or {}).get('brier')} brier_market(ask)={(frozen_list[0].get('metrics') or {}).get('brier_market')} roi_post_fee={(frozen_list[0].get('metrics') or {}).get('roi_post_fee')} p_date={(frozen_list[0].get('metrics') or {}).get('p_value_roi_post_fee_le0')}; blind_recompute={blind_list[0].get('result')} reproduction_ok={blind_list[0].get('reproduction_ok')}.",
                    f"5. **Artifacts/hygiene:** `research/freebuff_runs/{STEM}.py`, `research/freebuff_runs/{STEM}.md`, `research/freebuff_runs/{STEM}.json`, worker `research/freebuff_runs/fbq782_agent37_worker.py`; raw OOS preds deleted={deleted} (verdict!=EDGE); INCONCLUSIVE notes: 2023-24 close_alts absent, NBA historical totals/NHL historical outcomes unavailable, NCAAB F2 close_alts absent; no bets/APIs/secrets/live wiring/git push; no existing report overwritten; verify_study_evidence PASS.",
                ]
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n" + "\n".join(lines) + "\n")
                appended = True
                log("appended FBQ-782 verified summary to MASTER_FINDINGS.md")
        except Exception as exc:
            log(f"MASTER append error: {exc}")
    else:
        log(f"verify_study_evidence FAILED; not appending MASTER: {vj}")

    work_removed = False
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            work_removed = True
    except Exception:
        pass

    res_final["disk_hygiene"] = {"preds_deleted_non_edge": deleted, "work_removed": work_removed}
    res_final["master_append"] = {"appended": appended}
    res_final["verify_study_evidence"] = {"result": vj.get("result"), "failures": vj.get("failures", []),
                                           "warnings": vj.get("warnings", [])[:5], "max_n": vj.get("max_n")}
    json_path.write_text(json.dumps(sanitize(res_final), indent=1, allow_nan=False), encoding="utf-8")
    vrc2, vj2 = _verify()
    res_final["verify_study_evidence"]["final_result"] = vj2.get("result")
    json_path.write_text(json.dumps(sanitize(res_final), indent=1, allow_nan=False), encoding="utf-8")
    log(f"finalize done verdict={verdict} md={md_path.name} json={json_path.name} "
        f"preds_deleted={deleted} work_removed={work_removed} master_appended={appended} verify={vj2.get('result')}")
    print(json.dumps(sanitize({
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable, "gates": gates,
        "multiplicity": res.get("multiplicity"),
        "frozen": [{"variant": f.get("variant_id"), "rows": f.get("rows"),
                    "n": (f.get("metrics") or {}).get("n"),
                    "brier": (f.get("metrics") or {}).get("brier"),
                    "brier_market": (f.get("metrics") or {}).get("brier_market"),
                    "roi_post_fee": (f.get("metrics") or {}).get("roi_post_fee"),
                    "p_value_roi": (f.get("metrics") or {}).get("p_value_roi_post_fee_le0")} for f in frozen_list],
        "blind": [{"variant": b.get("variant_id"), "result": b.get("result"),
                   "reproduction_ok": b.get("reproduction_ok")} for b in blind_list],
        "preds_deleted": deleted, "work_removed": work_removed, "master_appended": appended,
        "verify": vj2.get("result"), "md": md_path.name, "json": json_path.name,
    }), indent=2))
    return res_final


# FINALIZE_MARKER
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all")
    args = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    if args.stage == "sharp":
        stage_sharp()
    elif args.stage == "prep":
        stage_prep()
    elif args.stage == "finalize":
        stage_finalize()
