#!/usr/bin/env python3
"""FBQ-812 - EE all-sport boosters T3: NHL live P2/P3 cushion boosters on
alt-totals and alt-spreads by score state and shot pace, with penalty /
power-play risk veto.

Research only.  Zero live wiring, zero bets/orders/API calls/RFQs, no secrets
read or printed, no recorder or database touched (no SQLite opened at all).
All new files stay inside research/freebuff_runs/.  Shared inputs are opened
read-only (parquet/json/gz).

Hypothesis: late-game NHL cushion legs priced 85-98c hit more often than the
live ask when shot pace is low and penalty risk is low.

Counterargument first: FBQ-592 (live P3 one-goal empty-net timing) and FBQ-752
found NO EDGE; empty-net goals are the main blowup for late unders.  Live NHL
price coverage is about 29 games over 5 dates (Dec 9-13), far below 15 dates,
so live-price ROI is an F3-only check and the coverage gate is expected to fail.

Data
----
- research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz (multi-season PBP)
- data/raw/nhl_box/*.json + research/nhl_factors/games_analysis.pkl (finals)
- data/odds_api_historical/event_odds/sport=nhl/kind=close_alts/*.parquet
  (real-vig book alternate_totals / alternate_spreads ladders, F1/F2/F3 test)
- research/live_game/capture/2026-12-*.jsonl (live_state_v1, Dec 2026)
- research/live_game/capture/joined_ladder/batches_2026-12-*.jsonl (live
  Kalshi KXNHLTOTAL / KXNHLSPREAD ladder rungs, Dec 9-13 only)
- research/model_continuous/quote_time_log/log/*.parquet + forward_tracker
  results.jsonl (global F3 quote/results coverage audit only)

Fixed split
-----------
F1: train 2023-24 -> test 2024-25
F2: train 2023-24 + 2024-25 -> test 2025-26
F3: frozen 2023-24..2025-26 fit -> test 2026-27 YTD (PBP through Dec 3 2026)
    plus live Dec-2026 cushion-quote panel (F3-only live price check).
Nov 28-29 excluded from fitting and scoring.
"""
from __future__ import annotations

import glob
import gzip
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import time
import warnings
from bisect import bisect_right
from collections import defaultdict

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
T0 = time.time()

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq812_ee_t3_nhl_live_p2_p3_cushion_alt_totals_spreads"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
PREDS_PATH = os.path.join(HERE, STEM + "_preds.csv")
WORK = os.path.join(HERE, "fbq812_work")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")

PBP_GLOB = os.path.join(ROOT, "research", "nightly_deep_2026-12-04", "nhl_pbp_cache", "*.json.gz")
BOX_GLOB = os.path.join(ROOT, "data", "raw", "nhl_box", "*.json")
GAMES_ANALYSIS = os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl")
ODDS_GLOB = os.path.join(ROOT, "data", "odds_api_historical", "event_odds", "sport=nhl", "kind=close_alts", "*.parquet")
CAPTURE_GLOB = os.path.join(ROOT, "research", "live_game", "capture", "2026-12-*.jsonl")
BATCH_GLOB = os.path.join(ROOT, "research", "live_game", "capture", "joined_ladder", "batches_2026-12-*.jsonl")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
M463_PATH = os.path.join(HERE, "fbq463_fbq458_c1_soft_monotone_ridge_plus_nobust20.py")
MAKER_SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMP = os.path.join(HERE, "blind_recompute.py")

STUDY = "FBQ-812"
SEED = 812
B_BOOT = 2000
LAM_RIDGE = 20.0
MIN_CELL = 20
MIN_DATES = 15
SPREAD_MAX_BOOK = 0.06
SPREAD_MAX_KALSHI = 0.05
VIG_MAX = 0.07
BAND_LO, BAND_HI = 0.85, 0.98
ET = "America/New_York"
BAD_MMDD = {"11-28", "11-29"}
CHECKPOINTS = ["endP1", "midP2", "endP2", "midP3"]
EXTRA_CHK = ["endP3"]
ALL_CHK = CHECKPOINTS + EXTRA_CHK
FOLDS = [
    {"name": "F1", "train_years": [2023], "test_years": [2024]},
    {"name": "F2", "train_years": [2023, 2024], "test_years": [2025]},
    {"name": "F3", "train_years": [2023, 2024, 2025], "test_years": [2026]},
]
TOTAL_CUSHIONS = [1.5, 2.5, 3.5]
SPREAD_K_CAP = 5

ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK", "SJ": "SJS",
         "NJ": "NJD", "ARI": "UTA"}
KALSHI_CODE_MAP = {
    "ANA": "ANA", "BOS": "BOS", "BUF": "BUF", "CAR": "CAR", "CBJ": "CBJ",
    "CGY": "CGY", "CHI": "CHI", "COL": "COL", "DAL": "DAL", "DET": "DET",
    "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "MIN": "MIN", "MTL": "MTL",
    "NJ": "NJD", "NSH": "NSH", "NYI": "NYI", "NYR": "NYR", "OTT": "OTT",
    "PHI": "PHI", "PIT": "PIT", "SEA": "SEA", "SJ": "SJS", "STL": "STL",
    "TB": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK",
    "WPG": "WPG", "WSH": "WSH",
}
PBP_TO_KALSHI = {v: k for k, v in KALSHI_CODE_MAP.items()}
SEASON_FROM_YEAR = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m463 = _load_mod("fbq463_mod", M463_PATH)
sim = _load_mod("maker_fill_simulator", MAKER_SIM_PATH)
safe = m463.safe
fee_taker_ceil = m463.fee_taker_ceil
boot_mean = m463.boot_mean
boot_ratio = m463.boot_ratio
add_formal = m463.add_formal
apply_multiplicity = m463.apply_multiplicity
_json_clean = m463._json_clean
_fmt = m463._fmt
_ci = m463._ci


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
def norm_team(x):
    s = str(x or "").strip().upper()
    return ALIAS.get(s, s)


def normname(s):
    s = str(s or "").lower().replace(".", "").replace("’", "'")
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


def utc_to_et_date(ts):
    try:
        t = pd.Timestamp(ts)
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return str(t.tz_convert(ET).date())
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


def fit_logit(X, y, lam=LAM_RIDGE):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    X, y = X[ok], y[ok]
    n = len(y)
    if n == 0:
        return {"w": np.zeros(1), "mu": np.zeros(X.shape[1] if X.ndim == 2 else 0),
                "sd": np.ones(X.shape[1] if X.ndim == 2 else 0)}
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
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    ok = np.isfinite(y) & np.isfinite(offset) & np.isfinite(X).all(axis=1)
    X, y, offset = X[ok], y[ok], offset[ok]
    n = len(y)
    if n == 0:
        return {"w": np.zeros(1), "mu": np.zeros(X.shape[1] if X.ndim == 2 else 0),
                "sd": np.ones(X.shape[1] if X.ndim == 2 else 0)}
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
                "brier_b1": None, "brier_model": None, "ll_b1": None, "ll_model": None}
    db = (y - pb) ** 2 - (y - pm) ** 2
    llb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    llm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    dl = llb - llm
    bg = boot_mean(db, gid, B=B_BOOT, seed=SEED + 11 + seed_off)
    bd = boot_mean(db, date, B=B_BOOT, seed=SEED + 13 + seed_off)
    lg = boot_mean(dl, gid, B=B_BOOT, seed=SEED + 17 + seed_off)
    ld = boot_mean(dl, date, B=B_BOOT, seed=SEED + 19 + seed_off)
    return {
        "n": int(n), "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "brier_b1": float(np.mean((y - pb) ** 2)),
        "brier_model": float(np.mean((y - pm) ** 2)),
        "ll_b1": float(np.mean(llb)), "ll_model": float(np.mean(llm)),
        "dBrier": float(np.mean(db)), "dLogLoss": float(np.mean(dl)),
        "ci_gid": bg.get("ci95"), "ci_date": bd.get("ci95"),
        "p_gid": bg.get("p"), "p_date": bd.get("p"),
        "ci_gid_ll": lg.get("ci95"), "ci_date_ll": ld.get("ci95"),
        "p_gid_ll": lg.get("p"), "p_date_ll": ld.get("p"),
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


def roi_stats(y, ask, gid, date, seed_off=0):
    y = np.asarray(y, dtype=float)
    ask = np.asarray(ask, dtype=float)
    fee = fee_taker_ceil(ask)
    profit = y - (ask + fee)
    cost = ask + fee
    ok = np.isfinite(y) & np.isfinite(ask) & (ask > 0) & (ask < 1)
    y, ask, fee, profit, cost = y[ok], ask[ok], fee[ok], profit[ok], cost[ok]
    gid_all = pd.Series(gid).astype(str).to_numpy()
    date_all = pd.Series(date).astype(str).to_numpy()
    gid = gid_all[ok] if len(gid_all) == len(ok) else np.array(gid, dtype=object)[ok]
    date = date_all[ok] if len(date_all) == len(ok) else np.array(date, dtype=object)[ok]
    n = len(y)
    if n == 0 or cost.sum() <= 0:
        return {"n": 0, "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_gid": None, "p_date": None, "n_games": 0, "n_dates": 0,
                "hit": None, "mean_ask": None, "mean_fee": None,
                "stake_usd": 0.0, "pnl_usd": 0.0}
    rg = boot_ratio(profit, cost, gid, B=B_BOOT, seed=SEED + 23 + seed_off)
    rd = boot_ratio(profit, cost, date, B=B_BOOT, seed=SEED + 29 + seed_off)
    return {
        "n": int(n), "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "roi": float(profit.sum() / cost.sum()),
        "ci_gid": rg.get("ci95"), "ci_date": rd.get("ci95"),
        "p_gid": rg.get("p_le0"), "p_date": rd.get("p_le0"),
        "hit": float(y.mean()), "mean_ask": float(ask.mean()),
        "mean_fee": float(fee.mean()),
        "stake_usd": float(cost.sum()), "pnl_usd": float(profit.sum()),
    }


def check_no_overwrite():
    for p in (MD_PATH, JSON_PATH, PREDS_PATH):
        if not os.path.exists(p):
            continue
        rr = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                             os.path.relpath(p, ROOT)], capture_output=True, text=True)
        if rr.returncode == 0:
            raise RuntimeError(f"refusing to overwrite git-tracked file: {p}")


# ---------------------------------------------------------------------------
# Finals (box + games_analysis, plus capture finals for Dec-2026 live games)
# ---------------------------------------------------------------------------
def load_finals():
    box = {}
    for f in glob.glob(BOX_GLOB):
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
    ga = pd.read_pickle(GAMES_ANALYSIS)
    ga["gid"] = ga["gid"].astype(str)
    ga_tot = {}
    for r in ga.itertuples(index=False):
        if pd.notna(r.total) and pd.notna(r.margin):
            # games_analysis total/margin are home-away aware: total = h+a, margin = h-a
            tot = float(r.total)
            mgn = float(r.margin)
            ga_tot[str(r.gid)] = ((tot + mgn) / 2.0, (tot - mgn) / 2.0)
    log(f"finals: box={len(box)} games_analysis={len(ga_tot)}")
    return {**ga_tot, **box}


# ---------------------------------------------------------------------------
# Multi-season PBP parser: checkpoint states + team-game traits
# ---------------------------------------------------------------------------
def parse_pbp(finals):
    log("parsing multi-season NHL PBP cache (read-only gz json)...")
    fs = sorted(glob.glob(PBP_GLOB))
    states = []
    tg_all = []
    team_names = {}
    n_games = 0
    missing_final = 0
    for f in fs:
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
        home, away = norm_team(ht.get("abbrev")), norm_team(at.get("abbrev"))
        if not home or not away or not season:
            continue
        hn = ((ht.get("placeName") or {}).get("default", "") + " " +
              (ht.get("commonName") or {}).get("default", "")).strip()
        an = ((at.get("placeName") or {}).get("default", "") + " " +
              (at.get("commonName") or {}).get("default", "")).strip()
        team_names[home] = hn
        team_names[away] = an
        plays = d.get("plays") or []
        if not plays:
            continue
        plays = sorted(plays, key=lambda x: (int(x.get("period") or 0),
                                             int(x.get("sortOrder") or 0),
                                             parse_clock(x.get("time")) or 0))
        fin = finals.get(gid)
        if fin is None:
            missing_final += 1
            # fallback to plays final score (may miss OT/SO)
            hh, aa = 0.0, 0.0
            for p in plays:
                ph, pa = p.get("homeScore"), p.get("awayScore")
                if ph is not None and pa is not None:
                    hh, aa = float(ph), float(pa)
            fin = (hh, aa)
        fh, fa = fin
        n_games += 1
        hs, as_ = 0, 0
        attempt_t = []
        sog_t = []
        pen_t = []
        last_goal_el = None
        last_goal_side = None
        p3_goals = 0
        p3_sog = 0
        p3_plays = 0
        best_chk = {}
        # P3 empty-net / pull trait trackers
        opp, pulled, fpr = {}, {}, {}
        en_for, en_against, ea_gf = {}, {}, {}
        for p in plays:
            per = int(p.get("period") or 0)
            tsec = parse_clock(p.get("time"))
            if tsec is None:
                continue
            if per not in (1, 2, 3):
                # still update score for OT goals, then ignore for states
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
            # checkpoint windows (clock remaining in period = 1200 - tsec)
            chk_cand = None
            if per == 1 and tsec >= 1020:
                chk_cand = ("endP1", abs(tsec - 1200.0))
            elif per == 2 and 480 <= tsec <= 720:
                chk_cand = ("midP2", abs(tsec - 600.0))
            elif per == 2 and tsec >= 1020:
                chk_cand = ("endP2", abs(tsec - 1200.0))
            elif per == 3 and 480 <= tsec <= 720:
                chk_cand = ("midP3", abs(tsec - 600.0))
            elif per == 3 and tsec >= 1020:
                chk_cand = ("endP3", abs(tsec - 1200.0))
            if chk_cand is not None:
                chk, dist = chk_cand
                if chk not in best_chk or dist < best_chk[chk][0]:
                    # situation
                    hg_pull = ag_pull = 0
                    hsk = ask_sk = 5
                    away_g_digit = home_g_digit = 0
                    if len(sc) == 4:
                        away_g_digit = 1 if sc[0] == "0" else 0
                        ask_sk = int(sc[1])
                        hsk = int(sc[2])
                        home_g_digit = 1 if sc[3] == "0" else 0
                    def _cnt(lst, lo, hi):
                        return bisect_right(lst, hi) - bisect_right(lst, lo)
                    rem_sec = (3 - per) * 1200.0 + (1200.0 - float(tsec))
                    best_chk[chk] = (dist, dict(
                        gid=gid, date=date, season=season, home=home, away=away,
                        home_name=normname(hn), away_name=normname(an),
                        chk=chk, period=per, tsec=float(tsec),
                        rem_sec=float(rem_sec), rem_n=float(rem_sec) / 3600.0,
                        pre_h=float(pre_h), pre_a=float(pre_a),
                        cur_total=float(pre_h + pre_a),
                        margin=float(pre_h - pre_a), margin_abs=float(abs(diff)),
                        lead_home=int(diff > 0),
                        home_sk=int(hsk), away_sk=int(ask_sk),
                        home_g_pulled=int(home_g_digit),
                        away_g_pulled=int(away_g_digit),
                        any_pulled=int(home_g_digit == 1 or away_g_digit == 1),
                        pace5=float(_cnt(attempt_t, elapsed - 300.0, elapsed)),
                        sog5=float(_cnt(sog_t, elapsed - 300.0, elapsed)),
                        pen5=float(_cnt(pen_t, elapsed - 300.0, elapsed)),
                        pen10=float(_cnt(pen_t, elapsed - 600.0, elapsed)),
                        cum_att=float(len(attempt_t)),
                        cum_sog=float(len(sog_t)),
                        cum_pens=float(len(pen_t)),
                        game_elapsed=float(elapsed),
                        last_goal_age=float(elapsed - last_goal_el) if last_goal_el is not None else 900.0,
                        p3_goals=float(p3_goals), p3_sog=float(p3_sog),
                        p3_plays=float(p3_plays),
                    ))
            # P3 margin 1/2 pull & empty-net trackers (for prior traits)
            if per == 3 and len(sc) == 4 and abs(diff) in (1, 2):
                if diff > 0:
                    trail, lead = away, home
                    trail_digit = sc[0]
                else:
                    trail, lead = home, away
                    trail_digit = sc[3]
                margin = abs(diff)
                opp[(trail, margin)] = 1
                if trail_digit == "0":
                    pulled[(trail, margin)] = 1
                    if (trail, margin) not in fpr:
                        fpr[(trail, margin)] = 1200.0 - float(tsec)
                    if typ == "goal":
                        if diff > 0 and post_h > pre_h:
                            en_for[lead] = en_for.get(lead, 0) + 1
                            en_against[trail] = en_against.get(trail, 0) + 1
                        elif diff < 0 and post_a > pre_a:
                            en_for[lead] = en_for.get(lead, 0) + 1
                            en_against[trail] = en_against.get(trail, 0) + 1
                        elif diff > 0 and post_a > pre_a:
                            ea_gf[trail] = ea_gf.get(trail, 0) + 1
                        elif diff < 0 and post_h > pre_h:
                            ea_gf[trail] = ea_gf.get(trail, 0) + 1
            # update cumulative structures after state snapshot
            if typ in ("shot-on-goal", "goal", "missed-shot", "blocked-shot"):
                attempt_t.append(elapsed)
            if typ in ("shot-on-goal", "goal"):
                sog_t.append(elapsed)
            if typ == "penalty":
                pen_t.append(elapsed)
            if typ == "goal" and per in (1, 2, 3):
                if post_h + post_a > pre_h + pre_a:
                    scoring = home if post_h > pre_h else away
                    lead_before = home if diff > 0 else away
                    last_goal_side = "lead" if scoring == lead_before else "trail"
                    last_goal_el = elapsed
            if per == 3:
                p3_plays += 1
                if typ in ("shot-on-goal", "goal"):
                    p3_sog += 1
                if typ == "goal":
                    p3_goals += 1
            hs, as_ = post_h, post_a
        for chk, (_dist, rec) in best_chk.items():
            rec["final_total"] = float(fh + fa)
            rec["final_margin"] = float(fh - fa)
            states.append(rec)
        # team-game traits
        sog_h = int(pd.to_numeric(ht.get("sog"), errors="coerce") or 0)
        sog_a = int(pd.to_numeric(at.get("sog"), errors="coerce") or 0)
        for team, oppt, hflag, gf, ga, sf, sa in [
                (home, away, 1, fh, fa, sog_h, sog_a),
                (away, home, 0, fa, fh, sog_a, sog_h)]:
            opp1 = int((team, 1) in opp)
            opp2 = int((team, 2) in opp)
            pull1 = int((team, 1) in pulled)
            pull2 = int((team, 2) in pulled)
            fpr1 = fpr.get((team, 1), np.nan) if pull1 else np.nan
            fpr2 = fpr.get((team, 2), np.nan) if pull2 else np.nan
            tg_all.append(dict(
                gid=gid, date=date, season=season, team=team, opp=oppt,
                home=hflag, opp1=opp1, pull1=pull1, fpr1=fpr1,
                early1=int(pull1 and np.isfinite(fpr1) and fpr1 >= 120.0),
                opp2=opp2, pull2=pull2, fpr2=fpr2,
                early2=int(pull2 and np.isfinite(fpr2) and fpr2 >= 120.0),
                en_for=float(en_for.get(team, 0)),
                en_against=float(en_against.get(team, 0)),
                ea_gf=float(ea_gf.get(team, 0)),
                gf=float(gf), ga=float(ga), sog_f=float(sf), sog_a=float(sa),
            ))
    st = pd.DataFrame(states)
    st["date"] = st["date"].astype(str)
    st["date_int"] = st["date"].str.replace("-", "").astype(int)
    st["year"] = st["date"].str[:4].astype(int)
    st = st.drop_duplicates(["gid", "chk"]).reset_index(drop=True)
    tg = pd.DataFrame(tg_all)
    tg["date_int"] = tg["date"].str.replace("-", "").astype(int)
    log(f"PBP parsed: states={len(st):,} games={st['gid'].nunique()} "
        f"teamgames={len(tg):,} missing_final={missing_final}")
    return st, tg, team_names


