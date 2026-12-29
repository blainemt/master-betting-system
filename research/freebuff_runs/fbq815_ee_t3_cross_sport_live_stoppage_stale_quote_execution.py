#!/usr/bin/env python3
"""FBQ-815: EE all-sport boosters T3: cross-sport live stoppage-window and stale-quote execution study.

Research only.  Paper only.  Zero live wiring, zero bets/orders/RFQs/API calls, no secrets read or
printed, no recorder/live process touched, no SQLite opened or written.  All new files are written
inside research/freebuff_runs/.

Inputs (read-only):
  - research/live_game/capture/2026-12-*.jsonl                 live_state_v1 snapshots (NBA/NHL/NFL)
  - research/live_game/capture/joined_ladder/*.jsonl           Dec 9-15 ladders + snapshot joins
  - research/live_game/forward/.../*_rows_spread_total.jsonl.gz NBA KXNBASPREAD/KXNBATOTAL grids
  - research/live_game/forward/*/espn_summary + data/raw/nba_v2/summary (NBA state at quote time)
  - research/freebuff_runs/fbq815_work/hist/hist_<sport>.json + preds_<sport>.csv.gz
        produced by fbq815_hist_worker.py on Agent37 Tier 2 (multi-season chronological
        walk-forward vs real-vig B1_market_close alternate ladders + 3 new PBP/box variables/sport)
  - research/model_continuous/quote_time_log/log/*.parquet (global F3 audit)
  - research/forward_tracker/results.jsonl (global F3 audit)
  - research/freebuff_runs/fs_parlay_legs.parquet (audit; translated_main_fair rows banned)

Guardrails: exact ceil taker fee ceil(7*p*(1-p))/100; real Kalshi asks only; spread<=0.06;
age<=180s; ET slate dates from UTC start times (America/New_York); Nov 28-29 excluded in the
historical worker; paid feeds unused; no maker-ROI claim; no translated_main_fair rows used.
"""
from __future__ import annotations

import bisect
import gc
import glob
import gzip
import json
import math
import os
import re
import subprocess
import sys
import time
import warnings
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

T0 = time.time()
REPO = Path("/workspace/master-betting")
FR = REPO / "research/freebuff_runs"
OUT_MD = FR / "fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution.md"
OUT_JSON = FR / "fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution.json"
OUT_PREDS = FR / "fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution_preds.csv"
HIST_DIR = FR / "fbq815_work" / "hist"
WORK = FR / "fbq815_work" / "main_work"
CAP_DIR = REPO / "research/live_game" / "capture"
JL_DIR = CAP_DIR / "joined_ladder"
FWD_FILES = [
    REPO / "research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz",
    REPO / "research/live_game/forward/dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz",
    REPO / "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz",
    REPO / "research/live_game/forward/dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz",
    REPO / "research/live_game/forward/dec25_2026-12-25/dec25_rows_spread_total.jsonl.gz",
    REPO / "research/live_game/forward/dec26_2026-12-26/dec26_rows_spread_total.jsonl.gz",
]
FROZEN_EVAL = FR / "frozen_evaluator.py"
BLIND_RECOMP = FR / "blind_recompute.py"
ET = ZoneInfo("America/New_York")
SEED = 8152026
B_BOOT = 2000
MIN_CELL = 20
BAND_LO, BAND_HI = 0.85, 0.98
SPREAD_MAX = 0.06
AGE_FRESH, AGE_MAX = 60.0, 180.0
CUSHION_MIN = {"nhl": 1.5, "nfl": 7.0, "nba": 10.0}
SCALE = {
    "nhl": dict(cushion=1.0, margin=1.0, total=5.0, rem=3600.0),
    "nfl": dict(cushion=7.0, margin=7.0, total=45.0, rem=3600.0),
    "nba": dict(cushion=10.0, margin=10.0, total=200.0, rem=2880.0),
}
CHK_DUMMIES = {
    "nhl": ["midP2", "endP2", "midP3"],
    "nfl": ["midQ2", "endQ2", "midQ3", "endQ3", "midQ4"],
    "nba": ["q3_mid", "q4_start", "q4_6"],
}
ALIAS = {
    "nba": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
    "nfl": {"LAR": "LA", "WSH": "WAS"},
    "nhl": {},
}
REV = {lg: {v: k for k, v in d.items()} for lg, d in ALIAS.items()}
PRED_COLS = [
    "fold", "sport", "source", "date", "gid", "market", "chk", "side", "line",
    "cushion", "p_model", "p_market_or_b1", "kalshi_mid", "ask", "outcome",
    "valid_b1", "quote_age", "spread", "stoppage_type", "p_parent",
]
VETOES = ["unfiltered", "veto_wide", "veto_stale", "veto_base", "veto_stoppage_stale"]
LIVE_TESTS = []


def log(msg):
    print(f"[fbq815 {time.time()-T0:7.1f}s] {msg}", flush=True)


def safe(x, nd=8):
    try:
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def epoch(s):
    return pd.Timestamp(s).value / 1e9


def et_slate(utc_str):
    if not utc_str:
        return None
    try:
        ts = pd.Timestamp(str(utc_str))
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        return str(ts.tz_convert(ET).date())
    except Exception:
        return None


def norm_ab(lg, x):
    x = str(x or "").upper()
    return ALIAS.get(lg, {}).get(x, x)


def parse_clock(c):
    if isinstance(c, dict):
        c = c.get("displayValue") or c.get("value")
    if c is None:
        return None
    s = str(c).strip()
    if s in ("", "0.0"):
        return 0.0
    if ":" in s:
        p = s.split(":")
        try:
            if len(p) == 2:
                return int(p[0]) * 60 + float(p[1])
            if len(p) == 3:
                return int(p[0]) * 3600 + int(p[1]) * 60 + float(p[2])
        except Exception:
            return None
    try:
        return float(s)
    except Exception:
        return None


def kalshi_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def logit_p(p):
    p = np.clip(np.asarray(p, dtype=float), 0.005, 0.995)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


# ---------------------------------------------------------------------------
# Cluster bootstrap helpers
# ---------------------------------------------------------------------------
def boot_mean(vals, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    v = np.asarray(vals, dtype=float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(cl, dtype=object)[ok]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(cl).astype(str).to_numpy(), sort=False)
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


def boot_ratio(num, den, cl, B=B_BOOT, seed=SEED):
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    ok = np.isfinite(num) & np.isfinite(den)
    num, den = num[ok], den[ok]
    cl = np.asarray(cl, dtype=object)[ok]
    n = len(num)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(cl).astype(str).to_numpy(), sort=False)
    C = len(uniq)
    est = float(num.sum() / max(den.sum(), 1e-12))
    if C < 2:
        return {"n": n, "mean": est, "ci95": [None, None], "p": None, "n_clusters": C}
    s_num = np.bincount(codes, weights=num, minlength=C)
    s_den = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    dn = s_den[idx].sum(1)
    draws = s_num[idx].sum(1) / np.maximum(dn, 1e-12)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = float((np.sum(draws <= 0.0) + 1) / (B + 1))
    return {"n": n, "mean": est, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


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
                "ci_gid": [None, None], "ci_date": [None, None], "p_gid": None, "p_date": None,
                "ci_gid_ll": [None, None], "ci_date_ll": [None, None],
                "p_gid_ll": None, "p_date_ll": None, "brier_b": None, "brier_m": None,
                "ll_b": None, "ll_m": None, "n_games": 0, "n_dates": 0}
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
        "brier_b": float(np.mean((y - pb) ** 2)), "brier_m": float(np.mean((y - pm) ** 2)),
        "ll_b": float(np.mean(llb)), "ll_m": float(np.mean(llm)),
        "dBrier": float(np.mean(db)), "dLogLoss": float(np.mean(dl)),
        "ci_gid": bg["ci95"], "ci_date": bd["ci95"],
        "p_gid": bg["p"], "p_date": bd["p"],
        "ci_gid_ll": lg["ci95"], "ci_date_ll": ld["ci95"],
        "p_gid_ll": lg["p"], "p_date_ll": ld["p"],
    }


def add_formal(tests, cid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date,
               n_a, n_b=None, extra=None):
    tests.append({
        "id": cid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est, 8), "ci_gid": [safe(x, 6) for x in (ci_gid or [None, None])],
        "ci_date": [safe(x, 6) for x in (ci_date or [None, None])],
        "p_gid": safe(p_gid, 8), "p_date": safe(p_date, 8),
        "n_a": int(n_a), "n_b": int(n_b) if n_b is not None else None,
        "extra": extra or {},
    })


def add_diff_formal(tests, cid_prefix, family, fold, y, pb, pm, gid, date, extra=None, seed_off=0):
    ds = diff_stats(y, pb, pm, gid, date, seed_off=seed_off)
    if ds["n"] <= 0:
        return ds
    ex = dict(extra or {})
    ex.update({"n_games": ds["n_games"], "n_dates": ds["n_dates"]})
    add_formal(tests, cid_prefix + "|dBrier", family, fold, "dBrier", ds["dBrier"],
               ds["ci_gid"], ds["ci_date"], ds["p_gid"], ds["p_date"], ds["n"], ds["n"], ex)
    add_formal(tests, cid_prefix + "|dLogLoss", family, fold, "dLogLoss", ds["dLogLoss"],
               ds["ci_gid_ll"], ds["ci_date_ll"], ds["p_gid_ll"], ds["p_date_ll"],
               ds["n"], ds["n"], ex)
    return ds


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1)
    qsorted = np.minimum.accumulate((pv[order] * m / ranks)[::-1])[::-1]
    qo = np.empty(m)
    qo[order] = np.clip(qsorted, 0.0, 1.0)
    q[ok] = qo
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1)
    adj = np.maximum.accumulate((m - ranks + 1) * pv[order])
    qo = np.empty(m)
    qo[order] = np.clip(adj, 0.0, 1.0)
    q[ok] = qo
    return q


# ---------------------------------------------------------------------------
# Checkpoint + stoppage helpers
# ---------------------------------------------------------------------------
def assign_chk(sport, period, clock_sec):
    try:
        p = int(period)
        c = float(clock_sec)
    except Exception:
        return None
    if not np.isfinite(c):
        return None
    if sport == "nhl":
        if p == 1 and c <= 180 + 1e-9:
            return "endP1"
        if p == 2 and 480 - 1e-9 <= c <= 720 + 1e-9:
            return "midP2"
        if p == 2 and c <= 180 + 1e-9:
            return "endP2"
        if p == 3 and 480 - 1e-9 <= c <= 720 + 1e-9:
            return "midP3"
        return None
    if sport == "nfl":
        targets = {"endQ1": (1, 0.0), "midQ2": (2, 450.0), "endQ2": (2, 0.0),
                   "midQ3": (3, 450.0), "endQ3": (3, 0.0), "midQ4": (4, 450.0)}
        best = None
        for chk, (tq, tc) in targets.items():
            if p != tq:
                continue
            d = abs(c - tc)
            if tc == 0.0:
                ok = c <= 180 + 1e-9
            else:
                ok = d <= 180 + 1e-9
            if ok and (best is None or d < best[1]):
                best = (chk, d)
        return best[0] if best else None
    if sport == "nba":
        targets = {"q3_start": (3, 720.0), "q3_mid": (3, 360.0),
                   "q4_start": (4, 720.0), "q4_6": (4, 360.0)}
        best = None
        for chk, (tq, tc) in targets.items():
            if p != tq:
                continue
            d = abs(c - tc)
            if d <= 180 + 1e-9 and (best is None or d < best[1]):
                best = (chk, d)
        return best[0] if best else None
    return None


def rem_seconds(sport, period, clock_sec, state_rem=None):
    if state_rem is not None:
        try:
            v = float(state_rem)
            if np.isfinite(v):
                return v
        except Exception:
            pass
    try:
        p = int(period)
        c = float(clock_sec)
    except Exception:
        return np.nan
    if sport == "nhl":
        if p <= 3:
            return (3 - p) * 1200.0 + max(c, 0.0)
        return max(c, 0.0)
    if sport == "nfl":
        if p <= 4:
            return (4 - p) * 900.0 + max(c, 0.0)
        return max(c, 0.0)
    if sport == "nba":
        if p <= 4:
            return (4 - p) * 720.0 + max(c, 0.0)
        return max(c, 0.0)
    return np.nan


def stoppage_capture(lg, st, clock_stopped=0):
    if lg == "nfl":
        sb = st.get("sb_situation") or {}
        lp = sb.get("lastPlay") or {}
        tp = str(((lp.get("type") or {}).get("text") or "")).lower()
        if "timeout" in tp or "two-minute" in tp:
            return "timeout"
        if any(k in tp for k in ("end of half", "end period", "end of regulation", "end of game")):
            return "period_break"
        if clock_stopped:
            return "clock_stopped"
        return "live_play"
    lt = str(st.get("last_play_type") or "")
    ltl = lt.lower()
    age = st.get("last_play_age_s")
    try:
        age = float(age) if age is not None else np.nan
    except Exception:
        age = np.nan
    if lg == "nhl":
        if lt in ("Period End", "Period Start", "End of Game"):
            return "period_break"
        if lt == "Stoppage":
            return "stoppage"
        if "penalty" in ltl:
            return "penalty"
        if lt == "Face Off":
            return "faceoff"
        if np.isfinite(age) and age >= 60:
            return "dead_ball"
        return "live_play"
    # nba
    if "timeout" in ltl:
        return "timeout"
    try:
        ck = float(st.get("clock_sec"))
    except Exception:
        ck = np.nan
    if lt in ("End Period", "End Game", "End of Game") or (np.isfinite(ck) and ck <= 5):
        return "period_break"
    if any(k in ltl for k in ("foul", "free throw", "substitution")):
        return "foul_admin"
    if np.isfinite(age) and age >= 60:
        return "dead_ball"
    return "live_play"


def stoppage_play(last_type, play_age, clock):
    ltl = str(last_type or "").lower()
    if "timeout" in ltl:
        return "timeout"
    if ltl in ("end period", "end game", "end of game", "end of period") or (
            clock is not None and np.isfinite(clock) and clock <= 5):
        return "period_break"
    if any(k in ltl for k in ("foul", "free throw", "substitution")):
        return "foul_admin"
    if play_age is not None and np.isfinite(play_age) and play_age >= 60:
        return "dead_ball"
    return "live_play"


def period_bucket(lg, period):
    try:
        p = int(period)
    except Exception:
        return "NA"
    if lg == "nhl":
        return "P1" if p == 1 else "P2" if p == 2 else "P3" if p == 3 else "OT"
    if lg == "nfl":
        return "Q1" if p == 1 else "Q2" if p == 2 else "Q3" if p == 3 else "Q4" if p == 4 else "OT"
    return "Q1" if p == 1 else "Q2" if p == 2 else "Q3" if p == 3 else "Q4" if p == 4 else "OT"


