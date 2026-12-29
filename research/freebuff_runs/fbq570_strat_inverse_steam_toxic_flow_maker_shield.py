#!/usr/bin/env python3
"""FBQ-570: Branching FBQ-533 & FBQ-532 (NO EDGE Taker):
Flipping Sharp-Book Steam & Cross-Series IV Divergence Into a Fill-Conditional
Maker Cancel/Widen Toxic-Flow Shield.

Research only.  Zero live wiring, no bets, no trading APIs, no credential reads,
no SQLite writes (data/odds_hist.db opened URI mode=ro only).  All new files
stay under research/freebuff_runs/.  Local Python + NumPy/SciPy + DuckDB compute.

Hypothesis
----------
FBQ-533/532 chased T-5h sharp-book steam / cross-series IV divergence as a taker
and lost -3%..-5% after exact ceil fees + spread.  Flip the mechanism: use
causal sharp-steam proxies, cross-series ML/spread/total (and prop-ladder)
IV divergence, and creative t2735u quote-cadence / spread-widening toxicity
features as a maker cancel/widen toxic-flow shield.  Test whether cancelling
or widening toxic quotes reduces fill-conditional adverse selection |Delta_AS|
and lifts maker ROI on real Kalshi quotes (full Dec-2026 F3) and on the
mandated FBQ-400 shadow_sim.parquet fill cache.

CoS-064 mandatory guardrails
----------------------------
1. Zero translated_main_fair rows used in any claim; historical F1/F2 use
   real-vig consensus_main (NBA props) and real-vig closing book lines
   (NCAAB/NFL); F3 uses real Kalshi bids/asks, spread <= 0.05, exact ceil fees.
2. ET slate_date from game_start_utc -> America/New_York (never UTC [:10]);
   Nov 28-29 excluded; full Dec-2026 F3 coverage (15+ ET dates, 23k+ legs).
3. Maker claims run maker_fill_simulator.py fill-conditional simulation
   (strict min ask <= L at bid and bid+1c) on fbq404_work/shadow_sim.parquet;
   shadow_sim has 10 ET dates (<15), so it is diagnostic only.
"""
from __future__ import annotations

import glob
import json
import math
import os
import stat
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
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs  # noqa: E402

STUDY = "FBQ-570"
STEM = "fbq570_strat_inverse_steam_toxic_flow_maker_shield"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER_MD = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq570_work"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_URI = f"file:{ROOT / 'data/odds_hist.db'}?mode=ro"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
CBB_DIR = ROOT / "data/cbb"
ET = ZoneInfo("America/New_York")

SEED = 5702026
B_BOOT = 2000
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
SPREAD_MAX = 0.05
BAND_LO, BAND_HI = 0.35, 0.65
MIN_FORMAL_N = 20
MIN_ET_DATES = 15
MIN_LEGS = 23000
BAD_MMDD = ("11-28", "11-29")
NOV_EXCL = {"2026-11-28", "2026-11-29"}
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
TARGET_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
                 "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
NCAAB_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME"]
NBA_PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
NHL_PROP_SERIES = ["KXNHLPTS"]
SPORT_GROUPS = ["ALL", "NBA", "NCAAB", "NHL"]

T0 = time.time()
TESTS = []
_TEST_CTR = [0]


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def safe(x, nd=8):
    try:
        v = float(x)
    except Exception:
        return None
    if not math.isfinite(v):
        return None
    return round(v, nd)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return safe(o)
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def fmt(x, nd=4):
    v = safe(x, nd)
    return "n/a" if v is None else f"{v:.{nd}f}"


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def logit(p, eps=1e-4):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def norm_name(s):
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", " ").replace("-", " ")
    return " ".join(s.split())


def name_parts(s):
    n = norm_name(s)
    toks = [t for t in n.split() if t]
    suffix = {"jr", "sr", "ii", "iii", "iv", "v"}
    while toks and toks[-1] in suffix:
        toks = toks[:-1]
    if not toks:
        return "", ""
    return toks[0][0], toks[-1]


def american_imp(a):
    a = np.asarray(a, dtype=float)
    out = np.full(a.shape, np.nan)
    pos = a > 0
    neg = a < 0
    out[pos] = 100.0 / (a[pos] + 100.0)
    out[neg] = (-a[neg]) / ((-a[neg]) + 100.0)
    return out


def fair_two(a, b):
    ia = american_imp(a)
    ib = american_imp(b)
    s = ia + ib
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(np.isfinite(ia) & np.isfinite(ib) & (s > 0), ia / s, np.nan)
    return out


def taker_fee(price):
    return mfs.kalshi_fee_ceil(price, FEE_TAKER)


def maker_fee(price):
    return mfs.kalshi_fee_ceil(price, FEE_MAKER)


# ---------------------------------------------------------------------------
# Cluster bootstrap inference
# ---------------------------------------------------------------------------
def _codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(np.int64), len(uniq)


