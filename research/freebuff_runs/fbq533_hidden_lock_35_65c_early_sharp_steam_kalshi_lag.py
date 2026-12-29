#!/usr/bin/env python3
"""FBQ-533: Hidden Locks (35-65c): Early Opening-to-Midday Sharp-Book Steam
Trajectory Where Kalshi Orderbooks Lag by >=3c..>=5c.

Research only. Read-only SQLite on data/odds_hist.db (URI mode=ro).
Zero live wiring, bets, APIs or secrets. Local Python + NumPy + DuckDB compute.

CoS-064 guardrails:
  (1) zero translated_main_fair (fair==ask) zero-vig synthetic rows used;
      real-vig consensus / real Kalshi asks only.
  (2) ET slate_date from UTC timestamps (America/New_York), Nov 28-29 excluded,
      full 15+ ET-date / 23k+ leg Dec-2026 F3 quote_time_log + results.jsonl gate.
  (3) maker ROI uses maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
      (raw shadow_quotes.db not opened).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

T0 = time.time()
STUDY = "FBQ-533"
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq533_hidden_lock_35_65c_early_sharp_steam_kalshi_lag"
SCRIPT = os.path.join(HERE, STEM + ".py")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
MASTER_MD = os.path.join(HERE, "MASTER_FINDINGS.md")
WORK_DIR = os.path.join(HERE, "fbq533_work")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
ODDS_DB = os.path.join(ROOT, "data", "odds_hist.db")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
VERIFY = os.path.join(HERE, "verify_study_evidence.py")
TMP_PREDS = os.path.join(HERE, "_fbq533_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq533_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq533_tmp_claim.json")

ET = ZoneInfo("America/New_York")
SEED = 533
B = 2000
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_ET_DATES = 15
MIN_LEGS = 23000
BAD_MMDD = ("11-28", "11-29")
BAND_LO, BAND_HI = 0.35, 0.65
MIN_FORMAL_N = 20
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
TARGET_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
                 "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
NBA_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
NCAAB_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME"]
NFL_SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
SPORTS = ["NBA", "NFL", "NHL"]
GROUPS = ["ALL", "NBA", "NFL", "NHL"]
ARMS = ["BAND_ALL", "STEAM_GE3", "STEAM_GE4", "STEAM_GE5", "MORNING_STEAM_GE3"]
F3_GROUPS = ["ALL", "NBA", "NCAAB", "NHL"]
F3_ARMS = ["BAND_ALL"] + [f"{p}_{d}" for p in ("EDGE", "LAG", "MORNING_LAG", "KSTEAM") for d in (3, 4, 5)]


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def safe(x, nd=6):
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
        return safe(o, 8)
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    return o


def fmt(x, nd=4):
    v = safe(x, nd)
    return "n/a" if v is None else f"{v:.{nd}f}"


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def logit(p, eps=1e-4):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def us_imp(am):
    a = pd.to_numeric(am, errors="coerce").to_numpy(float)
    out = np.full(len(a), np.nan)
    m = a > 0
    out[m] = 100.0 / (a[m] + 100.0)
    m = a < 0
    out[m] = (-a[m]) / ((-a[m]) + 100.0)
    return out


def norm_name(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def to_et_date(series):
    ts = pd.to_datetime(series, utc=True, errors="coerce")
    return ts.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def devig_pair(a, b):
    ia, ib = us_imp(a), us_imp(b)
    s = ia + ib
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(np.isfinite(ia) & np.isfinite(ib) & (s > 0), ia / s, np.nan)


def taker_fee(price, rate=FEE_TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(price):
    return taker_fee(price, FEE_MAKER)


# ---------------------------------------------------------------------------
# clustered bootstrap + multiplicity
# ---------------------------------------------------------------------------
def _ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_two(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def boot_mean(vals, cl, B=B, seed=SEED):
    v = np.asarray(vals, dtype=float)
    c = np.asarray(cl, dtype=object)
    ok = np.isfinite(v)
    v, c = v[ok], c[ok]
    if len(v) == 0:
        return dict(mean=None, ci95=[None, None], p=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(c.astype(str))
    C = len(uniq)
    if C < 2:
        return dict(mean=float(v.mean()), ci95=[None, None], p=1.0, n=int(len(v)), n_clusters=int(C))
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, int(4_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        draws[s:s + m] = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return dict(mean=float(v.mean()), ci95=_ci(draws), p=_p_two(draws),
                n=int(len(v)), n_clusters=int(C))


def boot_ratio(profit, cost, cl, B=B, seed=SEED):
    p = np.asarray(profit, dtype=float)
    c = np.asarray(cost, dtype=float)
    cla = np.asarray(cl, dtype=object)
    ok = np.isfinite(p) & np.isfinite(c) & (c > 0)
    p, c, cla = p[ok], c[ok], cla[ok]
    if len(p) == 0 or c.sum() <= 0:
        return dict(roi=None, ci95=[None, None], p_le0=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(cla.astype(str))
    C = len(uniq)
    if C < 2:
        return dict(roi=float(p.sum() / c.sum()), ci95=[None, None], p_le0=1.0,
                    n=int(len(p)), n_clusters=int(C))
    sp = np.bincount(codes, weights=p, minlength=C)
    sc = np.bincount(codes, weights=c, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, int(4_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            draws[s:s + m] = np.where(cb > 0, pb / cb, np.nan)
    d = draws[np.isfinite(draws)]
    p_le0 = float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)) if len(d) else 1.0
    return dict(roi=float(p.sum() / c.sum()), ci95=_ci(draws), p_le0=p_le0,
                n=int(len(p)), n_clusters=int(C))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out = np.ones(n)
    if n == 0:
        return out
    order = np.argsort(p)
    ranked = p[order]
    q = ranked * n / (np.arange(n) + 1.0)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[order] = np.clip(q, 0.0, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out = np.ones(n)
    if n == 0:
        return out
    order = np.argsort(p)
    ranked = p[order] * (n - np.arange(n))
    ranked = np.minimum.accumulate(np.maximum(ranked, 0.0))
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


TESTS = []


def add_formal(tid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date, n,
               n_clusters, extra=None):
    TESTS.append({
        "id": tid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est, 8),
        "ci_gid": [safe(ci_gid[0], 8), safe(ci_gid[1], 8)],
        "ci_date": [safe(ci_date[0], 8), safe(ci_date[1], 8)],
        "p_gid": safe(p_gid, 8), "p_date": safe(p_date, 8),
        "n": int(n), "n_clusters": int(n_clusters), "extra": extra or {},
    })


def apply_multiplicity():
    if not TESTS:
        return
    pg = np.array([t["p_gid"] if t["p_gid"] is not None else 1.0 for t in TESTS], float)
    pdt = np.array([t["p_date"] if t["p_date"] is not None else 1.0 for t in TESTS], float)
    qg = bh_adjust(pg)
    qd = bh_adjust(pdt)
    hg = holm_adjust(pg)
    hd = holm_adjust(pdt)
    for i, t in enumerate(TESTS):
        t["q_gid"] = safe(qg[i], 8)
        t["q_date"] = safe(qd[i], 8)
        t["holm_gid"] = safe(hg[i], 8)
        t["holm_date"] = safe(hd[i], 8)


# ---------------------------------------------------------------------------
# data audits
# ---------------------------------------------------------------------------
def audit_odds_db():
    out = {"read_only_uri": True, "path": "data/odds_hist.db"}
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        rows = con.execute(
            "SELECT sport, count(*), count(DISTINCT event_id), min(snapshot_ts), max(snapshot_ts) "
            "FROM prop_lines GROUP BY sport").fetchall()
        out["prop_lines_by_sport"] = {
            str(r[0]): {"rows": int(r[1]), "events": int(r[2]),
                        "ts_min": str(r[3]), "ts_max": str(r[4])} for r in rows}
        con.close()
    except Exception as e:
        out["error"] = str(e)
    return out


def audit_banned_sources():
    out = {"translated_main_fair_used": 0}
    try:
        con = duckdb.connect()
        con.execute("SET threads=2")
        q = con.execute(
            "SELECT price_source, count(*) AS n FROM read_parquet("
            "'research/freebuff_runs/fs_parlay_legs.parquet') GROUP BY 1").fetchdf()
        out["fs_parlay_legs_price_source_counts"] = {
            str(r["price_source"]): int(r["n"]) for _, r in q.iterrows()}
        out["translated_main_fair_rows_available_banned"] = int(
            out["fs_parlay_legs_price_source_counts"].get("translated_main_fair", 0))
        con.close()
    except Exception as e:
        out["error"] = str(e)
    return out


def load_results_df():
    rows = []
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            v = str(o.get("result", "")).lower()
            y = 1.0 if v == "yes" else (0.0 if v == "no" else np.nan)
            rows.append((t, y, o.get("settled") or o.get("fetched_at")))
    df = pd.DataFrame(rows, columns=["ticker", "y_yes", "ts"])
    df = df.dropna(subset=["ticker"])
    df = df.drop_duplicates("ticker", keep="last")
    dates = pd.to_datetime(df["ts"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df["res_date_et"] = dates
    return df[["ticker", "y_yes", "res_date_et"]], len(rows), int(df["y_yes"].notna().sum())


def audit_f3_coverage(results_df, res_rows, res_settled):
    con = duckdb.connect()
    con.execute("SET threads=2")
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    q = f"""
    WITH f AS (
      SELECT ticker, series, game_key,
             strftime(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE series IN ({ph}) AND pregame AND ask_valid
        AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
        AND no_bid IS NOT NULL AND no_ask IS NOT NULL
        AND yes_bid > 0 AND yes_ask < 1 AND no_bid > 0 AND no_ask < 1
        AND yes_ask > yes_bid AND no_ask > no_bid
        AND (yes_ask - yes_bid) <= 0.050001 AND (no_ask - no_bid) <= 0.050001
        AND game_start_utc IS NOT NULL
    )
    SELECT ticker, series, game_key, slate_date
    FROM f
    WHERE slate_date >= '2026-12-01' AND slate_date < '2027-01-01'
      AND slate_date NOT IN ('2026-11-28', '2026-11-29')
    """
    qdf = con.execute(q).fetchdf()
    con.close()
    tick = qdf.drop_duplicates("ticker")
    tick = tick.merge(results_df[["ticker", "y_yes"]], on="ticker", how="left")
    settled = tick[tick["y_yes"].notna()]
    res_dates = sorted(d for d in results_df["res_date_et"].dropna().unique() if str(d).startswith("2026-12"))
    out = {
        "quote_time_log_valids_tickers": int(tick["ticker"].nunique()),
        "quote_time_log_et_dates": int(tick["slate_date"].nunique()),
        "quote_time_log_date_min": str(tick["slate_date"].min()),
        "quote_time_log_date_max": str(tick["slate_date"].max()),
        "quote_time_log_rows_scanned": int(len(qdf)),
        "settled_tickers": int(settled["ticker"].nunique()),
        "settled_et_dates": int(settled["slate_date"].nunique()),
        "settled_series_rows": {str(k): int(v) for k, v in settled["series"].value_counts().items()},
        "results_rows": int(res_rows),
        "results_settled": int(res_settled),
        "results_dec_et_dates": len(res_dates),
        "min_dates_required": MIN_ET_DATES,
        "min_legs_required": MIN_LEGS,
        "nov28_29_excluded": True,
        "gate_pass": bool(int(settled["slate_date"].nunique()) >= MIN_ET_DATES and
                          int(tick["ticker"].nunique()) >= MIN_LEGS and
                          int(settled["ticker"].nunique()) >= MIN_LEGS),
    }
    log(f"F3 audit: valids={out['quote_time_log_valids_tickers']:,} dates={out['quote_time_log_et_dates']} "
        f"settled={out['settled_tickers']:,} settled_dates={out['settled_et_dates']} gate={out['gate_pass']}")
    return out


# ---------------------------------------------------------------------------
# historical early opening-to-midday sharp steam trajectory (odds_hist.db)
# ---------------------------------------------------------------------------
def build_trajectory(sport):
    """Consensus closing/opening/midday de-vig probabilities per prop key."""
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    od = pd.read_sql_query(
        "SELECT event_id, commence_time, snapshot_ts, book, market, player, line, "
        "over_price, under_price FROM prop_lines WHERE sport=? "
        "AND over_price IS NOT NULL AND under_price IS NOT NULL "
        "AND over_price<>0 AND under_price<>0", con, params=[sport])
    con.close()
    if len(od) == 0:
        return pd.DataFrame()
    od["ts"] = pd.to_datetime(od["snapshot_ts"], utc=True, errors="coerce")
    od["ct"] = pd.to_datetime(od["commence_time"], utc=True, errors="coerce")
    od = od[np.isfinite(od["ts"]) & np.isfinite(od["ct"]) & (od["ts"] < od["ct"])].copy()
    od["p_over"] = devig_pair(od["over_price"], od["under_price"])
    od["line_r"] = pd.to_numeric(od["line"], errors="coerce").round(1)
    od = od[np.isfinite(od["p_over"]) & np.isfinite(od["line_r"])].copy()
    od["mtt"] = (od["ct"] - od["ts"]).dt.total_seconds() / 60.0
    od["pk"] = od["player"].map(norm_name)
    keycols = ["event_id", "market", "pk", "line_r"]

    snap = od.groupby(keycols + ["ts"], as_index=False, sort=False).agg(
        p=("p_over", "mean"), nb=("book", "nunique"), disp=("p_over", "std"), mtt=("mtt", "first"))
    # entry: midday snapshot (T-12h..T-1h), closest to T-5h; opening: earliest before entry
    ec = snap[(snap["mtt"] > 60.0) & (snap["mtt"] <= 720.0)].copy()
    ec["dist"] = (ec["mtt"] - 300.0).abs()
    ec = ec.sort_values(keycols + ["dist", "ts"]).drop_duplicates(keycols, keep="first")
    entry = ec[keycols + ["ts", "p", "nb", "disp", "mtt"]].rename(columns={
        "ts": "ts_entry", "p": "p_entry", "nb": "nb_entry", "disp": "disp_entry", "mtt": "mtt_entry"})
    if len(entry) == 0:
        return pd.DataFrame()
    sm = snap.merge(entry[keycols + ["mtt_entry"]], on=keycols, how="inner")
    cand = sm[sm["mtt"] > sm["mtt_entry"] + 1e-6].copy()
    cand = cand.sort_values(keycols + ["mtt", "ts"], ascending=[True, True, True, True, False, True])
    openr = cand.drop_duplicates(keycols, keep="first")[keycols + ["ts", "p", "mtt"]].rename(columns={
        "ts": "ts_open", "p": "p_open", "mtt": "mtt_open"})
    cl = snap.sort_values(keycols + ["mtt", "ts"], ascending=[True, True, True, True, True, False])
    closer = cl.drop_duplicates(keycols, keep="first")[keycols + ["ts", "p", "mtt"]].rename(columns={
        "ts": "ts_close", "p": "p_close", "mtt": "mtt_close"})
    feat = entry.merge(openr, on=keycols, how="inner")
    feat = feat.merge(closer[keycols + ["p_close", "mtt_close"]], on=keycols, how="left")
    feat["steam"] = feat["p_entry"] - feat["p_open"]
    feat["hours"] = (feat["mtt_open"] - feat["mtt_entry"]) / 60.0
    feat["steam_vel"] = feat["steam"] / feat["hours"].clip(lower=0.5)
    feat["late_move"] = feat["p_close"] - feat["p_entry"]
    feat["close_move"] = feat["p_close"] - feat["p_open"]
    feat["entry_hour_et"] = feat["ts_entry"].dt.tz_convert(ET).dt.hour.astype(float)
    feat["morning"] = ((feat["entry_hour_et"] >= 5) & (feat["entry_hour_et"] < 15)).astype(float)
    # book agreement: fraction of books moving the same direction from own first quote to entry quote
    od_s = od.sort_values(keycols + ["book", "ts"], kind="mergesort")
    bfirst = od_s.drop_duplicates(keycols + ["book"], keep="first")[keycols + ["book", "p_over"]].rename(
        columns={"p_over": "book_first"})
    eb = od.merge(feat[keycols + ["ts_entry", "steam"]], on=keycols, how="inner")
    eb = eb[np.abs((eb["ts"] - eb["ts_entry"]).dt.total_seconds()) <= 1.0]
    eb = eb.merge(bfirst, on=keycols + ["book"], how="left")
    eb["d"] = eb["p_over"] - eb["book_first"]
    eb["dir_ok"] = np.sign(eb["d"]) == np.sign(eb["steam"])
    eb.loc[eb["steam"].abs() < 1e-9, "dir_ok"] = False
    agree = eb.groupby(keycols, as_index=False, sort=False).agg(agree=("dir_ok", "mean"), nb_agree=("book", "nunique"))
    feat = feat.merge(agree, on=keycols, how="left")
    feat["agree"] = feat["agree"].fillna(0.5)
    keep = keycols + ["p_open", "p_entry", "p_close", "steam", "steam_vel", "late_move",
                      "close_move", "morning", "entry_hour_et", "agree", "nb_entry", "disp_entry",
                      "mtt_entry", "mtt_open"]
    log(f"{sport} trajectory keys={len(feat):,} (from {len(od):,} read-only prop_lines rows)")
    return feat[keep].copy()


def build_hist_contracts(sport):
    if sport == "NBA":
        b = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"),
                            columns=["event_id", "gid", "date_et", "season", "market", "player",
                                     "line", "nv_over", "actual"])
        b["pk"] = b["player"].map(norm_name)
        b["line_r"] = pd.to_numeric(b["line"], errors="coerce").round(1)
        b["actual"] = pd.to_numeric(b["actual"], errors="coerce")
        b["p_mkt"] = pd.to_numeric(b["nv_over"], errors="coerce")
        b = b[np.isfinite(b["p_mkt"]) & np.isfinite(b["actual"]) & np.isfinite(b["line_r"])].copy()
        b["y_yes"] = (b["actual"] > b["line_r"]).astype(float)
        b["season"] = b["season"].astype(str)
        b = b[b["season"].isin(HIST_SEASONS)].copy()
    elif sport == "NFL":
        f = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"))
        f = f[f["alt_dir"].astype(str) == "main"].copy()
        f["season"] = pd.to_numeric(f["season"], errors="coerce").map(NFL_SEASON_MAP)
        f = f[f["season"].isin(HIST_SEASONS)].copy()
        f["date_et"] = to_et_date(f["date"])
        f["pk"] = f["player"].map(norm_name)
        f["line_r"] = pd.to_numeric(f["line"], errors="coerce").round(1)
        f["p_mkt"] = pd.to_numeric(f["market_p"], errors="coerce")
        f["y_yes"] = pd.to_numeric(f["y"], errors="coerce")
        f = f[np.isfinite(f["p_mkt"]) & np.isfinite(f["y_yes"]) & np.isfinite(f["line_r"])].copy()
        f = f[f["y_yes"].isin([0.0, 1.0])].copy()
    else:  # NHL
        h = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"))
        h = h[h["modal"].astype(str).str.lower().isin(["true", "1"])].copy()
        h["season"] = h["season"].astype(str)
        h = h[h["season"].isin(HIST_SEASONS)].copy()
        h["date_et"] = to_et_date(h["date"])
        h["pk"] = h["player"].map(norm_name)
        h["line_r"] = pd.to_numeric(h["line"], errors="coerce").round(1)
        h["p_mkt"] = pd.to_numeric(h["market_p"], errors="coerce")
        h["y_yes"] = pd.to_numeric(h["y"], errors="coerce")
        h = h[np.isfinite(h["p_mkt"]) & np.isfinite(h["y_yes"]) & np.isfinite(h["line_r"])].copy()
        h = h[h["y_yes"].isin([0.0, 1.0])].copy()
    out = b if sport == "NBA" else (f if sport == "NFL" else h)
    out = out[["event_id", "gid", "date_et", "season", "market", "pk", "line_r", "p_mkt", "y_yes"]].copy()
    out["sport"] = sport
    return out


def build_hist_panel():
    frames = []
    counts = {}
    for sport in SPORTS:
        code = {"NBA": "basketball_nba", "NFL": "americanfootball_nfl", "NHL": "icehockey_nhl"}[sport]
        traj = build_trajectory(code)
        con = build_hist_contracts(sport)
        counts[f"{sport}_contracts"] = int(len(con))
        if len(traj) == 0 or len(con) == 0:
            counts[f"{sport}_matched"] = 0
            continue
        m = con.merge(traj, on=["event_id", "market", "pk", "line_r"], how="inner")
        counts[f"{sport}_matched"] = int(len(m))
        counts[f"{sport}_matched_by_season"] = {
            str(k): int(v) for k, v in m["season"].value_counts().items()}
        if len(m) == 0:
            continue
        # expand to yes/no sides and keep 35-65c band
        rows = []
        for side in ("yes", "no"):
            x = m.copy()
            x["side"] = side
            if side == "yes":
                x["p_mkt_s"] = x["p_mkt"]
                x["y_s"] = x["y_yes"]
                x["steam_s"] = x["steam"]
                x["steam_vel_s"] = x["steam_vel"]
                x["late_s"] = x["late_move"]
                x["agree_s"] = x["agree"]
            else:
                x["p_mkt_s"] = 1.0 - x["p_mkt"]
                x["y_s"] = 1.0 - x["y_yes"]
                x["steam_s"] = -x["steam"]
                x["steam_vel_s"] = -x["steam_vel"]
                x["late_s"] = -x["late_move"]
                x["agree_s"] = 1.0 - x["agree"]
            rows.append(x)
        s = pd.concat(rows, ignore_index=True)
        s = s[(s["p_mkt_s"] >= BAND_LO) & (s["p_mkt_s"] <= BAND_HI)].copy()
        s["abs_steam"] = s["steam_s"].abs()
        s["logit_pmkt"] = logit(s["p_mkt_s"])
        s["log_line"] = np.log(np.clip(s["line_r"], 0.5, 300.0))
        s["disp_entry"] = pd.to_numeric(s["disp_entry"], errors="coerce").fillna(0.0)
        s["nb_entry"] = pd.to_numeric(s["nb_entry"], errors="coerce").fillna(1.0)
        s["steam_x_morning"] = s["steam_s"] * s["morning"]
        s["steam_x_late"] = s["steam_s"] * s["late_s"]
        s["steam_x_lognb"] = s["steam_s"] * np.log1p(np.clip(s["nb_entry"], 0.0, 50.0))
        s["steam_x_agree"] = s["steam_s"] * (s["agree_s"] - 0.5)
        s = s[np.isfinite(s["p_mkt_s"]) & np.isfinite(s["y_s"]) & np.isfinite(s["steam_s"])].copy()
        frames.append(s)
    all_df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    log(f"historical matched early-steam panel rows={len(all_df):,} "
        f"seasons={all_df['season'].value_counts().to_dict() if len(all_df) else {}}")
    return all_df, counts


def hist_arm_mask(df, arm):
    st = df["abs_steam"].to_numpy(float)
    if arm == "BAND_ALL":
        return np.ones(len(df), bool)
    if arm == "STEAM_GE3":
        return st >= 0.03
    if arm == "STEAM_GE4":
        return st >= 0.04
    if arm == "STEAM_GE5":
        return st >= 0.05
    if arm == "MORNING_STEAM_GE3":
        return (st >= 0.03) & (df["morning"].to_numpy(float) >= 0.5)
    return np.zeros(len(df), bool)


FEATS = {
    "M_CLOSE": ["logit_pmkt"],
    "M_STEAM": ["logit_pmkt", "steam_s", "steam_vel_s", "late_s"],
    "M_T2735U": ["logit_pmkt", "steam_s", "steam_vel_s", "late_s", "abs_steam", "morning",
                 "agree_s", "nb_entry", "disp_entry", "log_line", "steam_x_morning",
                 "steam_x_late", "steam_x_lognb", "steam_x_agree"],
}


def metric_arrays(y, p_mkt, p_mod, metric):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mkt, float), 1e-6, 1.0 - 1e-6)
    pd_ = np.clip(np.asarray(p_mod, float), 1e-6, 1.0 - 1e-6)
    if metric == "dBrier":
        return (pm - y) ** 2 - (pd_ - y) ** 2
    ll_m = -(y * np.log(pm) + (1.0 - y) * np.log(1.0 - pm))
    ll_d = -(y * np.log(pd_) + (1.0 - y) * np.log(1.0 - pd_))
    return ll_m - ll_d


def run_hist_models(all_df):
    hist_summary = []
    if len(all_df) == 0:
        return hist_summary
    for fold, train_seasons, test_season in FOLDS:
        log(f"historical walk-forward {fold}: train={train_seasons} test={test_season}")
        for group in GROUPS:
            df = all_df if group == "ALL" else all_df[all_df["sport"] == group]
            tr = df[df["season"].isin(train_seasons)].copy()
            te = df[df["season"] == test_season].copy()
            if len(tr) < 50 or len(te) < MIN_FORMAL_N or te["y_s"].nunique() < 2:
                hist_summary.append({"fold": fold, "group": group, "model": "NA",
                                     "note": "insufficient train/test rows",
                                     "n_train": int(len(tr)), "n_test": int(len(te))})
                continue
            for model, feats in FEATS.items():
                Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
                Xte = te[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
                med = np.nanmedian(Xtr, axis=0)
                med = np.where(np.isfinite(med), med, 0.0)
                Xtr = np.where(np.isfinite(Xtr), Xtr, med)
                Xte = np.where(np.isfinite(Xte), Xte, med)
                ytr = tr["y_s"].to_numpy(float).astype(int)
                if len(np.unique(ytr)) < 2:
                    continue
                try:
                    sc = StandardScaler().fit(Xtr)
                    clf = LogisticRegression(C=0.5, max_iter=500, solver="lbfgs").fit(sc.transform(Xtr), ytr)
                    p_mod = np.clip(clf.predict_proba(sc.transform(Xte))[:, 1], 1e-4, 1.0 - 1e-4)
                except Exception as e:
                    hist_summary.append({"fold": fold, "group": group, "model": model, "error": str(e)})
                    continue
                te = te.copy()
                te["p_mod"] = p_mod
                for arm in ARMS:
                    mask = hist_arm_mask(te, arm)
                    sub = te[mask]
                    if len(sub) < MIN_FORMAL_N:
                        continue
                    y = sub["y_s"].to_numpy(float)
                    pm = sub["p_mkt_s"].to_numpy(float)
                    pdv = sub["p_mod"].to_numpy(float)
                    rec = {"fold": fold, "group": group, "model": model, "arm": arm,
                           "n": int(len(sub)), "n_games": int(sub["gid"].astype(str).nunique()),
                           "n_dates": int(sub["date_et"].nunique()),
                           "n_train": int(len(tr)),
                           "hit": safe(y.mean()), "mean_market": safe(pm.mean()),
                           "mean_model": safe(pdv.mean())}
                    for metric in ("dBrier", "dLogLoss"):
                        vals = metric_arrays(y, pm, pdv, metric)
                        rg = boot_mean(vals, sub["gid"].astype(str).to_numpy(),
                                       seed=SEED + 1000 + len(sub) % 997)
                        rd = boot_mean(vals, sub["date_et"].astype(str).to_numpy(),
                                       seed=SEED + 2000 + len(sub) % 997)
                        rec[metric] = safe(rg["mean"])
                        rec[f"{metric}_ci_gid"] = [safe(rg["ci95"][0]), safe(rg["ci95"][1])]
                        rec[f"{metric}_ci_date"] = [safe(rd["ci95"][0]), safe(rd["ci95"][1])]
                        tid = f"{model}|{fold}|{group}|{arm}|{metric}"
                        rec[f"id_{metric}"] = tid
                        add_formal(tid, "FBQ533_HIST", fold, metric,
                                   rg["mean"], rg["ci95"], rd["ci95"], rg["p"], rd["p"],
                                   len(sub), rg["n_clusters"],
                                   {"model": model, "group": group, "arm": arm,
                                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
                    hist_summary.append(rec)
    return hist_summary


# ---------------------------------------------------------------------------
# F3 early-window panel from Dec-2026 quote_time_log + results.jsonl
# ---------------------------------------------------------------------------
def parse_nba_dnp():
    files = sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/box/*.json"))) + \
        sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_box/*.json")))
    dnp = set()
    seen = set()
    for p in files:
        try:
            j = json.load(open(p))
        except Exception:
            continue
        gid = str(j.get("id"))
        if gid in seen:
            continue
        seen.add(gid)
        ts = pd.to_datetime(j.get("date"), utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        d = ts.tz_convert(ET).strftime("%Y-%m-%d")
        for team in j.get("players", []):
            for st in team.get("statistics", []):
                names = st.get("names", [])
                idx = {n: i for i, n in enumerate(names)}
                for a in st.get("athletes", []):
                    nm = a.get("athlete", {}).get("displayName", "")
                    if not nm:
                        continue
                    key = norm_name(nm)
                    stats = a.get("stats") or []
                    dnp_flag = bool(a.get("didNotPlay"))
                    mi = None
                    try:
                        ii = idx.get("MIN", 0)
                        if len(stats) > ii and stats[ii] not in (None, ""):
                            mi = float(str(stats[ii]).split(":")[0])
                    except Exception:
                        mi = None
                    if dnp_flag or mi is None or mi <= 0:
                        dnp.add((key, d))
    return dnp


def parse_nhl_dnp():
    files = sorted(glob.glob(os.path.join(ROOT, "data/raw/nhl_box/*.json")))
    dnp = set()
    for p in files:
        try:
            j = json.load(open(p))
        except Exception:
            continue
        ts = pd.to_datetime(j.get("startTimeUTC") or j.get("gameDate"), utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        d = ts.tz_convert(ET).strftime("%Y-%m-%d")
        pgs = j.get("playerByGameStats", {})
        for side in ("awayTeam", "homeTeam"):
            t = pgs.get(side, {})
            for pos in ("forwards", "defense", "goalies"):
                for pl in t.get(pos, []):
                    nm = (pl.get("name") or {}).get("default", "")
                    if not nm:
                        continue
                    key = norm_name(nm)
                    toi = str(pl.get("toi", "00:00"))
                    try:
                        mins = int(toi.split(":")[0]) + int(toi.split(":")[1]) / 60.0
                    except Exception:
                        mins = 0.0
                    if mins <= 0:
                        dnp.add((key, d))
    return dnp


def build_f3_entry_panel(results_df):
    log("building F3 early-window entry panel from quote_time_log (UTC->ET slate_date)...")
    con = duckdb.connect()
    con.execute("SET threads=2")
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    q = f"""
    CREATE TEMP TABLE raw AS
    SELECT ticker, side, any_value(series) AS series, any_value(game_key) AS gid,
           any_value(game_start_utc) AS game_start_utc,
           snapshot_id, snapshot_ts_utc, any_value(minutes_to_tip) AS minutes_to_tip,
           any_value(line) AS line, any_value(player) AS player,
           avg(bid) AS bid, avg(ask) AS ask, avg(model_p) AS model_p,
           strftime(timezone('America/New_York',
               CAST(any_value(game_start_utc) AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date
    FROM read_parquet('{QTL_GLOB}', union_by_name=true)
    WHERE series IN ({ph}) AND side IN ('yes','no') AND pregame AND ask_valid
      AND bid IS NOT NULL AND ask IS NOT NULL AND model_p IS NOT NULL
      AND bid > 0 AND ask > 0 AND ask < 1
      AND (ask - bid) >= 0 AND (ask - bid) <= {float(SPREAD_MAX) + 1e-4}
      AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL
      AND strftime(timezone('America/New_York',
              CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') >= '2026-12-01'
      AND strftime(timezone('America/New_York',
              CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') < '2027-01-01'
      AND strftime(timezone('America/New_York',
              CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') NOT IN ('2026-11-28','2026-11-29')
    GROUP BY ticker, side, snapshot_id, snapshot_ts_utc
    """
    con.execute(q)
    nraw = int(con.execute("SELECT count(*) FROM raw").fetchone()[0])
    log(f"F3 raw pregame valid quote rows (band+spread<=0.05, Dec-2026)={nraw:,}")
    q2 = """
    WITH entry AS (
      SELECT * FROM raw WHERE minutes_to_tip BETWEEN 60 AND 720
      QUALIFY row_number() OVER (PARTITION BY ticker, side
              ORDER BY abs(minutes_to_tip - 300.0), snapshot_ts_utc) = 1
    ), openr AS (
      SELECT * FROM raw
      QUALIFY row_number() OVER (PARTITION BY ticker, side
              ORDER BY minutes_to_tip DESC, snapshot_ts_utc ASC) = 1
    ), closer AS (
      SELECT * FROM raw
      QUALIFY row_number() OVER (PARTITION BY ticker, side
              ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) = 1
    )
    SELECT e.ticker, e.side, e.series, e.gid, e.game_start_utc, e.slate_date,
           e.line, e.player,
           e.minutes_to_tip AS mtt_entry,
           e.snapshot_ts_utc AS ts_entry,
           e.bid AS bid_entry, e.ask AS ask_entry, e.model_p AS pmod_entry,
           o.minutes_to_tip AS mtt_open, o.bid AS bid_open, o.ask AS ask_open,
           o.model_p AS pmod_open,
           c.minutes_to_tip AS mtt_close, c.bid AS bid_close, c.ask AS ask_close,
           c.model_p AS pmod_close
    FROM entry e
    LEFT JOIN openr o ON e.ticker=o.ticker AND e.side=o.side
    LEFT JOIN closer c ON e.ticker=c.ticker AND e.side=c.side
    """
    df = con.execute(q2).fetchdf()
    con.close()
    df["ts_entry"] = pd.to_datetime(df["ts_entry"], utc=True, errors="coerce")
    df["et_hour"] = df["ts_entry"].dt.tz_convert(ET).dt.hour.astype(float)
    df["morning"] = ((df["et_hour"] >= 5) & (df["et_hour"] < 15)).astype(float)
    for c in ["bid_entry", "ask_entry", "pmod_entry", "bid_open", "ask_open", "pmod_open",
              "bid_close", "ask_close", "pmod_close", "mtt_entry", "mtt_open", "mtt_close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread_entry"] = df["ask_entry"] - df["bid_entry"]
    df["mid_entry"] = (df["bid_entry"] + df["ask_entry"]) / 2.0
    df["mid_open"] = (df["bid_open"] + df["ask_open"]) / 2.0
    df["mid_close"] = (df["bid_close"] + df["ask_close"]) / 2.0
    # causality: opening snapshot must strictly precede entry; closing snapshot at/after entry
    df["valid_lag"] = (df["mtt_open"] > df["mtt_entry"] + 1e-6) & np.isfinite(df["mtt_open"]) & \
                      (df["mtt_close"] <= df["mtt_entry"] + 1e-6) & np.isfinite(df["mtt_close"])
    df["steam_model"] = df["pmod_entry"] - df["pmod_open"]
    df["ask_move"] = df["ask_entry"] - df["ask_open"]
    df["mid_move"] = df["mid_entry"] - df["mid_open"]
    df["stale_lag"] = np.where(df["valid_lag"], df["steam_model"] - df["ask_move"], np.nan)
    df["stale_lag_mid"] = np.where(df["valid_lag"], df["steam_model"] - df["mid_move"], np.nan)
    df["ksteam"] = np.where(df["valid_lag"], df["mid_move"], np.nan)
    df["edge"] = df["pmod_entry"] - df["ask_entry"]
    df["sport"] = np.where(df["series"].isin(NBA_SERIES), "NBA",
                           np.where(df["series"].isin(NCAAB_SERIES), "NCAAB", "NHL"))
    df = df.merge(results_df[["ticker", "y_yes"]], on="ticker", how="left")
    df["y"] = np.where(df["side"].astype(str) == "yes", df["y_yes"], 1.0 - df["y_yes"])
    df["pk"] = df["player"].map(norm_name)
    # DNP exclusion for NBA and NHL player props
    dnp_nba = parse_nba_dnp()
    dnp_nhl = parse_nhl_dnp()
    is_nba_prop = df["series"].isin(NBA_SERIES)
    is_nhl_prop = df["series"].isin(["KXNHLPTS"])
    df["is_dnp"] = ((is_nba_prop & np.asarray([t in dnp_nba for t in zip(df["pk"], df["slate_date"])])) |
                    (is_nhl_prop & np.asarray([t in dnp_nhl for t in zip(df["pk"], df["slate_date"])])))
    dnp_excl = int(df["is_dnp"].sum())
    df = df[~df["is_dnp"]].copy()
    log(f"F3 entry panel rows={len(df):,} tickers={df['ticker'].nunique():,} "
        f"dates={df['slate_date'].nunique()} settled={int(df['y'].notna().sum()):,} "
        f"valid_lag={int(df['valid_lag'].sum()):,} dnp_excluded={dnp_excl:,}")
    return df, {"n_raw_quote_rows": nraw, "n_entry_rows": int(len(df)),
                "n_tickers": int(df["ticker"].nunique()),
                "n_dates": int(df["slate_date"].nunique()),
                "n_settled": int(df["y"].notna().sum()),
                "n_valid_lag": int(df["valid_lag"].sum()),
                "dnp_excluded_rows": dnp_excl}


def f3_arm_mask(df, arm):
    if arm == "BAND_ALL":
        return np.ones(len(df), bool)
    kind, ds = arm.rsplit("_", 1)
    D = float(ds) / 100.0
    if kind == "EDGE":
        return df["edge"].to_numpy(float) >= D
    if kind == "LAG":
        return df["valid_lag"].to_numpy(bool) & (df["stale_lag"].to_numpy(float) >= D)
    if kind == "MORNING_LAG":
        return df["valid_lag"].to_numpy(bool) & (df["stale_lag"].to_numpy(float) >= D) & \
               (df["morning"].to_numpy(float) >= 0.5)
    if kind == "KSTEAM":
        return df["valid_lag"].to_numpy(bool) & (df["ksteam"].to_numpy(float) >= D)
    return np.zeros(len(df), bool)


def evaluate_f3(df):
    f3_summary = []
    band = df[np.isfinite(df["y"]) & np.isfinite(df["ask_entry"]) &
              (df["ask_entry"] >= BAND_LO) & (df["ask_entry"] <= BAND_HI) &
              np.isfinite(df["pmod_entry"]) & np.isfinite(df["pmod_entry"])].copy()
    # require close mid for calibration metric rows
    log(f"F3 band 35-65c entry rows={len(band):,} dates={band['slate_date'].nunique()} "
        f"games={band['gid'].nunique()}")
    for group in F3_GROUPS:
        if group == "ALL":
            g = band
        elif group == "NBA":
            g = band[band["series"].isin(NBA_SERIES)]
        elif group == "NCAAB":
            g = band[band["series"].isin(NCAAB_SERIES)]
        else:
            g = band[band["series"].isin(["KXNHLPTS"])]
        if len(g) == 0:
            continue
        for arm in F3_ARMS:
            mask = f3_arm_mask(g, arm)
            sub = g[mask]
            if len(sub) < MIN_FORMAL_N:
                continue
            y = sub["y"].to_numpy(float)
            ask = sub["ask_entry"].to_numpy(float)
            cost = ask + taker_fee(ask)
            profit = y - cost
            rg = boot_ratio(profit, cost, sub["gid"].astype(str).to_numpy(),
                            seed=SEED + 3000 + len(sub) % 991)
            rd = boot_ratio(profit, cost, sub["slate_date"].astype(str).to_numpy(),
                            seed=SEED + 3100 + len(sub) % 991)
            rec = {"group": group, "arm": arm, "n": int(len(sub)),
                   "n_dates": int(sub["slate_date"].nunique()),
                   "n_games": int(sub["gid"].astype(str).nunique()),
                   "hit": safe(y.mean()), "mean_ask": safe(ask.mean()),
                   "roi_taker_ceil": safe(rg["roi"]),
                   "roi_ci_gid": [safe(rg["ci95"][0]), safe(rg["ci95"][1])],
                   "roi_ci_date": [safe(rd["ci95"][0]), safe(rd["ci95"][1])],
                   "roi_p_le0_gid": safe(rg["p_le0"])}
            add_formal(f"F3|{group}|{arm}|taker_roi_ceil", "FBQ533_F3_ROI", "F3",
                       "taker_roi_ceil", rg["roi"], rg["ci95"], rd["ci95"],
                       rg["p_le0"], rd["p_le0"], len(sub), rg["n_clusters"],
                       {"group": group, "arm": arm, "n_dates": rec["n_dates"],
                        "n_games": rec["n_games"]})
            # calibration vs B1_market_close (latest pre-tip mid)
            cal = sub[np.isfinite(sub["mid_close"]) & np.isfinite(sub["pmod_entry"])].copy()
            if len(cal) >= MIN_FORMAL_N and cal["y"].nunique() >= 2:
                yc = cal["y"].to_numpy(float)
                pm = np.clip(cal["mid_close"].to_numpy(float), 1e-6, 1.0 - 1e-6)
                pdv = np.clip(cal["pmod_entry"].to_numpy(float), 1e-6, 1.0 - 1e-6)
                for metric in ("dBrier", "dLogLoss"):
                    vals = metric_arrays(yc, pm, pdv, metric)
                    bg = boot_mean(vals, cal["gid"].astype(str).to_numpy(),
                                   seed=SEED + 3200 + len(cal) % 991)
                    bd = boot_mean(vals, cal["slate_date"].astype(str).to_numpy(),
                                   seed=SEED + 3300 + len(cal) % 991)
                    rec[metric] = safe(bg["mean"])
                    rec[f"{metric}_ci_gid"] = [safe(bg["ci95"][0]), safe(bg["ci95"][1])]
                    rec[f"{metric}_ci_date"] = [safe(bd["ci95"][0]), safe(bd["ci95"][1])]
                    add_formal(f"F3|{group}|{arm}|{metric}", "FBQ533_F3_CAL", "F3",
                               metric, bg["mean"], bg["ci95"], bd["ci95"], bg["p"], bd["p"],
                               len(cal), bg["n_clusters"],
                               {"group": group, "arm": arm, "n_dates": int(cal["slate_date"].nunique())})
            f3_summary.append(rec)
    return f3_summary, band


# ---------------------------------------------------------------------------
# fill-conditional maker simulation via maker_fill_simulator.py
# ---------------------------------------------------------------------------
def run_maker_sim(f3_entry):
    out = {"available": False, "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
           "raw_shadow_quotes_db_used": False}
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", SIM_PATH)
        msim = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(msim)
        sdf = msim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out, []
    sdf["slate_date"] = sdf["slate_date"].astype(str)
    sdf = sdf[~sdf["slate_date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    sdf = sdf[sdf["series"].isin(TARGET_SERIES)].copy()
    sdf = sdf[pd.to_numeric(sdf["spread"], errors="coerce") <= SPREAD_MAX + 1e-4].copy()
    # attach early-window entry-panel signals by ticker+side
    sig_cols = ["ticker", "side", "stale_lag", "valid_lag", "edge", "morning", "ksteam",
                "steam_model", "ask_entry"]
    sig = f3_entry[sig_cols].drop_duplicates(["ticker", "side"])
    sdf = sdf.merge(sig, on=["ticker", "side"], how="left", suffixes=("", "_sig"))
    sdf["ask"] = pd.to_numeric(sdf["ask"], errors="coerce")
    sdf["bid"] = pd.to_numeric(sdf["bid"], errors="coerce")
    sdf = sdf[np.isfinite(sdf["ask"]) & np.isfinite(sdf["bid"])].copy()
    for c in ["L_bid", "L_1c", "fill_bid", "fill_1c"]:
        sdf[c] = pd.to_numeric(sdf[c], errors="coerce")
    sdf["fill_bid"] = sdf["fill_bid"].fillna(0).astype(bool)
    sdf["fill_1c"] = sdf["fill_1c"].fillna(0).astype(bool)
    sdf["hit"] = pd.to_numeric(sdf["hit"], errors="coerce").fillna(0).astype(int)
    band = sdf[(sdf["ask"] >= BAND_LO) & (sdf["ask"] <= BAND_HI) &
               np.isfinite(sdf["stale_lag"]) & np.isfinite(sdf["edge"])].copy()
    out.update({
        "available": True, "n_rows": int(len(sdf)), "n_tickers": int(sdf["ticker"].nunique()),
        "n_dates": int(sdf["slate_date"].nunique()),
        "dates": sorted(sdf["slate_date"].unique().tolist())[:20],
        "diagnostic_only_lt15_dates": bool(sdf["slate_date"].nunique() < MIN_ET_DATES),
        "band_rows": int(len(band)),
        "band_dates": int(band["slate_date"].nunique()) if len(band) else 0,
        "overlap_signal_rows": int(band["stale_lag"].notna().sum()),
    })
    maker_rows = []
    if len(band) == 0:
        return out, maker_rows
    groups = {"ALL": band, "NBA": band[band["series"].isin(NBA_SERIES)],
              "NCAAB": band[band["series"].isin(NCAAB_SERIES)],
              "NHL": band[band["series"].isin(["KXNHLPTS"])]}
    for group, g in groups.items():
        if len(g) == 0:
            continue
        for arm in F3_ARMS:
            mask = f3_arm_mask(g, arm)
            sub = g[mask]
            if len(sub) < 5:
                continue
            for post, Lcol, Fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
                filled = sub[sub[Fcol]].copy()
                nf = int(len(filled))
                rec = {"group": group, "arm": arm, "posting": post, "n": int(len(sub)),
                       "n_dates": int(sub["slate_date"].nunique()),
                       "n_fill": nf, "fill_rate": safe(nf / max(len(sub), 1)),
                       "y_all": safe(sub["hit"].mean()),
                       "y_fill": safe(filled["hit"].mean()) if nf else None,
                       "adverse_vs_all": safe(filled["hit"].mean() - sub["hit"].mean()) if nf else None}
                if nf > 0:
                    Lf = filled[Lcol].to_numpy(float)
                    cost = Lf + maker_fee(Lf)
                    profit = filled["hit"].to_numpy(float) - cost
                    rec["maker_roi_fill_ceil"] = safe(profit.sum() / cost.sum()) if cost.sum() > 0 else None
                    rg = boot_ratio(profit, cost, filled["gid"].astype(str).to_numpy(),
                                    seed=SEED + 5000 + nf % 991)
                    rd = boot_ratio(profit, cost, filled["slate_date"].astype(str).to_numpy(),
                                    seed=SEED + 5100 + nf % 991)
                    rec["roi_ci_gid"] = [safe(rg["ci95"][0]), safe(rg["ci95"][1])]
                    rec["roi_ci_date"] = [safe(rd["ci95"][0]), safe(rd["ci95"][1])]
                    rec["roi_p_le0_gid"] = safe(rg["p_le0"])
                    if group == "ALL" and post == "bid1c" and nf >= MIN_FORMAL_N:
                        add_formal(f"MAKER|{group}|{arm}|{post}|maker_roi_fill_ceil",
                                   "FBQ533_F3_MAKER", "F3", "maker_roi_fill_ceil",
                                   rg["roi"], rg["ci95"], rd["ci95"], rg["p_le0"], rd["p_le0"],
                                   nf, rg["n_clusters"],
                                   {"group": group, "arm": arm, "posting": post,
                                    "n_dates": rec["n_dates"]})
                maker_rows.append(rec)
    out["n_maker_cells"] = len(maker_rows)
    return out, maker_rows


# ---------------------------------------------------------------------------
# frozen evaluator + blind recompute (primary F3 band rows)
# ---------------------------------------------------------------------------
def run_frozen_eval(band):
    fsum = {"preds_rows": 0, "variant": "FBQ533_PRIMARY_EARLY_STEAM"}
    blind = None
    tmp_paths = [TMP_PREDS, TMP_EVAL, TMP_CLAIM]
    try:
        sub = band[np.isfinite(band["y"]) & np.isfinite(band["pmod_entry"]) &
                   np.isfinite(band["mid_close"])].copy()
        if len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask_entry"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub["pmod_entry"].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["mid_close"].to_numpy(float), 0.005, 0.995),
            "date": sub["slate_date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["slate_date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ-533", "--variant-id", "FBQ533_PRIMARY_EARLY_STEAM",
               "--family", "fbq533_early_sharp_steam", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: safe(met.get(k)) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in tmp_paths:
            try:
                os.remove(pth)
            except Exception:
                pass
        for pth in glob.glob(os.path.join(HERE, "_fbq533_tmp_*")):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction dumps deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# gates
# ---------------------------------------------------------------------------
def pass_cell(t):
    if t is None:
        return False
    cg, cd = t["ci_gid"], t["ci_date"]
    if cg[0] is None or cd[0] is None:
        return False
    return bool((t["est"] or 0) > 0 and cg[0] > 0 and cd[0] > 0 and
                (t.get("q_gid") or 1) <= 0.05 and (t.get("q_date") or 1) <= 0.05)


def compute_gates(cov, f3cov, hist_summary, f3_summary, maker_rows):
    tmap = {t["id"]: t for t in TESTS}
    hist_pass = []
    for model in FEATS:
        for group in GROUPS:
            for arm in ARMS:
                ok = True
                cells = {}
                for fold in ("F1", "F2"):
                    for metric in ("dBrier", "dLogLoss"):
                        tid = f"{model}|{fold}|{group}|{arm}|{metric}"
                        t = tmap.get(tid)
                        cells[f"{fold}_{metric}"] = {
                            "n": t["n"] if t else 0,
                            "est": t["est"] if t else None,
                            "ci_gid": t["ci_gid"] if t else None,
                            "q_gid": t.get("q_gid") if t else None,
                        }
                        if not pass_cell(t):
                            ok = False
                if ok:
                    hist_pass.append({"model": model, "group": group, "arm": arm, "cells": cells})
    f3_taker_pass = []
    f3_maker_pass = []
    f3_cal_pass = []
    for t in TESTS:
        if t["family"] == "FBQ533_F3_ROI" and pass_cell(t):
            if int(t["extra"].get("n_dates", 0)) >= MIN_ET_DATES and \
                    (t["ci_gid"][0] or 0) > 0 and (t.get("q_gid") or 1) <= 0.05:
                f3_taker_pass.append({"group": t["extra"].get("group"), "arm": t["extra"].get("arm"),
                                      "est": t["est"], "q_gid": t.get("q_gid"),
                                      "n_dates": t["extra"].get("n_dates"), "n": t["n"]})
        if t["family"] == "FBQ533_F3_CAL" and pass_cell(t):
            f3_cal_pass.append({"group": t["extra"].get("group"), "arm": t["extra"].get("arm"),
                                "metric": t["metric"], "est": t["est"], "q_gid": t.get("q_gid"),
                                "n_dates": t["extra"].get("n_dates"), "n": t["n"]})
        if t["family"] == "FBQ533_F3_MAKER" and pass_cell(t):
            if int(t["extra"].get("n_dates", 0)) >= MIN_ET_DATES:
                f3_maker_pass.append({"arm": t["extra"].get("arm"), "posting": t["extra"].get("posting"),
                                      "est": t["est"], "q_gid": t.get("q_gid")})
    # maker diagnostic (shadow cache <15 dates) is excluded from gate
    as_pass = []
    edge = bool(hist_pass and (f3_taker_pass or f3_maker_pass) and f3cov.get("gate_pass"))
    deploy = bool(hist_pass or as_pass)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deploy else "NO EDGE")
    return {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deploy,
        "f3_coverage_gate": bool(f3cov.get("gate_pass")),
        "hist_pass_cells": hist_pass, "f3_taker_pass_cells": f3_taker_pass,
        "f3_cal_pass_cells": f3_cal_pass, "f3_maker_pass_cells": f3_maker_pass,
        "as_reduction_pass_cells": as_pass,
        "gate_definitions": {
            "EDGE": "F1 & F2 OOS beat B1_market_close on Brier+log-loss (clustered CI>0, BH q<=0.05) AND positive net-of-fee real-ask taker or 15+ date fill-conditional maker ROI on Dec-2026 F3 (clustered CI>0, BH q<=0.05)",
            "DEPLOYABLE_FIX": "Strictly beats B1_market_close / real Kalshi ask OOS on F1 & F2 Brier+log-loss with BH q<=0.05 (or 15+ date fill-conditional AS reduction)",
            "NO_EDGE": "otherwise",
        },
    }


def append_master_findings(res):
    g = res["gates"]
    cov = res["data_coverage"]
    f3c = cov["f3_coverage"]
    mk = res["maker_sim"]
    hs = cov["hist_panel_counts"]
    lines = [
        f"- **FBQ-533** (Hidden Locks 35-65c: early opening-to-midday sharp-book steam trajectory where Kalshi asks lag >=3c..>=5c): verdict **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) — F1/F2 OOS beat B1_market_close cells={len(g['hist_pass_cells'])}; F3 taker ROI pass cells={len(g['f3_taker_pass_cells'])}; F3 coverage gate={g['f3_coverage_gate']}.",
        f"- F3 Dec-2026 real Kalshi: quote_time_log valid tickers={f3c['quote_time_log_valids_tickers']:,} over {f3c['quote_time_log_et_dates']} ET dates; settled legs={f3c['settled_tickers']:,} over {f3c['settled_et_dates']} ET dates; early-window entry rows={cov['f3_panel']['n_entry_rows']:,} with valid lag={cov['f3_panel']['n_valid_lag']:,}; spread<=0.05, exact ceil taker fee, DNP excluded, Nov 28-29 excluded, zero translated_main_fair rows.",
        f"- Historical F1/F2 early-steam panel (odds_hist.db read-only) rows={cov['hist_panel_rows']:,} matched contracts: NBA={hs.get('NBA_matched',0):,}, NFL={hs.get('NFL_matched',0):,}, NHL={hs.get('NHL_matched',0):,}; formal tests={res['formal_summary']['n_tests']} with B={B} game- and ET-date-clustered bootstrap + BH/Holm.",
        f"- Maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: band_rows={mk.get('band_rows')}, dates={mk.get('n_dates')} (<15 diagnostic), strict min ask<=L fill rule, maker fee ceil(0.0175*p*(1-p)*100)/100, adverse selection priced; maker pass cells={len(g['f3_maker_pass_cells'])}.",
        f"- Primary F3 frozen_evaluator rows={res['frozen_evaluator'].get('preds_rows')} metrics={json.dumps(res['frozen_evaluator'].get('metrics', {}), default=str)} blind_recompute={(res.get('blind_recompute') or {}).get('result')}; temp prediction dumps deleted; report `{os.path.basename(OUT_MD)}` and metrics `{os.path.basename(OUT_JSON)}`.",
    ]
    with open(MASTER_MD, "a", encoding="utf-8") as fh:
        for ln in lines:
            fh.write(ln + "\n")
    return lines


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------
def write_report(res):
    g = res["gates"]
    cov = res["data_coverage"]
    f3c = cov["f3_coverage"]
    L = []
    L.append(f"# FBQ-533 — Hidden Locks (35-65c): Early Opening-to-Midday Sharp-Book Steam Trajectory Where Kalshi Orderbooks Lag by >=3c..>=5c")
    L.append("")
    L.append(f"- Study: **{STUDY}**; generated: {datetime.now().isoformat(timespec='seconds')}; seed: {SEED}; bootstrap B: {B}.")
    L.append(f"- Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- F3 global audit: **{f3c['quote_time_log_valids_tickers']:,}** unique real-Kalshi tickers over **{f3c['quote_time_log_et_dates']}** ET dates "
             f"({f3c['quote_time_log_date_min']}..{f3c['quote_time_log_date_max']}); settled legs **{f3c['settled_tickers']:,}** over **{f3c['settled_et_dates']}** ET dates; "
             f"15+ date / 23k+ leg gate=**{f3c['gate_pass']}**.")
    L.append(f"- F3 early-window entry panel (T-12h..T-1h, nearest T-5h; side ask 35-65c, spread<=0.05): rows={cov['f3_panel']['n_entry_rows']:,}, "
             f"tickers={cov['f3_panel']['n_tickers']:,}, dates={cov['f3_panel']['n_dates']}, settled={cov['f3_panel']['n_settled']:,}, "
             f"valid opening lag pairs={cov['f3_panel']['n_valid_lag']:,}, DNP excluded rows={cov['f3_panel']['dnp_excluded_rows']:,}.")
    L.append(f"- Historical F1/F2 early-steam panel from read-only `data/odds_hist.db` prop_lines: matched contract rows="
             f"NBA={cov['hist_panel_counts'].get('NBA_matched', 0):,}, NFL={cov['hist_panel_counts'].get('NFL_matched', 0):,}, "
             f"NHL={cov['hist_panel_counts'].get('NHL_matched', 0):,}; 35-65c side band rows={cov['hist_panel_rows']:,}. "
             f"Matched early-snapshot contracts by season: {json.dumps(cov['hist_panel_counts'], default=str)}.")
    L.append(f"- CoS-064 guardrails: (1) zero `translated_main_fair` rows used (file has "
             f"{cov['banned_sources_audit'].get('translated_main_fair_rows_available_banned', 0)} banned rows); real-vig consensus and real Kalshi asks only; "
             f"(2) ET `slate_date` from UTC->America/New_York everywhere; Nov 28-29 excluded; full 15+ ET-date / 23k+ leg F3 gate; "
             f"(3) maker claims use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (raw shadow_quotes.db not touched).")
    L.append("")
    L.append("## 2. Features & models")
    L.append("")
    L.append("- Early sharp-book steam trajectory (strictly pre-tip causal): opening consensus de-vig probability (>T-12h), "
             "midday/early-afternoon entry consensus (T-12h..T-1h, target T-5h), latest pre-tip close; steam = midday - opening, "
             "steam velocity per hour, late confirmation move, cross-book agreement, book count, dispersion, ET morning/early-afternoon flag.")
    L.append("- `M_CLOSE`: logistic recalibration of B1_market_close; `M_STEAM`: adds signed steam, velocity and late move; "
             "`M_T2735U`: creative interaction features (steam x morning, steam x late, steam x log books, steam x agreement, dispersion, line).")
    L.append("- B1_market_close: F1/F2 = real-vig consensus closing probability; F3 = latest pre-tip real Kalshi mid; "
             "taker ROI on real Kalshi asks with exact ceil fee; F3 arms EDGE/LAG/MORNING_LAG/KSTEAM at >=3c, >=4c, >=5c.")
    L.append("")
    L.append("## 3. F1/F2 OOS walk-forward results vs B1_market_close")
    L.append("")
    L.append("dBrier/dLogLoss > 0 means model beats B1_market_close. Full formal cells are in the metrics JSON.")
    L.append("")
    hs = res["hist_summary"]
    if hs:
        L.append("| fold | group | model | arm | n | dBrier | dBrier CI(gid) | dLogLoss | q_gid |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        tmap = {t["id"]: t for t in TESTS}
        for r in hs[:80]:
            if r.get("model") in (None, "NA") or "dBrier" not in r:
                continue
            t = tmap.get(r.get("id_dBrier"), {})
            L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['arm']} | {r['n']} | "
                     f"{fmt(r.get('dBrier'),4)} | [{fmt(r['dBrier_ci_gid'][0],4)}, {fmt(r['dBrier_ci_gid'][1],4)}] | "
                     f"{fmt(r.get('dLogLoss'),4)} | {fmt(t.get('q_gid'),4)} |")
        L.append("")
    L.append(f"Passing F1/F2 cells (both Brier and log-loss, clustered 95% CI>0, BH q<=0.05): **{len(g['hist_pass_cells'])}**.")
    for h in g["hist_pass_cells"][:20]:
        L.append(f"- {h['model']} | {h['group']} | {h['arm']}")
    L.append("")
    L.append("## 4. F3 Dec-2026 real Kalshi asks: taker and fill-conditional maker")
    L.append("")
    f3s = res["f3_summary"]
    if f3s:
        L.append("| group | arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | dBrier |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for r in f3s:
            if r["group"] != "ALL":
                continue
            L.append(f"| {r['group']} | {r['arm']} | {r['n']} | {r['n_dates']} | {fmt(r.get('hit'),4)} | "
                     f"{fmt(r.get('mean_ask'),4)} | {fmt(r.get('roi_taker_ceil'),4)} | "
                     f"[{fmt(r['roi_ci_gid'][0],4)}, {fmt(r['roi_ci_gid'][1],4)}] | {fmt(r.get('dBrier'),4)} |")
        L.append("")
    L.append(f"F3 taker ROI pass cells (n_dates>=15, CI>0, BH q<=0.05): **{len(g['f3_taker_pass_cells'])}**; "
             f"F3 calibration pass cells vs B1_market_close: **{len(g['f3_cal_pass_cells'])}**.")
    mk = res["maker_sim"]
    L.append(f"- Guardrail-3 maker fill-conditional simulation via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: "
             f"available={mk.get('available')}, band_rows={mk.get('band_rows')}, dates={mk.get('n_dates')} "
             f"(<15 diagnostic={mk.get('diagnostic_only_lt15_dates')}), cells={mk.get('n_maker_cells')}; "
             f"maker pass cells={len(g['f3_maker_pass_cells'])}.")
    if res["maker_summary"]:
        L.append("")
        L.append("| group | arm | posting | n | n_fill | y_all | y_fill | adverse_vs_all | ROI fill ceil |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for r in res["maker_summary"][:40]:
            if r["group"] != "ALL":
                continue
            L.append(f"| {r['group']} | {r['arm']} | {r['posting']} | {r['n']} | {r['n_fill']} | "
                     f"{fmt(r.get('y_all'),4)} | {fmt(r.get('y_fill'),4)} | {fmt(r.get('adverse_vs_all'),4)} | "
                     f"{fmt(r.get('maker_roi_fill_ceil'),4)} |")
    L.append("")
    L.append("## 5. Multiplicity & gates")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']} (hist + F3 ROI/calibration + maker), B={B} game- and ET-date-clustered bootstrap; "
             f"BH<=0.05 gid={fs['bh_le_05_gid']}, BH<=0.05 date={fs['bh_le_05_date']}, Holm<=0.05 gid={fs['holm_le_05_gid']}.")
    L.append(f"- **EDGE gate -> {'PASS' if g['EDGE'] else 'FAIL'}**; **DEPLOYABLE FIX gate -> {'PASS' if g['DEPLOYABLE_FIX'] else 'FAIL'}**.")
    L.append("")
    L.append("## 6. Frozen evaluator + blind recompute")
    L.append("")
    fe = res["frozen_evaluator"]
    L.append(f"- Primary F3 variant `{fe.get('variant')}` rows={fe.get('preds_rows')} dates={fe.get('n_dates')}; "
             f"metrics={json.dumps(fe.get('metrics', {}), default=str)}; error={fe.get('error')}.")
    L.append(f"- blind_recompute={json.dumps(sanitize(res.get('blind_recompute')), default=str)}. Temporary prediction dumps were deleted after the run.")
    L.append("")
    L.append("## 7. Limitations & disclosures")
    L.append("")
    for lim in res["limitations"]:
        L.append(f"- {lim}")
    L.append("- Read-only SQLite only on `data/odds_hist.db` (URI mode=ro); no master.db/pm.db/snapshots.db; no live wiring/APIs/secrets/bets; no git commit or push.")
    L.append("")
    L.append("## 8. Artifacts")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append("- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`")
    L.append("- Shared read-only inputs: `research/freebuff_runs/maker_fill_simulator.py`, "
             "`research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_nba_base.parquet`, "
             "`research/freebuff_runs/fs_nfl_contracts_features.parquet`, `research/freebuff_runs/fs_nhl_contracts_features.parquet`, "
             "`research/forward_tracker/results.jsonl`, `data/odds_hist.db`.")
    L.append(f"- Why it missed / Next hypothesis: see metrics JSON limitations; next test should extend early-window sharp "
             f"snapshots where historical early quote coverage is thin.")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start")
    os.makedirs(WORK_DIR, exist_ok=True)
    odds_audit = audit_odds_db()
    banned_audit = audit_banned_sources()
    results_df, res_rows, res_settled = load_results_df()
    f3_cov = audit_f3_coverage(results_df, res_rows, res_settled)
    all_df, hist_counts = build_hist_panel()
    hist_summary = run_hist_models(all_df)
    f3_entry, f3_panel_cov = build_f3_entry_panel(results_df)
    f3_summary, band = evaluate_f3(f3_entry)
    maker_audit, maker_rows = run_maker_sim(f3_entry)
    frozen, blind = run_frozen_eval(band)
    apply_multiplicity()
    gates = compute_gates(hist_counts, f3_cov, hist_summary, f3_summary, maker_rows)

    limitations = [
        "Historical early snapshots (>T-1h) in read-only data/odds_hist.db are sparse: most prop_lines rows are ~9 minutes pre-tip; "
        "matched early-trajectory contracts exist only in 2024-25 and 2025-26 (zero matched rows in 2023-24), so the fixed F1 fold "
        "(train 2023-24) is not estimable and is reported as skipped; F2 uses the available 2024-25 training rows. Disclosed per-sport counts in data_coverage.",
        "F3 sharp-book consensus is absent from odds_hist.db after the recorded seasons; the F3 steam proxy uses the causal pre-tip "
        "quote_time_log model_p trajectory alongside real Kalshi ask/mid movement (disclosed proxy, not a sportsbook quote).",
        "Maker fill-conditional simulation uses fbq404_work/shadow_sim.parquet covering fewer than 15 ET dates, so maker ROI/AS cells "
        "are diagnostic only and cannot satisfy the 15+ ET-date gate.",
        "F3 DNP exclusion depends on box-score player-name matching; unmapped names are retained (NCAAB totals/spreads/games have no DNP filter).",
        "DuckDB/NumPy/SciPy local compute only; zero translated_main_fair rows; zero live wiring or trading API calls.",
    ]
    output = {
        "study": STUDY, "generated": datetime.now().isoformat(timespec="seconds"),
        "seed": SEED, "bootstrap_B": B,
        "data_coverage": {
            "odds_hist_readonly_audit": odds_audit,
            "banned_sources_audit": banned_audit,
            "f3_coverage": f3_cov,
            "f3_panel": f3_panel_cov,
            "hist_panel_counts": hist_counts,
            "hist_panel_rows": int(len(all_df)),
        },
        "feature_groups": {
            "models": {k: v for k, v in FEATS.items()},
            "hist_arms": ARMS, "f3_arms": F3_ARMS,
            "B1_market_close": "F1/F2 real-vig consensus close probability; F3 real Kalshi latest pre-tip mid",
            "f3_signal": "stale_lag = (model_p_entry - model_p_open) - (ask_entry - ask_open) on side; edge = model_p_entry - ask_entry; ksteam = mid_entry - mid_open",
        },
        "hist_summary": hist_summary,
        "f3_summary": f3_summary,
        "maker_sim": maker_audit,
        "maker_summary": maker_rows,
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
        vr = subprocess.run(["python3", VERIFY, OUT_MD, "--json"], capture_output=True, text=True)
        verify_res = {"returncode": vr.returncode, "stdout_tail": (vr.stdout or "")[-800:]}
        log(f"verify_study_evidence returncode={vr.returncode}")
    except Exception as e:
        verify_res = {"returncode": -1, "error": str(e)}
    output["verify_study_evidence"] = verify_res
    output = sanitize(output)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(output, fh, separators=(",", ":"), allow_nan=False)
    try:
        existing = open(MASTER_MD, encoding="utf-8").read() if os.path.exists(MASTER_MD) else ""
    except Exception:
        existing = ""
    if "**FBQ-533**" not in existing and verify_res.get("returncode") == 0:
        append_master_findings(output)
        log("appended 5-line summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS append skipped (already present or verifier not PASS)")
    print(f"FBQ-533 DONE verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
          f"hist_pass={len(gates['hist_pass_cells'])} f3_taker_pass={len(gates['f3_taker_pass_cells'])} "
          f"f3_cal_pass={len(gates['f3_cal_pass_cells'])} formal_tests={len(TESTS)} "
          f"f3_dates={f3_cov['settled_et_dates']} f3_legs={f3_cov['settled_tickers']} "
          f"runtime={time.time()-T0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