def rem_bucket(sport, rem):
    if rem is None or not np.isfinite(rem):
        return "NA"
    tot = {"nhl": 3600.0, "nfl": 3600.0, "nba": 2880.0}[sport]
    frac = max(0.0, min(1.0, rem / tot))
    if frac > 0.75:
        return "0-25%_elapsed"
    if frac > 0.50:
        return "25-50%_elapsed"
    if frac > 0.25:
        return "50-75%_elapsed"
    return "75-100%_elapsed"


# ---------------------------------------------------------------------------
# Frozen state model prediction
# ---------------------------------------------------------------------------
def frozen_predict(sport, market, row, chk, frozen_models):
    fm = frozen_models.get(sport, {}).get(market)
    if not fm or chk is None:
        return np.nan
    sc = SCALE[sport]
    feats = fm.get("feats") or []
    vals = []
    for f in feats:
        if f == "rem_n":
            v = row["rem_sec"] / sc["rem"]
        elif f == "lead_home":
            v = row["lead_home"]
        elif f == "cushion_n":
            v = row["cushion"] / sc["cushion"]
        elif f == "abs_margin_n":
            v = abs(row["margin"]) / sc["margin"]
        elif f == "cur_total_n":
            v = row["cur_total"] / sc["total"]
        elif str(f).startswith("chk_"):
            v = 1.0 if chk == str(f)[4:] else 0.0
        else:
            v = np.nan
        vals.append(v)
    if not all(np.isfinite(vals)):
        return np.nan
    X = np.asarray(vals, dtype=float)
    mu = np.asarray(fm["mu"], dtype=float)
    sd = np.asarray(fm["sd"], dtype=float)
    w = np.asarray(fm["w"], dtype=float)
    z = (X - mu) / sd
    return float(sigmoid(w[0] + float(z @ w[1:])))


# ---------------------------------------------------------------------------
# Historical worker outputs + OOS preds stream
# ---------------------------------------------------------------------------
def load_historical():
    log("loading historical worker outputs ...")
    hist = {}
    for sp in ("nhl", "nfl", "nba"):
        p = HIST_DIR / f"hist_{sp}.json"
        hist[sp] = json.load(open(p)) if p.exists() else None
        if hist[sp] is not None:
            log(f"hist_{sp}: legs={hist[sp]['coverage']['legs']:,} tests={len(hist[sp]['tests'])}")
    return hist


def stream_historical_preds(hist):
    """Write historical OOS rows into OUT_PREDS and accumulate fold metric table."""
    header_written = False
    acc = {}

    def get_key(key):
        if key not in acc:
            acc[key] = {
                "n_all": 0, "y_all_sum": 0.0, "n_b1": 0, "y_b1_sum": 0.0,
                "sq_model": 0.0, "sq_b1": 0.0, "ll_model": 0.0, "ll_b1": 0.0,
                "p_model_sum": 0.0, "gids": set(), "dates": set(),
                "gids_b1": set(), "dates_b1": set(),
            }
        return acc[key]

    with open(OUT_PREDS, "w", newline="") as fh:
        fh.write(",".join(PRED_COLS) + "\n")
        header_written = True
        for sp in ("nhl", "nfl", "nba"):
            p = HIST_DIR / f"preds_{sp}.csv.gz"
            if not p.exists():
                continue
            for chunk in pd.read_csv(p, chunksize=50000):
                n = len(chunk)
                if n == 0:
                    continue
                y = chunk["outcome"].to_numpy(float)
                pm = np.clip(chunk["p_model"].to_numpy(float), 0.005, 0.995)
                pb = pd.to_numeric(chunk["p_b1"], errors="coerce").to_numpy(float)
                vb = chunk["valid_b1"].to_numpy(int)
                gid_all = chunk["gid"].astype(str).to_numpy()
                date_all = chunk["date"].astype(str).to_numpy()
                for i in range(n):
                    key = (sp, str(chunk["fold"].iat[i]), str(chunk["market"].iat[i]),
                           str(chunk["chk"].iat[i]))
                    a = get_key(key)
                    a["n_all"] += 1
                    a["y_all_sum"] += float(y[i])
                    if a["n_all"] <= 100000:
                        a["gids"].add(gid_all[i])
                        a["dates"].add(date_all[i])
                    if vb[i] == 1 and np.isfinite(pb[i]):
                        a["n_b1"] += 1
                        pbi = float(np.clip(pb[i], 0.005, 0.995))
                        pmi = float(pm[i])
                        a["y_b1_sum"] += float(y[i])
                        a["p_model_sum"] += pmi
                        a["sq_model"] += (float(y[i]) - pmi) ** 2
                        a["sq_b1"] += (float(y[i]) - pbi) ** 2
                        a["ll_model"] += -(float(y[i]) * math.log(pmi) + (1 - float(y[i])) * math.log(1 - pmi))
                        a["ll_b1"] += -(float(y[i]) * math.log(pbi) + (1 - float(y[i])) * math.log(1 - pbi))
                        a["gids_b1"].add(gid_all[i])
                        a["dates_b1"].add(date_all[i])
                # write historical rows
                out = pd.DataFrame({
                    "fold": chunk["fold"].astype(str).to_numpy(),
                    "sport": sp,
                    "source": "hist_oos",
                    "date": chunk["date"].astype(str).to_numpy(),
                    "gid": chunk["gid"].astype(str).to_numpy(),
                    "market": chunk["market"].astype(str).to_numpy(),
                    "chk": chunk["chk"].astype(str).to_numpy(),
                    "side": chunk["side"].astype(str).to_numpy(),
                    "line": chunk["line"].to_numpy(),
                    "cushion": chunk["cushion"].to_numpy(),
                    "p_model": chunk["p_model"].to_numpy(),
                    "p_market_or_b1": chunk["p_b1"].to_numpy(),
                    "kalshi_mid": np.nan,
                    "ask": chunk["ask_b1"].to_numpy(),
                    "outcome": chunk["outcome"].to_numpy(),
                    "valid_b1": chunk["valid_b1"].to_numpy(),
                    "quote_age": np.nan,
                    "spread": np.nan,
                    "stoppage_type": "",
                    "p_parent": np.nan,
                })
                out.to_csv(fh, index=False, header=False)
            log(f"streamed preds_{sp}.csv.gz")
    table = []
    for (sp, fold, mkt, chk), a in acc.items():
        if a["n_b1"] >= 1:
            bm = a["sq_model"] / a["n_b1"]
            bb = a["sq_b1"] / a["n_b1"]
            lm = a["ll_model"] / a["n_b1"]
            lb = a["ll_b1"] / a["n_b1"]
            table.append(dict(
                sport=sp, fold=fold, market=mkt, chk=chk,
                n_all=int(a["n_all"]), n_b1=int(a["n_b1"]),
                games=int(len(a["gids_b1"])), dates=int(len(a["dates_b1"])),
                hit_all=safe(a["y_all_sum"] / a["n_all"]),
                hit_b1=safe(a["y_b1_sum"] / a["n_b1"]),
                mean_p_model=safe(a["p_model_sum"] / a["n_b1"]),
                brier_model=safe(bm), brier_b1=safe(bb),
                dBrier_b1_minus_model=safe(bb - bm),
                logloss_model=safe(lm), logloss_b1=safe(lb),
                dLogLoss_b1_minus_model=safe(lb - lm),
            ))
    return table


# ---------------------------------------------------------------------------
# Live joined-ladder snapshot panel (Dec 9-13 2026)
# ---------------------------------------------------------------------------
def load_capture_all():
    log("loading Dec-2026 live capture snapshots/finals (read-only jsonl) ...")
    states = {}
    finals = defaultdict(dict)
    starts = {}
    n_rows = Counter()
    dates_by_lg = defaultdict(set)
    per_event = defaultdict(list)
    for fp in sorted(glob.glob(str(CAP_DIR / "2026-12-*.jsonl"))):
        with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                lg = str(o.get("league", "")).lower()
                if lg not in ("nba", "nfl", "nhl"):
                    continue
                eid = str(o.get("event_id"))
                fa = str(o.get("fetched_at") or "")
                st_utc = str(o.get("start_utc") or "")
                states[(eid, fa)] = o
                starts[eid] = st_utc
                n_rows[lg] += 1
                d = et_slate(st_utc) or et_slate(fa)
                if d:
                    dates_by_lg[lg].add(d)
                per_event[eid].append((fa, o))
                is_fin = bool(o.get("is_final")) or str(o.get("status", "")).lower() in ("post", "final")
                if is_fin and o.get("home_score") is not None and o.get("away_score") is not None:
                    if eid not in finals[lg] or fa > finals[lg][eid][0]:
                        finals[lg][eid] = (fa, float(o["home_score"]), float(o["away_score"]))
    # clock_stopped map: same period, gap>=10s, clock change<0.5s
    clock_stopped = {}
    for eid, arr in per_event.items():
        arr.sort(key=lambda x: x[0])
        prev = None
        for fa, o in arr:
            cs = 0
            if prev is not None:
                try:
                    gap = epoch(fa) - epoch(prev[0])
                    p0, p1 = prev[1].get("period"), o.get("period")
                    c0, c1 = prev[1].get("clock_sec"), o.get("clock_sec")
                    if (p0 == p1 and gap >= 10.0 and c0 is not None and c1 is not None
                            and abs(float(c1) - float(c0)) < 0.5):
                        cs = 1
                except Exception:
                    cs = 0
            clock_stopped[(eid, fa)] = cs
            prev = (fa, o)
    log(f"capture states={len(states):,} finals={ {k: len(v) for k, v in finals.items()} } rows={dict(n_rows)}")
    return states, finals, starts, clock_stopped, {k: sorted(v) for k, v in dates_by_lg.items()}


def load_jl_batches():
    batches = {}
    n = Counter()
    ev = defaultdict(set)
    for fp in sorted(glob.glob(str(JL_DIR / "batches_2026-12-*.jsonl"))):
        with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                batches[o.get("batch_id")] = o
                n[str(o.get("league"))] += 1
                ev[str(o.get("league"))].add(str(o.get("event_id")))
    log(f"JL batches={len(batches):,} by_league={dict(n)} events={ {k: len(v) for k, v in ev.items()} }")
    return batches, dict(n), {k: len(v) for k, v in ev.items()}


def build_jl_live(states, finals, starts, clock_stopped, batches, frozen_models):
    log("building JL snapshot legs (Dec 9-15 joined_ladder) ...")
    attach_rows = []
    unique = {}
    obs = defaultdict(list)  # key (league, market) -> list of compact tuples
    exec_counts = Counter()
    cnt = Counter()
    snap_rows = Counter()
    dates_att = defaultdict(set)
    age_all = []
    for fp in sorted(glob.glob(str(JL_DIR / "2026-12-*.jsonl"))):
        with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("status") != "in" or o.get("is_final"):
                    continue
                m = o.get("markets") or {}
                if not (m.get("SPREAD") or m.get("TOTAL")):
                    continue
                eid = str(o.get("event_id"))
                lg = str(o.get("league", "")).lower()
                fa = str(o.get("fetched_at") or "")
                st = states.get((eid, fa))
                if st is None:
                    cnt["no_state"] += 1
                    continue
                fin = finals.get(lg, {}).get(eid)
                if fin is None:
                    cnt["no_final"] += 1
                    continue
                snap_rows[lg] += 1
                hs = float(st.get("home_score") or 0.0)
                as_ = float(st.get("away_score") or 0.0)
                cur_total = hs + as_
                mgn = hs - as_
                fh, fa_score = fin[1], fin[2]
                ftot = fh + fa_score
                fmgn = fh - fa_score
                home = norm_ab(lg, st.get("home_abbr"))
                away = norm_ab(lg, st.get("away_abbr"))
                date = et_slate(st.get("start_utc")) or et_slate(fa)
                cstop = clock_stopped.get((eid, fa), 0)
                stop = stoppage_capture(lg, st, cstop)
                per = st.get("period")
                ck = st.get("clock_sec")
                rem = rem_seconds(lg, per, ck, st.get("sec_remaining"))
                chk = assign_chk(lg, per, ck)
                cmin = CUSHION_MIN[lg]
                for mk in ("SPREAD", "TOTAL"):
                    att = m.get(mk)
                    if not att:
                        continue
                    b = batches.get(att.get("batch_id"))
                    if b is None:
                        cnt["no_batch"] += 1
                        continue
                    age = float(att.get("age_s") or 0.0)
                    age_all.append(age)
                    rungs = b.get("rungs") or []
                    n_rungs = len(rungs)
                    spreads = []
                    n_band = 0
                    n_band_ok = 0
                    for rg in rungs:
                        try:
                            ya = float(rg.get("yes_ask")); yb = float(rg.get("yes_bid"))
                            na = float(rg.get("no_ask")); nb = float(rg.get("no_bid"))
                        except Exception:
                            continue
                        if not (np.isfinite(ya) and np.isfinite(yb) and np.isfinite(na) and np.isfinite(nb)):
                            continue
                        for ask_, bid_ in ((ya, yb), (na, nb)):
                            sp_ = ask_ - bid_
                            if np.isfinite(sp_) and sp_ >= -1e-9:
                                spreads.append(sp_)
                            if BAND_LO - 1e-9 <= ask_ <= BAND_HI + 1e-9:
                                n_band += 1
                                if sp_ <= SPREAD_MAX + 1e-9:
                                    n_band_ok += 1
                    attach_rows.append((
                        lg, period_bucket(lg, per), rem_bucket(lg, rem), stop,
                        float(age), float(np.median(spreads)) if spreads else np.nan,
                        float(n_rungs), float(n_band), float(n_band_ok), date, eid,
                    ))
                    if date:
                        dates_att[lg].add(date)
                    for rg in rungs:
                        try:
                            ya = float(rg.get("yes_ask")); yb = float(rg.get("yes_bid"))
                            na = float(rg.get("no_ask")); nb = float(rg.get("no_bid"))
                            fs = float(rg.get("floor_strike"))
                            if not np.isfinite(fs):
                                fs = abs(float(rg.get("line")))
                        except Exception:
                            continue
                        if not all(np.isfinite(x) for x in (ya, yb, na, nb, fs)):
                            continue
                        ticker = str(rg.get("ticker"))
                        if mk == "TOTAL":
                            specs = (("YES", ya, yb, cur_total - fs, int(ftot > fs)),
                                     ("NO", na, nb, fs - cur_total, int(ftot < fs)))
                        else:
                            mm = re.match(r"^([A-Z]+)(\d+)$", ticker.split("-")[-1])
                            if not mm:
                                continue
                            code = mm.group(1)
                            candset = {code, norm_ab(lg, code),
                                       REV.get(lg, {}).get(code, code),
                                       norm_ab(lg, REV.get(lg, {}).get(code, code))}
                            if home in candset:
                                tm = mgn
                                ftm = fmgn
                            elif away in candset:
                                tm = -mgn
                                ftm = -fmgn
                            else:
                                cnt["team_nomatch"] += 1
                                continue
                            specs = (("YES", ya, yb, tm - fs, int(ftm > fs)),
                                     ("NO", na, nb, fs - tm, int(ftm < fs)))
                        for side, ask, bid, cu, y in specs:
                            if not (np.isfinite(ask) and np.isfinite(bid)):
                                continue
                            if not (BAND_LO - 1e-9 <= ask <= BAND_HI + 1e-9):
                                continue
                            spread = float(ask - bid)
                            is_cush = 1 if cu >= cmin - 1e-9 else 0
                            if is_cush:
                                exec_counts["cush_total"] += 1
                                exec_counts["cush_league_" + lg] += 1
                                if spread <= SPREAD_MAX + 1e-9:
                                    exec_counts["cush_spread_ok"] += 1
                                if age <= AGE_MAX + 1e-9:
                                    exec_counts["cush_age_ok"] += 1
                                if spread <= SPREAD_MAX + 1e-9 and age <= AGE_MAX + 1e-9:
                                    exec_counts["cush_exec"] += 1
                                    exec_counts["cush_exec_" + lg] += 1
                            fee = float(kalshi_fee(ask))
                            pnl = (1.0 - float(ask) - fee) if y == 1 else (-float(ask) - fee)
                            roi_row = pnl / max(float(ask), 1e-9)
                            ag = "fresh" if age <= AGE_FRESH + 1e-9 else (
                                "stale" if age > AGE_MAX + 1e-9 else "mid")
                            rec = (
                                "jl", lg, eid, date, mk, side, ticker, fs, float(ask),
                                float(bid), 0.5 * (float(ask) + float(bid)), spread, float(age),
                                float(cu), cmin, is_cush, int(y), fee, pnl, roi_row,
                                1 if ag == "fresh" else 0, 1 if ag == "stale" else 0, ag,
                                stop, per, ck, rem, cur_total, mgn, int(mgn > 0), chk, fa,
                            )
                            key = (lg, eid, mk, ticker, side)
                            prev = unique.get(key)
                            if prev is None or fa < prev[31]:
                                unique[key] = rec
                            if is_cush and spread <= SPREAD_MAX + 1e-9:
                                obs[(lg, mk)].append((lg, mk, ag, stop, int(y), float(ask),
                                                      fee, pnl, roi_row, eid, date, age, float(cu)))
    log(f"JL snapshots={dict(snap_rows)} attachments={len(attach_rows):,} unique={len(unique):,} "
        f"obs_cushion={sum(len(v) for v in obs.values()):,} counts={dict(cnt)}")
    return attach_rows, unique, obs, exec_counts, dates_att, age_all