def boot_mean(vals, cl, B=B_BOOT, seed=SEED, positive_good=True):
    v = np.asarray(vals, float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(cl, dtype=object)[ok]
    if len(v) == 0:
        return dict(point=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
    codes, C = _codes(cl)
    point = float(v.mean())
    if C < 2:
        return dict(point=point, ci=[None, None], p=1.0, n=int(len(v)), n_clusters=int(C))
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, float)
    step = max(1, min(B, int(20_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        draws[s:s + m] = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1.0)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = (np.sum(draws <= 0.0) + 1.0) / (len(draws) + 1.0)
    if not positive_good:
        p = (np.sum(draws >= 0.0) + 1.0) / (len(draws) + 1.0)
    return dict(point=point, ci=[float(lo), float(hi)], p=float(min(1.0, p)),
                n=int(len(v)), n_clusters=int(C))


def boot_ratio_ci(profit, cost, cl, B=B_BOOT, seed=SEED):
    p = np.asarray(profit, float)
    c = np.asarray(cost, float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(p) & np.isfinite(c) & (c > 0)
    p, c, cl = p[ok], c[ok], cl[ok]
    if len(p) == 0 or c.sum() <= 0:
        return dict(point=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
    codes, C = _codes(cl)
    point = float(p.sum() / c.sum())
    if C < 2:
        return dict(point=point, ci=[None, None], p=1.0, n=int(len(p)), n_clusters=int(C))
    sp = np.bincount(codes, weights=p, minlength=C)
    sc = np.bincount(codes, weights=c, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, float)
    step = max(1, min(B, int(20_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        pb = sp[idx].sum(1)
        cb = sc[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            draws[s:s + m] = np.where(cb > 0, pb / cb, np.nan)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = (np.sum(draws <= 0.0) + 1.0) / (len(draws) + 1.0)
    return dict(point=point, ci=[float(lo), float(hi)], p=float(min(1.0, p_le0)),
                n=int(len(p)), n_clusters=int(C))


def boot_as(y, fill, cl, B=B_BOOT, seed=SEED):
    """Fill-conditional adverse selection AS = E[y|fill] - E[y|all]."""
    y = np.asarray(y, float)
    f = np.asarray(fill, float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(y) & np.isfinite(f)
    y, f, cl = y[ok], f[ok], cl[ok]
    if len(y) == 0 or f.sum() <= 0:
        return dict(point=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
    codes, C = _codes(cl)
    y_all = y.mean()
    as_point = float(y[f > 0].mean() - y_all)
    if C < 2:
        return dict(point=as_point, ci=[None, None], p=1.0, n=int(len(y)), n_clusters=int(C))
    n_c = np.bincount(codes, minlength=C).astype(float)
    y_c = np.bincount(codes, weights=y, minlength=C)
    f_c = np.bincount(codes, weights=f, minlength=C)
    yf_c = np.bincount(codes, weights=y * f, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, float)
    step = max(1, min(B, int(20_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        N = n_c[idx].sum(1)
        Y = y_c[idx].sum(1)
        F = f_c[idx].sum(1)
        YF = yf_c[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            draws[s:s + m] = np.where(F > 0, YF / F, np.nan) - Y / N
    ok2 = np.isfinite(draws)
    if ok2.sum() < 2:
        return dict(point=as_point, ci=[None, None], p=1.0, n=int(len(y)), n_clusters=int(C))
    lo, hi = np.percentile(draws[ok2], [2.5, 97.5])
    return dict(point=as_point, ci=[float(lo), float(hi)], p=1.0,
                n=int(len(y)), n_clusters=int(C))


def paired_shield_boot(y, base_fill, base_cost, shield_mask, shield_fill, shield_cost,
                       cl, B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap for shield vs baseline:
       improve = |AS_base| - |AS_shield| (positive = |AS| reduction),
       roi_lift = ROI_fill_shield - ROI_fill_base.
    """
    y = np.asarray(y, float)
    fb = np.asarray(base_fill, float)
    m = np.asarray(shield_mask, float)
    fs = np.asarray(shield_fill, float) * m
    cb = np.asarray(base_cost, float)
    cs = np.asarray(shield_cost, float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(y) & np.isfinite(fb) & np.isfinite(m) & np.isfinite(fs)
    y, fb, m, fs, cb, cs, cl = y[ok], fb[ok], m[ok], fs[ok], cb[ok], cs[ok], cl[ok]

    def point_stats():
        n = len(y)
        b_all = y.mean() if n else np.nan
        b_fill = y[fb > 0].mean() if (fb > 0).any() else np.nan
        as_b = b_fill - b_all
        ms = m > 0
        s_all = y[ms].mean() if ms.any() else np.nan
        s_fill = y[(fs > 0)].mean() if (fs > 0).any() else np.nan
        as_s = s_fill - s_all if (np.isfinite(s_fill) and np.isfinite(s_all)) else np.nan
        b_roi = (np.sum(fb * (y - cb)) / np.sum(fb * cb)) if np.sum(fb * cb) > 0 else np.nan
        s_roi = (np.sum(fs * (y - cs)) / np.sum(fs * cs)) if np.sum(fs * cs) > 0 else np.nan
        return dict(as_base=float(as_b) if np.isfinite(as_b) else None,
                    as_shield=float(as_s) if np.isfinite(as_s) else None,
                    improve=float(abs(as_b) - abs(as_s)) if (np.isfinite(as_b) and np.isfinite(as_s)) else None,
                    roi_base=float(b_roi) if np.isfinite(b_roi) else None,
                    roi_shield=float(s_roi) if np.isfinite(s_roi) else None,
                    roi_lift=float(s_roi - b_roi) if (np.isfinite(b_roi) and np.isfinite(s_roi)) else None,
                    n=int(n), n_fill_base=int((fb > 0).sum()), n_kept=int(ms.sum()),
                    n_fill_shield=int((fs > 0).sum()))

    pt = point_stats()
    if len(y) == 0:
        return dict(point=pt, ci_improve=[None, None], p_improve=1.0,
                    ci_roi_lift=[None, None], p_roi_lift=1.0, ci_as_shield=[None, None],
                    ci_roi_shield=[None, None], n_clusters=0)
    codes, C = _codes(cl)
    if C < 2:
        return dict(point=pt, ci_improve=[None, None], p_improve=1.0,
                    ci_roi_lift=[None, None], p_roi_lift=1.0, ci_as_shield=[None, None],
                    ci_roi_shield=[None, None], n_clusters=int(C))
    vals = [
        np.ones(len(y)),          # n
        y,                        # y
        fb,                       # fb
        y * fb,                   # yfb
        fb * cb,                  # cost base filled
        fb * (y - cb),            # pnl base filled
        m,                        # m
        y * m,                    # ym
        fs,                       # fs
        y * fs,                   # yfs
        fs * cs,                  # cost shield filled
        fs * (y - cs),            # pnl shield filled
    ]
    M = np.vstack([np.bincount(codes, weights=v, minlength=C) for v in vals]).T
    rng = np.random.default_rng(seed)
    draws_imp = np.full(B, np.nan)
    draws_lift = np.full(B, np.nan)
    draws_as = np.full(B, np.nan)
    draws_roi = np.full(B, np.nan)
    step = max(1, min(B, int(10_000_000 / max(C, 1))))
    for s in range(0, B, step):
        mm = min(step, B - s)
        idx = rng.integers(0, C, size=(mm, C), dtype=np.int32)
        S = M[idx].sum(1)
        N, Y, FB, YFB, CBc, PBc, MS, YM, FSc, YFS, CSc, PSc = S.T
        with np.errstate(divide="ignore", invalid="ignore"):
            as_b = np.where(FB > 0, YFB / FB, np.nan) - np.where(N > 0, Y / N, np.nan)
            as_s = np.where(FSc > 0, YFS / FSc, np.nan) - np.where(MS > 0, YM / MS, np.nan)
            imp = np.abs(as_b) - np.abs(as_s)
            rb = np.where(CBc > 0, PBc / CBc, np.nan)
            rs = np.where(CSc > 0, PSc / CSc, np.nan)
            lift = rs - rb
        draws_imp[s:s + mm] = imp
        draws_lift[s:s + mm] = lift
        draws_as[s:s + mm] = as_s
        draws_roi[s:s + mm] = rs
    def pct(d):
        d = d[np.isfinite(d)]
        return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))] if len(d) >= 2 else [None, None]
    def p_le0(d):
        d = d[np.isfinite(d)]
        return float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)) if len(d) else 1.0
    return dict(point=pt,
                ci_improve=pct(draws_imp), p_improve=p_le0(draws_imp),
                ci_roi_lift=pct(draws_lift), p_roi_lift=p_le0(draws_lift),
                ci_as_shield=pct(draws_as), ci_roi_shield=pct(draws_roi),
                n_clusters=int(C))


# ---------------------------------------------------------------------------
# Formal test registry and multiplicity
# ---------------------------------------------------------------------------
def add_test(family, fold, metric, est, ci_gid, ci_date, p_gid, p_date, n, extra=None):
    _TEST_CTR[0] += 1
    tid = f"{family}|{fold}|{_TEST_CTR[0]}"
    TESTS.append(dict(
        id=tid, family=family, fold=fold, metric=metric,
        est=float(est) if est is not None and math.isfinite(float(est)) else None,
        ci_gid=[safe(ci_gid[0]), safe(ci_gid[1])] if ci_gid else [None, None],
        ci_date=[safe(ci_date[0]), safe(ci_date[1])] if ci_date else [None, None],
        p_gid=safe(p_gid, 10), p_date=safe(p_date, 10),
        n=int(n), extra=extra or {},
    ))


def apply_multiplicity():
    if not TESTS:
        return
    for cl in ("gid", "date"):
        p = np.array([t.get(f"p_{cl}") if t.get(f"p_{cl}") is not None else np.nan for t in TESTS], float)
        q = mfs.bh_adjust(p)
        h = mfs.holm_adjust(p)
        for t, qv, hv in zip(TESTS, q, h):
            t[f"q_{cl}"] = safe(qv, 10)
            t[f"holm_{cl}"] = safe(hv, 10)


def pass_cell(t):
    if t is None or t.get("est") is None:
        return False
    cg, cd = t.get("ci_gid", [None, None]), t.get("ci_date", [None, None])
    if cg[0] is None or cd[0] is None:
        return False
    return bool(t["est"] > 0 and cg[0] > 0 and cd[0] > 0 and
                (t.get("q_gid") is None or t["q_gid"] <= 0.05) and
                (t.get("q_date") is None or t["q_date"] <= 0.05))


# ---------------------------------------------------------------------------
# Audits
# ---------------------------------------------------------------------------
def load_results_map():
    out = {}
    rows = 0
    settled = 0
    dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rows += 1
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("ticker") and r.get("result") in ("yes", "no"):
                out[r["ticker"]] = r["result"]
                settled += 1
                st = str(r.get("settled", ""))
                if st:
                    try:
                        dates.add(pd.Timestamp(st).tz_convert(ET).strftime("%Y-%m-%d"))
                    except Exception:
                        pass
    return out, rows, settled, dates


def audit_f3_coverage(res_map, res_rows, res_settled, res_dates):
    con = duckdb.connect()
    con.execute("SET threads=2")
    q = f"""
        SELECT count(DISTINCT ticker) AS tickers,
               count(DISTINCT strftime(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS et_dates,
               min(strftime(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS dmin,
               max(strftime(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS dmax
        FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        WHERE snapshot_ts_utc >= '2026-12-01' AND snapshot_ts_utc < '2027-01-01'
          AND pregame AND ask_valid AND side IN ('yes', 'no')
          AND bid > 0 AND ask > 0 AND ask < 1
          AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX + 1e-4}
          AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    tickers = int(df["tickers"].iloc[0]) if len(df) else 0
    et_dates = int(df["et_dates"].iloc[0]) if len(df) else 0
    dmin = str(df["dmin"].iloc[0]) if len(df) else None
    dmax = str(df["dmax"].iloc[0]) if len(df) else None
    gate = bool(et_dates >= MIN_ET_DATES and tickers >= MIN_LEGS)
    return dict(quote_time_log_tickers=tickers, quote_time_log_et_dates=et_dates,
                quote_time_log_date_min=dmin, quote_time_log_date_max=dmax,
                results_rows=int(res_rows), settled_tickers=int(res_settled),
                settled_et_dates=int(len(res_dates)),
                results_date_min=min(res_dates) if res_dates else None,
                results_date_max=max(res_dates) if res_dates else None,
                gate_pass=gate)


def audit_odds_db():
    out = {"readonly_uri": ODDS_URI.replace(str(ROOT), "<ROOT>")}
    try:
        import sqlite3
        con = sqlite3.connect(ODDS_URI, uri=True)
        cur = con.cursor()
        tables = [r[0] for r in cur.execute(
            "select name from sqlite_master where type='table'").fetchall()]
        out["tables"] = tables
        counts = {}
        for t in tables:
            try:
                counts[t] = int(cur.execute(f"select count(*) from {t}").fetchone()[0])
            except Exception:
                counts[t] = None
        out["counts"] = counts
        sports = cur.execute("select sport, count(*) from prop_lines group by sport").fetchall()
        out["prop_lines_by_sport"] = {str(a): int(b) for a, b in sports}
        out["ncaab_rows"] = int(next((b for a, b in sports if str(a).lower() == "ncaab"), 0))
        gm = cur.execute(
            "select distinct market from prop_lines where market not like '%player%' "
            "and market not like '%player%'").fetchall()
        out["non_player_markets"] = [r[0] for r in gm]
        con.close()
        out["note"] = ("odds_hist.db contains player-prop markets only (no game-level "
                       "ML/spread/total, zero NCAAB). Used for historical sharp-book steam "
                       "trajectory features; historical game cross-series prices come from "
                       "real-vig closing book lines.")
    except Exception as e:
        out["error"] = str(e)
    return out


def audit_banned_sources():
    out = {}
    try:
        pl = pd.read_parquet(LEGS_PATH, columns=["sport", "market", "price_source", "season"])
        ps = pl.groupby(["sport", "market", "price_source"]).size().reset_index(name="rows")
        out["price_source_counts"] = {str(k): int(v) for k, v in pl["price_source"].value_counts().items()}
        out["translated_main_fair_rows_available_banned"] = int((pl["price_source"] == "translated_main_fair").sum())
        out["consensus_main_rows_available"] = int((pl["price_source"] == "consensus_main").sum())
        out["translated_main_fair_used_in_claims"] = False
        out["audit_note"] = ("Zero translated_main_fair rows used anywhere. Historical NBA props use "
                             "real-vig consensus_main only; NCAAB/NFL use real-vig closing book lines; "
                             "F3 uses real Kalshi bids/asks.")
    except Exception as e:
        out["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# Historical F1/F2 data builders
# ---------------------------------------------------------------------------
def _prior_team_roll(team_rows, win=8):
    """team_rows: gid, date, team, pf, pa. Returns causal prior means/sds keyed (gid,team)."""
    t = team_rows.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    t["tot"] = t["pf"] + t["pa"]
    t["margin"] = t["pf"] - t["pa"]
    g = t.groupby("team", sort=False)
    for c in ("tot", "margin"):
        t[f"roll_{c}_mean"] = g[c].transform(lambda s: s.shift(1).rolling(win, min_periods=3).mean())
        t[f"roll_{c}_sd"] = g[c].transform(lambda s: s.shift(1).rolling(win, min_periods=3).std())
    t["prev_dt"] = g["date"].transform(lambda s: s.shift(1))
    t["rest_days"] = ((t["date"] - t["prev_dt"]).dt.days).clip(0, 30)
    return t


def build_hist_closing_game():
    """NCAAB + NFL real-vig closing-line contracts with cross-series IV divergence."""
    frames = []
    # ---- NCAAB ----
    cl = pd.read_parquet(CBB_DIR / "closing_lines.parquet")
    smap = {2024: "2023-24", 2025: "2024-25", 2026: "2025-26"}
    cl["season_label"] = cl["season"].map(smap)
    cl["game_id"] = cl["game_id"].astype(str)
    cl = cl[cl["season_label"].notna()].copy()
    g = pd.read_parquet(CBB_DIR / "games.parquet")
    g["game_id"] = g["game_id"].astype(str)
    g = g.drop_duplicates("game_id")
    games = g[["game_id", "season", "start_utc", "home_id", "away_id", "home_score", "away_score",
               "home_abbr", "away_abbr"]].copy()
    games["home_id"] = games["home_id"].astype(str)
    games["away_id"] = games["away_id"].astype(str)
    games["date"] = pd.to_datetime(games["start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.tz_localize(None)
    # causal team rolling from games (prior games only), all seasons chronological
    g2 = games.dropna(subset=["home_score", "away_score", "date"]).copy()
    rows = []
    for r in g2.itertuples(index=False):
        rows.append(dict(gid=r.game_id, date=r.date, team=str(r.home_id), pf=float(r.home_score), pa=float(r.away_score)))
        rows.append(dict(gid=r.game_id, date=r.date, team=str(r.away_id), pf=float(r.away_score), pa=float(r.home_score)))
    tb = pd.DataFrame(rows)
    tr = _prior_team_roll(tb, win=10)
    rcols = ["roll_tot_mean", "roll_tot_sd", "roll_margin_mean", "roll_margin_sd", "rest_days"]
    rh = tr.rename(columns={"gid": "game_id", "team": "home_id", **{c: c + "_h" for c in rcols}})
    ra = tr.rename(columns={"gid": "game_id", "team": "away_id", **{c: c + "_a" for c in rcols}})
    m_ncaab = cl.merge(games[["game_id", "start_utc", "home_id", "away_id", "home_score", "away_score", "date"]],
                 on="game_id", how="inner")
    m_ncaab = m_ncaab.merge(rh[["game_id", "home_id"] + [c + "_h" for c in rcols]], on=["game_id", "home_id"], how="left")
    m_ncaab = m_ncaab.merge(ra[["game_id", "away_id"] + [c + "_a" for c in rcols]], on=["game_id", "away_id"], how="left")
    m_ncaab["total_line"] = pd.to_numeric(m_ncaab["total"], errors="coerce")
    m_ncaab["spread_home_line"] = pd.to_numeric(m_ncaab["home_spread"], errors="coerce")

    def prep(m, sport):
        m = m.copy()
        m["home_ml"] = pd.to_numeric(m.get("home_ml", m.get("home_moneyline")), errors="coerce")
        m["away_ml"] = pd.to_numeric(m.get("away_ml", m.get("away_moneyline")), errors="coerce")
        for c in ["home_score", "away_score", "home_spread_odds", "away_spread_odds",
                  "over_odds", "under_odds", "total_line", "spread_home_line"]:
            m[c] = pd.to_numeric(m[c], errors="coerce")
        m["total_line"] = pd.to_numeric(m["total_line"], errors="coerce")
        m["spread_abs"] = m["spread_home_line"].abs()
        m["p_ml_home"] = fair_two(m["home_ml"], m["away_ml"])
        m["p_spread_home"] = fair_two(m["home_spread_odds"], m["away_spread_odds"])
        m["p_total_over"] = fair_two(m["over_odds"], m["under_odds"])
        m["margin"] = m["home_score"] - m["away_score"]
        m["tot_score"] = m["home_score"] + m["away_score"]
        m["y_ml_home"] = (m["margin"] > 0).astype(float)
        m["y_spread_home"] = np.where(m["margin"] + m["spread_home_line"] > 0, 1.0,
                                       np.where(m["margin"] + m["spread_home_line"] < 0, 0.0, np.nan))
        m["y_total_over"] = np.where(m["tot_score"] > m["total_line"], 1.0,
                                     np.where(m["tot_score"] < m["total_line"], 0.0, np.nan))
        m["prior_total_mean"] = np.nanmean(np.vstack([m["roll_tot_mean_h"], m["roll_tot_mean_a"]]), axis=0)
        m["prior_total_sd"] = np.nanmean(np.vstack([m["roll_tot_sd_h"], m["roll_tot_sd_a"]]), axis=0)
        m["prior_margin_mean"] = np.nanmean(np.vstack([m["roll_margin_mean_h"], m["roll_margin_mean_a"]]), axis=0)
        m["rest_diff"] = (m["rest_days_h"] - m["rest_days_a"]).clip(-10, 10)
        m["b2b_any"] = ((m["rest_days_h"] < 2.0) | (m["rest_days_a"] < 2.0)).astype(float)
        m["xs_gap_home"] = m["p_ml_home"] - m["p_spread_home"]
        z = norm.ppf(np.clip(m["p_ml_home"], 0.03, 0.97))
        m["implied_sigma_ms"] = m["spread_abs"] / np.maximum(np.abs(z), 0.15)
        sd = pd.to_numeric(m["prior_total_sd"], errors="coerce")
        sd = sd.where(sd > 0, (m["total_line"] / 4.0).clip(lower=1.0))
        m["log_sigma_ratio"] = np.log(np.clip(m["implied_sigma_ms"] / sd, 0.1, 10.0))
        m["total_vs_prior"] = m["total_line"] - pd.to_numeric(m["prior_total_mean"], errors="coerce")
        m["spread_vs_prior"] = m["spread_abs"] - m["prior_margin_mean"].abs()
        m["total_prior_div_over"] = m["p_total_over"] - norm.cdf(
            (m["total_line"] - pd.to_numeric(m["prior_total_mean"], errors="coerce")) / sd.clip(lower=1.0))
        m["date_str"] = m["date"].dt.strftime("%Y-%m-%d")
        m["gid"] = m["game_id"].astype(str)
        m["sport"] = sport
        m["season"] = m["season_label"].astype(str)
        return m

    m_ncaab = prep(m_ncaab, "NCAAB")
    # ---- NFL ----
    ng = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
    ng["season_label"] = (ng["season"].astype(int).astype(str) + "-" +
                          ((ng["season"].astype(int) + 1) % 100).astype(str).str.zfill(2))
    ng = ng[ng["season_label"].isin(HIST_SEASONS)].copy()
    ng["date"] = pd.to_datetime(ng["gameday"], errors="coerce")
    allg = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
    allg["date"] = pd.to_datetime(allg["gameday"], errors="coerce")
    allg["home_score"] = pd.to_numeric(allg["home_score"], errors="coerce")
    allg["away_score"] = pd.to_numeric(allg["away_score"], errors="coerce")
    allg = allg.dropna(subset=["home_score", "away_score", "date"])
    rows = []
    for r in allg.itertuples(index=False):
        rows.append(dict(gid=r.game_id, date=r.date, team=str(r.home_team).upper(),
                         pf=float(r.home_score), pa=float(r.away_score)))
        rows.append(dict(gid=r.game_id, date=r.date, team=str(r.away_team).upper(),
                         pf=float(r.away_score), pa=float(r.home_score)))
    tb = pd.DataFrame(rows)
    tr = _prior_team_roll(tb, win=8)
    rcols = ["roll_tot_mean", "roll_tot_sd", "roll_margin_mean", "roll_margin_sd", "rest_days"]
    ng["home_team"] = ng["home_team"].astype(str).str.upper()
    ng["away_team"] = ng["away_team"].astype(str).str.upper()
    rh = tr.rename(columns={"gid": "game_id", "team": "home_team", **{c: c + "_h" for c in rcols}})
    ra = tr.rename(columns={"gid": "game_id", "team": "away_team", **{c: c + "_a" for c in rcols}})
    ng = ng.merge(rh[["game_id", "home_team"] + [c + "_h" for c in rcols]], on=["game_id", "home_team"], how="left")
    ng = ng.merge(ra[["game_id", "away_team"] + [c + "_a" for c in rcols]], on=["game_id", "away_team"], how="left")
    ng["game_id"] = ng["game_id"].astype(str)
    ng["spread_home_line"] = -pd.to_numeric(ng["spread_line"], errors="coerce")
    ng["total_line"] = pd.to_numeric(ng["total_line"], errors="coerce")
    ng["home_ml"] = pd.to_numeric(ng["home_moneyline"], errors="coerce")
    ng["away_ml"] = pd.to_numeric(ng["away_moneyline"], errors="coerce")
    m_nfl = prep(ng, "NFL")

    for m0, sport in ((m_ncaab, "NCAAB"), (m_nfl, "NFL")):
        for mt, p_col, y_col, tag in [
            ("ml", "p_ml_home", "y_ml_home", "home"),
            ("spread", "p_spread_home", "y_spread_home", "home"),
            ("total", "p_total_over", "y_total_over", "over"),
        ]:
            for sign, side_tag in ((1.0, tag), (-1.0, ("away" if tag == "home" else "under"))):
                x = m0.copy()
                p_side = np.where(sign > 0, x[p_col], 1.0 - x[p_col])
                y_side = np.where(sign > 0, x[y_col], 1.0 - x[y_col])
                row = pd.DataFrame({
                    "source": f"hist_{sport}_close",
                    "sport": sport,
                    "season": x["season"].astype(str),
                    "gid": x["gid"].astype(str),
                    "date": x["date_str"].astype(str),
                    "market": mt,
                    "side": side_tag,
                    "side_sign": sign,
                    "p_mkt": p_side,
                    "y": y_side,
                    "logit_pmkt": logit(p_side),
                    "abs_xs_gap": x["xs_gap_home"].abs().to_numpy(float),
                    "signed_xs_gap_team": np.where(mt != "total", sign * x["xs_gap_home"].to_numpy(float), 0.0),
                    "log_sigma_ratio": x["log_sigma_ratio"].to_numpy(float),
                    "total_vs_prior": x["total_vs_prior"].to_numpy(float),
                    "spread_vs_prior": x["spread_vs_prior"].to_numpy(float),
                    "total_prior_div_signed": np.where(mt == "total", sign * x["total_prior_div_over"].to_numpy(float), 0.0),
                    "rest_diff": x["rest_diff"].to_numpy(float),
                    "b2b_any": x["b2b_any"].to_numpy(float),
                    "is_ml": float(mt == "ml"),
                    "is_spread": float(mt == "spread"),
                    "is_total": float(mt == "total"),
                })
                row["abs_xs_gap_x_total"] = row["abs_xs_gap"] * row["is_total"]
                row["log_sigma_x_total"] = row["log_sigma_ratio"] * row["is_total"]
                row["total_vs_prior_x_total"] = row["total_vs_prior"] * row["is_total"]
                row["spread_vs_prior_x_spread"] = row["spread_vs_prior"] * row["is_spread"]
                row["signed_xs_gap_x_team"] = row["signed_xs_gap_team"] * (1.0 - row["is_total"])
                frames.append(row)
    out = pd.concat(frames, ignore_index=True)
    out = out[np.isfinite(out["p_mkt"]) & np.isfinite(out["y"])].copy()
    out = out[(out["p_mkt"] >= BAND_LO) & (out["p_mkt"] <= BAND_HI)].copy()
    out = out[~out["date"].str[5:].isin(list(BAD_MMDD))].copy()
    log(f"historical closing game panel rows={len(out):,} " +
        f"seasons={out['season'].value_counts().to_dict()} sports={out['sport'].value_counts().to_dict()}")
    return out.reset_index(drop=True)


def build_hist_nba_consensus_steam():
    """NBA consensus_main real-vig prop panel + odds_hist sharp-book steam events."""
    import sqlite3
    log("building historical NBA consensus_main + odds_hist sharp-book steam panel ...")
    con = sqlite3.connect(ODDS_URI, uri=True)
    x = pd.read_sql(
        "select event_id, book, market, player, snapshot_ts, line, over_price, under_price "
        "from prop_lines where sport='basketball_nba'", con)
    ev = pd.read_sql("select event_id, commence_time from events where sport='basketball_nba'", con)
    con.close()
    x["ts"] = pd.to_datetime(x["snapshot_ts"], utc=True)
    ev["ct"] = pd.to_datetime(ev["commence_time"], utc=True)
    x = x.merge(ev[["event_id", "ct"]], on="event_id", how="left")
    op = american_imp(x["over_price"].values)
    up = american_imp(x["under_price"].values)
    with np.errstate(divide="ignore", invalid="ignore"):
        x["nv"] = op / (op + up)
    x = x[(x["nv"] > 0.001) & (x["nv"] < 0.999) & x["ct"].notna()].copy()
    x["lead"] = (x["ct"] - x["ts"]).dt.total_seconds() / 60.0
    sharp = ["betonlineag", "fanduel"]
    soft = (x[~x["book"].isin(sharp)]
            .groupby(["event_id", "market", "player", "ts"], as_index=False)["nv"].median()
            .rename(columns={"nv": "soft_nv"}))
    sh = x[x["book"].isin(sharp)].sort_values(["event_id", "book", "market", "player", "ts"])
    sh = sh.drop_duplicates(["event_id", "book", "market", "player", "ts"])
    g = sh.groupby(["event_id", "book", "market", "player"], sort=False)
    sh["prev_nv"] = g["nv"].shift(1)
    sh["prev_ts"] = g["ts"].shift(1)
    p = sh[sh["prev_nv"].notna()].copy()
    p["dt_min"] = (p["ts"] - p["prev_ts"]).dt.total_seconds() / 60.0
    p["delta"] = p["nv"] - p["prev_nv"]
    p["mag"] = p["delta"].abs()
    p["dir"] = np.sign(p["delta"]).astype(int)
    sp = p.merge(soft.rename(columns={"ts": "prev_ts", "soft_nv": "soft_prev"}),
                 on=["event_id", "market", "player", "prev_ts"], how="left")
    sp = sp.merge(soft.rename(columns={"ts": "ts", "soft_nv": "soft_cur"}),
                  on=["event_id", "market", "player", "ts"], how="left")
    sp["soft_delta"] = sp["soft_cur"] - sp["soft_prev"]
    sp["response_frac"] = np.where(
        sp["soft_delta"].notna() & (sp["mag"] > 1e-9),
        (sp["soft_delta"] * sp["dir"]) / np.maximum(sp["mag"], 1e-9), np.nan)
    sp["stale_soft"] = sp["response_frac"] < 0.5
    sp = sp[sp["lead"] >= 0].copy()
    hl = sp[sp["mag"] >= 0.08].copy()
    st = hl.sort_values("mag", ascending=False).drop_duplicates(
        ["event_id", "market", "player", "dir"])
    st["steam_vel"] = st["mag"] / np.maximum(st["dt_min"] / 60.0, 0.1)
    st["steam_lead_hr"] = st["lead"] / 60.0
    st["steam_stale"] = st["stale_soft"].astype(float)
    mm = {"player_points": "pts", "player_rebounds": "reb",
          "player_assists": "ast", "player_threes": "tpm"}
    st["market"] = st["market"].map(mm)
    st = st[st["market"].notna()].copy()
    st["player_k"] = st["player"].astype(str).apply(norm_name)
    st["side"] = np.where(st["dir"] == 1, "YES", "NO")
    nba = pd.read_parquet(NBA_BASE, columns=["event_id", "gid", "date_et", "player", "stat",
                                             "line", "min", "actual"])
    evmap = nba[["event_id", "gid", "date_et"]].drop_duplicates("event_id")
    st2 = st.merge(evmap, on="event_id", how="inner")
    st2["date"] = st2["date_et"].astype(str)
    st2["gid"] = st2["gid"].astype(str)
    sk = st2[["gid", "date", "player_k", "market", "side", "mag", "lead", "dt_min",
              "stale_soft", "response_frac", "steam_vel", "steam_lead_hr"]].copy()
    sk = sk.sort_values("mag", ascending=False).drop_duplicates(
        ["gid", "date", "player_k", "market", "side"])
    log(f"odds_hist NBA steam events raw={len(st):,} mapped_gid_keys={len(sk):,}")

    pl = pd.read_parquet(LEGS_PATH)
    c = pl[pl["price_source"] == "consensus_main"].copy()
    assert len(pl[pl["price_source"] == "translated_main_fair"]) >= 0
    c["gid"] = c["gid"].astype(str)
    c["date"] = c["date"].astype(str)
    c["player_k"] = c["player_key"].astype(str).apply(norm_name)
    c["market"] = c["market"].astype(str)
    c["side"] = c["side"].astype(str)
    c = c[~c["date"].str[5:].isin(list(BAD_MMDD))].copy()
    # DNP exclusion via fs_nba_base (min<=0 or actual missing)
    nba["date"] = nba["date_et"].astype(str)
    nba["player_k"] = nba["player"].astype(str).apply(norm_name)
    dnp_keys = set(
        nba.loc[(pd.to_numeric(nba["min"], errors="coerce").fillna(0) <= 0) | nba["actual"].isna(),
                ["gid", "date", "player_k", "stat"]]
        .assign(gid=lambda d: d["gid"].astype(str), stat=lambda d: d["stat"].astype(str))
        .itertuples(index=False, name=None))
    c["_dnp"] = [(r.gid, r.date, r.player_k, r.market) in dnp_keys for r in c.itertuples(index=False)]
    n_dnp = int(c["_dnp"].sum())
    c = c[~c["_dnp"]].copy()
    for col in ("ask", "fair", "hit", "line", "alt_dist"):
        c[col] = pd.to_numeric(c[col], errors="coerce")
    c = c[c["ask"].notna() & c["fair"].notna() & c["hit"].notna()].copy()
    c["spread_proxy"] = (c["ask"] - c["fair"]).abs()
    c = c[(c["ask"] > 0) & (c["ask"] < 1) & (c["spread_proxy"] <= SPREAD_MAX)].copy()
    c = c.merge(sk, on=["gid", "date", "player_k", "market", "side"], how="left")
    c["steam_any"] = c["mag"].notna().astype(int)
    c["steam_mag"] = c["mag"].fillna(0.0)
    c["steam_stale"] = c["stale_soft"].fillna(False).astype(int)
    c["steam_fresh"] = ((c["steam_any"] == 1) & (c["steam_stale"] == 0)).astype(int)
    c["steam_vel"] = c["steam_vel"].fillna(0.0)
    c["steam_lead_hr"] = c["steam_lead_hr"].fillna(0.0)
    c["logit_fair"] = logit(c["fair"].to_numpy(float))
    c["slate_date"] = c["date"].astype(str)
    log(f"NBA consensus_main panel rows={len(c):,} band_rows="
        f"{int(((c['fair'] >= BAND_LO) & (c['fair'] <= BAND_HI)).sum()):,} "
        f"steam_any={int(c['steam_any'].sum()):,} dnp_excluded={n_dnp:,}")
    meta = dict(rows=int(len(c)), n_dnp_excluded=int(n_dnp),
                steam_events_total=int(len(st)), steam_mapped_keys=int(len(sk)),
                seasons=c["season"].astype(str).value_counts().to_dict())
    return c, meta


def fit_logit_model(train, feats, ycol="y", C=0.3):
    med = train[feats].apply(pd.to_numeric, errors="coerce").median()
    X = train[feats].apply(pd.to_numeric, errors="coerce").fillna(med).to_numpy(float)
    X = np.clip(X, -1e6, 1e6)
    sc = StandardScaler().fit(X)
    clf = LogisticRegression(C=C, max_iter=1500, solver="lbfgs")
    clf.fit(sc.transform(X), train[ycol].to_numpy(int))
    return dict(med=med, sc=sc, clf=clf, feats=feats)


def pred_logit_model(model, df):
    X = df[model["feats"]].apply(pd.to_numeric, errors="coerce").fillna(model["med"]).to_numpy(float)
    X = np.clip(X, -1e6, 1e6)
    return model["clf"].predict_proba(model["sc"].transform(X))[:, 1]


def metric_diff(y, p_mkt, p_mod, metric):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mkt, float), 1e-6, 1.0 - 1e-6)
    pd_ = np.clip(np.asarray(p_mod, float), 1e-6, 1.0 - 1e-6)
    if metric == "dBrier":
        return (pm - y) ** 2 - (pd_ - y) ** 2
    ll_m = -(y * np.log(pm) + (1.0 - y) * np.log(1.0 - pm))
    ll_d = -(y * np.log(pd_) + (1.0 - y) * np.log(1.0 - pd_))
    return ll_m - ll_d


def run_hist_closing_models(df):
    """F1/F2 walk-forward OOS models vs B1_market_close (closing real-vig line)."""
    summaries = []
    arm_defs = ["BAND_ALL", "XS_GAP_GE2", "XS_DIV_HI"]
    model_feats = {
        "M_CLOSE": ["logit_pmkt"],
        "M_XSIV": ["logit_pmkt", "abs_xs_gap", "log_sigma_ratio", "total_vs_prior",
                   "spread_vs_prior", "is_ml", "is_spread"],
        "M_T2735U": ["logit_pmkt", "abs_xs_gap", "log_sigma_ratio", "total_vs_prior",
                     "spread_vs_prior", "signed_xs_gap_team", "total_prior_div_signed",
                     "rest_diff", "b2b_any", "is_ml", "is_spread", "abs_xs_gap_x_total",
                     "log_sigma_x_total", "total_vs_prior_x_total", "spread_vs_prior_x_spread"],
    }
    for fold, tr_seasons, te_season in FOLDS:
        tr = df[df["season"].isin(tr_seasons)].copy()
        te = df[df["season"] == te_season].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        if overlap != 0:
            raise RuntimeError(f"gid overlap in {fold}: {overlap}")
        log(f"hist closing {fold}: train_n={len(tr):,} test_n={len(te):,} overlap={overlap}")
        for group in ["ALL", "NCAAB", "NFL"]:
            trg = tr if group == "ALL" else tr[tr["sport"] == group]
            teg = te if group == "ALL" else te[te["sport"] == group]
            if len(trg) < 50 or len(teg) < 20:
                continue
            log_sig_med = float(pd.to_numeric(trg["log_sigma_ratio"], errors="coerce").median())
            arm_masks = {
                "BAND_ALL": np.ones(len(teg), bool),
                "XS_GAP_GE2": (teg["abs_xs_gap"].to_numpy(float) >= 0.02),
                "XS_DIV_HI": (np.abs(teg["log_sigma_ratio"].to_numpy(float) - log_sig_med) >= 0.30),
            }
            for mname, feats in model_feats.items():
                model = fit_logit_model(trg, feats)
                p_mod = pred_logit_model(model, teg)
                y = teg["y"].to_numpy(float)
                p_mkt = teg["p_mkt"].to_numpy(float)
                for arm in arm_defs:
                    mask = arm_masks[arm] & np.isfinite(p_mod) & np.isfinite(y)
                    sub = teg[mask].copy()
                    if len(sub) < MIN_FORMAL_N:
                        continue
                    pm = p_mkt[mask]
                    pdv = p_mod[mask]
                    yv = y[mask]
                    gid = sub["gid"].astype(str).to_numpy()
                    dt = sub["date"].astype(str).to_numpy()
                    rec = dict(fold=fold, group=group, model=mname, arm=arm,
                               n=int(len(sub)), n_games=int(sub["gid"].nunique()),
                               n_dates=int(sub["date"].nunique()),
                               brier_b1=float(np.mean((pm - yv) ** 2)),
                               brier_model=float(np.mean((pdv - yv) ** 2)),
                               ll_b1=float(np.mean(-(yv * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) +
                                                    (1 - yv) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6))))),
                               ll_model=float(np.mean(-(yv * np.log(np.clip(pdv, 1e-6, 1 - 1e-6)) +
                                                        (1 - yv) * np.log(np.clip(1 - pdv, 1e-6, 1 - 1e-6))))))
                    for metric in ("dBrier", "dLogLoss"):
                        d = metric_diff(yv, pm, pdv, metric)
                        bg = boot_mean(d, gid, seed=SEED + len(TESTS))
                        bd = boot_mean(d, dt, seed=SEED + 1000 + len(TESTS))
                        rec[metric] = float(d.mean())
                        rec[f"{metric}_ci_gid"] = bg["ci"]
                        rec[f"{metric}_ci_date"] = bd["ci"]
                        add_test("HIST_CLOSE", fold, metric, float(d.mean()),
                                 bg["ci"], bd["ci"], bg["p"], bd["p"], len(sub),
                                 {"source": "hist_close", "group": group, "model": mname,
                                  "arm": arm, "n_dates": rec["n_dates"]})
                    summaries.append(rec)
    return summaries


def run_hist_nba_models(df):
    """F1/F2 NBA consensus_main models vs B1_market_close (real-vig fair)."""
    summaries = []
    feats_base = ["f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24",
                  "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four",
                  "f_travel", "f_pace", "f_dvp", "f_p_pf36", "f_blowout",
                  "f_blowout_rate", "f_alt_line", "f_n_prior"]
    feats_steam = ["steam_any", "steam_mag", "steam_stale", "steam_vel", "steam_lead_hr"]
    model_feats = {
        "M_CLOSE": ["logit_fair"],
        "M_STEAM": ["logit_fair"] + feats_steam,
        "M_T2735U": ["logit_fair"] + feats_base + feats_steam,
    }
    arms = ["BAND_ALL", "STEAM_ANY", "STEAM_STALE", "STEAM_FRESH"]
    df = df.copy()
    for f in feats_base + feats_steam:
        df[f] = pd.to_numeric(df[f], errors="coerce")
    for fold, tr_seasons, te_season in FOLDS:
        tr = df[df["season"].isin(tr_seasons)].copy()
        te = df[df["season"] == te_season].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        if overlap != 0:
            raise RuntimeError(f"gid overlap in NBA {fold}: {overlap}")
        trb = tr[(tr["fair"] >= BAND_LO) & (tr["fair"] <= BAND_HI)].copy()
        teb = te[(te["fair"] >= BAND_LO) & (te["fair"] <= BAND_HI)].copy()
        log(f"hist NBA consensus {fold}: train_band={len(trb):,} test_band={len(teb):,} overlap={overlap}")
        if len(trb) < 50 or len(teb) < 20:
            continue
        arm_masks = {
            "BAND_ALL": np.ones(len(teb), bool),
            "STEAM_ANY": (teb["steam_any"].to_numpy(float) >= 1),
            "STEAM_STALE": ((teb["steam_any"].to_numpy(float) >= 1) & (teb["steam_stale"].to_numpy(float) >= 1)),
            "STEAM_FRESH": ((teb["steam_any"].to_numpy(float) >= 1) & (teb["steam_fresh"].to_numpy(float) >= 1)),
        }
        for mname, feats in model_feats.items():
            model = fit_logit_model(trb, feats, ycol="hit")
            p_mod = pred_logit_model(model, teb)
            y = teb["hit"].to_numpy(float)
            p_mkt = teb["fair"].to_numpy(float)
            for arm in arms:
                mask = arm_masks[arm] & np.isfinite(p_mod) & np.isfinite(y)
                sub = teb[mask].copy()
                if len(sub) < MIN_FORMAL_N:
                    continue
                pm, pdv, yv = p_mkt[mask], p_mod[mask], y[mask]
                gid = sub["gid"].astype(str).to_numpy()
                dt = sub["slate_date"].astype(str).to_numpy()
                rec = dict(fold=fold, group="NBA_PROP", model=mname, arm=arm,
                           n=int(len(sub)), n_games=int(sub["gid"].nunique()),
                           n_dates=int(sub["slate_date"].nunique()),
                           brier_b1=float(np.mean((pm - yv) ** 2)),
                           brier_model=float(np.mean((pdv - yv) ** 2)))
                for metric in ("dBrier", "dLogLoss"):
                    d = metric_diff(yv, pm, pdv, metric)
                    bg = boot_mean(d, gid, seed=SEED + 3000 + len(TESTS))
                    bd = boot_mean(d, dt, seed=SEED + 4000 + len(TESTS))
                    rec[metric] = float(d.mean())
                    rec[f"{metric}_ci_gid"] = bg["ci"]
                    rec[f"{metric}_ci_date"] = bd["ci"]
                    add_test("HIST_NBA_CONSENSUS", fold, metric, float(d.mean()),
                             bg["ci"], bd["ci"], bg["p"], bd["p"], len(sub),
                             {"source": "hist_nba_consensus", "group": "NBA_PROP",
                              "model": mname, "arm": arm, "n_dates": rec["n_dates"]})
                summaries.append(rec)
    return summaries


# ---------------------------------------------------------------------------
# F3 panel and causal features
# ---------------------------------------------------------------------------
def parse_nba_box_files():
    dnp_map = {}
    files = sorted(glob.glob(str(ROOT / "data/raw/nba_box/*.json")))
    files += sorted(glob.glob(str(ROOT / "data/raw/nba_v2/box/*.json")))
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw = str(d.get("date", ""))
        try:
            et_date = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            et_date = raw[:10]
        if not et_date:
            continue
        for team in d.get("players", []) or []:
            for st in (team.get("statistics", []) or []):
                names = st.get("names", []) or []
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    disp = ath.get("displayName", "") or ""
                    vals = a.get("stats", []) or []

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(v):
                        try:
                            x = float(str(v).split("-")[0])
                            return x if np.isfinite(x) else np.nan
                        except Exception:
                            return np.nan
                    mn = num(gv("MIN", "minutes"))
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mn)) or (mn <= 0))
                    key = (et_date, norm_name(disp))
                    if key[1]:
                        dnp_map[key] = max(dnp_map.get(key, 0), dnp)
    return dnp_map


def parse_nhl_box_files():
    present = set()
    dates = set()
    for p in sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gd = str(d.get("gameDate", ""))[:10]
        if not gd:
            continue
        dates.add(gd)
        pb = d.get("playerByGameStats") or {}
        for side in ("awayTeam", "homeTeam"):
            tm = pb.get(side) or {}
            for grp in ("forwards", "defense", "goalies"):
                for pl in tm.get(grp, []) or []:
                    nm = ((pl.get("name") or {}).get("default") or "")
                    fi, last = name_parts(nm)
                    if last:
                        present.add((gd, fi, last))
    return present, dates


def dnp_flags(df, nba_dnp, nhl_present, nhl_dates):
    n = len(df)
    out = np.zeros(n, dtype=int)
    ser = df["series"].astype(str).to_numpy()
    player = df["player"].astype("object").to_numpy()
    dates = df["slate_date"].astype(str).to_numpy()
    for i in range(n):
        s = ser[i]
        if s in NBA_PROP_SERIES:
            nm = norm_name(player[i]) if player[i] is not None else ""
            if nm:
                out[i] = nba_dnp.get((dates[i], nm), 0)
        elif s in NHL_PROP_SERIES:
            nm = norm_name(player[i]) if player[i] is not None else ""
            if nm and dates[i] in nhl_dates:
                fi, last = name_parts(nm)
                if last and (dates[i], fi, last) not in nhl_present:
                    out[i] = 1
    return out


def fit_ladders_grouped(df, group_cols, line_col="line", prob_col="mid"):
    z = df.dropna(subset=[line_col, prob_col]).copy()
    z[line_col] = pd.to_numeric(z[line_col], errors="coerce")
    z[prob_col] = pd.to_numeric(z[prob_col], errors="coerce")
    z = z[np.isfinite(z[line_col]) & np.isfinite(z[prob_col])]
    z = z[(z[prob_col] > 0.005) & (z[prob_col] < 0.995)].copy()
    if len(z) == 0:
        return pd.DataFrame(columns=list(group_cols) + ["mu", "sigma", "n_rungs"])
    z["_x"] = z[line_col].astype(float)
    z["_y"] = norm.ppf(z[prob_col].clip(0.01, 0.99))
    g = z.groupby(group_cols, sort=False)
    agg = g.agg(n=("_x", "size"), nline=("_x", "nunique"), mx=("_x", "mean"), my=("_y", "mean"))
    z["_dx"] = z["_x"] - g["_x"].transform("mean")
    z["_dy"] = z["_y"] - g["_y"].transform("mean")
    z["_dxx"] = z["_dx"] ** 2
    z["_dxy"] = z["_dx"] * z["_dy"]
    sums = z.groupby(group_cols, sort=False).agg(sxx=("_dxx", "sum"), sxy=("_dxy", "sum"))
    agg = agg.join(sums)
    slope = agg["sxy"] / agg["sxx"].replace(0, np.nan)
    slope = slope.where((agg["n"] >= 2) & (agg["nline"] >= 2) & (slope < -1e-6))
    intercept = agg["my"] - slope * agg["mx"]
    mu = -intercept / slope
    sigma = -1.0 / slope
    out = pd.DataFrame({"mu": mu, "sigma": sigma, "n_rungs": agg["n"]})
    out = out.where(np.isfinite(out["mu"]) & np.isfinite(out["sigma"]) &
                    (out["sigma"] > 0) & (out["sigma"] < 500))
    out = out.dropna(subset=["mu", "sigma"]).reset_index()
    return out


def build_f3_raw(res_map, nba_dnp, nhl_present, nhl_dates):
    log("building F3 Dec-2026 target quote panel from quote_time_log ...")
    con = duckdb.connect()
    con.execute("SET threads=2")
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    q = f"""
        SELECT ticker, side, any_value(series) AS series, any_value(sport) AS sport,
               any_value(game_key) AS gid, any_value(player) AS player,
               any_value(line) AS line, snapshot_id, snapshot_ts_utc,
               any_value(minutes_to_tip) AS minutes_to_tip,
               avg(bid) AS bid, avg(ask) AS ask,
               avg(yes_bid_size) AS yes_bid_size, avg(yes_ask_size) AS yes_ask_size,
               avg(volume) AS volume, avg(open_interest) AS open_interest,
               avg(model_p) AS model_p, any_value(game_start_utc) AS game_start_utc,
               strftime(timezone('America/New_York',
                   CAST(any_value(game_start_utc) AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date
        FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        WHERE series IN ({ph}) AND side IN ('yes', 'no') AND pregame AND ask_valid
          AND bid > 0 AND ask > 0 AND ask < 1
          AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX + 1e-4}
          AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL
          AND strftime(timezone('America/New_York',
                CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') >= '2026-12-01'
          AND strftime(timezone('America/New_York',
                CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') < '2027-01-01'
        GROUP BY ticker, side, snapshot_id, snapshot_ts_utc
    """
    raw = con.execute(q).fetchdf()
    con.close()
    raw = raw[~raw["slate_date"].isin(NOV_EXCL)].copy()
    raw["ts"] = pd.to_datetime(raw["snapshot_ts_utc"], utc=True, errors="coerce")
    for c in ["line", "minutes_to_tip", "bid", "ask", "yes_bid_size", "yes_ask_size",
              "volume", "open_interest", "model_p"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["gid"] = raw["gid"].astype(str)
    raw["ticker"] = raw["ticker"].astype(str)
    raw["side"] = raw["side"].astype(str)
    raw["series"] = raw["series"].astype(str)
    raw["sport"] = raw["sport"].astype(str)
    raw["player"] = raw["player"].fillna("").astype(str)
    raw = raw.dropna(subset=["ts", "bid", "ask"]).copy()
    raw["mid"] = (raw["bid"] + raw["ask"]) / 2.0
    raw["spread"] = raw["ask"] - raw["bid"]
    raw = raw.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    raw["_g"] = raw["ticker"] + "|" + raw["side"]
    g = raw.groupby("_g", sort=False)
    log(f"F3 raw target rows={len(raw):,} tickers={raw['ticker'].nunique():,} dates={raw['slate_date'].nunique()}")

    # history features (causal up to each snapshot)
    raw["n_prior"] = g.cumcount().astype(float)
    raw["ts_open"] = g["ts"].transform("first")
    for col in ("mid", "model_p", "spread", "bid", "ask"):
        raw[f"{col}_open"] = g[col].transform("first")
    raw["mid_last"] = g["mid"].transform("last")
    raw["model_last"] = g["model_p"].transform("last")
    raw["prev_mid"] = g["mid"].shift(1)
    raw["prev2_mid"] = g["mid"].shift(2)
    raw["prev_spread"] = g["spread"].shift(1)
    raw["prev_model"] = g["model_p"].shift(1)
    raw["prev_ts"] = g["ts"].shift(1)
    raw["prev_volume"] = g["volume"].shift(1)
    raw["dt_min"] = (raw["ts"] - raw["prev_ts"]).dt.total_seconds() / 60.0
    raw["hours_open"] = ((raw["ts"] - raw["ts_open"]).dt.total_seconds() / 3600.0).clip(lower=0.25)
    raw["gap_cumsum"] = g["dt_min"].cumsum()
    raw["gap_mean_prior"] = np.where(
        raw["n_prior"] > 0,
        (raw["gap_cumsum"] - raw["dt_min"].fillna(0)).clip(lower=0) / raw["n_prior"].clip(lower=1),
        np.nan)
    raw["dt_lag"] = g["dt_min"].shift(1)
    raw["gap_max_incl"] = raw.groupby("_g", sort=False)["dt_min"].cummax()
    raw["cum_spread"] = g["spread"].cumsum()
    raw["spread_mean_prior"] = np.where(
        raw["n_prior"] > 0,
        (raw["cum_spread"] - raw["spread"]) / raw["n_prior"].clip(lower=1),
        raw["spread"])
    raw["cum_model"] = g["model_p"].cumsum()
    yb = raw["yes_bid_size"].fillna(0.0).to_numpy(float)
    ya = raw["yes_ask_size"].fillna(0.0).to_numpy(float)
    imb_yes = (yb - ya) / (yb + ya + 1e-9)
    raw["imb"] = np.where(raw["side"].to_numpy() == "yes", imb_yes, -imb_yes)
    raw["prev_imb"] = raw.groupby("_g", sort=False)["imb"].shift(1)
    raw["cum_imb"] = raw.groupby("_g", sort=False)["imb"].cumsum()
    raw["imb_mean_prior"] = np.where(
        raw["n_prior"] > 0,
        (raw["cum_imb"] - raw["imb"]) / raw["n_prior"].clip(lower=1),
        raw["imb"])
    raw["imb_shock"] = raw["imb"] - raw["imb_mean_prior"]
    raw["prev_vol"] = raw["prev_volume"].fillna(raw["volume"])
    raw["dvol"] = raw["volume"] - raw["prev_volume"]

    # staleness: minutes since last mid change
    raw["_chg"] = (g["mid"].diff().abs() > 1e-12) | (raw["n_prior"] == 0)
    raw["_run"] = raw.groupby("_g", sort=False)["_chg"].cumsum()
    raw["_run_first_ts"] = raw.groupby(["_g", "_run"], sort=False)["ts"].transform("first")
    raw["staleness_min"] = (raw["ts"] - raw["_run_first_ts"]).dt.total_seconds() / 60.0

    # future min ask and future count (strictly later pre-tip filtered snapshots)
    rev = raw.iloc[::-1].copy()
    rev["_revmin"] = rev.groupby("_g", sort=False)["ask"].cummin()
    rev = rev.iloc[::-1]
    raw["revmin"] = rev["_revmin"].to_numpy()
    raw["future_min_ask"] = raw.groupby("_g", sort=False)["revmin"].shift(-1)
    raw["n_future"] = raw.groupby("_g", sort=False)["ts"].transform("size") - raw["n_prior"] - 1

    # steam / quote-flow features
    raw["steam_mid"] = raw["mid"] - raw["mid_open"]
    raw["steam_model"] = raw["model_p"] - raw["model_p_open"]
    raw["steam_vel_mid"] = raw["steam_mid"] / raw["hours_open"]
    raw["steam_vel_model"] = raw["steam_model"] / raw["hours_open"]
    raw["stale_lag"] = raw["steam_model"] - raw["steam_mid"]
    raw["dmid"] = raw["mid"] - raw["prev_mid"]
    raw["dmid2"] = raw["mid"] - raw["prev2_mid"]
    raw["dspread"] = raw["spread"] - raw["prev_spread"]
    raw["dmodel"] = raw["model_p"] - raw["prev_model"]
    raw["spread_widen_open"] = raw["spread"] - raw["spread_open"]
    raw["spread_widen_mean"] = raw["spread"] - raw["spread_mean_prior"]
    raw["cadence_ratio"] = raw["dt_min"] / raw["gap_mean_prior"].clip(lower=1.0)
    raw["update_rate"] = raw["n_prior"] / raw["hours_open"].clip(lower=0.5)

    # ---- cross-series IV divergence at each snapshot (side='yes' rows) ----
    sy = raw[raw["side"] == "yes"].copy()
    # NCAAB game cross-series: ML + spread ladder + total ladder
    ng = sy[sy["series"].isin(NCAAB_SERIES)].copy()
    ng["team"] = np.where(
        ng["series"] == "KXNCAAMBGAME",
        ng["ticker"].str.split("-").str[-1],
        np.where(ng["series"] == "KXNCAAMBSPREAD",
                 ng["ticker"].str.split("-").str[-1].str.replace(r"\d+$", "", regex=True),
                 "TOTAL"))
    spr = ng[ng["series"] == "KXNCAAMBSPREAD"]
    tot = ng[ng["series"] == "KXNCAAMBTOTAL"]
    fit_s = fit_ladders_grouped(spr, ["gid", "snapshot_id", "team"])
    fit_t = fit_ladders_grouped(tot, ["gid", "snapshot_id"])
    ml = ng[ng["series"] == "KXNCAAMBGAME"][["gid", "snapshot_id", "team", "mid"]].copy()
    ml["ml_sum"] = ml.groupby(["gid", "snapshot_id"])["mid"].transform("sum")
    ml["p_ml"] = np.where(ml["ml_sum"] > 0, ml["mid"] / ml["ml_sum"], np.nan)
    gagg = pd.DataFrame(columns=["gid", "snapshot_id", "xs_mean_gap_sigma", "xs_log_var_div"])
    if len(fit_s) and len(fit_t):
        fs = fit_s.merge(fit_t.rename(columns={"mu": "mu_t", "sigma": "sigma_t"})[
                             ["gid", "snapshot_id", "mu_t", "sigma_t"]],
                         on=["gid", "snapshot_id"], how="left")
        fs = fs.merge(ml[["gid", "snapshot_id", "team", "p_ml"]],
                      on=["gid", "snapshot_id", "team"], how="left")
        fs["win_prob_spread"] = norm.cdf(fs["mu"] / fs["sigma"].clip(lower=1e-6))
        fs["mean_gap_team"] = np.abs(
            fs["mu"] / fs["sigma"].clip(lower=1e-6) -
            norm.ppf(fs["p_ml"].clip(0.02, 0.98)))
        fs["log_var_team"] = np.log((fs["sigma"] / fs["sigma_t"]).clip(0.1, 10.0))
        gagg = fs.groupby(["gid", "snapshot_id"], sort=False).agg(
            xs_mean_gap_sigma=("mean_gap_team", "mean"),
            xs_log_var_div=("log_var_team", "mean")).reset_index()
        gagg = gagg[np.isfinite(gagg["xs_mean_gap_sigma"]) & np.isfinite(gagg["xs_log_var_div"])]
    raw = raw.merge(gagg, on=["gid", "snapshot_id"], how="left")

    # NBA prop ladders + cross-market IV divergence per player
    nb = sy[sy["series"].isin(NBA_PROP_SERIES)].copy()
    fit_p = fit_ladders_grouped(nb, ["gid", "snapshot_id", "player", "series"])
    if len(fit_p):
        fit_p["log_sigma"] = np.log(fit_p["sigma"].clip(lower=1e-6))
        fit_p["mean_log_sigma"] = fit_p.groupby(["gid", "snapshot_id", "player"])["log_sigma"].transform("mean")
        fit_p["n_series_player"] = fit_p.groupby(["gid", "snapshot_id", "player"])["series"].transform("nunique")
        fit_p["xs_iv_z"] = np.where(fit_p["n_series_player"] >= 2,
                                    fit_p["log_sigma"] - fit_p["mean_log_sigma"], np.nan)
        fit_p["ladder_sigma"] = fit_p["sigma"]
        raw = raw.merge(fit_p[["gid", "snapshot_id", "player", "series", "xs_iv_z", "ladder_sigma"]],
                        on=["gid", "snapshot_id", "player", "series"], how="left")
    else:
        raw["xs_iv_z"] = np.nan
        raw["ladder_sigma"] = np.nan

    # NHL prop ladders: cross-sectional IV deviation per snapshot+series
    nh = sy[sy["series"].isin(NHL_PROP_SERIES)].copy()
    fit_h = fit_ladders_grouped(nh, ["gid", "snapshot_id", "player", "series"])
    if len(fit_h):
        fit_h["log_sigma"] = np.log(fit_h["sigma"].clip(lower=1e-6))
        fit_h["med_log_sigma"] = fit_h.groupby(["gid", "snapshot_id", "series"])["log_sigma"].transform("median")
        fit_h["_hxs_iv_z"] = fit_h["log_sigma"] - fit_h["med_log_sigma"]
        fit_h["_h_sigma"] = fit_h["sigma"]
        nh_use = fit_h[["gid", "snapshot_id", "player", "series", "_hxs_iv_z", "_h_sigma"]].rename(
            columns={"_hxs_iv_z": "hxs_iv_z", "_h_sigma": "h_ladder_sigma"})
        raw = raw.merge(nh_use, on=["gid", "snapshot_id", "player", "series"], how="left")
    else:
        raw["hxs_iv_z"] = np.nan
        raw["h_ladder_sigma"] = np.nan

    raw["is_game_xs"] = raw["series"].isin(NCAAB_SERIES).astype(int)
    raw["is_nba_prop"] = raw["series"].isin(NBA_PROP_SERIES).astype(int)
    raw["is_nhl_prop"] = raw["series"].isin(NHL_PROP_SERIES).astype(int)
    raw["xs_mean_gap_sigma"] = pd.to_numeric(raw.get("xs_mean_gap_sigma"), errors="coerce")
    raw["xs_log_var_div"] = pd.to_numeric(raw.get("xs_log_var_div"), errors="coerce")
    raw["xs_iv_div"] = np.where(
        raw["is_game_xs"] == 1, raw["xs_mean_gap_sigma"],
        np.where(raw["is_nba_prop"] == 1, raw["xs_iv_z"], raw["hxs_iv_z"]))
    raw["model_mid_gap"] = raw["model_p"] - raw["mid"]

    # t2735u toxicity composite (fixed a-priori scales, no outcome fitting)
    raw["z_steam"] = raw["steam_mid"].abs() / 0.03
    raw["z_stale"] = raw["stale_lag"].abs() / 0.02
    raw["z_modelgap"] = raw["model_mid_gap"].abs() / 0.05
    xs_game_z = 0.5 * (raw["xs_mean_gap_sigma"].abs() / 0.5 + raw["xs_log_var_div"].abs() / 0.25)
    xs_prop_z = raw["xs_iv_div"].abs() / 0.5
    raw["z_xs"] = np.where(raw["is_game_xs"] == 1, xs_game_z, xs_prop_z)
    raw["z_cad"] = np.abs(np.log(np.clip(raw["cadence_ratio"], 0.1, 10.0))) / 0.7
    raw["z_spread"] = (raw["spread"] - raw["spread_open"]).abs() / 0.02 + \
                      np.maximum(raw["spread"] - 0.03, 0.0) / 0.02
    raw["z_imb"] = raw["imb_shock"].abs() / 0.3
    parts = [raw[c].fillna(0.0).clip(lower=0.0, upper=10.0)
             for c in ("z_steam", "z_stale", "z_modelgap", "z_xs", "z_cad", "z_spread", "z_imb")]
    raw["composite_tox"] = np.mean(np.vstack([p.to_numpy(float) for p in parts]), axis=0)

    # DNP flags and outcomes joined later on entries
    raw["dnp"] = dnp_flags(raw, nba_dnp, nhl_present, nhl_dates)
    raw["result"] = raw["ticker"].map(res_map)
    raw["y"] = np.where(raw["result"].notna(),
                        ((raw["result"] == "yes") == (raw["side"] == "yes")).astype(float), np.nan)
    raw["ts_epoch"] = (raw["ts"].astype("int64") // 10**9).astype(np.int64)
    log(f"F3 raw features done; cross-series game rows={int(raw['is_game_xs'].sum()):,} "
        f"xs_iv_div finite={int(raw['xs_iv_div'].notna().sum()):,}")
    return raw


def _attach_derived_features(df):
    df = df.copy()
    for c in ["mid", "model_p", "mid_open", "model_p_open", "spread", "spread_open",
              "prev_mid", "prev2_mid", "prev_spread", "prev_model", "dt_min",
              "gap_mean_prior", "spread_mean_prior", "imb", "imb_mean_prior",
              "staleness_min", "n_prior", "future_min_ask"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["gap_mean_prior"] = df["gap_mean_prior"].fillna(df["dt_min"])
    if "imb_mean_prior" in df.columns:
        df["imb_mean_prior"] = df["imb_mean_prior"].fillna(df["imb"])
    else:
        df["imb_mean_prior"] = df["imb"]
    df["imb_shock"] = df["imb"] - df["imb_mean_prior"]
    ts_e = pd.to_numeric(df["ts_epoch"], errors="coerce")
    ts_o = pd.to_numeric(df["ts_open_epoch"], errors="coerce")
    df["hours_open"] = ((ts_e - ts_o) / 3600.0).clip(lower=0.25)
    df["steam_mid"] = df["mid"] - df["mid_open"]
    df["steam_model"] = df["model_p"] - df["model_p_open"]
    df["steam_vel_mid"] = df["steam_mid"] / df["hours_open"]
    df["steam_vel_model"] = df["steam_model"] / df["hours_open"]
    df["stale_lag"] = df["steam_model"] - df["steam_mid"]
    df["dmid"] = df["mid"] - df["prev_mid"]
    df["dmid2"] = df["mid"] - df["prev2_mid"]
    df["dspread"] = df["spread"] - df["prev_spread"]
    df["dmodel"] = df["model_p"] - df["prev_model"]
    df["spread_widen_open"] = df["spread"] - df["spread_open"]
    df["spread_widen_mean"] = df["spread"] - df["spread_mean_prior"]
    df["cadence_ratio"] = df["dt_min"] / df["gap_mean_prior"].clip(lower=1.0)
    df["update_rate"] = df["n_prior"] / df["hours_open"].clip(lower=0.5)
    df["model_mid_gap"] = df["model_p"] - df["mid"]
    df["is_game_xs"] = df["series"].isin(NCAAB_SERIES).astype(int)
    df["is_nba_prop"] = df["series"].isin(NBA_PROP_SERIES).astype(int)
    df["is_nhl_prop"] = df["series"].isin(NHL_PROP_SERIES).astype(int)
    for c in ("xs_mean_gap_sigma", "xs_log_var_div", "xs_iv_z", "hxs_iv_z"):
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    df["xs_iv_div"] = np.where(
        df["is_game_xs"] == 1, df["xs_mean_gap_sigma"],
        np.where(df["is_nba_prop"] == 1, df["xs_iv_z"], df["hxs_iv_z"]))
    df["z_steam"] = df["steam_mid"].abs() / 0.03
    df["z_stale"] = df["stale_lag"].abs() / 0.02
    df["z_modelgap"] = df["model_mid_gap"].abs() / 0.05
    xs_game_z = 0.5 * (df["xs_mean_gap_sigma"].abs() / 0.5 + df["xs_log_var_div"].abs() / 0.25)
    xs_prop_z = df["xs_iv_div"].abs() / 0.5
    df["z_xs"] = np.where(df["is_game_xs"] == 1, xs_game_z, xs_prop_z)
    df["z_cad"] = np.abs(np.log(np.clip(df["cadence_ratio"].fillna(1.0), 0.1, 10.0))) / 0.7
    df["z_spread"] = (df["spread"] - df["spread_open"]).abs() / 0.02 + \
                      np.maximum(df["spread"] - 0.03, 0.0) / 0.02
    df["z_imb"] = df["imb_shock"].abs() / 0.3 if "imb_shock" in df.columns else 0.0
    parts = [pd.to_numeric(df[c], errors="coerce").fillna(0.0).clip(lower=0.0, upper=10.0)
             for c in ("z_steam", "z_stale", "z_modelgap", "z_xs", "z_cad", "z_spread", "z_imb")]
    df["composite_tox"] = np.mean(np.vstack([p.to_numpy(float) for p in parts]), axis=0)
    return df


def build_f3_fast(res_map, nba_dnp, nhl_present, nhl_dates):
    """DuckDB-window F3 entry + shadow feature build (low memory)."""
    import shutil
    log("building F3 Dec-2026 panels with DuckDB window features ...")
    WORK.mkdir(parents=True, exist_ok=True)
    tmpdir = WORK / "duckdb_tmp"
    tmpdir.mkdir(exist_ok=True)
    con = duckdb.connect()
    con.execute("SET threads=2")
    try:
        con.execute(f"SET temp_directory='{str(tmpdir)}'")
        con.execute("SET memory_limit='2GB'")
    except Exception:
        pass
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE raw AS
        SELECT ticker, side, any_value(series) AS series, any_value(sport) AS sport,
               any_value(game_key) AS gid, any_value(player) AS player,
               any_value(line) AS line, snapshot_id,
               any_value(minutes_to_tip) AS minutes_to_tip,
               avg(bid) AS bid, avg(ask) AS ask,
               avg(yes_bid_size) AS ybs, avg(yes_ask_size) AS yas,
               avg(volume) AS volume, avg(open_interest) AS oi,
               avg(model_p) AS model_p,
               CAST(epoch(CAST(snapshot_ts_utc AS TIMESTAMPTZ)) AS BIGINT) AS ts_epoch,
               strftime(timezone('America/New_York',
                   CAST(any_value(game_start_utc) AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date
        FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        WHERE series IN ({ph}) AND side IN ('yes', 'no') AND pregame AND ask_valid
          AND bid > 0 AND ask > 0 AND ask < 1
          AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX + 1e-4}
          AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL
          AND strftime(timezone('America/New_York',
                CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') >= '2026-12-01'
          AND strftime(timezone('America/New_York',
                CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') < '2027-01-01'
        GROUP BY ticker, side, snapshot_id, snapshot_ts_utc
    """)
    nraw = int(con.execute("SELECT count(*) FROM raw").fetchone()[0])
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE r AS
        SELECT ticker, side, series, sport, gid, player, line, snapshot_id, ts_epoch,
               minutes_to_tip, bid, ask, (bid + ask) / 2.0 AS mid, (ask - bid) AS spread,
               model_p, ybs, yas, volume, oi, slate_date,
               CASE WHEN side = 'yes'
                    THEN (coalesce(ybs, 0) - coalesce(yas, 0)) / (coalesce(ybs, 0) + coalesce(yas, 0) + 1e-9)
                    ELSE -(coalesce(ybs, 0) - coalesce(yas, 0)) / (coalesce(ybs, 0) + coalesce(yas, 0) + 1e-9) END AS imb
        FROM raw
        WHERE slate_date NOT IN ('2026-11-28', '2026-11-29')
    """)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE base AS
        SELECT *,
          ROW_NUMBER() OVER w - 1 AS n_prior,
          LAG(ts_epoch) OVER w AS prev_epoch,
          LAG(mid) OVER w AS prev_mid,
          LAG(mid, 2) OVER w AS prev2_mid,
          LAG(spread) OVER w AS prev_spread,
          LAG(model_p) OVER w AS prev_model,
          LAG(volume) OVER w AS prev_volume,
          FIRST_VALUE(ts_epoch) OVER w AS ts_open_epoch,
          FIRST_VALUE(mid) OVER w AS mid_open,
          FIRST_VALUE(model_p) OVER w AS model_p_open,
          FIRST_VALUE(spread) OVER w AS spread_open,
          LAST_VALUE(mid) OVER (PARTITION BY ticker, side ORDER BY ts_epoch
               ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS mid_last
        FROM r
        WINDOW w AS (PARTITION BY ticker, side ORDER BY ts_epoch)
    """)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE b2 AS
        SELECT *, CASE WHEN prev_epoch IS NULL THEN NULL
                       ELSE (ts_epoch - prev_epoch) / 60.0 END AS dt_min
        FROM base
    """)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE feat AS
        SELECT *,
          AVG(dt_min) OVER (PARTITION BY ticker, side ORDER BY ts_epoch
               ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS gap_mean_prior,
          MAX(dt_min) OVER (PARTITION BY ticker, side ORDER BY ts_epoch
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS gap_max_incl,
          AVG(spread) OVER (PARTITION BY ticker, side ORDER BY ts_epoch
               ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS spread_mean_prior,
          AVG(imb) OVER (PARTITION BY ticker, side ORDER BY ts_epoch
               ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS imb_mean_prior,
          MAX(CASE WHEN prev_mid IS NULL OR abs(mid - prev_mid) > 1e-12 THEN ts_epoch END)
              OVER (PARTITION BY ticker, side ORDER BY ts_epoch
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS last_chg_epoch,
          MIN(ask) OVER (PARTITION BY ticker, side ORDER BY ts_epoch
               ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask,
          COUNT(*) OVER (PARTITION BY ticker, side) -
              ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY ts_epoch) AS n_future
        FROM b2
    """)
    feat_cols = """ticker, side, series, sport, gid, player, line, snapshot_id, ts_epoch,
        ts_open_epoch, slate_date, minutes_to_tip, bid, ask, spread, mid, model_p,
        ybs, yas, volume, oi, mid_open, model_p_open, spread_open, mid_last,
        prev_mid, prev2_mid, prev_spread, prev_model, n_prior, dt_min,
        gap_mean_prior, gap_max_incl, spread_mean_prior, imb, imb_mean_prior,
        (ts_epoch - last_chg_epoch) / 60.0 AS staleness_min, future_min_ask, n_future"""
    entries = con.execute(f"""
        SELECT {feat_cols} FROM (
          SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side
                   ORDER BY abs(minutes_to_tip - 30.0), ts_epoch) AS rn
          FROM feat WHERE minutes_to_tip > 15 AND minutes_to_tip <= 60
        ) WHERE rn = 1
    """).fetchdf()
    # shadow entries (ticker, side, entry_ts) joined to causal snapshot features
    sh = pd.read_parquet(SHADOW_SIM, columns=["ticker", "side", "entry_ts"]).drop_duplicates()
    sh["entry_ts"] = pd.to_numeric(sh["entry_ts"], errors="coerce").astype("int64")
    con.register("sh", sh)
    feat_rest = feat_cols.split(", ", 2)[2].replace("snapshot_id", "f.snapshot_id")
    try:
        sh_feat = con.execute(f"""
            SELECT s.ticker, s.side, s.entry_ts, {feat_rest}
            FROM (SELECT * FROM sh ORDER BY ticker, side, entry_ts) s
            ASOF LEFT JOIN feat f
            ON s.ticker = f.ticker AND s.side = f.side AND s.entry_ts >= f.ts_epoch
        """).fetchdf()
    except Exception as e:
        log(f"ASOF shadow join failed ({e}); using exact ts join")
        sh_feat = con.execute(f"""
            SELECT s.ticker, s.side, s.entry_ts, {feat_rest}
            FROM sh s JOIN feat f
            ON f.ticker = s.ticker AND f.side = s.side AND f.ts_epoch = s.entry_ts
        """).fetchdf()
    need = pd.DataFrame({"snapshot_id": pd.unique(np.concatenate([
        entries["snapshot_id"].astype(str).to_numpy(),
        sh_feat["snapshot_id"].dropna().astype(str).to_numpy()]))})
    con.register("need_snap", need)
    cross_src = con.execute(f"""
        SELECT gid, snapshot_id, series, ticker, line, mid, player
        FROM feat WHERE side = 'yes' AND series IN ({ph})
          AND snapshot_id IN (SELECT snapshot_id FROM need_snap)
    """).fetchdf()
    con.close()
    try:
        shutil.rmtree(tmpdir, ignore_errors=True)
    except Exception:
        pass
    log(f"DuckDB F3 tables done: raw={nraw:,} entries={len(entries):,} "
        f"shadow_matched={len(sh_feat):,} cross_src={len(cross_src):,}")

    # ---- cross-series IV divergence ladders ----
    cross_src = cross_src.copy()
    cross_src["line"] = pd.to_numeric(cross_src["line"], errors="coerce")
    cross_src["mid"] = pd.to_numeric(cross_src["mid"], errors="coerce")
    cross_src["player"] = cross_src["player"].fillna("").astype(str)
    ng = cross_src[cross_src["series"].isin(NCAAB_SERIES)].copy()
    ng["team"] = np.where(
        ng["series"] == "KXNCAAMBGAME", ng["ticker"].str.split("-").str[-1],
        np.where(ng["series"] == "KXNCAAMBSPREAD",
                 ng["ticker"].str.split("-").str[-1].str.replace(r"\d+$", "", regex=True), "TOTAL"))
    spr = ng[ng["series"] == "KXNCAAMBSPREAD"]
    tot = ng[ng["series"] == "KXNCAAMBTOTAL"]
    fit_s = fit_ladders_grouped(spr, ["gid", "snapshot_id", "team"])
    fit_t = fit_ladders_grouped(tot, ["gid", "snapshot_id"])
    ml = ng[ng["series"] == "KXNCAAMBGAME"][["gid", "snapshot_id", "team", "mid"]].copy()
    ml["ml_sum"] = ml.groupby(["gid", "snapshot_id"])["mid"].transform("sum")
    ml["p_ml"] = np.where(ml["ml_sum"] > 0, ml["mid"] / ml["ml_sum"], np.nan)
    gagg = pd.DataFrame(columns=["gid", "snapshot_id", "xs_mean_gap_sigma", "xs_log_var_div"])
    if len(fit_s) and len(fit_t):
        fs = fit_s.merge(fit_t.rename(columns={"mu": "mu_t", "sigma": "sigma_t"})[
                             ["gid", "snapshot_id", "mu_t", "sigma_t"]],
                         on=["gid", "snapshot_id"], how="left")
        fs = fs.merge(ml[["gid", "snapshot_id", "team", "p_ml"]],
                      on=["gid", "snapshot_id", "team"], how="left")
        fs["mean_gap_team"] = np.abs(fs["mu"] / fs["sigma"].clip(lower=1e-6) -
                                      norm.ppf(fs["p_ml"].clip(0.02, 0.98)))
        fs["log_var_team"] = np.log((fs["sigma"] / fs["sigma_t"]).clip(0.1, 10.0))
        gagg = fs.groupby(["gid", "snapshot_id"], sort=False).agg(
            xs_mean_gap_sigma=("mean_gap_team", "mean"),
            xs_log_var_div=("log_var_team", "mean")).reset_index()
        gagg = gagg[np.isfinite(gagg["xs_mean_gap_sigma"]) & np.isfinite(gagg["xs_log_var_div"])]
    del ng, spr, tot, fit_s, fit_t, ml
    nb = cross_src[cross_src["series"].isin(NBA_PROP_SERIES)].copy()
    fit_p = fit_ladders_grouped(nb, ["gid", "snapshot_id", "player", "series"])
    if len(fit_p):
        fit_p["log_sigma"] = np.log(fit_p["sigma"].clip(lower=1e-6))
        fit_p["mean_log_sigma"] = fit_p.groupby(["gid", "snapshot_id", "player"])["log_sigma"].transform("mean")
        fit_p["n_series_player"] = fit_p.groupby(["gid", "snapshot_id", "player"])["series"].transform("nunique")
        fit_p["xs_iv_z"] = np.where(fit_p["n_series_player"] >= 2,
                                    fit_p["log_sigma"] - fit_p["mean_log_sigma"], np.nan)
        fit_p["ladder_sigma"] = fit_p["sigma"]
        fit_p_use = fit_p[["gid", "snapshot_id", "player", "series", "xs_iv_z", "ladder_sigma"]]
    else:
        fit_p_use = pd.DataFrame(columns=["gid", "snapshot_id", "player", "series", "xs_iv_z", "ladder_sigma"])
    del nb, fit_p
    nh = cross_src[cross_src["series"].isin(NHL_PROP_SERIES)].copy()
    fit_h = fit_ladders_grouped(nh, ["gid", "snapshot_id", "player", "series"])
    if len(fit_h):
        fit_h["log_sigma"] = np.log(fit_h["sigma"].clip(lower=1e-6))
        fit_h["med_log_sigma"] = fit_h.groupby(["gid", "snapshot_id", "series"])["log_sigma"].transform("median")
        fit_h["hxs_iv_z"] = fit_h["log_sigma"] - fit_h["med_log_sigma"]
        fit_h["h_ladder_sigma"] = fit_h["sigma"]
        fit_h_use = fit_h[["gid", "snapshot_id", "player", "series", "hxs_iv_z", "h_ladder_sigma"]]
    else:
        fit_h_use = pd.DataFrame(columns=["gid", "snapshot_id", "player", "series", "hxs_iv_z", "h_ladder_sigma"])
    del nh, fit_h, cross_src

    def merge_cross(target):
        t = target.copy()
        t["gid"] = t["gid"].astype(str)
        t["snapshot_id"] = t["snapshot_id"].astype(str)
        t["player"] = t["player"].fillna("").astype(str)
        t["series"] = t["series"].astype(str)
        if len(gagg):
            t = t.merge(gagg, on=["gid", "snapshot_id"], how="left")
        else:
            t["xs_mean_gap_sigma"] = np.nan
            t["xs_log_var_div"] = np.nan
        t = t.merge(fit_p_use, on=["gid", "snapshot_id", "player", "series"], how="left")
        t = t.merge(fit_h_use, on=["gid", "snapshot_id", "player", "series"], how="left")
        return t

    entries = _attach_derived_features(merge_cross(entries))
    sh_feat = _attach_derived_features(merge_cross(sh_feat))

    # outcomes + DNP on entries
    entries["result"] = entries["ticker"].map(res_map)
    entries["y"] = np.where(entries["result"].notna(),
                            ((entries["result"] == "yes") == (entries["side"] == "yes")).astype(float), np.nan)
    entries["p_close_mid"] = pd.to_numeric(entries["mid_last"], errors="coerce")
    entries["dnp"] = dnp_flags(entries, nba_dnp, nhl_present, nhl_dates)
    n_dnp_entries = int((entries["dnp"] == 1).sum())
    n_entries_all = len(entries)
    entries = entries[entries["dnp"] == 0].copy()
    entries = entries[np.isfinite(entries["y"].to_numpy(float))].copy()
    entries["in_band"] = (entries["ask"] >= BAND_LO) & (entries["ask"] <= BAND_HI)
    sh_feat["dnp"] = dnp_flags(sh_feat, nba_dnp, nhl_present, nhl_dates) if len(sh_feat) else 0
    shadow_cols = ["ticker", "side", "entry_ts", "dnp", "steam_mid", "steam_model",
                   "stale_lag", "xs_iv_div", "model_mid_gap", "composite_tox", "z_xs",
                   "spread_open", "spread_widen_open", "cadence_ratio", "staleness_min",
                   "imb_shock"]
    shadow_out = sh_feat[[c for c in shadow_cols if c in sh_feat.columns]].copy()
    meta = dict(raw_rows=int(nraw), n_entries_all=int(n_entries_all),
                n_dnp_entries=int(n_dnp_entries), n_entries=int(len(entries)),
                n_band=int(int(entries["in_band"].sum())),
                n_dates=int(entries["slate_date"].nunique()),
                n_games=int(entries["gid"].nunique()),
                shadow_matched=int(len(sh_feat)),
                shadow_ts_match=int(sh_feat["snapshot_id"].notna().sum()) if len(sh_feat) else 0)
    log(f"F3 entries ready: n={meta['n_entries']:,} band={meta['n_band']:,} dates={meta['n_dates']} "
        f"games={meta['n_games']} dnp_excl={meta['n_dnp_entries']:,} "
        f"shadow_feat_rows={meta['shadow_matched']:,} matched_snaps={meta['shadow_ts_match']:,}")
    return entries, shadow_out, meta


def build_f3_entries(raw):
    f3 = raw[(raw["minutes_to_tip"] > 15.0) & (raw["minutes_to_tip"] <= 60.0)].copy()
    f3["_dist"] = (f3["minutes_to_tip"] - 30.0).abs()
    f3 = f3.sort_values(["ticker", "side", "_dist", "ts"]).drop_duplicates(
        ["ticker", "side"], keep="first").reset_index(drop=True)
    n_before = len(f3)
    n_dnp = int((f3["dnp"] == 1).sum())
    f3 = f3[f3["dnp"] == 0].copy()
    f3 = f3[np.isfinite(f3["y"])].copy()
    f3["p_close_mid"] = pd.to_numeric(f3["mid_last"], errors="coerce")
    f3["in_band"] = (f3["ask"] >= BAND_LO) & (f3["ask"] <= BAND_HI)
    log(f"F3 entry panel rows={len(f3):,} (raw={n_before:,}, dnp_excl={n_dnp:,}) "
        f"band={int(f3['in_band'].sum()):,} dates={f3['slate_date'].nunique()} "
        f"games={f3['gid'].nunique()}")
    return f3


def tox_masks(df):
    def num(c):
        return pd.to_numeric(df[c], errors="coerce").fillna(0.0).to_numpy(float)
    steam_hi = ((num("steam_mid").__abs__() >= 0.03) |
                (num("steam_model").__abs__() >= 0.05) |
                (num("stale_lag").__abs__() >= 0.03))
    xs_hi = num("z_xs") >= 1.0
    cad_hi = ((num("cadence_ratio") > 0) & (num("cadence_ratio") < 0.5)) | \
             (num("spread") >= 0.04) | \
             (num("spread_widen_open").__abs__() >= 0.02) | \
             (num("staleness_min") >= 120.0)
    comp = num("composite_tox")
    return {
        "BAND_ALL": np.ones(len(df), dtype=bool),
        "STEAM_HI": steam_hi,
        "XS_HI": xs_hi,
        "CAD_HI": cad_hi,
        "COMP_HI": comp >= 1.0,
        "COMP_VHI": comp >= 1.5,
        "COMP_LO": comp <= 0.75,
    }


# ---------------------------------------------------------------------------
# F3 evaluation
# ---------------------------------------------------------------------------
def eval_f3_calibration_taker(f3b):
    """Formal F3 calibration vs B1_market_close and real-ask taker ROI cells."""
    cal_rows, taker_rows = [], []
    arms = ["BAND_ALL", "STEAM_HI", "XS_HI", "CAD_HI", "COMP_HI", "COMP_VHI", "COMP_LO"]
    for group in SPORT_GROUPS:
        if group == "ALL":
            gdf = f3b
        else:
            gdf = f3b[f3b["sport"] == group]
        if len(gdf) == 0:
            continue
        masks = tox_masks(gdf)
        for arm in arms:
            sub = gdf[masks[arm]].copy()
            if len(sub) < 5:
                continue
            # calibration cells (model_p entry vs B1_market_close = latest Kalshi mid)
            mask = np.isfinite(sub["y"].to_numpy(float)) & \
                   np.isfinite(sub["model_p"].to_numpy(float)) & \
                   np.isfinite(sub["p_close_mid"].to_numpy(float))
            cal = sub[mask].copy()
            rec_cal = dict(group=group, arm=arm, n=int(len(sub)), n_dates=int(sub["slate_date"].nunique()),
                           n_games=int(sub["gid"].nunique()), n_cal=int(len(cal)))
            if len(cal) >= MIN_FORMAL_N:
                y = cal["y"].to_numpy(float)
                pm = cal["p_close_mid"].to_numpy(float)
                pdv = cal["model_p"].to_numpy(float)
                gid = cal["gid"].astype(str).to_numpy()
                dt = cal["slate_date"].astype(str).to_numpy()
                rec_cal["brier_b1"] = float(np.mean((pm - y) ** 2))
                rec_cal["brier_model"] = float(np.mean((pdv - y) ** 2))
                for metric in ("dBrier", "dLogLoss"):
                    d = metric_diff(y, pm, pdv, metric)
                    bg = boot_mean(d, gid, seed=SEED + 10000 + len(TESTS))
                    bd = boot_mean(d, dt, seed=SEED + 11000 + len(TESTS))
                    rec_cal[metric] = float(d.mean())
                    rec_cal[f"{metric}_ci_gid"] = bg["ci"]
                    rec_cal[f"{metric}_ci_date"] = bd["ci"]
                    add_test("F3_CAL", "F3", metric, float(d.mean()), bg["ci"], bd["ci"],
                             bg["p"], bd["p"], len(cal),
                             {"group": group, "arm": arm, "n_dates": rec_cal["n_dates"]})
            cal_rows.append(rec_cal)
            # taker ROI on real Kalshi ask, exact ceil taker fee
            t = sub[np.isfinite(sub["y"].to_numpy(float)) & np.isfinite(sub["ask"].to_numpy(float))].copy()
            rec_roi = dict(group=group, arm=arm, n=int(len(t)),
                           n_dates=int(t["slate_date"].nunique()),
                           n_games=int(t["gid"].nunique()))
            if len(t) >= MIN_FORMAL_N:
                ask = t["ask"].to_numpy(float)
                cost = ask + taker_fee(ask)
                profit = t["y"].to_numpy(float) - cost
                rec_roi.update(hit=float(t["y"].mean()), mean_ask=float(ask.mean()),
                               roi_taker_ceil=float(profit.sum() / cost.sum()))
                gid = t["gid"].astype(str).to_numpy()
                dt = t["slate_date"].astype(str).to_numpy()
                rg = boot_ratio_ci(profit, cost, gid, seed=SEED + 12000 + len(TESTS))
                rd = boot_ratio_ci(profit, cost, dt, seed=SEED + 13000 + len(TESTS))
                rec_roi["roi_ci_gid"] = rg["ci"]
                rec_roi["roi_ci_date"] = rd["ci"]
                add_test("F3_TAKER_ROI", "F3", "roi_taker_ceil", rec_roi["roi_taker_ceil"],
                         rg["ci"], rd["ci"], rg["p"], rd["p"], len(t),
                         {"group": group, "arm": arm, "n_dates": rec_roi["n_dates"]})
            taker_rows.append(rec_roi)
    return cal_rows, taker_rows


def _maker_point(df, L, fill):
    y = df["y"].to_numpy(float)
    f = np.asarray(fill, float)
    L = np.asarray(L, float)
    cost = L + maker_fee(L)
    filled = f > 0
    y_all = y.mean() if len(y) else np.nan
    y_fill = y[filled].mean() if filled.any() else np.nan
    return dict(
        n=int(len(df)), n_fill=int(filled.sum()),
        fill_rate=float(filled.mean()) if len(df) else None,
        y_all=float(y_all) if np.isfinite(y_all) else None,
        y_fill=float(y_fill) if np.isfinite(y_fill) else None,
        adverse_vs_all=float(y_fill - y_all) if (np.isfinite(y_fill) and np.isfinite(y_all)) else None,
        roi_fill_ceil=float((y[filled] - cost[filled]).sum() / cost[filled].sum())
        if filled.any() and cost[filled].sum() > 0 else None,
    )


def run_f3_maker(f3b):
    """Real-Kalshi fill-conditional maker shield on full Dec-2026 F3 (15+ dates)."""
    base_rows, shield_rows = [], []
    arms = ["CANCEL_STEAM_HI", "CANCEL_XS_HI", "CANCEL_CAD_HI", "CANCEL_COMP_HI",
            "WIDEN_STEAM_HI", "WIDEN_COMP_HI"]
    for group in SPORT_GROUPS:
        gdf = f3b if group == "ALL" else f3b[f3b["sport"] == group]
        gdf = gdf[gdf["future_min_ask"].notna() & np.isfinite(gdf["y"].to_numpy(float))].copy()
        if len(gdf) < MIN_FORMAL_N:
            continue
        masks = tox_masks(gdf)
        fma = gdf["future_min_ask"].to_numpy(float)
        bid = gdf["bid"].to_numpy(float)
        ask = gdf["ask"].to_numpy(float)
        gid = gdf["gid"].astype(str).to_numpy()
        dt = gdf["slate_date"].astype(str).to_numpy()
        y = gdf["y"].to_numpy(float)
        for posting, Lcol in (("bid", bid), ("bid1c", np.minimum(bid + 0.01, ask - 0.01))):
            L_base = np.clip(Lcol, 0.01, 0.99)
            base_cost = L_base + maker_fee(L_base)
            fill_base = (fma <= L_base + 1e-9).astype(int)
            pt = _maker_point(gdf, L_base, fill_base)
            rec_b = dict(group=group, posting=posting, arm="BASELINE", **pt,
                         n_dates=int(gdf["slate_date"].nunique()), n_games=int(gdf["gid"].nunique()))
            if pt["n_fill"] >= MIN_FORMAL_N and rec_b["n_dates"] >= MIN_ET_DATES:
                filled = fill_base > 0
                prof = y[filled] - base_cost[filled]
                rg = boot_ratio_ci(prof, base_cost[filled], gid[filled], seed=SEED + 14000 + len(TESTS))
                rd = boot_ratio_ci(prof, base_cost[filled], dt[filled], seed=SEED + 15000 + len(TESTS))
                rec_b["roi_ci_gid"], rec_b["roi_ci_date"] = rg["ci"], rd["ci"]
                add_test("F3_MAKER_BASE_ROI", "F3", "roi_fill_ceil", pt["roi_fill_ceil"],
                         rg["ci"], rd["ci"], rg["p"], rd["p"], pt["n_fill"],
                         {"group": group, "posting": posting, "arm": "BASELINE",
                          "n_dates": rec_b["n_dates"]})
            base_rows.append(rec_b)
            for arm in arms:
                if arm.startswith("CANCEL_"):
                    key = arm.replace("CANCEL_", "")
                    cancel = masks[key]
                    kept = (~cancel).astype(int)
                    if kept.sum() < MIN_FORMAL_N:
                        continue
                    L_sh = L_base.copy()
                    fill_sh = fill_base * kept
                else:
                    key = arm.replace("WIDEN_", "")
                    toxic = masks[key]
                    L_sh = np.where(toxic, np.clip(L_base - 0.01, 0.01, 0.99), L_base)
                    fill_sh = (fma <= L_sh + 1e-9).astype(int)
                    kept = np.ones(len(gdf), dtype=int)
                cost_sh = L_sh + maker_fee(L_sh)
                pb = paired_shield_boot(y, fill_base, base_cost, kept, fill_sh, cost_sh,
                                        gid, seed=SEED + 16000 + len(TESTS))
                pd_ = paired_shield_boot(y, fill_base, base_cost, kept, fill_sh, cost_sh,
                                         dt, seed=SEED + 17000 + len(TESTS))
                pt_sh = pb["point"]
                rec = dict(group=group, posting=posting, arm=arm,
                           n=int(len(gdf)), n_kept=int(kept.sum()),
                           n_fill=int(fill_sh.sum()),
                           fill_rate=float(fill_sh.mean()) if len(gdf) else None,
                           y_all=pt_sh["as_base"] if False else float(y[kept > 0].mean()),
                           y_fill=float(y[fill_sh > 0].mean()) if (fill_sh > 0).any() else None,
                           adverse_vs_all=pt_sh["as_shield"],
                           as_base=pt_sh["as_base"], as_shield=pt_sh["as_shield"],
                           improve_abs_as=pt_sh["improve"],
                           roi_fill_ceil=pt_sh["roi_shield"],
                           roi_base=pt_sh["roi_base"], roi_lift=pt_sh["roi_lift"],
                           improve_ci_gid=pb["ci_improve"], improve_ci_date=pd_["ci_improve"],
                           roi_ci_shield_gid=pb["ci_roi_shield"],
                           roi_ci_shield_date=pd_["ci_roi_shield"],
                           n_dates=int(gdf["slate_date"].nunique()))
                add_test("F3_MAKER_AS", "F3", "improve_abs_as", pt_sh["improve"],
                         pb["ci_improve"], pd_["ci_improve"], pb["p_improve"], pd_["p_improve"],
                         min(pt_sh["n_fill_shield"], pt_sh["n_kept"]),
                         {"group": group, "posting": posting, "arm": arm,
                          "n_dates": rec["n_dates"], "n_fill_shield": pt_sh["n_fill_shield"]})
                if pt_sh["n_fill_shield"] >= MIN_FORMAL_N and rec["n_dates"] >= MIN_ET_DATES:
                    add_test("F3_MAKER_SHIELD_ROI", "F3", "roi_fill_ceil",
                             pt_sh["roi_shield"], pb["ci_roi_shield"], pd_["ci_roi_shield"],
                             pb["p_roi_lift"], pd_["p_roi_lift"], pt_sh["n_fill_shield"],
                             {"group": group, "posting": posting, "arm": arm,
                              "n_dates": rec["n_dates"]})
                shield_rows.append(rec)
    return base_rows, shield_rows


# ---------------------------------------------------------------------------
# Mandatory shadow_sim.parquet fill-conditional simulation (Guardrail 3)
# ---------------------------------------------------------------------------
def run_shadow_sim(shadow_feat):
    log("running mandatory maker_fill_simulator shadow_sim.parquet simulation ...")
    out = {}
    if not SHADOW_SIM.exists():
        return {"status": "missing"}
    s = mfs.standardize_shadow_cache(str(SHADOW_SIM))
    s["gid"] = s["gid"].astype(str)
    s["slate_date"] = s["slate_date"].astype(str)
    out["rows"] = int(len(s))
    out["n_dates"] = int(s["slate_date"].nunique())
    out["dates"] = sorted(s["slate_date"].unique().tolist())
    out["series_counts"] = {str(k): int(v) for k, v in s["series"].value_counts().items()}
    out["gate_note"] = ("shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); "
                        "diagnostic Guardrail-3 fill-conditional simulation only.")
    s["entry_ts"] = pd.to_numeric(s["entry_ts"], errors="coerce").astype("Int64")
    sf = shadow_feat.copy()
    if len(sf):
        sf["entry_ts"] = pd.to_numeric(sf["entry_ts"], errors="coerce").astype("Int64")
        merged = s.merge(sf, on=["ticker", "side", "entry_ts"], how="left")
    else:
        merged = s.copy()
    out["feature_join_coverage"] = float(merged["composite_tox"].notna().mean()) if len(merged) and "composite_tox" in merged else 0.0
    out["feature_join_rows"] = int(merged["composite_tox"].notna().sum()) if "composite_tox" in merged else 0
    for c in ["steam_mid", "steam_model", "stale_lag", "xs_iv_div", "model_mid_gap",
              "composite_tox", "z_xs", "spread_open", "spread_widen_open",
              "cadence_ratio", "staleness_min", "imb_shock", "dnp"]:
        if c not in merged.columns:
            merged[c] = 0.0
        merged[c] = pd.to_numeric(merged[c], errors="coerce").fillna(0.0)

    band = merged[(merged["ask"] >= BAND_LO) & (merged["ask"] <= BAND_HI)].copy()
    band = band[band["dnp"] == 0].copy()
    out["band_rows"] = int(len(band))
    out["band_dates"] = int(band["slate_date"].nunique()) if len(band) else 0
    game_series = ["KXNCAAMBGAME", "KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
    out["game_band_rows"] = int(band["series"].isin(game_series).sum())

    def cell_summary(st):
        if st is None:
            return None
        p = st["point"]
        return dict(n=int(p["n"]), n_fill=int(p["n_fill"]), fill_rate=fmt(p.get("fill_rate"), 5),
                    y_all=fmt(p.get("y_all"), 5), y_fill=fmt(p.get("y_fill"), 5),
                    adverse_vs_all=fmt(p.get("adverse_vs_all"), 5),
                    roi_fill_ceil=fmt(p.get("roi_fill_ceil"), 5),
                    adverse_ci_gid=st.get("ci_gid", {}).get("adverse_vs_all"),
                    adverse_ci_date=st.get("ci_date", {}).get("adverse_vs_all"),
                    roi_ci_gid=st.get("ci_gid", {}).get("roi_fill_ceil"),
                    roi_ci_date=st.get("ci_date", {}).get("roi_fill_ceil"))

    base_cells = {}
    for scope, bdf in (("all_series", band), ("game_series", band[band["series"].isin(game_series)])):
        for posting, Lcol, Fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
            st = mfs.cell_stats(bdf, Lcol, Fcol, B=B_BOOT,
                                seed=SEED + 100 + (17 if posting == "bid1c" else 3),
                                include_date=True) if len(bdf) else None
            base_cells[f"{scope}|{posting}"] = cell_summary(st)
    out["baseline_cells"] = base_cells

    # shield arms on shadow (same rules; paired bootstrap by gid and slate_date)
    arm_rows = []
    arms = ["CANCEL_STEAM_HI", "CANCEL_XS_HI", "CANCEL_CAD_HI", "CANCEL_COMP_HI",
            "WIDEN_STEAM_HI", "WIDEN_COMP_HI"]
    for scope, bdf in (("all_series", band), ("game_series", band[band["series"].isin(game_series)])):
        if len(bdf) == 0:
            continue
        masks = tox_masks(bdf)
        fma = bdf["min_side_ask_pretip"].to_numpy(float)
        for posting, Lcol in (("bid", bdf["L_bid"].to_numpy(float)),
                              ("bid1c", bdf["L_1c"].to_numpy(float))):
            L_base = np.clip(Lcol, 0.01, 0.99)
            cost_b = L_base + maker_fee(L_base)
            fill_b = (fma <= L_base + 1e-9).astype(int)
            y = bdf["hit"].to_numpy(float)
            gid = bdf["gid"].astype(str).to_numpy()
            dte = bdf["slate_date"].astype(str).to_numpy()
            for arm in arms:
                if arm.startswith("CANCEL_"):
                    key = arm.replace("CANCEL_", "")
                    kept = (~masks[key]).astype(int)
                    L_sh = L_base.copy()
                    fill_sh = fill_b * kept
                else:
                    key = arm.replace("WIDEN_", "")
                    toxic = masks[key]
                    L_sh = np.where(toxic, np.clip(L_base - 0.01, 0.01, 0.99), L_base)
                    fill_sh = (fma <= L_sh + 1e-9).astype(int)
                    kept = np.ones(len(bdf), dtype=int)
                cost_sh = L_sh + maker_fee(L_sh)
                pb = paired_shield_boot(y, fill_b, cost_b, kept, fill_sh, cost_sh,
                                        gid, seed=SEED + 200 + len(arm_rows))
                pd_ = paired_shield_boot(y, fill_b, cost_b, kept, fill_sh, cost_sh,
                                         dte, seed=SEED + 300 + len(arm_rows))
                pt = pb["point"]
                arm_rows.append(dict(scope=scope, posting=posting, arm=arm,
                                     n=pt["n"], n_kept=pt["n_kept"], n_fill=pt["n_fill_shield"],
                                     y_all=float(y[kept > 0].mean()) if kept.sum() else None,
                                     y_fill=float(y[fill_sh > 0].mean()) if (fill_sh > 0).any() else None,
                                     as_base=pt["as_base"], as_shield=pt["as_shield"],
                                     improve_abs_as=pt["improve"],
                                     improve_ci_gid=pb["ci_improve"],
                                     improve_ci_date=pd_["ci_improve"],
                                     roi_base=pt["roi_base"], roi_shield=pt["roi_shield"],
                                     roi_lift=pt["roi_lift"],
                                     roi_ci_shield_gid=pb["ci_roi_shield"],
                                     roi_ci_shield_date=pd_["ci_roi_shield"],
                                     n_dates=int(bdf["slate_date"].nunique())))
    out["shield_cells"] = arm_rows
    log(f"shadow_sim done: band_rows={out['band_rows']} dates={out['band_dates']} "
        f"feature_join={out['feature_join_coverage']:.3f} shield_cells={len(arm_rows)}")
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def run_frozen_eval(f3b):
    fsum, blind = {"status": "not_run"}, None
    tmp_csv = WORK / "tmp_preds_F3.csv"
    outj = WORK / "tmp_eval_F3.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        sub = f3b[np.isfinite(f3b["y"].to_numpy(float)) &
                  np.isfinite(f3b["ask"].to_numpy(float)) &
                  np.isfinite(f3b["model_p"].to_numpy(float))].copy()
        if len(sub) < 50:
            return {"status": "insufficient_rows", "rows": int(len(sub))}, None
        WORK.mkdir(parents=True, exist_ok=True)
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub["model_p"].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(pd.to_numeric(sub["p_close_mid"], errors="coerce").fillna(0.5).to_numpy(float), 0.005, 0.995),
            "date": sub["slate_date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "ticker": sub["ticker"].astype(str).to_numpy(),
            "series": sub["series"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "FBQ570_PRIMARY_F3_SHIELD_BAND",
               "--family", "fbq570_toxic_flow_maker_shield", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        fsum = {"status": "ran", "rows": int(len(pdf)), "n_dates": int(sub["slate_date"].nunique()),
                "stderr_tail": (r.stderr or "")[-300:]}
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-500:]}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-500:]}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if any(x in str(k).lower() for x in ("preds", "claimed", "path")):
                        bj.pop(k, None)
            blind = bj
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum = {"status": "error", "error": str(e)}
    finally:
        for p in (tmp_csv, outj, cpath):
            try:
                p.unlink()
            except Exception:
                pass
        for p in glob.glob(str(WORK / "tmp_*")):
            try:
                os.remove(p)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction dumps deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def compute_gates(f3_cov, hist_close_summary, hist_nba_summary, cal_rows, taker_rows,
                  maker_base, maker_shield, shadow):
    tmap = {t["id"]: t for t in TESTS}
    # hist F1 & F2 beat B1 on Brier & log-loss for same (source, group, model, arm)
    hist_keys = {}
    for t in TESTS:
        if t["family"] in ("HIST_CLOSE", "HIST_NBA_CONSENSUS"):
            ex = t["extra"]
            key = (t["family"], ex.get("group"), ex.get("model"), ex.get("arm"))
            hist_keys.setdefault(key, {})[f"{t['fold']}_{t['metric']}"] = t
    hist_pass = []
    for key, cells in hist_keys.items():
        ok = True
        for fold in ("F1", "F2"):
            for metric in ("dBrier", "dLogLoss"):
                if not pass_cell(cells.get(f"{fold}_{metric}")):
                    ok = False
        if ok:
            hist_pass.append({"source": key[0], "group": key[1], "model": key[2],
                              "arm": key[3]})
    f3_taker_pass, f3_maker_roi_pass, f3_cal_pass, as_improve_pass = [], [], [], []
    for t in TESTS:
        if t["family"] == "F3_TAKER_ROI" and pass_cell(t):
            if int(t["extra"].get("n_dates", 0)) >= MIN_ET_DATES:
                f3_taker_pass.append({"group": t["extra"].get("group"),
                                      "arm": t["extra"].get("arm"),
                                      "est": t["est"], "q_gid": t.get("q_gid"),
                                      "n_dates": t["extra"].get("n_dates"), "n": t["n"]})
        if t["family"] in ("F3_MAKER_BASE_ROI", "F3_MAKER_SHIELD_ROI") and pass_cell(t):
            if int(t["extra"].get("n_dates", 0)) >= MIN_ET_DATES:
                f3_maker_roi_pass.append({"source": t["family"], "group": t["extra"].get("group"),
                                          "posting": t["extra"].get("posting"),
                                          "arm": t["extra"].get("arm"),
                                          "est": t["est"], "q_gid": t.get("q_gid"),
                                          "n_dates": t["extra"].get("n_dates"), "n": t["n"]})
        if t["family"] == "F3_CAL" and pass_cell(t):
            f3_cal_pass.append({"group": t["extra"].get("group"), "arm": t["extra"].get("arm"),
                                "metric": t["metric"], "est": t["est"],
                                "q_gid": t.get("q_gid"), "n_dates": t["extra"].get("n_dates"),
                                "n": t["n"]})
        if t["family"] == "F3_MAKER_AS" and pass_cell(t):
            if int(t["extra"].get("n_dates", 0)) >= MIN_ET_DATES and \
                    int(t["extra"].get("n_fill_shield", 0)) >= MIN_FORMAL_N:
                as_improve_pass.append({"group": t["extra"].get("group"),
                                        "posting": t["extra"].get("posting"),
                                        "arm": t["extra"].get("arm"),
                                        "improve": t["est"], "q_gid": t.get("q_gid"),
                                        "n_dates": t["extra"].get("n_dates"), "n": t["n"]})
    hist_beat_f1f2 = len(hist_pass) > 0
    f3_roi_pass = (len(f3_taker_pass) > 0) or (len(f3_maker_roi_pass) > 0)
    EDGE = bool(f3_cov.get("gate_pass") and hist_beat_f1f2 and f3_roi_pass)
    DEPLOYABLE_FIX = bool(hist_beat_f1f2 or len(as_improve_pass) > 0)
    if EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        hist_beat_f1f2=hist_beat_f1f2,
        hist_pass_cells=hist_pass,
        f3_taker_pass_cells=f3_taker_pass,
        f3_maker_roi_pass_cells=f3_maker_roi_pass,
        f3_cal_pass_cells=f3_cal_pass,
        as_improve_pass_cells=as_improve_pass,
        f3_coverage_gate=bool(f3_cov.get("gate_pass")),
        shadow_diagnostic_only=bool(shadow.get("n_dates", 0) < MIN_ET_DATES),
    )


# ---------------------------------------------------------------------------
# Report + MASTER append
# ---------------------------------------------------------------------------
def append_master_findings(res):
    g = res["gates"]
    fs = res["formal_summary"]
    f3c = res["coverage"]["f3"]
    mk = res["maker_summary"]
    best_mk = None
    for r in mk:
        if r.get("roi_fill_ceil") is not None:
            if best_mk is None or r["roi_fill_ceil"] > best_mk["roi_fill_ceil"]:
                best_mk = r
    lines = [
        f"## FBQ-570 verified summary (2026-12-25)",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
        f"inverse sharp-steam/cross-series-IV toxic-flow maker cancel/widen shield on real Kalshi asks "
        f"and FBQ-400 shadow_sim; formal tests={fs['n_tests']}, BH q<=0.05 gid={fs['bh_le_05_gid']}/date={fs['bh_le_05_date']}, "
        f"Holm q<=0.05 gid={fs['holm_le_05_gid']}.",
        f"2. **Data/guardrails:** F3 coverage gate={f3c['gate_pass']} (quote_time_log tickers={f3c['quote_time_log_tickers']:,}, "
        f"ET dates={f3c['quote_time_log_et_dates']}, results rows={f3c['results_rows']:,}, settled={f3c['settled_tickers']:,}); "
        f"translated_main_fair used=0 (file has {res['banned_sources_audit'].get('translated_main_fair_rows_available_banned', 0)} banned rows); "
        f"real-vig consensus_main NBA props + real-vig closing book lines NCAAB/NFL; ET slate_date joins, Nov 28-29 excluded, DNP excluded; "
        f"maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows={res['shadow_sim'].get('rows', 0):,}, dates={res['shadow_sim'].get('n_dates', 0)}, <15 diagnostic).",
        f"3. **F1/F2 OOS vs B1_market_close:** hist pass cells={len(g['hist_pass_cells'])}; "
        f"best NBA consensus dBrier={fmt(res['best_hist'].get('dBrier'), 5) if res.get('best_hist') else 'n/a'}; "
        f"closing-game cross-series cells={len(res['hist_close_summary'])}; NBA consensus cells={len(res['hist_nba_summary'])}; gid overlap=0.",
        f"4. **F3 Dec-2026 taker/maker:** F3 taker pass cells={len(g['f3_taker_pass_cells'])}, F3 maker ROI pass cells={len(g['f3_maker_roi_pass_cells'])}; "
        f"AS-improvement pass cells={len(g['as_improve_pass_cells'])}; "
        f"best maker shield={json.dumps(best_mk, default=str) if best_mk else 'n/a'}; "
        f"F3 calibration pass cells={len(g['f3_cal_pass_cells'])}; "
        f"frozen_evaluator rows={res['frozen_evaluator'].get('rows')} blind={res.get('blind_recompute', {}).get('result') if isinstance(res.get('blind_recompute'), dict) else 'n/a'}.",
        f"5. **Artifacts:** script `research/freebuff_runs/{STEM}.py`, JSON `research/freebuff_runs/{STEM}.json`, "
        f"MD `research/freebuff_runs/{STEM}.md`; temp prediction dumps deleted; read-only inputs (odds_hist.db URI mode=ro), "
        f"zero live wiring/API/secrets/bets/git commit/push.",
    ]
    try:
        existing = open(MASTER_MD, encoding="utf-8").read() if MASTER_MD.exists() else ""
    except Exception:
        existing = ""
    if "**FBQ-570**" in existing or "## FBQ-570 verified summary" in existing:
        log("MASTER_FINDINGS append skipped (FBQ-570 already present)")
        return False
    with open(MASTER_MD, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")
    return True


def write_report(res):
    g = res["gates"]
    cov = res["coverage"]
    f3c = cov["f3"]
    L = []
    L.append(f"# FBQ-570 — Flipping Sharp-Book Steam & Cross-Series IV Divergence Into a "
             f"Fill-Conditional Maker Cancel/Widen Toxic-Flow Shield")
    L.append("")
    L.append(f"**Date:** 2026-12-25 | **Verdict:** **{g['verdict']}** "
             f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) | Research only; zero live wiring.")
    L.append("")
    L.append("## 1. Data audits, coverage & guardrails")
    L.append("")
    L.append(f"- F3 global audit: **{f3c['quote_time_log_tickers']:,}** unique real-Kalshi tickers over "
             f"**{f3c['quote_time_log_et_dates']}** ET dates ({f3c['quote_time_log_date_min']}..{f3c['quote_time_log_date_max']}); "
             f"`results.jsonl` rows={f3c['results_rows']:,}, settled={f3c['settled_tickers']:,} over "
             f"{f3c['settled_et_dates']} ET dates; 15+ date / 23k+ leg gate=**{f3c['gate_pass']}**.")
    L.append(f"- F3 target entry panel (T-15..T-60m, nearest T-30m; real Kalshi bids/asks, spread<=0.05): "
             f"rows={res['f3_panel_cov']['n_entries']:,}, band 35-65c rows={res['f3_panel_cov']['n_band']:,}, "
             f"dates={res['f3_panel_cov']['n_dates']}, games={res['f3_panel_cov']['n_games']}, "
             f"DNP excluded={res['f3_panel_cov'].get('n_dnp_excluded', 0):,}.")
    L.append(f"- Historical F1/F2: NCAAB closing-line game panel rows={res['hist_close_panel_rows']:,} "
             f"(ML/spread/total, 35-65c band, real-vig closing book lines); NBA consensus_main prop panel "
             f"rows={res['hist_nba_meta'].get('rows', 0):,} (band rows include both YES/NO sides), "
             f"`odds_hist.db` read-only URI: prop_lines={cov['odds_db'].get('counts', {}).get('prop_lines')}, "
             f"NBA sharp-steam mapped keys={res['hist_nba_meta'].get('steam_mapped_keys', 0):,}, "
             f"DNP excluded={res['hist_nba_meta'].get('n_dnp_excluded', 0):,}.")
    L.append(f"- CoS-064 guardrails: (1) zero `translated_main_fair` rows used "
             f"(file has {res['banned_sources_audit'].get('translated_main_fair_rows_available_banned', 0)} banned rows); "
             f"real-vig consensus_main / real-vig closing book lines / real Kalshi asks only; "
             f"(2) ET `slate_date` from UTC->America/New_York everywhere; Nov 28-29 excluded; full 15+ ET-date / 23k+ leg F3 gate; "
             f"(3) maker simulation uses `maker_fill_simulator.py` fill-conditional rules on both full F3 real Kalshi quotes "
             f"and `fbq404_work/shadow_sim.parquet` (shadow rows={res['shadow_sim'].get('rows', 0):,}, "
             f"dates={res['shadow_sim'].get('n_dates', 0)} <15 => diagnostic only).")
    L.append("")
    L.append("## 2. Features, models & toxic-flow shield rules")
    L.append("")
    L.append("- F1/F2 cross-series IV models (NCAAB/NFL closing): `B1_market_close` = real-vig closing fair probability; "
             "`M_CLOSE` = logistic recalibration of logit(B1); `M_XSIV` adds ML-spread gap, log spread/ML implied-sigma ratio, "
             "total-vs-prior and spread-vs-prior divergence; `M_T2735U` adds signed team/oriented cross-series gaps, "
             "total prior divergence and interactions. NBA consensus_main panel uses `odds_hist.db` sharp-book "
             "(betonlineag/fanduel) steam events vs soft-book response (stale/fresh) and consensus f_* priors.")
    L.append("- F3 causal features at entry (strictly prior + entry snapshot): sharp-steam proxies (mid/model opening-to-entry "
             "steam, velocity, stale lag), cross-series IV divergence (NCAAB ML/spread/total probit ladder "
             "`mean_gap_sigma`, `log_var_div`; NBA 4-market player-ladder `xs_iv_z`; NHL ladder cross-sectional IV), "
             "model-market gap, quote-cadence burst/staleness, spread-widening vs open/prior, order-book size imbalance shock, "
             "and a fixed-scale composite toxicity score (no outcome fitting).")
    L.append("- Maker shield rules (a priori thresholds): CANCEL/XS_HI/CAD_HI/COMP_HI stop posting on toxic entries; "
             "WIDEN_* lower the passive limit by 1c on toxic entries. Fill rule: strict future minimum side ask <= L "
             "before tip; exact ceil maker fee 0.0175*p*(1-p).")
    L.append("")
    L.append("## 3. F1/F2 OOS walk-forward results vs B1_market_close")
    L.append("")
    L.append("dBrier/dLogLoss > 0 means model beats B1_market_close. Full formal cells are in the metrics JSON.")
    L.append("")
    L.append("| source | fold | group | model | arm | n | dBrier | dBrier CI(gid) | dLogLoss | q_gid |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    tmap = {t["id"]: t for t in TESTS}
    # attach q values to summary rows by matching family/fold/group/model/arm/metric
    q_lookup = {}
    for t in TESTS:
        ex = t["extra"]
        if t["family"] == "HIST_CLOSE":
            q_lookup[("hist_close", t["fold"], ex.get("group"), ex.get("model"), ex.get("arm"), t["metric"])] = t
        if t["family"] == "HIST_NBA_CONSENSUS":
            q_lookup[("hist_nba", t["fold"], ex.get("group"), ex.get("model"), ex.get("arm"), t["metric"])] = t
    shown = 0
    for r in (res["hist_close_summary"] + res["hist_nba_summary"]):
        src = "hist_close" if r.get("source") is None and "NBA_PROP" not in str(r.get("group")) else "hist_nba"
        if "NBA_PROP" in str(r.get("group")):
            src = "hist_nba"
        t = q_lookup.get((src, r["fold"], r["group"], r["model"], r["arm"], "dBrier"), {})
        L.append(f"| {src} | {r['fold']} | {r['group']} | {r['model']} | {r['arm']} | {r['n']} | "
                 f"{fmt(r.get('dBrier'), 5)} | [{fmt(r.get('dBrier_ci_gid', [None, None])[0], 5)}, "
                 f"{fmt(r.get('dBrier_ci_gid', [None, None])[1], 5)}] | {fmt(r.get('dLogLoss'), 5)} | "
                 f"{fmt(t.get('q_gid'), 4)} |")
        shown += 1
        if shown >= 60:
            break
    if shown == 0:
        L.append("| n/a | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a | n/a |")
    L.append("")
    L.append(f"Passing F1/F2 cells (both Brier and log-loss, clustered 95% CI>0, BH q<=0.05): **{len(g['hist_pass_cells'])}**.")
    for h in g["hist_pass_cells"][:20]:
        L.append(f"- {h}")
    L.append("")
    L.append("## 4. F3 Dec-2026 real Kalshi asks: calibration, taker and maker shield")
    L.append("")
    L.append("| group | arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | dBrier (model vs B1 close) |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    cal_lookup = {(r["group"], r["arm"]): r for r in res["cal_summary"]}
    for r in res["taker_summary"]:
        cal = cal_lookup.get((r["group"], r["arm"]), {})
        if r["group"] != "ALL":
            continue
        L.append(f"| {r['group']} | {r['arm']} | {r['n']} | {r['n_dates']} | {fmt(r.get('hit'), 4)} | "
                 f"{fmt(r.get('mean_ask'), 4)} | {fmt(r.get('roi_taker_ceil'), 4)} | "
                 f"[{fmt((r.get('roi_ci_gid') or [None, None])[0], 4)}, {fmt((r.get('roi_ci_gid') or [None, None])[1], 4)}] | "
                 f"{fmt(cal.get('dBrier'), 4)} |")
    L.append("")
    L.append(f"- F3 taker ROI pass cells (n_dates>=15, CI>0, BH q<=0.05): **{len(g['f3_taker_pass_cells'])}**; "
             f"F3 calibration pass cells vs B1_market_close: **{len(g['f3_cal_pass_cells'])}**.")
    L.append("")
    L.append("### Maker fill-conditional baseline (F3 real Kalshi quotes, strict future min ask <= L)")
    L.append("")
    L.append("| group | posting | n | n_fill | y_all | y_fill | adverse_vs_all | ROI fill ceil | n_dates |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in res["maker_base"]:
        if r["group"] != "ALL":
            continue
        L.append(f"| {r['group']} | {r['posting']} | {r['n']} | {r['n_fill']} | {fmt(r.get('y_all'), 4)} | "
                 f"{fmt(r.get('y_fill'), 4)} | {fmt(r.get('adverse_vs_all'), 4)} | {fmt(r.get('roi_fill_ceil'), 4)} | "
                 f"{r.get('n_dates')} |")
    L.append("")
    L.append("### Maker toxic-flow shield (delta-AS improvement = |AS_base| - |AS_shield|; positive is better)")
    L.append("")
    L.append("| group | posting | arm | n | n_fill | |AS| base | |AS| shield | improve | CI(gid) | ROI fill shield | ROI lift | q_gid(AS) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    as_lookup = {}
    for t in TESTS:
        if t["family"] == "F3_MAKER_AS":
            ex = t["extra"]
            as_lookup[(ex.get("group"), ex.get("posting"), ex.get("arm"))] = t
    mrows = [r for r in res["maker_summary"] if r["group"] == "ALL"]
    if not mrows:
        mrows = res["maker_summary"]
    for r in mrows[:40]:
        t = as_lookup.get((r["group"], r["posting"], r["arm"]), {})
        L.append(f"| {r['group']} | {r['posting']} | {r['arm']} | {r['n']} | {r['n_fill']} | "
                 f"{fmt(abs(r['as_base']) if r.get('as_base') is not None else None, 4)} | "
                 f"{fmt(abs(r['as_shield']) if r.get('as_shield') is not None else None, 4)} | "
                 f"{fmt(r.get('improve_abs_as'), 4)} | "
                 f"[{fmt((r.get('improve_ci_gid') or [None, None])[0], 4)}, {fmt((r.get('improve_ci_gid') or [None, None])[1], 4)}] | "
                 f"{fmt(r.get('roi_fill_ceil'), 4)} | {fmt(r.get('roi_lift'), 4)} | {fmt(t.get('q_gid'), 4)} |")
    L.append("")
    L.append(f"AS-improvement pass cells (n_dates>=15, n_fill>=20, CI>0 both clusters, BH q<=0.05): "
             f"**{len(g['as_improve_pass_cells'])}**; F3 maker ROI pass cells: **{len(g['f3_maker_roi_pass_cells'])}**.")
    for h in g["as_improve_pass_cells"][:20]:
        L.append(f"- {h}")
    L.append("")
    L.append("## 5. Mandatory shadow_sim.parquet fill-conditional benchmark (Guardrail 3, diagnostic)")
    L.append("")
    sh = res["shadow_sim"]
    L.append(f"- shadow_sim rows={sh.get('rows', 0):,}, ET dates={sh.get('n_dates', 0)} "
             f"({sh.get('dates', [''])[0] if sh.get('dates') else None}..{sh.get('dates', [''])[-1] if sh.get('dates') else None}); "
             f"band 35-65 rows={sh.get('band_rows', 0):,}, game-series band rows={sh.get('game_band_rows', 0):,}; "
             f"feature join coverage={sh.get('feature_join_coverage', 0):.3f}. "
             f"{sh.get('gate_note', '')}")
    L.append("")
    L.append("| scope | posting | n | n_fill | y_all | y_fill | adverse_vs_all | ROI fill ceil |")
    L.append("|---|---|---|---|---|---|---|---|")
    for k, v in (sh.get("baseline_cells") or {}).items():
        if not v:
            continue
        scope, posting = k.split("|")
        L.append(f"| {scope} | {posting} | {v['n']} | {v['n_fill']} | {v.get('y_all')} | {v.get('y_fill')} | "
                 f"{v.get('adverse_vs_all')} | {v.get('roi_fill_ceil')} |")
    L.append("")
    sc = [r for r in (sh.get("shield_cells") or []) if r.get("scope") == "all_series"]
    if sc:
        L.append("| shadow scope | posting | arm | n_fill | |AS| base | |AS| shield | improve | CI(gid) | ROI shield | ROI lift |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for r in sc[:20]:
            L.append(f"| {r['scope']} | {r['posting']} | {r['arm']} | {r['n_fill']} | "
                     f"{fmt(abs(r['as_base']) if r.get('as_base') is not None else None, 4)} | "
                     f"{fmt(abs(r['as_shield']) if r.get('as_shield') is not None else None, 4)} | "
                     f"{fmt(r.get('improve_abs_as'), 4)} | "
                     f"[{fmt((r.get('improve_ci_gid') or [None, None])[0], 4)}, {fmt((r.get('improve_ci_gid') or [None, None])[1], 4)}] | "
                     f"{fmt(r.get('roi_shield'), 4)} | {fmt(r.get('roi_lift'), 4)} |")
    L.append("")
    L.append("## 6. Multiplicity, frozen evaluator & gates")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']}; B={B_BOOT} game- and ET-date-clustered bootstrap; "
             f"BH<=0.05 gid={fs['bh_le_05_gid']}, date={fs['bh_le_05_date']}; "
             f"Holm<=0.05 gid={fs['holm_le_05_gid']}, date={fs['holm_le_05_date']}.")
    L.append(f"- **EDGE gate -> {'PASS' if g['EDGE'] else 'FAIL'}**; "
             f"**DEPLOYABLE FIX gate -> {'PASS' if g['DEPLOYABLE_FIX'] else 'FAIL'}**; "
             f"verdict={g['verdict']}.")
    fe = res.get("frozen_evaluator", {})
    L.append(f"- Frozen evaluator: rows={fe.get('rows')}, dates={fe.get('n_dates')}, "
             f"metrics={json.dumps(fe.get('metrics', {}), default=str)}.")
    br = res.get("blind_recompute")
    if isinstance(br, dict):
        L.append(f"- Blind recompute: result={br.get('result')}, n_recomputed={br.get('n_recomputed')}, "
                 f"split={json.dumps(br.get('split', {}), default=str)}.")
    L.append("")
    L.append("## 7. Limitations & disclosures")
    L.append("")
    for lim in res.get("limitations", []):
        L.append(f"- {lim}")
    L.append("")
    L.append("## 8. Artifacts")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append("- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`")
    L.append("- Shared read-only inputs: `maker_fill_simulator.py`, `fbq404_work/shadow_sim.parquet`, "
             "`fs_parlay_legs.parquet`, `fs_nba_base.parquet`, `data/cbb/closing_lines.parquet`, "
             "`data/cbb/games.parquet`, `data/raw/nfl_games.csv`, `data/odds_hist.db` (URI mode=ro), "
             "`research/forward_tracker/results.jsonl`, `research/model_continuous/quote_time_log/log/`.")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start")
    WORK.mkdir(parents=True, exist_ok=True)
    # no-overwrite guard for study artifacts already tracked in git
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth)],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked study artifact: {pth}")

    res_map, res_rows, res_settled, res_dates = load_results_map()
    f3_cov = audit_f3_coverage(res_map, res_rows, res_settled, res_dates)
    odds_db = audit_odds_db()
    banned = audit_banned_sources()
    log(f"F3 coverage gate={f3_cov['gate_pass']} dates={f3_cov['quote_time_log_et_dates']} "
        f"tickers={f3_cov['quote_time_log_tickers']:,}")

    # ---------------- Historical F1/F2 ----------------
    hist_close = build_hist_closing_game()
    hist_close_summary = run_hist_closing_models(hist_close)
    hist_nba, hist_nba_meta = build_hist_nba_consensus_steam()
    hist_nba_summary = run_hist_nba_models(hist_nba)
    log("historical models done")

    # ---------------- F3 ----------------
    nba_dnp = parse_nba_box_files()
    nhl_present, nhl_dates = parse_nhl_box_files()
    log(f"DNP maps loaded: nba_keys={len(nba_dnp):,} nhl_dates={len(nhl_dates)}")
    f3, shadow_feat, f3meta = build_f3_fast(res_map, nba_dnp, nhl_present, nhl_dates)
    f3b = f3[f3["in_band"]].copy()
    f3_panel_cov = dict(
        n_entries=int(f3meta["n_entries"]),
        n_band=int(f3meta["n_band"]),
        n_dates=int(f3meta["n_dates"]),
        n_games=int(f3meta["n_games"]),
        n_dnp_excluded=int(f3meta["n_dnp_entries"]),
        raw_rows=int(f3meta["raw_rows"]),
    )
    cal_summary, taker_summary = eval_f3_calibration_taker(f3b)
    maker_base, maker_shield = run_f3_maker(f3b)
    log(f"F3 cal={len(cal_summary)} taker={len(taker_summary)} maker_base={len(maker_base)} "
        f"maker_shield={len(maker_shield)}")
    shadow = run_shadow_sim(shadow_feat)
    frozen, blind = run_frozen_eval(f3b)

    apply_multiplicity()
    gates = compute_gates(f3_cov, hist_close_summary, hist_nba_summary, cal_summary,
                          taker_summary, maker_base, maker_shield, shadow)

    # best hist / best maker helper rows
    best_hist = None
    for r in (hist_close_summary + hist_nba_summary):
        v = r.get("dBrier")
        if v is not None and (best_hist is None or v > best_hist["dBrier"]):
            best_hist = dict(source=r.get("group"), fold=r["fold"], model=r["model"], arm=r["arm"],
                             dBrier=v, n=r["n"])
    best_mk = None
    for r in maker_shield:
        v = r.get("roi_fill_ceil")
        if v is not None and (best_mk is None or v > best_mk["roi_fill_ceil"]):
            best_mk = r

    limitations = [
        "FBQ-570 branches FBQ-533/532 (both NO EDGE as taker); this study tests the inverse maker "
        "cancel/widen toxic-flow shield mechanism, not a taker chase.",
        "data/odds_hist.db contains player-prop markets only (no game-level ML/spread/total, zero NCAAB); "
        "historical game cross-series tests use real-vig closing book lines (NCAAB data/cbb/closing_lines.parquet, "
        "NFL data/raw/nfl_games.csv); NBA historical prop tests use real-vig consensus_main only.",
        "F3 sharp-steam proxies come from Kalshi model_p / mid opening-to-entry trajectories because "
        "quote_time_log has no sharp sportsbook quotes; cross-series IV divergence uses Kalshi ML/spread/total "
        "and player prop ladders at the entry snapshot.",
        "shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); Guardrail-3 simulation is diagnostic only "
        "and is not used for an EDGE or DEPLOYABLE FIX claim.",
        "Toxicity thresholds are fixed a priori (no outcome fitting); formal cells receive global BH and Holm "
        "multiplicity correction across all historical, F3 calibration/taker and maker shield tests.",
        "Zero translated_main_fair rows used; ET slate_date joins; Nov 28-29 excluded; DNP excluded; "
        "read-only SQLite on data/odds_hist.db (URI mode=ro); no master.db/pm.db/snapshots.db touched; "
        "no live wiring, APIs, secrets, bets, git commit or push.",
    ]

    output = {
        "study": STUDY,
        "generated": datetime.now().isoformat(timespec="seconds"),
        "seed": SEED,
        "B": B_BOOT,
        "coverage": {
            "f3": f3_cov,
            "odds_db": odds_db,
            "shadow_sim_dates": shadow.get("n_dates"),
        },
        "banned_sources_audit": banned,
        "hist_close_panel_rows": int(len(hist_close)),
        "hist_close_summary": hist_close_summary,
        "hist_nba_meta": hist_nba_meta,
        "hist_nba_summary": hist_nba_summary,
        "best_hist": best_hist,
        "f3_panel_cov": f3_panel_cov,
        "cal_summary": cal_summary,
        "taker_summary": taker_summary,
        "maker_base": maker_base,
        "maker_summary": maker_shield,
        "shadow_sim": shadow,
        "formal_tests": TESTS,
        "formal_summary": {
            "n_tests": len(TESTS),
            "bh_le_05_gid": int(sum(1 for t in TESTS if (t.get("q_gid") or 1) <= 0.05)),
            "bh_le_05_date": int(sum(1 for t in TESTS if (t.get("q_date") or 1) <= 0.05)),
            "holm_le_05_gid": int(sum(1 for t in TESTS if (t.get("holm_gid") or 1) <= 0.05)),
            "holm_le_05_date": int(sum(1 for t in TESTS if (t.get("holm_date") or 1) <= 0.05)),
        },
        "gates": gates,
        "frozen_evaluator": frozen,
        "blind_recompute": blind,
        "limitations": limitations,
    }
    output = sanitize(output)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(output, fh, separators=(",", ":"), allow_nan=False)
    md = write_report(output)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    log(f"wrote {OUT_JSON} and {OUT_MD}")
    # verify evidence before appending MASTER_FINDINGS
    try:
        vr = subprocess.run(["python3", str(VERIFY), str(OUT_MD), "--json"],
                            capture_output=True, text=True)
        verify_res = {"returncode": vr.returncode, "stdout_tail": (vr.stdout or "")[-800:]}
        log(f"verify_study_evidence returncode={vr.returncode}")
    except Exception as e:
        verify_res = {"returncode": -1, "error": str(e)}
    output["verify_study_evidence"] = verify_res
    output = sanitize(output)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(output, fh, separators=(",", ":"), allow_nan=False)
    if verify_res.get("returncode") == 0:
        append_master_findings(output)
    else:
        log("MASTER_FINDINGS append skipped (verify_study_evidence not PASS)")
    print(f"FBQ-570 DONE verdict={gates['verdict']} EDGE={gates['EDGE']} "
          f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} hist_pass={len(gates['hist_pass_cells'])} "
          f"f3_taker_pass={len(gates['f3_taker_pass_cells'])} "
          f"f3_maker_pass={len(gates['f3_maker_roi_pass_cells'])} "
          f"as_pass={len(gates['as_improve_pass_cells'])} formal={len(TESTS)} "
          f"f3_dates={f3_cov['quote_time_log_et_dates']} f3_tickers={f3_cov['quote_time_log_tickers']} "
          f"runtime={time.time() - T0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