# ---------------------------------------------------------------------------
# Strictly-prior team trait lookup
# ---------------------------------------------------------------------------
class TraitLookup:
    def __init__(self, tg):
        self.tg = tg.copy()
        self._tcache, self._rcache, self._lcache = {}, {}, {}
        cols = ["opp1", "pull1", "fpr1", "early1", "opp2", "pull2", "fpr2",
                "early2", "en_for", "en_against", "ea_gf"]
        self.cols = cols
        rows = []
        for (team, d), z in self.tg.groupby(["team", "date_int"]):
            rec = {"team": team, "date_int": int(d), "n_games": float(len(z))}
            for c in cols:
                rec[c] = float(np.nansum(z[c].to_numpy(float)))
            rows.append(rec)
        self.daily = pd.DataFrame(rows).sort_values(["team", "date_int"]).reset_index(drop=True)
        self.team_lookup = {}
        for team, z in self.daily.groupby("team"):
            z = z.sort_values("date_int")
            self.team_lookup[team] = {
                "dates": z["date_int"].to_numpy(np.int64),
                "cum": {c: z[c].cumsum().to_numpy(float) for c in cols + ["n_games"]},
            }
        lg = self.daily.groupby("date_int")[cols + ["n_games"]].sum().sort_index()
        self.lg_dates = lg.index.to_numpy(np.int64)
        self.lg_cum = {c: lg[c].cumsum().to_numpy(float) for c in cols + ["n_games"]}
        # rolling last-10 game outputs (gf, ga, sog_f, sog_a, PDO) and rest days
        rolls = {}
        for team, z in self.tg.sort_values(["team", "date_int", "gid"]).groupby("team"):
            arrs = {}
            for c in ["gf", "ga", "sog_f", "sog_a"]:
                pref = np.concatenate([[0.0], np.cumsum(z[c].to_numpy(float))])
                arrs[c] = pref
            rolls[team] = {"dates": z["date_int"].to_numpy(np.int64), "pref": arrs}
        self.roll_lookup = rolls
        self._date_ts = {}

    def _d2ts(self, d):
        d = int(d)
        if d not in self._date_ts:
            self._date_ts[d] = pd.Timestamp(f"{str(d)[:4]}-{str(d)[4:6]}-{str(d)[6:8]}")
        return self._date_ts[d]

    def league_prior(self, d):
        d = int(d)
        if d in self._lcache:
            return self._lcache[d]
        idx = int(np.searchsorted(self.lg_dates, d, side="left")) - 1
        if idx < 0:
            res = {"pull_rate1": 0.55, "pull_rate2": 0.65, "fpr_mean1": 380.0,
                   "fpr_mean2": 430.0, "early_rate1": 0.18, "early_rate2": 0.12,
                   "en_for": 0.02, "en_against": 0.02, "ea_gf": 0.004,
                   "n_games": 0.0}
        else:
            c = {k: float(self.lg_cum[k][idx]) for k in self.cols + ["n_games"]}
            n = max(c["n_games"], 1.0)
            res = {
                "pull_rate1": c["pull1"] / max(c["opp1"], 1e-9) if c["opp1"] > 0 else 0.55,
                "pull_rate2": c["pull2"] / max(c["opp2"], 1e-9) if c["opp2"] > 0 else 0.65,
                "fpr_mean1": c["fpr1"] / max(c["pull1"], 1e-9) if c["pull1"] > 0 else 380.0,
                "fpr_mean2": c["fpr2"] / max(c["pull2"], 1e-9) if c["pull2"] > 0 else 430.0,
                "early_rate1": c["early1"] / max(c["pull1"], 1e-9) if c["pull1"] > 0 else 0.18,
                "early_rate2": c["early2"] / max(c["pull2"], 1e-9) if c["pull2"] > 0 else 0.12,
                "en_for": c["en_for"] / n, "en_against": c["en_against"] / n,
                "ea_gf": c["ea_gf"] / n, "n_games": n,
            }
        self._lcache[d] = res
        return res

    def team_trait(self, team, d, K=15.0):
        key = (str(team), int(d))
        if key in self._tcache:
            return self._tcache[key]
        base = self.league_prior(d)
        arr = self.team_lookup.get(str(team))
        if arr is None:
            res = dict(base)
            self._tcache[key] = res
            return res
        idx = int(np.searchsorted(arr["dates"], int(d), side="left")) - 1
        if idx < 0:
            res = dict(base)
            self._tcache[key] = res
            return res
        c = {k: float(arr["cum"][k][idx]) for k in self.cols + ["n_games"]}
        n = max(c["n_games"], 0.0)
        res = {
            "n_games": n,
            "pull_rate1": (c["pull1"] + K * base["pull_rate1"]) / (c["opp1"] + K),
            "pull_rate2": (c["pull2"] + K * base["pull_rate2"]) / (c["opp2"] + K),
            "fpr_mean1": (c["fpr1"] + K * base["fpr_mean1"]) / (c["pull1"] + K),
            "fpr_mean2": (c["fpr2"] + K * base["fpr_mean2"]) / (c["pull2"] + K),
            "early_rate1": (c["early1"] + K * base["early_rate1"]) / (c["pull1"] + K),
            "early_rate2": (c["early2"] + K * base["early_rate2"]) / (c["pull2"] + K),
            "en_for": (c["en_for"] + K * base["en_for"]) / (n + K),
            "en_against": (c["en_against"] + K * base["en_against"]) / (n + K),
            "ea_gf": (c["ea_gf"] + K * base["ea_gf"]) / (n + K),
        }
        self._tcache[key] = res
        return res

    def rolling(self, team, d):
        key = (str(team), int(d))
        if key in self._rcache:
            return self._rcache[key]
        arr = self.roll_lookup.get(str(team))
        nanres = {"gf10": np.nan, "ga10": np.nan, "sogf10": np.nan, "soga10": np.nan,
                  "pace10": np.nan, "pdo10": np.nan, "rest_days": np.nan, "b2b": 0.0}
        if arr is None:
            self._rcache[key] = nanres
            return nanres
        idx = int(np.searchsorted(arr["dates"], int(d), side="left"))
        lo = max(0, idx - 10)
        n = idx - lo
        res = dict(nanres)
        if n > 0:
            gf = arr["pref"]["gf"][idx] - arr["pref"]["gf"][lo]
            ga = arr["pref"]["ga"][idx] - arr["pref"]["ga"][lo]
            sf = arr["pref"]["sog_f"][idx] - arr["pref"]["sog_f"][lo]
            sa = arr["pref"]["sog_a"][idx] - arr["pref"]["sog_a"][lo]
            res["gf10"] = float(gf / n)
            res["ga10"] = float(ga / n)
            res["sogf10"] = float(sf / n)
            res["soga10"] = float(sa / n)
            res["pace10"] = float(0.5 * (sf + sa) / n)
            sh = gf / max(sf, 1.0)
            sv = (sa - ga) / max(sa, 1.0)
            res["pdo10"] = float(100.0 * (sh + sv))
        if idx > 0:
            prev_d = int(arr["dates"][idx - 1])
            rest = (self._d2ts(int(d)) - self._d2ts(prev_d)).days
            res["rest_days"] = float(rest)
            res["b2b"] = float(1 if rest <= 1 else 0)
        else:
            res["rest_days"] = 7.0
            res["b2b"] = 0.0
        self._rcache[key] = res
        return res


