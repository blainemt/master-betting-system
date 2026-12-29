#!/usr/bin/env python3
"""FBQ-815 historical multi-season walk-forward worker (Agent37 Tier 2).

Runs one sport per sandbox (--sport nhl|nfl|nba).  Reads research inputs from
AGENT37_INPUT_DIR (one <sport>_inputs.tar.gz) and writes compact results to
AGENT37_OUTPUT_DIR:
  - hist_<sport>.json       coverage, outcome tables, fold summaries, formal
                            tests (p_gid/p_date), new-variable definitions and
                            frozen prior-season state-model parameters
  - preds_<sport>.csv.gz    compact OOS test-fold prediction panel

Fixed split (season based):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24 + 2024-25 -> test 2025-26
  F3: frozen 2023-24..2025-26 -> test 2026-27 (NBA: prior seasons absent
      locally except 2025-26, so F1/F2 are INCONCLUSIVE and F3 uses 2025-26).
Nov 28-29 excluded from fitting and scoring.  Zero gid overlap between train
and test.  Real-vig B1_market_close comes from Odds API close_alts
(alternate_totals / alternate_spreads), two-sided de-vig, vig<=0.07,
nbooks>=2, ask-p_market<=0.06.  No translated_main_fair rows are used.
Research only: read-only inputs, no bets/API/secrets.
"""
from __future__ import annotations

import argparse
import bisect
import glob
import gzip
import json
import math
import os
import re
import tarfile
import time
import warnings
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
T0 = time.time()
SEED = 8152026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
VIG_MAX = 0.07
SPREAD_MAX_BOOK = 0.06
LAM_RIDGE = 20.0
MIN_CELL = 20


def log(msg):
    print(f"[fbq815_worker {time.time()-T0:7.1f}s] {msg}", flush=True)


def safe(x, nd=8):
    try:
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def normname(s):
    s = str(s or "").lower().replace(".", "").replace("\u2019", "'")
    s = s.replace("hockey club", "").replace("mammoth", "").strip()
    s = s.replace("st louis", "stlouis")
    s = re.sub(r"\s+", " ", s)
    return s


def parse_clock(t):
    try:
        s = str(t)
        if ":" in s:
            m, sec = s.split(":")
            return int(m) * 60 + int(float(sec))
        return int(float(s))
    except Exception:
        return None


def logit_p(p):
    p = np.clip(np.asarray(p, dtype=float), 0.005, 0.995)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def american_imp(price):
    p = np.asarray(price, dtype=float)
    out = np.where(p > 0, 100.0 / (p + 100.0), -p / (-p + 100.0))
    out = np.where(np.isfinite(p) & (np.abs(p) >= 100.0), out, np.nan)
    return out