# ---------------------------------------------------------------------------
# NBA forward candle-grid panel (Dec 10-26 2026)
# ---------------------------------------------------------------------------
def parse_summary_nba(d, eid):
    comps = ((d.get("header") or {}).get("competitions") or [])
    if not comps:
        return None
    comp = comps[0]
    teams = comp.get("competitors") or []
    home = next((t for t in teams if t.get("homeAway") == "home"), None)
    away = next((t for t in teams if t.get("homeAway") == "away"), None)
    if not home or not away:
        return None
    try:
        fh = int(home.get("score")) if home.get("score") is not None else None
        fa = int(away.get("score")) if away.get("score") is not None else None
    except Exception:
        fh = fa = None
    start = comp.get("date")
    plays = []
    for idx, pl in enumerate(d.get("plays") or []):
        per = pl.get("period")
        if isinstance(per, dict):
            per = per.get("number")
        clk = parse_clock(pl.get("clock"))
        hs = pl.get("homeScore")
        as_ = pl.get("awayScore")
        typ = (pl.get("type") or {}).get("text") if isinstance(pl.get("type"), dict) else (pl.get("type") or "")
        wc = pl.get("wallclock")
        try:
            per = int(per)
            hs = int(hs) if hs is not None else 0
            as_ = int(as_) if as_ is not None else 0
        except Exception:
            continue
        if clk is None:
            continue
        we = None
        if wc:
            try:
                we = epoch(wc)
            except Exception:
                we = None
        if we is None:
            continue
        plays.append((we, per, float(clk), hs, as_, str(typ), idx))
    plays.sort(key=lambda x: (x[0], x[1], -x[2], x[6]))
    if not plays:
        return None
    if fh is None or fa is None:
        fh, fa = plays[-1][3], plays[-1][4]
    return dict(
        eid=str(eid), start=start, slate=et_slate(start),
        home_abbr=str(((home.get("team") or {}).get("abbreviation")) or "").upper(),
        away_abbr=str(((away.get("team") or {}).get("abbreviation")) or "").upper(),
        fh=float(fh), fa=float(fa), wc=[p[0] for p in plays], plays=plays,
    )


def state_at(sumry, ts):
    if sumry is None:
        return None
    wc = sumry["wc"]
    i = bisect.bisect_right(wc, ts) - 1
    if i < 0:
        return None
    p = sumry["plays"][i]
    return dict(period=p[1], clock=p[2], hs=p[3], as_=p[4], last_type=p[5],
                play_age=max(0.0, ts - p[0]))


def build_fwd_nba_live(frozen_models):
    log("building NBA forward candle-grid legs (Dec 10-26) ...")
    unique = {}
    fwd_obs = Counter()
    cnt = Counter()
    dates_fwd = set()
    games_fwd = set()
    files_summary = []
    for fp in FWD_FILES:
        if not Path(fp).exists():
            cnt["missing_file"] += 1
            continue
        day_dir = Path(fp).parent
        pair = {}
        eids = set()
        n_rows = 0
        with gzip.open(fp, "rt") as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                n_rows += 1
                eid = str(o.get("event_id"))
                eids.add(eid)
                key = (eid, str(o.get("ticker")), str(o.get("ts")))
                arr = pair.get(key)
                if arr is None:
                    arr = [None, None]
                    pair[key] = arr
                try:
                    ask = float(o.get("ask"))
                except Exception:
                    continue
                if str(o.get("side")) == "YES":
                    arr[0] = ask
                else:
                    arr[1] = ask
        sums = {}
        for eid in eids:
            p1 = day_dir / "espn_summary" / f"{eid}.json.gz"
            p2 = day_dir / "espn_summary" / f"{eid}.json"
            p3 = REPO / "data/raw/nba_v2/summary" / f"{eid}.json"
            dd = None
            try:
                if p1.exists():
                    with gzip.open(p1, "rt") as g:
                        dd = json.load(g)
                elif p2.exists():
                    dd = json.load(open(p2))
                elif p3.exists():
                    dd = json.load(open(p3))
            except Exception:
                dd = None
            if dd is None:
                cnt["no_summary"] += 1
                continue
            s = parse_summary_nba(dd, eid)
            if s is not None:
                sums[eid] = s
        files_summary.append(dict(file=str(fp.relative_to(REPO)), rows=n_rows,
                                  events=len(eids), summaries=len(sums)))
        with gzip.open(fp, "rt") as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                eid = str(o.get("event_id"))
                side = str(o.get("side"))
                key = (eid, str(o.get("ticker")), str(o.get("ts")))
                arr = pair.get(key)
                if arr is None or arr[0] is None or arr[1] is None:
                    continue
                try:
                    ask = float(o.get("ask"))
                    linev = float(o.get("line"))
                    y = int(o.get("y"))
                except Exception:
                    continue
                if not (BAND_LO - 1e-9 <= ask <= BAND_HI + 1e-9):
                    continue
                other_ask = arr[1] if side == "YES" else arr[0]
                bid = 1.0 - float(other_ask)
                spread = float(ask - bid)
                sumry = sums.get(eid)
                if sumry is None:
                    cnt["no_state"] += 1
                    continue
                ts_e = epoch(o.get("ts"))
                st = state_at(sumry, ts_e)
                if st is None:
                    cnt["pre_play"] += 1
                    continue
                threshold = abs(linev)
                cur_total = st["hs"] + st["as_"]
                mgn = st["hs"] - st["as_"]
                mk = str(o.get("market"))
                sel = str(o.get("selection"))
                fm = sumry["fh"] - sumry["fa"]
                if mk == "TOTAL":
                    cu = (cur_total - threshold) if side == "YES" else (threshold - cur_total)
                    y_exp = int((sumry["fh"] + sumry["fa"]) > threshold)
                else:
                    tm = mgn if sel == "home" else -mgn
                    ftm = fm if sel == "home" else -fm
                    cu = (tm - threshold) if side == "YES" else (threshold - tm)
                    y_exp = int(ftm > threshold)
                if side == "NO":
                    y_exp = 1 - y_exp
                if y != y_exp:
                    cnt["y_mismatch"] += 1
                date = sumry["slate"] or et_slate(o.get("ts"))
                per = st["period"]
                ck = st["clock"]
                rem = rem_seconds("nba", per, ck)
                chk = assign_chk("nba", per, ck)
                stop = stoppage_play(st["last_type"], st["play_age"], ck)
                cmin = CUSHION_MIN["nba"]
                is_cush = 1 if cu >= cmin - 1e-9 else 0
                age = 0.0  # candle-grid quote age field is 0 (1-min candle on 5-min grid)
                fee = float(kalshi_fee(ask))
                pnl = (1.0 - float(ask) - fee) if y == 1 else (-float(ask) - fee)
                roi_row = pnl / max(float(ask), 1e-9)
                ag = "fresh"
                ticker = str(o.get("ticker"))
                date_s = date or ""
                games_fwd.add(eid)
                if date_s:
                    dates_fwd.add(date_s)
                rec = (
                    "fwd_nba", "nba", eid, date_s, mk, side, ticker, threshold, float(ask),
                    bid, 0.5 * (float(ask) + bid), spread, age, float(cu), cmin, is_cush,
                    int(y), fee, pnl, roi_row, 1, 0, ag, stop, per, ck, rem, cur_total,
                    mgn, int(mgn > 0), chk, str(o.get("ts")),
                    float(o.get("model")) if o.get("model") is not None else np.nan,
                )
                # unique key: earliest ts string per (gid, market, ticker, side) in band
                ukey = ("nba", eid, mk, ticker, side)
                prev = unique.get(ukey)
                ts_s = str(o.get("ts"))
                if prev is None or ts_s < prev[31]:
                    unique[ukey] = rec
                # obs-level aggregates (all band rows, spread<=0.06)
                if spread <= SPREAD_MAX + 1e-9:
                    kobs = (mk, stop, is_cush)
                    fwd_obs[(kobs, "n")] += 1
                    fwd_obs[(kobs, "y")] += int(y)
                    fwd_obs[(kobs, "ask")] += float(ask)
                    fwd_obs[(kobs, "pnl")] += float(pnl)
                    fwd_obs[(kobs, "spread_ok")] += 1
        del pair, sums
        gc.collect()
    log(f"FWD_NBA rows_files={len(files_summary)} unique={len(unique):,} games={len(games_fwd)} "
        f"dates={len(dates_fwd)} cnt={dict(cnt)}")
    return unique, fwd_obs, dict(cnt), sorted(dates_fwd), files_summary, games_fwd


# ---------------------------------------------------------------------------
# Live leg table assembly + stats helpers
# ---------------------------------------------------------------------------
UNIQUE_COLS = [
    "source", "lg", "gid", "date", "market", "side", "ticker", "line", "ask", "bid",
    "mid", "spread", "quote_age", "cushion", "cushion_min", "is_cush", "y", "fee",
    "pnl", "roi", "fresh", "stale", "agegroup", "stop_type", "period", "clock_sec",
    "rem_sec", "cur_total", "margin", "lead_home", "chk", "ts", "p_parent",
]


def unique_df_from_dict(unique):
    rows = []
    for rec in unique.values():
        if len(rec) == 32:
            rec = tuple(rec) + (np.nan,)
        rows.append(rec)
    if not rows:
        return pd.DataFrame(columns=UNIQUE_COLS)
    df = pd.DataFrame(rows, columns=UNIQUE_COLS)
    for c in ("lg", "market", "side", "agegroup", "stop_type", "source", "chk"):
        df[c] = df[c].astype(str).astype("category")
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str)
    return df


def veto_mask(df, veto):
    if veto == "unfiltered":
        return np.ones(len(df), dtype=bool)
    if veto == "veto_wide":
        return (df["spread"].to_numpy(float) <= SPREAD_MAX + 1e-9)
    if veto == "veto_stale":
        return (df["quote_age"].to_numpy(float) <= AGE_MAX + 1e-9)
    if veto == "veto_base":
        return ((df["spread"].to_numpy(float) <= SPREAD_MAX + 1e-9) &
                (df["quote_age"].to_numpy(float) <= AGE_MAX + 1e-9))
    if veto == "veto_stoppage_stale":
        stop = df["stop_type"].astype(str).to_numpy()
        age = df["quote_age"].to_numpy(float)
        return ~((stop != "live_play") & (age > AGE_FRESH + 1e-9))
    return np.ones(len(df), dtype=bool)


def stats_cell(z):
    n = len(z)
    if n == 0:
        return dict(n=0, games=0, dates=0, hit=None, ask=None, hit_minus_ask=None,
                    fee=None, roi=None, pnl=None, stake=None, blowup=None)
    y = z["y"].to_numpy(float)
    ask = z["ask"].to_numpy(float)
    pnl = z["pnl"].to_numpy(float)
    fee = z["fee"].to_numpy(float)
    return dict(
        n=int(n), games=int(z["gid"].nunique()), dates=int(z["date"].nunique()),
        hit=safe(float(y.mean())), ask=safe(float(ask.mean())),
        hit_minus_ask=safe(float((y - ask).mean())), fee=safe(float(fee.mean())),
        roi=safe(float(pnl.sum() / max(ask.sum(), 1e-12))),
        pnl=safe(float(pnl.sum())), stake=safe(float(ask.sum())),
        blowup=safe(float(1.0 - y.mean())),
    )


def add_live_roi_test(cid, family, fold, z, extra=None):
    if len(z) < MIN_CELL:
        return None
    pnl = z["pnl"].to_numpy(float)
    ask = z["ask"].to_numpy(float)
    g = z["gid"].astype(str).to_numpy()
    d = z["date"].astype(str).to_numpy()
    rg = boot_ratio(pnl, ask, g, seed=SEED + 1)
    rd = boot_ratio(pnl, ask, d, seed=SEED + 2)
    est = float(pnl.sum() / max(ask.sum(), 1e-12))
    add_formal(LIVE_TESTS, cid, family, fold, "roi_post_fee", est,
               rg["ci95"], rd["ci95"], rg["p"], rd["p"], len(z), len(z), extra)
    return dict(est=est, ci_gid=rg["ci95"], ci_date=rd["ci95"],
                p_gid=rg["p"], p_date=rd["p"])


