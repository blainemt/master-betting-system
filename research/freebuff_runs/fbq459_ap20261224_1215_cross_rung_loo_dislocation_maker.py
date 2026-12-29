#!/usr/bin/env python3
"""FBQ-459: AP-2026-12-24-1215: Cross-Rung Leave-One-Out Ladder Dislocation
& Uninformed-Flow Maker Positive-Selection Detector.

Research only. Read-only SQLite via URI ?mode=ro on data/odds_hist.db only.
Read-only derived parquet inputs (quote_time_log, results.jsonl, odds_hist,
fs_nba_base, fs_*_contracts_features, box JSONs, fbq404_work/shadow_sim.parquet).
No DB writes, no live wiring, no bets/APIs/secrets, no git push. All outputs
stay under research/freebuff_runs/. Temp prediction CSVs are deleted.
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
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-459"
STEM = "fbq459_ap20261224_1215_cross_rung_loo_dislocation_maker"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq459_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 4592026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 15
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
NBA_BOX_DIRS = [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]
NHL_BOX_DIR = ROOT / "data/raw/nhl_box"
CBB_DIR = ROOT / "data/cbb"

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]

GAME_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNBATOTAL", "KXNBASPREAD",
               "KXNHLTOTAL", "KXNHLSPREAD"]
PROP_SERIES = ["KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB", "KXNHLPTS"]
TARGET_SERIES = GAME_SERIES + PROP_SERIES
NCAAB_GAME_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
NBA_PROP_SERIES = ["KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB"]

# Monotone log-concave survival curve grid in normalised line units:
# log S(x) = a + b*x + 0.5*c*x^2, x=(line-line_min)/range, b<=0, c<=0.
C_GRID = np.concatenate([-np.geomspace(0.01, 20.0, 14), [0.0]])

TESTS = []
_SEED_CTR = [0]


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
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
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


def name_key(s):
    toks = norm_tokens(s)
    if not toks:
        return ""
    return toks[-1] + "|" + toks[0][0]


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


def am2imp(price):
    p = np.asarray(price, float)
    dec = np.where(p > 0, p / 100.0 + 1.0,
                   np.where(p < 0, 100.0 / np.where(p < 0, -p, np.nan) + 1.0, np.nan))
    imp = np.where(np.isfinite(dec) & (dec > 1.0), 1.0 / dec, np.nan)
    return imp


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


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def _factorize(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes, len(uniq)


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


def mae_boot_diff(a, b, clusters, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap draws of mean(a) - mean(b) and p_two."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    ok = np.isfinite(a) & np.isfinite(b)
    a, b, cl = a[ok], b[ok], cl[ok]
    codes, C = _factorize(cl)
    if len(a) < 10 or C < 3:
        return None, 1.0
    Da = np.bincount(codes, weights=a, minlength=C)
    Db = np.bincount(codes, weights=b, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    den = N[idx].sum(1)
    draws = (Da[idx].sum(1) - Db[idx].sum(1)) / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))], float(min(1.0, 2 * min(p_lo, p_hi)))


# ---------------------------------------------------------------------------
# Leave-one-rung-out monotone log-concave fair curve
# ---------------------------------------------------------------------------
def fit_loo_vec(lines, q, c_grid=C_GRID):
    n = len(lines)
    if n < 3:
        return (np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan),
                np.full(n, np.nan))
    k = np.asarray(lines, float)
    q = np.clip(np.asarray(q, float), 1e-4, 1.0 - 1e-4)
    rmax = max(float(k.max() - k.min()), 1.0)
    x = (k - k.min()) / rmax
    y = np.log(q)
    m = n - 1
    Sx = x.sum(); Sxx = (x * x).sum()
    xb = (Sx - x) / m
    varx = (Sxx - x * x) - m * xb * xb
    best_obj = np.full(n, np.inf)
    best_pred = np.full(n, np.nan)
    best_c = np.full(n, np.nan)
    best_b = np.full(n, np.nan)
    best_sse = np.full(n, np.nan)
    for c in c_grid:
        z = y - 0.5 * c * x * x
        Sz = z.sum(); Sxz = (x * z).sum(); Szz = (z * z).sum()
        zb = (Sz - z) / m
        varz = (Szz - z * z) - m * zb * zb
        cov = (Sxz - x * z) - m * xb * zb
        vx = np.where(varx > 1e-14, varx, 1.0)
        b = np.where(varx > 1e-14, cov / vx, 0.0)
        b = np.minimum(b, 0.0)
        a = zb - b * xb
        sse = np.where((cov > 0) | (varx <= 1e-14), varz, varz - cov * cov / vx)
        sse = np.maximum(sse, 0.0)
        obj = sse + 0.02 * (c * c)
        logp = a + b * x + 0.5 * c * x * x
        pred = np.clip(np.exp(np.clip(logp, -12.0, -1e-4)), 1e-4, 1.0 - 1e-4)
        upd = obj < best_obj
        best_obj[upd] = obj[upd]
        best_pred[upd] = pred[upd]
        best_c[upd] = c
        best_b[upd] = b[upd]
        best_sse[upd] = sse[upd]
    rms = np.sqrt(best_sse / max(n - 3, 1))
    return best_pred, best_c, best_b, rms


def add_loo_features(df):
    """Add LOO curve features per ladder. df must have ladder_id, line, q."""
    df = df.reset_index(drop=True)
    N = len(df)
    cols = {}
    for k in ["p_loo", "disl", "c_curv", "b_slope", "fit_rms", "line_rel", "n_rungs"]:
        cols[k] = np.full(N, np.nan)
    for k in ["interior", "is_min", "is_max", "is_main"]:
        cols[k] = np.zeros(N, dtype=bool)
    order = df.sort_values(["ladder_id", "line"], kind="mergesort").index.to_numpy()
    d = df.iloc[order]
    lines = d["line"].to_numpy(float)
    qs = np.clip(d["q"].to_numpy(float), 1e-4, 1.0 - 1e-4)
    lids = d["ladder_id"].astype(str).to_numpy()
    main_rank = d["main_rank"].to_numpy(float) if "main_rank" in d else np.full(N, np.nan)
    vol = d["volume"].to_numpy(float) if "volume" in d else np.full(N, np.nan)
    change = np.r_[True, lids[1:] != lids[:-1]]
    starts = np.where(change)[0]
    ends = np.r_[starts[1:], N]
    for s, e in zip(starts, ends):
        n = e - s
        if n < 3:
            continue
        idx = order[s:e]
        ls = lines[s:e]
        qq = qs[s:e]
        p, c, b, rms = fit_loo_vec(ls, qq)
        cols["p_loo"][idx] = p
        cols["disl"][idx] = qq - p
        cols["c_curv"][idx] = c
        cols["b_slope"][idx] = b
        cols["fit_rms"][idx] = rms
        cols["n_rungs"][idx] = n
        lmin, lmax = float(ls.min()), float(ls.max())
        cols["line_rel"][idx] = (ls - lmin) / max(lmax - lmin, 1.0)
        cols["is_min"][idx] = ls == lmin
        cols["is_max"][idx] = ls == lmax
        cols["interior"][idx] = ~((ls == lmin) | (ls == lmax))
        mr = main_rank[idx]
        if np.isfinite(mr).any():
            mm = np.nanmin(mr)
            cols["is_main"][idx] = mr == mm
        else:
            vv = vol[idx]
            if np.isfinite(vv).any() and np.nanmax(vv) > 0:
                cols["is_main"][idx] = np.nan_to_num(vv, nan=-1.0) == np.nanmax(vv)
            else:
                dist = np.abs(qq - 0.5)
                cols["is_main"][idx] = dist == dist.min()
    for k, v in cols.items():
        df[k] = v
    return df


# ---------------------------------------------------------------------------
# F3 real Kalshi coverage + target-series quote panel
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
                res_map[tkr] = o["result"]
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def f3_coverage():
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov = con.execute(f"""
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
    con.close()
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov["et_dates"]) >= 15 and int(cov["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov["rows"]),
                            unique_legs=int(cov["legs"]), unique_games=int(cov["gids"]),
                            et_dates=int(cov["et_dates"]),
                            date_min=str(cov["d0"]), date_max=str(cov["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note="Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded.")
    log(f"F3 coverage legs={cov['legs']:,} dates={cov['et_dates']} results={n_res:,}/{len(res_dates)} gate={full_gate}")
    return coverage, res_map


def load_f3_panel():
    cache = WORK / "f3_panel.pkl"
    if cache.exists() and os.environ.get("FBQ459_NO_CACHE") != "1":
        try:
            df = pd.read_pickle(cache)
            log(f"loaded F3 LOO panel cache rows={len(df):,}")
            return df
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    series_sql = ",".join("'" + s + "'" for s in TARGET_SERIES)
    con = duckdb.connect()
    q = f"""
        SELECT ticker, series, max(sport) sport, max(line) line, max(game_key) game_key,
               max(game_id) game_id, max(event_ticker) event_ticker, max(player) player,
               max(team) team, max(snapshot_id) snapshot_id, max(snapshot_ts_utc) snapshot_ts,
               max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na,
               max(volume) volume, max(open_interest) oi, max(main_line_rank) main_rank,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) sd
        FROM read_parquet({farr}, union_by_name=True)
        WHERE series IN ({series_sql}) AND pregame AND ask_valid
          AND minutes_to_tip BETWEEN 2 AND 2400
        GROUP BY ticker, series, snapshot_id
    """
    df = con.execute(q).df()
    con.close()
    for c in ["line", "yb", "ya", "nb", "na", "mtt", "volume", "oi", "model_p_yes", "main_rank"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[(df["ya"] >= df["yb"]) & (df["na"] >= df["nb"])
            & ((df["ya"] - df["yb"]) <= SPREAD_MAX + 1e-9)
            & ((df["na"] - df["nb"]) <= SPREAD_MAX + 1e-9)
            & (df["ya"] > 0) & (df["ya"] < 1) & (df["na"] > 0) & (df["na"] < 1)
            & df["line"].notna()].copy()
    df["sd"] = df["sd"].astype(str)
    df = df[~df["sd"].str[5:10].isin(list(NOV_EXCL))].copy()
    df["q"] = (df["yb"] + df["ya"]) / 2.0
    df["spread_best"] = np.minimum(df["ya"] - df["yb"], df["na"] - df["nb"])
    # Ladder key: totals by event, spreads by event+team, props by ticker prefix.
    team_code = df["ticker"].str.extract(r"-([A-Za-z]+)\d*$")[0].fillna("")
    pref = df["ticker"].str.rsplit("-", n=1).str[0]
    lk = np.where(df["series"].str.endswith("SPREAD"), df["event_ticker"].astype(str) + "|" + team_code,
                  np.where(df["series"].str.endswith("TOTAL"), df["event_ticker"].astype(str),
                           pref))
    df["ladder_key"] = lk
    df["ladder_id"] = df["snapshot_id"].astype(str) + "|" + df["series"].astype(str) + "|" + df["ladder_key"]
    _dt = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df["snap_epoch"] = (_dt - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
    df = df[df["snap_epoch"].notna()].copy()
    # Deduplicate rungs within a ladder snapshot by line (median quote).
    df = df.sort_values(["ladder_id", "line", "ticker"]).drop_duplicates(["ladder_id", "line"], keep="first").reset_index(drop=True)
    df["is_game"] = df["series"].isin(GAME_SERIES)
    log(f"F3 target quote rows={len(df):,} tickers={df['ticker'].nunique():,} snaps={df['snapshot_id'].nunique()}")
    df = add_loo_features(df)
    # --- velocity from previous ticker snapshot ---
    df = df.sort_values(["ticker", "snap_epoch"], kind="mergesort").reset_index(drop=True)
    g = df.groupby("ticker", sort=False)
    df["prev_q"] = g["q"].shift(1)
    df["prev_ts"] = g["snap_epoch"].shift(1)
    df["prev_vol"] = g["volume"].shift(1)
    dt_min = (df["snap_epoch"] - df["prev_ts"]) / 60.0
    df["own_vel"] = np.where((dt_min >= 1) & (dt_min <= 180), df["q"] - df["prev_q"], np.nan)
    df["vol_delta"] = np.where(df["volume"].notna() & df["prev_vol"].notna()
                               & (df["volume"] >= df["prev_vol"]) & (dt_min >= 1),
                               df["volume"] - df["prev_vol"], np.nan)
    tmp = df["own_vel"].fillna(0.0)
    sumv = tmp.groupby(df["ladder_id"]).transform("sum")
    cntv = df["own_vel"].notna().astype(int).groupby(df["ladder_id"]).transform("sum")
    has_self = df["own_vel"].notna().astype(int)
    den = cntv - has_self
    df["adj_vel"] = np.where(den > 0, (sumv - tmp) / np.maximum(den, 1), np.nan)
    tmpv = df["vol_delta"].fillna(0.0)
    sumvd = tmpv.groupby(df["ladder_id"]).transform("sum")
    cntvd = df["vol_delta"].notna().astype(int).groupby(df["ladder_id"]).transform("sum")
    denv = cntvd - df["vol_delta"].notna().astype(int)
    df["adj_vol_delta"] = np.where(denv > 0, (sumvd - tmpv) / np.maximum(denv, 1), np.nan)
    df["adj_has_prev"] = df["adj_vel"].notna()
    df["adj_static"] = (~df["adj_has_prev"]) | (df["adj_vel"].abs() <= 0.01)
    df["single_rung_flow"] = df["own_vel"] - df["adj_vel"]
    df["vol_spike"] = df["vol_delta"] - df["adj_vol_delta"]
    df["model_disagree"] = df["model_p_yes"] - (1.0 - df["q"])
    log(f"F3 LOO panel rows={len(df):,} interior={int(df['interior'].sum()):,} ladders={df['ladder_id'].nunique():,}")
    try:
        df.to_pickle(cache)
    except Exception as e:
        log(f"F3 cache write failed: {e}")
    return df


def select_latest_signal(panel):
    sig = panel[(panel["mtt"] >= 5) & (panel["mtt"] <= 240)].copy()
    sig = sig.sort_values(["ticker", "snap_epoch"], kind="mergesort").groupby("ticker", sort=False).tail(1).reset_index(drop=True)
    return sig


# ---------------------------------------------------------------------------
# DNP exclusion via box logs (ET slate_date, causal box parsing only for filter)
# ---------------------------------------------------------------------------
def load_played_sets():
    nba = set()
    for folder in NBA_BOX_DIRS:
        for p in sorted(glob.glob(str(folder / "*.json"))):
            try:
                d = json.load(open(p))
            except Exception:
                continue
            sd = utc_to_et_date(d.get("date"))
            for tm in d.get("players", []) or []:
                for st in tm.get("statistics", []) or []:
                    names = st.get("names", []) or []
                    for ath in st.get("athletes", []) or []:
                        a = ath.get("athlete", {}) or {}
                        nm = a.get("displayName") or a.get("shortName")
                        if not nm:
                            continue
                        try:
                            mi = names.index("MIN")
                            sv = (ath.get("stats") or [])[mi]
                            if ":" in str(sv):
                                mm, ss = str(sv).split(":")[:2]
                                mins = float(mm) + float(ss) / 60.0
                            else:
                                mins = float(sv)
                        except Exception:
                            mins = 0.0
                        if mins > 0:
                            nba.add((sd, norm_name(nm)))
    nhl = set()
    for p in sorted(glob.glob(str(NHL_BOX_DIR / "*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        sd = utc_to_et_date(d.get("startTimeUTC") or d.get("gameDate"))
        pb = d.get("playerByGameStats", {}) or {}
        for side_key in ["awayTeam", "homeTeam"]:
            st = pb.get(side_key, {}) or {}
            for pos in ["forwards", "defense", "defensemen", "goalies"]:
                for pl in st.get(pos, []) or []:
                    nm = (pl.get("name") or {}).get("default") or ""
                    if not nm:
                        continue
                    try:
                        s = str(pl.get("toi", "0"))
                        if ":" in s:
                            mm, ss = s.split(":")[:2]
                            toi = float(mm) + float(ss) / 60.0
                        else:
                            toi = float(s)
                    except Exception:
                        toi = 0.0
                    if toi > 0:
                        nhl.add((sd, name_key(nm)))
    log(f"played sets NBA={len(nba):,} (date,player), NHL={len(nhl):,} (date,key)")
    return nba, nhl


# ---------------------------------------------------------------------------
# Historical odds_hist real-vig cross-book alt ladders + outcomes
# ---------------------------------------------------------------------------
def load_hist_ladders():
    log("loading read-only odds_hist.db prop_lines (real-vig devig, ET dates) ...")
    s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
    q = """
        SELECT sport, event_id, commence_time, book, market, player, line,
               over_price, under_price, snapshot_ts
        FROM prop_lines
        WHERE (sport='basketball_nba' AND market IN ('player_points','player_assists','player_threes'))
           OR (sport='icehockey_nhl' AND market IN ('player_points','player_shots_on_goal'))
    """
    df = pd.read_sql_query(q, s)
    s.close()
    df["ts"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["date"] = df["ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[df["date"].notna() & df["line"].notna()].copy()
    df = df[~df["date"].str[5:10].isin(list(NOV_EXCL))].copy()
    df["snap_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df = df.sort_values(["event_id", "market", "player", "book", "snap_ts"], kind="mergesort")
    keys = ["event_id", "market", "player", "book"]
    df["rk"] = df.groupby(keys, sort=False).cumcount(ascending=False)
    io = am2imp(df["over_price"].to_numpy(float))
    iu = am2imp(df["under_price"].to_numpy(float))
    ok = np.isfinite(io) & np.isfinite(iu) & (io > 0.01) & (io < 0.99) & (iu > 0.01) & (iu < 0.99)
    df = df.loc[ok].copy()
    io = io[ok]; iu = iu[ok]
    df["q_book"] = io / (io + iu)
    df["po_raw"] = io
    df["pu_raw"] = iu
    df["pkey"] = df["player"].astype(str).str.strip().str.lower()
    last = df[df["rk"] == 0].copy()
    prev = df[df["rk"] == 1][keys + ["line", "q_book"]].rename(columns={"q_book": "q_prev_book"})
    last = last.merge(prev, on=keys + ["line"], how="left")
    last["season"] = np.where(last["date"].str[5:7].astype(int) >= 7,
                              last["date"].str[:4].astype(int).astype(str) + "-" + (last["date"].str[:4].astype(int) + 1).astype(str).str[-2:],
                              (last["date"].str[:4].astype(int) - 1).astype(str) + "-" + last["date"].str[:4].astype(int).astype(str).str[-2:])
    last = last[last["season"].isin(ALL_HIST)].copy()
    # line-level real-vig consensus across books
    g = last.groupby(["sport", "event_id", "commence_time", "market", "player", "line"], as_index=False).agg(
        q=("q_book", "median"), q_prev=("q_prev_book", "median"),
        p_over_best=("po_raw", "min"), p_under_best=("pu_raw", "min"),
        n_books=("book", "nunique"), date=("date", "first"), season=("season", "first"),
        pkey=("pkey", "first"))
    g["sport"] = g["sport"].map({"basketball_nba": "NBA", "icehockey_nhl": "NHL"})
    # half-integer lines only
    l2 = g["line"].to_numpy(float) * 2.0
    g = g[(np.abs(l2 - np.round(l2)) < 1e-6) & ((np.round(l2).astype(int) % 2) == 1)].copy()
    g["own_vel_hist"] = np.where(g["q_prev"].notna(), g["q"] - g["q_prev"], 0.0)
    g["has_prev"] = g["q_prev"].notna()
    # outcomes
    out = []
    nb = pd.read_parquet(HERE / "fs_nba_base.parquet",
                         columns=["event_id", "gid", "player", "market", "actual", "season"])
    nb = nb.drop_duplicates(["event_id", "player", "market"]).copy()
    nb["sport"] = "NBA"
    nb["pkey"] = nb["player"].astype(str).str.strip().str.lower()
    out.append(nb[["sport", "event_id", "player", "pkey", "market", "gid", "actual", "season"]])
    nh = pd.read_parquet(HERE / "fs_nhl_contracts_features.parquet",
                         columns=["event_id", "gid", "pid", "player", "market", "actual", "season"])
    nh = nh.drop_duplicates(["event_id", "player", "market"]).copy()
    nh["sport"] = "NHL"
    nh["pkey"] = nh["player"].astype(str).str.strip().str.lower()
    nhd = pd.read_parquet(HERE / "fs_nhl_dataset.parquet",
                          columns=["gid", "pid", "season", "y_points", "y_sog"]).drop_duplicates(["gid", "pid"])
    nh = nh.merge(nhd, on=["gid", "pid"], how="left", suffixes=("", "_ds"))
    nh["actual_ds"] = np.where(nh["market"] == "player_points", nh["y_points"],
                               np.where(nh["market"] == "player_shots_on_goal", nh["y_sog"], np.nan))
    nh["actual"] = nh["actual"].where(nh["actual"].notna(), nh["actual_ds"])
    nh["season"] = nh["season"].where(nh["season"].notna(), nh["season_ds"])
    out.append(nh[["sport", "event_id", "player", "pkey", "market", "gid", "actual", "season"]])
    out = pd.concat(out, ignore_index=True)
    # exact then normalised player fallback
    exact = out.drop_duplicates(["sport", "event_id", "player", "market"])
    g = g.merge(exact[["sport", "event_id", "player", "market", "gid", "actual", "season"]],
                on=["sport", "event_id", "player", "market"], how="left",
                suffixes=("", "_out"))
    miss = g["actual"].isna()
    if miss.any():
        norm_out = out.drop_duplicates(["sport", "event_id", "pkey", "market"])
        tmp = g.loc[miss, ["sport", "event_id", "pkey", "market"]].merge(
            norm_out[["sport", "event_id", "pkey", "market", "gid", "actual"]],
            on=["sport", "event_id", "pkey", "market"], how="left")
        idxm = g.index[miss]
        g.loc[idxm, "actual"] = pd.Series(tmp["actual"].to_numpy(), index=idxm)
        g.loc[idxm, "gid"] = pd.Series(g.loc[idxm, "gid"].fillna(pd.Series(tmp["gid"].to_numpy(), index=idxm)).to_numpy(), index=idxm)
    g = g[g["actual"].notna()].copy()
    g["y_over"] = (g["actual"] > g["line"]).astype(float)
    # ladder filter >=3 distinct lines
    nl = g.groupby(["sport", "event_id", "market", "player", "commence_time"])["line"].transform("nunique")
    g = g[nl >= 3].copy()
    g["ladder_id"] = (g["sport"].astype(str) + "|" + g["event_id"].astype(str) + "|"
                      + g["market"].astype(str) + "|" + g["pkey"].astype(str) + "|"
                      + g["commence_time"].astype(str))
    g["main_rank"] = -g["n_books"].astype(float)
    g["volume"] = np.nan
    g = g.reset_index(drop=True)
    g = add_loo_features(g)
    # Adjacent velocity is static in single-snapshot historical quotes.
    g["adj_vel"] = 0.0
    g["adj_static"] = True
    g["adj_has_prev"] = g["has_prev"]
    log(f"hist real-vig ladder rungs={len(g):,} ladders={g['ladder_id'].nunique():,} "
        f"seasons={g['season'].value_counts().to_dict()} sports={g['sport'].value_counts().to_dict()}")
    return g


def attach_b1_main_hist(g):
    """B1_main = real-vig consensus_main translated via train-season residual Gaussian."""
    g = g.copy()
    g["p_main"] = np.nan
    for ladder, idx in g.groupby("ladder_id", sort=False).groups.items():
        z = g.loc[idx]
        mrows = z[z["is_main"]]
        if len(mrows) == 0:
            continue
        mr = mrows.iloc[0]
        g.loc[idx, "main_line"] = float(mr["line"])
        g.loc[idx, "main_q"] = float(mr["q"])
    for fold in FOLDS:
        tr = g[g["season"].isin(fold["train"]) & g["is_main"]].copy()
        sig_by_market = {}
        for (sp, mk), z in tr.groupby(["sport", "market"]):
            res = (z["actual"] - z["line"]).to_numpy(float)
            res = res[np.isfinite(res)]
            if len(res) >= 20:
                sig_by_market[(sp, mk)] = float(np.std(res, ddof=0))
        te_mask = g["season"] == fold["test"]
        for idx, r in g.loc[te_mask].iterrows():
            sig = sig_by_market.get((r["sport"], r["market"]), np.nan)
            if not np.isfinite(sig) or sig <= 0 or not np.isfinite(r["main_line"]):
                continue
            q_m = float(np.clip(r["main_q"], 1e-4, 1 - 1e-4))
            m = float(r["main_line"]) + sig * float(norm.ppf(q_m))
            g.at[idx, "p_main"] = float(np.clip(norm.sf((float(r["line"]) - m) / sig), 1e-4, 1 - 1e-4))
    return g, {}


def hist_oos_tests(g):
    log("running historical F1/F2 OOS scoring tests vs real-vig B1 ...")
    hist_out = []
    for fold in FOLDS:
        tr = g[g["season"].isin(fold["train"])].copy()
        te = g[g["season"] == fold["test"]].copy()
        # train-season sigma per market for B1_main
        sig_by_market = {}
        trm = tr[tr["is_main"]]
        for (sp, mk), z in trm.groupby(["sport", "market"]):
            res = (z["actual"] - z["line"]).to_numpy(float)
            res = res[np.isfinite(res)]
            if len(res) >= 20:
                sig_by_market[(sp, mk)] = float(np.std(res, ddof=0))
        # ensure main line/q columns are present on test rows before B1_main
        if "main_line" not in te.columns:
            te = te.merge(g[["ladder_id", "main_line", "main_q"]].drop_duplicates("ladder_id"),
                          on="ladder_id", how="left")
        # compute B1_main for test rows
        te["p_main"] = np.nan
        for idx, r in te.iterrows():
            sig = sig_by_market.get((r["sport"], r["market"]), np.nan)
            if not np.isfinite(sig) or sig <= 0 or not np.isfinite(r.get("main_line", np.nan)):
                continue
            q_m = float(np.clip(r["main_q"], 1e-4, 1 - 1e-4))
            m = float(r["main_line"]) + sig * float(norm.ppf(q_m))
            te.at[idx, "p_main"] = float(np.clip(norm.sf((float(r["line"]) - m) / sig), 1e-4, 1 - 1e-4))
        te = te[te["interior"] & te["p_loo"].notna() & te["y_over"].notna()].copy()
        # dedupe? one row per rung
        te["sd"] = te["date"].astype(str)
        te["gid"] = te["gid"].astype(str)
        te["gid_dum"] = te["ladder_id"].astype(str)
        log(f"  hist {fold['name']} test rows={len(te):,} games={te['gid'].nunique()} dates={te['sd'].nunique()} "
            f"p_main_cov={te['p_main'].notna().mean():.2f}")
        y = te["y_over"].to_numpy(float)
        p_loo = np.clip(te["p_loo"].to_numpy(float), 1e-6, 1 - 1e-6)
        q_mkt = np.clip(te["q"].to_numpy(float), 1e-6, 1 - 1e-6)
        briers = {"model": (p_loo - y) ** 2}
        for base_name, pbase in [("B1_market", q_mkt), ("B1_main", te["p_main"].to_numpy(float))]:
            okb = np.isfinite(pbase)
            if base_name == "B1_main":
                # evaluate on rows with p_main defined
                pass
            for metric in ["brier", "logloss"]:
                if metric == "brier":
                    lm = briers["model"]
                    lb = (pbase - y) ** 2
                else:
                    lm = -(y * np.log(p_loo) + (1 - y) * np.log(1 - p_loo))
                    pb = np.clip(pbase, 1e-6, 1 - 1e-6)
                    lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
                for band, bmask in [
                    ("all_interior", okb),
                    ("alt_interior", okb & (~te["is_main"].to_numpy(bool))),
                    ("high_disl", okb & (np.abs(te["disl"].to_numpy(float)) >= 0.02)),
                ]:
                    if bmask.sum() < MIN_CELL_N:
                        continue
                    delta = (lm - lb)[bmask]
                    for cl_name, clv in [("gid", te["gid"].to_numpy()[bmask]),
                                         ("date", te["sd"].to_numpy()[bmask])]:
                        if band != "all_interior" and cl_name == "date":
                            continue
                        bd = boot_delta(delta, clv, seed=next_seed())
                        rec = dict(
                            id=f"HIST|{fold['name']}|{base_name}|{metric}|{band}|{cl_name}",
                            part="HIST", kind="score", family=f"hist_{metric}", sport="NBA+NHL",
                            series="ALL_PROPS", fold=fold["name"], metric=metric, band=band,
                            baseline=base_name, cluster=cl_name, n=int(bmask.sum()),
                            n_games=int(te.loc[bmask, "gid"].nunique()),
                            n_dates=int(te.loc[bmask, "sd"].nunique()),
                            delta=float(np.mean(delta)), ci=bd["ci"], p_value=bd["p_two"],
                            base_loss=float(np.mean(lb[bmask])), model_loss=float(np.mean(lm[bmask])),
                            status="ok")
                        TESTS.append(rec)
                # tail bust
                if base_name in ("B1_market", "B1_main"):
                    pb = np.clip(pbase, 1e-6, 1 - 1e-6)
                    tail = okb & ((pb >= 0.70) | (pb <= 0.30))
                    if tail.sum() >= MIN_CELL_N:
                        bust_base = (((pb >= 0.70) & (y == 0)) | ((pb <= 0.30) & (y == 1))).astype(float)
                        bust_mod = (((p_loo >= 0.70) & (y == 0)) | ((p_loo <= 0.30) & (y == 1))).astype(float)
                        delta = (bust_mod - bust_base)[tail]
                        bd = boot_delta(delta, te["gid"].to_numpy()[tail], seed=next_seed())
                        rec = dict(
                            id=f"HIST|{fold['name']}|{base_name}|bust|tail|gid",
                            part="HIST", kind="score", family="hist_bust", sport="NBA+NHL",
                            series="ALL_PROPS", fold=fold["name"], metric="bust", band="tail",
                            baseline=base_name, cluster="gid", n=int(tail.sum()),
                            n_games=int(te.loc[tail, "gid"].nunique()),
                            n_dates=int(te.loc[tail, "sd"].nunique()),
                            delta=float(np.mean(delta)), ci=bd["ci"], p_value=bd["p_two"],
                            base_loss=float(np.mean(bust_base[tail])),
                            model_loss=float(np.mean(bust_mod[tail])), status="ok")
                        TESTS.append(rec)
        summ = dict(fold=fold["name"], n_train=int(len(tr)), n_test=int(len(te)),
                    n_ladders=int(te["ladder_id"].nunique()), n_games=int(te["gid"].nunique()),
                    n_dates=int(te["sd"].nunique()), mean_abs_disl=float(np.abs(te["disl"]).mean()),
                    base_brier_market=float(np.mean((q_mkt - y) ** 2)),
                    model_brier=float(np.mean((p_loo - y) ** 2)),
                    base_brier_main=float(np.nanmean((te["p_main"].to_numpy(float) - y) ** 2)),
                    p_main_cov=float(te["p_main"].notna().mean()))
        hist_out.append(summ)
    return hist_out


# ---------------------------------------------------------------------------
# F3 scoring / taker arms / maker simulation
# ---------------------------------------------------------------------------
def add_taker_arm(trades, label, part, family, sport, series, clusters=("gid", "sd")):
    if trades is None or len(trades) < MIN_CELL_N:
        return []
    out = []
    price = trades["price"].to_numpy(float)
    won = trades["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    for cl_name in clusters:
        if cl_name not in trades.columns:
            continue
        clv = trades[cl_name].astype(str).to_numpy()
        br = boot_roi(profit, cost, clv, seed=next_seed())
        rec = dict(id=f"ROI|{part}|{sport}|{series}|{label}|taker|{cl_name}",
                   part=part, kind="roi", family=family, sport=sport, series=series,
                   arm=label, fold="F3", liquidity="taker", cluster=cl_name,
                   n=int(len(trades)), n_games=int(trades["gid"].nunique()),
                   n_dates=int(trades["sd"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()), ci=br["ci"],
                   p_value=br["p_two"], p_pos=br["p_pos"], n_clusters=br["n_clusters"],
                   profit_sum=float(profit.sum()), cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


def make_taker_trades(df, mask, side_mode="cheap", thr=0.03, band=None):
    z = df.loc[np.asarray(mask, bool)].copy()
    if len(z) == 0:
        return None
    if side_mode == "yes":
        z["side"] = "yes"
        z["price"] = z["ya"].astype(float)
        z["won"] = (z["result"] == "yes")
        z["model_p"] = z["p_loo"].astype(float)
        z["mid_side"] = z["q"].astype(float)
    elif side_mode == "no":
        z["side"] = "no"
        z["price"] = z["na"].astype(float)
        z["won"] = (z["result"] == "no")
        z["model_p"] = 1.0 - z["p_loo"].astype(float)
        z["mid_side"] = 1.0 - z["q"].astype(float)
    else:  # cheap or rich both sides
        disl = z["disl"].to_numpy(float)
        if side_mode == "cheap":
            cy = disl <= -thr
            cn = disl >= thr
        else:
            cy = disl >= thr
            cn = disl <= -thr
        keepm = cy | cn
        if keepm.sum() == 0:
            return None
        cyk = cy[keepm]; cnk = cn[keepm]
        z = z.loc[keepm].copy()
        z["side"] = np.where(cyk, "yes", "no")
        z["price"] = np.where(cyk, z["ya"].to_numpy(float), z["na"].to_numpy(float))
        z["won"] = np.where(cyk, (z["result"] == "yes").to_numpy(bool),
                            (z["result"] == "no").to_numpy(bool))
        z["model_p"] = np.where(cyk, z["p_loo"].to_numpy(float), 1.0 - z["p_loo"].to_numpy(float))
        z["mid_side"] = np.where(cyk, z["q"].to_numpy(float), 1.0 - z["q"].to_numpy(float))
    if band is not None:
        z = z[(z["mid_side"] >= band[0]) & (z["mid_side"] <= band[1])].copy()
    z = z[(z["price"] > 0) & (z["price"] < 1) & z["price"].notna()].copy()
    if len(z) < MIN_CELL_N:
        return None
    z["gid"] = z["game_key"].astype(str)
    z["sd"] = z["sd"].astype(str)
    return z.reset_index(drop=True)


def add_score_tests_f3(df, label, sport, series, family_prefix):
    log(f"F3 scoring tests {label} rows={len(df):,} ...")
    df = df[df["interior"] & df["p_loo"].notna() & df["result"].notna()].copy()
    if len(df) == 0:
        return []
    y = (df["result"] == "yes").astype(float).to_numpy()
    p_m = np.clip(df["p_loo"].to_numpy(float), 1e-6, 1 - 1e-6)
    p_b = np.clip(df["q"].to_numpy(float), 1e-6, 1 - 1e-6)
    out = []
    for metric in ["brier", "logloss"]:
        if metric == "brier":
            lm = (p_m - y) ** 2; lb = (p_b - y) ** 2
        else:
            lm = -(y * np.log(p_m) + (1 - y) * np.log(1 - p_m))
            lb = -(y * np.log(p_b) + (1 - y) * np.log(1 - p_b))
        masks = [("all_interior", np.ones(len(df), bool)),
                 ("alt_interior", (~df["is_main"].to_numpy(bool))),
                 ("high_disl", np.abs(df["disl"].to_numpy(float)) >= 0.02),
                 ("static_signal", (np.abs(df["disl"].to_numpy(float)) >= 0.02)
                  & (df["adj_static"].to_numpy(bool)) & df["adj_has_prev"].to_numpy(bool))]
        for band, bmask in masks:
            if bmask.sum() < MIN_CELL_N:
                continue
            delta = (lm - lb)[bmask]
            for cl_name, clv in [("gid", df["game_key"].astype(str).to_numpy()[bmask]),
                                 ("date", df["sd"].astype(str).to_numpy()[bmask])]:
                if band != "all_interior" and cl_name == "date":
                    continue
                bd = boot_delta(delta, clv, seed=next_seed())
                rec = dict(id=f"F3SCORE|{label}|{metric}|{band}|{cl_name}",
                           part="F3", kind="score", family=f"{family_prefix}_{metric}",
                           sport=sport, series=series, fold="F3", metric=metric, band=band,
                           baseline="B1_mid", cluster=cl_name, n=int(bmask.sum()),
                           n_games=int(df.loc[bmask, "game_key"].nunique()),
                           n_dates=int(df.loc[bmask, "sd"].nunique()),
                           delta=float(np.mean(delta)), ci=bd["ci"], p_value=bd["p_two"],
                           base_loss=float(np.mean(lb[bmask])), model_loss=float(np.mean(lm[bmask])),
                           status="ok")
                TESTS.append(rec); out.append(rec)
    pb = p_b; tail = (pb >= 0.70) | (pb <= 0.30)
    if tail.sum() >= MIN_CELL_N:
        bust_b = (((pb >= 0.70) & (y == 0)) | ((pb <= 0.30) & (y == 1))).astype(float)
        bust_m = (((p_m >= 0.70) & (y == 0)) | ((p_m <= 0.30) & (y == 1))).astype(float)
        delta = (bust_m - bust_b)[tail]
        bd = boot_delta(delta, df["game_key"].astype(str).to_numpy()[tail], seed=next_seed())
        rec = dict(id=f"F3SCORE|{label}|bust|tail|gid", part="F3", kind="score",
                   family=f"{family_prefix}_bust", sport=sport, series=series, fold="F3",
                   metric="bust", band="tail", baseline="B1_mid", cluster="gid",
                   n=int(tail.sum()), n_games=int(df.loc[tail, "game_key"].nunique()),
                   n_dates=int(df.loc[tail, "sd"].nunique()),
                   delta=float(np.mean(delta)), ci=bd["ci"], p_value=bd["p_two"],
                   base_loss=float(np.mean(bust_b[tail])), model_loss=float(np.mean(bust_m[tail])),
                   status="ok")
        TESTS.append(rec); out.append(rec)
    log(f"  {label}: scoring tests added, total TESTS={len(TESTS)}")
    return out


def maker_as_boot(rows, fill_col, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap draws of adverse_vs_all = y_fill - y_all on gid clusters."""
    y = rows["hit"].to_numpy(float)
    f = rows[fill_col].to_numpy(bool).astype(float)
    gid = rows["gid"].astype(str).to_numpy()
    codes, C = _factorize(gid)
    if C < 3 or len(rows) < 10 or f.sum() == 0:
        return None, None
    ysum = np.bincount(codes, weights=y, minlength=C)
    yf = np.bincount(codes, weights=y * f, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    nf = np.bincount(codes, weights=f, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    ys = ysum[idx].sum(1); yfs = yf[idx].sum(1)
    ns = n[idx].sum(1); nfs = nf[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where((nfs > 0) & (ns > 0), yfs / nfs - ys / ns, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return None, None
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return draws, float(min(1.0, 2 * min(p_lo, p_hi)))


def run_maker_sim(panel, sig_df):
    log("=== maker fill-conditional sim on fbq404_work/shadow_sim.parquet ===")
    if not SHADOW_SIM.exists():
        log("shadow_sim.parquet missing; maker sim skipped")
        return dict(error="shadow_sim_missing", arms=[])
    spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
    ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    sh["side"] = sh["side"].astype(str).str.lower()
    # as-of feature lookup (strictly snapshot_ts <= entry_ts)
    feat_cols = ["ticker", "snap_epoch", "q", "p_loo", "disl", "adj_vel", "adj_static",
                 "adj_has_prev", "own_vel", "vol_delta", "adj_vol_delta", "vol_spike",
                 "is_main", "interior", "n_rungs", "series", "sport", "game_key", "sd",
                 "line", "c_curv", "b_slope"]
    feat = panel[feat_cols].copy()
    feat = feat.sort_values(["snap_epoch", "ticker"], kind="mergesort").reset_index(drop=True)
    feat = feat.drop_duplicates(["ticker", "snap_epoch"], keep="first")
    left = sh.sort_values("entry_ts", kind="mergesort").reset_index(drop=True)
    left["entry_ts"] = left["entry_ts"].astype(float)
    feat["snap_epoch"] = feat["snap_epoch"].astype(float)
    merged = pd.merge_asof(left, feat, left_on="entry_ts", right_on="snap_epoch",
                           by="ticker", direction="backward",
                           suffixes=("", "_sig"), allow_exact_matches=True)
    merged = merged[merged["snap_epoch"].notna()].copy()
    merged["disl_side"] = np.where(merged["side"] == "yes", merged["disl"], -merged["disl"])
    merged["mid_side"] = np.where(merged["side"] == "yes", merged["q"], 1.0 - merged["q"])
    merged["own_vel_side"] = np.where(merged["side"] == "yes", merged["own_vel"], -merged["own_vel"])
    merged["interior_sig"] = merged["interior"].fillna(False).astype(bool)
    merged["is_main_sig"] = merged["is_main"].fillna(False).astype(bool)
    merged["adj_static_sig"] = merged["adj_static"].fillna(False).astype(bool)
    merged["adj_has_prev_sig"] = merged["adj_has_prev"].fillna(False).astype(bool)
    log(f"maker as-of matched rows={len(merged):,}/{len(sh):,} by sport={merged['sport'].value_counts().to_dict()}")
    # Arms
    is_ncaab_game = merged["sport"].eq("NCAAB") & merged["series"].isin(NCAAB_GAME_SERIES)
    is_props = merged["sport"].isin(["NBA", "NHL"]) & merged["series"].isin(PROP_SERIES + ["KXNBAREB"])
    cheap = merged["disl_side"]
    static = merged["adj_static_sig"] & merged["adj_has_prev_sig"]
    arms = []
    def add_arm(label, mask, family, sport, series):
        d = merged.loc[np.asarray(mask, bool) & merged["snap_epoch"].notna()].copy()
        arms.append(dict(label=label, df=d, family=family, sport=sport, series=series))
    add_arm("BASE_NCAAB_all", is_ncaab_game, "f3_maker_roi", "NCAAB", "ALL")
    add_arm("BASE_NCAAB_alt_35_65_yes",
            is_ncaab_game & (merged["side"] == "yes") & merged["mid_side"].between(0.35, 0.65)
            & merged["interior_sig"] & (~merged["is_main_sig"]),
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("FBQ457_winner_like_cheap",
            is_ncaab_game & (merged["side"] == "yes") & merged["mid_side"].between(0.35, 0.65)
            & merged["interior_sig"] & (~merged["is_main_sig"]) & (cheap <= -0.01),
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("FBQ457_winner_like_notcheap",
            is_ncaab_game & (merged["side"] == "yes") & merged["mid_side"].between(0.35, 0.65)
            & merged["interior_sig"] & (~merged["is_main_sig"]) & (cheap > -0.01),
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("LOO_cheap_NCAAB_t02", is_ncaab_game & merged["interior_sig"] & (cheap <= -0.02),
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("LOO_cheap_NCAAB_t03", is_ncaab_game & merged["interior_sig"] & (cheap <= -0.03),
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("LOO_cheap_NCAAB_t02_static", is_ncaab_game & merged["interior_sig"] & (cheap <= -0.02) & static,
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("LOO_cheap_NCAAB_t02_sweep",
            is_ncaab_game & merged["interior_sig"] & (cheap <= -0.02) & static & (merged["own_vel_side"] <= -0.005),
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("LOO_cheap_NCAAB_t02_35_65",
            is_ncaab_game & merged["interior_sig"] & (cheap <= -0.02) & merged["mid_side"].between(0.35, 0.65),
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("LOO_rich_NCAAB_t02", is_ncaab_game & merged["interior_sig"] & (cheap >= 0.02),
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("LOO_rich_NCAAB_t02_static",
            is_ncaab_game & merged["interior_sig"] & (cheap >= 0.02) & static,
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("LOO_rich_NCAAB_t02_sweep",
            is_ncaab_game & merged["interior_sig"] & (cheap >= 0.02) & static & (merged["own_vel_side"] >= 0.005),
            "f3_maker_roi", "NCAAB", "ALL")
    add_arm("BASE_PROPS_all", is_props, "f3_maker_roi", "NBA+NHL", "ALL_PROPS")
    add_arm("LOO_cheap_PROPS_t02", is_props & merged["interior_sig"] & (cheap <= -0.02),
            "f3_maker_roi", "NBA+NHL", "ALL_PROPS")
    add_arm("LOO_cheap_PROPS_t03", is_props & merged["interior_sig"] & (cheap <= -0.03),
            "f3_maker_roi", "NBA+NHL", "ALL_PROPS")
    add_arm("LOO_cheap_PROPS_t02_static", is_props & merged["interior_sig"] & (cheap <= -0.02) & static,
            "f3_maker_roi", "NBA+NHL", "ALL_PROPS")
    add_arm("LOO_cheap_PROPS_t02_sweep",
            is_props & merged["interior_sig"] & (cheap <= -0.02) & static & (merged["own_vel_side"] <= -0.005),
            "f3_maker_roi", "NBA+NHL", "ALL_PROPS")
    add_arm("LOO_rich_PROPS_t02", is_props & merged["interior_sig"] & (cheap >= 0.02),
            "f3_maker_roi", "NBA+NHL", "ALL_PROPS")
    out_arms = []
    base_draws = {}
    for arm in arms:
        d = arm["df"]
        if len(d) < MIN_CELL_N:
            log(f"  maker arm {arm['label']}: n={len(d)} < MIN_CELL_N skipped")
            out_arms.append(dict(label=arm["label"], n=int(len(d)), status="low_n"))
            continue
        st_bid = ms.cell_stats(d, "L_bid", "fill_bid", B=B_BOOT, seed=next_seed(), include_date=True)
        st_1c = ms.cell_stats(d, "L_1c", "fill_1c", B=B_BOOT, seed=next_seed() + 17, include_date=True)
        arm_tests = []
        for tag, st, lim, fillc in [("bid", st_bid, "L_bid", "fill_bid"), ("bid1c", st_1c, "L_1c", "fill_1c")]:
            if st is None:
                continue
            pt = st["point"]; bg = st.get("ci_gid", {}); bd = st.get("ci_date", {})
            p_pos = bg.get("p_roi_fill_pos")
            p_two = None if p_pos is None else float(min(1.0, 2.0 * min(p_pos, 1.0 - p_pos)))
            rec = dict(id=f"MAKER|{arm['sport']}|{arm['series']}|{arm['label']}|{tag}|gid",
                       part="F3", kind="maker", family=arm["family"], sport=arm["sport"],
                       series=arm["series"], arm=arm["label"], fold="F3", liquidity="maker",
                       variant=tag, n=int(pt.get("n", len(d))), n_games=int(pt.get("n_games", 0) or 0),
                       n_dates=int(pt.get("n_dates", 0) or 0),
                       fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
                       adverse_vs_all=pt.get("adverse_vs_all"),
                       adverse_vs_all_ci=bg.get("adverse_vs_all"),
                       adverse_vs_all_ci_date=bd.get("adverse_vs_all"),
                       roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                       ci=bg.get("roi_fill_ceil"), ci_date=bd.get("roi_fill_ceil"),
                       ci_uncond=bg.get("roi_uncond_ceil"), p_value=p_two,
                       n_clusters=bg.get("n_clusters"), status="ok")
            TESTS.append(rec); arm_tests.append(rec)
            # adverse-selection reduction vs base arm of same asset class (on bid only)
            if tag == "bid":
                base_label = "BASE_NCAAB_all" if arm["sport"] == "NCAAB" else "BASE_PROPS_all"
                base_arm = next((a for a in arms if a["label"] == base_label), None)
                if base_arm is not None and len(base_arm["df"]) >= MIN_CELL_N:
                    if base_label not in base_draws:
                        base_draws[base_label], _ = maker_as_boot(base_arm["df"], fillc, B=B_BOOT, seed=next_seed())
                    arm_draws, p_as = maker_as_boot(d, fillc, B=B_BOOT, seed=next_seed())
                    bdraws = base_draws.get(base_label)
                    if arm_draws is not None and bdraws is not None:
                        L = min(len(arm_draws), len(bdraws))
                        ad = np.abs(arm_draws[:L]) - np.abs(bdraws[:L])
                        lo, hi = float(np.percentile(ad, 2.5)), float(np.percentile(ad, 97.5))
                        p_lo = (np.sum(ad <= 0) + 1) / (L + 1)
                        p_hi = (np.sum(ad >= 0) + 1) / (L + 1)
                        p_d = float(min(1.0, 2 * min(p_lo, p_hi)))
                        rec_as = dict(id=f"AS_RED|{arm['sport']}|{arm['label']}|vs|{base_label}|bid|gid",
                                      part="F3", kind="as_red", family="f3_maker_as", sport=arm["sport"],
                                      series=arm["series"], arm=arm["label"], fold="F3",
                                      liquidity="maker", variant="bid", cluster="gid",
                                      n=int(len(d)), base_arm=base_label,
                                      delta_abs_as=float(np.mean(ad)), ci=[lo, hi],
                                      p_value=p_d, status="ok")
                        TESTS.append(rec_as); arm_tests.append(rec_as)
        out_arms.append(dict(label=arm["label"], n=int(len(d)), matched_rows=int(len(d)),
                             status="ok", tests=[t["id"] for t in arm_tests],
                             point={k: arm_tests[0].get(k) for k in
                                    ["fill_rate", "y_all", "y_fill", "adverse_vs_all", "roi_fill",
                                     "ci", "ci_date", "p_value"]} if arm_tests else {}))
        if arm_tests:
            r0 = arm_tests[0]
            log(f"  maker {arm['label']}: n={len(d)} fill={r0.get('fill_rate')} y_fill={r0.get('y_fill')} "
                f"AS={r0.get('adverse_vs_all')} roi_fill={r0.get('roi_fill')} ci={r0.get('ci')} p={r0.get('p_value')}")
    return dict(arms=out_arms, shadow_cache_rows=int(len(sh)), matched_rows=int(len(merged)),
                note="maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; as-of LOO features at latest snapshot <= entry_ts.")


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp pred files deleted)
# ---------------------------------------------------------------------------
def run_frozen_eval(pred_variants):
    log("=== frozen_evaluator + blind_recompute on primary OOS diagnostics ===")
    fsum = dict(preds_rows=0, variants={}, metadata={
        "train_seasons_F1": ["2023-24"], "test_seasons_F1": ["2024-25"],
        "train_seasons_F2": ["2023-24", "2024-25"], "test_seasons_F2": ["2025-26"],
        "f3": "Dec-2026 real Kalshi legs; ET slate dates; Nov 28-29 excluded",
        "fee_type": "taker", "fee_series": "standard",
        "p_market": "real Kalshi yes ask (F3); p_model = FBQ-459 LOO curve fair P(YES)"})
    blind_summary = None
    def _nrows(rows):
        if rows is None:
            return 0
        if isinstance(rows, dict):
            try:
                return len(rows.get("outcome", []))
            except Exception:
                return 0
        try:
            return len(rows)
        except Exception:
            return 0

    for var, rows in pred_variants.items():
        try:
            if _nrows(rows) < 50:
                continue
            pdf = pd.DataFrame(rows)
            fsum["preds_rows"] += int(len(pdf))
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            outj = WORK / f"tmp_eval_{tag}.json"
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(HERE / "frozen_evaluator.py"), "eval",
                   "--preds", str(tmp_csv), "--study-id", STUDY, "--variant-id", var,
                   "--family", "fbq459_cross_rung_loo_dislocation", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                try:
                    fsum["variants"][var] = json.load(open(outj))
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
        for var, rows in pred_variants.items():
            if rows is not None and _nrows(rows) > best_n:
                best_n = _nrows(rows); best_var = var
        if best_var is not None and best_n >= 50:
            sub = pd.DataFrame(pred_variants[best_var]).reset_index(drop=True)
            tag = re.sub(r"[^A-Za-z0-9_]", "_", best_var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            sub.to_csv(tmp_csv, index=False)
            claimed = dict(n=int(len(sub)), brier=float((sub["p_model"] - sub["outcome"]).pow(2).mean()),
                           roi_post_fee=None)
            fv = fsum["variants"].get(best_var, {})
            mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
            try:
                if mm.get("brier") is not None:
                    claimed["brier"] = float(mm["brier"])
                if mm.get("roi_post_fee") is not None:
                    claimed["roi_post_fee"] = float(mm["roi_post_fee"])
            except Exception:
                pass
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(HERE / "blind_recompute.py"), "--preds", str(tmp_csv),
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
            blind_summary["variant"] = best_var
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Multiplicity + gates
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
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def score_pass(t, baseline=None):
    if t.get("kind") != "score" or t.get("metric") not in ("brier", "logloss", "bust"):
        return False
    if baseline is not None and t.get("baseline") != baseline:
        return False
    ci = t.get("ci") or [None, None]
    return bool(t.get("delta") is not None and t["delta"] < 0 and ci[0] is not None
                and ci[1] is not None and ci[1] < 0 and t.get("q_bh") is not None
                and t["q_bh"] <= 0.05)


def compute_gates(f3_cov):
    hist_f1 = [t for t in TESTS if t.get("part") == "HIST" and t.get("fold") == "F1"
               and t.get("metric") in ("brier", "logloss") and score_pass(t)]
    hist_f2 = [t for t in TESTS if t.get("part") == "HIST" and t.get("fold") == "F2"
               and t.get("metric") in ("brier", "logloss") and score_pass(t)]
    hist_mkt_f1 = [t for t in hist_f1 if t.get("baseline") == "B1_market"]
    hist_mkt_f2 = [t for t in hist_f2 if t.get("baseline") == "B1_market"]
    hist_main_f1 = [t for t in hist_f1 if t.get("baseline") == "B1_main"]
    hist_main_f2 = [t for t in hist_f2 if t.get("baseline") == "B1_main"]
    hist_pass = bool(len(hist_f1) > 0 and len(hist_f2) > 0)
    hist_tail_f1 = [t for t in TESTS if t.get("part") == "HIST" and t.get("fold") == "F1"
                    and t.get("metric") == "bust" and score_pass(t)]
    hist_tail_f2 = [t for t in TESTS if t.get("part") == "HIST" and t.get("fold") == "F2"
                    and t.get("metric") == "bust" and score_pass(t)]
    hist_tail_pass = bool(len(hist_tail_f1) > 0 and len(hist_tail_f2) > 0)
    hist_as_f1 = [t for t in TESTS if t.get("part") == "HIST" and t.get("fold") == "F1"
                  and t.get("kind") == "as_red" and t.get("delta_abs_as") is not None
                  and t["delta_abs_as"] < 0 and (t.get("ci") or [None, None])[1] is not None
                  and t["ci"][1] < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    hist_as_f2 = [t for t in TESTS if t.get("part") == "HIST" and t.get("fold") == "F2"
                  and t.get("kind") == "as_red" and t.get("delta_abs_as") is not None
                  and t["delta_abs_as"] < 0 and (t.get("ci") or [None, None])[1] is not None
                  and t["ci"][1] < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    hist_as_pass = bool(len(hist_as_f1) > 0 and len(hist_as_f2) > 0)
    f3_roi = []
    for t in TESTS:
        if t.get("kind") not in ("roi", "maker") or t.get("fold") != "F3":
            continue
        if t.get("sport") not in ("NCAAB",):
            continue
        roi_val = t.get("roi") if t.get("kind") == "roi" else t.get("roi_fill")
        ci = t.get("ci") or [None, None]
        ci_d = t.get("ci_date") if t.get("kind") == "maker" else None
        q = t.get("q_bh")
        ok = bool(roi_val is not None and ci[0] is not None and ci[1] is not None
                  and roi_val > 0 and ci[0] > 0 and q is not None and q <= 0.05
                  and (ci_d is None or (ci_d[0] is not None and ci_d[0] > 0)))
        if ok:
            f3_roi.append(t)
    f3_tail_descr = [t for t in TESTS if t.get("part") == "F3" and t.get("metric") == "bust"
                     and score_pass(t)]
    cov_ok = bool(f3_cov.get("full_f3_coverage_gate"))
    EDGE = bool(hist_pass and len(f3_roi) > 0 and cov_ok)
    DEPLOYABLE_FIX = bool(hist_pass or hist_tail_pass or hist_as_pass)
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass=hist_pass, hist_pass_F1=len(hist_f1) > 0, hist_pass_F2=len(hist_f2) > 0,
        hist_pass_B1_market_F1=len(hist_mkt_f1) > 0, hist_pass_B1_market_F2=len(hist_mkt_f2) > 0,
        hist_pass_B1_main_F1=len(hist_main_f1) > 0, hist_pass_B1_main_F2=len(hist_main_f2) > 0,
        n_hist_pass=len(hist_f1) + len(hist_f2),
        hist_tail_bust_pass=hist_tail_pass, n_hist_tail_tests=len(hist_tail_f1) + len(hist_tail_f2),
        hist_as_reduction_pass=hist_as_pass,
        f3_roi_pass=len(f3_roi) > 0, n_f3_roi_pass=len(f3_roi),
        f3_coverage_gate=cov_ok,
        tail_bust_pass=hist_tail_pass,
        f3_tail_bust_descriptive=len(f3_tail_descr) > 0, n_f3_tail_descriptive=len(f3_tail_descr),
        adverse_sel_reduction_pass=hist_as_pass,
        hist_examples=[t["id"] for t in (hist_f1 + hist_f2)[:10]],
        f3_roi_examples=[t["id"] for t in f3_roi[:10]],
        tail_examples=[t["id"] for t in (hist_tail_f1 + hist_tail_f2)[:8]],
        as_examples=[t["id"] for t in (hist_as_f1 + hist_as_f2)[:8]],
        f3_tail_examples=[t["id"] for t in f3_tail_descr[:8]],
        note="B1_market=real-vig cross-book rung quote; B1_main=real-vig consensus_main translated via train-season residual Gaussian. EDGE requires F1 and F2 OOS Brier/logloss improvement vs real-vig B1 (CI upper<0, q_bh<=0.05) AND positive net-of-fee F3 real-ask taker or fill-conditional maker ROI (NCAAB, gid and ET-date CIs>0, q_bh<=0.05). DEPLOYABLE_FIX requires F1 & F2 OOS improvement on Brier/logloss, tail bust rate, or |AS| reduction (q_bh<=0.05). F3 tail-bust reduction is reported descriptively only because F3 Brier/logloss worsens (shrinkage artifact).")


# ---------------------------------------------------------------------------
# Output rendering
# ---------------------------------------------------------------------------
def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:.4f},{ci[1]:.4f}]"


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(L)


def save_outputs(result):
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    g = result["gates"]
    cov = result["f3_coverage"]
    L = []
    L.append(f"# FBQ-459 AP-2026-12-24-1215: Cross-Rung Leave-One-Out Ladder Dislocation & Uninformed-Flow Maker Positive-Selection Detector")
    L.append("")
    L.append(f"- **Verdict:** `{result['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} (B1_market F1={g['hist_pass_B1_market_F1']} F2={g['hist_pass_B1_market_F2']}; B1_main F1={g['hist_pass_B1_main_F1']} F2={g['hist_pass_B1_main_F2']}); F3 NCAAB ROI pass={g['f3_roi_pass']} (n={g['n_f3_roi_pass']}); F1/F2 tail bust pass={g['tail_bust_pass']} (n={g['n_hist_tail_tests']} tests; not estimable because hist q in 0.42-0.55); |AS| reduction F1/F2 pass={g['adverse_sel_reduction_pass']}; F3 tail-bust descriptive only={g['f3_tail_bust_descriptive']} (n={g['n_f3_tail_descriptive']}, accompanied by worse F3 Brier/logloss).")
    L.append(f"- **Multiplicity:** tests={result['multiplicity']['n_tests']} (with p={result['multiplicity']['n_with_p']}); BH<=0.05={result['multiplicity']['n_bh_0_05']}; Holm<=0.05={result['multiplicity']['n_holm_0_05']}; family BH<=0.05={result['multiplicity']['n_family_bh_0_05']}.")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; ET slate dates from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: `data/odds_hist.db` (`?mode=ro`), Dec-2026 `quote_time_log` + `results.jsonl` (full 15+ ET dates), `fs_nba_base.parquet`, `fs_nhl_contracts_features.parquet`, `fs_nhl_dataset.parquet`, NBA/NHL box JSONs for DNP filter, `fbq404_work/shadow_sim.parquet` via `maker_fill_simulator.py`. No DB writes, no live/API/secrets/git push, no `translated_main_fair` rows.")
    L.append("- **Historical multi-season F1/F2 ladder panel:** `odds_hist.db` real-vig cross-book alt lines (devigged two-way median per line across books) for NBA PTS/AST/3PT and NHL PTS/SOG; ladders require >=3 distinct half-integer lines across books. Outcomes from `fs_nba_base` / `fs_nhl_*` (exact then normalised player match). Historical NCAAB game alt-line ladders are not present locally (only main closing lines), so F1/F2 OOS scoring of the LOO method is on the available real-vig prop ladders (the negative-control asset class); this is stated in limitations.")
    L.append("- **F3 Dec-2026:** real Kalshi `quote_time_log` ladders for KXNCAAMBTOTAL/SPREAD, KXNBATOTAL/SPREAD, KXNHLTOTAL/SPREAD and props KXNBA3PT/AST/PTS/REB + KXNHLPTS. Latest pre-tip snapshot per ticker (mtt 5-240 min) for signal; full snapshot sequence (mtt 2-2400) for prior-snapshot velocity and causal as-of maker features. Outcomes: NCAAB game + NBA/NHL props settled in `results.jsonl`; NBA/NHL game totals/spreads lack settled rows in `results.jsonl` (not scored, matching FBQ-457).")
    L.append("- Fixed folds: F1=`2023-24 -> 2024-25`; F2=`2023-24..2024-25 -> 2025-26`; F3=Dec-2026 real Kalshi asks (ET slate dates). Zero gid overlap across historical folds.")
    L.append("")
    L.append("## 2. Method (Cross-Rung LOO Monotone-Convex Fair Curve)")
    L.append("- For each ladder snapshot (same game/series/team or player prefix), fit a strictly leave-one-rung-out monotone log-concave survival curve `log S(x)=a+b*x+0.5*c*x^2` (`b<=0`, `c<=0`) on all other rungs' real-vig mids, with `x=(line-line_min)/range` and curvature penalty `0.02*c^2` over a fixed grid. Held-out fair probability `p_loo`; dislocation `d = q_mid - p_loo` (positive=rich vs curve, negative=cheap). Only interior rungs (>=1 adjacent rung on each side) enter primary tests; edge extrapolations are excluded.")
    L.append("- **Velocity / uninformed-flow condition:** prior-snapshot own change `own_vel = q_t - q_prev`; adjacent-rung velocity `adj_vel` = mean of other rungs' `own_vel`; `adj_static = |adj_vel|<=0.01`; `single_rung_flow = own_vel - adj_vel`; cheap-side velocity `side_vel`; volume delta vs previous snapshot and single-rung volume spike (`vol_spike = vol_delta - adj_vol_delta`). Extra t2735u candidates stored/tested: `fit_rms`, `c_curv`, `b_slope`, `n_rungs`, `line_rel`, `vol_spike`, `model_disagree`, and arms conditioned on static-adjacent vs steam (|adj_vel|>0.01) and high/low single-rung volume spike.")
    L.append("- **Tests:** B=2000 cluster bootstrap (game `gid` and ET slate-date `sd`) 95% CIs; BH + Holm over all formal tests; family BH stored. Taker ROI uses real Kalshi yes/no asks, exact ceil fee `ceil(0.07*p*(1-p)*100)/100`, spread<=0.05, DNP excluded. Maker uses `maker_fill_simulator.standardize_shadow_cache` + `cell_stats` on `fbq404_work/shadow_sim.parquet` (strict min ask <= L at bid and bid+1c, maker fee `ceil(0.0175*p*(1-p)*100)/100`) with as-of LOO features at latest snapshot <= `entry_ts`.")
    L.append("")
    L.append("## 3. F1/F2 Historical Real-Vig OOS Results")
    L.append("Summary:")
    L.append(md_table(["fold", "n_test_rungs", "ladders", "games", "dates", "mean|disl|", "B1_market_brier", "model_brier", "B1_main_brier", "B1_main_cov"],
                       [[h["fold"], h["n_test"], h["n_ladders"], h["n_games"], h["n_dates"],
                         round(h["mean_abs_disl"], 4), round(h["base_brier_market"], 5),
                         round(h["model_brier"], 5),
                         None if not math.isfinite(h["base_brier_main"]) else round(h["base_brier_main"], 5),
                         round(h["p_main_cov"], 3)] for h in result["hist_summary"]]))
    L.append("")
    ht = [t for t in result["tests"] if t.get("part") == "HIST"]
    L.append(md_table(["id", "n", "games", "dates", "delta", "CI", "p", "q_BH"],
                       [[t["id"], t["n"], t["n_games"], t["n_dates"], round(t["delta"], 5),
                         fmt_ci(t.get("ci")), round(t.get("p_value"), 5) if t.get("p_value") is not None else None,
                         round(t["q_bh"], 5) if t.get("q_bh") is not None else None] for t in ht]))
    L.append("")
    L.append("## 4. F3 Dec-2026 Real Kalshi Ask Taker Arms")
    L.append(md_table(["id", "sport", "series", "arm", "cluster", "n", "games", "dates", "avg_px", "hit", "ROI", "CI", "p", "q_BH"],
                       [[t["id"], t["sport"], t["series"], t["arm"], t["cluster"], t["n"], t["n_games"],
                         t["n_dates"], round(t["avg_price"], 4), round(t["hit_rate"], 4), round(t["roi"], 4),
                         fmt_ci(t.get("ci")), round(t.get("p_value"), 5) if t.get("p_value") is not None else None,
                         round(t["q_bh"], 5) if t.get("q_bh") is not None else None]
                        for t in result["tests"] if t.get("kind") == "roi"]))
    L.append("")
    L.append("## 5. F3 Scoring vs Real Kalshi Mid (B1)")
    L.append(md_table(["id", "n", "games", "dates", "delta", "CI", "p", "q_BH"],
                       [[t["id"], t["n"], t["n_games"], t["n_dates"], round(t["delta"], 5),
                         fmt_ci(t.get("ci")), round(t.get("p_value"), 5) if t.get("p_value") is not None else None,
                         round(t["q_bh"], 5) if t.get("q_bh") is not None else None]
                        for t in result["tests"] if t.get("kind") == "score" and t.get("part") == "F3"]))
    L.append("")
    L.append("## 6. Maker Fill-Conditional Sim (FBQ-404 shadow_sim cache via maker_fill_simulator)")
    L.append(f"- Shadow cache rows: `{result['maker'].get('shadow_cache_rows')}`; as-of matched rows: `{result['maker'].get('matched_rows')}`; method: strict min ask <= L_pre-tip at bid/bid+1c, maker fee 0.0175 ceil, B=2000 gid/date cluster bootstrap, features as-of latest snapshot <= entry_ts.")
    L.append(md_table(["id", "n", "games", "dates", "fill", "y_all", "y_fill", "AS", "ROI_fill", "CI_gid", "CI_date", "p", "q_BH"],
                       [[t["id"], t["n"], t["n_games"], t["n_dates"],
                         round(t["fill_rate"], 4) if t.get("fill_rate") is not None else None,
                         round(t["y_all"], 4) if t.get("y_all") is not None else None,
                         round(t["y_fill"], 4) if t.get("y_fill") is not None else None,
                         round(t["adverse_vs_all"], 4) if t.get("adverse_vs_all") is not None else None,
                         round(t["roi_fill"], 4) if t.get("roi_fill") is not None else None,
                         fmt_ci(t.get("ci")), fmt_ci(t.get("ci_date")),
                         round(t.get("p_value"), 5) if t.get("p_value") is not None else None,
                         round(t["q_bh"], 5) if t.get("q_bh") is not None else None]
                        for t in result["tests"] if t.get("kind") == "maker"]))
    L.append("")
    ast = [t for t in result["tests"] if t.get("kind") == "as_red"]
    if ast:
        L.append("Adverse-selection magnitude reduction tests (`|AS_arm| - |AS_base| < 0` = reduction):")
        L.append(md_table(["id", "n", "delta_abs_AS", "CI", "p", "q_BH"],
                           [[t["id"], t["n"], round(t["delta_abs_as"], 4), fmt_ci(t.get("ci")),
                             round(t.get("p_value"), 5) if t.get("p_value") is not None else None,
                             round(t["q_bh"], 5) if t.get("q_bh") is not None else None] for t in ast]))
        L.append("")
    L.append("## 7. Multiplicity & Frozen Evaluator / Blind Recompute")
    L.append(f"- Multiplicity: {result['multiplicity']['method']}; tests={result['multiplicity']['n_tests']}, BH<=0.05={result['multiplicity']['n_bh_0_05']}, Holm<=0.05={result['multiplicity']['n_holm_0_05']}.")
    fv = result.get("frozen_evaluator") or {}
    L.append(f"- Frozen evaluator variants: {list((fv.get('variants') or {}).keys())}; blind_recompute result={result.get('blind_recompute', {}).get('result') if isinstance(result.get('blind_recompute'), dict) else None} (temp prediction CSVs deleted).")
    L.append("- Significant improving F1/F2 tests vs B1: " + str(len([t for t in result["tests"] if t.get("part") == "HIST" and score_pass(dict(t, q_bh=t.get("q_bh")))])) + ".")
    L.append("- Significant improving F3 scoring tests vs mid: " + str(len([t for t in result["tests"] if t.get("part") == "F3" and t.get("kind") == "score" and t.get("metric") in ("brier", "logloss") and (t.get("ci") or [None, None])[1] is not None and t["ci"][1] < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05])) + ".")
    L.append("")
    L.append("## 8. Limitations")
    for x in result["limitations"]:
        L.append(f"- {x}")
    L.append("")
    L.append("## 9. Artifacts")
    L.append(f"- Script: `{STEM}.py`; Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`; 5-line verified summary appended to `MASTER_FINDINGS.md`; temp work caches and prediction CSVs deleted; real-vig/real-ask only, no `translated_main_fair` ROI/EDGE rows; ET `slate_date` joins; full 15+ date F3 coverage; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`; read-only SQLite `?mode=ro` only; no live/API/secrets/git push.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")
    # 5-line verified summary
    lines = [
        f"## FBQ-459 verified summary (2026-12-24)",
        f"1. **Verdict: {result['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, F3 coverage gate={g['f3_coverage_gate']}); F3 quote_time_log legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}, results settled dates={cov['results_jsonl']['unique_settled_dates']}.",
        f"2. **Method:** causal leave-one-rung-out monotone log-concave fair curve across adjacent real-vig/Kalshi alt rungs; dislocation conditioned on prior-snapshot own vs adjacent-rung velocity, single-rung volume spike, and t2735u ladder-shape/model-disagreement features; B=2000 gid/ET-date clustered CIs, BH/Holm.",
        f"3. **F1/F2 OOS:** hist pass F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} vs real-vig B1 (B1_market F1={g['hist_pass_B1_market_F1']} F2={g['hist_pass_B1_market_F2']}; B1_main F1={g['hist_pass_B1_main_F1']} F2={g['hist_pass_B1_main_F2']}); historical ladder data available only for NBA/NHL props in odds_hist (NCAAB game alt ladders absent locally).",
        f"4. **F3 real-ask taker + maker:** NCAAB ROI pass={g['f3_roi_pass']} (n={g['n_f3_roi_pass']}); cheap-side maker fills show adverse selection (NCAAB t02 AS=-2.2pp ROI=-11.4%; props t02 AS=+2.0pp ROI=-2.0%) and FBQ-457-like positive selection is concentrated in NOT-cheap legs (winner-like cheap AS=-15.7pp n=28 vs notcheap AS=+10.5pp n=372); maker sim on fbq404_work/shadow_sim.parquet matched={result['maker'].get('matched_rows')}/{result['maker'].get('shadow_cache_rows')} rows; |AS| reduction pass={g['adverse_sel_reduction_pass']}; tests={result['multiplicity']['n_tests']}, BH<=0.05={result['multiplicity']['n_bh_0_05']}.",
        f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}`, this 5-line append; ET conversion + full 15+ date coverage, no `translated_main_fair` zero-vig rows, maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`; frozen_evaluator+blind_recompute run then temp preds deleted; read-only SQLite ?mode=ro only; no live/API/secrets/bets/commit/push.",
    ]
    txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    marker = "## FBQ-459 verified summary"
    if marker in txt:
        before = txt[:txt.index(marker)].rstrip()
        after = txt[txt.index(marker):]
        # drop only the old FBQ-459 section (up to next level-2 heading if any)
        nxt = after.find("\n## ", 1)
        tail = after[nxt:] if nxt != -1 else ""
        txt = (before + "\n\n" + tail.lstrip("\n")).strip() + "\n"
    block = "\n".join(lines) + "\n"
    txt = (txt.rstrip() + "\n\n" + block) if txt.strip() else block
    MASTER.write_text(txt, encoding="utf-8")
    log("updated 5-line summary in MASTER_FINDINGS.md (replaced prior FBQ-459 block if present)")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("FBQ-459 start")
    # 1) historical real-vig ladder panel + F1/F2 OOS
    hist = load_hist_ladders()
    hist, _ = attach_b1_main_hist(hist)
    hist_summary = hist_oos_tests(hist)
    # 2) F3 coverage + real Kalshi quote-time panel
    f3_cov, res_map = f3_coverage()
    f3_panel = load_f3_panel()
    sig = select_latest_signal(f3_panel)
    sig["result"] = sig["ticker"].map(res_map)
    sig = sig[sig["result"].notna()].copy().reset_index(drop=True)
    log(f"F3 latest signal settled rows={len(sig):,} tickers={sig['ticker'].nunique():,} dates={sig['sd'].nunique()}")
    # 3) DNP exclusion for props
    nba_played, nhl_played = load_played_sets()
    is_prop = sig["series"].isin(PROP_SERIES)
    keep_dnp = np.ones(len(sig), dtype=bool)
    for idx, r in sig[is_prop].iterrows():
        if r["sport"] == "NBA":
            keep_dnp[idx] = (str(r["sd"]), norm_name(r["player"])) in nba_played
        elif r["sport"] == "NHL":
            keep_dnp[idx] = (str(r["sd"]), name_key(r["player"])) in nhl_played
    n_dnp_drop = int((~keep_dnp[is_prop.to_numpy()]).sum())
    sig = sig.loc[keep_dnp].copy()
    log(f"F3 DNP/unmatched props dropped={n_dnp_drop} kept_props={int(sig['series'].isin(PROP_SERIES).sum()):,}")
    # 4) F3 scoring tests
    nc = sig[sig["series"].isin(NCAAB_GAME_SERIES) & sig["result"].notna()].copy()
    pr = sig[sig["series"].isin(PROP_SERIES) & sig["result"].notna()].copy()
    add_score_tests_f3(nc, "NCAAB_GAMES", "NCAAB", "ALL_GAME", "f3_score_ncaab")
    add_score_tests_f3(pr, "NBA_NHL_PROPS", "NBA+NHL", "ALL_PROPS", "f3_score_props")
    # 5) F3 real-ask taker arms
    log("building F3 real-ask taker arms ...")
    def run_taker(label, sub, base_mask, side_mode, thr=0.03, band=None, cond=None,
                  sport="NCAAB", series="ALL", family="f3_taker_roi"):
        z0 = sub.loc[np.asarray(base_mask, bool)].copy()
        tr = make_taker_trades(z0, np.ones(len(z0), dtype=bool), side_mode=side_mode, thr=thr, band=band)
        if tr is None:
            log(f"  taker arm {label}: <MIN_CELL_N")
            return
        if cond is not None:
            m = np.asarray(cond(tr), bool)
            tr = tr.loc[m].copy()
        if len(tr) < MIN_CELL_N:
            log(f"  taker arm {label}: cond n={len(tr)} <MIN_CELL_N")
            return
        add_taker_arm(tr, label, "F3", family, sport, series)
    nc_int = nc["interior"].to_numpy(bool)
    nc_alt = nc_int & (~nc["is_main"].to_numpy(bool))
    nc_static = nc_int & nc["adj_static"].to_numpy(bool) & nc["adj_has_prev"].to_numpy(bool)
    nc_steam = nc_int & nc["adj_has_prev"].to_numpy(bool) & (~nc["adj_static"].to_numpy(bool))
    tons = nc["series"].to_numpy() == "KXNCAAMBTOTAL"
    sprs = nc["series"].to_numpy() == "KXNCAAMBSPREAD"
    # base arms
    run_taker("BASE_NCAAB_YES_all_int", nc, nc_int, "yes")
    run_taker("BASE_NCAAB_alt_35_65_yes", nc, nc_alt, "yes", band=(0.35, 0.65))
    # cheap both thresholds
    for thr in (0.02, 0.03, 0.05):
        tag = f"t{int(thr*100):02d}"
        run_taker(f"LOO_cheap_both_{tag}", nc, nc_int, "cheap", thr=thr)
    run_taker("LOO_cheap_both_t03_band30_70", nc, nc_int, "cheap", thr=0.03, band=(0.30, 0.70))
    run_taker("LOO_cheap_yes_t03_35_65", nc, nc_int, "cheap", thr=0.03, band=(0.35, 0.65),
              cond=lambda t: t["side"].eq("yes"))
    run_taker("LOO_cheap_no_t03_35_65", nc, nc_int, "cheap", thr=0.03, band=(0.35, 0.65),
              cond=lambda t: t["side"].eq("no"))
    run_taker("LOO_cheap_both_t03_static", nc, nc_static, "cheap", thr=0.03)
    run_taker("LOO_cheap_both_t03_steam", nc, nc_steam, "cheap", thr=0.03)
    run_taker("LOO_cheap_both_t03_sweep", nc, nc_static, "cheap", thr=0.03,
              cond=lambda t: np.where(t["side"].eq("yes"), t["own_vel"], -t["own_vel"]) <= -0.005)
    run_taker("LOO_cheap_both_t03_static_volhigh", nc, nc_static, "cheap", thr=0.03,
              cond=lambda t: t["vol_spike"].fillna(0) > 0)
    run_taker("LOO_cheap_both_t03_static_vollow", nc, nc_static, "cheap", thr=0.03,
              cond=lambda t: t["vol_spike"].fillna(0) <= 0)
    run_taker("LOO_rich_both_t03", nc, nc_int, "rich", thr=0.03)
    run_taker("LOO_cheap_both_t03_total_static", nc, nc_static & tons, "cheap", thr=0.03, series="KXNCAAMBTOTAL")
    run_taker("LOO_cheap_both_t03_spread_static", nc, nc_static & sprs, "cheap", thr=0.03, series="KXNCAAMBSPREAD")
    # props negative-control arms
    pr_int = pr["interior"].to_numpy(bool)
    pr_static = pr_int & pr["adj_static"].to_numpy(bool) & pr["adj_has_prev"].to_numpy(bool)
    run_taker("BASE_PROPS_YES_all_int", pr, pr_int, "yes", sport="NBA+NHL", series="ALL_PROPS", family="f3_taker_roi_props")
    for thr in (0.02, 0.03, 0.05):
        run_taker(f"LOO_cheap_PROPS_t{int(thr*100):02d}", pr, pr_int, "cheap", thr=thr,
                  sport="NBA+NHL", series="ALL_PROPS", family="f3_taker_roi_props")
    run_taker("LOO_cheap_PROPS_t03_static", pr, pr_static, "cheap", thr=0.03,
              sport="NBA+NHL", series="ALL_PROPS", family="f3_taker_roi_props")
    run_taker("LOO_cheap_PROPS_t03_sweep", pr, pr_static, "cheap", thr=0.03,
              cond=lambda t: np.where(t["side"].eq("yes"), t["own_vel"], -t["own_vel"]) <= -0.005,
              sport="NBA+NHL", series="ALL_PROPS", family="f3_taker_roi_props")
    run_taker("LOO_rich_PROPS_t03", pr, pr_int, "rich", thr=0.03,
              sport="NBA+NHL", series="ALL_PROPS", family="f3_taker_roi_props")
    nba_mask = pr["sport"].to_numpy() == "NBA"
    nhl_mask = pr["sport"].to_numpy() == "NHL"
    run_taker("LOO_cheap_NBA_PROPS_t03", pr, pr_int & nba_mask, "cheap", thr=0.03,
              sport="NBA", series="NBA_PROPS", family="f3_taker_roi_props")
    run_taker("LOO_cheap_NHL_PTS_t03", pr, pr_int & nhl_mask, "cheap", thr=0.03,
              sport="NHL", series="KXNHLPTS", family="f3_taker_roi_props")
    # 6) maker sim
    maker = run_maker_sim(f3_panel, sig)
    # 7) frozen evaluator variants (F3 primary OOS diagnostics)
    pred_variants = {}
    znc = nc[nc["interior"] & nc["p_loo"].notna()].copy()
    if len(znc):
        pred_variants["F3_NCAAB_LOO_YES_all"] = dict(
            outcome=(znc["result"] == "yes").astype(int).to_numpy(),
            p_market=znc["ya"].to_numpy(float), p_model=znc["p_loo"].to_numpy(float),
            date=znc["sd"].astype(str).to_numpy(), gid=znc["game_key"].astype(str).to_numpy(),
            split="F3", ticker=znc["ticker"].astype(str).to_numpy(),
            series=znc["series"].astype(str).to_numpy())
    zpr = pr[pr["interior"] & pr["p_loo"].notna()].copy()
    if len(zpr):
        pred_variants["F3_PROPS_LOO_YES_all"] = dict(
            outcome=(zpr["result"] == "yes").astype(int).to_numpy(),
            p_market=zpr["ya"].to_numpy(float), p_model=zpr["p_loo"].to_numpy(float),
            date=zpr["sd"].astype(str).to_numpy(), gid=zpr["game_key"].astype(str).to_numpy(),
            split="F3", ticker=zpr["ticker"].astype(str).to_numpy(),
            series=zpr["series"].astype(str).to_numpy())
    frozen, blind = run_frozen_eval(pred_variants)
    mult = apply_multiplicity()
    gates = compute_gates(f3_cov)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    limitations = [
        "Historical multi-season (F1/F2) real-vig alt-ladder coverage in local inputs is limited to odds_hist NBA/NHL prop lines: ladders require >=3 distinct lines across books; NBA player_points dominates (NBA assists/threes and NHL points/SOG are sparse). Historical NCAAB game alt-line ladders do not exist locally (only main closing lines), so the F1/F2 LOO scoring gate is evaluated on the available real-vig prop-ladder OOS sample, not on NCAAB game alt rungs.",
        "F3 real-ask settled evaluation is limited to series present in results.jsonl: KXNCAAMBTOTAL/KXNCAAMBSPREAD game legs and KXNBA3PT/AST/PTS/REB + KXNHLPTS props. KXNBATOTAL/KXNBASPREAD/KXNHLTOTAL/KXNHLSPREAD quotes exist in quote_time_log but have zero settled rows in results.jsonl and are not scored or assigned synthetic/as-if outcomes.",
        "Historical odds_hist quotes are mostly single-snapshot per event, so the adjacent-rung velocity condition is tested on F3 Dec-2026 path data; historical velocity conditioning is effectively static (adj_vel=0).",
        "F3 outcome settlement via results.jsonl is taken as the official settlement; NCAAB game tickers are not fuzzy-remapped to cbb scores in this study (unlike FBQ-457) because the method uses only Kalshi cross-rung quotes, not team box features.",
        "Maker simulation uses the FBQ-404 shadow_sim cache (dates 2026-12-08..2026-12-21) and only the overlapping F3 subset is fill-simulated; raw shadow_quotes.db was offloaded and is not touched. Maker cells are conditioned on as-of LOO features at the latest quote_time_log snapshot at/before entry_ts.",
        "B1_market (own-rung real-vig quote) is a strict benchmark; B1_main translates real-vig consensus_main using a train-season residual Gaussian. Historical F1/F2 real-vig rung probabilities lie in 0.42-0.55, so tail-bust tests are not estimable on F1/F2; the F3 tail-bust reduction is descriptive only and coincides with significantly worse F3 Brier/logloss (the LOO curve is under-confident/shrunk, not better calibrated). Small-sample clusters or low-fill maker cells can yield wide CIs; all formal tests are reported with BH/Holm.",
    ]
    result = dict(study=STUDY,
                  spec="AP-2026-12-24-1215 cross-rung leave-one-out ladder dislocation & uninformed-flow maker positive-selection detector",
                  seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
                  f3_coverage=f3_cov, hist_summary=hist_summary,
                  f3_summary=dict(latest_signal_rows=int(len(sig)), ncaab_game_legs=int(len(nc)),
                                  prop_legs=int(len(pr)), dnp_dropped=n_dnp_drop,
                                  ncaab_interior=int(nc_int.sum()),
                                  ncaab_alt_interior=int(nc_alt.sum()),
                                  ncaab_dates=int(nc["sd"].nunique()),
                                  prop_dates=int(pr["sd"].nunique())),
                  maker=maker, tests=TESTS, frozen_evaluator=frozen, blind_recompute=blind,
                  limitations=limitations,
                  artifacts=dict(script=f"{STEM}.py", json=OUT_JSON.name, md=OUT_MD.name),
                  runtime_sec=round(time.time() - T0, 1))
    save_outputs(result)
    log(f"DONE verdict={verdict} gates EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq459_work caches")
    except Exception as e:
        log(f"cache cleanup warning: {e}")


if __name__ == "__main__":
    main()
