#!/usr/bin/env python3
"""FBQ-665: CoS-091 (AP-2026-12-25-2015): Hawkes Quote-Revision Velocity &
Intra-Kalshi Adjacent-Rung Ladder Lag -> 35-70c Hidden Locks & Maker Toxicity Filter.

Research only. Read-only inputs.
  - Dec-2026 real Kalshi quote_time_log/log/*.parquet + results.jsonl (ET slate_date)
  - data/odds_hist.db opened ONLY via sqlite URI "file:...?mode=ro" (F1/F2 steam-lag check)
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py
No DB writes, no live wiring, no orders/APIs/secrets, no bets, no git push.
All outputs stay under research/freebuff_runs/. Temp work caches are deleted.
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
from scipy.optimize import brentq
from scipy.stats import nbinom, norm

T0 = time.time()
STUDY = "FBQ-665"
STEM = "fbq665_hawkes_ladder_lag"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq665_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / "fbq665_cos091_ap20261225_2015_hawkes_quote_velocity_adjacent_rung_lag.md"
OUT_METRICS = HERE / "fbq665_cos091_ap20261225_2015_hawkes_quote_velocity_adjacent_rung_lag.json"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 6652026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 15
NOV_EXCL = {"11-28", "11-29"}
BAND = (0.35, 0.70)          # 35-70c Hidden Lock band
ET = ZoneInfo("America/New_York")

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
NBA_BOX_DIRS = [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]
NHL_BOX_DIR = ROOT / "data/raw/nhl_box"

GAME_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNBATOTAL", "KXNBASPREAD",
               "KXNHLTOTAL", "KXNHLSPREAD"]
PROP_SERIES = ["KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB", "KXNHLPTS"]
TARGET_SERIES = GAME_SERIES + PROP_SERIES
SETTLED_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNBA3PT", "KXNBAAST",
                  "KXNBAPTS", "KXNBAREB", "KXNHLPTS"]
NCAAB_GAME_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
PROP_SET = set(PROP_SERIES)

THRS = [0.02, 0.03, 0.04, 0.05]
PRIMARY_THR = 0.03
LATENCIES_S = [0, 30, 60, 120]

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


def boot_paired_ratio_diff(num_a, den_a, num_b, den_b, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of ROI_A - ROI_B (paired, same rows)."""
    na = np.asarray(num_a, float); da = np.asarray(den_a, float)
    nb = np.asarray(num_b, float); db = np.asarray(den_b, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, C = _factorize(cl)
    if C < 3 or len(na) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    NA = np.bincount(codes, weights=na, minlength=C)
    DA = np.bincount(codes, weights=da, minlength=C)
    NB = np.bincount(codes, weights=nb, minlength=C)
    DB = np.bincount(codes, weights=db, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    sNA, sDA = NA[idx].sum(1), DA[idx].sum(1)
    sNB, sDB = NB[idx].sum(1), DB[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(sDA > 0, sNA / sDA, np.nan) - np.where(sDB > 0, sNB / sDB, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C))


# ---------------------------------------------------------------------------
# F3 coverage gate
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
    con.close()
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov["et_dates"]) >= 15 and int(cov["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov["rows"]),
                            unique_legs=int(cov["legs"]), unique_games=int(cov["gids"]),
                            et_dates=int(cov["et_dates"]),
                            date_min=str(cov["d0"]), date_max=str(cov["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=len(res_dates),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        full_f3_coverage_gate=full_gate,
        note="Full multi-date Dec-2026 quote_time_log + results.jsonl; ET slate_date = "
             "game_start_utc -> America/New_York (no raw UTC [:10]); Nov 28-29 excluded; "
             "real Kalshi asks only; exact ceil taker fees; spread<=0.05; DNP excluded.")
    log(f"F3 coverage legs={cov['legs']:,} dates={cov['et_dates']} results={n_res:,}/{len(res_dates)} gate={full_gate}")
    return coverage, res_map


# ---------------------------------------------------------------------------
# Panel build
# ---------------------------------------------------------------------------
def build_panel():
    cache = WORK / "panel_main.parquet"
    if cache.exists() and os.environ.get("FBQ665_NO_CACHE") != "1":
        df = pd.read_parquet(cache)
        log(f"loaded panel cache rows={len(df):,}")
        return df
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    con = duckdb.connect()
    q = f"""
        SELECT ticker, series, max(sport) sport, max(line) line, max(game_key) game_key,
               max(snapshot_id) snapshot_id, max(snapshot_ts_utc) snapshot_ts,
               max(minutes_to_tip) mtt, max(player) player, max(event_ticker) event_ticker,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na,
               max(volume) volume, max(model_p) model_p, max(main_line_rank) main_rank,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) sd
        FROM read_parquet({farr}, union_by_name=True)
        WHERE series IN ({ph}) AND pregame AND ask_valid
          AND minutes_to_tip BETWEEN 2 AND 2400
        GROUP BY ticker, series, snapshot_id
    """
    df = con.execute(q).df()
    con.close()
    for c in ["line", "yb", "ya", "nb", "na", "mtt", "volume", "model_p", "main_rank"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[(df["ya"] >= df["yb"]) & (df["na"] >= df["nb"])
            & ((df["ya"] - df["yb"]) <= SPREAD_MAX + 1e-9)
            & ((df["na"] - df["nb"]) <= SPREAD_MAX + 1e-9)
            & (df["ya"] > 0) & (df["ya"] < 1) & (df["na"] > 0) & (df["na"] < 1)
            & df["line"].notna()].copy()
    df["sd"] = df["sd"].astype(str)
    df = df[~df["sd"].str[5:10].isin(list(NOV_EXCL))].copy()
    df["q"] = (df["yb"] + df["ya"]) / 2.0
    team_code = df["ticker"].str.extract(r"-([A-Za-z]+)\d*$")[0].fillna("")
    pref = df["ticker"].str.rsplit("-", n=1).str[0]
    lk = np.where(df["series"].str.endswith("SPREAD"),
                  df["event_ticker"].astype(str) + "|" + team_code,
                  np.where(df["series"].str.endswith("TOTAL"),
                           df["event_ticker"].astype(str), pref))
    df["ladder_key"] = lk
    dt = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df["snap_epoch"] = (dt - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds().astype("int64")
    df = df[df["snap_epoch"] > 0].copy()
    # ladder-snapshot id needs the ladder key WITHOUT snapshot, plus snapshot id
    df["ladder_id"] = df["snapshot_id"].astype(str) + "|" + df["series"].astype(str) + "|" + lk
    # de-dup rungs within a ladder snapshot
    df = (df.sort_values(["ladder_id", "line", "ticker"], kind="mergesort")
            .drop_duplicates(["ladder_id", "line"], keep="first").reset_index(drop=True))
    # rung index
    df = df.sort_values(["ladder_id", "line"], kind="mergesort").reset_index(drop=True)
    df["rung"] = df.groupby("ladder_id", sort=False).cumcount().astype("int32")
    df["n_rungs"] = df.groupby("ladder_id", sort=False)["line"].transform("size").astype("int32")
    # previous snapshot of the same (series, ladder_key)
    order = np.lexsort((df["snap_epoch"].to_numpy(), df["ladder_key"].to_numpy(),
                        df["series"].to_numpy()))
    inv = np.empty(len(order), dtype=np.int64)
    inv[order] = np.arange(len(order))
    ser = df["series"].to_numpy()[order]
    lkey = df["ladder_key"].to_numpy()[order]
    ts = df["snap_epoch"].to_numpy()[order]
    lid = df["ladder_id"].to_numpy()[order]
    same = np.r_[False, (ser[1:] == ser[:-1]) & (lkey[1:] == lkey[:-1])]
    prev_lid = np.full(len(order), None, dtype=object)
    prev_lid[1:] = np.where(same[1:], lid[:-1], None)
    df["prev_lid"] = pd.Series(prev_lid[inv], index=df.index, dtype=object)
    # ticker-level quote revisions
    df = df.sort_values(["ticker", "snap_epoch", "line"], kind="mergesort").reset_index(drop=True)
    g = df.groupby("ticker", sort=False)
    df["prev_q"] = g["q"].shift(1)
    df["prev_ts"] = g["snap_epoch"].shift(1)
    df["dt_min"] = (df["snap_epoch"] - df["prev_ts"]) / 60.0
    df["dq"] = df["q"] - df["prev_q"]
    df["rev1c"] = (df["dq"].abs() >= 0.01 - 1e-9) & df["dt_min"].notna()
    df["sweep"] = (df["dq"].abs() >= 0.03 - 1e-9) & df["dt_min"].notna()
    df = df.sort_values(["ladder_id", "line"], kind="mergesort").reset_index(drop=True)
    log(f"panel rows={len(df):,} ladders={df['ladder_id'].nunique():,} "
        f"tickers={df['ticker'].nunique():,} sweeps={int(df['sweep'].sum()):,} "
        f"rev1c={int(df['rev1c'].sum()):,}")
    keep = ["ticker", "series", "sport", "line", "game_key", "snapshot_id", "snap_epoch",
            "mtt", "player", "event_ticker", "yb", "ya", "nb", "na", "q", "volume",
            "model_p", "main_rank", "sd", "ladder_key", "ladder_id", "prev_lid",
            "rung", "n_rungs", "prev_q", "prev_ts", "dt_min", "dq", "rev1c", "sweep"]
    df = df[keep].copy()
    try:
        df.to_parquet(cache, compression="zstd", index=False)
    except Exception as e:
        log(f"panel cache write failed: {e}")
    return df


# ---------------------------------------------------------------------------
# Monotone ladder PMF (Normal for margins, NB2 for counts) + anchored shock fit
# ---------------------------------------------------------------------------
def fit_normal_gn(x, q, iters=40):
    x = np.asarray(x, float)
    q = np.clip(np.asarray(q, float), 1e-4, 1 - 1e-4)
    if len(x) < 3:
        return None
    mu = float(np.sum(x * (1 - q)) / max(np.sum(1 - q), 1e-9))
    s = max(float(np.std(x)), 1.0)
    for _ in range(iters):
        z = (x - mu) / s
        p = 1.0 - norm.cdf(z)
        r = p - q
        phi = np.exp(-0.5 * z * z) / np.sqrt(2 * np.pi)
        j1 = phi / s
        j2 = phi * z / s
        g1 = float(np.sum(r * j1))
        g2 = float(np.sum(r * j2))
        a = float(np.sum(j1 * j1)) + 1e-12
        b = float(np.sum(j1 * j2))
        c = float(np.sum(j2 * j2)) + 1e-12
        det = a * c - b * b
        if det <= 1e-300:
            break
        dmu = (c * g1 - b * g2) / det
        ds = (-b * g1 + a * g2) / det
        step, improved, v0 = 1.0, False, float(np.sum(r * r))
        for _ls in range(8):
            mu_n = mu + step * dmu
            s_n = max(s + step * ds, 1e-6)
            r2 = (1.0 - norm.cdf((x - mu_n) / s_n)) - q
            if float(np.sum(r2 * r2)) <= v0 + 1e-15:
                mu, s = mu_n, s_n
                improved = True
                break
            step *= 0.5
        if not improved:
            break
    p = 1.0 - norm.cdf((x - mu) / s)
    return dict(fam="normal", mu=float(mu), shape=float(s),
                rms=float(np.sqrt(np.mean((p - q) ** 2))))


def fit_nb2_gn(x, q, iters=60):
    x = np.asarray(x, float)
    q = np.clip(np.asarray(q, float), 1e-4, 1 - 1e-4)
    if len(x) < 3:
        return None
    fl = np.floor(x)
    mu0 = max(float(np.sum(np.maximum(x, 0) * (1 - q)) / max(np.sum(1 - q), 1e-9)), 0.5)
    best = None

    def probs(m, k):
        if m <= 0 or k <= 0:
            return None
        with np.errstate(all="ignore"):
            p = 1.0 - nbinom.cdf(fl, k, k / (k + m))
        return p if np.all(np.isfinite(p)) else None

    for k0 in (8.0, 3.0, 20.0):
        mu, k = mu0, k0
        bv = np.inf
        for _ in range(iters):
            p = probs(mu, k)
            if p is None:
                break
            r = p - q
            v = float(np.sum(r * r))
            if v < bv:
                bv = v
                best = (mu, k, v)
            em = max(mu * 1e-4, 1e-6)
            ek = max(k * 1e-4, 1e-6)
            pm, pk = probs(mu + em, k), probs(mu, k + ek)
            if pm is None or pk is None:
                break
            j1 = (pm - p) / em
            j2 = (pk - p) / ek
            g1 = float(np.sum(r * j1))
            g2 = float(np.sum(r * j2))
            a = float(np.sum(j1 * j1)) + 1e-18
            b = float(np.sum(j1 * j2))
            c = float(np.sum(j2 * j2)) + 1e-18
            det = a * c - b * b
            if det <= 1e-300:
                break
            dmu = (c * g1 - b * g2) / det
            dk = (-b * g1 + a * g2) / det
            step, ok = 1.0, False
            for _ls in range(8):
                mu_n = max(mu + step * dmu, 1e-6)
                k_n = max(k + step * dk, 1e-4)
                pn = probs(mu_n, k_n)
                if pn is not None and float(np.sum((pn - q) ** 2)) <= v + 1e-15:
                    mu, k = mu_n, k_n
                    ok = True
                    break
                step *= 0.5
            if not ok:
                break
    if best is None:
        return None
    mu, k, v = best
    if not (np.isfinite(mu) and np.isfinite(k)) or mu <= 0 or k <= 0:
        return None
    return dict(fam="nb2", mu=float(mu), shape=float(k), rms=float(np.sqrt(v / len(x))))


def ladder_fit(sub):
    fam = "nb2" if sub["series"].iloc[0] in PROP_SET else "normal"
    lines = sub["line"].to_numpy(float)
    qs = sub["q"].to_numpy(float)
    return fit_nb2_gn(lines, qs) if fam == "nb2" else fit_normal_gn(lines, qs)


def pmf_sf(fam, line, mu, shape):
    if fam == "normal":
        return float(1.0 - norm.cdf((line - mu) / shape))
    if mu <= 0:
        return 0.0
    return float(1.0 - nbinom.cdf(np.floor(line), shape, shape / (shape + mu)))


def anchor_mu(fam, line_k, q_target, shape):
    """Solve SF(line_k; mu, shape) = q_target for mu (strictly monotone in mu)."""
    if fam == "normal":
        z = norm.ppf(np.clip(1.0 - q_target, 1e-9, 1 - 1e-9))
        return float(line_k - shape * z)

    def f(x):
        m = float(np.exp(x))
        v = pmf_sf(fam, line_k, m, shape) - q_target
        return v if np.isfinite(v) else 1e6

    try:
        fl, fh = f(-12.0), f(12.0)
        if fl * fh > 0:
            return None
        return float(np.exp(brentq(f, -12.0, 12.0, xtol=1e-8, maxiter=300)))
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Hawkes quote-revision intensity engine (NumPy vectorised MLE, zero tokens)
# ---------------------------------------------------------------------------
def _hawkes_logL_uni(times, seg, mu, alpha, beta, W):
    """Pooled univariate linear-Hawkes log-likelihood, shared (mu, alpha, beta).

    times: sorted event times (minutes), seg: contiguous segment id per event.
    Reference time = last event of the segment, so a_i = exp(-beta*(tref-t_i)) in
    (0,1] never overflows; R_j = (sum_{i<j} a_i) / a_j is evaluated in a way that
    keeps every intermediate finite (beta is capped by the caller so that
    beta*max_span stays below ~600).
    """
    n = len(times)
    if n == 0:
        return 0.0
    starts = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    ends = np.r_[starts[1:], n]
    tref = np.repeat(times[ends - 1], ends - starts)
    x = beta * (tref - times)                      # >= 0
    a = np.exp(-np.minimum(x, 700.0))              # in (0,1]
    Cprev = np.empty(n)
    Cprev[0] = 0.0
    Cprev[1:] = np.cumsum(a)[:-1]                  # global sum of a over indices < j
    off = np.zeros(n)
    off[starts] = Cprev[starts]
    off = np.maximum.accumulate(off)
    pref = Cprev - off                             # sum_{i<j, same segment} a_i
    R = np.zeros(n)
    m = pref > 0
    R[m] = pref[m] * np.exp(np.minimum(beta * (tref[m] - times[m]), 700.0))
    lam = mu + alpha * R
    if not np.all(np.isfinite(lam)) or np.any(lam <= 0):
        return -np.inf
    Wv = (W if (isinstance(W, np.ndarray) and len(W) == len(starts))
          else np.full(len(starts), float(W)))
    tail = -np.expm1(-x)                           # 1 - a_i, stable for small x
    cs = np.concatenate(([0.0], np.cumsum(tail)))
    seg_tail = cs[ends] - cs[starts]
    integ = float((mu * Wv).sum()) + (alpha / beta) * float(seg_tail.sum())
    return float(np.log(lam).sum() - integ)


def _hawkes_logL_bi(times, grp, seg, p, W):
    """Bivariate pooled linear-Hawkes log-likelihood.

    p = [mu1, mu2, a11, a12, a21, a22, beta]; grp in {0,1}; seg contiguous.
    lambda_g(t) = mu_g + a_{g1} R1(t) + a_{g2} R2(t)
    Rk(t) = sum_{i<t, grp=k} exp(-beta*(t-t_i))
    compensator = (mu1+mu2)*W + (1/beta)*[(a11+a21)*S0 + (a12+a22)*S1],
    S_k = sum_{i in segment, grp=k} (1 - exp(-beta*(tref-t_i))).
    """
    mu1, mu2, a11, a12, a21, a22, beta = p
    if min(mu1, mu2, a11, a12, a21, a22, beta) <= 0:
        return -np.inf
    n = len(times)
    if n == 0:
        return 0.0
    starts = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    ends = np.r_[starts[1:], n]
    tref = np.repeat(times[ends - 1], ends - starts)
    x = beta * (tref - times)
    a = np.exp(-np.minimum(x, 700.0))
    grow = np.exp(np.minimum(beta * (tref - times), 700.0))   # 1/a
    is0 = (grp == 0).astype(float)

    def _pref(weights):
        Cw = np.empty(n)
        Cw[0] = 0.0
        Cw[1:] = np.cumsum(weights)[:-1]
        off = np.zeros(n)
        off[starts] = Cw[starts]
        off = np.maximum.accumulate(off)
        return Cw - off

    pref0 = _pref(a * is0)
    pref1 = _pref(a * (1.0 - is0))
    R1 = np.where(pref0 > 0, pref0 * grow, 0.0)
    R2 = np.where(pref1 > 0, pref1 * grow, 0.0)
    lam = np.where(grp == 0, mu1 + a11 * R1 + a12 * R2, mu2 + a21 * R1 + a22 * R2)
    if not np.all(np.isfinite(lam)) or np.any(lam <= 0):
        return -np.inf
    Wv = (W if (isinstance(W, np.ndarray) and len(W) == len(starts))
          else np.full(len(starts), float(W)))
    tail = -np.expm1(-x)
    cs0 = np.concatenate(([0.0], np.cumsum(tail * is0)))
    cs1 = np.concatenate(([0.0], np.cumsum(tail * (1.0 - is0))))
    S0 = float((cs0[ends] - cs0[starts]).sum())
    S1 = float((cs1[ends] - cs1[starts]).sum())
    integ = float(((mu1 + mu2) * Wv).sum()) + (
        ((a11 + a21) * S0 + (a12 + a22) * S1) / beta)
    return float(np.log(lam).sum() - integ)


def _prep_streams(times_list, grp_list=None):
    """Concatenate per-realisation time streams (each already time-sorted) into one
    array with contiguous segment ids; return times, seg, grp, W (duration per seg)."""
    Ts, Sg, Gr, Ws = [], [], [], []
    off = 0
    for i, t in enumerate(times_list):
        t = np.asarray(t, float)
        m = len(t)
        if m == 0:
            continue
        Ts.append(t)
        Sg.append(np.full(m, i, dtype=np.int64))
        if grp_list is not None:
            Gr.append(np.asarray(grp_list[i], dtype=np.int64))
        w = float(t[-1] - t[0]) if m > 1 else 0.0
        Ws.append(max(w, 1.0))
    if not Ts:
        return (np.zeros(0), np.zeros(0, np.int64), None, np.zeros(0))
    times = np.concatenate(Ts)
    seg = np.concatenate(Sg)
    grp = np.concatenate(Gr) if grp_list is not None else None
    # renumber segments to be contiguous in order of appearance
    uniq, inv = np.unique(seg, return_inverse=True)
    W = np.asarray(Ws, float)
    return times, inv, grp, W


def fit_hawkes_univariate(times_list, label=""):
    times, seg, _, W = _prep_streams(times_list)
    if len(times) < 50:
        return None
    nseg = int(seg.max()) + 1 if len(seg) else 0
    # beta*max_span must stay far below 700 so every exp() stays finite
    b_cap = float(min(0.25, 600.0 / max(float(W.max()), 1.0)))
    b_cap = max(b_cap, 2e-3)

    def neg(p):
        mu, alpha, beta = np.exp(p)
        if beta > b_cap or beta < 1e-4 or mu <= 0 or alpha <= 0:
            return 1e9
        v = -_hawkes_logL_uni(times, seg, mu, alpha, beta, W)
        return v if np.isfinite(v) else 1e9

    from scipy.optimize import minimize
    n = len(times)
    exposure = max(float(W.sum()), 1.0)
    mu0 = max(n / exposure * 0.5, 1e-4)
    best, bp = None, None
    b_starts = [b for b in (0.005, 0.02, 0.06, 0.15) if b <= 0.9 * b_cap] or [0.5 * b_cap]
    for a0 in (0.5, 1.2):
        for b0 in b_starts:
            try:
                r = minimize(neg, np.log([mu0, mu0 * a0, b0]), method="Nelder-Mead",
                             options=dict(maxiter=700, xatol=1e-6, fatol=1e-6))
            except Exception:
                continue
            if best is None or r.fun < best.fun:
                best, bp = r, r.x
    if bp is None:
        return None
    mu, alpha, beta = np.exp(bp)
    if not np.isfinite(beta) or beta <= 0:
        return None
    return dict(mu=float(mu), alpha=float(alpha), beta=float(beta),
                branching=float(alpha / beta), n_events=int(len(times)),
                n_segments=nseg, label=label, beta_cap=float(b_cap),
                mean_decay_min=float(1.0 / beta))


def fit_hawkes_crossrun(streams, label=""):
    """streams: list of (times, grp) per ladder realization. Shared 7-param MLE."""
    times_list = [s[0] for s in streams]
    grp_list = [s[1] for s in streams]
    times, seg, grp, W = _prep_streams(times_list, grp_list)
    if len(times) < 80:
        return None
    from scipy.optimize import minimize
    b_cap = float(min(0.25, 600.0 / max(float(W.max()), 1.0)))
    b_cap = max(b_cap, 2e-3)

    def neg(p):
        q = np.exp(p)
        if q[6] > b_cap or q[6] < 1e-4 or np.any(q[:6] <= 0):
            return 1e9
        v = -_hawkes_logL_bi(times, grp, seg, q, W)
        return v if np.isfinite(v) else 1e9

    n = len(times)
    exposure = max(float(W.sum()), 1.0)
    mu0 = max(n / exposure * 0.25, 1e-4)
    x0 = np.log([mu0, mu0, mu0 * 0.5, mu0 * 0.5, mu0 * 0.5, mu0 * 0.5, 0.05])
    best, bp = None, None
    b_starts = [b for b in (0.01, 0.03, 0.1) if b <= 0.9 * b_cap] or [0.5 * b_cap]
    for scale in (1.0, 0.35):
        for b0 in b_starts:
            xx = x0.copy()
            xx[:6] = np.log(np.exp(x0[:6]) * scale)
            xx[6] = np.log(b0)
            try:
                r = minimize(neg, xx, method="Nelder-Mead",
                             options=dict(maxiter=800, xatol=1e-5, fatol=1e-5))
            except Exception:
                continue
            if best is None or r.fun < best.fun:
                best, bp = r, r.x
    if bp is None:
        return None
    p = np.exp(bp)
    if not np.all(np.isfinite(p)):
        return None
    return dict(mu1=float(p[0]), mu2=float(p[1]), a11=float(p[2]), a12=float(p[3]),
                a21=float(p[4]), a22=float(p[5]), beta=float(p[6]),
                cross_branching=float(p[3] / p[6]),
                cross_branching_21=float(p[4] / p[6]),
                beta_cap=float(b_cap),
                cross_lag_min=float(1.0 / p[6]),
                n_events=int(len(times)), n_segments=int(seg.max()) + 1, label=label)


def add_hawkes_intensity(df):
    """Fit per-series pooled univariate Hawkes on revision events (per ticker as
    independent realizations), then evaluate the conditional intensity of every
    ticker-snapshot and the ladder-level intensity."""
    df = df.sort_values(["ticker", "snap_epoch"], kind="mergesort").reset_index(drop=True)
    res = {}
    ev_by_series = {s: [] for s in TARGET_SERIES}
    all_tickers = df["ticker"].to_numpy()
    all_ts = df["snap_epoch"].to_numpy(float) / 60.0
    all_rev = df["rev1c"].to_numpy(bool)
    all_ser = df["series"].to_numpy()
    t0i = np.flatnonzero(np.r_[True, all_tickers[1:] != all_tickers[:-1]])
    t1i = np.r_[t0i[1:], len(all_tickers)]
    ticker_ser = {}
    for a, b in zip(t0i, t1i):
        ser = all_ser[a]
        ticker_ser[all_tickers[a]] = ser
        idx = np.flatnonzero(all_rev[a:b])
        if len(idx) >= 3:
            ev_by_series[ser].append(all_ts[a:b][idx])
    for ser in TARGET_SERIES:
        lst = ev_by_series[ser]
        if sum(len(x) for x in lst) < 60 or len(lst) < 10:
            res[ser] = None
            continue
        fit = fit_hawkes_univariate(lst, label=ser)
        res[ser] = fit
    parts = []
    for s in TARGET_SERIES:
        f = res.get(s)
        if f is None:
            continue
        parts.append(f"{s} n={f['n_events']} br={f['branching']:.2f} decay={f['mean_decay_min']:.1f}m")
    log("univariate Hawkes fits: " + (", ".join(parts) or "none"))
    # evaluate ticker-level intensity at each snapshot (vectorised per ticker)
    lam = np.full(len(df), np.nan)
    for a, b in zip(t0i, t1i):
        ser = all_ser[a]
        fit = res.get(ser)
        if fit is None:
            continue
        mu, al, be = fit["mu"], fit["alpha"], fit["beta"]
        tq = all_ts[a:b]
        ev = all_ts[a:b][all_rev[a:b]]
        if len(ev) == 0:
            lam[a:b] = mu
            continue
        tref = tq[-1]
        # a_i = exp(-beta*(tref - ev_i)) in (0,1]; R(t) = (sum_{ev<t} a_i)/a(t)
        a_ev = np.exp(-np.minimum(be * (tref - ev), 700.0))
        cw = np.cumsum(a_ev)
        pos = np.searchsorted(ev, tq, side="left") - 1
        pref = np.where(pos >= 0, cw[np.clip(pos, 0, None)], 0.0)
        R = pref * np.exp(np.minimum(be * (tref - tq), 700.0))
        lam[a:b] = mu + al * R
    df = df.copy()
    df["hw_rung"] = lam
    # ladder-level intensity at each ladder-snapshot
    df["hw_excess"] = df["hw_rung"].to_numpy(float)
    lad = df.groupby("ladder_id", sort=False)["hw_excess"].transform("sum")
    df["hw_ladder"] = np.nan
    ok = df["hw_rung"].notna().to_numpy()
    # sum of excess over rungs + mu of that series
    ser_mu = df["series"].map(lambda s: (res.get(s) or {}).get("mu", np.nan)).to_numpy(float)
    df["hw_ladder"] = np.where(ok, lad - ser_mu * df["n_rungs"].to_numpy(float) + ser_mu, np.nan)
    # top-decile threshold per series among ladder-snapshots with a >=1c revision
    thr = {}
    degenerate = []
    has_rev = df.groupby("ladder_id", sort=False)["rev1c"].transform("max").to_numpy(bool)
    for ser in TARGET_SERIES:
        f = res.get(ser)
        if f is None:
            thr[ser] = np.nan
            continue
        if f.get("branching", 0.0) < 1e-6:
            # MLE collapsed to a homogeneous Poisson: no excitation to rank on
            thr[ser] = np.nan
            degenerate.append(ser)
            continue
        m = (df["series"].to_numpy() == ser) & has_rev & np.isfinite(df["hw_ladder"].to_numpy(float))
        v = df["hw_ladder"].to_numpy(float)[m]
        thr[ser] = float(np.percentile(v, 90)) if len(v) >= 50 else np.nan
    df["hw_topdec"] = np.array([np.isfinite(thr.get(s, np.nan)) and np.isfinite(h)
                                and h >= thr.get(s, np.inf)
                                for s, h in zip(df["series"].to_numpy(), df["hw_ladder"].to_numpy(float))])
    if degenerate:
        for ser in degenerate:
            if res.get(ser) is not None:
                res[ser]["degenerate_poisson"] = True
        log("Poisson-collapsed fits (no excitation, topdec disabled): " + ", ".join(degenerate))
    log(f"ladder intensity computed; top-decile thresholds set for "
        f"{sum(1 for v in thr.values() if np.isfinite(v))} series; "
        f"topdec rows={int(df['hw_topdec'].sum()):,} in "
        f"{int(df.loc[df['hw_topdec'], 'ladder_id'].nunique()):,} ladder-snapshots")
    return df, res, thr


def crossrun_streams(df):
    """Build (times, grp) streams per (series, ladder_key) realization:
    grp 0 = primary rung (most revision events), grp 1 = all other rungs."""
    d = df[df["rev1c"]].copy()
    if len(d) == 0:
        return {}
    # primary rung per ladder_key = rung with most revision events (ties: lowest rung idx)
    cnt = (d.groupby(["series", "ladder_key", "rung"], sort=False).size()
             .rename("n").reset_index())
    cnt = cnt.sort_values(["series", "ladder_key", "n", "rung"],
                          ascending=[True, True, False, True])
    prim = cnt.drop_duplicates(["series", "ladder_key"]).set_index(["series", "ladder_key"])["rung"]
    d["prim_rung"] = d.set_index(["series", "ladder_key"]).index.map(prim)
    d["grp"] = np.where(d["rung"].to_numpy() == d["prim_rung"].to_numpy(float), 0, 1)
    out = {}
    for ser, gser in d.groupby("series", sort=False):
        streams = []
        for lk, g in gser.groupby("ladder_key", sort=False):
            g = g.sort_values("snap_epoch")
            if g["grp"].nunique() < 2:
                continue
            t = g["snap_epoch"].to_numpy(float) / 60.0
            streams.append((t, g["grp"].to_numpy(np.int64)))
        out[ser] = streams
    return out


def measure_empirical_lag(df):
    """Empirical adjacent-rung re-centering lag after a sweep (minutes).

    For every >=3c sweep on a >=3-rung ladder, look at rungs 1-2 away in the
    same ladder snapshot and measure minutes until that adjacent ticker shows a
    >=1c revision.  Vectorised via per-ticker sorted event arrays + searchsorted.
    """
    d = df
    # unique ladder snapshots per (series, ladder_key) in time order
    lad = (d[["series", "ladder_key", "snap_epoch", "ladder_id", "n_rungs"]]
           .drop_duplicates()
           .sort_values(["series", "ladder_key", "snap_epoch"], kind="mergesort"))
    lad["next_lid"] = lad.groupby(["series", "ladder_key"], sort=False)["ladder_id"].shift(-1)
    lad["next_ts"] = lad.groupby(["series", "ladder_key"], sort=False)["snap_epoch"].shift(-1)
    nxt = lad.set_index("ladder_id")[["next_lid", "next_ts"]]
    # adjacent-rung candidate pairs at each ladder snapshot
    lad_rows = d[["ladder_id", "ticker", "line", "rung", "n_rungs", "snap_epoch"]]
    lad_rows = lad_rows.merge(nxt, left_on="ladder_id", right_index=True, how="left")
    lad_rows = lad_rows[lad_rows["n_rungs"] >= 3].copy()
    lad_rows = lad_rows.sort_values(["ladder_id", "line"], kind="mergesort")
    ref = lad_rows[["ladder_id", "ticker", "line", "rung", "snap_epoch",
                    "next_lid", "next_ts"]].copy()
    ref["key"] = ref["ladder_id"]
    sw = d.loc[d["sweep"] & (d["n_rungs"] >= 3),
               ["ladder_id", "ticker", "line", "rung", "snap_epoch"]]
    sw = sw.rename(columns={"ladder_id": "sw_lid", "ticker": "sw_ticker",
                            "line": "sw_line", "rung": "sw_rung",
                            "snap_epoch": "sw_ts"})
    if len(sw) == 0 or len(ref) == 0:
        return dict(n_pairs=0, n_recen=0, share_recen_within_180m=None,
                    median_lag_min=None, p25_lag_min=None, p75_lag_min=None,
                    note="no sweeps in >=3-rung ladders")
    pairs = sw.merge(ref, left_on="sw_lid", right_on="ladder_id", how="inner")
    pairs = pairs[(pairs["ticker"] != pairs["sw_ticker"])
                  & (np.abs(pairs["rung"] - pairs["sw_rung"]).isin([1, 2]))
                  & pairs["next_lid"].notna()]
    # for each pair: first snapshot of the ADJACENT ticker after the sweep
    ev = (d.loc[d["rev1c"], ["ticker", "snap_epoch"]]
          .drop_duplicates()
          .sort_values(["ticker", "snap_epoch"], kind="mergesort"))
    ev_by_ticker = {tk: g["snap_epoch"].to_numpy(np.int64)
                    for tk, g in ev.groupby("ticker", sort=False)}
    lag = np.full(len(pairs), np.nan)
    tk_arr = pairs["ticker"].to_numpy()
    ts_arr = pairs["sw_ts"].to_numpy(np.int64)
    for i in range(len(pairs)):
        arr = ev_by_ticker.get(tk_arr[i])
        if arr is None or len(arr) == 0:
            continue
        j = int(np.searchsorted(arr, ts_arr[i], side="right"))
        if j < len(arr):
            lag[i] = (float(arr[j]) - float(ts_arr[i])) / 60.0
    arr = np.asarray(lag, float)
    fin = arr[np.isfinite(arr)]
    return dict(n_pairs=int(len(arr)), n_recen=int(len(fin)),
                share_recen_within_180m=float(np.mean(fin <= 180.0)) if len(fin) else None,
                median_lag_min=float(np.median(fin)) if len(fin) else None,
                p25_lag_min=float(np.percentile(fin, 25)) if len(fin) else None,
                p75_lag_min=float(np.percentile(fin, 75)) if len(fin) else None,
                n_sweeps=int(len(sw)),
                note="share of adjacent rungs that revise (>=1c) within 180 min of a "
                     "3c+ sweep on the paired rung; snapshot cadence ~30 min, so a "
                     "2-15 min lag is structurally unresolvable and is disclosed.")


# ---------------------------------------------------------------------------
# DNP exclusion (ET slate_date from box JSON `date` fields)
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
# Adjacent-rung staleness detector (monotone PMF anchored on the swept rung)
# ---------------------------------------------------------------------------
def build_ladder_index(df):
    """ladder_id -> (start, end) positional slices over a ladder_id-sorted frame."""
    lids = df["ladder_id"].to_numpy()
    starts = np.flatnonzero(np.r_[True, lids[1:] != lids[:-1]])
    ends = np.r_[starts[1:], len(lids)]
    return dict(zip(lids[starts].tolist(), zip(starts.tolist(), ends.tolist())))


def detect_flags(df, trig_label, triggers, thr, band=BAND, require_pre_stale=True,
                 pre_tol=0.02):
    """triggers: boolean mask over df rows (one row per rung of a ladder-snapshot).

    For each triggered rung k (the 'shocked' rung) we refit a strictly monotone PMF
    on the PRE-shock ladder (snapshot s-1), anchor its location so that
    SF(line_k) = q_k(new), and compute the implied post-shock fair on rungs
    k-2..k+2. Adjacent rungs whose resting ask still tracks the pre-shock fair
    (<= pre_tol) but lags the post-shock implied fair by >= thr are flagged.
    """
    idx = build_ladder_index(df)
    lid_pos = {lid: i for i, lid in enumerate(df["ladder_id"].unique())}
    fit_cache = {}

    def get_fit(lid):
        if lid in fit_cache:
            return fit_cache[lid]
        if lid not in idx:
            fit_cache[lid] = None
            return None
        s, e = idx[lid]
        f = ladder_fit(df.iloc[s:e])
        fit_cache[lid] = f
        return f

    trig_rows = df[np.asarray(triggers, bool) & (df["n_rungs"].to_numpy() >= 3)]
    out = []
    n_skip = 0
    for r in trig_rows.itertuples(index=False):
        prev_lid = r.prev_lid
        if not isinstance(prev_lid, str) or prev_lid not in idx:
            n_skip += 1
            continue
        pre = get_fit(prev_lid)
        if pre is None:
            n_skip += 1
            continue
        mu1 = anchor_mu(pre["fam"], r.line, r.q, pre["shape"])
        if mu1 is None or not np.isfinite(mu1):
            n_skip += 1
            continue
        s, e = idx[r.ladder_id]
        cur = df.iloc[s:e]
        for a in cur.itertuples(index=False):
            dist = int(a.rung - r.rung)
            if dist == 0 or abs(dist) > 2:
                continue
            p_post = pmf_sf(pre["fam"], a.line, mu1, pre["shape"])
            p_pre = pmf_sf(pre["fam"], a.line, pre["mu"], pre["shape"])
            if not (np.isfinite(p_post) and np.isfinite(p_pre)):
                continue
            out.append(dict(
                trigger=trig_label, series=r.series, sport=r.sport, gid=r.game_key, sd=r.sd,
                sw_ticker=r.ticker, adj_ticker=a.ticker, sw_line=float(r.line),
                adj_line=float(a.line), dist=dist, rung=int(r.rung), n_rungs=int(r.n_rungs),
                sw_ts=int(r.snap_epoch), adj_ts=int(a.snap_epoch),
                sw_mtt=float(r.mtt), adj_mtt=float(a.mtt),
                ya=float(a.ya), na=float(a.na), yb=float(a.yb), nb=float(a.nb),
                adj_q=float(a.q), sw_q=float(r.q), adj_dq=float(a.dq) if np.isfinite(a.dq) else np.nan,
                sw_dq=float(r.dq) if np.isfinite(r.dq) else np.nan,
                p_pre=float(p_pre), p_post=float(p_post),
                hw_ladder=float(a.hw_ladder) if np.isfinite(a.hw_ladder) else np.nan,
                hw_topdec=bool(a.hw_topdec), player=a.player,
                adj_swept=bool(a.sweep) if np.isfinite(a.sweep) else False,
                thr=float(thr)))
    log(f"detect[{trig_label} thr={thr}] triggered={len(trig_rows)} -> adjacent pairs="
        f"{len(out)} skipped={n_skip}")
    F = pd.DataFrame(out)
    if len(F) == 0:
        return F
    # side-level flags
    rows = []
    for side in ("yes", "no"):
        ask = F["ya"].to_numpy(float) if side == "yes" else F["na"].to_numpy(float)
        p_post = F["p_post"].to_numpy(float) if side == "yes" else 1.0 - F["p_post"].to_numpy(float)
        p_pre = F["p_pre"].to_numpy(float) if side == "yes" else 1.0 - F["p_pre"].to_numpy(float)
        mid = F["adj_q"].to_numpy(float) if side == "yes" else 1.0 - F["adj_q"].to_numpy(float)
        cheap = ask <= p_post - thr
        inband = (ask >= band[0]) & (ask <= band[1])
        pre_stale = np.abs(ask - p_pre) <= pre_tol
        no_own_sweep = ~F["adj_swept"].to_numpy(bool)
        z = F.copy()
        z["side"] = side
        z["price"] = ask
        z["mid_side"] = mid
        z["p_post_side"] = p_post
        z["p_pre_side"] = p_pre
        z["gap"] = p_post - ask
        z["cheap"] = cheap
        z["inband"] = inband
        z["pre_stale"] = pre_stale
        z["no_own_sweep"] = no_own_sweep
        z["flag_strict"] = cheap & inband & pre_stale & no_own_sweep
        z["flag_relax"] = cheap & inband & no_own_sweep
        z["flag_band_only"] = cheap & inband
        rows.append(z)
    F = pd.concat(rows, ignore_index=True)
    return F


# ---------------------------------------------------------------------------
# Latency resolution + taker ROI arms with BOTH baselines
# ---------------------------------------------------------------------------
def build_ticker_snap_index(df):
    d = df.sort_values(["ticker", "snap_epoch"], kind="mergesort")
    tks = d["ticker"].to_numpy()
    starts = np.flatnonzero(np.r_[True, tks[1:] != tks[:-1]])
    ends = np.r_[starts[1:], len(tks)]
    return d.reset_index(drop=True), dict(zip(tks[starts].tolist(), zip(starts.tolist(), ends.tolist())))


def resolve_latency(flags, panel, lat_s, still_stale=False):
    """Fill price for each flagged trade at the first snapshot >= detection ts + lat_s.

    Loops over distinct flagged tickers (not rows) so the cost is O(#tickers log n).
    """
    d, tidx = build_ticker_snap_index(panel)
    ts_all = d["snap_epoch"].to_numpy()
    ya_all = d["ya"].to_numpy(float)
    na_all = d["na"].to_numpy(float)
    yb_all = d["yb"].to_numpy(float)
    nb_all = d["nb"].to_numpy(float)
    sp_all = np.minimum(ya_all - yb_all, na_all - nb_all)
    q_all = d["q"].to_numpy(float)
    out = flags.copy()
    n = len(out)
    fill_ts = np.full(n, np.nan)
    fill_price = np.full(n, np.nan)
    fill_mid = np.full(n, np.nan)
    fill_sp = np.full(n, np.nan)
    ok = np.zeros(n, dtype=bool)
    real_lat = np.full(n, np.nan)
    side = out["side"].to_numpy()
    tk_col = out["adj_ticker"].to_numpy()
    sw_ts = out["sw_ts"].to_numpy(np.int64)
    p_post = out["p_post_side"].to_numpy(float)
    thr = out["thr"].to_numpy(float)
    for tk in pd.unique(tk_col):
        rows = np.flatnonzero(tk_col == tk)
        if tk not in tidx:
            continue
        s, e = tidx[tk]
        sub_ts = ts_all[s:e]
        tgt = sw_ts[rows] + int(lat_s)
        pos = np.searchsorted(sub_ts, tgt, side="left")
        valid = pos < (e - s)
        j = np.where(valid, s + pos, -1)
        jc = np.clip(j, 0, None)
        good = valid.copy()
        price = np.where(side[rows] == "yes", ya_all[jc], na_all[jc])
        mid = np.where(side[rows] == "yes", q_all[jc], 1.0 - q_all[jc])
        spv = sp_all[jc]
        price = np.where(valid, price, np.nan)
        mid = np.where(valid, mid, np.nan)
        spv = np.where(valid, spv, np.nan)
        good &= np.isfinite(price) & (price > 0) & (price < 1) & (spv <= SPREAD_MAX + 1e-9)
        if still_stale:
            good &= price <= p_post[rows] - thr[rows]
        ok[rows] = good
        fill_ts[rows] = np.where(valid, ts_all[jc], np.nan)
        fill_price[rows] = price
        fill_mid[rows] = mid
        fill_sp[rows] = spv
        real_lat[rows] = np.where(valid, (ts_all[np.clip(j, 0, None)] - sw_ts[rows]) / 60.0, np.nan)
    out["fill_ok"] = ok
    out["fill_ts"] = fill_ts
    out["fill_price"] = fill_price
    out["fill_mid"] = fill_mid
    out["fill_spread"] = fill_sp
    out["realized_lat_min"] = real_lat
    return out


def add_taker_arm(trades, label, family, sport, series, part="F3"):
    if trades is None or len(trades) < MIN_CELL_N:
        return []
    out = []
    price = trades["fill_price"].to_numpy(float)
    won = trades["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    # baselines on the SAME rows
    midp = trades["fill_mid"].to_numpy(float)
    fee_m = kalshi_fee(midp, TAKER)
    profit_m = np.where(won, 1.0 - midp, -midp) - fee_m
    cost_m = midp + fee_m
    closep = trades["close_price"].to_numpy(float)
    fee_c = kalshi_fee(closep, TAKER)
    profit_c = np.where(won, 1.0 - closep, -closep) - fee_c
    cost_c = closep + fee_c
    roi = float(profit.sum() / cost.sum())
    roi_m = float(profit_m.sum() / cost_m.sum())
    roi_c = float(profit_c.sum() / cost_c.sum())
    for cl_name in ("gid", "sd"):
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
                   roi=roi, roi_mid=roi_m, roi_close=roi_c, ci=br["ci"],
                   p_value=br["p_two"], p_pos=br["p_pos"], n_clusters=br["n_clusters"],
                   profit_sum=float(profit.sum()), cost_sum=float(cost.sum()),
                   realized_lat_min=float(np.median(trades["realized_lat_min"]))
                   if "realized_lat_min" in trades else None,
                   status="ok")
        TESTS.append(rec); out.append(rec)
        # paired ROI differences vs BOTH baselines
        for bname, pm, cm in (("mid", profit_m, cost_m), ("close", profit_c, cost_c)):
            bd = boot_paired_ratio_diff(profit, cost, pm, cm, clv, seed=next_seed())
            recd = dict(id=f"ROI_D|{part}|{sport}|{series}|{label}|vs_{bname}|{cl_name}",
                        part=part, kind="roi_diff", family=family, sport=sport, series=series,
                        arm=label, fold="F3", liquidity="taker", cluster=cl_name,
                        baseline=bname, n=int(len(trades)),
                        n_games=int(trades["gid"].nunique()),
                        n_dates=int(trades["sd"].nunique()),
                        delta=float(roi - (roi_m if bname == "mid" else roi_c)),
                        ci=bd["ci"], p_value=bd["p_two"], n_clusters=bd["n_clusters"],
                        status="ok")
            TESTS.append(recd); out.append(recd)
    return out


def make_trades(F, flag_col, lat_s, panel, res_map, close_map, still_stale=False,
                dnp_nba=None, dnp_nhl=None):
    z = F[F[flag_col]].copy()
    if len(z) == 0:
        return None
    z = resolve_latency(z, panel, lat_s, still_stale=still_stale)
    z = z[z["fill_ok"]].copy()
    if len(z) == 0:
        return None
    z["result"] = z["adj_ticker"].map(res_map)
    z = z[z["result"].notna()].copy()
    if len(z) == 0:
        return None
    # DNP exclusion for props
    if dnp_nba is not None:
        keep = np.ones(len(z), dtype=bool)
        for i, r in enumerate(z.itertuples(index=False)):
            if r.series in PROP_SET:
                if r.sport == "NBA":
                    keep[i] = (str(r.sd), norm_name(r.player)) in dnp_nba
                elif r.sport == "NHL":
                    keep[i] = (str(r.sd), name_key(r.player)) in dnp_nhl
        z = z[keep]
    if len(z) < MIN_CELL_N:
        return None
    z["won"] = np.where(z["side"].to_numpy() == "yes",
                        z["result"].to_numpy() == "yes",
                        z["result"].to_numpy() == "no")
    z["gid"] = z["gid"].astype(str)
    z["sd"] = z["sd"].astype(str)
    z["close_price"] = z["adj_ticker"].map(close_map)
    z = z[z["close_price"].notna() & (z["close_price"] > 0) & (z["close_price"] < 1)].copy()
    if len(z) < MIN_CELL_N:
        return None
    return z.reset_index(drop=True)


# ---------------------------------------------------------------------------
# F3 scoring: model vs Kalshi mid AND B1_market_close
# ---------------------------------------------------------------------------
def latest_snapshot(df, lo_mtt, hi_mtt):
    m = (df["mtt"] >= lo_mtt) & (df["mtt"] <= hi_mtt)
    s = df[m].sort_values(["ticker", "snap_epoch"], kind="mergesort").groupby(
        "ticker", sort=False).tail(1)
    return s.copy()


def add_score_tests(df, label, sport, series, family_prefix, p_col, baselines):
    """baselines: list of (name, column) probability columns on the same rows."""
    df = df[df["n_rungs"] >= 3].copy()
    if len(df) < MIN_CELL_N:
        return []
    y = (df["result"] == "yes").astype(float).to_numpy()
    p_m = np.clip(df[p_col].to_numpy(float), 1e-6, 1 - 1e-6)
    out = []
    masks = [("all", np.ones(len(df), bool)),
             ("band35_70", (p_m >= BAND[0]) & (p_m <= BAND[1])),
             ("interior", (~df["is_main"].to_numpy(bool)) if "is_main" in df else np.ones(len(df), bool))]
    for bname, bcol in baselines:
        p_b_all = df[bcol].to_numpy(float)
        for metric in ("brier", "logloss"):
            for band, bmask in masks:
                if bmask.sum() < MIN_CELL_N:
                    continue
                p_b = np.clip(p_b_all[bmask], 1e-6, 1 - 1e-6)
                yb = y[bmask]
                pm = p_m[bmask]
                if metric == "brier":
                    lm = (pm - yb) ** 2
                    lb = (p_b - yb) ** 2
                else:
                    lm = -(yb * np.log(pm) + (1 - yb) * np.log(1 - pm))
                    lb = -(yb * np.log(p_b) + (1 - yb) * np.log(1 - p_b))
                delta = lm - lb
                for cl_name, clv in (("gid", df["gid"].astype(str).to_numpy()[bmask]),
                                     ("sd", df["sd"].astype(str).to_numpy()[bmask])):
                    if band != "all" and cl_name == "sd":
                        continue
                    bd = boot_delta(delta, clv, seed=next_seed())
                    rec = dict(id=f"F3SCORE|{label}|{metric}|{band}|{bname}|{cl_name}",
                               part="F3", kind="score", family=f"{family_prefix}_{metric}",
                               sport=sport, series=series, fold="F3", metric=metric,
                               band=band, baseline=bname, cluster=cl_name,
                               n=int(bmask.sum()),
                               n_games=int(df.loc[bmask, "gid"].nunique()),
                               n_dates=int(df.loc[bmask, "sd"].nunique()),
                               delta=float(np.mean(delta)), ci=bd["ci"],
                               p_value=bd["p_two"],
                               base_loss=float(np.mean(lb)), model_loss=float(np.mean(lm)),
                               status="ok")
                    TESTS.append(rec); out.append(rec)
    log(f"score[{label}] rows={len(df)} tests_added={len(out)}")
    return out


# ---------------------------------------------------------------------------
# F1/F2 odds_hist sharp-steam lag check (read-only ?mode=ro)
# ---------------------------------------------------------------------------
def hist_steam_lag():
    log("F1/F2 odds_hist.db sharp-steam lag check (read-only ?mode=ro) ...")
    s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
    q = """
        SELECT sport, event_id, commence_time, book, market, player, line,
               over_price, under_price, snapshot_ts
        FROM prop_lines
    """
    df = pd.read_sql_query(q, s)
    s.close()
    df["ts"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df["cm"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df = df[df["ts"].notna() & df["cm"].notna() & df["line"].notna()].copy()
    df["date"] = df["cm"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[~df["date"].str[5:10].isin(list(NOV_EXCL))].copy()
    df["season"] = np.where(df["date"].str[5:7].astype(int) >= 7,
                            df["date"].str[:4].astype(int).astype(str) + "-"
                            + (df["date"].str[:4].astype(int) + 1).astype(str).str[-2:],
                            (df["date"].str[:4].astype(int) - 1).astype(str) + "-"
                            + df["date"].str[:4].astype(int).astype(str).str[-2:])
    def am2imp(p):
        p = np.asarray(p, float)
        dec = np.where(p > 0, p / 100.0 + 1.0,
                       np.where(p < 0, 100.0 / np.where(p < 0, -p, np.nan) + 1.0, np.nan))
        return np.where(np.isfinite(dec) & (dec > 1.0), 1.0 / dec, np.nan)
    io = am2imp(df["over_price"].to_numpy(float))
    iu = am2imp(df["under_price"].to_numpy(float))
    ok = np.isfinite(io) & np.isfinite(iu) & (io > 0.01) & (io < 0.99) & (iu > 0.01) & (iu < 0.99)
    df = df.loc[ok].copy()
    io, iu = io[ok], iu[ok]
    df["q"] = io / (io + iu)
    keys = ["event_id", "market", "player", "line"]
    df = df.sort_values(keys + ["book", "ts"], kind="mergesort")
    g = df.groupby(keys + ["book"], sort=False)
    df["prev_q"] = g["q"].shift(1)
    df["prev_ts"] = g["ts"].shift(1)
    df["dq"] = df["q"] - df["prev_q"]
    df["dt_min"] = (df["ts"] - df["prev_ts"]).dt.total_seconds() / 60.0
    moves = df[(df["dq"].abs() >= 0.02) & (df["dt_min"].notna())].copy()
    # lead-lag: for each move, time until another book moves same direction on same line
    lags = []
    by_line = {k: v.sort_values("ts") for k, v in df.groupby(keys, sort=False)}
    for k, mv in moves.groupby(keys, sort=False):
        allr = by_line.get(k)
        if allr is None or len(allr) < 4:
            continue
        for r in mv.itertuples(index=False):
            others = allr[(allr["book"] != r.book) & (allr["ts"] >= r.ts)
                          & (allr["ts"] <= r.ts + pd.Timedelta(minutes=180))
                          & (allr["dq"].abs() >= 0.02)
                          & (np.sign(allr["dq"]) == np.sign(r.dq))]
            if len(others) == 0:
                lags.append(np.nan)
            else:
                lags.append(float((others["ts"].min() - r.ts).total_seconds() / 60.0))
    arr = np.asarray(lags, float)
    fin = arr[np.isfinite(arr)]
    out = dict(n_moves=int(len(moves)), n_paired=int(len(fin)),
               share_recenter_15m=float(np.mean(fin <= 15.0)) if len(fin) else None,
               share_recenter_30m=float(np.mean(fin <= 30.0)) if len(fin) else None,
               median_lag_min=float(np.median(fin)) if len(fin) else None,
               p25=float(np.percentile(fin, 25)) if len(fin) else None,
               p75=float(np.percentile(fin, 75)) if len(fin) else None)
    # OOS: fresh-book consensus (moved within 15 min) vs full consensus at the final round
    tests = []
    for fold, train_seasons, test_season in [("F1", ["2023-24"], "2024-25"),
                                             ("F2", ["2023-24", "2024-25"], "2025-26")]:
        # final round per (event, market, player, line)
        df["round_ts"] = df["ts"]
        fin_rows = df.sort_values(keys + ["ts"], kind="mergesort").groupby(
            keys, sort=False).tail(1).copy()
        # freshness: book's own previous snapshot within 15 min
        prev = df.sort_values(keys + ["book", "ts"], kind="mergesort")
        prev["own_prev_ts"] = prev.groupby(keys + ["book"], sort=False)["ts"].shift(1)
        last = prev.sort_values(keys + ["ts"], kind="mergesort").groupby(
            keys + ["book"], sort=False).tail(1)
        last["fresh"] = ((last["ts"] - last["own_prev_ts"]).dt.total_seconds() / 60.0 <= 15.0)
        agg = last.groupby(keys, sort=False).agg(
            q_full=("q", "mean"), n_books=("book", "nunique"),
            date=("date", "first"), season=("season", "first"),
            cm=("cm", "first"),
            sport=("sport", "first")).reset_index()
        fresh_agg = (last[last["fresh"]].groupby(keys, sort=False)["q"].mean()
                     .rename("q_fresh").reset_index())
        agg = agg.merge(fresh_agg, on=keys, how="left")
        agg["season_f"] = agg["season"]
        # outcomes from fs_nba_base / fs_nhl_dataset (real-vig prop OOS sample)
        te = agg[agg["season_f"] == test_season].copy()
        # attach outcomes
        try:
            nb = pd.read_parquet(HERE / "fs_nba_base.parquet",
                                 columns=["event_id", "player", "market", "actual"])
            nb = nb.drop_duplicates(["event_id", "player", "market"])
            nb["sport_h"] = "basketball_nba"
        except Exception:
            nb = None
        try:
            nh = pd.read_parquet(HERE / "fs_nhl_contracts_features.parquet",
                                 columns=["event_id", "player", "market", "actual"])
            nh = nh.drop_duplicates(["event_id", "player", "market"])
            nh["sport_h"] = "icehockey_nhl"
        except Exception:
            nh = None
        outs = [x for x in (nb, nh) if x is not None]
        if not outs:
            continue
        o = pd.concat(outs, ignore_index=True)
        te = te.merge(o, left_on=["event_id", "market", "player"],
                      right_on=["event_id", "market", "player"], how="inner")
        te = te[te["actual"].notna()].copy()
        if len(te) < MIN_CELL_N:
            tests.append(dict(id=f"HIST|{fold}|fresh_vs_full|n", part="HIST", kind="hist_lag",
                              fold=fold, n=int(len(te)), status="low_n"))
            continue
        te["y"] = (te["actual"] > te["line"]).astype(float)
        te["q_fresh"] = te["q_fresh"].fillna(te["q_full"])
        te["gid"] = te["event_id"].astype(str)
        te["sd"] = te["date"].astype(str)
        y = te["y"].to_numpy(float)
        pf = np.clip(te["q_fresh"].to_numpy(float), 1e-6, 1 - 1e-6)
        pb = np.clip(te["q_full"].to_numpy(float), 1e-6, 1 - 1e-6)
        for metric in ("brier", "logloss"):
            if metric == "brier":
                delta = (pf - y) ** 2 - (pb - y) ** 2
            else:
                delta = (-(y * np.log(pf) + (1 - y) * np.log(1 - pf))
                         - (-(y * np.log(pb) + (1 - y) * np.log(1 - pb))))
            for cl_name, clv in (("gid", te["gid"].to_numpy()), ("sd", te["sd"].to_numpy())):
                bd = boot_delta(delta, clv, seed=next_seed())
                rec = dict(id=f"HIST|{fold}|fresh_vs_full|{metric}|{cl_name}",
                           part="HIST", kind="score", family=f"hist_{metric}",
                           sport="NBA+NHL", series="ALL_PROPS", fold=fold, metric=metric,
                           band="fresh15", baseline="B1_market_close", cluster=cl_name,
                           n=int(len(te)), n_games=int(te["gid"].nunique()),
                           n_dates=int(te["sd"].nunique()),
                           delta=float(np.mean(delta)), ci=bd["ci"], p_value=bd["p_two"],
                           base_loss=float(np.mean((pb - y) ** 2 if metric == "brier"
                                                   else -(y * np.log(pb) + (1 - y) * np.log(1 - pb)))),
                           model_loss=float(np.mean((pf - y) ** 2 if metric == "brier"
                                                    else -(y * np.log(pf) + (1 - y) * np.log(1 - pf)))),
                           status="ok")
                TESTS.append(rec); tests.append(rec)
        tests.append(dict(id=f"HIST|{fold}|fresh_vs_full|n", part="HIST", kind="hist_lag",
                          fold=fold, n=int(len(te)), n_fresh=int(te["q_fresh"].notna().sum()),
                          status="ok"))
    out["oos_tests"] = tests
    log(f"hist steam-lag: moves={out['n_moves']} paired={out['n_paired']} "
        f"median_lag={out['median_lag_min']} share15={out['share_recenter_15m']}")
    return out


# ---------------------------------------------------------------------------
# Arm B: Hawkes + cross-rung-lag maker toxicity hazard filter
# ---------------------------------------------------------------------------
def run_maker_arm(panel, res_map):
    log("=== Arm B: maker toxicity filter (maker_fill_simulator on shadow_sim.parquet) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing")
    spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    sh["side"] = sh["side"].astype(str).str.lower()
    sh["entry_ts"] = sh["entry_ts"].astype(float)

    # leak-free as-of features from the quote panel (latest snapshot <= entry_ts)
    cols = ["ticker", "snap_epoch", "q", "hw_rung", "hw_ladder", "hw_topdec",
            "series", "sport", "game_key", "sd", "line", "mtt", "dq", "rev1c",
            "rung", "n_rungs", "ladder_id", "ladder_key"]
    feat = panel[[c for c in cols if c in panel.columns]].copy()
    feat = feat.drop_duplicates(["ticker", "snap_epoch"], keep="first")
    # (1) own ticker's last >=1c revision at/before each snapshot
    own = (feat.loc[feat["rev1c"], ["ticker", "snap_epoch"]]
           .drop_duplicates()
           .sort_values(["ticker", "snap_epoch"], kind="mergesort"))
    own["own_last_rev"] = own.groupby("ticker", sort=False)["snap_epoch"].cummax()
    own = own[["ticker", "snap_epoch", "own_last_rev"]]
    # (2) ladder (any rung) last >=1c revision at/before each snapshot
    lad = (feat.loc[feat["rev1c"], ["ladder_key", "series", "snap_epoch"]]
           .drop_duplicates()
           .sort_values(["ladder_key", "series", "snap_epoch"], kind="mergesort"))
    lad["lad_last_rev"] = lad.groupby(["ladder_key", "series"], sort=False)["snap_epoch"].cummax()
    lad = lad[["ladder_key", "series", "snap_epoch", "lad_last_rev"]]
    feat = feat.sort_values("snap_epoch", kind="mergesort").reset_index(drop=True)
    own = own.sort_values("snap_epoch", kind="mergesort").reset_index(drop=True)
    lad = lad.sort_values("snap_epoch", kind="mergesort").reset_index(drop=True)
    feat = pd.merge_asof(feat, own, on="snap_epoch", by="ticker", direction="backward")
    feat = pd.merge_asof(feat, lad, on="snap_epoch", by=["ladder_key", "series"],
                         direction="backward")
    feat["own_rev_age_s"] = feat["snap_epoch"] - feat["own_last_rev"]
    feat["lad_rev_age_s"] = feat["snap_epoch"] - feat["lad_last_rev"]
    feat["xlag_s"] = feat["lad_rev_age_s"] - feat["own_rev_age_s"]
    feat["adj_stale"] = ((feat["lad_rev_age_s"] > 600) & (feat["own_rev_age_s"] <= 600))
    if "hw_topdec" in feat.columns:
        feat["hw_topdec"] = feat["hw_topdec"].fillna(False).astype(float)
    else:
        feat["hw_topdec"] = 0.0
    feat["hw_rung"] = pd.to_numeric(feat.get("hw_rung"), errors="coerce")
    feat["hw_ladder"] = pd.to_numeric(feat.get("hw_ladder"), errors="coerce")

    left = sh.sort_values("entry_ts", kind="mergesort").reset_index(drop=True)
    left["entry_ts"] = left["entry_ts"].astype("float64")
    feat = feat.sort_values("snap_epoch", kind="mergesort").reset_index(drop=True)
    feat["snap_epoch"] = feat["snap_epoch"].astype("float64")
    # shadow_sim already carries series/sport: keep its copy to avoid _x/_y suffixes
    dup = [c for c in feat.columns if c in left.columns and c not in ("ticker", "snap_epoch")]
    if dup:
        feat = feat.drop(columns=dup)
    merged = pd.merge_asof(left, feat, left_on="entry_ts", right_on="snap_epoch",
                           by="ticker", direction="backward", allow_exact_matches=True)
    merged = merged[merged["snap_epoch"].notna()].copy()
    merged["mid_side"] = np.where(merged["side"] == "yes", merged["q"].astype(float),
                                  1.0 - merged["q"].astype(float))
    merged["inband"] = merged["mid_side"].between(BAND[0], BAND[1])
    log(f"maker as-of matched rows={len(merged):,}/{len(sh):,}")

    base_cols = ["spread", "minutes_to_tip"]
    hw_cols = ["hw_rung", "hw_ladder", "hw_topdec", "own_rev_age_s", "lad_rev_age_s",
               "xlag_s", "adj_stale", "rung", "n_rungs"]
    merged["adj_stale"] = merged["adj_stale"].fillna(False).astype(float)
    for c in hw_cols + base_cols:
        if c in merged.columns:
            merged[c] = pd.to_numeric(merged[c], errors="coerce")
    for c in ("hw_rung", "hw_ladder", "hw_topdec", "own_rev_age_s", "lad_rev_age_s",
              "xlag_s", "rung", "n_rungs"):
        if c in merged.columns:
            merged[c] = merged[c].fillna(0.0)
    # joint factorisation (single code space for train + test)
    merged["series_c"] = pd.factorize(merged["series"].astype(str))[0].astype(float)
    merged["side_c"] = pd.factorize(merged["side"].astype(str))[0].astype(float)

    dates = sorted(merged["slate_date"].astype(str).unique())
    if len(dates) < 4:
        return dict(error="too_few_shadow_dates", dates=dates)
    cut = dates[max(0, int(len(dates) * 0.6) - 1)]
    tr = merged[merged["slate_date"].astype(str) <= cut].copy()
    te = merged[merged["slate_date"].astype(str) > cut].copy()
    log(f"maker hazard split: train dates<={cut} n={len(tr)} | test dates>{cut} n={len(te)}")
    if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
        return dict(error="split_too_small", n_train=len(tr), n_test=len(te), dates=dates)

    feats_base = [c for c in base_cols if c in merged.columns]
    feats_hw = [c for c in (base_cols + hw_cols + ["series_c", "side_c"]) if c in merged.columns]
    ytr = tr["ask_crosses_bid_pretip"].to_numpy(int)

    def train_lgbm(X_tr, y_tr, X_te):
        import lightgbm as lgb
        model = lgb.LGBMClassifier(n_estimators=250, learning_rate=0.05, num_leaves=31,
                                   min_child_samples=30, subsample=0.9, colsample_bytree=0.9,
                                   random_state=SEED, verbosity=-1, n_jobs=1)
        model.fit(X_tr, y_tr)
        return (model.predict_proba(X_tr)[:, 1], model.predict_proba(X_te)[:, 1])

    def train_cb(X_tr, y_tr, X_te):
        from catboost import CatBoostClassifier
        model = CatBoostClassifier(iterations=300, learning_rate=0.05, depth=6,
                                   l2_leaf_reg=3.0, random_seed=SEED, verbose=False,
                                   allow_writing_files=False, thread_count=1)
        model.fit(X_tr, y_tr)
        return (model.predict_proba(X_tr)[:, 1], model.predict_proba(X_te)[:, 1])

    def encode(d, cols):
        out = d[cols].copy()
        for c in cols:
            out[c] = pd.to_numeric(out[c], errors="coerce")
        return out.fillna(0.0)

    preds = {}
    for name, cols, fn in (("LGBM_base", feats_base, train_lgbm),
                           ("LGBM_hw", feats_hw, train_lgbm),
                           ("CB_hw", feats_hw, train_cb)):
        if not cols:
            continue
        Xtr = encode(tr, cols)
        Xte = encode(te, cols)
        Xtr = Xtr.reindex(columns=cols, fill_value=0.0)
        Xte = Xte.reindex(columns=cols, fill_value=0.0)
        try:
            ptr_, pte_ = fn(Xtr.to_numpy(float), ytr, Xte.to_numpy(float))
            preds[name] = dict(train=np.asarray(ptr_, float), test=np.asarray(pte_, float))
        except Exception as e:
            log(f"  hazard model {name} failed: {e}")
    if not preds:
        return dict(error="no_hazard_models")

    def cell(d, fill_col="fill_bid", limit_col="L_bid"):
        return ms.cell_stats(d, limit_col, fill_col, B=B_BOOT, seed=next_seed(),
                             include_date=True)

    def as_draws(d, fill_col="fill_bid"):
        y = d["hit"].to_numpy(float)
        f = d[fill_col].to_numpy(bool).astype(float)
        gid = d["gid"].astype(str).to_numpy()
        codes, C = _factorize(gid)
        if C < 3 or f.sum() == 0:
            return None
        ysum = np.bincount(codes, weights=y, minlength=C)
        yf = np.bincount(codes, weights=y * f, minlength=C)
        n = np.bincount(codes, minlength=C).astype(float)
        nf = np.bincount(codes, weights=f, minlength=C)
        rng = np.random.default_rng(next_seed())
        idx = rng.integers(0, C, size=(B_BOOT, C))
        ys, yfs = ysum[idx].sum(1), yf[idx].sum(1)
        ns, nfs = n[idx].sum(1), nf[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            dws = np.where((nfs > 0) & (ns > 0), yfs / nfs - ys / ns, np.nan)
        return dws[np.isfinite(dws)]

    out_arms = []
    base_stats = cell(te)
    base_as_draws = as_draws(te)
    base_as = None if base_stats is None else base_stats["point"].get("adverse_vs_all")
    for mname, pp in preds.items():
        p = pp["test"]
        # suppression threshold is the TRAIN hazard quantile (leak-free); test rows
        # above it are suppressed. All three a priori fractions are reported.
        for frac in (0.10, 0.20, 0.30):
            thr = float(np.quantile(pp["train"], 1.0 - frac))
            keep = p <= thr
            if keep.sum() < MIN_CELL_N:
                continue
            sub = te[keep].copy()
            st = cell(sub)
            if st is None:
                continue
            pt = st["point"]
            as_arm = pt.get("adverse_vs_all")
            draws = as_draws(sub)
            rec_base = dict(id=f"MAKER|FILTER|{mname}|keep{int((1-frac)*100)}|bid|gid",
                            part="F3", kind="maker", family="f3_maker_filter",
                            sport="ALL", series="ALL", arm=f"{mname}_keep{int((1-frac)*100)}",
                            fold="F3", liquidity="maker", variant="bid",
                            n=int(pt.get("n", 0)), n_games=int(pt.get("n_games", 0) or 0),
                            n_dates=int(pt.get("n_dates", 0) or 0),
                            fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                            y_fill=pt.get("y_fill"), adverse_vs_all=as_arm,
                            adverse_vs_all_ci=(st.get("ci_gid") or {}).get("adverse_vs_all"),
                            roi_fill=pt.get("roi_fill_ceil"),
                            ci=(st.get("ci_gid") or {}).get("roi_fill_ceil"),
                            ci_date=(st.get("ci_date") or {}).get("roi_fill_ceil"),
                            p_value=(st.get("ci_gid") or {}).get("p_roi_fill_pos"),
                            status="ok")
            TESTS.append(rec_base)
            # |AS| reduction vs base (>=50%)
            if draws is not None and base_as_draws is not None and base_as:
                L = min(len(draws), len(base_as_draws))
                ad = np.abs(draws[:L]) - np.abs(base_as_draws[:L])
                lo, hi = float(np.percentile(ad, 2.5)), float(np.percentile(ad, 97.5))
                p_lo = (np.sum(ad <= 0) + 1) / (L + 1)
                p_hi = (np.sum(ad >= 0) + 1) / (L + 1)
                pd_ = float(min(1.0, 2 * min(p_lo, p_hi)))
                rec = dict(id=f"AS_RED|FILTER|{mname}|keep{int((1-frac)*100)}|bid|gid",
                           part="F3", kind="as_red", family="f3_maker_as",
                           sport="ALL", series="ALL", arm=f"{mname}_keep{int((1-frac)*100)}",
                           fold="F3", liquidity="maker", variant="bid", cluster="gid",
                           n=int(len(sub)), base_arm="TEST_BASE",
                           delta_abs_as=float(np.mean(ad)), ci=[lo, hi], p_value=pd_,
                           base_abs_as=float(abs(base_as)), status="ok")
                TESTS.append(rec)
            out_arms.append(dict(model=mname, keep_frac=round(1 - frac, 2), n=int(len(sub)),
                                 as_arm=as_arm, base_as=base_as, thr=thr,
                                 roi_fill=pt.get("roi_fill_ceil"),
                                 ci=(st.get("ci_gid") or {}).get("roi_fill_ceil"),
                                 q_pending=True))
        # baseline (no filter) on test
    base_rec = dict(id="MAKER|FILTER|BASE_TEST|bid|gid", part="F3", kind="maker",
                    family="f3_maker_filter", sport="ALL", series="ALL", arm="BASE_TEST",
                    fold="F3", liquidity="maker", variant="bid",
                    n=int(base_stats["point"].get("n", 0)) if base_stats else 0,
                    n_games=int(base_stats["point"].get("n_games", 0) or 0) if base_stats else 0,
                    n_dates=int(base_stats["point"].get("n_dates", 0) or 0) if base_stats else 0,
                    fill_rate=(base_stats or {}).get("point", {}).get("fill_rate"),
                    y_all=(base_stats or {}).get("point", {}).get("y_all"),
                    y_fill=(base_stats or {}).get("point", {}).get("y_fill"),
                    adverse_vs_all=base_as,
                    roi_fill=(base_stats or {}).get("point", {}).get("roi_fill_ceil"),
                    ci=((base_stats or {}).get("ci_gid") or {}).get("roi_fill_ceil"),
                    ci_date=((base_stats or {}).get("ci_date") or {}).get("roi_fill_ceil"),
                    status="ok")
    TESTS.append(base_rec)
    return dict(shadow_cache_rows=int(len(sh)), matched_rows=int(len(merged)),
                train_n=int(len(tr)), test_n=int(len(te)),
                split_cut=cut, models=list(preds.keys()), arms=out_arms,
                base_as=base_as, train_dates=dates,
                note="maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                     "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                     "maker fee 0.0175 ceil; hazard features are as-of latest snapshot <= entry_ts "
                     "(leak-free); LightGBM/CatBoost predict ask_crosses_bid_pretip.")


# ---------------------------------------------------------------------------
# Multiplicity + gates
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value"))
                  for t in TESTS], float)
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
                n_family_bh_0_05=int(sum(1 for t in TESTS
                                         if t.get("q_bh_family") is not None
                                         and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family BH stored")


def score_pass(t, baseline=None):
    if t.get("kind") != "score" or t.get("metric") not in ("brier", "logloss"):
        return False
    if baseline is not None and t.get("baseline") != baseline:
        return False
    ci = t.get("ci") or [None, None]
    return bool(t.get("delta") is not None and t["delta"] < 0 and ci[0] is not None
                and ci[1] is not None and ci[1] < 0 and t.get("q_bh") is not None
                and t["q_bh"] <= 0.05)


def compute_gates(f3_cov):
    # EDGE: taker ROI positive + beats BOTH baselines, or maker ROI positive + beats both
    taker_ok = []
    for t in TESTS:
        if t.get("kind") != "roi" or t.get("fold") != "F3":
            continue
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        if not (t.get("roi") is not None and t["roi"] > 0 and ci[0] is not None
                and ci[1] is not None and ci[0] > 0 and q is not None and q <= 0.05):
            continue
        # require BOTH paired baseline diffs to pass, within the same cluster
        by_cl = {}
        for d in TESTS:
            if (d.get("kind") == "roi_diff" and d.get("arm") == t.get("arm")
                    and d.get("series") == t.get("series")):
                by_cl.setdefault(d.get("cluster"), []).append(d)
        need = {"mid", "close"}
        ok_cl = False
        for cl, diffs in by_cl.items():
            if cl != t.get("cluster"):
                continue
            got = set()
            for d in diffs:
                dci = d.get("ci") or [None, None]
                if (d.get("delta") is not None and d["delta"] > 0 and dci[0] is not None
                        and dci[1] is not None and dci[0] > 0 and d.get("q_bh") is not None
                        and d["q_bh"] <= 0.05):
                    got.add(d.get("baseline"))
            if got >= need:
                ok_cl = True
        if ok_cl:
            taker_ok.append(t)
    maker_ok = []
    for t in TESTS:
        if t.get("kind") != "maker" or t.get("fold") != "F3":
            continue
        ci = t.get("ci") or [None, None]
        cid = t.get("ci_date") or [None, None]
        q = t.get("q_bh")
        if not (t.get("roi_fill") is not None and t["roi_fill"] > 0
                and ci[0] is not None and ci[0] > 0 and cid[0] is not None and cid[0] > 0
                and q is not None and q <= 0.05):
            continue
        maker_ok.append(t)
    cov_ok = bool(f3_cov.get("full_f3_coverage_gate"))
    # DEPLOYABLE FIX: beat BOTH baselines on brier/logloss (same arm/metric/band/cluster)
    fix_pairs = {}
    for t in TESTS:
        if t.get("kind") != "score" or t.get("part") != "F3":
            continue
        if t.get("baseline") not in ("B1_mid", "B1_market_close"):
            continue
        if not score_pass(t):
            continue
        key = (t.get("family"), t.get("metric"), t.get("band"), t.get("cluster"))
        fix_pairs.setdefault(key, set()).add(t.get("baseline"))
    fix_keys = [k for k, v in fix_pairs.items() if v >= {"B1_mid", "B1_market_close"}]
    # AS reduction >= 50% with CI<0 and q<=0.05
    as_ok = []
    for t in TESTS:
        if t.get("kind") != "as_red":
            continue
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        b = t.get("base_abs_as")
        if (t.get("delta_abs_as") is not None and ci[1] is not None and ci[1] < 0
                and q is not None and q <= 0.05 and b is not None and abs(b) > 0
                and t["delta_abs_as"] <= -0.5 * abs(b)):
            as_ok.append(t)
    hist_score = [t for t in TESTS if t.get("part") == "HIST" and score_pass(t)]
    EDGE = bool(cov_ok and (len(taker_ok) > 0 or len(maker_ok) > 0))
    DEPLOYABLE_FIX = bool(len(fix_keys) > 0 or len(as_ok) > 0)
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        f3_coverage_gate=cov_ok,
        f3_taker_roi_beats_both_pass=len(taker_ok) > 0, n_f3_taker_roi_pass=len(taker_ok),
        f3_maker_roi_pass=len(maker_ok) > 0, n_f3_maker_roi_pass=len(maker_ok),
        f3_score_beats_both_pass=len(fix_keys) > 0, n_f3_score_fix_keys=len(fix_keys),
        f3_as_reduction_pass=len(as_ok) > 0, n_f3_as_reduction=len(as_ok),
        f3_as_reduction_ge50pct=len(as_ok) > 0,
        hist_score_pass=len(hist_score) > 0, n_hist_score_pass=len(hist_score),
        taker_examples=[t["id"] for t in taker_ok[:8]],
        maker_examples=[t["id"] for t in maker_ok[:8]],
        fix_examples=[str(k) for k in fix_keys[:8]],
        as_examples=[t["id"] for t in as_ok[:8]],
        note="EDGE requires full F3 coverage AND (a real-ask taker arm with ROI>0 whose "
             "clustered 95% CI is >0 AND whose paired ROI difference vs BOTH B1_market_close "
             "and Kalshi mid has CI>0, all BH q<=0.05, or a fill-conditional maker ROI arm "
             "with gid- and ET-date-clustered CI>0 and BH q<=0.05). DEPLOYABLE FIX requires "
             "OOS Brier/logloss strictly beating BOTH B1_market_close and Kalshi mid "
             "(delta<0, CI<0, q<=0.05) OR >=50% fill-conditional maker |AS| reduction "
             "(CI<0, q<=0.05).")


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
    for path in (OUT_JSON, OUT_METRICS):
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name} and {OUT_METRICS.name}")
    g = result["gates"]
    cov = result["f3_coverage"]
    hw = result.get("hawkes", {})
    L = []
    L.append("# FBQ-665 CoS-091 (AP-2026-12-25-2015): Hawkes Quote-Revision Velocity "
             "& Intra-Kalshi Adjacent-Rung Ladder Lag -> 35-70c Hidden Locks & Maker Toxicity Filter")
    L.append("")
    L.append(f"- **Verdict:** `{result['verdict']}` | EDGE={g['EDGE']} | "
             f"DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_coverage_gate']}")
    L.append(f"- **Gates detail:** taker ROI beats BOTH baselines pass="
             f"{g['f3_taker_roi_beats_both_pass']} (n={g['n_f3_taker_roi_pass']}); "
             f"fill-conditional maker ROI pass={g['f3_maker_roi_pass']} "
             f"(n={g['n_f3_maker_roi_pass']}); score beats BOTH B1_market_close AND Kalshi mid "
             f"pass={g['f3_score_beats_both_pass']} (n={g['n_f3_score_fix_keys']}); "
             f"maker |AS| reduction >=50% pass={g['f3_as_reduction_pass']} "
             f"(n={g['n_f3_as_reduction']}); F1/F2 hist score pass={g['hist_score_pass']} "
             f"(n={g['n_hist_score_pass']}).")
    L.append(f"- **Multiplicity:** tests={result['multiplicity']['n_tests']} "
             f"(with p={result['multiplicity']['n_with_p']}); "
             f"BH<=0.05={result['multiplicity']['n_bh_0_05']}; "
             f"Holm<=0.05={result['multiplicity']['n_holm_0_05']}; "
             f"family BH<=0.05={result['multiplicity']['n_family_bh_0_05']}.")
    L.append(f"- **F3 coverage:** quote_time_log unique legs="
             f"{cov['quote_time_log']['unique_legs']:,}, ET dates="
             f"{cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}.."
             f"{cov['quote_time_log']['date_max']}); results rows="
             f"{cov['results_jsonl']['n_rows']:,}, settled dates="
             f"{cov['results_jsonl']['unique_settled_dates']}; ET slate_date from game_start_utc; "
             "Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fees; spread<=0.05; "
             "DNP excluded.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: Dec-2026 `quote_time_log/log/*.parquet` + `results.jsonl` "
             "(full 15+ ET `slate_date`), `data/odds_hist.db` (opened only with sqlite URI "
             "`file:...?mode=ro`), `fbq404_work/shadow_sim.parquet` via "
             "`maker_fill_simulator.py`. No DB writes, no live/API/secrets/bets/git push, "
             "zero `translated_main_fair` rows, no raw UTC `[:10]` date slicing.")
    L.append("- **Chronological expanding WF:** F1=`2023-24 -> 2024-25`, "
             "F2=`2023-24..2024-25 -> 2025-26` (odds_hist sharp-steam lag check + "
             "fresh-book-consensus OOS scoring), F3=Dec-2026 real Kalshi asks over "
             f"{cov['quote_time_log']['et_dates']} ET dates (zero gid overlap; Nov 28-29 excluded).")
    L.append("- **F3 ladder panel:** " + result["panel_summary"].get("note", ""))
    L.append("")
    L.append("## 2. Method")
    L.append("- **Hawkes quote-revision intensity engine (local NumPy/SciPy MLE):** a "
             "revision event is a >=1c change in a ticker's yes-mid between consecutive "
             "snapshots. Per series a pooled univariate linear Hawkes "
             "`lambda(t)=mu+sum alpha*exp(-beta*(t-t_i))` is fitted by exact MLE over "
             "per-ticker realizations (vectorised prefix-sum likelihood); "
             "`lambda_rung` is evaluated at every ticker-snapshot and the ladder intensity "
             "is the sum over rungs. Top-decile ladder intensity (>=90th pct among "
             "ladder-snapshots that carry a >=1c revision) is the velocity trigger.")
    L.append("- **Bivariate cross-rung Hawkes:** 7-parameter MLE "
             "(mu1,mu2,a11,a12,a21,a22,beta); group 0 = most-revised rung of the ladder, "
             "group 1 = all other rungs. `a12`/`a21` measure how a shock on one rung "
             "excites the adjacent rung and `1/beta` is the cross-rung lag scale.")
    L.append("- **Adjacent-rung staleness detector:** for every >=3c sweep on a "
             ">=3-rung ladder we refit a strictly monotone PMF (Normal for margins, NB2 "
             "for counts) on the PRE-shock ladder, anchor its location so "
             "`SF(line_swept)=q_swept_new`, and read the implied post-shock fair on rungs "
             "+-1..+-2. A resting ask is a Hidden Lock candidate when "
             "`ask <= p_post - thr` (primary thr=3c) while still inside the 35-70c band "
             "and still tracking the pre-shock fair (`|ask - p_pre| <= 2c`).")
    L.append("- **Taker arms:** fill at the first snapshot >= detection_ts + latency "
             "(latency in {0,30,60,120}s; 30/60/120s resolve to the NEXT snapshot "
             "because cadence is ~30 min -- realized latency is reported). Exact Kalshi "
             "ceil taker fee 0.07. Every ROI is evaluated on the SAME rows against "
             "`B1_Kalshi_mid` (mid at the signal snapshot) and `B1_market_close` "
             "(last snapshot with mtt>0 yes_ask).")
    L.append("- **F3 score tests:** Brier/logloss of the shock-anchored (falling back to "
             "full-ladder) monotone PMF vs BOTH baselines, gid- and ET-date-clustered "
             "bootstrap, bands `all` / `35-70c` / `interior`. Full-ladder rows are a "
             "self-inclusion shrinkage and are disclosed as such.")
    L.append("- **Arm B maker toxicity filter:** LightGBM/CatBoost hazard for "
             "`ask_crosses_bid_pretip` on `fbq404_work/shadow_sim.parquet` through "
             "`maker_fill_simulator.py` (`standardize_shadow_cache` + `cell_stats`, strict "
             "min ask <= L at bid and bid+1c, maker fee 0.0175 ceil). Features are as-of "
             "latest snapshot <= entry_ts (leak-free); suppression thresholds are TRAIN "
             "hazard quantiles at 10/20/30%. Scored on fill-conditional maker ROI and on "
             "|AS| = |y_fill - y_all| reduction.")
    L.append("- **F1/F2 sharp-steam lag check** on `data/odds_hist.db` (sqlite URI "
             "`file:...?mode=ro` only): how often another book re-centres within 15/30 min "
             "of a >=2c move, plus fresh-book-consensus (book moved <=15 min) vs full "
             "consensus OOS Brier/logloss against `B1_market_close`.")
    L.append("")
    # ---------------------------------------------------------------- 3
    ps = result.get("panel_summary") or {}
    qtl = cov["quote_time_log"]
    L.append("## 3. F3 Panel & Coverage")
    L.append(f"- quote_time_log: {qtl['n_files']} snapshots, {qtl['rows']:,} raw rows, "
             f"{qtl['unique_legs']:,} unique legs, {qtl['unique_games']:,} games, "
             f"{qtl['et_dates']} ET slate_dates ({qtl['date_min']}..{qtl['date_max']}).")
    L.append(f"- Ladder panel after filters: {ps.get('rows', 0):,} rows, "
             f"{ps.get('ladders', 0):,} ladder-snapshots, {ps.get('ladder_snapshots_ge3', 0):,} "
             f"with >=3 rungs, {ps.get('sweeps', 0):,} 3c+ sweeps in >=3-rung ladders, "
             f"median snapshot gap {ps.get('median_gap_min')} min.")
    L.append(f"- Settlement: {cov['results_jsonl']['n_rows']:,} results rows, "
             f"{cov['results_jsonl']['unique_settled_dates']} settled ET dates; NBA/NHL "
             "totals & spreads have ZERO settled rows and are therefore excluded from all "
             "ROI/scoring cells (kept only for detector yield).")
    L.append("")
    # ---------------------------------------------------------------- 4
    L.append("## 4. Hawkes Quote-Revision Velocity")
    fits = result.get("hawkes", {}).get("fits") or []
    if fits:
        L.append(md_table(
            ["series", "n_events", "branching", "mean decay (min)", "mu", "alpha", "beta"],
            [[f["series"], f["n_events"], f"{f['branching']:.2f}",
              f"{f['mean_decay_min']:.1f}", f"{f['mu']:.4f}", f"{f['alpha']:.4f}",
              f"{f['beta']:.4f}"] for f in fits]))
    else:
        L.append("- No series reached the minimum event count for a stable fit.")
    L.append("")
    L.append(f"- Top-decile ladder-intensity thresholds set for "
             f"{result.get('hawkes', {}).get('n_series_thresholded', 0)} series; "
             f"{result.get('hawkes', {}).get('topdec_ladder_snapshots', 0):,} "
             "ladder-snapshots are in the top decile.")
    cross = result.get("crossrun") or {}
    if cross:
        L.append("")
        L.append("**Cross-rung (bivariate) Hawkes:**")
        L.append(md_table(
            ["series", "n_events", "a12 (other->primary)", "a21 (primary->other)",
             "cross lag (min)", "branching cross"],
            [[k, v["n_events"], f"{v['a12']:.4f}", f"{v['a21']:.4f}",
              f"{v['cross_lag_min']:.1f}", f"{v['cross_branching']:.2f}"]
             for k, v in cross.items()]))
    else:
        L.append("- Cross-rung fit skipped (insufficient multi-rung realizations).")
    L.append("")
    # ---------------------------------------------------------------- 5
    lg = result.get("empirical_lag") or {}
    L.append("## 5. Empirical Adjacent-Rung Lag")
    L.append(f"- Sweeps evaluated: {lg.get('n_sweeps', 0):,}; adjacent-rung pairs: "
             f"{lg.get('n_pairs', 0):,}; pairs that re-centre (>=1c) at all: "
             f"{lg.get('n_recen', 0):,} ({100.0 * (lg.get('n_recen') or 0) / max(lg.get('n_pairs') or 1, 1):.1f}%).")
    L.append(f"- Of re-centred pairs: median lag={lg.get('median_lag_min')} min, "
             f"p25={lg.get('p25_lag_min')} min, p75={lg.get('p75_lag_min')} min, "
             f"share within 180 min={lg.get('share_recen_within_180m')}.")
    L.append(f"- {lg.get('note', '')}")
    L.append("")
    # ---------------------------------------------------------------- 6
    det = result.get("detector") or {}
    L.append("## 6. Detector Yield (35-70c Hidden Lock candidates)")
    if det.get("rows"):
        L.append(md_table(["trigger", "thr", "side rows", "strict flags", "relax flags",
                           "band-only flags"],
                          det["rows"]))
    L.append(f"- {det.get('note', '')}")
    L.append("")
    # ---------------------------------------------------------------- 7
    L.append("## 7. F3 Taker ROI vs BOTH Baselines")
    roi_rows = sorted([t for t in TESTS if t.get("kind") == "roi" and t.get("part") == "F3"],
                      key=lambda t: (t.get("q_bh") is None, t.get("q_bh") or 1.0))
    if roi_rows:
        L.append(md_table(
            ["id", "n", "ROI", "ROI vs mid", "ROI vs close", "95% CI", "q(BH)"],
            [[t["id"], t.get("n"), f"{t.get('roi'):.4f}" if t.get("roi") is not None else None,
              f"{t.get('roi_mid'):.4f}" if t.get("roi_mid") is not None else None,
              f"{t.get('roi_close'):.4f}" if t.get("roi_close") is not None else None,
              fmt_ci(t.get("ci")), t.get("q_bh")] for t in roi_rows[:30]]))
    else:
        L.append("- No arm reached MIN_CELL_N=15 settled, DNP-clean trades.")
    L.append("")
    L.append("**Paired ROI differences (same rows):**")
    dif_rows = sorted([t for t in TESTS if t.get("kind") == "roi_diff"],
                      key=lambda t: (t.get("q_bh") is None, t.get("q_bh") or 1.0))
    if dif_rows:
        L.append(md_table(["id", "delta", "95% CI", "q(BH)"],
                          [[t["id"], f"{t.get('delta'):.4f}", fmt_ci(t.get("ci")),
                            t.get("q_bh")] for t in dif_rows[:30]]))
    else:
        L.append("- none")
    L.append("")
    # ---------------------------------------------------------------- 8
    L.append("## 8. F3 Score: model vs B1_market_close AND Kalshi mid")
    sc_rows = sorted([t for t in TESTS if t.get("kind") == "score" and t.get("part") == "F3"],
                     key=lambda t: (t.get("q_bh") is None, t.get("q_bh") or 1.0))
    if sc_rows:
        L.append(md_table(["id", "n", "base loss", "model loss", "delta", "95% CI", "q(BH)"],
                          [[t["id"], t.get("n"),
                            f"{t.get('base_loss'):.4f}", f"{t.get('model_loss'):.4f}",
                            f"{t.get('delta'):.4f}", fmt_ci(t.get("ci")), t.get("q_bh")]
                           for t in sc_rows[:40]]))
    else:
        L.append("- no score tests")
    L.append("")
    # ---------------------------------------------------------------- 9
    L.append("## 9. Arm B -- Maker Toxicity Filter (fill-conditional)")
    mk = result.get("maker") or {}
    if mk.get("error"):
        L.append(f"- maker arm not run: {mk['error']}")
    else:
        L.append(f"- shadow rows={mk.get('shadow_cache_rows'):,}, as-of matched="
                 f"{mk.get('matched_rows'):,}, train n={mk.get('train_n'):,} "
                 f"(dates<= {mk.get('split_cut')}), test n={mk.get('test_n'):,}, "
                 f"models={mk.get('models')}, base |AS|={mk.get('base_as')}.")
        mk_rows = sorted([t for t in TESTS if t.get("kind") == "maker"],
                         key=lambda t: str(t.get("id")))
        if mk_rows:
            L.append("")
            L.append(md_table(["arm", "n", "fill rate", "y_all", "y_fill", "|AS|",
                               "ROI_fill", "95% CI", "q(BH)"],
                              [[t.get("arm"), t.get("n"),
                                f"{t.get('fill_rate'):.3f}" if t.get("fill_rate") is not None else None,
                                f"{t.get('y_all'):.3f}" if t.get("y_all") is not None else None,
                                f"{t.get('y_fill'):.3f}" if t.get("y_fill") is not None else None,
                                f"{t.get('adverse_vs_all'):.3f}" if t.get("adverse_vs_all") is not None else None,
                                f"{t.get('roi_fill'):.4f}" if t.get("roi_fill") is not None else None,
                                fmt_ci(t.get("ci")), t.get("q_bh")] for t in mk_rows[:30]]))
        as_rows = sorted([t for t in TESTS if t.get("kind") == "as_red"],
                         key=lambda t: (t.get("q_bh") is None, t.get("q_bh") or 1.0))
        if as_rows:
            L.append("")
            L.append("**|AS| reduction vs unfiltered test base (target >=50%):**")
            L.append(md_table(["arm", "delta |AS|", "95% CI", "base |AS|", "q(BH)"],
                              [[t.get("arm"), f"{t.get('delta_abs_as'):.4f}",
                                fmt_ci(t.get("ci")),
                                f"{t.get('base_abs_as'):.4f}" if t.get("base_abs_as") is not None else None,
                                t.get("q_bh")] for t in as_rows[:20]]))
    L.append("")
    # ---------------------------------------------------------------- 10
    L.append("## 10. F1/F2 Sharp-Steam Lag (odds_hist.db, read-only)")
    hs = result.get("hist") or {}
    if hs.get("error"):
        L.append(f"- not run: {hs['error']}")
    else:
        L.append(f"- >=2c moves={hs.get('n_moves', 0):,}, paired same-direction "
                 f"re-centres={hs.get('n_paired', 0):,}; median lag="
                 f"{hs.get('median_lag_min')} min, share<=15 min="
                 f"{hs.get('share_recenter_15m')}, share<=30 min="
                 f"{hs.get('share_recenter_30m')}.")
        ht = [t for t in TESTS if t.get("part") == "HIST" and t.get("kind") == "score"]
        if ht:
            L.append(md_table(["id", "n", "delta", "95% CI", "q(BH)"],
                              [[t["id"], t.get("n"), f"{t.get('delta'):.4f}",
                                fmt_ci(t.get("ci")), t.get("q_bh")] for t in ht[:16]]))
    L.append("")
    # ---------------------------------------------------------------- 11
    L.append("## 11. Multiplicity & Gates")
    m = result["multiplicity"]
    L.append(f"- Formal tests={m['n_tests']} (with p={m['n_with_p']}); BH<=0.05="
             f"{m['n_bh_0_05']}; Holm<=0.05={m['n_holm_0_05']}; family BH<=0.05="
             f"{m['n_family_bh_0_05']} ({m['method']}).")
    L.append(f"- F3 coverage gate={g['f3_coverage_gate']}; taker ROI beats BOTH="
             f"{g['f3_taker_roi_beats_both_pass']} (n={g['n_f3_taker_roi_pass']}); "
             f"maker ROI={g['f3_maker_roi_pass']} (n={g['n_f3_maker_roi_pass']}); "
             f"score beats BOTH={g['f3_score_beats_both_pass']} (n={g['n_f3_score_fix_keys']}); "
             f"|AS| reduction >=50%={g['f3_as_reduction_pass']} (n={g['n_f3_as_reduction']}); "
             f"F1/F2 hist score={g['hist_score_pass']} (n={g['n_hist_score_pass']}).")
    L.append(f"- {g['note']}")
    L.append("")
    # ---------------------------------------------------------------- 12
    L.append("## 12. Verdict & Disclosures")
    L.append(f"**Verdict: `{result['verdict']}`**")
    L.append("")
    L.append("**Disclosures / limitations (mandatory):**")
    for d in result.get("disclosures", []):
        L.append(f"- {d}")
    L.append("")
    L.append(f"- Runtime {result.get('runtime_s')} s; seed={SEED}; B={B_BOOT}; "
             "all inputs read-only (parquet / `?mode=ro` sqlite); no DB writes, no live "
             "wiring, no orders/APIs/secrets/bets, no git push.")
    L.append(f"- Report: `{OUT_MD.name}` | metrics: `{OUT_METRICS.name}` | "
             f"raw: `{OUT_JSON.name}`.")
    text = "\n".join(L) + "\n"
    OUT_MD.write_text(text, encoding="utf-8")
    log(f"wrote {OUT_MD.name} ({len(L)} lines)")
    append_master(result)


def append_master(result):
    """Guarded 5-line append to the git-tracked MASTER_FINDINGS.md."""
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(MASTER)],
                           cwd=str(ROOT), capture_output=True, text=True)
        tracked = (r.returncode == 0)
    except Exception:
        tracked = False
    if not tracked:
        log("MASTER_FINDINGS.md not git-tracked -> skip append")
        return
    if os.environ.get("FBQ665_NO_MASTER") == "1":
        log("FBQ665_NO_MASTER=1 -> skip append")
        return
    g = result["gates"]
    cov = result["f3_coverage"]["quote_time_log"]
    m = result["multiplicity"]
    lines = [
        f"### {STUDY} CoS-091 (AP-2026-12-25-2015) -- `{result['verdict']}`",
        f"- Hawkes quote-revision velocity + intra-Kalshi adjacent-rung ladder lag "
        f"(35-70c Hidden Lock taker snipes + maker toxicity filter); F3 Dec-2026 "
        f"quote_time_log legs={cov['unique_legs']:,} across {cov['et_dates']} ET slate_dates "
        f"({cov['date_min']}..{cov['date_max']}).",
        f"- Gates: EDGE={g['EDGE']} DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} coverage="
        f"{g['f3_coverage_gate']} taker_beats_both={g['f3_taker_roi_beats_both_pass']} "
        f"maker_roi={g['f3_maker_roi_pass']} score_beats_both={g['f3_score_beats_both_pass']} "
        f"as_red_ge50={g['f3_as_reduction_pass']} hist={g['hist_score_pass']}.",
        f"- Multiplicity: tests={m['n_tests']} with_p={m['n_with_p']} BH<=0.05="
        f"{m['n_bh_0_05']} Holm<=0.05={m['n_holm_0_05']} familyBH<=0.05="
        f"{m['n_family_bh_0_05']}; report `{OUT_MD.name}`.",
        f"- Disclosures: ~30 min snapshot cadence (2-15 min lag unresolvable); "
        f"{(result.get('empirical_lag') or {}).get('share_recen_within_180m')} of adjacent "
        "rungs re-centre within 180 min; NBA/NHL totals+spreads unsettled -> excluded from "
        "ROI; model p uses full-ladder fit when no sweep (self-inclusion shrinkage).",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log(f"appended 5 lines to {MASTER.name}")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def build_score_frame(dlad, res_map, close_map):
    """One settled row per ticker at its signal snapshot (mtt 5..240)."""
    sig = latest_snapshot(dlad, 5.0, 240.0)
    sig = sig[sig["ticker"].isin(res_map)].copy()
    if len(sig) == 0:
        return sig
    sig["result"] = sig["ticker"].map(res_map)
    sig["gid"] = sig["game_key"].astype(str)
    sig["sd"] = sig["sd"].astype(str)
    sig["p_mid"] = sig["q"].astype(float)
    sig["p_close"] = sig["ticker"].map(close_map)
    if "main_rank" in sig.columns:
        sig["is_main"] = pd.to_numeric(sig["main_rank"], errors="coerce").fillna(0) == 1
    else:
        sig["is_main"] = False
    sig = sig[sig["p_close"].notna()].copy()
    sig["p_close"] = sig["p_close"].astype(float)
    sig["p_model"] = model_probs_for(dlad, sig)
    sig = sig[sig["p_model"].notna()].copy()
    log(f"score frame rows={len(sig):,} tickers={sig['ticker'].nunique():,}")
    return sig


def model_probs_for(dlad, sig):
    """P(YES) per signal row: shock-anchored PMF if that ladder swept at the
    signal snapshot, else the full-ladder fit (self-inclusion shrinkage)."""
    idx = build_ladder_index(dlad)
    fit_cache = {}

    def get_fit(lid):
        if lid in fit_cache:
            return fit_cache[lid]
        if not isinstance(lid, str) or lid not in idx:
            fit_cache[lid] = None
            return None
        a, b = idx[lid]
        f = ladder_fit(dlad.iloc[a:b])
        fit_cache[lid] = f
        return f

    sw = dlad.loc[dlad["sweep"], ["ladder_id", "line", "q", "dq"]].copy()
    if len(sw):
        sw["absdq"] = sw["dq"].abs()
        sw = sw.sort_values("absdq", ascending=False, kind="mergesort")
        sw_first = sw.drop_duplicates("ladder_id", keep="first").set_index("ladder_id")
    else:
        sw_first = sw.set_index("ladder_id")
    out = np.full(len(sig), np.nan)
    lids = sig["ladder_id"].to_numpy()
    lines = sig["line"].to_numpy(float)
    for i in range(len(sig)):
        lid = lids[i]
        pre = None
        if lid in sw_first.index:
            pre = get_fit(getattr(sig.iloc[i], "prev_lid", None))
        if pre is not None:
            row = sw_first.loc[lid]
            mu1 = anchor_mu(pre["fam"], float(row["line"]), float(row["q"]), pre["shape"])
            if mu1 is not None and np.isfinite(mu1):
                v = pmf_sf(pre["fam"], float(lines[i]), mu1, pre["shape"])
                if np.isfinite(v):
                    out[i] = v
                    continue
        f = get_fit(lid)
        if f is None:
            continue
        v = pmf_sf(f["fam"], float(lines[i]), f["mu"], f["shape"])
        if np.isfinite(v):
            out[i] = v
    return out


def main():
    t_start = time.time()
    log(f"{STUDY} start (CoS-091 / AP-2026-12-25-2015)")
    coverage, res_map = f3_coverage()
    df = build_panel()
    n_rows = len(df)
    panel_summary = dict(
        rows=int(n_rows),
        ladders=int(df["ladder_id"].nunique()),
        ladder_snapshots=int(df["ladder_id"].nunique()),
        ladder_snapshots_ge3=int(df.loc[df["n_rungs"] >= 3, "ladder_id"].nunique()),
        sweeps=int(df["sweep"].sum()),
        sweeps_ge3=int((df["sweep"] & (df["n_rungs"] >= 3)).sum()),
        rev1c=int(df["rev1c"].sum()),
        tickers=int(df["ticker"].nunique()),
        median_gap_min=float(df["dt_min"].median()) if df["dt_min"].notna().any() else None,
        note=("F3 ladder panel from quote_time_log: pregame, ask_valid, spread<=0.05, "
              "mtt 2..2400, ET slate_date from game_start_utc, Nov 28-29 excluded, "
              "real Kalshi bids/asks only (zero translated_main_fair rows), "
              "ladder = same (series, ladder_key) at one snapshot, rung sorted by line."))
    log(f"panel rows={n_rows:,} ladders={panel_summary['ladders']:,} "
        f"sweeps={panel_summary['sweeps']:,} (>=3rung {panel_summary['sweeps_ge3']:,})")

    # ---------------- Hawkes engine
    df, hw_fit, hw_thr = add_hawkes_intensity(df)
    fits = []
    for ser in TARGET_SERIES:
        f = hw_fit.get(ser)
        if f:
            fits.append(dict(series=ser, mu=f["mu"], alpha=f["alpha"], beta=f["beta"],
                             branching=f["branching"], n_events=f["n_events"],
                             n_segments=f["n_segments"], mean_decay_min=f["mean_decay_min"]))
    cross = {}
    streams = crossrun_streams(df)
    for ser in TARGET_SERIES:
        st = streams.get(ser) or []
        if len(st) < 15:
            continue
        f = fit_hawkes_crossrun(st, label=ser)
        if f:
            cross[ser] = f
    log(f"cross-rung fits: {list(cross.keys()) or 'none'}")
    lag = measure_empirical_lag(df)

    # ladder-sorted view for the detector / scoring
    dlad = df.sort_values(["ladder_id", "line"], kind="mergesort").reset_index(drop=True)

    # ---------------- B1_market_close map
    pre = df[df["mtt"] > 0]
    lastc = (pre.sort_values(["ticker", "snap_epoch"], kind="mergesort")
             .groupby("ticker", sort=False).tail(1))
    close_map = dict(zip(lastc["ticker"].astype(str), lastc["ya"].astype(float)))
    log(f"close_map tickers={len(close_map):,}")

    # ---------------- DNP sets
    dnp_nba, dnp_nhl = load_played_sets()

    # ---------------- detector
    trig_masks = {
        "hw_sweep": (dlad["sweep"].to_numpy(bool) & dlad["hw_topdec"].to_numpy(bool)),
        "sweep_all": dlad["sweep"].to_numpy(bool),
    }
    flags_by_thr = {}
    det_rows = []
    for thr in THRS:
        parts = []
        for tl, mask in trig_masks.items():
            F = detect_flags(dlad, tl, mask, thr)
            if len(F):
                parts.append(F)
                det_rows.append([tl, f"{thr:.2f}", int(len(F)),
                                 int(F["flag_strict"].sum()),
                                 int(F["flag_relax"].sum()),
                                 int(F["flag_band_only"].sum())])
        flags_by_thr[thr] = (pd.concat(parts, ignore_index=True)
                             if parts else pd.DataFrame())
    log(f"detector rows per thr: "
        + ", ".join(f"{t}:{len(flags_by_thr[t])}" for t in THRS))

    # ---------------- taker arms
    arm_specs = []
    for thr in THRS:
        for lat in LATENCIES_S:
            arm_specs.append(("hw_sweep", thr, lat, "flag_strict"))
    arm_specs.append(("sweep_all", PRIMARY_THR, 0, "flag_strict"))
    arm_specs.append(("hw_sweep", PRIMARY_THR, 0, "flag_relax"))
    taker_summary = []
    for trig, thr, lat, flagc in arm_specs:
        F = flags_by_thr.get(thr)
        if F is None or len(F) == 0:
            continue
        label = f"{trig}_t{thr:.2f}_lat{lat}_{flagc}"
        tr = make_trades(F, flagc, lat, dlad, res_map, close_map,
                         dnp_nba=dnp_nba, dnp_nhl=dnp_nhl)
        if tr is None:
            taker_summary.append(dict(arm=label, n=0))
            continue
        recs = add_taker_arm(tr, label, "f3_taker_roi", "ALL", "ALL", part="F3")
        taker_summary.append(dict(arm=label, n=int(len(tr)),
                                  roi=float(np.mean([r.get("roi") for r in recs
                                                     if r.get("kind") == "roi"] or [np.nan]))
                                  if recs else None,
                                  realized_lat_min=float(np.median(tr["realized_lat_min"]))))
    # per-series cells for the primary arm
    Fp = flags_by_thr.get(PRIMARY_THR)
    if Fp is not None and len(Fp):
        for ser in SETTLED_SERIES:
            sub = Fp[(Fp["series"] == ser) & (Fp["trigger"] == "hw_sweep")]
            if len(sub) == 0:
                continue
            tr = make_trades(sub, "flag_strict", 0, dlad, res_map, close_map,
                             dnp_nba=dnp_nba, dnp_nhl=dnp_nhl)
            if tr is None:
                continue
            add_taker_arm(tr, f"hw_sweep_t{PRIMARY_THR:.2f}_lat0_flag_strict_{ser}",
                          "f3_taker_roi", tr["sport"].iloc[0], ser, part="F3")
    log(f"taker arms recorded={len(taker_summary)}")

    # ---------------- F3 score tests
    score_df = build_score_frame(dlad, res_map, close_map)
    n_score = 0
    if len(score_df):
        cells = [("ALL", "ALL_SETTLED", score_df)]
        for ser, gg in score_df.groupby("series", sort=False):
            if len(gg) >= MIN_CELL_N:
                cells.append((str(gg["sport"].iloc[0]), str(ser), gg))
        for sport, ser, gg in cells:
            n_score += len(add_score_tests(
                gg, ser, sport, ser, f"f3_{ser}", "p_model",
                [("B1_mid", "p_mid"), ("B1_market_close", "p_close")]))

    # ---------------- Arm B maker toxicity
    maker_res = run_maker_arm(df, res_map)

    # ---------------- F1/F2 hist steam-lag
    # Release the large panel frames before the hist step (memory guard;
    # the hist only needs data/odds_hist.db via a read-only URI).
    topdec_n = int(dlad.loc[dlad["hw_topdec"], "ladder_id"].nunique())
    df = None
    dlad = None
    pre = None
    import gc as _gc
    _gc.collect()
    try:
        hist_res = hist_steam_lag()
    except Exception as e:
        log(f"hist steam-lag failed: {e}")
        hist_res = dict(error=str(e))

    # ---------------- multiplicity + gates
    multiplicity = apply_multiplicity()
    gates = compute_gates(coverage)
    if gates["EDGE"]:
        verdict = "EDGE"
    elif gates["DEPLOYABLE_FIX"]:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    hawkes_res = dict(
        fits=fits,
        crossrun=cross,
        thresholds={k: (None if not np.isfinite(v) else float(v))
                    for k, v in hw_thr.items()},
        n_series_thresholded=int(sum(1 for v in hw_thr.values() if np.isfinite(v))),
        topdec_ladder_snapshots=topdec_n,
        note=("Pooled univariate linear Hawkes per series on >=1c revision events "
              "(per-ticker realizations, exact MLE, vectorised prefix-sum likelihood, "
              "beta<=0.5/min); ladder intensity = sum over rungs of (lambda_rung - mu) "
              "+ mu; trigger = top decile among ladder-snapshots with a revision."))
    detector_res = dict(
        rows=det_rows,
        note=("One row per (trigger, thr): side-level adjacent-rung candidate rows and "
              "how many survive strict (pre-stale + band + no own sweep), relax (band + "
              "no own sweep) and band-only filters. Primary thr=0.03."))

    disclosures = [
        "Snapshot cadence is ~30 minutes, so a true 2-15 minute adjacent-rung "
        "re-centering lag is structurally unresolvable; latency settings of 30/60/120 s "
        "all resolve to the NEXT snapshot (realized latency is reported per arm).",
        f"Empirical share of adjacent rungs that re-centre within 180 min of a sweep = "
        f"{(lag or {}).get('share_recen_within_180m')}; a large share of 'adjacent' rungs "
        "sweep in the SAME snapshot because the ladder reprices as a unit -- that is the "
        "null, not a signal.",
        "Only a small minority of adjacent rungs are >=3c below their anchored fair "
        "(asks carry roughly half a spread above fair), so candidate counts are small "
        "and every ROI cell is reported with its n.",
        "NBA/NHL totals and spreads have zero settled rows in results.jsonl; they are "
        "excluded from all ROI/scoring cells and appear only in detector-yield counts.",
        "Model probabilities use the full-ladder fit when the signal ladder did not "
        "sweep at the signal snapshot; that row is in-sample for its own rung and is a "
        "shrinkage, disclosed as such.",
        "Arm B is evaluated on the offline shadow fill cache "
        "(fbq404_work/shadow_sim.parquet), not on live orders; hazard suppression "
        "thresholds are TRAIN-set hazard quantiles and the test window is the last 40% "
        "of shadow dates.",
        "No DB writes (all sqlite opened with ?mode=ro), no live wiring, no orders/API/"
        "secrets/bets, no git push; new files are confined to research/freebuff_runs/.",
    ]

    result = dict(
        study=STUDY, cos="CoS-091", ap="AP-2026-12-25-2015",
        verdict=verdict,
        gates=gates,
        multiplicity=multiplicity,
        f3_coverage=coverage,
        panel_summary=panel_summary,
        hawkes=hawkes_res,
        crossrun=cross,
        empirical_lag=lag,
        detector=detector_res,
        taker_arms=taker_summary,
        n_score_tests=n_score,
        maker=maker_res,
        hist=hist_res,
        disclosures=disclosures,
        runtime_s=round(time.time() - t_start, 1),
        tests=TESTS,
    )
    save_outputs(result)
    log(f"DONE verdict={verdict} runtime={result['runtime_s']}s tests={len(TESTS)}")


if __name__ == "__main__":
    main()