# ---------------------------------------------------------------------------
# Clustered bootstrap (matches fbq463 conventions)
# ---------------------------------------------------------------------------
def boot_mean(vals, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    v = np.asarray(vals, dtype=float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(cl, dtype=object)[ok]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    cl_s = pd.Series(cl).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl_s, sort=False)
    C = len(uniq)
    mean = float(v.mean())
    if C < 2:
        return {"n": n, "mean": mean, "ci95": [None, None], "p": None, "n_clusters": C}
    s = np.bincount(codes, weights=v, minlength=C)
    c = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draws = s[idx].sum(1) / np.maximum(c[idx].sum(1), 1e-12)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (B + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (B + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (B + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (B + 1))))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def boot_two_group(va, ca, vb, cb, B=B_BOOT, seed=SEED):
    va = np.asarray(va, dtype=float)
    vb = np.asarray(vb, dtype=float)
    ca = np.asarray(ca, dtype=object)
    cb = np.asarray(cb, dtype=object)
    oka = np.isfinite(va)
    okb = np.isfinite(vb)
    va, ca = va[oka], ca[oka]
    vb, cb = vb[okb], cb[okb]
    if len(va) == 0 or len(vb) == 0:
        return {"est": None, "ci95": [None, None], "p": None}
    all_c = np.concatenate([ca, cb]).astype(str)
    uniq, inv = np.unique(all_c, return_inverse=True)
    C = len(uniq)
    ia = inv[:len(ca)]
    ib = inv[len(ca):]
    sa = np.bincount(ia, weights=va, minlength=C)
    na = np.bincount(ia, minlength=C).astype(float)
    sb = np.bincount(ib, weights=vb, minlength=C)
    nb = np.bincount(ib, minlength=C).astype(float)
    est = float(va.mean() - vb.mean())
    if C < 2:
        return {"est": est, "ci95": [None, None], "p": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    da = na[idx].sum(1)
    db = nb[idx].sum(1)
    ma = sa[idx].sum(1) / np.maximum(da, 1e-12)
    mb = sb[idx].sum(1) / np.maximum(db, 1e-12)
    diff = ma - mb
    lo, hi = np.quantile(diff, [0.025, 0.975])
    p_le = float((np.sum(diff <= 0.0) + 1) / (B + 1))
    p_ge = float((np.sum(diff >= 0.0) + 1) / (B + 1))
    p = float(min(1.0, 2.0 * min(p_le, p_ge)))
    return {"est": est, "ci95": [float(lo), float(hi)], "p": p}


def add_formal(tests, cid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date,
               n_a, n_b=None, extra=None):
    tests.append({
        "id": cid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est, 8), "ci_gid": ci_gid, "ci_date": ci_date,
        "p_gid": p_gid, "p_date": p_date, "n_a": int(n_a),
        "n_b": int(n_b) if n_b is not None else None, "extra": extra or {},
    })


def diff_stats(y, pb, pm, gid, date, seed_off=0):
    y = np.asarray(y, dtype=float)
    pb = np.clip(np.asarray(pb, dtype=float), 0.005, 0.995)
    pm = np.clip(np.asarray(pm, dtype=float), 0.005, 0.995)
    ok = np.isfinite(y) & np.isfinite(pb) & np.isfinite(pm)
    y, pb, pm = y[ok], pb[ok], pm[ok]
    gid = np.asarray(pd.Series(gid).astype(str).to_numpy())[ok]
    date = np.asarray(pd.Series(date).astype(str).to_numpy())[ok]
    n = len(y)
    if n == 0:
        return {"n": 0, "dBrier": None, "dLogLoss": None,
                "ci_gid": [None, None], "ci_date": [None, None],
                "p_gid": None, "p_date": None, "n_games": 0, "n_dates": 0,
                "ci_gid_ll": [None, None], "ci_date_ll": [None, None],
                "p_gid_ll": None, "p_date_ll": None,
                "brier_b": None, "brier_m": None, "ll_b": None, "ll_m": None}
    db = (y - pb) ** 2 - (y - pm) ** 2
    llb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    llm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    dl = llb - llm
    bg = boot_mean(db, gid, seed=SEED + 11 + seed_off)
    bd = boot_mean(db, date, seed=SEED + 13 + seed_off)
    lg = boot_mean(dl, gid, seed=SEED + 17 + seed_off)
    ld = boot_mean(dl, date, seed=SEED + 19 + seed_off)
    return {
        "n": int(n), "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "brier_b": float(np.mean((y - pb) ** 2)),
        "brier_m": float(np.mean((y - pm) ** 2)),
        "ll_b": float(np.mean(llb)), "ll_m": float(np.mean(llm)),
        "dBrier": float(np.mean(db)), "dLogLoss": float(np.mean(dl)),
        "ci_gid": bg["ci95"], "ci_date": bd["ci95"],
        "p_gid": bg["p"], "p_date": bd["p"],
        "ci_gid_ll": lg["ci95"], "ci_date_ll": ld["ci95"],
        "p_gid_ll": lg["p"], "p_date_ll": ld["p"],
    }


def add_diff_formal(tests, cid_prefix, family, fold, y, pb, pm, gid, date, extra=None, seed_off=0):
    ds = diff_stats(y, pb, pm, gid, date, seed_off=seed_off)
    if ds["n"] <= 0:
        return ds
    ex = dict(extra or {})
    ex.update({"n_games": ds["n_games"], "n_dates": ds["n_dates"]})
    add_formal(tests, cid_prefix + "|dBrier", family, fold, "dBrier",
               ds["dBrier"], ds["ci_gid"], ds["ci_date"], ds["p_gid"], ds["p_date"],
               ds["n"], ds["n"], ex)
    add_formal(tests, cid_prefix + "|dLogLoss", family, fold, "dLogLoss",
               ds["dLogLoss"], ds["ci_gid_ll"], ds["ci_date_ll"],
               ds["p_gid_ll"], ds["p_date_ll"], ds["n"], ds["n"], ex)
    return ds


def fit_logit(X, y, lam=LAM_RIDGE):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    X, y = X[ok], y[ok]
    n = len(y)
    if n == 0:
        return {"w": np.zeros(1), "mu": np.zeros(X.shape[1]), "sd": np.ones(X.shape[1])}
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where((~np.isfinite(sd)) | (sd < 1e-8), 1.0, sd)
    Z = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    w = np.zeros(Z.shape[1] + 1)
    if len(np.unique(y)) < 2:
        p = float(np.mean(y))
        w[0] = math.log(max(p, 1e-4) / max(1 - p, 1e-4))
        return {"w": w, "mu": mu, "sd": sd}
    for _ in range(30):
        z = np.clip(w[0] + Z @ w[1:], -20.0, 20.0)
        p = sigmoid(z)
        g = np.empty_like(w)
        g[0] = np.mean(p - y)
        g[1:] = Z.T @ (p - y) / n + lam * w[1:] / n
        W = p * (1.0 - p) + 1e-6
        H = np.zeros((len(w), len(w)))
        H[0, 0] = np.mean(W)
        H[0, 1:] = W @ Z / n
        H[1:, 0] = H[0, 1:]
        H[1:, 1:] = (Z.T * W) @ Z / n + lam * np.eye(Z.shape[1]) / n
        try:
            step = np.linalg.solve(H + 1e-6 * np.eye(len(w)), g)
        except Exception:
            break
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return {"w": w, "mu": mu, "sd": sd}


def pred_logit(mod, X):
    X = np.asarray(X, dtype=float)
    Z = np.nan_to_num((X - mod["mu"]) / mod["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    z = np.clip(mod["w"][0] + Z @ mod["w"][1:], -20.0, 20.0)
    return sigmoid(z)


def fit_offset_logit(X, y, offset, lam=LAM_RIDGE):
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    ok = np.isfinite(y) & np.isfinite(offset) & np.isfinite(X).all(axis=1)
    X, y, offset = X[ok], y[ok], offset[ok]
    n = len(y)
    if n == 0:
        return {"w": np.zeros(1), "mu": np.zeros(X.shape[1]), "sd": np.ones(X.shape[1])}
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where((~np.isfinite(sd)) | (sd < 1e-8), 1.0, sd)
    Z = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    w = np.zeros(Z.shape[1] + 1)
    if len(np.unique(y)) < 2:
        return {"w": w, "mu": mu, "sd": sd}
    for _ in range(30):
        z = np.clip(offset + w[0] + Z @ w[1:], -20.0, 20.0)
        p = sigmoid(z)
        g = np.empty_like(w)
        g[0] = np.mean(p - y)
        g[1:] = Z.T @ (p - y) / n + lam * w[1:] / n
        W = p * (1.0 - p) + 1e-6
        H = np.zeros((len(w), len(w)))
        H[0, 0] = np.mean(W)
        H[0, 1:] = W @ Z / n
        H[1:, 0] = H[0, 1:]
        H[1:, 1:] = (Z.T * W) @ Z / n + lam * np.eye(Z.shape[1]) / n
        try:
            step = np.linalg.solve(H + 1e-6 * np.eye(len(w)), g)
        except Exception:
            break
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return {"w": w, "mu": mu, "sd": sd}


def pred_offset_logit(mod, X, offset):
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    Z = np.nan_to_num((X - mod["mu"]) / mod["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    z = np.asarray(offset, dtype=float) + mod["w"][0] + Z @ mod["w"][1:]
    return sigmoid(np.clip(z, -20.0, 20.0))


# ---------------------------------------------------------------------------
# Sport configuration
# ---------------------------------------------------------------------------
CFG = {
    "nhl": dict(
        seasons=["2023-24", "2024-25", "2025-26", "2026-27"],
        chk=["endP1", "midP2", "endP2", "midP3"], dummies=["midP2", "endP2", "midP3"],
        cushion_min=1.5, tot_c=[1.5, 2.5, 3.5], fs_grid=[1.5, 2.5, 3.5, 4.5],
        scale_cushion=1.0, scale_margin=1.0, scale_total=5.0, scale_rem=3600.0,
        new_vars=[
            ("pace_ratio5", "last-5-min shot-attempt pace / game-average pace"),
            ("sog5_per_cushion", "last-5-min shots on goal per goal of cushion"),
            ("pp_against_lead_x_late", "power play against cushion team x late-game indicator"),
        ],
        full_extra=[],
    ),
    "nfl": dict(
        seasons=["2023-24", "2024-25", "2025-26", "2026-27"],
        chk=["endQ1", "midQ2", "endQ2", "midQ3", "endQ3", "midQ4"],
        dummies=["midQ2", "endQ2", "midQ3", "endQ3", "midQ4"],
        cushion_min=7.0, tot_c=[7.5, 10.5, 14.5], fs_grid=[3.5, 6.5, 7.5, 10.5, 13.5],
        scale_cushion=7.0, scale_margin=7.0, scale_total=45.0, scale_rem=3600.0,
        new_vars=[
            ("lead_timeouts_x_late", "leading team timeouts remaining x late-game indicator"),
            ("last_play_stoppage_x_late", "stoppage-type last play (timeout/quarter-end/2MIN) x late"),
            ("play_rate_dev_x_late", "plays-per-minute pacing deviation x late"),
        ],
        full_extra=[],
    ),
    "nba": dict(
        seasons=["2025-26", "2026-27"],
        chk=["q3_start", "q3_mid", "q4_start", "q4_6"],
        dummies=["q3_mid", "q4_start", "q4_6"],
        cushion_min=10.0, tot_c=[10.5, 13.5, 16.5, 20.5], fs_grid=[4.5, 9.5, 14.5, 19.5, 24.5],
        scale_cushion=10.0, scale_margin=10.0, scale_total=200.0, scale_rem=2880.0,
        new_vars=[
            ("foul_tail_pressure", "foul intensity + bonus + recent FTA in last 120s"),
            ("rotation_sub_rate", "substitutions per 12 elapsed minutes"),
            ("turnover_pressure", "turnovers per possession estimate"),
        ],
        full_extra=[],
    ),
}

FOLDS = {
    "nhl": [("F1", ["2023-24"], ["2024-25"]),
            ("F2", ["2023-24", "2024-25"], ["2025-26"]),
            ("F3", ["2023-24", "2024-25", "2025-26"], ["2026-27"])],
    "nfl": [("F1", ["2023-24"], ["2024-25"]),
            ("F2", ["2023-24", "2024-25"], ["2025-26"]),
            ("F3", ["2023-24", "2024-25", "2025-26"], ["2026-27"])],
    "nba": [("F3", ["2025-26"], ["2026-27"])],
}

NHL_ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK", "SJ": "SJS",
             "NJ": "NJD", "ARI": "UTA"}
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
NBA_FULL = {
    "ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets",
    "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers",
    "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons",
    "GSW": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers",
    "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies",
    "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves",
    "NOP": "New Orleans Pelicans", "NYK": "New York Knicks", "OKC": "Oklahoma City Thunder",
    "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns",
    "POR": "Portland Trail Blazers", "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs",
    "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards",
}
NBA_ALIAS = {"NY": "NYK", "WSH": "WAS", "NO": "NOP", "GS": "GSW", "UTAH": "UTA",
             "SA": "SAS", "PHO": "PHX", "BRK": "BKN", "CHO": "CHA", "UTA": "UTA"}


# ---------------------------------------------------------------------------
# Close-alts loader (real-vig B1_market_close)
# ---------------------------------------------------------------------------
def load_close_alts(odds_dir, sport):
    log("loading real-vig book alternate ladders ...")
    D = os.path.join(odds_dir, "*.parquet")
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    if sport == "nhl":
        tmin, tmax, smin, smax = 1.5, 12.5, -8.5, 8.5
    elif sport == "nfl":
        tmin, tmax, smin, smax = 10.5, 86.5, -48.5, 48.5
    else:
        tmin, tmax, smin, smax = 7.5, 284.5, -48.5, 48.5
    meta_sql = f"""
      SELECT event_id, any_value(commence_time) AS ct,
             any_value(home_team) AS ht, any_value(away_team) AS aw
      FROM read_parquet('{D}')
      WHERE market IN ('alternate_totals','alternate_spreads')
      GROUP BY event_id
    """
    rows_sql = f"""
      SELECT t.event_id, t.bookmaker, t.market, t.outcome, t.point, t.price,
             m.ct AS ct, m.ht AS ht, m.aw AS aw
      FROM (
        SELECT event_id, bookmaker, market, outcome, point, price
        FROM read_parquet('{D}')
        WHERE market IN ('alternate_totals','alternate_spreads')
          AND price IS NOT NULL AND point IS NOT NULL
          AND ABS(point - ROUND(point)) > 0.1
          AND ((market='alternate_totals' AND point BETWEEN {tmin} AND {tmax})
            OR (market='alternate_spreads' AND point BETWEEN {smin} AND {smax}))
      ) t
      JOIN ({meta_sql}) m USING (event_id)
    """
    df = con.execute(rows_sql).df()
    con.close()
    df["imp"] = american_imp(df["price"].to_numpy(float))
    df = df[np.isfinite(df["imp"])].copy()
    df["et_date"] = pd.to_datetime(df["ct"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df["hn"] = df["ht"].map(normname)
    df["an"] = df["aw"].map(normname)
    df["outcome_n"] = df["outcome"].map(normname)
    df["point_r"] = df["point"].round(1)
    log(f"close_alts rows={len(df):,} events={df['event_id'].nunique()}")
    tot = df[df["market"] == "alternate_totals"].copy()
    tot["is_over"] = tot["outcome"].astype(str).str.lower().eq("over")
    piv = tot.pivot_table(index=["event_id", "bookmaker", "point_r", "et_date", "hn", "an"],
                          columns="is_over", values="imp", aggfunc="min").reset_index()
    if True in piv.columns and False in piv.columns:
        piv = piv.rename(columns={False: "imp_under", True: "imp_over"})
    else:
        piv["imp_under"] = np.nan
        piv["imp_over"] = np.nan
    piv = piv[np.isfinite(piv["imp_under"]) & np.isfinite(piv["imp_over"])].copy()
    piv["vig"] = piv["imp_under"] + piv["imp_over"] - 1.0
    piv = piv[(piv["vig"] >= -0.03) & (piv["vig"] <= VIG_MAX)].copy()
    piv["p_under_dev"] = piv["imp_under"] / (piv["imp_under"] + piv["imp_over"])
    tot_agg = piv.groupby(["et_date", "hn", "an", "point_r"]).agg(
        nbooks=("bookmaker", "nunique"), p_market=("p_under_dev", "median"),
        ask_under=("imp_under", "min"), ask_over=("imp_over", "min"),
        vig_med=("vig", "median")).reset_index()
    tot_agg["spread_under"] = tot_agg["ask_under"] - tot_agg["p_market"]
    tot_agg["spread_over"] = tot_agg["ask_over"] - (1.0 - tot_agg["p_market"])
    tot_dict = {}
    for r in tot_agg.itertuples(index=False):
        tot_dict[(r.et_date, r.hn, r.an, round(float(r.point_r), 1))] = {
            "nbooks": int(r.nbooks), "p_market": float(r.p_market),
            "ask_under": float(r.ask_under), "ask_over": float(r.ask_over),
            "spread_under": float(r.spread_under), "spread_over": float(r.spread_over),
            "vig_med": float(r.vig_med)}
    spr = df[df["market"] == "alternate_spreads"].copy()
    spr["abs_point"] = spr["point_r"].abs()
    neg = spr[spr["point_r"] < 0][["event_id", "bookmaker", "abs_point", "et_date", "hn", "an",
                                   "outcome_n", "imp"]].copy()
    pos = spr[spr["point_r"] > 0][["event_id", "bookmaker", "abs_point", "outcome_n", "imp"]].copy()
    pos = pos.rename(columns={"outcome_n": "opp_n", "imp": "imp_opp"})
    m = neg.merge(pos, on=["event_id", "bookmaker", "abs_point"], how="inner")
    m = m[m["outcome_n"] != m["opp_n"]].copy()
    m = m.drop_duplicates(["event_id", "bookmaker", "abs_point", "outcome_n"])
    m["vig"] = m["imp"] + m["imp_opp"] - 1.0
    m = m[(m["vig"] >= -0.03) & (m["vig"] <= VIG_MAX)].copy()
    m["p_dev"] = m["imp"] / (m["imp"] + m["imp_opp"])
    spr_agg = m.groupby(["et_date", "hn", "an", "outcome_n", "abs_point"]).agg(
        nbooks=("bookmaker", "nunique"), p_market=("p_dev", "median"),
        ask=("imp", "min"), vig_med=("vig", "median")).reset_index()
    spr_agg["spread"] = spr_agg["ask"] - spr_agg["p_market"]
    spr_dict = {}
    for r in spr_agg.itertuples(index=False):
        spr_dict[(r.et_date, r.hn, r.an, r.outcome_n, round(float(r.abs_point), 1))] = {
            "nbooks": int(r.nbooks), "p_market": float(r.p_market),
            "ask": float(r.ask), "spread": float(r.spread), "vig_med": float(r.vig_med)}
    log(f"close_alts aggregated: total_lines={len(tot_dict)} spread_lines={len(spr_dict)}")
    return tot_dict, spr_dict


# ---------------------------------------------------------------------------
# Historical leg builder (universal cushion geometry)
# ---------------------------------------------------------------------------
def build_legs(states, sport, tot_dict, spr_dict, team_name_by_abbr):
    cfg = CFG[sport]
    rows = []
    for rec in states:
        date = rec["date"]
        if str(date)[5:10] in BAD_MMDD:
            continue
        gid = rec["gid"]
        season = rec["season"]
        ct = float(rec["cur_total"])
        hs = float(rec["hs"]); as_ = float(rec["as_"])
        mgn = float(rec["margin"])
        mgn_abs = abs(mgn)
        lead_home = int(mgn > 0)
        fh = float(rec["final_hs"]); fa = float(rec["final_as"])
        ftot = fh + fa
        fmgn = fh - fa
        home_n = rec["home_name"]
        away_n = rec["away_name"]
        base_common = dict(
            sport=sport, gid=gid, date=date, season=season, chk=rec["chk"],
            period=int(rec["period"]), rem_sec=float(rec["rem_sec"]),
            rem_n=float(rec["rem_sec"]) / cfg["scale_rem"],
            cur_total=ct, abs_margin=mgn_abs, margin=mgn, lead_home=lead_home,
            home_name=home_n, away_name=away_n,
        )
        for c in cfg["dummies"]:
            base_common["chk_" + c] = int(rec["chk"] == c)

        def add_extra(d):
            for k in ("newv",):
                d.update(rec.get("newv", {}))
            d.update(rec.get("core", {}))
            return d

        # ---- TOTAL cushions (both sides)
        for c in cfg["tot_c"]:
            for side in ("NO", "YES"):
                line = ct + c if side == "NO" else ct - c
                y = int(ftot < line) if side == "NO" else int(ftot > line)
                if ftot == line:
                    continue
                od = tot_dict.get((date, home_n, away_n, round(line, 1)))
                p_b1 = np.nan
                ask_b1 = np.nan
                valid_b1 = 0
                if od is not None and od["nbooks"] >= 2:
                    if side == "NO" and od["spread_under"] <= SPREAD_MAX_BOOK + 1e-9:
                        p_b1 = od["p_market"]; ask_b1 = od["ask_under"]; valid_b1 = 1
                    elif side == "YES" and od["spread_over"] <= SPREAD_MAX_BOOK + 1e-9:
                        p_b1 = 1.0 - od["p_market"]; ask_b1 = od["ask_over"]; valid_b1 = 1
                d = dict(base_common)
                d.update(dict(market="TOTAL", side=side, team="", line=float(line),
                              cushion=float(c), cushion_n=float(c) / cfg["scale_cushion"],
                              y=y, p_b1=p_b1, ask_b1=ask_b1, valid_b1=valid_b1,
                              abs_margin_n=mgn_abs / cfg["scale_margin"],
                              cur_total_n=ct / cfg["scale_total"]))
                rows.append(add_extra(d))
        # ---- SPREAD cushions (both teams, both sides, fixed half-integer ladder)
        for team_side, team_ab, team_n, opp_n in (
                ("home", rec["home"], home_n, away_n),
                ("away", rec["away"], away_n, home_n)):
            tm = mgn if team_side == "home" else -mgn
            ftm = fmgn if team_side == "home" else -fmgn
            for fs in cfg["fs_grid"]:
                for side in ("YES", "NO"):
                    if side == "YES" and (tm - fs) < cfg["cushion_min"] - 1e-9:
                        continue
                    if side == "NO" and (fs - tm) < cfg["cushion_min"] - 1e-9:
                        continue
                    cush = (tm - fs) if side == "YES" else (fs - tm)
                    y = int(ftm > fs) if side == "YES" else int(ftm < fs)
                    od = spr_dict.get((date, home_n, away_n, team_n, round(fs, 1)))
                    p_b1 = np.nan
                    ask_b1 = np.nan
                    valid_b1 = 0
                    if od is not None and od["nbooks"] >= 2 and od["spread"] <= SPREAD_MAX_BOOK + 1e-9:
                        p_b1 = od["p_market"] if side == "YES" else 1.0 - od["p_market"]
                        ask_b1 = od["ask"] if side == "YES" else np.nan
                        valid_b1 = 1
                    d = dict(base_common)
                    d.update(dict(market="SPREAD", side=side, team=team_n, line=-float(fs),
                                  cushion=float(cush), cushion_n=float(cush) / cfg["scale_cushion"],
                                  y=y, p_b1=p_b1, ask_b1=ask_b1, valid_b1=valid_b1,
                                  abs_margin_n=mgn_abs / cfg["scale_margin"],
                                  cur_total_n=ct / cfg["scale_total"]))
                    rows.append(add_extra(d))
    legs = pd.DataFrame(rows)
    if len(legs):
        log(f"hist legs={len(legs):,} games={legs['gid'].nunique()} "
            f"seasons={legs['season'].value_counts().to_dict()} "
            f"TOTAL={(legs['market']=='TOTAL').sum():,} SPREAD={(legs['market']=='SPREAD').sum():,} "
            f"valid_b1={int(legs['valid_b1'].sum()):,}")
    return legs


def base_feats(sport):
    cfg = CFG[sport]
    return ["rem_n", "lead_home", "cushion_n", "abs_margin_n", "cur_total_n"] + ["chk_" + c for c in cfg["dummies"]]


# ---------------------------------------------------------------------------
# Sport loaders
# ---------------------------------------------------------------------------
def load_nhl_states(in_dir):
    log("NHL: finals + PBP states")
    import pickle
    box = {}
    for f in glob.glob(os.path.join(in_dir, "box", "*.json")):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d.get("id") or os.path.basename(f).replace(".json", ""))
        hs = (d.get("homeTeam") or {}).get("score")
        as_ = (d.get("awayTeam") or {}).get("score")
        if hs is None or as_ is None:
            continue
        box[gid] = (float(hs), float(as_))
    ga_path = os.path.join(in_dir, "games_analysis.pkl")
    if os.path.exists(ga_path):
        try:
            ga = pickle.load(open(ga_path, "rb"))
            ga["gid"] = ga["gid"].astype(str)
            for r in ga.itertuples(index=False):
                if pd.notna(r.total) and pd.notna(r.margin):
                    tot = float(r.total); mgn = float(r.margin)
                    box[str(r.gid)] = ((tot + mgn) / 2.0, (tot - mgn) / 2.0)
        except Exception as e:
            log(f"games_analysis read err {e}")
    log(f"NHL finals={len(box)}")
    states = []
    n_games = 0
    missing_final = 0
    for f in sorted(glob.glob(os.path.join(in_dir, "pbp_cache", "*.json.gz"))):
        base = os.path.basename(f)
        try:
            yr = int(base[:4])
        except Exception:
            continue
        if yr not in (2023, 2024, 2025, 2026):
            continue
        try:
            d = json.load(gzip.open(f, "rt"))
        except Exception:
            continue
        gid = str(d.get("id") or base.split(".")[0])
        date = str(d.get("gameDate") or "")[:10]
        if not date:
            continue
        sn = int(d.get("season") or 0)
        season = {20232024: "2023-24", 20242025: "2024-25",
                  20252026: "2025-26", 20262027: "2026-27"}.get(sn)
        ht = d.get("homeTeam") or {}
        at = d.get("awayTeam") or {}
        home, away = str(ht.get("abbrev") or "").upper(), str(at.get("abbrev") or "").upper()
        home = NHL_ALIAS.get(home, home); away = NHL_ALIAS.get(away, away)
        if not home or not away or not season:
            continue
        hn = ((ht.get("placeName") or {}).get("default", "") + " " +
              (ht.get("commonName") or {}).get("default", "")).strip()
        an = ((at.get("placeName") or {}).get("default", "") + " " +
              (at.get("commonName") or {}).get("default", "")).strip()
        plays = d.get("plays") or []
        if not plays:
            continue
        plays = sorted(plays, key=lambda x: (int(x.get("period") or 0),
                                             int(x.get("sortOrder") or 0),
                                             parse_clock(x.get("time")) or 0))
        fin = box.get(gid)
        if fin is None:
            missing_final += 1
            hh, aa = 0.0, 0.0
            for p in plays:
                ph, pa = p.get("homeScore"), p.get("awayScore")
                if ph is not None and pa is not None:
                    hh, aa = float(ph), float(pa)
            fin = (hh, aa)
        fh, fa = fin
        n_games += 1
        hs, as_ = 0, 0
        attempt_t, sog_t, pen_t = [], [], []
        best_chk = {}
        for p in plays:
            per = int(p.get("period") or 0)
            tsec = parse_clock(p.get("time"))
            if tsec is None:
                continue
            if per not in (1, 2, 3):
                ph, pa = p.get("homeScore"), p.get("awayScore")
                if ph is not None and pa is not None:
                    hs, as_ = int(ph), int(pa)
                continue
            elapsed = (per - 1) * 1200.0 + float(tsec)
            typ = str(p.get("type") or p.get("typeDescKey") or "")
            sc = str(p.get("situationCode") or "")
            ph, pa = p.get("homeScore"), p.get("awayScore")
            pre_h, pre_a = hs, as_
            if ph is not None and pa is not None:
                post_h, post_a = int(ph), int(pa)
            else:
                post_h, post_a = pre_h, pre_a
            diff = pre_h - pre_a
            chk_cand = None
            if per == 1 and tsec >= 1020:
                chk_cand = ("endP1", abs(tsec - 1200.0))
            elif per == 2 and 480 <= tsec <= 720:
                chk_cand = ("midP2", abs(tsec - 600.0))
            elif per == 2 and tsec >= 1020:
                chk_cand = ("endP2", abs(tsec - 1200.0))
            elif per == 3 and 480 <= tsec <= 720:
                chk_cand = ("midP3", abs(tsec - 600.0))
            if chk_cand is not None:
                chk, dist = chk_cand
                if chk not in best_chk or dist < best_chk[chk][0]:
                    hg_pull = ag_pull = 0
                    hsk = ask_sk = 5
                    if len(sc) == 4:
                        away_g_digit = 1 if sc[0] == "0" else 0
                        ask_sk = int(sc[1])
                        hsk = int(sc[2])
                        home_g_digit = 1 if sc[3] == "0" else 0
                        hg_pull = home_g_digit; ag_pull = away_g_digit

                    def _cnt(lst, lo, hi):
                        return bisect.bisect_right(lst, hi) - bisect.bisect_right(lst, lo)
                    rem_sec = (3 - per) * 1200.0 + (1200.0 - float(tsec))
                    both_g = (hg_pull == 0 and ag_pull == 0)
                    pp_home = int(both_g and hsk > ask_sk)
                    pp_away = int(both_g and ask_sk > hsk)
                    lead_home = int(diff > 0)
                    pp_against_lead = int((lead_home == 1 and pp_away == 1) or
                                          (lead_home == 0 and pp_home == 1))
                    pace5 = float(_cnt(attempt_t, elapsed - 300.0, elapsed))
                    sog5 = float(_cnt(sog_t, elapsed - 300.0, elapsed))
                    pen5 = float(_cnt(pen_t, elapsed - 300.0, elapsed))
                    cum_att = float(len(attempt_t))
                    best_chk[chk] = (dist, dict(
                        gid=gid, date=date, season=season, home=home, away=away,
                        home_name=normname(hn), away_name=normname(an),
                        chk=chk, period=per, tsec=float(tsec),
                        rem_sec=float(rem_sec), hs=float(pre_h), as_=float(pre_a),
                        cur_total=float(pre_h + pre_a),
                        margin=float(pre_h - pre_a),
                        lead_home=lead_home,
                        final_hs=float(fh), final_as=float(fa),
                        newv={
                            "pace_ratio5": float(pace5 / max(cum_att / max(elapsed / 300.0, 1.0), 0.5)),
                            "sog5_per_cushion": float(sog5 / 1.5),
                            "pp_against_lead_x_late": float(pp_against_lead * (1.0 - rem_sec / 3600.0)),
                        },
                        core={"pace5": pace5, "sog5": sog5, "pen5": pen5,
                              "pp_against_lead": float(pp_against_lead),
                              "any_pulled": float(1 if (hg_pull or ag_pull) else 0)},
                    ))
            if typ in ("shot-on-goal", "goal", "missed-shot", "blocked-shot"):
                attempt_t.append(elapsed)
            if typ in ("shot-on-goal", "goal"):
                sog_t.append(elapsed)
            if typ == "penalty":
                pen_t.append(elapsed)
            hs, as_ = post_h, post_a
        for chk, (_dist, rec) in best_chk.items():
            states.append(rec)
    # overwrite sog5_per_cushion later per leg via cushion-aware scaling? keep simple: sog5 itself
    for rec in states:
        rec["newv"]["sog5_per_cushion"] = float(rec["core"]["sog5"])  # cushion-adjusted below
    log(f"NHL states={len(states)} games={n_games} missing_final={missing_final}")
    return states, {}


def load_nfl_states(in_dir):
    log("NFL: games + PBP states")
    gdf = pd.read_csv(os.path.join(in_dir, "nfl_games.csv"),
                      usecols=["game_id", "season", "gameday", "home_team", "away_team",
                               "home_score", "away_score"])
    gdf = gdf[gdf["season"] >= 2023].copy()
    gmap = {}
    for r in gdf.itertuples(index=False):
        if pd.isna(r.home_score) or pd.isna(r.away_score):
            continue
        gmap[str(r.game_id)] = dict(gameday=str(r.gameday)[:10],
                                    home=str(r.home_team), away=str(r.away_team),
                                    fh=float(r.home_score), fa=float(r.away_score),
                                    season_label=f"{int(r.season)}-{str(int(r.season)+1)[-2:]}")
    log(f"NFL games={len(gmap)}")
    usecols = ["game_id", "qtr", "quarter_seconds_remaining", "total_home_score",
               "total_away_score", "home_timeouts_remaining", "away_timeouts_remaining",
               "play_type", "timeout", "quarter_end", "desc", "play_id"]
    # check columns exist
    states = []
    for f in sorted(glob.glob(os.path.join(in_dir, "pbp", "play_by_play_*.csv.gz"))):
        df = pd.read_csv(f, usecols=lambda c: c in usecols, compression="gzip")
        df = df[df["game_id"].isin(gmap.keys())].copy()
        for gid, z in df.groupby("game_id", sort=False):
            gm = gmap.get(str(gid))
            if gm is None:
                continue
            z = z.reset_index(drop=True)
            qtr = pd.to_numeric(z.get("qtr"), errors="coerce")
            qsec = pd.to_numeric(z.get("quarter_seconds_remaining"), errors="coerce")
            hs = pd.to_numeric(z.get("total_home_score"), errors="coerce").ffill().fillna(0)
            as_ = pd.to_numeric(z.get("total_away_score"), errors="coerce").ffill().fillna(0)
            hto = pd.to_numeric(z.get("home_timeouts_remaining"), errors="coerce").ffill()
            ato = pd.to_numeric(z.get("away_timeouts_remaining"), errors="coerce").ffill()
            if "quarter_end" in z.columns:
                qend = pd.to_numeric(z["quarter_end"], errors="coerce").fillna(0)
            else:
                qend = pd.Series(np.zeros(len(z)))
            if "timeout" in z.columns:
                tout = pd.to_numeric(z["timeout"], errors="coerce").fillna(0)
            else:
                tout = pd.Series(np.zeros(len(z)))
            desc = z.get("desc", pd.Series([""] * len(z))).astype(str)
            ptype = z.get("play_type", pd.Series([""] * len(z))).astype(str)
            n = len(z)
            for q, target, chk in [(1, 0.0, "endQ1"), (2, 450.0, "midQ2"), (2, 0.0, "endQ2"),
                                   (3, 450.0, "midQ3"), (3, 0.0, "endQ3"), (4, 450.0, "midQ4")]:
                mask = (qtr == q) & qsec.notna()
                if not mask.any():
                    continue
                idxs = np.where(mask.to_numpy())[0]
                qv = qsec.to_numpy(float)[idxs]
                if target == 0.0:
                    j = idxs[int(np.argmin(qv))]
                else:
                    j = idxs[int(np.argmin(np.abs(qv - target)))]
                j = int(j)
                h_s = float(hs.iloc[j]); a_s = float(as_.iloc[j])
                tsec = float(qsec.iloc[j]) if pd.notna(qsec.iloc[j]) else 0.0
                rem_sec = (4 - q) * 900.0 + max(tsec, 0.0)
                elapsed_min = max((3600.0 - rem_sec) / 60.0, 0.1)
                margin = h_s - a_s
                lead_to = float(hto.iloc[j]) if margin > 0 else (
                    float(ato.iloc[j]) if margin < 0 else 0.5 * (float(hto.iloc[j]) + float(ato.iloc[j])))
                if pd.isna(lead_to):
                    lead_to = 1.5
                last_stop = int((tout.iloc[j] > 0) or (qend.iloc[j] > 0) or
                                ("timeout" in desc.iloc[j].lower()) or
                                ("two-minute" in desc.iloc[j].lower()))
                play_rate = (j + 1) / elapsed_min
                late = 1.0 - rem_sec / 3600.0
                states.append(dict(
                    gid=str(gid), date=gm["gameday"], season=gm["season_label"],
                    home=gm["home"], away=gm["away"],
                    home_name=normname(NFL_FULL.get(gm["home"], gm["home"])),
                    away_name=normname(NFL_FULL.get(gm["away"], gm["away"])),
                    chk=chk, period=int(q), rem_sec=float(rem_sec),
                    hs=h_s, as_=a_s, cur_total=h_s + a_s, margin=margin,
                    final_hs=gm["fh"], final_as=gm["fa"],
                    newv={
                        "lead_timeouts_x_late": float(lead_to * late),
                        "last_play_stoppage_x_late": float(last_stop * late),
                        "play_rate_dev_x_late": float((play_rate - 0.42) * late),
                    },
                    core={"lead_timeouts": lead_to, "last_play_stoppage": float(last_stop),
                          "play_rate": float(play_rate)},
                ))
        del df
    log(f"NFL states={len(states)}")
    return states, {}


def load_nba_states(in_dir):
    log("NBA: summary states")
    TARGETS = {"q3_start": (3, 1440.0, 720.0), "q3_mid": (3, 1080.0, 360.0),
               "q4_start": (4, 720.0, 720.0), "q4_6": (4, 360.0, 360.0)}

    def _parse_clock(c):
        if isinstance(c, dict):
            c = c.get("displayValue") or c.get("value")
        if c is None:
            return None
        s = str(c).strip()
        if s in ("", "0.0"):
            return 0.0
        if ":" in s:
            parts = s.split(":")
            try:
                if len(parts) == 2:
                    return int(parts[0]) * 60 + float(parts[1])
                if len(parts) == 3:
                    return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
            except Exception:
                return None
        try:
            return float(s)
        except Exception:
            return None

    def _game_elapsed(period, clk):
        if period is None or clk is None:
            return None
        if period <= 4:
            return (4 - period) * 720.0 + clk
        return 2880.0 + (period - 5) * 300.0 + (300.0 - clk)

    def _pack(raw_plays, kind, home_id=None, away_id=None):
        plays = []
        for idx, pl in enumerate(raw_plays or []):
            if kind == "slim":
                per = pl.get("p"); clk = _parse_clock(pl.get("c"))
                hs = pl.get("h"); as_ = pl.get("a")
                typ = pl.get("t") or ""; txt = pl.get("x") or ""; tid = pl.get("tm")
            else:
                per = pl.get("period")
                if isinstance(per, dict):
                    per = per.get("number")
                clk = _parse_clock(pl.get("clock"))
                hs = pl.get("homeScore"); as_ = pl.get("awayScore")
                typ = (pl.get("type") or {}).get("text") if isinstance(pl.get("type"), dict) else (pl.get("type") or "")
                txt = pl.get("text") or pl.get("shortDescription") or ""
                tid = (pl.get("team") or {}).get("id") if isinstance(pl.get("team"), dict) else pl.get("team")
            try:
                per = int(per)
                hs = int(hs) if hs is not None else 0
                as_ = int(as_) if as_ is not None else 0
            except Exception:
                continue
            if clk is None:
                continue
            ge = _game_elapsed(per, clk)
            plays.append((per, float(clk), hs, as_, str(typ), str(txt), str(tid) if tid is not None else "", ge, idx))
        if kind == "slim":
            plays.sort(key=lambda x: (x[0], -x[1], x[8]))
        else:
            plays.sort(key=lambda x: (x[0], -x[1], x[8]))
        return plays

    def _parse_espn(d, eid=None):
        comps = ((d.get("header") or {}).get("competitions") or [])
        if not comps:
            return None
        comp = comps[0]
        teams = comp.get("competitors") or []
        home = next((t for t in teams if t.get("homeAway") == "home"), None)
        away = next((t for t in teams if t.get("homeAway") == "away"), None)
        if not home or not away:
            return None
        start = comp.get("date")
        if not start:
            return None
        hid = str(((home.get("team") or {}).get("id")) or "")
        aid = str(((away.get("team") or {}).get("id")) or "")
        try:
            fh = int(home.get("score")) if home.get("score") is not None else None
        except Exception:
            fh = None
        try:
            fa = int(away.get("score")) if away.get("score") is not None else None
        except Exception:
            fa = None
        plays = _pack(d.get("plays") or [], "raw", hid, aid)
        if fh is None or fa is None:
            if plays:
                fh, fa = plays[-1][2], plays[-1][3]
        if fh is None or fa is None:
            return None
        st_utc = pd.Timestamp(start)
        if st_utc.tzinfo is None:
            st_utc = st_utc.tz_localize("UTC")
        date_et = str(st_utc.tz_convert(ET).date())
        return dict(id=str(eid or (d.get("header") or {}).get("id") or ""),
                    date_et=date_et,
                    home_abbr=str(((home.get("team") or {}).get("abbreviation")) or "").upper(),
                    away_abbr=str(((away.get("team") or {}).get("abbreviation")) or "").upper(),
                    home_id=hid, away_id=aid, final_home=fh, final_away=fa, plays=plays)

    def _parse_slim(d):
        comps = d.get("competitors") or []
        if len(comps) != 2:
            return None
        home = next((c for c in comps if c.get("homeAway") == "home"), None)
        away = next((c for c in comps if c.get("homeAway") == "away"), None)
        if not home or not away:
            return None
        start = d.get("date")
        if not start:
            return None
        try:
            fh = int(home.get("score")); fa = int(away.get("score"))
        except Exception:
            return None
        hid = str(home.get("id") or ""); aid = str(away.get("id") or "")
        plays = _pack(d.get("plays") or [], "slim", hid, aid)
        if not plays:
            return None
        st_utc = pd.Timestamp(start)
        if st_utc.tzinfo is None:
            st_utc = st_utc.tz_localize("UTC")
        date_et = str(st_utc.tz_convert(ET).date())
        return dict(id=str(d.get("id") or ""), date_et=date_et,
                    home_abbr=str(home.get("abbr") or "").upper(),
                    away_abbr=str(away.get("abbr") or "").upper(),
                    home_id=hid, away_id=aid, final_home=fh, final_away=fa, plays=plays)

    def _sec_rem(period, clk):
        if period is None or clk is None:
            return None
        if period == 1:
            return 2160.0 + clk
        if period == 2:
            return 1440.0 + clk
        if period == 3:
            return 720.0 + clk
        if period == 4:
            return clk
        return None

    def _state_feats(g, idx, state_period, sec_rem):
        plays = g["plays"]; hid, aid = g["home_id"], g["away_id"]
        elapsed_sec = max(0.0, 2880.0 - float(sec_rem))
        elapsed_min = max(elapsed_sec / 60.0, 0.1)
        fh_cur = fa_cur = fh_all = fa_all = 0
        fga = fg3a = fta = tov = orb = subs = 0
        recent_fta = 0.0
        lo_e = elapsed_sec - 120.0
        for j in range(min(idx + 1, len(plays))):
            per, clk, hs, as_, typ, txt, tid, ge, _ = plays[j]
            tl = typ.lower(); xl = txt.lower()
            is_foul = ("foul" in tl and "turnover" not in tl)
            is_ft = ("free throw" in tl or "free throw" in xl)
            is_sub = ("substitution" in tl)
            is_tov = ("turnover" in tl or "turnover" in xl)
            is_orb = ("offensive rebound" in tl)
            is_shot = ((("makes" in xl) or ("misses" in xl)) and not is_ft)
            is_3 = (("three" in xl or "three" in tl or "3-pt" in xl or "3pt" in tl) and not is_ft)
            side = "h" if tid == hid and hid else ("a" if tid == aid and aid else "")
            if is_foul:
                if side == "h":
                    fh_all += 1
                    if per == state_period:
                        fh_cur += 1
                elif side == "a":
                    fa_all += 1
                    if per == state_period:
                        fa_cur += 1
            if is_ft:
                fta += 1
                if lo_e <= ge <= elapsed_sec + 1e-6:
                    recent_fta += 1.0
            if is_shot:
                fga += 1
                if is_3:
                    fg3a += 1
            if is_tov:
                tov += 1
            if is_orb:
                orb += 1
            if is_sub:
                subs += 1
        poss = max(fga + 0.44 * fta - orb + tov, 1.0)
        bonus = int(fh_cur >= 5 or fa_cur >= 5)
        return dict(foul_home_cur=int(fh_cur), foul_away_cur=int(fa_cur),
                    bonus=bonus, fga=int(fga), fg3a=int(fg3a), fta=int(fta),
                    tov=int(tov), orb=int(orb), subs=int(subs),
                    elapsed_min=float(elapsed_min),
                    foul_tail_pressure=float(10.0 * (fh_all + fa_all) / elapsed_min + bonus + 0.5 * recent_fta),
                    shot_diet_3p_share=float(fg3a / max(fga, 1)),
                    rotation_sub_rate=float(12.0 * subs / elapsed_min),
                    turnover_pressure=float(tov / max(poss, 1.0)),
                    poss_est=float(poss))

    def _target_state(g, bk):
        tper, tsr, tclock = TARGETS[bk]
        plays = g["plays"]
        idx = -1
        for j, pl in enumerate(plays):
            per, clk = pl[0], pl[1]
            if per < tper or (per == tper and clk > tclock + 1e-9):
                idx = j
            if per == tper and clk < tclock - 1e-9:
                break
            if per > tper:
                break
        if idx < 0:
            return None
        pl = plays[idx]
        feats = _state_feats(g, idx, tper, tsr)
        row = dict(period=tper, rem_sec=float(tsr), hs=float(pl[2]), as_=float(pl[3]),
                   cur_total=float(pl[2] + pl[3]), margin=float(pl[2] - pl[3]))
        row.update(feats)
        return row

    states = []
    games = {}
    n_slim = 0
    for f in sorted(glob.glob(os.path.join(in_dir, "slim", "*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        st_date = str(d.get("date") or "")
        if st_date[:7] >= "2026-10":
            continue
        g = _parse_slim(d)
        if not g:
            continue
        if str(g["date_et"])[5:10] in BAD_MMDD:
            continue
        n_slim += 1
        games[g["id"]] = g
        for bk in TARGETS:
            st = _target_state(g, bk)
            if st is None:
                continue
            row = dict(gid=g["id"], date=g["date_et"], season="2025-26", chk=bk,
                       home=Nba_alias(g["home_abbr"]), away=Nba_alias(g["away_abbr"]),
                       home_name=normname(NBA_FULL.get(Nba_alias(g["home_abbr"]), g["home_abbr"])),
                       away_name=normname(NBA_FULL.get(Nba_alias(g["away_abbr"]), g["away_abbr"])),
                       final_hs=float(g["final_home"]), final_as=float(g["final_away"]))
            row.update(st)
            row["newv"] = dict(foul_tail_pressure=st["foul_tail_pressure"],
                               rotation_sub_rate=st["rotation_sub_rate"],
                               turnover_pressure=st["turnover_pressure"])
            row["core"] = dict(bonus=float(st["bonus"]),
                               foul_home_cur=float(st["foul_home_cur"]),
                               foul_away_cur=float(st["foul_away_cur"]),
                               shot_diet_3p_share=st["shot_diet_3p_share"])
            states.append(row)
    n_raw = 0
    for f in sorted(glob.glob(os.path.join(in_dir, "raw_summary", "*.json"))):
        eid = os.path.basename(f).replace(".json", "")
        try:
            d = json.load(open(f))
        except Exception:
            continue
        g = _parse_espn(d, eid=eid)
        if not g:
            continue
        if str(g["date_et"])[5:10] in BAD_MMDD:
            continue
        n_raw += 1
        for bk in TARGETS:
            st = _target_state(g, bk)
            if st is None:
                continue
            row = dict(gid=g["id"], date=g["date_et"], season="2026-27", chk=bk,
                       home=Nba_alias(g["home_abbr"]), away=Nba_alias(g["away_abbr"]),
                       home_name=normname(NBA_FULL.get(Nba_alias(g["home_abbr"]), g["home_abbr"])),
                       away_name=normname(NBA_FULL.get(Nba_alias(g["away_abbr"]), g["away_abbr"])),
                       final_hs=float(g["final_home"]), final_as=float(g["final_away"]))
            row.update(st)
            row["newv"] = dict(foul_tail_pressure=st["foul_tail_pressure"],
                               rotation_sub_rate=st["rotation_sub_rate"],
                               turnover_pressure=st["turnover_pressure"])
            row["core"] = dict(bonus=float(st["bonus"]),
                               foul_home_cur=float(st["foul_home_cur"]),
                               foul_away_cur=float(st["foul_away_cur"]),
                               shot_diet_3p_share=st["shot_diet_3p_share"])
            states.append(row)
    log(f"NBA states={len(states)} slim_games={n_slim} raw_games={n_raw}")
    return states, {}


def Nba_alias(x):
    x = str(x or "").upper()
    return NBA_ALIAS.get(x, x)


# ---------------------------------------------------------------------------
# Folds, feature discovery, tests
# ---------------------------------------------------------------------------
def outcome_tables(legs):
    out = {"by_chk": [], "by_market": []}
    if legs is None or len(legs) == 0:
        return out
    for (mkt, chk), z in legs.groupby(["market", "chk"]):
        out["by_chk"].append(dict(market=mkt, chk=chk, n=int(len(z)),
                                  games=int(z["gid"].nunique()),
                                  dates=int(z["date"].nunique()),
                                  hit=float(z["y"].mean()),
                                  loss_rate=float(1.0 - z["y"].mean()),
                                  cushion_mean=float(z["cushion"].mean()),
                                  valid_b1=int(z["valid_b1"].sum())))
    for mkt, z in legs.groupby("market"):
        out["by_market"].append(dict(market=mkt, n=int(len(z)),
                                     games=int(z["gid"].nunique()),
                                     hit=float(z["y"].mean()),
                                     loss_rate=float(1.0 - z["y"].mean()),
                                     valid_b1=int(z["valid_b1"].sum())))
    return out


def run_folds(sport, legs):
    cfg = CFG[sport]
    bf = base_feats(sport)
    tests = []
    fold_summaries = []
    preds_rows = []
    frozen_models = {}
    # frozen prior-season fit for live F3 use (base features only, per market)
    live_train_seasons = {"nhl": ["2023-24", "2024-25", "2025-26"],
                          "nfl": ["2023-24", "2024-25", "2025-26"],
                          "nba": ["2025-26"]}[sport]
    for market in ["TOTAL", "SPREAD"]:
        trm = legs[(legs["season"].isin(live_train_seasons)) & (legs["market"] == market)]
        if len(trm) >= 50:
            mod = fit_logit(trm[bf].to_numpy(float), trm["y"].to_numpy(float))
            frozen_models[market] = dict(
                feats=bf, mu=mod["mu"].tolist(), sd=mod["sd"].tolist(),
                w=mod["w"].tolist(), train_n=int(len(trm)),
                base_rate=float(trm["y"].mean()))
    for fname, train_s, test_s in FOLDS[sport]:
        tr_all = legs[legs["season"].isin(train_s)].copy()
        te_all = legs[legs["season"].isin(test_s)].copy()
        overlap = len(set(tr_all["gid"]) & set(te_all["gid"]))
        fs = dict(fold=fname, train_seasons=train_s, test_seasons=test_s,
                  train_n=int(len(tr_all)), test_n=int(len(te_all)),
                  train_games=int(tr_all["gid"].nunique()),
                  test_games=int(te_all["gid"].nunique()),
                  overlap=int(overlap), markets={})
        for market in ["TOTAL", "SPREAD"]:
            tr = tr_all[tr_all["market"] == market].reset_index(drop=True)
            te = te_all[te_all["market"] == market].reset_index(drop=True)
            if len(tr) < 50 or len(te) < MIN_CELL:
                fs["markets"][market] = dict(error="insufficient_rows",
                                             train_n=int(len(tr)), test_n=int(len(te)))
                continue
            mod_base = fit_logit(tr[bf].to_numpy(float), tr["y"].to_numpy(float))
            p_tr = pred_logit(mod_base, tr[bf].to_numpy(float))
            p_te = pred_logit(mod_base, te[bf].to_numpy(float))
            te["p_model"] = p_te
            fs["markets"][market] = dict(
                train_n=int(len(tr)), test_n=int(len(te)),
                base_rate_test=float(te["y"].mean()),
                mean_p_model=float(p_te.mean()),
                coef=dict(zip(bf, mod_base["w"][1:].tolist())),
                intercept=float(mod_base["w"][0]))
            # predictions panel rows
            for r, pm in zip(te.to_dict("records"), p_te):
                preds_rows.append(dict(
                    fold=fname, sport=sport, date=r["date"], gid=r["gid"],
                    market=market, chk=r["chk"], side=r["side"], line=r["line"],
                    cushion=r["cushion"], p_model=float(pm),
                    p_b1=(None if not np.isfinite(r.get("p_b1", np.nan)) else float(r["p_b1"])),
                    ask_b1=(None if not np.isfinite(r.get("ask_b1", np.nan)) else float(r["ask_b1"])),
                    valid_b1=int(r["valid_b1"]), outcome=int(r["y"])))
            # vs B1 by checkpoint (valid_b1)
            for chk in cfg["chk"]:
                sub = te[(te["chk"] == chk) & (te["valid_b1"] == 1) &
                         np.isfinite(te["p_b1"])].reset_index(drop=True)
                if len(sub) >= MIN_CELL:
                    add_diff_formal(
                        tests, f"hist|{sport}|{market}|{chk}|{fname}", "FBQ815_HIST_VS_B1",
                        fname, sub["y"].to_numpy(float), sub["p_b1"].to_numpy(float),
                        sub["p_model"].to_numpy(float),
                        sub["gid"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
                        extra={"sport": sport, "market": market, "chk": chk, "fold": fname},
                        seed_off=10)
            # feature discovery: offset-logit add of each new variable on top of base model
            off_tr = logit_p(p_tr)
            off_te = logit_p(p_te)
            for vi, (vname, vdesc) in enumerate(cfg["new_vars"]):
                if vname not in tr.columns or vname not in te.columns:
                    continue
                if not (np.isfinite(tr[vname].to_numpy(float)).any() and
                        np.isfinite(te[vname].to_numpy(float)).any()):
                    continue
                madd = fit_offset_logit(tr[[vname]].to_numpy(float), tr["y"].to_numpy(float), off_tr)
                p_add = pred_offset_logit(madd, te[[vname]].to_numpy(float), off_te)
                ds = add_diff_formal(
                    tests, f"fdisc|{sport}|{vname}|{market}|{fname}", "FBQ815_FEATURE_DISCOVERY",
                    fname, te["y"].to_numpy(float), p_te, p_add,
                    te["gid"].astype(str).to_numpy(), te["date"].astype(str).to_numpy(),
                    extra={"sport": sport, "variable": vname, "market": market, "fold": fname,
                           "desc": vdesc, "coef": float(madd["w"][-1]) if len(madd["w"]) > 1 else None},
                    seed_off=100 + vi)
        fold_summaries.append(fs)
    # NBA secondary 2025-26 chronological split (not a substitute for F1/F2)
    chron = None
    if sport == "nba":
        d25 = legs[legs["season"] == "2025-26"].copy()
        dates = sorted(d25["date"].unique())
        if len(dates) >= 6:
            cut_idx = max(1, int(len(dates) * 0.60))
            cut = dates[cut_idx]
            tr = d25[d25["date"] < cut].copy()
            te = d25[d25["date"] >= cut].copy()
            chron = dict(cut_date=cut, train_dates=dates[:cut_idx], test_dates=dates[cut_idx:],
                         train_n=int(len(tr)), test_n=int(len(te)), variables={})
            for market in ["TOTAL", "SPREAD"]:
                trm = tr[tr["market"] == market].reset_index(drop=True)
                tem = te[te["market"] == market].reset_index(drop=True)
                if len(trm) < 50 or len(tem) < MIN_CELL:
                    continue
                mod_base = fit_logit(trm[bf].to_numpy(float), trm["y"].to_numpy(float))
                p_tr = pred_logit(mod_base, trm[bf].to_numpy(float))
                p_te = pred_logit(mod_base, tem[bf].to_numpy(float))
                off_tr = logit_p(p_tr); off_te = logit_p(p_te)
                for vi, (vname, vdesc) in enumerate(cfg["new_vars"]):
                    if vname not in trm.columns:
                        continue
                    madd = fit_offset_logit(trm[[vname]].to_numpy(float),
                                            trm["y"].to_numpy(float), off_tr)
                    p_add = pred_offset_logit(madd, tem[[vname]].to_numpy(float), off_te)
                    ds = add_diff_formal(
                        tests, f"fdisc|{sport}|{vname}|{market}|WF2526",
                        "FBQ815_FEATURE_DISCOVERY", "WF2526",
                        tem["y"].to_numpy(float), p_te, p_add,
                        tem["gid"].astype(str).to_numpy(), tem["date"].astype(str).to_numpy(),
                        extra={"sport": sport, "variable": vname, "market": market,
                               "fold": "WF2526", "desc": vdesc},
                        seed_off=200 + vi)
                    chron["variables"][f"{market}|{vname}"] = dict(
                        n_test=int(ds["n"]), dBrier=ds["dBrier"], dLogLoss=ds["dLogLoss"],
                        ci_gid=ds["ci_gid"], ci_date=ds["ci_date"],
                        coef=float(madd["w"][-1]) if len(madd["w"]) > 1 else None)
    return dict(tests=tests, fold_summaries=fold_summaries, frozen_models=frozen_models,
                preds_rows=preds_rows, chron=chron)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", required=True, choices=["nhl", "nfl", "nba"])
    args = ap.parse_args()
    sport = args.sport
    IN = Path(os.environ["AGENT37_INPUT_DIR"])
    OUT = Path(os.environ["AGENT37_OUTPUT_DIR"])
    OUT.mkdir(parents=True, exist_ok=True)
    # extract inputs
    work = Path("/tmp/fbq815_in")
    work.mkdir(parents=True, exist_ok=True)
    tars = list(IN.glob("*inputs.tar.gz")) + list(IN.glob("*.tar.gz"))
    seen = set()
    for tf in tars:
        if str(tf) in seen:
            continue
        seen.add(str(tf))
        with tarfile.open(tf, "r:gz") as tar:
            tar.extractall(work)
    log(f"extracted {len(seen)} tarballs -> {work}; entries={os.listdir(work)[:10]}")
    in_dir = work
    if not os.path.isdir(os.path.join(in_dir, "close_alts")):
        cands = [d for d in work.iterdir() if d.is_dir()]
        for d in cands:
            if os.path.isdir(d / "close_alts"):
                in_dir = d
                break
    log(f"input dir={in_dir} contents={sorted(os.listdir(in_dir))[:10]}")
    tot_dict, spr_dict = load_close_alts(os.path.join(in_dir, "close_alts"), sport)
    if sport == "nhl":
        states, _ = load_nhl_states(in_dir)
    elif sport == "nfl":
        states, _ = load_nfl_states(in_dir)
    else:
        states, _ = load_nba_states(in_dir)
    legs = build_legs(states, sport, tot_dict, spr_dict, {})
    # add newv / core columns if present
    if len(legs):
        for vname, _ in CFG[sport]["new_vars"]:
            if vname not in legs.columns:
                legs[vname] = np.nan
        for k in ("bonus", "foul_home_cur", "foul_away_cur", "shot_diet_3p_share",
                  "pace5", "sog5", "pen5", "pp_against_lead", "any_pulled",
                  "lead_timeouts", "last_play_stoppage", "play_rate"):
            if k in legs.columns:
                legs[k] = pd.to_numeric(legs[k], errors="coerce")
        for vname, _ in CFG[sport]["new_vars"]:
            legs[vname] = pd.to_numeric(legs[vname], errors="coerce")
        if sport == "nhl" and "sog5" in legs.columns:
            legs["sog5_per_cushion"] = legs["sog5"] / np.maximum(legs["cushion"], 1.0)
    cov = dict(sport=sport, states=len(states), legs=int(len(legs)),
               games=int(legs["gid"].nunique()) if len(legs) else 0,
               seasons=legs["season"].value_counts().to_dict() if len(legs) else {},
               valid_b1=int(legs["valid_b1"].sum()) if len(legs) else 0,
               valid_b1_by_season=(legs.groupby("season")["valid_b1"].sum().astype(int).to_dict()
                                   if len(legs) else {}))
    out_tables = outcome_tables(legs)
    fold_res = run_folds(sport, legs)
    preds_df = pd.DataFrame(fold_res["preds_rows"])
    if len(preds_df):
        preds_df.to_csv(OUT / f"preds_{sport}.csv.gz", index=False, compression="gzip")
    result = dict(
        sport=sport,
        coverage=cov,
        new_vars=[dict(name=n, desc=d) for n, d in CFG[sport]["new_vars"]],
        base_feats=base_feats(sport),
        outcome_tables=out_tables,
        fold_summaries=fold_res["fold_summaries"],
        chron_2025_26=fold_res["chron"],
        frozen_models=fold_res["frozen_models"],
        tests=fold_res["tests"],
        n_preds=int(len(preds_df)),
        inconclusive_folds=({
            "F1": "2023-24 -> 2024-25 NBA game-state PBP absent locally (offloaded)",
            "F2": "2023-24 + 2024-25 NBA game-state PBP absent locally (offloaded)",
        } if sport == "nba" else {}),
        notes={
            "nhl": "PBP cache 2023-24..2026-27; close_alts 2024-25..2026-27",
            "nfl": "nflfastR PBP 2023-2026; close_alts 2024-25..2026-27; F3 PBP through Dec-2026",
            "nba": "local PBP only 2025-26 (summary_slim) + 2026-27 (nba_v2 raw); "
                   "F1/F2 game-state PBP absent locally -> INCONCLUSIVE per plan; "
                   "F3 frozen fit uses 2025-26; secondary 2025-26 chronological split",
        }[sport],
    )
    with open(OUT / f"hist_{sport}.json", "w") as fh:
        json.dump(result, fh, indent=1, default=str)
    log(f"wrote hist_{sport}.json tests={len(fold_res['tests'])} preds={len(preds_df)}")


if __name__ == "__main__":
    main()