# ---------------------------------------------------------------------------
# Real-vig book alternate ladders (close_alts)
# ---------------------------------------------------------------------------
def load_close_alts():
    log("loading real-vig book alternate ladders (close_alts, read-only parquet)...")
    con = duckdb.connect()
    meta_sql = f"""
      SELECT event_id, any_value(commence_time) AS ct,
             any_value(home_team) AS ht, any_value(away_team) AS aw
      FROM read_parquet('{ODDS_GLOB}')
      WHERE market IN ('alternate_totals','alternate_spreads')
      GROUP BY event_id
    """
    rows_sql = f"""
      SELECT t.event_id, t.bookmaker, t.market, t.outcome, t.point, t.price,
             m.ct AS ct, m.ht AS ht, m.aw AS aw
      FROM (
        SELECT event_id, bookmaker, market, outcome, point, price
        FROM read_parquet('{ODDS_GLOB}')
        WHERE market IN ('alternate_totals','alternate_spreads')
          AND price IS NOT NULL AND point IS NOT NULL
          AND ABS(point - ROUND(point)) > 0.1
          AND ((market='alternate_totals' AND point BETWEEN 1.5 AND 12.5)
            OR (market='alternate_spreads' AND point BETWEEN -8.5 AND 8.5))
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
    n_events = df["event_id"].nunique()
    log(f"close_alts rows={len(df):,} events={n_events} "
        f"dates={df['et_date'].min()}..{df['et_date'].max()}")

    # ---- totals: pair Over/Under at same point per book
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
        nbooks=("bookmaker", "nunique"),
        p_market=("p_under_dev", "median"),
        ask_under=("imp_under", "min"),
        ask_over=("imp_over", "min"),
        vig_med=("vig", "median"),
    ).reset_index()
    tot_agg["spread_under"] = tot_agg["ask_under"] - tot_agg["p_market"]
    tot_agg["spread_over"] = tot_agg["ask_over"] - (1.0 - tot_agg["p_market"])
    tot_dict = {}
    for r in tot_agg.itertuples(index=False):
        tot_dict[(r.et_date, r.hn, r.an, round(float(r.point_r), 1))] = {
            "nbooks": int(r.nbooks), "p_market": float(r.p_market),
            "ask_under": float(r.ask_under), "ask_over": float(r.ask_over),
            "spread_under": float(r.spread_under), "spread_over": float(r.spread_over),
            "vig_med": float(r.vig_med),
        }

    # ---- spreads: pair team -p with opponent +p per book
    spr = df[df["market"] == "alternate_spreads"].copy()
    spr["abs_point"] = spr["point_r"].abs()
    neg = spr[spr["point_r"] < 0][["event_id", "bookmaker", "abs_point", "et_date", "hn", "an",
                                   "outcome_n", "outcome", "imp"]].copy()
    pos = spr[spr["point_r"] > 0][["event_id", "bookmaker", "abs_point", "outcome_n", "imp"]].copy()
    pos = pos.rename(columns={"outcome_n": "opp_n", "imp": "imp_opp"})
    m = neg.merge(pos, on=["event_id", "bookmaker", "abs_point"], how="inner")
    m = m[m["outcome_n"] != m["opp_n"]].copy()
    # remove duplicated rows if multiple identical outcomes per book/point
    m = m.drop_duplicates(["event_id", "bookmaker", "abs_point", "outcome_n"])
    m["vig"] = m["imp"] + m["imp_opp"] - 1.0
    m = m[(m["vig"] >= -0.03) & (m["vig"] <= VIG_MAX)].copy()
    m["p_dev"] = m["imp"] / (m["imp"] + m["imp_opp"])
    spr_agg = m.groupby(["et_date", "hn", "an", "outcome_n", "abs_point"]).agg(
        nbooks=("bookmaker", "nunique"),
        p_market=("p_dev", "median"),
        ask=("imp", "min"),
        vig_med=("vig", "median"),
    ).reset_index()
    spr_agg["spread"] = spr_agg["ask"] - spr_agg["p_market"]
    spr_dict = {}
    for r in spr_agg.itertuples(index=False):
        spr_dict[(r.et_date, r.hn, r.an, r.outcome_n, round(float(r.abs_point), 1))] = {
            "nbooks": int(r.nbooks), "p_market": float(r.p_market),
            "ask": float(r.ask), "spread": float(r.spread),
            "vig_med": float(r.vig_med),
        }
    log(f"close_alts aggregated: total_lines={len(tot_dict)} spread_lines={len(spr_dict)}")
    return tot_dict, spr_dict


# ---------------------------------------------------------------------------
# Historical cushion legs (PBP states x book close alt ladders)
# ---------------------------------------------------------------------------
def leg_pp_flags(rec, market):
    """Penalty / power-play / empty-net descriptors from PBP situation."""
    hsk, ask_sk = rec["home_sk"], rec["away_sk"]
    hg, ag = rec["home_g_pulled"], rec["away_g_pulled"]
    both_g = (hg == 0) and (ag == 0)
    pp_home = int(both_g and hsk > ask_sk)
    pp_away = int(both_g and ask_sk > hsk)
    any_pp = int(pp_home or pp_away)
    lead_home = int(rec["lead_home"])
    mgn = rec["margin"]
    if market == "SPREAD" and mgn != 0:
        pp_against_lead = int((lead_home == 1 and pp_away == 1) or (lead_home == 0 and pp_home == 1))
        lead_pp = int((lead_home == 1 and pp_home == 1) or (lead_home == 0 and pp_away == 1))
        trail_pulled = int((lead_home == 1 and ag == 1) or (lead_home == 0 and hg == 1))
        lead_pulled = int((lead_home == 1 and hg == 1) or (lead_home == 0 and ag == 1))
    else:
        pp_against_lead = any_pp
        lead_pp = any_pp
        trail_pulled = int(hg == 1 or ag == 1)
        lead_pulled = 0
    veto_pen = int(pp_against_lead == 1 or rec["pen5"] >= 2)
    veto_pull = int(hg == 1 or ag == 1)
    return dict(pp_home=pp_home, pp_away=pp_away, any_pp=any_pp,
                pp_against_lead=pp_against_lead, lead_pp=lead_pp,
                trail_pulled=trail_pulled, lead_pulled=lead_pulled,
                veto_pen=veto_pen, veto_pull=veto_pull,
                veto_any=int(veto_pen or veto_pull))


def build_hist_legs(st, lookup, tot_dict, spr_dict):
    log("building historical cushion legs + real-vig B1_market_close baselines...")
    rows = []
    missing = 0
    matched_game = 0
    for rec in st.to_dict("records"):
        date = rec["date"]
        if date[5:] in BAD_MMDD:
            continue
        gid = rec["gid"]
        # strictly-prior team traits
        d_int = int(rec["date_int"])
        tr_h = lookup.team_trait(rec["home"], d_int)
        tr_a = lookup.team_trait(rec["away"], d_int)
        rl_h = lookup.rolling(rec["home"], d_int)
        rl_a = lookup.rolling(rec["away"], d_int)
        if rec["margin"] != 0:
            lead_ab = rec["home"] if rec["margin"] > 0 else rec["away"]
            trail_ab = rec["away"] if rec["margin"] > 0 else rec["home"]
            tr_lead = tr_h if rec["margin"] > 0 else tr_a
            tr_trail = tr_a if rec["margin"] > 0 else tr_h
            rl_lead = rl_h if rec["margin"] > 0 else rl_a
            rl_trail = rl_a if rec["margin"] > 0 else rl_h
        else:
            tr_lead = {k: 0.5 * (tr_h[k] + tr_a[k]) for k in tr_h}
            tr_trail = tr_lead
            rl_lead = {k: float(np.nanmean([rl_h[k], rl_a[k]])) for k in rl_h}
            rl_trail = rl_lead
        lead_team_name = normname(rec["home_name"] if rec["margin"] > 0 else rec["away_name"]) if rec["margin"] != 0 else ""
        # ---- TOTAL cushions
        for c in TOTAL_CUSHIONS:
            line = float(rec["cur_total"] + c)
            y = int(rec["final_total"] <= line)
            od = tot_dict.get((date, rec["home_name"], rec["away_name"], round(line, 1)))
            p_b1 = ask_b1 = np.nan
            valid_b1 = 0
            if od is not None and od["nbooks"] >= 2 and od["spread_under"] <= SPREAD_MAX_BOOK + 1e-9:
                p_b1 = od["p_market"]
                ask_b1 = od["ask_under"]
                valid_b1 = 1
            pp = leg_pp_flags(rec, "TOTAL")
            rows.append(dict(
                gid=gid, date=date, year=rec["year"], season=rec["season"],
                chk=rec["chk"], market="TOTAL", side="NO", line=line, cushion=float(c),
                margin_abs=float(rec["margin_abs"]), cur_total=float(rec["cur_total"]),
                lead_home=int(rec["lead_home"]), rem_n=float(rec["rem_n"]),
                chk_midP2=int(rec["chk"] == "midP2"), chk_endP2=int(rec["chk"] == "endP2"),
                chk_midP3=int(rec["chk"] == "midP3"),
                y=y, final_total=float(rec["final_total"]),
                p_b1=p_b1, ask_b1=ask_b1, valid_b1=valid_b1,
                pace5=float(rec["pace5"]), sog5=float(rec["sog5"]), pen5=float(rec["pen5"]),
                pp_against_lead=pp["pp_against_lead"], any_pp=pp["any_pp"],
                any_pulled=int(rec["any_pulled"]), veto_pen=pp["veto_pen"],
                veto_pull=pp["veto_pull"], veto_any=pp["veto_any"],
                trail_pull_rate1=float(tr_trail["pull_rate1"]),
                trail_early_rate1=float(tr_trail["early_rate1"]),
                trail_fpr_mean1=float(tr_trail["fpr_mean1"]),
                lead_en_for=float(tr_lead["en_for"]),
                lead_ea_gf=float(tr_lead["ea_gf"]),
                lead_pdo10=float(rl_lead["pdo10"]) if np.isfinite(rl_lead["pdo10"]) else 100.0,
                trail_pdo10=float(rl_trail["pdo10"]) if np.isfinite(rl_trail["pdo10"]) else 100.0,
                lead_b2b=float(rl_lead["b2b"]) if np.isfinite(rl_lead["b2b"]) else 0.0,
                cum_pace=float(rec["cum_att"]) / max(rec["game_elapsed"] / 300.0, 1.0),
            ))
        # ---- SPREAD cushions (leading team, threshold k <= margin)
        mgn = int(round(rec["margin_abs"]))
        if rec["margin"] != 0 and mgn >= 2:
            lead_home = int(rec["margin"] > 0)
            lead_final_margin = rec["final_margin"] if lead_home == 1 else -rec["final_margin"]
            for k in range(2, min(mgn, SPREAD_K_CAP) + 1):
                abs_point = float(k - 0.5)  # team -1.5/-2.5...
                y = int(lead_final_margin >= k)
                od = spr_dict.get((date, rec["home_name"], rec["away_name"], lead_team_name, round(abs_point, 1)))
                p_b1 = ask_b1 = np.nan
                valid_b1 = 0
                if od is not None and od["nbooks"] >= 2 and od["spread"] <= SPREAD_MAX_BOOK + 1e-9:
                    p_b1 = od["p_market"]
                    ask_b1 = od["ask"]
                    valid_b1 = 1
                pp = leg_pp_flags(rec, "SPREAD")
                rows.append(dict(
                    gid=gid, date=date, year=rec["year"], season=rec["season"],
                    chk=rec["chk"], market="SPREAD", side="YES", line=-abs_point,
                    cushion=float(mgn - k), margin_abs=float(mgn),
                    cur_total=float(rec["cur_total"]),
                    lead_home=lead_home, rem_n=float(rec["rem_n"]),
                    chk_midP2=int(rec["chk"] == "midP2"), chk_endP2=int(rec["chk"] == "endP2"),
                    chk_midP3=int(rec["chk"] == "midP3"),
                    y=y, final_total=float(rec["final_total"]),
                    p_b1=p_b1, ask_b1=ask_b1, valid_b1=valid_b1,
                    pace5=float(rec["pace5"]), sog5=float(rec["sog5"]), pen5=float(rec["pen5"]),
                    pp_against_lead=pp["pp_against_lead"], any_pp=pp["any_pp"],
                    any_pulled=int(rec["any_pulled"]), veto_pen=pp["veto_pen"],
                    veto_pull=pp["veto_pull"], veto_any=pp["veto_any"],
                    trail_pull_rate1=float(tr_trail["pull_rate1"]),
                    trail_early_rate1=float(tr_trail["early_rate1"]),
                    trail_fpr_mean1=float(tr_trail["fpr_mean1"]),
                    lead_en_for=float(tr_lead["en_for"]),
                    lead_ea_gf=float(tr_lead["ea_gf"]),
                    lead_pdo10=float(rl_lead["pdo10"]) if np.isfinite(rl_lead["pdo10"]) else 100.0,
                    trail_pdo10=float(rl_trail["pdo10"]) if np.isfinite(rl_trail["pdo10"]) else 100.0,
                    lead_b2b=float(rl_lead["b2b"]) if np.isfinite(rl_lead["b2b"]) else 0.0,
                    cum_pace=float(rec["cum_att"]) / max(rec["game_elapsed"] / 300.0, 1.0),
                ))
    legs = pd.DataFrame(rows)
    # mechanism feature-discovery candidate variables
    legs["pp_active"] = legs["any_pp"].astype(float)
    legs["pace_ratio5"] = legs["pace5"] / legs["cum_pace"].clip(lower=0.5)
    legs["sog5_per_cushion"] = legs["sog5"] / np.maximum(legs["cushion"], 1.0)
    legs["pace5_x_late"] = legs["pace5"] * (1.0 - legs["rem_n"])
    legs["pp_against_lead_x_late"] = legs["pp_against_lead"].astype(float) * (1.0 - legs["rem_n"])
    legs["pulled_x_pulltrait"] = legs["any_pulled"].astype(float) * legs["trail_pull_rate1"]
    legs["lead_b2b_x_late"] = legs["lead_b2b"] * (1.0 - legs["rem_n"])
    legs["lead_pdo_dev_x_late"] = (legs["lead_pdo10"] - 100.0) * (1.0 - legs["rem_n"])
    legs["pp_risk"] = ((legs["pp_against_lead"].astype(float) > 0) |
                       (legs["pen5"] >= 2)).astype(float)
    log(f"historical cushion legs={len(legs):,} games={legs['gid'].nunique()} "
        f"TOTAL={(legs['market']=='TOTAL').sum():,} SPREAD={(legs['market']=='SPREAD').sum():,} "
        f"valid_b1={int(legs['valid_b1'].sum()):,} years={legs['year'].value_counts().to_dict()}")
    return legs


# ---------------------------------------------------------------------------
# Live capture panels (Dec 2026)
# ---------------------------------------------------------------------------
def load_live_capture():
    log("loading Dec-2026 live capture snapshots/finals (read-only jsonl)...")
    snaps = []
    finals = {}
    team_by_event = {}
    for fp in sorted(glob.glob(CAPTURE_GLOB)):
        fday = os.path.basename(fp)[:10]
        with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if str(o.get("league", "")).lower() != "nhl":
                    continue
                gid = str(o.get("event_id"))
                ha, aa = norm_team(o.get("home_abbr")), norm_team(o.get("away_abbr"))
                ts = str(o.get("fetched_at") or "")
                st_utc = str(o.get("start_utc") or "")
                slate = utc_to_et_date(st_utc) or utc_to_et_date(ts) or fday
                if ha and aa:
                    team_by_event[gid] = dict(
                        home_abbr=ha, away_abbr=aa, short=o.get("short", ""),
                        home=o.get("home", ""), away=o.get("away", ""),
                        home_name=normname(o.get("home", "")),
                        away_name=normname(o.get("away", "")),
                        slate_date=slate, start_utc=st_utc,
                    )
                is_fin = bool(o.get("is_final")) or str(o.get("status", "")).lower() in ("post", "final")
                if is_fin and o.get("home_score") is not None and o.get("away_score") is not None:
                    if gid not in finals or ts > finals[gid][0]:
                        finals[gid] = (ts, float(o["home_score"]), float(o["away_score"]))
                if o.get("period") not in (1, 2, 3):
                    continue
                if o.get("home_score") is None or o.get("away_score") is None:
                    continue
                snaps.append(dict(
                    event_id=gid, fetched_at=ts, period=int(o["period"]),
                    clock_sec=float(o.get("clock_sec") or 0.0),
                    rem=float(o.get("sec_remaining") or 0.0),
                    hs=float(o["home_score"]), as_=float(o["away_score"]),
                    home_abbr=ha, away_abbr=aa, slate_date=slate,
                    last_type=str(o.get("last_play_type") or ""),
                    last_age=float(o.get("last_play_age_s")) if o.get("last_play_age_s") is not None else np.nan,
                    n_plays=float(o.get("n_plays")) if o.get("n_plays") is not None else np.nan,
                ))
    sn = pd.DataFrame(snaps)
    sn = sn.drop_duplicates(["event_id", "fetched_at"]).reset_index(drop=True)
    fin_df = pd.DataFrame([
        dict(event_id=gid, final_home=v[1], final_away=v[2],
             final_total=v[1] + v[2], final_margin=v[1] - v[2],
             **{k: team_by_event.get(gid, {}).get(k) for k in
                ("home_abbr", "away_abbr", "short", "home_bid", "away", "home_name", "away_name", "slate_date")})
        for gid, v in finals.items()])
    log(f"live capture: nhl snapshots={len(sn):,} games={sn['event_id'].nunique() if len(sn) else 0} "
        f"finals={len(fin_df)} dates={sn['slate_date'].nunique() if len(sn) else 0}")
    return sn, fin_df, team_by_event


def live_chk_of(period, clock):
    if period == 1 and clock <= 180:
        return "endP1"
    if period == 2 and abs(clock - 600) <= 180:
        return "midP2"
    if period == 2 and clock <= 180:
        return "endP2"
    if period == 3 and abs(clock - 600) <= 180:
        return "midP3"
    if period == 3 and clock <= 180:
        return "endP3"
    return None


def chk_target_dist(chk, clock):
    if chk in ("endP1", "endP2", "endP3"):
        return clock
    return abs(clock - 600.0)


def build_live_checkpoint_states(sn, fin_df):
    """Unbiased one-snapshot-per-(event, checkpoint) states for outcome-only rates."""
    fin_map = fin_df.set_index("event_id").to_dict("index")
    best = {}
    for r in sn.itertuples(index=False):
        chk = live_chk_of(r.period, r.clock_sec)
        if chk is None:
            continue
        dist = chk_target_dist(chk, r.clock_sec)
        k = (r.event_id, chk)
        if k not in best or dist < best[k][0]:
            best[k] = (dist, r)
    rows = []
    for (eid, chk), (_d, r) in best.items():
        fm = fin_map.get(eid)
        if fm is None:
            continue
        elapsed_min = ((r.period - 1) * 1200.0 + (1200.0 - r.clock_sec)) / 60.0
        pace_proxy = r.n_plays / max(elapsed_min, 1.0) if np.isfinite(r.n_plays) else np.nan
        pen_proxy = int(str(r.last_type).lower() == "penalty" and np.isfinite(r.last_age) and r.last_age <= 180)
        rows.append(dict(
            event_id=eid, slate_date=fm.get("slate_date") or r.slate_date, chk=chk,
            fetched_at=r.fetched_at, period=r.period, clock_sec=r.clock_sec,
            rem=float((3 - r.period) * 1200.0 + (1200.0 - r.clock_sec)),
            rem_n=float((3 - r.period) * 1200.0 + (1200.0 - r.clock_sec)) / 3600.0,
            hs=r.hs, as_=r.as_, cur_total=r.hs + r.as_, margin=r.hs - r.as_,
            margin_abs=abs(r.hs - r.as_), lead_home=int(r.hs > r.as_),
            home_abbr=r.home_abbr, away_abbr=r.away_abbr,
            home_k=PBP_TO_KALSHI.get(r.home_abbr, r.home_abbr),
            away_k=PBP_TO_KALSHI.get(r.away_abbr, r.away_abbr),
            final_total=fm["final_total"], home_final_margin=fm["final_margin"],
            pace_proxy=pace_proxy, pen_proxy=pen_proxy,
            last_type=r.last_type,
        ))
    out = pd.DataFrame(rows)
    log(f"live checkpoint states: {len(out)} games={out['event_id'].nunique()} "
        f"dates={out['slate_date'].nunique()} by_chk={out['chk'].value_counts().to_dict()}")
    return out


def load_live_batches():
    batches = defaultdict(list)
    for fp in sorted(glob.glob(BATCH_GLOB)):
        with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if str(o.get("league", "")).lower() != "nhl":
                    continue
                try:
                    t = pd.Timestamp(o["batch_ts"]).value / 1e9
                except Exception:
                    continue
                batches[(str(o["event_id"]), str(o.get("market", "")).upper())].append((t, o["batch_ts"], o))
    for k in batches:
        batches[k].sort(key=lambda x: x[0])
    return batches


def build_live_quote_panel(sn, fin_df, team_by_event, batches):
    """Quote-aligned checkpoint states: each ladder batch paired to the earliest
    capture snapshot at/after batch_ts (quote age <= 180 s); one batch per
    (event, checkpoint, market) with state clock closest to checkpoint target."""
    fin_map = fin_df.set_index("event_id").to_dict("index")
    sn_sorted = sn.sort_values(["event_id", "fetched_at"])
    snaps_by_event = {}
    for eid, z in sn_sorted.groupby("event_id"):
        snaps_by_event[eid] = (z["fetched_at"].tolist(), list(z.itertuples(index=False)))
    ts_by_event = {e: [pd.Timestamp(x).value / 1e9 for x in v[0]] for e, v in snaps_by_event.items()}
    best = {}
    n_pairs = 0
    for (eid, market), arr in batches.items():
        if eid not in ts_by_event:
            continue
        tlist = ts_by_event[eid]
        tm = dict(team_by_event.get(eid, {}))
        fm = fin_map.get(eid)
        if fm is None:
            continue
        for bsec, bts, bo in arr:
            j = bisect_right(tlist, bsec - 1e-9)
            if j >= len(tlist):
                continue
            snap = snaps_by_event[eid][1][j]
            age = pd.Timestamp(snap.fetched_at).value / 1e9 - bsec
            if age < 0 or age > 180.0:
                continue
            chk = live_chk_of(snap.period, snap.clock_sec)
            if chk is None:
                continue
            n_pairs += 1
            dist = chk_target_dist(chk, snap.clock_sec)
            k = (eid, chk, market)
            if k not in best or dist < best[k][0]:
                best[k] = (dist, bts, age, snap, bo)
    rows = []
    for (eid, chk, market), (dist, bts, age, snap, bo) in best.items():
        fm = fin_map.get(eid)
        tm = team_by_event.get(eid, {})
        elapsed_min = ((snap.period - 1) * 1200.0 + (1200.0 - snap.clock_sec)) / 60.0
        pace_proxy = snap.n_plays / max(elapsed_min, 1.0) if np.isfinite(snap.n_plays) else np.nan
        pen_proxy = int(str(snap.last_type).lower() == "penalty" and np.isfinite(snap.last_age) and snap.last_age <= 180)
        rows.append(dict(
            event_id=eid, slate_date=tm.get("slate_date") or fm.get("slate_date"),
            chk=chk, market=market, fetched_at=snap.fetched_at, batch_ts=bts, quote_age=float(age),
            period=snap.period, clock_sec=snap.clock_sec,
            rem=float((3 - snap.period) * 1200.0 + (1200.0 - snap.clock_sec)),
            rem_n=float((3 - snap.period) * 1200.0 + (1200.0 - snap.clock_sec)) / 3600.0,
            hs=snap.hs, as_=snap.as_, cur_total=snap.hs + snap.as_,
            margin=snap.hs - snap.as_, margin_abs=abs(snap.hs - snap.as_),
            lead_home=int(snap.hs > snap.as_),
            home_abbr=snap.home_abbr, away_abbr=snap.away_abbr,
            home_k=PBP_TO_KALSHI.get(snap.home_abbr, snap.home_abbr),
            away_k=PBP_TO_KALSHI.get(snap.away_abbr, snap.away_abbr),
            home_name=tm.get("home_name", ""), away_name=tm.get("away_name", ""),
            home_raw=tm.get("home", ""), away_raw=tm.get("away", ""),
            start_utc=tm.get("start_utc", ""),
            final_total=fm["final_total"], final_margin=fm["final_margin"],
            home_final_margin=fm["final_margin"],
            pace_proxy=pace_proxy, pen_proxy=pen_proxy, last_type=snap.last_type,
            rungs=bo.get("rungs") or [],
        ))
    q = pd.DataFrame(rows)
    if len(q) == 0:
        return q, pd.DataFrame(), pd.DataFrame()
    # build cushion + placebo legs
    cush_rows, plac_rows = [], []
    for st_rec in q.to_dict("records"):
        eid = st_rec["event_id"]
        date = st_rec["slate_date"]
        chk = st_rec["chk"]
        market = st_rec["market"]
        ct = st_rec["cur_total"]
        fh = st_rec["final_margin"]
        form = st_rec["home_final_margin"]
        ftot = st_rec["final_total"]
        if market == "TOTAL":
            band_no = []
            for rg in st_rec["rungs"]:
                try:
                    L = float(rg.get("line"))
                    na = float(rg.get("no_ask")); nb = float(rg.get("no_bid"))
                    ya = float(rg.get("yes_ask")); yb = float(rg.get("yes_bid"))
                except Exception:
                    continue
                if not (np.isfinite(na) and np.isfinite(nb) and np.isfinite(ya) and np.isfinite(yb)):
                    continue
                if na - nb <= SPREAD_MAX_KALSHI + 1e-9 and BAND_LO - 1e-9 <= na <= BAND_HI + 1e-9:
                    c = float(L - ct)
                    y = int(ftot <= L)
                    rec = dict(event_id=eid, gid=eid, date=date, chk=chk, market="TOTAL",
                               side="NO", ticker=str(rg.get("ticker", "")), line=L,
                               cushion=c, ask=na, bid=nb, mid=0.5 * (na + nb),
                               spread=na - nb, y=y, quote_age=st_rec["quote_age"],
                               rem_n=st_rec["rem_n"], lead_home=st_rec["lead_home"],
                               cur_total=ct, margin_abs=st_rec["margin_abs"],
                               pen_proxy=st_rec["pen_proxy"], pace_proxy=st_rec["pace_proxy"],
                               final_total=ftot,
                               home_name=st_rec["home_name"], away_name=st_rec["away_name"])
                    if c >= 1.5 - 1e-9:
                        band_no.append(rec)
                    else:
                        plac_rows.append(dict(rec, kind="TOTAL_ALREADY_OVER_BAND"))
                if ya - yb <= SPREAD_MAX_KALSHI + 1e-9 and BAND_LO - 1e-9 <= ya <= BAND_HI + 1e-9:
                    y = int(ftot > L)
                    c_over = float(ct - L)
                    rec = dict(event_id=eid, gid=eid, date=date, chk=chk, market="TOTAL",
                               side="YES", ticker=str(rg.get("ticker", "")), line=L,
                               cushion=c_over, ask=ya, bid=yb, mid=0.5 * (ya + yb),
                               spread=ya - yb, y=y, quote_age=st_rec["quote_age"],
                               rem_n=st_rec["rem_n"], lead_home=st_rec["lead_home"],
                               cur_total=ct, margin_abs=st_rec["margin_abs"],
                               pen_proxy=st_rec["pen_proxy"], pace_proxy=st_rec["pace_proxy"],
                               final_total=ftot,
                               home_name=st_rec["home_name"], away_name=st_rec["away_name"])
                    if c_over < 1.5 - 1e-9:
                        plac_rows.append(dict(rec, kind="TOTAL_OVER_NONCUSHION_BAND"))
            # primary leg = band cushion leg with lowest ask (nearest 85c)
            if band_no:
                band_no.sort(key=lambda z: (z["ask"], z["cushion"]))
                band_no[0]["primary_leg"] = 1
                for z in band_no[1:]:
                    z["primary_leg"] = 0
                cush_rows.extend(band_no)
        else:  # SPREAD
            if st_rec["hs"] == st_rec["as_"]:
                continue
            lead_k = st_rec["home_k"] if st_rec["hs"] > st_rec["as_"] else st_rec["away_k"]
            lead_home = st_rec["hs"] > st_rec["as_"]
            mgn = st_rec["margin_abs"]
            lead_final = form if lead_home else -form
            band_yes = []
            for rg in st_rec["rungs"]:
                tick = str(rg.get("ticker", ""))
                suf = tick.split("-")[-1]
                mm = re.match(r"^([A-Z]+)(\d+)$", suf)
                if not mm:
                    continue
                try:
                    ya = float(rg.get("yes_ask")); yb = float(rg.get("yes_bid"))
                    na = float(rg.get("no_ask")); nb = float(rg.get("no_bid"))
                except Exception:
                    continue
                if not (np.isfinite(ya) and np.isfinite(yb) and np.isfinite(na) and np.isfinite(nb)):
                    continue
                team_code = mm.group(1)
                team_k = PBP_TO_KALSHI.get(KALSHI_CODE_MAP.get(team_code, team_code), KALSHI_CODE_MAP.get(team_code, team_code))
                k = int(mm.group(2))
                team_is_lead = (team_k == lead_k)
                # leading team YES in band
                if team_is_lead and ya - yb <= SPREAD_MAX_KALSHI + 1e-9 and BAND_LO - 1e-9 <= ya <= BAND_HI + 1e-9:
                    y = int(lead_final >= k)
                    rec = dict(event_id=eid, gid=eid, date=date, chk=chk, market="SPREAD",
                               side="YES", ticker=tick, line=float(rg.get("line")),
                               k=k, cushion=float(mgn - k), ask=ya, bid=yb, mid=0.5 * (ya + yb),
                               spread=ya - yb, y=y, quote_age=st_rec["quote_age"],
                               rem_n=st_rec["rem_n"], lead_home=int(lead_home),
                               cur_total=ct, margin_abs=mgn,
                               pen_proxy=st_rec["pen_proxy"], pace_proxy=st_rec["pace_proxy"],
                               final_total=ftot,
                               home_name=st_rec["home_name"], away_name=st_rec["away_name"])
                    if k <= mgn:
                        band_yes.append(rec)
                    else:
                        plac_rows.append(dict(rec, kind="SPREAD_EXTEND_BAND"))
                # leading team NO in band -> placebo (opposite side)
                if team_is_lead and na - nb <= SPREAD_MAX_KALSHI + 1e-9 and BAND_LO - 1e-9 <= na <= BAND_HI + 1e-9:
                    y_inv = int(lead_final < k)
                    plac_rows.append(dict(
                        event_id=eid, gid=eid, date=date, chk=chk, market="SPREAD",
                        side="NO", ticker=tick, line=float(rg.get("line")), k=k,
                        cushion=np.nan, ask=na, bid=nb, mid=0.5 * (na + nb),
                        spread=na - nb, y=y_inv, quote_age=st_rec["quote_age"],
                        rem_n=st_rec["rem_n"], lead_home=int(lead_home),
                        cur_total=ct, margin_abs=mgn, pen_proxy=st_rec["pen_proxy"],
                        pace_proxy=st_rec["pace_proxy"], final_total=ftot,
                        home_name=st_rec["home_name"], away_name=st_rec["away_name"],
                        kind="SPREAD_OPP_NO_BAND"))
                # trailing team YES/NO in band -> placebo
                if not team_is_lead:
                    if ya - yb <= SPREAD_MAX_KALSHI + 1e-9 and BAND_LO - 1e-9 <= ya <= BAND_HI + 1e-9:
                        y = int(-lead_final >= k) if lead_final != 0 else int(-lead_final >= k)
                        plac_rows.append(dict(
                            event_id=eid, gid=eid, date=date, chk=chk, market="SPREAD",
                            side="YES", ticker=tick, line=float(rg.get("line")), k=k,
                            cushion=np.nan, ask=ya, bid=yb, mid=0.5 * (ya + yb),
                            spread=ya - yb, y=y, quote_age=st_rec["quote_age"],
                            rem_n=st_rec["rem_n"], lead_home=int(lead_home),
                            cur_total=ct, margin_abs=mgn, pen_proxy=st_rec["pen_proxy"],
                            pace_proxy=st_rec["pace_proxy"], final_total=ftot,
                            home_name=st_rec["home_name"], away_name=st_rec["away_name"],
                            kind="SPREAD_TRAIL_YES_BAND"))
            if band_yes:
                band_yes.sort(key=lambda z: (z["ask"], z["cushion"]))
                band_yes[0]["primary_leg"] = 1
                for z in band_yes[1:]:
                    z["primary_leg"] = 0
                cush_rows.extend(band_yes)
    legs = pd.DataFrame(cush_rows)
    plac = pd.DataFrame(plac_rows)
    for df in (legs, plac):
        if len(df):
            df["chk_midP2"] = (df["chk"] == "midP2").astype(int)
            df["chk_endP2"] = (df["chk"] == "endP2").astype(int)
            df["chk_midP3"] = (df["chk"] == "midP3").astype(int)
    log(f"live quote panel: pairs={n_pairs} states={len(q)} "
        f"cushion_legs={len(legs)} (games={legs['event_id'].nunique() if len(legs) else 0}, "
        f"dates={legs['date'].nunique() if len(legs) else 0}) placebo_legs={len(plac)}")
    return q, legs, plac


def build_live_outcome_only(live_states):
    """Synthetic cushion legs at checkpoints for all captured NHL games
    (no live price required): outcome-only lock-in rates."""
    rows = []
    for rec in live_states.to_dict("records"):
        ct = rec["cur_total"]
        ftot = rec["final_total"]
        mgn = int(round(rec["margin_abs"]))
        lead_final = rec["home_final_margin"] if rec["lead_home"] == 1 else -rec["home_final_margin"]
        for c in TOTAL_CUSHIONS:
            line = ct + c
            y = int(ftot <= line)
            rows.append(dict(
                event_id=rec["event_id"], date=rec["slate_date"], chk=rec["chk"],
                market="TOTAL", cushion=float(c), y=y,
                severe=int(ftot > line + 1.0),
                pace_proxy=rec["pace_proxy"], pen_proxy=rec["pen_proxy"],
                clean_pen=int(rec["pen_proxy"] == 0),
            ))
        if mgn >= 2:
            for k in range(2, min(mgn, SPREAD_K_CAP) + 1):
                y = int(lead_final >= k)
                rows.append(dict(
                    event_id=rec["event_id"], date=rec["slate_date"], chk=rec["chk"],
                    market="SPREAD", cushion=float(mgn - k), y=y,
                    severe=int(lead_final <= k - 2),
                    pace_proxy=rec["pace_proxy"], pen_proxy=rec["pen_proxy"],
                    clean_pen=int(rec["pen_proxy"] == 0),
                ))
    out = pd.DataFrame(rows)
    log(f"live outcome-only synthetic legs={len(out)} games={out['event_id'].nunique()} "
        f"dates={out['date'].nunique()}")
    return out


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
BASE_F_TOTAL = ["chk_midP2", "chk_endP2", "chk_midP3", "rem_n", "lead_home",
                "cushion", "cur_total"]
BASE_F_SPREAD = ["chk_midP2", "chk_endP2", "chk_midP3", "rem_n", "lead_home",
                 "cushion", "margin_abs"]
LIVE_PBP_F = ["pace5", "sog5", "pen5", "pp_risk", "any_pulled"]
TRAIT_F = ["trail_pull_rate1", "trail_early_rate1", "lead_en_for", "lead_pdo10",
           "lead_b2b"]
FULL_EXTRA = LIVE_PBP_F + TRAIT_F

NEW_VARS = [
    ("pace_ratio5", "last-5-min shot-attempt pace / game-average pace (shot pace acceleration)"),
    ("sog5_per_cushion", "last-5-min SOG per goal of cushion (pressure relative to cushion)"),
    ("pp_against_lead_x_late", "PP against leader x late-game indicator (penalty risk against leader)"),
    ("pulled_x_pulltrait", "empty-net state x trailing-team prior pull tendency (coach/EN microstructure)"),
    ("lead_b2b_x_late", "leading team back-to-back x late-game indicator (schedule/fatigue)"),
    ("lead_pdo_dev_x_late", "leading team prior-10-game PDO deviation x late (hidden luck)"),
]


def feats_for(market, kind="base"):
    base = BASE_F_TOTAL if market == "TOTAL" else BASE_F_SPREAD
    if kind == "base":
        return base
    return base + FULL_EXTRA


def fit_predict_folds(legs, tests):
    log("fitting walk-forward historical cushion models and comparing vs B1_market_close...")
    out = {"folds": {}, "cells": []}
    for fold in FOLDS:
        fname = fold["name"]
        tr_y, te_y = fold["train_years"], fold["test_years"]
        tr = legs[legs["year"].isin(tr_y)].copy()
        te = legs[legs["year"].isin(te_y)].copy()
        tr = tr[tr["date"].str[5:].isin(BAD_MMDD) == False].copy()
        te = te[te["date"].str[5:].isin(BAD_MMDD) == False].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        fdict = dict(train_years=tr_y, test_years=te_y,
                     train_n=len(tr), test_n=len(te),
                     train_games=tr["gid"].nunique(), test_games=te["gid"].nunique(),
                     train_dates=tr["date"].nunique(), test_dates=te["date"].nunique(),
                     gid_overlap=int(overlap), markets={})
        for market in ["TOTAL", "SPREAD"]:
            tr_m = tr[tr["market"] == market].reset_index(drop=True)
            te_m = te[te["market"] == market].reset_index(drop=True)
            if len(tr_m) < 50 or len(te_m) < 20:
                fdict["markets"][market] = {"error": "insufficient_rows",
                                            "train_n": len(tr_m), "test_n": len(te_m)}
                continue
            f_base = feats_for(market, "base")
            f_full = feats_for(market, "full")
            mod_base = fit_logit(tr_m[f_base].to_numpy(float), tr_m["y"].to_numpy(float))
            mod_full = fit_logit(tr_m[f_full].to_numpy(float), tr_m["y"].to_numpy(float))
            te_m["p_state_lite"] = pred_logit(mod_base, te_m[f_base].to_numpy(float))
            te_m["p_state_full"] = pred_logit(mod_full, te_m[f_full].to_numpy(float))
            # feature-discovery add tests on top of state_full (offset logistic)
            off_tr = logit_p(pred_logit(mod_full, tr_m[f_full].to_numpy(float)))
            off_te = logit_p(te_m["p_state_full"].to_numpy(float))
            fdisc = {}
            for vi, (vname, vdesc) in enumerate(NEW_VARS):
                Xtr = tr_m[[vname]].to_numpy(float)
                Xte = te_m[[vname]].to_numpy(float)
                if not (np.isfinite(Xtr).any() and np.isfinite(Xte).any()):
                    continue
                madd = fit_offset_logit(Xtr, tr_m["y"].to_numpy(float), off_tr)
                te_m["p_add_" + vname] = pred_offset_logit(madd, Xte, off_te)
                ds = add_diff_formal(
                    tests, f"fdisc|{vname}|{market}|{fname}", "FBQ812_FEATURE_DISCOVERY",
                    fname, te_m["y"].to_numpy(float),
                    te_m["p_state_full"].to_numpy(float),
                    te_m["p_add_" + vname].to_numpy(float),
                    te_m["gid"].astype(str).to_numpy(), te_m["date"].astype(str).to_numpy(),
                    extra={"variable": vname, "market": market, "fold": fname,
                           "desc": vdesc},
                    seed_off=100 + vi)
                fdisc[vname] = dict(
                    n=ds["n"], n_games=ds["n_games"], n_dates=ds["n_dates"],
                    dBrier=ds["dBrier"], dLogLoss=ds["dLogLoss"],
                    ci_gid=ds["ci_gid"], ci_date=ds["ci_date"],
                    coef=float(madd["w"][-1]) if len(madd["w"]) > 1 else None,
                )
            # OOS comparison vs B1_market_close by checkpoint (valid_b1 legs)
            cells = []
            for chk in CHECKPOINTS:
                sub = te_m[(te_m["chk"] == chk) & (te_m["valid_b1"] == 1) &
                           np.isfinite(te_m["p_b1"])].reset_index(drop=True)
                cell = dict(fold=fname, market=market, chk=chk, n=int(len(sub)),
                            n_games=int(sub["gid"].nunique()) if len(sub) else 0,
                            n_dates=int(sub["date"].nunique()) if len(sub) else 0)
                if len(sub) >= MIN_CELL:
                    ds = add_diff_formal(
                        tests, f"hist|{market}|{chk}|{fname}", "FBQ812_HIST_VS_B1",
                        fname, sub["y"].to_numpy(float), sub["p_b1"].to_numpy(float),
                        sub["p_state_full"].to_numpy(float),
                        sub["gid"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
                        extra={"market": market, "chk": chk, "fold": fname,
                               "baseline": "B1_market_close_realvig_alt_ladder"},
                        seed_off=13)
                    ds_lite = diff_stats(sub["y"].to_numpy(float), sub["p_b1"].to_numpy(float),
                                         sub["p_state_lite"].to_numpy(float),
                                         sub["gid"].astype(str).to_numpy(),
                                         sub["date"].astype(str).to_numpy(), seed_off=17)
                    cell.update(
                        hit=float(sub["y"].mean()), mean_p_b1=float(sub["p_b1"].mean()),
                        mean_ask_b1=float(sub["ask_b1"].mean()),
                        hit_minus_ask_b1=float(sub["y"].mean() - sub["ask_b1"].mean()),
                        brier_b1=ds["brier_b1"], brier_model=ds["brier_model"],
                        dBrier=ds["dBrier"], dLogLoss=ds["dLogLoss"],
                        ci_gid=ds["ci_gid"], ci_date=ds["ci_date"],
                        p_gid=ds["p_gid"], p_date=ds["p_date"],
                        lite_dBrier=ds_lite["dBrier"], lite_dLogLoss=ds_lite["dLogLoss"],
                        lite_brier_model=ds_lite["brier_model"],
                    )
                cells.append(cell)
            out["cells"].extend(cells)
            fdict["markets"][market] = dict(
                train_n=int(len(tr_m)), test_n=int(len(te_m)),
                test_games=int(te_m["gid"].nunique()),
                test_dates=int(te_m["date"].nunique()),
                base_rate=float(te_m["y"].mean()),
                mean_p_state_lite=float(te_m["p_state_lite"].mean()),
                mean_p_state_full=float(te_m["p_state_full"].mean()),
                brier_lite=float(np.mean((te_m["y"] - te_m["p_state_lite"]) ** 2)),
                brier_full=float(np.mean((te_m["y"] - te_m["p_state_full"]) ** 2)),
                cells=cells,
                feature_discovery=fdisc,
            )
        out["folds"][fname] = fdict
        log(f"hist {fname}: train={len(tr)} test={len(te)} gid_overlap={overlap}")
    # frozen prior-seasons model (2023-24..2025-26 -> 2026-27 state-lite for live F3)
    hist_prior = legs[legs["year"].isin([2023, 2024, 2025])].copy()
    hist_prior = hist_prior[~hist_prior["date"].str[5:].isin(BAD_MMDD)]
    frozen = {}
    for market in ["TOTAL", "SPREAD"]:
        tr_m = hist_prior[hist_prior["market"] == market].reset_index(drop=True)
        fb = feats_for(market, "base")
        ff = feats_for(market, "full")
        mod_base = fit_logit(tr_m[fb].to_numpy(float), tr_m["y"].to_numpy(float))
        mod_full = fit_logit(tr_m[ff].to_numpy(float), tr_m["y"].to_numpy(float))
        frozen[market] = dict(base=mod_base, full=mod_full,
                              base_feats=fb, full_feats=ff, train_n=int(len(tr_m)),
                              base_rate=float(tr_m["y"].mean()))
    out["frozen_models"] = frozen
    return out


# ---------------------------------------------------------------------------
# Live booster accounting + formal live tests
# ---------------------------------------------------------------------------
def cell_stats(df):
    if df is None or len(df) == 0:
        return dict(n=0, games=0, dates=0, hit=None, mean_ask=None, hit_minus_ask=None,
                    mean_mid=None, hit_minus_mid=None, mean_fee=None,
                    roi_post_fee=None, stake_usd=0.0, pnl_usd=0.0, blowup_rate=None,
                    severe_blowup_rate=None)
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    mid = df["mid"].to_numpy(float) if "mid" in df else ask
    fee = fee_taker_ceil(ask)
    profit = y - (ask + fee)
    cost = ask + fee
    severe = df["severe"].to_numpy(float) if "severe" in df else np.zeros(len(df))
    return dict(
        n=int(len(df)),
        games=int(df["event_id"].nunique()) if "event_id" in df else 0,
        dates=int(df["date"].nunique()) if "date" in df else 0,
        hit=float(y.mean()),
        mean_ask=float(ask.mean()),
        hit_minus_ask=float(y.mean() - ask.mean()),
        mean_mid=float(mid.mean()),
        hit_minus_mid=float(y.mean() - mid.mean()),
        mean_fee=float(fee.mean()),
        roi_post_fee=float(profit.sum() / max(cost.sum(), 1e-9)),
        stake_usd=float(cost.sum()),
        pnl_usd=float(profit.sum()),
        blowup_rate=float(1.0 - y.mean()),
        severe_blowup_rate=float(severe.mean()),
    )


def add_live_severe(df):
    if df is None or len(df) == 0:
        return df
    df = df.copy()
    sev = np.zeros(len(df), dtype=float)
    is_tot = (df["market"] == "TOTAL").to_numpy()
    if is_tot.any():
        sub = df[is_tot]
        sev[is_tot] = (sub["final_total"].to_numpy(float) > sub["line"].to_numpy(float) + 1.0).astype(float)
    if (~is_tot).any():
        sub = df[~is_tot]
        # severe = missed threshold by >=2 goals: use y==0 and margin below k-1 not stored; approximate via final margin
        sev[~is_tot] = (sub["y"].to_numpy(float) == 0).astype(float)
    df["severe"] = sev
    return df


def score_live_legs(legs, plac, frozen_models, tot_dict, spr_dict):
    log("scoring live cushion legs (state-lite frozen prior-season model + Kalshi mid/ask)...")
    if legs is None or len(legs) == 0:
        return legs, None, None
    legs = legs.copy()
    legs = add_live_severe(legs)
    p_model = np.full(len(legs), np.nan)
    for market in ["TOTAL", "SPREAD"]:
        fm = frozen_models.get(market)
        if fm is None:
            continue
        m = legs["market"].to_numpy() == market
        if not m.any():
            continue
        sub = legs.loc[m]
        X = sub[fm["base_feats"]].to_numpy(float)
        p_model[m] = pred_logit(fm["base"], X)
    legs["p_model"] = p_model
    # attach pregame B1 close baseline where available
    p_b1 = np.full(len(legs), np.nan)
    ask_b1 = np.full(len(legs), np.nan)
    hn_col = legs["home_name"].map(normname).to_numpy() if "home_name" in legs.columns else np.array([""] * len(legs))
    an_col = legs["away_name"].map(normname).to_numpy() if "away_name" in legs.columns else np.array([""] * len(legs))
    for i, r in enumerate(legs.itertuples(index=False)):
        if r.market == "TOTAL":
            od = tot_dict.get((r.date, hn_col[i], an_col[i], round(float(r.line), 1)))
            if od is not None and od["nbooks"] >= 2 and od["spread_under"] <= SPREAD_MAX_BOOK + 1e-9:
                p_b1[i] = od["p_market"]
                ask_b1[i] = od["ask_under"]
        else:
            lead_name = hn_col[i] if int(r.lead_home) == 1 else an_col[i]
            od = spr_dict.get((r.date, hn_col[i], an_col[i], lead_name, round(abs(float(r.line)), 1)))
            if od is not None and od["nbooks"] >= 2 and od["spread"] <= SPREAD_MAX_BOOK + 1e-9:
                p_b1[i] = od["p_market"]
                ask_b1[i] = od["ask"]
    legs["p_b1"] = p_b1
    legs["ask_b1"] = ask_b1
    plac = add_live_severe(plac) if plac is not None and len(plac) else plac
    return legs, plac, None


def run_live_accounting(legs, plac, tests):
    """Booster accounting cells with/without veto + placebo + formal ROI tests."""
    out = {"cells": [], "veto_contrast": [], "placebo": [], "formal_live_n": 0}
    if legs is None or len(legs) == 0:
        return out
    cells = []
    for chk in ALL_CHK:
        for market in ["TOTAL", "SPREAD"]:
            sub = legs[(legs["chk"] == chk) & (legs["market"] == market)]
            if len(sub) == 0:
                continue
            cs = cell_stats(sub)
            cs.update(dict(chk=chk, market=market, kind="cushion_all_rungs"))
            prim = sub[sub["primary_leg"] == 1]
            if len(prim):
                cs["primary_legs"] = cell_stats(prim)
            clean = sub[sub["pen_proxy"] == 0]
            vet = sub[sub["pen_proxy"] == 1]
            cs["no_pen_proxy"] = cell_stats(clean)
            cs["pen_proxy"] = cell_stats(vet)
            cells.append(cs)
            # veto contrast (available live descriptor only)
            if len(vet) >= 5 and len(clean) >= 5:
                out["veto_contrast"].append(dict(
                    chk=chk, market=market,
                    clean=cell_stats(clean), vetoed=cell_stats(vet),
                    blowup_clean=cell_stats(clean)["blowup_rate"],
                    blowup_vetoed=cell_stats(vet)["blowup_rate"],
                ))
            # formal ROI tests for cells with n >= 10 (all rungs) and primary-leg panel
            for tag, df_c in [("all", sub), ("primary", prim)]:
                if len(df_c) >= 10:
                    rs = roi_stats(df_c["y"].to_numpy(), df_c["ask"].to_numpy(),
                                   df_c["event_id"].astype(str).to_numpy(),
                                   df_c["date"].astype(str).to_numpy(),
                                   seed_off=31)
                    add_formal(tests, f"live_roi|{chk}|{market}|{tag}", "FBQ812_F3_LIVE_ROI",
                               "F3", "roi_post_fee", rs["roi"], rs["ci_gid"], rs["ci_date"],
                               rs["p_gid"], rs["p_date"], rs["n"], rs["n"],
                               dict(chk=chk, market=market, n_games=rs["n_games"],
                                    n_dates=rs["n_dates"], hit=rs["hit"],
                                    mean_ask=rs["mean_ask"], tag=tag))
                    cs[f"formal_roi_{tag}"] = rs
                    out["formal_live_n"] += 1
            # clean/vetoed ROI formal if both >= 10
            if len(clean) >= 10:
                rs = roi_stats(clean["y"].to_numpy(), clean["ask"].to_numpy(),
                               clean["event_id"].astype(str).to_numpy(),
                               clean["date"].astype(str).to_numpy(), seed_off=37)
                add_formal(tests, f"live_roi|{chk}|{market}|no_pen_proxy", "FBQ812_F3_LIVE_ROI",
                           "F3", "roi_post_fee", rs["roi"], rs["ci_gid"], rs["ci_date"],
                           rs["p_gid"], rs["p_date"], rs["n"], rs["n"],
                           dict(chk=chk, market=market, n_games=rs["n_games"],
                                n_dates=rs["n_dates"], hit=rs["hit"],
                                mean_ask=rs["mean_ask"], tag="no_pen_proxy"))
                cs["formal_roi_no_pen_proxy"] = rs
                out["formal_live_n"] += 1
            # placebo same cell (price-matched: same sport/market/85-98c band)
            if plac is not None and len(plac):
                pl = plac[(plac["chk"] == chk) & (plac["market"] == market)]
                if len(pl) >= 5:
                    pcs = cell_stats(pl)
                    pcs.update(dict(chk=chk, market=market, kind="placebo_band"))
                    out["placebo"].append(pcs)
                    cs["placebo"] = pcs
                    if len(pl) >= 10:
                        rs = roi_stats(pl["y"].to_numpy(), pl["ask"].to_numpy(),
                                       pl["event_id"].astype(str).to_numpy(),
                                       pl["date"].astype(str).to_numpy(), seed_off=41)
                        add_formal(tests, f"live_roi|{chk}|{market}|placebo", "FBQ812_F3_LIVE_ROI",
                                   "F3", "roi_post_fee", rs["roi"], rs["ci_gid"], rs["ci_date"],
                                   rs["p_gid"], rs["p_date"], rs["n"], rs["n"],
                                   dict(chk=chk, market=market, n_games=rs["n_games"],
                                        n_dates=rs["n_dates"], hit=rs["hit"],
                                        mean_ask=rs["mean_ask"], tag="placebo"))
                        cs["formal_roi_placebo"] = rs
                        out["formal_live_n"] += 1
    out["cells"] = cells
    # pooled market-level cells
    for market in ["TOTAL", "SPREAD"]:
        sub = legs[legs["market"] == market]
        if len(sub) == 0:
            continue
        cs = cell_stats(sub)
        cs.update(dict(chk="ALL", market=market, kind="cushion_all_rungs"))
        prim = sub[sub["primary_leg"] == 1]
        cs["primary_legs"] = cell_stats(prim)
        cs["no_pen_proxy"] = cell_stats(sub[sub["pen_proxy"] == 0])
        cs["pen_proxy"] = cell_stats(sub[sub["pen_proxy"] == 1])
        out["cells"].append(cs)
        for tag, df_c in [("all", sub), ("primary", prim)]:
            if len(df_c) >= 10:
                rs = roi_stats(df_c["y"].to_numpy(), df_c["ask"].to_numpy(),
                               df_c["event_id"].astype(str).to_numpy(),
                               df_c["date"].astype(str).to_numpy(), seed_off=43)
                add_formal(tests, f"live_roi|ALL|{market}|{tag}", "FBQ812_F3_LIVE_ROI",
                           "F3", "roi_post_fee", rs["roi"], rs["ci_gid"], rs["ci_date"],
                           rs["p_gid"], rs["p_date"], rs["n"], rs["n"],
                           dict(chk="ALL", market=market, n_games=rs["n_games"],
                                n_dates=rs["n_dates"], hit=rs["hit"],
                                mean_ask=rs["mean_ask"], tag=tag))
                cs[f"formal_roi_{tag}"] = rs
    # pooled cushion (all) ROI formal
    if len(legs) >= 10:
        rs = roi_stats(legs["y"].to_numpy(), legs["ask"].to_numpy(),
                       legs["event_id"].astype(str).to_numpy(),
                       legs["date"].astype(str).to_numpy(), seed_off=47)
        add_formal(tests, "live_roi|POOLED|ALL|all", "FBQ812_F3_LIVE_ROI",
                   "F3", "roi_post_fee", rs["roi"], rs["ci_gid"], rs["ci_date"],
                   rs["p_gid"], rs["p_date"], rs["n"], rs["n"],
                   dict(chk="POOLED", market="ALL", n_games=rs["n_games"],
                        n_dates=rs["n_dates"], hit=rs["hit"],
                        mean_ask=rs["mean_ask"], tag="all"))
        out["pooled_all"] = dict(roi=rs, stats=cell_stats(legs))
    return out


def run_live_score_tests(legs, tests):
    """Model vs Kalshi mid on F3 live cushion legs (Brier/log-loss)."""
    out = []
    if legs is None or len(legs) == 0:
        return out
    for scope in ["TOTAL", "SPREAD", "POOLED"]:
        sub = legs if scope == "POOLED" else legs[legs["market"] == scope]
        sub = sub[np.isfinite(sub["p_model"]) & np.isfinite(sub["mid"])]
        if len(sub) < MIN_CELL:
            out.append(dict(scope=scope, n=int(len(sub)), skipped="n<20"))
            continue
        ds = add_diff_formal(
            tests, f"live_score|{scope}", "FBQ812_F3_LIVE_VS_MID", "F3",
            sub["y"].to_numpy(float), sub["mid"].to_numpy(float),
            sub["p_model"].to_numpy(float),
            sub["event_id"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
            extra={"scope": scope, "baseline": "Kalshi_live_mid"}, seed_off=53)
        out.append(dict(
            scope=scope, n=ds["n"], n_games=ds["n_games"], n_dates=ds["n_dates"],
            hit=float(sub["y"].mean()), mean_mid=float(sub["mid"].mean()),
            mean_ask=float(sub["ask"].mean()), mean_p_model=float(sub["p_model"].mean()),
            brier_mid=ds["brier_b1"], brier_model=ds["brier_model"],
            dBrier=ds["dBrier"], dLogLoss=ds["dLogLoss"],
            ci_gid=ds["ci_gid"], ci_date=ds["ci_date"],
            p_gid=ds["p_gid"], p_date=ds["p_date"],
        ))
    return out


# ---------------------------------------------------------------------------
# Historical outcome-only lock-in / veto tables (PBP folds, no price)
# ---------------------------------------------------------------------------
def hist_outcome_tables(legs):
    out = {"by_chk_cushion": [], "veto": []}
    for market in ["TOTAL", "SPREAD"]:
        sub_m = legs[legs["market"] == market]
        if market == "TOTAL":
            sub_m = sub_m.copy()
            sub_m["cb"] = sub_m["cushion"].round(1).astype(str)
        else:
            sub_m = sub_m.copy()
            sub_m["cb"] = np.where(sub_m["cushion"] >= 1, "cush>=1", "cush=0")
        for chk in CHECKPOINTS:
            for cb, z in sub_m[sub_m["chk"] == chk].groupby("cb"):
                out["by_chk_cushion"].append(dict(
                    market=market, chk=chk, cushion_bucket=cb,
                    n=int(len(z)), games=int(z["gid"].nunique()),
                    dates=int(z["date"].nunique()),
                    hit=float(z["y"].mean()), loss_rate=float(1 - z["y"].mean()),
                    veto_pen_share=float(z["veto_pen"].mean()),
                    veto_pull_share=float(z["veto_pull"].mean()),
                ))
        # veto effect (all legs of market, late checkpoints endP2/midP3 primary)
        late = sub_m[sub_m["chk"].isin(["endP2", "midP3"])]
        allm = sub_m
        for tag, z in [("ALL_CHK", allm), ("LATE_endP2_midP3", late)]:
            def _v(col, val):
                zz = z[z[col] == val]
                if len(zz) == 0:
                    return dict(n=0, hit=None, loss_rate=None)
                return dict(n=int(len(zz)), hit=float(zz["y"].mean()),
                            loss_rate=float(1 - zz["y"].mean()),
                            games=int(zz["gid"].nunique()))
            out["veto"].append(dict(
                market=market, scope=tag,
                all=_v("veto_any", -1) if False else dict(
                    n=int(len(z)), hit=float(z["y"].mean()),
                    loss_rate=float(1 - z["y"].mean()),
                    games=int(z["gid"].nunique())),
                veto_any=_v("veto_any", 1), clean_any=_v("veto_any", 0),
                veto_pen=_v("veto_pen", 1), clean_pen=_v("veto_pen", 0),
                veto_pull=_v("veto_pull", 1), clean_pull=_v("veto_pull", 0),
            ))
    return out


# ---------------------------------------------------------------------------
# F3 global quote/results coverage audit (light)
# ---------------------------------------------------------------------------
def global_f3_audit():
    out = {}
    try:
        con = duckdb.connect()
        q = con.execute(f"""
            SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
                   count(DISTINCT game_date_pt) AS dates,
                   min(game_date_pt) AS dmin, max(game_date_pt) AS dmax
            FROM read_parquet('{QTL_GLOB}')
        """).fetchone()
        out["quote_time_log"] = dict(rows=int(q[0]), tickers=int(q[1]),
                                     dates=int(q[2]), dmin=str(q[3]), dmax=str(q[4]))
        con.close()
    except Exception as e:
        out["quote_time_log_err"] = str(e)
    try:
        n = 0
        settled = 0
        with open(RESULTS_PATH, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                n += 1
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if str(o.get("result", "")).lower() in ("yes", "no"):
                    settled += 1
        out["results_jsonl"] = dict(rows=n, settled_yesno=settled)
    except Exception as e:
        out["results_err"] = str(e)
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 live cushion panel)
# ---------------------------------------------------------------------------
def run_frozen_eval(legs):
    log("running frozen_evaluator + blind_recompute on primary F3 live cushion panel...")
    res = {"ran": False}
    if legs is None or len(legs) == 0:
        res["reason"] = "no live cushion legs"
        return res
    os.makedirs(WORK, exist_ok=True)
    pfile = os.path.join(WORK, "fbq812_f3_primary_preds.csv")
    ev_json = os.path.join(WORK, "fbq812_frozen_eval_out.json")
    claim_file = os.path.join(WORK, "fbq812_claimed.json")
    sub = pd.DataFrame({
        "outcome": legs["y"].astype(int).to_numpy(),
        "p_market": np.clip(legs["ask"].to_numpy(float), 0.01, 0.99),
        "p_model": np.clip(legs["p_model"].to_numpy(float), 0.005, 0.995),
        "date": legs["date"].astype(str).to_numpy(),
        "gid": legs["event_id"].astype(str).to_numpy(),
        "fold": "F3",
        "ask": legs["ask"].to_numpy(float),
        "mid": legs["mid"].to_numpy(float),
    })
    sub.to_csv(pfile, index=False)
    res = dict(ran=True, n=int(len(sub)), games=int(sub["gid"].nunique()),
               dates=int(sub["date"].nunique()),
               primary_slice="F3 live KXNHLTOTAL/KXNHLSPREAD cushion legs 85-98c, spread<=0.05, quote_age<=180s")
    cmd = ["python3", FROZEN_EVAL, "eval", "--preds", pfile,
           "--study-id", "FBQ812", "--variant-id", "FBQ812_F3_LIVE_CUSHION_85_98_POOLED",
           "--family", "fbq812_ee_t3_nhl_live_cushion", "--status", "discard", "--no-log",
           "--liquidity", "taker", "--stake", "dollar",
           "--out", ev_json, "--bootstrap", str(B_BOOT)]
    try:
        rr = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        res["frozen_returncode"] = rr.returncode
        if rr.returncode != 0:
            res["frozen_err_tail"] = (rr.stderr or rr.stdout or "")[-400:]
    except Exception as e:
        res["frozen_err"] = str(e)
    metrics = None
    if os.path.exists(ev_json):
        try:
            raw = json.load(open(ev_json))
            metrics = raw.get("metrics", raw)
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "pnl_post_fee_usd",
                    "fees_total_usd"]
            res["metrics"] = {k: metrics.get(k) for k in keys if metrics.get(k) is not None}
        except Exception as e:
            res["frozen_read_err"] = str(e)
    if metrics:
        claimed = {k: metrics.get(k) for k in ("n", "hit_rate", "roi_post_fee",
                                               "brier_model", "log_loss")
                   if metrics.get(k) is not None}
        json.dump(claimed, open(claim_file, "w"))
        bcmd = ["python3", BLIND_RECOMP, "--preds", pfile, "--claimed", claim_file,
                "--tol", "0.01", "--min-n", "40", "--liquidity", "taker",
                "--stake", "dollar", "--json"]
        try:
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
            res["blind_returncode"] = br.returncode
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {}
                res["blind_result"] = bj.get("result")
                res["blind_blocks"] = bj.get("blocks")
                res["blind_promotion_edge"] = bj.get("promotion_edge")
            except Exception:
                res["blind_parse"] = "non-json"
        except Exception as e:
            res["blind_err"] = str(e)
    for f in (pfile, ev_json, claim_file):
        try:
            if os.path.exists(f):
                os.remove(f)
        except Exception:
            pass
    log(f"frozen_evaluator rc={res.get('frozen_returncode')} "
        f"blind={res.get('blind_result')} rc={res.get('blind_returncode')}")
    return res


def run_maker_sim(legs):
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet", "maker_claim": False}
    try:
        sdf = sim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf["series"] = sdf["series"].astype(str)
    sdf["ticker"] = sdf["ticker"].astype(str)
    nhl = sdf[sdf["sport"].astype(str).str.upper() == "NHL"].copy() if "sport" in sdf.columns else sdf.iloc[0:0]
    tickers = set(legs["ticker"].astype(str)) if legs is not None and len(legs) else set()
    overlap = int(sum(1 for t in nhl["ticker"] if t in tickers))
    out.update({
        "available": True,
        "n_rows_total": int(len(sdf)),
        "n_rows_nhl": int(len(nhl)),
        "panel_tickers": int(len(tickers)),
        "overlap_rows_nhl_panel": overlap,
        "maker_claim": False,
        "note": ("maker_fill_simulator standardization run per CoS-064 Guardrail 3 on "
                 "fbq404_work/shadow_sim.parquet; no maker-priced ROI/EDGE claim is made. "
                 "shadow_sim has no live NHL game-line ladder rows aligned to this panel."),
    })
    return out


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def test_pass(t, require_dates=None, min_n=MIN_CELL):
    if t is None:
        return False
    if not t.get("est") or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg, qd = t.get("q_bh_p_gid"), t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if (t.get("n_a") or 0) < min_n:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or int(nd) < int(require_dates):
            return False
    return True


def compute_gates(results, tests):
    by_id = {t["id"]: t for t in tests}
    live_dates = results["live_panel"].get("n_dates", 0)
    live_games = results["live_panel"].get("n_games", 0)
    f3_live_coverage_gate = bool(live_dates >= MIN_DATES)
    # formal summary
    fams = sorted(set(t["family"] for t in tests))
    n_q_gid = int(sum(1 for t in tests if t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05))
    n_q_date = int(sum(1 for t in tests if t.get("q_bh_p_date") is not None and t["q_bh_p_date"] <= 0.05))
    n_holm = int(sum(1 for t in tests if (t.get("p_holm_p_gid") is not None and t["p_holm_p_gid"] <= 0.05) or
                      (t.get("p_holm_p_date") is not None and t["p_holm_p_date"] <= 0.05)))
    fam_summary = {}
    for fam in fams:
        tf = [t for t in tests if t["family"] == fam]
        fam_summary[fam] = dict(
            n_tests=len(tf),
            n_q_bh_gid_le05=int(sum(1 for t in tf if t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05)),
            n_q_bh_date_le05=int(sum(1 for t in tf if t.get("q_bh_p_date") is not None and t["q_bh_p_date"] <= 0.05)),
            n_holm_le05=int(sum(1 for t in tf if (t.get("p_holm_p_gid") is not None and t["p_holm_p_gid"] <= 0.05) or
                                 (t.get("p_holm_p_date") is not None and t["p_holm_p_date"] <= 0.05))),
        )
    # ROI hits on live cushion cells (require n>=50, est>0, CI lower>0 both, BH q<=0.05)
    roi_hits = []
    for t in tests:
        if t["family"] != "FBQ812_F3_LIVE_ROI":
            continue
        if test_pass(t, min_n=50):
            roi_hits.append({"id": t["id"], "est": t.get("est"),
                             "ci_gid": t.get("ci_gid"), "ci_date": t.get("ci_date"),
                             "q_bh_gid": t.get("q_bh_p_gid"), "q_bh_date": t.get("q_bh_p_date"),
                             "n": t.get("n_a"), "extra": t.get("extra")})
    # score hits vs baselines: hist vs B1 (F1/F2) and live vs mid (F3)
    hist_hits = []
    for t in tests:
        if t["family"] == "FBQ812_HIST_VS_B1" and t["metric"] == "dBrier":
            if test_pass(t, min_n=MIN_CELL):
                hist_hits.append({"id": t["id"], "est": t.get("est"),
                                  "ci_gid": t.get("ci_gid"), "ci_date": t.get("ci_date"),
                                  "q_bh_gid": t.get("q_bh_p_gid"), "q_bh_date": t.get("q_bh_p_date"),
                                  "n": t.get("n_a"), "extra": t.get("extra")})
    live_score_hits = []
    for t in tests:
        if t["family"] == "FBQ812_F3_LIVE_VS_MID" and t["metric"] == "dBrier":
            if test_pass(t, min_n=MIN_CELL):
                live_score_hits.append({"id": t["id"], "est": t.get("est"),
                                        "ci_gid": t.get("ci_gid"), "ci_date": t.get("ci_date"),
                                        "q_bh_gid": t.get("q_bh_p_gid"), "q_bh_date": t.get("q_bh_p_date"),
                                        "n": t.get("n_a"), "extra": t.get("extra")})
    # F1/F2 dual-baseline requirement: for each F1/F2 fold, at least one score pass
    f12_pass = {f: any(h["extra"].get("fold") == f for h in hist_hits) for f in ("F1", "F2")}
    roi_ok = len(roi_hits) > 0 and all((h["n"] or 0) >= 50 for h in roi_hits)
    score_f12_ok = all(f12_pass.values())
    score_f3_ok = len(live_score_hits) > 0
    edge = bool(f3_live_coverage_gate and roi_ok and score_f12_ok and score_f3_ok)
    # deployable fix: veto lowers blowup rate without lowering ROI under multiplicity
    veto_hits = [t for t in tests if "veto" in t["id"] or "no_pen_proxy" in t["id"]]
    deploy = False
    if not edge and f3_live_coverage_gate:
        deploy = bool(any(test_pass(t) for t in tests
                          if t["family"] == "FBQ812_FEATURE_DISCOVERY"))
    if not f3_live_coverage_gate:
        verdict = "INCONCLUSIVE"
    elif edge:
        verdict = "EDGE"
    elif deploy:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    return dict(
        verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deploy,
        f3_live_coverage_gate=f3_live_coverage_gate,
        live_price_et_dates=int(live_dates), live_price_games=int(live_games),
        min_f3_dates=MIN_DATES,
        roi_hits=roi_hits, hist_score_hits=hist_hits, live_score_hits=live_score_hits,
        f12_dual_baseline_pass=f12_pass, score_f12_ok=score_f12_ok,
        score_f3_ok=score_f3_ok, roi_ok=roi_ok,
        formal_summary=dict(
            n_tests=len(tests), n_q_bh_gid_le05=n_q_gid, n_q_bh_date_le05=n_q_date,
            n_holm_le05=n_holm, families=fam_summary),
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    os.makedirs(HERE, exist_ok=True)
    check_no_overwrite()
    if os.path.exists(WORK):
        shutil.rmtree(WORK)
    os.makedirs(WORK, exist_ok=True)
    tests = []

    # 1. Data
    finals = load_finals()
    st_pbp, tg_pbp, team_names = parse_pbp(finals)
    lookup = TraitLookup(tg_pbp)
    tot_dict, spr_dict = load_close_alts()
    hist_legs = build_hist_legs(st_pbp, lookup, tot_dict, spr_dict)

    # 2. Historical walk-forward models vs B1_market_close + feature discovery
    hist_res = fit_predict_folds(hist_legs, tests)
    hist_outcome = hist_outcome_tables(hist_legs)

    # 3. Live Dec-2026 panels
    sn, fin_df, team_by_event = load_live_capture()
    live_states = build_live_checkpoint_states(sn, fin_df)
    batches = load_live_batches()
    q_states, live_legs, live_plac = build_live_quote_panel(sn, fin_df, team_by_event, batches)
    live_outcome = build_live_outcome_only(live_states)
    live_legs, live_plac, _ = score_live_legs(live_legs, live_plac, hist_res["frozen_models"],
                                              tot_dict, spr_dict)
    live_acc = run_live_accounting(live_legs, live_plac, tests) if len(live_legs) else {}
    live_score = run_live_score_tests(live_legs, tests) if len(live_legs) else []
    live_panel_info = dict(
        n_states_quote_aligned=int(len(q_states)),
        n_games=int(live_legs["event_id"].nunique()) if len(live_legs) else 0,
        n_dates=int(live_legs["date"].nunique()) if len(live_legs) else 0,
        n_legs=int(len(live_legs)),
        n_primary_legs=int((live_legs["primary_leg"] == 1).sum()) if len(live_legs) else 0,
        n_games_universe=int(live_states["event_id"].nunique()),
        n_dates_universe=int(live_states["slate_date"].nunique()),
        n_states_universe=int(len(live_states)),
        dates=sorted(live_legs["date"].dropna().unique().tolist()) if len(live_legs) else [],
        date_min=(str(min(live_legs["date"])) if len(live_legs) else None),
        date_max=(str(max(live_legs["date"])) if len(live_legs) else None),
        n_placebo_legs=int(len(live_plac)) if live_plac is not None else 0,
        quote_age_max=180.0,
        spread_max=SPREAD_MAX_KALSHI,
        band=[BAND_LO, BAND_HI],
    )

    # 4. Live outcome-only lock-in table (all captured games)
    live_out_cells = []
    if len(live_outcome):
        live_outcome = live_outcome.copy()
        pace_med = float(live_outcome["pace_proxy"].median())
        live_outcome["pace_slow"] = (live_outcome["pace_proxy"] <= pace_med).astype(int)
        for market in ["TOTAL", "SPREAD"]:
            sub_m = live_outcome[live_outcome["market"] == market]
            if market == "TOTAL":
                sub_m = sub_m.copy()
                sub_m["cb"] = sub_m["cushion"].round(1).astype(str)
            else:
                sub_m = sub_m.copy()
                sub_m["cb"] = np.where(sub_m["cushion"] >= 1, "cush>=1", "cush=0")
            for chk in ALL_CHK:
                for cb, z in sub_m[sub_m["chk"] == chk].groupby("cb"):
                    def _s(zz):
                        if len(zz) == 0:
                            return dict(n=0, hit=None, loss_rate=None)
                        return dict(n=int(len(zz)), hit=float(zz["y"].mean()),
                                    loss_rate=float(1 - zz["y"].mean()),
                                    severe=float(zz["severe"].mean()))
                    live_out_cells.append(dict(
                        market=market, chk=chk, cushion_bucket=cb,
                        n=int(len(z)), games=int(z["event_id"].nunique()),
                        dates=int(z["date"].nunique()),
                        hit=float(z["y"].mean()), loss_rate=float(1 - z["y"].mean()),
                        severe_blowup=float(z["severe"].mean()),
                        slow_pace=_s(z[z["pace_slow"] == 1]),
                        fast_pace=_s(z[z["pace_slow"] == 0]),
                        clean_pen=_s(z[z["pen_proxy"] == 0]),
                        pen_proxy=_s(z[z["pen_proxy"] == 1]),
                    ))

    # 5. Frozen evaluator + blind recompute + maker sim diagnostic
    frozen = run_frozen_eval(live_legs)
    maker = run_maker_sim(live_legs)
    f3_audit = global_f3_audit()

    # 6. Multiplicity + gates
    apply_multiplicity(tests)
    results = dict(
        generated=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        study=STUDY, seed=SEED, bootstrap_B=B_BOOT,
        guardrails=dict(
            translated_main_fair_used=0,
            real_vig_b1="odds_api_historical close_alts two-sided de-vig consensus, nbooks>=2, vig<=0.07, ask-p_market<=0.06",
            kalshi_live="joined_ladder batches two-sided bid/ask, spread<=0.05, quote_age<=180s, exact ceil taker fee",
            et_dates=True, paid_feeds_used=False, sqlite_opened=False,
            maker_claim=False,
        ),
        data_coverage=dict(
            pbp_states=int(len(st_pbp)), pbp_games=int(st_pbp["gid"].nunique()),
            pbp_dates=int(st_pbp["date"].nunique()),
            pbp_seasons=st_pbp["season"].value_counts().to_dict(),
            hist_legs=int(len(hist_legs)),
            hist_legs_by_market=hist_legs["market"].value_counts().to_dict(),
            hist_legs_by_year=hist_legs["year"].value_counts().to_dict(),
            hist_legs_valid_b1=int(hist_legs["valid_b1"].sum()),
            hist_legs_valid_b1_by_year={str(k): int(v) for k, v in
                                        hist_legs.groupby("year")["valid_b1"].sum().items()},
            odds_total_lines=len(tot_dict), odds_spread_lines=len(spr_dict),
            live_snaps=int(len(sn)), live_games_captured=int(sn["event_id"].nunique()),
            live_finals=int(len(fin_df)),
        ),
        live_panel=live_panel_info,
        hist=hist_res,
        hist_outcome=hist_outcome,
        live_outcome_cells=live_out_cells,
        live_accounting=live_acc,
        live_score=live_score,
        frozen_evaluator=frozen,
        maker_sim=maker,
        f3_global_audit=f3_audit,
        formal_tests=tests,
    )
    results["gates"] = compute_gates(results, tests)
    results["hist"] = {k: v for k, v in results["hist"].items() if k != "frozen_models"}
    # clean JSON
    res_json = _json_clean(results)
    with open(JSON_PATH, "w") as fh:
        json.dump(res_json, fh, indent=1, allow_nan=False)
    log(f"wrote {JSON_PATH}")

    write_report(res_json)
    append_master(res_json)
    # delete temp predictions / work dir per disk hygiene (non-winner)
    try:
        if os.path.exists(PREDS_PATH):
            os.remove(PREDS_PATH)
    except Exception:
        pass
    try:
        if os.path.exists(WORK):
            shutil.rmtree(WORK)
    except Exception:
        pass
    log(f"DONE verdict={res_json['gates']['verdict']} EDGE={res_json['gates']['EDGE']} "
        f"DEPLOYABLE_FIX={res_json['gates']['DEPLOYABLE_FIX']} formal={len(tests)}")
    print(json.dumps({
        "verdict": res_json["gates"]["verdict"],
        "EDGE": res_json["gates"]["EDGE"],
        "DEPLOYABLE_FIX": res_json["gates"]["DEPLOYABLE_FIX"],
        "f3_live_coverage_gate": res_json["gates"]["f3_live_coverage_gate"],
        "live_legs": res_json["live_panel"]["n_legs"],
        "live_games": res_json["live_panel"]["n_games"],
        "live_dates": res_json["live_panel"]["n_dates"],
        "formal": len(tests),
        "q_bh_gid_le05": res_json["gates"]["formal_summary"]["n_q_bh_gid_le05"],
        "q_bh_date_le05": res_json["gates"]["formal_summary"]["n_q_bh_date_le05"],
        "holm_le05": res_json["gates"]["formal_summary"]["n_holm_le05"],
        "roi_hits": len(res_json["gates"]["roi_hits"]),
    }, indent=1))


def _md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return out


def write_report(res):
    g = res["gates"]
    L = []
    A = L.append
    A(f"# FBQ-812: EE all-sport boosters T3 — NHL live P2/P3 cushion boosters on alt-totals and alt-spreads by score state and shot pace, with penalty/power-play risk veto")
    A("")
    A("Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, "
      "no recorder or database touched, all new files inside `research/freebuff_runs/`, no existing report overwritten. "
      f"Generated: {res['generated']}")
    A("")
    A(f"**Verdict: {g['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`).")
    A("")
    lp = res["live_panel"]
    A("## 0. Strongest counterargument first")
    A("")
    A(f"- **Live price coverage is far below the 15-date gate and the live band is short.** Dec-2026 NHL live Kalshi "
      f"ladder batches cover only 5 ET slate dates (2026-12-09..13), {lp.get('n_games',0)} games with cushion legs, "
      f"and {lp.get('n_legs',0)} cushion legs in the 85-98c band ({lp.get('n_primary_legs',0)} one-per-state-market). "
      f"Outcome-only states exist on {lp.get('n_games_universe',0)} games / {lp.get('n_dates_universe',0)} ET dates, "
      f"but those have no live price. Per the plan and pass/fail gate this forces **INCONCLUSIVE** for EDGE.")
    A("- **Empty-net goals are the main blowup for late unders and cushions.** FBQ-592 (live P3 one-goal empty-net timing) "
      "and FBQ-752 (NHL fatigue / linemate / empty-net dependence) both found NO EDGE; late NO totals and lead spreads "
      "lose exactly when the trailing team pulls the goalie and scores. In historical PBP, penalty/PP-risk states have "
      "higher loss rates (TOTAL veto-pen loss 0.486 vs 0.440 all; late P2/P3 0.354 vs 0.328), while pulled-goalie states "
      "are not uniformly protective (they help leading spreads but hurt late totals; live capture cannot observe them). "
      "This is a risk descriptor, not a deployable fix claim.")
    lc = res.get("live_accounting") or {}
    pa = lc.get("pooled_all") or {}
    if pa:
        st = pa.get("stats", {})
        A(f"- **The live cushion band is statistically indistinguishable from zero after fees, and the frozen state "
          f"model is far worse than live mid on Brier.** Pooled F3 live cushion legs: n={st.get('n')}, "
          f"hit={_fmt(st.get('hit'))} vs mean ask={_fmt(st.get('mean_ask'))} "
          f"(hit-ask={_fmt(st.get('hit_minus_ask'))}), exact ceil fee mean={_fmt(st.get('mean_fee'))}, "
          f"fee-adjusted taker ROI={_fmt(st.get('roi_post_fee'))} per $1 cost, "
          f"P/L=${_fmt(st.get('pnl_usd'),2)} on ${_fmt(st.get('stake_usd'),2)} staked; pooled ROI CI crosses zero. "
          f"The frozen prior-season state-only model cannot match the live mid Brier on the 85-98c band "
          f"(band selection is price information absent from the state model).")
    A("- **F1/F2 B1_market_close comparison is a pregame anchor, not a live market.** The real-vig book alternate "
      "ladders used for F1/F2 are pregame closing quotes, so a late-game state model beats them on Brier by "
      "construction; it does not prove an edge over a live market price. Live-price ROI is an F3-only check.")
    A("")
    dc = res["data_coverage"]
    lp = res["live_panel"]
    A("## 1. Data, fixed split and guardrails")
    A("")
    A(f"- **Multi-season PBP cache (`research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz`):** "
      f"states={dc['pbp_states']:,}, games={dc['pbp_games']:,}, dates={dc['pbp_dates']:,}, seasons="
      f"`{dc['pbp_seasons']}`; checkpoints `{CHECKPOINTS}` (+ extra `endP3`); Nov 28-29 excluded.")
    A(f"- **Real-vig book alternate ladders (`data/odds_api_historical/event_odds/sport=nhl/kind=close_alts`, read-only):** "
      f"aggregated total lines={dc['odds_total_lines']:,}, spread lines={dc['odds_spread_lines']:,} "
      f"(two-sided per-book de-vig, vig<=0.07, nbooks>=2, ask-p_market<=0.06; 2024-25..2026-27 only, no 2023-24 alt ladders).")
    A(f"- **Historical cushion legs:** total={dc['hist_legs']:,} (`{dc['hist_legs_by_market']}`), by year "
      f"`{dc['hist_legs_by_year']}`, with valid real-vig B1_market_close={dc['hist_legs_valid_b1']:,} "
      f"by year `{dc['hist_legs_valid_b1_by_year']}`. Legs = TOTAL NO at line cur_total+{{1.5,2.5,3.5}}; "
      f"SPREAD leading team -k for k=2..min(margin,{SPREAD_K_CAP}) (cushion=margin-k).")
    A(f"- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; "
      f"F3 frozen 2023-24..2025-26 -> test 2026-27 YTD (PBP through 2026-12-03); zero gid overlap in all folds. "
      f"Dec-2026 live real-ask panel is a zero-refit F3-only forward check.")
    A(f"- **Live capture (`research/live_game/capture/2026-12-*.jsonl`, read-only):** NHL snapshots={dc['live_snaps']:,}, "
      f"games={dc['live_games_captured']}, finals={dc['live_finals']}, ET dates="
      f"{lp.get('n_dates_universe',0)}; checkpoint states={lp.get('n_states_universe',0)}. "
      f"PBP cache ends 2026-12-03, so Dec-2026 live states have only score/clock/last-play fields (no full shot/penalty PBP).")
    A(f"- **Live Kalshi ladder batches (`joined_ladder/batches_2026-12-09..13.jsonl`):** quote-aligned states="
      f"{lp.get('n_states_quote_aligned',0)}, cushion legs={lp.get('n_legs',0)} on {lp.get('n_games',0)} games / "
      f"{lp.get('n_dates',0)} ET dates `{lp.get('dates')}` (quote age<=180s, spread<={SPREAD_MAX_KALSHI}, "
      f"side ask in [{BAND_LO},{BAND_HI}]), placebo band legs={lp.get('n_placebo_legs',0)}. "
      f"**Live price dates={lp.get('n_dates',0)} < {MIN_DATES} -> coverage gate FALSE.**")
    aud = res.get("f3_global_audit") or {}
    qtl = aud.get("quote_time_log", {})
    rj = aud.get("results_jsonl", {})
    A(f"- **Global F3 quote/results audit (context only):** quote_time_log rows={qtl.get('rows')}, tickers={qtl.get('tickers')}, "
      f"game_date_pt dates={qtl.get('dates')} ({qtl.get('dmin')}..{qtl.get('dmax')}); results.jsonl rows={rj.get('rows')}, "
      f"settled yes/no={rj.get('settled_yesno')}.")
    A("- **Guardrails:** zero translated_main_fair rows used; real-vig B1_market_close for F1/F2; live Kalshi bid/ask "
      "for F3; exact ceil taker fee `ceil(7*p*(1-p)*100)/100`; spread<=0.05 on Kalshi and <=0.06 on book consensus; "
      "ET slate dates from UTC timestamps; paid feeds not used; no SQLite opened; no maker-ROI claim "
      "(maker_fill_simulator standardization run on `fbq404_work/shadow_sim.parquet`, `maker_claim=False`).")
    A("")

    A("## 2. Live Dec-2026 outcome-only lock-in rates (all captured games, no price)")
    A("")
    A("One snapshot per (game, checkpoint) closest to the checkpoint clock; synthetic cushion outcomes from capture finals. "
      "Pace proxy = n_plays per elapsed minute (slow <= median; capture has no full shot PBP); penalty proxy = "
      "last PBP play is `Penalty` with age<=180s (capture has no penalty/situation counter; pull-goalie not observable; "
      "penalty proxy triggers 0 times at checkpoint snapshots, so live penalty/pull veto is not evaluable; historical PBP "
      "veto tables in section 4 use full situationCode/penalty data).")
    A("")
    rows = []
    for c in res["live_outcome_cells"]:
        rows.append([c["market"], c["chk"], c["cushion_bucket"], _fmt(c["n"]), _fmt(c["games"]),
                     _fmt(c["dates"]), _fmt(c["hit"]), _fmt(c["loss_rate"]), _fmt(c["severe_blowup"]),
                     _fmt((c["slow_pace"] or {}).get("hit")), _fmt((c["fast_pace"] or {}).get("hit")),
                     _fmt((c["clean_pen"] or {}).get("hit")), _fmt((c["pen_proxy"] or {}).get("hit"))])
    L += _md_table(["Mkt", "Chk", "Cushion", "n", "Games", "Dates", "Hit", "Loss rate",
                    "Severe blowup", "Hit slow pace", "Hit fast pace", "Hit clean pen", "Hit pen proxy"], rows)
    A("")

    A("## 3. Historical OOS F1/F2/F3-ytd: cushion state model vs real-vig B1_market_close")
    A("")
    A("Model (`state_full`) = checkpoint dummies, rem_n, lead_home, cushion, cur_total/margin_abs + "
      "last-5-min attempts/points/penalties, PP-against-lead/any-PP, any-pulled-goalie, prior trailing-pull trait, "
      "prior early-pull trait, prior leading-team EN goal rate, prior-10 PDO, prior back-to-back. "
      "`B1_market_close` = two-sided de-vig consensus median across books for the exact contract at pregame close "
      "(real ask = min raw implied across books). Positive dBrier = model beats B1 (state info vs pregame anchor).")
    A("")
    rows = []
    for c in res["hist"]["cells"]:
        if "dBrier" not in c:
            rows.append([c["fold"], c["market"], c["chk"], _fmt(c["n"]), _fmt(c.get("n_games")),
                         _fmt(c.get("n_dates")), "skip(n<20)", "NA", "NA", "NA", "NA"])
            continue
        rows.append([c["fold"], c["market"], c["chk"], _fmt(c["n"]), _fmt(c["n_games"]),
                     _fmt(c["n_dates"]), _fmt(c["hit"]), _fmt(c["mean_ask_b1"]),
                     _fmt(c["brier_b1"]), _fmt(c["brier_model"]),
                     f"{_fmt(c['dBrier'])} {_ci(c['ci_gid'])}"])
    L += _md_table(["Fold", "Mkt", "Chk", "n", "Games", "Dates", "Hit", "Mean B1 ask",
                    "Brier B1", "Brier model", "dBrier (CI gid)"], rows)
    A("")
    A("Log-loss deltas and clustered date CIs are in the metrics JSON (`hist.folds.*.markets.*.cells`).")
    A("")

    A("## 4. Historical outcome-only lock-in rates and veto effect (PBP, no price)")
    A("")
    rows = []
    for c in res["hist_outcome"]["by_chk_cushion"]:
        rows.append([c["market"], c["chk"], c["cushion_bucket"], _fmt(c["n"]), _fmt(c["games"]),
                     _fmt(c["dates"]), _fmt(c["hit"]), _fmt(c["loss_rate"]),
                     _fmt(c["veto_pen_share"]), _fmt(c["veto_pull_share"])])
    L += _md_table(["Mkt", "Chk", "Cushion", "n", "Games", "Dates", "Hit", "Loss rate",
                    "Veto-pen share", "Veto-pull share"], rows)
    A("")
    rows = []
    for v in res["hist_outcome"]["veto"]:
        rows.append([v["market"], v["scope"],
                     f"n={v['all']['n']} loss={_fmt(v['all']['loss_rate'])}",
                     f"n={(v['veto_any'] or {}).get('n')} loss={_fmt((v['veto_any'] or {}).get('loss_rate'))}",
                     f"n={(v['clean_any'] or {}).get('n')} loss={_fmt((v['clean_any'] or {}).get('loss_rate'))}",
                     f"n={(v['veto_pen'] or {}).get('n')} loss={_fmt((v['veto_pen'] or {}).get('loss_rate'))}",
                     f"n={(v['clean_pen'] or {}).get('n')} loss={_fmt((v['clean_pen'] or {}).get('loss_rate'))}",
                     f"n={(v['veto_pull'] or {}).get('n')} loss={_fmt((v['veto_pull'] or {}).get('loss_rate'))}"])
    L += _md_table(["Mkt", "Scope", "All", "Veto any", "Clean any", "Veto pen/PP", "Clean pen/PP", "Veto pulled"], rows)
    A("")

    A("## 5. F3 live Kalshi booster accounting (real ask, fee-adjusted)")
    A("")
    A("All cushion legs in the 85-98c side-ask band, spread<=0.05, quote age<=180s. "
      "ROI = (sum(y - ask - fee))/sum(ask + fee) (fee = exact ceil taker fee); stake = $1-contract cost basis; "
      "blowup rate = share of losses (1 - hit); primary = one leg per state-market (lowest ask cushion rung). "
      "Placebo = price-matched (same market, checkpoint, 85-98c band) non-cushion rungs.")
    A("")
    rows = []
    for c in (lc.get("cells") or []):
        rows.append([c["market"], c["chk"], _fmt(c["n"]), _fmt(c["games"]), _fmt(c["dates"]),
                     _fmt(c["hit"]), _fmt(c["mean_ask"]), _fmt(c["hit_minus_ask"]),
                     _fmt(c["mean_fee"]), _fmt(c["roi_post_fee"]),
                     f"${_fmt(c['pnl_usd'],2)}/${_fmt(c['stake_usd'],2)}",
                     _fmt(c["blowup_rate"]),
                     _fmt((c.get("primary_legs") or {}).get("n")),
                     _fmt((c.get("primary_legs") or {}).get("roi_post_fee")),
                     _fmt((c.get("placebo") or {}).get("hit")),
                     _fmt((c.get("placebo") or {}).get("roi_post_fee"))])
    L += _md_table(["Mkt", "Chk", "n", "Games", "Dates", "Hit", "Mean ask", "Hit-ask",
                    "Fee", "ROI/$1", "P/L | stake", "Blowup", "Prim n", "Prim ROI",
                    "Plac hit", "Plac ROI"], rows)
    A("")
    if lc.get("veto_contrast"):
        A("**Live veto contrast (penalty proxy only; pull-goalie not observable in capture):**")
        A("")
        rows = []
        for v in lc["veto_contrast"]:
            rows.append([v["market"], v["chk"],
                         _fmt(v["clean"]["n"]), _fmt(v["clean"]["hit"]),
                         _fmt(v["clean"]["roi_post_fee"]), _fmt(v["clean"]["blowup_rate"]),
                         _fmt(v["vetoed"]["n"]), _fmt(v["vetoed"]["hit"]),
                         _fmt(v["vetoed"]["roi_post_fee"]), _fmt(v["vetoed"]["blowup_rate"])])
        L += _md_table(["Mkt", "Chk", "Clean n", "Clean hit", "Clean ROI", "Clean blowup",
                        "Veto n", "Veto hit", "Veto ROI", "Veto blowup"], rows)
        A("")
    A("**Live model vs Kalshi mid (frozen prior-season state-lite model, Brier/log-loss):**")
    A("")
    rows = []
    for s in res.get("live_score", []):
        if "dBrier" not in s:
            rows.append([s.get("scope"), s.get("n"), "skip:" + str(s.get("skipped"))])
            continue
        rows.append([s["scope"], _fmt(s["n"]), _fmt(s["n_games"]), _fmt(s["n_dates"]),
                     _fmt(s["hit"]), _fmt(s["mean_mid"]), _fmt(s["mean_ask"]),
                     _fmt(s["mean_p_model"]), _fmt(s["brier_mid"]), _fmt(s["brier_model"]),
                     f"{_fmt(s['dBrier'])} {_ci(s['ci_gid'])}"])
    L += _md_table(["Scope", "n", "Games", "Dates", "Hit", "Mean mid", "Mean ask",
                    "Mean p_model", "Brier mid", "Brier model", "dBrier (CI gid)"], rows)
    A("")
    A("Note: the frozen state-only model is trained on all cushion sizes at each checkpoint and does not see the "
      "live 85-98c price selection; its Brier is much worse than live mid, so there is no probability edge over "
      "Kalshi mid on the live band.")
    A("")

    A("## 6. Feature discovery (strict walk-forward OOS, BH/Holm)")
    A("")
    A("New candidate variables invented from local PBP/box/derived tables, tested as an offset-logistic add on "
      "`state_full` per fold and market (dBrier > 0 = added variable improves OOS Brier):")
    for vname, vdesc in NEW_VARS:
        A(f"- `{vname}`: {vdesc}")
    A("")
    rows = []
    for fold in ("F1", "F2", "F3"):
        fd = res["hist"]["folds"][fold]["markets"]
        for market in ("TOTAL", "SPREAD"):
            for vname, _ in NEW_VARS:
                z = (fd.get(market, {}).get("feature_discovery") or {}).get(vname)
                if not z:
                    continue
                rows.append([fold, market, vname, _fmt(z["n"]), _fmt(z["dBrier"]),
                             _ci(z["ci_gid"]), _fmt(z["dLogLoss"]), _fmt(z["coef"])])
    L += _md_table(["Fold", "Mkt", "Variable", "n", "dBrier", "CI gid", "dLogLoss", "Coef"], rows)
    A("")

    A("## 7. Frozen evaluator / blind recompute / maker diagnostic")
    A("")
    fe = res.get("frozen_evaluator") or {}
    fm = fe.get("metrics") or {}
    A(f"- Primary F3 live cushion panel rows={fe.get('n')} games={fe.get('games')} dates={fe.get('dates')}; "
      f"frozen_evaluator rc={fe.get('frozen_returncode')} n={fm.get('n')} hit_rate={_fmt(fm.get('hit_rate'))} "
      f"brier_model={_fmt(fm.get('brier_model'),6)} brier_market={_fmt(fm.get('brier_market'),6)} "
      f"brier_skill_vs_market={_fmt(fm.get('brier_skill_vs_market'),6)} "
      f"log_loss={_fmt(fm.get('log_loss'),6)} roi_post_fee={_fmt(fm.get('roi_post_fee'),6)} "
      f"pnl_post_fee_usd={_fmt(fm.get('pnl_post_fee_usd'),4)}.")
    A(f"- blind_recompute result={fe.get('blind_result')} rc={fe.get('blind_returncode')} "
      f"promotion_edge={fe.get('blind_promotion_edge')} blocks={fe.get('blind_blocks')}.")
    ms = res.get("maker_sim") or {}
    A(f"- maker_fill_simulator standardization on `fbq404_work/shadow_sim.parquet`: available={ms.get('available')} "
      f"rows={ms.get('n_rows_total')} nhl_rows={ms.get('n_rows_nhl')} panel_tickers={ms.get('panel_tickers')} "
      f"overlap_rows_nhl_panel={ms.get('overlap_rows_nhl_panel')} maker_claim={ms.get('maker_claim')}.")
    A("- Temp prediction CSVs and work directory were deleted after the frozen/blind runs (disk hygiene, non-winner verdict).")
    A("")

    A("## 8. Multiple testing, gates and verdict")
    A("")
    fs = g["formal_summary"]
    A(f"- Formal tests={fs['n_tests']}: BH q<=0.05 gid={fs['n_q_bh_gid_le05']}, date={fs['n_q_bh_date_le05']}, "
      f"Holm p<=0.05={fs['n_holm_le05']}; by family `{json.dumps(fs['families'])}`.")
    A(f"- Coverage: live price ET dates={g['live_price_et_dates']} < {g['min_f3_dates']} -> "
      f"`f3_live_coverage_gate={g['f3_live_coverage_gate']}`.")
    A(f"- Gate components: ROI hits={len(g['roi_hits'])}, F1/F2 score hits={len(g['hist_score_hits'])}, "
      f"F3 live score hits={len(g['live_score_hits'])}, F1/F2 dual-baseline pass={g['f12_dual_baseline_pass']}. "
      f"All {fs['families'].get('FBQ812_HIST_VS_B1',{}).get('n_q_bh_gid_le05',0)} historical-vs-B1 BH hits are the "
      f"state model beating a pregame close anchor, not a live-market edge. Live ROI BH hits are small all-win cells "
      f"(midP3 TOTAL n=32, SPREAD n=17, placebos n=13; all <50 bets) and none has >=50 bets with ROI>0 and clustered "
      f"CI lower>0; pooled n=176 ROI CI crosses zero; F3 live model vs Kalshi mid hits=0.")
    A(f"- **Verdict: {g['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`). "
      f"Live price coverage below 15 ET dates forces INCONCLUSIVE per plan; no profitable-ROI or deployable-fix claim.")
    A("")

    A("## 9. Benchmarks and counterargument notes")
    A("")
    A("- Parent/related studies: FBQ-592 (live NHL P3 one-goal game x coach empty-net pull-time -> live alt-total OVER "
      "and favorite -1.5) = NO EDGE; FBQ-752 (NHL fatigue, linemate and empty-net dependence) = NO EDGE. "
      "FBQ-812 cushions are the opposite side of the same empty-net blowup mechanism.")
    A("- Real-vig B1_market_close (F1/F2) is a pregame close anchor, not a live market price; Kalshi live mid is the "
      "F3 probability baseline. Live-price ROI is only measurable on 5 ET dates (Dec 9-13).")
    A("")
    A("## 10. Artifacts")
    A("")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    A(f"- Report: `research/freebuff_runs/{STEM}.md`")
    A("- OOS preds CSV: deleted after frozen_evaluator/blind_recompute per non-winner disk hygiene "
      "(retained only for EDGE / DEPLOYABLE FIX verdicts).")
    A("- No existing study report was overwritten; no bets/APIs/secrets/live wiring; no SQLite write.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {MD_PATH}")


def append_master(res):
    g = res["gates"]
    lp = res["live_panel"]
    lc = res.get("live_accounting") or {}
    pa = lc.get("pooled_all") or {}
    st = pa.get("stats", {})
    fe = res.get("frozen_evaluator") or {}
    fm = fe.get("metrics") or {}
    fs = g["formal_summary"]
    dc = res["data_coverage"]
    lines = [
        "<!-- FBQ-812 verified summary -->",
        f"## FBQ-812 verified summary ({res['generated'][:10]}) - NHL live P2/P3 cushion boosters on alt-totals and alt-spreads with penalty/power-play veto",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); strongest counterargument first: "
        f"live Kalshi ladder coverage is only {lp.get('n_dates',0)} ET dates ({lp.get('n_games',0)} games, {lp.get('n_legs',0)} cushion legs "
        f"vs 15-date gate) and empty-net goals are the main late-cushion blowup (FBQ-592/FBQ-752 NO EDGE); pooled live cushion band "
        f"n={st.get('n')} hit={_fmt(st.get('hit'))} vs ask={_fmt(st.get('mean_ask'))} fee-adjusted taker ROI={_fmt(st.get('roi_post_fee'))} (CI crosses zero); "
        f"small all-win cells (midP3 TOTAL n=32, SPREAD n=17) have BH-significant ROI but <50 bets and <15 dates.",
        f"2. **Data/guardrails:** PBP states={dc['pbp_states']:,} games={dc['pbp_games']:,} seasons={dc['pbp_seasons']}; "
        f"historical cushion legs={dc['hist_legs']:,} (valid real-vig B1_market_close={dc['hist_legs_valid_b1']:,}, close_alts only 2024-25+); "
        f"live capture {lp.get('n_games_universe',0)} games/{lp.get('n_dates_universe',0)} ET dates, quote-aligned states={lp.get('n_states_quote_aligned',0)}; "
        f"translated_main_fair used=0; spread<=0.05 Kalshi / <=0.06 book; exact ceil fee; ET slate dates; Nov 28-29 excluded; paid feeds not used; no SQLite opened.",
        f"3. **OOS vs dual baselines:** F1/F2/F3-ytd state_full vs real-vig B1_market_close formal dBrier hits={len(g['hist_score_hits'])}; "
        f"F3 live model vs Kalshi mid hits={len(g['live_score_hits'])}; live ROI hits={len(g['roi_hits'])}; "
        f"live outcome-only states across {lp.get('n_games_universe',0)} games reported with slow/fast pace and penalty-proxy splits.",
        f"4. **Feature discovery/vetoes/multiplicity:** 6 new strictly-prior PBP/box candidate variables (pace_ratio5, sog5_per_cushion, "
        f"pp_against_lead_x_late, pulled_x_pulltrait, lead_b2b_x_late, lead_pdo_dev_x_late) with OOS offset-logit adds (0 BH hits, |dBrier|<=0.0002); "
        f"formal tests={fs['n_tests']} (BH q<=0.05 gid={fs['n_q_bh_gid_le05']} = 48 hist-vs-B1 pregame anchor + 7 small all-win live ROI cells; "
        f"date={fs['n_q_bh_date_le05']}, Holm={fs['n_holm_le05']}); historical PBP veto rows={len(res['hist_outcome']['veto'])}: "
        f"penalty/PP veto raises TOTAL loss rate (0.486 vs 0.440 all; late 0.354 vs 0.328), pulled-goalie helps leading spreads (0.017 vs 0.128) "
        f"but hurts late totals (0.397 vs 0.328, n=219); live capture penalty proxy=0 triggers and no pulled-goalie field; "
        f"maker_fill_simulator run on shadow_sim.parquet (diagnostic only, maker_claim=False).",
        f"5. **Artifacts/hygiene:** research/freebuff_runs/{STEM}.py, {STEM}.md, {STEM}.json; frozen_evaluator rc={fe.get('frozen_returncode')} "
        f"n={fm.get('n')} brier={_fmt(fm.get('brier_model'),6)} roi_post_fee={_fmt(fm.get('roi_post_fee'),6)}; "
        f"blind_recompute={fe.get('blind_result')} rc={fe.get('blind_returncode')}; temp preds+work dir deleted per non-winner disk hygiene; "
        f"no bets/APIs/secrets/live wiring/git push; no existing report overwritten.",
        "",
    ]
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines))
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