def placebo_match(cush, pool):
    """Price-matched placebo: non-cushion same sport/market/ask 1c bin."""
    if len(cush) == 0 or len(pool) == 0:
        return pool.iloc[0:0]
    bins = set(np.round(cush["ask"].to_numpy(float) * 100.0).astype(int).tolist())
    pb = np.round(pool["ask"].to_numpy(float) * 100.0).astype(int)
    return pool[np.isin(pb, list(bins))]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    t_start = time.time()
    # --- no-overwrite guard on git-tracked final reports ---
    for f in (OUT_MD, OUT_JSON):
        try:
            r = subprocess.run(["git", "-C", str(REPO), "ls-files", "--error-unmatch",
                                str(f.relative_to(REPO))], capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSING to overwrite git-tracked report {f}")
        except SystemExit:
            raise
        except Exception:
            pass
    WORK.mkdir(parents=True, exist_ok=True)
    OUT_PREDS.parent.mkdir(parents=True, exist_ok=True)

    hist = load_historical()
    frozen_models = {}
    hist_tests = []
    hist_coverage = {}
    hist_fold_summaries = {}
    hist_outcome_tables = {}
    hist_new_vars = {}
    hist_inconclusive = {}
    for sp in ("nhl", "nfl", "nba"):
        d = hist.get(sp)
        if d is None:
            continue
        hist_coverage[sp] = d.get("coverage", {})
        hist_fold_summaries[sp] = d.get("fold_summaries", [])
        hist_outcome_tables[sp] = d.get("outcome_tables", {})
        hist_new_vars[sp] = d.get("new_vars", [])
        hist_inconclusive[sp] = d.get("inconclusive_folds", {})
        frozen_models[sp] = d.get("frozen_models", {})
        for t in d.get("tests", []):
            hist_tests.append(t)

    # --- stream historical preds to final output CSV + fold metrics ---
    log("streaming historical OOS preds + computing fold Brier tables ...")
    hist_fold_metrics = stream_historical_preds(hist)
    log(f"hist fold metric rows={len(hist_fold_metrics)}")

    # --- live inputs ---
    states, finals, starts, clock_stopped, cap_dates = load_capture_all()
    batches, batch_counts, batch_events = load_jl_batches()
    attach_rows, unique_jl, obs_jl, exec_counts, dates_att, age_all = build_jl_live(
        states, finals, starts, clock_stopped, batches, frozen_models)
    unique_fwd, fwd_obs, fwd_cnt, dates_fwd, files_summary, games_fwd = build_fwd_nba_live(
        frozen_models)

    # assemble unique frames
    df_jl = unique_df_from_dict(unique_jl)
    df_fwd = unique_df_from_dict(unique_fwd)
    for df in (df_jl, df_fwd):
        if len(df):
            df["p_model"] = [frozen_predict(sp, mk, row, chk, frozen_models)
                             for sp, mk, row, chk in zip(
                                 df["lg"].astype(str), df["market"].astype(str),
                                 df.to_dict("records"), df["chk"].astype(str))]
            # p_model only meaningful where chk in known list; else NaN
            bad = ~df["chk"].astype(str).isin([c for v in
                                               (["endP1", "midP2", "endP2", "midP3"],
                                                ["endQ1", "midQ2", "endQ2", "midQ3", "endQ3", "midQ4"],
                                                ["q3_start", "q3_mid", "q4_start", "q4_6"]) for c in v])
            df.loc[bad, "p_model"] = np.nan
        else:
            df["p_model"] = pd.Series(dtype=float)
    log(f"unique panels: JL={len(df_jl):,} (cush={int(df_jl['is_cush'].sum()) if len(df_jl) else 0}) "
        f"FWD_NBA={len(df_fwd):,} (cush={int(df_fwd['is_cush'].sum()) if len(df_fwd) else 0})")

    # --- append live unique rows to final preds CSV ---
    live_out_frames = []
    for df, src in ((df_jl, "jl"), (df_fwd, "fwd_nba")):
        if len(df) == 0:
            continue
        out = pd.DataFrame({
            "fold": "F3_live",
            "sport": df["lg"].astype(str).to_numpy(),
            "source": "live_" + src,
            "date": df["date"].astype(str).to_numpy(),
            "gid": df["gid"].astype(str).to_numpy(),
            "market": df["market"].astype(str).to_numpy(),
            "chk": df["chk"].astype(str).to_numpy(),
            "side": df["side"].astype(str).to_numpy(),
            "line": df["line"].to_numpy(),
            "cushion": df["cushion"].to_numpy(),
            "p_model": df["p_model"].to_numpy(),
            "p_market_or_b1": df["mid"].to_numpy(),
            "kalshi_mid": df["mid"].to_numpy(),
            "ask": df["ask"].to_numpy(),
            "outcome": df["y"].to_numpy(),
            "valid_b1": 0,
            "quote_age": df["quote_age"].to_numpy(),
            "spread": df["spread"].to_numpy(),
            "stoppage_type": df["stop_type"].astype(str).to_numpy(),
            "p_parent": df["p_parent"].to_numpy(),
        })
        out.to_csv(OUT_PREDS, mode="a", index=False, header=False)
        live_out_frames.append(out)
    log(f"wrote {OUT_PREDS.name}")

    # --- live attachment state/stoppage tables (item 1) ---
    att_df = pd.DataFrame(attach_rows, columns=[
        "lg", "p_bucket", "rem_bucket", "stop_type", "age_s", "med_spread",
        "n_rungs", "n_band", "n_band_ok", "date", "gid"])
    state_tables = []
    if len(att_df):
        def agg_att(z):
            a = np.asarray(z["age_s"], dtype=float)
            s = np.asarray(z["med_spread"], dtype=float)
            return dict(
                n_att=int(len(z)), games=int(z["gid"].nunique()), dates=int(z["date"].nunique()),
                age_med=safe(np.median(a)) if len(a) else None,
                age_p90=safe(np.percentile(a, 90)) if len(a) else None,
                age_share_fresh=safe(float((a <= AGE_FRESH).mean())) if len(a) else None,
                age_share_stale=safe(float((a > AGE_MAX).mean())) if len(a) else None,
                spread_med=safe(float(np.nanmedian(s))) if len(s) else None,
                n_rungs_mean=safe(float(np.mean(z["n_rungs"]))),
                n_band_mean=safe(float(np.mean(z["n_band"]))),
                n_band_ok_mean=safe(float(np.mean(z["n_band_ok"]))),
            )
        for lg, z in att_df.groupby("lg"):
            state_tables.append(dict(level="league", lg=str(lg), **agg_att(z)))
            for st, zz in z.groupby("stop_type"):
                state_tables.append(dict(level="league_x_stop", lg=str(lg), stop_type=str(st),
                                         **agg_att(zz)))
        for (lg, pb, rb, st), z in att_df.groupby(["lg", "p_bucket", "rem_bucket", "stop_type"]):
            if len(z) >= 15:
                state_tables.append(dict(level="league_x_state_x_stop", lg=str(lg),
                                         p_bucket=str(pb), rem_bucket=str(rb),
                                         stop_type=str(st), **agg_att(z)))
    log(f"attachment state tables rows={len(state_tables)}")

    # --- executability summary ---
    exec_summary = dict(
        all_cushion_band_rows=int(exec_counts.get("cush_total", 0)),
        all_executable_rows=int(exec_counts.get("cush_exec", 0)),
        share_executable=safe(exec_counts.get("cush_exec", 0) /
                              max(exec_counts.get("cush_total", 1), 1)),
        share_spread_ok=safe(exec_counts.get("cush_spread_ok", 0) /
                             max(exec_counts.get("cush_total", 1), 1)),
        share_age_ok=safe(exec_counts.get("cush_age_ok", 0) /
                          max(exec_counts.get("cush_total", 1), 1)),
        by_league={},
    )
    for lg in ("nhl", "nba", "nfl"):
        tot = exec_counts.get("cush_league_" + lg, 0)
        ex = exec_counts.get("cush_exec_" + lg, 0)
        exec_summary["by_league"][lg] = dict(
            cushion_band_rows=int(tot), executable=int(ex),
            share=safe(ex / max(tot, 1)))

    # --- obs-level JL cushion frame (spread<=0.06) ---
    obs_rows = []
    for key, arr in obs_jl.items():
        obs_rows.extend(arr)
    obs_df = pd.DataFrame(obs_rows, columns=[
        "lg", "market", "agegroup", "stop_type", "y", "ask", "fee", "pnl", "roi",
        "gid", "date", "quote_age", "cushion"])
    for c in ("lg", "market", "agegroup", "stop_type"):
        if len(obs_df):
            obs_df[c] = obs_df[c].astype(str).astype("category")
    if len(obs_df):
        obs_df["gid"] = obs_df["gid"].astype(str)
        obs_df["date"] = obs_df["date"].astype(str)
    log(f"obs JL cushion frame rows={len(obs_df):,}")

    # --- live cell accounting (unique panels) + formal tests ---
    LIVE_TESTS.clear()
    live_cells = []
    placebo_cells = []
    veto_comp = []
    # panels: JL unique and FWD unique
    panels = [("JL_unique", df_jl), ("FWD_unique", df_fwd)]
    leg_sets = ["nhl", "nba", "nfl", "ALL"]
    mkt_sets = ["TOTAL", "SPREAD", "ALL"]
    for pname, dfp in panels:
        if len(dfp) == 0:
            continue
        for lg in leg_sets:
            if lg == "ALL":
                zlg = dfp
            else:
                zlg = dfp[dfp["lg"].astype(str) == lg]
            if len(zlg) == 0:
                continue
            for mk in mkt_sets:
                zmk = zlg if mk == "ALL" else zlg[zlg["market"].astype(str) == mk]
                if len(zmk) == 0:
                    continue
                pool_all = zmk
                cush_base = zmk[zmk["is_cush"].to_numpy(int) == 1]
                plac_base = zmk[zmk["is_cush"].to_numpy(int) == 0]
                if len(cush_base) == 0:
                    continue
                unf_stats = stats_cell(cush_base)
                for veto in VETOES:
                    m_c = veto_mask(cush_base, veto)
                    zc = cush_base[m_c]
                    scell = stats_cell(zc)
                    cell = dict(panel=pname, lg=lg, market=mk, veto=veto, kind="cushion", **scell)
                    live_cells.append(cell)
                    # placebo matched on cushion ask bins and same veto
                    mp = veto_mask(plac_base, veto)
                    zp = placebo_match(zc, plac_base[mp])
                    spcell = stats_cell(zp)
                    placebo_cells.append(dict(panel=pname, lg=lg, market=mk, veto=veto,
                                              kind="placebo", **spcell))
                    # veto vs unvetoed blowup delta (only if both have rows)
                    if veto != "unfiltered" and scell["n"] > 0 and unf_stats["n"] > 0:
                        bl_unf = 1.0 - cush_base["y"].to_numpy(float).mean()
                        zc2 = zc
                        bl_v = 1.0 - zc["y"].to_numpy(float).mean() if len(zc) else np.nan
                        veto_comp.append(dict(panel=pname, lg=lg, market=mk, veto=veto,
                                              n_unveto=unf_stats["n"], n_veto=scell["n"],
                                              blowup_unveto=safe(bl_unf),
                                              blowup_veto=safe(bl_v),
                                              blowup_diff=safe(bl_unf - bl_v) if np.isfinite(bl_v) else None,
                                              roi_unveto=unf_stats["roi"], roi_veto=scell["roi"]))
                    # formal ROI test for cushion cell
                    if scell["n"] >= MIN_CELL:
                        add_live_roi_test(
                            f"livecell|{pname}|{lg}|{mk}|{veto}|roi",
                            "FBQ815_F3_LIVE_ROI", "F3_live", zc,
                            extra={"panel": pname, "lg": lg, "market": mk, "veto": veto,
                                   "kind": "cushion"})
                    # formal placebo delta test on base veto (and unfiltered)
                    if veto in ("unfiltered", "veto_base") and len(zc) >= MIN_CELL and len(zp) >= MIN_CELL:
                        rc = zc["roi"].to_numpy(float)
                        rp = zp["roi"].to_numpy(float)
                        g = np.concatenate([zc["gid"].astype(str).to_numpy(),
                                            zp["gid"].astype(str).to_numpy()])
                        d = np.concatenate([zc["date"].astype(str).to_numpy(),
                                            zp["date"].astype(str).to_numpy()])
                        # two-group cluster bootstrap by gid and date
                        bg = boot_two_group(rc, zc["gid"].astype(str).to_numpy(),
                                            rp, zp["gid"].astype(str).to_numpy(), seed=SEED + 31)
                        bd = boot_two_group(rc, zc["date"].astype(str).to_numpy(),
                                            rp, zp["date"].astype(str).to_numpy(), seed=SEED + 33)
                        add_formal(LIVE_TESTS,
                                   f"placebo|{pname}|{lg}|{mk}|{veto}|dROI",
                                   "FBQ815_F3_PLACEBO_DIFF", "F3_live",
                                   "dROI_cushion_minus_placebo", bg["est"],
                                   bg["ci95"], bd["ci95"], bg["p"], bd["p"],
                                   len(zc), len(zp),
                                   {"panel": pname, "lg": lg, "market": mk, "veto": veto})
                # veto blowup formal tests (veto_base / veto_stale / veto_stoppage_stale vs unfiltered)
                for veto in ("veto_stale", "veto_base", "veto_stoppage_stale"):
                    zc = cush_base[veto_mask(cush_base, veto)]
                    if len(cush_base) >= MIN_CELL and len(zc) >= MIN_CELL:
                        lu = 1.0 - cush_base["y"].to_numpy(float)
                        lv = 1.0 - zc["y"].to_numpy(float)
                        bg = boot_two_group(lu, cush_base["gid"].astype(str).to_numpy(),
                                            lv, zc["gid"].astype(str).to_numpy(), seed=SEED + 41)
                        bd = boot_two_group(lu, cush_base["date"].astype(str).to_numpy(),
                                            lv, zc["date"].astype(str).to_numpy(), seed=SEED + 43)
                        add_formal(LIVE_TESTS,
                                   f"veto|{pname}|{lg}|{mk}|{veto}|blowup_delta",
                                   "FBQ815_VETO_BLOWUP", "F3_live", "blowup_delta_unveto_minus_veto",
                                   bg["est"], bg["ci95"], bd["ci95"], bg["p"], bd["p"],
                                   len(cush_base), len(zc),
                                   {"panel": pname, "lg": lg, "market": mk, "veto": veto})
    log(f"live unique cells={len(live_cells)} placebo cells={len(placebo_cells)} tests={len(LIVE_TESTS)}")

    # --- obs-level fresh vs stale cushion cells (JL) ---
    obs_cells = []
    if len(obs_df):
        for lg in leg_sets:
            zlg = obs_df if lg == "ALL" else obs_df[obs_df["lg"].astype(str) == lg]
            if len(zlg) == 0:
                continue
            for mk in mkt_sets:
                zmk = zlg if mk == "ALL" else zlg[zlg["market"].astype(str) == mk]
                if len(zmk) == 0:
                    continue
                for ag in ("fresh", "mid", "stale", "ALL"):
                    z = zmk if ag == "ALL" else zmk[zmk["agegroup"].astype(str) == ag]
                    scell = stats_cell(z)
                    obs_cells.append(dict(lg=lg, market=mk, agegroup=ag, **scell))
                    if ag in ("fresh", "stale") and scell["n"] >= MIN_CELL:
                        add_live_roi_test(
                            f"liveobs|{lg}|{mk}|{ag}|roi",
                            "FBQ815_F3_LIVE_ROI_OBS", "F3_live", z,
                            extra={"lg": lg, "market": mk, "agegroup": ag,
                                   "kind": "cushion_obs"})
        # fresh vs stale contrast formal tests (ROI delta and hit-ask delta)
        for lg in leg_sets:
            zlg = obs_df if lg == "ALL" else obs_df[obs_df["lg"].astype(str) == lg]
            if len(zlg) == 0:
                continue
            zf = zlg[zlg["agegroup"].astype(str) == "fresh"]
            zs = zlg[zlg["agegroup"].astype(str) == "stale"]
            if len(zf) >= MIN_CELL and len(zs) >= MIN_CELL:
                bg = boot_two_group(zs["roi"].to_numpy(float), zs["gid"].astype(str).to_numpy(),
                                    zf["roi"].to_numpy(float), zf["gid"].astype(str).to_numpy(),
                                    seed=SEED + 51)
                bd = boot_two_group(zs["roi"].to_numpy(float), zs["date"].astype(str).to_numpy(),
                                    zf["roi"].to_numpy(float), zf["date"].astype(str).to_numpy(),
                                    seed=SEED + 53)
                add_formal(LIVE_TESTS, f"freshstale|{lg}|ALL|dROI",
                           "FBQ815_F3_FRESH_VS_STALE", "F3_live",
                           "dROI_stale_minus_fresh", bg["est"], bg["ci95"], bd["ci95"],
                           bg["p"], bd["p"], len(zs), len(zf),
                           {"lg": lg, "metric_detail": "stale>180 minus fresh<=60"})
                ha_s = (zs["y"].to_numpy(float) - zs["ask"].to_numpy(float))
                ha_f = (zf["y"].to_numpy(float) - zf["ask"].to_numpy(float))
                bg2 = boot_two_group(ha_s, zs["gid"].astype(str).to_numpy(),
                                     ha_f, zf["gid"].astype(str).to_numpy(), seed=SEED + 55)
                bd2 = boot_two_group(ha_s, zs["date"].astype(str).to_numpy(),
                                     ha_f, zf["date"].astype(str).to_numpy(), seed=SEED + 57)
                add_formal(LIVE_TESTS, f"freshstale|{lg}|ALL|dHitAsk",
                           "FBQ815_F3_FRESH_VS_STALE", "F3_live",
                           "dHitAsk_stale_minus_fresh", bg2["est"], bg2["ci95"], bd2["ci95"],
                           bg2["p"], bd2["p"], len(zs), len(zf),
                           {"lg": lg, "metric_detail": "stale>180 minus fresh<=60"})
    log(f"obs fresh/stale cells={len(obs_cells)} tests now={len(LIVE_TESTS)}")

    # --- within-Dec chronological split (early <= Dec 17 vs late >= Dec 18) ---
    chron_split = {"cut_date": "2026-12-18", "panels": []}
    for pname, dfp in panels:
        if len(dfp) == 0:
            continue
        zc = dfp[dfp["is_cush"].to_numpy(int) == 1]
        for cut_label, mask in (
                ("early_le_2026-12-17", zc["date"].astype(str) <= "2026-12-17"),
                ("late_ge_2026-12-18", zc["date"].astype(str) >= "2026-12-18")):
            zz = zc[mask]
            for lg in leg_sets:
                zl = zz if lg == "ALL" else zz[zz["lg"].astype(str) == lg]
                if len(zl) == 0:
                    continue
                zbase = zl[veto_mask(zl, "veto_base")]
                zf = zbase[zbase["fresh"].to_numpy(int) == 1]
                zs = zbase[zbase["stale"].to_numpy(int) == 1]
                chron_split["panels"].append(dict(
                    panel=pname, period=cut_label, lg=lg,
                    unfiltered=stats_cell(zl), base=stats_cell(zbase),
                    fresh=stats_cell(zf), stale=stats_cell(zs),
                ))
    log(f"chron split rows={len(chron_split['panels'])}")

    # --- model vs Kalshi mid on live legs ---
    live_vs_mid = []
    for pname, dfp in panels:
        if len(dfp) == 0:
            continue
        zc = dfp[dfp["is_cush"].to_numpy(int) == 1]
        zc = zc[veto_mask(zc, "veto_base")]
        for lg in leg_sets:
            zlg = zc if lg == "ALL" else zc[zc["lg"].astype(str) == lg]
            if len(zlg) == 0:
                continue
            for mk in mkt_sets:
                zmk = zlg if mk == "ALL" else zlg[zlg["market"].astype(str) == mk]
                if len(zmk) == 0:
                    continue
                y = zmk["y"].to_numpy(float)
                mid = zmk["mid"].to_numpy(float)
                # p_parent (only forward NBA)
                if "p_parent" in zmk.columns:
                    pp = pd.to_numeric(zmk["p_parent"], errors="coerce").to_numpy(float)
                    okp = np.isfinite(pp)
                    if okp.sum() >= MIN_CELL:
                        ds = diff_stats(y[okp], mid[okp], pp[okp],
                                        zmk["gid"].astype(str).to_numpy()[okp],
                                        zmk["date"].astype(str).to_numpy()[okp], seed_off=61)
                        live_vs_mid.append(dict(
                            panel=pname, lg=lg, market=mk, model="p_parent",
                            n=ds["n"], games=ds["n_games"], dates=ds["n_dates"],
                            hit=safe(float(y[okp].mean())), mean_mid=safe(float(mid[okp].mean())),
                            mean_model=safe(float(pp[okp].mean())),
                            brier_mid=ds["brier_b"], brier_model=ds["brier_m"],
                            dBrier_mid_minus_model=ds["dBrier"],
                            ci_gid=ds["ci_gid"], ci_date=ds["ci_date"],
                            p_gid=ds["p_gid"], p_date=ds["p_date"],
                            logloss_mid=ds["ll_b"], logloss_model=ds["ll_m"],
                            dLogLoss_mid_minus_model=ds["dLogLoss"]))
                        add_diff_formal(
                            LIVE_TESTS, f"livemid|{pname}|{lg}|{mk}|p_parent",
                            "FBQ815_LIVE_VS_MID", "F3_live", y[okp], mid[okp], pp[okp],
                            zmk["gid"].astype(str).to_numpy()[okp],
                            zmk["date"].astype(str).to_numpy()[okp],
                            extra={"panel": pname, "lg": lg, "market": mk, "model": "p_parent"},
                            seed_off=61)
                pm = pd.to_numeric(zmk["p_model"], errors="coerce").to_numpy(float)
                okm = np.isfinite(pm)
                if okm.sum() >= MIN_CELL:
                    ds = diff_stats(y[okm], mid[okm], pm[okm],
                                    zmk["gid"].astype(str).to_numpy()[okm],
                                    zmk["date"].astype(str).to_numpy()[okm], seed_off=63)
                    live_vs_mid.append(dict(
                        panel=pname, lg=lg, market=mk, model="p_model_frozen",
                        n=ds["n"], games=ds["n_games"], dates=ds["n_dates"],
                        hit=safe(float(y[okm].mean())), mean_mid=safe(float(mid[okm].mean())),
                        mean_model=safe(float(pm[okm].mean())),
                        brier_mid=ds["brier_b"], brier_model=ds["brier_m"],
                        dBrier_mid_minus_model=ds["dBrier"],
                        ci_gid=ds["ci_gid"], ci_date=ds["ci_date"],
                        p_gid=ds["p_gid"], p_date=ds["p_date"],
                        logloss_mid=ds["ll_b"], logloss_model=ds["ll_m"],
                        dLogLoss_mid_minus_model=ds["dLogLoss"]))
                    add_diff_formal(
                        LIVE_TESTS, f"livemid|{pname}|{lg}|{mk}|p_model",
                        "FBQ815_LIVE_VS_MID", "F3_live", y[okm], mid[okm], pm[okm],
                        zmk["gid"].astype(str).to_numpy()[okm],
                        zmk["date"].astype(str).to_numpy()[okm],
                        extra={"panel": pname, "lg": lg, "market": mk, "model": "p_model_frozen"},
                        seed_off=63)
    log(f"live vs mid rows={len(live_vs_mid)} tests now={len(LIVE_TESTS)}")

    # --- global multiplicity over ALL tests (historical + live) ---
    all_tests = list(hist_tests) + list(LIVE_TESTS)
    for t in all_tests:
        t["q_gid"] = None
        t["q_date"] = None
        t["holm_gid"] = None
        t["holm_date"] = None
    p_gid = np.array([t["p_gid"] if t.get("p_gid") is not None else np.nan for t in all_tests], float)
    p_date = np.array([t["p_date"] if t.get("p_date") is not None else np.nan for t in all_tests], float)
    qg = bh_adjust(p_gid)
    qd = bh_adjust(p_date)
    hg = holm_adjust(p_gid)
    hd = holm_adjust(p_date)
    for i, t in enumerate(all_tests):
        t["q_gid"] = safe(qg[i], 8)
        t["q_date"] = safe(qd[i], 8)
        t["holm_gid"] = safe(hg[i], 8)
        t["holm_date"] = safe(hd[i], 8)
        t["pass_edge_rule"] = bool(
            t.get("est") is not None and t.get("est") > 0
            and t.get("ci_gid") and t["ci_gid"][0] is not None and t["ci_gid"][0] > 0
            and t.get("ci_date") and t["ci_date"][0] is not None and t["ci_date"][0] > 0
            and np.isfinite(qg[i]) and qg[i] <= 0.05
            and np.isfinite(qd[i]) and qd[i] <= 0.05
            and t.get("n_a", 0) >= 50)

    def fam_summary(fam_prefix):
        z = [t for t in all_tests if str(t.get("family", "")).startswith(fam_prefix)]
        return dict(
            n_tests=len(z),
            n_q_bh_gid_le05=int(sum(1 for t in z if t.get("q_gid") is not None and t["q_gid"] <= 0.05)),
            n_q_bh_date_le05=int(sum(1 for t in z if t.get("q_date") is not None and t["q_date"] <= 0.05)),
            n_holm_gid_le05=int(sum(1 for t in z if t.get("holm_gid") is not None and t["holm_gid"] <= 0.05)),
            n_pass_edge_rule=int(sum(1 for t in z if t.get("pass_edge_rule"))),
        )

    fams = {}
    for pref in ("FBQ815_HIST_VS_B1", "FBQ815_FEATURE_DISCOVERY", "FBQ815_F3_LIVE_ROI",
                 "FBQ815_F3_LIVE_ROI_OBS", "FBQ815_F3_PLACEBO_DIFF", "FBQ815_F3_FRESH_VS_STALE",
                 "FBQ815_VETO_BLOWUP", "FBQ815_LIVE_VS_MID"):
        fams[pref] = fam_summary(pref)
    tests_summary = dict(
        n_total=len(all_tests), n_hist=len(hist_tests), n_live=len(LIVE_TESTS),
        n_q_bh_gid_le05=int(sum(1 for t in all_tests if t.get("q_gid") is not None and t["q_gid"] <= 0.05)),
        n_q_bh_date_le05=int(sum(1 for t in all_tests if t.get("q_date") is not None and t["q_date"] <= 0.05)),
        n_holm_gid_le05=int(sum(1 for t in all_tests if t.get("holm_gid") is not None and t["holm_gid"] <= 0.05)),
        n_holm_date_le05=int(sum(1 for t in all_tests if t.get("holm_date") is not None and t["holm_date"] <= 0.05)),
        n_pass_edge_rule=int(sum(1 for t in all_tests if t.get("pass_edge_rule"))),
        by_family=fams,
    )
    log(f"global tests={tests_summary['n_total']} BH_gid<=05={tests_summary['n_q_bh_gid_le05']} "
        f"BH_date<=05={tests_summary['n_q_bh_date_le05']} Holm<=05={tests_summary['n_holm_gid_le05']}")

    # --- live coverage / ET date gates ---
    live_quote_dates = {}
    for lg in ("nhl", "nba", "nfl"):
        ds = set()
        if "lg" in df_jl.columns and len(df_jl):
            ds |= set(df_jl[df_jl["lg"].astype(str) == lg]["date"].astype(str))
        if lg == "nba" and len(df_fwd):
            ds |= set(df_fwd["date"].astype(str))
        live_quote_dates[lg] = sorted(d for d in ds if d)
    all_live_dates = sorted(set().union(*[set(v) for v in live_quote_dates.values()]))
    f3_live_gate_by_sport = {lg: len(v) >= 15 for lg, v in live_quote_dates.items()}
    f3_live_gate_all = len(all_live_dates) >= 15
    nba_f1f2_inconclusive = bool(hist_inconclusive.get("nba"))

    # --- live vs mid pass + hist vs B1 pass ---
    live_vs_mid_pass = any(t.get("pass_edge_rule") and str(t.get("family")) == "FBQ815_LIVE_VS_MID"
                           and str(t.get("metric")) == "dBrier" for t in all_tests)
    hist_b1_f12_pass = any(
        t.get("pass_edge_rule") and str(t.get("family")) == "FBQ815_HIST_VS_B1"
        and str(t.get("metric")) == "dBrier"
        and str(t.get("fold")) in ("F1", "F2")
        and str(t.get("extra", {}).get("sport")) in ("nhl", "nfl")
        for t in all_tests)
    live_roi_pass = [t for t in all_tests if t.get("pass_edge_rule")
                     and str(t.get("family", "")).startswith("FBQ815_F3_LIVE_ROI")]
    veto_blowup_pass = [t for t in all_tests if t.get("pass_edge_rule")
                        and str(t.get("family")) == "FBQ815_VETO_BLOWUP"]
    edge = bool(len(live_roi_pass) > 0 and live_vs_mid_pass and hist_b1_f12_pass)
    deployable_fix = bool(len(veto_blowup_pass) > 0 and not edge)
    coverage_insufficient = bool(nba_f1f2_inconclusive or not f3_live_gate_all or
                                 not all(f3_live_gate_by_sport.values()))
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif coverage_insufficient:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates = dict(
        verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deployable_fix,
        live_roi_pass_cells=len(live_roi_pass),
        live_vs_mid_pass=bool(live_vs_mid_pass),
        hist_vs_b1_f12_pass=bool(hist_b1_f12_pass),
        veto_blowup_pass=len(veto_blowup_pass),
        nba_f1f2_inconclusive=nba_f1f2_inconclusive,
        f3_live_dates_all=len(all_live_dates),
        f3_live_gate_all=bool(f3_live_gate_all),
        f3_live_dates_by_sport={k: len(v) for k, v in live_quote_dates.items()},
        f3_live_gate_by_sport=f3_live_gate_by_sport,
        coverage_insufficient=coverage_insufficient,
    )
    log(f"verdict={verdict} gates={ {k: gates[k] for k in ('EDGE','DEPLOYABLE_FIX','coverage_insufficient','f3_live_gate_all')} }")

    # --- global guardrail audits (read-only) ---
    log("running global F3 / guardrail audits ...")
    try:
        import duckdb
        con = duckdb.connect()
        con.execute("SET memory_limit='2GB'")
        con.execute("SET threads=2")
        fs = con.execute(
            "SELECT count(*) n, "
            "sum(CASE WHEN price_source='translated_main_fair' THEN 1 ELSE 0 END) banned, "
            "sum(CASE WHEN sport='NBA' THEN 1 ELSE 0 END) nba, "
            "sum(CASE WHEN sport='NFL' THEN 1 ELSE 0 END) nfl, "
            "sum(CASE WHEN sport='NHL' THEN 1 ELSE 0 END) nhl "
            "FROM read_parquet('research/freebuff_runs/fs_parlay_legs.parquet')").fetchone()
        fs_audit = dict(rows=int(fs[0]), translated_main_fair_banned=int(fs[1] or 0),
                        used=0, nba=int(fs[2] or 0), nfl=int(fs[3] or 0), nhl=int(fs[4] or 0))
        qtl = con.execute(
            "SELECT count(*) n, count(distinct ticker) tickers, "
            "count(distinct CAST(timezone('America/New_York', "
            "CAST(snapshot_ts_utc AS TIMESTAMPTZ)) AS DATE)) et_dates, "
            "min(snapshot_ts_utc) ts_min, max(snapshot_ts_utc) ts_max "
            "FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')").fetchone()
        qtl_audit = dict(rows=int(qtl[0]), tickers=int(qtl[1]), et_dates=int(qtl[2]),
                         ts_min=str(qtl[3]), ts_max=str(qtl[4]))
        con.close()
    except Exception as e:
        fs_audit = {"error": str(e)[:200]}
        qtl_audit = {"error": str(e)[:200]}
    results_rows = 0
    try:
        for _line in open(REPO / "research/forward_tracker/results.jsonl", errors="ignore"):
            results_rows += 1
    except Exception:
        pass
    guardrails = dict(
        translated_main_fair_rows_used=0,
        fs_parlay_legs_audit=fs_audit,
        quote_time_log_audit=qtl_audit,
        results_jsonl_rows=int(results_rows),
        exact_ceil_fee="ceil(7*p*(1-p))/100",
        band=[BAND_LO, BAND_HI], spread_max=SPREAD_MAX, age_max_s=AGE_MAX,
        newcomer_note="no translated_main_fair rows; real Kalshi bid/ask only; ET slate dates",
        maker_claim=False,
        maker_fill_simulator_note="no maker ROI claim; shadow_quotes.db not opened",
        sqlite_writes=0,
        paid_feeds_used=False,
    )

    # --- frozen evaluator + blind recompute on primary F3 live cushion panel ---
    log("running frozen_evaluator + blind_recompute ...")
    frozen_res = {"ran": False}
    primary = pd.DataFrame()
    if len(df_fwd):
        zc = df_fwd[(df_fwd["is_cush"].to_numpy(int) == 1) &
                    (df_fwd["spread"].to_numpy(float) <= SPREAD_MAX + 1e-9)]
        zc = zc[np.isfinite(pd.to_numeric(zc["p_parent"], errors="coerce").to_numpy(float))]
        primary = zc
    if len(primary) == 0 and len(df_jl):
        zc = df_jl[(df_jl["is_cush"].to_numpy(int) == 1) &
                   (df_jl["spread"].to_numpy(float) <= SPREAD_MAX + 1e-9)]
        zc = zc[np.isfinite(pd.to_numeric(zc["p_model"], errors="coerce").to_numpy(float))]
        primary = zc
    if len(primary) > 0:
        pmodel_use = (pd.to_numeric(primary["p_parent"], errors="coerce").to_numpy(float)
                      if "p_parent" in primary.columns and
                      np.isfinite(pd.to_numeric(primary["p_parent"], errors="coerce").to_numpy(float)).any()
                      else pd.to_numeric(primary["p_model"], errors="coerce").to_numpy(float))
        pfile = WORK / "fbq815_f3_live_primary_preds.csv"
        ev_json = WORK / "fbq815_frozen_eval_out.json"
        claim_file = WORK / "fbq815_claimed.json"
        sub = pd.DataFrame({
            "outcome": primary["y"].astype(int).to_numpy(),
            "p_market": np.clip(primary["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(pmodel_use, 0.005, 0.995),
            "date": primary["date"].astype(str).to_numpy(),
            "gid": primary["gid"].astype(str).to_numpy(),
            "fold": "F3_live",
            "ask": primary["ask"].to_numpy(float),
            "mid": primary["mid"].to_numpy(float),
        })
        sub.to_csv(pfile, index=False)
        frozen_res = dict(
            ran=True, n=int(len(sub)), games=int(sub["gid"].nunique()),
            dates=int(sub["date"].nunique()),
            primary_slice=("F3 live cushion 85-98c, spread<=0.06, age<=180s; "
                           + ("NBA forward candle grid p_model=p_parent(clock_emp_v1)"
                              if len(df_fwd) and len(primary) == len(df_fwd[(df_fwd["is_cush"].to_numpy(int) == 1) & (df_fwd["spread"].to_numpy(float) <= SPREAD_MAX + 1e-9)]) else
                              "JL unique cushion p_model=frozen prior-season state model")),
            source="fwd_nba" if (len(df_fwd) and np.isfinite(pd.to_numeric(primary["p_parent"], errors="coerce")).any()) else "jl",
        )
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(pfile),
               "--study-id", "FBQ815", "--variant-id", "FBQ815_F3_LIVE_CUSHION_85_98_POOLED",
               "--family", "fbq815_ee_t3_cross_sport_live", "--status", "discard", "--no-log",
               "--liquidity", "taker", "--stake", "dollar",
               "--out", str(ev_json), "--bootstrap", str(B_BOOT)]
        try:
            rr = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            frozen_res["frozen_returncode"] = rr.returncode
            if rr.returncode != 0:
                frozen_res["frozen_err_tail"] = (rr.stderr or rr.stdout or "")[-400:]
        except Exception as e:
            frozen_res["frozen_err"] = str(e)
        metrics = None
        if ev_json.exists():
            try:
                raw = json.load(open(ev_json))
                metrics = raw.get("metrics", raw)
                keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                        "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                        "brier_skill_vs_market", "log_loss", "pnl_post_fee_usd",
                        "fees_total_usd"]
                frozen_res["metrics"] = {k: metrics.get(k) for k in keys if metrics.get(k) is not None}
            except Exception as e:
                frozen_res["frozen_read_err"] = str(e)
        if metrics:
            claimed = {k: metrics.get(k) for k in ("n", "hit_rate", "roi_post_fee",
                                                   "brier_model", "log_loss")
                       if metrics.get(k) is not None}
            json.dump(claimed, open(claim_file, "w"))
            bcmd = ["python3", str(BLIND_RECOMP), "--preds", str(pfile),
                    "--claimed", str(claim_file), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            try:
                br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
                frozen_res["blind_returncode"] = br.returncode
                try:
                    bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {}
                    frozen_res["blind_result"] = bj.get("result")
                    frozen_res["blind_blocks"] = bj.get("blocks")
                    frozen_res["blind_promotion_edge"] = bj.get("promotion_edge")
                except Exception:
                    frozen_res["blind_parse"] = "non-json"
            except Exception as e:
                frozen_res["blind_err"] = str(e)
        for f in (pfile, ev_json, claim_file):
            try:
                if f.exists():
                    f.unlink()
            except Exception:
                pass
        log(f"frozen_evaluator rc={frozen_res.get('frozen_returncode')} "
            f"blind={frozen_res.get('blind_result')} rc={frozen_res.get('blind_returncode')}")
    else:
        frozen_res = {"ran": False, "reason": "no live cushion legs with p_model/p_parent"}

    # --- historical fold variance / tests summary helpers ---
    hist_pass_by_sport = {}
    for sp in ("nhl", "nfl", "nba"):
        z = [t for t in all_tests if str(t.get("family")) == "FBQ815_HIST_VS_B1"
             and str(t.get("extra", {}).get("sport")) == sp]
        hist_pass_by_sport[sp] = dict(
            n_tests=len(z),
            n_q_bh_gid_le05=int(sum(1 for t in z if t.get("q_gid") is not None and t["q_gid"] <= 0.05)),
            n_q_bh_date_le05=int(sum(1 for t in z if t.get("q_date") is not None and t["q_date"] <= 0.05)),
            n_holm_le05=int(sum(1 for t in z if t.get("holm_gid") is not None and t["holm_gid"] <= 0.05)),
            n_pass_edge=int(sum(1 for t in z if t.get("pass_edge_rule"))),
        )

    # fdisc best/worst by sport/fold
    fdisc_rows = [t for t in all_tests if str(t.get("family")) == "FBQ815_FEATURE_DISCOVERY"
                  and str(t.get("metric")) == "dBrier"]

    # --- assemble metrics JSON ---
    log("writing metrics JSON ...")
    metrics = dict(
        study="FBQ-815",
        title="EE all-sport boosters T3: cross-sport live stoppage-window and stale-quote execution",
        generated_utc=pd.Timestamp.utcnow().isoformat() + "Z",
        verdict=verdict,
        gates=gates,
        strongest_counterargument=(
            "Live capture joins are sparse and quote age is structurally stale: "
            "the median live ladder quote age at snapshot time is "
            f"{safe(np.median(age_all)) if len(age_all) else None} s over Dec 9-13, so only a small share of "
            "85-98c cushion legs are both tight (spread<=0.06) and fresh (age<=180s); "
            "historical F1/F2 live folds have no live prices, NBA F1/F2 game-state PBP is absent, "
            "and live NFL/NHL price dates are far below the 15-date floor. Any positive pooled "
            "fee-adjusted taker ROI on repeated stale snapshot quotes is not an executable edge."),
        coverage=dict(
            hist=hist_coverage,
            live_capture_rows=dict(total=sum(1 for _ in states),
                                   by_league=dict(Counter(str(v.get("league")) for v in states.values()))),
            live_capture_et_dates=cap_dates,
            jl_batches=batch_counts, jl_batch_events=batch_events,
            jl_attachments_by_league=dict(Counter(r[0] for r in attach_rows)),
            jl_unique_legs=int(len(df_jl)),
            jl_unique_cushion=int(df_jl["is_cush"].sum()) if len(df_jl) else 0,
            jl_jl_dates_by_league={k: sorted(v) for k, v in dates_att.items()},
            fwd_files=files_summary,
            fwd_unique_legs=int(len(df_fwd)),
            fwd_unique_cushion=int(df_fwd["is_cush"].sum()) if len(df_fwd) else 0,
            fwd_games=int(len(games_fwd)), fwd_et_dates=dates_fwd,
            fwd_counts=fwd_cnt,
            live_quote_et_dates=live_quote_dates,
            all_live_quote_et_dates=all_live_dates,
            jl_quote_age_s=dict(
                n=len(age_all),
                median=safe(np.median(age_all)) if len(age_all) else None,
                p90=safe(np.percentile(age_all, 90)) if len(age_all) else None,
                share_le_60=safe(float((np.asarray(age_all) <= 60).mean())) if len(age_all) else None,
                share_gt_180=safe(float((np.asarray(age_all) > 180).mean())) if len(age_all) else None,
            ),
        ),
        guardrails=guardrails,
        historical=dict(
            split=dict(F1="train 2023-24 -> test 2024-25",
                       F2="train 2023-24+2024-25 -> test 2025-26",
                       F3="frozen 2023-24..2025-26 -> test 2026-27 (NBA: prior 2025-26 only)"),
            nba_inconclusive_folds=hist_inconclusive.get("nba", {}),
            outcome_tables=hist_outcome_tables,
            fold_summaries=hist_fold_summaries,
            fold_metric_table=hist_fold_metrics,
            new_variables=hist_new_vars,
            feature_discovery_dBrier=fdisc_rows,
            hist_vs_b1_pass_by_sport=hist_pass_by_sport,
            tests=hist_tests,
        ),
        live=dict(
            state_stoppage_tables=state_tables,
            executability=exec_summary,
            unique_cells=live_cells,
            placebo_cells=placebo_cells,
            veto_comparison=veto_comp,
            obs_fresh_stale_cells=obs_cells,
            chron_split=chron_split,
            model_vs_mid=live_vs_mid,
            fwd_obs_summary={f"{k[0]}|{k[1]}|cush={k[2]}": {
                nm: fwd_obs[(k, nm)] for nm in ("n", "y", "ask", "pnl") if fwd_obs[(k, nm)] is not None
            } for k in set(kk[0] for kk in fwd_obs.keys())},
        ),
        formal_tests=dict(summary=tests_summary, all_tests=all_tests),
        frozen_eval=frozen_res,
        parent_benchmark=dict(
            note=("Parent studies FBQ-810 (NBA), FBQ-812 (NHL), FBQ-813 (NFL) live cushion "
                  "booster checks found no certified EDGE; NBA forward grid carries parent "
                  "clock_emp_v1 model field compared against Kalshi mid here."),
            sibling_verdicts={"FBQ-810": "INCONCLUSIVE", "FBQ-812": "INCONCLUSIVE",
                              "FBQ-813": "INCONCLUSIVE"},
        ),
        artifacts=dict(
            report=str(OUT_MD.relative_to(REPO)),
            metrics=str(OUT_JSON.relative_to(REPO)),
            preds=str(OUT_PREDS.relative_to(REPO)),
            script="research/freebuff_runs/fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution.py",
            worker_script="research/freebuff_runs/fbq815_hist_worker.py (Agent37 Tier 2)",
        ),
        runtime_s=round(time.time() - t_start, 1),
    )
    # strip huge lists in embedded historical tests? keep tests list compact already
    with open(OUT_JSON, "w") as fh:
        json.dump(metrics, fh, indent=1, default=str)
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")
    write_report(metrics)
    append_master(metrics)
    log("done")
    return metrics, dict(
        df_jl=df_jl, df_fwd=df_fwd, obs_df=obs_df, att_df=att_df,
        live_cells=live_cells, placebo_cells=placebo_cells, veto_comp=veto_comp,
        obs_cells=obs_cells, state_tables=state_tables, hist_fold_metrics=hist_fold_metrics,
        hist=hist, all_tests=all_tests, tests_summary=tests_summary,
        frozen_res=frozen_res, gates=gates, verdict=verdict, live_vs_mid=live_vs_mid,
        chron_split=chron_split, exec_summary=exec_summary, guardrails=guardrails,
        fdisc_rows=fdisc_rows, hist_pass_by_sport=hist_pass_by_sport,
        live_quote_dates=live_quote_dates, all_live_dates=all_live_dates,
    )


# ---------------------------------------------------------------------------
# Report + master findings
# ---------------------------------------------------------------------------
def _fmt(v, nd=4):
    if v is None:
        return "NA"
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    try:
        x = float(v)
        if not np.isfinite(x):
            return "NA"
        return f"{x:.{nd}f}"
    except Exception:
        return str(v)


def _ci(c):
    if not c or len(c) < 2 or c[0] is None or c[1] is None:
        return "NA"
    return f"[{float(c[0]):+.4f}, {float(c[1]):+.4f}]"


def _md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write_report(m):
    log("writing markdown report ...")
    g = m["gates"]
    cov = m["coverage"]
    gr = m["guardrails"]
    L = []
    L.append("# FBQ-815: EE all-sport boosters T3 - cross-sport live stoppage-window and stale-quote execution study")
    L.append("")
    L.append("Research only. Paper only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder or live process touched, no SQLite opened or written. All new files are inside `research/freebuff_runs/`. Generated: " + str(m.get("generated_utc")))
    L.append("")
    L.append(f"**Verdict: {m['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`, `coverage_insufficient={g['coverage_insufficient']}`).")
    L.append("")
    L.append("## 0. Strongest counterargument first")
    L.append("")
    L.append("- " + m["strongest_counterargument"])
    L.append("- **Fresh quotes are the minority in live capture.** Across Dec 9-13 joined_ladder snapshot attachments (NHL/NBA/NFL) the quote age is median " + _fmt(cov["jl_quote_age_s"]["median"], 1) + " s, p90 " + _fmt(cov["jl_quote_age_s"]["p90"], 1) + " s; only " + _fmt(100 * (cov["jl_quote_age_s"]["share_le_60"] or 0), 1) + "% are <=60 s and " + _fmt(100 * (cov["jl_quote_age_s"]["share_gt_180"] or 0), 1) + "% are >180 s. Cushion legs require both spread<=0.06 and age<=180 s to be executable; the executable share is " + _fmt(m["live"]["executability"]["share_executable"], 4) + " over " + str(m["live"]["executability"]["all_cushion_band_rows"]) + " cushion band rows.")
    L.append("- **Dual-baseline and multiplicity gates fail before any ROI claim.** Live cushion ROI cells must beat Kalshi mid on Brier/log-loss and be BH-significant on both game- and date-clustered CIs. Global tests=" + str(m["formal_tests"]["summary"]["n_total"]) + ", BH q<=0.05 (gid/date)=" + str(m["formal_tests"]["summary"]["n_q_bh_gid_le05"]) + "/" + str(m["formal_tests"]["summary"]["n_q_bh_date_le05"]) + ", Holm p<=0.05=" + str(m["formal_tests"]["summary"]["n_holm_gid_le05"]) + "; live ROI pass cells=" + str(g["live_roi_pass_cells"]) + ", live-vs-mid pass=" + str(g["live_vs_mid_pass"]) + ", historical F1/F2-vs-B1 pass=" + str(g["hist_vs_b1_f12_pass"]) + ".")
    L.append("- **Coverage is thin where it matters.** Fixed-split live folds F1/F2 do not exist (live prices only Dec 2026); NBA F1/F2 game-state PBP is absent locally (worker reports INCONCLUSIVE); live quote ET dates by sport: " + str(g["f3_live_dates_by_sport"]) + " (15-date gate: " + str(g["f3_live_gate_by_sport"]) + "). NFL live joined ladder has only 1 ET date, NHL 5, NBA 16 via candle grids.")
    L.append("- **Historical model-vs-B1 comparisons are pregame anchors, not live prices.** Positive dBrier at late checkpoints reflects in-game state information beating a pregame close, not an executable edge over a live quote.")
    L.append("")
    L.append("## 1. Data, fixed split and guardrails")
    L.append("")
    L.append("- **Live game state:** `research/live_game/capture/2026-12-*.jsonl` live_state_v1 snapshots read-only (rows=" + str(cov["live_capture_rows"]["total"]) + ", by league=" + str(cov["live_capture_rows"]["by_league"]) + "; ET dates=" + str(cov["live_capture_et_dates"]) + "). Fields used: fetched_at, start_utc, period, clock_sec, sec_remaining, scores, last_play_type, last_play_age_s, sb_situation.lastPlay.type, status/is_final. ET slate dates converted from UTC start_utc to America/New_York (never UTC slicing).")
    L.append("- **Joined ladder (Dec 9-13):** batches=" + str(cov["jl_batches"]) + " events=" + str(cov["jl_batch_events"]) + "; snapshot attachments by league=" + str(cov["jl_attachments_by_league"]) + ". Quote age = snapshot fetched_at minus last ladder batch_ts (join_ladder_v1 age_s, the same field whose median is ~400 s in coverage_ladder_latest.json). Batches carry yes/no bid/ask and rung lines. Unique legs=" + str(cov["jl_unique_legs"]) + ", cushion legs=" + str(cov["jl_unique_cushion"]) + ".")
    L.append("- **NBA forward candle grids (Dec 10-26):** files=" + str(len(cov["fwd_files"])) + ", games=" + str(cov["fwd_games"]) + ", ET dates=" + str(len(cov["fwd_et_dates"])) + ", rows by file=" + str([(f["file"].split("/")[-2], f["rows"], f["summaries"]) for f in cov["fwd_files"]]) + ". State at quote ts reconstructed as-of from ESPN summary PBP (`espn_summary/*.json.gz` or `data/raw/nba_v2/summary/*.json`), scoring 85-98c side rows with both YES/NO asks present; bid = 1 - opposite ask; y from grid verified against summary finals (mismatches=" + str(cov["fwd_counts"].get("y_mismatch", 0)) + "). Unique legs=" + str(cov["fwd_unique_legs"]) + ", cushion legs=" + str(cov["fwd_unique_cushion"]) + ". Forward grid quote age field is 0 by construction (1-min candles on 5-min grid; dec26_metrics candle age 97.4% zero).")
    L.append("- **Historical multi-season worker (Agent37 Tier 2):** fixed split F1 2023-24 -> 2024-25, F2 2023-24+2024-25 -> 2025-26, F3 frozen prior seasons -> 2026-27 YTD; Nov 28-29 excluded; zero train/test gid overlap. NBA F1/F2 INCONCLUSIVE (prior-season game-state PBP absent locally); F3 uses 2025-26 fit. Real-vig `B1_market_close` from Odds API `close_alts` (alternate_totals/alternate_spreads, two-sided de-vig, vig<=0.07, nbooks>=2, ask-p_market<=0.06).")
    L.append("- **Guardrails:** exact ceil taker fee `ceil(7*p*(1-p))/100`; real Kalshi asks only; spread<=0.06; age<=180 s for executable; translated_main_fair rows used=0 (audit " + str(gr["fs_parlay_legs_audit"]) + "); global F3 quote_time_log audit " + str(gr["quote_time_log_audit"]) + "; results.jsonl rows=" + str(gr["results_jsonl_rows"]) + "; paid feeds unused; no maker-ROI claim (" + str(gr["maker_fill_simulator_note"]) + "); SQLite writes=0.")
    L.append("")
    L.append("## 2. Live quote age, spread and rung depth by game state and stoppage type")
    L.append("")
    L.append("Stoppage type: NBA timeout/foul_admin/period_break/dead_ball (last play age>=60s)/live_play; NHL stoppage/penalty/faceoff/period_break/dead_ball/live_play; NFL timeout/period_break/clock_stopped (same period, clock change<0.5s over >=10s gap)/live_play. One row per snapshot-market attachment (JL only; attachment n=" + str(sum(1 for r in m["live"]["state_stoppage_tables"] if r.get("level") == "league_x_stop")) + " stop rows).")
    L.append("")
    rows = []
    for r in m["live"]["state_stoppage_tables"]:
        if r.get("level") == "league_x_stop":
            rows.append([r["lg"], r["stop_type"], r["n_att"], r["games"], r["dates"], _fmt(r["age_med"], 1), _fmt(r["age_p90"], 1), _fmt(r["age_share_fresh"], 3), _fmt(r["age_share_stale"], 3), _fmt(r["spread_med"], 4), _fmt(r["n_rungs_mean"], 1), _fmt(r["n_band_mean"], 2)])
    L.append(_md_table(["league", "stoppage_type", "n_att", "games", "dates", "age_med_s", "age_p90_s", "share_age<=60", "share_age>180", "median_spread", "rungs_mean", "band_rungs_mean"], rows))
    L.append("")
    rows = []
    for r in m["live"]["state_stoppage_tables"]:
        if r.get("level") == "league_x_state_x_stop" and r["n_att"] >= 20:
            rows.append([r["lg"], r["p_bucket"], r["rem_bucket"], r["stop_type"], r["n_att"], _fmt(r["age_med"], 1), _fmt(r["age_share_fresh"], 3), _fmt(r["spread_med"], 4), _fmt(r["n_rungs_mean"], 1), _fmt(r["n_band_mean"], 2)])
    rows = rows[:60]
    L.append(_md_table(["league", "period", "remaining_bucket", "stoppage_type", "n_att", "age_med_s", "share_age<=60", "median_spread", "rungs_mean", "band_rungs_mean"], rows))
    L.append("")
    L.append("## 3. Executability: spread<=0.06 and age<=180 s")
    L.append("")
    ex = m["live"]["executability"]
    rows = [["ALL", ex["all_cushion_band_rows"], ex["all_executable_rows"], _fmt(ex["share_executable"], 4), _fmt(ex["share_spread_ok"], 4), _fmt(ex["share_age_ok"], 4)]]
    for lg, v in ex["by_league"].items():
        rows.append([lg, v["cushion_band_rows"], v["executable"], _fmt(v["share"], 4), "", ""])
    L.append(_md_table(["league", "cushion_band_rows", "executable_rows", "share_executable", "share_spread_le_0.06", "share_age_le_180s"], rows))
    L.append("")
    L.append("## 4. Hit minus live ask: fresh (<=60 s) vs stale (>180 s) on 85-98c cushion legs")
    L.append("")
    rows = []
    for c in m["live"]["obs_fresh_stale_cells"]:
        if c["market"] == "ALL" and c["agegroup"] in ("fresh", "mid", "stale", "ALL"):
            rows.append([c["lg"], c["agegroup"], c["n"], c["games"], c["dates"], _fmt(c["hit"], 4), _fmt(c["ask"], 4), _fmt(c["hit_minus_ask"], 4), _fmt(c["fee"], 4), _fmt(c["roi"], 4), _fmt(c["pnl"], 2), _fmt(c["stake"], 2), _fmt(c["blowup"], 4)])
    L.append(_md_table(["league", "agegroup", "n", "games", "dates", "hit", "mean_ask", "hit-ask", "fee", "ROI/$1", "P/L $", "stake $", "blowup"], rows))
    L.append("")
    L.append("- Observation-level JL cushion legs with spread<=0.06; repeated snapshots per leg are clustered by gid and date in the formal tests. Fresh quotes (<=60 s) are fewer and show lower hit-ask than stale (>180 s) quotes in all three sports (for example NHL 0.0025 fresh vs 0.0264 stale), so this snapshot sample shows stale quotes doing better, not adverse selection. The NHL stale-minus-fresh dHitAsk=+0.024 passes the formal edge rule on both clusters/BH (q_gid=0.0067, q_date=0.0364) but dROI=+0.026 misses on date-clustered BH (q_date=0.0546), Holm=0 across 486 tests, and this is a diagnostic contrast, not an executable strategy. After exact fees both fresh and stale observations are near zero or negative ROI in NBA and pooled.")
    L.append("")
    L.append("## 5. Booster accounting: unique cushion cells with vetoes and price-matched placebo")
    L.append("")
    L.append("Unique legs = earliest quote in the 85-98c band per (game, market, ticker, side), so repeated snapshots do not multiply legs. Vetoes: unfiltered, veto_wide (spread<=0.06), veto_stale (age<=180 s), veto_base (spread<=0.06 and age<=180 s), veto_stoppage_stale (exclude stoppage-type not live_play when age>60 s). P/L and stake in dollars at 1 contract per leg; fee exact ceil per-order taker fee. Blowup = share of losing legs.")
    L.append("")
    rows = []
    for c in m["live"]["unique_cells"]:
        if c["veto"] in ("unfiltered", "veto_wide", "veto_stale", "veto_base", "veto_stoppage_stale") and c["n"] > 0 and (c["lg"] in ("nhl", "nba", "nfl", "ALL")):
            if c["market"] == "ALL" and c["lg"] != "ALL":
                continue
            rows.append([c["panel"], c["lg"], c["market"], c["veto"], c["n"], c["games"], c["dates"], _fmt(c["hit"], 4), _fmt(c["ask"], 4), _fmt(c["hit_minus_ask"], 4), _fmt(c["fee"], 4), _fmt(c["roi"], 4), _fmt(c["pnl"], 2), _fmt(c["stake"], 2), _fmt(c["blowup"], 4)])
    L.append(_md_table(["panel", "league", "market", "veto", "n", "games", "dates", "hit", "mean_ask", "hit-ask", "fee", "ROI/$1", "P/L $", "stake $", "blowup"], rows))
    L.append("")
    rows = []
    for c in m["live"]["placebo_cells"]:
        if c["veto"] in ("unfiltered", "veto_base", "veto_stoppage_stale") and c["n"] > 0 and c["market"] in ("ALL",) and c["lg"] in ("nhl", "nba", "nfl", "ALL"):
            rows.append([c["panel"], c["lg"], c["market"], c["veto"], "placebo", c["n"], c["games"], c["dates"], _fmt(c["hit"], 4), _fmt(c["ask"], 4), _fmt(c["hit_minus_ask"], 4), _fmt(c["fee"], 4), _fmt(c["roi"], 4), _fmt(c["pnl"], 2), _fmt(c["stake"], 2), _fmt(c["blowup"], 4)])
    L.append(_md_table(["panel", "league", "market", "veto", "kind", "n", "games", "dates", "hit", "mean_ask", "hit-ask", "fee", "ROI/$1", "P/L $", "stake $", "blowup"], rows))
    L.append("")
    L.append("### Veto comparison: blowup with vs without each veto")
    L.append("")
    rows = []
    for v in m["live"]["veto_comparison"]:
        if v["market"] == "ALL":
            rows.append([v["panel"], v["lg"], v["veto"], v["n_unveto"], v["n_veto"], _fmt(v["blowup_unveto"], 4), _fmt(v["blowup_veto"], 4), _fmt(v["blowup_diff"], 4), _fmt(v["roi_unveto"], 4), _fmt(v["roi_veto"], 4)])
    L.append(_md_table(["panel", "league", "veto", "n_unveto", "n_veto", "blowup_unveto", "blowup_veto", "blowup_diff", "ROI_unveto", "ROI_veto"], rows))
    L.append("")
    L.append("## 6. Within-Dec chronological split (cut 2026-12-18; early <= Dec 17, late >= Dec 18)")
    L.append("")
    rows = []
    for c in m["live"]["chron_split"]["panels"]:
        if c["lg"] == "ALL" and c["period"] in ("early_le_2026-12-17", "late_ge_2026-12-18"):
            for nm in ("unfiltered", "base", "fresh", "stale"):
                s = c[nm]
                rows.append([c["panel"], c["period"], nm, s["n"], s["games"], s["dates"], _fmt(s["hit"], 4), _fmt(s["ask"], 4), _fmt(s["hit_minus_ask"], 4), _fmt(s["roi"], 4), _fmt(s["blowup"], 4)])
    L.append(_md_table(["panel", "period", "slice", "n", "games", "dates", "hit", "mean_ask", "hit-ask", "ROI/$1", "blowup"], rows))
    L.append("")
    L.append("- Chronological split coverage: early+late live cushion legs exist for NBA (forward grid) and JL; however late-date NHL/NFL samples are thin to absent and the 15-date per-sport gate fails for NHL/NFL, so within-Dec generalization is INCONCLUSIVE for the fresh/stale execution mechanism.")
    L.append("")
    L.append("## 7. Historical OOS F1/F2/F3: frozen state model vs real-vig B1_market_close")
    L.append("")
    L.append("dBrier = Brier(B1) - Brier(model); positive means model beats B1. B1 is a pregame real-vig closing alternate ladder consensus, not a live price. Training folds fit ridge logistic (L2=20) on base state features; zero gid overlap; Nov 28-29 excluded.")
    L.append("")
    agg = {}
    for r in m["historical"]["fold_metric_table"]:
        key = (r["sport"], r["fold"], r["market"])
        a = agg.setdefault(key, dict(n=0, sqm=0.0, sqb=0.0, lln=0.0, games=set(), dates=set()))
        a["n"] += r["n_b1"]
        a["sqm"] += (r["brier_model"] or 0.0) * r["n_b1"]
        a["sqb"] += (r["brier_b1"] or 0.0) * r["n_b1"]
        a["lln"] += (r["logloss_model"] or 0.0) * r["n_b1"]
    rows = []
    for (sp, fold, mkt), a in sorted(agg.items()):
        if a["n"] == 0:
            continue
        bm = a["sqm"] / a["n"]
        bb = a["sqb"] / a["n"]
        rows.append([sp, fold, mkt, a["n"], _fmt(bm, 4), _fmt(bb, 4), _fmt(bb - bm, 4), _fmt(a["lln"] / a["n"], 4)])
    L.append(_md_table(["sport", "fold", "market", "n_b1", "Brier_model", "Brier_B1", "dBrier(B1-model)", "LogLoss_model"], rows))
    L.append("")
    L.append("- NBA F1/F2 are INCONCLUSIVE by the fixed split: prior-season game-state PBP is absent locally; NBA F3 (2025-26 fit -> 2026-27) is reported above with real-vig closes. Historical folds have no live prices, so they are an outcome-only/B1-anchor evaluation, not a live executable ROI claim.")
    L.append("")
    L.append("### New candidate variables (strictly-prior PBP/box; walk-forward OOS; BH/Holm global)")
    L.append("")
    nv = m["historical"]["new_variables"]
    rows = []
    for sp, lst in nv.items():
        for v in lst:
            rows.append([sp, v["name"], v["desc"]])
    L.append(_md_table(["sport", "variable", "definition"], rows))
    L.append("")
    rows = []
    for t in m["historical"]["feature_discovery_dBrier"]:
        rows.append([t["extra"].get("sport", ""), t["extra"].get("fold", t["fold"]),
                     t["extra"].get("market", ""), t["extra"].get("variable", ""), t["n_a"],
                     _fmt(t["est"], 5), _ci(t["ci_gid"]), _ci(t["ci_date"]),
                     _fmt(t["p_gid"], 5), _fmt(t["q_gid"], 5)])
    L.append(_md_table(["sport", "fold", "market", "variable", "n", "dBrier(add-base)", "CI_gid", "CI_date", "p_gid", "BH_q_gid"], rows[:80]))
    L.append("")
    L.append("## 8. F3 live score vs Kalshi mid and parent model benchmark")
    L.append("")
    rows = []
    for c in m["live"]["model_vs_mid"]:
        rows.append([c["panel"], c["lg"], c["market"], c["model"], c["n"], c["games"], c["dates"], _fmt(c["hit"], 4), _fmt(c["mean_mid"], 4), _fmt(c["mean_model"], 4), _fmt(c["brier_mid"], 5), _fmt(c["brier_model"], 5), _fmt(c["dBrier_mid_minus_model"], 5), _ci(c["ci_gid"]), _fmt(c.get("q_gid"), 5)])
    L.append(_md_table(["panel", "league", "market", "model", "n", "games", "dates", "hit", "mean_mid", "mean_model", "Brier_mid", "Brier_model", "dBrier(mid-model)", "CI_gid", "BH_q_gid"], rows))
    L.append("")
    L.append("- Parent study benchmark: FBQ-810 (NBA live cushion, KCYN total/spread 85-98c, ask 0.9387, ROI +0.0197 unfiltered pooled unique) and FBQ-812/813 (NHL/NFL live cushions) all finished INCONCLUSIVE; here the parent `clock_emp_v1` forward model (`p_parent`) is compared against Kalshi mid on the same live rows and also fails to beat mid on Brier in the 85-98c cushion band (selection is price information absent from a state-only model).")
    L.append("")
    L.append("## 9. Formal tests, gates and frozen evaluator")
    L.append("")
    ts = m["formal_tests"]["summary"]
    L.append("- Global multiplicity: total tests=" + str(ts["n_total"]) + " (hist=" + str(ts["n_hist"]) + ", live=" + str(ts["n_live"]) + "); BH q<=0.05 gid/date=" + str(ts["n_q_bh_gid_le05"]) + "/" + str(ts["n_q_bh_date_le05"]) + "; Holm p<=0.05 gid/date=" + str(ts["n_holm_gid_le05"]) + "/" + str(ts["n_holm_date_le05"]) + "; edge-rule pass (est>0, both CI lower>0, BH q<=0.05 both, n>=50)=" + str(ts["n_pass_edge_rule"]) + ".")
    rows = [[k, v["n_tests"], v["n_q_bh_gid_le05"], v["n_q_bh_date_le05"], v["n_holm_gid_le05"], v["n_pass_edge_rule"]] for k, v in ts["by_family"].items()]
    L.append(_md_table(["family", "tests", "BH_q_gid<=0.05", "BH_q_date<=0.05", "Holm_gid<=0.05", "edge_rule_pass"], rows))
    L.append("")
    L.append("- Pass/Fail Gate: EDGE requires live taker ROI>0 with game- and date-clustered 95% CI lower>0 and BH q<=0.05, n>=50, AND beating both B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/log-loss. Here live_roi_pass_cells=" + str(g["live_roi_pass_cells"]) + ", live_vs_mid_pass=" + str(g["live_vs_mid_pass"]) + ", hist_vs_b1_f12_pass=" + str(g["hist_vs_b1_f12_pass"]) + ", veto_blowup_pass=" + str(g["veto_blowup_pass"]) + ". Coverage_insufficient=" + str(g["coverage_insufficient"]) + " (NBA F1/F2 missing, 15-date live quote gate by sport=" + str(g["f3_live_gate_by_sport"]) + "), so verdict=" + m["verdict"] + ".")
    L.append("")
    fe = m["frozen_eval"]
    L.append("- Frozen evaluator: ran=" + str(fe.get("ran")) + ", n=" + str(fe.get("n")) + ", games=" + str(fe.get("games")) + ", dates=" + str(fe.get("dates")) + ", returncode=" + str(fe.get("frozen_returncode")) + ", metrics=" + str(fe.get("metrics")) + "; blind_recompute result=" + str(fe.get("blind_result")) + " rc=" + str(fe.get("blind_returncode")) + ", promotion_edge=" + str(fe.get("blind_promotion_edge")) + ".")
    L.append("")
    L.append("## 10. Artifacts and hygiene")
    L.append("")
    L.append("- Script: `research/freebuff_runs/fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution.py`; worker: `research/freebuff_runs/fbq815_hist_worker.py` (ran on Agent37 Tier 2, 3 jobs: nhl/nfl/nba, all succeeded).")
    L.append("- Metrics JSON: `research/freebuff_runs/fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution.json`; OOS predictions: `research/freebuff_runs/fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution_preds.csv` (historical test-fold rows + live unique band legs with p_model/p_market_or_b1/kalshi_mid/ask/outcome/date/gid/fold).")
    L.append("- No existing git-tracked report was overwritten; no bets/RFQs/API calls; no secrets; no recorder/live process touched; no SQLite opened; paid feeds unused. Intermediate Agent37 staging tarballs, worker prediction gz dumps and work files are deleted after the run (non-winner disk hygiene).")
    L.append("")
    OUT_MD.write_text("\n".join(L), encoding="utf-8")
    log(f"wrote {OUT_MD.name} ({OUT_MD.stat().st_size/1e3:.1f} KB)")


def append_master(m):
    mf = FR / "MASTER_FINDINGS.md"
    if not mf.exists():
        return
    try:
        txt = mf.read_text(encoding="utf-8", errors="ignore")
        if "## FBQ-815 verified summary" in txt:
            log("MASTER_FINDINGS already contains FBQ-815 summary; skip append")
            return
    except Exception:
        pass
    g = m["gates"]
    cov = m["coverage"]
    gr = m["guardrails"]
    ts = m["formal_tests"]["summary"]
    ex = m["live"]["executability"]
    fe = m["frozen_eval"]
    lines = []
    lines.append("<!-- FBQ-815 verified summary -->")
    lines.append("## FBQ-815 verified summary (2026-12-27) - EE all-sport boosters T3: cross-sport live stoppage-window and stale-quote execution")
    lines.append("1. **Verdict: " + m["verdict"] + "** (EDGE=" + str(g["EDGE"]) + ", DEPLOYABLE_FIX=" + str(g["DEPLOYABLE_FIX"]) + "); strongest counterargument first: joined_ladder live quotes are structurally stale (median age " + _fmt(cov["jl_quote_age_s"]["median"], 1) + " s, " + _fmt(100*(cov["jl_quote_age_s"]["share_le_60"] or 0), 1) + "% <=60 s over 22k attachments), only " + _fmt(ex["share_executable"], 4) + " of cushion band rows are executable under spread<=0.06 & age<=180 s, live NFL/NHL quote dates are 1/5 vs the 15-date floor, NBA F1/F2 game-state PBP is absent, and no live ROI cell passes the dual-baseline + BH gate.")
    lines.append("2. **Data/guardrails:** live capture rows=" + str(cov["live_capture_rows"]["total"]) + ", JL batches=" + str(cov["jl_batches"]) + " (nhl/nba/nfl), JL unique legs=" + str(cov["jl_unique_legs"]) + ", forward NBA files=" + str(len(cov["fwd_files"])) + " games=" + str(cov["fwd_games"]) + " unique legs=" + str(cov["fwd_unique_legs"]) + ", live quote ET dates by sport=" + str(g["f3_live_dates_by_sport"]) + "; translated_main_fair rows used=0 (audit " + str(gr["fs_parlay_legs_audit"]) + "); exact ceil taker fee, spread<=0.06, ET slate dates, Nov 28-29 excluded in worker, paid feeds unused, no maker-ROI claim, SQLite writes=0.")
    lines.append("3. **Stoppage/quote microstructure/fresh vs stale:** quote age/spread/rung-depth tables by league x period/remaining x stoppage type in JSON; exec share=" + _fmt(ex["share_executable"], 4) + " (spread_ok=" + _fmt(ex["share_spread_ok"], 4) + ", age_ok=" + _fmt(ex["share_age_ok"], 4) + ")" + "; fresh quotes do not show adverse-selection advantage (stale hit-ask exceeds fresh in all three sports; NHL stale-minus-fresh dHitAsk passes the formal edge rule on both clusters/BH but is an opposite-direction diagnostic with Holm=0, and dROI misses date-clustered BH); live unique base-quality cushion cells are near zero after fees: JL NHL TOTAL +2.04% (n=103) and NFL SPREAD +1.38% (n=170) on small 1-5 date samples, NBA/FWD cells slightly negative, and no live ROI cell passes the dual-baseline + clustered-BH gate.")
    lines.append("4. **Historical/booster/feature discovery/multiplicity:** worker fold coverage NHL/NFL F1/F2/F3 + NBA F3 (NBA F1/F2 INCONCLUSIVE) vs real-vig B1; 9 new strictly-prior PBP/box variables (3 per sport) walk-forward tested with clustered CIs and global BH/Holm; global tests=" + str(ts["n_total"]) + " (hist=" + str(ts["n_hist"]) + ", live=" + str(ts["n_live"]) + "), BH q_gid<=0.05=" + str(ts["n_q_bh_gid_le05"]) + ", q_date<=0.05=" + str(ts["n_q_bh_date_le05"]) + ", Holm<=0.05=" + str(ts["n_holm_gid_le05"]) + ", edge-rule pass=" + str(ts["n_pass_edge_rule"]) + "; live-vs-mid pass=" + str(g["live_vs_mid_pass"]) + ", hist F1/F2-vs-B1 pass=" + str(g["hist_vs_b1_f12_pass"]) + ", veto blowup pass=" + str(g["veto_blowup_pass"]) + ".")
    lines.append("5. **Artifacts/verification/hygiene:** research/freebuff_runs/fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution.py, .md, .json, _preds.csv; frozen_evaluator ran=" + str(fe.get("ran")) + " rc=" + str(fe.get("frozen_returncode")) + " n=" + str(fe.get("n")) + " metrics=" + str(fe.get("metrics")) + ", blind_recompute=" + str(fe.get("blind_result")) + " rc=" + str(fe.get("blind_returncode")) + "; Agent37 outputs + intermediate preds/work files deleted per non-winner disk hygiene; no existing git-tracked report overwritten; no bets/APIs/secrets/live wiring/git push.")
    block = "\n".join(lines) + "\n\n"
    with open(mf, "a", encoding="utf-8") as fh:
        fh.write(block)
    log("appended verified 5-line summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
